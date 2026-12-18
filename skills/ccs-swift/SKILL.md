---
name: ccs-swift
description: Swift 6 standard - SwiftPM, strict concurrency, SwiftLint, API design, error handling, SwiftUI, testing. Use when writing or reviewing Swift.
---

# Swift Standard

Safe, expressive Swift following the Swift API Design Guidelines. Clarity at the point of use is the top priority. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Latest stable Swift (6.4 released 2026-09-15) and Xcode; Swift 6 language mode with complete strict concurrency checking for new code; App Store uploads need Xcode 26+ with the OS 26 SDKs |
| Packages | Swift Package Manager (modularize features into local packages); `Package.resolved` committed |
| Format | swift-format or SwiftFormat with a committed config |
| Lint | SwiftLint with `force_unwrapping` and `implicitly_unwrapped_optional` (both opt-in: list them under `opt_in_rules` and set `severity: error`) and `force_try` (on by default, error) |
| Tests | Swift Testing (`@Test`, `#expect`) for new tests; XCTest for UI tests and legacy; snapshot tests where valuable |
| SBOM | SwiftPM can generate SPDX or CycloneDX SBOMs (Swift 6.4); attach one to release builds |
| CI | `xcodebuild test` or `swift test`, with treat-warnings-as-errors |

## Naming (API Design Guidelines)

- Types and protocols `UpperCamelCase`; everything else `lowerCamelCase`; acronyms uniformly cased (`urlString`, `URLSession`).
- Name by role, not type (`var greeting: String`, not `var string`).
- Methods read as grammatical phrases at the call site: `x.insert(y, at: z)`, `list.remove(at: i)`.
- Mutating/non-mutating pairs: `sort()`/`sorted()`, `append(_:)`/`appending(_:)`.
- Protocols describing what something is are nouns (`Collection`); capabilities end in `-able`, `-ible`, `-ing` (`Equatable`, `ProgressReporting`).
- Boolean properties read as assertions (`isEmpty`, `hasPrefix`).

## Types and optionals

- Prefer `struct` and `enum` (value semantics); use `class` when identity or reference semantics are required; mark classes `final` unless designed for inheritance.
- Model states with enums with associated values; exhaustive `switch`.
- `let` by default.
- Optionals: no force unwrapping (`!`) or `try!` in production code; use `guard let`, `if let`, `??`, optional chaining. Implicitly unwrapped optionals only for `@IBOutlet` in legacy UIKit code.
- Access control explicit: `private`/`fileprivate` by default, `internal` for module APIs, `public` only for package interfaces.

## Error handling

- Throwing functions for recoverable errors; error enums conforming to `Error` (and `LocalizedError` for user-facing messages).
- Typed throws (`throws(NetworkError)`) where the error set is closed and callers benefit.
- `Result` for callback-based APIs only; prefer `async throws`.
- Never swallow errors with empty `catch {}`; log with `Logger` (OSLog) and surface appropriately.
- `fatalError`/`precondition` only for programmer errors.

## Concurrency (Swift 6)

- `async`/`await` for asynchronous code; no completion-handler pyramids in new code.
- Structured concurrency: `async let` and `TaskGroup`; avoid unstructured `Task {}` except at UI entry points; store and cancel long-running tasks.
- `@MainActor` for UI state and view models; actors to protect mutable shared state.
- Types crossing concurrency domains are `Sendable`; fix strict concurrency warnings instead of using `@unchecked Sendable` (allowed only with a documented reason and internal synchronization).
- Swift 6.2+: for app and script targets enable default `MainActor` isolation; mark work that must leave the actor `@concurrent`; do not add `nonisolated` to dodge diagnostics.
- Respect cancellation (`try Task.checkCancellation()`), set timeouts on network requests.

```swift
@MainActor
@Observable
final class OrdersViewModel {
    private(set) var state: LoadState<[Order]> = .idle
    private let repository: OrdersRepository

    init(repository: OrdersRepository) { self.repository = repository }

    func load() async {
        state = .loading
        do {
            state = .loaded(try await repository.recentOrders())
        } catch is CancellationError {
            state = .idle
        } catch let error as URLError where error.code == .cancelled {
            state = .idle
        } catch {
            state = .failed(error)
        }
    }
}
```

## SwiftUI architecture

- Views are small, declarative and free of business logic; extract subviews.
- State ownership: `@State` for view-local state; `@Observable` view models (Observation framework) or `@StateObject`/`@ObservedObject` on older targets; `@Environment` for dependencies and shared services; `@Binding` for child edits.
- Unidirectional data flow: views send intents to view models; view models update state.
- Dependency injection via initializers or environment, so previews and tests can use fakes.
- Navigation with `NavigationStack` and typed paths.
- Previews for primary states (loading, empty, error, content), using fake data.

## Networking and persistence

- `URLSession` with async APIs, request timeouts, and `Codable` models decoded and validated at the boundary; a thin API client abstraction for testing.
- App Transport Security on (HTTPS only); certificate pinning only with a rotation plan.
- SwiftData or Core Data with background contexts for heavy work; migrations planned.

## Security and privacy

- Secrets and tokens in the Keychain (with appropriate accessibility, such as `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`), never in `UserDefaults`, plist files or code.
- No API keys that grant privileged access embedded in the app; use a backend.
- Data Protection classes for files containing sensitive data.
- Privacy manifest (`PrivacyInfo.xcprivacy`) and purpose strings maintained; request permissions just in time.
- Validate deep links and universal link parameters as untrusted input.
- Log with `Logger` and privacy annotations (`\(email, privacy: .private)`).

## Accessibility

- Dynamic Type support; accessibility labels, hints and traits on custom controls; sufficient contrast; VoiceOver navigation order verified; respect Reduce Motion.
- Test with Accessibility Inspector and XCUITest accessibility audits (`performAccessibilityAudit()`).

## Testing

- Swift Testing: `@Test("rejects expired refund") func ...`, parameterized tests with `arguments:`, `#expect` and `#require`.
- Protocol-based fakes for repositories and clients; inject clocks (`any Clock<Duration>`).
- UI tests for critical journeys; snapshot tests (swift-snapshot-testing) for design-sensitive components.

## Performance

- Profile with Instruments (Time Profiler, Allocations, Leaks, SwiftUI instrument).
- Avoid heavy work on the main actor; use lazy stacks for long lists; minimize view invalidation by scoping observable state.
- Watch retain cycles in closures (`[weak self]` where the closure outlives the call and captures self).

## Server-side Swift

- Vapor or Hummingbird; structured logging with swift-log; metrics with swift-metrics; async database drivers; same API and security standards as other services.

## Review checklist

- [ ] swift-format/SwiftFormat and SwiftLint clean; Swift 6 concurrency checks pass without unchecked escapes.
- [ ] No force unwraps or `try!`; errors handled and logged.
- [ ] Value types by default; explicit access control.
- [ ] UI state on `@MainActor`; tasks cancelled appropriately.
- [ ] Secrets in Keychain; privacy manifest updated; ATS on.
- [ ] Accessible UI; tests with Swift Testing for logic.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "Force unwrap is safe here." | Crashes in production prove otherwise. Use `guard let` with a clear failure path. |
| "`@unchecked Sendable` silences the compiler." | It silences data race detection. Fix the design or document the synchronization. |
| "UserDefaults is fine for the token." | It is unencrypted plist storage. Use the Keychain. |
