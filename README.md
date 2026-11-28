# handbook

How work is done in aka-org's repositories, whatever the project: the
documentation style, commits and pull requests, releases, runbooks, the
backlog, measuring before claiming, and how to work with the owner. Each
project's own `CLAUDE.md` keeps only what is that project's (its paths,
its data sources, its domain), and points here for the rest.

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

[claude/settings.json](claude/settings.json) is the part of
`~/.claude/settings.json` every session shares: the status line, the
hooks (the tmux marks on a waiting window and a finished turn; they add to whatever a project's
own settings run), the plugins, and auto mode's description of the
environment (`autoMode.environment`: the organisation, the projects, what
is production and what is sensitive). That text is a template: its
`{{PLACEHOLDERS}}` are filled by `tools/automode.py` from each project's
`ops/project.env` (production project, hosts, context, and the few
sentences a project writes for it), so the handbook holds nothing of any
one project. The owner's own keys (model, theme, voice) live only in their
file.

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
| [writing.md](writing.md) | comments and docstrings; data provenance; data files |
| [git.md](git.md) | commits, pull requests, releases, branches and worktrees, dependencies, ignore patterns |
| [operations.md](operations.md) | runbooks (the convention and template), expected events, secrets, infrastructure changes, runtime upgrades |
| [measuring.md](measuring.md) | thresholds, static checks, clean environments, similar cases, kept verification tools, checking before claiming, explaining, heavy work |
| [planning.md](planning.md) | the backlog, memories, judging a feature, skills, phases, plans, review output |
| [ui.md](ui.md) | charts, sorting, notes, phone layouts |
| [sessions.md](sessions.md) | parallel sessions, the part every launched session reads: roles, names, briefs, status files |
| [sessions-driver.md](sessions-driver.md) | the driver's round, the launcher, who is waiting, rights per role (not imported; the driver's brief names it) |
| [repos.md](repos.md) | the repositories in `~/repos`: what each is, its project, active or not (not imported: read when needed) |
| [templates/](templates/) | a session's brief and status file |
| [claude/settings.json](claude/settings.json) | the shared part of `~/.claude/settings.json` |
| [workstation.md](workstation.md) | every file the setup needs outside the repositories (keys, tokens, logins, tmux, `cs`, timers): owner, mode, check, how to recreate; `tools/workstation-check.sh` reads its table |
| [roles/](roles/) | the rights per role every project shares (`worker`, `ops`, `driver`) and the lists they expand with; a project adds its own targets in `.claude/roles/project.json`, merged by `tools/roles.py` |
| [config.example.env](config.example.env) | the workstation settings (`~/.config/aka-org/config.env`: repository, handbook, push-tool, archive and state paths), read by `tools/config.sh`; every key has a default |
| [tools/](tools/) | the sessions' launcher `sessions.sh`; the status line, the waiting mark, `usage.sh`, `waiting.py` (what waits on the owner, from the status files), `role-tests.py` (the role rules' cases), `automode.py`; `claude-settings.sh`; `usage-sessions.py` (`usage.sh --tokens`: tokens per session from the transcripts), `store-server.sh` and `store-move.sh` (the reading store, `workstation.md`), `commit-check.py` and its `commit-check-tests.py`, the commit check every repository's commits run through (a user-level hook); `status-time.py`, the hook that checks a status file's Updated line against the clock; `render-review.sh`, a review file rendered into the store; `state.sh`, the sessions' shared state (the heavy-job slot, the event log, claims, the driver's watch) and its `state-tests.sh`; `claude-settings-tests.sh`, `claude-settings.sh` checked on throwaway files |

## Changing it

A pull request, as in any aka-org repository ([git.md](git.md)). A rule
that only one project needs goes in that project's `CLAUDE.md` instead.
