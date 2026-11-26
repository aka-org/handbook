#!/usr/bin/env python3
"""Prints claude/settings.json with auto mode's environment text filled in.

usage: automode.py SETTINGS_JSON REPOS_DIR

`autoMode.environment` in the shared settings is a template: a line may hold
`{{NAME}}` placeholders. They are filled from the projects in REPOS_DIR: a
project is a main checkout (its `.git` is a directory) holding
`ops/project.env`, read as plain `KEY=value` lines (a value may be wrapped in
matching single or double quotes, `\\` escapes undone inside double ones; the file is never executed here, but
the project's scripts source it, so a value with spaces or backticks is
single-quoted). Placeholders:

  from the project's env   PROD_PROJECT, BUILD_PROJECT, SITE_HOST, CDN_HOST,
                           PROD_CONTEXT, PROD_NAMESPACE, PROD_REGION (the
                           production cluster's region) and the sentences
                           the project writes for the text: AUTOMODE_USE,
                           AUTOMODE_SERVICES, AUTOMODE_SENSITIVE,
                           AUTOMODE_IAC_INFRA, AUTOMODE_IAC_REPO;
  from the checkouts       NAMES (the projects' directory names), DIRS (their
                           paths), REPOS (`aka-org/<name>`, backticked),
                           REPOS_DIR.

With several projects a key's distinct values are joined, in project-name
order, with ", " (`; ` for the AUTOMODE_ sentences). A line naming a
placeholder no project defines is left out of the output, and said on
stderr, rather than printed with a hole in it. Everything else in the file
is printed as it is (JSON, indent 2).

Reads: the settings file, REPOS_DIR/*/ops/project.env. Writes: stdout.
"""
import json
import re
import sys
from pathlib import Path


def read_env(path: Path) -> dict:
    out = {}
    for line in path.read_text().splitlines():
        m = re.fullmatch(r"\s*([A-Z][A-Z0-9_]*)=(.*)", line)
        if not m:
            continue
        v = m.group(2).strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            q, v = v[0], v[1:-1]
            if q == '"':        # the shell's escapes inside double quotes
                v = re.sub(r"\\([\\\"`$])", r"\1", v)
        out[m.group(1)] = v
    return out


def projects(repos_dir: Path) -> list[tuple[Path, dict]]:
    found = []
    for d in sorted(repos_dir.iterdir()):
        if (d / ".git").is_dir() and (d / "ops/project.env").is_file():
            found.append((d, read_env(d / "ops/project.env")))
    return found


def values(repos_dir: Path) -> dict[str, str]:
    found = projects(repos_dir)
    keys = {k for _, env in found for k in env}
    out = {}
    for k in keys:
        vals = []
        for _, env in found:
            if env.get(k) and env[k] not in vals:
                vals.append(env[k])
        out[k] = ("; " if k.startswith("AUTOMODE_") else ", ").join(vals)
    out["NAMES"] = ", ".join(d.name for d, _ in found)
    out["DIRS"] = ", ".join(str(d) for d, _ in found)
    out["REPOS"] = ", ".join(f"`aka-org/{d.name}`" for d, _ in found)
    out["REPOS_DIR"] = str(repos_dir)
    return {k: v for k, v in out.items() if v}


def render(settings: dict, vals: dict[str, str]) -> dict:
    kept = []
    for line in settings.get("autoMode", {}).get("environment", []):
        missing = [n for n in re.findall(r"\{\{(\w+)\}\}", line) if n not in vals]
        if missing:
            print(f"automode: dropped a line naming {', '.join(missing)}: {line[:60]}...", file=sys.stderr)
            continue
        kept.append(re.sub(r"\{\{(\w+)\}\}", lambda m: vals[m.group(1)], line))
    if "autoMode" in settings:
        settings["autoMode"]["environment"] = kept
    return settings


if __name__ == "__main__":
    shared, repos = Path(sys.argv[1]), Path(sys.argv[2])
    json.dump(render(json.loads(shared.read_text()), values(repos)), sys.stdout, indent=2)
    print()
