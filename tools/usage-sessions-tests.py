#!/usr/bin/env python3
"""Checks usage-sessions.py's --flow figures on a synthetic transcript."""
import importlib.util, json, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("u", HERE / "usage-sessions.py")
u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)

recs = []
def user(ts, text): recs.append({"type": "user", "timestamp": ts, "message": {"role": "user", "content": text}})
def call(ts, mid, ctx, tools=(), cmd=None, cw=0, end=False, side=False):
    blocks = [{"type": "tool_use", "name": n, "input": {"command": cmd} if n == "Bash" and cmd else {}} for n in tools]
    recs.append({"type": "assistant", "timestamp": ts, "isSidechain": side, "message": {
        "id": mid, "stop_reason": "end_turn" if end else "tool_use", "content": blocks,
        "usage": {"input_tokens": 10, "cache_creation_input_tokens": cw, "cache_read_input_tokens": ctx - 10 - cw, "output_tokens": 5}}})

user("2026-11-29T10:00:00Z", "Read notes/next_agent_brief_x.md and start.")
call("2026-11-29T10:00:05Z", "m1", 40000, ["Read"])
call("2026-11-29T10:00:10Z", "m2", 60000, ["Read"])
call("2026-11-29T10:00:15Z", "m3", 80000, ["Edit"])
call("2026-11-29T10:00:20Z", "m4", 90000, ["Bash"], cmd="git add -A && git commit -q -m 'x: y'")
call("2026-11-29T10:00:25Z", "m9", 999000, ["Read"], side=True)       # a sub-agent: left out
call("2026-11-29T10:00:30Z", "m5", 120000, ["Bash"], cmd="~/repos/handbook/tools/state.sh event handoff 'done'", end=True)
user("2026-11-29T12:00:00Z", "[tick] nothing changed; reply ok")      # 2 h later: cold
call("2026-11-29T12:00:05Z", "m6", 121000, [], cw=120000, end=True)
call("2026-11-29T12:00:06Z", "m6", 121000, [], cw=120000, end=True)   # a second block of the same response

with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "s.jsonl"
    f.write_text("".join(json.dumps(r) + "\n" for r in recs))
    s = u.summarize_flow(u.read_flow(str(f)))

fails = 0
def check(name, ok):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL "), name)

check("a response is counted once and a sub-agent's not at all", s["calls"] == 6)
check("a briefed start", s["briefed"])
check("the first call's context", s["first_call"] == 40000)
check("the fresh-start cost is the context at the first edit", s["fresh"] == 80000)
check("a commit ends a unit: its context and length", s["unit_end"] == [90000] and s["unit_len"] == [4])
check("the context at a handoff", s["handoff"] == [120000])
check("a cold resume names the gap and the cache-write it cost", len(s["cold"]) == 1 and round(s["cold"][0][0]) == 120 and s["cold"][0][1] == 120000)
check("a [tick] prompt is counted", s["ticks"] == 1)
check("the break-even grows as fewer calls remain", u.break_even(80000, 10) > u.break_even(80000, 40) > 80000)
check("a mention of an event is not the event", not u.HANDOFF.search("grep -n 'state.sh event handoff' sessions.md") and u.HANDOFF.search("cd x && ~/h/tools/state.sh -p p event handoff 'd'") and u.STOP.search("tools/state.sh event stop done"))
check("a commit is not a mention of one", not u.COMMIT.search("grep -n 'git commit' notes.md") and u.COMMIT.search("cd x && git -C y commit -m z"))
precs = []
def pu(ts, text, kind, src="system"): precs.append({"type": "user", "timestamp": ts, "origin": {"kind": kind}, "promptSource": src, "message": {"role": "user", "content": text}})
def pa(ts, mid, ctx, side=False): precs.append({"type": "assistant", "timestamp": ts, "isSidechain": side, "message": {"id": mid, "usage": {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": ctx - 10}}})
pu("2026-11-29T10:00:00Z", "do it", "human", "typed")
pa("2026-11-29T10:00:10Z", "a1", 1000); pa("2026-11-29T10:01:00Z", "a1", 1000); pa("2026-11-29T10:02:00Z", "a2", 2000)
precs.append({"type": "user", "timestamp": "2026-11-29T10:02:30Z", "promptId": "x", "message": {"role": "user", "content": [{"type": "tool_result"}]}})   # a tool result: not a prompt
pa("2026-11-29T10:03:00Z", "s1", 99999, side=True)
pu("2026-11-29T11:00:00Z", "[tick] nothing changed", "human", "typed")
pa("2026-11-29T11:00:05Z", "a3", 3000)
pu("2026-11-29T11:30:00Z", "task done", "task-notification")
pa("2026-11-29T11:30:05Z", "a4", 4000)
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "p.jsonl"
    f.write_text("".join(json.dumps(r) + "\n" for r in precs))
    ps = u.read_prompts(str(f))
check("prompts are split by source; a tool result is not a prompt", [p["source"] for p in ps] == ["typed", "tick", "event"])
check("calls and tokens per prompt, a response once, sub-agents out", (ps[0]["calls"], ps[0]["tokens"]) == (2, 3000))
check("wall time runs to the prompt's last call", round((ps[0]["end"] - ps[0]["start"]).total_seconds()) == 120)

# --units: two fresh starts, a refused commit, a sub-agent, a status note.
def ua(ts, mid, cr, cmd=None, tid=None, cw=0, cw1h=0):
    blocks = [{"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": cmd}}] if cmd else []
    return {"type": "assistant", "timestamp": ts, "message": {"id": mid, "content": blocks, "usage": {
        "input_tokens": 1, "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr, "output_tokens": 10,
        "cache_creation": {"ephemeral_1h_input_tokens": cw1h}}}}
def ur(ts, tid, err=False):
    return {"type": "user", "timestamp": ts, "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "is_error": err}]}}
first = [
    {"type": "user", "timestamp": "2026-12-01T09:00:00Z", "message": {"role": "user", "content": "Read the brief"}},
    ua("2026-12-01T09:00:01Z", "a1", 1000, cw=500, cw1h=500),
    ua("2026-12-01T09:00:02Z", "a2", 1000, "~/h/tools/state.sh status -m 'unit 1 started'", "t0"),
    ua("2026-12-01T09:00:03Z", "a3", 1000, "git add -A && git commit -q -m \"x: refused\n\nbody\"", "t1"),
    ur("2026-12-01T09:00:04Z", "t1", err=True),
    ua("2026-12-01T09:00:05Z", "a4", 1000, "git commit -q -m \"$(cat <<'EOF'\nengine: do one thing\n\nbody; with && in it\nEOF\n)\"", "t2"),
    ur("2026-12-01T09:00:06Z", "t2"),
    ua("2026-12-01T09:00:07Z", "a5", 1000)]
second = [
    {"type": "user", "timestamp": "2026-12-01T10:00:00Z", "message": {"role": "user", "content": "Read the status file"}},
    ua("2026-12-01T10:00:01Z", "b1", 2000, "git -C ../w commit -qam 'web: and another' && git log -1", "t3"),
    ur("2026-12-01T10:00:02Z", "t3"),
    ua("2026-12-01T10:00:03Z", "b2", 2000)]
sub = [ua("2026-12-01T09:00:06.5Z", "s1", 5000, "git commit -m 'not the session'", "t9")]
with tempfile.TemporaryDirectory() as d:
    p1, p2 = Path(d) / "s1.jsonl", Path(d) / "s2.jsonl"
    p2.write_text("".join(json.dumps(r) + "\n" for r in second))   # the later start, listed first
    p1.write_text("".join(json.dumps(r) + "\n" for r in first))
    (Path(d) / "s1" / "subagents").mkdir(parents=True)
    (Path(d) / "s1" / "subagents" / "agent-x.jsonl").write_text(json.dumps(sub[0]) + "\n")
    us = u.read_units([str(p2), str(p1)])
    tok = {}
    for f in u.with_subagents(str(p1)) + u.with_subagents(str(p2)):
        tok.update(u.read_responses(f, None, None))
check("units end at commits that succeeded, across starts", [x["ends"] for x in us] == [["engine: do one thing"], ["web: and another"], []])
check("a unit open at a restart runs on into the next start", [x["sums"][4] for x in us] == [4, 3, 1] and us[1]["starts"] == 1)
check("a sub-agent's response is charged to the unit open at its time", us[1]["sums"][2] == 1000 + 5000 + 2000)
check("a status note names its unit", us[0]["notes"] == ["unit 1 started"])
check("the units add up to --tokens", [sum(x["sums"][i] for x in us) for i in range(4)] == [sum(v[i] for v in tok.values()) for i in range(4)])
check("the weights: a 1-hour cache write at 2, a read at 0.1, output at 5", u.weighted([1, 500, 1000, 10, 500]) == 1 + 1000 + 100 + 50)
check("a commit's subject from -m, -am, -F - and a written -F file",
      u.commit_subjects("git commit -m 'a: b'", {}) == ["a: b"] and u.commit_subjects("git commit -qam \"c: d\nx\"", {}) == ["c: d"]
      and u.commit_subjects("git commit -F - <<'EOF'\ne: f\n\nbody\nEOF", {}) == ["e: f"]
      and u.commit_subjects("git commit -F /tmp/m.txt", {"/tmp/m.txt": "g: h\n\nbody"}) == ["g: h"]
      and u.commit_subjects("git commit -q --amend --no-edit && git log -m 'x'", {}) == ["(amend)"])

# --fit: readings from tool results, a stray left out, a reset cut, a known slope.
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
calls = [(t0 + timedelta(minutes=m), 2e6) for m in range(0, 600, 10)]          # 2M weighted every 10 minutes
reads = [(t0 + timedelta(minutes=m, seconds=1), 4 + m // 10 * 2) for m in range(0, 300, 10)]   # 1M a point
reads.insert(12, (t0 + timedelta(minutes=115), 61))                              # a stray
reads += [(t0 + timedelta(minutes=m, seconds=1), (m - 300) // 10 * 2) for m in range(300, 600, 10)]   # reset to 0
wins = u.week_windows(sorted(reads))
check("a stray reading is left out and a reset starts a window", len(wins) == 2 and all(p != 61 for w in wins for _, p in w))
fits = u.fit_week(calls, wins)
check("the fit finds 1M weighted per point in each window", len(fits) == 2 and all(abs(f["per_pct"] - 1e6) < 0.05e6 for f in fits))
check("the summary is the median and the range", u.fit_summary([{"per_pct": x} for x in (3, 1, 2)]) == (2, 1, 3))
with tempfile.TemporaryDirectory() as d:
    (Path(d) / "proj").mkdir()
    res = lambda text: {"type": "user", "timestamp": "2026-12-01T10:00:00Z", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "x", "content": [{"type": "text", "text": text}]}]}}
    (Path(d) / "proj" / "a.jsonl").write_text("\n".join(json.dumps(r) for r in [
        res("SESSION CONTEXT\nplan: 5-hour 14% (resets 16:00) · 7-day 81% (resets Fri 13:00)"),
        res("#   plan: 5-hour 23% (resets 18:40) · 7-day 61% (resets Mon 09:00)"),
        ua("2026-12-01T09:00:00Z", "z1", 1000, cw=100, cw1h=100)]) + "\n")
    wc, wr = u.read_week(d)
check("a reading is a 'plan:' line of a command's output, not the docstring's example", [p for _, p in wr] == [81])
check("every project's responses count, weighted", len(wc) == 1 and wc[0][1] == u.weighted([1, 100, 1000, 10, 100]))
print(f"failures: {fails}")
sys.exit(1 if fails else 0)
