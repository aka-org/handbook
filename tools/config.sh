# Sourced by the handbook's tools: loads the workstation settings.
#
# Sets REPOS_DIR, HANDBOOK_DIR, GH_ORG, PUSH_TOOL, NOTES_ARCHIVE_DIR,
# RENDER_DIR and STATE_DIR (config.example.env describes each). Values come
# from ~/.config/aka-org/config.env (or $AKA_CONFIG) when it exists, else
# from the defaults below, so nothing needs the file to exist. A key already
# set in the environment is left as it is. The file is
# parsed as plain KEY=value lines, never executed; only the keys above are
# taken, and a leading "~" or "$HOME" is expanded.
# Reads: the config file. Writes: nothing.

_cfg_default() {
  case "$1" in
    REPOS_DIR) echo "$HOME/repos" ;;
    HANDBOOK_DIR) echo "$HOME/repos/handbook" ;;
    GH_ORG) echo aka-org ;;
    PUSH_TOOL) echo "$HOME/repos/gcp-infra/tools/ghpr" ;;
    NOTES_ARCHIVE_DIR) echo "$HOME/pokechamps-notes-archive" ;;
    RENDER_DIR) echo /mnt/c/Users/aggel/Documents/Claudestore ;;
    STATE_DIR) echo "$HOME/.local/state" ;;
  esac
}

_cfg_file=${AKA_CONFIG:-$HOME/.config/aka-org/config.env}
for _k in REPOS_DIR HANDBOOK_DIR GH_ORG PUSH_TOOL NOTES_ARCHIVE_DIR RENDER_DIR STATE_DIR; do
  [ -z "${!_k:-}" ] || continue   # a value already in the environment wins
  _v=""
  if [ -r "$_cfg_file" ]; then
    _v=$(grep -m1 "^$_k=" "$_cfg_file" | cut -d= -f2-)
    case "$_v" in
      "~"|"~/"*) _v="$HOME${_v#\~}" ;;
      '$HOME'|'$HOME/'*) _v="$HOME${_v#\$HOME}" ;;
    esac
  fi
  [ -n "$_v" ] || _v=$(_cfg_default "$_k")
  printf -v "$_k" '%s' "$_v"
done
unset _k _v _cfg_file
unset -f _cfg_default
