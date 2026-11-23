# Documentation style

## Comments and docstrings

Docstrings and inline comments should read as if the reader has completely
lost all memory of the repository and needs to work on the component
fresh: what it does, how it works, its configuration and parameters.
Document real, load-bearing logic and deliberate non-obvious decisions only
insofar as they justify why the code is written a particular way (a real
edge case, a subtle invariant, a workaround for a specific constraint) --
not the history of how the code got there.

No changelog-style narrative in docstrings or comments: no "this used to be
X, changed on date Y because of decision Z", no "a prior version did X", no
before/after comparisons, no references to "this session", "today", "the
user asked/said/wanted", or any other session, date or conversation marker.
That content, when it's genuinely durable, belongs in a separate
per-component or repository-wide doc (an "Alternatives not adopted"
section of the matching design doc) -- not in the code.

Citing *where* a fact was verified is encouraged ("confirmed against
<source>", "verified against the real published data"); what's banned is
tying that citation to *when* or *by whom* it was checked ("verified this
session", "the user confirmed this"). A citation should read the same to
someone opening the file cold a year from now as it does today.

This applies to every package of a repository, not just wherever it was
most recently in mind: when touching a file for an unrelated reason, fix a
violation noticed in passing rather than assuming another pass covered it.

## Data provenance

When describing a data field to the user, always say whether it comes
directly from an external source or was computed or derived by the
project's own code (keyword extraction, heuristics, cross-referencing).
Don't let "the reference file has field X" imply "the source gave us field
X" when the field is derived -- check the producing code before
characterizing a field's origin. Each project's `CLAUDE.md` names its
sources.

## Data files

A new structured data file the code loads (definitions, reference data)
is JSON, not YAML: JSON needs no extra runtime dependency in the images,
and a schema's explanation goes in the docstring of the function that
loads it, not in file comments.

A file whose purpose is to hold the real, current set of something holds
only those: a candidate that didn't hold up is left out entirely, not kept
as a row with a status flag and a reason. If the reasoning is worth
keeping, it goes in a comment where the related code is defined, or in a
design doc.
