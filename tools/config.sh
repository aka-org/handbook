# Sourced by the handbook's tools: loads the workstation settings.
#
# Sets REPOS_DIR, HANDBOOK_DIR, PUSH_TOOL, STORE_DIR, STORE_PORT,
# NOTES_ARCHIVE_DIR, STATE_DIR, MAX_SESSIONS and SSH_KEY (config.example.env
# describes each). NOTES_ARCHIVE_DIR is derived when not set:
# <STORE_DIR>/<project>/archive, <project> being $PROJECT (the caller sets it,
# as sessions.sh does; a session archiving notes sets it to its project's
# name before sourcing this file). Values come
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
    PUSH_TOOL) echo "$HANDBOOK_DIR/tools/ghpr" ;;
    STORE_DIR) echo "$HOME/claudestore" ;;
    STORE_PORT) echo 8765 ;;
    NOTES_ARCHIVE_DIR) echo "$STORE_DIR/${PROJECT:-PROJECT}/archive" ;;
    STATE_DIR) echo "$HOME/.local/state" ;;
    MAX_SESSIONS) echo 2 ;;
    SSH_KEY) echo "$HOME/.ssh/id_ed25519" ;;
  esac
}

_cfg_file=${AKA_CONFIG:-$HOME/.config/aka-org/config.env}
for _k in REPOS_DIR HANDBOOK_DIR PUSH_TOOL STORE_DIR STORE_PORT NOTES_ARCHIVE_DIR STATE_DIR MAX_SESSIONS SSH_KEY; do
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
