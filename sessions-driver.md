# Sessions: the driver, the launcher and the rights machinery

For the driver's session (its brief names this page) and anyone changing
the launcher or the role files. Every launched session reads
[sessions.md](sessions.md); this page is the rest.

**The driver reads "The driver's round" and "The owner's practice" at its
start, the rest when it uses it** (the launcher, rights per role, who is
waiting): about a third of this page.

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
   --list <project dir>` (who runs). To look at one session, one call:
   `sessions.sh --peek NAME [--peek NAME]... <project dir>` (its state,
   window, `Updated:` and `Waits on:` lines, open questions and the last
   lines of its pane), never `claude agents`, a status-file read and a
   `tmux capture-pane` one after another. The driver is the planner and the
   overview, not a relay: sessions order their own slot, claims and
   dependencies through the state; the driver drafts plans and briefs with
   the owner, decides the order and the start of sessions, watches usage,
   and tells the owner what changed. It collects the lessons and backlog
   lines of each session once, in one pass, when the session is fully done
   (released, cleaned up, stopped), or weekly for one that runs on
   (`notes/lessons/<name>.md`), into `notes/lessons_inbox.md` (one line
   each: the session, the date, the cause); a lesson seen before counts up,
   and the second time a "rule there but missed" shows it is proposed as a
   tool. It never counts up or adds to the inbox while the session still
   runs: the owner does not go over the same items again while an agent
   keeps adding to them. The owner reviews the inbox in one batch each
   Friday or at a phase close, whichever is first: adopt (where), watch or
   drop. It restarts a
   session only after sessions.md's handoff checklist holds. **On its first turn** it arms its
   watch: `~/repos/handbook/tools/state.sh watch` as a background Bash command
   (`run_in_background`, never a trailing `&`, which is untracked and a hook
   refuses; not a Monitor, whose 30-minute cap costs a turn per re-arm). It ends at the
   next new `blocked-command`, `clash`, `handoff`, `near-handoff`, `pr-merged`,
   `ci-red`, `stop` or `done` line (never
   the driver's own lines), one turn per event and none in between; the driver
   handles it and arms the watch again. A session's handoff line is its
   brief's `Handoff: <N>k` (the driver sets it per session, from the
   session's earlier units; 150k when the brief has none). A `near-handoff`
   line means a session passed 30k below it: the driver asks the owner then,
   and plans the refresh at the session's next step boundary (a unit's end),
   so the handoff is not found by surprise.
   A `pr-merged` or `ci-red` line comes from a session's `pr-watch.sh`; it
   is the driver's to act on only when that session has stopped or handed
   the pull request to `ops` (its `Waits on:` line). A `stop` line (the
   session stops with work left) or `done` line (its "Done when" is met)
   wakes the driver at once, so a finished session's next step is not left
   to the next round; releases stay the sessions' own reports in their
   status files. A `handoff` line means a session
   reached its handoff line and ended its turn with its status file
   written: the driver restarts it (`sessions.sh --fresh NAME --force`, or
   `--stop`, then `--detach --fresh`), a restart the owner may defer. The
   restart is asked with one prompt, the restart command's own permission
   prompt (the role rules ask before it): the driver writes the reason in
   its reply and runs the command at once; approving restarts, declining
   lets the session carry on. No question dialog before it, which would ask
   the same thing twice (owner, 11 Dec). Other decisions still go through
   the question dialog.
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

   Reply to the owner at once only on a new decision or a change in what
   the owner must do. Anything else (a unit's end, a session's progress,
   a green check) waits for the next reply that is due anyway, batched
   into "For your attention" or "State": one reply per step of a session
   while the owner is still deciding earlier items loses the owner's
   track of them.

   **Ask each decision with the question dialog**, not as a question
   ending the reply: 2-4 options, the recommended one first and marked,
   the dialog's note field for extra words (it costs no extra call). Write
   the reply first (findings, state), then open one dialog at a time; it
   stands on its own, since it may be all the owner sees. The cost: while
   it is open the driver's watch event is queued until it closes, so do not
   leave a dialog open on a question the owner may not see for a long
   time; name that item in the reply and on the owner's list instead.

These four launcher forms (`--detach`, `--stop`, `--list`, `--peek`) are the only
ones the driver's role allows; the driver never stops or restarts itself
(the launcher refuses a stop run from the window it targets).

## The launcher

[tools/sessions.sh](tools/sessions.sh) `<project dir>` opens a project's
sessions in one tmux session named after the project (`myapp`), a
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
- **A session with background tasks**: `--stop` sees Claude Code's "Background
  work is running" dialog, answers Stay, lists the tasks and refuses. The
  session stops its own tasks (sessions.md); `--stop-tasks` answers "Exit and
  stop tasks" instead, which kills a heavy job or a merge watch half-way, so
  the driver's role asks the owner before that form. When every task is a
  `state.sh watch` (the driver's own: it only reads, and a fresh start
  re-arms it and reads `state.sh tail`), `--stop` answers "Exit and stop
  tasks" by itself, so `--fresh driver` needs no message to the driver first.
- **An exited session's window**: a window whose pane runs no claude
  process counts as stopped, like a note window: a start or resume
  replaces its pane.
- **A fresh start**: `tools/sessions.sh --fresh NAME <project dir>`
  restarts a session on a new conversation (a new `--session-id`, first
  prompt "read the brief and your status file, and continue") and records
  the new ID in place of the old, so later runs resume the fresh one. It
  stops a running session first, after a yes at the terminal (without a
  terminal, as from the driver's tool call, it refuses and names `--stop`
  and `--force`). `--fresh NAME --force` skips the yes and stops with
  `--stop-tasks` (the driver's role asks the owner first); the old
  transcript stays on disk. Restart the driver fresh at a phase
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
  the one whose notes hold NAME's brief (`cs R-site2`, `cs myapp`); a
  project may also keep a one-line call of it (its docs name it). The repositories and their projects: [repos.md](repos.md).
- **A second project** needs only its `notes/` with briefs (and, for
  rights per role, its `.claude/roles/`); nothing in the launcher changes.

## The driver's keep-alive and tick

While the driver sits idle at its prompt its cache lapses after an hour, and
the next call re-writes the whole context (about 2 x its size, against 0.1 x
warm). The driver role's hooks (`roles/driver.json`: `Stop` and
`UserPromptSubmit`) run [tools/keepalive.py](tools/keepalive.py): after 50
minutes without any activity (counted from the transcript's last write, so an
owner prompt or an event restarts the count), it types `[tick] ...` into the
driver's tmux window, at most 6 times between the owner's prompts, between
08:00 and 23:00, while the context is under 200k and `claude agents --json`
shows the driver idle (never into a question dialog, which queues the wake:
measured) and the owner is not at the window (not the current window of an
attached client with input in the last 5 minutes, and no typed text in the
prompt line; the dim suggestion Claude Code shows there is not typed text).
`claude agents` reports a driver whose turn ended with its watch still running
as `busy` (measured 29 Nov: the driver sat idle 87 min with its watch armed
and no wake); the pane's footer tells that from a turn in progress (`esc to
interrupt`), and only the latter blocks. Each poll writes one line to
`<STATE_DIR>/<project>/keepalive/<session id>.log` (`wake`, or `skip` and the
guards that failed), so a missed wake names its cause.
The text is the output of [tools/driver-tick.py](tools/driver-tick.py), at
most five lines of what changed since the last tick: new event lines,
"Waiting on the user" items added or answered, sessions past 150k, pull
requests open over a day, a closed session's worktree left, the heavy slot
held over two hours, the newest line of the local scheduled-checks log (no
production call); with nothing new, "nothing changed; reply ok". The
driver answers a `[tick]` in one line, or acts on an item. Each wake adds
under 200 tokens to the context.

**Who is kept warm** (owner, 2 Dec: a session is kept warm only while
something is due to wake it soon). A wake of a cold session costs one cache
re-write, about 2 x its context; a tick costs a cache read, about 0.1 x, so
keeping warm pays when the next real request comes within about 20 ticks, and
the cap of 6 keeps the loss small when it never comes.
- The driver: warm while the owner works, as above.
- A worker or `ops` (their Stop and UserPromptSubmit hooks run the same
  `keepalive.py`): ticks only while it **has a background watch running**
  and has been idle 50 minutes, so a long wait is one watch and one request
  when the thing ends, with a tick per 50 minutes meanwhile so the wake pays
  no re-write. A poll without a watch logs `no-watch` and types nothing.
  "Has a background watch" is read from the process tree: the session's
  `claude` process (its pid is in `claude agents --json`) has a direct child
  `bash -c source ~/.claude/shell-snapshots/snapshot-bash-...` for each
  Bash-tool command still running. Measured 3 Dec on the live driver (a
  `state.sh watch` armed, child running 2078 s) against a session with none
  (only its current command, which exists only mid-turn: a wake is typed
  only after the turn ends, so then every such child is background).
- A session waiting on the owner, or finished: no ticks; it costs nothing
  until the owner answers. A session waiting on a question dialog cannot be
  woken anyway (the wake is queued behind the dialog); a session over its
  unit is restarted fresh, not kept warm.
- **The flag**: the status file's `Waits on:` line (template) names what the
  session waits for. When it says a job, CI, a build or a deploy and the
  session's `claude` process has no background command, the tick prints
  `no watch: <name> waits on ...` once: nothing would wake that session when
  the thing ends.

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

## Roles

A brief's `Role:` line picks the rights; the role files hold them
([sessions-driver.md](sessions-driver.md), "Rights per role").

- **`worker`**, the default: edits, tests and commits in its worktree,
  pushes its own branch (with `--force-with-lease` too, no prompt: a
  conflict rebase, a review fix folded in), opens its pull request with the
  push tool, reads production. The rule can't tell whose branch a push
  goes to; another session's branch is never pushed (git.md).
- **`ops`**: a worker that may also *ask* for production writes,
  `--apply`, removing worktrees and branches, and a `--force-with-lease`
  push of a closed session's branch. It handles releases, deploy
  watches, daily checks and housekeeping.
- **`driver`**: coordination only. It reads the status files, collects
  what waits on the owner, writes the decision material and the next
  briefs, runs research as background agents, and starts and stops
  sessions. It writes only the notes. A decision that changes the
  backlog, the plan or the docs becomes a docs pull request by a worker or
  `ops`.
- **No role** merges, pushes `main`, creates or deletes tags (listing
  them is allowed), force-pushes without
  `--force-with-lease`, approves a build, or writes the owner's settings
  (`~/.claude/settings.json`, `~/.config/aka-org/`). The owner does these.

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
are asked before `tools/cleanup.sh`, the one command that removes a
worktree and its branches (every role is denied a bare `git worktree
remove` and `git branch -d/-D`), so housekeeping is one prompt the owner
approves, not a command the owner types; a worker's `--apply` is denied outright, so a unit that ends in one (a
project's workstation installer, say `ops/checks/install.sh --apply`) is
given to `ops`: the driver writes `Role: ops` in that brief. A worker's `--force-with-lease`
push is allowed without a prompt, for its own branch (git.md); `ops` is
asked before one, since its pushes are to a closed session's branch it
rebases. Every role records and reads the
shared state (`state.sh` event, tail, watch, wait, claim, slot who) without a
prompt, and runs a project's `slot_job` scripts through the heavy slot; any
other job in the slot prompts. Every role's tool list is cut to what it uses: a bare deny rule removes
`Artifact`, `ReportFindings`, `ScheduleWakeup`, `SendFeedback` and the cron
tools from the context of every role, `ListAgents` from workers and `ops`,
`Agent` from `ops`, and `disableClaudeAiConnectors` the Gmail and Docs
tool lists (a start measured 41.5k tokens, 21.0k after; `SendMessage`,
`Skill` and `Agent` for workers stay). A worker is denied the launcher's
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
(the numbers: the owner's measurement notes, kept in the application's repository):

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
- **Notes for a session ride an answer.** Text typed when answering a
  question dialog or rejecting a prompt costs no extra call; a separate
  message is one more call at the session's whole context.
- **Change requests in one batch.** Each request is a call at the
  session's full context. Give the details in the brief or on a mock
  before the build; when reviewing, write the notes into one file and send
  one message ("apply notes/X.md"); a polish round on a large session
  goes to a fresh, small one.
- **A brief names pages and files, never the backlog whole** (135 KB, about
  36k tokens): a session greps the item it needs. A brief over 8 KB or a
  status file over 6 KB is trimmed first (the launcher says so at a start).
- **A brief hands over checks, not state.** Each unit starts with its
  "Still open?" step (`templates/brief.md`, "Units"): a backlog figure, a
  "to confirm" line or an item's status copied into a brief has turned out
  stale often enough (an item already done on main, an old baseline) that
  the session re-reads it on main first. `tools/brief-lint.py BRIEF` flags
  a copied figure, a "to confirm" line and a unit without the step; the
  driver runs it after writing a brief, and the launcher shows its first
  findings before a new session's start (a warning: the session starts).
  A figure the driver measured on main for the brief carries
  `brief-lint: ok` and where it was measured.
- **A brief names what its units read and count.** A version run names
  the grep showing which job reads the changed functions (0.25.0 was
  planned as one; no job read them, so it shipped as a plain release), and
  the key bump is a step of the code unit. A figure handed between sessions
  names its counter (262/281 against the study tables' 255/273 on the same
  picks nearly stopped a session as "far from expected"). A case-file unit
  names the one or two rule lines and one model file to read, never "read
  the item": a session filled 155k of context in ten minutes on one.
- **Questions before a brief**: what the owner can answer without
  reading code is settled with the driver before the brief; what needs
  looking into is the new session's unit 0, asked in its window in one
  batch before it builds.
- **Commands whose output no session needs** run in a separate terminal;
  `! <command>` in a session costs no call, but its output joins the
  context for good. Ask for short outputs.
- **Cost facts** (measured, 29 Nov): a fresh start is ~41.5k tokens, ~21k
  with the role files' tool cut, and a `claude -p` first call 18.1k (worker),
  15.5k (ops), 18.7k (driver) before the skill and agent-type cut, 14.6k /
  12.3k / 15.2k after it (-3.5k, -3.3k, -3.5k); `/clear` is a fresh start; a background
  wait (`pr-watch.sh`, `state.sh wait`) costs nothing; a wake typed during an
  open question dialog is queued until it closes, so a session waiting on a
  dialog cannot be kept warm.
- **When a unit's end should fall** (measured 29 Nov, 46 briefed starts of
  one application over 22-29 Nov, `usage.sh --tokens --flow`): the first call of a
  start is 44k; the context at the first edit, after the brief, the status
  file and the named files are read, is X = 101k (quartiles 86k / 101k /
  137k). Going on at context C costs 0.1 x (C - X) more per call than a
  fresh start that has read X, and the restart is a cache write of about
  2 x X once; so for L calls still to go, restart when C > X (1 + 20 / L):
  302k at L = 10, 151k at L = 40. The median unit is 11 calls (commit to
  commit, 760 units). The 150k handoff is therefore a rule of attention and
  review size, not of cost: past 150k a long unit is cheaper restarted, a
  short one is not. Worked example, R-site2, 29 Nov: the owner was offered a
  stop at ~128k and ran 16 more calls to 152k (20:08-20:59); those calls
  cost about 100k tokens more than a fresh start at X = 81k would have, the
  restart 162k: going on was cheaper by 62k (the restart pays after about 26
  calls at that context). A session offers the stop when the next unit is
  longer than 20 + calls, not by the context alone. The status file's Usage
  line carries the session's own figures (`--flow --line NAME`).
- **Self-handoff not adopted**: a session restarting itself (a `Stop` hook
  that exits and relaunches it) needs the launcher's `--fresh`, which no
  worker holds on purpose, would start sessions without the owner's ask and
  could cut a session with an uncommitted worktree. A handoff goes through
  the driver, or the owner's `cs --fresh NAME`.
- **The Friday plan is sized from the cost ledger** (the project's
  `notes/cost_ledger.md`, one row per unit, [sessions.md](sessions.md),
  "The status file"). When the owner says "plan N% of the week", the
  driver sizes each queued item by its units' kinds, at the ledger's
  median week % per kind (a unit of a kind not yet in the ledger: the
  median of all rows, called a guess), and picks the items that fit in N.
  The week % is a fit
  (`usage.sh --tokens --fit`: weighted tokens per point of the week,
  three weeks of 23 Nov - 10 Dec at 1.10-1.24M per point); the driver
  says so, and checks `usage.sh` at each session's end against the plan.
- **Questions to sessions are numbered**, so each answer names its number.
- **Checks of production** run as the project's scheduled checks
  (operations.md, "Expected events"), never as an agent's loop.
- **A rule a session keeps missing becomes a tool**: a check, a hook, a
  role rule or the launcher's first prompt. A prose rule read once at the
  start competes with everything after it.

