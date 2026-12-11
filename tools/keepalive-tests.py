#!/usr/bin/env python3
"""Tests for keepalive.py, context-note.py and driver-tick.py.

usage: keepalive-tests.py        exit 1 on any failure. Uses temporary files only.
"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import keepalive  # noqa: E402
real_blockers = keepalive.blockers

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)


def transcript(path, k):
    path.write_text(json.dumps({"type": "assistant", "message": {"usage": {
        "input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": k * 1000 - 10}}}) + "\n")


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    t = tmp / "t.jsonl"
    transcript(t, 130)
    check("context_k reads the last answer", keepalive.context_k(str(t)) == 130)

    # session_idle: `busy` with the turn over (a background task runs) is idle
    real_running = keepalive.turn_running
    for status, running, want in (("idle", False, True), ("busy", False, True), ("busy", True, False), ("absent", False, False), ("unreadable", False, False)):
        keepalive.agent_status = lambda sid, st=status: st
        keepalive.turn_running = lambda pane, r=running: r
        check(f"session_idle: status {status}, turn running {running} -> {want}", keepalive.session_idle("s", "%1") == want)
    pane_text = {"busy": "x\n  auto mode on (shift+tab to cycle) · esc to interrupt\n", "bg": "✻ Worked for 2s · 1 shell still running\n  auto mode on · 1 shell · ↓ to manage\n",
                 "dialog": "Enter to confirm · Esc to cancel\n"}
    keepalive.turn_running = real_running
    real_tmux = keepalive.tmux
    for k, want in (("busy", True), ("bg", False), ("dialog", True)):
        keepalive.tmux = lambda *a, k=k: pane_text[k]
        check(f"turn_running reads the pane footer: {k} -> {want}", keepalive.turn_running("%1") == want)
    keepalive.tmux = real_tmux
    # owner_at_window: typed text counts, a dim suggestion does not
    real_tmux = keepalive.tmux
    def fake(info, pane_text):
        return lambda *a: info if a[0] == "display-message" else pane_text
    for label, text, want in (("an empty prompt", "\x1b[39m❯\xa0\n", False),
                              ("a dim suggestion", "\x1b[39m❯\xa0\x1b[2mTry \"how do I log an error?\"\x1b[0m\n", False),
                              ("typed text", "\x1b[39m❯\xa0typed\n", True),
                              ("typed text before a suggestion", "\x1b[39m❯\xa0ab\x1b[2mcd\n", True)):
        keepalive.tmux = fake("0 0 0", text)
        check(f"owner_at_window: {label} -> {want}", keepalive.owner_at_window("%1", 1e9) == want)
    keepalive.tmux = real_tmux
    # the guards of `due`: each one alone blocks the wake
    now = time.time()
    os.utime(t, (now - 3600, now - 3600))
    keepalive.session_idle = lambda sid, pane: True
    keepalive.owner_at_window = lambda pane, n: False
    real_warm = keepalive.warm_allowed
    keepalive.warm_allowed = lambda sid: True
    hour_ok = keepalive.datetime.fromtimestamp(now).hour in keepalive.HOURS
    check("due when idle 60 min, small, idle, owner away (in hours)", keepalive.due("s", str(t), "%1", 0, now) == hour_ok)
    noon = time.mktime(time.strptime("2026-11-30 12:00", "%Y-%m-%d %H:%M"))
    os.utime(t, (noon - 3600, noon - 3600))
    check("due at noon", keepalive.due("s", str(t), "%1", 0, noon))
    check("not due after MAX_WAKES", not keepalive.due("s", str(t), "%1", keepalive.MAX_WAKES, noon))
    check("not due at 03:00", not keepalive.due("s", str(t), "%1", 0, time.mktime(time.strptime("2026-11-30 03:00", "%Y-%m-%d %H:%M"))))
    os.utime(t, (noon - 600, noon - 600))
    check("not due after only 10 min idle", not keepalive.due("s", str(t), "%1", 0, noon))
    os.utime(t, (noon - 3600, noon - 3600))
    keepalive.owner_at_window = lambda pane, n: True
    check("not due while the owner is at the window", not keepalive.due("s", str(t), "%1", 0, noon))
    keepalive.owner_at_window = lambda pane, n: False
    keepalive.session_idle = lambda sid, pane: False
    check("not due while busy or in a dialog", not keepalive.due("s", str(t), "%1", 0, noon))
    keepalive.agent_status = lambda sid: "busy"
    check("the blockers name the guard: not-idle with the status", keepalive.blockers("s", str(t), "%1", 0, noon) == ["not-idle(busy)"])
    keepalive.owner_at_window = lambda pane, n: True
    check("the blockers name every failing guard", keepalive.blockers("s", str(t), "%1", 0, noon) == ["not-idle(busy)", "owner-at-window"])
    keepalive.owner_at_window = lambda pane, n: False
    keepalive.session_idle = lambda sid, pane: True
    check("the blockers are empty when due", keepalive.blockers("s", str(t), "%1", 0, noon) == [])
    keepalive.log(tmp, "sid", "skip not-idle(busy)")
    check("a poll's line is logged", "skip not-idle(busy)" in (tmp / "sid.log").read_text())
    transcript(t, 210); os.utime(t, (noon - 3600, noon - 3600))
    check("not due over 200k", not keepalive.due("s", str(t), "%1", 0, noon))

    # the idle clock counts from the last request, not the file's mtime
    from datetime import datetime, timezone
    req = datetime(2026, 11, 30, 11, 0, tzinfo=timezone.utc).timestamp()
    stamp = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    r = tmp / "r.jsonl"
    r.write_text("\n".join([
        json.dumps({"type": "assistant", "timestamp": stamp(req - 60), "message": {"usage": {"input_tokens": 1}}}),
        json.dumps({"type": "api-request", "timestamp": stamp(req)}),
        json.dumps({"type": "last-prompt"}), json.dumps({"type": "custom-title", "timestamp": stamp(req + 3000)}),
        json.dumps({"type": "mode"})]) + "\n")
    os.utime(r, (req + 3500, req + 3500))
    check("last_request: the newest request record, not later non-request records", keepalive.last_request(str(r)) == req)
    check("last_request: an unreadable file is 0", keepalive.last_request(str(tmp / "none")) == 0.0)
    keepalive.session_idle = lambda sid, pane: True
    keepalive.owner_at_window = lambda pane, n: False
    transcript(r, 100)  # a request record without a timestamp falls back to the mtime
    os.utime(r, (noon - 3600, noon - 3600))
    check("last_request: without a timestamp the mtime counts", keepalive.last_request(str(r)) == noon - 3600)
    r.write_text(json.dumps({"type": "assistant", "timestamp": stamp(noon - 3600), "message": {"usage": {"cache_read_input_tokens": 100000}}}) + "\n"
                 + json.dumps({"type": "last-prompt"}) + "\n")
    os.utime(r, (noon - 60, noon - 60))   # a non-request record a minute ago
    check("a wake is due 60 min after the last request though the file changed 1 min ago", keepalive.due("s", str(r), "%1", 0, noon))

    # an orphan poller ends: its session absent from `claude agents` on two polls
    keepalive.POLL_S = 0
    os.environ["KEEPALIVE_DIR"] = str(tmp / "ka")
    (tmp / "ka").mkdir()
    (tmp / "ka" / "gone.pid").write_text("1")
    keepalive.tmux = lambda *a: "%1\n"
    for seq, want_polls in ((["absent", "absent"], 2), (["absent", "idle", "absent", "absent"], 4)):
        calls = []
        def agent_status(sid, seq=seq, calls=calls):
            calls.append(1)
            return seq[min(len(calls), len(seq)) - 1]
        keepalive.agent_status = agent_status
        keepalive.blockers = lambda *a: ["active(0min<50)"]
        keepalive.run("gone", str(r), "%1")
        check(f"the poller ends after two absent polls in a row ({'-'.join(seq)})", len(calls) == want_polls)
    check("an ended poller removes its pid file", not (tmp / "ka" / "gone.pid").exists())
    check("an ended poller logs why", "claude process is gone" in (tmp / "ka" / "gone.log").read_text())
    keepalive.tmux = real_tmux

    # context-note: a note at 120k, another at 150k, none twice
    env = dict(os.environ, STATE_DIR=str(tmp / "st"), CLAUDE_PROJECT_DIR=str(tmp / "proj"))
    def note(k, *args):
        transcript(t, k)
        return subprocess.run([sys.executable, str(HERE / "context-note.py"), *args], input=json.dumps(
            {"session_id": "abc", "transcript_path": str(t)}), capture_output=True, text=True, env=env).stdout
    check("no note under 120k", note(100) == "")
    o = note(125)
    check("note at 120k", "finish the current unit" in o)
    check("the note is not repeated", note(126) == "")
    ev = (tmp / "st" / "proj" / "coord" / "events.log")
    check("a note at 120k records one near-handoff event", ev.exists() and ev.read_text().count(" near-handoff ") == 1)
    (tmp / "st" / "proj" / "ctxnotes" / "abc.120").unlink()
    note(125, "driver")
    check("the driver's own note records no event", ev.read_text().count(" near-handoff ") == 1)
    o = note(155)
    check("handoff note at 150k names the event", "state.sh event handoff" in o)
    check("the 150k note says to trim the status file", "under 6 KB" in o)
    (tmp / "st" / "proj" / "ctxnotes" / "abc.150").unlink()
    o = note(155, "driver")
    check("the driver's note asks for a restart, not an event", "restart the driver fresh" in o and "event handoff" not in o)

    # the handoff line from the session's brief: notes at N-30 and N
    (tmp / "proj" / "notes").mkdir(parents=True, exist_ok=True)
    (tmp / "proj" / "notes" / "next_agent_brief_R-x.md").write_text("Role: worker\nHandoff: 185k\n\nYou're session R-x.\n")
    env = dict(env, STATE_SESSION="R-x", TMUX_PANE="")
    t2 = tmp / "t2.jsonl"
    def note2(k):
        transcript(t2, k)
        return subprocess.run([sys.executable, str(HERE / "context-note.py")], input=json.dumps(
            {"session_id": "def", "transcript_path": str(t2)}), capture_output=True, text=True, env=env).stdout
    check("Handoff: 185k: no note at 150k", note2(150) == "")
    check("Handoff: 185k: the plan note at 155k", "finish the current unit" in note2(156))
    o = note2(186)
    check("Handoff: 185k: the handoff note at 185k, naming its line", "past the 185k line" in o)
    check("handoff_k: a brief's line", keepalive.handoff_k(tmp / "proj", "R-x") == 185)
    check("handoff_k: no brief is the default 150", keepalive.handoff_k(tmp / "proj", "R-none") == 150)
    check("handoff_k: no session name is the default", keepalive.handoff_k(tmp / "proj", "") == 150)
    (tmp / "proj" / "notes" / "next_agent_brief_R-y.md").write_text("**Handoff:** 20k\n")
    check("handoff_k: a line outside 60-500 is ignored", keepalive.handoff_k(tmp / "proj", "R-y") == 150)
    (tmp / "proj" / "notes" / "next_agent_brief_R-y.md").write_text("Model: opus\n**Handoff:** 200k\n")
    check("handoff_k: a bold label is read", keepalive.handoff_k(tmp / "proj", "R-y") == 200)
    wt = tmp / "proj-R-x"; wt.mkdir()
    (tmp / "proj" / ".git" / "worktrees" / "proj-R-x").mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {tmp / 'proj' / '.git' / 'worktrees' / 'proj-R-x'}\n")
    check("handoff_k from a worktree reads the main checkout's brief", keepalive.handoff_k(wt, "R-x") == 185)
    import shutil; shutil.rmtree(tmp / "proj" / ".git"); shutil.rmtree(wt)
    env = dict(env, STATE_SESSION="")

    # driver-tick on an empty project: silent; then a new event line
    proj = tmp / "proj"; (proj / "notes/status").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(proj)])
    coord = tmp / "st" / "proj" / "coord"; coord.mkdir(parents=True, exist_ok=True)
    (coord / "events.log").write_text("2026-11-30 10:00 EET a note old\n")
    tick = lambda: subprocess.run([sys.executable, str(HERE / "driver-tick.py"), str(proj)], capture_output=True, text=True, env=env).stdout
    tick()
    check("the first tick reports no old event", tick() == "")
    (coord / "events.log").write_text("2026-11-30 10:00 EET a note old\n2026-11-30 11:00 EET b clash web vs a\n")
    check("a new event is reported once", "clash web vs a" in tick() and tick() == "")

    # warm_allowed: the driver always, another session only with a watch
    real_entries, real_children = keepalive.agent_entries, keepalive.watch_children
    keepalive.warm_allowed = real_warm
    for name, kids, want in (("driver", [], True), ("ops", ["bash -c source x/shell-snapshots/snapshot-bash-1.sh"], True), ("ops", [], False)):
        keepalive.agent_entries = lambda n=name: [{"sessionId": "s", "name": n, "pid": 42}]
        keepalive.watch_children = lambda pid, k=kids: k
        check(f"warm_allowed: {name}, {len(kids)} background command(s) -> {want}", keepalive.warm_allowed("s") == want)
    keepalive.agent_entries = lambda: None
    check("warm_allowed: an unreadable agents list allows nothing", not keepalive.warm_allowed("s"))
    keepalive.agent_entries, keepalive.watch_children = real_entries, real_children
    keepalive.warm_allowed = lambda sid: False
    transcript(t, 130); os.utime(t, (noon - 3600, noon - 3600))
    keepalive.agent_status = lambda sid: "idle"
    keepalive.last_request = lambda tr: noon - 3600
    keepalive.blockers = real_blockers
    check("a session without a watch is blocked as no-watch", keepalive.blockers("s", str(t), "%1", 0, noon) == ["no-watch"])

    # driver-tick flags a session that waits on a job with no background task
    keepalive.agent_entries = lambda: [{"name": "w", "pid": 42}]
    keepalive.watch_children = lambda pid: []
    import importlib.util, io, contextlib
    spec = importlib.util.spec_from_file_location("driver_tick", HERE / "driver-tick.py")
    dt = importlib.util.module_from_spec(spec); spec.loader.exec_module(dt)
    os.environ["STATE_DIR"] = str(tmp / "st"); sys.argv = ["driver-tick.py", str(proj)]
    def tick_in_process():
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            dt.main()
        return buf.getvalue()
    tick_in_process()                   # state from before the flag
    (proj / "notes/status/w.md").write_text("# Status: w\n\nWaits on: the teams job, 141 min\n")
    out = tick_in_process()
    check("driver-tick flags a job wait with no watch, once", "no watch: w waits on the teams job" in out and "no watch" not in tick_in_process())

print("failures:", bad)
sys.exit(1 if bad else 0)
