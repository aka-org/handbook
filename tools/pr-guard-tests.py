#!/usr/bin/env python3
"""Tests for pr-guard.py.

usage: pr-guard-tests.py      exit 1 on any failure. Uses temporary files and a
stand-in `gh` only; reads nothing from GitHub.
"""
import importlib.util, json, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pr_guard", HERE / "pr-guard.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)


def context(out):
    return ((out or {}).get("hookSpecificOutput") or {}).get("additionalContext", "")


# ---- opened: the PostToolUse hook -----------------------------------------
ghpr = {"tool_name": "Bash", "tool_input": {"command": "~/repos/handbook/tools/ghpr open . --title 'x: y'"},
        "tool_response": {"stdout": "To github.com:aka-org/handbook.git\nhttps://github.com/aka-org/handbook/pull/31\n"
                                    "review requested from someone", "stderr": ""}}
out = g.on_opened(ghpr)
check("opened: ghpr open with a URL names the watch for it",
      "pr-watch.sh -R aka-org/handbook 31" in context(out) and "background" in context(out))
check("opened: the output is a PostToolUse context",
      (out or {}).get("hookSpecificOutput", {}).get("hookEventName") == "PostToolUse")
create = {"tool_name": "Bash", "tool_input": {"command": "gh pr create --fill"},
          "tool_response": {"stdout": "https://github.com/aka-org/pokechamps/pull/150\n"}}
check("opened: gh pr create too", "-R aka-org/pokechamps 150" in context(g.on_opened(create)))
already = dict(ghpr, tool_response={"stdout": "already open: https://github.com/aka-org/handbook/pull/31\n"})
check("opened: an already-open pull request too", "31" in context(g.on_opened(already)))
check("opened: a command that opens nothing adds nothing",
      g.on_opened(dict(ghpr, tool_input={"command": "gh pr view 31 --json url"})) is None)
check("opened: ghpr that failed (no URL) adds nothing",
      g.on_opened(dict(ghpr, tool_response={"stdout": "", "stderr": "uncommitted changes"})) is None)
check("opened: ghpr checks is not an open", g.on_opened(dict(ghpr, tool_input={"command": "ghpr checks ."})) is None)
check("opened: another tool adds nothing", g.on_opened(dict(ghpr, tool_name="Read")) is None)

# ---- the process tree -------------------------------------------------------
wrapper = ("/bin/bash -c source /home/u/.claude/shell-snapshots/snapshot-bash-1-a.sh 2>/dev/null || true && "
           "{ 'eval' '~/repos/handbook/tools/pr-watch.sh -R aka-org/handbook 31' ; }")
table = {1: (0, "/sbin/init"), 100: (1, "claude --settings r.json -n W-x --session-id abc go"),
         101: (100, wrapper), 102: (101, "/bin/bash /home/u/repos/handbook/tools/pr-watch.sh -R aka-org/handbook 31"),
         103: (102, "sleep 60"), 110: (100, "/bin/sh -c python3 pr-guard.py stop"), 111: (110, "python3 pr-guard.py stop"),
         200: (1, "claude -n other"), 201: (200, "bash pr-watch.sh -i 30 77")}
check("claude_pid: the nearest claude ancestor of the hook", g.claude_pid(table, 111) == 100)
check("claude_pid: none outside a session", g.claude_pid({5: (1, "bash"), 1: (0, "init")}, 5) is None)
running = g.watched(g.descendants(table, 100))
check("watched: the session's own watch, with its repository", running == {("aka-org/handbook", 31)})
check("watched: another session's watch is not this one's", g.watched(g.descendants(table, 200)) == {(None, 77)})
check("has_watch: a watch without -R counts by number", g.has_watch("aka-org/x", 77, {(None, 77)}))
check("has_watch: the same number in another repository does not", not g.has_watch("aka-org/x", 31, running))
check("session_name: the claude process's -n", g.session_name(table[100][1]) == "W-x")

# ---- the status file and the worktrees --------------------------------------
status = ("# Status: W-x\n\nBrief: notes/next_agent_brief_W-x.md · worktrees: ../handbook-W-x, ../pokechamps-extra"
          " · branch: W-x\nUpdated: 2026-01-01 10:00 EET\n\nWaits on: the owner's merge of handbook #31\n")
check("handed_on: a wait on the owner names no hand-off", g.handed_on(status) == set())
check("handed_on: none without the line", g.handed_on("# Status: x\n") == set())
for line, want in (("Waits on: handed to ops: #31", {31}), ("Waits on: restart; the merge of #31 and #32", {31, 32}),
                   ("Waits on: handoff of #31", {31}), ("Waits on: /steward watches #31", {31}), ("Waits on: the owner's apply of #31", set())):
    check(f"handed_on: {line!r}", g.handed_on("# Status: x\n" + line + "\n") == want)
with tempfile.TemporaryDirectory() as tmp:
    repos = Path(tmp)
    for d in ("handbook-W-x", "pokechamps-extra", "gcp-infra-W-x"):
        (repos / d).mkdir()
        (repos / d / ".git").write_text("gitdir: elsewhere\n")
    (repos / "handbook").mkdir(); (repos / "handbook" / ".git").mkdir()
    (repos / "other-W-xy").mkdir(); (repos / "other-W-xy" / ".git").write_text("gitdir: x\n")
    found = sorted(p.name for p in g.worktrees("W-x", status, repos))
    check("worktrees: those the status file names and <repo>-<name>, not a main checkout or a longer name",
          found == ["gcp-infra-W-x", "handbook-W-x", "pokechamps-extra"])

    # open_prs against a real git worktree and a stand-in gh
    main = repos / "proj"
    subprocess.run(["git", "init", "-q", "-b", "main", str(main)], check=True)
    subprocess.run(["git", "-C", str(main), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q",
                    "--allow-empty", "-m", "x"], check=True)
    subprocess.run(["git", "-C", str(main), "worktree", "add", "-q", "-b", "W-y", str(repos / "proj-W-y")], check=True)
    bindir = repos / "bin"; bindir.mkdir()
    (bindir / "gh").write_text('#!/bin/bash\necho "$*" >> "$GH_LOG"\n'
                               '[ "$4" = W-y ] && echo \'[{"url":"https://github.com/aka-org/proj/pull/9"}]\' || echo "[]"\n')
    (bindir / "gh").chmod(0o755)
    os.environ["PATH"] = f"{bindir}:{os.environ['PATH']}"
    os.environ["GH_LOG"] = str(repos / "gh.log")
    check("open_prs: the worktree's branch, asked of gh", g.open_prs(repos / "proj-W-y") == [("aka-org/proj", 9)])
    check("open_prs: gh asked by --head and --state open", "--head W-y --state open" in (repos / "gh.log").read_text())
    check("open_prs: a checkout on main has none", g.open_prs(main) == [])

# ---- stop and start ----------------------------------------------------------
def state(prs, running, handed):
    return lambda data: (prs, running, handed)


pr = [("aka-org/handbook", 31)]
out = g.on_stop({}, state(pr, set(), set()))
check("stop: an open pull request with no watch refuses the stop",
      (out or {}).get("decision") == "block" and "pr-watch.sh -R aka-org/handbook 31" in out.get("reason", ""))
check("stop: its own watch running lets it stop", g.on_stop({}, state(pr, {("aka-org/handbook", 31)}, set())) is None)
check("stop: a recorded hand-off lets it go", g.on_stop({}, state(pr, set(), {31})) is None)
check("stop: the refusal leads with 'start the watch again' and says the Waits on: line is for a restart",
      out["reason"].startswith("Start the watch again") and "restart or a hand-off" in out["reason"])
check("stop: refuses once: a stop after the refusal goes through",
      g.on_stop({"stop_hook_active": True}, state(pr, set(), set())) is None)
check("stop: no open pull request, no refusal", g.on_stop({}, state([], set(), set())) is None)
out = g.on_start({}, state(pr + [("aka-org/pokechamps", 150)], {("aka-org/pokechamps", 150)}, {31}))
check("start: names each open pull request without a watch, handed on or not",
      "-R aka-org/handbook 31" in context(out) and "150" not in context(out))
check("start: nothing open, nothing added", g.on_start({}, state([], set(), set())) is None)

# ---- the hook end to end ------------------------------------------------------
r = subprocess.run([sys.executable, str(HERE / "pr-guard.py"), "opened"], input=json.dumps(ghpr),
                   capture_output=True, text=True)
check("hook: `opened` prints the JSON on stdout, exit 0",
      r.returncode == 0 and "pr-watch.sh -R aka-org/handbook 31" in context(json.loads(r.stdout or "{}")))
r = subprocess.run([sys.executable, str(HERE / "pr-guard.py"), "stop"], input="not json", capture_output=True, text=True)
check("hook: unreadable input lets the stop through", r.returncode == 0 and r.stdout == "")

print("all ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
