---
name: ccs-it-standards-compliance
description: Maps engineering to ISO 27001, NIST SSDF and CSF, OWASP ASVS, SOC 2, PCI DSS, HIPAA, GDPR. Use for audits, compliance evidence or secure SDLC.
---

# IT Standards and Compliance for Engineers

Standards are not paperwork; they are checklists of hard-won lessons. Engineers satisfy most technical controls through ordinary good practice, as long as they leave **evidence**. This skill maps standards to the `ccs-*` skills and lists the evidence each expects. Detailed control mappings are in `references/control-matrix.md`.

## When to use

- A client contract, RFP or security questionnaire mentions ISO 27001, SOC 2, PCI DSS, HIPAA, GDPR, DPDP, NIST or similar.
- Setting up a new project's secure software development lifecycle (SDLC).
- Preparing for an audit, penetration test or certification.
- Deciding which controls are mandatory for a given data classification.

This skill is guidance for engineering teams, not legal or audit advice. The compliance owner decides scope and applicability.

## The standards at a glance

| Standard | What it is | Engineering relevance |
| --- | --- | --- |
| ISO/IEC 27001:2022 (Amd 1:2024) + 27002:2022 | Information security management system (ISMS) with 93 Annex A controls | Secure development (A.8.25 to A.8.34), access control, logging, change management, supplier security |
| NIST SSDF (SP 800-218 v1.1; Rev 1 / v1.2 is a draft since December 2025) | Secure Software Development Framework: Prepare, Protect, Produce, Respond | Defines the secure SDLC practices our skills implement; SP 800-218A adds practices for generative AI |
| NIST CSF 2.0 | Govern, Identify, Protect, Detect, Respond, Recover | Organisational framing; detection and response map to observability and incident work |
| OWASP ASVS 5.0 (2025) | Application security verification requirements at levels 1 to 3; IDs like `v5.0.0-6.2.1` | Concrete, testable app security requirements; use L2 by default, L3 for high-risk apps; cite the version in evidence |
| OWASP SAMM | Software assurance maturity model | Measuring and improving the security programme |
| OWASP Top 10:2025 / API Top 10 2023 / LLM Top 10 2025 | Most common risk classes (2025 adds supply chain failures and mishandling of exceptional conditions; SSRF folded into access control) | Baseline for code review and testing |
| SOC 2 (Type I/II) | Trust Services Criteria: security, availability, processing integrity, confidentiality, privacy | Change management, access reviews, monitoring, incident response evidence over time |
| PCI DSS 4.0.1 | Card data security; the 4.0 future-dated requirements (for example 6.4.3, 11.6.1) have been mandatory since 31 March 2025 | Never store sensitive authentication data; minimise scope; secure SDLC (Req. 6); logging (Req. 10) |
| HIPAA Security Rule | US health information safeguards (the January 2025 overhaul is still a proposed rule; final now listed for July 2027) | Access control, audit controls, integrity, transmission security for PHI |
| GDPR / UK GDPR / DPDP Act 2023 and Rules 2025 / CCPA | Personal data protection | Privacy by design, minimisation, rights handling, breach notification (see `ccs-secure-coding` references) |
| SLSA v1.x | Supply-chain levels for software artifacts | Build provenance, hermetic builds, signed artifacts (see `ccs-ci-cd`) |
| CIS Benchmarks and Controls v8 | Hardening baselines for OS, cloud, Kubernetes, databases | Infrastructure as code defaults (see `ccs-terraform`, `ccs-containers-kubernetes`) |
| ISO/IEC 25010:2023 | Software product quality model (nine characteristics) | Non-functional requirements: functional suitability, performance efficiency, compatibility, interaction capability, reliability, security, maintainability, flexibility, safety |
| ISO/IEC/IEEE 29119 | Software testing processes and documentation | Test strategy, test plans, completion reports (see `ccs-quality-assurance`) |
| WCAG 2.2 AA (EN 301 549, Section 508, European Accessibility Act in force since 28 June 2025) | Accessibility | Required for public-sector, EU consumer-facing products and many enterprise clients (see `ccs-html-css`, `ccs-react`) |
| ITIL 4 | IT service management | Change enablement, incident, problem and release management |
| DORA delivery metrics | Delivery performance | Deployment frequency, lead time, change failure rate, failed-deployment recovery time; not the EU Digital Operational Resilience Act of the same name (financial sector ICT risk, applies since January 2025) |
| NIS2 and EU Cyber Resilience Act | EU cybersecurity duties for essential entities and for products with digital elements | CRA vulnerability and incident reporting applies from 11 September 2026 (24-hour early warning, 72-hour notification), full obligations from 11 December 2027; keep an SBOM and a disclosure process (see `ccs-security-testing`) |
| ISO/IEC 42001, NIST AI RMF, EU AI Act | AI management and risk | Governance, risk assessment, transparency and evaluation of AI systems (see `ccs-genai-engineering`). AI Act: transparency duties since 2 August 2026; high-risk duties deferred to 2 December 2027 (Annex III) and 2 August 2028 (Annex I) |

## Secure SDLC (aligned to NIST SSDF and ISO 27001 A.8.25)

| Phase | Practice | Skill | Evidence |
| --- | --- | --- | --- |
| Prepare | Security requirements, secure coding standard, training, toolchain | `ccs-engineering-standards`, `ccs-secure-coding` | This skill set adopted in the repo; training records |
| Design | Threat modelling, security architecture review, privacy impact assessment for personal data | `ccs-secure-coding`, `ccs-documentation` (ADR, design doc) | Threat model in design doc or PR; DPIA where required |
| Implement | Secure coding, peer review, secret scanning, dependency hygiene | `ccs-code-review`, language skills | PR approvals, scan results |
| Verify | SAST, SCA, DAST, IaC scans, unit/integration/security tests, pen tests for major releases | `ccs-security-testing`, `ccs-test-driven-development`, `ccs-quality-assurance` | CI reports archived, pentest reports, remediation tickets |
| Release | Change approval, signed artifacts, provenance, SBOM | `ccs-ci-cd`, `ccs-git-workflow` | Pipeline logs, approvals, SBOMs, signatures |
| Operate | Logging, monitoring, alerting, incident response, backups, patching | `ccs-observability`, `ccs-cloud-architecture` | Dashboards, alert history, postmortems, restore tests |
| Respond | Vulnerability disclosure, triage SLAs, root cause analysis | `ccs-systematic-debugging`, `ccs-security-testing` | Vulnerability tickets with timestamps |

## Evidence engineers must leave

Auditors ask "show me". Good engineering already produces most of this; make sure it is retained and findable:

- **Change management**: every production change maps to a PR with linked work item, reviewer approval, green CI, and a pipeline deployment record. No direct production changes.
- **Access control**: least-privilege IAM defined in code; quarterly access reviews; MFA enforced; joiner/mover/leaver process for repo and cloud access.
- **Logging and monitoring**: security-relevant events logged (authentication, authorization failures, admin actions, data exports) with retention per policy (commonly 1 year, 90 days hot); alerts with owners.
- **Vulnerability management**: scan results, triage decisions, remediation within SLA (defaults in `ccs-security-testing`), documented exceptions with expiry.
- **Secure configuration**: infrastructure as code with policy checks (CIS-aligned); drift detection.
- **Backups and recovery**: backup configuration in code; restore tests at least annually (quarterly for critical systems) with results recorded; RPO and RTO documented.
- **Incident response**: incident tickets, timelines, postmortems, action items closed.
- **Supplier management**: dependency inventory (SBOM), licence review, third-party data processing agreements.
- **Data protection**: data inventory, classification, retention enforcement, rights request handling records.

## Data classification drives controls

| Class | Examples | Minimum controls |
| --- | --- | --- |
| Public | Marketing site content, open-source code | Integrity, change control |
| Internal | Internal docs, non-sensitive config | Authentication, access by role |
| Confidential | Client source code, contracts, financial reports, credentials | Encryption at rest and in transit, least privilege, audit logging, no external AI tools without approval |
| Restricted | Personal data, health data, card data, government IDs, secrets | All of the above plus field-level protection where required, masking in non-prod, strict retention, DPIA, approval for any new processor |

## Accessibility (WCAG 2.2 AA) in one paragraph

Perceivable (text alternatives, captions, contrast at least 4.5:1 for text), operable (full keyboard access, visible focus, no keyboard traps, target size at least 24 by 24 CSS px), understandable (labels, error identification and suggestions, consistent navigation), robust (valid semantics, ARIA only when needed). Test with axe or Lighthouse plus manual keyboard and screen reader passes, and keep the report as evidence (an accessibility conformance report, VPAT or EN 301 549 statement for procurement).

## Quality model (ISO/IEC 25010:2023) as a requirements checklist

When writing a spec, state a measurable target for each of the nine characteristics: functional suitability, performance efficiency (latency, throughput, resource use), compatibility (interoperability, coexistence), interaction capability (learnability, operability, user error protection, inclusivity, user assistance; called usability in the 2011 edition), reliability (availability, fault tolerance, recoverability), security (confidentiality, integrity, non-repudiation, accountability, authenticity, resistance), maintainability (modularity, reusability, testability, analysability), flexibility (adaptability, installability, replaceability, scalability; portability in 2011) and safety where relevant.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Compliance is the security team's job." | Most technical controls are implemented, or missed, by engineers in code, pipelines and infrastructure. |
| "We do it, we just do not record it." | For an auditor, undocumented means not done. Let the pipeline and tickets record it automatically. |
| "We are not certified, so standards do not apply." | Clients increasingly require controls contractually. Building to the standard avoids expensive retrofits. |
| "Accessibility is a nice-to-have." | It is a legal requirement in many markets and contracts, and it is far cheaper to build in than to fix. |

## Verification checklist

- [ ] Applicable standards and data classification identified for the project.
- [ ] Secure SDLC practices in place for each phase, with evidence retained automatically.
- [ ] Vulnerability SLAs and exception process defined.
- [ ] Logging, backup, restore and incident processes documented and tested.
- [ ] Accessibility and quality targets stated in specs where relevant.
