#!/usr/bin/env python3
"""What changed for the driver since the last tick, at most five lines.

usage: driver-tick.py [PROJECT_DIR]     (default $CLAUDE_PROJECT_DIR, else .)

The wake prompt of the driver's keep-alive (tools/keepalive.py) carries this
output, so the cheap call that keeps the cache warm also tells the driver
what it would have to read anyway. Silent (no output) when nothing is new.
Each source gives a set of keys; a key not seen at the last tick is printed
once:

  event      a new line of the shared event log (any kind)
  waiting    a session's "Waiting on the user" item added (tools/waiting.py);
             one cleared is named as "answered"
  fresh      a session whose context (tools/usage.sh) is past its handoff
             line: its brief's `Handoff: <N>k`, default 150 thousand tokens
             (keepalive.handoff_k); $FRESH_HANDOFF_K sets one line for all
  pr         an open pull request older than a day, waiting on the owner
             (`gh pr list`)
  worktree   a closed session's worktree left behind (waiting.py)
  slot       the heavy slot held for over two hours (state.sh slot who)
  no watch   a session whose status file says `Waits on: <a job, CI, a
             build or a deploy>` while its claude process has no background
             task (keepalive.has_watch): nothing would wake it when the
             thing ends, and its cache lapses unwatched
  checks     a new line of the local scheduled-checks log
             (<STATE_DIR>/<project>/checks.log); no production call is made

State: <STATE_DIR>/<project>/coord/tick.json (the keys seen, the event
count). Reads the sources above; writes only that file.
"""
import json, os, re, subprocess, sys, time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import keepalive  # noqa: E402

HERE = Path(__file__).resolve().parent
FRESH_K = int(os.environ.get("FRESH_HANDOFF_K") or 0)  # 0: each session's own line
MAX_LINES = 5


def run(*cmd, cwd=None) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=cwd).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def main() -> None:
    proj = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("CLAUDE_PROJECT_DIR", ".")).resolve()
    st = Path(os.path.expanduser(os.environ.get("STATE_DIR", "~/.local/state"))) / proj.name
    sf = st / "coord" / "tick.json"
    try:
        old = json.loads(sf.read_text())
    except (OSError, ValueError):
        old = {}
    new_state = {}
    lines = []

    log = st / "coord" / "events.log"
    ev = log.read_text().splitlines() if log.exists() else []
    seen = old.get("events", len(ev))          # the first tick reports nothing old
    lines += [f"event: {l}" for l in ev[seen:]]
    new_state["events"] = len(ev)

    out = run(sys.executable, str(HERE / "waiting.py"), str(proj))
    waiting = set(re.findall(r"^== (\S+)", out, re.M))
    left = set(re.findall(r"^\s*[-*]?\s*(\S+).*$", out.split("Closed, worktree remains", 1)[1], re.M)) if "Closed, worktree remains" in out else set()
    for key, label in (("waiting", "waiting on you"), ("worktree", "worktree left")):
        cur = waiting if key == "waiting" else left
        prev = set(old.get(key, cur))
        lines += [f"{label}: {k}" for k in sorted(cur - prev)]
        if key == "waiting":
            lines += [f"answered: {k}" for k in sorted(prev - cur)]
        new_state[key] = sorted(cur)

    fresh, line_k = set(), {}
    for l in run(str(HERE / "usage.sh")).splitlines():
        m = re.match(r"^(\S+)\s+(\d+)k\b", l)
        if not m or m.group(1) == "SESSION":
            continue
        line_k[m.group(1)] = FRESH_K or keepalive.handoff_k(proj, m.group(1))
        if int(m.group(2)) >= line_k[m.group(1)]:
            fresh.add(m.group(1))
    lines += [f"past {line_k[k]}k: {k}" for k in sorted(fresh - set(old.get("fresh", fresh)))]
    new_state["fresh"] = sorted(fresh)

    prs = set()
    try:
        for p in json.loads(run("gh", "pr", "list", "--state", "open", "--json", "number,title,createdAt", cwd=str(proj)) or "[]"):
            age = time.time() - datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00")).timestamp()
            if age > 86400:
                prs.add(f"#{p['number']} {p['title'][:50]}")
    except (ValueError, KeyError):
        pass
    lines += [f"PR open over a day: {k}" for k in sorted(prs - set(old.get("pr", prs)))]
    new_state["pr"] = sorted(prs)

    who = run(str(HERE / "state.sh"), "-p", proj.name, "slot", "who", "heavy").strip()
    m = re.search(r"since (\d{4}-\d\d-\d\d \d\d:\d\d)", who)
    held = bool(m) and time.time() - datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").timestamp() > 7200
    if held and not old.get("slot"):
        lines.append(f"slot: {who}")
    new_state["slot"] = held

    # a session that waits on a job or CI with no background task running
    nowatch = set()
    live = {a.get("name"): a for a in keepalive.agent_entries() or []}
    for f in sorted((proj / "notes" / "status").glob("*.md")):
        text = f.read_text(errors="replace")
        m = re.search(r"^Waits on:\s*(.*)$", text, re.M)
        if m and re.search(r"\b(job|ci|build|deploy|cronjob)\b", m.group(1), re.I) \
                and f.stem in live and not keepalive.has_watch(live[f.stem]):
            nowatch.add(f"{f.stem} waits on {m.group(1).strip()[:60]}")
    lines += [f"no watch: {k}" for k in sorted(nowatch - set(old.get("nowatch", nowatch)))]
    new_state["nowatch"] = sorted(nowatch)

    ck = st / "checks.log"
    last = ck.read_text().splitlines()[-1] if ck.exists() and ck.read_text().strip() else ""
    if last and last != old.get("checks", last):
        lines.append(f"checks: {last}")
    new_state["checks"] = last

    sf.parent.mkdir(parents=True, exist_ok=True)
    sf.write_text(json.dumps(new_state))
    for l in lines[:MAX_LINES]:
        print(l[:160])
    if len(lines) > MAX_LINES:
        print(f"... and {len(lines) - MAX_LINES} more")


if __name__ == "__main__":
    main()
