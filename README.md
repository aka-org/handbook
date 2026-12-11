# handbook

One person's working method for running several Claude Code sessions at
once, published as it is used: rules every session loads, role permissions,
and the shell and Python tools that enforce them. It is written for a
Linux workstation and one owner's habits (paths such as `~/repos` and
`~/.config/aka-org/` are that setup's). It is shared in case it is useful to
copy from; there is no support and no promise that it fits another setup, and
issues and pull requests from outside may go unanswered. Licensed under the
[MIT licence](LICENSE).

It is not an Anthropic product and is not endorsed by Anthropic. It is a set
of rules and scripts written for people who use Claude Code; "Claude" and
"Claude Code" are Anthropic's names, and the other product names below belong
to their owners.

How work is done in aka-org's repositories, whatever the project: the
documentation style, commits and pull requests, releases, runbooks, the
backlog, measuring before claiming, and how to work with the owner. Each
project's own `CLAUDE.md` keeps only what is that project's (its paths,
its data sources, its domain), and points here for the rest.

**New here, or copying the method?** Start with [OVERVIEW.md](OVERVIEW.md):
the whole method in one read -- workflow, enforcement, knowledge, settings,
tools, parallelism, cost, and what a repository needs to join. This README is
the maintainer's page: how the handbook is loaded, its settings and their
reasons, its files.

## How it is read

Every Claude Code session on the workstation loads it through one line in
the user-level `~/.claude/CLAUDE.md`:

```
@~/repos/handbook/CLAUDE.md
```

`CLAUDE.md` is the core every session loads, about 800 words; it imports
nothing. The area pages beside it are read when their area is worked: its
table says which page, before what. The checkout at
`~/repos/handbook` stays on `main` (work happens in a worktree), since the
import reads whatever that checkout holds. Cloud sessions and GitHub
Actions don't read `~/.claude`: one that needs the handbook clones it in
its setup step.

## The workstation's settings

Claude Code reads settings from layers, highest first (its documentation,
"Settings"): managed, the command line (`--settings`), the project's local
file (`.claude/settings.local.json`), the project's shared file
(`.claude/settings.json`), the user file (`~/.claude/settings.json`). The
same key takes the value of the highest layer that sets it; list keys
(`permissions.allow`) combine across layers; a `deny` beats an `allow` from
any layer; `autoMode` is read from the user file only, never from a
project's.

The handbook is not one of those layers. It is the source of two things: its
[claude/settings.json](claude/settings.json) becomes the *user* layer (the
keys every session shares), and its `CLAUDE.md` is imported by the user's
`CLAUDE.md`. Our files, lowest to highest:

| Layer | File | Holds | Reaches |
|---|---|---|---|
| user | `~/.claude/settings.json` | the handbook's shared keys (below) and the owner's own (model, theme, voice) | every repository and worktree |
| shared project | `<repo>/.claude/settings.json` (committed) | what only that repository needs: its commit-check hook; a `skillOverrides` entry `"on"` for a skill the shared settings turn off | the repository and all its worktrees |
| project local | `<repo>/.claude/settings.local.json` (ignored by git) | what Claude Code writes there (`/skills`, "don't ask again"): a draft, promote it by pull request or drop it | **one checkout**: a worktree does not have it |
| command line | `--settings <STATE_DIR>/<project>/roles/<role>.json` | permission rules only, built at each launch from `roles/` and the repository's `.claude/roles/project.json` | the launched session |

`~/.config/aka-org/config.env` is not a Claude Code layer: our scripts read it
(`tools/config.sh`). A repository adds to the user layer (hooks, permission
lists) and may turn a scalar back (a skill on); it cannot widen what a role
denies, and cannot set `autoMode`. A key that should hold in every repository
goes in the shared settings here, not in a repository's local file.

The shared settings, and why each is there (JSON has no comments, so the
reasons are this table; a key added to `claude/settings.json` gets a row):

| Key | Why |
|---|---|
| `statusLine` | `tools/statusline.sh`: the context in tokens and share, the plan's usage; saves each session's figures for `tools/usage.sh`; marks a session whose context reached `FRESH_CONTEXT_K` |
| `hooks.Notification`, `hooks.PreToolUse[AskUserQuestion]`, `hooks.UserPromptSubmit`, `hooks.PostToolUse[*]`, `hooks.Stop` | `tools/tmux-mark.sh`: the window's name and colour say who waits on the owner (`!` a choice, `+` a finished turn), `!` cleared when the owner types or a tool runs, `+` also when the owner switches to the window |
| `hooks.PostToolUse[Edit\|Write]` | `tools/status-time.py`: checks a status file's Updated line against the clock |
| `hooks.PreToolUse[Bash]` | `tools/commit-check.py`: the commit check (subject, pyflakes, shellcheck, `jq`, `terraform fmt`) every repository's commits run through |
| `hooks.PermissionDenied` | `tools/state.sh denied`: a denied command goes into the shared event log |
| `enabledPlugins`, `extraKnownMarketplaces` | the plugins every session has (and the ones turned off) |
| `skillOverrides` | skills nobody here uses, switched off: each listed skill costs tokens in every session's first call and every call after it |
| `autoMode.environment` | auto mode's description of the environment (what is production, what is sensitive, who merges); a template filled by `tools/automode.py` from each project's `ops/project.env` |

    tools/claude-settings.sh            # the difference, per shared key (exits 1 when they differ)
    tools/claude-settings.sh --apply    # sets the shared keys from here, after a backup

A change to the shared settings is a pull request here; after it merges,
the apply on the workstation. A key changed by hand (or by `/config`)
shows up in the difference: take it into this repository, or apply over
it.

## Files

| File | What it holds |
|---|---|
| [CLAUDE.md](CLAUDE.md) | the core, imported by `~/.claude/CLAUDE.md`, and the table of area pages |
| [OVERVIEW.md](OVERVIEW.md) | the whole method in one read, for someone outside: workflow, enforcement, knowledge, settings layers, tools, parallelism, cost, and what a repository needs to join (not imported: read to understand or copy the method) |
| [writing.md](writing.md) | comments and docstrings; data provenance; data files |
| [git.md](git.md) | commits, pull requests, releases, branches and worktrees, dependencies, ignore patterns |
| [operations.md](operations.md) | runbooks (the convention and template), expected events, secrets, infrastructure changes, runtime upgrades |
| [measuring.md](measuring.md) | thresholds, static checks, clean environments, similar cases, kept verification tools, checking before claiming, explaining, heavy work |
| [planning.md](planning.md) | the backlog, memories, judging a feature, skills, phases, plans, review output |
| [ui.md](ui.md) | charts, sorting, notes, phone layouts |
| [sessions.md](sessions.md) | parallel sessions, the part every launched session reads: roles, names, briefs, status files |
| [sessions-driver.md](sessions-driver.md) | the driver's round, the launcher, who is waiting, rights per role (not imported; the driver's brief names it) |
| [github.md](github.md) | the organisation's GitHub setup by hand: the automation App, merging and rulesets, the steps for a new repository (not imported: read when needed) |
| [repos.md](repos.md) | the repositories in `~/repos`: what each is, its project, active or not (not imported: read when needed) |
| [BACKLOG.md](BACKLOG.md) | the handbook's own open work, labelled as `planning.md` says (not imported: read when planning) |
| [templates/](templates/) | a session's brief and status file |
| [claude/settings.json](claude/settings.json) | the shared part of `~/.claude/settings.json` |
| [workstation.md](workstation.md) | every file the setup needs outside the repositories (keys, tokens, logins, tmux, `cs`, timers): owner, mode, check, how to recreate; `tools/workstation-check.sh` reads its table |
| [roles/](roles/) | the rights per role every project shares (`worker`, `ops`, `driver`) and the lists they expand with; a project adds its own targets in `.claude/roles/project.json`, merged by `tools/roles.py` |
| [config.example.env](config.example.env) | the workstation settings (`~/.config/aka-org/config.env`: repository, handbook, push-tool, archive and state paths), read by `tools/config.sh`; every key has a default |
| [tools/](tools/) | the sessions' launcher `sessions.sh`; the status line, the waiting mark, `usage.sh`, `waiting.py` (what waits on the owner, from the status files), `digest.sh` (what changed in a project since a time: for the driver's round), `role-tests.py` (the role rules' cases), `automode.py`; `claude-settings.sh`; `usage-sessions.py` (`usage.sh --tokens`: tokens per session from the transcripts; `--flow`: how the context ran; `--prompts`: tokens per prompt by source) with `usage-sessions-tests.py`, `store-server.sh` and `store-move.sh` (the reading store, `workstation.md`), `commit-check.py` and its `commit-check-tests.py`, the commit check every repository's commits run through (a user-level hook); `status-time.py`, the hook that checks a status file's Updated line against the clock; `render-review.sh`, a review file rendered into the store; `worktrees.sh` (a repository's worktrees and which can go; a project's `ops/worktrees.sh` calls it), `state.sh`, the sessions' shared state (the heavy-job slot, the event log, claims, the driver's watch) and its `state-tests.sh`; `context-note.py` (a hook: a note at the brief's `Handoff:` line, default 150k, and 30k below it: a session's handoff), `keepalive.py` and `driver-tick.py` (the driver's cache keep-alive and its five-line tick) with `keepalive-tests.py`, `role-settings-tests.py` (the role files' tool, skill and agent-type cuts), `bg-check.py` (a hook in every role: refuses a wait command ended with `&`) with `bg-check-tests.py`, `sessions-tests.sh` (the launcher's dry run on a scratch project), `tmux-mark-tests.sh` (the tab marks on a scratch tmux), `cleanup.sh` (a finished worktree and its branches, one asked command: the only cleanup path); `pr-watch.sh`, a session's wait on its pull request (one line when it merges, conflicts or a check turns red or green; `--once`, the one status read; `sessions.md`, "The merge watch"; it logs a merge or a red check as an event) and its `pr-watch-tests.sh`; `pr-guard.py` (hooks in every role: the watch's command after a pull request opens, a stop refused while one has no watch, the list again at a start) with `pr-guard-tests.py`; `brief-lint.py` (a brief's copied state: a backlog figure, a "to confirm" line, a unit without its "Still open?" step; the launcher warns with it) with `brief-lint-tests.py`; `claude-settings-tests.sh`, `claude-settings.sh` checked on throwaway files |

## Tools it uses

None of these is copied into this repository: the scripts call them when
they are installed, and each keeps its own licence (as last checked; read
the project's own terms before relying on this list).

| Tool | Used for | Licence |
|---|---|---|
| Claude Code | the sessions the rules are written for | Anthropic's commercial terms (not open source) |
| `git`, `tmux`, `flock`, `rsync` | worktrees; the session windows; the shared-state lock; the store move | GPL-2.0 (`git`, `flock` from util-linux), ISC (`tmux`), GPL-3.0 (`rsync`) |
| Python 3 and `pyflakes` | the tools and their tests; the static check | PSF licence; MIT |
| `jq`, `shellcheck` | the static checks on shell and JSON | MIT; GPL-3.0 |
| `gitleaks` | the secret scan in the commit check | MIT |
| `gh` (GitHub CLI) | pull-request and repository calls | MIT |
| Docker, Node.js, `marked` (via `npx`) | `render-review.sh` renders a Markdown file | Apache-2.0; MIT; MIT |
| Terraform, `kubectl`, `gcloud` | named in the operations pages and the role rules for infrastructure work | BUSL-1.1 (Terraform 1.6 and later); Apache-2.0; Google's Cloud SDK terms |

## Changing it

A pull request, as in any aka-org repository ([git.md](git.md)). A rule
that only one project needs goes in that project's `CLAUDE.md` instead. A
change to what [OVERVIEW.md](OVERVIEW.md) describes (a role, a layer, a tool,
a number it quotes, the joining checklist) updates it in the same pull
request; it holds nothing project-private or personal.
