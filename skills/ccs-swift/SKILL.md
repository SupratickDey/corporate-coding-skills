---
name: ccs-swift
description: Swift coding standard for iOS, macOS and server-side Swift - Swift 6 strict concurrency, Swift Package Manager, SwiftFormat or swift-format and SwiftLint, API Design Guidelines naming, value types, optionals, error handling with typed throws, protocols and generics, async/await, actors and Sendable, SwiftUI architecture and state management, Keychain and data protection, networking, testing with Swift Testing and XCTest, accessibility and performance. Use when writing, reviewing, refactoring or setting up Swift code, iOS or macOS apps, Swift packages, Vapor services or Swift CI.
---

# Swift Standard

Safe, expressive Swift following the Swift API Design Guidelines. Clarity at the point of use is the top priority. Worked examples (services, error mapping, concurrency, data access and tests) are in `references/examples.md`.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Latest stable Swift and Xcode; Swift 6 language mode with complete strict concurrency checking for new code |
| Packages | Swift Package Manager (modularize features into local packages); `Package.resolved` committed |
| Format | swift-format or SwiftFormat with a committed config |
| Lint | SwiftLint (including `force_unwrapping`, `force_try`, `implicitly_unwrapped_optional` as errors) |
| Tests | Swift Testing (`@Test`, `#expect`) for new tests; XCTest for UI tests and legacy; snapshot tests where valuable |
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
