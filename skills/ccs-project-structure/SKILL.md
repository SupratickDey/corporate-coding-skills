---
name: ccs-project-structure
description: Repository and directory layout - standard files, layered and hexagonal structure, package by feature, monorepos, per-stack layouts. Use when creating or reorganising a repo.
---

# Project and Directory Structure

A newcomer should find the entry point, the business logic, the tests and the run instructions within five minutes. Structure communicates architecture.

## When to use

- Creating a repository or service, or adding a top-level module or package.
- Reviewing layout, dependency direction, standard files (README, CODEOWNERS, lockfiles) or a monorepo split.

## Principles

1. **Package by feature (domain), not by technical layer.** `orders/`, `billing/`, `customers/` beat `controllers/`, `models/`, `services/` at the top level. Inside a feature, layers are fine.
2. **Dependencies point inward** (hexagonal / clean architecture): domain has no dependencies on frameworks, databases or HTTP; application/services orchestrate domain and ports; adapters implement ports (DB, HTTP clients, queues); entry points (HTTP handlers, CLI, consumers) call application services.
3. **Public vs internal**: make internal code non-importable where the language supports it (`internal/` in Go, `pub(crate)` in Rust, `internal` in C#/Kotlin, unexported modules).
4. **Tests near code or in a mirrored tree**, following the language convention.
5. **Config, scripts and docs in predictable places.**
6. **No dumping grounds**: `utils`, `helpers`, `common`, `misc` grow without bound. Name modules for what they do.

## Standard files in every repository

```
README.md               what, why, quick start, config, ownership
CHANGELOG.md            user-visible changes
CONTRIBUTING.md         how to develop, test, review
CODEOWNERS              review ownership
SECURITY.md             vulnerability reporting
LICENSE or NOTICE       licensing or internal-use notice
.gitignore
.gitattributes          line endings (`* text=auto eol=lf`), lockfiles marked generated
.dockerignore           keeps .git, .env and build output out of image build contexts
.editorconfig
.pre-commit-config.yaml
Makefile or Taskfile.yml    standard targets: setup, lint, test, build, run
.env.example            documented placeholders, never real values
docs/                   adr/, runbook.md, architecture diagrams
.github/ or .gitlab/ or Jenkinsfile   CI definitions, PR templates
.github/dependabot.yml or renovate.json   automated dependency and base-image updates
AGENTS.md, CLAUDE.md, GEMINI.md       agent instructions (see this repo's templates)
```

Lockfiles (`uv.lock`, `go.sum`, `pnpm-lock.yaml`, `Cargo.lock`, `package-lock.json`) are committed for applications and for CI reproducibility; libraries commit them too but do not publish them. `CODEOWNERS` covers every top-level path, including `.github/` and `infra/`.

Standard Make targets so every repo feels the same: `make setup`, `make lint`, `make fmt`, `make test`, `make test-integration`, `make build`, `make run`, `make clean`.

## Hexagonal layout (language-neutral)

```
<feature>/
  domain/        entities, value objects, domain services, domain errors (pure)
  application/   use cases, ports (interfaces for repositories, gateways, clock)
  adapters/
    inbound/     http handlers, grpc servers, consumers, cli
    outbound/    repositories (sql), http clients, publishers
  <feature>_test or tests/
```

For small services, collapse to `domain`, `service`, `store`, `http` files in one package; keep the dependency direction.

## Reference layouts

### Python (service)
```
pyproject.toml  uv.lock  Makefile  Dockerfile
src/billing/
  __init__.py  py.typed  main.py  config.py
  invoices/  domain.py  service.py  repository.py  api.py  schemas.py
  payments/
  platform/  db.py  logging.py  http_client.py
tests/
  unit/invoices/test_service.py
  integration/test_repository.py
  conftest.py
migrations/   (alembic)
```

### Go (service)
```
go.mod  go.sum  Makefile  Dockerfile
cmd/api/main.go  cmd/worker/main.go
internal/
  invoice/  invoice.go  service.go  postgres.go  http.go  invoice_test.go
  platform/  config/  logging/  database/  httpserver/
migrations/
api/openapi.yaml
```

### TypeScript (Node service)
```
package.json  pnpm-lock.yaml  tsconfig.json  eslint.config.js
src/
  main.ts  config.ts
  modules/invoices/  invoice.routes.ts  invoice.service.ts  invoice.repository.ts  invoice.schemas.ts  invoice.service.test.ts
  platform/  db.ts  logger.ts  http.ts
test/integration/
```

### React / Next.js
```
src/
  app/                 routes, layouts (Next.js App Router)
  features/checkout/   components/  hooks/  api.ts  schemas.ts
  components/ui/       design-system primitives
  lib/                 api client, utils with specific names
  styles/
public/
e2e/                   Playwright tests
```

### Java / Kotlin (Spring Boot, Gradle)
```
settings.gradle.kts  build.gradle.kts  gradle/libs.versions.toml
src/main/java/com/example/billing/
  BillingApplication.java
  invoice/  Invoice.java  InvoiceService.java  InvoiceRepository.java  InvoiceController.java  dto/
  payment/
  config/
src/main/resources/  application.yml  db/migration/V1__init.sql
src/test/java/com/example/billing/invoice/InvoiceServiceTest.java
src/integrationTest/java/...
```

### C# / .NET
```
Billing.sln  Directory.Build.props  Directory.Packages.props  .editorconfig
src/
  Billing.Api/             endpoints, Program.cs
  Billing.Application/     use cases, interfaces
  Billing.Domain/          entities, value objects
  Billing.Infrastructure/  EF Core, external clients
tests/
  Billing.UnitTests/
  Billing.IntegrationTests/
```

### Rust
```
Cargo.toml (workspace)  Cargo.lock  rust-toolchain.toml
crates/
  billing-core/   src/lib.rs  src/invoice.rs
  billing-api/    src/main.rs
tests/            integration tests
benches/
```

### Data / dbt
```
dbt_project.yml  packages.yml  profiles.yml.example
models/
  staging/<source>/  _<source>__sources.yml  _<source>__models.yml  stg_<source>__<entity>.sql
  intermediate/<domain>/
  marts/<domain>/    fct_*.sql  dim_*.sql  _<domain>__models.yml
macros/  seeds/  snapshots/  tests/  analyses/
```
(Dataform equivalent: `definitions/sources`, `definitions/staging`, `definitions/marts`, `includes/`.)

### Terraform
```
modules/
  network/  main.tf  variables.tf  outputs.tf  versions.tf  README.md
  gke-cluster/
environments/
  dev/   main.tf  backend.tf  terraform.tfvars
  staging/
  prod/
```

### Helm chart
```
charts/billing-api/
  Chart.yaml  values.yaml  values.schema.json
  templates/  deployment.yaml  service.yaml  hpa.yaml  pdb.yaml  _helpers.tpl  NOTES.txt
```

### Mobile (Flutter / native)
```
lib/ (Flutter)  features/<feature>/{data,domain,presentation}/  core/  main.dart
App/ (iOS) Features/<Feature>/  Core/  Resources/
app/src/main/java/... (Android) feature/<feature>/{data,domain,ui}
```

## Monorepo vs polyrepo

| | Monorepo | Polyrepo |
| --- | --- | --- |
| Good for | Shared libraries, atomic cross-service changes, consistent tooling | Independent teams and lifecycles, strict access separation |
| Needs | Build tooling with affected-only builds (Nx, Turborepo, Bazel, Pants, Gradle composite, Go workspaces), CODEOWNERS per path | Versioned shared libraries, template repos, dependency update automation |
| Risks | Slow CI without caching; coupling | Drift, duplicated tooling, painful cross-repo changes |

Monorepo layout:
```
apps/      deployable services and front ends
packages/  shared libraries (or libs/)
infra/     terraform, helm
tools/     scripts, generators
docs/
```

## Review checklist

- [ ] Top-level layout organised by feature; layers inside features.
- [ ] Domain code free of framework and I/O imports.
- [ ] Standard repository files present; Make targets standard.
- [ ] Tests placed per language convention; integration tests separable.
- [ ] No `utils`/`common` dumping grounds; names describe purpose.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Controllers, models, services folders are standard." | They scatter every feature across the tree. Package by feature. |
| "We will restructure when it grows." | Restructuring a large codebase is costly. Start with the right shape; it costs nothing on day one. |
| "A `common` package avoids duplication." | It becomes a coupling magnet. Extract specific, well-named libraries. |
