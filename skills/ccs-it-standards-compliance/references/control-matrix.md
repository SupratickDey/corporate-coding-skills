# Control Matrix: Standards to Engineering Practices

How common control requirements map to concrete engineering practices in this skill set. Control references are indicative; confirm exact clause numbers against the version your auditor uses.

## ISO/IEC 27001:2022 Annex A (technological controls most relevant to engineering)

| Control | Title | Engineering practice | Skill |
| --- | --- | --- | --- |
| A.5.7 | Threat intelligence | Subscribe to advisories for the stack; KEV and EPSS in triage | `ccs-security-testing` |
| A.5.21 | Managing information security in the ICT supply chain | SBOM, dependency pinning, provenance, vendor review | `ccs-secure-coding`, `ccs-ci-cd` |
| A.5.23 | Information security for use of cloud services | Cloud landing zone, IAM, guardrails in IaC | `ccs-cloud-architecture`, `ccs-terraform` |
| A.5.24 to A.5.26 | Incident management planning, assessment and response | Runbooks, severity levels, postmortems | `ccs-observability`, `ccs-systematic-debugging` |
| A.5.30 | ICT readiness for business continuity | Backup and failover tests, RPO and RTO | `ccs-cloud-architecture` |
| A.8.2 | Privileged access rights | No standing admin; just-in-time elevation; break-glass accounts audited | `ccs-cloud-architecture` |
| A.8.3 | Information access restriction | Object-level authorization, RBAC, row/column security | `ccs-secure-coding` |
| A.8.4 | Access to source code | Repo permissions by team, CODEOWNERS, branch protection | `ccs-git-workflow` |
| A.8.5 | Secure authentication | OIDC, MFA, token validation | `ccs-secure-coding` |
| A.8.8 | Management of technical vulnerabilities | SCA, container scanning, patch SLAs | `ccs-security-testing` |
| A.8.9 | Configuration management | IaC, policy as code, drift detection | `ccs-terraform` |
| A.8.10 | Information deletion | Retention enforcement, deletion jobs | `ccs-data-engineering` |
| A.8.11 | Data masking | Masking in logs and non-prod | `ccs-secure-coding` |
| A.8.12 | Data leakage prevention | Secret scanning, egress controls, AI tool policy | `ccs-secure-coding` |
| A.8.13 | Information backup | Backup config in code, restore tests | `ccs-cloud-architecture` |
| A.8.15 | Logging | Structured security event logs, retention | `ccs-observability` |
| A.8.16 | Monitoring activities | Alerts, SIEM forwarding | `ccs-observability` |
| A.8.20 to A.8.22 | Network security, segregation | VPCs, network policies, private endpoints | `ccs-cloud-architecture`, `ccs-containers-kubernetes` |
| A.8.24 | Use of cryptography | Approved algorithms, KMS, TLS | `ccs-secure-coding` |
| A.8.25 | Secure development life cycle | This skill set | all |
| A.8.26 | Application security requirements | Threat modelling, ASVS level selection | `ccs-secure-coding` |
| A.8.27 | Secure system architecture and engineering principles | ADRs, defence in depth | `ccs-documentation` |
| A.8.28 | Secure coding | Language skills, secure coding skill | language skills |
| A.8.29 | Security testing in development and acceptance | SAST, DAST, security tests | `ccs-security-testing` |
| A.8.30 | Outsourced development | Same standards applied to vendors; review of delivered code | `ccs-code-review` |
| A.8.31 | Separation of development, test and production environments | Separate projects/accounts, no prod data in dev | `ccs-cloud-architecture` |
| A.8.32 | Change management | PR approvals, pipeline deploys, change records | `ccs-ci-cd` |
| A.8.33 | Test information | Synthetic test data | `ccs-test-driven-development` |
| A.8.34 | Protection of information systems during audit testing | Scoped, approved pentests | `ccs-security-testing` |

## NIST SSDF (SP 800-218 v1.1; Rev 1 is a draft)

| Practice group | Key tasks | Skill |
| --- | --- | --- |
| PO: Prepare the Organization | Define security requirements (PO.1), roles and training (PO.2), toolchains (PO.3), criteria for checks (PO.4), secure environments (PO.5) | `ccs-engineering-standards`, `ccs-ci-cd` |
| PS: Protect the Software | Protect code from tampering (PS.1), provide integrity verification (PS.2), archive releases (PS.3) | `ccs-git-workflow`, `ccs-ci-cd` |
| PW: Produce Well-Secured Software | Design to meet requirements (PW.1), review design (PW.2), reuse vetted software (PW.4), secure coding (PW.5), compiler and build hardening (PW.6), code review and analysis (PW.7), testing (PW.8), secure defaults (PW.9) | `ccs-secure-coding`, `ccs-code-review`, `ccs-security-testing`, language skills |
| RV: Respond to Vulnerabilities | Identify and confirm (RV.1), assess and remediate (RV.2), root cause analysis (RV.3) | `ccs-security-testing`, `ccs-systematic-debugging` |

## SOC 2 Trust Services Criteria (common criteria most touched by engineering)

| Criterion | Topic | Evidence from engineering |
| --- | --- | --- |
| CC6.1 to CC6.3 | Logical access | IAM in code, access reviews, MFA, offboarding |
| CC6.6 to CC6.8 | Boundary protection, malware, transmission | Network config, TLS, image scanning |
| CC7.1 to CC7.5 | System operations, monitoring, incidents | Alerts, dashboards, incident tickets, postmortems |
| CC8.1 | Change management | PR approvals, CI results, deployment logs |
| A1.2, A1.3 | Availability, backup and recovery | Backup config, restore test records, DR tests |
| PI1 | Processing integrity | Data quality tests, reconciliation |
| C1 | Confidentiality | Classification, encryption, retention |
| P series | Privacy | Consent, rights requests, retention |

## PCI DSS 4.0.1 (Requirement 6 and related)

| Requirement | Practice |
| --- | --- |
| 3.3 | Never store sensitive authentication data (full track, CVV, PIN) after authorization |
| 3.4 to 3.5 | Render PAN unreadable (tokenization preferred; keep systems out of scope) |
| 6.2 | Bespoke software developed securely with training and secure coding standards |
| 6.2.3 | Code review before release to production |
| 6.2.4 | Prevent common attacks (injection, XSS, access control flaws) |
| 6.3.1 to 6.3.3 | Vulnerability identification, inventory of components, patching (critical within one month) |
| 6.4.2 | Automated technical solution (for example a WAF) in front of public-facing web apps; required since 31 March 2025, replacing the 6.4.1 option of periodic assessments |
| 6.4.3, 11.6.1 | Payment page scripts inventoried, authorised and integrity-checked; change and tamper detection on payment pages (mandatory since 31 March 2025) |
| 6.5 | Change management: separation of environments, no prod data in test, documented approvals |
| 8 | Strong authentication, MFA for admin and CDE access |
| 10 | Audit logs for access to cardholder data, retained 12 months (3 months immediately available) |
| 11.3 to 11.4 | Internal and external vulnerability scans and penetration tests |

Best practice: use a payment provider's hosted fields or redirect so your systems never touch card numbers.

## OWASP ASVS level selection (ASVS 5.0)

Reference requirements by version and ID in evidence (for example `v5.0.0-6.2.1`); do not mix v4 and v5 numbering in one audit.

| Level | Use for | Examples |
| --- | --- | --- |
| L1 | Low-risk apps, minimum for everything | Internal tools without sensitive data |
| L2 | Default for applications handling business or personal data | Most SaaS products, client portals, APIs |
| L3 | High value, high assurance | Payments, healthcare, critical infrastructure, identity providers |

## DORA delivery metrics (indicative targets)

The 2025 DORA report dropped the elite, high, medium and low tiers in favour of team archetypes, so treat these as starting targets and track your own trend.

| Metric | Target |
| --- | --- |
| Deployment frequency | On demand, multiple per day to weekly |
| Lead time for changes | Less than one day to one week |
| Change failure rate | Under 15% |
| Failed deployment recovery time | Under one hour to one day |
