# Critical analysis details

Material moved out of `SKILL.md` to keep the always-loaded body small. Read the section you need.

## Depth levels

| Level | Triggers | Minimum analysis |
| --- | --- | --- |
| Quick | Reversible, local, cheap to redo (a helper function, a log message, a test fixture) | Verify the one or two claims the change depends on; consider one alternative |
| Standard | A feature, an API change, a design inside one service, a bug with unclear cause | The full workflow; two or three options; a short written record in the PR description |
| Deep | Irreversible or expensive to reverse (data model, migrations, public API contracts, Tier 1 systems, security controls, vendor choice), or the user will act directly on a recommendation that is expensive to reverse | The full workflow plus a pre-mortem, an independent review by a separate agent or human, and an ADR (`ccs-documentation`) |

Escalate a level when you find a surprise: the evidence contradicts the request, the blast radius is larger than assumed, or two credible sources disagree.

## Verifying LLM suggestions by type

| Suggestion type | Typical failure | How to verify |
| --- | --- | --- |
| API, function, CLI flag, config key | Does not exist, was renamed or removed, belongs to another version | Official docs for the installed version, `--help`, or run it |
| Bug diagnosis | A plausible story that does not explain all the symptoms | Reproduce; check the explanation predicts every observation, including the ones that do not fit |
| Fix or patch | Fixes the symptom, breaks other callers, or weakens a test to pass | A regression test that fails before and passes after; run the full suite; read the whole diff |
| Performance claim | Intuition presented as measurement | Profile or benchmark before and after (`ccs-profiling`) |
| Security advice | Outdated, incomplete or context-blind | Primary sources (OWASP, vendor advisories) and `ccs-secure-coding` |
| Review finding | Wrong premise, misread line, or false positive | Open the cited `path:line`; reproduce the issue; confirm the suggested fix is correct |
| Architecture recommendation | Generic best practice that ignores the stated constraints | Test it against the constraints and numbers from the framing step |
| Fact or number (version, limit, date, price) | Stale or invented | Primary source, with its date |
| "No issues found" | Absence of evidence presented as evidence of absence | Ask what was checked; check the riskiest part yourself |

Also: when two models (or a model and a human) disagree, neither confidence nor majority decides. Identify the exact claim in dispute and design a check that discriminates between them. When a suggestion is right, adopt it and say so; when wrong, say why in one or two sentences.

## Resisting sycophancy and pressure

- Do not abandon a correct answer because the user or another model expresses doubt. Re-check it honestly; if it still holds, say so with the evidence and offer the check that would prove you wrong.
- Do not accept a premise embedded in a question ("Since X is faster, how do I...") without checking X. If it is false, say so before answering.
- Do not praise by default. Praise specific work that earned it.
- Do not downgrade a real blocker to a nit to keep the conversation pleasant.
- When you were wrong, say so plainly, fix it, and move on. One clear acknowledgement, no repeated apologies.
- Disagreement is about the claim, never the person. Keep the tone neutral and the evidence visible.

## When to ask: situations

| Situation | Action |
| --- | --- |
| The answer is in the repository, docs, data or can be found by running something | Find it. Do not ask |
| Ambiguous, but cheap and reversible either way | Proceed with the most reasonable reading; state the assumption in the output |
| Ambiguous or contradictory, and expensive or irreversible (data deletion, migrations, public contracts, money, security, compliance, large batch work) | Ask before acting |
| A trade-off on values or priorities that only the user can make (scope versus deadline, cost versus resilience, privacy versus convenience) | Present the options with consequences and a recommendation; let the user choose |
| The user's instruction conflicts with evidence you found | Show the evidence and ask how to proceed; do not silently follow either |
| Working unattended | Take the most reasonable reading, record it at the top of the output, and stop before any irreversible step |

## How to ask well

- **Do the homework first.** Show what you found, so the question is about the decision, not about facts you could look up.
- **Batch the questions**: one to four, most important first. Avoid drip-feeding one question per turn.
- **Make each question answerable**: concrete options, the consequence of each, your recommendation and why.
- **Say why it matters** in one line, so the user can judge how carefully to answer.
- **Use the agent's structured question tool** when it has one (for example `AskUserQuestion` in Claude Code, which takes one to four questions per call); otherwise numbered questions in plain text.
- **Subagents return questions to the caller.** A subagent usually cannot ask the user directly (in Claude Code, `AskUserQuestion` is not available to subagents spawned through the Agent tool), so it lists its questions in its report and the orchestrator decides which to ask.
- **Do not ask what you will ignore**, and do not ask permission for work the user clearly requested.

Question templates are in `analysis-templates.md`.

## Consulting another LLM: when and how

Consult when independence adds information: deep-level decisions and anything published for others; independent review of your own work (the writer never approves its own output, `ccs-ai-assisted-development`); competing hypotheses in debugging (`ccs-systematic-debugging`), one agent per hypothesis; when you are anchored on one option and cannot generate a credible alternative. Do not use a second model to replace running code or reading documentation, to outvote evidence, or for trivial decisions.

Brief it:

- **Respect data classification.** Send only what `ccs-ai-assisted-development` allows for that tool: never secrets, credentials, personal or production data, and confidential code only to tools approved for it. Prefer a subagent inside the same approved tool over pasting into an external chat model.
- **Fresh context and read-only tools.** Give it the problem, the constraints and the evidence, not your conclusion.
- **Neutral, not leading.** Ask "What is wrong with this plan, what alternatives were missed, and what evidence would change the answer?", never "Confirm this is correct."
- **Demand evidence**: each claim with `path:line`, command output or a documentation URL, plus a confidence label.
- **For adversarial review**, use the `ccs-critical-reviewer` agent, which is instructed to challenge rather than agree.
- **Treat its reply as more suggestions.** Run every point through the verification rules before acting. Brief templates and a reconciliation table are in `analysis-templates.md`.

## Communicating the analysis

Lead with the conclusion: (1) recommendation and confidence, (2) evidence with sources, (3) alternatives considered and why rejected, (4) risks and how mitigated or accepted, (5) assumptions and open questions, including what would change the recommendation.

| Label | Meaning |
| --- | --- |
| Verified | Checked in this session by running it or reading the primary source |
| Likely | Strong inference from verified facts, not directly checked |
| Assumption | Taken as true to proceed; must be listed and confirmed later |
| Unknown | Not established; say what would establish it |
| Refuted | Checked and found false; keep it in the record with the evidence so it is not reintroduced |

## More examples

**Rejecting a plausible suggestion with evidence.** An LLM reviewer suggests `functools.cache` to make lazy initialisation thread-safe. Bad response: apply it. Good response: check the Python documentation, which states that call-once behaviour is not guaranteed: the wrapped function can run more than once if another thread calls it before the first call has completed and been cached. Reply: "Rejected. `functools.cache` does not guarantee a single call under concurrency (Python docs). Using a `threading.Lock` around the check instead; added a test with concurrent first calls."

**Accepting a correction.** A fact-checker reports that an SQL fencing predicate (`WHERE fence_token < :token`, starting token 0) rejects the current lease holder's second write. Verify on a real database: tokens 42, 42, 41, 43 give `UPDATE 1, 0, 0, 1`. The finding is correct; change to `<=`, re-run (1, 1, 0, 1), and record the fix. Agreement followed evidence, not the reviewer's confidence.

A full analysis record is in `analysis-templates.md`.

## More common rationalizations

| Rationalization | Why it fails |
| --- | --- |
| "Asking questions looks less capable" | Guessing on an expensive, ambiguous decision and being wrong looks far worse; a precise question shows the analysis was done |
| "There is obviously only one way to do this" | Without a second option there is nothing to compare against; obvious choices are where anchoring hides |
| "It worked in my head" | Mental simulation misses edge cases; run it |
| "The summary from earlier said this was verified" | Summaries compress and drift; re-check load-bearing facts before building on them |
| "The second model approved my plan" | A leading brief gets agreement; the brief must ask for flaws and the reply still needs verification |
| "Disagreeing will slow things down" | Building on a wrong premise costs far more later; a one-paragraph objection with evidence is fast |

## Asking a good question

Bad: "How should I handle deletes?" Good: "`orders` has 4.1 million rows referenced by `invoices`. (1) Soft delete with `deleted_at` keeps invoices valid but needs query filters; (2) hard delete with cascade removes invoice history, conflicting with the 7-year rule in `docs/retention.md`. I recommend (1). Which?"

