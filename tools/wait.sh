#!/bin/bash
# tools/wait.sh -- a session's one way to wait on a pull request, a job or a
# build. Run as a background Bash command (run_in_background): it costs no
# model turn while nothing changes, and the session is woken once, when it
# exits on something that needs action.
#
#   wait.sh [--as NAME] [-p PROJECT] [-i SECS] [-t HOURS] pr [-R OWNER/REPO] N [--until merged]
#   wait.sh [--as NAME] [-p PROJECT] [-i SECS] [-t HOURS] job NAME [--context CTX] [-n NAMESPACE]
#   wait.sh [--as NAME] [-p PROJECT] [-i SECS] [-t HOURS] build ID [--project GCP_PROJECT] [--region REGION]
#
# Options (-i and -t also after the kind): --as the session's name (default $STATE_SESSION, else the
# tmux window's name without its leading "!" or "+" mark); -p the project
# (default the tmux session's name, else the directory name of the current
# repository's main checkout); -i seconds between reads (default 60); -t
# hours before giving up (default 8).
#
# What it waits on, and the line it exits with ("<time> <what> <kind> <detail>"):
#
#   pr     tools/pr-watch.sh, whose lines and exit codes it passes through:
#          merged 0, closed 1, conflict 2, red 3, green 4, timeout 5,
#          error 6. With `--until merged` (a pull request already waiting on
#          the owner's merge) green does not end the wait: it is written to
#          the status file only, and the wait ends on red, merge, close or
#          conflict.
#   job    a Kubernetes Job: Complete 0, Failed 3, timeout 5, error 6 (five
#          reads in a row failed, or the Job does not exist). --context and
#          -n default to PROD_CONTEXT and PROD_NAMESPACE of the project's
#          ops/project.env.
#   build  a Cloud Build build: SUCCESS 0; FAILURE, INTERNAL_ERROR, TIMEOUT,
#          CANCELLED or EXPIRED 3; timeout 5; error 6. A build waiting on an
#          approval is waited on (the approval is the owner's; the start
#          line says it waits). --project and --region default to
#          BUILD_PROJECT and PROD_REGION of ops/project.env.
#
# The status file (<REPOS_DIR>/<PROJECT>/notes/status/<NAME>.md, when it
# exists): at the start its `Waits on:` line becomes the thing and the
# command ("Waits on: job sync-123 in ns on ctx (wait.sh job sync-123), since
# 10:02 EET");
# a green under `--until merged` is added to that line; at the end the line
# becomes "nothing (last wait: <the exit line>)", so the stop guard
# (tools/pr-guard.py) does not ask for a wait that has ended. `Updated:` is
# set with each write. A missing status file is skipped, never an error.
#
# WAIT_PR_WATCH, WAIT_KUBECTL and WAIT_GCLOUD replace pr-watch.sh, kubectl
# and gcloud (tests). Reads: GitHub, the cluster or Cloud Build, read-only.
# Writes: the status file's `Waits on:` and `Updated:` lines.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
export PATH="$HOME/.local/bin:$HOME/google-cloud-sdk/bin:$PATH"
usage() { sed -n '2,/^set -u/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit "${1:-0}"; }
die() { echo "wait.sh: $*" >&2; exit 64; }

name=${STATE_SESSION:-}; project=; every=60; hours=8; global=()
while [ $# -gt 0 ]; do
  case $1 in
    --as) name=$2; global+=("$1" "$2"); shift 2 ;;
    -p) project=$2; global+=("$1" "$2"); shift 2 ;;
    -i) every=$2; shift 2 ;;
    -t) hours=$2; shift 2 ;;
    -h|--help) usage 0 ;;
    *) break ;;
  esac
done
kind=${1:-}; [ $# -gt 0 ] && shift
target=; repo=; until_merged=; ctx=; ns=; gproject=; region=
case "$kind" in
  pr)
    while [ $# -gt 0 ]; do
      case $1 in
        -R) repo=$2; shift 2 ;; -i) every=$2; shift 2 ;; -t) hours=$2; shift 2 ;;
        --until) [ "${2:-}" = merged ] || die "--until takes 'merged'"; until_merged=1; shift 2 ;;
        *) target=$1; shift ;;
      esac
    done
    case "$target" in ''|*[!0-9]*) die "pr needs a pull request number" ;; esac ;;
  job|build)
    while [ $# -gt 0 ]; do
      case $1 in
        --context) ctx=$2; shift 2 ;; -n) ns=$2; shift 2 ;;
        --project) gproject=$2; shift 2 ;; --region) region=$2; shift 2 ;;
        -i) every=$2; shift 2 ;; -t) hours=$2; shift 2 ;;
        -*) die "unknown option $1" ;;
        *) target=$1; shift ;;
      esac
    done
    [ -n "$target" ] || die "$kind needs a name" ;;
  *) usage 64 >&2 ;;
esac
case "$every$hours" in *[!0-9.]*|'') die "-i and -t take numbers" ;; esac

# ---- the session and its status file --------------------------------------
if [ -z "$name" ] && [ -n "${TMUX_PANE:-}" ]; then
  name=$(tmux display-message -p -t "$TMUX_PANE" '#{window_name}' 2>/dev/null); name=${name#[+!]}
fi
if [ -z "$project" ] && [ -n "${TMUX_PANE:-}" ]; then
  project=$(tmux display-message -p -t "$TMUX_PANE" '#{session_name}' 2>/dev/null)
fi
if [ -z "$project" ]; then
  top=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) && project=$(basename "$(dirname "$top")")
fi
# shellcheck disable=SC1091
PROJECT=$project . "$HERE/config.sh"
pdir=$REPOS_DIR/$project
status=$pdir/notes/status/$name.md
[ -n "$name" ] && [ -n "$project" ] || status=
PROD_CONTEXT=; PROD_NAMESPACE=; BUILD_PROJECT=; PROD_REGION=
# shellcheck disable=SC1091
[ -z "$project" ] || [ ! -f "$pdir/ops/project.env" ] || . "$pdir/ops/project.env"

# set_waits TEXT: the status file's `Waits on:` line becomes TEXT (inserted
# after `Updated:` when there is none) and `Updated:` the time now.
set_waits() {
  [ -n "$status" ] && [ -f "$status" ] || return 0
  local tmp; tmp=$(mktemp "$status.XXXX") || return 0
  WAITS="$1" NOW="$(date '+%F %R %Z')" HAS="$(grep -c '^Waits on:' "$status")" awk '
    /^Updated:/ && !u { sub(/^Updated: *[0-9]+-[0-9]+-[0-9]+ [0-9]+:[0-9]+ [A-Za-z0-9+-]+/, "Updated: " ENVIRON["NOW"]); u = 1; print
                        if (ENVIRON["HAS"] == 0) { print ""; print "Waits on: " ENVIRON["WAITS"] }
                        next }
    /^Waits on:/ && !w { print "Waits on: " ENVIRON["WAITS"]; w = 1; next }
    { print }' "$status" >"$tmp" && cat "$tmp" >"$status"
  rm -f "$tmp"
}

# ---- the wait ---------------------------------------------------------------
cmd="wait.sh ${global[*]+${global[*]} }$kind"
case "$kind" in
  pr) what="${repo:+$repo}#$target"; cmd+="${repo:+ -R $repo} $target${until_merged:+ --until merged}"
      label="the merge of $what" ;;
  job) ctx=${ctx:-$PROD_CONTEXT}; ns=${ns:-$PROD_NAMESPACE}; what="job $target"; cmd+=" $target"
       label="job $target${ns:+ in $ns}${ctx:+ on $ctx}" ;;
  build) gproject=${gproject:-$BUILD_PROJECT}; region=${region:-$PROD_REGION}; what="build $target"; cmd+=" $target"
         label="build $target" ;;
esac
[ "$kind" != pr ] || [ -n "$until_merged" ] || label="the checks of $what"
since=$(date '+%R %Z')
set_waits "$label ($cmd), since $since"

finish() {  # finish LINE CODE
  echo "$1"
  set_waits "nothing (last wait: ${1#* * * })"
  exit "$2"
}
deadline=$(( $(date +%s) + ${hours%.*} * 3600 ))
stamp() { date '+%F %R %Z'; }

if [ "$kind" = pr ]; then
  watch=${WAIT_PR_WATCH:-$HERE/pr-watch.sh}
  args=(-i "$every" -t "$hours"); [ -z "$repo" ] || args+=(-R "$repo"); [ -z "$until_merged" ] || args+=(-u)
  shown=; code=6
  while IFS= read -r line; do
    case "$line" in
      "__exit "*) code=${line#__exit }; continue ;;
      *" green (waiting for the merge)"*) set_waits "$label ($cmd), since $since; checks green at $(date '+%R %Z')" ;;
    esac
    shown=$line; echo "$line"
  done < <("$watch" "${args[@]}" "$target" 2>&1; echo "__exit $?")
  set_waits "nothing (last wait: ${shown#* * * })"
  exit "$code"
fi

fails=0; said=
while :; do
  if [ "$kind" = job ]; then
    kc=("${WAIT_KUBECTL:-kubectl}"); [ -z "$ctx" ] || kc+=(--context "$ctx"); [ -z "$ns" ] || kc+=(-n "$ns")
    # shellcheck disable=SC2016
    if out=$("${kc[@]}" get job "$target" -o jsonpath='{range .status.conditions[*]}{.type}={.status} {end}|{.status.active}' 2>/dev/null); then
      fails=0
      case " ${out%|*}" in
        *" Complete=True"*) finish "$(stamp) $what complete" 0 ;;
        *" Failed=True"*) finish "$(stamp) $what failed" 3 ;;
      esac
      [ -n "$said" ] || { said=1; echo "$(stamp) $what watching: ${out#*|} active"; }
    else
      fails=$((fails + 1))
    fi
  else
    gc=("${WAIT_GCLOUD:-gcloud}" builds describe "$target" --format='value(status,approval.state)')
    [ -z "$gproject" ] || gc+=(--project "$gproject"); [ -z "$region" ] || gc+=(--region "$region")
    if out=$("${gc[@]}" 2>/dev/null) && [ -n "$out" ]; then
      fails=0; st=${out%%[[:space:]]*}; ap=$(awk '{print $2}' <<<"$out")
      case "$st" in
        SUCCESS) finish "$(stamp) $what success" 0 ;;
        FAILURE|INTERNAL_ERROR|TIMEOUT|CANCELLED|EXPIRED) finish "$(stamp) $what ${st,,}${ap:+ (approval $ap)}" 3 ;;
      esac
      [ -n "$said" ] || { said=1; echo "$(stamp) $what watching: $st${ap:+, approval $ap}"; }
    else
      fails=$((fails + 1))
    fi
  fi
  [ "$fails" -lt 5 ] || finish "$(stamp) $what error could not read it 5 times in a row" 6
  [ "$(date +%s)" -lt "$deadline" ] || finish "$(stamp) $what timeout no end in $hours h" 5
  sleep "$every"
done
