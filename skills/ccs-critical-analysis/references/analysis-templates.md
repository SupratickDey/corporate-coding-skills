# Critical analysis templates

Templates and worked examples for `ccs-critical-analysis`. Copy what fits; delete sections that add nothing for a Quick-level decision.

## 1. Analysis record

Use for Standard and Deep decisions. Paste into the PR description, a design doc or an ADR (`ccs-documentation`).

```markdown
# Analysis: <decision in one line>

## Recommendation
<One or two sentences.> Confidence: <Verified | Likely | Assumption | Unknown>.

## Problem framing
- Decision to make:
- Success criteria (measurable):
- Constraints (scale, latency, budget, deadline, compliance, team):
- Out of scope:

## Evidence
| Fact | Source (path:line, command output, doc URL) | Status |
| --- | --- | --- |

## Options considered
| Option | Summary | Pros | Cons | Reversibility |
| --- | --- | --- | --- | --- |
| A (status quo) | | | | |
| B | | | | |
| C | | | | |

## Challenge of the leading option
- Failure modes:
- Edge cases (ccs-edge-cases):
- Security and data protection:
- Scale and cost at 10x:
- Operability and rollback:
- Pre-mortem ("it failed in six months because..."):

## Decision matrix (only when options are close)
| Criterion | Weight | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Total | | | | |

## Risks and mitigations
| Risk | Likelihood | Impact | Mitigation or acceptance |
| --- | --- | --- | --- |

## Assumptions and open questions
- Assumption:
- Open question (owner, needed by):
- What would change this recommendation:
```

## 2. Claim ledger

List every claim the conclusion rests on. Verify the decisive ones first, cheapest check first.

| # | Claim | Source of the claim | Status | Evidence or check | Decisive? |
| ---: | --- | --- | --- | --- | --- |
| 1 | The service handles 2,000 requests per second at p99 under 200 ms | LLM suggestion | Unknown | Load test in staging (`ccs-quality-assurance`) | Yes |
| 2 | Library X supports streaming uploads in v4 | Subagent report | Verified | v4 API reference, `upload_stream` method | Yes |
| 3 | Only the billing service reads this table | Engineer's memory | Likely | `rg "orders_legacy"` across repositories shows one reader | Yes |
| 4 | Users rarely change their time zone | Assumption | Assumption | Product analytics query, owner: product | No |

Status values: Verified, Likely, Assumption, Unknown, Refuted. A decision should not rest on a decisive claim that is still Unknown.

## 3. Pre-mortem prompts

Answer each in one line; turn every credible answer into a mitigation, a test, or an explicitly accepted risk.

- It is six months later and this change was rolled back. What was the most likely reason?
- What input, load pattern or timing did we not test?
- Which other team or system depended on the old behaviour?
- What did this make harder to change later?
- What would an attacker try first?
- What happens on the second run, the retry, the partial failure, the restore from backup?
- Which assumption, if false, invalidates the whole design?

## 4. Triage of LLM suggestions or review findings

| # | Suggestion | Verdict | Evidence | Action |
| ---: | --- | --- | --- | --- |
| 1 | Use `functools.cache` for thread-safe lazy initialisation | Reject | Python docs: call-once behaviour is not guaranteed | Use a lock; add a concurrent first-call test |
| 2 | Fencing predicate should be `fence_token <= :token`, not `<` | Accept | PostgreSQL 16 run: tokens 42, 42, 41, 43 gave 1, 0, 0, 1 with `<` | Changed; re-run gives 1, 1, 0, 1 |
| 3 | Add a cache in front of the pricing API | Investigate | No latency measurements yet | Profile first (`ccs-profiling`); decide after |

Every row has a verdict and evidence. "Accept all" and "reject all" are not triage.

## 5. Questions to the user

### Choice with a recommendation

```text
<What you found, in one or two sentences, with the source.>

Options:
1. <Option> - <consequence>. (Recommended: <reason>)
2. <Option> - <consequence>.
3. <Option> - <consequence>.

Which do you want? This decides <what it changes>.
```

### Conflict between the instruction and the evidence

```text
You asked for <instruction>. I found <evidence, with source>, which means <consequence>.
Options: (1) proceed as asked and accept <risk>; (2) <alternative>; (3) <alternative>.
I recommend (2) because <reason>. How do you want to proceed?
```

### Unverified premise

```text
Before I answer: the question assumes <premise>. I checked <source> and found <what is actually true>.
If <premise> still matters for your case, tell me where it comes from; otherwise here is the answer for <corrected framing>.
```

### Rules

- One to four questions per message, most important first.
- Each question offers concrete options and says why it matters.
- Never ask for anything the repository, documentation or a command can answer.

## 6. Briefs for consulting another LLM

Before sending any brief, remove everything the receiving tool is not approved for (`ccs-ai-assisted-development`): secrets, credentials, personal or production data, and confidential code unless the tool is approved for it.

### Independent second opinion

```text
Goal: independently assess the options for <decision>. Do not assume any option is preferred.
Context: <problem framing, constraints, relevant files and data>. You have read-only access.
Questions:
1. Which option best meets the success criteria, and why?
2. What options are missing?
3. What are the strongest arguments against each option?
4. Which claims below are wrong or unverified? <claim ledger without statuses>
Output: findings with evidence (path:line, command output or documentation URL) and a confidence label
(Verified, Likely, Assumption, Unknown, Refuted) for every claim. Maximum 400 words.
```

Do not include your recommendation or your reasoning; a brief that reveals the expected answer tends to get it back.

### Adversarial review (the `ccs-critical-reviewer` agent)

```text
Goal: find the strongest reasons this plan will fail or is wrong. Agreement is not useful output.
Plan: <the plan or decision, with its stated assumptions>
Context: <files, constraints, data>
Return, verdict first: a verdict (proceed, proceed with changes, stop and ask), load-bearing claims
with your verification status, challenges ranked by severity, alternatives not considered,
and questions only the user can answer.
```

### Fact-check of published material

```text
Goal: verify every factual claim in <files> against primary sources or by running it.
For each claim that is wrong or unverifiable, return: path:line, the claim, the evidence, and a corrected replacement.
Also list what you verified and what you could not check. You are read-only.
```

## 7. Reconciling disagreement

When two sources (models, people, documents) disagree, fill this in before deciding.

| Disputed claim | Source A says | Source B says | Discriminating check | Result | Decision |
| --- | --- | --- | --- | --- | --- |
| Go data races are undefined behaviour | Draft skill: yes, like C and C++ | Fact-checker: no, limited outcomes | Read the Go memory model for the installed version | Go: limited outcomes; multi-word races can corrupt memory | Corrected the skill |

Rules:

- Name the exact claim; vague disagreement cannot be checked.
- Prefer a check that one side predicts will pass and the other predicts will fail.
- Primary sources and executed code outrank secondary sources, and both outrank confidence or majority.
- If no check is possible, present both positions with their evidence and let the decision owner choose.

## 8. Responses that disagree professionally

```text
I do not think <claim> holds here. <Evidence, with source.> If we do <suggestion>, <consequence>.
I suggest <alternative> instead. If you have <kind of evidence> that points the other way, I will re-check.
```

```text
I re-checked after your comment. <What you re-checked and how.> The result is the same: <finding>.
To settle it, we could <decisive check>. Want me to run it?
```

```text
You are right; I was wrong about <claim>. <Evidence that changed your mind.> I have changed <what> and re-run <check>: <result>.
```

## 9. Worked example: an LLM-suggested schema change

This is a hypothetical scenario; the numbers and file names illustrate the method and do not refer to a real system.

**Request:** "ChatGPT says we should store user preferences as a JSONB column instead of the `user_preferences` table. Do it."

**Frame.** Decision: storage model for preferences. Criteria: query patterns stay fast, data integrity holds, migration is safe. Constraints: 3.2 million users.

**Claim ledger.**

| Claim | Status | Check |
| --- | --- | --- |
| JSONB is faster for our reads | Unknown | `EXPLAIN ANALYZE` on the top three queries in staging |
| No other system reads `user_preferences` | Refuted | `rg user_preferences` found the nightly analytics export |
| Preference keys are a small, fixed set | Verified | Schema has 14 columns with check constraints |

**Alternatives.** (A) Keep the table. (B) Move to JSONB. (C) Keep the table and add a JSONB column only for rarely used, unstructured settings.

**Challenge of B.** The check constraints on 14 typed columns would move into application code; the analytics export breaks; a backfill of 3.2 million rows needs batching and a dual-write period (`ccs-database-design`).

**Result.** The top three queries already run under 2 ms on the indexed table, so the performance argument does not apply.

**Reply to the user.**

```text
I recommend not moving to JSONB. The current table keeps 14 typed, constrained columns, our top
three queries run under 2 ms (EXPLAIN ANALYZE in staging), and the nightly analytics export reads
the table directly (jobs/export_prefs.sql:12), so a switch would break it. If the goal is room for
new, unstructured settings, option C adds a JSONB column for those only. Do you want C, or is there
another reason for the switch that I should weigh?
```

The suggestion was treated as a hypothesis, checked against the evidence, and answered with a recommendation and one focused question.
