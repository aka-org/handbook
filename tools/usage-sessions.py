#!/usr/bin/env python3
"""tools/usage-sessions.py: tokens per Claude Code session, from the
sessions' own transcripts (standard library only).

Usage:
  usage-sessions.py [--project DIR] [NAME...] [--since TIME] [--until TIME]

Prints one line per session -- fresh input, cache-write, cache-read and
output tokens, and turns (model responses) -- and a total:

  SESSION          FRESH-IN  CACHE-WRITE   CACHE-READ      OUTPUT  TURNS
  adhoc-checks          310      812,400    9,120,000      41,200    148

NAME... limits the run to those sessions of the project (names from the
launcher's record, `<STATE_DIR>/<project>/sessions.tsv`: name TAB session
id); without names every transcript of the project is read. --since and
--until (ISO time, `2026-11-26T21:00`, read as UTC unless it carries an
offset; or a date) count only the responses inside that range.
--project is the project's main checkout (default: the current
directory's).

Where the figures come from: each transcript is
`~/.claude/projects/<project path with / and . as ->/<session id>.jsonl`,
one JSON record per content block of a response, the response's `usage`
repeated on each; a response is counted once, by its `message.id`, with
the largest value each field reached (the final block carries the
complete output count). "Fresh input" is `input_tokens` (not read from or
written to the cache), "cache-write" is `cache_creation_input_tokens`,
"cache-read" is `cache_read_input_tokens`. Sub-agent responses written
into the same transcript are included. The plan's 5-hour and weekly
percentages (tools/usage.sh) are the subscription's own and cannot be
derived from these tokens: cache reads and writes are weighed
differently, and the weights are not in the transcripts.

Reads: the transcripts, the launcher's record, config.sh's STATE_DIR.
Writes: nothing.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def parse_time(text: str) -> datetime:
    t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def state_dir() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    out = subprocess.run(["bash", "-c", f'. "{here}/config.sh"; printf %s "$STATE_DIR"'], capture_output=True, text=True)
    return out.stdout or os.path.expanduser("~/.local/state")


def read_responses(path: str, since, until) -> dict:
    """{message id: [four token counts]} for the responses in the range."""
    seen: dict[str, list[int]] = {}
    with open(path) as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message")
            if rec.get("type") != "assistant" or not isinstance(msg, dict) or "usage" not in msg:
                continue
            ts = rec.get("timestamp")
            if ts and ((since and parse_time(ts) < since) or (until and parse_time(ts) >= until)):
                continue
            use = msg["usage"]
            vals = [int(use.get(f) or 0) for f in FIELDS]
            key = msg.get("id") or rec.get("uuid")
            old = seen.get(key)
            seen[key] = vals if old is None else [max(a, b) for a, b in zip(old, vals)]
    return seen


def main() -> int:
    ap = argparse.ArgumentParser(description="Tokens per Claude Code session, from the transcripts.")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--project", default=".")
    ap.add_argument("--since")
    ap.add_argument("--until")
    a = ap.parse_args()
    since = parse_time(a.since) if a.since else None
    until = parse_time(a.until) if a.until else None
    common = subprocess.run(["git", "-C", a.project, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True).stdout.strip()
    main_dir = os.path.dirname(common) if common else os.path.abspath(a.project)
    tdir = os.path.expanduser("~/.claude/projects/" + re.sub(r"[/.]", "-", main_dir))
    record = os.path.join(state_dir(), os.path.basename(main_dir), "sessions.tsv")
    by_id = {}
    if os.path.exists(record):
        for ln in open(record):
            parts = ln.rstrip("\n").split("\t")
            if len(parts) >= 2:
                by_id[parts[1]] = parts[0]
    if a.names:
        unknown = [n for n in a.names if n not in by_id.values()]
        if unknown:
            print(f"not in {record}: {', '.join(unknown)}", file=sys.stderr)
            return 2
        files = [os.path.join(tdir, i + ".jsonl") for i, n in by_id.items() if n in a.names]
    else:
        files = sorted(glob.glob(os.path.join(tdir, "*.jsonl")))
    rows, total = [], [0] * 5
    for f in files:
        if not os.path.exists(f):
            continue
        sid = os.path.basename(f)[:-6]
        resp = read_responses(f, since, until)
        if not resp:
            continue
        sums = [sum(v[i] for v in resp.values()) for i in range(4)] + [len(resp)]
        name = by_id.get(sid, sid[:8])
        if sum(1 for v in by_id.values() if v == name) > 1:
            name += f" ({sid[:8]})"      # a name restarted fresh has several ids
        rows.append((name, sums))
        total = [x + y for x, y in zip(total, sums)]
    print(f"{'SESSION':<22}{'FRESH-IN':>12}{'CACHE-WRITE':>14}{'CACHE-READ':>14}{'OUTPUT':>12}{'TURNS':>8}")
    for name, s in sorted(rows, key=lambda r: -r[1][2]):
        print(f"{name:<22}{s[0]:>12,}{s[1]:>14,}{s[2]:>14,}{s[3]:>12,}{s[4]:>8,}")
    print(f"{'total':<22}{total[0]:>12,}{total[1]:>14,}{total[2]:>14,}{total[3]:>12,}{total[4]:>8,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
