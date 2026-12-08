---
name: cross-language-fixtures
description: Shared conformance fixtures read by several language implementations, regenerate-and-diff for generated code, fixture digest and drift checks. Use when adding or changing any of these.
---

# Cross-language fixtures and generated artefacts

Two implementations that cannot see each other agree only if a test compares them. The shared fixture is the contract; the spec is the prose around it.

## Authoring a shared fixture set

1. Write the spec first, then the reference implementation, then the fixtures.
2. Store fixtures as plain JSON: per case an `input`, the `expected` result and a short `why`. Keep one directory with a README beside it saying how it is regenerated.
3. Generate the fixtures with the real tool, through one named script or one ignored test. The diff of the regenerated files is the review.
4. Keep expected traces to what an observer can see; internal state makes other implementations brittle.
5. Check each case fails for the right reason (break the implementation, see that case go red), and validate the fixtures themselves (schema, unique ids).
6. Parse numbers by their spelling where a runtime merges integers and floats (JavaScript, dart2js): read `1` and `1.0` as distinct tokens, or avoid ambiguous cases.

## Consuming it from each language

- Every implementation has a test that loads the same files and compares output byte for byte; none keeps a private copy of the cases.
- Each suite asserts how many cases ran and how many were skipped, so a loader that silently finds nothing fails.
- A wire name or enum order is pinned once against a shared vocabulary file, not in every language's tests.

## Drift checks

- Record the fixture digest in a contracts file and fail CI when they differ: `python3 scripts/fixture_digest.py check <fixtures-dir> <contracts.json>`. `update` rewrites the digest after a reviewed regeneration; entries marked `"frozen": true` cannot change, only be superseded by a new version.
- A fixture copied between repositories is checked on the consumer side against the source's recorded digest. A copy without a check is not acceptable, and a comment must never claim a check that does not exist.
- Deliberate duplication (transcribed tokens, mirrored tables) is recorded as a transcription naming its source, backed by a script that compares them rather than by "change both" prose.

## Generated code and data

- CI regenerates from the pinned source and runs `git diff --exit-code`; any diff fails. Details and a workflow snippet in `references/regenerate-and-diff.md`.
- Generated files carry a header marking them generated, are excluded from lint and format, and are never edited by hand: regenerate instead.
- For binary layouts, a layout test compares sizes and offsets with a ground-truth tool (the platform compiler or the source of the definitions).
- Native bindings get a canary test pinned against independent ground truth that runs first, so an ABI mismatch is reported as that and not as a hundred failures.

## Before finishing

1. Regenerate, then confirm the working tree diff contains only intended changes.
2. Run the digest check and every language's conformance suite.
3. Update the contracts file only after review.
