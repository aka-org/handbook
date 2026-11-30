"""The commit check for every repository: run by Claude Code before every
Bash command a session runs (a PreToolUse hook of the user-level settings,
`claude/settings.json` in this repository, which names this script by its
full path), it acts only on a `git commit` and blocks it -- exit 2, the
reasons on stderr, which the session reads -- when the commit would break a rule a quick local check can see:

- the subject is not `area: what changed` (or `Release X.Y.Z`), or is
  longer than 72 characters (git.md, "Commits");
- a staged shell script (`*.sh`, or a file whose first line is a bash/sh
  shebang) fails `shellcheck` -- or `bash -n` when shellcheck isn't
  installed, which the message then says;
- a staged `*.py` file fails `pyflakes` (an unused import, an undefined
  name), run on its staged content with the repository's own `.venv` python
  when it has one, else `python3`;
- a staged `*.json` file is not valid JSON (`jq empty`);
- a staged `*.tf` / `*.tfvars` file is not formatted (`terraform fmt
  -check`), when the repository has any;
- a staged file under `roles/`, or `tools/roles.py` / `tools/role-tests.py`,
  changes the rights the sessions get, and `tools/role-tests.py` (the
  expected allow / ask / deny of each case, against the generated role
  files) reports a case that differs. Only in a repository that has the
  script (the handbook);
- `gitleaks` finds a possible secret in the staged changes (skipped with a
  note when it isn't installed);
- an added line of code says "this session" or "the user/owner asked, said,
  confirmed, wanted, decided": history in a comment (writing.md, "No
  history in code"). Lines saying "used to <verb>" or "previously" only
  warn (stderr, the commit goes through): about half of them are not
  history. A line carrying `history-ok` is skipped; markdown and this
  script's own files are not read.

Staged content is what is checked (with `git commit -a`, the working tree's
for tracked files). Any other command passes untouched, after one JSON
parse. The checks run in the repository the commit runs in: the directory of
`git -C DIR`, else of the command's last `cd DIR` before `git commit`, else
the session's working directory. A tool that is missing and has no fallback
(jq, terraform) is reported and blocks, since a skipped check would pass what
it should catch.

The subject is read from the command's first `-m` (first line, or the first
line of a `"$(cat <<'EOF' ...)"` heredoc); a commit with `-F`, `--no-edit`,
an editor or a shell variable has no subject in the command, and that one
check is skipped.

Input (stdin): the hook's JSON, `tool_name`, `tool_input.command`, `cwd`.
Each block message says what is wrong, how to fix it and where the rule is
written. A repository's own checks (a project's `.claude/hooks/precommit.py`)
run beside this one and cover only what is that project's.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

SUBJECT = re.compile(r"^(Release \d+\.\d+\.\d+|[a-z0-9][a-z0-9/_.-]*(, ?[a-z0-9][a-z0-9/_.-]*)*: \S.*)$")
SUBJECT_MAX = 72
GIT_COMMIT = re.compile(r"\bgit((?:\s+-C\s+\S+|\s+-c\s+\S+)*)\s+commit(?![-\w])")


def repo_dir(command: str, cwd: str) -> str:
    """The directory the commit runs in (see the module docstring)."""
    m = GIT_COMMIT.search(command)
    c_dirs = re.findall(r"-C\s+(\S+)", m.group(1)) if m else []
    if c_dirs:
        d = c_dirs[-1]
    else:
        before = command[:m.start()] if m else command
        cds = re.findall(r"(?:^|[;&|(]\s*)cd\s+([^\s;&|)]+)", before)
        d = cds[-1] if cds else cwd
    d = os.path.expanduser(d.strip("'\""))
    return d if os.path.isabs(d) else os.path.normpath(os.path.join(cwd, d))


def subject(command: str) -> str | None:
    """The commit subject the command gives, or None when it gives none."""
    tail = command[GIT_COMMIT.search(command).end():]
    lex = shlex.shlex(tail, posix=True, punctuation_chars=";&|")
    lex.whitespace_split = True
    try:
        args = []
        for tok in lex:
            if tok in (";", "&&", "||", "|", "&"):
                break
            args.append(tok)
    except ValueError:
        return None
    if any(a in ("-F", "--file", "--no-edit", "-C", "--reuse-message") or a.startswith("--file=") for a in args):
        return None
    message = None
    for i, a in enumerate(args):
        if (a in ("-m", "--message") or re.fullmatch(r"-[a-zA-Z]*m", a)) and i + 1 < len(args):
            message = args[i + 1]
        elif a.startswith("--message="):
            message = a.split("=", 1)[1]
        elif re.fullmatch(r"-[a-zA-Z]*m.+", a):
            message = a.split("m", 1)[1]
        if message is not None:
            break
    if message is None:
        return None
    heredoc = re.match(r"\$\(cat\s*<<-?\s*['\"]?\w+['\"]?\s*\n", message)
    if heredoc:
        message = message[heredoc.end():]
    lines = [ln.strip() for ln in message.splitlines() if ln.strip()]
    if lines and re.match(r"\$\{?\w", lines[0]):
        return None     # a shell variable ("$msg"): its text isn't in the command
    return lines[0] if lines else ""


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True).stdout


def staged_files(repo: str, command: str) -> list[str]:
    """The paths the commit will hold: the index, plus tracked changes when
    the commit stages them itself (`-a` / `--all`)."""
    files = set(git(repo, "diff", "--cached", "--name-only", "--diff-filter=ACMRD").split())
    tail = command[GIT_COMMIT.search(command).end():]
    if re.search(r"(^|\s)(--all|-[a-zA-Z]*a[a-zA-Z]*)(\s|$)", tail):
        files |= set(git(repo, "diff", "--name-only", "--diff-filter=ACMRD").split())
    return sorted(files)


def staged_text(repo: str, f: str, all_staged: bool) -> str:
    if all_staged:
        return open(os.path.join(repo, f)).read()
    return git(repo, "show", f":{f}")


def is_shell(repo: str, f: str, text: str) -> bool:
    return f.endswith(".sh") or bool(re.match(r"#!\s*(/usr/bin/env\s+)?(/bin/)?(ba)?sh\b", text))


def check_shell(repo: str, files: list[str], all_staged: bool) -> str | None:
    problems = []
    have = shutil.which("shellcheck")
    noted = False
    for f in files:
        if not os.path.exists(os.path.join(repo, f)) or f.endswith((".json", ".md", ".py")):
            continue
        text = staged_text(repo, f, all_staged)
        if not is_shell(repo, f, text):
            continue
        if not have and not noted:
            print("commit check: shellcheck is not installed; staged scripts are only syntax-checked "
                  "with `bash -n` (install: `sudo apt install -y shellcheck`, workstation.md)", file=sys.stderr)
            noted = True
        cmd = ["shellcheck", "-x", "-"] if have else ["bash", "-n"]
        out = subprocess.run(cmd, input=text, capture_output=True, text=True, cwd=repo)
        if out.returncode:
            problems.append(f"{f}: {(out.stdout + out.stderr).strip()}")
    if problems:
        return (("shellcheck" if have else "bash -n (shellcheck is not installed)")
                + " failed on a staged script; fix what it reports, `git add` the file and commit again:\n"
                + "\n".join(problems))
    return None


def python_for(repo: str) -> str:
    """The repository's own virtualenv python (the main checkout's, from a
    worktree), where its pyflakes and packages are, else python3."""
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    for root in (repo, os.path.dirname(common)):
        p = os.path.join(root, ".venv", "bin", "python")
        if os.path.exists(p):
            return p
    return "python3"


def check_pyflakes(repo: str, files: list[str], all_staged: bool) -> str | None:
    py = [f for f in files if f.endswith(".py") and os.path.exists(os.path.join(repo, f))]
    if not py:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        for f in py:
            dest = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "w") as fh:
                fh.write(staged_text(repo, f, all_staged))
        python = python_for(repo)
        out = subprocess.run([python, "-m", "pyflakes", *py], cwd=tmp, capture_output=True, text=True)
    if out.returncode and "No module named pyflakes" in out.stderr:
        return (f"pyflakes isn't installed in {python}, so the staged Python files can't be checked; install it "
                "(`pip install pyflakes` in that environment) and commit again")
    if out.returncode:
        return ("pyflakes found problems in a staged Python file; fix them (an unused import, an undefined name), "
                "`git add` and commit again (measuring.md, Static checks):\n" + (out.stdout + out.stderr).strip())
    return None


HISTORY_BLOCK = re.compile(r"\b(this session|the (user|owner) (asked|said|confirmed|wanted|decided))\b", re.I)
HISTORY_WARN = re.compile(r"\bused to [a-z]|\bpreviously\b", re.I)
CODE_EXT = (".py", ".sh", ".js", ".ts", ".svelte", ".tf", ".tfvars", ".yaml", ".yml")


def added_code_lines(repo: str, all_staged: bool) -> list[tuple[str, str]]:
    """(file, text) of every line the commit adds to a code file."""
    diff = git(repo, "diff", *(["HEAD"] if all_staged else ["--cached"]), "-U0", "--diff-filter=ACMR")
    out, path = [], ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("+") and path.endswith(CODE_EXT) and "commit-check" not in path:
            out.append((path, line[1:]))
    return out


def check_history(repo: str, all_staged: bool) -> str | None:
    """Blocks "this session" / "the user asked" wording in added code lines;
    warns (stderr only) about "used to <verb>" and "previously"."""
    block, warn = [], []
    for path, text in added_code_lines(repo, all_staged):
        if "history-ok" in text:
            continue
        if HISTORY_BLOCK.search(text):
            block.append(f"{path}: {text.strip()[:120]}")
        elif HISTORY_WARN.search(text):
            warn.append(f"{path}: {text.strip()[:120]}")
    if warn:
        print("commit check: these added lines may be history, which comments don't carry "
              "(writing.md, \"No history in code\"); the commit goes through:\n  " + "\n  ".join(warn[:10]), file=sys.stderr)
    if block:
        return ("An added line names this session or what the user asked: history belongs in the commit message, "
                "not in code (writing.md, \"No history in code\"). Reword it as what and why, `git add` and commit "
                "again; add `history-ok` to a line that quotes the words on purpose:\n" + "\n".join(block[:10]))
    return None


def check_json(repo: str, files: list[str], all_staged: bool) -> str | None:
    js = [f for f in files if f.endswith(".json") and os.path.exists(os.path.join(repo, f))]
    if not js:
        return None
    if not shutil.which("jq"):
        return ("jq is not installed, so the staged JSON files can't be checked; install it "
                "(`sudo apt install jq`, workstation.md) and commit again")
    bad = []
    for f in js:
        out = subprocess.run(["jq", "empty"], input=staged_text(repo, f, all_staged), capture_output=True, text=True)
        if out.returncode:
            bad.append(f"{f}: {out.stderr.strip()}")
    return ("A staged JSON file is not valid JSON; fix the syntax (`jq empty FILE` shows where), "
            "`git add` it and commit again:\n" + "\n".join(bad)) if bad else None


def check_terraform(repo: str, files: list[str]) -> str | None:
    tf = [f for f in files if f.endswith((".tf", ".tfvars")) and os.path.exists(os.path.join(repo, f))]
    if not tf:
        return None
    if not shutil.which("terraform"):
        return ("terraform is not installed, so the staged .tf files can't be checked; install it "
                "(workstation.md) and commit again")
    out = subprocess.run(["terraform", "fmt", "-check", "-diff", *tf], cwd=repo, capture_output=True, text=True)
    if out.returncode:
        return (f"A staged Terraform file is not formatted; run `terraform fmt {' '.join(tf)}`, `git add` "
                "them and commit again:\n" + (out.stdout + out.stderr).strip()[:1500])
    return None


def check_secrets(repo: str, all_staged: bool) -> str | None:
    """gitleaks over the staged diff (`git diff HEAD` with `-a`), values
    redacted in its report. Skipped, with a note on stderr, when gitleaks
    isn't installed (PATH or ~/.local/bin; install steps in the handbook's
    workstation.md)."""
    exe = shutil.which("gitleaks") or next(
        (p for p in [os.path.expanduser("~/.local/bin/gitleaks")] if os.access(p, os.X_OK)), None)
    if not exe:
        print("commit check: gitleaks is not installed; secrets not scanned", file=sys.stderr)
        return None
    diff = git(repo, "diff", "HEAD" if all_staged else "--cached", "-U0", "--no-color")
    if not diff.strip():
        return None
    out = subprocess.run([exe, "stdin", "--no-banner", "--no-color", "--redact", "-v"], input=diff,
                         capture_output=True, text=True)
    if out.returncode:
        return ("gitleaks found a possible secret in the staged changes. Take the value out (an environment "
                "variable, or Secret Manager added by hand; operations.md, Secrets), restage and commit again; "
                "if it is a false positive, tell the owner instead of working around the check:\n"
                + (out.stdout + out.stderr).strip()[:2000])
    return None


ROLE_FILES = re.compile(r"^(roles/.*|tools/roles\.py|tools/role-tests\.py)$")


def check_roles(repo: str, files: list[str]) -> str | None:
    script = os.path.join(repo, "tools/role-tests.py")
    if not os.path.exists(script) or not any(ROLE_FILES.match(f) for f in files):
        return None
    # The staged files are the working tree's here: the test reads the tree.
    out = subprocess.run([sys.executable, script], capture_output=True, text=True, cwd=repo)
    if out.returncode:
        return ("The rights a role file or tools/roles.py gives differ from the cases in tools/role-tests.py. "
                "Run `python3 tools/role-tests.py` to see them: fix the rule if the case is right, or update the "
                "case in the same commit if the new rule is intended (sessions-driver.md, Rule tests):\n"
                + (out.stdout + out.stderr).strip()[:2500])
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    command = (event.get("tool_input") or {}).get("command") or ""
    if event.get("tool_name") != "Bash" or not GIT_COMMIT.search(command):
        return 0
    repo = repo_dir(command, event.get("cwd") or os.getcwd())
    if not git(repo, "rev-parse", "--git-dir").strip():
        return 0
    files = staged_files(repo, command)
    all_staged = bool(re.search(r"(^|\s)(--all|-[a-zA-Z]*a[a-zA-Z]*)(\s|$)", command[GIT_COMMIT.search(command).end():]))
    problems = []
    subj = subject(command)
    if subj is not None:
        if not SUBJECT.match(subj):
            problems.append(f"Subject {subj!r} is not `area: what changed` (or `Release X.Y.Z`). Rewrite it "
                            "like `web: draw win-rate noise as a band` and put the detail in the body (git.md, Commits).")
        elif len(subj) > SUBJECT_MAX:
            problems.append(f"Subject is {len(subj)} characters; the limit is {SUBJECT_MAX}. Shorten it to "
                            "`area: what changed` and move the detail into the body, wrapped at 72 (git.md, Commits).")
    for msg in (check_shell(repo, files, all_staged), check_pyflakes(repo, files, all_staged), check_history(repo, all_staged), check_json(repo, files, all_staged), check_terraform(repo, files), check_roles(repo, files),
                check_secrets(repo, all_staged)):
        if msg:
            problems.append(msg)
    if problems:
        print(f"Commit blocked by the handbook's commit check (in {repo}):\n- " + "\n- ".join(problems), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
