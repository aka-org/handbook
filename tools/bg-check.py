#!/usr/bin/env python3
"""Refuses a wait command sent to the background with a shell `&`.

usage: bg-check.py     a "PreToolUse" hook on Bash (roles/common.json); stdin
is the hook's JSON (`tool_input.command`)

`wait.sh`, `pr-watch.sh`, `state.sh watch` and `state.sh wait` end by printing one line
and exiting, and the session acts on that line. Run with a trailing `&` the
command is untracked: Claude Code never learns it finished, so the line wakes
no one (a merge went unseen this way). The Bash tool's own
`run_in_background` tracks the command and wakes the session when it exits.
The hook exits 2 with that advice on stderr, which Claude Code shows the
model and which blocks the call; every other command passes.
"""
import json, re, sys

WAITS = re.compile(r"\bwait\.sh|pr-watch\.sh|state\.sh\s+(?:watch|wait)\b")


def segments(cmd: str):
    """The unquoted pieces of cmd split at ; | newline && || and a lone &,
    each as (text, ended_by_lone_ampersand)."""
    out, cur, q, i = [], [], None, 0
    while i < len(cmd):
        c = cmd[i]
        if q:
            cur.append(c)
            if c == q:
                q = None
        elif c in "'\"":
            q = c
            cur.append(c)
        elif c == "\\" and i + 1 < len(cmd):
            cur.append(cmd[i:i + 2])
            i += 1
        elif c == "&":
            nxt = cmd[i + 1] if i + 1 < len(cmd) else ""
            prev = cmd[i - 1] if i else ""
            if nxt == "&":
                out.append(("".join(cur), False)); cur = []; i += 1
            elif prev in "<>" or nxt == ">":
                cur.append(c)  # 2>&1, &> file
            else:
                out.append(("".join(cur), True)); cur = []
        elif c in ";|\n":
            out.append(("".join(cur), False)); cur = []
            if c == "|" and i + 1 < len(cmd) and cmd[i + 1] == "|":
                i += 1
        else:
            cur.append(c)
        i += 1
    out.append(("".join(cur), False))
    return out


def offending(cmd: str) -> bool:
    return any(amp and WAITS.search(text) for text, amp in segments(cmd))


def main() -> int:
    try:
        cmd = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    except (ValueError, AttributeError):
        return 0
    if isinstance(cmd, str) and offending(cmd):
        print("Refused: a wait command (wait.sh, pr-watch.sh, state.sh watch, state.sh wait) must not end in `&`: "
              "the shell's background is untracked, so its line never wakes you. Run the same command "
              "without `&` and set the Bash tool's run_in_background to true (sessions.md, 'The merge watch').",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
