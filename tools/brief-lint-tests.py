#!/usr/bin/env python3
"""Tests for brief-lint.py.

usage: brief-lint-tests.py      exit 1 on any failure. Uses temporary files only.
"""
import importlib.util, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("brief_lint", HERE / "brief-lint.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)


def msgs(text):
    return [m for _, m in b.lint(text)]


def has(text, word):
    return any(word in m for m in msgs(text))


# ---- "to confirm" -----------------------------------------------------------
check("confirm: a 'to confirm' line is flagged", has("The cache hit rate is high (to confirm).\n", "to confirm"))
check("confirm: 'to be confirmed' too", has("Owner's pick: B, to be confirmed.\n", "to confirm"))
check("confirm: 'unconfirmed' and TBC too",
      has("An unconfirmed leak.\n", "to confirm") and has("Size: TBC\n", "to confirm"))
check("confirm: 'confirmed' alone is not", not has("The leak is confirmed on main.\n", "to confirm"))
check("confirm: the line number is the paragraph's first",
      b.lint("# T\n\nA line\nthat waits, to confirm.\n")[0][0] == 3)

# ---- figures ------------------------------------------------------------------
check("figure: a decimal inside a quote", has('Backlog item, "the median is 53.7 ms".\n', "53.7"))
check("figure: a percentage beside the backlog", has("The backlog says the hit rate is 94%.\n", "94%"))
check("figure: a figure beside the plan", has("The plan's size per kind is 1.2 GB.\n", "1.2 GB"))
check("figure: a percentage in a quote with curly quotes", has("Item “peak 117.2% of request”.\n", "117.2%"))
check("figure: a plain figure outside a quote and without a source is not",
      not has("The pod peaked at 117.2% today.\n", "figure"))
check("figure: a figure in a list item that wraps onto the next line",
      has("- The backlog item gives the\n  baseline as 53.7 for ways_cost.\n", "53.7"))
check("figure: a file size beside the backlog is not (the reading advice)",
      not has("Never read the backlog whole (135 KB, about 36k tokens).\n", "figure"))
check("figure: a size inside a quote still is", has('The item says "the file is 6 KB".\n', "6 KB"))
for name, text in [("a date", 'The backlog item "done 2026-12-11".'),
                   ("a version key", 'The plan: "TOURNAMENT_USAGE_VERSION 2026-09-26-02".'),
                   ("a clock time", 'The backlog: "the run at 02:00".'),
                   ("a version number", 'The plan: "released v1.24.3".'),
                   ("a pull request number", 'The backlog: "merged in #172".'),
                   ("a day and month", 'The plan: "measured 29 Nov".'),
                   ("a plain count", 'The backlog: "3 cases".')]:
    check("figure: %s is not one" % name, not has(text + "\n", "figure"))
check("figure: the Handoff header is not", not has("Role: ops\nHandoff: 120k\n", "figure"))
check("figure: the Budget line is not", not has("**Budget:** about 1.5% of the week (the plan's guess).\n", "figure"))
check("figure: a line marked brief-lint: ok is skipped",
      not has("The backlog's 53.7 ms, measured on main 11 Dec. brief-lint: ok\n", "figure"))
check("figure: a code fence is skipped", not has('```\nthe backlog: "53.7 ms"\n```\n', "figure"))
check("figure: the finding names each figure once",
      [m for m in msgs('The backlog: "1.5 ms, then 1.5 ms".\n') if "figure" in m][0].count("1.5 ms") == 1)

# ---- units --------------------------------------------------------------------
units = """# Brief

## Units
1. **Leak.** Still open? `git log origin/main -- api/`, the item's status file. Then measure.
2. **Cache.** Measure the cache.
   - Still open? the code on main.
3. **Size.** Shrink the image.

## Done when
1. Merged.
"""
found = b.lint(units)
lines = [n for n, m in found if "Still open" in m]
check("units: only the unit without the step is flagged", lines == [7])
check("units: a sub-item of the unit carries the step for it", 5 not in lines)
check("units: a numbered list in another section is not a unit", 10 not in lines)
check("units: 'still open' in any case", not b.lint("## Units\n1. **X.** STILL OPEN? the log.\n"))

# ---- the command ----------------------------------------------------------------
with tempfile.TemporaryDirectory() as d:
    clean = os.path.join(d, "clean.md")
    dirty = os.path.join(d, "dirty.md")
    Path(clean).write_text("Role: ops\n\n## Units\n1. **A.** Still open? the log on main.\n")
    Path(dirty).write_text("Role: ops\n\nThe backlog's 53.7 ms (to confirm).\n")
    tool = str(HERE / "brief-lint.py")
    r = subprocess.run([sys.executable, tool, clean], capture_output=True, text=True)
    check("command: a clean brief exits 0, prints nothing", r.returncode == 0 and r.stdout == "")
    r = subprocess.run([sys.executable, tool, clean, dirty], capture_output=True, text=True)
    out = r.stdout.splitlines()
    check("command: findings exit 1", r.returncode == 1)
    check("command: one line each, FILE:LINE: what",
          len(out) == 2 and all(line.startswith(dirty + ":3: ") for line in out))
    r = subprocess.run([sys.executable, tool, os.path.join(d, "none.md")], capture_output=True, text=True)
    check("command: a missing file exits 2", r.returncode == 2 and "none.md" in r.stderr)
    r = subprocess.run([sys.executable, tool], capture_output=True, text=True)
    check("command: no argument prints the usage, exit 2", r.returncode == 2 and "usage:" in r.stdout)

print("%d failure(s)" % bad)
sys.exit(1 if bad else 0)
