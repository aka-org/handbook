#!/usr/bin/env python3
"""Checks the generated role files against a table of expected outcomes.

usage: role-tests.py [--tests FILE] [--fragment FILE] [--env FILE] [-v]

For every case in the tests file -- {"role", "tool", "input", "expect"},
`tool` Bash (input: a command), Edit / Write (input: a file path) or any
other tool's name (input: the name again; `deny` means a bare deny rule removes
the tool from the session),
`expect` one of allow, ask, deny, prompt -- it builds the role's settings
with tools/roles.py (the same function `sessions.sh` runs at every start,
from the fragment and env given; default the handbook's own fixture,
`roles/fixture/`, a made-up project) and decides the case the way Claude
Code decides a permission rule, then compares. Exit 1 when any case
differs, printing each. The default tests file is `roles/tests.json`;
A case marked `"fixture": true` depends on the fixture project's own
paths and is skipped with another fragment. `{ctx}` in an input is the env's first production kube context, `{home}`
the home directory, `{push_tool}` the configured push tool, `{launcher}` the
handbook's tools/sessions.sh, `{state}` its tools/state.sh, `{repo}` a
path inside the fixture project's repository glob.

The matching is an approximation of Claude Code's, written from its
documented behaviour (checked by the cases that pin it down):

  - deny beats ask beats allow; a command no rule matches is "prompt"
    (Claude Code asks, or decides by the permission mode);
  - a Bash command is split on unquoted `&&`, `||`, `;`, `|`, `&` and
    newlines; a rule matches one segment, whole; the command is denied when
    any segment is, asked when any is, allowed when every segment is (a
    `cd` segment counts as allowed), else prompt;
  - in a Bash rule `*` matches any characters, spaces included; a rule that
    ends in ` *` also matches the bare command;
  - an Edit / Write rule is a path pattern: `~/` is the home directory, a
    leading `//` an absolute path, `*` any characters but `/`, `**` any
    characters. A rule `Edit(...)` covers every file-writing tool, Write
    included, as in Claude Code (a `Write(...)` rule is never matched there,
    which is why the rule files carry only Edit rules); a case with tool
    Write is therefore decided by the Edit rules, and a Write rule is
    treated the same way here.
  - what it does not model: command substitution, a wrapper that strips
    (`timeout`, `nohup`) before matching, `$VAR` expansion, a Read rule.

Reads: roles/*.json, the fragment, the env. Writes: nothing.
"""
import argparse
import json
import re
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import roles  # noqa: E402

ROOT = HERE.parent


def segments(command: str) -> list[str]:
    """The command's simple commands, split on unquoted separators."""
    lex = shlex.shlex(command, posix=False, punctuation_chars="&|;\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    out, cur = [], []
    try:
        for tok in lex:
            if tok and set(tok) <= set("&|;\n"):
                if cur:
                    out.append(" ".join(cur))
                cur = []
            else:
                cur.append(tok)
    except ValueError:
        return [command.strip()]
    if cur:
        out.append(" ".join(cur))
    return out or [command.strip()]


def bash_match(pattern: str, seg: str) -> bool:
    def rx(p):
        return re.compile("".join(".*" if ch == "*" else re.escape(ch) for ch in p), re.S)
    if rx(pattern).fullmatch(seg):
        return True
    return pattern.endswith(" *") and rx(pattern[:-2]).fullmatch(seg) is not None


def path_match(pattern: str, path: str) -> bool:
    home = str(Path.home())
    if pattern.startswith("//"):
        pattern = pattern[1:]
    elif pattern.startswith("~/"):
        pattern = home + pattern[1:]
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += "(.*/)?"; i += 3
        elif pattern.startswith("**", i):
            out += ".*"; i += 2
        elif pattern[i] == "*":
            out += "[^/]*"; i += 1
        else:
            out += re.escape(pattern[i]); i += 1
    if not pattern.startswith("/"):       # a relative pattern matches at any depth
        out = "(.*/)?" + out
    return re.fullmatch(out, path) is not None


def parse(rule: str):
    m = re.fullmatch(r"(\w+)\((.*)\)", rule, re.S)
    return (m.group(1), m.group(2)) if m else (rule, None)


def decide_one(perms: dict, tool: str, text: str) -> str:
    if tool not in ("Bash", "Edit", "Write"):
        # any other tool: the case's input is the tool's name; a bare rule
        # in `deny` removes it ("deny"), otherwise nothing decides ("prompt")
        return "deny" if text in perms.get("deny", []) else "prompt"
    kinds = {"Edit": ("Edit", "Write"), "Write": ("Edit", "Write"), "Bash": ("Bash",)}[tool]
    for level in ("deny", "ask", "allow"):
        for rule in perms.get(level, []):
            t, pat = parse(rule)
            if t not in kinds or pat is None:
                continue
            if (bash_match(pat, text) if tool == "Bash" else path_match(pat, text)):
                return level
    return "prompt"


def decide(perms: dict, tool: str, text: str) -> str:
    if tool != "Bash":
        return decide_one(perms, tool, text)
    results = [decide_one(perms, "Bash", s) for s in segments(text) if not re.match(r"cd(\s|$)", s)]
    for level in ("deny", "ask"):
        if level in results:
            return level
    return "allow" if results and all(r == "allow" for r in results) else "prompt"


def lint(role: str, perms: dict) -> list[str]:
    """Allow rules Claude Code warns about at every start: a `*` (or an option)
    before the verb of git, which lets `git -c core.pager=CMD tag` through."""
    return [f"{role}: allow rule {r} lets options sit before the verb"
            for r in perms.get("allow", [])
            if re.match(r"Bash\(git\s+[-*]", r) or re.match(r"Bash\(\w+\s+\*[^)]*\s\w", r)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default=str(ROOT / "roles/tests.json"))
    ap.add_argument("--fragment", default=str(ROOT / "roles/fixture/project.json"))
    ap.add_argument("--env", default=str(ROOT / "roles/fixture/project.env"))
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    cases = json.loads(Path(a.tests).read_text())
    ctx = roles.env_lists(a.env).get("ctx", ["prod-ctx"])[0]
    sub = {"{ctx}": ctx, "{home}": str(Path.home()),
           "{push_tool}": roles.config_value("PUSH_TOOL", "~/repos/handbook/tools/ghpr"),
           "{launcher}": roles.config_value("HANDBOOK_DIR", "~/repos/handbook") + "/tools/sessions.sh",
           "{state}": roles.config_value("HANDBOOK_DIR", "~/repos/handbook") + "/tools/state.sh",
           "{repo}": str(Path.home() / "repos/demo")}
    built = {}
    bad = 0
    default = str(ROOT / "roles/fixture/project.json")
    cases = [c for c in cases if not c.get("fixture") or a.fragment == default]
    for c in cases:
        role = c["role"]
        if role not in built:
            built[role] = roles.build(role, a.fragment, a.env)["permissions"]
        text = c["input"]
        for k, v in sub.items():
            text = text.replace(k, v)
        got = decide(built[role], c.get("tool", "Bash"), text)
        ok = got == c["expect"]
        bad += not ok
        if not ok or a.v:
            print(f"{'ok  ' if ok else 'FAIL'} {role:6} {c.get('tool', 'Bash'):5} {text!r}: expected {c['expect']}, got {got}"
                  + (f"  ({c['note']})" if c.get("note") and not ok else ""))
    for role in ("worker", "ops", "driver"):
        for msg in lint(role, roles.build(role, a.fragment, a.env)["permissions"]):
            print("FAIL", msg)
            bad += 1
    print(f"{len(cases) - bad}/{len(cases)} role cases as expected")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
