# Measuring and checking

The core rules (measure before claiming, look up settled decisions, a fix
reaches every similar case, plain-language explaining) are in
`CLAUDE.md`. This page holds their detail.

## Before a measurement

- **Check the agreed design in full first.** Before measuring a design
  agreed with the owner, check the implementation item by item against
  the agreement: every layer, every constraint, every score. Fix the gaps
  first.
  - Write the agreed spec as a checklist in the script's docstring.
  - A quick partial run is labelled a *rough probe* and says what it
    leaves out. Its numbers are never reported as verdicts.
- **A probe's first line prints its population**: the scope it read (the
  regulation, the date range, the source) and how many items. A default
  scope picked silently is how a probe ends up measuring the wrong one.
- **A "0 changed" or "none found" is tried on one known case first.** Feed
  the probe an input whose answer is known to change; if it still says 0,
  the probe reads the wrong function or field, not the data. A count is
  also checked for what it lets in (a "would win" that counts tie-breaks,
  a match rate of 90% that is really a loose pattern).
- **A run not yet made has an unknown duration.** Say "duration unknown"
  or time a small slice; never hand on a guessed "about an hour, 3 GB" as
  if it were read.
- **A quoted job duration names its longest step.** "24 minutes" is no
  normal length when 16 of them were a one-time catch-up: read the steps'
  times in the log before handing the figure on.
- **A stated cause is checked against the log, or is called a guess.** The
  code shows what could have happened; the log shows whether that function
  ran. This holds for a brief as much as for a finding.
- **A control uses the same input as the reading**: the same teams, dates
  and source. A difference between two inputs is not an effect of the
  change.
- **A long fetch or run is sized from a sample across its whole range**,
  not from its top. A replay fetch sized on the top 100 accounts took
  10 h against 3-4 h estimated: lower-ranked accounts have more replays.
- **A change to a computation that regenerates published output is shaped
  on a small sample**: a few completions, a subset of jobs run directly.
  Run the full regeneration once, when the approach is settled. Each full
  run rewrites real shared state, which costs far more than its compute.
- **A pipeline or job change is tested from a clean environment**: an
  emptied data directory or, better, the real container image against a
  disposable storage prefix. A rerun on a machine with earlier output
  hides a step that assumes another step's output already exists.

## Thresholds and cutoffs

- **Classify every cutoff, threshold or fixed weight in the area you work
  in**:
  - **fitted**: on real data (a measured gap, a percentile checked
    against named cases);
  - **stated definition**: chosen on purpose, its effect measured;
  - **arbitrary**: a hand-picked number with nothing behind it.
- **Fix or measure an arbitrary one** when it is in scope. Otherwise
  record it in the backlog under its component.

## Checks

- **Static checker, not just a syntax check**, on every touched file:
  pyflakes for Python, the type checker for the frontend. It catches an
  import left behind after a move, or a name gone after a rename.
- **What is checked before a commit, by what the file is.** The handbook's
  commit check (`tools/commit-check.py`, a user-level hook) runs the first
  five rows in every repository, blocks a breach and says how to fix it; a
  repository adds the rest in its own hook (`.claude/hooks/precommit.py`):

  | The commit holds | Check | Where |
  |---|---|---|
  | a commit subject | `area: what changed`, at most 72 characters | handbook |
  | `*.py` | `pyflakes` on the staged content, the repository's `.venv` python if it has one | handbook |
  | `*.sh`, a bash/sh shebang | `shellcheck` (`bash -n` without it) | handbook |
  | `*.json` | `jq empty` | handbook |
  | `*.tf`, `*.tfvars` | `terraform fmt -check` | handbook |
  | any staged change | `gitleaks` over the diff | handbook |
  | a code line with "this session" or "the user asked" | blocked; "used to <verb>" and "previously" warn | handbook |
  | role files, `tools/roles.py` | `tools/role-tests.py` | handbook (its own repository only) |
  | frontend files (`web/`) | the type checker, `npm run check` | the repository: it needs `node_modules` |
  | Helm values, deploy files | the project's values check | the repository |
  | a notes directory | never committed | the repository |

  Not covered anywhere yet: GitHub workflow YAML (`actionlint`), Dockerfiles
  (`hadolint`), `helm lint` of a chart, Markdown links. A new language or
  tool gets a row here and a check in the commit check, with its case in
  `tools/commit-check-tests.py`, the first time a mistake of its kind
  reaches a pull request.
- **A check that checked nothing fails.** Every check prints how many
  inputs it read, and an empty input (0 entries, a missing file, a query
  that returned nothing) is a failure, not a pass: a check that read 0
  entries for days and passed let releases ship unchecked.
- **A break test proves a case file catches the break.** Break the rule,
  see the case fail, restore it:
  - run it with `PYTHONDONTWRITEBYTECODE=1`. An edit of the same size in
    the same second lets Python reuse the old `.pyc`, and the "broken"
    rule still passes;
  - each batch of case files gets one break that widens the rule (any
    Choice item, not one) as well as one that switches it off. Switching
    off alone misses a case that passes for the wrong reason.
- **A fix reaches every similar case**: look for the same unweighted
  presence test, the same missing floor, the same unhandled edge.
- **Keep a verification script that could be needed again.** Generalise
  it slightly (arguments, not hard-coded paths) and keep it in the
  repository's tool directory with a README entry, not in a scratchpad.
  Look there before writing a new one.

## Judging input

- **Advice from other models is checked, not adopted**: against what the
  project's data can support, against its measurements, against community
  sources for domain terms.
  - Illustrative numbers in such answers are placeholders, never values
    to adopt.
  - Say plainly which parts hold up, which are wrong and which are
    unverified.
- **A plan step that a measurement contradicts is raised before it is
  built.** If the measurement supports a stronger form (a default rather
  than an option), say so and ask.
- **Settled decisions** are found in the project's design principles, the
  plan's "decided with the owner" parts, the backlog, and earlier session
  transcripts.

## Reviews

- **A review is complete when handed over.** An area review:
  - reads the main module end to end;
  - runs every existing check for the area;
  - reads every user-facing sentence, the API's readers of its output,
    and every constant;
  - lists first what was swept and what wasn't.
- **A review runs one area per unit, in these passes**, the area's review
  file listing them in order (the project keeps its checklists of known bug
  kinds and its scan scripts in its own docs):
  1. *What was swept*: the code, the pages and routes that read it, the
     constants, the docs, what was measured, what is deliberately not
     covered; then the backlog items the area overlaps, quoted.
  2. *Bugs and gaps*, read from the code, not the docs, against the
     project's list of bug kinds. Each finding with named cases and how
     often it fires on real input.
  3. *The data*: run the rules over what is published and over real input,
     not only through the code paths. A rule added later doesn't repair
     what was published before it: check the history it should cover. A
     source's quirks are measured, not assumed.
  4. *Duplication, dead code, layers*: unattended scans; a refactor proves
     its output identical. After any removal run every scan over the whole
     repository: a cut can break a script no area check runs.
  5. *Comments* against [writing.md](writing.md): what and why, no history,
     no stale names or numbers.
  6. *Docs against the code*: every claim and number in the design docs and
     the player-facing pages still true; each threshold classified.
  7. *Page coherence*: for each page the area feeds, follow every number
     shown to its source. One page reads one source, window and cutoff for
     one idea; areas reviewed one at a time miss contradictions across
     areas on one page.
  8. *Tests to raise*, then *decisions for the owner*, each with its
     options and a recommendation, then what was decided and the commits.
- **Running a review with less attention**: the scans and data checks run
  unattended; a session can draft an area's review (sweep, findings with
  measurements, no code changes) while the owner reads the earlier
  drafts; a session applies the owner's decisions afterwards. The findings
  that mattered most came from interactive digging ("that's odd, measure
  it"), and checking published data and pages found more than reading
  code, so a draft's findings are checked against the code and the data
  before they reach the owner.
