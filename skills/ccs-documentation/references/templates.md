# Documentation Templates

Copy, fill in, and delete any section that genuinely does not apply.

## README.md

````markdown
# service-name

One paragraph: what this service does, for whom, and why it exists.

| | |
| --- | --- |
| Owner | team-name (#team-channel) |
| Status | Production / Beta / Deprecated |
| Runbook | docs/runbook.md |
| Dashboard | <link> |

## Quick start

Prerequisites: Go version from the `go` directive in `go.mod` (supported releases only: latest or latest minus one), Docker Engine 29+, make.

```bash
git clone <repo-url> && cd service-name
cp .env.example .env        # fill in local values; never commit .env
make deps
make run                    # http://localhost:8080
make test
```

## Configuration

| Variable | Description | Default | Required | Secret |
| --- | --- | --- | --- | --- |
| `DATABASE_URL` | Postgres connection string | none | yes | yes |
| `LOG_LEVEL` | `debug`, `info`, `warn`, `error` | `info` | no | no |
| `HTTP_PORT` | Port to listen on | `8080` | no | no |

## Architecture

```mermaid
flowchart LR
  client[Client] --> api[service-name API]
  api --> db[(Postgres)]
  api --> queue[[Pub/Sub topic: orders]]
```

Key decisions: see `docs/adr/`.

## Development

| Command | What it does |
| --- | --- |
| `make lint` | Formatter, linter, type checks |
| `make test` | Unit tests |
| `make test-integration` | Integration tests with containers |
| `make build` | Build the container image |

Project layout:

```
cmd/            entry points
internal/       application code (not importable by other modules)
migrations/     database migrations
docs/           ADRs, runbook
```

## Deployment

How and where it is deployed, environments, promotion process, feature flags.

## Support

How to get help, escalation path, SLOs.
````

## ADR (docs/adr/NNNN-title.md)

```markdown
# NNNN. Title in the form of a decision

- Status: Proposed | Accepted | Rejected | Deprecated | Superseded by NNNN
- Date: YYYY-MM-DD
- Decision-makers: names or roles
- Consulted / Informed: roles
- Work item: PROJ-123

## Context and problem statement

What is the situation and the problem? What constraints apply (scale, budget, compliance, team skills, deadlines)?

## Decision drivers

- Driver 1 (for example: p95 latency under 100 ms at 2k rps)
- Driver 2

## Considered options

### Option A: name
- Pros:
- Cons:

### Option B: name
- Pros:
- Cons:

## Decision outcome

We will use Option X because ...

### Consequences

- Positive:
- Negative and risks:
- Follow-up work:

### Confirmation

How we will check the decision is implemented and still holds (test, lint rule, fitness function, review date).
```

## Runbook (docs/runbook.md)

````markdown
# Runbook: service-name

## Overview
Purpose, owners, escalation contacts, SLOs.

## Dependencies
| Dependency | Purpose | If it fails |
| --- | --- | --- |
| Postgres | Primary store | Writes fail; reads from cache for 5 min |
| Payment provider | Captures | Orders queue for retry; alert fires after 10 min |

## Dashboards and queries
- Overview dashboard: <link>
- Error logs: `resource.labels.service="service-name" severity>=ERROR`

## Alerts

### AlertName
- Meaning:
- Likely causes:
- Diagnose:
  1. ...
- Mitigate:
  1. ...
- Escalate when:

## Procedures

### Deploy
### Roll back
```bash
kubectl -n prod rollout undo deployment/service-name
```
### Scale
### Rotate secrets
### Replay dead-letter messages
````

## Postmortem

```markdown
# Postmortem: short title

- Date of incident:
- Authors:
- Status: Draft | Reviewed | Actions complete
- Severity:

## Summary
Two or three sentences: what happened, impact, resolution.

## Impact
Users affected, duration, requests failed, data affected, revenue or SLA impact.

## Timeline (UTC)
| Time | Event |
| --- | --- |
| 08:02 | Deploy v1.14.2 started |
| 08:09 | Error rate alert fired |

## Root cause and contributing factors

## Detection

## What went well / poorly / where we got lucky

## Action items
| Action | Type (prevent, detect, mitigate) | Owner | Due | Work item |
| --- | --- | --- | --- | --- |
```

## Design doc (for larger changes, before an ADR)

```markdown
# Design: title

## Problem and goals
## Non-goals
## Background
## Proposed design
## Alternatives considered
## Security, privacy and compliance
## Observability and operations
## Rollout and migration
## Open questions
```
