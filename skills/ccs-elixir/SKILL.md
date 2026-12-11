---
name: ccs-elixir
description: Elixir coding standard - Mix projects, mix format and Credo, Dialyzer typespecs, naming, pattern matching and pipelines, tagged tuples and with for error handling, let it crash and OTP supervision trees, GenServer, Task and Registry usage, Phoenix and LiveView conventions, Ecto changesets, queries and migrations, Oban background jobs, security with Sobelow, testing with ExUnit and Mox, telemetry and performance. Use when writing, reviewing, refactoring or setting up Elixir code, Phoenix applications, OTP services or Elixir CI.
---

# Elixir Standard

Clear, functional, fault-tolerant Elixir built on OTP principles. The community Elixir style guide (enforced by `mix format` and Credo) is the foundation.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Latest stable Elixir and OTP; `.tool-versions` (asdf/mise) committed |
| Format | `mix format --check-formatted` |
| Lint | Credo `--strict` |
| Types | Typespecs on public functions; Dialyzer via `dialyxir` in CI (Elixir's set-theoretic type checking warnings enabled as they mature) |
| Security | Sobelow (Phoenix), `mix deps.audit` / `mix hex.audit` |
| Tests | ExUnit, Mox for behaviour-based mocks, ExMachina or plain factories, StreamData for properties |
| Compile | `mix compile --warnings-as-errors` |

## Naming and style

- Modules `PascalCase` (`Billing.Invoices`); functions and variables `snake_case`; atoms `:snake_case`.
- Predicate functions end with `?` (`valid?/1`); functions that raise end with `!` (`fetch!/1`) and should have a non-raising counterpart returning tagged tuples.
- Guard-safe predicates start with `is_` (`is_positive/1` defined with `defguard`).
- Pipelines (`|>`) start with a bare value and contain at least two steps; do not pipe into anonymous functions or case statements in ways that hurt readability.
- Pattern match in function heads; keep function clauses grouped and ordered from specific to general.
- `@moduledoc` and `@doc` for public modules and functions with doctests where helpful; `@moduledoc false` for internals.

## Error handling

- Return tagged tuples for expected outcomes: `{:ok, value}` / `{:error, reason}`. Reasons are atoms or structured error structs, not strings.
- Use `with` to chain operations that return tagged tuples; handle all error shapes in `else` or let them pass through.
- Raise exceptions only for unexpected situations or in bang functions.
- **Let it crash**: do not defensively rescue everything; let supervised processes crash and restart into a known good state. Rescue only at boundaries where you can do something meaningful (translate to an HTTP error, retry an external call).

```elixir
def request_refund(tenant_id, order_id, now \\ DateTime.utc_now()) do
  with {:ok, order} <- Orders.fetch(tenant_id, order_id),
       :ok <- ensure_within_window(order, now),
       {:ok, refund} <- Refunds.create(order) do
    {:ok, refund}
  end
end

defp ensure_within_window(%Order{placed_at: placed_at}, now) do
  if DateTime.diff(now, placed_at, :day) <= 30, do: :ok, else: {:error, :refund_window_expired}
end
```

## OTP

- Design supervision trees deliberately: group related processes, choose strategies (`:one_for_one`, `:rest_for_one`, `:one_for_all`), set restart intensity.
- Use processes for runtime concerns (state, concurrency, fault isolation), not for code organisation. A module of pure functions does not need a GenServer.
- GenServer: keep callbacks thin; put logic in pure functions; avoid long blocking work in `handle_call` (it blocks callers); set call timeouts; use `handle_continue` for post-init work.
- Avoid single GenServer bottlenecks for hot paths; use ETS, partitioned processes, or `Registry`.
- `Task.Supervisor.async_nolink` for supervised concurrent work; `Task.async_stream` with `max_concurrency` and `timeout` for bounded parallel processing.
- Name processes via `Registry` or `{:via, ...}` rather than global atoms created from user input (atoms are never garbage collected: never `String.to_atom/1` on input; use `String.to_existing_atom/1`).

## Phoenix

- Contexts (bounded modules like `Billing`, `Accounts`) own business logic and Ecto access; controllers and LiveViews call contexts only.
- Validate and cast params via changesets or embedded schemas; never pass raw params into queries.
- Authorization in contexts or plugs, scoped to the current user/tenant (`Billing.get_invoice!(scope, id)` with Phoenix 1.8 scopes).
- LiveView: keep socket assigns small; use streams for large collections; handle `handle_event` input as untrusted; do heavy work asynchronously (`assign_async`, `start_async`).
- JSON APIs with consistent error rendering (fallback controller mapping `{:error, reason}` to status codes).

## Ecto

- Changesets for all writes with `cast`, `validate_*`, and database constraints mirrored with `unique_constraint`, `foreign_key_constraint`, `check_constraint`.
- Queries composed with `Ecto.Query`; always parameterized (`^value`); `fragment` only with interpolation through `?` placeholders.
- Preload associations explicitly to avoid N+1; use `Repo.stream` within transactions or chunked queries for large datasets.
- `Ecto.Multi` for multi-step transactions.
- Migrations reversible; safe for zero downtime (concurrent indexes with `@disable_ddl_transaction`, staged NOT NULL); `excellent_migrations` checks.

## Background jobs

- Oban for persistent jobs: idempotent workers, unique jobs where needed, max attempts and backoff, job args as JSON-safe IDs.

## Security

- Sobelow clean; CSRF protection on browser pipelines; secure cookies; CSP headers via `put_secure_browser_headers`.
- Never `Code.eval_string` or `:erlang.binary_to_term/1` on untrusted input (`[:safe]` still decodes executable terms such as funs); if unavoidable use `Plug.Crypto.non_executable_binary_to_term(bin, [:safe])`, and prefer JSON or signed tokens.
- Escape output (HEEx does by default; `raw/1` only with sanitized content).
- Secrets via runtime config (`config/runtime.exs`) from environment; never compiled into releases.
- Rate limiting (Hammer or plug-based) on public endpoints.

## Testing

- ExUnit with `async: true` wherever tests do not share global state; Ecto SQL Sandbox for DB isolation.
- Mox with behaviours for external services; avoid mocking modules you own when a pure function test suffices.
- `describe` blocks per function; doctests for examples; StreamData property tests for pure logic.
- LiveView tests with `Phoenix.LiveViewTest`.

## Observability and performance

- `:telemetry` events, `opentelemetry` instrumentation for Phoenix, Ecto, Oban; LiveDashboard secured in production.
- Structured JSON logging (`LoggerJSON`); metadata for request IDs.
- Profile with `:fprof`, `:eprof`, `eflame`; watch process mailboxes and memory; avoid large binaries copied between processes.

## Review checklist

- [ ] `mix format`, Credo strict, Dialyzer, Sobelow clean; compiled with warnings as errors.
- [ ] Tagged tuples for expected errors; `with` used clearly; no blanket rescues.
- [ ] Processes used for runtime concerns only; supervised; no atom creation from input.
- [ ] Contexts own logic; changesets validate and mirror DB constraints; queries parameterized.
- [ ] Tests async where possible; external services mocked via behaviours.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Wrap everything in try/rescue to be safe." | It fights OTP. Let supervisors restart processes into a clean state. |
| "A GenServer keeps this module organised." | Processes are for state and concurrency. Unneeded GenServers become bottlenecks. |
| "`String.to_atom` is fine for this param." | Atoms are never collected; attackers can exhaust the atom table and crash the VM. |
