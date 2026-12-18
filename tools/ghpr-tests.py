#!/usr/bin/env python3
"""Tests for ghpr's push: a rebased branch goes up, someone else's push is kept.

usage: ghpr-tests.py      exit 1 on any failure. Uses a temporary bare
repository as origin; reads nothing from GitHub.
"""
import importlib.machinery, importlib.util, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
loader = importlib.machinery.SourceFileLoader("ghpr", str(HERE / "ghpr"))
spec = importlib.util.spec_from_loader("ghpr", loader)
ghpr = importlib.util.module_from_spec(spec)
loader.exec_module(ghpr)

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + name)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, name, text):
    Path(repo, name).write_text(text)
    git(repo, "add", name)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", f"{name}: {text}")
    return git(repo, "rev-parse", "HEAD")


def push_ok(repo, branch):
    try:
        ghpr.push(repo, branch, {**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        return True
    except subprocess.CalledProcessError:
        return False


with tempfile.TemporaryDirectory() as tmp:
    origin, work, other = (os.path.join(tmp, n) for n in ("origin.git", "work", "other"))
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
    subprocess.run(["git", "clone", "-q", origin, work], check=True, capture_output=True)
    git(work, "checkout", "-q", "-b", "main")
    commit(work, "a", "1")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-b", "topic")
    commit(work, "b", "1")

    check("a new branch is pushed", push_ok(work, "topic"))
    check("its upstream is set", git(work, "rev-parse", "--abbrev-ref", "topic@{upstream}") == "origin/topic")

    # main moves on; the branch is rebased onto it and pushed again
    git(work, "checkout", "-q", "main")
    commit(work, "c", "1")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "topic")
    git(work, "rebase", "-q", "main")
    rebased = git(work, "rev-parse", "HEAD")
    check("a rebased branch replaces its earlier push", push_ok(work, "topic")
          and git(origin, "rev-parse", "topic") == rebased)

    # someone else pushes to the branch; this checkout has not fetched it
    subprocess.run(["git", "clone", "-q", "-b", "topic", origin, other], check=True, capture_output=True)
    theirs = commit(other, "d", "theirs")
    git(other, "push", "-q", "origin", "topic")
    git(work, "commit", "-q", "--amend", "-m", "b: amended")
    check("a push over someone else's commit is refused", not push_ok(work, "topic")
          and git(origin, "rev-parse", "topic") == theirs)

print(f"{bad} failure(s)")
sys.exit(1 if bad else 0)
