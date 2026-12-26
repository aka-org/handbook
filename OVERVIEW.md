# The working method, in one read

How one person (the *owner*) gets reliable work out of several Claude Code
sessions at once, on a few repositories, without reading every transcript.
This page is the map; each part names the file that holds the detail. It is
not loaded into sessions (the core `CLAUDE.md` is); read it to understand
the method or to copy it. A change to what it describes updates it in the
same pull request.

## The idea in five lines

1. **Rules are written once and loaded by every session** (the handbook),
   and each repository adds only what is its own.
2. **The owner approves; sessions do.** No session merges, tags, deploys or
   edits the owner's settings. Everything else is a prompt, an allow, or a
   deny that a file states and a test checks.
3. **Work is cut into briefed units** that end in a commit and a status
   update, so a session can stop and be replaced without loss.
4. **Files carry the state**, not messages: a message to a session makes it
   re-read its whole context, a status file costs nothing.
5. **A rule a session keeps missing becomes a tool** (a check, a hook, a
   role rule), because a prose rule read once competes with everything
   after it.

## Where things live

| Need | Where | Detail |
|---|---|---|
| Rules every session follows | the handbook's `CLAUDE.md` (the core, about 900 words), imported by the user's `~/.claude/CLAUDE.md` | [README](README.md) |
| Rules by area, read when the area is worked | `writing.md`, `git.md`, `operations.md`, `measuring.md`, `planning.md`, `ui.md`, `sessions*.md` | the core's table |
| What only one repository needs | that repository's `CLAUDE.md`, `docs/`, `.claude/` | below, "Joining" |
| Settings and rights | `claude/settings.json`, `roles/`, `~/.config/<org>/config.env` | below |
| Tools | the handbook's `tools/` | below |
| The owner's own preferences | the memory index of each project | `planning.md` |

## Workflow

**One branch, one pull request.** A session's pull request opens only when
every unit of its brief that ships together is done and the owner has OK'd
the whole of it running locally (each unit's own look stays); until then the branch may be
pushed for safety but has no pull request. A release is cut only from such
a finished pull request. With fresh-per-unit the branch carries across the
restarts and the pull request is the last unit's step.

**Phases, briefs, units.** A plan is cut into phases. A phase's work is
handed to a session as a *brief*: a file naming the role, the model, the
files to read first, numbered *units*, a budget, "ships as" and "done
when". Each unit ends in a commit and a *status file* update (what is done,
what waits on the owner, usage, next). The brief and status templates are in
`templates/`. A session's name is the same everywhere: brief, status file,
worktree (`../<repo>-<name>`), tmux window, `claude -n <name>`.

**Roles.** `worker` (edits, tests, commits, pushes its own branch, opens its
pull request), `ops` (also *asks* for production writes, removal of
worktrees, releases), `driver` (coordination only: reads status files,
writes briefs and decision material, starts and stops sessions). No role
merges, pushes `main`, tags, force-pushes without `--force-with-lease`,
approves a build or writes the owner's settings. ([sessions.md](sessions.md),
[sessions-driver.md](sessions-driver.md))

**The owner's approvals.** The owner reads each pull request and merges it;
approves a production build; applies changes to their own settings; is asked
in the session's own window (AskUserQuestion, which marks the tmux tab) for
a design choice. Review material is a Markdown file plus a rendered copy
opened for reading (`tools/render-review.sh`).

**One piece of work, one worktree, one pull request**, tidied into a few
commits by area. Releases batch: a pull request carries its own release
commit only when its change needs its own production reading. Releases are a skill: the version
commit, the pull request, the owner's merge, the tag, the owner's approval of
the build, then a read-only watch of production. ([git.md](git.md))

**Phase close.** When a phase ends, every note it left is checked against
the durable docs, archived outside the repository, and the next brief is
written. ### Skills examined and left off

Each skill's own description was read (30 Nov), not only its use: nobody ran
any of these in 14 days, and a skill costs its description in every first
call (about 3.3k tokens for all of them).

| Skill | Why it is off |
|---|---|
| `run` | `page-check` already runs the pages on the local cluster with the real images |
| `init`, `update-config`, `keybindings-help` | the project has its `CLAUDE.md`; the owner's settings are not a session's to edit |
| `loop`, `schedule` | no session crons; timers on the workstation do scheduled checks |
| `ship`, `steward` | `ghpr` and `pr-watch.sh` do this with no turn per event; both owner-typed |
| `claude-api` | no code here calls the API; its broad description made it fire twice |
| `claude-approvals`, `plugin-authoring` | not used |
| `artifact-*` | no artifacts are made here |

To try next (week of 7 Dec, in the backlog): `/simplify`, `/code-review`,
`/security-review` (owner-typed now, on in one session's settings for the
trial); later `dataviz` (when a chart is redesigned) and the
`anthropic-skills:*` set (`deep-research`, `docs`, `skill-creator`). To
turn one on for a session: a `skillOverrides` entry in that session's
settings.

### Agent types

The Agent tool lists each type's description in every first call. Each type
was read against this work (30 Nov), with its use over 14 days:

| Type | What it is | Use in 14 days | Verdict |
|---|---|---|---|
| `general-purpose` | any multi-step task or search, all tools | 12 | kept |
| `Explore` | read-only search across many files | 0 | kept: the big files (backlog, `docs/`) are searched this way and it costs only its description |
| `web-fetch` | the only page reader a role has (no WebFetch tool) | 68 | kept |
| `claude-code-guide` | answers questions about Claude Code and the API | 4 | kept for the driver, which sets the sessions up |
| `Plan` | a read-only sub-agent that designs an implementation plan and returns it | 0 | denied for worker and driver: a spawn starts cold and re-reads what the session already knows, the brief already carries the design, and a large design question goes to `general-purpose` with the question. Plan *mode*, entered by the session itself, is a different thing and untouched. Worth a trial if a design task is too big for a session's own context |
| `claude` | a catch-all identical in reach to `general-purpose`; the fleet view's default | 0 | denied: a duplicate |
| `statusline-setup` | edits the status line setting | 0 | denied: the owner's setting |

The three denied cost 0.2k tokens in every first call, so the choice is
small and reversible: remove the `Agent(<type>)` line from the role file.

A procedure run more than twice becomes a skill.
([planning.md](planning.md))

## How best practice is enforced

From soft to hard; each step exists because the one before missed something.

1. **Rules in `CLAUDE.md`**: read at the start, followed most of the time.
2. **The commit check** (`tools/commit-check.py`, a `PreToolUse` hook on
   Bash, in the user's settings so every repository gets it): blocks a
   commit whose subject is malformed, whose staged Python, shell, JSON or
   Terraform files fail their linters (the table in `measuring.md` maps each
   kind of file to its check), whose diff holds a secret (gitleaks) or whose
   added code lines say "this session" or "the user asked"; a
   repository adds its own (`.claude/hooks/precommit.py`: its static
   analysis, its notes directory never committed).
3. **Role rules** (`roles/*.json`, merged with the repository's
   `.claude/roles/project.json` by `tools/roles.py` at each launch, passed
   to `claude --settings`): deny, ask and allow rules per role. They are
   tested: `tools/role-tests.py` runs a table of commands against the
   generated rules and fails on a surprise. They prevent mistakes, not
   misuse: every session runs as the same user.
4. **Auto mode** (a classifier that approves or refuses what no rule
   covers): given a description of the environment (what is production, what
   is sensitive, who merges) from `claude/settings.json`, a template filled
   per project.
5. **Hooks that watch**: the status-time hook checks a status file's
   "Updated" line against the clock; a `PermissionDenied` hook logs a refused
   command; tmux marks show who waits.
6. **A shared state with locks** (`tools/state.sh`): one heavy job at a time
   through a slot, claims on paths so two sessions don't edit the same files,
   an event log of merges, releases, stops, refusals and clashes.

## Knowledge: managing and sharing it

- **The handbook** (this repository): how work is done anywhere. Private, a
  pull request to change.
- **Per repository**: `CLAUDE.md` (paths, sources, the few rules that are
  its own, and where the handbook's rules point *here*), `docs/` (design
  reference, runbooks), `research/` (measurement tools, the backlog, the
  plan), `.claude/` (settings, hooks, roles, skills).
- **Decisions are looked up before a question is answered**: the design
  docs, the plan's decided parts, the backlog.
- **Provenance**: every described field says whether it comes from an
  external source or our code.
- **Notes**: a directory of the owner's working files (briefs, status
  files, research), never committed. At a phase close each note is checked
  against the docs and archived to a store outside the repository.
- **Memories**: the owner's preferences and facts about the owner and the
  machine, one file each, with an index loaded at start. A *rule* never
  lives in a memory: it goes in the handbook or a project doc.
- **The store**: one folder per project outside the repositories for
  rendered reviews and archived notes, served on loopback so the owner reads
  in a browser.

## Settings: which layer overrides which

Claude Code's order, highest first: managed, command line, project local
(`.claude/settings.local.json`), shared project (`.claude/settings.json`),
user (`~/.claude/settings.json`). The same key takes the highest layer's
value; list keys combine; a `deny` wins from any layer.

The handbook is not a layer: its `claude/settings.json` *becomes* the user
layer (`tools/claude-settings.sh --apply`), and its `CLAUDE.md` is imported.
So a repository can add to it and turn a scalar back (a skill on), but cannot
widen what a role denies. A key that should hold everywhere goes in the
shared settings, never in a local file (which reaches one checkout only: a
worktree does not have it). Each shared key's reason is a row in the
[README](README.md)'s table. `config.env` (paths: repositories, the store,
the push tool) is read by our scripts and is not a Claude Code layer.

## Scripts and tools

| Tool | What it does |
|---|---|
| `tools/sessions.sh` | the launcher: one tmux window per brief, the role's settings, resume or `--fresh`, `--stop`, `--list` |
| `tools/state.sh` | shared state: heavy-job slot, event log (incl. `handoff`), claims, the driver's watch |
| `tools/context-note.py`, `keepalive.py`, `driver-tick.py` | hooks: a note at the brief's `Handoff:` line (default 150k) and 30k below it (a session hands off and restarts fresh; at the lower one it also records a `near-handoff` event the driver's watch reports, so the driver asks the owner to plan the refresh); the driver's cache keep-alive (one line per poll in `<STATE_DIR>/<project>/keepalive/<id>.log` naming the guard that held it back) and its tick (five lines of what changed) |
| `tools/bg-check.py` | a hook in every role: refuses `wait.sh`, `pr-watch.sh` or `state.sh watch`/`wait` ended with a shell `&` (untracked, it never wakes the session); run them as the Bash tool's background run |
| `tools/pr-guard.py` | hooks in every role that keep a session watching its own open pull requests: the `wait.sh pr` command after `ghpr open`, a refused stop while one has no watch or while `Waits on:` (or the last message) names a job, build or check that no wait covers, the list again at a start; `pr-guard-tests.py` |
| `tools/cleanup.sh` | remove a finished worktree and its branches in one asked command; a rebase-merged branch whose patch differs only in context counts as shipped; `cleanup-tests.sh` |
| `tools/waiting.py`, `usage.sh`, `usage-sessions.py` | what waits on the owner; context and plan usage; tokens per session from the transcripts (`usage.sh --tokens`); `--flow` how the context ran, the fresh-start cost and where a unit should end, `--flow --line NAME` the line for a status file's Usage; `--prompts` the tokens, calls and wall time per prompt, by what started it (typed, tick, event, peer) |
| `tools/statusline.sh`, `tmux-mark.sh` | the status line (context, plan use); every mark change is logged to `<STATE_DIR>/tmux-marks.log` (when, window, old to new, action, hook message); the tab colours: red a question, pale yellow a fresh start due, pale green a finished turn not yet looked at (in that order of precedence) |
| `tools/commit-check.py`, `role-tests.py`, `role-settings-tests.py`, `status-time.py` | the checks above; the role files' skill and agent-type cuts are tested by `role-settings-tests.py`; the launcher by `sessions-tests.sh` |
| `tools/claude-settings.sh`, `automode.py`, `config.sh` | apply the shared settings; fill auto mode's text; read `config.env` |
| `tools/ghpr` | push a branch (with a lease) and open its pull request as a GitHub App, set a pull request's body (never merges, never pushes `main`); `ghpr-tests.py` |
| `tools/pr-watch.sh` | wait on a pull request with no turn spent; one line and exit when it merges, closes, conflicts, or a check turns red or all green; 8-hour cap |
| `tools/wait.sh` | the one way to wait: `pr N [--until merged]`, `job NAME`, `job --cron CRONJOB` (its next Job), `build ID` as a background command; writes the status file's `Waits on:` line, exits on what needs action (`wait-tests.sh`) |
| `tools/worktrees.sh` | a repository's worktrees: dirty, unshipped, PR, which session names them; `--apply` removes the finished ones |
| `tools/render-review.sh`, `store-server.sh` | render a review for reading; serve the store |
| `tools/workstation-check.sh` | verify the files and tools the setup needs (`workstation.md` lists each, with its owner, mode and how to recreate it; `claude-login:N` fails when the Claude sign-in ends within N days) |
| `tools/digest.sh` | what changed in a project since a time: workstation rows not ok, checks that logged a problem, open pull requests with CI, the project's own lines (`DIGEST_*` in its `ops/project.env`) |
| a repository's `ops/` | operational scripts: read-only unless given `--apply`, safe to run twice; `research/` holds measurement tools apart |

## Skills

A skill is a packaged procedure a session loads when its task matches (its
one-line description is in every session's first call, so an unused one
costs tokens each time). "Who starts it": *session* means the model may start
it on its own; *owner* means only a line the owner types does.

| Skill | Purpose | Who starts it | Where it lives |
|---|---|---|---|
| `/code-review` | review the diff or a pull request for bugs, at an effort level | session or owner (`ultra`, the cloud review, owner only) | Claude Code, built in |
| `/simplify` | clean-up pass on the changed code (reuse, simpler forms); no bug hunt | session or owner | Claude Code, built in |
| `/steward` | watch an open pull request for CI failures, conflicts and review comments, up to 7 days, a turn each | owner only | Claude Code, built in |
| `/ship` | commit, push, open the pull request, review it, then `/steward` | owner only | Claude Code, built in |
| `/loop`, `/schedule` | repeat a prompt in the session; cloud scheduled tasks | owner; not used here (timers do scheduled checks, "Operations") | Claude Code, built in |
| `/security-review`, `/init`, `/run` | a security pass on the branch; a first `CLAUDE.md`; run the app | session or owner | Claude Code, built in |
| `release` | the release commit, the pull request, then the tag, the build approval and the deploy watched | session (the owner approves the build) | the project's `.claude/skills/` |
| `deploy-watch` | read-only watch of production after a deploy | session | the project's `.claude/skills/` |
| `version-run` | a release that bumps a version key, the job run on it, its before/after read | session | the project's `.claude/skills/` |
| `phase-close` | every note of a phase checked against the docs and archived; the next brief | session | the project's `.claude/skills/` |
| `page-check` | the pages on a local cluster with the real images, in a browser at two widths | session | the project's `.claude/skills/` |
| every other bundled skill and the `anthropic-skills:*` plugin skills | not used here | off in the role files (`skillOverrides`, `syncClaudeAiSkills: false`); `/code-review` and `/simplify` stay owner-typed (`user-invocable-only`) | Claude Code, the plugin marketplace |

A procedure run more than twice becomes a skill in the repository it
operates on ([planning.md](planning.md)). The handbook has none of its own:
its procedures are tools (`tools/`) and pages.

## Runbooks

Every operation on production is a runbook, one file in the `docs/runbooks/`
of the repository whose things it operates: **When, Impact, Check, Fix,
Verify, Related**, steps as commands or scripts, an alert always linking its
runbook. A step run more than once becomes a script. Secrets never enter a
repository or Terraform state. ([operations.md](operations.md))

## Parallelism and coordination

*Claude Code's own:* sub-agents (a session starts helpers and reads their
reports; each helper starts cold, so use few), background shell commands (a
session waits without spending turns; a Monitor ends within 30 minutes, and
each restart is a turn), worktrees, named sessions
(`claude -n`), `claude agents --json` (who is busy, idle, or waiting on the
owner).

*Ours, on top:* the launcher (tmux window per session, a cap on how many run,
roles by brief), one worktree per session, the status files, `state.sh`
(heavy slot, claims, events, waits such as "until PR #12 merges"), and the
driver's watch (one turn per event, none between). A message to another
session is a last resort and grants nothing.

*Releases and stops:* a release is its own unit, done by the session that
built the work, started fresh from its status file; `ops` only for a release
batching several sessions' pull requests or one that needs production writes
a worker is denied. Before a handoff or a stop a session stops its own
background tasks and names them; a server the owner reviews runs in its own
tmux window, never as a session's child. `sessions.sh --stop` refuses Claude
Code's "exit anyway?" dialog by default (it lists the tasks); `--stop-tasks`
answers it and the driver's role asks the owner first
([sessions.md](sessions.md), "Starting, stopping, resuming").

*The merge watch:* after opening its pull request a session runs
`tools/pr-watch.sh` as a background command, which costs no turn until the
pull request merges, closes, conflicts, or a check turns red or all green (8
hours at most). A conflict is rebased and pushed with lease; a red required
check is fixed; a red optional check, or anything needing a setting or a
secret, is a question to the owner; a merge is cleaned up and the session
stops. `/steward` does the same and handles review comments, but only the
owner can start it ([sessions.md](sessions.md), "The merge watch").

*Built-in or ours:* each piece of our own was weighed against Claude Code's.
Agent teams run one lead with in-process teammates: one team per session, no
resume, more tokens, and no slot for heavy jobs, so `state.sh` stays.
`claude --worktree` covers one repository, in its own path, and background
sessions stop after an idle hour, so the launcher stays. Desktop
notifications don't reach a terminal under WSL or inside tmux, so the tab
colours stay. Cloud scheduled tasks can't reach the workstation and cost a
run each, so the timers stay. Permission modes hold for a whole session and
managed settings for the whole machine, so the role files stay.

## Operations

Anything expected at a time (a job's run, a certificate's renewal) is
checked by a script run by a *timer on the workstation*: no tokens when all
is well. Never a session's cron, which dies with the session. Production is
read-only for a session; a deploy is watched after the owner approves the
build (`deploy-watch`). Expected events, upgrades of runtimes and
infrastructure changes have their own sections in
[operations.md](operations.md).

## Cost: what it is and where it goes

Measured on this workstation's transcripts (a model call is a tool step, not
a prompt):

- A fresh session's first call carried about **41.5k tokens**: 36.8k Claude
  Code's own prompt and tool definitions (12.9k of it the `Artifact` tool,
  5.2k four more tools, 2.4k the Gmail and Docs connectors) and only 4.7k the
  rules, memory and skills. The role settings now remove the tools and
  connectors a role never uses (a bare `deny` rule per tool,
  `disableClaudeAiConnectors`): **a worker starts at 21.0k**.
- **Role-file cuts, measured 29 Nov** (`claude -p`, first call, sonnet):
  worker 18.1k to 14.6k, ops 15.5k to 12.3k, driver 18.7k to 15.2k. Skills
  cut to the project's own five: -3.3k per role (the listing holds every
  skill's description). Agent types: denying `Agent(statusline-setup)`,
  `Agent(claude)` and `Agent(Plan)` saves 0.2k (worker, driver) and is
  adopted; denying also `claude-code-guide` and `web-fetch` saved 0.9k in
  all but was not kept, since `web-fetch` is the only page reader a role has
  (no WebFetch tool) and the driver keeps `claude-code-guide`.
- **Every call re-reads the whole context**, so a turn's cost grows with it:
  about 13k weighted tokens per turn under 100k context, 31k at 200-300k,
  72k above 400k (weights are the published price ratios; the plan's own are
  not in the transcripts).
- 35% of workers' cache-reading is context above 150k, 52% above 100k.
  So: a hook notes the context at 120k and 150k; at 150k the session
  commits, writes Next, records a `handoff` event and ends its turn, and the
  driver restarts it fresh (the tab turns yellow at 200k, the owner's signal).
  A branch carries across restarts; the pull request is the last unit's step.
- **Idle costs at the hour.** The prompt cache lives an hour from the last
  call. After a longer pause the next call writes the whole context again
  (median 84% of it over 94 such resumes; under an hour, none), and a write
  costs twice fresh input while a read costs a tenth: resuming a 349k
  context cold costs about 650k input-equivalent tokens, some 19 normal
  turns. So start a session (the driver too) right before it is used,
  restart a large idle context fresh instead of resuming it. An idle driver
  is kept warm by a conditional keep-alive (one cheap call per 50 minutes
  of inactivity, under guards); other roles are restarted fresh. A wake
  cannot reach a session waiting in a question dialog.
- Habits that follow: batch change requests into one file; keep long tool
  output out of the session (`! cmd` costs no call but its output stays);
  switch off tools and connectors nobody uses (each is listed in every
  session's first call); check production with timers, never an agent's loop.
- The plan has a five-hour and a weekly limit; `tools/usage.sh` reads them,
  and a brief's budget is a share of the week.

## What a repository needs to join

Checklist; the first group is the repository's, the second the machine's.

**In the repository**
- [ ] `CLAUDE.md`: its paths, its data sources, where the handbook's rules
      point in it (backlog, plan, runbooks, releases, static checks). Design
      decisions go in `docs/`, not here.
- [ ] `.claude/settings.json`: its commit hook (static checks).
- [ ] `.claude/roles/project.json`: code directories, the repository glob,
      paths a worker may edit; `ops/project.env`: production targets (no
      secrets).
- [ ] `.claude/skills/` for the procedures it runs more than twice (release,
      phase close, deploy watch).
- [ ] `docs/runbooks/` with the template; `ops/` scripts that read first and
      act only with `--apply`.
- [ ] A backlog and a plan file the rules name; a `notes/` directory (and
      `notes/status/`), git-ignored.
- [ ] `.gitignore` for `.claude/settings.local.json` and the notes.
- [ ] GitHub, by [github.md](github.md): rebase-only merging, branches
      deleted on merge, a `main` ruleset where the plan allows one, the
      automation App installed.

**On the workstation** (`workstation.md` is the list)
- [ ] The handbook cloned at `~/repos/handbook`, on `main`, imported from
      `~/.claude/CLAUDE.md`.
- [ ] `tools/claude-settings.sh --apply` run; `config.env` copied from the
      example and edited.
- [ ] An SSH key for GitHub, the GitHub App's env file and key, `gh`
      logged in; the linters the commit check uses (`shellcheck`, `jq`,
      `gitleaks`, `terraform`).
- [ ] tmux with the window-list lines of `sessions-driver.md`, the `cs`
      shell function, the store served.
- [ ] The repository's timers for its scheduled checks.

**Not adopted, with the measured reason** (the application's
`notes/proposal_context.md`): role or area splits (sync, web, api, simulator,
jobs): the start is the same for every area, 0 tokens saved; a
subdirectory `CLAUDE.md`: the project file is 0.7k tokens; path rules: they
load after work on a file has begun; area pages as skills: they are already
read on demand and a skill costs listing tokens; a shorter handbook core: at
most 1k tokens and the rules sessions keep missing; the driver on demand only
(P1): 20% of the week's spend, kept warm by the keep-alive instead; a
session restarting itself: it would start sessions without the owner's ask.

## Adapting it

Keep the five ideas; change the nouns. The organisation name, the push tool's
App, the production targets and the project's own docs are the parts that are
yours; the handbook's rules, roles and tools take them from `config.env`,
`ops/project.env` and `.claude/roles/project.json` so they hold nothing of
any one project.
