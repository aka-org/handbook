#!/bin/bash
# tools/sessions.sh [--dry-run] [--detach] [--fresh NAME] <project dir> [NAME...]
#
# Opens a project's Claude Code sessions in one tmux session named after
# the project (the basename of its main checkout: ~/repos/pokechamps ->
# `pokechamps`), one window per session, named after it (sessions.md: one
# name for the brief, the status file, the worktree, the window and the
# session). Each project gets its own tmux session; `Ctrl-b s` switches
# between them. Run from a WSL shell; running it again re-attaches and
# reopens any window that was closed.
#
# <project dir> is the project's main checkout or any worktree of it; the
# notes are read from the main checkout's notes/.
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
#     close archives it.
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
# works only when the session is not running (a live process with the
# recorded id, or one running in this tmux session's window, is refused
# with a message and nothing changes); a window that only holds the shell
# of an ended session is replaced. The old transcript stays on disk.
# NAME is the only session the run touches.
#
# Environment: SESSIONS_CMD, how the windows' notes tell you to start a
# session (default: this script with the project dir); a project's own
# wrapper sets it to its shorter command.
#
# Reads: notes/next_agent_brief_*.md, notes/status/*.md (first lines),
# ~/.claude/projects/<project>/*.jsonl (first messages only),
# ~/.claude/sessions/*.json, the workstation settings (tools/config.sh).
# Writes: the record <STATE_DIR>/<project>/sessions.tsv (name, session id), the tmux
# session, ~/repos/handbook (fast-forward only).
set -u
DRY=false; ATTACH=true; DIR=""; names=(); FRESH=""
while [ $# -gt 0 ]; do
  a=$1; shift
  case "$a" in
    --dry-run) DRY=true ;;
    --detach) ATTACH=false ;;
    --fresh) [ $# -gt 0 ] || { echo "--fresh needs a session name" >&2; exit 2; }; FRESH=$1; shift ;;
    -*) echo "unknown option: $a" >&2; exit 2 ;;
    *) if [ -z "$DIR" ]; then DIR=$a; else names+=("$a"); fi ;;
  esac
done
[ -n "$DIR" ] || { echo "usage: $0 [--dry-run] [--detach] [--fresh NAME] <project dir> [NAME...]" >&2; exit 2; }
[ -z "$FRESH" ] || names=("$FRESH")
MAIN=$(dirname "$(git -C "$DIR" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)")
[ -d "$MAIN/notes" ] || { echo "no notes/ in the main checkout of $DIR ($MAIN)" >&2; exit 2; }
PROJECT=$(basename "$MAIN")
TMUX_SESSION=$PROJECT
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/config.sh"
STATE="$STATE_DIR/$PROJECT/sessions.tsv"
PROJECTS="$HOME/.claude/projects/$(echo "$MAIN" | sed 's#[/.]#-#g')"
HANDBOOK=$HANDBOOK_DIR
START=${SESSIONS_CMD:-"$(cd "$(dirname "$0")" && pwd)/$(basename "$0") $MAIN"}

say() { echo "$*"; }
run() { if $DRY; then echo "  would: $*"; else "$@"; fi; }

# --- the handbook, current before anything reads it
if [ -d "$HANDBOOK/.git" ]; then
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

# --- the tmux session
if ! tmux has-session -t "$TMUX_SESSION" 2>/dev/null; then
  run tmux new-session -d -s "$TMUX_SESSION" -n _ -c "$MAIN"
fi

retired() { head -1 "$MAIN/notes/status/$1.md" 2>/dev/null | grep -qiE -- '-- *closed *$'; }

SELF_WINDOW=$( [ -n "${TMUX_PANE:-}" ] && tmux display-message -p -t "$TMUX_PANE" '#{session_name}:#{window_id}' 2>/dev/null)
SELF_CMD=""

for name in "${names[@]}"; do
  if retired "$name"; then
    say "$name: retired (notes/status/$name.md says closed); no window"
    continue
  fi
  # An open window is kept, unless it only holds a note (a session running
  # elsewhere, or not started): that one's pane is replaced in place, so a
  # rerun picks the session up. Windows are found by id: a waiting one's
  # name carries a leading "!".
  wid=""; ph=""
  read -r wid ph < <(tmux list-windows -t "$TMUX_SESSION" -F '#{window_id} #{window_name} #{@placeholder}' 2>/dev/null \
    | awk -v n="$name" '{ w = $2; sub(/^!/, "", w) } w == n { print $1, ($3 == "1" ? "note" : "session"); exit }')
  if [ "$ph" = session ] && [ "$name" != "$FRESH" ]; then
    say "$name: window open"
    continue
  fi
  note=1
  role=$(role_of "$name"); model=$(model_of "$name")
  settings=$(role_settings "$role")
  claude_cmd="claude"
  [ -n "$settings" ] && claude_cmd="$claude_cmd --settings '$settings'"
  claude_cmd="$claude_cmd --model '$model' -n '$name'"
  id=$(recorded "$name")
  [ -n "$id" ] || { id=$(adopt "$name"); [ -n "$id" ] && record "$name" "$id"; }
  if [ "$name" = "$FRESH" ]; then
    pid=""; [ -n "$id" ] && pid=$(live_pid "$id")
    if [ -n "$pid" ]; then
      say "$name: is running (pid $pid); not restarted. End it first, then run --fresh again."
      exit 1
    fi
    id=$(python3 -c 'import uuid; print(uuid.uuid4())')
    record "$name" "$id"
    say "$name: starting fresh $id ($role, $model)"
    note=0
    cmd="$claude_cmd --session-id '$id' 'Read notes/next_agent_brief_$name.md and notes/status/$name.md, and continue.'; exec bash"
  elif [ -n "$id" ] && [ -e "$PROJECTS/$id.jsonl" ]; then
    pid=$(live_pid "$id")
    if [ -n "$pid" ]; then
      say "$name: running elsewhere (pid $pid); its window waits"
      cmd="echo '$name runs elsewhere (pid $pid). Close it there, then: $START $name'; exec bash"
    else
      say "$name: resuming $id ($role, $model)"
      note=0
      cmd="$claude_cmd -r '$id'; exec bash"
    fi
  elif $explicit; then
    id=$(python3 -c 'import uuid; print(uuid.uuid4())')
    record "$name" "$id"
    say "$name: starting $id ($role, $model)"
    note=0
    cmd="$claude_cmd --session-id '$id' 'Read notes/next_agent_brief_$name.md and start.'; exec bash"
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

if [ -n "$SELF_CMD" ]; then
  $DRY && { echo "  would: replace this window's pane last"; exit 0; }
  exec tmux respawn-pane -k -t "$TMUX_PANE" -c "$MAIN" "$SELF_CMD"
fi
$DRY && exit 0
$ATTACH || exit 0
if [ -n "${TMUX:-}" ]; then tmux switch-client -t "$TMUX_SESSION"; else tmux attach -t "$TMUX_SESSION"; fi
