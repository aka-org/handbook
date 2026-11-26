# The repositories

What `~/repos` on the workstation holds: one main checkout per repository,
on `main` (git.md), and beside each the worktrees of the sessions working
on it (`../<repo>-<name>`, sessions.md), which come and go with their
branches and are not listed here.

| Repository | What it is | Project | GitHub | State |
|---|---|---|---|---|
| `pokechamps` | the site (VGC Rival): engine, API, web, the sync/teams/reports jobs, its Helm chart | pokechamps | aka-org, private | active |
| `handbook` | how work is done in every repository: this page, the rules every session loads, the sessions' tools | all | aka-org, private | active |
| `gcp-infra` | Google Cloud infrastructure as Terraform, `<project>/<environment>/<stage>/`; the shared GitHub workflows and `tools/ghpr` | all (pokechamps today) | aka-org, public | active |
| `terraform-google-project` | Terraform module: a Google Cloud project with its service accounts, buckets, APIs and GitHub Actions identity | all | aka-org, public | active (used by gcp-infra) |
| `terraform-google-network` | Terraform module: a VPC, its subnets, firewall rules and Cloud NAT | all | aka-org, public | active (used by gcp-infra) |
| `terraform-google-gke` | Terraform module: a GKE cluster (Autopilot or Standard) | all | aka-org, public | active (used by gcp-infra) |
| `terraform-google-compute` | Terraform module: Compute Engine VMs and their service accounts | all | aka-org, public | kept, not used by any stage |

A repository that isn't active any more moves to `~/repos-archive/` on
the workstation (out of `~/repos`, where sessions and tools look); one
that was only a local experiment goes there too, or is deleted when it
holds nothing of its own. Removing a repository from this page is part of
archiving it.

## Adding one

A new repository's settings and first steps are gcp-infra's
`docs/manual-setup.md`; once it exists, it gets a row here. A project with
parallel sessions keeps a `notes/` directory in its main checkout for the
launcher ([sessions-driver.md](sessions-driver.md)).
