Role: <driver | ops | worker -- optional, read by the launcher; else by name>
Model: <opus | sonnet | haiku -- optional; else the role's>

You're session `<name>` (`claude -n <name>`; status `<notes>/status/<name>.md`, worktree `../<repo>-<name>`): <one line on what it delivers> in <repos>.

Read first: the project's context page, its CLAUDE.md in full, the plan's
"<phase>" and each backlog item named below, quoted before you start. Work
in a new worktree off `main`; first check that `main` still works (the
area's check, or a quick look at a page). Keep your status file (template
`status.md`) current after each step: the driver reads it and collects
"Waiting on the user".
If a command is blocked, message the driver at once with the command and
the reason (auto mode refuses without a prompt or a window mark).

**Budget:** about <N>% of the week. The driver stops the session (`sessions.sh
--stop`) at its budget or when "Done when" is met, whichever comes first;
the session itself stops at <N+Y>% of the week and reports what is left.

## Ships as
- PR(s): <one PR for everything below / which units go in which PR, and why>
- Releases: <yes, with its own Release X.Y.Z commit last / no (docs, CI) /
  batched with <other PR or session>>
- Shared with other sessions: <files or branches another session also
  touches, and who goes first>

## Needs from the user
What only the user can do, known before the work starts: access (a GitHub
App's repositories, an org setting, a cloud role), approvals (a build, an
apply), billing, a merge order. For anything the session creates (a
repository, a bucket, a service account): the settings it applies itself,
matched to an existing one, and the user told what was set.
- <step> -- <when in the work>

## Settled decisions this touches
Quoted, each with where it is recorded (the design reference, the plan, a
decision file). Raise any step that conflicts with one before
building it.
- "<decision text>" -- <where>

## Units
1. **<unit>** (backlog `## <section>`, "<item's own wording>"): what to do,
   what to measure first, which part of the backlog item it closes and which
   stays open.

## Done when
- [ ] <the unit's own result, checked end to end: measured / page checked / output identical>
- [ ] pyflakes / `npm run check` / `values_check.py` on what changed
- [ ] docs and changelog updated; backlog: done items removed, partial closure named
- [ ] runbook written or updated, if an operation changed
- [ ] PR open with Summary / Changes / Checked / Deploy notes; status file current

## Stop and ask when
<what is the user's call here: money, production, a settled decision, a heavy local job>
