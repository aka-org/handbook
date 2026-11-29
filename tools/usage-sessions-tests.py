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
print(f"failures: {fails}")
sys.exit(1 if fails else 0)
