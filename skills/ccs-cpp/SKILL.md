---
name: ccs-cpp
description: Modern C++ coding standard (C++20/23) per C++ Core Guidelines - CMake and package managers (vcpkg, Conan), compiler warnings and hardening, clang-format and clang-tidy, naming, RAII and smart pointers, ownership and lifetimes, value semantics and move, const correctness, error handling with exceptions or std::expected, templates and concepts, ranges, concurrency with std::jthread and atomics, undefined behaviour avoidance, sanitizers, testing with GoogleTest or Catch2, and performance. Use when writing, reviewing, refactoring or setting up C++ code, libraries, game or engine code, high-performance services or C++ CI.
---

# C++ Standard

Modern C++ with value semantics, RAII and zero raw ownership. The C++ Core Guidelines are the foundation; the Guidelines Support Library (GSL) helps where needed. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Language | C++20 minimum, C++23 where supported by all target compilers |
| Build | CMake 3.28+ with target-based configuration (`target_link_libraries`, `target_compile_features`), presets (`CMakePresets.json`) |
| Dependencies | vcpkg (manifest mode) or Conan 2 with lockfiles; no vendored copies without a reason |
| Warnings | GCC/Clang: `-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wsign-conversion -Wnon-virtual-dtor -Wold-style-cast -Woverloaded-virtual -Wnull-dereference -Wimplicit-fallthrough -Werror`; MSVC: `/W4 /WX /permissive-` |
| Hardening | `-D_GLIBCXX_ASSERTIONS` (debug and hardened release), `_FORTIFY_SOURCE=3`, stack protector, PIE, RELRO |
| Format | clang-format with a checked-in config |
| Static analysis | clang-tidy (`cppcoreguidelines-*`, `bugprone-*`, `modernize-*`, `performance-*`, `readability-*`, `cert-*`), cppcheck, MSVC Core Check |
| Dynamic analysis | ASan, UBSan, TSan, MSan |
| Tests | GoogleTest + GoogleMock or Catch2 v3; CTest; coverage with llvm-cov |
| Benchmarks | Google Benchmark |

## Naming (default when the project has no style)

- Types and concepts `PascalCase`; functions and variables `snake_case` (or `camelCase`; be consistent); constants `kPascalCase` or `UPPER_SNAKE`; macros `UPPER_SNAKE` with project prefix; private members with trailing underscore `count_`; namespaces lowercase.
- Files `snake_case.hpp`/`.cpp`; one main class per header.

## Resource management (RAII)

- **No raw `new`/`delete` in application code.** Use `std::make_unique`, `std::make_shared`, containers and RAII wrappers.
- Ownership expressed in types:
  - `std::unique_ptr<T>`: sole ownership (default).
  - `std::shared_ptr<T>`: shared ownership only when truly needed; consider `weak_ptr` to break cycles.
  - `T&` / `const T&` / `T*` (non-owning, possibly null) / `std::span<T>` / `std::string_view`: non-owning access.
- Rule of zero: let members manage resources so classes need no custom destructor, copy or move. If you must write one of the special members, consider all five (rule of five).
- Wrap C resources (file handles, sockets, library handles) in RAII types with custom deleters.
- `std::string_view` and `std::span` parameters must not outlive the data they reference; never return them to temporaries.

## Value semantics and const

- Pass cheap types by value; others by `const&`; sink parameters by value then `std::move`.
- Return by value (RVO/NRVO); do not return `const` values; do not `std::move` a local in a return statement.
- `const` everything that does not change: variables, member functions, parameters by reference. `constexpr`/`consteval` where computable at compile time.
- Mark single-argument constructors `explicit`. Mark overrides `override`, classes not designed for inheritance `final`.
- Polymorphic base classes have a public virtual destructor or a protected non-virtual one.
- `[[nodiscard]]` on functions whose results must be used (errors, handles).

## Error handling

- Choose per codebase: exceptions (default for general application code) or `std::expected<T, E>` (C++23) / error codes (for performance-critical, embedded or `-fno-exceptions` code). Do not mix freely.
- With exceptions: throw by value, catch by `const&`; derive from `std::exception`; RAII guarantees cleanup; provide at least the basic exception guarantee; mark non-throwing functions `noexcept` (move constructors especially).
- Never let exceptions cross C APIs, thread boundaries or destructors.
- Contracts: assert preconditions (`assert`, `gsl::Expects`) in debug; validate external input always.

```cpp
[[nodiscard]] std::expected<Invoice, ParseError> parse_invoice(std::string_view json);

auto result = parse_invoice(payload);
if (!result) {
    log_error("invoice parse failed", result.error());
    return std::unexpected(result.error());
}
const Invoice& invoice = *result;
```

## Modern features to prefer

- `auto` where the type is obvious or verbose; range-based `for`; structured bindings.
- `std::optional`, `std::variant` with `std::visit`, `std::expected`, `std::span`, `std::string_view`, `std::format` / `std::print`.
- Concepts to constrain templates instead of SFINAE; ranges and views for pipelines (watch for dangling views).
- `enum class` instead of plain enums; `nullptr` instead of `NULL`/`0`; `using` aliases instead of `typedef`.
- C++ casts (`static_cast`, etc.) instead of C-style casts; avoid `reinterpret_cast` and `const_cast`.
- Modules (C++20) only when the whole toolchain supports them reliably.

## Templates

- Keep templates simple and constrained with concepts; put implementation in headers or explicit instantiations.
- Prefer composition and type erasure over deep CRTP or metaprogramming unless performance requires it and benchmarks prove it.

## Concurrency

- `std::jthread` with `std::stop_token` for cooperative cancellation; thread pools (e.g., executors from a library) over ad hoc threads.
- Protect shared data with `std::mutex` + `std::scoped_lock` (multiple mutexes, deadlock-avoiding); `std::shared_mutex` for read-heavy data.
- `std::atomic` for simple shared counters and flags; default sequential consistency unless you can justify weaker ordering.
- Never access data from multiple threads without synchronization; run tests under TSan.
- Prefer message passing and immutable shared data.

## Undefined behaviour checklist

Dangling references and views, iterator invalidation after container modification, out-of-bounds indexing (use `.at()` in non-hot paths or `std::span` with bounds-checked debug builds), signed overflow, uninitialized variables (always initialize; `{}`), object lifetime violations, data races, strict aliasing, calling virtual functions in constructors/destructors expecting derived behaviour.

## Testing

- GoogleTest/Catch2 unit tests per component; parametrized tests for tables; GoogleMock for interfaces at boundaries.
- Sanitizer builds in CI (ASan+UBSan on every PR, TSan for concurrent code).
- Fuzz input parsers with libFuzzer.

## Performance

- Measure with Google Benchmark, `perf`, VTune; check generated code (Compiler Explorer) for hot paths.
- Prefer contiguous containers (`std::vector`, `std::array`, flat maps); `reserve` known sizes; avoid unnecessary allocations and copies; move where appropriate.
- Avoid virtual dispatch in tight loops when it shows in profiles; consider data-oriented design.
- Do not micro-optimize without evidence.

## Security

- Bounds checks for untrusted input; no C string functions; safe integer arithmetic for sizes.
- Hardened standard library modes in CI and, where acceptable, production.
- Treat all deserialization as untrusted; use maintained libraries (nlohmann/json, simdjson, protobuf) with size limits.

## Review checklist

- [ ] Warnings as errors on all compilers; clang-tidy and clang-format clean.
- [ ] No owning raw pointers; RAII for every resource; rule of zero.
- [ ] Const correctness; `explicit`, `override`, `final`, `[[nodiscard]]`, `noexcept` where appropriate.
- [ ] Consistent error strategy; exception safety considered.
- [ ] No dangling views or iterator invalidation; synchronization for shared data.
- [ ] Tests pass under ASan, UBSan and TSan.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Raw new is faster." | `make_unique` has zero overhead and prevents leaks. |
| "`shared_ptr` everywhere avoids lifetime thinking." | It hides ownership, adds atomic overhead and creates cycles. Default to `unique_ptr`. |
| "We will add sanitizers later." | Memory bugs found later are CVEs. Run them in CI now. |
