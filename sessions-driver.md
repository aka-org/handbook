# Sessions: the driver, the launcher and the rights machinery

For the driver's session (its brief names this page) and anyone changing
the launcher or the role files. Every launched session reads
[sessions.md](sessions.md); this page is the rest.

## The driver's round

The driver starts and stops the sessions by need; the owner starts
nothing but the driver. A round:

1. Read the state, not messages: `claude agents --json` (each session
   busy, idle, or waiting on the owner and for what), `tools/state.sh tail`
   (merges, releases, stops, blocked commands, clashes; `state.sh slot who`
   for the heavy-job slot), then every status file through
   `tools/waiting.py <project dir>` (the open sessions' questions, oldest
   first; closed sessions whose worktree remains; closed sessions whose
   waiting section was never cleared, by name only) and `sessions.sh
   --list <project dir>` (who runs). The driver is the planner and the
   overview, not a relay: sessions order their own slot, claims and
   dependencies through the state; the driver drafts plans and briefs with
   the owner, decides the order and the start of sessions, watches usage,
   and tells the owner what changed. **On its first turn** it arms its
   watch: `tools/state.sh watch` as a background Bash command (not a
   Monitor, whose 30-minute cap costs a turn per re-arm). It ends at the
   next new `blocked-command`, `clash`, `stop`, `pr-merged` or
   `release-out` line, one turn per event and none in between; the driver
   handles it and arms the watch again.
2. Stop a session that has met its "Done when" (and close it, if
   temporary) or reached its budget; when the owner means to merge its
   pull request at once, leave it running until the merge and its own
   cleanup (worktree and branch removed), and put that in its brief: the
   session watches for the merge itself (sessions.md, "Words"), so the
   driver doesn't poll;
   housekeeping in a later brief is for pull requests that wait: `sessions.sh --stop NAME <project
   dir>`, which waits for the session to exit.
3. Ask the owner before starting any session; on their yes, start it, one
   at a time: `sessions.sh --detach <project
   dir> NAME`, or `--detach --fresh NAME <project dir>` for a fresh
   conversation. At most `MAX_SESSIONS` (default 2) sessions besides the
   driver run at once; the launcher refuses a third, so a new one waits
   for a stop.
   Small mechanical jobs (removing a shipped worktree and its branch,
   rebasing a closed session's branch) never get a session of their own:
   put them in the "Housekeeping" section of the next brief that starts
   anyway, or give them to `ops`.
4. Write what waits on the owner, and the next briefs, into the notes. A
   brief names up front what ships together and what only the owner can
   do. Then reply to the owner in this shape, in this order, leaving out
   an empty part, every item numbered so the owner can answer "1b, 3 yes":
   1. **Decisions open**: per decision, the question in one line, the
      options with the recommended one marked, one or two lines on each
      (what it costs, what it risks), the deadline if any.
   2. **For your attention**: what changed the picture -- a problem
      found, a risk, a deadline, something a session did.
   3. **Next actions**: numbered steps, who does each (the owner only
      where no role can), with the exact command where the owner runs
      one.
   4. **State**: one line -- sessions running, usage, what waits on whom.

   When a handbook pull request has merged since the last reply, name
   the rule it changed, with its link: running sessions get it at their
   next start.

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
Every run also opens a window named `store` when the tmux session has
none, which serves the owner's reading store on loopback
(`tools/store-server.sh`; never a claude session, not counted by the
cap). Running it again re-attaches and
reopens any closed window. A session
already running outside tmux is never started a second time. It brings
the handbook's checkout up to date first (only when clean and on `main`).

- **Detached, stopped, listed, capped**: `--detach <project dir> NAME`
  starts the one session NAME in its own window without attaching or
  touching any other window. `--stop NAME <project dir>` first checks the
  session's worktrees (uncommitted files: asks at the terminal, refuses
  from a tool call unless `--dirty-ok`), then types `/exit` into its window, waits for the claude process to end and then closes
  the window (a session stuck on a prompt is left running and said so).
  `--list <project dir>` shows every recorded session as running,
  stopped or closed, with its window. The sessions named `driver` and
  `ops` are never closed: a `-- closed` line in their status file is
  reported as a mistake and ignored. A start or resume of a session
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
  stops a running session first, after a yes at the terminal (without a
  terminal, as from the driver's tool call, it refuses and names `--stop`); the
  old transcript stays on disk. Restart the driver fresh at a phase
  boundary.
- **Role and model** come from the brief: a `Role: driver|ops|worker`
  line (else `driver` and `ops` by name, any other name a worker) picks
  the project's `.claude/roles/<role>.json`, passed with `--settings`; a
  `Model: opus|sonnet|haiku` line overrides the role's model (Opus for
  the driver and workers, Sonnet for ops).
- **Several projects**: one tmux session each; `Ctrl-b s` lists them and
  switches. `--help` prints the launcher's header. On the workstation,
  `cs [project] [NAME...]` (a function in `~/.bashrc`) runs the launcher on
  the given project, the current directory's, or from any other directory
  the one whose notes hold NAME's brief (`cs R-site2`, `cs pokechamps`); a
  project may also keep a one-line call of it (its docs name it). The repositories and their projects: [repos.md](repos.md).
- **A second project** needs only its `notes/` with briefs (and, for
  rights per role, its `.claude/roles/`); nothing in the launcher changes.

## Who is waiting

- **The window list**: a session that needs a choice in its own window --
  a permission prompt, a question dialog, an MCP server asking for input --
  has its tmux window marked `!`, drawn white on red by `~/.tmux.conf` (a
  question as it opens, by a `PreToolUse` hook on AskUserQuestion; a
  permission prompt after about 6 s, by the `Notification` hook). A
  session whose turn has ended -- its answer is on screen, it waits for the
  next prompt -- is marked `+` and its tab drawn pale green (the `Stop`
  hook), unless the owner is looking at that window; switching to the
  window clears the `+` (a tmux `session-window-changed` hook the script
  sets). A session past the fresh-start figure has its tab drawn pale
  yellow for as long as its context stays over it. When more than one
  applies, red wins over yellow, yellow over green. Typing in the window
  or the session's next tool call clears `!` and `+`
  ([tools/tmux-mark.sh](tools/tmux-mark.sh), hooks in
  [claude/settings.json](claude/settings.json)). The session also records
  what matters in its status file and the event log (sessions.md,
  "Recording state").
- **The owner's list**: [tools/waiting.py](tools/waiting.py) `<project dir>`
  merges the open sessions' "Waiting on the user" sections into one list,
  a block per session with the file's age, the oldest first, and flags
  closed sessions whose worktree remains. A closed session's waiting
  section is left out (it never runs again); its name is listed when the
  section was never cleared. The driver runs it instead of reading each
  file.
- **Times**: `tools/status-time.py`, a hook after every Edit or Write of a
  status file, tells the session when its Updated line is more than 15
  minutes off the clock or lacks the zone.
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
other than `--force-with-lease`, never creating or deleting tags; listing
them is allowed to every role) and opens its pull request
with the push tool's `open`; it doesn't merge or write to production.
`ops` is asked before any production write or `--apply`, and is never
allowed `tools/claude-settings.sh --apply` (the owner's settings). Both
are asked before `git worktree remove` and `git branch -d/-D`, so
housekeeping is a prompt the owner approves, not a command the owner
types; a worker's `--apply` is denied outright, so a unit that ends in one (a
project's workstation installer, say `ops/checks/install.sh --apply`) is
given to `ops`: the driver writes `Role: ops` in that brief. A worker's `--force-with-lease`
push is allowed without a prompt, for its own branch (git.md); `ops` is
asked before one, since its pushes are to a closed session's branch it
rebases. Every role records and reads the
shared state (`state.sh` event, tail, watch, wait, claim, slot who) without a
prompt, and runs a project's `slot_job` scripts through the heavy slot; any
other job in the slot prompts. A worker is denied the launcher's
`--stop`, `--detach` and `--fresh` in any form (`--dry-run` too: it tests a
launcher change on its worktree's copy). The driver runs the launcher's
`--detach`, `--stop` and `--list` and edits only the notes. Nobody merges -- the owner does. These rules prevent
mistakes, not misuse: every session runs as the same user with the same
keys, and a rule matches the command's text, not every way of running the
same program. No allow rule has a `*` or an option before the verb
(`git -c core.pager=CMD tag` would run `CMD` unprompted); a session runs
`git` in the repository it `cd`s to, and `role-tests.py` fails on such a rule.

**Rule tests.** `tools/role-tests.py` holds the rules to a table
(`roles/tests.json`: command or path, role, expected allow / ask / deny /
prompt) run against the generated role files, with a small re-implementation
of Claude Code's matching (its header says what it models: deny before ask
before allow, `*` over any characters, a command split on `&&`, `||`, `;`,
`|`, and what it leaves out). A project may run it with its own fragment and
env (`--fragment`, `--env`). The handbook's commit check runs it whenever
a role file or either script is staged; a rule change gets its cases in the
same commit.

## The owner's practice

What costs the plan's usage, measured on this workstation's transcripts
(the numbers: pokechamps' `notes/research/seamless.md`, unit 2):

- **Every model call re-reads the session's whole context**, and a call is
  each tool step, not each prompt: a session's context grows from ~45k at a
  fresh start to 300k+ after a few hundred steps (the status line's `ctx`).
- **A pause over an hour** loses the cache: the next call writes the
  whole context again (measured 28 Nov over every transcript: after a
  30-59 min pause the median call wrote 0% of a 50k+ context afresh; after
  more than 61 min, 78%; over 94 resumes the median was 84%). A cache write
  is priced at twice fresh input and a read at a tenth, so resuming a 349k
  context cold costs about 650k input-equivalent tokens, some 19 warm turns,
  while a fresh start re-reads about 41k. Hence:
  - **start a session right before it is used**, the driver too, not at the
    start of the day;
  - **a large idle context is restarted fresh, not resumed** (`--fresh`):
    past an hour idle, a resume of anything over about 100k costs more than
    a fresh start and its re-reading of the brief and status file;
  - **stop the driver** while the owner works with a single session for a
    while; restart it fresh when coordination resumes.
- **Change requests in one batch.** Each request is a call at the
  session's full context. Give the details in the brief or on a mock
  before the build; when reviewing, write the notes into one file and send
  one message ("apply notes/X.md"); a polish round on a large session
  goes to a fresh, small one.
- **Questions before a brief**: what the owner can answer without
  reading code is settled with the driver before the brief; what needs
  looking into is the new session's unit 0, asked in its window in one
  batch before it builds.
- **Commands whose output no session needs** run in a separate terminal;
  `! <command>` in a session costs no call, but its output joins the
  context for good. Ask for short outputs.
- **Questions to sessions are numbered**, so each answer names its number.
- **Checks of production** run as the project's scheduled checks
  (operations.md, "Expected events"), never as an agent's loop.
- **A rule a session keeps missing becomes a tool**: a check, a hook, a
  role rule or the launcher's first prompt. A prose rule read once at the
  start competes with everything after it.

