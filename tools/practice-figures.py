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
import subprocess
import sys

READ_ONLY = re.compile(r'^(grep|sed -n|cat|head|tail|ls|wc|find|git (status|log|diff|show|branch|worktree list)'
                       r'|gh (pr view|pr checks|pr list|run list|run view|api)|rg|awk|jq|date|free|kubectl get'
                       r'|kubectl logs|curl -s)\b')
POLL = re.compile(r'sleep|until |gh pr checks|gh run (view|list)|kubectl get pods|gcloud builds (list|describe)')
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


def requests(path, since):
    """One transcript's requests in order: dict(time, usage, tools[(name, command)])."""
    found = collections.OrderedDict()
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            m = r.get('message') or {}
            if r.get('isSidechain') or not m.get('usage') or not m.get('id'):
                continue
            when = datetime.datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')).astimezone()
            if when.date() < since:
                continue
            e = found.setdefault(m['id'], {'time': when, 'usage': m['usage'], 'tools': []})
            if m['usage'].get('output_tokens', 0) > e['usage'].get('output_tokens', 0):
                e['usage'] = m['usage']
            for b in m.get('content') or []:
                if b.get('type') == 'tool_use':
                    e['tools'].append((b['name'], (b.get('input') or {}).get('command', '')))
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
    for f in files:
        sid = os.path.basename(f)[:-6]
        reqs = requests(f, since)
        if not reqs:
            continue
        by_session[names.get(sid, sid[:8])] = reqs
        for r in reqs:
            by_day[r['time'].date()].append(r)
    print(f'{project}, from {since}; cost in relative units (cache read 0.1, write 2, output 5 per input token: an assumption)')
    print('\nper day (all sessions)\n' + HEAD)
    for d in sorted(by_day):
        print(row(d.strftime('%a %d %b'), summarize(sorted(by_day[d], key=lambda r: r['time']))))
    print('\nper session\n' + HEAD)
    for name, reqs in sorted(by_session.items(), key=lambda kv: -sum(weight(r['usage']) for r in kv[1])):
        print(row(name[:13], summarize(reqs)))
    total = summarize(sorted((r for v in by_day.values() for r in v), key=lambda r: r['time']))
    print('\nall\n' + HEAD + '\n' + row('total', total))


if __name__ == '__main__':
    main()
