---
name: ccs-secure-coding
description: Secure coding - OWASP Top 10, input validation, injection, authn and authz, secrets, crypto, PII, dependencies. Use for any security-relevant code.
---

# Secure Coding

Security is a property of every line, not a phase at the end. This skill lists the rules every engineer and agent must follow, and the checks to run before merging security-relevant code. Rules align with OWASP Top 10:2025 and ASVS 5.0 (default level L2). Patterns per vulnerability class: `references/vulnerability-patterns.md`; personal data rules: `references/data-protection.md`.

## When to use

- Handling any external input: HTTP requests, files, messages, CLI args, environment, database content written by users, LLM output.
- Authentication, authorization, sessions, tokens, passwords, API keys.
- Cryptography, hashing, random values, signing.
- Personal data (customers, employees, end users) or client-confidential data.
- Adding or upgrading dependencies, base images or CI actions.
- Changing IAM roles, network rules, CORS or security headers.

## Threat-model before you code

For any new endpoint, job or integration, answer in the PR description:

1. **Assets**: what data or capability would an attacker want?
2. **Entry points** and **trust boundaries**: where does untrusted data enter, and where does it cross to a more trusted zone?
3. **Abuse cases**: how could a malicious user, compromised dependency or curious insider misuse it? Prompt with STRIDE (Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, Elevation of privilege).
4. **Controls**: which control mitigates each abuse case, and which test proves it?

## Rules (MUST)

### Input and output
- Validate all input at the trust boundary against a schema: type, length, range, format, allowed values. Reject, do not "clean", invalid input.
- Use allow-lists, not deny-lists.
- Parameterize every database query. Never concatenate or format user input into SQL, NoSQL filters, LDAP, XPath, shell commands, regexes or templates.
- Never pass user input to a shell: use argument arrays (`subprocess.run([...], shell=False)`, `exec.Command(name, args...)`).
- Encode output for its context: HTML-escape in templates (keep auto-escaping on), use `textContent` not `innerHTML`, JSON-encode for JSON.
- No unsafe deserializers on untrusted data (`pickle`, Java native serialization, `yaml.load`, `BinaryFormatter`, PHP `unserialize`): use schema-validated JSON or `yaml.safe_load`.
- Canonicalize and confine file paths: resolve the real path and check it stays inside the allowed base directory.

### Authentication
- Use the organisation's identity provider (OIDC and OAuth 2.0 per RFC 9700, for example Entra ID, Okta, Auth0, Keycloak or Google Identity) or a vetted library. Authorization code flow with PKCE; no implicit or password grants. Never write your own auth protocol or password storage scheme.
- Passwords (if we must store them, NIST SP 800-63B-4): minimum 15 characters when the password is the only factor and at least 12 with MFA (NIST allows 8; we keep 12), accept at least 64, no composition rules and no scheduled rotation, check against a breached and context-specific blocklist, normalise to NFC before hashing. Hash with Argon2id (at least `m=19456` KiB, `t=2`, `p=1`; OWASP). bcrypt only for legacy (cost at least 12; it ignores bytes beyond 72, so reject longer input, or pre-hash only as `bcrypt(base64(HMAC-SHA-384(password, pepper)))` with the pepper outside the database).
- Prefer passkeys (WebAuthn) over passwords for new user-facing sign-in.
- MFA for all admin and internal tools.
- Tokens: short-lived access tokens (15 minutes or less), rotating refresh tokens, validate signature, `iss`, `aud`, `exp`, `nbf` on every request. Reject `alg: none`; pin the expected algorithm.
- Browser session tokens go in `HttpOnly; Secure; SameSite=Lax` (or `Strict`) cookies, not `localStorage`.
- Rate limit authentication failures per account and per source (progressive delays), and disable the credential or require step-up after at most 100 consecutive failures (NIST SP 800-63B-4); return identical errors for unknown user and wrong password.

### Authorization
- Deny by default. Every endpoint and every resource access checks authorization server-side.
- Check object-level ownership on every read and write (the most common API vulnerability, BOLA/IDOR): `WHERE id = :id AND tenant_id = :tenant_id`.
- Check function-level permissions (admin routes) and field-level permissions (mass assignment: bind only allowed fields).
- Never trust client-supplied roles, prices, user IDs or tenant IDs; derive them from the session.
- Enforce tenant isolation at the data layer (row-level security, tenant-scoped repositories), not only in handlers.

### Secrets
- Secrets live in a secret manager. Load them at runtime; never bake them into images, code, config files in git, or CI logs.
- Use workload identity (GCP Workload Identity Federation, AWS IAM roles, Azure managed identity) instead of long-lived keys wherever possible.
- `.env` files are git-ignored. Commit `.env.example` with placeholders only.
- Enable secret scanning (gitleaks or trufflehog) in pre-commit and CI. If a secret is committed, treat it as compromised: **rotate first**, then purge history. Rotation is mandatory even if the commit was never pushed.
- Never log secrets, full tokens, or authorization headers. Redact in logging middleware.

### Cryptography
- Use vetted libraries (libsodium, Tink, `cryptography`, Go `crypto/*`, Java JCA); never implement primitives.
- Symmetric: AES-256-GCM or ChaCha20-Poly1305; never ECB; never reuse a nonce with a key (random 96-bit GCM nonces are safe only below 2^32 messages per key).
- Integrity hashing: SHA-256 or better; never MD5 or SHA-1 for security.
- Random values for tokens, IDs, nonces: CSPRNG only (`secrets`, `crypto/rand`, `crypto.randomUUID()`, `SecureRandom`). Never `random`, `math/rand`, `Math.random()`.
- Compare secrets in constant time (`hmac.compare_digest`, `subtle.ConstantTimeCompare`).
- TLS 1.2 minimum, TLS 1.3 preferred, certificate verification always on. Keep algorithms swappable (crypto agility); NIST finalised ML-KEM, ML-DSA and SLH-DSA (FIPS 203 to 205) and hybrid post-quantum key exchange is default in current Go. Never set `verify=False` or `InsecureSkipVerify: true` outside a test with a local CA.

### Server-side requests (SSRF)
- When fetching a user-supplied URL: allow-list schemes (`https`) and hosts; resolve DNS and reject private, loopback, link-local and metadata addresses (`169.254.169.254`, `fc00::/7`, `10/8`, `100.64/10`, `172.16/12`, `192.168/16`, `127/8`, IPv4-mapped IPv6); pin the connection to the validated IP; disable redirects or re-validate each hop; set timeouts and size limits.

### Files
- Uploads: size limits, type by content (magic bytes) not extension, server-generated names, storage outside the web root (private object storage), malware scan where required, served with `Content-Disposition: attachment` and the correct `Content-Type`.
- Archives: validate each entry path (zip slip); cap total extracted size and entry count (zip bombs).

### Web and API hardening
- Security headers: `Content-Security-Policy` (no `unsafe-inline` for scripts), `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `frame-ancestors` via CSP.
- CORS: explicit origin allow-list; never reflect `Origin` with credentials; never `*` with credentials.
- CSRF protection for cookie-authenticated state-changing requests (SameSite plus token for sensitive actions).
- Rate limiting, request size limits and timeouts on every public endpoint.
- Client errors are generic; details go to logs with a correlation ID.

### Dependencies and supply chain
- Pin versions with lockfiles; commit them. Use hash pinning where the ecosystem supports it. Install in CI from the lockfile only (`npm ci --ignore-scripts`, `pip install --require-hashes`).
- Delay adopting brand-new releases: Dependabot `cooldown: default-days: 7` or Renovate `minimumReleaseAge: "7 days"` (security updates bypass it).
- Scan in CI: `pip-audit`, `govulncheck`, `npm audit`/`osv-scanner`, OWASP Dependency-Check, `cargo audit`, `dotnet list package --vulnerable`, Trivy for images and IaC.
- Before adding a dependency: maintained, widely used, licence-compatible (no AGPL/GPL in proprietary products without legal sign-off), actually needed, exact name and publisher verified (typosquatting).
- Pin CI actions and base images by digest or full commit SHA.
- Generate an SBOM (Syft, CycloneDX) for deployable artifacts.

### Infrastructure permissions
- Least privilege for every service account, role and token: no `Owner`, `Editor` or `AdministratorAccess` for workloads. No public buckets, datasets or databases without documented approval.
- Encrypt at rest (default cloud KMS minimum; CMEK where clients require it) and in transit.

## Personal data (GDPR, DPDP, CCPA and similar laws) - summary

Full rules in `references/data-protection.md`. In code:
- Collect only fields the stated purpose needs; record purpose and consent basis per field in the data model docs.
- Mask or tokenize personal data in logs, analytics, lower environments, test fixtures and AI prompts.
- Support deletion and correction requests: personal data must be findable by data principal.
- Respect retention: implement TTLs, partition expiration or scheduled deletion.
- No personal data to a new region or third party (including AI providers) without approval.

## AI and LLM-specific risks

- **Prompt injection**: treat all text that reaches the model from users, documents, web pages, emails or tools as untrusted. Never let model output directly trigger privileged actions without validation and, for destructive actions, human approval.
- **Output handling**: validate model output against a schema before use; encode it before rendering; never `eval` or execute it.
- **Agents and tools**: MCP servers, plugins and skills are third-party code: pin versions, review before enabling, scope credentials per tool.
- **Data leakage**: never send secrets, credentials or unmasked personal or client data to model providers that are not approved for that data class.
- **Excessive agency**: give agents and tools the minimum permissions; scope API keys per tool; log every tool call.
- Map risks to the OWASP Top 10 for LLM Applications (2025); see `ccs-genai-engineering`.

## Security review checklist (run before merge)

- [ ] Threat model questions answered for new entry points.
- [ ] Every input validated; every query parameterized; no shell with user input.
- [ ] Authentication and object-level authorization on every endpoint, with negative tests (other tenant, other user, no token, expired token).
- [ ] No secrets in diff (`gitleaks dir -v --redact .`; `detect` is deprecated since v8.19) or logs.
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
