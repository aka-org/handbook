#!/bin/bash
# tools/sessions.sh [--dry-run] [--detach] [--fresh NAME [--force]] <project> [NAME...]
# tools/sessions.sh --stop NAME [--dirty-ok] [--stop-tasks] [<project>]
# tools/sessions.sh --list [<project>]
# tools/sessions.sh --peek NAME [--peek NAME]... [-n LINES] [<project>]
# tools/sessions.sh --help
#
# Opens a project's Claude Code sessions in one tmux session named after
# the project (the basename of its main checkout: ~/repos/myapp ->
# `myapp`), one window per session, named after it (sessions-driver.md: one
# name for the brief, the status file, the worktree, the window and the
# session). Each project gets its own tmux session; `Ctrl-b s` switches
# between them. Run from a WSL shell; running it again re-attaches and
# reopens any window that was closed. Every run also opens a window named
# `store`, when the tmux session has none, which serves the owner's reading
# store (STORE_DIR) on 127.0.0.1:STORE_PORT (tools/store-server.sh).
#
# <project> is the project's main checkout or any worktree of it, or the
# project's name (a directory under REPOS_DIR); the notes are read from the
# main checkout's notes/. When it is left out, or is a directory that is no
# project (`cs` passes the current directory), the project is the one whose
# notes/ hold a brief for the NAME given (it must be exactly one), else the
# only project under REPOS_DIR with briefs; otherwise the projects are listed
# and nothing starts. A first NAME that is a project's name, after a
# directory that is no project, is taken as the project (`cs myapp`).
#
# Which sessions: one per brief in notes/ (`next_agent_brief_<name>.md`).
#   - A session with a conversation is resumed (`claude -r <id>`). Its id
#     comes from the record below; a session not recorded yet is found by
#     its conversation's first message naming its brief (the newest such
#     conversation of this project), and recorded.
#   - A session with no conversation is started only when NAME is given on
#     the command line: `claude --session-id <new id> -n <name> "Read
#     notes/next_agent_brief_<name>.md and start."`, its id recorded first.
#     Without NAME, its window holds a shell saying how to start it.
#   - A session already running outside this tmux session (a live process
#     in ~/.claude/sessions/ with its id) is not started again: its window
#     says where it runs.
#   - A retired session -- its status file's first line ends in
#     "-- closed" (`notes/status/<name>.md`) -- gets no window and is never
#     resumed, even when named; its brief stays in notes/ until the phase
#     close archives it. The sessions named `driver` and `ops` are
#     never retired (sessions.md: they are stopped, not closed): a
#     "-- closed" line in their status file is reported as a mistake to
#     fix and otherwise ignored.
# NAME... limits the run to those sessions. A window holding only such a
# note is replaced in place on the next run, so the session starts once it
# can; when the run happens inside that very window, its replacement comes
# last, so the run finishes first.
#
# Role: a "Role: driver|ops|worker" line in the brief, else by name --
# `driver` -> driver, `ops` -> ops, any other name -> worker. The session
# starts with that role's settings file (`--settings`): the handbook's
# roles/<role>.json plus the project's `.claude/roles/project.json` and
# `ops/project.env` (both optional; a project without them gets the base
# rules), merged by tools/roles.py into <STATE_DIR>/<project>/roles/.
#
# Model: `--model` from a "Model: opus|sonnet|haiku" line in the brief,
# else the role's -- Opus for the driver and workers (judgement work),
# Sonnet for ops (routine operations); a resumed session takes it too.
#
# Before any session starts, ~/repos/handbook (the rules every session
# loads) is fast-forwarded from GitHub when it is clean and on `main`.
#
# --dry-run prints what it would do and changes nothing; --detach opens
# the windows without attaching to them.
#
# --fresh NAME restarts a long-running session on a new conversation: it
# starts `claude --session-id <new id>` on the brief (first prompt "Read
# the brief and your status file, and continue") and records the new id in
# place of the old one, so later runs resume the fresh conversation. It
# works on a session that is not running; a running one (a live process
# with the recorded id) is first stopped as --stop does, after a yes typed
# at the terminal; without a terminal (another session's tool call) it is
# refused with a message and nothing changes. With --force the yes is not
# asked and the stop is --stop --stop-tasks (for a driver's tool call or a
# session that stopped answering; the driver's role asks the owner first).
# A window that only holds the
# shell of an ended session is replaced. The old transcript stays on disk.
# NAME is the only session the run touches.
#
# --stop NAME ends a running session cleanly: its input box is cleared
# (refused when text stays there), `/exit` is typed into its window, its claude process is waited for (up to 60 seconds), and only then
# is the window closed; a session that doesn't exit (a prompt waiting on a
# choice) is left running, said so, and its window kept. Its record stays,
# so a later run resumes it (or `--fresh` starts it anew). Before that it
# looks at the session's worktrees (directories `<repo>-NAME` and
# `<repo>-NAME-*` under REPOS_DIR): when one has uncommitted changes, it
# lists them and asks at the terminal; without a terminal (another
# session's tool call) it refuses, so the session can be asked to commit
# first, unless --dirty-ok is given. The session
# whose own window runs this command is never stopped, so the driver
# cannot end itself; a session running outside tmux is not stopped either.
# A session with background tasks (a dev server, a watch, a heavy job) makes
# Claude Code ask "Background work is running ... Exit and stop tasks / Move
# to background and exit / Stay" when it exits. --stop recognises that dialog,
# answers Stay (Escape), lists the tasks and refuses (exit 1): the session is to
# stop its own tasks first (sessions.md), because stopping them kills a
# heavy job or a merge watch half-way. With --stop-tasks it answers "Exit and
# stop tasks" instead (the driver's role asks the owner before that form).
# When every task is a `state.sh watch` (the driver's event watch: it only
# reads, and a fresh start re-arms it and reads `state.sh tail`), it answers
# "Exit and stop tasks" without --stop-tasks. A task counts as that watch when
# the claude process's child shells are as many as the dialog's task lines
# and each runs `state.sh watch`.
#
# --peek NAME prints, in one call, what the driver otherwise reads with
# three: the session's state (running or stopped, and busy / idle from
# `claude agents --json`), its window (found with or without the "!" or "+"
# mark tmux shows before its name), its status file's Updated: and Waits on:
# lines and its "Waiting on the user" items, the last LINES (default 15)
# lines of its transcript (blank lines and rules left out), and apart from
# them its input box: text typed there and not sent is nobody's message yet.
# Read-only; repeat --peek for several sessions.
#
# --list prints each session of the project (a brief in notes/ or a record):
# its state -- `running` (a live claude process with the recorded id),
# `stopped` (no live process; `no conversation yet` when it never started)
# or `closed` (its status file says "-- closed") -- and its window.
#
# The cap: a session other than the driver (a brief whose role is not
# driver) is started or resumed only while fewer than MAX_SESSIONS such
# sessions are running (live claude processes with a recorded id, counted
# when the run starts and once per session it starts; windows are not
# counted). Over the cap the start is refused with a message and exit
# status 1. MAX_SESSIONS comes from the workstation config (default 2).
# --detach needs a NAME: the driver starts sessions one by one, never
# every brief at once.
#
# A window whose pane runs no claude process (the shell left after a session
# exited, or a note) counts as holding no session: a start or resume
# replaces its pane instead of reporting "window open".
#
# Environment: SESSIONS_CMD, how the windows' notes tell you to start a
# session (default: this script with the project dir); a project's own
# wrapper sets it to its shorter command. CLAUDE_CMD, the claude command
# line (default `claude`; a test sets a stand-in).
#
# Reads: notes/next_agent_brief_*.md, notes/status/*.md (first lines),
# ~/.claude/projects/<project>/*.jsonl (first messages only),
# ~/.claude/sessions/*.json, the workstation settings (tools/config.sh).
# Writes: the record <STATE_DIR>/<project>/sessions.tsv (name, session id), the tmux
# session, ~/repos/handbook (fast-forward only; not on --list or --stop).
set -u
if [ "${1:-}" = --help ] || [ "${1:-}" = -h ]; then
  sed -n '2,/^set -u/{/^set -u/d;s/^# \{0,1\}//;p}' "$0"; exit 0
fi
PEEK=(); PEEK_LINES=15; DIRTY_OK=false; STOP_TASKS=false; FORCE=false; DRY=false; ATTACH=true; DIR=""; names=(); FRESH=""; STOP=""; LIST=false
while [ $# -gt 0 ]; do
  a=$1; shift
  case "$a" in
    --dry-run) DRY=true ;;
    --detach) ATTACH=false ;;
    --fresh) [ $# -gt 0 ] || { echo "--fresh needs a session name" >&2; exit 2; }; FRESH=$1; shift ;;
    --stop) [ $# -gt 0 ] || { echo "--stop needs a session name" >&2; exit 2; }; STOP=$1; shift ;;
    --list) LIST=true ;;
    --peek) [ $# -gt 0 ] || { echo "--peek needs a session name" >&2; exit 2; }; PEEK+=("$1"); shift ;;
    -n) [ $# -gt 0 ] && [ "${1//[0-9]/}" = "" ] || { echo "-n needs a number" >&2; exit 2; }; PEEK_LINES=$1; shift ;;
    --dirty-ok) DIRTY_OK=true ;;
    --stop-tasks) STOP_TASKS=true ;;
    --force) FORCE=true ;;
    -*) echo "unknown option: $a" >&2; exit 2 ;;
    *) if [ -z "$DIR" ]; then DIR=$a; else names+=("$a"); fi ;;
  esac
done
[ -z "$FRESH" ] || names=("$FRESH")
[ -z "$STOP" ] || names=("$STOP")
[ ${#PEEK[@]} -eq 0 ] || { names=("${PEEK[0]}"); LIST=true; }
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/config.sh"
main_of() { local m; m=$(git -C "$1" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) && m=$(dirname "$m") && [ -d "$m/notes" ] && echo "$m"; }
MAIN=""
if [ -n "$DIR" ] && [ -d "$DIR" ]; then MAIN=$(main_of "$DIR")
elif [ -n "$DIR" ] && [ -d "$REPOS_DIR/$DIR" ]; then MAIN=$(main_of "$REPOS_DIR/$DIR")
elif [ -n "$DIR" ]; then echo "no project or directory '$DIR' (projects are directories under $REPOS_DIR)" >&2; exit 2
fi
if [ -z "$MAIN" ] && [ ${#names[@]} -gt 0 ] && [ -z "$FRESH$STOP" ] && [ -d "$REPOS_DIR/${names[0]}" ]; then
  # `cs myapp` from outside a project: cs passes "." and then the name.
  MAIN=$(main_of "$REPOS_DIR/${names[0]}") && names=("${names[@]:1}")
fi
if [ -z "$MAIN" ]; then
  # The project from a session name, else the only project with briefs.
  pick=() all_p=()
  for d in "$REPOS_DIR"/*/; do
    m=$(main_of "$d") || continue; [ "$m" = "${d%/}" ] || continue
    ls "$m"/notes/next_agent_brief_*.md >/dev/null 2>&1 || continue
    all_p+=("$m")
    [ ${#names[@]} -gt 0 ] && [ -e "$m/notes/next_agent_brief_${names[0]}.md" ] && pick+=("$m")
  done
  if [ ${#names[@]} -gt 0 ] && [ ${#pick[@]} -eq 1 ]; then MAIN=${pick[0]}
  elif [ ${#names[@]} -eq 0 ] && [ ${#all_p[@]} -eq 1 ]; then MAIN=${all_p[0]}
  else
    echo "which project?${names[0]:+ (a brief for ${names[0]} is in ${#pick[@]} of them)} Give one of:" >&2
    for m in "${all_p[@]}"; do echo "  $(basename "$m")  ($m)" >&2; done
    echo "usage: $0 --help" >&2; exit 2
  fi
fi
PROJECT=$(basename "$MAIN")
TMUX_SESSION=$PROJECT
STATE="$STATE_DIR/$PROJECT/sessions.tsv"
PROJECTS="$HOME/.claude/projects/$(echo "$MAIN" | sed 's#[/.]#-#g')"
HANDBOOK=$HANDBOOK_DIR
START=${SESSIONS_CMD:-"$(cd "$(dirname "$0")" && pwd)/$(basename "$0") $MAIN"}
CLAUDE=${CLAUDE_CMD:-claude}
if $ATTACH || [ -n "$STOP" ] || $LIST; then DETACHED=false; else DETACHED=true; fi
if $DETACHED && [ ${#names[@]} -eq 0 ]; then
  echo "--detach needs the NAME of the session to start" >&2; exit 2
fi

say() { echo "$*"; }
run() { if $DRY; then echo "  would: $*"; else "$@"; fi; }

# --- the handbook, current before anything reads it
if [ -z "$STOP" ] && ! $LIST && [ -d "$HANDBOOK/.git" ]; then
  branch=$(git -C "$HANDBOOK" symbolic-ref --short -q HEAD)
  if [ "$branch" = main ] && [ -z "$(git -C "$HANDBOOK" status --porcelain)" ]; then
    $DRY && say "handbook: would fast-forward" \
      || { git -C "$HANDBOOK" pull -q --ff-only && say "handbook: $(git -C "$HANDBOOK" log -1 --format='%h %s')"; } \
      || say "handbook: fast-forward failed, left as it is"
  else
    say "handbook: not fast-forwarded (on ${branch:-a detached HEAD} or has changes)"
  fi
fi

# --- names
if [ ${#names[@]} -gt 0 ]; then
  explicit=true
else
  explicit=false
  for f in "$MAIN"/notes/next_agent_brief_*.md; do
    [ -e "$f" ] || continue
    n=$(basename "$f" .md); names+=("${n#next_agent_brief_}")
  done
fi
[ ${#names[@]} -gt 0 ] || { say "no briefs in $MAIN/notes"; exit 0; }

mkdir -p "$(dirname "$STATE")"; touch "$STATE"
recorded() { awk -F'\t' -v n="$1" '$1 == n { id = $2 } END { print id }' "$STATE"; }
record() { $DRY || printf '%s\t%s\n' "$1" "$2" >> "$STATE"; }

# The newest conversation whose first message names the brief.
adopt() {
  python3 - "$PROJECTS" "$1" <<'EOF'
import json, os, re, sys
d, name = sys.argv[1], sys.argv[2]
pat = re.compile(r"next_agent_brief_" + re.escape(name) + r"\.md")
best = None
for f in os.listdir(d) if os.path.isdir(d) else []:
    if not f.endswith(".jsonl"):
        continue
    p = os.path.join(d, f)
    with open(p) as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") != "user":
                continue
            c = e.get("message", {}).get("content")
            t = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if isinstance(x, dict))
            if pat.search(t) and (best is None or os.path.getmtime(p) > best[0]):
                best = (os.path.getmtime(p), f[:-6])
            break
print(best[1] if best else "")
EOF
}

# The pid of a live process running the session, if any.
live_pid() {
  for f in "$HOME"/.claude/sessions/*.json; do
    [ -e "$f" ] || continue
    read -r sid pid < <(jq -r '"\(.sessionId) \(.pid)"' "$f" 2>/dev/null)
    [ "$sid" = "$1" ] && kill -0 "$pid" 2>/dev/null && { echo "$pid"; return; }
  done
}

# Every live claude pid recorded in ~/.claude/sessions/, one per line.
live_pids() {
  for f in "$HOME"/.claude/sessions/*.json; do
    [ -e "$f" ] || continue
    pid=$(jq -r '.pid' "$f" 2>/dev/null)
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && echo "$pid"
  done
}

# Prints 1 when a live claude process runs inside the process tree rooted at
# the given pid (a tmux pane's shell), else nothing.
# watch_only N: reads the command lines of a claude process's child shells
# (`ps -o args= --ppid PID`) on stdin; true when there are N of them, N > 0,
# and each runs `state.sh watch` (Claude Code runs a background command as
# `bash -c source <snapshot> ... eval '<command>' < /dev/null ...`).
watch_only() {
  awk -v n="$1" '
    /shell-snapshots/ { c++; if ($0 ~ /eval .(cd [^\047&;|]*&& *)?[^ \047]*state\.sh watch\047 /) w++ }
    END { exit !(n > 0 && c == n && w == n) }'
}
pane_has_claude() {
  ps -eo pid=,ppid= | awk -v root="$1" -v live="$(live_pids)" '
    BEGIN { n = split(live, a, "\n"); for (i = 1; i <= n; i++) if (a[i] != "") L[a[i]] = 1 }
    { par[$1] = $2 }
    END { for (p in L) { q = p; while (q + 0 > 1) { if (q == root) { print 1; exit } q = par[q] } } }'
}

# A Claude Code pane ends with its input box: a rule line, the input lines
# (the first one starts with "❯"), a rule line, then the status lines. On
# stdin a pane captured with its styles (`capture-pane -p -e`); `transcript`
# prints what is above the box, `input` the text typed in the box and not
# yet sent (nothing when it is empty: the dim placeholder hint an empty box
# shows is left out).
# With no box found, `transcript` prints the whole screen and `input` nothing.
pane_part() {
  awk -v part="$1" '
    BEGIN { rule = "────────────────────"; mark = "❯" }
    { raw = $0; t = raw; gsub(/\033\[2m[^\033]*/, "", t); gsub(/\033\[[0-9;]*m/, "", t); gsub(/\033\[[0-9;]*m/, "", raw)
      line[NR] = raw; typed[NR] = t; if (index(raw, rule) == 1) r[++k] = NR }
    END {
      top = 0; bottom = 0
      for (i = k; i > 1; i--) if (r[i] - r[i - 1] > 1 && index(line[r[i - 1] + 1], mark) == 1) {
        top = r[i - 1]; bottom = r[i]; break
      }
      if (part == "transcript") { last = top ? top - 1 : NR; for (i = 1; i <= last; i++) print line[i]; exit }
      for (i = top + 1; top && i < bottom; i++) {
        s = typed[i]; if (i == top + 1) s = substr(s, length(mark) + 1)
        gsub(/\302\240/, " ", s); sub(/^ +/, "", s); sub(/ +$/, "", s)
        if (s != "") print s
      }
    }'
}

# The tmux window of a session: "<window id> session|note <pane pid>", empty
# when none. Windows are found by id: a waiting one's name carries a leading
# "!" or "+". A window counts as `session` only while its pane runs a claude
# process; a note window, or the shell left behind by a session that
# exited, is `note`.
find_window() {
  local wid ph pid
  read -r wid ph pid < <(tmux list-windows -t "$TMUX_SESSION" -F '#{window_id} #{window_name} #{@placeholder} #{pane_pid}' 2>/dev/null \
    | awk -v n="$1" '{ w = $2; sub(/^[!+]/, "", w) } w == n { print $1, ($3 == "1" ? "note" : "session"), $4; exit }')
  [ -n "$wid" ] || return 0
  if [ "$ph" = session ] && [ -z "$(pane_has_claude "$pid")" ]; then ph=note; fi
  echo "$wid $ph $pid"
}

# How many sessions other than the driver have a live claude process (the
# recorded id of each name is looked up in ~/.claude/sessions/).
running_count() {
  local n c=0 id
  for n in $(cut -f1 "$STATE" | sort -u); do
    [ "$(role_of "$n")" = driver ] && continue
    id=$(recorded "$n")
    [ -n "$id" ] && [ -n "$(live_pid "$id")" ] && c=$((c + 1))
  done
  echo "$c"
}

# A "<Key>: <value>" line of the brief, lower-cased, if its value is one of
# the allowed words.
brief_line() {
  grep -m1 -ioE "^$2: *($3)\b" "$MAIN/notes/next_agent_brief_$1.md" 2>/dev/null | sed 's/.*: *//' | tr 'A-Z' 'a-z'
}

role_of() {
  local r
  r=$(brief_line "$1" Role 'driver|ops|worker')
  [ -n "$r" ] && { echo "$r"; return; }
  case "$1" in driver) echo driver ;; ops) echo ops ;; *) echo worker ;; esac
}

model_of() {
  local m
  m=$(brief_line "$1" Model 'opus|sonnet|haiku')
  [ -n "$m" ] && { echo "$m"; return; }
  case "$(role_of "$1")" in ops) echo sonnet ;; *) echo opus ;; esac
}

# The settings file for a role: the handbook's base rules (roles/<role>.json)
# merged with the project's fragment (.claude/roles/project.json) and its
# ops/project.env by tools/roles.py, written to <STATE_DIR>/<project>/roles/
# on every start. Prints its path (nothing when the generator fails, and the
# session then starts without role rules, said on stderr).
role_settings() {
  local out="$STATE_DIR/$PROJECT/roles/$1.json"
  $DRY || mkdir -p "$(dirname "$out")"
  local args=("$1" --project-fragment "$MAIN/.claude/roles/project.json" --env "$MAIN/ops/project.env")
  if $DRY; then
    python3 "$HERE/roles.py" "${args[@]}" >/dev/null 2>&1 && echo "$out"
  elif python3 "$HERE/roles.py" "${args[@]}" > "$out.tmp" 2>/dev/null && mv "$out.tmp" "$out"; then
    echo "$out"
  else
    rm -f "$out.tmp"; echo "$PROJECT: role rules for $1 not generated" >&2
  fi
}

# What a fresh start's first prompt adds per role: the driver arms its watch
# first (sessions-driver.md, "The driver's round", step 1), a rule a fresh
# driver has missed when it only read it.
first_extra() { [ "$1" = driver ] && printf ' First, start %s/tools/state.sh watch as a background Bash command, and start it again after each event.' "$HANDBOOK"; }
says_closed() { head -1 "$MAIN/notes/status/$1.md" 2>/dev/null | grep -qiE -- '-- *closed *$'; }
# Retired: the status file says closed and the session is a temporary one.
# The sessions named driver (standing) and ops (on demand) are only ever
# stopped; a temporary session may still carry `Role: ops` and be closed.
retired() {
  says_closed "$1" || return 1
  case "$1" in
    driver|ops) say "$1: notes/status/$1.md's first line says closed, but the $1 session is stopped, never closed: remove '-- closed' from that line (sessions.md)" >&2; return 1 ;;
  esac
  return 0
}

SELF_WINDOW=$( [ -n "${TMUX_PANE:-}" ] && tmux display-message -p -t "$TMUX_PANE" '#{session_name}:#{window_id}' 2>/dev/null)

# --- --list, --peek and --stop
if [ ${#PEEK[@]} -gt 0 ]; then
  agents=$(timeout 15 $CLAUDE agents --json 2>/dev/null)
  for n in "${PEEK[@]}"; do
    id=$(recorded "$n"); pid=""; [ -n "$id" ] && pid=$(live_pid "$id")
    if [ -n "$pid" ]; then
      st=$(jq -r --arg id "$id" '.[] | select(.sessionId == $id) | .status // empty' <<<"$agents" 2>/dev/null | head -1)
      st="running (pid $pid${st:+, $st})"
    elif retired "$n"; then st=closed
    else st=stopped; fi
    w=$(find_window "$n"); win="no window"; wid=""
    if [ -n "$w" ]; then
      read -r wid _ <<<"$w"
      win="window $wid ($(tmux display-message -p -t "$TMUX_SESSION:$wid" '#{window_name}' 2>/dev/null))"
    fi
    echo "== $n: $st; $win"
    f=$MAIN/notes/status/$n.md
    if [ -f "$f" ]; then
      grep -m2 -E '^(Updated|Waits on):' "$f"
      waiting=$(sed -n '/^## Waiting on the user/,/^## /{/^## /d;/^[[:space:]]*$/d;/^- <question/d;p}' "$f")
      [ -n "$waiting" ] && { echo "Waiting on the user:"; printf '%s\n' "$waiting"; }
    else
      echo "(no status file)"
    fi
    if [ -n "$wid" ]; then
      screen=$(tmux capture-pane -p -e -t "$TMUX_SESSION:$wid" 2>/dev/null | sed 's/[[:space:]]*$//')
      echo "-- last $PEEK_LINES lines of its transcript:"
      pane_part transcript <<<"$screen" | grep -v -e '^$' -e '^─\{20,\}' | tail -n "$PEEK_LINES"
      typed=$(pane_part input <<<"$screen")
      if [ -n "$typed" ]; then
        echo "-- its input box, typed and not sent (no one's message yet):"; printf '  %s\n' "$typed"
      else
        echo "-- its input box: empty"
      fi
    fi
  done
  exit 0
fi
if $LIST && [ ${#PEEK[@]} -eq 0 ]; then
  all=$( { cut -f1 "$STATE"; for f in "$MAIN"/notes/next_agent_brief_*.md; do [ -e "$f" ] && { n=$(basename "$f" .md); echo "${n#next_agent_brief_}"; }; done; } | sort -u)
  for n in $all; do
    id=$(recorded "$n"); w=$(find_window "$n"); win="no window"
    [ -n "$w" ] && { read -r wid ph _ <<<"$w"; win="window $wid ($ph)"; }
    if retired "$n"; then st=closed
    elif [ -n "$id" ] && [ -n "$(live_pid "$id")" ]; then st="running (pid $(live_pid "$id"))"
    elif [ -n "$id" ] && [ -e "$PROJECTS/$id.jsonl" ]; then st=stopped
    else st="stopped, no conversation yet"; fi
    printf '%-24s %-30s %s\n' "$n" "$st" "$win"
  done
  echo "running other than the driver: $(running_count) of $MAX_SESSIONS"
  exit 0
fi
if [ -n "$STOP" ]; then
  id=$(recorded "$STOP"); pid=""; [ -n "$id" ] && pid=$(live_pid "$id")
  w=$(find_window "$STOP"); wid=""; [ -n "$w" ] && read -r wid _ <<<"$w"
  if [ -n "$wid" ] && [ "$TMUX_SESSION:$wid" = "$SELF_WINDOW" ]; then
    say "$STOP: this is the window running the command; a session never stops itself"; exit 1
  fi
  if [ -z "$pid" ]; then
    say "$STOP: not running"
    [ -n "$wid" ] && { run tmux kill-window -t "$TMUX_SESSION:$wid"; say "$STOP: window closed"; }
    exit 0
  fi
  if [ -z "$wid" ] || [ -z "$(pane_has_claude "$(tmux display-message -p -t "$TMUX_SESSION:$wid" '#{pane_pid}')")" ]; then
    say "$STOP: running outside this tmux session (pid $pid); end it where it runs"; exit 1
  fi
  dirty=""
  for wt in "$REPOS_DIR"/*-"$STOP" "$REPOS_DIR"/*-"$STOP"-*; do
    [ -e "$wt/.git" ] || continue
    n=$(git -C "$wt" status --porcelain 2>/dev/null | wc -l)
    [ "$n" -gt 0 ] && dirty="$dirty  $wt: $n uncommitted ($(git -C "$wt" status --porcelain | head -3 | cut -c4- | tr '\n' ' '))"$'\n'
  done
  if [ -n "$dirty" ] && ! $DIRTY_OK; then
    printf '%s: uncommitted work in its worktrees:\n%s' "$STOP" "$dirty"
    if [ -t 0 ] && ! $DRY; then
      read -r -p "Stop it anyway? The files stay in the worktree. [y/N] " yes
      case "$yes" in y|Y|yes) ;; *) say "$STOP: left running; ask it to commit, then stop again"; exit 1 ;; esac
    else
      say "$STOP: not stopped; ask it to commit first, or stop with --dirty-ok (the files stay in the worktree)"; exit 1
    fi
  fi
  if $DRY; then say "$STOP: would send /exit to window $wid, wait for pid $pid, close the window"; exit 0; fi
  # Text left in the input box would join `/exit` ("w/exit"): clear the
  # line first (Ctrl+E, Ctrl+U), and refuse when the box still holds text.
  for _ in 1 2 3; do tmux send-keys -t "$TMUX_SESSION:$wid" C-e C-u; done; sleep 0.5
  typed=$(tmux capture-pane -p -e -t "$TMUX_SESSION:$wid" 2>/dev/null | sed 's/[[:space:]]*$//' | pane_part input)
  if [ -n "$typed" ]; then
    say "$STOP: not stopped: its input box holds text that could not be cleared: $(head -c 80 <<<"$typed" | tr '\n' ' ')"
    say "$STOP: clear it in its window, then stop again"; exit 1
  fi
  tmux send-keys -t "$TMUX_SESSION:$wid" -l '/exit'; sleep 1; tmux send-keys -t "$TMUX_SESSION:$wid" Enter
  for _ in $(seq 60); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
    screen=$(tmux capture-pane -p -t "$TMUX_SESSION:$wid" 2>/dev/null)
    if grep -q 'Background work is running' <<<"$screen"; then
      tasks=$(sed -n '/will stop when you exit/,/^ *❯\? *1\./p' <<<"$screen" | sed '1d;$d' | sed 's/^ *//' | grep -v '^$')
      if $STOP_TASKS || ps -o args= --ppid "$pid" | watch_only "$(grep -c . <<<"$tasks")"; then
        say "$STOP: stopping its background tasks:"; printf '  %s\n' "$tasks"
        tmux send-keys -t "$TMUX_SESSION:$wid" Enter
      else
        tmux send-keys -t "$TMUX_SESSION:$wid" Escape
        say "$STOP: not stopped: it has background tasks (exiting would kill them):"; printf '  %s\n' "$tasks"
        say "$STOP: ask it to stop its own tasks first, or run --stop with --stop-tasks, or --fresh $STOP --force (both kill a heavy job or a merge watch half-way)"
        exit 1
      fi
    fi
  done
  if kill -0 "$pid" 2>/dev/null; then
    say "$STOP: still running after 60 seconds (pid $pid); window kept. It may be waiting on a prompt: answer it, then stop again."
    exit 1
  fi
  tmux kill-window -t "$TMUX_SESSION:$wid" 2>/dev/null
  say "$STOP: stopped (record kept; start again with $START $STOP, or --fresh)"
  exit 0
fi

# --- the tmux session
if ! tmux has-session -t "$TMUX_SESSION" 2>/dev/null; then
  run tmux new-session -d -s "$TMUX_SESSION" -n _ -c "$MAIN"
fi
# The store's web server (tools/store-server.sh) gets a window of its own,
# opened on every run that finds none (the owner may have closed it), never
# a claude session and not counted by the cap; the server exits at once when
# another project's window already serves the port, and the window stays.
if ! tmux list-windows -t "$TMUX_SESSION" -F '#W' 2>/dev/null | grep -qx store; then
  run tmux new-window -d -t "$TMUX_SESSION" -n store -c "$MAIN" "$HERE/store-server.sh; exec bash"
fi

SELF_CMD=""

STARTED=0; REFUSED=0
# Refuses (returns 1, says why) a start of a session other than the driver
# when MAX_SESSIONS others are already running or started by this run.
cap_ok() {
  [ "$(role_of "$1")" = driver ] && return 0
  local running; running=$(( $(running_count) + STARTED ))
  [ "$running" -lt "$MAX_SESSIONS" ] && return 0
  say "$1: not started: $running sessions other than the driver are running (MAX_SESSIONS=$MAX_SESSIONS). Stop one first: $HERE/sessions.sh --stop NAME $MAIN"
  REFUSED=1
  return 1
}

# A brief or status file that is large is read whole at every start (about
# 3.7 bytes a token): say so, so it is trimmed before the start, not after.
warn_size() {
  local f=$1 max=$2 what=$3 n
  [ -f "$f" ] || return 0
  n=$(wc -c < "$f") || return 0
  [ "$n" -le "$max" ] || say "$name: $what is $((n / 1000)) KB (over $((max / 1000)) KB, about $((n * 10 / 37 / 1000))k tokens at every start): trim it ($what: sessions-driver.md, 'The owner's practice')" >&2
}

# A brief's state copied forward (a backlog figure, a "to confirm" line, a
# unit without its "Still open?" step), said before a new session's first
# start: brief-lint.py's first findings, a warning that starts it anyway.
warn_lint() {
  local f=$1 out n
  [ -f "$f" ] || return 0
  out=$(python3 "$HERE/brief-lint.py" "$f" 2>/dev/null) && return 0
  [ -n "$out" ] || return 0
  n=$(printf '%s\n' "$out" | wc -l)
  say "$name: the brief has $n brief-lint finding(s) (sessions-driver.md, 'The owner's practice'); the first:" >&2
  printf '%s\n' "$out" | head -3 | sed "s|^$f:|  line |" >&2
}

for name in "${names[@]}"; do
  if retired "$name"; then
    say "$name: retired (notes/status/$name.md says closed); no window"
    continue
  fi
  # An open window is kept, unless it only holds a note (a session running
  # elsewhere, not started, or exited): that one's pane is replaced in
  # place, so a rerun picks the session up.
  wid=""; ph=""
  read -r wid ph _ < <(find_window "$name")
  if [ "$ph" = session ] && [ "$name" != "$FRESH" ]; then
    say "$name: window open"
    continue
  fi
  note=1
  warn_size "$MAIN/notes/next_agent_brief_$name.md" 8000 "brief"
  warn_size "$MAIN/notes/status/$name.md" 6000 "status file"
  role=$(role_of "$name"); model=$(model_of "$name")
  settings=$(role_settings "$role")
  claude_cmd="$CLAUDE"
  [ -n "$settings" ] && claude_cmd="$claude_cmd --settings '$settings'"
  claude_cmd="$claude_cmd --model '$model' -n '$name'"
  id=$(recorded "$name")
  [ -n "$id" ] || { id=$(adopt "$name"); [ -n "$id" ] && record "$name" "$id"; }
  [ -n "$id" ] || warn_lint "$MAIN/notes/next_agent_brief_$name.md"
  if [ "$name" = "$FRESH" ]; then
    pid=""; [ -n "$id" ] && pid=$(live_pid "$id")
    if [ -n "$pid" ] && ! $DRY && $FORCE; then
      "$HERE/sessions.sh" --stop "$name" --stop-tasks "$MAIN" || exit 1; pid=$(live_pid "$id")
      wid=""; ph=""; read -r wid ph _ < <(find_window "$name")
    elif [ -n "$pid" ] && ! $DRY && [ -t 0 ]; then
      read -r -p "$name: is running (pid $pid). Stop it and start it fresh? [y/N] " yes
      case "$yes" in
        y|Y|yes) "$HERE/sessions.sh" --stop "$name" "$MAIN" || exit 1; pid=$(live_pid "$id")
           # the stop closed the window found above: look for it again
           wid=""; ph=""; read -r wid ph _ < <(find_window "$name") ;;
        *) say "$name: left running"; exit 1 ;;
      esac
    fi
    if [ -n "$pid" ]; then
      say "$name: is running (pid $pid); not restarted. Stop it first ($HERE/sessions.sh --stop $name $MAIN), then run --fresh again, or run --fresh $name --force (stops it and its background tasks)."
      exit 1
    fi
    cap_ok "$name" || continue
    id=$(python3 -c 'import uuid; print(uuid.uuid4())')
    STARTED=$((STARTED + 1))
    record "$name" "$id"
    say "$name: starting fresh $id ($role, $model)"
    note=0
    cmd="$claude_cmd --session-id '$id' 'Read notes/next_agent_brief_$name.md and notes/status/$name.md, and continue.$(first_extra "$role")'; exec bash"
  elif [ -n "$id" ] && [ -e "$PROJECTS/$id.jsonl" ]; then
    pid=$(live_pid "$id")
    if [ -n "$pid" ]; then
      say "$name: running elsewhere (pid $pid); its window waits"
      cmd="echo '$name runs elsewhere (pid $pid). Close it there, then: $START $name'; exec bash"
    else
      cap_ok "$name" || continue
      STARTED=$((STARTED + 1))
      say "$name: resuming $id ($role, $model)"
      note=0
      cmd="$claude_cmd -r '$id'; exec bash"
    fi
  elif $explicit; then
    cap_ok "$name" || continue
    id=$(python3 -c 'import uuid; print(uuid.uuid4())')
    STARTED=$((STARTED + 1))
    record "$name" "$id"
    say "$name: starting $id ($role, $model)"
    note=0
    cmd="$claude_cmd --session-id '$id' 'Read notes/next_agent_brief_$name.md and start.$(first_extra "$role")'; exec bash"
  else
    say "$name: no conversation yet; start it with $START $name"
    cmd="echo 'No conversation yet. Start it: $START $name'; exec bash"
  fi
  if [ -n "$wid" ]; then
    target="$TMUX_SESSION:$wid"
    if [ "$target" = "$SELF_WINDOW" ]; then
      # This script runs in that window's pane: replacing the pane ends the
      # script, so it is done last, after every other window.
      say "  (its window is this one: replaced when the rest are done)"
      SELF_CMD=$cmd
    else
      run tmux respawn-pane -k -t "$target" -c "$MAIN" "$cmd"
    fi
  else
    $DRY && { echo "  would: open window $name"; continue; }
    target="$TMUX_SESSION:$(tmux new-window -d -P -F '#{window_id}' -t "$TMUX_SESSION" -n "$name" -c "$MAIN" "$cmd")"
  fi
  if ! $DRY; then
    tmux set-window-option -t "$target" automatic-rename off >/dev/null
    tmux set-window-option -t "$target" allow-rename off >/dev/null
    tmux set-window-option -t "$target" @placeholder "$note" >/dev/null
  fi
done
$DRY || tmux kill-window -t "$TMUX_SESSION:_" 2>/dev/null
[ "$REFUSED" -eq 0 ] || { [ -z "$SELF_CMD" ] || exec tmux respawn-pane -k -t "$TMUX_PANE" -c "$MAIN" "$SELF_CMD"; exit 1; }

if [ -n "$SELF_CMD" ]; then
  $DRY && { echo "  would: replace this window's pane last"; exit 0; }
  exec tmux respawn-pane -k -t "$TMUX_PANE" -c "$MAIN" "$SELF_CMD"
fi
$DRY && exit 0
$ATTACH || exit 0
if [ -n "${TMUX:-}" ]; then tmux switch-client -t "$TMUX_SESSION"; else tmux attach -t "$TMUX_SESSION"; fi
