#!/usr/bin/env python3
"""tools/usage-sessions.py: tokens per Claude Code session, from the
sessions' own transcripts (standard library only).

Usage:
  usage-sessions.py [--project DIR] [NAME...] [--since TIME] [--until TIME]

Prints one line per session -- fresh input, cache-write, cache-read and
output tokens, and turns (model responses) -- and a total:

  SESSION          FRESH-IN  CACHE-WRITE   CACHE-READ      OUTPUT  TURNS
  adhoc-checks          310      812,400    9,120,000      41,200    148

NAME... limits the run to those sessions of the project (names from the
launcher's record, `<STATE_DIR>/<project>/sessions.tsv`: name TAB session
id); without names every transcript of the project is read. --since and
--until (ISO time, `2026-11-26T21:00`, read as UTC unless it carries an
offset; or a date) count only the responses inside that range.
--project is the project's main checkout (default: the current
directory's).

Where the figures come from: each transcript is
`~/.claude/projects/<project path with / and . as ->/<session id>.jsonl`,
one JSON record per content block of a response, the response's `usage`
repeated on each; a response is counted once, by its `message.id`, with
the largest value each field reached (the final block carries the
complete output count). "Fresh input" is `input_tokens` (not read from or
written to the cache), "cache-write" is `cache_creation_input_tokens`,
"cache-read" is `cache_read_input_tokens`. Sub-agent responses are
included: they are in `<session id>/subagents/*.jsonl` beside the
transcript. The plan's 5-hour and weekly percentages (tools/usage.sh) are
the subscription's own; the weights it gives cache reads, cache writes and
output are not in the transcripts, so a weekly share is a fit (--fit), not
a reading.

--units NAME... prints instead each named session's usage split into
parts, a part ending at each commit that succeeded and each status-file
note, summed across the session's fresh restarts and its sub-agents
(`read_units`): per part the times, calls, the four token counts, a
weighted total (`weighted`: the API's price ratios, an assumption) and the
commit subject or note that ends it. A unit of the brief is one part or
several, added up by the session for its ledger rows. The parts add up to
the session's --tokens figures. With a fit (below) each part's share of
the week is printed too.

--fit prints instead how many weighted tokens one point of the weekly limit
costs, fitted per week (`fit_week`): the readings are every `plan: ...
7-day N%` line tools/usage.sh printed into any session's transcript, cut
into weeks at each reset; within a week, a straight line through the
readings against the weighted tokens of every project's transcripts used
since the week's first reading. It prints each week's figure and their
median and range: a fit, not a reading (the plan's weights are not
published, and every model is counted alike).

--prompts prints instead the tokens each prompt caused (the calls from one
prompt to the next, each call's input + cache-write + cache-read), the
calls and the wall time, summed per session by what started the prompt:
typed (the owner), tick (the keep-alive), event (a background task's
notification), peer (another session or a sub-agent's hand-back), continue.

--flow prints instead how each session's context ran (see `flow` below): per
session the fresh-start cost, the context at each unit's end, handoff and
stop, the cold resumes, the ticks, and the calls past the break-even line,
then the rule they test. With NAME... and --line it prints the one line a
session pastes into its status file's Usage at a stop.

Reads: the transcripts, the launcher's record, config.sh's STATE_DIR.
Writes: nothing.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def parse_time(text: str) -> datetime:
    t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def state_dir() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    out = subprocess.run(["bash", "-c", f'. "{here}/config.sh"; printf %s "$STATE_DIR"'], capture_output=True, text=True)
    return out.stdout or os.path.expanduser("~/.local/state")


def read_responses(path: str, since, until) -> dict:
    """{message id: [four token counts]} for the responses in the range."""
    seen: dict[str, list[int]] = {}
    with open(path) as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message")
            if rec.get("type") != "assistant" or not isinstance(msg, dict) or "usage" not in msg:
                continue
            ts = rec.get("timestamp")
            if ts and ((since and parse_time(ts) < since) or (until and parse_time(ts) >= until)):
                continue
            use = msg["usage"]
            vals = [int(use.get(f) or 0) for f in FIELDS]
            key = msg.get("id") or rec.get("uuid")
            old = seen.get(key)
            seen[key] = vals if old is None else [max(a, b) for a, b in zip(old, vals)]
    return seen


def with_subagents(path: str) -> list[str]:
    """A transcript and its sub-agents' transcripts: a sub-agent's responses are
    written to `<session id>/subagents/agent-*.jsonl` beside the session's own
    `<session id>.jsonl`, not into it."""
    return [path] + sorted(glob.glob(os.path.join(path[:-6], "subagents", "*.jsonl")))


# Cost weights, relative to one fresh input token: an ASSUMPTION, the API's
# price ratios (cache read 0.1, cache write 1.25 for the 5-minute cache and 2
# for the 1-hour one, output 5). The plan's own weights are not published;
# --fit tests how well these track its weekly percentage.
W_IN, W_CW_5M, W_CW_1H, W_CR, W_OUT = 1.0, 1.25, 2.0, 0.1, 5.0
SUBJECT_M = re.compile(r"""\s-m\s+(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S+))""")
SUBJECT_F = re.compile(r"\s-F\s+(\S+)")
STATUS_NOTE = re.compile(r"""\bstatus\b[^\n]*?\s-m\s+(?:"((?:[^"\\]|\\.)*)"|'([^']*)')""")


def weighted(v: list[int]) -> float:
    """One response's cost in fresh-input-token units: v is fresh input,
    cache-write, cache-read, output, and the 1-hour part of the cache-write."""
    return v[0] * W_IN + (v[1] - v[4]) * W_CW_5M + v[4] * W_CW_1H + v[2] * W_CR + v[3] * W_OUT


def shell_words(text: str) -> list[str]:
    """`text` split into words up to the end of its first command (an unquoted
    `&&`, `||`, `;`, `|` or newline), quotes removed; a quoted word keeps its
    newlines. Enough of the shell's quoting to read a commit's arguments."""
    words, cur, quote, i, has = [], "", None, 0, False
    while i < len(text):
        c = text[i]
        if quote:
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"' and i + 1 < len(text) and text[i + 1] in '"\\$`':
                i += 1; cur += text[i]
            else:
                cur += c
        elif c in "\"'":
            quote, has = c, True
        elif c in " \t":
            if cur or has:
                words.append(cur)
            cur, has = "", False
        elif c in ";&|\n":
            break
        else:
            cur += c
        i += 1
    if cur or has:
        words.append(cur)
    return words


def commit_subjects(cmd: str, written: dict) -> list[str]:
    """The subject of each `git commit` in a Bash command: from `-m` (also
    `-am`, and `-m "$(cat <<EOF ...)"`), from a heredoc fed to `-F -`, or
    from a file given to `-F` that the session wrote with the Write tool
    (`written`: path -> content)."""
    out = []
    for m in COMMIT.finditer(cmd.split("<<")[0]):
        words = shell_words(cmd[m.end():])
        subj = None
        for i, w in enumerate(words[:-1]):
            if re.fullmatch(r"-[a-zA-Z]*m", w) or w == "--message":
                subj = re.sub(r"^\$\(cat <<-?\s*\S+\n", "", words[i + 1])
                break
            if w in ("-F", "--file"):
                f = words[i + 1]
                if f == "-":
                    body = cmd.split("<<", 1)[1].split("\n", 1) if "<<" in cmd else []
                    subj = body[1] if len(body) > 1 else None
                else:
                    subj = written.get(os.path.expanduser(f)) or f"(-F {f})"
                break
        if subj is None:
            subj = "(amend)" if "--amend" in words else "?"
        out.append(subj.strip().split("\n")[0])
    return out


def read_units(paths: list[str]) -> list[dict]:
    """A session's usage split into parts: a part ends at each `git commit`
    whose result is not an error (a commit the check refused ends nothing)
    and at each status-file note (`state.sh status -m`), which is how a unit
    with no commit (a look, a release's watch) ends. A unit of the brief is
    one part or several. `paths` are the session's transcripts, one per
    fresh start, read in order of their first record: a part open at a
    restart runs on into the next start, so a restart's re-reading is
    charged to the work it serves. Sub-agent responses are charged to the
    part open at their time. Each response is counted once (its largest
    values), in the part where it first appears, so the parts add up to
    --tokens. Each part carries what ended it: the commit subjects, or
    "status: " and the note."""
    def first_ts(p):
        with open(p) as fh:
            for line in fh:
                try:
                    ts = json.loads(line).get("timestamp")
                except ValueError:
                    continue
                if ts:
                    return ts
        return "9999"
    events = []      # (time, seq, kind, payload)
    seq = 0
    for path in sorted((p for p in paths if os.path.exists(p)), key=first_ts):
        files = with_subagents(path)
        for fi, f in enumerate(files):
            pending: dict = {}
            written: dict = {}
            with open(f) as fh:
                for line in fh:
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    ts, msg = rec.get("timestamp"), rec.get("message")
                    if not ts or not isinstance(msg, dict):
                        continue
                    when = parse_time(ts)
                    seq += 1
                    if rec.get("type") == "assistant" and "usage" in msg:
                        use = msg["usage"]
                        v = [int(use.get(x) or 0) for x in FIELDS]
                        v.append(int((use.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0))
                        events.append((when, seq, "call", (msg.get("id") or rec.get("uuid"), v)))
                        if fi:
                            continue          # a sub-agent's commits and notes are not the session's
                        for b in msg.get("content") or []:
                            if not isinstance(b, dict) or b.get("type") != "tool_use":
                                continue
                            inp = b.get("input") or {}
                            if b.get("name") == "Write" and isinstance(inp.get("content"), str):
                                written[inp.get("file_path")] = inp["content"]
                            cmd = inp.get("command")
                            if b.get("name") != "Bash" or not isinstance(cmd, str):
                                continue
                            head = re.split(r"<<-?\s*['\"]?\w+", cmd)[0]
                            if COMMIT.search(head):
                                pending[b.get("id")] = commit_subjects(cmd, written)
                            for n in STATUS_NOTE.finditer(head):
                                if "state.sh" in head:
                                    events.append((when, seq, "note", n.group(1) if n.group(1) is not None else n.group(2)))
                    elif rec.get("type") == "user" and not fi and isinstance(msg.get("content"), list):
                        for b in msg["content"]:
                            if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                                subj = pending.pop(b["tool_use_id"])
                                if not b.get("is_error"):
                                    events.append((when, seq, "cut", subj))
            if fi == 0:
                events.append((parse_time(first_ts(path)), -1, "start", path))
    events.sort(key=lambda e: (e[0], e[1]))
    units = [{"calls": {}, "ends": [], "start": None, "end": None, "starts": 0}]
    where: dict = {}
    for when, _, kind, payload in events:
        u = units[-1]
        if kind == "start":
            u["starts"] += 1
        elif kind in ("cut", "note"):
            u["ends"].extend(payload if kind == "cut" else [f"status: {payload}"])
            units.append({"calls": {}, "ends": [], "start": None, "end": None, "starts": 0})
        else:
            key, v = payload
            home = where.setdefault(key, u)
            old = home["calls"].get(key)
            home["calls"][key] = v if old is None else [max(a, b) for a, b in zip(old, v)]
            home["start"] = home["start"] or when
            home["end"] = when
    for u in units:
        vals = list(u.pop("calls").values())
        u["sums"] = [sum(v[i] for v in vals) for i in range(4)] + [len(vals)]
        u["weighted"] = sum(weighted(v) for v in vals)
    return [u for u in units if u["sums"][4] or u["ends"]]


def units_report(name: str, units: list[dict], per_pct: float | None) -> None:
    """Print one session's parts (`read_units`): times, calls, the four token
    counts, the weighted total and, given `per_pct` (weighted tokens per
    point of the week, from --fit), the share of the week."""
    loc = lambda t: t.astimezone().strftime("%m-%d %H:%M") if t else "-"
    print(f"{name}: {sum(u['starts'] for u in units)} start(s), {len(units)} part(s); a part ends at a commit or a status note")
    print(f"{'#':>3} {'FROM':<12}{'TO':>6}{'CALLS':>7}{'FRESH-IN':>10}{'CACHE-WRITE':>13}{'CACHE-READ':>13}{'OUTPUT':>10}{'WEIGHTED':>10}"
          + (f"{'WEEK%':>7}" if per_pct else "") + "  ENDS AT")
    total, tw = [0] * 5, 0.0
    for i, u in enumerate(units, 1):
        s = u["sums"]
        pct = f"{u['weighted'] / per_pct:>7.2f}" if per_pct else ""
        ends = u["ends"] or ["(still open)"]
        print(f"{i:>3} {loc(u['start']):<12}{loc(u['end'])[-5:]:>6}{s[4]:>7,}{s[0]:>10,}{s[1]:>13,}{s[2]:>13,}{s[3]:>10,}{u['weighted'] / 1e6:>9.2f}M{pct}  {ends[0][:72]}")
        for e in ends[1:]:
            print(f"{'':>16}and: {e[:90]}")
        total = [a + b for a, b in zip(total, s)]
        tw += u["weighted"]
    pct = f"{tw / per_pct:>7.2f}" if per_pct else ""
    print(f"{'total':<22}{total[4]:>7,}{total[0]:>10,}{total[1]:>13,}{total[2]:>13,}{total[3]:>10,}{tw / 1e6:>9.2f}M{pct}")
    print(f"weighted = fresh x {W_IN:g} + cache-write x {W_CW_5M:g} (5-minute) / {W_CW_1H:g} (1-hour) + cache-read x {W_CR:g} + output x {W_OUT:g}: "
          "the API's price ratios, an assumption")


PLAN_LINE = re.compile(r"^plan: .*?\b7-day (\d+)%", re.M)
STRAY_PTS = 3       # a reading this far from both its neighbours, which agree, is a stray (a stale file)
RESET_DROP = 10     # a fall of this many points is the week's reset
MIN_SPAN = 10       # a window is fitted only over this many points of the week or more


def read_week(root: str):
    """Every response of every project's transcripts under `root`
    (~/.claude/projects), sub-agents included: [(time, weighted)] in time
    order, a response counted once; and the weekly readings: [(time, %)],
    each a line starting `plan: ` in a tool result (tools/usage.sh's output;
    its own docstring's example is indented and does not count), at the time
    of the result."""
    calls: dict = {}
    reads = []
    for f in glob.glob(os.path.join(root, "*", "*.jsonl")) + glob.glob(os.path.join(root, "*", "*", "subagents", "*.jsonl")):
        with open(f) as fh:
            for line in fh:
                if '"usage"' not in line and "plan: " not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                msg, ts = rec.get("message"), rec.get("timestamp")
                if not ts or not isinstance(msg, dict):
                    continue
                if rec.get("type") == "assistant" and "usage" in msg:
                    use = msg["usage"]
                    v = [int(use.get(x) or 0) for x in FIELDS]
                    v.append(int((use.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0))
                    key = msg.get("id") or rec.get("uuid")
                    old = calls.get(key)
                    calls[key] = (parse_time(ts), v) if old is None else (old[0], [max(a, b) for a, b in zip(old[1], v)])
                elif rec.get("type") == "user" and isinstance(msg.get("content"), list):
                    for b in msg["content"]:
                        if not isinstance(b, dict) or b.get("type") != "tool_result":
                            continue
                        c = b.get("content")
                        text = c if isinstance(c, str) else "\n".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else ""
                        reads += [(parse_time(ts), int(p)) for p in PLAN_LINE.findall(text)]
    return sorted((t, weighted(v)) for t, v in calls.values()), sorted(set(reads))


def week_windows(reads: list) -> list[list]:
    """The readings cut into weekly windows at each reset (a fall of
    RESET_DROP points or more), a stray reading left out: one more than
    STRAY_PTS from both neighbours while they agree (a session's status
    file read before it was refreshed)."""
    kept = []
    for i, (t, p) in enumerate(reads):
        if 0 < i < len(reads) - 1:
            a, b = reads[i - 1][1], reads[i + 1][1]
            if abs(a - b) <= STRAY_PTS and abs(p - a) > STRAY_PTS and abs(p - b) > STRAY_PTS:
                continue
        kept.append((t, p))
    wins: list[list] = []
    for t, p in kept:
        if not wins or p <= wins[-1][-1][1] - RESET_DROP:
            wins.append([])
        wins[-1].append((t, p))
    return wins


def fit_week(calls: list, wins: list[list]) -> list[dict]:
    """Per window spanning MIN_SPAN points or more: the weighted tokens one
    point of the week costs, the slope of a least-squares line through the
    readings (each read as its floor + 0.5) against the weighted tokens used
    from the window's first reading to each one. Every project's usage on
    the workstation counts, and every model alike."""
    import bisect
    times = [t for t, _ in calls]
    cum, acc = [], 0.0
    for _, w in calls:
        acc += w
        cum.append(acc)
    at = lambda t: cum[bisect.bisect_right(times, t) - 1] if bisect.bisect_right(times, t) else 0.0
    out = []
    for w in wins:
        if w[-1][1] - w[0][1] < MIN_SPAN:
            continue
        xs = [at(t) - at(w[0][0]) for t, _ in w]
        ys = [p + 0.5 for _, p in w]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0
        if slope > 0:
            out.append({"from": w[0], "to": w[-1], "n": len(w), "per_pct": 1 / slope})
    return out


def fit_summary(fits: list[dict]) -> tuple[float, float, float]:
    """The weighted tokens per point of the week: the median over the windows,
    and the lowest and highest window."""
    vals = sorted(f["per_pct"] for f in fits)
    if not vals:
        return 0.0, 0.0, 0.0
    mid = len(vals) // 2
    med = vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2
    return med, vals[0], vals[-1]


def fit_report(fits: list[dict]) -> None:
    loc = lambda t: t.astimezone().strftime("%m-%d %H:%M")
    print(f"{'WINDOW FROM':<14}{'TO':<13}{'READINGS':>9}{'WEEK%':>10}{'PER 1%':>9}")
    for f in fits:
        print(f"{loc(f['from'][0]):<14}{loc(f['to'][0]):<13}{f['n']:>9}{f['from'][1]:>4} -> {f['to'][1]:<3}{f['per_pct'] / 1e6:>8.2f}M")
    med, lo, hi = fit_summary(fits)
    if not fits:
        print("no window spans enough readings to fit")
        return
    print(f"fit: 1% of the week = {med / 1e6:.2f}M weighted tokens (median of {len(fits)} window(s); they range "
          f"{lo / 1e6:.2f}-{hi / 1e6:.2f}M, so a share read from it is good to about +-{50 * (hi - lo) / med:.0f}%).")
    print("A fit, not a reading: the plan's own weights are not published; every model counts alike.")


COLD_GAP_MIN = 60      # the cache's lifetime: a call after a longer gap re-writes the context
WRITE_X = 2.0           # a cache write costs about 2 x a plain input token (1-hour cache); a read 0.1 x
READ_X = 0.1
EDIT_TOOLS = ("Edit", "Write", "NotebookEdit", "MultiEdit")
COMMIT = re.compile(r"(?:^|&&|;|\n|\|\|)\s*git(?:\s+-C\s+\S+)?\s+commit\b")
HANDOFF = re.compile(r"(?:^|&&|;|\n|\|\|)\s*\S*state\.sh\b[^;&\n]*?\bevent\s+handoff\b")
STOP = re.compile(r"(?:^|&&|;|\n|\|\|)\s*\S*state\.sh\b[^;&\n]*?\bevent\s+stop\b")


def read_flow(path: str) -> dict:
    """One transcript's flow: the calls (context in tokens, tools used), the
    gaps over COLD_GAP_MIN and the cache-write they cost, the [tick] prompts.
    Sub-agent responses are left out: their context is their own."""
    calls: dict[str, dict] = {}
    order: list[str] = []
    prev_ts = None
    cold: list[tuple[float, str]] = []     # (gap minutes, id of the call that paid)
    pending_gap = None
    ticks = 0
    briefed = None          # whether the first prompt is the launcher's "Read notes/next_agent_brief_..."
    with open(path) as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("isSidechain"):
                continue
            t = rec.get("type")
            ts = rec.get("timestamp")
            if t not in ("user", "assistant") or not ts:
                continue
            when = parse_time(ts)
            if prev_ts is not None and (when - prev_ts).total_seconds() > COLD_GAP_MIN * 60:
                pending_gap = (when - prev_ts).total_seconds() / 60
            prev_ts = when
            msg = rec.get("message")
            if not isinstance(msg, dict):
                continue
            if t == "user":
                c = msg.get("content")
                text = c if isinstance(c, str) else " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text") if isinstance(c, list) else ""
                if briefed is None:
                    briefed = "next_agent_brief" in text
                if text.startswith("[tick]"):
                    ticks += 1
                continue
            use = msg.get("usage")
            if not use:
                continue
            key = msg.get("id") or rec.get("uuid")
            d = calls.get(key)
            if d is None:
                d = calls[key] = {"in": 0, "cw": 0, "cr": 0, "tools": [], "cmds": [], "end": False, "t": when}
                order.append(key)
                if pending_gap is not None:
                    cold.append((pending_gap, key))
                    pending_gap = None
            d["in"] = max(d["in"], int(use.get("input_tokens") or 0))
            d["cw"] = max(d["cw"], int(use.get("cache_creation_input_tokens") or 0))
            d["cr"] = max(d["cr"], int(use.get("cache_read_input_tokens") or 0))
            if msg.get("stop_reason") == "end_turn":
                d["end"] = True
            for b in msg.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    d["tools"].append(b.get("name"))
                    cmd = (b.get("input") or {}).get("command")
                    if isinstance(cmd, str):
                        d["cmds"].append(cmd)
    seq = [calls[k] for k in order]
    for d in seq:
        d["ctx"] = d["in"] + d["cw"] + d["cr"]
    return {"briefed": bool(briefed), "calls": seq, "cold": [(g, calls[k]["cw"]) for g, k in cold], "ticks": ticks}


def summarize_flow(fl: dict) -> dict:
    """The figures of one transcript: fresh-start cost, the context at the end
    of each unit (a commit), at each handoff and stop, the calls per unit."""
    calls = fl["calls"]
    first_edit = next((i for i, d in enumerate(calls) if any(t in EDIT_TOOLS for t in d["tools"])), None)
    unit_end, unit_len, handoff, stop, last_commit = [], [], [], [], -1
    for i, d in enumerate(calls):
        cmds = [re.split(r"<<-?\s*['\"]?\w+", c)[0] for c in d["cmds"]]   # a heredoc's body is text, not a command
        if any(COMMIT.search(c) for c in cmds):
            unit_end.append(d["ctx"]); unit_len.append(i - last_commit); last_commit = i
        if any(HANDOFF.search(c) for c in cmds):
            handoff.append(d["ctx"])
        if any(STOP.search(c) for c in cmds):
            stop.append(d["ctx"])
    return {"briefed": fl["briefed"], "calls": len(calls), "first_call": calls[0]["ctx"] if calls else 0,
            "fresh": calls[first_edit]["ctx"] if first_edit not in (None, 0) else None,
            "max_ctx": max((d["ctx"] for d in calls), default=0),
            "ctxs": [d["ctx"] for d in calls], "unit_end": unit_end, "unit_len": unit_len,
            "handoff": handoff, "stop": stop, "cold": fl["cold"], "ticks": fl["ticks"]}


def prompt_source(rec: dict, text: str) -> str:
    """What started a prompt: tick (the keep-alive), typed (the owner), event
    (a background task's notification), peer (another session or a sub-agent's
    hand-back), continue (the harness's auto-continuation)."""
    if text.startswith("[tick]"):
        return "tick"
    kind = (rec.get("origin") or {}).get("kind")
    return {"human": "typed", "task-notification": "event", "peer": "peer", "auto-continuation": "continue"}.get(kind, kind or "other")


def read_prompts(path: str) -> list[dict]:
    """The prompts of one transcript, each with the calls it caused: a prompt is
    a user record that carries an `origin` (tool results do not); the calls
    after it, until the next prompt, are its. Tokens are the sum over its calls
    of input + cache-write + cache-read (what each call read), a response
    counted once; sub-agent responses are left out."""
    prompts: list[dict] = []
    cur = None
    with open(path) as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("isSidechain") or rec.get("type") not in ("user", "assistant") or not rec.get("timestamp"):
                continue
            when = parse_time(rec["timestamp"])
            msg = rec.get("message")
            if not isinstance(msg, dict):
                continue
            if rec["type"] == "user":
                if not isinstance(rec.get("origin"), dict) or "kind" not in rec["origin"]:
                    continue
                c = msg.get("content")
                text = c if isinstance(c, str) else " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text") if isinstance(c, list) else ""
                cur = {"source": prompt_source(rec, text.lstrip()), "start": when, "end": when, "calls": 0, "tokens": 0, "ids": {}}
                prompts.append(cur)
                continue
            use = msg.get("usage")
            if not use or cur is None:
                continue
            key = msg.get("id") or rec.get("uuid")
            vals = cur["ids"].setdefault(key, [0, 0, 0])
            for i, f in enumerate(("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")):
                vals[i] = max(vals[i], int(use.get(f) or 0))
            cur["end"] = when
    for p in prompts:
        p["calls"] = len(p["ids"])
        p["tokens"] = sum(sum(v) for v in p["ids"].values())
        del p["ids"]
    return prompts


def prompts_report(by_name: dict) -> None:
    print(f"{'SESSION':<22}{'SOURCE':<10}{'PROMPTS':>8}{'CALLS':>8}{'TOKENS':>14}{'TOK/CALL':>10}{'WALL-MIN':>10}")
    total: dict = {}
    for name, ps in sorted(by_name.items()):
        rows: dict = {}
        for p in ps:
            r = rows.setdefault(p["source"], [0, 0, 0, 0.0])
            r[0] += 1; r[1] += p["calls"]; r[2] += p["tokens"]; r[3] += (p["end"] - p["start"]).total_seconds() / 60
        for src, r in sorted(rows.items(), key=lambda kv: -kv[1][2]):
            print(f"{name:<22}{src:<10}{r[0]:>8}{r[1]:>8}{r[2]:>14,}{r[2] // max(r[1], 1):>10,}{r[3]:>10.0f}")
            t = total.setdefault(src, [0, 0, 0, 0.0])
            for i in range(4):
                t[i] += r[i]
    print()
    for src, r in sorted(total.items(), key=lambda kv: -kv[1][2]):
        print(f"{'all':<22}{src:<10}{r[0]:>8}{r[1]:>8}{r[2]:>14,}{r[2] // max(r[1], 1):>10,}{r[3]:>10.0f}")


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0


def break_even(x: float, calls_left: float) -> float:
    """The context above which restarting fresh beats going on, for `calls_left`
    more calls: going on costs READ_X x (C - X) a call more than a fresh start
    that has read X; the restart costs WRITE_X x X once."""
    return x * (1 + WRITE_X / (READ_X * max(calls_left, 1)))


def k(n: float) -> str:
    return f"{n / 1000:.0f}k"


def flow_line(name: str, parts: list[dict], x: float, y: float) -> str:
    n = sum(p["calls"] for p in parts)
    ends = [c for p in parts for c in p["unit_end"]]
    hs = [c for p in parts for c in p["handoff"] + p["stop"]]
    cold = [c for p in parts for c in p["cold"]]
    over = sum(1 for p in parts for c in p["ctxs"] if c > y)
    return (f"flow: {len(parts)} start(s), {n} calls, fresh start {k(median([p['fresh'] for p in parts if p['fresh']]))} "
            f"(first call {k(median([p['first_call'] for p in parts]))}); ctx at unit ends {'/'.join(k(c) for c in ends) or '-'}; "
            f"at handoff/stop {'/'.join(k(c) for c in hs) or '-'}; max {k(max(p['max_ctx'] for p in parts))}; "
            f"cold resumes {len(cold)} ({sum(c for _, c in cold):,} written); ticks {sum(p['ticks'] for p in parts)}; "
            f"calls past the {k(y)} line {over} of {n}")


def flow_report(by_name: dict, line_only: bool) -> None:
    allparts = [p for ps in by_name.values() for p in ps]
    starts = [p for p in allparts if p["briefed"] and p["fresh"]]
    x = median([p["fresh"] for p in starts]) or 40000
    lens = [u for p in allparts for u in p["unit_len"]]
    n_unit = median(lens) or 20
    y = break_even(x, n_unit)
    if line_only:
        for name, ps in by_name.items():
            print(f"{name}: {flow_line(name, ps, x, y)}")
        return
    print(f"{'SESSION':<22}{'STARTS':>7}{'CALLS':>7}{'FRESH':>7}{'MAXCTX':>8}{'OVER':>6}{'COLD':>5}{'COLD-WRITE':>12}{'TICKS':>6}  CTX AT UNIT ENDS / HANDOFF+STOP")
    for name, ps in sorted(by_name.items(), key=lambda kv: -sum(p["calls"] for p in kv[1])):
        n = sum(p["calls"] for p in ps)
        cold = [c for p in ps for c in p["cold"]]
        ends = [c for p in ps for c in p["unit_end"]]
        hs = [c for p in ps for c in p["handoff"] + p["stop"]]
        fresh = median([p["fresh"] for p in ps if p["fresh"]])
        over = sum(1 for p in ps for c in p["ctxs"] if c > y)
        print(f"{name:<22}{len(ps):>7}{n:>7}{k(fresh):>7}{k(max(p['max_ctx'] for p in ps)):>8}{over:>6}{len(cold):>5}{sum(c for _, c in cold):>12,}"
              f"{sum(p['ticks'] for p in ps):>6}  {'/'.join(k(c) for c in ends) or '-'} | {'/'.join(k(c) for c in hs) or '-'}")
    print()
    fs = sorted(p["fresh"] for p in starts)
    fc = sorted(p["first_call"] for p in allparts if p["briefed"])
    print(f"First call of a briefed start: median {k(median(fc))}. Context at the first edit: quartiles {k(fs[len(fs) // 4])} / {k(x)} / {k(fs[3 * len(fs) // 4])} ({len(fs)} starts).")
    print(f"The rule it tests: a fresh start costs X = {k(x)} of context (median over {len(starts)} briefed starts: the context at the first edit,")
    print(f"i.e. the first call plus the reads of brief, status file and named files). Going on at context C costs {READ_X} x (C - X) more per call than starting fresh;")
    print(f"starting fresh costs {WRITE_X} x X once (a cache write). So for L calls to go in the unit, restart when C > X (1 + {WRITE_X / READ_X:.0f} / L).")
    print(f"The median unit is {n_unit} calls (commit to commit, {len(lens)} units): Y = {k(y)}. At L = 10 calls: {k(break_even(x, 10))}; L = 40: {k(break_even(x, 40))}.")
    print("A unit's end should fall at the first commit after the context passes Y; OVER counts the calls made past it.")


def _week(root: str):
    calls, reads = read_week(root)
    return calls, week_windows(reads)


def main() -> int:
    ap = argparse.ArgumentParser(description="Tokens per Claude Code session, from the transcripts.")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--project", default=".")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--flow", action="store_true", help="how each session's context ran, and the rule it tests")
    ap.add_argument("--line", action="store_true", help="with --flow: the one status-file line per named session")
    ap.add_argument("--prompts", action="store_true", help="tokens, calls and wall time per prompt, by what started it")
    ap.add_argument("--units", action="store_true", help="each named session's usage split into units (a unit ends at a commit)")
    ap.add_argument("--fit", action="store_true", help="weighted tokens per point of the weekly limit, fitted from usage.sh's readings")
    a = ap.parse_args()
    root = os.path.expanduser("~/.claude/projects")
    if a.fit and not a.units:
        fit_report(fit_week(*_week(root)))
        return 0
    since = parse_time(a.since) if a.since else None
    until = parse_time(a.until) if a.until else None
    common = subprocess.run(["git", "-C", a.project, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True).stdout.strip()
    main_dir = os.path.dirname(common) if common else os.path.abspath(a.project)
    tdir = os.path.expanduser("~/.claude/projects/" + re.sub(r"[/.]", "-", main_dir))
    record = os.path.join(state_dir(), os.path.basename(main_dir), "sessions.tsv")
    by_id = {}
    if os.path.exists(record):
        for ln in open(record):
            parts = ln.rstrip("\n").split("\t")
            if len(parts) >= 2:
                by_id[parts[1]] = parts[0]
    if a.names:
        unknown = [n for n in a.names if n not in by_id.values()]
        if unknown:
            print(f"not in {record}: {', '.join(unknown)}", file=sys.stderr)
            return 2
        files = [os.path.join(tdir, i + ".jsonl") for i, n in by_id.items() if n in a.names]
    else:
        files = sorted(glob.glob(os.path.join(tdir, "*.jsonl")))
    if a.units:
        if not a.names:
            print("--units needs the session NAME(s)", file=sys.stderr)
            return 2
        fits = fit_week(*_week(root))
        med, lo, hi = fit_summary(fits)
        for n in a.names:
            units_report(n, read_units([os.path.join(tdir, i + ".jsonl") for i, m in by_id.items() if m == n]), med or None)
        if med:
            print(f"WEEK% = weighted / {med / 1e6:.2f}M, a fit (--fit: {len(fits)} window(s), {lo / 1e6:.2f}-{hi / 1e6:.2f}M per 1%)")
        return 0
    if a.prompts:
        by_name = {}
        for f in files:
            if os.path.exists(f):
                ps = read_prompts(f)
                if ps:
                    by_name.setdefault(by_id.get(os.path.basename(f)[:-6], os.path.basename(f)[:8]), []).extend(ps)
        if not by_name:
            print("no transcripts", file=sys.stderr)
            return 1
        prompts_report(by_name)
        return 0
    if a.flow or a.line:
        by_name: dict = {}
        for f in files:
            if not os.path.exists(f):
                continue
            sid = os.path.basename(f)[:-6]
            part = summarize_flow(read_flow(f))
            if part["calls"]:
                by_name.setdefault(by_id.get(sid, sid[:8]), []).append(part)
        if not by_name:
            print("no transcripts", file=sys.stderr)
            return 1
        flow_report(by_name, a.line)
        return 0
    rows, total = [], [0] * 5
    for f in files:
        if not os.path.exists(f):
            continue
        sid = os.path.basename(f)[:-6]
        resp = {}
        for g in with_subagents(f):
            resp.update(read_responses(g, since, until))
        if not resp:
            continue
        sums = [sum(v[i] for v in resp.values()) for i in range(4)] + [len(resp)]
        name = by_id.get(sid, sid[:8])
        if sum(1 for v in by_id.values() if v == name) > 1:
            name += f" ({sid[:8]})"      # a name restarted fresh has several ids
        rows.append((name, sums))
        total = [x + y for x, y in zip(total, sums)]
    print(f"{'SESSION':<22}{'FRESH-IN':>12}{'CACHE-WRITE':>14}{'CACHE-READ':>14}{'OUTPUT':>12}{'TURNS':>8}")
    for name, s in sorted(rows, key=lambda r: -r[1][2]):
        print(f"{name:<22}{s[0]:>12,}{s[1]:>14,}{s[2]:>14,}{s[3]:>12,}{s[4]:>8,}")
    print(f"{'total':<22}{total[0]:>12,}{total[1]:>14,}{total[2]:>14,}{total[3]:>12,}{total[4]:>8,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
