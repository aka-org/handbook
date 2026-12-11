#!/usr/bin/env python3
"""Flag state a brief copies forward instead of having the session check it.

usage: brief-lint.py BRIEF...      one line per finding, "FILE:LINE: what";
                                   exit 1 when there is any, 0 when none.

A brief that quotes a figure from the backlog or the plan, or carries a
"to confirm" line, hands the session a reading that may no longer hold:
the item may be done on main, the figure measured on older code. Each
unit of a brief starts with a "Still open?" step instead (the handbook's
`templates/brief.md`), and a figure the unit needs is measured there,
on main. What this flags, per paragraph or list item:

- a "to confirm" / "to be confirmed" / "unconfirmed" / "TBC" line;
- a figure (a decimal, a percentage, a size or a duration) inside a quote,
  or in a paragraph that names the backlog or the plan;
- a numbered unit under "## Units" without a "Still open?" step.

Not flagged: the header lines (Role, Model, Handoff), the Budget line
(the week's share is the driver's own figure), dates, clock times,
version numbers, pull request numbers, and fenced code blocks. A line
holding `brief-lint: ok` is skipped: a figure the driver measured on
main for this brief, with where it was measured.

The launcher (`sessions.sh`) runs it before starting a session and shows
its findings as a warning; the driver runs it after writing a brief.
"""
import re
import sys

HEADER = re.compile(r"^(Role|Model|Handoff):", re.I)
BUDGET = re.compile(r"^\W*Budget\b", re.I)
CONFIRM = re.compile(r"\b(to (be )?confirm(ed)?|unconfirmed|tbc)\b", re.I)
SOURCE = re.compile(r"\b(backlog|the plan|plan's)\b", re.I)
# Figures: a decimal, or a number with a unit or a percent sign.
FIGURE = re.compile(
    r"(?<![\w.#:/-])(\d+(?:[.,]\d+)?\s?(?:%|(?:ms|s|min|h|KB|MB|GB|MiB|GiB|k|x)\b)|\d+\.\d+)(?![\w.:/-]*\d)",
)
# Removed before looking for figures: dates, clock times, versions, PR numbers.
NOT_FIGURE = re.compile(
    r"\d{4}-\d{2}-\d{2}(?:-\d+)?|\b\d{1,2}:\d{2}\b|\bv?\d+\.\d+\.\d+\b|#\d+|\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\b"
)
QUOTE = re.compile(r"\"([^\"]+)\"|“([^”]+)”")
SIZE = re.compile(r"(KB|MB|GB|MiB|GiB|k)$")
UNIT = re.compile(r"^\d+\.\s")
STILL_OPEN = re.compile(r"still open\??", re.I)
OK = "brief-lint: ok"


def paragraphs(lines):
    """(first line number, text) for each paragraph or list item, outside code fences."""
    out, cur, start, fence = [], [], 0, False
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip("\n")
        if line.lstrip().startswith("```"):
            fence = not fence
            if cur:
                out.append((start, cur))
            cur = []
            continue
        if fence:
            continue
        s = line.strip()
        new_item = bool(re.match(r"^([-*]|\d+\.)\s", s)) or s.startswith("#")
        if not s or new_item:
            if cur:
                out.append((start, cur))
            cur = []
        if s:
            if not cur:
                start = n
            cur.append(s)
    if cur:
        out.append((start, cur))
    return out


def figures(text):
    return FIGURE.findall(NOT_FIGURE.sub(" ", text))


def lint(text):
    """Findings as (line number, message)."""
    found = []
    section = ""
    units = []  # (line, [paragraph texts]) per numbered unit under ## Units
    for line_no, parts in paragraphs(text.splitlines()):
        first = parts[0]
        if first.startswith("#"):
            section = first.lstrip("#").strip().lower()
            continue
        kept = [p for p in parts if OK not in p and not HEADER.match(p)]
        if not kept or BUDGET.match(kept[0]):
            continue
        body = " ".join(kept)
        if section == "units":
            if UNIT.match(first):
                units.append((line_no, [body]))
            elif units and first.startswith(("-", "*")):
                units[-1][1].append(body)
        if CONFIRM.search(body):
            found.append((line_no, 'a "to confirm" line: check it in the unit\'s "Still open?" step, or settle it before the brief'))
        quoted = [a or b for a, b in QUOTE.findall(body)]
        figs = [f for q in quoted for f in figures(q)]
        if not figs and SOURCE.search(body):
            # A file's size beside the backlog ("135 KB, about 36k tokens") is
            # the reading advice, not a finding copied forward.
            figs = [f for f in figures(body) if not (SIZE.search(f) and "token" in body.lower())]
        if figs:
            found.append((line_no, "a figure copied from the backlog or the plan (%s): measure it on main in the unit's "
                                   '"Still open?" step instead' % ", ".join(dict.fromkeys(figs))))
    for line_no, texts in units:
        if not any(STILL_OPEN.search(t) for t in texts):
            found.append((line_no, 'a unit without a "Still open?" step (first: is it still open on main?)'))
    return sorted(found)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv else 2
    bad = 0
    for path in argv:
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            print("%s: %s" % (path, e.strerror), file=sys.stderr)
            return 2
        for line_no, msg in lint(text):
            print("%s:%d: %s" % (path, line_no, msg))
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
