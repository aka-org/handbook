#!/usr/bin/env python3
"""tools/gain.py: what the handbook's practice costs and saves, per week.

usage: gain.py PROJECT [--week FROM] [--repo OWNER/NAME] [--notes DIR...]

PROJECT is the project's main checkout (a path). Prints, for the baseline
week and the first measured week (or the one week starting FROM, a date),
three figures:

  tokens per merged PR   the weighted tokens of every session's responses in
                         the week (tools/usage-sessions.py's read_responses;
                         weights: fresh input 1, cache write 2, cache read
                         0.1, output 5, relative to one fresh input token: an
                         ASSUMPTION, the plan's real accounting is not known)
                         divided by the pull requests merged in the week
                         (`gh pr list --state merged`, by merge time)
  rework                 pull requests closed unmerged in the week, plus
                         follow-ups (below)
  owner-run commands     items under "Waiting on the user/owner" in the
                         status files whose "Updated:" time is in the week
                         that hold a backticked command. Only the status
                         files that still exist are read (the current ones
                         in PROJECT/notes/status and any --notes DIR, e.g.
                         the archive), so an older week is a lower bound.

Weeks are 7 local days from midnight, the first at 2026-11-20 (baseline) and
2026-11-27 (first measured). Reads: the transcripts, `gh`, the status files.
Writes: nothing.
"""
import argparse
import glob
import importlib.util
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
WEEKS = (("baseline", "2026-11-20"), ("first measured", "2026-11-27"))
WEIGHTS = (1.0, 2.0, 0.1, 5.0)   # fresh input, cache write, cache read, output
UPDATED = re.compile(r"^Updated:\s*(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?", re.M)
WAIT_HEAD = re.compile(r"^#+\s*Waiting on the (?:user|owner)", re.I | re.M)
COMMAND = re.compile(r"`[^`]+`")


def load_usage():
    spec = importlib.util.spec_from_file_location("usage_sessions", os.path.join(HERE, "usage-sessions.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def local_midnight(day: str) -> datetime:
    return datetime.fromisoformat(day).astimezone()


def transcripts(project: str) -> list:
    key = re.sub(r"[/.]", "-", os.path.abspath(project))
    base = os.path.expanduser(f"~/.claude/projects/{key}")
    return sorted(glob.glob(base + "/*.jsonl") + glob.glob(base + "-*/*.jsonl"))


def tokens(project: str, since: datetime, until: datetime) -> float:
    mod = load_usage()
    total = 0.0
    for path in transcripts(project):
        for vals in mod.read_responses(path, since, until).values():
            total += sum(w * v for w, v in zip(WEIGHTS, vals))
    return total


def pull_requests(repo: str) -> list:
    out = subprocess.run(["gh", "pr", "list", "-R", repo, "--state", "all", "--limit", "500", "--json",
                          "number,title,state,mergedAt,closedAt,files"], capture_output=True, text=True, check=True).stdout
    import json
    return json.loads(out)


def when(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None


def rework(prs: list, since: datetime, until: datetime):
    closed = [p for p in prs if p["state"] == "CLOSED" and not p["mergedAt"] and since <= when(p["closedAt"]) < until]
    rel = [(when(p["mergedAt"]), {f["path"] for f in p["files"]}) for p in prs
           if p["mergedAt"] and p["title"].startswith("Release")]
    near = [p for p in prs if p["mergedAt"] and not p["title"].startswith("Release") and since <= when(p["mergedAt"]) < until]
    any_ = [p for p in near if any(timedelta(0) < when(p["mergedAt"]) - r <= timedelta(hours=24) for r, _ in rel)]
    follow = [p for p in any_ if any(timedelta(0) < when(p["mergedAt"]) - r <= timedelta(hours=24)
                                     and {f["path"] for f in p["files"]} & fs for r, fs in rel)]
    return closed, follow, any_


def owner_commands(dirs: list, since: datetime, until: datetime) -> list:
    found = []
    for d in dirs:
        for path in sorted(glob.glob(os.path.join(d, "*status*.md")) + glob.glob(os.path.join(d, "status", "*.md"))):
            text = open(path).read()
            m = UPDATED.search(text)
            if not m:
                continue
            stamp = local_midnight(m.group(1))
            if m.group(2):
                stamp = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}").astimezone()
            if not since <= stamp < until:
                continue
            head = WAIT_HEAD.search(text)
            if not head:
                continue
            block = re.split(r"^#+ ", text[head.end():], maxsplit=1, flags=re.M)[0]
            for line in block.splitlines():
                if line.lstrip().startswith(("-", "*")) and COMMAND.search(line):
                    found.append((os.path.basename(path), line.strip()))
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("project")
    ap.add_argument("--week", metavar="FROM", help="one week starting at this date, instead of the two")
    ap.add_argument("--repo", help="OWNER/NAME on GitHub (default: from the checkout's origin)")
    ap.add_argument("--notes", nargs="*", default=[], help="more directories of status files (e.g. the archive)")
    a = ap.parse_args()
    project = os.path.abspath(a.project)
    repo = a.repo or subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"],
                                    cwd=project, capture_output=True, text=True, check=True).stdout.strip()
    prs = pull_requests(repo)
    dirs = [os.path.join(project, "notes")] + a.notes
    weeks = [("week", a.week)] if a.week else list(WEEKS)
    for name, day in weeks:
        since = local_midnight(day)
        until = since + timedelta(days=7)
        merged = [p for p in prs if p["mergedAt"] and since <= when(p["mergedAt"]) < until]
        tok = tokens(project, since, until)
        closed, follow, any_ = rework(prs, since, until)
        cmds = owner_commands(dirs, since, until)
        print(f"{name}: {since:%Y-%m-%d} to {(until - timedelta(days=1)):%Y-%m-%d}")
        print(f"  merged PRs: {len(merged)}; weighted tokens: {tok / 1e6:.1f}M"
              + (f"; per merged PR: {tok / len(merged) / 1e6:.2f}M" if merged else ""))
        print(f"  rework: {len(closed)} closed unmerged, {len(follow)} follow-ups (same file as the Release, within 24 h; any PR within 24 h: {len(any_)})"
              f" (#{', #'.join(str(p['number']) for p in closed + follow) or '-'})")
        print(f"  owner-run commands: {len(cmds)} in {len({c[0] for c in cmds})} status files (a lower bound)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
