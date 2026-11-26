# Working with the owner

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

## Plans

When a plan is drafted in plan mode, its content is narrated in the reply
-- phases, key decisions, reasoning -- before asking for approval; the
approval prompt is not a substitute for reading it.

## Output

When asked to write or show data "somewhere" for review (a rendered table,
a comparison), default to a local file, not a published page; publish one
only when asked.

Review material for the owner to read and decide on (options, a measurement
review, a prompt) is Markdown in the project's notes, plus a rendered HTML
copy placed where the owner reads it and opened, because raw Markdown in
the notes directory is hard to read and the notes are never committed. The
folder, the renderer and how to open it on this machine are in
`workstation.md` ("Review files"). Re-render after every edit; send
screenshots only when asked or when a visual choice needs them.

## Heavy work

- **An algorithm change is iterated on a small sample.** While a change to
  a computation that regenerates published output is being shaped, test it
  on a small, local, representative sample (a few completions, a subset of
  jobs run directly) and run the full regeneration once, when the approach
  is settled: each full run rewrites real shared state, which costs far
  more than its compute.
- **Heavy local jobs run one at a time**, after checking free memory
  (`workstation.md`, "Memory").
