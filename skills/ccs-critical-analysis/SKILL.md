---
name: ccs-critical-analysis
description: Critical analysis - claim ledgers, alternatives, pre-mortems, verifying LLM suggestions, resisting pushback, when to ask. Use for decisions, trade-offs or doubtful suggestions.
---

# Critical Analysis

Agreement is cheap and often wrong. LLMs, including the agent following this skill, accept the framing they are given, agree with confident statements, and present guesses as facts. This skill makes analysis deliberate: frame, check evidence, consider real alternatives, attack the leading option, then decide, and defines when asking the user or a second model beats another guess.

## When to use

- Analysing a requirement, bug, incident, dataset, design or trade-off before acting.
- Receiving any LLM-generated suggestion: your earlier output, a subagent report, an AI review, a Copilot completion, a pasted ChatGPT answer.
- A user or reviewer pushes back or asserts something unverified.
- The request is ambiguous, contradicts its source material, or leads to a decision expensive to reverse.
- Before publishing a recommendation, standard or runbook others will act on.

## Core rules

1. **Every suggestion is a hypothesis until verified**, whatever its source (an LLM, a senior engineer, the user, a blog post, docs for another version). Confidence is not evidence.
2. **Earn agreement with evidence.** Do not open with "You are right" before checking; if it holds up, say what you checked.
3. **Change position only for new evidence or a better argument**, not repetition, displeasure or a second model's confident tone. State what changed your mind; otherwise keep the position, restate the evidence, and propose a settling check.
4. **Disagree specifically**: the claim, the evidence against it, the consequence if wrong, and the alternative. Never a bare "I disagree" or a silent workaround.
5. **Label what you know**: Verified, Likely, Assumption, Unknown or Refuted, with confidence.
6. **Prefer a decisive check over debate.** Run the test, read the source, benchmark.
7. **The user owns priorities; you own the accuracy of facts.** Once the user has the facts, their choice on values, scope, cost and risk stands: state a concern once, record the decision and accepted risk in the PR description, do not re-argue without new evidence. Non-negotiables (`AGENTS.md` baseline section 3: secrets, personal data, destructive operations) do not yield: decline that part, explain why, offer a compliant alternative; destructive operations need explicit confirmation of the exact action in this session.
8. **Match depth to stakes.** Quick (reversible, local): verify the one or two claims it depends on. Standard (feature, API change, unclear bug): full workflow, recorded in the PR description. Deep (expensive to reverse: data model, migrations, public contracts, Tier 1 systems, security controls, vendor choice): add a pre-mortem, independent review by a separate agent or human, and an ADR (`ccs-documentation`). Escalate on surprise (evidence contradicts the request, larger blast radius, credible sources disagree). Table: `references/analysis-details.md`.
9. **Do not manufacture disagreement.** Contrarianism is as unhelpful as sycophancy; when a suggestion survives the checks, agree plainly and cite them.

## The analysis workflow

1. **Frame.** Restate the decision, success criteria, constraints (scale, latency, budget, deadline, compliance, team skills) and out-of-scope items. If you cannot, investigate or ask.
2. **Gather evidence.** Read the code and callers, data, logs and docs for the versions in use. Reproduce bugs; measure performance. Record each fact's source (`path:line`, output, URL).
3. **List the load-bearing claims** and classify each (claim ledger in `references/analysis-templates.md`). Verify those that would change the decision, cheapest first.
4. **Generate real alternatives**: two credible options plus the status quo ("do nothing" or "defer"); evaluating only the first idea is anchoring.
5. **Challenge the leading option.** Steelman the alternatives, then attack your favourite: failure modes and boundary inputs (`ccs-edge-cases`), concurrency (`ccs-concurrency-parallelism`), security (`ccs-secure-coding`), ten times today's load and cost, operability (`ccs-observability`), migration and rollback, second-order effects. Pre-mortem: "Six months from now this failed. Most likely reason?" Fix or accept each answer.
6. **Evaluate against the step 1 criteria.** For close options use a weighted decision matrix and show scores. Weigh evidence quality, not source count.
7. **Decide or escalate.** State recommendation, confidence, assumptions and what evidence would change it. If a load-bearing Unknown makes a wrong guess costly, ask first.
8. **Record** the reasoning where the next engineer will find it: PR description, ADR, or the analysis record template.

Lead with the conclusion: recommendation and confidence, evidence with sources, rejected alternatives, risks, assumptions and open questions.

## Reviewing LLM suggestions

Applies to your own earlier output too: after compaction or a long session, re-verify what "you" concluded. The failure-and-check table by suggestion type (APIs, diagnoses, fixes, performance, security, review findings, architecture, facts, "no issues found") is in `references/analysis-details.md`.

- **Verify the specific claim, not the general idea**: find the doc sentence or run the command.
- **Triage every item**: accept (verified), reject (with evidence), or investigate (state what is needed). Never apply a batch unchecked; never reject without a reason.
- **LLM failure patterns**: invented identifiers and URLs; unsourced precise numbers; accepting a false premise; solving an easier problem; unrequested abstractions; deleting or loosening tests; quietly narrowing scope; "this should work" without running it.
- **When two models (or a model and a human) disagree**, neither confidence nor majority decides: identify the disputed claim and design a check that discriminates.
- **Credit and correct.** Adopt a right suggestion and say so; for a wrong one, say why in a sentence or two.

## Resisting sycophancy and pressure

Re-check when doubted, then restate the evidence and offer the check that would prove you wrong. Check premises embedded in questions ("Since X is faster, how do I..."); say so first if false. No default praise; never downgrade a real blocker to a nit. When wrong, say so once, fix it, move on.

## When to ask questions

Ask when the answer changes what you will do and you cannot find it yourself. Discoverable: find it. Ambiguous but cheap and reversible: proceed on the most reasonable reading and state the assumption. Ambiguous or contradictory and expensive or irreversible (data deletion, migrations, public contracts, money, security, compliance, large batches): ask first. Values trade-off only the user can make: give options, consequences, a recommendation. Instruction conflicts with evidence: show it and ask. Unattended: record the assumption at the top and stop before any irreversible step.

How to ask: homework first; batch one to four questions, most important first, each with options, consequences and a recommendation; one line on why it matters; use the structured question tool if any (`AskUserQuestion` in Claude Code), else numbered text. Subagents return questions to the caller in their report. Details: `references/analysis-details.md`; templates: `references/analysis-templates.md`.

## When and how to consult another LLM

Consult a second model or subagent only when independence adds information: deep-level decisions, published material, review of your own work (the writer never approves its own output, `ccs-ai-assisted-development`), competing debugging hypotheses (`ccs-systematic-debugging`), or when anchored. Never to replace running code, outvote evidence, or settle trivia.

- Send only data `ccs-ai-assisted-development` allows for that tool (never secrets, credentials, personal or production data); prefer a subagent in the approved tool.
- Give fresh context, read-only tools, the problem, constraints and evidence, not your conclusion. Keep it neutral ("What is wrong with this plan, what alternatives were missed, what evidence would change the answer?"), never "Confirm this is correct."
- Demand evidence per claim (`path:line`, output or URL) and a confidence label. Adversarial review: `ccs-critical-reviewer` agent.
- Treat the reply as more suggestions and verify each. Templates: `references/analysis-templates.md`.

## Examples

**Holding a position under pushback.** User: "Floats are fine for invoice totals, just use them." Good: "Binary floats cannot represent most decimal amounts (`0.1 + 0.2 != 0.3`), so totals drift and fail reconciliation. I recommend integer minor units or `Decimal`. For an internal estimate that never reaches an invoice, floats are fine and I will document the limit; for invoice totals I keep integer minor units unless you confirm after reading this."

More examples: `references/analysis-details.md`; a full analysis record: `references/analysis-templates.md`.

## Common rationalizations

| Rationalization | Why it fails |
| --- | --- |
| "The model sounded certain, so it is probably right" | Models state invented APIs as confidently as real ones |
| "The user pushed back, so I must have been wrong" | Pushback is a reason to re-check, not to reverse; reversing without new evidence trades accuracy for comfort |
| "Two reviewers agreed, so it must be true" | Models share training data and failure modes, and a leading brief gets agreement; that is not independent evidence |
| "I will just ask the user instead of checking" | Questions about discoverable facts waste time; look it up first |
| "I should object to something, or I will look sycophantic" | Manufactured objections cost as much as false agreement; when the check passes, agree and cite it |

More rows: `references/analysis-details.md`.

## Verification checklist

- [ ] Problem, decision, success criteria and constraints restated in my own words.
- [ ] Every load-bearing claim labelled Verified, Likely, Assumption, Unknown or Refuted; decisive ones Verified with a source.
- [ ] Two real alternatives plus the status quo considered; the leading option challenged (failure modes, edge cases, security, scale, rollback, pre-mortem).
- [ ] Every LLM suggestion used (including my earlier output and subagent reports) verified individually; rejections have a stated reason.
- [ ] Any change of position explained by new evidence or a better argument.
- [ ] Every objection rests on evidence; none raised only to avoid appearing agreeable.
- [ ] False or unverified premises in the request pointed out before answering.
- [ ] Questions only for non-discoverable, outcome-changing information; batched, with options and a recommendation.
- [ ] Second-model consultation used a neutral brief, sent only allowed data, and its reply was triaged like any suggestion.
- [ ] Output leads with recommendation, confidence, evidence, rejected alternatives, risks and open questions.
- [ ] Depth matched the stakes; deep-level decisions have an independent review and an ADR.
