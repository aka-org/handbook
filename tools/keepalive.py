#!/usr/bin/env python3
"""Keeps an idle session's prompt cache warm with one cheap call per wake.

A session's cache lasts an hour; a call after more than an hour re-writes the
whole context (about 2 x its size) where a warm call re-reads it (0.1 x).
While a session sits idle at its prompt, one short call every ~50 minutes is
cheaper than the cold call that would follow, up to about 9 wakes (measured:
notes/proposal_context.md of pokechamps). So this tool types one short prompt
into the idle session's tmux window, under guards.

usage (hooks, from roles/driver.json; stdin is the hook's JSON):
  keepalive.py stop      a "Stop" hook (a turn ended): start the timer for this
                         session unless one runs (a detached `run`)
  keepalive.py prompt    a "UserPromptSubmit" hook: the owner's prompt resets
                         the wake count; a prompt that starts with "[tick]"
                         (the tool's own) does not
  keepalive.py run SESSION_ID TRANSCRIPT PANE   the timer (not run by hand)

The timer polls the transcript's modification time every 5 minutes, so the 50
minutes count from the session's last activity of any kind (an owner prompt, a
tool call, an event that woke it), not from the timer's start. It wakes only
when ALL hold: at least WAKE_AFTER_MIN (50) minutes of inactivity; local time
08:00-22:59; context under MAX_K (200) thousand tokens (read from the
transcript's last answer; above it Claude Code compacts an idle conversation
itself); fewer than MAX_WAKES (6) wakes since the owner last prompted;
`claude agents --json` shows the session idle (not busy, not waiting on a
dialog: a wake typed into a dialog would answer it); and the owner is not at
the window (the tmux window is not the current one of an attached client with
input in the last 5 minutes, and the pane's prompt line is empty). A failed
guard skips the wake; the timer tries again 5 minutes later. The timer ends
with its session's window.

The prompt is `[tick] ` and the output of tools/driver-tick.py for the
project (at most five lines of what changed), or "nothing changed; reply ok".
State: <STATE_DIR>/<project>/keepalive/<session id>.{pid,ticks}.
"""
import json, os, re, subprocess, sys, time
from datetime import datetime
from pathlib import Path

WAKE_AFTER_MIN, POLL_S, MAX_K, MAX_WAKES, HOURS = 50, 300, 200, 6, range(8, 23)
HERE = Path(__file__).resolve().parent


def state_dir() -> Path:
    base = os.environ.get("KEEPALIVE_DIR")
    if base:
        return Path(base)
    st = os.environ.get("STATE_DIR") or str(Path.home() / ".local/state")
    return Path(os.path.expanduser(st)) / Path(os.environ.get("CLAUDE_PROJECT_DIR", ".")).resolve().name / "keepalive"


def context_k(transcript: str) -> int:
    """The last answer's context in thousand tokens (0 when unknown)."""
    try:
        with open(transcript, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400_000))
            tail = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return 0
    for line in reversed(tail):
        if '"usage"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        u = (d.get("message") or {}).get("usage")
        if d.get("type") == "assistant" and u:
            return (u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                    + u.get("cache_read_input_tokens", 0)) // 1000
    return 0


def tmux(*args) -> str:
    r = subprocess.run(["tmux", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def owner_at_window(pane: str, now: float) -> bool:
    """True when the owner may be typing in the pane: it is the current window
    of an attached client with input in the last 5 minutes, or its prompt line
    holds text."""
    info = tmux("display-message", "-p", "-t", pane, "#{window_active} #{session_attached} #{client_activity}").split()
    if len(info) == 3 and info[0] == "1" and info[1] != "0":
        if info[2].isdigit() and now - int(info[2]) < 300:
            return True
    for line in reversed(tmux("capture-pane", "-p", "-t", pane).splitlines()):
        m = re.match(r"^\s*[❯>]\s?(.*)$", line)
        if m:
            return bool(m.group(1).strip())
    return False


def session_idle(session_id: str) -> bool:
    try:
        agents = json.loads(subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, timeout=30).stdout)
    except (ValueError, subprocess.SubprocessError, OSError):
        return False
    return any(a.get("sessionId") == session_id and a.get("status") == "idle" for a in agents)


def due(session_id: str, transcript: str, pane: str, ticks: int, now: float) -> bool:
    try:
        idle_min = (now - os.path.getmtime(transcript)) / 60
    except OSError:
        return False
    return (idle_min >= WAKE_AFTER_MIN and datetime.fromtimestamp(now).hour in HOURS
            and ticks < MAX_WAKES and 0 < context_k(transcript) < MAX_K
            and session_idle(session_id) and not owner_at_window(pane, now))


def wake_text() -> str:
    out = subprocess.run([sys.executable, str(HERE / "driver-tick.py")], capture_output=True, text=True).stdout.strip()
    return "[tick] " + (" | ".join(out.splitlines()[:5]) if out else "nothing changed; reply ok")


def run(session_id: str, transcript: str, pane: str) -> None:
    d = state_dir()
    while tmux("display-message", "-p", "-t", pane, "#{pane_id}").strip() == pane and os.path.exists(transcript):
        time.sleep(POLL_S)
        tf = d / f"{session_id}.ticks"
        ticks = int(tf.read_text() or 0) if tf.exists() else 0
        if due(session_id, transcript, pane, ticks, time.time()):
            tmux("send-keys", "-t", pane, "-l", wake_text())
            tmux("send-keys", "-t", pane, "Enter")
            tf.write_text(str(ticks + 1))
    (d / f"{session_id}.pid").unlink(missing_ok=True)


def hook(kind: str) -> None:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    sid, transcript, pane = data.get("session_id"), data.get("transcript_path"), os.environ.get("TMUX_PANE")
    if not (sid and transcript and pane):
        return                      # not in tmux: nothing to type into
    d = state_dir()
    d.mkdir(parents=True, exist_ok=True)
    if kind == "prompt":
        if not str(data.get("prompt", "")).startswith("[tick]"):
            (d / f"{sid}.ticks").write_text("0")
        return
    pidf = d / f"{sid}.pid"
    try:
        os.kill(int(pidf.read_text()), 0)
        return                      # a timer runs
    except (OSError, ValueError):
        pass
    p = subprocess.Popen([sys.executable, __file__, "run", sid, transcript, pane], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pidf.write_text(str(p.pid))


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] in ("stop", "prompt"):
        hook(sys.argv[1])
    elif len(sys.argv) == 5 and sys.argv[1] == "run":
        run(*sys.argv[2:])
    else:
        sys.exit(__doc__)
