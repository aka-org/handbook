#!/bin/bash
# tools/workstation-check.sh [--offline] [PROJECT_DIR...]
#
# Checks every row of the table in ../workstation.md (between its markers)
# and of each PROJECT_DIR's `ops/workstation.json` (a project's own rows: a
# token or a timer only that project needs; a JSON array of objects with
# the table's columns as keys `path`, `what`, `owner`, `mode`, `check`,
# `recreated_by`, read the way the table's are; a project without the file
# adds none):
# the path exists (a glob must match), its mode is no more permissive than
# the row's, and the row's check passes. Prints one line per row, `ok`,
# `warn` (a tool's own file missing, or a network check unreachable) or
# `FAIL` (one of ours missing or too open, or a check failing), each with
# how to recreate it; exits 1 when any line FAILs. --offline skips the
# checks that need the network (gh, gcloud, cloudflare).
#
# Reads: the table, the projects' `ops/workstation.json`, the listed paths (modes only; never a file's content
# except the grep checks' target and, for `cloudflare`, the token sent to
# Cloudflare's token-verify endpoint), ssh's resolved configuration for
# github.com, systemd's user timers. Writes: nothing.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PAGE="$HERE/../workstation.md"
OFFLINE=false; [ "${1:-}" = "--offline" ] && { OFFLINE=true; shift; }
FAILED=0
. "$HERE/config.sh"
export PATH="$HOME/.local/bin:$HOME/google-cloud-sdk/bin:$PATH"

say() { printf '  %-5s %s\n' "$1" "$2"; }
bad() { say "$1" "$2 -- $3"; [ "$1" = FAIL ] && FAILED=1; }

trim() { local s=$1; s=${s#"${s%%[![:space:]]*}"}; echo "${s%"${s##*[![:space:]]}"}"; }
unbt() { local s; s=$(trim "$1"); s=${s#\`}; echo "${s%\`}"; }

rows=$(awk '/<!-- workstation:start -->/{f=1;next} /<!-- workstation:end -->/{f=0} f && /^\| `/' "$PAGE")
[ -n "$rows" ] || { echo "no rows in $PAGE" >&2; exit 2; }
for project in "$@"; do
  list="$project/ops/workstation.json"
  [ -f "$list" ] || continue
  extra=$(jq -r '.[] | "| `\(.path)` | \(.what) | \(.owner) | \(.mode) | `\(.check)` | \(.recreated_by) |"' "$list") \
    || { echo "$list is not a JSON array of rows" >&2; exit 2; }
  rows+=$'\n'"$extra"
done

while IFS='|' read -r _ path what owner mode check how _; do
  path=$(unbt "$path"); path=${path//\{SSH_KEY\}/$SSH_KEY}; owner=$(trim "$owner"); mode=$(trim "$mode"); check=$(unbt "$check"); how=$(trim "$how")
  sev=FAIL; [ "$owner" = tool ] && sev=warn
  files=$(compgen -G "${path/#\~/$HOME}")
  if [ -z "$files" ]; then bad "$sev" "$path missing" "$how"; continue; fi
  open=""
  if [ "$mode" != "-" ]; then
    for f in $files; do
      m=$(stat -c %a "$f")
      [ $(( 8#$m & ~8#$mode )) -eq 0 ] || open="$f is $m, not $mode or stricter"
    done
  fi
  if [ -n "$open" ]; then bad FAIL "$open" "chmod $mode"; continue; fi
  f=${files%%$'\n'*}
  case "$check" in
    private|present|"") ok=true; msg="" ;;
    ssh-github) ssh -G github.com </dev/null 2>/dev/null | grep -qxiE "identityfile (~|$HOME)/${SSH_KEY#"$HOME"/}" && ok=true || { ok=false; msg="doesn't name $SSH_KEY for github.com"; } ;;
    shared) "$HERE/claude-settings.sh" >/dev/null 2>&1 && ok=true || { ok=false; msg="differs from the handbook's shared settings"; } ;;
    grep:*) grep -qF -- "${check#grep:}" "$f" && ok=true || { ok=false; msg="lacks \"${check#grep:}\""; } ;;
    contexts:*) ok=true; for c in $(echo "${check#contexts:}" | tr , ' '); do kubectl config get-contexts -o name 2>/dev/null | grep -qx "$c" || { ok=false; msg="no kube context $c"; }; done ;;
    timers:*) g=${check#timers:}; n=${g##*:}; g=${g%:*}
      c=$(systemctl --user list-timers "${g%.timer}*" --no-legend 2>/dev/null | grep -c .)
      [ "$c" -ge "$n" ] && ok=true || { ok=false; msg="$c of $n timers active"; } ;;
    claude-login:*)
      # The login's end date (`claude auth status`, local); inside N days is a
      # FAIL, not the warn a tool's file gets: unattended `claude -p` runs stop at it.
      end=$(claude auth status 2>/dev/null | jq -r '.loginExpiresAt // empty' 2>/dev/null)
      left=$(( ( $(date -d "${end:-1970-01-01}" +%s) - $(date +%s) ) / 86400 ))
      if [ -z "$end" ]; then ok=false; msg="claude auth status gave no loginExpiresAt"
      elif [ "$left" -le "${check#claude-login:}" ]; then bad FAIL "$path: the Claude sign-in ends $end (in $left days)" "$how"; continue
      else ok=true; fi ;;
    gh|gcloud|cloudflare)
      if $OFFLINE; then say skip "$path ($check: offline)"; continue; fi
      case "$check" in
        gh) gh auth status >/dev/null 2>&1 && ok=true || { ok=false; msg="gh is not logged in"; } ;;
        gcloud) gcloud auth print-access-token >/dev/null 2>&1 && ok=true || { ok=false; msg="gcloud is not logged in"; } ;;
        cloudflare) s=$(curl -s -m 20 -H "Authorization: Bearer $(cat "$f")" https://api.cloudflare.com/client/v4/user/tokens/verify | jq -r '.result.status // empty' 2>/dev/null)
          [ "$s" = active ] && ok=true || { ok=false; msg="Cloudflare says '${s:-nothing}'"; } ;;
      esac ;;
    *) ok=false; msg="unknown check '$check'" ;;
  esac
  if $ok; then say ok "$path"; else bad "$sev" "$path: $msg" "$how"; fi
done <<< "$rows"
exit $FAILED
