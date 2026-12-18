---
name: ccs-quality-assurance
description: QA standard - test strategy, risk-based testing, E2E and contract, performance, accessibility, release readiness. Use when planning testing beyond unit tests.
---

# Quality Assurance and Non-Functional Testing

`ccs-test-driven-development` covers how developers write unit and integration tests. This skill covers the wider quality system: strategy, non-functional testing, test data, environments and release readiness.

## When to use

- Starting a project or a major release and defining how quality will be assured.
- Adding E2E, contract, performance, resilience, accessibility or compatibility tests.
- Planning test data and environments.
- Making a go/no-go decision.

## Test strategy (one page per product)

Write it once per product, revisit each major release:

1. **Scope and risks**: what matters most to users and the business; what could hurt most if it broke. Rank features by impact times likelihood of failure (risk-based testing).
2. **Test levels and ownership**: unit and integration (developers), contract (service owners), E2E (team, small and stable), exploratory (QA and product), UAT (business).
3. **Non-functional targets**: performance, availability, security (ASVS 5.0 level), accessibility (WCAG 2.2 AA), compatibility matrix, data volumes. Taken from the spec (see the ISO/IEC 25010:2023 checklist in `ccs-it-standards-compliance`).
4. **Environments and data**: where each test level runs and with what data.
5. **Automation approach**: frameworks, CI stages, reporting.
6. **Entry and exit criteria** for each stage.
7. **Defect management**: severity definitions, triage cadence, SLAs.

## End-to-end testing

- Cover only critical user journeys (sign-up, login, checkout, core workflow). Aim for tens of tests, not hundreds.
- Tools: Playwright (preferred for web), Cypress, Selenium for legacy; Appium, Detox, Maestro, XCUITest, Espresso for mobile.
- Stable selectors (`data-testid`, accessible roles and names), never CSS paths or text that changes with copy edits.
- Each test creates its own data via APIs and cleans up; no dependence on test order.
- Use auto-waiting and web-first assertions; never fixed sleeps.
- Run in CI against an ephemeral or staging environment; capture traces, screenshots and video on failure (`trace: 'retain-on-failure'`). No blanket retries (`retries: 0`, per `ccs-ci-cd`); quarantine an intermittently failing test with a work item under the `ccs-test-driven-development` flaky policy and reproduce it with `--repeat-each=20`.
- Shard across CI jobs (`--shard=1/4` on each of four jobs) so the PR-blocking E2E smoke subset fits the 10-minute PR pipeline budget in `ccs-ci-cd`; run the full suite on merge to main or nightly.

```ts
test('checkout shows the order total', async ({ page }) => {
  await page.goto('/cart');
  await page.getByRole('button', { name: 'Pay now' }).click();
  await expect(page.getByTestId('total')).toHaveText('Total: 42.00');   // web-first assertion, auto-waits
});
```

## Contract testing

- For service-to-service APIs owned by different teams, use consumer-driven contracts (Pact) or schema-based verification (OpenAPI with Schemathesis; `oasdiff breaking` to diff OpenAPI versions; `buf breaking` for Protobuf).
- Providers verify contracts in their CI before deploying (Pact `can-i-deploy` as a pipeline gate); break the build on incompatibility.

## Performance testing

See `ccs-performance` for profiling. Test types:

| Type | Goal | Typical duration |
| --- | --- | --- |
| Load | Meets SLOs at expected peak | 15 to 60 minutes |
| Stress | Find breaking point and failure mode | Ramp until failure |
| Spike | Survive sudden bursts | Short bursts |
| Soak/endurance | Find leaks and degradation | 4 to 24 hours |
| Volume | Behaviour with production-scale data | Varies |

- Tools: k6, Gatling, Locust, JMeter.
- Workload model from production analytics: request mix, think time, payload sizes, data cardinality.
- Pass/fail on SLO thresholds, not on eyeballing graphs. Use an open model (`ramping-arrival-rate`) so a slow server cannot throttle the offered load; report p95 and p99, never averages alone.
- Run before major releases and after architectural changes; keep scripts in the repo; run a short baseline in the pipeline and compare with the last release.

```js
export const options = {
  scenarios: { peak: { executor: 'ramping-arrival-rate', startRate: 10, timeUnit: '1s',
    preAllocatedVUs: 50, maxVUs: 200,
    stages: [{ target: 100, duration: '5m' }, { target: 100, duration: '20m' }, { target: 0, duration: '2m' }] } },
  thresholds: { http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<500', 'p(99)<1200'] },
};
```

## Resilience and chaos testing

- Verify graceful degradation: kill pods, inject latency and errors into dependencies, exhaust connection pools, fail over databases, drop a zone.
- Tools: Chaos Mesh, LitmusChaos, AWS Fault Injection Service, Azure Chaos Studio, Gremlin, Toxiproxy for local tests.
- Start in staging with a hypothesis ("if the payment provider times out, orders queue and no user sees a 500"), define abort conditions, observe, fix, repeat.
- Run game days for critical services at least twice a year, including restore-from-backup drills.

## Accessibility testing

- Target WCAG 2.2 level AA.
- Automated: axe-core (via Playwright, Cypress, jest-axe, Storybook a11y addon), Lighthouse, Pa11y in CI. Automation catches roughly a third to over half of issues, so it never replaces the manual pass.
- Manual: keyboard-only navigation of every flow, visible focus, screen reader smoke tests (NVDA or JAWS on Windows, VoiceOver on macOS/iOS, TalkBack on Android), zoom to 200% and 400% reflow, colour contrast checks, reduced motion.
- Accessibility bugs follow normal severity rules; blocking a user from completing a task is high severity. Keep the conformance report for procurement and for EU accessibility law (European Accessibility Act, in force since 28 June 2025).

## AI-enabled features

- Test model-backed behaviour with a versioned evaluation set (golden inputs, expected properties, not exact strings), run on every prompt, model or retrieval change, with pass-rate thresholds in CI (`ccs-genai-engineering`).
- Keep live-model calls out of the default PR pipeline; use recorded fixtures or a stub, and schedule live evaluation nightly.
- Include adversarial cases (prompt injection, cross-tenant retrieval, empty or malformed model output) from `ccs-security-testing` and `ccs-edge-cases`.

## Compatibility testing

- Define a support matrix from analytics (for example the latest two stable versions of Chrome, Edge, Firefox and Safari, plus the previous major mobile OS), screen sizes and API client versions. Review it each quarter.
- Use cloud device farms (BrowserStack, Sauce Labs, Firebase Test Lab) for breadth; test the top configurations in CI.

## Exploratory testing

- Time-boxed sessions (60 to 90 minutes) with a charter ("explore refund flows with partial shipments looking for incorrect totals").
- Record notes, issues found and areas covered. Turn valuable findings into automated tests.

## Test data management

- Prefer synthetic data generated with seeded factories (Faker and equivalents).
- If production-like distributions are needed, use irreversibly anonymized subsets approved by the data owner; never raw production personal data.
- Keep reference data (currencies, tax rules, product catalogues) versioned in the repo.
- Provide data seeding scripts for every environment; tests create their own transactional data.

## Environments

| Environment | Purpose | Data | Deploys |
| --- | --- | --- | --- |
| Local | Development, unit and integration tests | Synthetic, containers/emulators | Developer |
| Ephemeral/preview | PR validation, E2E | Synthetic, seeded | Pipeline per PR |
| Dev/integration | Integration across services | Synthetic | Pipeline on main |
| Staging/pre-prod | Release validation, performance, DAST, UAT | Synthetic or anonymized, production-like volume | Pipeline, same artifact as prod |
| Production | Users | Real | Pipeline with approvals |

Staging mirrors production configuration (versions, topology, feature flags) as closely as cost allows. Configuration differences are documented.

## Defect management

| Severity | Definition | Response |
| --- | --- | --- |
| S1 Critical | Outage, data loss or corruption, security breach, no workaround | Immediate; incident process |
| S2 High | Major feature broken or wrong results for many users; workaround painful | Fix in current sprint or hotfix |
| S3 Medium | Feature partially broken; reasonable workaround | Scheduled |
| S4 Low | Cosmetic, minor inconvenience | Backlog |

A good defect report has: title stating the symptom, environment and version, steps to reproduce, expected vs actual result, evidence (logs, trace IDs, screenshots), severity and impact.

## Release readiness (exit criteria)

A release is ready when:

- [ ] All planned automated tests pass in staging on the release artifact.
- [ ] No open S1/S2 defects; S3 defects reviewed and accepted by the product owner.
- [ ] Performance tests meet SLO thresholds.
- [ ] Security scans clean or exceptions approved; pentest findings for this scope closed or accepted.
- [ ] Accessibility checks pass for changed UI.
- [ ] Migration and rollback rehearsed in staging.
- [ ] Monitoring, alerts and runbook updated; post-deploy smoke test and canary or synthetic checks defined (`ccs-monitoring-alerting`).
- [ ] Release notes and customer communication prepared.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "QA will catch it." | Quality is built in by developers; QA finds what slipped through and improves the system. |
| "We will automate E2E for everything." | Large E2E suites are slow and flaky. Push tests down the pyramid. |
| "Load testing is only for big launches." | Every architectural change can shift capacity. Keep a baseline load test in the pipeline. |
| "Rerun the flaky E2E until it passes." | A test that needs a rerun hides a race or a data dependency. Quarantine it with a ticket and a deadline. |
| "Staging is different from prod anyway." | Then fix the differences that matter. Testing in an unrepresentative environment proves little. |
