#!/usr/bin/env python3
"""Tests for keepalive.py, context-note.py and driver-tick.py.

usage: keepalive-tests.py        exit 1 on any failure. Uses temporary files only.
"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import keepalive  # noqa: E402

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

    # the guards of `due`: each one alone blocks the wake
    now = time.time()
    os.utime(t, (now - 3600, now - 3600))
    keepalive.session_idle = lambda sid: True
    keepalive.owner_at_window = lambda pane, n: False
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
    keepalive.session_idle = lambda sid: False
    check("not due while busy or in a dialog", not keepalive.due("s", str(t), "%1", 0, noon))
    keepalive.session_idle = lambda sid: True
    transcript(t, 210); os.utime(t, (noon - 3600, noon - 3600))
    check("not due over 200k", not keepalive.due("s", str(t), "%1", 0, noon))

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

print("failures:", bad)
sys.exit(1 if bad else 0)
