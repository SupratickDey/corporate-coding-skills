---
name: ccs-containers-kubernetes
description: Docker and Kubernetes standard - multi-stage non-root images, resources, probes, security context, Helm. Use for Dockerfiles, manifests or charts.
---

# Containers and Kubernetes

Containers should be small, immutable, unprivileged and boring. Kubernetes workloads should declare everything the scheduler and operators need to run them safely.

## When to use

- Writing or changing a `Dockerfile`, `.dockerignore` or `docker-compose.yaml`.
- Writing Kubernetes manifests, Helm charts, Kustomize overlays, Argo CD or Flux config.
- Reviewing workload security or reliability.

## Dockerfile rules

1. **Multi-stage builds**: build tools in a builder stage; the final stage contains only the runtime and the artifact.
2. **Minimal, pinned base images**: distroless, Chainguard/Wolfi, `-slim` or Alpine (be aware of musl differences). Pin by digest: `FROM python:3.14-slim@sha256:...`.
3. **Non-root**: create or use an unprivileged user and `USER` it. Never run as root in the final image.
4. **Layer order for caching**: copy dependency manifests and install dependencies before copying source.
5. **No secrets in images**: no `ENV API_KEY=...`, no copied `.env` files. Use BuildKit secret mounts (`RUN --mount=type=secret,id=npmrc ...`) for build-time credentials.
6. **`.dockerignore`** excludes `.git`, `node_modules`, virtualenvs, build outputs, `.env*`, test data and docs.
7. **One process per container**; exec-form `ENTRYPOINT`/`CMD` (`["app"]`) so signals reach the process; handle `SIGTERM` for graceful shutdown.
8. **No `latest` tags** in production references; tag with the version and git SHA, deploy by digest.
9. **Health** is handled by the orchestrator probes; `HEALTHCHECK` only for plain Docker deployments.
10. **Labels**: OCI labels for source, revision, version, created.
11. **Supply chain**: build with `docker buildx build --sbom=true --provenance=mode=max` (or attach SBOM and provenance in CI), sign the image digest with cosign, and keep the base image current by rebuilding on a schedule (see `ccs-ci-cd`). Use the current Go and Python toolchain images for your baseline (`ccs-go`, `ccs-python`); do not leave an end-of-life base in a Dockerfile.

### Example: Go

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.27@sha256:<digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app ./cmd/app

FROM gcr.io/distroless/static-debian13:nonroot@sha256:<digest>
COPY --from=build /out/app /app
USER nonroot:nonroot
EXPOSE 8080
ENTRYPOINT ["/app"]
```

### Example: Python

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.14-slim@sha256:<digest> AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.lock ./
RUN pip install --require-hashes -r requirements.lock
COPY src/ ./src/

FROM python:3.14-slim@sha256:<digest>
RUN useradd --create-home --uid 10001 appuser
COPY --from=build /opt/venv /opt/venv
COPY --from=build /app/src /app/src
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
USER 10001
EXPOSE 8080
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

### Image scanning
Scan in CI (Trivy, Grype, cloud-native scanners) and block critical/high vulnerabilities with a fix available. Lint Dockerfiles with Hadolint.

## Kubernetes workload rules

Every Deployment/StatefulSet must define:

- **Resources**: CPU and memory `requests` (based on measurements) and a memory `limit`. CPU limits are optional; avoid them for latency-sensitive services unless policy requires (they cause throttling).
- **Probes**: `readinessProbe` and `livenessProbe` (and `startupProbe` for slow starters). Liveness must not depend on external services.
- **Security context** (pod level and container level; `allowPrivilegeEscalation`, `readOnlyRootFilesystem` and `capabilities` are valid only on containers):
  ```yaml
  spec:
    securityContext:              # pod level
      runAsNonRoot: true
      runAsUser: 10001
      seccompProfile: { type: RuntimeDefault }
    containers:
      - name: app
        securityContext:          # container level
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities: { drop: ["ALL"] }
  ```
  Mount an `emptyDir` for any path that needs writes (`/tmp`).
- **Replicas** of at least 2 for production services, with `topologySpreadConstraints` or pod anti-affinity across zones.
- **PodDisruptionBudget** so voluntary disruptions keep capacity.
- **Graceful shutdown**: handle SIGTERM, set `terminationGracePeriodSeconds`, and add a short `preStop` delay if the load balancer needs time to deregister. Use the native sleep action (`lifecycle: { preStop: { sleep: { seconds: 5 } } }`, Kubernetes 1.30+) because distroless images have no `sleep` binary.
- **Autoscaling**: HorizontalPodAutoscaler on CPU or, better, on request rate or queue depth (KEDA for event-driven).
- **Labels**: `app.kubernetes.io/name`, `app.kubernetes.io/version`, `app.kubernetes.io/part-of`, `app.kubernetes.io/managed-by`, plus `team` and `environment`.
- **Sidecars** (proxies, log shippers, agents) are native sidecar containers: an `initContainers` entry with `restartPolicy: Always` (stable since Kubernetes 1.33), so they start before and stop after the app container and do not block Jobs from completing.
- **Image** referenced by digest or immutable tag; `imagePullPolicy: IfNotPresent`.
- **Dedicated ServiceAccount** per workload with `automountServiceAccountToken: false` unless it calls the API server; workload identity for cloud access (GKE Workload Identity, EKS Pod Identity/IRSA, AKS Workload Identity).

## Config and secrets

- ConfigMaps for non-sensitive config; mount as files or env vars.
- Secrets from an external manager via External Secrets Operator, Secrets Store CSI driver, or Sealed Secrets/SOPS for GitOps. Never commit plain Kubernetes Secret manifests with real values (base64 is not encryption).
- Enable etcd encryption at rest for Secrets on self-managed clusters.

## Networking and access

- Default-deny `NetworkPolicy` per namespace, then allow only required ingress and egress.
- TLS at ingress; mTLS between services via service mesh where required.
- RBAC: least privilege; no `cluster-admin` for workloads or CI; namespace-scoped Roles preferred.
- Enforce Pod Security Admission at `restricted` level for application namespaces. Set `hostUsers: false` (user namespaces, GA in Kubernetes 1.36) where the cluster supports it, so root inside the container maps to an unprivileged host UID.
- Ingress NGINX has been retired (best-effort maintenance ended March 2026; no further security fixes): do not start new deployments on it. Use Gateway API (`HTTPRoute`) or a maintained ingress controller, and plan migration for existing clusters.
- Policy as code (Kyverno, OPA Gatekeeper) to enforce the rules above: required probes, resources, non-root, signed images, no `latest`.

## Packaging and delivery

- Helm for distributable charts (lint with `helm lint`, test with `helm template` plus kubeconform); Kustomize for environment overlays of in-house apps. Do not template what does not vary.
- GitOps (Argo CD, Flux): the desired state lives in git; the cluster syncs from it; manual `kubectl apply` to production is not allowed.
- Validate manifests in CI: kubeconform (schema, with `-kubernetes-version` set to the target cluster), kube-linter or Polaris (best practices), Checkov/Trivy (security).

## Operations

- Logs to stdout; metrics endpoint scraped; traces exported via OTLP (see `ccs-observability`).
- Run a supported Kubernetes minor: as of 2026-12-18 these are 1.38 (released 2026-12-16), 1.37 and 1.36; 1.35 is in maintenance until its end of life on 2027-02-28. Check https://kubernetes.io/releases/ and your managed provider's calendar. Upgrade one minor at a time, at least twice a year, so no cluster runs an end-of-life minor. Workloads tolerate node drains.
- In-place pod resize is stable (1.35): right-sizing CPU and memory no longer requires a restart for most workloads; still base requests on measurements (`ccs-profiling`).
- Align clusters with the CIS Kubernetes Benchmark; managed control planes (GKE, EKS, AKS) cover part of it.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Running as root is easier." | It turns any container escape or RCE into node compromise. Use a non-root user. |
| "We do not need resource requests." | Without them the scheduler overpacks nodes and noisy neighbours cause outages. |
| "Liveness probe checks the database so we restart when it is down." | Restarting every pod during a DB outage makes recovery slower. Liveness checks only the process. |
| "`latest` always gets the newest fixes." | It makes deploys non-reproducible and rollbacks impossible. Pin versions. |

## Verification checklist

- [ ] Multi-stage, pinned, minimal, non-root image with `.dockerignore`; Hadolint and image scan clean.
- [ ] Requests, memory limit, probes, security context, PDB, spread, HPA defined.
- [ ] Secrets from an external manager; no plain secrets in git.
- [ ] NetworkPolicy, RBAC and Pod Security restricted in place.
- [ ] Manifests validated in CI; deployed via GitOps or the pipeline.
