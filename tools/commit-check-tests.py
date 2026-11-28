#!/usr/bin/env python3
"""tools/commit-check-tests.py: one case per block message of
tools/commit-check.py, fed to it as the hook's JSON on stdin, in a
throwaway git repository under a temporary directory (nothing of the
checkout is touched). Each case stages what it needs, runs the check as
Claude Code does and asserts the exit code (2 = blocked, 0 = passes) and
that the message holds a fix instruction and a pointer ("git.md",
"fmt", ...). Cases whose tool isn't installed (terraform, gitleaks) are
reported as skipped. The role-rules case runs in a copy of this
repository's `tools/` and `roles/`. Exit 1 when a case fails.

Usage: python3 tools/commit-check-tests.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "commit-check.py")
# A made-up token shaped like a GitHub personal access token, for the scan.
FAKE_TOKEN = "ghp_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zAb"


def run(repo: str, command: str) -> tuple[int, str]:
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": repo})
    out = subprocess.run([sys.executable, CHECK], input=event, capture_output=True, text=True)
    return out.returncode, out.stderr


def make_repo(tmp: str, name: str) -> str:
    repo = os.path.join(tmp, name)
    os.makedirs(repo)
    subprocess.run(["git", "-C", repo, "init", "-q"], check=True)
    subprocess.run(["git", "-C", repo, "config", "user.email", "t@example.invalid"], check=True)
    subprocess.run(["git", "-C", repo, "config", "user.name", "t"], check=True)
    return repo


def stage(repo: str, path: str, text: str) -> None:
    full = os.path.join(repo, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as fh:
        fh.write(text)
    subprocess.run(["git", "-C", repo, "add", path], check=True)


def main() -> int:
    tmp = tempfile.mkdtemp()
    failed = 0
    results = []

    def case(name, command, want, needles=(), setup=None, needs=None):
        nonlocal failed
        if needs and not (shutil.which(needs) or os.access(os.path.expanduser(f"~/.local/bin/{needs}"), os.X_OK)):
            results.append(f"skip  {name} ({needs} not installed)")
            return
        repo = make_repo(tmp, f"r{len(results)}")
        if setup:
            setup(repo)
        code, err = run(repo, command)
        ok = code == want and all(n in err for n in needles)
        failed += not ok
        results.append(f"{'ok  ' if ok else 'FAIL'}  {name} (exit {code})" + ("" if ok else f"\n{err}"))

    good = 'git commit -m "web: draw win-rate noise as a band"'
    case("good subject, nothing staged passes", good, 0)
    case("not a git commit passes", "ls -la", 0)
    case("subject without area", 'git commit -m "fixed things"', 2, ["area: what changed", "git.md, Commits"])
    case("subject too long", 'git commit -m "web: ' + "x" * 80 + '"', 2, ["limit is 72", "move the detail into the body"])
    case("shell script fails", good, 2, ["fix what it reports", "git add"],
         lambda r: stage(r, "a.sh", "#!/bin/bash\nif then\n"))
    case("pyflakes finds an unused import", good, 2, ["pyflakes", "git add"],
         lambda r: stage(r, "a.py", "import os\n"))
    case("pyflakes missing is said plainly", good, 2, ["isn't installed"],
         lambda r: (stage(r, "a.py", "print(1)\n"), os.makedirs(os.path.join(r, ".venv/bin")),
                    open(os.path.join(r, ".venv/bin/python"), "w").write("#!/bin/sh\necho 'No module named pyflakes' >&2; exit 1\n"),
                    os.chmod(os.path.join(r, ".venv/bin/python"), 0o755)))
    case("clean python passes", good, 0, (), lambda r: stage(r, "a.py", "print(1)\n"))
    case("history in a comment is blocked", good, 2, ["No history in code", "a.py"],
         lambda r: stage(r, "a.py", "# verified this session\nprint(1)\n"))
    case("history-ok line passes", good, 0, (), lambda r: stage(r, "a.py", "# the user asked  history-ok\nprint(1)\n"))
    case("used-to only warns", good, 0, ["may be history"], lambda r: stage(r, "a.py", "# used to crash\nprint(1)\n"))
    case("JSON invalid", good, 2, ["not valid JSON", "jq empty"],
         lambda r: stage(r, "a.json", "{bad"))
    case("terraform unformatted", good, 2, ["terraform fmt", "git add"],
         lambda r: stage(r, "a.tf", 'variable   "x"   {}\n'), needs="terraform")
    case("secret staged", good, 2, ["Secret Manager", "tell the owner"],
         lambda r: stage(r, "a.txt", f"token = {FAKE_TOKEN}\n"), needs="gitleaks")

    def roles(repo):
        shutil.copytree(os.path.join(HERE), os.path.join(repo, "tools"), ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(os.path.join(HERE, "..", "roles"), os.path.join(repo, "roles"))
        subprocess.run(["git", "-C", repo, "add", "-A"], check=True)
        # Break a rule: an empty role file makes the expected cases differ.
        target = next(os.path.join(repo, "roles", f) for f in sorted(os.listdir(os.path.join(repo, "roles"))) if f.endswith(".json") and f != "tests.json")
        with open(target, "w") as fh:
            fh.write("{}\n")
        subprocess.run(["git", "-C", repo, "add", "-A"], check=True)
    case("role rules differ from the cases", good, 2, ["role-tests.py", "same commit"], roles)

    print("\n".join(results))
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
