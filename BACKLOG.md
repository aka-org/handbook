# Handbook backlog

The handbook's open work: rules, tools and reviews not built yet. Each item's
title ends in two labels: `owner` (it needs the owner's judgement: a pick, a
review, money, an account) or `solo` (a session builds and ships it with only
the owner's merge and approvals); and `defined` (it says what to build and
how to check it is done) or `idea` (it needs scoping first). A done item is
removed; the rule it made is the record. How the labels are kept true:
`planning.md`, "The backlog".

## Rules and templates

- **The brief template names `cleanup.sh`** `solo` `defined`. A brief's
  "Done when" says "remove the worktree and branch" without the tool, so a
  session improvises the steps (1 Dec: ops' `git push origin --delete` hit
  its deny rule). Done when `templates/brief.md`'s cleanup step names
  `tools/cleanup.sh <worktree> <branch>...`.
- **A bare `git worktree remove` / `git branch -D` denied** `owner` `defined`.
  The worker role asks for them today (`roles/worker.json`, "ask"), so a
  session can still go round `cleanup.sh`. Proposed: deny them, so
  `cleanup.sh` is the one path (a rule a session keeps missing becomes a
  tool). Needs the owner's yes: it removes a prompt the owner can approve.
- **A worker's `--apply` against a local target** `owner` `idea`. A worker's
  unit that ends in a workstation or minikube `--apply`
  (`ops/checks/install.sh --apply`; R-data's rollback step against
  minikube's prefix) is denied with no prompt: the role rules cannot tell
  a local target from production. Options: the brief takes `Role: ops`; or
  an allow rule for a command naming the `minikube` context or the
  project's own installers, before the deny.
- **A session's last message kept short** `owner` `idea` (owner, 30 Nov). A
  long closing message goes unread; the status file holds the detail.
  Open: a length rule for the last message, or none at all.
- **The weekly usage plan** `owner` `defined` (owner, 1 Dec). The 7-day
  window resets Friday 13:00 EET; Friday morning the driver reads
  `tools/usage.sh`, and a reserve left is spent on queued work before the
  reset, not saved. Into `sessions-driver.md`, "The owner's practice": the
  week's split, the Friday-morning check, and what is queued to absorb a
  reserve. Needs the owner's split.
- **The cost of a unit and of a backlog item, measured** `solo` `defined`
  (owner, 9 Dec 2026). Today `tools/usage.sh --tokens NAME` gives a
  session's tokens summed over its fresh restarts (R-readings, 9 Dec: three
  starts, 436 turns, 48.7M cache-read, 0.64M cache-write, 0.20M output), but
  nothing gives the cost per unit or per backlog item, and nothing turns
  tokens into a share of the weekly limit. Build: (1) a per-unit split of a
  session's transcripts (at its commits or its status file's unit lines),
  summed across its fresh restarts; (2) a tokens-to-weekly-% calibration
  fitted from `usage.sh`'s week readings against the weighted tokens of the
  same stretches (marked as a fit, with its error); (3) one ledger row per
  unit at a session's end (date, session, backlog item(s), what was done in
  a line, kind, tokens, weekly %), in the project's notes. Use: sizing items
  from the ledger's medians by kind, so the owner can say "plan 15% of the
  week" and the driver picks the items that fit. Done when the ledger holds
  a week of sessions and the driver's Friday plan uses it.

## Tools

- **A role's deny rule logs a `blocked-command` event** `solo` `defined`.
  The `PermissionDenied` hook (`state.sh denied`) fires only on auto mode's
  refusals; a role file's deny refuses silently, so the driver's watch never
  wakes (1 Dec, ops' `git push --delete`). Done when a PreToolUse check
  records the event when a role's deny rule matches, with its test.
- **A `waiting` event when a session stops on the owner** `solo` `defined`
  (1 Dec). A session that opened its pull requests and went idle on the
  owner's merge did not wake the driver. Done when `state.sh` has the event,
  sessions write it before going idle, and the watch wakes on it.
- **The `near-handoff` line wakes the driver for nothing** `solo` `defined`.
  Under the restart rule (`sessions.md`, "Every model call re-reads the
  whole context"), the driver has nothing to do at 120k; 8 Dec it noted
  "nothing to do" three times for one session. Done when the 120k note is
  the session's only (no event), or the watch shows it without waking.
- **A dynamic context threshold** `solo` `idea` (owner, 30 Nov). A session's
  first-edit context varies with its brief (R-site2 reached ~120k at its
  first edit three times against a median of 101k); one fixed line ignores
  it. Open: the line per session from its own start, measured over the
  transcripts (`usage.sh --tokens --flow`), and what the hook and the status
  line would need.
- **Hard-coded values into configuration** `solo` `idea` (owner, 30 Nov).
  Grep the tools and hooks (and the projects' `ops/`, `.claude/hooks/`) for
  literal thresholds, paths, ports, model names and budgets (120k / 150k,
  the 50-min keep-alive, the 1 h TTL, devenv ports) and list which belong in
  `config.env` (`MAX_SESSIONS`, the store and state paths already do).
- **A "!" tab with no prompt** `solo` `idea` (owner, 5 Dec). `tmux-marks.log`
  had "!tooling -> tooling off" three times with no "on" line before, so
  something sets the mark outside `tmux-mark.sh`'s logged path. Open: what
  renames a window to "!NAME" (a title escape with allow-rename, the
  launcher at a `--fresh` start), then make that path log too.
- **Gitleaks on a schedule or in CI** `solo` `defined` (30 Nov, the
  handbook is public). Today only the commit check and GitHub's own secret
  scanning run it; the handbook has no workflow. Done when a GitHub Actions
  job runs gitleaks on every push and pull request, or a scheduled check on
  the workstation (`operations.md`).

## Reviews

- **A stranger's read-through of every page and tool header** `solo`
  `defined` (30 Nov). The public-handbook pass only grepped for specifics.
  Known leftover: `notes/proposal_context.md`, named in `OVERVIEW.md`, which
  a stranger cannot open.
- **What is generic in pokechamps' `ops/` and `research/`** `owner` `idea`
  (owner, 30 Nov). `ops/sessions.sh` and `ops/worktrees.sh` wrap the
  handbook's tools; `doctor.sh` and `deploy_watch.sh` are partly
  project-specific; `research/` holds operational scripts beside
  measurements (`research/platform_check/republish_reports.sh`). Open: per
  script, ops / handbook tool / archive.
- **Learning from GitLab's public handbook** `solo` `idea` (owner, 27 Nov).
  A research agent reads a targeted set of pages (how the handbook is
  organised and kept up, engineering workflow, code review, documentation
  style, incidents and runbooks, async communication) and reports adopt /
  watch / ignore against ours.
- **Ideas from the work side** `owner` `idea` (5 Dec; the
  compare-homelab-and-work-agent-setups memory). A hook that parses whole
  commands and classifies them (verb class, target environment) instead of
  text-pattern role rules; one list driving gating and an outward-action
  log; connectors' write tools gated at user scope; a "last verified" date
  and a real example in each runbook; a guardrail test suite; per-session
  memory writers. Each becomes an item when the owner agrees.
- **The review of how work runs** `owner` `idea` (owner, 2 Dec: when the
  owner has the capacity; the driver raises it, never starts it). Distinct
  workflow parts each with defined steps (a start, a unit, a review shown
  to the owner, a release and a version run, a job watch, a regulation
  change, a phase close, the driver's round); a reaction table (each event:
  who reacts and how, every case covered); sessions run alone or with a
  driver, both defined; prose that could become structure or a tool; each
  fact in one place, one index per kind of knowledge. Input: the lessons
  inbox's counts.
