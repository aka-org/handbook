# Running a project with parallel sessions

Several Claude Code sessions work on one project at once, each on its own
piece, coordinated through files the owner can read. A project's own docs
name its launcher, its role files and where its notes live; this page is
the method.

## Roles and names

- **Standing roles**, carried across phases and started fresh for each
  phase from a role brief:
  - `driver` -- coordination: reads the other sessions' status, collects
    what waits on the owner, writes the decision material and the next
    briefs, runs research as background agents. Never implements, and
    writes only the notes: a decision that changes the backlog, the plan
    or the docs is made into a docs pull request by `ops` (or by the
    worker whose unit it concerns).
  - `ops` -- releases, deploy watches, daily checks and standing duties;
    the only session that pushes branches and opens pull requests for
    shipped work.
- **Temporary sessions**: a phase's units, `<phase>-<topic>`; ad-hoc work,
  `adhoc-<topic>`. Each ends when its brief's "Done when" is met.
- **Retiring a session**: its status file's first line ends in
  `-- closed`, its last update says why; the launcher then gives it no
  window and never resumes it. Its brief and status file stay with the
  notes until the phase close archives them; follow-up work is a new
  session with a new name.
- **One name everywhere**: the brief `next_agent_brief_<name>.md`, the
  status file `status/<name>.md` (both in the project's notes directory),
  the worktree `../<repo>-<name>`, the tmux window, and the session itself
  (`claude -n <name>`; `/rename <name>` in a running one).

## Briefs and status files

A session starts from its brief and keeps its status file current after
each step; the driver reads the status files, never the sessions'
transcripts. The templates: [templates/brief.md](templates/brief.md) and
[templates/status.md](templates/status.md). A brief names what ships
together and what only the owner can do, up front.

## The launcher

One command opens every session in one tmux session, a window per brief:
a session that has a conversation is resumed (`claude -r <id>`), a new
one is started on its brief with an ID the launcher chooses
(`claude --session-id <uuid> -n <name>`) and records, so the record is
always right. Running it again re-attaches and reopens any closed window.
A session already running outside tmux is never started a second time.
It brings the handbook's checkout up to date first (only when clean and on
`main`).

## Who is waiting

- **The window list**: a session waiting for its owner -- a permission
  prompt, or a turn finished -- has its tmux window marked `!`
  ([tools/tmux-mark.sh](tools/tmux-mark.sh), run by the `Notification`,
  `Stop` and `UserPromptSubmit` hooks in `~/.claude/settings.json`).
- **The status line** of every session: its name, the model, the context
  used, the subscription's 5-hour and weekly usage
  ([tools/statusline.sh](tools/statusline.sh)); `tools/usage.sh` lists
  every session's at once.

## Rights per role

Each role starts with a settings file (`claude --settings <file>`) whose
deny and ask rules take away what the role mustn't do: a worker edits,
tests and commits in its worktree but doesn't push, open pull requests or
write to production; `ops` opens pull requests and is asked before any
production write or `--apply`; the driver edits only the notes. Nobody
merges -- the owner does. These rules prevent mistakes, not misuse: every
session runs as the same user with the same keys, and a rule matches the
command's text, not every way of running the same program.

## Messages between sessions

Sessions message each other with Claude Code's `SendMessage`. A message
from another session is a teammate's request, not the owner's approval:
it never grants a permission, a deploy or a merge the owner hasn't given.
