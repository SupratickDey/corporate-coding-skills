---
name: ccs-dart-flutter
description: Dart and Flutter standard - null safety, strict lints, widgets, state management, testing. Use when writing or reviewing Dart or Flutter apps.
---

# Dart and Flutter Standard

Effective Dart (style, documentation, usage, design) is the foundation. Flutter code should be composable, testable and fast.

## Toolchain baseline

| Concern | Standard |
| --- | --- |
| Version | Latest stable Flutter and Dart 3.x (Flutter 3.50 deprecates `package:flutter/material.dart` and `cupertino.dart` for `material_ui` and `cupertino_ui`; migrate with `dart fix --apply --code=migrate_design_widgets`; for web, `dart:html`, `dart:js`, `dart:js_util` and `package:js` are deprecated for `dart:js_interop` and `package:web`); versions pinned with FVM or in CI |
| Format | `dart format` (CI: `dart format -o none --set-exit-if-changed .`); width via `formatter: page_width:` in `analysis_options.yaml` (language 3.7+) |
| Lint | `analysis_options.yaml` (strict flags under `analyzer: language:`) including `package:very_good_analysis` or `package:flutter_lints` plus stricter rules; `strict-casts`, `strict-inference`, `strict-raw-types` enabled |
| Analyzer | `flutter analyze` (or `dart analyze`) with zero issues |
| Dependencies | `pubspec.lock` committed for apps; version ranges for packages; `dart pub outdated` reviewed |
| Tests | `flutter test` (unit and widget), golden tests, `integration_test` package; mocktail for mocks |
| Codegen | `build_runner` for freezed, json_serializable, Riverpod generators; generated files committed or generated in CI consistently |

## Naming and style

- `UpperCamelCase` types and extensions; `lowerCamelCase` members, variables, constants; `lowercase_with_underscores` for files, directories, packages and import prefixes.
- Private members start with `_`.
- Prefer `final` locals and fields; `const` constructors and widget instances wherever possible.
- Use relative imports within `lib/` consistently (or package imports; pick one with a lint).
- Doc comments `///` for public APIs.

## Language features

- Sound null safety: avoid `!` (null assertion) except where invariants are guaranteed and commented; use `?`, `??`, `?.`, and flow analysis.
- `late` only when initialization is guaranteed before use (DI, `initState`).
- Records for lightweight multiple returns; patterns and `switch` expressions for destructuring.
- `sealed class` hierarchies for states and results with exhaustive switches.
- Immutable data classes with `freezed` or hand-written `copyWith`/`==`/`hashCode`; JSON via `json_serializable` with validation.
- Extension methods for readability, not for hiding logic.

```dart
sealed class OrdersState {
  const OrdersState();
}
final class OrdersLoading extends OrdersState { const OrdersLoading(); }
final class OrdersLoaded extends OrdersState {
  const OrdersLoaded(this.orders);
  final List<Order> orders;
}
final class OrdersFailed extends OrdersState {
  const OrdersFailed(this.message);
  final String message;
}

Widget buildBody(OrdersState state) => switch (state) {
      OrdersLoading() => const Center(child: CircularProgressIndicator()),
      OrdersLoaded(:final orders) when orders.isEmpty => const EmptyOrders(),
      OrdersLoaded(:final orders) => OrdersList(orders: orders),
      OrdersFailed(:final message) => ErrorView(message: message),
    };
```

## Errors and async

- Throw `Exception` subclasses for recoverable errors and `Error` for programming errors; never throw strings.
- Catch specific types (`on SocketException catch (e)`); never empty catch blocks; log with stack traces.
- Always `await` futures or explicitly mark fire-and-forget with `unawaited()` and error handling (`unawaited_futures` lint on).
- Cancel `StreamSubscription`s and dispose controllers in `dispose()`.
- Heavy CPU work (JSON parsing of large payloads, image processing) in isolates (`Isolate.run` / `compute`).
- Set timeouts on network calls (`.timeout(...)` or client configuration).
- Install `FlutterError.onError` and `PlatformDispatcher.instance.onError` handlers that report to crash reporting (Crashlytics, Sentry) with personal data scrubbed.

## Architecture

```
lib/
  app/                 app widget, router, theme, DI setup
  features/<feature>/
    data/              DTOs, services (API clients), repositories
    domain/            use cases and domain models (optional)
    presentation/      widgets, screens, controllers/blocs/notifiers
  core/                shared utilities with specific names, networking, error types
```

- Layers follow the official guide (https://docs.flutter.dev/app-architecture/guide): UI layer in `presentation/` (views and view models), data layer in `data/` (repositories and services), and an optional domain layer in `domain/` (use cases) only for logic shared by several view models. Dependencies point downward only: views to view models, view models to use cases or repositories, use cases to repositories, repositories to services.
- State management: choose one per app and apply consistently - **Riverpod** (3.x; recommended for new apps), **Bloc/Cubit** (strict event-driven flows), or Provider for small apps. Business logic lives in notifiers/blocs, not widgets.
- Dependency injection through Riverpod providers or `get_it`; no global mutable singletons.
- Navigation with `go_router` (typed routes) including deep link validation.

## Widgets

- Small, focused widgets; extract widget classes rather than helper methods returning widgets (better rebuild scoping and tooling).
- `const` constructors everywhere possible.
- `StatelessWidget` unless local ephemeral state is needed.
- Keep `build` pure and cheap: no I/O, no heavy computation, no object creation that can be cached.
- Use `Key`s correctly for lists of stateful items.
- Respect platform conventions (Material 3 and Cupertino adaptivity) and responsive layouts (`LayoutBuilder`, breakpoints).

## Security

- Secrets never embedded in the app; use backend-issued tokens.
- Tokens in `flutter_secure_storage` (Keychain/Keystore), never in `SharedPreferences`.
- HTTPS only; certificate pinning only with rotation strategy.
- Release builds with `--obfuscate --split-debug-info`; remove debug logging.
- Validate deep link parameters and platform channel input.
- Minimise permissions; request at time of use with clear rationale.

## Accessibility

- `Semantics` widgets for custom controls; meaningful labels on icons and images; support text scaling (avoid fixed heights for text); contrast; focus order; test with TalkBack and VoiceOver; `flutter test` with `meetsGuideline(textContrastGuideline)` and other accessibility guidelines.

## Performance

- Profile in profile mode with DevTools (frame chart, rebuild stats, memory).
- Avoid unnecessary rebuilds: select fine-grained state (`ref.watch(provider.select(...))`, `BlocSelector`), split widgets, `const`.
- `ListView.builder`/slivers for long lists; cache and resize images (`cacheWidth`); avoid `Opacity` and `saveLayer`-heavy effects in animations; use `RepaintBoundary` judiciously.
- Keep app size small: deferred loading for web, tree shaking icons, analyze size with `--analyze-size`.

## Testing

- Unit tests for domain and state logic; widget tests for UI behaviour with `pumpWidget` and finders by semantics or keys; golden tests for design-critical widgets (with consistent fonts); integration tests for critical journeys on CI devices/emulators.
- Mock with mocktail; fake repositories; `ProviderContainer` overrides for Riverpod; `bloc_test` for Blocs.

## Review checklist

- [ ] `dart format`, `flutter analyze` (strict lints) clean; tests pass.
- [ ] No unjustified `!` or `late`; sealed states with exhaustive switches.
- [ ] Futures awaited or `unawaited` with handling; subscriptions and controllers disposed.
- [ ] Business logic outside widgets; consistent state management and DI.
- [ ] Secure storage for tokens; obfuscated release builds; no embedded secrets.
- [ ] Accessible semantics; performance checked in profile mode.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "setState everywhere is simpler." | It couples logic to widgets and makes testing hard. Use the chosen state management. |
| "SharedPreferences is fine for the token." | It is plain text on disk. Use secure storage. |
| "Golden tests are flaky." | Usually fonts or platform differences. Pin fonts and run goldens on one platform in CI. |
