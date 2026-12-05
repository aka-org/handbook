# Status: <name>
<!-- When the session ends: this title ends in "-- closed" and Updated says why. -->

Brief: next_agent_brief_<name>.md · worktree: <path> · branch: <name>
Updated: <date time zone>   <!-- local time from `date '+%F %R %Z'`, never typed; a hook checks it on every edit; `tools/state.sh status -m NOTE` stamps it (sessions.md, "The status file") -->

Waits on: <nothing | the owner | a job, CI, a build or a deploy: written by tools/wait.sh | the merge of <repo> #<n> (<its wait.sh command>) | #<n> handed to ops>   <!-- the driver's tick flags `a job ...` when the session has no background watch running; an open pull request of yours is named here at a restart or a close, which lets the stop guard (tools/pr-guard.py) pass (sessions.md, "Who owns a pull request") -->

## Done
- <what, with the commit and the checks that passed on it; at a unit's end: `ctx <k>k at the end` (tools/usage.sh), which sizes the next brief's units>

## Usage
<!-- At each stop: `~/repos/handbook/tools/state.sh status --usage` (both lines below), or by hand `~/repos/handbook/tools/usage.sh --tokens --project ~/repos/<repo> <name>` (a directory: a bare repository name prints zeros) -- fresh input, cache-write, cache-read, output, turns; and the same with `--flow --line` -->
- <date time zone>: <the line it printed>

## Waiting on the user
- <question, with the file to read>

## Next
- ...

## PRs
- #<n> <title> -- <open / merged / deployed>
