#!/usr/bin/env python3
"""What the sessions of a project wait on the owner for, in one list.

usage: waiting.py <project dir>

<project dir> is the project's main checkout or any worktree of it; the
status files are read from the main checkout's `notes/status/*.md`
(sessions.md, "Briefs and status files"). For each session whose "## Waiting
on the user" section holds something (anything but empty, `-`, `none` or
`(none ...)` bullets), prints one block:

    == <name> -- file updated <Athens time> (<age> ago)
    <the section's lines>

then one line naming the sessions with nothing waiting. Sessions are ordered
by the file's age, the oldest first: the item waiting longest comes first.
The age is the file's modification time, not the "Updated" line a session
writes, so a status file left untouched shows how long ago anyone looked.

A closed session (the file's first line ends in `-- closed`) that still has a
worktree (`<repo>-<name>`, beside the main checkout, from `git worktree
list`) is flagged under "Closed, worktree remains": its work is done, so
the worktree is to be removed once its branch has shipped (git.md,
"Branches and worktrees"). A closed session's own waiting section is not
listed: a closed session never runs again, so what it left there is either
done or was carried into the driver's notes when it closed. Its name is
listed on one line, "Closed, still saying something waits", so a status
file whose waiting section was never cleared is seen and can be cleaned up.

Reads: notes/status/*.md, `git worktree list`. Writes: nothing.
"""
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

NONE = re.compile(r"^\s*(?:[-*]\s*)?\(?(?:none|nothing|-|n/a)\b.*$", re.I)


def main_checkout(d: str) -> Path:
    out = subprocess.run(["git", "-C", d, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"{d}: not in a git repository")
    return Path(out.stdout.strip()).parent


def section(text: str) -> list[str]:
    """The lines of "## Waiting on the user" up to the next heading, without
    the blank ones; empty when the section says nothing waits."""
    m = re.search(r"^##\s+Waiting on the user\s*$", text, re.M | re.I)
    if not m:
        return []
    body = re.split(r"^#{1,6}\s", text[m.end():], maxsplit=1, flags=re.M)[0]
    lines = [ln.rstrip() for ln in body.splitlines() if ln.strip()]
    lines = [ln for ln in lines if not ln.lstrip().startswith("<!--")]
    return [] if all(NONE.match(ln) for ln in lines) else lines


def age(seconds: float) -> str:
    for unit, n in (("d", 86400), ("h", 3600), ("min", 60)):
        if seconds >= n:
            return f"{int(seconds // n)} {unit}"
    return "under a minute"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.split("\n\n")[0], file=sys.stderr)
        return 2
    main_dir = main_checkout(argv[0])
    files = sorted((main_dir / "notes/status").glob("*.md"), key=lambda p: p.stat().st_mtime)
    worktrees = subprocess.run(["git", "-C", str(main_dir), "worktree", "list", "--porcelain"],
                               capture_output=True, text=True).stdout
    trees = {Path(ln.split(" ", 1)[1]).name for ln in worktrees.splitlines() if ln.startswith("worktree ")}
    now, idle, leftovers, stale, waiting = time.time(), [], [], [], 0
    for f in files:
        name, text = f.stem, f.read_text()
        closed = bool(re.search(r"--\s*closed\s*$", text.splitlines()[0] if text else ""))
        if closed and f"{main_dir.name}-{name}" in trees:
            leftovers.append(f"{name}: closed, worktree ../{main_dir.name}-{name} remains")
        lines = section(text)
        if closed:
            if lines:
                stale.append(name)
            continue
        if not lines:
            idle.append(name)
            continue
        waiting += 1
        when = datetime.fromtimestamp(f.stat().st_mtime, ZoneInfo("Europe/Athens")).strftime("%F %R %Z")
        print(f"== {name} -- file updated {when} ({age(now - f.stat().st_mtime)} ago)")
        print("\n".join(lines) + "\n")
    if not waiting:
        print("no open session has anything waiting")
    if idle:
        print("Nothing waiting: " + ", ".join(idle))
    if stale:
        print("Closed, still saying something waits (not listed): " + ", ".join(stale))
    if leftovers:
        print("\nClosed, worktree remains:\n" + "\n".join(f"- {x}" for x in leftovers))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
