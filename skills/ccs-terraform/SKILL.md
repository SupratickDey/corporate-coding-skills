---
name: ccs-terraform
description: Terraform and OpenTofu standard - modules, remote state, version pinning, plans in CI, policy, drift. Use when writing or reviewing infrastructure as code.
---

# Terraform and OpenTofu Standard

Infrastructure as code is production code with a larger blast radius. Keep it modular, pinned, reviewed through plans, and applied only by pipelines. Applies equally to OpenTofu.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Root modules pin a supported minor in `required_version` (for example `~> 1.17.0`, which allows only 1.17.x patches; Terraform 1.17 and 1.16 and OpenTofu 1.13 and 1.12 are supported in December 2026); reusable modules declare a floor (`>= 1.11` if they use write-only arguments, otherwise `>= 1.10`); `.terraform-version` or `.opentofu-version` for tfenv/tofuenv. Upgrade before the pinned minor leaves security support (Terraform supports the two newest minors) |
| Providers | Pinned with `~>` in `required_providers`; `.terraform.lock.hcl` committed (with hashes for all CI platforms: `terraform providers lock -platform=linux_amd64 -platform=darwin_arm64`) |
| Format | `terraform fmt -recursive -check` |
| Validate | `terraform validate` |
| Lint | TFLint with provider rulesets (google, aws, azurerm) |
| Security | Checkov, Trivy (config), or KICS; policy as code with OPA/Conftest or Sentinel |
| Docs | terraform-docs generating module READMEs |
| Tests | `terraform test` (native), Terratest for complex integration |
| Cost | Infracost in PRs for significant changes |

## Repository structure

```
modules/                      reusable, versioned modules
  network/
    main.tf  variables.tf  outputs.tf  versions.tf  README.md  examples/  tests/
  gke-cluster/
  cloud-sql/
live/ (or environments/)      root modules per environment and component
  prod/
    network/   main.tf  backend.tf  providers.tf  terraform.tfvars
    data/
    apps/
  staging/
  dev/
```

- Split root modules (state files) by environment and by component/lifecycle (network, data, platform, apps) to limit blast radius and plan time. Avoid one giant state.
- Environments differ only in variables, not in copied code. Use the same modules with different `tfvars` (or Terragrunt for DRY orchestration where adopted).
- Workspaces are acceptable for identical ephemeral environments, not as the main prod/staging separation.
- Shared modules live in their own repository or a `modules/` directory and are referenced by version tag (`source = "git::https://...//modules/network?ref=v1.4.0"` or a private registry).

## State

- Remote backend with locking and encryption: GCS bucket (versioning on), S3 with `use_lockfile = true` (native locking; DynamoDB locking is deprecated), Azure Storage with blob lease, or Terraform Cloud/HCP. Separate state per environment and component.
- State buckets are private, versioned, encrypted (CMEK where required), with access restricted to the CI identity and break-glass administrators.
- State contains secrets in plain text: treat it as sensitive data.
- Never edit state by hand. Use `terraform state mv`/`rm`/`import` only through reviewed procedures, or better, declarative `moved`, `import` and `removed` blocks in code.

## Style and naming

- `snake_case` for resource names, variables, outputs and locals; resource names describe purpose, not type (`google_storage_bucket.invoices`, not `google_storage_bucket.bucket`); use `this` for the single main resource in a module.
- Files: `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf` (terraform and provider requirements), `providers.tf` (root only), `locals.tf`, `data.tf` as needed.
- Cloud resource names follow the naming standard (see `ccs-naming-conventions`), built in `locals`.
- Mandatory labels/tags applied centrally: provider `default_labels`/`default_tags` plus module-level merges (`owner`, `team`, `environment`, `application`, `cost-center`, `data-classification`, `managed-by = "terraform"`).

## Variables and outputs

- Every variable has a `type`, a `description`, and `validation` blocks for constraints; defaults only when a sensible safe default exists.
- Use object types with `optional()` attributes for structured inputs.
- Mark secrets `sensitive = true`; prefer passing references (secret IDs) rather than secret values. `sensitive` only hides values in CLI output: they are still stored in state and plan files. Where the provider supports them, use ephemeral resources and write-only arguments (`*_wo`, Terraform 1.11+) so secrets never reach state; OpenTofu users additionally enable state and plan encryption.
- Outputs have descriptions; expose IDs and attributes consumers need, nothing more; sensitive outputs marked.

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment."
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging or prod."
  }
}

variable "buckets" {
  type = map(object({
    location       = string
    storage_class  = optional(string, "STANDARD")
    retention_days = optional(number)
  }))
  description = "Buckets to create, keyed by logical name."
}

resource "google_storage_bucket" "this" {
  for_each                    = var.buckets
  name                        = "${local.prefix}-${each.key}"
  location                    = each.value.location
  storage_class               = each.value.storage_class
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  versioning { enabled = true }

  dynamic "lifecycle_rule" {
    for_each = each.value.retention_days == null ? [] : [each.value.retention_days]
    content {
      condition { age = lifecycle_rule.value }
      action { type = "Delete" }
    }
  }

  labels = local.labels
}
```

## Patterns

- `for_each` over maps/sets with stable keys instead of `count` for collections (removing an item from a `count` list recreates everything after it). `count` only for conditional single resources (`count = var.enabled ? 1 : 0`).
- `locals` for computed names and repeated expressions; keep them readable.
- Data sources for looking up existing infrastructure owned elsewhere; or remote state outputs/explicit inputs for cross-stack dependencies (prefer explicit inputs or a parameter store to tight `terraform_remote_state` coupling).
- `lifecycle { prevent_destroy = true }` on critical stateful resources (databases, KMS keys, state buckets); `ignore_changes` only with a comment explaining the external owner.
- `moved` blocks for refactors so resources are not destroyed and recreated; `import` blocks to adopt existing resources.
- Avoid provisioners (`local-exec`, `remote-exec`); use cloud-init, configuration management, or proper resources.
- Keep modules focused (one concept) with sensible secure defaults; avoid modules that wrap a single resource without adding value.

## Security defaults

- Least-privilege IAM: specific roles bound to groups and service accounts; avoid primitive roles (`owner`, `editor`) and wildcard actions; prefer `google_*_iam_member` (additive) over authoritative `*_iam_policy`/`*_iam_binding` unless the module owns the full policy.
- Private by default: no public IPs on databases, public access prevention on buckets, private endpoints, restrictive firewall/security group rules (no `0.0.0.0/0` ingress except load balancers on 443).
- Encryption at rest with provider-managed or customer-managed keys; TLS enforced.
- Logging and audit enabled on resources that support it.
- Secrets: never in `.tf` or `.tfvars` files in git; reference secret manager entries; generate passwords with the ephemeral `random_password` resource (random provider 3.7+) passed to write-only arguments (`password_wo`) and to the secret manager, or let managed services generate credentials; a managed `random_password` resource keeps the value in state.
- Security scanners in CI must pass or have documented, expiring exceptions (`#checkov:skip=CKV_GCP_xx: reason`).

## Workflow and CI/CD

1. Developer runs `fmt`, `validate`, `tflint`, and a local `plan` against dev only.
2. Pull request pipeline: `fmt -check`, `validate`, `tflint`, Checkov/Trivy, `terraform test`, `plan` for each affected root module with the plan posted to the PR (and Infracost diff).
3. Plan with `terraform plan -input=false -lock-timeout=5m -out=tfplan`; the saved plan can contain secrets, so store it as a short-lived, access-controlled CI artifact. Reviewers read the plan, not just the code. Any unexpected `destroy` or `replace` blocks merge until explained.
4. Merge to main triggers `terraform apply tfplan` of the reviewed plan file (or a re-plan with an approval gate for production). Production applies require approval.
5. Only the CI identity (via OIDC workload identity federation) has permission to apply; humans have read-only access to production by default, with break-glass procedures.
6. Scheduled drift detection (`plan -detailed-exitcode -lock=false`; exit code 2 means changes, 1 means error) with alerts; drift is fixed in code, not by console edits.

## Testing

- `terraform test` with `.tftest.hcl` files: `plan`-mode tests for validation logic and defaults; `apply`-mode tests in a sandbox project/account for modules, with automatic cleanup.
- Use `mock_provider` and `command = plan` tests for fast unit tests without cloud credentials.
- Example configurations under `examples/` that are planned in CI.
- Use `check` blocks and `precondition`/`postcondition` for assertions about real infrastructure (certificate validity, endpoint health) that should warn or fail at plan time.
- Terratest (Go) for multi-module integration tests where needed.

## Review checklist

- [ ] `fmt`, `validate`, TFLint, Checkov/Trivy, tests pass; plan reviewed with no unexplained destroys.
- [ ] Versions pinned; lock file committed; modules referenced by tag.
- [ ] Remote, locked, encrypted state per environment and component.
- [ ] Variables typed, described and validated; secrets not in code or tfvars.
- [ ] `for_each` with stable keys; `moved`/`import` blocks for refactors; `prevent_destroy` on critical resources.
- [ ] Least-privilege IAM, private networking, encryption, labels/tags applied.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I will just fix it in the console." | Console changes create drift that the next apply reverts or fights. Change the code. |
| "Pinning versions is a hassle." | Unpinned providers change behaviour between runs and break production applies. Pin and upgrade deliberately. |
| "One state file is simpler." | It makes every plan slow and every mistake global. Split by environment and component. |
| "The plan is long, the code diff looks fine." | The plan is the truth. Read it, especially replacements and destroys. |
