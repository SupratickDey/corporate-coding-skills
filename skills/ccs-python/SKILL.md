---
name: ccs-python
description: Python 3.12+ standard - uv or Poetry, Ruff, strict typing, src layout, exceptions, async, pytest. Use when writing or reviewing Python.
---

# Python Standard

Readable, typed, tested Python. PEP 8 and PEP 20 are the foundation; tooling enforces the details so humans review logic. Deeper idioms, examples and framework notes are in `references/python-patterns.md`.

## Toolchain baseline

| Concern | Standard | Notes |
| --- | --- | --- |
| Version | Python 3.14 for new projects, 3.12 minimum for new code; pin in `.python-version` and `requires-python` | Existing 3.11 services are security-only until 2027-10 and 3.10 is end-of-life; move to each new release (3.15, released 2026-10) within a year of its release, sooner once your dependencies publish wheels for it |
| Project and env | `uv` (preferred) or Poetry; one virtualenv per project | Never install into the system Python |
| Config | `pyproject.toml` only (no `setup.py`, `setup.cfg`, `requirements.txt` as source of truth) | Export a locked `requirements.txt` for Docker if needed |
| Lock | `uv.lock` or `poetry.lock` committed | Hash-pinned installs in CI and images: CI runs `uv sync --locked` (fails if the lock is stale); images use `uv export --format requirements-txt --no-emit-project`, which writes `--hash=` pins (Poetry: export with hashes and install with `pip install --require-hashes`) |
| Format | `ruff format` (Black-compatible), line length 100 | No style debates |
| Lint | `ruff check` with rule sets below | Replaces flake8, isort, pyupgrade, bandit basics |
| Types | `mypy --strict` or `pyright` strict on new code | Gradual on legacy with a ratchet |
| Tests | `pytest`, `pytest-cov`, `hypothesis` for properties | See `ccs-test-driven-development` |
| Security | `pip-audit`, `bandit` (via Ruff `S` rules), `semgrep` | In CI |
| Pre-commit | `pre-commit` with ruff, mypy, gitleaks | |

Recommended Ruff configuration:

```toml
[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "UP", "N", "S", "C4", "SIM", "RUF", "PL", "PT", "RET", "ARG", "DTZ", "TRY", "PERF", "ASYNC", "LOG", "G"]
ignore = ["PLR0913"]  # revisit if parameter lists grow

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "PLR2004", "ARG"]

[tool.mypy]
strict = true
warn_unreachable = true
plugins = ["pydantic.mypy"]
```

## Project layout

```
project/
  pyproject.toml
  uv.lock
  src/
    acme_billing/
      __init__.py
      py.typed
      domain/          # pure business logic, no I/O
      services/        # use cases, orchestrate domain + adapters
      adapters/        # db, http clients, queues
      api/             # FastAPI routers or Django views
      config.py        # pydantic-settings
  tests/
    unit/
    integration/
    conftest.py
```

Use the `src/` layout so tests run against the installed package, not the working directory.

## Style and naming

- `snake_case` for functions, variables, modules; `PascalCase` for classes; `UPPER_SNAKE` for constants; `_leading_underscore` for internal names.
- Modules short and lowercase; no `utils.py` dumping grounds. Name modules by what they contain (`pricing.py`, `currency.py`).
- Imports: absolute, grouped (stdlib, third party, first party) by Ruff `I`. No wildcard imports. No imports inside functions except to break cycles or defer heavy optional dependencies, with a comment.
- f-strings for formatting, except in logging calls (use lazy `%s` args or structured fields).
- Use `pathlib.Path`, not `os.path` string manipulation. Pass `encoding="utf-8"` to `open()` and `read_text()` (UTF-8 is the default only from 3.15, PEP 686).
- Comprehensions for simple transforms; loops when there is logic or side effects. No nested comprehensions more than two levels.
- `enumerate`, `zip(strict=True)`, unpacking, `any`/`all` instead of index juggling.

## Typing

- Type every function signature, including return types (`-> None`).
- Use built-in generics (`list[str]`, `dict[str, int]`) and `X | None` (3.10+).
- Prefer precise types: `Literal`, `Enum`, `NewType`, `TypedDict` for dict shapes from JSON, `Protocol` for structural interfaces, `Final` for constants, `Self` for fluent methods.
- Accept abstract types (`Iterable`, `Mapping`, `Sequence`), return concrete types.
- No `Any` in new code without a comment; no bare `# type: ignore` (use `# type: ignore[code]` with a reason).
- Validate untrusted data at boundaries with Pydantic v2 models; use `@dataclass(frozen=True, slots=True)` for internal value objects.

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import NewType

CustomerId = NewType("CustomerId", str)

ISO_4217_LENGTH = 3


class InvalidCurrencyError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(f"invalid ISO 4217 currency: {code!r}")


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if len(self.currency) != ISO_4217_LENGTH:
            raise InvalidCurrencyError(self.currency)
```

## Errors and exceptions

- Raise specific exceptions; define a small hierarchy per package (`class BillingError(Exception)`, `class InvoiceNotFound(BillingError)`).
- Never `except:` or `except Exception: pass`. Catch the narrowest exception you can handle.
- Chain exceptions: `raise PaymentFailed(order_id) from exc` to keep the cause.
- Use `try/except/else/finally` precisely; keep the `try` block minimal.
- Use context managers (`with`) for every resource: files, locks, DB sessions, HTTP clients.
- Do not use exceptions for normal control flow in hot paths; do not return `None` to signal errors when callers will forget to check.
- Never use `assert` for runtime validation (stripped with `-O`); only for invariants in tests or internal sanity checks.

## Configuration

Use `pydantic-settings` to load and validate environment variables once at startup into a typed, frozen settings object; inject it rather than reading `os.environ` throughout the code. Secrets are `SecretStr`.

## Logging

- `logging.getLogger(__name__)` per module, or `structlog` for structured JSON. Configure handlers once in the entry point, never in libraries.
- `logger.info("order placed", extra={"order_id": oid})` or structlog key-values; never f-strings with sensitive data.
- Use `logger.exception(...)` inside `except` to capture the traceback. With structlog, never use `structlog.processors.dict_tracebacks`: it logs every frame's local variables (secrets, personal data). Use `ExceptionRenderer(ExceptionDictTransformer(show_locals=False))` (`references/python-patterns.md`).
- No `print()` in application code.

## Concurrency

- I/O-bound: `asyncio` with async libraries (`httpx`, `asyncpg`, SQLAlchemy async) or threads via `concurrent.futures.ThreadPoolExecutor`.
- CPU-bound: `ProcessPoolExecutor`, multiprocessing, or native extensions (NumPy, Polars). Free-threaded builds (officially supported since 3.14, PEP 779) only after measurement.
- Never call blocking functions (`requests`, `time.sleep`, sync DB drivers) inside `async def`; use `asyncio.to_thread` if unavoidable.
- Use `asyncio.TaskGroup` (3.11+) for structured concurrency; always set timeouts (`asyncio.timeout`, client timeouts).
- Bound concurrency with `asyncio.Semaphore` when fanning out to external services.
- HTTP client: `httpx` activity has slowed; Pydantic maintains the API-compatible fork `httpx2` (`import httpx2`, Python 3.11+, OS trust store instead of certifi) and Starlette's `TestClient` now warns to install it. Pick one per service; the classes are distinct types.

## Security pitfalls

| Avoid | Use |
| --- | --- |
| `eval`, `exec` on input | Explicit parsing, `ast.literal_eval` for literals |
| `pickle`, `shelve`, `marshal` on untrusted data | JSON + Pydantic |
| `yaml.load` | `yaml.safe_load` |
| `subprocess(..., shell=True)` with input | Argument lists, `shell=False`, timeouts |
| f-string SQL | Parameterized queries, SQLAlchemy Core/ORM binds |
| `random` for tokens | `secrets` |
| `requests.get(url, verify=False)` | Proper CA bundle |
| `tempfile.mktemp` | `tempfile.NamedTemporaryFile` / `mkstemp` |
| `xml.etree` on untrusted XML | `defusedxml` |
| `tarfile.extractall(path)` on untrusted archives | `extractall(path, filter="data")` (rejects `../` members); check `zipfile` names |
| `hashlib.md5` for security | `hashlib.sha256`, `hmac`, Argon2 for passwords |
| `jinja2.Environment()` without autoescape for HTML | `autoescape=select_autoescape()` |

## Testing specifics

- `pytest` functions, not `unittest.TestCase` classes, for new code.
- Fixtures in `conftest.py`, scoped carefully (`function` default; `session` only for immutable expensive resources).
- `@pytest.mark.parametrize` for tables; `pytest.raises(Error, match=...)` for exceptions.
- `freezegun` or injected clocks for time; `respx`/`responses` for HTTP; Testcontainers for DB.
- Configure `filterwarnings = ["error"]` under `[tool.pytest.ini_options]` to catch deprecations early.
- Run with `pytest -q --cov=src --cov-report=term-missing -p no:cacheprovider` in CI; randomize order with `pytest-randomly`.

## Performance

- Profile first (`py-spy`, `scalene`, `cProfile`; Python 3.15 adds a built-in sampling profiler, PEP 799). On 3.15+ use `lazy import` (PEP 810) for rarely used heavy modules; earlier, import inside the function with a comment.
- Use the right structure: `set`/`dict` lookups, `collections.deque`, `heapq`, `bisect`.
- Vectorize numeric work with NumPy/Polars/pandas; avoid row-wise `DataFrame.apply` loops.
- Generators and iterators for large data streams; avoid materializing huge lists.
- `functools.cache`/`lru_cache` only for pure functions with bounded inputs.

## Framework notes

- **FastAPI**: Pydantic models for request/response; dependencies for auth, DB sessions and settings; routers per domain; async endpoints only with async I/O; explicit `response_model`; error handlers mapping domain exceptions to RFC 9457 responses.
- **Django**: settings split by environment via env vars; `select_related`/`prefetch_related` to avoid N+1; migrations reviewed; never `raw()` with interpolation; use the ORM's `F()`/`Q()`; keep business logic in services, not views or signals; `DEBUG=False` in production with `ALLOWED_HOSTS` set.
- **Data and ML**: notebooks are for exploration; production code lives in modules with tests. Pin library versions; seed randomness; validate data schemas (Pandera); version models and datasets; never commit data with personal information.

## Review checklist

- [ ] `ruff format --check`, `ruff check`, `mypy`/`pyright` clean.
- [ ] Public functions typed and documented (Google-style docstrings).
- [ ] No bare excepts, no swallowed errors, exceptions chained.
- [ ] Untrusted input validated with Pydantic; no unsafe deserialization or shell.
- [ ] No blocking calls in async code; timeouts on all I/O.
- [ ] Tests with pytest cover behaviour and edge cases; `pip-audit` clean.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Type hints slow me down." | They catch bugs before runtime and make refactors safe. Strict mode on new code. |
| "It is just a script." | Scripts become cron jobs become production. Apply the same standards, scaled. |
| "`except Exception` keeps the job running." | It keeps the job running wrong. Catch what you can handle. |
| "`requests` in async code works fine." | It blocks the event loop and kills throughput under load. Use `httpx.AsyncClient`. |
