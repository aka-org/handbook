#!/usr/bin/env python3
"""Keeps a session watching its own open pull requests.

usage (hooks, from roles/common.json; stdin is the hook's JSON):
  pr-guard.py opened   a "PostToolUse" hook on Bash: when the command ran
                       `ghpr open` or `gh pr create` and its output names a
                       pull request, adds to the context the `pr-watch.sh`
                       command to start now as a background Bash command
  pr-guard.py stop     a "Stop" hook: refuses the stop while one of the
                       session's open pull requests has no `pr-watch.sh`
                       running under the session, naming the pull request
                       and the command
  pr-guard.py start    a "SessionStart" hook: lists the session's open pull
                       requests and adds "start the watch" for each, so a
                       restart picks up the watches its earlier run had
  pr-guard.py list     by hand: the session's open pull requests, each with
                       "watched" or the command; run from within a session

Why a hook and not `ghpr` itself: a watch wakes only the session that
started it, as its own background Bash command (sessions.md, "The merge
watch"). So `ghpr` cannot start it; the hooks make sure the session does.

The session's open pull requests: the branches of its worktrees, each asked
with `gh pr list --head <branch> --state open`. Its worktrees are the
directories its status file's first lines name (`../handbook-x`,
`~/repos/pokechamps-y`; the status file is the main checkout's
`notes/status/<name>.md`) and every `<REPOS_DIR>/<repo>-<name>` directory,
kept when it is a linked worktree (its `.git` is a file) on a branch other
than `main`. The session's name is its claude process's `-n` argument, else
the tmux window's name without its `!` or `+` mark.

"Has a watch": a process under the session's claude process (any depth)
whose command line runs `pr-watch.sh` on that number (with `-R`, on that
repository). The claude process is the hook's nearest ancestor whose
program is `claude`: Claude Code runs hooks and Bash-tool commands as its
children, and a background command stays one until it exits (measured; the
same tree keepalive.py reads).

The stop guard lets a pull request go when the status file's `Waits on:`
line names it (`#<n>`) and says it is a hand-off: "handed to ops", "handoff",
"hand-off", "restart" or `/steward` (sessions.md, "Who owns a pull request"). A name
without one of those words is a session still running, which keeps its own
watch, so the guard refuses. It refuses once per stop: when Claude Code reports the stop is
already a continuation after this refusal (`stop_hook_active`), it lets the
stop through, so a guard that cannot be satisfied never loops. Every
failure to read (no gh, no network, no status file) lets the stop through
and adds nothing: the hooks remind, they never block on their own errors.

Reads: /proc, the status file, `git` in each worktree, `gh pr list`.
Writes: nothing.
"""
import json, os, re, subprocess, sys
from pathlib import Path

WATCH = "~/repos/handbook/tools/pr-watch.sh"
OPENS = re.compile(r"\bghpr\s+open\b|\bgh\s+pr\s+create\b")
PR_URL = re.compile(r"github\.com/([\w.-]+/[\w.-]+)/pull/(\d+)")
WATCH_RUN = re.compile(r"pr-watch\.sh((?:\s+-[Rith]\s*\S+)*)\s+(\d+)\b")


def watch_command(slug: str, n: int) -> str:
    return f"{WATCH} -R {slug} {n}"


# ---- the process tree ----------------------------------------------------

def proc_table() -> dict[int, tuple[int, str]]:
    """pid -> (parent pid, command line) for every process, from /proc."""
    out = {}
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            stat = (d / "stat").read_text()
            ppid = int(stat.rsplit(")", 1)[1].split()[1])
            args = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
        except (OSError, ValueError, IndexError):
            continue
        out[int(d.name)] = (ppid, args)
    return out


def claude_pid(table: dict, start: int) -> int | None:
    """The nearest ancestor of `start` whose program is `claude`."""
    pid, seen = start, set()
    while pid and pid not in seen and pid in table:
        seen.add(pid)
        ppid, args = table[pid]
        prog = args.split(" ", 1)[0]
        if os.path.basename(prog) == "claude":
            return pid
        pid = ppid
    return None


def descendants(table: dict, root: int) -> list[str]:
    """The command lines of every process under `root`."""
    kids: dict[int, list[int]] = {}
    for pid, (ppid, _) in table.items():
        kids.setdefault(ppid, []).append(pid)
    out, todo = [], list(kids.get(root, []))
    while todo:
        pid = todo.pop()
        out.append(table[pid][1])
        todo.extend(kids.get(pid, []))
    return out


def watched(cmdlines: list[str]) -> set[tuple[str | None, int]]:
    """(repository or None when -R is not given, number) of each running watch."""
    out = set()
    for line in cmdlines:
        for m in WATCH_RUN.finditer(line):
            r = re.search(r"-R\s*([\w.-]+/[\w.-]+)", m.group(1))
            out.add((r.group(1) if r else None, int(m.group(2))))
    return out


def has_watch(slug: str, n: int, running: set) -> bool:
    return (slug, n) in running or (None, n) in running


# ---- the session ----------------------------------------------------------

def session_name(claude_args: str) -> str:
    m = re.search(r"(?:^|\s)(?:-n|--name)[ =](\S+)", claude_args)
    if m:
        return m.group(1)
    pane = os.environ.get("TMUX_PANE")
    if pane:
        r = subprocess.run(["tmux", "display-message", "-p", "-t", pane, "#{window_name}"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip().rstrip("!+")
    return os.environ.get("STATE_SESSION", "")


def main_checkout(directory: str) -> Path | None:
    r = subprocess.run(["git", "-C", directory, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True)
    return Path(r.stdout.strip()).parent if r.returncode == 0 else None


def repos_dir() -> Path:
    here = Path(__file__).resolve().parent
    r = subprocess.run(["bash", "-c", f". '{here}/config.sh' && printf %s \"$REPOS_DIR\""],
                       capture_output=True, text=True)
    return Path(r.stdout or Path.home() / "repos")


def status_text(project_dir: str, name: str) -> str:
    top = main_checkout(project_dir) if project_dir else None
    try:
        return (top / "notes/status" / f"{name}.md").read_text() if top and name else ""
    except OSError:
        return ""


def worktrees(name: str, status: str, repos: Path) -> list[Path]:
    """The session's linked worktrees: those its status file's opening lines
    name, and every <repos>/<repo>-<name>."""
    found = []
    head = "\n".join(status.splitlines()[:8])
    for tok in re.findall(r"(?<![\w.~/-])(?:\.\./|~/|/)[\w./-]+", head):
        p = Path(os.path.expanduser(tok)) if not tok.startswith("../") else repos / tok[3:]
        found.append(p)
    if name:
        found += [p for p in repos.glob(f"*-{name}")]
    out = []
    for p in found:
        p = p.resolve()
        if p not in out and (p / ".git").is_file():
            out.append(p)
    return out


def open_prs(tree: Path) -> list[tuple[str, int]]:
    """(owner/repo, number) of each open pull request from the worktree's branch."""
    b = subprocess.run(["git", "-C", str(tree), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    branch = b.stdout.strip()
    if b.returncode or branch in ("", "HEAD", "main", "master"):
        return []
    try:
        r = subprocess.run(["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "url"],
                           cwd=tree, capture_output=True, text=True, timeout=15)
        rows = json.loads(r.stdout) if r.returncode == 0 else []
    except (subprocess.SubprocessError, OSError, ValueError):
        return []
    out = []
    for row in rows:
        m = PR_URL.search(row.get("url", ""))
        if m:
            out.append((m.group(1), int(m.group(2))))
    return out


HANDOFF = re.compile(r"\bhand(?:ed|s)?\b|\bhand-?off\b|\brestart|/steward", re.I)


def handed_on(status: str) -> set[int]:
    """Numbers the status file's `Waits on:` line names (`#<n>`), when that
    line records a hand-off (HANDOFF) and not a wait of the running session."""
    for line in status.splitlines():
        if line.startswith("Waits on:") and HANDOFF.search(line):
            return {int(n) for n in re.findall(r"#(\d+)", line)}
    return set()


def session_state(data: dict) -> tuple[list[tuple[str, int]], set, set[int]]:
    """The session's open pull requests, its running watches, and the
    numbers its status file hands on."""
    table = proc_table()
    pid = claude_pid(table, os.getpid())
    args = table[pid][1] if pid else ""
    name = session_name(args)
    status = status_text(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd", ""), name)
    prs = []
    for tree in worktrees(name, status, repos_dir()):
        prs += [p for p in open_prs(tree) if p not in prs]
    running = watched(descendants(table, pid)) if pid else set()
    return prs, running, handed_on(status)


# ---- the hooks --------------------------------------------------------------

def on_opened(data: dict) -> dict | None:
    if data.get("tool_name") != "Bash":
        return None
    cmd = (data.get("tool_input") or {}).get("command", "")
    if not OPENS.search(cmd or ""):
        return None
    resp = data.get("tool_response")
    text = json.dumps(resp) if not isinstance(resp, str) else resp
    found = list(dict.fromkeys((m.group(1), int(m.group(2))) for m in PR_URL.finditer(text)))
    if not found:
        return None
    lines = [f"start `{watch_command(s, n)}` now as a background Bash command (run_in_background)"
             for s, n in found]
    note = ("A pull request is open: " + "; ".join(lines) +
            ". It wakes this session at the merge, a conflict or a red check (sessions.md, 'The merge watch').")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}


def on_stop(data: dict, state=session_state) -> dict | None:
    if data.get("stop_hook_active"):
        return None
    prs, running, handed = state(data)
    bare = [(s, n) for s, n in prs if not has_watch(s, n, running) and n not in handed]
    if not bare:
        return None
    what = "; ".join(f"{s}#{n}: `{watch_command(s, n)}`" for s, n in bare)
    return {"decision": "block", "reason":
            "Start the watch again: your open pull request has no watch running: " + what + ". Run it as a "
            "background Bash command (run_in_background) and keep it while you work. The status file's "
            "`Waits on:` line passes the guard only for a restart or a hand-off (it names `#<n>` and says "
            "\"handed to ops\", \"handoff\" or \"restart\"; sessions.md, 'Who owns a pull request'), "
            "never as a way to wait on the owner while you still run."}


def on_start(data: dict, state=session_state) -> dict | None:
    prs, running, _ = state(data)
    bare = [(s, n) for s, n in prs if not has_watch(s, n, running)]
    if not bare:
        return None
    what = "; ".join(f"{s}#{n}: `{watch_command(s, n)}`" for s, n in bare)
    note = ("This session's open pull requests have no watch running (a restart ends them): start the watch "
            "for each now, as a background Bash command (run_in_background): " + what + ".")
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": note}}


def main() -> int:
    kind = sys.argv[1] if len(sys.argv) == 2 else ""
    if kind == "list":
        prs, running, handed = session_state({"cwd": os.getcwd()})
        for s, n in prs:
            mark = "watched" if has_watch(s, n, running) else "handed on" if n in handed else watch_command(s, n)
            print(f"{s}#{n} {mark}")
        if not prs:
            print("no open pull requests from this session's worktrees")
        return 0
    hooks = {"opened": on_opened, "stop": on_stop, "start": on_start}
    if kind not in hooks:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        out = hooks[kind](data)
    except Exception:  # a reminder never breaks the session on its own error
        return 0
    if out:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
