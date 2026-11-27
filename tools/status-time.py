#!/usr/bin/env python3
"""Checks the "Updated:" line of a session's status file against the clock.

Run by Claude Code after every Edit or Write (a PostToolUse hook of the
user-level settings, `claude/settings.json`). It acts only when the edited
file is a status file, `notes/status/<name>.md`, and says nothing otherwise.
A status file's time is written for the owner and must be read from the
clock, never typed (sessions.md, "Briefs and status files"): typed times
drift by tens of minutes and lose their zone.

The line it reads is the first `Updated: YYYY-MM-DD HH:MM ZONE ...`; what
follows the zone (a note such as "-- closed: ...") is ignored. It reports,
with exit 2 so the session reads the message on stderr, when:

- there is no Updated line, or its time doesn't parse;
- the zone is missing or isn't the workstation's local zone (`date +%Z`,
  Athens time on this workstation; a "UTC" stamp is reported too);
- the time is more than TOLERANCE_MIN minutes away from now, either way:
  a step finished and written up after a long run is updated at the
  write-up, so a stale stamp means the line wasn't touched.

The message gives the clock's value and the command to read it. The hook
never edits the file: the session fixes the line itself, so its own view of
the file stays the file's content.

Input (stdin): the hook's JSON, `tool_name` and `tool_input.file_path`.
Reads the edited file. Writes nothing.
"""
import json
import re
import sys
from datetime import datetime

TOLERANCE_MIN = 15  # stated definition: a step's write-up lands within minutes of its end
STAMP = re.compile(r"^Updated:\s*(\d{4}-\d{2}-\d{2})[ T](\d{1,2}:\d{2})(?:\s+([A-Z][A-Z0-9+-]{1,5}))?", re.M)
STATUS_PATH = re.compile(r"/notes/status/[^/]+\.md$")


def problem(text: str, now: datetime) -> str | None:
    """What is wrong with the Updated line of `text` at `now` (a local,
    zone-aware time), or None when it is right."""
    zone = now.strftime("%Z")
    m = STAMP.search(text)
    if not m:
        return "it has no `Updated: YYYY-MM-DD HH:MM ZONE` line"
    try:
        when = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M")
    except ValueError:
        return f"its Updated time `{m.group(1)} {m.group(2)}` doesn't parse"
    if m.group(3) != zone:
        found = m.group(3) or "no zone"
        return f"its Updated line has {found}; times for the owner are local time with its zone ({zone})"
    off = abs((now.replace(tzinfo=None) - when).total_seconds()) / 60
    if off > TOLERANCE_MIN:
        return f"its Updated line says {m.group(1)} {m.group(2)} {zone}, {off:.0f} minutes from the clock"
    return None


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    path = (data.get("tool_input") or {}).get("file_path") or ""
    if data.get("tool_name") not in ("Edit", "Write", "MultiEdit") or not STATUS_PATH.search(path):
        return 0
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return 0
    now = datetime.now().astimezone()
    why = problem(text, now)
    if not why:
        return 0
    print(f"{path}: {why}. The clock says {now.strftime('%Y-%m-%d %H:%M %Z')} "
          f"(`date '+%F %R %Z'`): set the Updated line to it. (sessions.md, \"Briefs and status files\")",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
