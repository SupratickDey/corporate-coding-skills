---
name: ccs-php
description: PHP coding standard (8.3+) - Composer, PSR-1, PSR-4 autoloading and PER Coding Style (PSR-12 successor), PHP-CS-Fixer or PHP_CodeSniffer, PHPStan or Psalm at high levels, strict types, typed properties, enums and readonly classes, exceptions, dependency injection, Laravel and Symfony conventions, database access with PDO, Eloquent and Doctrine pitfalls, security (SQL injection, XSS, CSRF, file uploads, sessions), testing with PHPUnit or Pest, and performance with OPcache. Use when writing, reviewing, refactoring or setting up PHP code, Laravel or Symfony applications, WordPress plugins or PHP CI.
---

# PHP Standard

Modern, strictly typed PHP. PHP-FIG standards (PSR-1, PSR-4, PER Coding Style) and PHP The Right Way are the foundation. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | PHP 8.3+ (supported versions only); `"php": "^8.3"` in `composer.json` |
| Dependencies | Composer with `composer.lock` committed; `composer install --no-dev --classmap-authoritative` for production |
| Autoload | PSR-4 (`"App\\": "src/"`) |
| Style | PER Coding Style 2.0 via PHP-CS-Fixer or PHP_CodeSniffer |
| Static analysis | PHPStan level 8+ (or max) or Psalm level 1 to 2, with framework extensions (Larastan, phpstan-symfony); baseline legacy issues |
| Refactoring | Rector for automated upgrades |
| Tests | PHPUnit 11+ or Pest; Infection for mutation testing on critical code |
| Security | `composer audit`, Psalm taint analysis or Semgrep |

## Code style essentials

- Every file starts with `declare(strict_types=1);`.
- Classes `PascalCase`, methods and properties `camelCase`, constants `UPPER_SNAKE_CASE`, namespaces mirror directories.
- One class per file; file name equals class name.
- Type everything: parameters, return types (including `void`, `never`), typed properties, union and intersection types; avoid `mixed` without reason.
- `final` classes by default; `readonly` properties and `readonly class` for value objects and DTOs.
- Native `enum` (backed enums for persisted values) instead of class constants.
- Constructor property promotion for dependencies.
- Named arguments for clarity on boolean or optional parameters; `match` instead of `switch` for value mapping; nullsafe operator `?->`.
- No `@` error suppression; no `extract()`, `eval()`, variable variables.

```php
<?php

declare(strict_types=1);

namespace App\Billing;

final readonly class Money
{
    public function __construct(
        public int $amountMinor,
        public Currency $currency,
    ) {
        if ($amountMinor < 0) {
            throw new \InvalidArgumentException('Amount must be non-negative');
        }
    }
}

enum RefundStatus: string
{
    case Pending = 'pending';
    case Approved = 'approved';
    case Rejected = 'rejected';
}
```

## Errors and exceptions

- Convert all errors to exceptions (frameworks do this; for plain PHP set an error handler throwing `ErrorException`).
- Domain exceptions per module extending a base (`BillingException`), with context but no secrets.
- Chain with `previous`: `throw new PaymentFailed('Capture failed', previous: $e);`.
- Catch specific exceptions; let unexpected ones reach the global handler that logs and returns a generic error.
- `display_errors=Off` in production; `log_errors=On`.

## Architecture

- Dependency injection through constructors; container-managed services; no static service locators or global state in domain code.
- Thin controllers: validate and map request, call an application service, return a response.
- Domain logic in plain PHP classes testable without the framework.
- Configuration from environment (`.env` only for local development; real secrets from a secret manager in production).

## Laravel conventions

- Form Requests for validation and authorization; Policies for object-level authorization (`$this->authorize('update', $invoice)`).
- Eloquent: guard mass assignment with `$fillable` (never `$guarded = []`), eager load relations (`with()`), enable `Model::preventLazyLoading()` in non-production, use `chunkById` for large datasets.
- Queues for slow work with retries, backoff and failed job handling; jobs idempotent.
- Use config caching and route caching in production; never call `env()` outside config files.
- Resources (API Resources) to shape JSON responses; do not return models directly.

## Symfony conventions

- Autowired services, constructor injection, attributes for routing.
- Validator component with constraints on DTOs; Security voters for authorization.
- Doctrine: repositories for queries, DQL/QueryBuilder with parameters, avoid N+1 with joins or `fetch: EAGER` only where measured; migrations via Doctrine Migrations.
- Messenger for async processing with retry strategy and failure transport.

## Database

- PDO with prepared statements and bound parameters (`PDO::ATTR_EMULATE_PREPARES => false`, `PDO::ERRMODE_EXCEPTION`), or the framework ORM's parameter binding. Never interpolate variables into SQL.
- Transactions around multi-statement changes; handle deadlocks with retries.

## Security

- Output escaping: Blade `{{ }}`, Twig autoescape; never `{!! !!}`/`|raw` with user content without HTML Purifier.
- CSRF protection on all state-changing forms (framework middleware).
- Passwords: `password_hash()` with `PASSWORD_ARGON2ID` (or `PASSWORD_DEFAULT`) and `password_verify()`.
- Random values: `random_bytes()`, `random_int()`; never `rand()`/`mt_rand()` for security.
- Sessions: `session.cookie_secure=1`, `session.cookie_httponly=1`, `session.cookie_samesite=Lax`, `session.use_strict_mode=1`; regenerate ID on login.
- File uploads: validate MIME by content (`finfo`), size limits, random file names, store outside web root or in object storage, never execute uploaded files.
- No `unserialize()` on untrusted input (use JSON); no `include` with user-controlled paths.
- Disable dangerous functions in `php.ini` where possible (`exec`, `shell_exec`, `system`, `passthru`) or use `escapeshellarg` with argument arrays via Symfony Process.
- Keep `expose_php=Off`; security headers via middleware.

## Testing

- PHPUnit or Pest with descriptive test names; data providers for tables.
- Feature tests through the HTTP kernel (Laravel `$this->postJson`, Symfony `WebTestCase`); database transactions or refreshes per test.
- Factories for test data; fakes for mail, queues, storage, HTTP (`Http::fake()`).
- Static analysis is part of the test gate.

## Performance

- OPcache enabled with `opcache.validate_timestamps=0` in production (cleared on deploy); JIT only if measured to help.
- Profile with Blackfire, Xdebug profiler or Tideways; fix N+1 queries first.
- Cache configuration, routes and views; use Redis for cache and sessions at scale.
- PHP-FPM pool sizing based on memory per worker.

## Review checklist

- [ ] `strict_types` declared; all types present; PHPStan/Psalm at agreed level clean.
- [ ] PER style via fixer; Rector suggestions considered.
- [ ] Prepared statements only; output escaped; CSRF on.
- [ ] Mass assignment guarded; authorization via policies/voters.
- [ ] Exceptions specific and chained; no `@` suppression.
- [ ] Tests cover behaviour; `composer audit` clean.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "PHP is dynamic, types are optional." | Strict types and static analysis catch most bugs before production. Use them. |
| "`$guarded = []` saves time." | It lets attackers set any column, including `is_admin`. Whitelist fields. |
| "`{!! $html !!}` is needed for formatting." | Sanitize with HTML Purifier first or you ship XSS. |
