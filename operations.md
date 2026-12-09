# Operations

## Runbooks

- **Every operation on production is a runbook**: an alert's response, a
  job run by hand, a rollback, a rotation, a data repair, an upgrade.
  - Work that adds or changes an operation writes or updates its runbook
    in the same change.
  - A procedure written elsewhere becomes a runbook the next time it is
    used.
- **One file each, in `docs/runbooks/` of the repository whose things it
  operates.**
  - The app's repository has the app's runbooks: jobs, data, releases.
  - The infrastructure repository has the platform's: the cluster, the
    CDN, tokens and certificates, budgets.
  - One-time setup goes in the infrastructure repository's
    `docs/manual-setup.md`.
- **Steps are commands or scripts, not descriptions.**
  - A step run more than once becomes a script, in `ops/`. Measurement
    tools stay apart, in `research/`.
  - A script that changes anything reads first and acts only with
    `--apply`; otherwise it prints what it would do.
  - It is safe to run twice.
  - It takes credentials from the environment (gcloud, kubectl).
  - Its header says what it reads and writes.
- **Every alert links its runbook** in its notification. Don't add an
  alert without one.
- **The template**:
  - **When**: the alert or situation that calls for it.
  - **Impact**: what visitors see meanwhile.
  - **Check**: read-only commands first.
  - **Fix**: the changes, each a command or script.
  - **Verify**: how to see it worked.
  - **Related**: where the reasons are written down.

## Republishes

- **Grouped, not one per fix.** A version run, a production job run by
  hand out of schedule, or any other republish of published data covers
  several fixes at once.
- **A fix that needs one** is built and measured in a pull request left
  open until the owner calls a grouped run. The scheduled job then runs
  on its schedule; a manual run is the owner's choice, never the default.

## Expected events

- **Something expected at a time** (a job's run, a post, a certificate's
  renewal) is verified by the project's scheduled checks: a script run by
  a timer on the workstation, costing no tokens when all is well.
- **Never a session's reminder.** `CronCreate` and `/loop` live only in a
  running session and are lost with it; a one-shot reminder set for a
  time has never fired.
- **Cloud scheduled tasks** only for work that needs nothing from the
  workstation, such as research.

## Secrets

- **No secret in Terraform state or in a repository**: no HMAC key,
  generated password, secret version with a value, certificate or access
  token as a Terraform resource.
- **The pattern**:
  - Terraform creates empty Secret Manager entries and their access.
  - The value is added by hand (`gcloud secrets versions add`).
  - Pods get it through External Secrets with Workload Identity.
  - Providers authenticate from the environment.
- **Check every proposed resource for a secret attribute** before
  suggesting it.

## Changing infrastructure

- **Offer the route that keeps the code first.** When an option means
  rewriting a working component for a platform move, first offer the
  configuration change, naming exactly what changes. For example, Cloud
  Storage through its S3 API with a hand-made HMAC key, instead of a new
  storage client.
- **Offer a rewrite only as an explicit alternative**, with its gain.
- **Production is read-only for a session** unless the owner says
  otherwise. Ask first before an `exec` into a production pod, a deploy,
  or anything that costs money.

## Runtime upgrades

- **Upgrade runtimes (Python, Node) and base images on purpose**, never in
  a dependency batch.
- **When**: evaluated once a year, and at the latest 12 months before the
  running version's end of life.
- **How**: on its own branch, with the images built and the outputs shown
  identical under the old and new runtime, as for an engine change.
- **A library that needs a newer runtime waits for it.** Dependabot's
  config holds it back, with a comment saying why.
- **Each project keeps its runtimes' dates** and its upgrade runbook.
