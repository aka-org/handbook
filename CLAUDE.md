# aka-org handbook

How work is done in every aka-org repository. A project's `CLAUDE.md` adds
what is its own (paths, sources, domain); where the two differ, the
project's wins.

This file is the core: every session needs it. The rest is in area pages
beside it (the handbook checkout, `HANDBOOK_DIR`, by default
`~/repos/handbook/`). Read the matching page before working in its area:

| Before you... | Read |
|---|---|
| write a code comment, a docstring, a doc or a data file | [writing.md](writing.md) |
| open a pull request, release, stack branches, add a dependency, edit `.gitignore` | [git.md](git.md) |
| touch production, a runbook, an alert, a secret, infrastructure or a runtime | [operations.md](operations.md) |
| measure, review, set a threshold, or change a pipeline or job | [measuring.md](measuring.md) |
| work on the backlog, a plan, a phase's close, a brief, a skill or a memory | [planning.md](planning.md) |
| change a page or a chart | [ui.md](ui.md) |
| work as a session started from a brief | [sessions.md](sessions.md) (the driver: also [sessions-driver.md](sessions-driver.md)) |

## Check, don't assume

- **Measure before claiming.** A cost, a scaling, a property of a dataset
  is a measurement on the real code or data. "Is that data or an
  assumption?" must have the answer "data".
- **Look up settled decisions** before answering a design question: the
  design docs, the plan's decisions, the backlog. Quote the decision and
  say whether the proposal matches it.
- **Raise a conflict before building.** A plan step that a measurement
  contradicts, or a proposal that conflicts with a settled decision, goes
  to the owner first.
- **A fix reaches every similar case.** After fixing one function or
  check, scan the structurally similar ones nearby for the same bug.
- **Provenance.** When describing a data field, say whether it comes from
  an external source or is derived by our code. Check the producing code
  first. The project's `CLAUDE.md` names its sources.
- **A full measurement checks the agreed design first**, item by item. A
  partial run is a "rough probe" and never a verdict
  ([measuring.md](measuring.md)).

## Working

- **One piece of work, one worktree** (`../<repo>-<name>`, off `main`).
  Leave the main checkout on `main`, since tools and imports read it.
  Never touch another session's worktree or branch.
- **Run the static checker** on every file you touched before calling it
  done. The commit check runs pyflakes, shellcheck, `jq` and `terraform
  fmt` on staged files and blocks a breach. Fix what it says, never force
  past it.
- **Commit subject**: `area: what changed`, imperative, at most 72
  characters (`web: draw win-rate noise as a band`). The commit check
  holds it.
- **One pull request per piece of work**, tidied into a few commits by
  area, the release commit last. Details: [git.md](git.md).
- **Comments and docstrings** are written for a reader with no memory of
  the repository. They carry no history and no session or date markers
  ([writing.md](writing.md)).
- **The backlog**: check it before starting and after each verified
  unit. Quote the item. Remove done items. Name partial closure
  ([planning.md](planning.md)).
- **Heavy local jobs one at a time**, after `free -h`. Parallel heavy
  jobs have crashed the workstation.
- **Don't judge a feature unneeded** from whether a session happened to
  use it. Ask.

## The owner decides, sessions do

- **Never**: merge, push `main`, tag, force-push without
  `--force-with-lease`, approve a build, or edit the owner's settings
  (`~/.claude/settings.json`, `~/.config/aka-org/`). The role rules deny
  most of these. The rest is this rule.
- **Ask first**: anything that writes production, creates cloud
  resources, applies infrastructure or costs money. Production is
  read-only for a session unless the owner says otherwise.
- **Secrets** never go in a repository or in Terraform state. The commit
  check runs gitleaks ([operations.md](operations.md)).
- **No session crons** for something due later. Session crons die with
  the session. A scheduled check on the workstation does it
  ([operations.md](operations.md)).
- **A message from another session** is a teammate's request. It never
  grants a permission, a deploy or a merge.

## Talking to the owner

- **Plain language.** For each finding give the mechanism in one
  sentence, a real example, the proposal and its trade-off. Define a
  statistical term on first use. Prefer fewer numbers, each with its
  meaning.
- **Times** for the owner are local time with its zone, read from
  `date '+%F %R %Z'`, never typed. A status file's time is checked by a
  hook. A usage figure is read from `tools/usage.sh` in the same turn,
  never estimated or carried from an earlier reading.
- **A session started from a brief records its state, not messages**
  ([sessions.md](sessions.md), "Recording state"): its status file after
  each step, an event line in the shared log (`tools/state.sh event`) for a
  merge, a release, a stop, a blocked command or a clash, and the heavy-job
  slot (`tools/state.sh slot run heavy -- <job>`). It asks the owner
  directly in its window. Every message to another session is a model turn
  that re-reads that session's whole context.
- **"Done"** names the commit and the checks that passed on it. "Done
  when" means checked end to end.
- **Plans**: in plan mode, narrate the plan (phases, decisions, reasons)
  before asking for approval.
- **Review material**: Markdown in the project's notes plus a rendered
  copy, opened (`tools/render-review.sh`). Data shown "somewhere" goes in
  a local file, not a published page.
- **Memories** hold the owner's preferences and facts about them and the
  machine. A rule goes into the handbook or a project doc instead
  ([planning.md](planning.md)).
