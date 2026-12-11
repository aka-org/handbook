#!/usr/bin/env python3
"""Tells a session when its context is big enough to plan a fresh start.

usage: context-note.py [driver]     a "PostToolUse" hook (roles/*.json); stdin
is the hook's JSON (`session_id`, `transcript_path`)

Every model call re-reads the whole context, so a unit that ends near
NOTE_K thousand tokens and a session restarted fresh at HANDOFF_K costs far
less than one that runs on (sessions.md, "Starting, stopping, resuming").
HANDOFF_K is the session's own: a `Handoff: <N>k` line in its brief, which
the driver sets per session (default 150; keepalive.handoff_k), and NOTE_K is
30k below it (120 by default). The session is $STATE_SESSION, else its tmux
window's name. After a tool step, once per session and level, the hook adds
a note to the model's context; it never forces anything:

  NOTE_K     "plan to finish this unit"; a worker or ops session also
             records a `near-handoff` event, which the driver's watch
             reports so it can ask the owner to plan the refresh
  HANDOFF_K  a worker or ops session: finish the current step, commit, write
             the status file's Next, record a `handoff` event and end the
             turn; the driver restarts it fresh. With the argument `driver`:
             tell the owner it is time to restart the driver fresh.

The context is the last answer's token count in the transcript (the figure
the status line shows). Marker files <STATE_DIR>/<project>/ctxnotes/<id>.<K>
keep a note from repeating. Output: the hook's JSON with additionalContext,
or nothing.
"""
import json, os, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from keepalive import context_k, handoff_k, session_name  # noqa: E402

NOTE_BELOW_K = 30   # the note comes this far below the handoff line
MIN_K = 30          # under it no brief is read (no line is this low)


def record_near_handoff(project: str, k: int) -> None:
    """`state.sh event near-handoff`, once per session (the caller's marker)."""
    try:
        subprocess.run([str(Path(__file__).resolve().parent / "state.sh"), "-p", project, "event", "near-handoff",
                        f"context {k}k; plan the refresh at the next step boundary"],
                       capture_output=True, timeout=8, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    sid, transcript = data.get("session_id"), data.get("transcript_path")
    if not (sid and transcript):
        return
    k = context_k(transcript)
    if k < MIN_K:
        return
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", ".")
    HANDOFF_K = handoff_k(project_dir, session_name())
    NOTE_K = HANDOFF_K - NOTE_BELOW_K
    level = HANDOFF_K if k >= HANDOFF_K else NOTE_K if k >= NOTE_K else 0
    if not level:
        return
    base = Path(os.path.expanduser(os.environ.get("STATE_DIR", "~/.local/state"))) / Path(project_dir).resolve().name
    marker = base / "ctxnotes" / f"{sid}.{level}"
    if marker.exists():
        return
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(str(k))
    driver = len(sys.argv) > 1 and sys.argv[1] == "driver"
    if level == NOTE_K:
        if not (len(sys.argv) > 1 and sys.argv[1] == "driver"):
            record_near_handoff(base.name, k)
        text = (f"Context is {k}k tokens: every call re-reads it. Plan to finish the current unit "
                f"soon, and start the next one fresh.")
    elif driver:
        text = (f"Context is {k}k tokens, past the {HANDOFF_K}k line. At a good moment tell the owner "
                f"it is time to restart the driver fresh (`cs --fresh driver`), with the state in the notes.")
    else:
        text = (f"Context is {k}k tokens, past the {HANDOFF_K}k line. Finish the current step, commit, "
                f"write the status file's Next so a fresh session can continue, trim the status file under 6 KB "
                f"(history to the proposals or the archive), run "
                f"`state.sh event handoff <one line: what is done, what is next>`, and end your turn. "
                f"The driver restarts the session fresh; do not start the next unit in this context.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))


if __name__ == "__main__":
    main()
