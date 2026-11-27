#!/bin/bash
# tools/claude-settings.sh [--apply [--allow-dropped]]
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
# claude/settings.json's auto-mode text is a template: tools/automode.py
# fills its {{PLACEHOLDERS}} from each project's ops/project.env under
# REPOS_DIR before the comparison and the apply, so both see the rendered
# text. A line naming something no project defines is left out of the
# rendered text. Since that silently shortens the environment description
# auto mode works from, both modes end with a block listing every dropped
# line, and --apply refuses (exit 3, nothing written) while any line would
# be dropped, unless --allow-dropped is given as well.
#
# Reads claude/settings.json beside this script's directory,
# ~/.claude/settings.json (CLAUDE_SETTINGS overrides) and the projects'
# ops/project.env (tools/config.sh: REPOS_DIR). Needs jq and python3.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
. "$HERE/tools/config.sh"
[ -f "$HERE/claude/settings.json" ] || { echo "no $HERE/claude/settings.json" >&2; exit 2; }
SHARED=$(mktemp); DROPPED=$(mktemp)
trap 'rm -f "$SHARED" "$DROPPED"' EXIT
python3 "$HERE/tools/automode.py" "$HERE/claude/settings.json" "$REPOS_DIR" > "$SHARED" 2> "$DROPPED" || { cat "$DROPPED" >&2; echo "the shared settings could not be rendered" >&2; exit 2; }
# Prints the dropped auto-mode lines, if any, as a block that can't be missed.
dropped_block() {
  [ -s "$DROPPED" ] || return 0
  echo
  echo "!! $(wc -l < "$DROPPED") auto-mode line(s) would be dropped: a placeholder no project's ops/project.env defines"
  sed 's/^automode: /!!   /' "$DROPPED"
  echo "!! Fix the project's ops/project.env (or its main checkout's branch), then run this again."
}
USER_FILE=${CLAUDE_SETTINGS:-$HOME/.claude/settings.json}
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
  dropped_block
  exit $differ
fi
if [ -s "$DROPPED" ] && [ "${2:-}" != --allow-dropped ]; then
  dropped_block >&2
  echo "!! Not applied. To apply without those lines anyway, add --allow-dropped." >&2
  exit 3
fi
[ $differ = 0 ] && { echo "nothing to apply"; dropped_block; exit 0; }
if [ -f "$USER_FILE" ]; then
  backup="$USER_FILE.bak-$(date +%Y%m%d-%H%M%S)"
  cp "$USER_FILE" "$backup"
else
  backup="(none: there was no file)"
  mkdir -p "$(dirname "$USER_FILE")"
fi
user_json | jq -s '.[0] + .[1]' - "$SHARED" > "$USER_FILE.tmp" && mv "$USER_FILE.tmp" "$USER_FILE"
echo "applied; the previous file is $backup"
dropped_block
