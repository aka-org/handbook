#!/bin/bash
# tools/digest.sh [--since "TIME"] PROJECT_DIR
#
# What changed in a project since a given time, one line per item, for the
# driver's first read of a round (sessions-driver.md, "The driver's round").
# A part with nothing to say prints nothing. SINCE defaults to the
# `Updated:` line of the project's `notes/status/driver.md`; `--since` takes
# anything `date -d` reads ("2026-12-01 19:57 EET", "6 hours ago").
#
# Parts, in order:
#   workstation    rows of workstation.md (and the project's
#                  ops/workstation.json) that are not ok, offline checks only
#   checks         the project's scheduled checks that logged anything but ok
#                  since SINCE, one line each, then how many logged ok
#                  (nothing when every run was ok)
#   pull requests  every open one in the project's repositories: author, CI
#                  result (passing / FAILING / running / no CI); it is a
#                  state, listed whether or not it changed
#   project        what the project's own script prints (DIGEST_EXTRA)
#
# The project names what to read in its ops/project.env (sourced; plain
# KEY=value lines), all optional:
#   DIGEST_REPOS   "owner/repo ..." whose open pull requests are listed
#   DIGEST_LOG     the checks' log, lines "<date> <time> <zone> <check> <verdict>"
#   DIGEST_EXTRA   a script, relative to PROJECT_DIR, run as `SCRIPT SINCE_EPOCH`;
#                  it prints its own lines (slow pages, reports published...)
#
# Reads: the status file, the project's log, `gh pr list`, the workstation
# check, the project's script. Writes: nothing.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
export PATH="$HOME/.local/bin:$HOME/google-cloud-sdk/bin:$PATH"
SINCE=""
if [ "${1:-}" = --since ]; then SINCE=${2:?--since needs a time}; shift 2; fi
DIR=${1:?usage: tools/digest.sh [--since TIME] PROJECT_DIR}
DIR=$(cd "$DIR" && pwd)

DIGEST_REPOS=""; DIGEST_LOG=""; DIGEST_EXTRA=""
# shellcheck disable=SC1091
[ -f "$DIR/ops/project.env" ] && . "$DIR/ops/project.env"

if [ -z "$SINCE" ]; then
  SINCE=$(sed -n 's/^Updated: *\([0-9-]* [0-9:]* [A-Za-z]*\).*/\1/p' "$DIR/notes/status/driver.md" 2>/dev/null | head -1)
  [ -n "$SINCE" ] || { echo "no Updated: line in $DIR/notes/status/driver.md; pass --since" >&2; exit 2; }
fi
S=$(date -d "$SINCE" +%s 2>/dev/null) || { echo "cannot read the time '$SINCE'" >&2; exit 2; }

out=""
section() { [ -n "$2" ] && out+="$1"$'\n'"$(sed 's/^/  /' <<< "$2")"$'\n'; return 0; }

ws=$("$HERE/workstation-check.sh" --offline "$DIR" 2>&1 | grep -E '^ +(warn|FAIL)' | sed 's/^ *//')
section "workstation" "$ws"

if [ -n "$DIGEST_LOG" ] && [ -r "$DIGEST_LOG" ]; then
  lines=""; oks=0
  while IFS= read -r line; do
    t=$(date -d "${line:0:16} ${line:17:3}" +%s 2>/dev/null) || continue
    [ "$t" -ge "$S" ] || continue
    case "$line" in *" ok") oks=$((oks + 1)) ;; *) lines+="${line:5}"$'\n' ;; esac
  done < <(grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9:]{5} [A-Z]+ ' "$DIGEST_LOG")
  [ -n "$lines" ] && [ "$oks" -gt 0 ] && lines+="$oks run(s) ok"$'\n'
  section "checks since $SINCE" "$(cut -c1-200 <<< "${lines%$'\n'}")"
fi

prs=""
for r in $DIGEST_REPOS; do
  prs+=$(gh pr list -R "$r" --json number,title,author,statusCheckRollup -q '.[] |
    (if (.statusCheckRollup | length) == 0 then "no CI"
     elif any(.statusCheckRollup[]; .conclusion == "FAILURE" or .conclusion == "CANCELLED" or .conclusion == "TIMED_OUT") then "CI FAILING"
     elif any(.statusCheckRollup[]; .status != "COMPLETED") then "CI running"
     else "CI passing" end) as $ci
    | "'"${r#*/}"' #\(.number) \(.author.login | sub("^app/"; "")) \($ci): \(.title[0:60])"' 2>&1 | head -10)
  prs+=$'\n'
done
section "open pull requests" "$(grep . <<< "$prs")"

if [ -n "$DIGEST_EXTRA" ] && [ -x "$DIR/$DIGEST_EXTRA" ]; then
  section "project" "$("$DIR/$DIGEST_EXTRA" "$S" 2>&1 | cut -c1-200)"
fi

[ -n "$out" ] && printf '%s' "$out"
exit 0
