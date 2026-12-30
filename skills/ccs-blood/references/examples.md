# Blood examples

Both packages below were checked, linted and tested, also in release mode, with Blood 0.0.27 on Linux x86-64. The first one was also built and run. Syntax may change in any release: run them again after an upgrade.

## A small command-line tool

It reads `customer,cents` lines and prints a summary. Parsing has no `needs`, the file system appears only in `load`, and `main` turns each failure into a message and an exit code.

`package.blood`

```blood
/// Turns an orders file into a summary. Reads one file and writes to standard output.
Package {
    name: "orders"
    entry: "orders.main"
    toolchain: "0.0.27"
    caps: [.Fs, .Env, .Stdio, .Random]
}
```

`orders.blood`

```blood
namespace orders

/// Why an orders file could not be summarised.
@derive(Copy, Eq, Show)
pub enum Error {
    BadLine { line: u64 }
    TooLarge { line: u64 }
}

/// One order: who bought and for how many cents.
@derive(Eq, Show)
pub struct Order {
    pub customer: str
    pub cents: u64
}

/// The largest amount that one order may have, in cents.
priv const MAX_CENTS: u64 = 100_000_000

priv const PAGE_SIZE: u64 = 25

/// Parses `customer,cents`. `line` is reported in the error.
pub fn parse_order(text: str, line: u64) -> Order fails { Error } {
    let at = text.find(",") catch { _ => fail .BadLine { line } }
    let customer = text[..at].trim()
    if customer.is_empty() { fail .BadLine { line } }
    let cents = std.num.parse_u64(text[at + 1..].trim()) catch { _ => fail .BadLine { line } }
    if cents > MAX_CENTS { fail .TooLarge { line } }
    Order { customer, cents }
}

/// Parses every non-empty line.
pub fn parse_orders(text: str) -> Vec<Order> fails { Error } {
    let orders: Vec<Order> = []
    let line: u64 = 0
    for row in text.lines() {
        line += 1
        if !row.trim().is_empty() { orders.push(parse_order(row, line)?) }
    }
    orders
}

/// Sum per customer. Names come from outside, so the map must resist chosen keys.
pub fn totals(orders: [Order]) -> std.SecureMap<str, u64> needs { std.sys.Random } fails { std.sys.IoError } {
    let sums: std.SecureMap<str, u64> = std.SecureMap.new()?
    for order in orders {
        let before = sums.get_cloned(order.customer) ?? 0
        sums.insert(order.customer.clone(), before + order.cents)
    }
    sums
}

/// Number of pages for `rows` rows.
pub fn page_count(rows: u64, size: u64) -> u64
    requires size > 0
    ensures { pages => rows == 0 || (pages - 1) * size < rows }
{
    rows / size + (if rows % size == 0 { 0 } else { 1 })
}

/// Reads and parses one file.
pub fn load(path: str) -> Vec<Order> needs { std.sys.Fs } fails { std.sys.IoError, std.Malformed, Error } {
    parse_orders(std.sys.Fs.read_text(path)?)?
}

pub fn main() -> u8 needs { std.sys.Stdio, std.sys.Env, std.sys.Fs, std.sys.Random } {
    let args = std.os.args()
    if args.len() != 1 {
        std.sys.Stdio.eprintln("usage: orders FILE")
        return 2
    }
    try {
        let orders = load(args[0])?
        let sums = totals(orders)?
        std.sys.Stdio.write_out("${orders.len()} orders, ${sums.len()} customers, ${page_count(orders.len(), PAGE_SIZE)} pages\n")?
        0
    } catch {
        std.sys.IoError { path, kind } => { std.sys.Stdio.eprintln("orders: cannot read $path: $kind"); 1 }
        std.Malformed { at } => { std.sys.Stdio.eprintln("orders: not UTF-8 at byte $at"); 1 }
        Error.BadLine { line } => { std.sys.Stdio.eprintln("orders: line $line is not customer,cents"); 1 }
        Error.TooLarge { line } => { std.sys.Stdio.eprintln("orders: line $line is above the limit"); 1 }
    }
}
```

`orders_tests.blood`

```blood
namespace orders

test "parses a line and trims spaces" {
    assert parse_order(" Acme , 45 ", 1)? == Order { customer: "Acme", cents: 45 }
}

test "reports the line of a bad row" {
    assert (try parse_orders("Acme,45\n\nBeacon")) == .Err(.BadLine { line: 3 })
}

test "rejects an amount above the limit" {
    assert (try parse_order("Acme,100000001", 7)) == .Err(.TooLarge { line: 7 })
}

test "loads from an in-memory file system" {
    provide { std.sys.MemFs, std.sys.Random.Fixed } {
        std.sys.write_text("orders.csv", "Acme,45\nBeacon,180\nAcme,5\n")?
        let orders = load("orders.csv")?
        assert orders.len() == 3
        assert totals(orders)?.get_cloned("Acme") == .Some(50)
    }
}

test "pages hold all rows and none is empty" (seed: u64, mut tape: std.Tape) {
    let rows = tape.pick(1000)
    let size = tape.pick(50) + 1
    let pages = page_count(rows, size)
    assert pages * size >= rows
    assert rows == 0 || (pages - 1) * size < rows
}
```

What to notice:

- `fail .BadLine { line }` may use the short form, but a `catch` arm in a function with several failure types names the full type, `Error.BadLine { line }`.
- Two untrusted values, the customer name and the amount, are handled on purpose: `std.SecureMap` for keys that someone may choose, and `MAX_CENTS` so that a sum cannot overflow and trap on realistic input.
- `std.SecureMap` needs `std.sys.Random`, so `.Random` is in `caps`. Without it `blood check` refuses `main` with `package does not declare capability .Random`.

Run it, including the bad cases:

| Command | Output | Exit code |
| --- | --- | --- |
| `./orders good.csv` (3 rows, 2 customers) | `3 orders, 2 customers, 1 pages` | 0 |
| `./orders bad.csv` (bad second line) | `orders: line 2 is not customer,cents` | 1 |
| `./orders missing.csv` | `orders: cannot read missing.csv: No such file or directory` | 1 |
| `./orders` | `usage: orders FILE` | 2 |

### Planted fault

Replace the body of `page_count` with `rows / size`. The property test fails, shrinks the input and prints a token that repeats the case:

```text
  fail cases=2 seed=1: assertion_failed: 2 < 3
  rerun: blood test --replay 'bt1_44_orders.pages hold all rows and none is empty_1_3_1' --engine vm
```

The `ensures` clause holds for this case (3 rows, page size 2, 1 page), because it says only that no page is empty, not that the pages hold every row. A contract is only as good as what it says.

## A service with a test layer, and a timeout

`package.blood`

```blood
Package { name: "conc", caps: [.Clock, .Scheduler] }
```

`conc.blood`

```blood
namespace conc

/// Sends one message. The network stays behind this service, so tests can replace it.
pub service Mailer {
    fn send(to: str, body: str) -> () fails { Rejected }
}

/// The server refused the message.
@derive(Eq, Show)
pub struct Rejected { pub to: str }

/// Sends to everyone and returns the addresses that were refused.
pub fn send_all(to: [str], body: str) -> Vec<str> needs { Mailer } {
    let refused: Vec<str> = []
    for address in to {
        try { Mailer.send(address, body)? } catch { Rejected { .. } => { refused.push(address.clone()) } }
    }
    refused
}

/// Waits for `work_ms` but gives up after `limit_ms`.
pub fn bounded(work_ms: i64, limit_ms: i64) -> str needs { std.tasks.Tasks } fails { std.tasks.Timeout, std.tasks.Cancelled } {
    with_timeout(std.time.millis(limit_ms)) {
        std.tasks.sleep(std.time.millis(work_ms))?
        "done"
    }
}
```

`conc_tests.blood`

```blood
namespace conc

/// Refuses addresses without an @.
priv layer Mailer.Checking: Mailer {
    fn send(to: str, body: str) -> () fails { Rejected } {
        if !to.contains("@") || body.is_empty() { fail Rejected { to: to.clone() } }
    }
}

test "collects refused addresses" {
    provide { Mailer.Checking } {
        assert send_all(["ada@example.com", "bo"], "hi") == ["bo"]
    }
}

test "squares in order" {
    provide { std.tasks.PoolTasks } {
        assert std.tasks.par_map([1u64, 2, 3], { n: u64 => n * n }) == [1, 4, 9]
    }
}

@tag("vm")
test "late work times out" {
    provide { std.tasks.Tasks.Deterministic } {
        assert bounded(10, 50)? == "done"
        let late: Option<str> = try bounded(80, 50)
        assert late.is_none()
    }
}
```

What to notice:

- `send_all` does not know which mail system it uses. A real layer belongs in `main`.
- `Tasks.Deterministic` runs the timeout test in virtual time, so it is fast and gives the same result on each run. It runs only on the VM, so the test has a tag and the release run is `blood test --release --skip-tag vm`.
- `try` turns one failure type into a `Result`. When a call can fail in several ways, take an `Option`, as in the last test, or catch the types by name.

## Errors you will meet

| Compiler says | Usual cause | Fix |
| --- | --- | --- |
| `unhandled_failure` | A call can fail and the row does not say so | Add the type to `fails`, or `catch` it by name |
| `service_wiring` | A missing `needs`, or a capability that `caps` does not list | Add the row; widen `caps` only after review |
| `use_after_move` | The value was given away | Borrow in the callee, or clone if two owners are meant |
| `live_view` | The value is changed while a view of it is in use | End the view first, or keep an index |
| `untyped_literal` | Nothing fixes the number type | Suffix one element, `[1u64, 2, 3]` |
