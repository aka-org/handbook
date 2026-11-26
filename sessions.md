# Running a project with parallel sessions

Several Claude Code sessions work on one project at once, each on its own
piece, coordinated through files the owner can read. A project's own docs
name its launcher, its role files and where its notes live; this page is
the method.

## Roles and names

- **Roles are rights profiles** on one kind of session, picked by the
  brief's `Role:` line (below):
  - `worker` -- edits, tests and commits in its worktree, pushes its own
    branch and opens its pull request with the push tool, reads
    production. The default for every session.
  - `ops` -- a worker that may also *ask* for production writes and
    `--apply` (releases, deploy watches, daily checks, standing duties).
    Started on demand, not standing.
  - `driver` -- coordination, the only standing session, started fresh for
    each phase from a role brief: reads the other sessions' status,
    collects what waits on the owner, writes the decision material and
    the next briefs, runs research as background agents, and starts and
    stops the other sessions itself (below). Never implements, and
    writes only the notes: a decision that changes the
    backlog, the plan or the docs is made into a docs pull request by a
    worker (or by `ops`).
  - Every role: never merges, pushes `main`, tags, force-pushes without
    `--force-with-lease`, approves a build, or writes the owner's own
    settings (`~/.claude/settings.json`, `~/.config/aka-org/`); the owner
    edits those by hand.
- **Temporary sessions**: a phase's units, `<phase>-<topic>`; ad-hoc work,
  `adhoc-<topic>`. Each ends when its brief's "Done when" is met.
- **Retiring a session**: its status file's first line ends in
  `-- closed`, its last update says why; the launcher then gives it no
  window and never resumes it. Its brief and status file stay with the
  notes until the phase close archives them; follow-up work is a new
  session with a new name.
- **Retired or stopped**: a temporary session (`adhoc-*`, a phase unit)
  is *closed* when its brief's "Done when" is met -- the status file's
  first line ends in `-- closed`, and it is never resumed. An on-demand
  role session (`ops`) is *stopped*, never closed: it has no "Done when",
  the driver starts it again each time it is needed, and its status file
  stays open. A stopped session keeps its record and transcript.
- **Resume or start fresh**: the driver resumes a stopped session when its
  context is under about 50% and its unit continues; otherwise it starts
  it fresh (`--fresh`) from its brief and status file. An `ops` session
  is started fresh from its brief each time by default; a standing role
  (the driver) is restarted fresh at about 50% or at a phase boundary.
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

A time written for the owner (a status file's "Updated", a report, a
message) is Athens time with its zone label, read from `date '+%F %R %Z'`
and never typed from memory.

## The driver's round

The driver starts and stops the sessions by need; the owner starts
nothing but the driver. A round:

1. Read every status file through `tools/waiting.py <project dir>` (the
   owner's questions, session ages, closed sessions whose worktree
   remains) and `sessions.sh --list <project dir>` (who runs).
2. Stop a session that has met its "Done when" (and close it, if
   temporary) or reached its budget: `sessions.sh --stop NAME <project
   dir>`, which waits for the session to exit.
3. Start what is needed, one at a time: `sessions.sh --detach <project
   dir> NAME`, or `--detach --fresh NAME <project dir>` for a fresh
   conversation. At most `MAX_SESSIONS` (default 2) sessions besides the
   driver run at once; the launcher refuses a third, so a new one waits
   for a stop.
4. Write what waits on the owner, and the next briefs, into the notes.

These three launcher forms (`--detach`, `--stop`, `--list`) are the only
ones the driver's role allows; the driver never stops or restarts itself
(the launcher refuses a stop run from the window it targets).

## The launcher

[tools/sessions.sh](tools/sessions.sh) `<project dir>` opens a project's
sessions in one tmux session named after the project (`pokechamps`), a
window per brief in its `notes/`: a session that has a conversation is
resumed (`claude -r <id>`), a new one is started on its brief with an ID
the launcher chooses (`claude --session-id <uuid> -n <name>`) and records
(`~/.local/state/<project>/sessions.tsv`), so the record is always right.
Running it again re-attaches and reopens any closed window. A session
already running outside tmux is never started a second time. It brings
the handbook's checkout up to date first (only when clean and on `main`).

- **Detached, stopped, listed, capped**: `--detach <project dir> NAME`
  starts the one session NAME in its own window without attaching or
  touching any other window. `--stop NAME <project dir>` types `/exit`
  into its window, waits for the claude process to end and then closes
  the window (a session stuck on a prompt is left running and said so).
  `--list <project dir>` shows every recorded session as running,
  stopped or closed, with its window. A start or resume of a session
  other than the driver is refused while `MAX_SESSIONS` such sessions
  are running (live claude processes, not windows; `MAX_SESSIONS` in
  `~/.config/aka-org/config.env`, default 2).
- **An exited session's window**: a window whose pane runs no claude
  process counts as stopped, like a note window: a start or resume
  replaces its pane.
- **A fresh start**: `tools/sessions.sh --fresh NAME <project dir>`
  restarts a session on a new conversation (a new `--session-id`, first
  prompt "read the brief and your status file, and continue") and records
  the new ID in place of the old, so later runs resume the fresh one. It
  works only when the session isn't running, and says so otherwise; the
  old transcript stays on disk. Restart a standing role fresh when its
  context passes about 50% or at a phase boundary.
- **Role and model** come from the brief: a `Role: driver|ops|worker`
  line (else `driver` and `ops` by name, any other name a worker) picks
  the project's `.claude/roles/<role>.json`, passed with `--settings`; a
  `Model: opus|sonnet|haiku` line overrides the role's model (Opus for
  the driver and workers, Sonnet for ops).
- **Several projects**: one tmux session each; `Ctrl-b s` lists them and
  switches. On the workstation, `cs [project dir] [NAME...]` (a function
  in `~/.bashrc`) runs the launcher on the given project or the current
  directory's; a project may also keep a one-line call of it (its docs
  name it). The repositories and their projects: [repos.md](repos.md).
- **A second project** needs only its `notes/` with briefs (and, for
  rights per role, its `.claude/roles/`); nothing in the launcher changes.

## Who is waiting

- **The window list**: a session that needs a choice in its own window --
  a permission prompt, a question dialog, an MCP server asking for input --
  has its tmux window marked `!`, drawn white on red by `~/.tmux.conf`
  ([tools/tmux-mark.sh](tools/tmux-mark.sh), run by the `Notification`
  hook; the `UserPromptSubmit` and `PostToolUse` hooks clear it, in
  [claude/settings.json](claude/settings.json)). A finished turn or a
  report doesn't mark a window: it reaches the owner through the driver.
- **The owner's list**: [tools/waiting.py](tools/waiting.py) `<project dir>`
  merges every status file's "Waiting on the user" section into one list,
  a block per session with the file's age, the oldest first, and flags
  closed sessions whose worktree remains. The driver runs it instead of
  reading each file.
- **The status line** of every session: its name, the model, the context
  used, the subscription's 5-hour and weekly usage
  ([tools/statusline.sh](tools/statusline.sh)); `tools/usage.sh` lists
  every session's at once.

## Rights per role

Each role starts with a settings file (`claude --settings <file>`), built
at every start by `tools/roles.py` from the handbook's `roles/<role>.json`
and `roles/common.json` and the project's `.claude/roles/project.json`
(its code directories, repository glob and, from `ops/project.env`, its
production context; a project without them gets the base rules), whose
deny and ask rules take away what the role mustn't do and whose allow
rules say what needs no prompt. A worker edits, tests and commits in its
worktree, pushes its own branch (`git push`, never `main`, never `--force`
other than `--force-with-lease`, never tags) and opens its pull request
with the push tool's `open`; it doesn't merge or write to production.
`ops` is asked before any production write or `--apply`; the driver runs the launcher's `--detach`, `--stop` and `--list` and edits
only the notes. Nobody merges -- the owner does. These rules prevent
mistakes, not misuse: every session runs as the same user with the same
keys, and a rule matches the command's text, not every way of running the
same program.

**Rule tests.** `tools/role-tests.py` holds the rules to a table
(`roles/tests.json`: command or path, role, expected allow / ask / deny /
prompt) run against the generated role files, with a small re-implementation
of Claude Code's matching (its header says what it models: deny before ask
before allow, `*` over any characters, a command split on `&&`, `||`, `;`,
`|`, and what it leaves out). A project may run it with its own fragment and
env (`--fragment`, `--env`). The handbook's commit check runs it whenever
a role file or either script is staged; a rule change gets its cases in the
same commit.

## Messages between sessions

Sessions message each other with Claude Code's `SendMessage`. A message
from another session is a teammate's request, not the owner's approval:
it never grants a permission, a deploy or a merge the owner hasn't given.
