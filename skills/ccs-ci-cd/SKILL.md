---
name: ccs-ci-cd
description: CI/CD standard - pipeline gates, build once and promote, OIDC secrets, pinned actions, SBOM, deployment strategies. Use when building or changing pipelines or deployments.
---

# CI/CD

The pipeline is the only path to production. It must be fast, deterministic, secure and the same for every change.

## When to use

- Creating or changing CI workflows or deployment pipelines.
- Adding quality gates, security scans, release automation.
- Designing deployment and rollback strategy.
- Fixing slow, flaky or insecure pipelines.

## Principles

1. **Everything through the pipeline.** No manual builds, no deploys from laptops, no hotfixes by SSH.
2. **Pipeline as code**, versioned with the application, reviewed like code.
3. **Build once, promote everywhere.** The same immutable artifact (image digest, package version) moves from dev to staging to prod. Never rebuild per environment; configuration differs, artifacts do not.
4. **Fast feedback.** PR pipelines finish in under 10 minutes. Run cheap checks first and in parallel.
5. **Reproducible.** Pinned toolchains, lockfiles, hermetic builds where possible.
6. **Secure by default.** Least-privilege credentials, no long-lived secrets, pinned third-party steps.

## Standard stages

| Stage | Runs on | Contents | Gate |
| --- | --- | --- | --- |
| 1. Validate | Every push/PR | Format check, lint, type check, secret scan, commit message lint | Must pass |
| 2. Test | Every push/PR | Unit tests with coverage, then integration tests (containers) | Must pass; coverage on changed code at least 80% |
| 3. Security | Every PR | SAST (Semgrep, CodeQL, language linters), SCA (dependency audit, OSV), IaC scan (Checkov, Trivy config (successor to tfsec), KICS), container scan | No new critical/high findings without approved exception |
| 4. Build | Every PR and main | Build artifact/image, generate SBOM, sign | Must pass |
| 5. Deploy to dev/preview | main (and optionally PR previews) | Deploy, smoke tests | Must pass |
| 6. Deploy to staging | main or release tag | Deploy, E2E tests, DAST, performance smoke | Must pass |
| 7. Deploy to production | Release tag or approved promotion | Progressive rollout with automatic health checks | Approval per change policy; automated rollback on SLO breach |

## Pipeline rules

- Pin every third-party action, orb, plugin and base image to a full commit SHA or digest, not a mutable tag.
- Use OIDC workload identity federation from the CI system to the cloud (GitHub Actions to GCP/AWS/Azure) instead of storing cloud keys as secrets.
- Secrets come from the CI secret store or a vault, are masked in logs, scoped to the environments that need them, and never exposed to pipelines triggered from forks.
- Default token permissions read-only (`permissions: contents: read` at workflow level); grant write per job only where required, and `id-token: write` only on jobs that mint an OIDC token (cloud role assumption, keyless cosign signing, `actions/attest`).
- Treat workflow inputs as hostile. Never interpolate `${{ github.event.* }}` (PR titles, branch names, issue text) into `run:` scripts; pass them through `env:` and quote the shell variable. Do not check out or run fork code in `pull_request_target` or `workflow_run` jobs that hold secrets or write tokens. Set `persist-credentials: false` on `actions/checkout` unless the job pushes. Lint workflows with `actionlint` and `zizmor` in the Validate stage.
- Keep SHA pins current with Dependabot or Renovate (they update the SHA and the version comment together); enforce SHA pinning with the repository or organization allowed-actions policy where available.
- Protect production environments with required reviewers and branch/tag restrictions.
- Cache dependencies keyed on lockfile hashes; never cache secrets or build outputs that should be fresh.
- Use concurrency groups to cancel superseded runs on the same branch.
- Fail on warnings for linters and compilers in CI, even if local runs allow them.
- Keep pipeline logic in scripts or Make targets callable locally (`make lint test build`) so CI and developers run the same commands.
- Quarantine flaky tests (see `ccs-test-driven-development`); never add blanket retries to the whole test job.
- Store test reports (JUnit XML), coverage and scan results as artifacts.

## Supply chain (SLSA)

- Generate an SBOM (Syft, CycloneDX plugins) for every artifact.
- Sign artifacts and images (Sigstore cosign, keyless with OIDC) and verify signatures at deploy time (admission controller such as Kyverno or Binary Authorization).
- Produce build provenance (SLSA Build level 2 or higher: GitHub artifact attestations via `actions/attest` (build provenance by default; `actions/attest-build-provenance` is now a wrapper kept for existing users), slsa-github-generator, Tekton Chains) and verify it before deploy (`gh attestation verify`, `cosign verify-attestation`).
- Use trusted, minimal base images and rebuild regularly to pick up patches.

## Deployment strategies

| Strategy | How | Use when |
| --- | --- | --- |
| Rolling | Replace instances gradually | Default for stateless services with backward-compatible changes |
| Blue-green | Deploy new stack, switch traffic, keep old for rollback | Need instant rollback; can afford double capacity briefly |
| Canary | Send a small percentage of traffic (1%, 5%, 25%, 100%) to the new version with automated analysis | High-traffic, high-risk services; Argo Rollouts, Flagger, Cloud Deploy, AWS CodeDeploy or ECS blue/green, Istio or Linkerd traffic splitting |
| Feature flags | Deploy dark, release by flag | Decouple deploy from release; gradual exposure per segment |

Automated rollback: if error rate, latency or SLO burn breaches thresholds during rollout, roll back automatically and alert.

## Database migrations in pipelines

- Migrations are versioned files (Flyway, Liquibase, Alembic, golang-migrate, Atlas, EF Core migrations, Prisma Migrate), applied by the pipeline, never by hand.
- Expand and contract: deploy schema changes that are compatible with both the old and new application version first; remove old structures in a later release.
- Long-running data migrations run as separate, resumable, batched jobs, not inside the deploy step.
- Every migration has a tested rollback or a documented forward-fix plan.
- See `ccs-database-design` for details.

## Change management

- Standard changes (routine, low-risk, fully automated with tests and rollback): pre-approved; the merged PR plus pipeline run is the change record.
- Normal changes (schema changes on shared data, infrastructure changes, new external integrations): require an approval in the deployment pipeline from a second engineer or change approver, with risk and rollback documented in the PR.
- Emergency changes: allowed with post-hoc review within one working day.
- The audit trail (who approved, what was deployed, when, from which commit) comes from the pipeline and must be retained.
- Track the five DORA metrics: change lead time, deployment frequency, failed deployment recovery time, change fail rate and deployment rework rate (unplanned deployments caused by an incident).

## Examples

### GitHub Actions (PR validation)

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}   # cancel superseded PR runs only; main runs are not interrupted (a newer pending run still replaces an older pending one)
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@<full-commit-sha> # v7
        with:
          persist-credentials: false
      - uses: actions/setup-python@<full-commit-sha> # v7
        with:
          python-version: "3.14"
          cache: pip
      - run: pip install -r requirements-dev.txt
      - run: make lint
      - run: make test
      - uses: actions/upload-artifact@<full-commit-sha> # v7
        if: always()
        with:
          name: test-results
          path: reports/
```

### Jenkins (declarative)

```groovy
pipeline {
  agent { label 'linux' }
  options { timeout(time: 30, unit: 'MINUTES'); disableConcurrentBuilds(abortPrevious: true) }
  stages {
    stage('Validate') { steps { sh 'make lint' } }
    stage('Test')     { steps { sh 'make test' } post { always { junit 'reports/junit.xml' } } }
    stage('Security') { steps { sh 'make scan' } }
    stage('Build')    { when { branch 'main' } steps { sh 'make image && make sbom && make sign' } }
    stage('Deploy staging') { when { branch 'main' } steps { sh 'make deploy ENV=staging' } }
    stage('Deploy prod') {
      when { buildingTag() }
      steps { input message: 'Promote to production?', submitter: 'release-approvers'; sh 'make deploy ENV=prod' }
    }
  }
}
```

Jenkins specifics: use credentials binding (`withCredentials`), never echo secrets; run agents as ephemeral containers; keep shared libraries versioned and pinned (`@Library('shared@v1.2.0')`); restrict script approvals.

### GitLab CI

```yaml
stages: [validate, test, build, deploy]
default:
  image: python:3.14-slim@sha256:<digest>
validate:
  stage: validate
  script: [make lint]
test:
  stage: test
  script: [make test]
  artifacts:
    when: always              # keep reports from failing jobs too
    reports: { junit: reports/junit.xml }
deploy_prod:
  stage: deploy
  script: [make deploy ENV=prod]
  environment: { name: production }
  rules:
    - if: $CI_COMMIT_TAG
      when: manual
```

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "I will just deploy this hotfix manually." | Manual deploys skip tests, leave no audit trail and drift environments. Use the pipeline's expedited path. |
| "Pinning actions to SHAs is overkill." | Compromised action tags have leaked secrets from thousands of repos. Pin them. |
| "CI is slow, let us skip integration tests on PRs." | Then main breaks. Parallelize and cache instead. |
| "We rebuild for prod with prod settings." | Then you deploy an artifact you never tested. Build once, configure per environment. |

## Verification checklist

- [ ] Stages and gates match the standard; PR pipeline under 10 minutes.
- [ ] Third-party steps and images pinned; OIDC instead of static cloud keys.
- [ ] SBOM, signing and provenance for release artifacts.
- [ ] Same artifact promoted across environments.
- [ ] Progressive rollout with automated health checks and rollback.
- [ ] Migrations automated and backward compatible.
