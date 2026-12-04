#!/bin/bash
# tools/state.sh -- the sessions' shared state: slots, events, claims.
#
# usage: state.sh [-p PROJECT] [--as SESSION] COMMAND ...
#   slot run NAME [-w SECS] -- CMD...   run CMD holding the slot NAME; waits
#                                       in the kernel while another holds it
#                                       (exit 75 after SECS), no polling. A
#                                       CMD that is a repository-relative
#                                       script must match origin/main
#   slot who [NAME]                     who holds the slot (NAME default heavy)
#   event KIND [DETAIL...]              append a line to the event log; KIND is
#                                       pr-merged, ci-red, release-out,
#                                       blocked-command, stop, clash, handoff,
#                                       near-handoff or note (pr-merged and
#                                       ci-red: written by pr-watch.sh when the
#                                       pull request merges or a check fails)
#                                       (near-handoff: the context hook at 120k;
#                                       an event of handoff warns when the
#                                       session's status file is over 6 KB)
#   event KIND --file F                 the same, the detail read from file F:
#                                       the role rules match a command's whole
#                                       text, so a detail quoting a refused
#                                       command (`--apply`, `push`) is written
#                                       with the Write tool and passed by name
#   denied                              the PermissionDenied hook's command: reads
#                                       the hook's JSON on stdin (tool_name,
#                                       tool_input, reason) and appends a
#                                       blocked-command event; never fails
#   watch [-w SECS] [KIND...]           block until a NEW event of one of the
#                                       KINDs is appended (default
#                                       blocked-command, clash, handoff,
#                                       near-handoff, pr-merged, ci-red; lines
#                                       of the watcher's own
#                                       session are skipped); prints it; exit 75 after
#                                       SECS. The driver's free watch: a
#                                       background Bash, no turn until a line
#   wait KIND [PATTERN] [-w SECS]       block until an event of KIND whose line
#                                       contains PATTERN exists (one that is
#                                       already there counts); prints it;
#                                       exit 75 after SECS
#   claim [--branch B] [--repo R] [--wait] [-w SECS] PATH...
#                                       record that this session works on PATHs
#                                       (repo-relative) and BRANCH; a clash with
#                                       another live session's claim is printed,
#                                       logged as a `clash` event, exit 3;
#                                       --wait waits for the other claim to go
#   release                             drop this session's claims
#   claims | tail [N]                   list the claims | the last N events
#
# Everything lives in <STATE_DIR>/<PROJECT>/coord/ (tools/config.sh; PROJECT is
# the main checkout's directory name, so any worktree gives the same one):
#   slots/NAME.lock  flock file; the kernel frees it when the holder dies
#   slots/NAME.owner one line the holder writes (a stale one is ignored: `who`
#                    checks the lock itself)
#   events.log       append-only: <time> <session> <kind> <detail>
#   claims.tsv       session, repo, branch, paths, since; edited under claims.lock
# The session name is --as, else $STATE_SESSION, else the tmux window's name
# without its "!" or "+" mark, else "unknown". A claim whose session is no longer in
# `claude agents --json` is ignored and dropped (STATE_LIVE_CMD replaces that
# command in tests: it prints one session name per line). Granting nothing:
# state records facts; it never approves a permission, merge or deploy.
# Exit: 0 ok, 2 usage, 3 clash, 75 timed out.
# Reads and writes only under the state directory. Needs util-linux flock.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck disable=SC1091
. "$HERE/config.sh"

PROJECT_ARG=""; SESSION_ARG=""
while [ $# -gt 0 ]; do
  case "$1" in
    -p) PROJECT_ARG=$2; shift 2 ;;
    --as) SESSION_ARG=$2; shift 2 ;;
    *) break ;;
  esac
done
die() { echo "state.sh: $*" >&2; exit 2; }

top=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) && top=$(dirname "$top")
PROJECT=${PROJECT_ARG:-${PROJECT:-$(basename "${top:-$PWD}")}}
D=$STATE_DIR/$PROJECT/coord
mkdir -p "$D/slots"
LOG=$D/events.log; CLAIMS=$D/claims.tsv
touch "$LOG" "$CLAIMS"

me=${SESSION_ARG:-${STATE_SESSION:-}}
if [ -z "$me" ] && [ -n "${TMUX_PANE:-}" ]; then
  me=$(tmux display-message -p -t "$TMUX_PANE" '#{window_name}' 2>/dev/null); me=${me#[+!]}
fi
me=${me:-unknown}
now() { date '+%F %R %Z'; }
oneline() { printf '%s' "$*" | tr '\n\t' '  '; }

live_sessions() {
  if [ -n "${STATE_LIVE_CMD:-}" ]; then $STATE_LIVE_CMD; return; fi
  command -v jq >/dev/null && command -v claude >/dev/null || return 1
  timeout 15 claude agents --json 2>/dev/null | jq -r '.[].name // empty' 2>/dev/null
}

cmd=${1:-}; [ -n "$cmd" ] || die "no command (see the header)"; shift
case "$cmd" in
  slot)
    sub=${1:-}; shift || true
    case "$sub" in
      run)
        name=${1:-}; [ -n "$name" ] || die "slot run NAME [-w SECS] -- CMD..."; shift
        wait_args=()
        if [ "${1:-}" = -w ]; then wait_args=(-w "$2"); shift 2; fi
        [ "${1:-}" = -- ] && shift
        [ $# -gt 0 ] || die "slot run: no command"
        # A job named by its repository path runs only as reviewed: the
        # role rules let a project's slot_job scripts through unprompted,
        # so a copy changed from origin/main (or not committed) is refused
        # here; run a changed one as `bash PATH` (which prompts).
        if [ -f "$1" ] && [ "${1#/}" = "$1" ] && git ls-files --error-unmatch -- "$1" >/dev/null 2>&1; then
          if ! git diff --quiet origin/main -- "$1" 2>/dev/null; then
            die "slot run: $1 differs from origin/main; a reviewed job runs as merged; git fetch if it was just merged (a changed copy: bash $1)"
          fi
        elif [ -f "$1" ] && [ "${1#/}" = "$1" ] && [ "${1#*/}" != "$1" ] && git rev-parse --git-dir >/dev/null 2>&1; then
          die "slot run: $1 is not committed; a reviewed job runs as merged (an uncommitted one: bash $1)"
        fi
        lock=$D/slots/$name.lock; owner=$D/slots/$name.owner
        # -o: the command's own children never inherit the lock
        # shellcheck disable=SC2016  # the script is for the inner bash
        exec flock "${wait_args[@]}" -E 75 -o "$lock" bash -c '
          o=$4; printf "%s\t%s\t%s\t%s\n" "$1" "$$" "$2" "$3" > "$o"; shift 4
          "$@"; rc=$?; rm -f "$o"; exit $rc' _ "$me" "$(now)" "$*" "$owner" "$@"
        ;;
      who)
        name=${1:-heavy}; lock=$D/slots/$name.lock
        if flock -n -E 75 "$lock" true; then echo "$name: free"; exit 0; fi
        IFS=$'\t' read -r s _ t c < "$D/slots/$name.owner" 2>/dev/null || { s='?'; t='?'; c='?'; }
        echo "$name: held by $s since $t: $c"
        ;;
      *) die "slot run|who" ;;
    esac
    ;;
  event)
    kind=${1:-}; shift || true
    case "$kind" in pr-merged|ci-red|release-out|blocked-command|stop|clash|handoff|near-handoff|note) ;; *) die "event KIND: pr-merged, ci-red, release-out, blocked-command, stop, clash, handoff, near-handoff or note" ;; esac
    if [ "${1:-}" = --file ]; then
      [ -r "${2:-}" ] || die "event --file: cannot read '${2:-}'"
      set -- "$(cat "$2")"
    fi
    printf '%s %s %s %s\n' "$(now)" "$me" "$kind" "$(oneline "$*")" >> "$LOG"
    if [ "$kind" = stop ]; then "$0" -p "$PROJECT" --as "$me" release; fi
    # A handoff: the session is at its fresh-start line and ends its turn; the
    # driver's watch restarts it, and with no driver the window's `!` mark
    # tells the owner to run `cs --fresh NAME`.
    if [ "$kind" = handoff ] && [ -n "${TMUX_PANE:-}" ]; then "$HERE/tmux-mark.sh" on </dev/null >/dev/null 2>&1; fi
    # The next start reads the status file whole: trim it now, not at the start.
    if [ "$kind" = handoff ] && [ -n "${top:-}" ] && [ -f "$top/notes/status/$me.md" ]; then
      n=$(wc -c < "$top/notes/status/$me.md")
      [ "$n" -le 6000 ] || echo "state.sh: notes/status/$me.md is $((n / 1000)) KB (over 6 KB, read whole at every start): trim it now, history to the proposals or the archive (planning.md)" >&2
    fi
    ;;
  denied)
    # The hook's input; a parse failure still logs the refusal, never blocks.
    detail=$(python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    print("auto mode refused a tool call (hook input unreadable)"); sys.exit()
i = d.get("tool_input") or {}
what = i.get("command") or i.get("file_path") or i.get("url") or json.dumps(i)
print("%s: %s -- %s" % (d.get("tool_name", "?"), " ".join(str(what).split())[:160], d.get("reason", "?")))
' 2>/dev/null) || detail="auto mode refused a tool call"
    printf '%s %s %s %s\n' "$(now)" "$me" blocked-command "$(oneline "$detail")" >> "$LOG"
    exit 0
    ;;
  watch)
    secs=""; kinds=()
    while [ $# -gt 0 ]; do
      case "$1" in -w) secs=$2; shift 2 ;; *) kinds+=("$1"); shift ;; esac
    done
    [ ${#kinds[@]} -gt 0 ] || kinds=(blocked-command clash handoff near-handoff pr-merged ci-red)
    skip=$me; [ "$skip" = unknown ] && skip=""
    from=$(wc -l < "$LOG")
    end=$(( ${secs:+$(date +%s)+secs} + 0 ))
    while :; do
      hit=$(awk -v from="$from" -v ks="${kinds[*]}" -v me="$skip" 'BEGIN { n = split(ks, K, " ") }
        NR > from && !(me != "" && $4 == me) { for (i = 1; i <= n; i++) if ($0 ~ " " K[i] " " || $0 ~ " " K[i] "$") { print; exit } }' "$LOG")
      [ -n "$hit" ] && { echo "$hit"; exit 0; }
      [ -n "$secs" ] && [ "$(date +%s)" -ge "$end" ] && exit 75
      sleep 1
    done
    ;;
  wait)
    kind=${1:-}; [ -n "$kind" ] || die "wait KIND [PATTERN] [-w SECS]"; shift
    pat=""; secs=""
    while [ $# -gt 0 ]; do
      case "$1" in -w) secs=$2; shift 2 ;; *) pat=$1; shift ;; esac
    done
    end=$(( ${secs:+$(date +%s)+secs} + 0 ))
    while :; do
      hit=$(awk -v k="$kind" -v p="$pat" '{ if ($0 ~ " " k " " || $0 ~ " " k "$") if (p == "" || index($0, p)) l = $0 } END { print l }' "$LOG")
      [ -n "$hit" ] && { echo "$hit"; exit 0; }
      [ -n "$secs" ] && [ "$(date +%s)" -ge "$end" ] && exit 75
      sleep 1
    done
    ;;
  claim|release|claims)
    exec 8>"$D/claims.lock"; flock 8
    live=$(live_sessions) || live=""
    # drop claims of sessions that are gone (only when the live list is known)
    if [ -n "$live" ]; then
      awk -F'\t' 'NR==FNR { l[$0]; next } ($1 in l) || $1 == me' me="$me" <(echo "$live") "$CLAIMS" > "$CLAIMS.new" && mv "$CLAIMS.new" "$CLAIMS"
    fi
    case "$cmd" in
      claims) cat "$CLAIMS"; exit 0 ;;
      release) awk -F'\t' -v me="$me" '$1 != me' "$CLAIMS" > "$CLAIMS.new" && mv "$CLAIMS.new" "$CLAIMS"; exit 0 ;;
    esac
    branch=""; repo=${top:+$(basename "$top")}; wait=0; secs=""
    while [ $# -gt 0 ]; do
      case "$1" in
        --branch) branch=$2; shift 2 ;; --repo) repo=$2; shift 2 ;;
        --wait) wait=1; shift ;; -w) secs=$2; shift 2 ;; *) break ;;
      esac
    done
    [ $# -gt 0 ] || die "claim [--branch B] [--repo R] [--wait] [-w SECS] PATH..."
    [ -n "$repo" ] || die "claim: not in a git checkout; give --repo"
    [ -n "$branch" ] || branch=$(git branch --show-current 2>/dev/null)
    paths="$*"
    end=$(( ${secs:+$(date +%s)+secs} + 0 ))
    while :; do
      clash=$(awk -F'\t' -v me="$me" -v repo="$repo" -v br="$branch" -v mine="$paths" '
        BEGIN { n = split(mine, M, " ") }
        $1 != me && $2 == repo {
          if (br != "" && $3 == br) { print $1 ": same branch " br; next }
          m = split($4, T, " ")
          for (i = 1; i <= n; i++) for (j = 1; j <= m; j++) {
            a = M[i]; b = T[j]; sub(/\/+$/, "", a); sub(/\/+$/, "", b)
            if (a == b || index(a, b "/") == 1 || index(b, a "/") == 1) { print $1 ": " b " overlaps " a; next }
          }
        }' "$CLAIMS")
      if [ -z "$clash" ]; then
        awk -F'\t' -v me="$me" -v repo="$repo" '!($1 == me && $2 == repo)' "$CLAIMS" > "$CLAIMS.new"
        printf '%s\t%s\t%s\t%s\t%s\n' "$me" "$repo" "$branch" "$paths" "$(now)" >> "$CLAIMS.new"
        mv "$CLAIMS.new" "$CLAIMS"; echo "claimed: $paths ($repo, $branch)"; exit 0
      fi
      if [ "$wait" = 0 ] || { [ -n "$secs" ] && [ "$(date +%s)" -ge "$end" ]; }; then
        echo "clash:"; echo "$clash"
        printf '%s %s clash %s\n' "$(now)" "$me" "$(oneline "$repo $paths vs $clash")" >> "$LOG"
        exit 3
      fi
      flock -u 8; sleep 2; flock 8
    done
    ;;
  tail) tail -n "${1:-20}" "$LOG" ;;
  *) die "unknown command $cmd" ;;
esac
