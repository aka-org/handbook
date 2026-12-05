#!/usr/bin/env python3
"""Checks tools/bg-check.py and that every role's settings carry it."""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = [
    ("~/repos/handbook/tools/pr-watch.sh 23 &", 2),
    ("~/repos/handbook/tools/pr-watch.sh 23 -R aka-org/handbook &", 2),
    ("tools/pr-watch.sh 23 & echo started", 2),
    ("cd x && ~/repos/handbook/tools/state.sh watch &", 2),
    ("~/repos/handbook/tools/state.sh wait pr-merged '#5' &", 2),
    ("nohup ~/repos/handbook/tools/state.sh watch blocked-command > /tmp/w 2>&1 &", 2),
    ("~/repos/handbook/tools/pr-watch.sh 23", 0),
    ("~/repos/handbook/tools/wait.sh job sync-1 &", 2),
    ("~/repos/handbook/tools/wait.sh pr -R a/b 23 --until merged", 0),
    ("~/repos/handbook/tools/state.sh watch 2>&1", 0),
    ("~/repos/handbook/tools/state.sh watch clash && echo done", 0),
    ("sleep 5 & ls", 0),
    ("echo 'pr-watch.sh 23 &'", 0),
    ("echo \"document pr-watch.sh & friends\"", 0),
    ("~/repos/handbook/tools/state.sh event note x &", 0),
]
fails = 0
for cmd, want in CASES:
    r = subprocess.run([sys.executable, str(HERE / "bg-check.py")], input=json.dumps({"tool_input": {"command": cmd}}),
                       capture_output=True, text=True)
    good = r.returncode == want and (want == 0 or "run_in_background" in r.stderr)
    fails += not good
    print(("ok   " if good else "FAIL "), f"exit {r.returncode} (want {want}): {cmd}")
for role in ("worker", "ops", "driver"):
    s = json.loads(subprocess.run([sys.executable, str(HERE / "roles.py"), role], capture_output=True, text=True).stdout)
    cmds = [h["command"] for g in s.get("hooks", {}).get("PreToolUse", []) if g.get("matcher") == "Bash" for h in g["hooks"]]
    good = any("bg-check.py" in c for c in cmds)
    fails += not good
    print(("ok   " if good else "FAIL "), f"the {role} role runs the check before every Bash call")
print(f"failures: {fails}")
sys.exit(1 if fails else 0)
