---
name: ccs-ruby
description: Ruby and Rails standard - Bundler, RuboCop, idioms, error handling, typing, ActiveRecord, RSpec. Use when writing or reviewing Ruby.
---

# Ruby and Rails Standard

Expressive, conventional Ruby. The community Ruby Style Guide and Rails Style Guide (enforced by RuboCop) are the foundation. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Ruby 3.4+ (4.0 is current; 3.3 is legacy maintenance, EOL 2027-03-31, 3.2 is EOL); YJIT enabled in production; `.ruby-version` committed |
| Dependencies | Bundler with `Gemfile.lock` committed; pessimistic constraints (`~>`) |
| Style and lint | RuboCop with `rubocop-rails`, `rubocop-rspec`, `rubocop-performance`; `standard` is an acceptable preset |
| Types | Sorbet (`typed: strict` for new files) or RBS + Steep, where the team adopts typing |
| Security | Brakeman (Rails), `bundler-audit` |
| Tests | RSpec (or Minitest consistently), FactoryBot, SimpleCov |

## Style and idioms

- `snake_case` methods, variables, files; `PascalCase` classes and modules; `SCREAMING_SNAKE_CASE` constants.
- `# frozen_string_literal: true` at the top of every file.
- Predicate methods end with `?`; dangerous (mutating or raising) variants end with `!`.
- Two-space indentation; no `then` on multi-line `if`; guard clauses (`return unless valid?`).
- Prefer `each`, `map`, `select`, `reduce` over `for`; `&:symbol` shorthand for simple blocks.
- Keyword arguments for methods with more than two parameters or boolean flags.
- Avoid monkey-patching core classes; use refinements if absolutely necessary.
- Avoid `method_missing` metaprogramming in application code; if used, implement `respond_to_missing?`.
- Small classes and methods (RuboCop metrics as guides, not goals).

## Errors

- Raise specific exception classes (`class PaymentDeclined < StandardError; end`) grouped under a module base error.
- Rescue `StandardError` subclasses you can handle; never `rescue Exception`; never bare `rescue` returning `nil` silently.
- Re-raise with context: `raise RefundError, "refund failed for #{order.id}"` (Ruby attaches `cause` automatically).
- Use `ensure` for cleanup or block-based resource APIs (`File.open(path) { |f| ... }`).

## Rails conventions

- Run a Rails series still inside the maintenance policy (bug fixes 1 year, security fixes 2 years after the first release of the series); upgrade before it lapses.
- **Skinny controllers**: authenticate, authorize, permit params, call a service or model method, render.
- **Strong parameters** always (`params.require(:invoice).permit(:due_date, :notes)`); never `permit!`.
- **Authorization** with Pundit or Action Policy for object-level checks; scope queries by current user or tenant (`current_account.invoices.find(params[:id])`).
- **Service objects** (or interactors) for multi-step business operations; keep callbacks for simple model invariants only. Avoid callback chains that trigger side effects (emails, API calls).
- **Validations** in models plus database constraints (null, unique indexes, foreign keys) because validations alone race.
- **Configuration and secrets** via Rails credentials or environment variables from a secret manager; never commit `master.key`.
- Use `ActiveSupport::Notifications` or OpenTelemetry for instrumentation; Lograge or semantic_logger for JSON logs.

## ActiveRecord

- Avoid N+1: `includes`/`preload`/`eager_load`; use the Bullet gem or `strict_loading` in development and tests.
- `find_each`/`in_batches` for large datasets; never `all.each` on big tables.
- Select only needed columns (`select`, `pluck`); use `exists?` instead of `present?` on relations.
- Raw SQL only with bind parameters (`where("amount > ?", min)`), never string interpolation.
- Transactions for multi-record changes; `lock`/`with_lock` or optimistic locking (`lock_version`) for concurrent updates.
- `update_column`/`update_all` skip validations and callbacks; use deliberately.

## Migrations

- Reversible (`change` or explicit `up`/`down`); one concern per migration.
- Zero-downtime practices with `strong_migrations`: add indexes `algorithm: :concurrently`, avoid locking column changes on large tables, backfill in jobs, add NOT NULL constraints in safe steps.
- Never edit a migration that has run in shared environments.

## Background jobs

- Sidekiq, GoodJob or Solid Queue; jobs take IDs (not objects), are idempotent, and set retry policies.
- Long work out of the request cycle; monitor queue latency and dead jobs.

## Security

- Brakeman clean in CI; `bundler-audit` for gem advisories.
- ERB auto-escapes; avoid `html_safe`/`raw` on user content; use `sanitize` with an allow-list.
- CSRF protection on (`protect_from_forgery`); secure session cookies; Content Security Policy configured.
- Avoid `send`/`public_send`/`constantize` with user input; never `Marshal.load` or `YAML.unsafe_load` on untrusted data. Use `YAML.safe_load` with an explicit `permitted_classes` list (`YAML.load` is safe only with Psych 4+; check `Gemfile.lock`).
- Shell out with argument arrays (`system("convert", input, output)`) or Open3; never interpolated strings.
- Rate limiting with Rack::Attack or Action Controller `rate_limit to: 10, within: 3.minutes, only: :create` (Rails 7.2+; limits per IP by default and answers 429).

## Testing

- RSpec with `describe`/`context`/`it` reading as behaviour; one expectation concept per example; `let` lazily, avoid `let!` overuse.
- FactoryBot factories minimal with traits; avoid creating records when `build_stubbed` suffices.
- Request specs for APIs, system specs (Capybara) for critical UI flows.
- WebMock or VCR (with filtered secrets) for HTTP.
- Database cleaner via transactional fixtures; parallel tests where possible.

## Performance

- Enable YJIT; profile with rack-mini-profiler, stackprof, memory_profiler.
- Cache with fragment caching and `Rails.cache` (Redis or Solid Cache); counter caches for counts.
- Use Puma with tuned workers and threads; watch memory bloat (jemalloc).

## Review checklist

- [ ] RuboCop, Brakeman, bundler-audit clean; tests pass.
- [ ] Strong parameters; object-level authorization; tenant-scoped queries.
- [ ] No N+1 (Bullet/strict_loading); batch processing for large sets.
- [ ] Validations backed by DB constraints; migrations safe for zero downtime.
- [ ] Business logic in services, not callbacks with side effects.
- [ ] No unsafe `html_safe`, `constantize`, `YAML.unsafe_load` (or `YAML.load` with Psych < 4) or interpolated SQL/shell.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Callbacks keep the controller clean." | Hidden side effects make models untestable and surprising. Use service objects. |
| "Uniqueness validation is enough." | Two requests race past it. Add a unique index. |
| "`permit!` because the form has many fields." | It allows attackers to set any attribute. List the fields. |
