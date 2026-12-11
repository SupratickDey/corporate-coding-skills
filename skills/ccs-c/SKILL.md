---
name: ccs-c
description: C coding standard (C11/C17/C23) - build with CMake or Meson, compiler warning flags, clang-format and clang-tidy, naming, header hygiene, memory management and ownership rules, bounds-checked string and buffer handling, integer safety, error handling patterns, undefined behaviour avoidance, SEI CERT C and MISRA C guidance for embedded, concurrency, sanitizers, fuzzing, static analysis and testing with Unity, CMocka or Criterion. Use when writing, reviewing or setting up C code, embedded firmware, system utilities, libraries or C CI.
---

# C Standard

C gives full control and no safety net. Every rule here exists to prevent memory corruption, undefined behaviour and security vulnerabilities. SEI CERT C is the baseline; MISRA C:2023 applies to safety-critical embedded projects.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Language | C17 (C11 minimum; C23 where compilers support it); no compiler-specific extensions without a wrapper macro |
| Build | CMake (3.25+) or Meson; out-of-source builds; `compile_commands.json` exported |
| Compilers | GCC and Clang both in CI where possible |
| Warnings | `-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wsign-conversion -Wformat=2 -Wnull-dereference -Wdouble-promotion -Wcast-qual -Wstrict-prototypes -Wmissing-prototypes -Werror` |
| Hardening | `-D_FORTIFY_SOURCE=3 -fstack-protector-strong -fstack-clash-protection -fPIE -pie -Wl,-z,relro,-z,now`; `-fcf-protection` on x86 |
| Format | clang-format with a checked-in `.clang-format` |
| Static analysis | clang-tidy (cert-*, bugprone-*, clang-analyzer-*), cppcheck, CodeQL or Coverity for critical code |
| Dynamic analysis | AddressSanitizer, UndefinedBehaviorSanitizer, MemorySanitizer (Clang), ThreadSanitizer, Valgrind |
| Tests | Unity, CMocka or Criterion; CTest integration; coverage with gcov/llvm-cov |
| Fuzzing | libFuzzer or AFL++ for every parser and input-handling function |

## Naming and layout

- Functions and variables `snake_case`; types `snake_case_t` is reserved by POSIX, so use `snake_case` struct tags with typedefs like `invoice` or a project prefix; macros and constants `UPPER_SNAKE_CASE`.
- Prefix all public symbols with the library name (`acme_buffer_append`) to avoid collisions; `static` for everything file-local.
- One header per module with include guards (`#ifndef ACME_BUFFER_H`) or `#pragma once` if all toolchains support it.
- Headers declare the minimal public interface; implementation details stay in `.c` files (opaque structs: `typedef struct acme_buffer acme_buffer;`).
- Include what you use; headers must compile on their own.

## Memory management

- Every allocation has a single, documented owner responsible for freeing it. Document ownership in function comments ("caller owns the returned buffer and must call `acme_buffer_free`").
- Check every `malloc`/`calloc`/`realloc` return value. Use `calloc` or explicit initialization; never read uninitialized memory.
- `realloc` safely: assign to a temporary, check for `NULL`, then replace.
- Set pointers to `NULL` after freeing when the pointer remains in scope; never double free.
- Pair allocation and deallocation in the same module; provide `create`/`destroy` functions for opaque types.
- Use a single exit path (`goto cleanup;`) for functions acquiring multiple resources.
- Avoid variable-length arrays and unbounded `alloca`.
- Consider arena or pool allocators for performance-critical or embedded code (no dynamic allocation after init in MISRA contexts).

```c
int acme_load_config(const char *path, acme_config **out) {
    int rc = ACME_ERR_IO;
    FILE *f = NULL;
    acme_config *cfg = NULL;

    if (path == NULL || out == NULL) return ACME_ERR_INVALID_ARG;
    *out = NULL;

    f = fopen(path, "rb");
    if (f == NULL) goto cleanup;

    cfg = calloc(1, sizeof *cfg);
    if (cfg == NULL) { rc = ACME_ERR_NOMEM; goto cleanup; }

    rc = acme_parse_config(f, cfg);
    if (rc != ACME_OK) goto cleanup;

    *out = cfg;
    cfg = NULL;   /* ownership transferred */
    rc = ACME_OK;

cleanup:
    if (f != NULL) fclose(f);
    acme_config_free(cfg);
    return rc;
}
```

## Strings and buffers

- Never use `gets`, `strcpy`, `strcat`, `sprintf`, `scanf("%s")`, `strtok` (not reentrant).
- Use bounded functions and always pass buffer sizes: `snprintf` (check return for truncation), `strnlen`, `memcpy` with verified lengths; `strlcpy`/`strlcat` where available or a project-safe wrapper.
- Track lengths explicitly; prefer `(pointer, length)` pairs over NUL-terminated strings for binary data.
- Validate all lengths from untrusted input before using them for allocation or copying.
- Format strings are always literals: `printf("%s", user)` never `printf(user)`.

## Integer safety

- Use fixed-width types (`uint32_t`, `int64_t`) for data formats; `size_t` for sizes and indexes.
- Check for overflow before arithmetic on untrusted values (`if (a > SIZE_MAX - b)`), or use `__builtin_add_overflow`/C23 `ckd_add`.
- Beware of signed/unsigned comparisons and implicit conversions (enable `-Wconversion`).
- Never shift by negative amounts or by the type width or more.
- Signed overflow is undefined behaviour; do not rely on wraparound.

## Error handling

- Functions return an error code (an enum with `0` for success) and deliver results via out-parameters; or return a pointer with `NULL` on error plus an error-retrieval function. Pick one convention per library.
- Check every return value, including `close`, `fclose`, `write` (partial writes) and `snprintf`.
- Use `errno` only immediately after calls that set it; save it before calling other functions.
- Provide `acme_strerror(int code)` for messages.

## Undefined behaviour to avoid

Null dereference, out-of-bounds access, use after free, double free, uninitialized reads, signed overflow, strict aliasing violations (use `memcpy` for type punning), data races, modifying string literals, sequence point violations (`i = i++`), misaligned access, returning pointers to local variables. Sanitizers in CI catch many of these.

## Concurrency

- C11 `<threads.h>` or POSIX threads; protect shared state with mutexes; use `<stdatomic.h>` for lock-free counters with explicit memory orders only when you understand them.
- Avoid non-reentrant functions in threaded code (`strtok`, `localtime`; use `strtok_r`, `localtime_r`).
- Run tests under ThreadSanitizer.

## Embedded specifics

- Follow MISRA C where required; document deviations.
- No dynamic allocation after initialization; static buffers sized at compile time.
- `volatile` only for memory-mapped I/O and variables shared with ISRs, not for thread synchronization.
- Keep ISRs short; defer work to the main loop or RTOS tasks.
- Use static assertions (`_Static_assert`) for size and layout assumptions.

## Testing

- Unit-test modules in isolation with a test framework; mock hardware and OS interfaces via link-time substitution or function pointers.
- Run the full test suite under ASan+UBSan in CI; Valgrind for leak checks where sanitizers are unavailable.
- Fuzz every function that parses external input, with corpus seeds committed.

## Review checklist

- [ ] Builds with the full warning set as errors on GCC and Clang; clang-tidy and cppcheck clean.
- [ ] Every allocation checked and freed by a documented owner; cleanup paths on all errors.
- [ ] No unsafe string functions; all buffer sizes passed and validated.
- [ ] Integer overflow checks on untrusted arithmetic; no signed overflow reliance.
- [ ] Every return value checked; consistent error convention.
- [ ] Tests pass under ASan, UBSan (and TSan for threaded code); parsers fuzzed.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "The input is always well formed." | Until an attacker sends it. Validate every length and bound. |
| "`strcpy` is fine, I checked the length." | The next maintainer will not. Use bounded functions so the safety is visible. |
| "Sanitizers are too slow for CI." | They catch memory bugs that become CVEs. Run them on every PR. |
