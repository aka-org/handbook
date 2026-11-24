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

`CLAUDE.md` here is the index; it imports each topic file. The checkout at
`~/repos/handbook` stays on `main` (work happens in a worktree), since the
import reads whatever that checkout holds. Cloud sessions and GitHub
Actions don't read `~/.claude`: one that needs the handbook clones it in
its setup step.

## The tools' wiring

`~/.claude/settings.json` runs the tools for every session (the hooks add
to whatever a project's own settings run):

```json
{
  "statusLine": {"type": "command", "command": "~/repos/handbook/tools/statusline.sh", "refreshInterval": 60},
  "hooks": {
    "Notification": [{"hooks": [{"type": "command", "command": "~/repos/handbook/tools/tmux-mark.sh on"}]}],
    "Stop": [{"hooks": [{"type": "command", "command": "~/repos/handbook/tools/tmux-mark.sh on"}]}],
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "~/repos/handbook/tools/tmux-mark.sh off"}]}]
  }
}
```

## Files

| File | What it holds |
|---|---|
| [CLAUDE.md](CLAUDE.md) | the index, imported by `~/.claude/CLAUDE.md` |
| [docs-style.md](docs-style.md) | comments and docstrings; data provenance; data files |
| [git.md](git.md) | commits, pull requests, releases, branches and worktrees, dependencies |
| [operations.md](operations.md) | runbooks (the convention and template), secrets, infrastructure changes |
| [practice.md](practice.md) | the backlog, thresholds, static checks, testing from a clean environment, runtime upgrades, phases |
| [working-with-me.md](working-with-me.md) | measuring and verifying, plans and decisions, explaining, output |
| [ui.md](ui.md) | charts, sorting, notes, phone layouts |
| [sessions.md](sessions.md) | parallel sessions: roles, names, briefs, the launcher, who is waiting, rights |
| [repos.md](repos.md) | the repositories in `~/repos`: what each is, its project, active or not (not imported: read when needed) |
| [templates/](templates/) | a session's brief and status file |
| [tools/](tools/) | the sessions' launcher `sessions.sh`; the status line, the waiting mark, `usage.sh` (wired in `~/.claude/settings.json`) |

## Changing it

A pull request, as in any aka-org repository ([git.md](git.md)). A rule
that only one project needs goes in that project's `CLAUDE.md` instead.
