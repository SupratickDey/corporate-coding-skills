---
name: ccs-secure-coding
description: Corporate secure coding standard covering OWASP Top 10 and API Top 10, input validation, injection, authentication, authorization, session and token handling, cryptography, secrets, file uploads, SSRF, dependency and supply-chain security, privacy-law personal data handling (GDPR, DPDP, CCPA, HIPAA), and AI/LLM-specific risks. Use whenever code touches user input, auth, credentials, personal or client data, external calls, file handling, dependencies or infrastructure permissions.
---

# Secure Coding

Security is a property of every line, not a phase at the end. This skill lists the rules every engineer and agent must follow, and the checks to run before merging security-relevant code. Detailed patterns per vulnerability class are in `references/vulnerability-patterns.md`; personal data rules are in `references/data-protection.md`.

## When to use

- Handling any external input: HTTP requests, files, messages, CLI args, environment, database content written by users, LLM output.
- Authentication, authorization, sessions, tokens, passwords, API keys.
- Cryptography, hashing, random values, signing.
- Personal data (customers, employees, end users) or client-confidential data.
- Adding or upgrading dependencies, base images or CI actions.
- Changing IAM roles, network rules, CORS or security headers.

## Threat-model before you code

For any new endpoint, job or integration, answer in the PR description:

1. **Assets**: what data or capability would an attacker want here?
2. **Entry points**: where does untrusted data enter?
3. **Trust boundaries**: where does data cross from less trusted to more trusted?
4. **Abuse cases**: how could a malicious user, a compromised dependency, or a curious insider misuse this? Use STRIDE (Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, Elevation of privilege) as a prompt.
5. **Controls**: which control mitigates each abuse case?

## Rules (MUST)

### Input and output
- Validate all input at the trust boundary against a schema: type, length, range, format, allowed values. Reject, do not "clean", invalid input.
- Use allow-lists, not deny-lists.
- Parameterize every database query. Never concatenate or format user input into SQL, NoSQL filters, LDAP, XPath, shell commands, regexes or templates.
- Never pass user input to a shell. Use exec APIs with argument arrays (`subprocess.run([...], shell=False)`, `exec.Command(name, args...)`).
- Encode output for its context: HTML-escape in templates (keep auto-escaping on), use `textContent` not `innerHTML`, JSON-encode for JSON.
- Do not deserialize untrusted data with unsafe deserializers (`pickle`, Java native serialization, `yaml.load`, `BinaryFormatter`, PHP `unserialize`). Use JSON with schema validation, or `yaml.safe_load`.
- Canonicalize and confine file paths: resolve the real path and check it stays inside the allowed base directory.

### Authentication
- Use the organisation's identity provider (OIDC/OAuth 2.1, for example Entra ID, Okta, Auth0, Keycloak or Google Identity) or a vetted library. Never write your own auth protocol or password storage scheme.
- Passwords (if we must store them): Argon2id (preferred) or bcrypt with cost at least 12. Enforce length at least 12, check against breached-password lists, never cap length below 64.
- MFA for all admin and internal tools.
- Tokens: short-lived access tokens (15 minutes or less), rotating refresh tokens, validate signature, `iss`, `aud`, `exp`, `nbf` on every request. Reject `alg: none`; pin the expected algorithm.
- Store browser session tokens in `HttpOnly; Secure; SameSite=Lax` (or `Strict`) cookies, not `localStorage`.
- Rate limit and lock out on repeated authentication failures; return identical errors for unknown user and wrong password.

### Authorization
- Deny by default. Every endpoint and every resource access checks authorization server-side.
- Check object-level ownership on every read and write (the most common API vulnerability, BOLA/IDOR): `WHERE id = :id AND tenant_id = :tenant_id`.
- Check function-level permissions (admin routes) and field-level permissions (mass assignment: bind only allowed fields).
- Never trust client-supplied roles, prices, user IDs or tenant IDs. Derive them from the authenticated session.
- Multi-tenant systems enforce tenant isolation at the data layer (row-level security, tenant-scoped repositories), not only in handlers.

### Secrets
- Secrets live in a secret manager. Load them at runtime; never bake them into images, code, config files in git, or CI logs.
- Use workload identity (GCP Workload Identity Federation, AWS IAM roles, Azure managed identity) instead of long-lived keys wherever possible.
- `.env` files are git-ignored. Commit `.env.example` with placeholders only.
- Enable secret scanning (gitleaks or trufflehog) in pre-commit and CI. If a secret is committed, treat it as compromised: **rotate first**, then purge history. Rotation is mandatory even if the commit was never pushed.
- Never log secrets, full tokens, or authorization headers. Redact in logging middleware.

### Cryptography
- Use well-known libraries (libsodium, Tink, `cryptography`, Go `crypto/*`, Java JCA with modern providers). Never implement primitives yourself.
- Symmetric: AES-256-GCM or ChaCha20-Poly1305. Never ECB. Never reuse a nonce with the same key.
- Hashing for integrity: SHA-256 or better. Never MD5 or SHA-1 for security purposes.
- Random values for tokens, IDs, nonces: CSPRNG only (`secrets`, `crypto/rand`, `crypto.randomUUID()`, `SecureRandom`). Never `random`, `math/rand`, `Math.random()`.
- Compare secrets in constant time (`hmac.compare_digest`, `subtle.ConstantTimeCompare`).
- TLS 1.2 minimum, TLS 1.3 preferred, certificate verification always on. Never set `verify=False` or `InsecureSkipVerify: true` outside a test with a local CA.

### Server-side requests (SSRF)
- When fetching a user-supplied URL: allow-list schemes (`https`) and hosts; resolve DNS and reject private, loopback, link-local and metadata addresses (`169.254.169.254`, `fd00::/8`, `10/8`, `172.16/12`, `192.168/16`, `127/8`); disable redirects or re-validate each hop; set timeouts and size limits.

### Files
- Uploads: enforce size limits, verify type by content (magic bytes) not extension, generate server-side names, store outside the web root (object storage with private ACLs), scan for malware where required, serve with `Content-Disposition: attachment` and correct `Content-Type`.
- Archives: guard against zip slip (validate each entry path) and zip bombs (limit total extracted size and entry count).

### Web and API hardening
- Security headers: `Content-Security-Policy` (no `unsafe-inline` for scripts), `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `frame-ancestors` via CSP.
- CORS: explicit origin allow-list; never reflect `Origin` with credentials; never `*` with credentials.
- CSRF protection for cookie-authenticated state-changing requests (SameSite plus token for sensitive actions).
- Rate limiting, request size limits and timeouts on every public endpoint.
- Errors to clients are generic; details go to logs with a correlation ID.

### Dependencies and supply chain
- Pin versions with lockfiles; commit them. Use hash pinning where the ecosystem supports it.
- Scan in CI: `pip-audit`, `govulncheck`, `npm audit`/`osv-scanner`, OWASP Dependency-Check, `cargo audit`, `dotnet list package --vulnerable`, Trivy for images and IaC.
- Before adding a dependency: is it maintained (recent releases, issue activity), widely used, licence-compatible (no AGPL/GPL in proprietary products without legal sign-off), and actually needed?
- Watch for typosquatting: verify the exact package name and publisher.
- Pin CI actions and base images by digest or full commit SHA.
- Generate an SBOM (Syft, CycloneDX) for deployable artifacts.

### Infrastructure permissions
- Least privilege for every service account, role and token. No `Owner`/`Editor`/`AdministratorAccess` for workloads.
- No public buckets, datasets or databases unless explicitly approved and documented.
- Encryption at rest (default cloud KMS is the minimum; CMEK where clients require it) and in transit.

## Personal data (GDPR, DPDP, CCPA and similar laws) - summary

Full rules in `references/data-protection.md`. In code:
- Collect only fields the stated purpose needs. Do not add "might be useful" columns.
- Record the purpose and consent basis for each personal data field in the data model docs.
- Mask or tokenize personal data in logs, analytics, lower environments, test fixtures and AI prompts.
- Support deletion and correction requests: personal data must be findable by data principal.
- Respect retention: implement TTLs, partition expiration or scheduled deletion.
- Never move personal data across regions or to new third parties (including AI providers) without approval.

## AI and LLM-specific risks

- **Prompt injection**: treat all text that reaches the model from users, documents, web pages, emails or tools as untrusted. Never let model output directly trigger privileged actions without validation and, for destructive actions, human approval.
- **Output handling**: validate model output against a schema before use; encode it before rendering; never `eval` or execute it.
- **Data leakage**: never send secrets, credentials or unmasked personal or client data to model providers that are not approved for that data class.
- **Excessive agency**: give agents and tools the minimum permissions; scope API keys per tool; log every tool call.
- See `ccs-genai-engineering` for full guidance.

## Security review checklist (run before merge)

- [ ] Threat model questions answered for new entry points.
- [ ] Every input validated; every query parameterized; no shell with user input.
- [ ] Authentication and object-level authorization on every endpoint, with negative tests (other tenant, other user, no token, expired token).
- [ ] No secrets in diff (`gitleaks detect --no-git -v` on the changed files) or logs.
- [ ] Crypto uses approved algorithms and CSPRNG; TLS verification on.
- [ ] Personal data minimized, masked in logs, retention handled.
- [ ] Dependency scan clean or findings triaged with work items.
- [ ] Error responses leak no internals.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It is an internal service, no auth needed." | Internal networks get breached; zero trust means every service authenticates and authorizes. |
| "The frontend already validates it." | Attackers do not use your frontend. Validate on the server. |
| "It is only a test key." | Test keys leak into production patterns and git history. Use the secret manager everywhere. |
| "We will add rate limiting later." | Credential stuffing and scraping start the day the endpoint is public. |
| "Nobody will guess that ID." | Sequential and even random IDs leak. Check ownership on every access. |
| "Disabling TLS verification just for now." | "Just for now" ships to production. Fix the certificate chain instead. |

## Incident rule

If you suspect a vulnerability is being exploited, or a credential is exposed: stop, rotate the credential, notify the security owner and your lead immediately, and preserve evidence. Do not attempt a quiet fix.
