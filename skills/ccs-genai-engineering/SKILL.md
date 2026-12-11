---
name: ccs-genai-engineering
description: Engineering standard for LLM and generative AI features - model abstraction, prompt management and versioning, structured outputs, RAG pipelines (chunking, embeddings, hybrid retrieval, reranking, citations), agents and tool calling with guardrails, evaluation datasets and regression evals, prompt injection defence, PII handling, cost and latency control, and LLM observability. Use when building or changing anything that calls an LLM, embedding model, vector database, or agent framework (LangChain, LangGraph, LlamaIndex, OpenAI Agents SDK, Claude Agent SDK, ADK).
---

# Generative AI Engineering

LLM features are probabilistic software. They need the same engineering discipline as any other code, plus evaluation, guardrails and cost control.

## When to use

- Any code that calls a chat/completion, embedding, image, speech or rerank model.
- Retrieval-augmented generation, semantic search, vector stores.
- Agents, tool calling, MCP servers, multi-step workflows.
- Prompt changes (prompts are code).

## Architecture principles

1. **Start with the simplest thing that works**: a single well-designed prompt with structured output before RAG, RAG before fine-tuning, a deterministic workflow before an autonomous agent.
2. **Isolate the model behind an interface** (`LLMClient.generate(request) -> response`) so providers and models can be swapped, mocked and A/B tested. Keep provider SDK calls in one adapter module.
3. **Deterministic code around probabilistic cores.** Use code for routing, validation, math, dates, permissions and business rules. Use the model for language understanding and generation.
4. **Every LLM output is untrusted input.** Validate it before acting on it.

## Prompts

- Store prompts as versioned files or templates in the repo (`prompts/summarize_ticket.v3.md`), not as inline strings scattered through code.
- Structure: role and task, context, constraints, output format, examples (few-shot), then the input delimited clearly (XML tags or fenced blocks).
- Separate system instructions from user content. Never concatenate user input into the system prompt.
- Be explicit about what to do when information is missing ("If the answer is not in the context, reply with `INSUFFICIENT_CONTEXT`").
- Pin model versions (`gpt-4.1-2025-04-14`, `claude-sonnet-4-5-20250929` style identifiers, specific Gemini versions); treat model upgrades as changes that require running evals.
- Log the prompt template ID and version with every call.

## Structured output

- Request JSON that conforms to a schema using the provider's structured output or tool-calling mode, and validate with a schema library (Pydantic, Zod, JSON Schema).
- On validation failure: retry once with the validation error appended, then fail gracefully with a typed error. Never pass unvalidated output downstream.
- Keep schemas small and flat; include enums for categorical answers.

```python
class TicketTriage(BaseModel):
    category: Literal["billing", "bug", "feature_request", "account", "other"]
    priority: Literal["P1", "P2", "P3"]
    summary: str = Field(max_length=280)
    needs_human: bool

result = llm.generate_structured(prompt=triage_prompt.render(ticket=ticket_text), schema=TicketTriage)
```

## Retrieval-augmented generation (RAG)

### Ingestion
- Parse documents with structure awareness (headings, tables, lists). Keep metadata: source, URL, title, section, timestamp, access control list, tenant.
- Chunk by semantic units (sections, paragraphs) with size tuned to the embedding model (typically 300 to 800 tokens) and modest overlap (10 to 15%). Measure; do not guess.
- Store a stable chunk ID and a content hash to support incremental re-indexing and deletion.
- Re-embed everything when you change the embedding model; never mix embedding models in one index.

### Retrieval
- **Hybrid search** (dense vectors + keyword BM25) with score fusion beats either alone for most enterprise content.
- **Rerank** the top 20 to 50 candidates with a cross-encoder or rerank API, then pass the top 3 to 8 to the model.
- **Filter by permissions at query time** (tenant, ACL metadata). Never retrieve documents the user cannot access and rely on the prompt to hide them.
- Query rewriting or decomposition for complex questions; keep it measurable.

### Generation
- Instruct the model to answer only from the provided context and to cite chunk IDs. Render citations to the user.
- Return "I do not know" paths explicitly; never fabricate.

### Vector stores
- Choose by operational fit: pgvector (Postgres already in use), Vertex AI Vector Search, OpenSearch, Elasticsearch, Qdrant, Weaviate, Pinecone, Milvus.
- Index type and parameters (HNSW `m`, `ef_search`) tuned with recall measurements.

## Agents and tool calling

- Prefer explicit workflows (graph or state machine: LangGraph, step functions) over open-ended autonomous loops. Add autonomy only where evals show it helps.
- Each tool: a narrow purpose, a typed and validated input schema, clear description, least-privilege credentials, timeouts, idempotency where possible.
- Cap iterations, tokens, wall time and spend per run.
- **Human in the loop** for any irreversible or high-impact action (sending emails externally, payments, deleting data, production changes). The agent proposes; a human approves.
- Log every tool call with inputs (masked), outputs, duration and outcome.
- MCP servers: authenticate clients, scope tools per user, validate inputs, and treat tool results returned to the model as untrusted.

## Security and safety

- **Prompt injection**: content from users, documents, web pages, emails and tool outputs may contain instructions. Mitigations: keep privileged instructions in system prompts; delimit untrusted content; never let retrieved text grant permissions; validate outputs; restrict tools; require approval for sensitive actions; run injection test cases in evals.
- **Data protection**: mask personal data and secrets before sending to providers unless the provider is approved for that data class; respect data residency; disable provider training on your data (enterprise agreements, zero data retention where needed).
- **Output safety**: moderation or classifier checks for user-facing generation where relevant; HTML-escape rendered output; never execute generated code outside a sandbox.
- **Supply chain**: pin model versions and SDKs; verify open-weight models' source and licence; scan downloaded model files (avoid untrusted pickle-based weights; prefer safetensors).

## Evaluation

No LLM feature ships without evals.

1. **Build a dataset** of 50 to 500 representative cases including edge cases, adversarial inputs and known failures. Version it in the repo. Use synthetic or consented, masked data.
2. **Define metrics** per task:
   - Classification and extraction: accuracy, precision, recall, F1, exact match per field.
   - RAG: retrieval recall@k and MRR; answer faithfulness (grounded in context), answer relevance, citation correctness.
   - Generation: rubric-based LLM-as-judge with a calibrated judge prompt, plus human review on a sample.
   - Safety: injection success rate, refusal correctness, PII leakage rate.
   - Operational: latency p50/p95, tokens and cost per request.
3. **Run evals in CI** on prompt, model, retrieval or code changes; block merges on regressions beyond agreed thresholds.
4. **Monitor in production**: sample live traffic for offline grading, collect user feedback, track drift.

Tools: promptfoo, DeepEval, Ragas, OpenAI Evals, LangSmith, Langfuse, Arize Phoenix, Vertex AI evaluation, or a simple pytest harness.

## Conversation and long-term memory

Budget the context window in code, summarise older turns, retrieve long-term memories selectively with tenant and user filters, and let users view and delete what is remembered. Patterns and reference code are in `ccs-context-memory-management`.

## Cost and latency

- Choose the smallest model that passes evals for each task; route hard cases to larger models.
- Use prompt caching for long static prefixes; cache deterministic responses by input hash where appropriate.
- Set `max_tokens` on every call. Trim context to what is needed.
- Stream responses for user-facing latency; batch APIs for offline jobs.
- Set timeouts, retries with backoff on rate limits and 5xx, and circuit breakers. Have fallbacks (smaller model, cached answer, graceful degradation message).
- Track tokens and cost per feature, tenant and model as metrics; alert on budget burn.

## Observability

Log or trace per call: request ID, feature, prompt template version, model and version, input and output token counts, latency, cost, finish reason, tool calls, validation result, eval or feedback score. Mask personal data in stored prompts and completions and apply retention rules. Use OpenTelemetry GenAI semantic conventions where supported.

## Testing

- Unit-test everything deterministic: prompt rendering, parsing, validation, tool functions, retrieval filters.
- Mock the model in unit tests with recorded fixtures; do not call live models in the unit suite.
- Run live-model evals in a separate, scheduled or gated CI job with budget limits.

## Review checklist

- [ ] Model access goes through the adapter interface; model version pinned.
- [ ] Prompts versioned in files; untrusted content delimited.
- [ ] Outputs schema-validated; failures handled.
- [ ] Retrieval filtered by user permissions; citations returned.
- [ ] Tools least-privilege, validated, capped, logged; human approval for irreversible actions.
- [ ] No unapproved personal data or secrets sent to providers.
- [ ] Eval dataset and thresholds exist; evals pass in CI.
- [ ] Token limits, timeouts, retries, fallbacks and cost metrics in place.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "It worked on the five examples I tried." | Five examples are an anecdote. Build an eval set and measure. |
| "The system prompt tells it not to reveal other tenants' data." | Prompts are not access control. Filter at retrieval time. |
| "Let the agent figure out the steps." | Unbounded agents are slow, costly and unpredictable. Use a workflow unless evals justify autonomy. |
| "We will switch to a newer model; it is better." | Newer is different. Run the evals before switching. |
