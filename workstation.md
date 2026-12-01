# The workstation

Every file the setup needs outside the repositories, in one place: what it
is, who owns its location, its mode, how to recreate it on a new machine.
No value is written here or anywhere in a repository.

- **Owner**: `us` -- the files in `~/.config/aka-org/` (directory 700, files
  600) and the ones we write by hand; `tool` -- a location a tool owns
  (`~/.ssh`, `~/.config/gcloud`, `~/.kube`, `~/.config/gh`, `~/.claude`),
  listed here and never moved.
- **Mode**: the most permissive mode accepted; `-` when none is required.
- **Check**: what `tools/workstation-check.sh` verifies beyond the path
  existing (the project doctors call it): `private` the mode only; `present` the path exists;
  `ssh-github` the SSH config names the key for github.com; `shared`
  `claude-settings.sh` reports no difference; `grep:TEXT` the file contains
  TEXT; `contexts:A,B` those kube contexts exist; `timers:GLOB:N` at least N
  matching user timers; `claude-login:N` `claude auth status`'s
  `loginExpiresAt` is more than N days away; and, with the network, `gh`, `gcloud` and
  `cloudflare` (the token is accepted).

The table is the machine-readable list of what every project needs: one row
per file, columns in the order below, parsed between the markers. A file
only one project needs (its token, its timers) is a row of that project's
`ops/workstation.json` instead, a JSON array of objects with keys `path`,
`what`, `owner`, `mode`, `check`, `recreated_by` (the column names), which
`tools/workstation-check.sh` reads for each project directory it is given.

<!-- workstation:start -->
| Path | What | Owner | Mode | Check | Recreated by |
|---|---|---|---|---|---|
| `{SSH_KEY}` | the GitHub SSH key (`SSH_KEY` in `config.env`) | tool | 600 | private | `ssh-keygen -t ed25519 -f <the key's path>`; add the `.pub` on GitHub (Settings, SSH keys); remove the old key |
| `~/.ssh/config` | names that key for `github.com` (`IdentityFile` the same key, `IdentitiesOnly yes`) | tool | 600 | ssh-github | write the `Host github.com` block |
| `~/.config/aka-org/github-app.env` | `tools/ghpr`'s App id, key path, reviewers | us | 600 | private | `github.md`, "The automation App" |
| `~/.config/aka-org/github-app.pem` | the GitHub App's private key | us | 600 | private | a new key on the App's settings page; revoke the old one |
| `~/.config/aka-org/config.env` | the workstation settings the handbook's tools read (`config.example.env`) | us | 600 | private | copy `config.example.env`, edit the paths |
| `~/.config/gh/hosts.yml` | `gh`'s login | tool | 600 | gh | `gh auth login` (SSH protocol, scopes `repo`, `read:org`) |
| `~/.config/gcloud/application_default_credentials.json` | Terraform from the workstation | tool | 600 | gcloud | `gcloud auth application-default login` |
| `~/.kube/config` | the kube contexts `minikube` and the project's production one | tool | 600 | contexts:minikube | `minikube start`; the project's `gcloud container clusters get-credentials` line (its development doc) |
| `~/.claude/settings.json` | the shared Claude Code settings (status line, hooks, auto mode) | tool | - | shared | `tools/claude-settings.sh --apply` |
| `~/.claude/CLAUDE.md` | imports the handbook for every session | tool | - | grep:handbook/CLAUDE.md | one line: `@~/repos/handbook/CLAUDE.md` |
| `~/.claude/.credentials.json` | the Claude sign-in that unattended `claude -p` runs (the scheduled checks) use; it ends on a fixed date whatever its renewals | tool | 600 | claude-login:7 | `claude auth login` (or `claude setup-token` for unattended jobs) |
| `~/.tmux.conf` | draws a waiting window white on red | us | - | grep:m:!* | the lines in the handbook's `sessions-driver.md` ("Who is waiting") |
| `~/.bashrc` | the `cs` function that runs the launcher | us | - | grep:cs() | the line below (the project's development doc points here) |
| `~/claudestore` | the store of reading files and notes archives, one folder per project (`STORE_DIR`) | us | - | present | `mkdir ~/claudestore`; `tools/store-move.sh PROJECT --apply` copies the older locations in |
| `~/.local/bin/gitleaks` | the secret scanner the commit checks run on staged changes (pinned release 8.30.1, its checksum verified against the release's checksums file) | tool | - | present | download `gitleaks_8.30.1_linux_x64.tar.gz` and `gitleaks_8.30.1_checksums.txt` from the gitleaks GitHub release `v8.30.1`; `sha256sum -c --ignore-missing` the checksums file; `install -m 755 gitleaks ~/.local/bin/` |
| `/usr/bin/shellcheck` | the shell linter the commit check runs on staged scripts (without it only `bash -n` runs) | tool | - | present | `sudo apt install -y shellcheck` (the owner runs it) |
| `/usr/bin/jq` | reads JSON in the status line, the usage list and the commit check's JSON test | tool | - | present | `sudo apt install -y jq` (the owner runs it) |
| `/usr/local/bin/terraform` | the commit check's `terraform fmt -check` on staged `.tf` files | tool | - | present | HashiCorp's install steps for Ubuntu (the owner runs them) |
<!-- workstation:end -->

## The `cs` function

`~/.bashrc` holds one function that runs the launcher on a project and
passes everything else to it (`cs --stop ops`, `cs ~/repos/myapp
--fresh driver`, `cs ops`). Its first argument is the project only when
it is a directory that holds `notes/`, or a path containing a `/`;
otherwise it is an option or a session name (a bare `ops` is the session,
not the folder `ops/` of the current project). Outside a project the
launcher finds it from the session name or the project's name (`cs R-site2`,
`cs myapp`):

```bash
cs() { local d=.; case "${1:-}" in */*) [ -d "$1" ] && { d=$1; shift; } ;; ?*) [ -d "$1/notes" ] && { d=$1; shift; } ;; esac; SESSIONS_CMD=cs ~/repos/handbook/tools/sessions.sh "$d" "$@"; }
```

## Review files

The owner's reading files and the notes archive are one store on Linux,
`STORE_DIR` (`~/claudestore`, `config.example.env`), one folder per project:
`<STORE_DIR>/<project>/archive/` holds a closed phase's notes
(`NOTES_ARCHIVE_DIR`, derived from it) and `<STORE_DIR>/<project>/<phase>/`
the rendered reviews of a phase (`phaseR/`); never Downloads, never the
Windows side. `tools/store-server.sh` serves the store on `127.0.0.1:STORE_PORT`
(8765), in a tmux window named `store` that every launcher run opens when it
is missing. `tools/render-review.sh FILE.md PROJECT PHASE --open` renders a
review file into the phase's folder and opens it in the Windows browser: the
Markdown goes through `marked` (pinned) in a `node:26-alpine` container (the
Python `markdown` package isn't installed here), with a light and dark
stylesheet and tables, and `cmd.exe` is called by its full path
(`/mnt/c/Windows/System32/cmd.exe`, not on `PATH`). `tools/store-move.sh
PROJECT` copies an older archive and review folder into this layout (a dry
run until `--apply`; it leaves the originals).

## Memory

The host has about 7.7 GB, with minikube holding a large share; one teams
preview peaks near 1.6 GB. Three heavy jobs run in parallel, each loading
every regulation, exhausted it and crashed the host. Heavy local jobs (a
teams preview, classifying all regulations' real teams, a bring or race
check) run one at a time after `free -h`, one regulation per process when a
job loads several, and a local API or waiting loop is stopped when done. The
same limit holds for sessions: it is why `MAX_SESSIONS` is 2.

## Gaps this list doesn't close
- `gcloud`'s login has no file to check: the `gcloud` check asks it for a
  token.
- A project adds its own credentials (the production kube context, Secret
  Manager values) to its own development doc; this page holds what every
  project needs.
