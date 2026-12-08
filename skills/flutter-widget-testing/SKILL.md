---
name: flutter-widget-testing
description: Use when writing or debugging Flutter widget tests (testWidgets, pump, gestures, hangs, fonts), or adding contrast, text-scale, text-fit or pseudo-locale tests.
---

# Flutter widget testing

Harness defaults differ from production, so a green widget test can say nothing. Work through the relevant section; `references/harness-traps.md` has the full trap list and `references/text-fit-gate.md` the text-fit and pseudo-locale gate.

## Before trusting a test

- Show the test red without the fix, then green with it.
- For visual features, render a PNG from the widget test and look at it; also run the example app once, since nothing replaces looking.
- Pin non-obvious invariants (build counts, cached identity, keys) so the test fails if the isolation is removed.
- No mock frameworks; use hand-written fakes and real in-memory implementations.

## Harness traps (short list)

- The default test surface is small: set an explicit size (`tester.view.physicalSize` plus `devicePixelRatio`, reset in `addTearDown`) and do not rely on a specific number.
- `startGesture` defaults to touch: pass `kind: PointerDeviceKind.mouse` for hover and desktop behaviour; use `TargetPlatformVariant.desktop()` for desktop-only paths.
- Real awaits (file, isolate, network) hang inside `testWidgets`: wrap them in `tester.runAsync`, or avoid them.
- Only timers follow `pump`; `DateTime.now()` does not move. Use `Timer`/`clock`, and wait for events or `pumpAndSettle`, never wall-clock sleeps.
- Assets: use `rootBundle.load` and `utf8.decode`; `loadString` of large assets decodes in an isolate the test clock never pumps.
- Debounced stores: never `await store.flush()` under the fake clock; dispose them (`addTearDown(dispose)`).
- The test font draws square em boxes: do not tune breakpoints or text-fit against it.
- Semantics are on by default; key events need real characters; `Size.contains` is exclusive on the right and bottom edge.
- Native plugins do not load: load the engine or stub the plugin in `flutter_test_config.dart`; override platform providers (for example the shared-preferences provider) in the harness.
- Pump with the production key (`ValueKey`) to match real behaviour, or a fixed key to exercise the second-build path.
- Overlays, dialogs and menus have no `Scaffold`/`Navigator` unless the harness supplies them.

## Contrast tests

- Measure WCAG 2.1 AA from the real theme colours: 4.5:1 for text, 3:1 for boundaries and focus indicators.
- Pin intentional separators below the floor explicitly so a drift in either direction fails.
- Test colour-vision palettes too, and assert that the known-bad default palette fails, so the test proves it can fail.

## Text scale and text-fit

- Chrome is checked at text scale 2.0; wrap the pump in `MediaQuery` with `TextScaler.linear(2.0)`.
- Fail on `RenderFlex` overflow exceptions and clipped (`TextOverflow`) text; ellipsised single lines in fixed-height boxes are acceptable.
- For a whole-suite gate (large scale in English, 1.25 in a pseudo-locale, committed baseline that only shrinks), read `references/text-fit-gate.md`.

## Pseudo-locale tests

- Pump under a bracketing delegate (for example `[Ünïcödé ~~~]` with roughly 30 to 40 percent extra length) so un-localized literals show up as unbracketed words and long strings expose layout limits.
- Resolve strings lazily from `AppLocalizations` in widgets; strings captured in cached constructor parameters do not update on locale change, and the pseudo-locale test catches that.

## Cross-checks

- When two things read one fact (a panel and a text report, a painter and a hit-tester), test them against each other over every arrangement and share one arithmetic module. Guards can read every `Text` off the widget tree.
