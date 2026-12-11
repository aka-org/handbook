#!/bin/bash
# tools/pr-watch.sh -- wait on a pull request until something about it changes,
# then print one line and exit. Started by a session as a background Bash
# command (run_in_background), it costs no model turn while nothing changes:
# the session is woken once, when the command exits.
#
#   pr-watch.sh [-R OWNER/REPO] [-i SECS] [-t HOURS] [-u] NUMBER
#   pr-watch.sh --once NUMBER [-R OWNER/REPO]
#
#   -R  the repository (default: the current directory's GitHub repository)
#   -i  seconds between checks (default 60)
#   -t  hours before giving up (default 8)
#   -u  until merged: for a pull request already waiting on the owner's
#       merge. Green does not end the watch: it prints the line
#       "<time> <repo>#<n> green (waiting for the merge) ..." and goes on,
#       so the watch ends only on a merge, a close, a conflict or a red
#       check (tools/wait.sh writes that green to the status file)
#
# The first check is the baseline, printed as a "watching" line. It exits at
# the first of these, with the line "<time> <repo>#<n> <kind> <detail>":
#
#   kind      exit  when
#   merged    0     the pull request was merged
#   closed    1     it was closed without a merge
#   conflict  2     it cannot be merged: it conflicts with its base branch
#                   (already so at the baseline, or turned so since)
#   red       3     a check failed, cancelled or timed out that was not red at
#                   the baseline; the detail names each, "required" or not
#   green     4     every check has finished without a failure and at least one
#                   was pending or red at the baseline
#   timeout   5     -t passed with none of the above
#   error     6     five checks in a row failed to read the pull request
#
# --once is the one status read of a pull request (the open-pr and release
# skills name it; no `gh pr view` / `gh pr checks` of one's own): one read,
# one line "<time> <repo>#<n> <kind> <state>, <mergeable>, <k> checks, <m>
# not finished green[, red: ...][, pending: ...]", no event written. Its kind
# and exit code are the table's, judged on that read alone (merged, closed,
# conflict, red when any check is red, green when every check has finished
# without a failure or there is none), plus
#   pending   7     a check has not finished and none is red
# and error 6 when the read fails three times (3 s apart). Options may come
# before or after the number.
#
# A check already red at the baseline, required or not, is named once on the
# "watching" line ("red at the start: ...") and then waited on: a blocked pull
# request (a required check red until something else lands) stays watched, and
# the watch ends at the merge, at a new red check, or when every check has
# finished without a failure (a re-run that passes).
#
# A merge and a red check are also written to the project's event log
# (state.sh event pr-merged / ci-red, detail "<repo>#<n> ..."), so the
# driver's `state.sh watch` sees them even when the session that started
# the watch has ended. The project is the tmux session's name when run in
# one (the launcher names it after the project), else state.sh's own
# choice; the session is state.sh's (the tmux window). PR_WATCH_STATE
# replaces state.sh (tests). A failed write never stops the watch's line.
#
# What a session does with each line is in sessions.md ("A session's
# work", the merge watch). A required check is read from GitHub's own
# isRequired, which a repository without branch rules reports as false for
# every check. It reads GitHub only; it changes nothing there.
set -u
repo=; every=60; hours=8; until_merged=; once=; n=
usage() { sed -n '2,/^set -u/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit "${1:-0}"; }
# Options before or after the number (`--once 7 -R o/r` as well as `-R o/r 7`).
while [ $# -gt 0 ]; do
  case "$1" in
    --once) once=1; shift ;;
    -R|-i|-t) [ $# -ge 2 ] || usage 64 >&2
       case "$1" in -R) repo=$2 ;; -i) every=$2 ;; -t) hours=$2 ;; esac; shift 2 ;;
    -u) until_merged=1; shift ;;
    -h|--help) usage 0 ;;
    -*) usage 64 >&2 ;;
    *) [ -z "$n" ] || usage 64 >&2; n=$1; shift ;;
  esac
done
case "$n" in ''|*[!0-9]*) echo "pr-watch.sh: a pull request number is needed" >&2; exit 64 ;; esac
case "$every$hours" in *[!0-9.]*) echo "pr-watch.sh: -i and -t take numbers" >&2; exit 64 ;; esac
[ -n "$repo" ] || repo=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null) \
  || { echo "pr-watch.sh: no GitHub repository here; pass -R OWNER/REPO" >&2; exit 64; }

# shellcheck disable=SC2016  # GraphQL variables, not the shell's
Q='query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){
  state mergeable commits(last:1){nodes{commit{statusCheckRollup{contexts(first:100){nodes{
  ... on CheckRun{name status conclusion isRequired(pullRequestNumber:$n)}
  ... on StatusContext{context state isRequired(pullRequestNumber:$n)}}}}}}}}}}'
# One read as lines: "S <state>", "M <mergeable>", then one "C <class> <req> <name>"
# per check, class being red, pending or ok.
read_pr() {
  # shellcheck disable=SC2016  # jq's own variables
  gh api graphql -f query="$Q" -f o="${repo%/*}" -f r="${repo#*/}" -F n="$n" --jq '
    .data.repository.pullRequest
    | "S \(.state)", "M \(.mergeable)",
      ((.commits.nodes[0].commit.statusCheckRollup.contexts.nodes // [])[]
       | (.conclusion // (if .status and .status != "COMPLETED" then "PENDING" else null end) // .state) as $s
       | "C \(if ($s|IN("FAILURE","CANCELLED","TIMED_OUT","ACTION_REQUIRED","STARTUP_FAILURE","ERROR")) then "red"
              elif ($s|IN("SUCCESS","SKIPPED","NEUTRAL")) then "ok" else "pending" end) \(if .isRequired then "required" else "optional" end) \(.name // .context)")' 2>/dev/null
}
record() {
  local st=${PR_WATCH_STATE:-$(dirname "$0")/state.sh} p=()
  [ -z "${TMUX_PANE:-}" ] || p=(-p "$(tmux display-message -p -t "$TMUX_PANE" '#{session_name}' 2>/dev/null)")
  [ "${p[1]:-x}" != "" ] || p=()
  "$st" "${p[@]}" event "$1" "$repo#$n $2" >/dev/null 2>&1 || true
}
say() {
  case "$1" in merged) record pr-merged "merged" ;; red) record ci-red "$2" ;; esac
  echo "$(date '+%F %R %Z') $repo#$n $1 $2"; exit "$3"
}

if [ -n "$once" ]; then
  tries=0
  until now=$(read_pr) && [ -n "$now" ]; do
    tries=$((tries + 1)); [ "$tries" -lt 3 ] || { echo "$(date '+%F %R %Z') $repo#$n error could not read the pull request 3 times"; exit 6; }
    sleep "${PR_WATCH_RETRY:-3}"
  done
  state=$(sed -n 's/^S //p' <<<"$now"); merge=$(sed -n 's/^M //p' <<<"$now")
  checks=$(grep '^C ' <<<"$now" | cut -c3-)
  total=$(grep -c . <<<"$checks"); notok=$(( total - $(grep -c '^ok ' <<<"$checks") ))
  names() { grep "^$1 " <<<"$checks" | cut -d' ' -f2- | sed 's/^\(required\|optional\) \(.*\)/\2 (\1)/' | paste -sd, -; }
  red=$(names red); pend=$(names pending)
  if [ "$state" = MERGED ]; then kind=merged; code=0
  elif [ "$state" = CLOSED ]; then kind=closed; code=1
  elif [ "$merge" = CONFLICTING ]; then kind=conflict; code=2
  elif [ -n "$red" ]; then kind=red; code=3
  elif [ "$notok" -eq 0 ]; then kind=green; code=4
  else kind=pending; code=7; fi
  echo "$(date '+%F %R %Z') $repo#$n $kind $state, $merge, $total checks, $notok not finished green${red:+, red: $red}${pend:+, pending: $pend}"
  exit "$code"
fi

base=; fails=0; deadline=$(( $(date +%s) + ${hours%.*} * 3600 ))
while :; do
  if ! now=$(read_pr) || [ -z "$now" ]; then
    fails=$((fails + 1)); [ "$fails" -lt 5 ] || say error "could not read the pull request 5 times in a row" 6
  else
    fails=0
    state=$(sed -n 's/^S //p' <<<"$now"); merge=$(sed -n 's/^M //p' <<<"$now")
    checks=$(grep '^C ' <<<"$now" | cut -c3-)
    red=$(grep '^red ' <<<"$checks" | cut -d' ' -f2-)
    total=$(grep -c . <<<"$checks"); notok=$(( total - $(grep -c '^ok ' <<<"$checks") ))
    case "$state" in MERGED) say merged "" 0 ;; CLOSED) say closed "without a merge" 1 ;; esac
    if [ -z "$base" ]; then
      base=1; base_red=$red; base_notok=$notok
      at_start=$(grep . <<<"$red" | sed 's/^\(required\|optional\) \(.*\)/\2 (\1)/' | paste -sd, -)
      echo "$(date '+%F %R %Z') $repo#$n watching: $state, $merge, $total checks, $notok not finished green${at_start:+, red at the start: $at_start}"
      [ "$merge" != CONFLICTING ] || say conflict "with its base branch" 2
    else
      [ "$merge" != CONFLICTING ] || say conflict "with its base branch" 2
      new=$(grep -vxF -f <(printf '%s\n' "$base_red") <<<"$red" | grep . | sed 's/^\(required\|optional\) \(.*\)/\2 (\1)/' | paste -sd, -)
      [ -z "$new" ] || say red "$new" 3
      if [ "$total" -gt 0 ] && [ "$notok" -eq 0 ] && [ "$base_notok" -gt 0 ]; then
        if [ -n "$until_merged" ]; then
          echo "$(date '+%F %R %Z') $repo#$n green (waiting for the merge) all $total checks finished without a failure"
          base_notok=0
        else
          say green "all $total checks finished without a failure" 4
        fi
      fi
    fi
  fi
  [ "$(date +%s)" -lt "$deadline" ] || say timeout "no change in $hours h" 5
  sleep "$every"
done
