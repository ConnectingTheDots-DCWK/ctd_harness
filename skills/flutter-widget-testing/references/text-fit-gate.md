# Text-fit and pseudo-locale gate

A tool reruns the existing widget suite under hostile text conditions and fails only on layout damage.

## Runs

- Large text scale (2.0) in English.
- Moderate scale (1.25) in a pseudo-locale (bracketed, accented, 30 to 40 percent longer), pumped under a delegate that wraps every localized string. Any word on screen without brackets is un-localized.

## What fails

- `RenderFlex` overflow exceptions and clipped text (`TextOverflow.clip`, text cut by a fixed-height ancestor).
- Ordinary assertion failures in the rerun are ignored (the suite's own assertions assume the default scale); a compile error fails loudly.

## Baseline policy

- Known sites live in a committed `baseline.json`. The gate fails on any site not in the baseline.
- `--update` may only remove entries; CI rejects a baseline diff that adds one. `--list` prints current sites.
- Measure with the shipped fonts loaded, not the test font.

## Placement

- The tool lives in `tool/` (stdlib and `flutter_test` only) and runs path-scoped in pre-push or CI, since a full rerun is slow. Pre-commit holds only fast checks.
- Fixed-height boxes hold one ellipsised line or grow with the `textScaler`; geometry persisted in documents is laid out at its designed size, so it is exempt from scaling.
