# Python Patterns and Examples

## Contents

1. Service layer with dependency injection
2. Settings with pydantic-settings
3. Domain errors mapped to HTTP problems (FastAPI)
4. Async HTTP client with timeouts, retries and bounded concurrency
5. Repository protocol and fake for tests
6. Structured logging with structlog
7. Parametrized tests and property-based tests
8. Common anti-patterns and fixes

## 1. Service layer with dependency injection

```python
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

class Clock(Protocol):
    def now(self) -> datetime: ...

class OrderRepository(Protocol):
    def get(self, order_id: str, tenant_id: str) -> "Order | None": ...
    def save(self, order: "Order") -> None: ...

@dataclass(slots=True)
class RefundService:
    orders: OrderRepository
    clock: Clock
    refund_window_days: int = 30

    def request_refund(self, order_id: str, tenant_id: str) -> "Refund":
        order = self.orders.get(order_id, tenant_id)
        if order is None:
            raise OrderNotFound(order_id)
        if (self.clock.now() - order.placed_at).days > self.refund_window_days:
            raise RefundWindowExpired(order_id)
        refund = order.create_refund()
        self.orders.save(order)
        return refund
```

## 2. Settings

```python
from pydantic import Field, PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", frozen=True, extra="forbid")

    database_url: PostgresDsn
    api_key: SecretStr
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR)$")
    http_timeout_seconds: float = Field(default=10.0, gt=0, le=60)

settings = Settings()  # fails fast at startup if invalid
```

## 3. Domain errors to RFC 9457 problems

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

class DomainError(Exception):
    status = 400
    code = "DOMAIN_ERROR"
    title = "Request could not be processed"

class OrderNotFound(DomainError):
    status, code, title = 404, "ORDER_NOT_FOUND", "Order not found"

app = FastAPI()

@app.exception_handler(DomainError)
async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        media_type="application/problem+json",
        content={
            "type": f"https://api.example.com/problems/{exc.code.lower().replace('_', '-')}",
            "title": exc.title,
            "status": exc.status,
            "code": exc.code,
            "instance": str(request.url.path),
        },
    )
```

## 4. Async HTTP with timeouts, retries, bounded concurrency

```python
import asyncio
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

# httpx2 is the maintained fork: `import httpx2 as httpx` (same API, executed with httpx2 2.18.1 and httpx 0.29.0)
TRANSIENT = (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError)

class RatesClient:
    def __init__(self, base_url: str, timeout_s: float = 5.0, max_concurrency: int = 10) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=httpx.Timeout(timeout_s))
        self._sem = asyncio.Semaphore(max_concurrency)

    @retry(retry=retry_if_exception_type(TRANSIENT), stop=stop_after_attempt(3),
           wait=wait_exponential_jitter(initial=0.2, max=2.0), reraise=True)
    async def rate(self, currency: str) -> float:
        async with self._sem:
            resp = await self._client.get(f"/rates/{currency}")
            resp.raise_for_status()
            return float(resp.json()["rate"])

    async def rates(self, currencies: list[str]) -> dict[str, float]:
        async with asyncio.TaskGroup() as tg:
            tasks = {c: tg.create_task(self.rate(c)) for c in currencies}
        return {c: t.result() for c, t in tasks.items()}

    async def aclose(self) -> None:
        await self._client.aclose()
```

## 5. Fake repository for tests

```python
class InMemoryOrderRepository:
    def __init__(self) -> None:
        self._orders: dict[tuple[str, str], Order] = {}

    def get(self, order_id: str, tenant_id: str) -> Order | None:
        return self._orders.get((tenant_id, order_id))

    def save(self, order: Order) -> None:
        self._orders[(order.tenant_id, order.id)] = order
```

Run the same contract tests against the fake and the real SQL repository.

## 6. Structured logging

```python
import logging

import structlog
from structlog.processors import ExceptionRenderer
from structlog.tracebacks import ExceptionDictTransformer

def configure_logging(level: str) -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            # show_locals defaults to True and would log local variables (secrets, personal data)
            ExceptionRenderer(ExceptionDictTransformer(show_locals=False)),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
    )

log = structlog.get_logger()
structlog.contextvars.bind_contextvars(request_id="req_123")
log.info("refund requested", order_id="ord_9", amount_minor=1500)
```

## 7. Tests

```python
import pytest
from hypothesis import given, strategies as st

@pytest.mark.parametrize(
    ("days_since_order", "allowed"),
    [(0, True), (29, True), (30, True), (31, False)],
)
def test_refund_window(days_since_order: int, allowed: bool, make_service, make_order) -> None:
    service, order = make_service(), make_order(days_ago=days_since_order)
    if allowed:
        assert service.request_refund(order.id, order.tenant_id).order_id == order.id
    else:
        with pytest.raises(RefundWindowExpired):
            service.request_refund(order.id, order.tenant_id)

@given(st.decimals(min_value=0, max_value=10**9, places=2))
def test_money_roundtrip(amount) -> None:
    assert Money.from_minor(Money(amount, "EUR").to_minor(), "EUR").amount == amount
```

## 8. Anti-patterns

| Anti-pattern | Fix |
| --- | --- |
| Mutable default argument `def f(items=[])` | `def f(items: list[str] | None = None)` then `if items is None: items = []` |
| `datetime.now()` (naive) | `datetime.now(tz=UTC)`; store UTC |
| Float for money | `Decimal` with explicit quantize, or integer minor units |
| `if len(x) == 0` | `if not x` |
| `dict.has_key` style or `try/except KeyError` for defaults | `dict.get`, `setdefault`, `defaultdict` |
| Catching and re-raising without `from` | `raise NewError(...) from exc` |
| Global DB session or client created at import | Create in app lifespan; inject |
| Deeply nested `if` | Guard clauses, early return |
| `import *` | Explicit imports |
| String building SQL | Bound parameters |
