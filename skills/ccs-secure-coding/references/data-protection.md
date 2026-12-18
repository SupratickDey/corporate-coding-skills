# Personal Data Protection in Code

Engineering rules for handling personal data under modern privacy laws: EU/UK GDPR, India's Digital Personal Data Protection Act 2023 and its Rules (DPDP; Rules notified 14 November 2025, core duties phased in over 18 months), California CCPA/CPRA, US HIPAA for health data, and client contractual obligations. Where laws differ, apply the strictest rule that covers the data. This guide is engineering practice, not legal advice; your privacy or legal team decides policy.

## What counts as personal data

Any information relating to an identified or identifiable person: name, email, phone, address, government ID numbers, IP address, device IDs, cookie IDs, location, photos, voice, biometrics, employee records, and any combination of fields that can single someone out.

**Sensitive categories** (extra protection required): health and medical data, biometrics, genetic data, financial account data, government identifiers, precise location, data about children, sexual orientation, religious or political beliefs, ethnicity, trade union membership.

## Principles and what they mean in code

| Principle | Engineering rule |
| --- | --- |
| Lawful basis / consent | Record the purpose and lawful basis per data field. Store consent with timestamp, version of the notice, purpose and channel. Block processing for purposes without consent. |
| Purpose limitation | Do not reuse data collected for one purpose (billing) for another (marketing, model training) without a new basis. Tag datasets with their purpose. |
| Data minimization | Collect only required fields. Prefer derived values (age bracket instead of birth date, city instead of address) when they suffice. |
| Accuracy | Provide correction paths. Validate formats at input. |
| Storage limitation | Every table or bucket holding personal data has a documented retention period enforced by TTL, partition expiration or scheduled deletion jobs. |
| Integrity and confidentiality | Encrypt in transit and at rest; restrict access by role; audit access. |
| Accountability | Keep a data inventory (which systems hold which personal data, why, for how long, who can access). |

## Data subject (data principal) rights

Systems must support, within the legal deadlines (GDPR one month, extendable by two; CCPA 45 days, extendable by 45; confirm others with the privacy team):

- **Access**: export all personal data for a person in a machine-readable format.
- **Correction**: update inaccurate data everywhere it is replicated.
- **Erasure**: delete or irreversibly anonymize across primary stores, replicas, caches, search indexes, analytics tables, data warehouses and backups (backups may age out by retention if documented).
- **Withdraw consent**: stop processing for that purpose promptly and propagate downstream.
- **Grievance / complaint**: a contact path and an audit trail of handling.

Design implication: personal data must be locatable by a stable person identifier. Avoid copying raw personal data into many systems; reference it by ID.

## Patterns

### Pseudonymization and tokenization
- Replace direct identifiers with tokens or keyed hashes (HMAC-SHA-256 with a secret key in KMS) in analytics and logs.
- Plain unsalted hashes of emails or phone numbers are **not** anonymous; they are trivially reversible by dictionary attack.

### Masking in logs and errors
```python
def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"
```
- Never log full names with contact details, government IDs, card numbers, health data, passwords or tokens.
- Log the internal user ID instead of the email.

### Field-level encryption
- Encrypt high-risk columns (government IDs, health data, bank details) at the application layer with envelope encryption (data key per record or per tenant, wrapped by a KMS key).
- Keep searchable needs in mind: store a keyed hash alongside for equality lookups.

### Warehouse controls (BigQuery, Snowflake, Redshift)
- Column-level security with policy tags for sensitive columns.
- Row-level security for tenant isolation.
- Authorized views or data masking rules for analysts.
- Partition expiration to enforce retention.
- Separate datasets for raw personal data and de-identified analytical data.

### Lower environments
- Never copy production personal data to dev, test or staging without irreversible anonymization approved by the data owner.
- Use synthetic data generators (Faker, Mimesis, Bogus, java-faker) with fixed seeds.

### Cross-border transfers and third parties
- Do not send personal data to a new region, vendor or SaaS (including AI model providers, error trackers, analytics tools, log platforms) without a data processing agreement and approval.
- Configure error trackers (Sentry and similar) to scrub request bodies, headers and user fields by default.

### AI and LLM usage
- Strip or mask personal data before sending text to a model unless the provider and use case are approved for that data class.
- Do not use customer personal data to fine-tune or train models without explicit purpose and basis.
- Log prompts and completions only with masking and the same retention rules as other personal data.

## Breach readiness

- Know who to notify internally within minutes. GDPR: supervisory authority within 72 hours of awareness. DPDP Rules 2025: affected individuals without delay, the Data Protection Board without delay and then a detailed report within 72 hours. HIPAA: affected individuals within 60 days. Contracts often require 24 to 72 hours.
- DPDP Rules 2025 also expect security safeguards (encryption, masking or tokenization, access control), logs retained for one year, and verifiable parental consent for users under 18; the duties start 18 months after notification, so design for them now.
- Keep access logs and audit trails sufficient to determine what was accessed and by whom.

## Review checklist for changes touching personal data

- [ ] Each new personal data field has a documented purpose, lawful basis and retention.
- [ ] Only necessary fields collected; derived values used where sufficient.
- [ ] Personal data masked or absent in logs, metrics labels, traces and error reports.
- [ ] Access restricted by role; sensitive columns encrypted or policy-tagged.
- [ ] Export and deletion paths cover the new storage location.
- [ ] No production personal data in tests, fixtures, seeds or prompts.
- [ ] No new third party or region receives personal data without approval.
