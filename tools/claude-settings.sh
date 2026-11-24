#!/bin/bash
# tools/claude-settings.sh [--apply]
#
# Keeps the shared part of the workstation's Claude Code settings in step
# with this repository. claude/settings.json holds the keys every session
# shares -- the status line, the hooks, the plugins, auto mode's
# description of the environment; ~/.claude/settings.json holds those plus
# the owner's own (model, theme, voice, ...), which this script never
# touches.
#
# Without --apply it prints, per shared key, the difference between the
# user file and this repository's (`diff -u`, user file first), and exits 1
# when they differ, 0 when they match -- doctor scripts read that. With
# --apply it backs the user file up (settings.json.bak-<time>, beside it),
# then sets every shared key to this repository's value, whole: a key's
# value here replaces the user file's (a hook added only in the user file
# under a shared key is dropped -- add it here instead). Safe to run twice.
#
# Reads claude/settings.json beside this script's directory and
# ~/.claude/settings.json (CLAUDE_SETTINGS overrides). Needs jq.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
SHARED="$HERE/claude/settings.json"
USER_FILE=${CLAUDE_SETTINGS:-$HOME/.claude/settings.json}
[ -f "$SHARED" ] || { echo "no $SHARED" >&2; exit 2; }
# The user file's content; a missing file reads as empty, so the
# difference mode never writes anything.
user_json() { if [ -f "$USER_FILE" ]; then cat "$USER_FILE"; else echo '{}'; fi; }

differ=0
for key in $(jq -r 'keys[]' "$SHARED"); do
  if ! diff -q <(user_json | jq -S --arg k "$key" '.[$k]') <(jq -S --arg k "$key" '.[$k]' "$SHARED") >/dev/null; then
    differ=1
    echo "== $key"
    diff -u --label "$USER_FILE" --label "handbook claude/settings.json" \
      <(user_json | jq -S --arg k "$key" '.[$k]') <(jq -S --arg k "$key" '.[$k]' "$SHARED")
  fi
done

if [ "${1:-}" != --apply ]; then
  [ $differ = 0 ] && echo "the shared settings match"
  exit $differ
fi
[ $differ = 0 ] && { echo "nothing to apply"; exit 0; }
if [ -f "$USER_FILE" ]; then
  backup="$USER_FILE.bak-$(date +%Y%m%d-%H%M%S)"
  cp "$USER_FILE" "$backup"
else
  backup="(none: there was no file)"
  mkdir -p "$(dirname "$USER_FILE")"
fi
user_json | jq -s '.[0] + .[1]' - "$SHARED" > "$USER_FILE.tmp" && mv "$USER_FILE.tmp" "$USER_FILE"
echo "applied; the previous file is $backup"
