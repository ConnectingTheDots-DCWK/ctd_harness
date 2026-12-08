Conventions for Flutter packages and apps (loads in addition to the Dart rules).

## Rebuilds and performance

- **Rebuilds are isolated per slot: a cached widget instance is returned unchanged when its inputs are unchanged, and its closures are stable (top-level functions, tear-offs, one cached theme per variant).** A test pins build counts and fails if the caching is removed.
- **`ListenableBuilder` wraps only cheap widgets that depend on the listenable, never an editor or expensive widget that already listens to its own controller.**
- **`setState` is guarded on an actual change.**
- **High-frequency values use a dedicated `ValueNotifier`, notified once per operation and never mid-transition.**
- **High-cardinality visuals are painters or shaders batched per colour, and paint and hit-test share one geometry object.**
- **Decoded image size is bounded (`ResizeImage` at logical size times DPR); `FileImage` is evicted and the SVG cache cleared before a reload.** Image viewers show an error builder naming the real failure.
- **Perf scanning is limited to hot paths (`build`, `paint`, `performLayout`, `hitTest`, `shouldRepaint`).** Its output is a list of undecided items, not a profile; measure first.

## State

- **Decision order for state: app state in Riverpod; UI position that must survive rebuilds on a long-lived session or controller; project-scoped consumers receive the object by constructor; hot values use `ValueNotifier`; tree lookups use inherited handles.**
- **Platform access sits behind an overridable provider seam, and leaf widgets take callbacks so they pump without a `ProviderScope`.**
- **A widget that listens in `initState` implements `didUpdateWidget`.**
- **`.of(context)` is read inside `build` so cached slots keep updating.** Locale-dependent data is not passed through cached constructor parameters, and strings resolve lazily from `AppLocalizations` (functions, not `late final` Strings).

## Theme and accessibility

- **Colours come from the `ColorScheme`; there is no private palette.** Third-party widgets get an explicit theme, since `null` resolves to light.
- **Chrome honours the OS text scale up to a ceiling of 2.0 (WCAG 1.4.4).** Fixed-height boxes hold one ellipsised line or grow with the `textScaler`; persisted document geometry is laid out at its designed size.
- **Colour is never the only mark** (underline links, vary stroke weight, test colour-vision palettes).
- **Contrast is held by tests: 4.5:1 for text and 3:1 for boundaries (WCAG 2.1 AA).**
- **A text-fit gate reruns the suite at large text scale and in a pseudo-locale, and fails on overflow or clipping not in a committed baseline.** Baselines only shrink; CI rejects a diff that adds an entry. Details in the `flutter-widget-testing` skill.

## Library widgets

- **Library widgets do not require `Material` (no bare `InkWell`), and overlays above hit-tested areas use `IgnorePointer`.**
- **A package with global registries is wrapped in one factory so the host controls resources and wording.** A package whose layout needs diverge is replaced by a small hand-rolled widget instead.
- **Crash hooks set both `FlutterError.onError` and `PlatformDispatcher.instance.onError` (not `runZonedGuarded`), and still call `presentError`.**

## Widget traps

- **A dialog has no `Scaffold`, so snackbars land behind its barrier; overlays avoid `BackdropFilter`.** A dialog-owned `TextEditingController` lives in a `State` and is disposed after the exit transition.
- **Menu items take no `shortcut:`, and key bindings sit below the `Navigator`.** A host above the `Navigator` needs its own `Overlay`; nested FABs set `heroTag: null`.
- **Nested scroll views are bounded; `FittedBox` needs a bounded parent; `Flexible` only lays out inside its own `Row`/`Column`.** Split panes stretch the cross axis.
- **A borderless field needs `filled: false` and every border state set to none (one shared helper).** `DropdownButtonFormField` reads `initialValue` once, so it is keyed.
- **A surface with other tap handlers has no `onDoubleTap` (it adds a timer window).** Precision drags use `DragStartBehavior.down`; overlays use `TextFieldTapRegion`; scroll restoration uses `PageStorageKey`.

## Tests

- **Assets are read with `rootBundle.load` plus `utf8.decode`, never `loadString`.** Large `loadString` decodes in an isolate that the test clock never pumps.
- **A debounced store is never awaited with `flush()` in a widget test; it is disposed instead.** Under the fake clock the await hangs.
- **Harness traps (surface size, pointer kind, fonts, `runAsync`) are in the `flutter-widget-testing` skill.**
