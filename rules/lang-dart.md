Conventions for Dart code, `pubspec.yaml` and `analysis_options.yaml`, Flutter or not.

## Toolchain

- **The SDK version is pinned in `.fvmrc`, and local commands run as `fvm dart` / `fvm flutter`.** The formatter differs between SDKs; CI reads the version from `.fvmrc` instead of using fvm.
- **Multi-package repos use a Melos workspace; each package exposes `<pkg>:get|analyze|format:check|test|check`, and the root `check` aggregates every package with no exceptions.** Fast pure-Dart suites run first; scripts use `cd x && cmd` so they work in sh and cmd.exe.
- **`dart test` for pure Dart, `flutter test` for Flutter packages, run from the package directory when tests read relative fixtures.** `dart analyze` is not `flutter analyze`.
- **Analysis is scoped to `lib test` (and `bin`, `hook` where present).** A bare `dart analyze` walks into example directories.
- **The workspace root holds no code.** A package published standalone never takes `resolution: workspace`.
- **Never `rm -rf build` or `.dart_tool`; use `fvm flutter clean`.** A stale build stamp makes native-assets builds skip forever (a PreToolUse hook is the right enforcement).

## Lints

- **Every package has its own `analysis_options.yaml`: `package:lints/recommended` for pure Dart, `flutter_lints/flutter` for Flutter packages (a plugin whose `lib/` must stay pure Dart takes the pure set; its example takes the Flutter one).** A Flutter-assuming ruleset is the first way a Flutter dependency sneaks into a pure package.
- **On top of the baseline: `strict-casts`, `strict-raw-types`, `strict-inference`, `unawaited_futures`, and `public_member_api_docs` for published libraries.**
- **CI and hooks run `dart analyze --fatal-infos` and `dart format --set-exit-if-changed`.** Fast enough for pre-commit.
- **Perf lints (`avoid_slow_async_io`, `use_decorated_box`, `use_colored_box`, `unnecessary_to_list_in_spreads`) are on for Flutter packages.** Each override states its reason in a comment.

## Package boundaries

- **Pure-Dart packages never import `package:flutter`.** A seam check (pubspec closure must not contain Flutter) holds this in CI; tests then run under `dart test`. It greps only the `- <package>` lines of `dart pub deps --style=list`: Flutter's Dart prints a `Flutter SDK` banner, under fvm and in CI alike.
- **Pure Dart uses `package:meta` (`@immutable`), never `flutter/foundation` (it pulls `dart:ui`), and plain callbacks instead of `ChangeNotifier`.** `meta` is never constrained above the version Flutter pins.
- **Native code is built through build hooks (`hook/build.dart`, `@Native`), not Flutter plugin machinery.**
- **Hooks always build from source; after editing the native crate, `.dart_tool/hooks_runner` is cleared (package and app) before a test result is trusted.** A `native:clean` Melos script is the enforcement.
- **A test never `dart run`s a child process that re-runs a build hook.** The helper is built once as its own package.
- **Cross-package access goes through the public barrel; never import another package's `src/`.** One file names the concrete implementation behind a seam, and moved symbols leave no re-export shim.

## API design

- **Closed families are `sealed` classes with exhaustive `switch`; bool parameters are named.** A new kind is its own subtype, not a flag.
- **FFI: native pointers sit behind `Finalizable` + `NativeFinalizer`; FFI enums map by exhaustive `switch`, never by index.**
- **Host-overridable abstract classes (for example localizations) ship a `Default` implementation that hosts extend, never implement.** A new getter is then a minor change.
- **Public API evolves without breaking: new constructor parameters are nullable, old getters keep type and value, and new behaviour gets a new member.**
- **Optional observer hooks cost at most a null check when unobserved.** A nullable callback disables the feature.
- **Platform splits use a one-line conditional-export facade (`export 'native/x.dart' if (dart.library.js_interop) 'web/x.dart';`).** The shared half imports no backend.
- **Type names avoid collisions with Flutter SDK names; otherwise `import ... hide X` or an alias.**

## Data and strings

- **Decoded JSON is read through a path-tracking reader, not `as String?` / `as int` casts.** A bare `TypeError` from a cast says nothing about where the data was wrong; catch `Exception` subtypes.
- **Anything on a log line, wire message or error code is a string literal or enum `.name`, never `runtimeType` or `toString()`.** Release obfuscation renames them; a grep hook or custom lint holds this.
- **Dart regex `\w` and `\b` are ASCII-only.** Use Unicode property classes with `unicode: true`, and pin behaviour with a fixture shared across languages.
- **NUL is written `'\u0000'` in source.**

## Async and isolates

- **Host-visible operations run through one chained queue; code inside the queue never awaits the queue.** Stale continuations are invalidated with a token, and the API exposes `idle` so tests can wait for it.
- **A scheduler tick never waits on a slow await.**
- **Isolate boundaries carry plain data (flattened errors), not exception objects; `get_it` is per-isolate.** Spawned isolates call `addErrorListener` and report to the host.
- **An isolate blocked in FFI cannot be killed, so deadlines, memory and recursion limits live in the engine as host-supplied fields.** The isolate that started a handle frees it.
- **Streams that must work under `FakeAsync` use `StreamTransformer`, not an interposed `StreamController`.** A test keeps proving a request completes on microtasks alone.
- **Web-capable packages test on both compilers and two browsers (`dart test -p chrome,firefox --compiler dart2js,dart2wasm`; Firefox under `xvfb-run`).** Config reaches JavaScript by file, not `--define`.

## Publishing to pub.dev

- **`.pubignore` replaces `.gitignore`, so every pattern is repeated and anchored (`/build/`), and `CLAUDE.md` is listed.**
- **A test or CI step builds the real archive and asserts every tracked file under `lib/`, `hook/`, `bin/` is in it (CLAUDE.md files excepted: `.pubignore` keeps them out).** `--dry-run` does not resolve imports, so it cannot catch a missing file.
- **`pub publish --dry-run` shows zero warnings; documentation lives in `doc/`; `hook/` holds only `build.dart`; asset directories keep a `.gitkeep`.**
- **Publishing runs from a version tag (`v<ver>` or `<package>-v<ver>`); only the first version is published by hand.**
- **iOS/macOS plugins set the Podfile `platform` floor, pin every pod target in `post_install`, and raise the floor in `project.pbxproj` to match.**

## Tests

- **No mock frameworks (mockito, mocktail); hand-written fakes and real in-memory implementations are the doubles.**
- **Local factory closures sit at the top of `main()`, `addTearDown(dispose)` follows every construction, and non-obvious expectations carry `reason:`.**
- **A test that pins a performance or identity invariant fails when the key or isolation is removed.**
