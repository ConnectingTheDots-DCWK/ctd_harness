Applies to test files and directories in any language; language-specific test detail lives in the language rules.

## Validity

- **A test is shown to fail without the fix.** Remove the guarded change, watch the test go red, then restore it; the PR records that this was done.
- **Assert the bad value fails too.** A test that compares a value with itself, or that passes for the old behaviour, proves nothing.
- **Tests reproduce the shape of the real input.** Nested directories, realistic sizes and the exact reproducing input of a fixed bug, not only the minimal mechanism.
- **Every shipped bug gets a regression test** that keeps the original failing input.
- **Count what ran.** Conformance suites assert how many cases ran and were skipped, and ask the system which variant is active, so a misconfigured leg cannot pass silently. Counts live in the test, not in prose.
- **Verify the shipped artefact.** A packaged build is launched and exercised; inspecting its metadata is not verification.
- **Relationships over magic numbers.** Assert gaps, ordering and documented bounds rather than two values that move together or hard-coded generated ids.

## Scope

- **Do not test the framework, language or serialiser.** A getter equalling itself, or a button that only calls its callback, is covered by the flow through it.
- **Test each rule once, where it runs.** A binding or wrapper is tested only for crossing: the request arrives, results come back whole and in order, encodings convert, cancellation is safe, bad input fails with a reason.
- **A second suite is an equivalence cross-check, not a copy.** Where two implementations claim to agree, one test runs both over the same inputs and compares them.
- **Invariants over a registry are held by one test** that walks it, not by prose.
- **Decision tables are enumerated cell by cell**, with the doc comment holding the same table.
- **Shared fixtures need a drift check.** See the `cross-language-fixtures` skill.

## Doubles

- **No mock frameworks.** Hand-written fakes, in-memory implementations, recording fakes and real loopback servers are the standard double; a loopback server also models redirects, partial bodies and ranges that a mock client cannot.
- **Prefer real files and real collaborators**, faking only the heavy runtime; hardware and native plugins sit behind a small interface.
- **Fixtures that touch the real system** use a throwaway directory and a distinct identity, and teardown asserts everything was removed.

## Time and async

- **Time is injected.** A numeric clock or fake-async scope drives every timer test; the wall clock is never read.
- **Wait for the event, never the clock.** Poll or await the condition with a shared helper; any timeout is a ceiling, not a delay. Only a negative assertion needs elapsed time, and a comment says why.
- **Enforced by a hook or lint** that bans sleeping calls and mock-framework imports in test directories, with a commented allowlist for the negative-assertion case.

## Style and layout

- **Name files by the invariant or feature**, such as `<feature>_test.*`, and tests by the behaviour they pin.
- **Build local factories at the top of the test** rather than sharing mutable setup; shared helpers sit in non-test files.
- **Release resources in the test that acquires them**, using the framework's teardown hook.
- **Give a failure message to any non-obvious assertion**, stating what the expectation protects.
- **Build an expensive arrangement once**, combine its read-only assertions, and put mutating steps last.
- **Fixtures sit beside the tests** in a per-scenario folder; a fixture shared across languages follows the fixtures skill.
- **Measure before optimising a slow suite**, and keep tests that name a shipped bug, cross-cutting guards and sole coverage of a wire shape.
- **Benchmarks assert ratios or counts**, not absolute times, and must at least compile in CI.

## Gates and CI

- **Public repositories run their tests in CI on every PR** (forks never run our local hooks); locally, only fast checks run on commit and anything over about 30 s runs on push or in CI.
- **Baseline gates may only shrink.** The baseline file is rewritten only to remove entries, and CI rejects a diff that adds one.
- **CI matrices use `fail-fast: false`** and cover supported OSes and toolchain versions only: oldest supported, newest, and any downstream-bundled one.
- **Heavy tests are gated by an environment variable**, and the skip message names the missing tool or variable.
