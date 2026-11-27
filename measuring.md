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
