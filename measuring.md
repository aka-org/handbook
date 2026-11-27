# Measuring and checking

## Thresholds and cutoffs

When working in an area, check every cutoff, threshold or fixed weight it
uses and say which kind it is: **fitted** on real data (a measured gap, a
percentile checked against named cases), a **stated definition** (chosen on
purpose, its effect measured), or **arbitrary** (a hand-picked number with
nothing behind it). Fix or measure an arbitrary one when it's in scope;
otherwise record it in the backlog under its component.

## Static analysis after a change

Run a static checker (pyflakes for Python, the type checker for the
frontend) over every file a change touched before calling it done, not just
a syntax check: it catches an import left behind after the code using it
moved, a name that no longer exists after a rename.

## Testing from a clean environment

A development machine's data directory can carry leftovers from earlier
runs, which hide a bug where one step assumes another's output already
exists. Verify a pipeline or job change against a genuinely fresh
environment -- an emptied data directory or, better, the real container
image against a disposable storage prefix -- not only a rerun on a machine
with prior output cached.

## Fixes reach every similar case

When a bug or miscalibration is fixed in one signal, check or function,
scan the structurally similar ones nearby for the same pattern (the same
unweighted presence test, the same missing floor, the same unhandled edge)
before calling the fix finished.

## Verification tooling stays

A script written to check or debug something that could be needed again is
generalised slightly (arguments, not hard-coded paths) and kept in the
repository's matching tool directory with a README entry, not left in a
scratchpad. Look there before writing a new one.

## Check, don't assume

- **Measure before claiming.** Before stating how expensive an operation
  is, how it scales, or what properties a computed dataset has
  (uniqueness, overlap, redundancy), run a real measurement or count
  against the actual code or data. "Is that based on data, or an
  assumption?" should always have the answer "data".
- **Measure the agreed design in full.** Before running a measurement of a
  design agreed with the owner, check the implementation item by item
  against what was agreed (every layer, every constraint, every score) and
  fix the gaps first. A quick partial run is labelled a rough probe that
  says what it leaves out; its numbers are never reported as verdicts.
  Writing the agreed spec as a checklist in the script's docstring helps.
- **Advice from other models is checked**, not adopted: against what the
  project's data can support, against its measurements, against community
  sources for domain terms. Illustrative numbers in such answers are
  placeholders, never values to adopt. Say plainly which parts hold up,
  which are wrong and which are unverified.
- **Settled decisions are looked up before answering a design question**:
  the project's design principles, the plan's "decided with the user"
  parts, the backlog, earlier session transcripts. Quote the earlier
  decision and say whether the current code or proposal matches it.
- **A plan step whose wording conflicts with a measurement** is raised
  before it is built, not implemented literally: if the measurement
  supports a stronger form (a default rather than an option), say so and
  ask.
- **Reviews are complete when handed over**: an area review reads the main
  module end to end, runs every existing check for the area, reads every
  user-facing sentence, the API's readers of its output and every
  constant, and lists first what was swept and what wasn't.

## Explaining

Measurement findings and sign-off questions are explained in plain
language: for each, the mechanism in one sentence, a concrete example from
the real data, the proposal and its trade-off, any statistical term
defined the first time. Fewer numbers with their meaning over many numbers
without it.

## Heavy work

- **An algorithm change is iterated on a small sample.** While a change to
  a computation that regenerates published output is being shaped, test it
  on a small, local, representative sample (a few completions, a subset of
  jobs run directly) and run the full regeneration once, when the approach
  is settled: each full run rewrites real shared state, which costs far
  more than its compute.
- **Heavy local jobs run one at a time**, after checking free memory
  (`workstation.md`, "Memory").
