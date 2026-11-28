# Writing: comments, docs, data files

## Comments and docstrings

- **Write for a reader who has lost all memory of the repository** and
  must work on the component fresh: what it does, how it works, its
  configuration and parameters.
- **Explain only load-bearing logic and non-obvious decisions**: a real
  edge case, a subtle invariant, a workaround for a constraint. Say why
  the code is this way, not how it got here.
- **No history in code.** None of: "this used to be X", "a prior version
  did", before/after comparisons, "this session", "today", "the user
  asked". Durable history goes in the design doc's "Alternatives not
  adopted" section. The commit check blocks an added code line saying
  "this session" or "the user asked" (`history-ok` on a line that quotes
  the words on purpose) and warns on "used to <verb>" and "previously".
- **Cite where a fact was verified, never when or by whom.**
  - Good: "confirmed against the published data".
  - Bad: "verified this session", "the user confirmed this".
  - A citation reads the same a year from now.
- **Fix a violation you notice in passing**, in any file you touch, in
  any package. Don't assume another pass covered it.
- **No openers that describe the page** ("This page explains ..."): the
  title already says it.

## Data provenance

- **Say where every field you describe comes from**: directly from an
  external source, or computed by our code (keyword extraction,
  heuristics, cross-referencing).
- **Check the producing code before you say.** "The reference file has
  field X" does not mean the source gave X.
- The project's `CLAUDE.md` names its sources.

## Data files

- **A new structured data file the code loads is JSON, not YAML.** JSON
  needs no extra runtime dependency in the images.
- **Explain its schema in the docstring of the function that loads it**,
  not in comments in the file.
- **A file of "the current set of X" holds only current members.** Leave a
  rejected candidate out entirely; don't keep it as a row with a status
  flag. Reasoning worth keeping goes in a comment beside the related code,
  or in a design doc.

## Words

- **One word per concept**, defined once where it is owned, and used the
  same way by the tools. For example, a session is *stopped* (it can run
  again) or *closed* (it never runs again), never both.
