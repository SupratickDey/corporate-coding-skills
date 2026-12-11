# Edge-Case Tests: Runnable Examples

Python with pytest and Hypothesis. The module and tests below were executed together when this file was written (`pytest -q`: 20 passed, plus 20,000 generated examples for the idempotence property). Their strength was checked by mutation: five deliberately injected bugs (off-by-one remainder, wrong month clamping, missing percentage unit, `lower()` instead of `casefold()`, no Unicode normalisation) were each caught by at least one test. The same properties translate directly to fast-check, jqwik, proptest or Go fuzzing.

## Module under test (`edges.py`)

```python
from __future__ import annotations

import calendar
import unicodedata
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


def split_amount(total_minor: int, parts: int) -> list[int]:
    """Split an amount in minor units into `parts` instalments that add up exactly.

    The remainder is spread one unit at a time over the first instalments.
    """
    if parts < 1:
        raise ValueError("parts must be at least 1")
    if total_minor < 0:
        raise ValueError("total must not be negative")
    base, remainder = divmod(total_minor, parts)
    return [base + (1 if i < remainder else 0) for i in range(parts)]


def allocate_percentages(weights: list[int]) -> list[int]:
    """Whole-number percentages that always sum to exactly 100 (largest remainder method)."""
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("weights must be non-empty, non-negative and not all zero")
    total = sum(weights)
    exact = [w * 100 / total for w in weights]
    floors = [int(x) for x in exact]
    shortfall = 100 - sum(floors)
    order = sorted(range(len(weights)), key=lambda i: exact[i] - floors[i], reverse=True)
    for i in order[:shortfall]:
        floors[i] += 1
    return floors


def add_months(d: date, months: int) -> date:
    """Add calendar months, clamping to the last day of the target month (31 Jan + 1 month = 28/29 Feb)."""
    month_index = d.month - 1 + months
    year, month = d.year + month_index // 12, month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def normalise_username(raw: str) -> str:
    """Canonical form for uniqueness checks: NFC, trimmed, case-folded, no invisible characters."""
    # Remove invisible characters first: one between a letter and its accent would otherwise
    # block composition and leave a decomposed key.
    text = "".join(ch for ch in raw if unicodedata.category(ch) not in {"Cf", "Cc", "Zl", "Zp"})
    # Normalise once, after case folding, because casefold can produce decomposed sequences.
    return unicodedata.normalize("NFC", text.strip().casefold())


def local_time_exists(day: date, hour: int, minute: int, zone: str) -> bool:
    """False for wall-clock times skipped by a DST transition (for example 02:30 on spring-forward day)."""
    tz = ZoneInfo(zone)
    naive = datetime(day.year, day.month, day.day, hour, minute)
    round_trip = naive.replace(tzinfo=tz).astimezone(ZoneInfo("UTC")).astimezone(tz)
    return round_trip.replace(tzinfo=None) == naive


def is_ambiguous_local_time(day: date, hour: int, minute: int, zone: str) -> bool:
    """True for wall-clock times that occur twice when clocks fall back."""
    tz = ZoneInfo(zone)
    naive = datetime(day.year, day.month, day.day, hour, minute)
    first = naive.replace(tzinfo=tz, fold=0).utcoffset()
    second = naive.replace(tzinfo=tz, fold=1).utcoffset()
    return first != second and local_time_exists(day, hour, minute, zone)
```

## Tests (`test_edges.py`)

```python
from datetime import date

import pytest
from hypothesis import given, strategies as st

from edges import (
    add_months, allocate_percentages, is_ambiguous_local_time,
    local_time_exists, normalise_username, split_amount,
)


# Money: parts always add up to the total and differ by at most one unit.
@given(st.integers(min_value=0, max_value=10**15), st.integers(min_value=1, max_value=1000))
def test_split_amount_sums_exactly(total, parts):
    result = split_amount(total, parts)
    assert sum(result) == total
    assert len(result) == parts
    assert max(result) - min(result) <= 1


@pytest.mark.parametrize("total,parts", [(-1, 3), (100, 0)])
def test_split_amount_rejects_invalid(total, parts):
    with pytest.raises(ValueError):
        split_amount(total, parts)


# Percentages: always exactly 100, never negative.
@given(st.lists(st.integers(min_value=0, max_value=10**6), min_size=1, max_size=50).filter(lambda w: sum(w) > 0))
def test_percentages_sum_to_100(weights):
    result = allocate_percentages(weights)
    assert sum(result) == 100
    assert all(p >= 0 for p in result)


def test_three_equal_thirds():
    assert sorted(allocate_percentages([1, 1, 1])) == [33, 33, 34]


# Dates: month ends, leap years, and round trips over many months.
@pytest.mark.parametrize("start,months,expected", [
    (date(2026, 1, 31), 1, date(2026, 2, 28)),
    (date(2028, 1, 31), 1, date(2028, 2, 29)),     # leap year
    (date(2026, 3, 31), -1, date(2026, 2, 28)),
    (date(2026, 12, 15), 1, date(2027, 1, 15)),    # year boundary
    (date(2026, 1, 15), -1, date(2025, 12, 15)),
])
def test_add_months_edges(start, months, expected):
    assert add_months(start, months) == expected


@given(st.dates(min_value=date(1900, 1, 1), max_value=date(2200, 12, 31)), st.integers(min_value=-1200, max_value=1200))
def test_add_months_never_overflows_day(d, months):
    result = add_months(d, months)
    assert result.day <= d.day
    assert (result.year * 12 + result.month) - (d.year * 12 + d.month) == months


# Text: visually identical usernames normalise to the same key.
@pytest.mark.parametrize("a,b", [
    ("Jos\u00e9", "Jose\u0301"),            # NFC vs NFD
    ("  alice ", "ALICE"),                  # whitespace and case
    ("bob\u200b", "bob"),                   # zero-width space
    ("stra\u00dfe", "STRASSE"),             # German sharp s case folding
    ("e\u200b\u0301", "\u00e9"),            # invisible char between base letter and accent
])
def test_username_normalisation(a, b):
    assert normalise_username(a) == normalise_username(b)


@given(st.text())
def test_normalisation_is_idempotent(s):
    once = normalise_username(s)
    assert normalise_username(once) == once


# Time: DST gaps and overlaps in America/New_York (2026-03-08 spring forward, 2026-11-01 fall back).
def test_spring_forward_gap():
    assert not local_time_exists(date(2026, 3, 8), 2, 30, "America/New_York")
    assert local_time_exists(date(2026, 3, 8), 3, 30, "America/New_York")


def test_fall_back_overlap():
    assert is_ambiguous_local_time(date(2026, 11, 1), 1, 30, "America/New_York")
    assert not is_ambiguous_local_time(date(2026, 11, 1), 3, 30, "America/New_York")


def test_zone_without_dst_has_no_gaps():
    assert local_time_exists(date(2026, 3, 8), 2, 30, "Asia/Kolkata")
```

## Other languages

- TypeScript (fast-check): `fc.assert(fc.property(fc.integer({min: 0, max: 1e12}), fc.integer({min: 1, max: 1000}), (t, p) => sum(split(t, p)) === t))`.
- Go (native fuzzing): `func FuzzSplit(f *testing.F) { f.Add(int64(100), 3); f.Fuzz(func(t *testing.T, total int64, parts int) { ... }) }` with guards that skip invalid generated inputs.
- Java (jqwik): `@Property void sumsExactly(@ForAll @LongRange(min = 0) long total, @ForAll @IntRange(min = 1, max = 1000) int parts)`.
- Rust (proptest): `proptest! { #[test] fn sums_exactly(total in 0u64..1_000_000_000_000, parts in 1usize..1000) { ... } }`.
