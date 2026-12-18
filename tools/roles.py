#!/usr/bin/env python3
"""Builds a session's settings file (permission rules, hooks) for one role.

usage: roles.py ROLE [--project-fragment FILE] [--env FILE] [--compact]

Writes the merged JSON to stdout, for `claude --settings`. It reads:

  roles/<ROLE>.json   the handbook's base for the role: "$comment", literal
                      rules under "permissions" (deny / ask / allow), and
                      "expand", rule templates per list.
  roles/common.json   {"lists": {name: [values]}, "permissions": {...},
                      "expand": {...}}: values every project shares (the
                      wrapper commands a rule must also catch, the kubectl
                      verbs that write, edited file types); its rules join
                      every role's.
  FRAGMENT            the project's own part: {"lists": {...}, "permissions":
                      {...}}. Its lists add to common's (same name,
                      concatenated); its literal rules join the base's.
  Any other top-level key of roles/<ROLE>.json or common.json (`hooks`,
  `disableClaudeAiConnectors`) is written to the settings file as it is; the
  `hooks` of common and the role join per event. A bare tool name in
  `permissions.deny` (`Artifact`) removes that tool's definition from the
  session's context, which is how a role drops the tools it never uses.

  ENV                 a project env file (KEY=value lines); PROD_CONTEXT
                      (space-separated kube contexts) becomes the list "ctx".

A template is a rule string with {name} placeholders; it expands to one rule
per combination of the values of the lists it names (all combinations when
it names several). A template naming a list that is empty yields no rules,
so a project without a fragment still gets every literal rule and every
template that needs nothing from the project. The result is sorted without
duplicates per list. Lists used by the templates: wrapper, verb, ext
(common); path (code directories whose scripts run as `dir/x --apply`),
ctx (production kube contexts), home (the user's home directory), git
(the forms of the git command a rule must cover: `git`, `git -C DIR`,
`git -c KEY=VAL`), prot / writer / protected_file (the owner's own settings
files no role may write, and the shell verbs that write), push_tool (PUSH_TOOL from the workstation
config, the one command ops may run to push), launcher (the handbook's
tools/sessions.sh, under HANDBOOK_DIR from the workstation config, as `~/...`
and as the absolute path: the driver may run it to start, stop and list sessions), state (the
handbook's tools/state.sh, the same two forms: every role records and reads the
shared state without a prompt), cleanup (tools/cleanup.sh: one asked command that removes a worktree and its branches), prwatch
(tools/pr-watch.sh, the same two forms: its `--once` status read needs no
prompt), slot_job (a project's own checked-in heavy jobs,
repository-relative, that a role may run through `state.sh slot run heavy --`
without a prompt: each is reviewed once in its pull request), repo (the project's repository glob in
absolute-path rules), edit_path (the project's directories a role may not
edit); edit_path also has the files every project shares. edit_file is
derived: the edit_path entries with no `/` (a bare file name such as
`CLAUDE.md`), the only ones a rule may match at any depth (`**/`); a
directory entry such as `research/**` matched at any depth would also
block `notes/research/`.
"""
import argparse, itertools, json, os, re, sys
from pathlib import Path

ROLES = Path(__file__).resolve().parent.parent / "roles"


def load(path):
    return json.loads(Path(path).read_text())


def env_lists(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        m = re.fullmatch(r"\s*PROD_CONTEXT=(.*)", line)
        if m:
            out["ctx"] = m.group(1).strip().strip("\"'").split()
    return out


def config_value(key, default):
    """A raw value (no expansion) from the workstation config, else the default."""
    path = Path(os.environ.get("AKA_CONFIG") or Path.home() / ".config/aka-org/config.env")
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip() or default
    return default


def build(role, fragment=None, env=None):
    base = load(ROLES / f"{role}.json")
    common = load(ROLES / "common.json")
    # roles/common.json's own "permissions" and "expand" apply to every role.
    for part in ("permissions", "expand"):
        for k, rules in common.get(part, {}).items():
            base.setdefault(part, {}).setdefault(k, [])
            base[part][k] = list(base[part][k]) + list(rules)
    home = str(Path.home())
    hb = config_value("HANDBOOK_DIR", "~/repos/handbook")
    def tool(name):
        return sorted({hb + "/tools/" + name, hb.replace("~", home, 1).replace("$HOME", home, 1) + "/tools/" + name})
    lists = {"push_tool": [config_value("PUSH_TOOL", "~/repos/handbook/tools/ghpr")], "home": [home],
             "launcher": tool("sessions.sh"), "state": tool("state.sh"),
             "cleanup": tool("cleanup.sh"), "prwatch": tool("pr-watch.sh")}
    sources = [common.get("lists", {})]
    frag = load(fragment) if fragment and Path(fragment).exists() else {}
    sources.append(frag.get("lists", {}))
    if env and Path(env).exists():
        sources.append(env_lists(env))
    for src in sources:
        for name, values in src.items():
            lists.setdefault(name, []).extend(values)
    lists["edit_file"] = [p for p in lists.get("edit_path", []) if "/" not in p]
    perms = {}
    for k in {*base.get("permissions", {}), *frag.get("permissions", {}), *base.get("expand", {})}:
        rules = list(base.get("permissions", {}).get(k, [])) + list(frag.get("permissions", {}).get(k, []))
        for tpl in base.get("expand", {}).get(k, []):
            names = sorted(set(re.findall(r"\{(\w+)\}", tpl)))
            for combo in itertools.product(*(lists.get(n, []) for n in names)):
                rule = tpl.format(**dict(zip(names, combo)))
                # a list value may itself name {home}
                rules.append(rule.replace("{home}", home))
        perms[k] = sorted(set(rules))
    out = {"$comment": base["$comment"], "permissions": {k: perms[k] for k in sorted(perms) if perms[k]}}
    # Top-level settings keys the role or common file carries (hooks,
    # disableClaudeAiConnectors, ...) pass through; the hooks of both join.
    for src in (common, base):
        for k, v in src.items():
            if k in ("$comment", "lists", "permissions", "expand"):
                continue
            if k == "hooks":
                for event, groups in v.items():
                    out.setdefault("hooks", {}).setdefault(event, []).extend(groups)
            else:
                out[k] = v
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("role", choices=["worker", "ops", "driver"])
    ap.add_argument("--project-fragment")
    ap.add_argument("--env")
    a = ap.parse_args()
    json.dump(build(a.role, a.project_fragment, a.env), sys.stdout, indent=2)
    print()
