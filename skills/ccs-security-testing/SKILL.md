---
name: ccs-security-testing
description: Security testing - SAST, SCA, secrets, IaC and container scans, DAST, fuzzing, CVE triage, pentests. Use when adding scanners or triaging findings.
---

# Security Testing and DevSecOps

Security testing finds what code review misses, continuously and automatically. Tools produce findings; engineers produce decisions. This skill covers both.

## When to use

- Bootstrapping a repository's CI security gates.
- A scanner, Dependabot/Renovate, or a researcher reports a vulnerability.
- Writing tests that prove security controls work.
- Preparing for or responding to a penetration test.

## Layers of security testing

| Layer | What it finds | When | Tools (examples) |
| --- | --- | --- | --- |
| Secret scanning | Committed credentials | Pre-commit and every push | gitleaks, trufflehog, GitHub secret scanning |
| SAST | Insecure code patterns | Every PR | Semgrep, CodeQL, SonarQube; language linters (Bandit, gosec, eslint-plugin-security, SpotBugs + FindSecBugs, Roslyn analyzers, Brakeman, PHPStan/Psalm taint, cargo clippy) |
| SCA | Vulnerable or malicious dependencies, licence issues | Every PR and daily | OSV-Scanner, pip-audit, govulncheck, npm audit, OWASP Dependency-Check, cargo audit/deny, Snyk, Dependabot, Renovate |
| IaC and CI scanning | Misconfigured cloud and Kubernetes resources; unsafe CI workflows (injection, broad tokens, unpinned actions) | Every PR touching infra or workflows | Trivy config (successor to tfsec), Checkov, KICS, kube-linter, Conftest/OPA; zizmor for GitHub Actions |
| Container scanning | OS and library CVEs in images | Image build and registry (continuous) | Trivy, Grype, cloud registry scanning |
| Security unit/integration tests | Broken authz, validation, crypto misuse | Every PR | Normal test frameworks |
| DAST | Runtime vulnerabilities in deployed apps | Staging, nightly or per release | OWASP ZAP (baseline/API scan), Burp Suite, Nuclei |
| Fuzzing | Crashes and edge cases in parsers and protocol code | Continuous for critical parsers | Go native fuzzing, cargo-fuzz, libFuzzer/AFL++, Atheris (Python), Jazzer (Java), RESTler/Schemathesis for APIs |
| AI and LLM testing | Prompt injection, data leakage, unsafe tool use | Every change to prompts, tools or models | Red-team suites (promptfoo, garak, PyRIT) mapped to the OWASP Top 10 for LLM Applications, plus normal tests on tool authorization |
| Penetration testing | Chained, business-logic and design flaws | Before major launches and at least annually | Qualified internal or external testers |

## CI gates

Baseline commands (pin every tool and action version; write SARIF where supported):

```bash
gitleaks dir -v --redact .                        # secrets in the working tree; `detect` is deprecated (v8.19)
gitleaks git -v --redact                          # secrets across history
osv-scanner scan -r .                             # SCA; exit 1 on findings, 128 when no packages found
semgrep scan --config p/default --error --sarif-output semgrep.sarif
trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL --exit-code 1 .
trivy image --ignore-unfixed --severity HIGH,CRITICAL --exit-code 1 "$IMAGE"
zizmor .github/workflows
```

- Secret scan: any finding blocks the merge.
- SAST and SCA: block on new critical/high findings in changed code; report medium/low.
- IaC and container: block on critical/high with available fixes.
- Baseline existing findings so new code is held to the standard immediately while the backlog is burned down.
- Upload results in SARIF so findings appear inline in PRs.
- Scanners and rules are pinned and updated deliberately; scanner containers and actions are themselves supply-chain dependencies (pin by digest or commit SHA).
- Enable push protection for secrets in the git host so leaks are blocked before they land in history.

## Security tests every service must have

Write these as ordinary automated tests:

- **Authentication**: requests without a token, with an expired token, with a token for the wrong audience, with a tampered signature are rejected with 401.
- **Authorization**: user A cannot read, update or delete user B's or tenant B's resources (expect 404 or 403); non-admin cannot call admin endpoints.
- **Input validation**: oversized payloads, wrong types, injection strings (`' OR 1=1 --`, `<script>`, `../../etc/passwd`, `${jndi:ldap://...}`) are rejected or neutralised.
- **Mass assignment**: extra fields like `role`, `isAdmin`, `tenantId` in the body are ignored or rejected.
- **Rate limiting**: exceeding the limit returns 429.
- **Security headers**: responses include CSP, HSTS, `nosniff` and correct CORS behaviour.
- **Sensitive data**: error responses contain no stack traces; logs captured in tests contain no secrets or unmasked personal data.

Example (pytest):

```python
@pytest.mark.parametrize("path", ["/v1/invoices/{id}", "/v1/invoices/{id}/pdf"])
def test_cannot_access_other_tenant_invoice(client, tenant_a_invoice, tenant_b_token, path):
    resp = client.get(path.format(id=tenant_a_invoice.id), headers={"Authorization": f"Bearer {tenant_b_token}"})
    assert resp.status_code == 404
```

## Vulnerability triage

For each finding:

1. **Validate**: is it a true positive? Is the vulnerable code path reachable (`govulncheck` and some SCA tools show reachability)? Is the component actually deployed?
2. **Score**: start from the CVSS v4.0 base score (v3.1 where the feed has nothing newer), adjust for our context (exposure, data classification, compensating controls), and check EPSS and the CISA KEV catalogue for active exploitation. Default policy: an EPSS score of 0.1 or more, or a KEV listing, raises the finding one severity level.
3. **Decide**: fix (upgrade, patch, code change), mitigate (configuration, WAF rule, disable feature), or accept with an exception. Record a not-affected decision as a VEX statement (OpenVEX or CycloneDX VEX) so customers and scanners stop re-reporting it.
4. **Track**: a work item with severity, owner and due date.

### Remediation SLAs (default; contracts may be stricter)

| Severity | Internet-facing or Restricted data | Internal |
| --- | --- | --- |
| Critical (or known exploited) | 7 days (24 to 72 hours if actively exploited) | 14 days |
| High | 30 days | 45 days |
| Medium | 90 days | 120 days |
| Low | Best effort, next planned upgrade | Best effort |

### Exceptions
- Documented in a tracked file or tool (`.trivyignore`, `osv-scanner.toml`, Semgrep `nosemgrep` with reason) with justification, compensating controls, approver and an **expiry date** (maximum 90 days, then re-review).
- Never suppress a finding without a comment explaining why.

## Penetration tests

- Scope in writing: targets, environments, test accounts, excluded systems, time windows, contacts, rules of engagement.
- Test in a production-like environment with synthetic data, unless production testing is explicitly approved.
- Provide testers with API specs and test users per role to maximise depth. Add AI features (prompt injection, tool abuse, cross-tenant retrieval) to the scope.
- Track every finding to closure; retest fixes; keep the report and retest evidence for audits.

## Vulnerability disclosure

- Publish a `SECURITY.md` (and `/.well-known/security.txt` for public sites) with a reporting address and expected response times.
- Acknowledge reports within 2 working days; keep reporters informed; credit them if they wish. Products sold in the EU must report actively exploited vulnerabilities (24-hour early warning) under the Cyber Resilience Act from 11 September 2026 (`ccs-it-standards-compliance`).
- Never discuss unpatched vulnerabilities in public issues or channels.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The scanner is full of false positives, so we ignore it." | Tune the rules and baseline the backlog. Ignoring it means ignoring the true positives too. |
| "It is a transitive dependency, not our problem." | Attackers do not care how it got there. Upgrade the parent, override the version, or prove unreachability. |
| "We passed the pentest, so we are secure." | A pentest is a point-in-time sample. Continuous testing keeps you secure between them. |
| "Accept the risk, we will fix it later." | Only with an approver, compensating controls and an expiry date. |

## Verification checklist

- [ ] Secret, SAST, SCA, IaC and container scans run in CI with SARIF output and gates.
- [ ] Security tests for authn, authz, validation, mass assignment, rate limits and headers exist.
- [ ] Findings triaged with severity, owner and SLA; exceptions have expiry dates.
- [ ] DAST runs against staging on a schedule; fuzzing for critical parsers; LLM red-team checks if the product calls a model.
- [ ] `SECURITY.md` present.
