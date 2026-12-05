#!/usr/bin/env python3
"""Checks of tools/practice-figures.py on a synthetic transcript.

Cases: tool calls fall in the first matching category (state.sh status is a
status write, wait.sh a wait, sessions.sh --peek a session look); a run of
three single-category requests in a row counts one run and two saved; a
request with calls of two categories is no category's single request; two
transcripts of one session are both counted; an Edit refused for want of a
Read counts once per tool-use id, and not before --since.

Writes only a mktemp directory (used as HOME), removed at the end.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
fails = 0


def check(name, cond):
    global fails
    print(('ok    ' if cond else 'FAIL  ') + name)
    fails += 0 if cond else 1


def asst(mid, ts, *calls, ctx=100_000):
    content = [{'type': 'tool_use', 'id': f'{mid}-{n}', 'name': t, 'input': i} for n, (t, i) in enumerate(calls)]
    return {'type': 'assistant', 'timestamp': ts, 'message': {
        'id': mid, 'content': content,
        'usage': {'input_tokens': 1, 'cache_creation_input_tokens': 0, 'cache_read_input_tokens': ctx, 'output_tokens': 10}}}


def refusal(ts, tid):
    return {'type': 'user', 'timestamp': ts, 'message': {'content': [
        {'type': 'tool_result', 'tool_use_id': tid, 'is_error': True,
         'content': '<tool_use_error>File has not been read yet. Read it first before writing to it.</tool_use_error>'}]}}


def bash(c):
    return ('Bash', {'command': c})


with tempfile.TemporaryDirectory() as home:
    proj = os.path.join(home, 'repos', 'p')
    os.makedirs(proj)
    tdir = os.path.join(home, '.claude', 'projects', proj.replace('/', '-'))
    os.makedirs(tdir)
    day = '2026-12-02T10:%02d:00Z'
    a = [
        asst('m1', day % 1, bash('~/repos/handbook/tools/state.sh --as x status -m done')),
        asst('m2', day % 2, bash('~/repos/handbook/tools/sessions.sh --peek R-web ~/repos/p')),
        asst('m3', day % 3, bash('tmux capture-pane -p -t p:@3')),
        asst('m4', day % 4, bash('cd ~/repos/p && claude agents --json')),
        asst('m5', day % 5, bash('~/repos/handbook/tools/wait.sh pr 3'), ('Read', {'file_path': '/x'})),
        refusal(day % 6, 'e1'), refusal(day % 6, 'e1'),
        refusal('2026-11-01T10:00:00Z', 'old'),
    ]
    b = [asst('n1', day % 7, bash('~/repos/handbook/tools/wait.sh job j')),
         asst('n2', day % 8, bash('~/repos/handbook/tools/wait.sh build b'))]
    for name, lines in (('a', a), ('b', b)):
        with open(os.path.join(tdir, name + '.jsonl'), 'w') as fh:
            fh.write('\n'.join(json.dumps(x) for x in lines) + '\n')
    sess = os.path.join(home, 'sessions.tsv')
    with open(sess, 'w') as fh:
        fh.write('s1\ta\ns1\tb\n')
    out = subprocess.run([sys.executable, os.path.join(HERE, 'practice-figures.py'), '--project', proj,
                          '--since', '2026-11-28', '--sessions', sess],
                         capture_output=True, text=True, env=dict(os.environ, HOME=home))
    check('it runs (exit %d%s)' % (out.returncode, ': ' + out.stderr.strip()[-200:] if out.returncode else ''),
          out.returncode == 0)
    rows = {ln.split()[0]: ln.split()[1:] for ln in out.stdout.split('repeated requests')[-1].splitlines()[2:]
            if ln and not ln.startswith('Edit')}
    check('state.sh status is a status write', rows.get('status-write', [''])[0] == '1')
    check('--peek, tmux and claude agents: 3 session-look calls, one run, 2 saved',
          rows.get('session-look', [])[:5] == ['3', '3', '1', '1', '2'])
    check('wait.sh calls of two transcripts: 3 calls, 2 single, 2 sessions, one run, 1 saved',
          rows.get('wait', [])[:5] == ['3', '2', '2', '1', '1'])
    check('a request with two categories is no single request', rows.get('read', [])[:2] == ['1', '0'])
    check('one session, two transcripts: both counted',
          any(ln.startswith('s1 ') and ln.split()[1] == '7' for ln in out.stdout.splitlines()))
    check('an Edit refusal counts once, and none before --since',
          'Edit calls refused, the file not read first: 1' in out.stdout)
print(f'{fails} failed')
sys.exit(1 if fails else 0)
