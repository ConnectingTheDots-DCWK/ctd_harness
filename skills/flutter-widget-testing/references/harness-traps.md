# Flutter widget-test harness traps

Each item describes a default that makes a green test misleading.

## Surface and platform

- The default surface is small. Set size and pixel ratio explicitly; reset in `addTearDown`:
  `tester.view.physicalSize = const Size(1400, 900); tester.view.devicePixelRatio = 1.0; addTearDown(tester.view.reset);`
- Desktop-only behaviour (hover, shortcuts, scrollbars) needs `debugDefaultTargetPlatformOverride` or `TargetPlatformVariant.desktop()`.
- Gestures default to touch. `tester.createGesture(kind: PointerDeviceKind.mouse)` and `startGesture(..., kind:)` give mouse semantics.
- Key events carry real characters: `tester.sendKeyEvent` for logical keys, `sendKeyDownEvent` with `character:` for text.

## Time and async

- `testWidgets` runs under `FakeAsync`. Real I/O hangs; use `await tester.runAsync(() async { ... })` for the real-async part only.
- Only `Timer`s, `Future.delayed` and tickers follow `pump(Duration)`. `DateTime.now()` stays at the real time unless a clock is injected.
- `pumpAndSettle` throws on endless animations; pump explicit durations for spinners.
- Tests wait for events, never wall-clock time. A negative assertion ("nothing happens") is the only place for a bounded pump, and carries a comment.
- Debounced or timer-backed stores: no `await store.flush()`; dispose in `addTearDown`.
- Streams under `FakeAsync`: use `StreamTransformer`; keep a test that proves the request completes on microtasks alone.
- Assets: `rootBundle.load` + `utf8.decode`. `loadString` on large assets decodes in an isolate that the test clock never pumps.
- A plugin that loads native code (PDF renderers, FFI engines) needs its library path set in `flutter_test_config.dart`; skip the test with a clear message when the artefact is absent.

## Rendering

- The test font (Ahem) draws square em boxes. Measure text-fit and breakpoints with the shipped fonts loaded via `FontLoader`.
- Semantics are enabled by default; assert on `SemanticsNode` labels deliberately and dispose the handle.
- Widget tests always draw a frame, so layout errors surface even if no assertion looks at them.
- `Size.contains` / `Rect.contains` exclude the right and bottom edge; probe points inside the box, not on the edge.
- Pump with the production `Key` (`ValueKey`) for real behaviour; use a fixed key to cover the second-build path.

## Dependencies

- Native plugins do not load under `flutter test`. Override platform access through a provider seam in the harness (for example the shared-preferences provider) instead of the plugin channel.
- Leaf widgets that take callbacks pump without a `ProviderScope`; reserve scoped harnesses for tests of the state itself.
- Dialogs, menus and snackbars need the surrounding `MaterialApp`, `Navigator` or `Overlay`; a snackbar inside a dialog lands behind the barrier.

## Hygiene

- Shared harnesses live in non-`_test` files. A helper gains a parameter only when a test passes it.
- Create controllers, notifiers and stores in local factory closures at the top of `main()`, each followed by `addTearDown(x.dispose)`.
- Tests named for the invariant (`<feature>_test.dart`); `reason:` on any non-obvious expectation.
