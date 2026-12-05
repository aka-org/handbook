#!/usr/bin/env python3
"""The weekly practice figures: what a session's requests cost and what they were spent on.

usage: practice-figures.py [--since YYYY-MM-DD] [--project DIR] [--sessions FILE]

Reads the Claude Code transcripts of the project at DIR (default: the current
directory's git top level; the transcripts are ~/.claude/projects/<DIR with
"/" as "-">/*.jsonl), main thread only, and prints, per day and per session
(`FILE`, default ~/.local/state/<project>/sessions.tsv, lines "name<TAB>
session id"; an unknown id prints as its first 8 characters):

  requests   the model's responses (one per message id)
  cost/req   mean cost of a request, in the relative units below
  >=120k, >=150k   the share of the cost spent at that context or more
  rewrites   requests that wrote most of their context into the cache
             again (cache write >= 50k and >= 80% of the context): a cold
             start or an expired cache
  tools/req  mean tool calls per request
  ro runs    runs of two or more read-only single-call requests in a row,
             and how many requests merging each run into one would save
             (an upper bound: some reads depend on the one before)
  polls      requests whose one call is a status check (sleep, gh pr checks,
             kubectl get pods, gcloud builds)

and then the repeated requests of the whole period: each tool call is put in
the first category of CATS whose test matches it (a wait, a status-file write,
a look at a session, a git or gh chain, a read...), and per category:

  calls      tool calls of the category
  single     requests whose calls are all of it
  sess       transcripts (sessions) with a call of it
  runs       runs of two or more such single-category requests in a row
  saved      the requests merging each run into one would save (an upper
             bound: some calls depend on the one before)
  med ctx    the median context of its single-category requests: saved x
             med ctx is roughly the cache-read tokens a script, skill step or
             allow rule replacing the run would save

and the count of Edit calls refused because the file was not read with the
Read tool first ("File has not been read yet").

Cost weights (an ASSUMPTION, not the plan's real accounting): one request's
tokens priced as Opus's API prices them, relative to one fresh input token:
cache read 0.1, cache write 2 (1-hour cache), output 5. The plan's usage is
taken to follow the same proportions, so the figures are relative units,
not dollars and not a share of the plan. The context of a request is its
input + cache write + cache read tokens. Days are the machine's local days.

Feeds the Friday lessons review; run it before and after a change of
practice to measure the change.
"""
import argparse
import collections
import datetime
import glob
import json
import os
import re
import statistics
import subprocess
import sys

READ_ONLY = re.compile(r'^(grep|sed -n|cat|head|tail|ls|wc|find|git (status|log|diff|show|branch|worktree list)'
                       r'|gh (pr view|pr checks|pr list|run list|run view|api)|rg|awk|jq|date|free|kubectl get'
                       r'|kubectl logs|curl -s)\b')
POLL = re.compile(r'sleep|until |gh pr checks|gh run (view|list)|kubectl get pods|gcloud builds (list|describe)')
# The categories of the repeated-requests table, first match wins: (name,
# test of (tool name, tool input, command without a leading cd / assignment)).
CATS = [
    ('status-write', lambda t, i, c: (t == 'Bash' and 'notes/status' in c and re.search(r'python3|sed -i|cat >|>>|Path', c))
                                     or re.search(r'state\.sh( -p \S+| --as \S+)* status\b', c)),
    ('transcript-scan', lambda t, i, c: '.claude/projects' in c and 'python' in c),
    ('session-look', lambda t, i, c: 'sessions.sh' in c or 'claude agents' in c or re.search(r'\btmux\b', c)),
    ('local-curl', lambda t, i, c: c.startswith('curl')),
    ('wait', lambda t, i, c: t == 'Monitor' or 'wait.sh' in c or 'pr-watch.sh' in c
                             or re.search(r'\buntil\b|\bwhile\b.*sleep|^\s*sleep\b', c)),
    ('ci-checks', lambda t, i, c: re.search(r'(gh|ghpr) pr checks|ghpr checks|gh run (view|list|watch)', c)),
    ('pr-state', lambda t, i, c: re.search(r'(gh|ghpr) pr (view|list)|gh api .*pulls', c)),
    ('pr-open/edit', lambda t, i, c: re.search(r'ghpr (open|create|edit)|gh pr (create|edit|comment)', c)),
    ('build', lambda t, i, c: 'gcloud builds' in c),
    ('kubectl', lambda t, i, c: re.search(r'\bkubectl\b', c)),
    ('time-stamp', lambda t, i, c: re.match(r"date '\+%F %R %Z'\s*$", c)),
    ('status-edit', lambda t, i, c: t in ('Edit', 'Write') and '/notes/status/' in str(i.get('file_path', ''))),
    ('state.sh', lambda t, i, c: 'state.sh' in c),
    ('usage.sh', lambda t, i, c: 'usage.sh' in c),
    ('message', lambda t, i, c: t == 'SendMessage'),
    ('cleanup', lambda t, i, c: re.search(r'worktree (remove|prune)|branch -[dD]\b|worktrees\.sh|cleanup\.sh', c)),
    ('rebase/push', lambda t, i, c: re.search(r'git (rebase|push)', c)),
    ('git-commit', lambda t, i, c: re.search(r'git (add|commit)', c)),
    ('git-read', lambda t, i, c: re.search(r'git (status|log|diff|show|fetch|branch|rev-parse)', c)),
    ('tests', lambda t, i, c: re.search(r'-tests\.(sh|py)|pytest|npm run (check|test)|shellcheck|pyflakes', c)),
    ('read', lambda t, i, c: t in ('Read', 'Grep', 'Glob')
                             or re.match(r'(cat|sed -n|grep|head|tail|ls|wc|find|rg|git -C \S+ (log|show|diff|status))\b', c)),
    ('edit', lambda t, i, c: t in ('Edit', 'Write')),
]
NOT_READ = 'File has not been read yet'
REWRITE_MIN = 50_000
REWRITE_SHARE = 0.8


def weight(u):
    return (u.get('input_tokens', 0) + 2 * u.get('cache_creation_input_tokens', 0)
            + 0.1 * u.get('cache_read_input_tokens', 0) + 5 * u.get('output_tokens', 0))


def context(u):
    return (u.get('input_tokens', 0) + u.get('cache_creation_input_tokens', 0)
            + u.get('cache_read_input_tokens', 0))


def first_command(cmd):
    """The command after any leading `cd X &&` and variable assignments."""
    c = re.sub(r'^cd \S+\s*(&&|;)\s*', '', cmd.strip())
    return re.sub(r'^([A-Za-z_]+=\S+\s*;?\s*)+', '', c)


def category(name, inp):
    """The CATS category of one tool call, else 'other:<tool name>'."""
    cmd = inp.get('command', '') if isinstance(inp, dict) else ''
    cmd = re.sub(r'^\s*((cd|export|[A-Za-z_]+=)\S*\s*\S*\s*(&&|;)\s*)+', '', cmd)
    for cat, test in CATS:
        if test(name, inp if isinstance(inp, dict) else {}, cmd):
            return cat
    return 'other:' + str(name)


def requests(path, since, refused=None):
    """One transcript's requests in order: dict(time, usage, tools[(name, command)], cats[category]).

    refused, a set, gets the tool-use id of each Edit refused for want of a Read.
    """
    found = collections.OrderedDict()
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            m = r.get('message') or {}
            if (refused is not None and r.get('type') == 'user' and not r.get('isSidechain') and NOT_READ in line
                    and r.get('timestamp') and datetime.datetime.fromisoformat(
                        r['timestamp'].replace('Z', '+00:00')).astimezone().date() >= since):
                for b in m.get('content') or []:
                    if isinstance(b, dict) and b.get('type') == 'tool_result' and NOT_READ in json.dumps(b.get('content')):
                        refused.add(b.get('tool_use_id'))
            if r.get('isSidechain') or not m.get('usage') or not m.get('id'):
                continue
            when = datetime.datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')).astimezone()
            if when.date() < since:
                continue
            e = found.setdefault(m['id'], {'time': when, 'usage': m['usage'], 'tools': [], 'cats': []})
            if m['usage'].get('output_tokens', 0) > e['usage'].get('output_tokens', 0):
                e['usage'] = m['usage']
            for b in m.get('content') or []:
                if b.get('type') == 'tool_use':
                    e['tools'].append((b['name'], (b.get('input') or {}).get('command', '')))
                    e['cats'].append(category(b['name'], b.get('input') or {}))
    return list(found.values())


def is_read_only(tools):
    if len(tools) != 1:
        return False
    name, cmd = tools[0]
    return name == 'Read' or (name == 'Bash' and bool(READ_ONLY.match(first_command(cmd))))


def summarize(reqs):
    """The figures of a list of requests, in order."""
    n = len(reqs)
    cost = sum(weight(r['usage']) for r in reqs)
    out = {'requests': n, 'cost': cost, 'cost_per_request': cost / n if n else 0.0}
    for k in (120, 150):
        big = sum(weight(r['usage']) for r in reqs if context(r['usage']) >= k * 1000)
        out[f'share_{k}k'] = big / cost if cost else 0.0
    out['rewrites'] = sum(1 for r in reqs
                          if r['usage'].get('cache_creation_input_tokens', 0) >= REWRITE_MIN
                          and r['usage'].get('cache_creation_input_tokens', 0) >= REWRITE_SHARE * context(r['usage']))
    out['tools_per_request'] = sum(len(r['tools']) for r in reqs) / n if n else 0.0
    runs = saved = run = 0
    for r in reqs + [{'tools': [('', '')]}]:
        if is_read_only(r['tools']):
            run += 1
            continue
        if run >= 2:
            runs += 1
            saved += run - 1
        run = 0
    out['ro_runs'], out['ro_saved'] = runs, saved
    out['polls'] = sum(1 for r in reqs if len(r['tools']) == 1 and r['tools'][0][0] == 'Bash'
                       and POLL.search(r['tools'][0][1]))
    return out


def repeated(sessions):
    """The repeated-requests rows: {category: dict(calls, single, sess, runs, saved, ctx[])}, from
    {session: [request]} (each list in order)."""
    t = collections.defaultdict(lambda: {'calls': 0, 'single': 0, 'sess': set(), 'runs': 0, 'saved': 0, 'ctx': []})
    for sid, reqs in sessions.items():
        prev, run = None, 0
        for r in reqs + [{'cats': [], 'usage': {}}]:
            for c in r['cats']:
                t[c]['calls'] += 1
                t[c]['sess'].add(sid)
            cs = set(r['cats'])
            cur = cs.pop() if len(cs) == 1 else None
            if cur:
                t[cur]['single'] += 1
                t[cur]['ctx'].append(context(r['usage']))
            if cur and cur == prev:
                run += 1
                continue
            if prev and run >= 2:
                t[prev]['runs'] += 1
                t[prev]['saved'] += run - 1
            prev, run = cur, (1 if cur else 0)
    return t


HEAD = f"{'':<14}{'req':>6}{'cost/req':>10}{'>=120k':>8}{'>=150k':>8}{'rewr':>6}{'tools':>7}{'ro runs':>9}{'saved':>7}{'polls':>7}"


def row(label, f):
    return (f"{label:<14}{f['requests']:>6}{f['cost_per_request'] / 1000:>9.1f}k{100 * f['share_120k']:>7.0f}%"
            f"{100 * f['share_150k']:>7.0f}%{f['rewrites']:>6}{f['tools_per_request']:>7.2f}"
            f"{f['ro_runs']:>9}{f['ro_saved']:>7}{f['polls']:>7}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--since', help='first day, YYYY-MM-DD (default: 7 days ago)')
    ap.add_argument('--project', help='the project directory (default: the git top level)')
    ap.add_argument('--sessions', help='name<TAB>session id file')
    a = ap.parse_args()
    project = os.path.realpath(a.project or subprocess.run(
        ['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True, check=True).stdout.strip())
    since = (datetime.date.fromisoformat(a.since) if a.since
             else datetime.date.today() - datetime.timedelta(days=7))
    names = {}
    sess = a.sessions or os.path.expanduser(f'~/.local/state/{os.path.basename(project)}/sessions.tsv')
    if os.path.exists(sess):
        for line in open(sess, encoding='utf-8'):
            p = line.rstrip('\n').split('\t')
            if len(p) >= 2:
                names[p[1]] = p[0]
    files = glob.glob(os.path.expanduser('~/.claude/projects/' + project.replace('/', '-') + '/*.jsonl'))
    if not files:
        sys.exit(f'no transcripts for {project}')
    by_day = collections.defaultdict(list)
    by_session = {}
    by_transcript = {}
    refused = set()
    for f in files:
        sid = os.path.basename(f)[:-6]
        reqs = requests(f, since, refused)
        if not reqs:
            continue
        by_transcript[sid] = reqs
        by_session[names.get(sid, sid[:8])] = by_session.get(names.get(sid, sid[:8]), []) + reqs
        for r in reqs:
            by_day[r['time'].date()].append(r)
    for name in by_session:
        by_session[name].sort(key=lambda r: r['time'])
    print(f'{project}, from {since}; cost in relative units (cache read 0.1, write 2, output 5 per input token: an assumption)')
    print('\nper day (all sessions)\n' + HEAD)
    for d in sorted(by_day):
        print(row(d.strftime('%a %d %b'), summarize(sorted(by_day[d], key=lambda r: r['time']))))
    print('\nper session\n' + HEAD)
    for name, reqs in sorted(by_session.items(), key=lambda kv: -sum(weight(r['usage']) for r in kv[1])):
        print(row(name[:13], summarize(reqs)))
    total = summarize(sorted((r for v in by_day.values() for r in v), key=lambda r: r['time']))
    print('\nall\n' + HEAD + '\n' + row('total', total))
    rep_rows = repeated(by_transcript)
    print('\nrepeated requests (first matching category of CATS; saved: an upper bound)')
    print(f"{'category':<20}{'calls':>7}{'single':>8}{'sess':>6}{'runs':>6}{'saved':>7}{'med ctx':>9}")
    for c, v in sorted(rep_rows.items(), key=lambda kv: (-kv[1]['saved'], -kv[1]['calls']))[:20]:
        med = statistics.median(v['ctx']) / 1000 if v['ctx'] else 0
        print(f"{c[:19]:<20}{v['calls']:>7}{v['single']:>8}{len(v['sess']):>6}{v['runs']:>6}{v['saved']:>7}{med:>8.0f}k")
    print(f'Edit calls refused, the file not read first: {len(refused)}')


if __name__ == '__main__':
    main()
