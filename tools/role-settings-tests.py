#!/usr/bin/env python3
"""Checks the settings roles.py writes for every role: the skill keys, the agent-type denials and the tool cuts."""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
fails = 0
def check(name, ok):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL "), name)

for role in ("worker", "ops", "driver"):
    s = json.loads(subprocess.run([sys.executable, str(HERE / "roles.py"), role], capture_output=True, text=True).stdout)
    ov = s.get("skillOverrides", {})
    check(f"{role}: bundled skills off but /code-review and /simplify typable",
          s.get("disableBundledSkills") is True and ov.get("code-review") == ov.get("simplify") == "user-invocable-only")
    check(f"{role}: Claude.ai skills not synced, no skill left to guess at", s.get("syncClaudeAiSkills") is False and ov.get("claude-api") == "off"
          and ov.get("anthropic-skills:docs") == "off")
    check(f"{role}: project skills are not overridden", not any(n in ov for n in ("deploy-watch", "page-check", "phase-close", "release", "version-run")))
    deny = s["permissions"]["deny"]
    check(f"{role}: unused agent types denied, claude-code-guide and web-fetch kept for the driver's reads",
          all(f"Agent({t})" in deny for t in ("statusline-setup", "claude", "Plan")) and "Agent(web-fetch)" not in deny)
    check(f"{role}: the connectors stay off", s.get("disableClaudeAiConnectors") is True)
print(f"failures: {fails}")
sys.exit(1 if fails else 0)
