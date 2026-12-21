# Planning: the backlog, phases, skills, memories

## The backlog

- **One backlog file per project**, of outstanding work, by component.
  The project's `CLAUDE.md` names it.
- **Remove done items entirely.** Don't mark them "resolved" with a
  write-up: the backlog is not a changelog. A rationale worth keeping
  goes in the code's comments or a design doc.
- **Check it at both ends.**
  - Before starting: does the work overlap an item? Cross-reference it,
    quoting the item's own wording.
  - After each shipped, independently verified unit: is anything now
    fully closeable? Don't batch this to the end of a multi-phase effort.
- **Name partial closure**: which parts are done, which remain. The
  remaining scope must read on its own.
- **Track deferred pieces when a first version ships**: each one becomes
  a bullet under its component in the same pass, not a remark in a commit
  or a comment. Before opening a new area, check whether a partial one
  should be finished first.
- **Write an item specific and bounded**, so anyone can pick it up.
  - Bad: "Investigate monitoring for this scenario".
  - Good: "Alert when the API returns more than 1% errors for 10
    minutes".
  - An item with a latency bar names its page and the endpoint the bar is
    read on. A page-speed fix starts from that page's own API calls on
    its first view: a fix to an endpoint the page does not call at load
    speeds nothing.
- **Label every item** at the end of its title, so the owner can plan
  from the file: `owner` (needs the owner's judgement: a pick, a mock-up
  or page to review, a reading to judge, money, an account) or `solo` (a
  session builds and ships it with only the owner's merge and approvals);
  `defined` (says what to build and how to check it is done) or `idea`
  (needs scoping first).
  - Example: `- **Alert on the API's error rate.** `solo` `defined``.
  - A session that adds an item labels it.
  - A session that closes updates its items (removed, cut, relabelled) and
    the backlog's priority list, in the same pull request.
- **The handbook's own open work** is its `BACKLOG.md`, kept the same way.
- **A session writes its backlog lines and its lessons once, at its end**
  (the backlog lines in its pull request's backlog commit, the lessons in
  `notes/lessons/<name>.md`), keeping them to itself while it runs; the
  driver collects them in one pass when the session is done
  ([sessions.md](sessions.md), handoff checklist).

## Phases and briefs

- **A brief and its status file stay short**: a brief under about 8 KB, a
  status file under about 6 KB (the launcher warns at a start). History goes
  to the archive at a unit's or phase's end; a session reads both whole at
  every start. A brief names files and sections, never the backlog whole.
- **A brief's budget comes from the cost ledger's rows of the same kind**,
  not from how the unit looks: a case file costs about 0.2% of the week
  each, and a brief that guessed 0.6% for five spent 1.11% on the first.
  Where a cheap run may answer the question, the brief runs it before the
  heavy one. The template's "Needs from the user" names each step the role
  rules reserve to the owner, and each external sample by path.

- **Work runs in phases of a plan**, each handed to a fresh session with
  a brief.
- **Closing a phase** (the project's `phase-close` skill runs it):
  - check every file the phase left in the notes directory against the
    durable docs (the design reference, the user-facing docs, the plan);
  - write what isn't recorded there, or into the backlog if still open;
  - archive the note outside the repository, and point anything citing it
    at the doc instead;
  - only the next phase's brief stays, and the cost ledger
    (`notes/cost_ledger.md`, [sessions.md](sessions.md), "The status
    file"), which runs across phases;
  - list each procedure of the phase that ran more than twice and has no
    skill yet, as a candidate (the backlog or the next brief);
  - read the project's memory index for memories to move into docs.
  - read `notes/lessons_inbox.md` (the lessons of sessions that are done, sessions.md's
    handoff checklist) with the owner, if the weekly review has not: each
    line is adopted (with where), watched or dropped.
- **The next brief**: written out in the final reply, ready to paste, and
  saved in the notes directory. It gives the current state: what landed,
  the budget, the operational lessons, and the open questions the next
  phase must ask.
- **Plans drafted in plan mode** are narrated in the reply (phases, key
  decisions, reasoning) before asking for approval. The approval prompt
  is not a substitute for reading it.

## Scoping a piece of backlog work

Scope each piece the same way, before the brief:

- **Start from the owner's concern in their words.**
- **Gather everything already tracked on it** (decisions, the lessons
  inbox, the plan, research, the backlog), each piece marked done, agreed
  not built, proposed or untracked, with its source.
- **A measurement older than the work it steers is unit 0**: re-measure,
  and the owner picks from the result.
- **One repository, one pull request**, numbered units, and a "Not in this
  pass" list.
- **Say where it lands and who does it** (role, model), and why.
- **One question to start**, the brief already written.

## Skills

- **A procedure run more than twice becomes a skill** (the project's
  `.claude/skills/`).
  - Its runbook or doc stays the source.
  - The skill is the short trigger and the order of the steps, not a
    second copy of the reasons.
- **Notice and list candidates while working**; don't build them on the
  spot.

## Memories

- **A memory is a preference of the owner's, or a fact about them and the
  machine.**
  - How a project works goes in that project's docs.
  - How any project is worked goes in the handbook.
- **A rule learned during work** is written where it belongs, not kept as
  a memory.

## Judging whether a feature is needed

- **Don't judge an existing feature, command or code path unneeded** from
  whether a session happened to use it: a session's work is scoped to what
  was asked.
- **Check whether that area was ever in scope** for the work done, and ask
  directly.

## Review output

- **A review set** (cases, teams or matchups for the owner to read) uses
  items that several independent people used in official events, not one
  person's or an unofficial event's, and stays short: a handful, not ten.
  Reading a few cases can take the owner an hour. The project's docs say
  how to pick them.

- **Data shown "somewhere" for review** (a rendered table, a comparison)
  goes in a local file by default. Publish a page only when asked.
- **Review material for the owner to decide on** (options, a measurement
  review, a prompt):
  - write it as Markdown in the project's notes;
  - render a copy and open it with `tools/render-review.sh FILE.md
    PROJECT PHASE --open`, because raw Markdown is hard to read and the
    notes are never committed (`workstation.md`, "Review files");
  - re-render after every edit;
  - send screenshots only when asked, or when a visual choice needs them.
