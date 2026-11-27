# Operations

## Runbooks

An operation on production (an alert's response, a job run by hand, a
rollback, a rotation, a data repair, an upgrade) is a runbook. When work
adds or changes an operation, its runbook is written or updated in the
same change; when an existing procedure written elsewhere is next used, it
is turned into one.

- **One file each**, in `docs/runbooks/` of the repository whose things it
  operates: the app's (jobs, data, releases) in the app's repository; the
  platform's (the cluster, the CDN, tokens and certificates, budgets) in
  the infrastructure repository. One-time setup stays in the
  infrastructure repository's `docs/manual-setup.md`.
- **Steps are commands or scripts, not descriptions.** A step run more than
  once becomes a script; a script that changes anything reads first and
  acts only with `--apply` (or prints what it would do otherwise), is safe
  to run twice, takes its credentials from the environment (gcloud,
  kubectl) and says in its header what it reads and writes. Operational
  scripts go in `ops/`; measurement tools stay apart (`research/`).
- **Every alert links its runbook** (its notification carries the link);
  an alert without one isn't added.
- **One template**:
  - **When** -- the alert or situation that calls for it.
  - **Impact** -- what visitors see meanwhile.
  - **Check** -- read-only commands first.
  - **Fix** -- the changes, each a command or script.
  - **Verify** -- how to see it worked.
  - **Related** -- where the reasons are written down.

## Expected events

Anything expected at a time -- a job's run, a post, a certificate's
renewal -- is verified by the project's scheduled checks (a script run by
a timer on the workstation, costing no tokens when all is well), never by
a session's reminder: `CronCreate` and `/loop` live only in a running
session and are lost with it (a one-shot reminder set for a time never
fired). Cloud scheduled tasks are only for work that needs nothing from
the workstation (research).

## Secrets

No secret ends up in Terraform state or in a repository: no HMAC key,
generated password, secret version with a value, certificate or access
token as a Terraform resource. Terraform creates empty Secret Manager
entries and their access; the value is added by hand (`gcloud secrets
versions add`); pods get it through External Secrets with Workload
Identity; providers authenticate from the environment. Check every
proposed resource for a secret attribute before suggesting it.

## Changing infrastructure

When an option implies rewriting a working component for a platform move,
offer first the route that keeps the code and changes configuration (for
example Cloud Storage through its S3 API with a hand-made HMAC key, rather
than a new storage client), naming exactly what changes; a rewrite is
offered only as an explicit alternative, with its gain.

Production is read-only for a session unless the owner says otherwise; an
`exec` into a production pod, a deploy, or anything that costs money is
asked first.

## Runtime upgrades

The runtimes the images run (Python, Node) and their base images are
upgraded on purpose, never by a dependency batch: evaluated once a year,
and at the latest 12 months before the running version's end of life. An
upgrade is its own piece of work on a branch, with the images built and the
outputs shown identical under the old and new runtime, as for an engine
change. A library whose new version needs a newer runtime waits for it
(Dependabot's config holds it back, with a comment saying why). Each
project keeps its runtimes' dates and its upgrade runbook.
