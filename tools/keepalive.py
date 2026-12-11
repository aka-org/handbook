#!/usr/bin/env python3
"""Keeps an idle session's prompt cache warm with one cheap call per wake.

A session's cache lasts an hour; a call after more than an hour re-writes the
whole context (about 2 x its size) where a warm call re-reads it (0.1 x).
While a session sits idle at its prompt, one short call every ~50 minutes is
cheaper than the cold call that would follow, up to about 9 wakes (measured:
a measurement note in the application's repository). So this tool types one short prompt
into the idle session's tmux window, under guards.

usage (hooks, from roles/driver.json; stdin is the hook's JSON):
  keepalive.py stop      a "Stop" hook (a turn ended): start the timer for this
                         session unless one runs (a detached `run`)
  keepalive.py prompt    a "UserPromptSubmit" hook: the owner's prompt resets
                         the wake count; a prompt that starts with "[tick]"
                         (the tool's own) does not
  keepalive.py run SESSION_ID TRANSCRIPT PANE   the timer (not run by hand)

The timer polls every 5 minutes, and the 50 minutes count from the session's
last API request (the transcript's newest `assistant` record with usage, or
`api-request` record, by its own timestamp), not from the file's modification
time: Claude Code also appends records that are not requests (last-prompt,
custom-title, mode, session-owner), and the prompt cache's hour runs from the
last request. The timer ends when `claude agents --json` has not listed its
session on two polls running (its claude process is gone), as well as with
its session's window. It wakes only
when ALL hold: at least WAKE_AFTER_MIN (50) minutes of inactivity; local time
08:00-22:59; context under MAX_K (200) thousand tokens (read from the
transcript's last answer; above it Claude Code compacts an idle conversation
itself); fewer than MAX_WAKES (6) wakes since the owner last prompted;
`claude agents --json` shows the session idle (not mid-turn, not waiting on a
dialog: a wake typed into a dialog would answer it); `busy` with the turn over
and a background task running (a watch) counts as idle, as the agents list
reports it busy then, and the pane footer tells the cases apart; and the owner is not at
the window (the tmux window is not the current one of an attached client with
input in the last 5 minutes, and the pane's prompt line holds no typed text; a dim suggestion is not typed text). A failed
guard skips the wake; the timer tries again 5 minutes later.

Who is kept warm: the driver whenever the guards pass; any other session
(worker, ops) only while it has a background watch running (`has_watch`).
A session that waits on the owner, or is finished, gets no ticks: it costs
nothing until the owner answers (one cache re-write then). The guard shows
in the log as `no-watch`.

"Has a background watch" is read from the process tree, measured on the
live driver (a `state.sh watch` armed) and on a session with none: the
`claude` process (its pid is in `claude agents --json`) has, as a direct
child, one `bash -c source ~/.claude/shell-snapshots/snapshot-bash-...`
process per Bash-tool command still running. Mid-turn that is the command in
hand; once the turn is over (the only time a wake is typed) every such child
is a background command. The driver's watch child had run 2078 s; a session
with no background task has only its current command. The pane footer's
"N shell still running" says the same but is a drawn string; the process
tree is not.

The prompt is `[tick] ` and the output of tools/driver-tick.py for the
project (at most five lines of what changed), or "nothing changed; reply ok".
State: <STATE_DIR>/<project>/keepalive/<session id>.{pid,ticks,log}; the log
has one line per poll: `wake`, or `skip` and the guards that failed
(`active`, `night`, `max-wakes`, `context`, `not-idle(<status>)`,
`owner-at-window`, `no-watch`).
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


DEFAULT_HANDOFF_K = 150
HANDOFF_LINE = re.compile(r"^\s*\**Handoff:?\**:?\s*(\d+)\s*k\b", re.I | re.M)


def main_checkout(directory: str | Path) -> Path:
    """The repository's main checkout for a directory that may be a worktree:
    a worktree's `.git` file names <main>/.git/worktrees/<name>. No git
    process, since the context hook runs after every tool call."""
    d = Path(directory).resolve()
    for p in (d, *d.parents):
        g = p / ".git"
        if g.is_dir():
            return p
        if g.is_file():
            m = re.match(r"gitdir:\s*(.+)", g.read_text(errors="replace").strip())
            if m:
                gd = (p / m.group(1)).resolve()
                if gd.parent.name == "worktrees":
                    return gd.parent.parent.parent
            return p
    return d


def session_name() -> str:
    """The session's name: $STATE_SESSION, else the tmux window's name
    without its "!" / "+" mark (the launcher names the window after the
    session), else ""."""
    name = os.environ.get("STATE_SESSION", "")
    pane = os.environ.get("TMUX_PANE")
    if not name and pane:
        try:
            r = subprocess.run(["tmux", "display-message", "-p", "-t", pane, "#{window_name}"],
                               capture_output=True, text=True, timeout=5)
            name = r.stdout.strip().lstrip("!+") if r.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            name = ""
    return name


def handoff_k(project_dir: str | Path, session: str) -> int:
    """The session's handoff line in thousand tokens: a `Handoff: <N>k` line
    in its brief (<main checkout>/notes/next_agent_brief_<session>.md),
    else DEFAULT_HANDOFF_K. The driver sets it per session in the brief; a
    value outside 60-500 is taken for a typo and ignored."""
    if session:
        brief = main_checkout(project_dir) / "notes" / f"next_agent_brief_{session}.md"
        try:
            m = HANDOFF_LINE.search(brief.read_text(errors="replace"))
        except OSError:
            m = None
        if m and 60 <= int(m.group(1)) <= 500:
            return int(m.group(1))
    return DEFAULT_HANDOFF_K


def last_request(transcript: str) -> float:
    """When the session last made an API request, as a Unix time: the newest
    `assistant` record carrying `message.usage` or `api-request` record, by its
    `timestamp`. The file's modification time when none is found, which counts
    non-request records (last-prompt, custom-title, mode...) as activity.
    0.0 when the file is unreadable."""
    try:
        with open(transcript, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400_000))
            tail = f.read().decode("utf-8", "replace").splitlines()
        for line in reversed(tail):
            if '"timestamp"' not in line or not ('"usage"' in line or '"api-request"' in line):
                continue
            try:
                d = json.loads(line)
                stamp = d.get("timestamp")
                if stamp and (d.get("type") == "api-request" or (d.get("type") == "assistant" and (d.get("message") or {}).get("usage"))):
                    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
            except (ValueError, AttributeError):
                continue
        return os.path.getmtime(transcript)
    except OSError:
        return 0.0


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
    for line in reversed(tmux("capture-pane", "-p", "-e", "-t", pane).splitlines()):
        # Claude Code shows a suggestion in the empty prompt as dim text
        # (SGR 2): what follows it is not what the owner typed.
        typed = re.sub(r"\x1b\[[0-9;]*m", "", line.split("\x1b[2m")[0])
        m = re.match(r"^\s*[❯>]\s?(.*)$", typed)
        if m:
            return bool(m.group(1).strip())
    return False


def agent_entries() -> list[dict] | None:
    """`claude agents --json` as a list, None when the command fails."""
    try:
        return json.loads(subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, timeout=30).stdout)
    except (ValueError, subprocess.SubprocessError, OSError):
        return None


def watch_children(pid: int) -> list[str]:
    """The command lines of `pid`'s direct children that are Bash-tool
    commands (each runs as `bash -c source .../shell-snapshots/snapshot-bash-...`)."""
    try:
        ps = subprocess.run(["ps", "-eo", "pid,ppid,args"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for line in ps.splitlines()[1:]:
        f = line.split(None, 2)
        if len(f) == 3 and f[1] == str(pid) and "shell-snapshots/snapshot-bash" in f[2]:
            out.append(f[2])
    return out


def has_watch(entry: dict) -> bool:
    """True when the session (an entry of `claude agents --json`) has a Bash-tool
    command still running as a child of its claude process."""
    return bool(entry.get("pid")) and bool(watch_children(int(entry["pid"])))


def warm_allowed(session_id: str) -> bool:
    """The driver is kept warm by the other guards; any other session only
    while it has a background watch. An unreadable list or an absent session
    allows nothing."""
    agents = agent_entries()
    for a in agents or []:
        if a.get("sessionId") == session_id:
            return a.get("name") == "driver" or has_watch(a)
    return False


def agent_status(session_id: str) -> str:
    """The session's status in `claude agents --json` ("idle", "busy", ...),
    "absent" when the list does not name it, "unreadable" when the command fails."""
    try:
        agents = json.loads(subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, timeout=30).stdout)
    except (ValueError, subprocess.SubprocessError, OSError):
        return "unreadable"
    for a in agents:
        if a.get("sessionId") == session_id:
            return str(a.get("status"))
    return "absent"


def turn_running(pane: str) -> bool:
    """True when the pane shows a turn in progress (its footer says `esc to
    interrupt`) or a dialog waiting for an answer. A finished turn with a
    background task (a watch, a dev server) shows neither."""
    text = tmux("capture-pane", "-p", "-t", pane)
    return bool(re.search(r"esc to interrupt|Esc to cancel|Enter to confirm", text, re.I))


def session_idle(session_id: str, pane: str) -> bool:
    """Idle at the prompt. `claude agents` reports `busy` for a session whose
    turn ended while a background task still runs (measured), so `busy` counts
    as idle when the pane shows no turn in progress."""
    status = agent_status(session_id)
    return status == "idle" or (status == "busy" and not turn_running(pane))


def blockers(session_id: str, transcript: str, pane: str, ticks: int, now: float) -> list[str]:
    """The guards that stop a wake now, each as a short name (empty: due).
    Cheap guards first; the `claude agents` and tmux reads only when the rest pass."""
    last = last_request(transcript)
    if not last:
        return ["no-transcript"]
    idle_min = (now - last) / 60
    out = []
    if idle_min < WAKE_AFTER_MIN:
        out.append(f"active({idle_min:.0f}min<{WAKE_AFTER_MIN})")
    if datetime.fromtimestamp(now).hour not in HOURS:
        out.append("night")
    if ticks >= MAX_WAKES:
        out.append(f"max-wakes({ticks})")
    k = context_k(transcript)
    if not 0 < k < MAX_K:
        out.append(f"context({k}k)")
    if out:
        return out
    if not session_idle(session_id, pane):
        out.append(f"not-idle({agent_status(session_id)})")
    if owner_at_window(pane, now):
        out.append("owner-at-window")
    if not out and not warm_allowed(session_id):
        out.append("no-watch")
    return out


def due(session_id: str, transcript: str, pane: str, ticks: int, now: float) -> bool:
    return not blockers(session_id, transcript, pane, ticks, now)


def wake_text() -> str:
    out = subprocess.run([sys.executable, str(HERE / "driver-tick.py")], capture_output=True, text=True).stdout.strip()
    return "[tick] " + (" | ".join(out.splitlines()[:5]) if out else "nothing changed; reply ok")


def log(d: Path, session_id: str, line: str) -> None:
    """One line per poll in <session id>.log, so a missed wake names its guard."""
    try:
        with open(d / f"{session_id}.log", "a") as f:
            f.write(f"{datetime.now():%F %R} {line}\n")
    except OSError:
        pass


def run(session_id: str, transcript: str, pane: str) -> None:
    d = state_dir()
    missing = 0     # polls running with the session absent from `claude agents`
    while tmux("display-message", "-p", "-t", pane, "#{pane_id}").strip() == pane and os.path.exists(transcript):
        time.sleep(POLL_S)
        missing = missing + 1 if agent_status(session_id) == "absent" else 0
        if missing >= 2:
            log(d, session_id, "exit: the session's claude process is gone")
            break
        tf = d / f"{session_id}.ticks"
        ticks = int(tf.read_text() or 0) if tf.exists() else 0
        why = blockers(session_id, transcript, pane, ticks, time.time())
        log(d, session_id, "wake" if not why else "skip " + " ".join(why))
        if not why:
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
