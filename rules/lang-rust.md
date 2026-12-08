Applies to Rust sources, Cargo manifests and toolchain files.

## Toolchain and workspace
- **The toolchain is pinned in the root `rust-toolchain.toml`** with an exact version, `rustfmt` and `clippy` components, and every shipped target; `rust-version` in Cargo.toml matches it, with no per-crate copy. A parent-directory pin also covers a nested workspace.
- **Shared metadata, dependencies and lints are declared once in the workspace.** Use `[workspace.package]`, `[workspace.dependencies]` (one spelling per dependency, a comment for any feature or pin choice) and `[workspace.lints]`.
- **Every crate inherits lints from the workspace** with `[lints] workspace = true`; clippy runs with warnings denied in CI and the pre-push hook.
- **Dependencies prefer pure-Rust backends** (default features off where needed) so consumers need no C toolchain.
- **Crates whose generated output is a contract are exact-pinned (`=x.y.z`)**, as are pre-release dependencies; git dependencies pin a tag, never a branch.
- **Binaries commit `Cargo.lock` and CI builds with `--locked`.**
- **Licence and advisory policy is enforced by `cargo-deny` (`deny.toml`)** rather than prose.
- **Libraries are licensed `MIT OR Apache-2.0`**, set in `[workspace.package]`.
- **Formatting is `cargo fmt` with a committed `rustfmt.toml` if defaults are overridden.**

## Lints
Canonical table for the workspace `Cargo.toml`:

```toml
[workspace.lints.rust]
unsafe_op_in_unsafe_fn = "warn"
missing_debug_implementations = "warn"
missing_docs = "warn"
unreachable_pub = "warn"

[workspace.lints.rustdoc]
broken_intra_doc_links = "warn"

[workspace.lints.clippy]
pedantic = { level = "warn", priority = -1 }
cast_precision_loss = "allow"
doc_markdown = "allow"
match_same_arms = "allow"
missing_errors_doc = "allow"
missing_panics_doc = "allow"
module_name_repetitions = "allow"
similar_names = "allow"
too_many_lines = "allow"
dbg_macro = "warn"
use_self = "warn"
redundant_clone = "warn"
print_stdout = "warn"   # libraries do not print or exit on their own
print_stderr = "warn"
exit = "warn"
```

- **Lint exceptions are scoped to the narrowest declaration and carry a reason.** Generated code is allowed at its `mod` line, and a per-file `allow` (for example `float_cmp` in a test) has a justifying comment.
- **Binary and FFI crates may allow `unreachable_pub` or `missing_docs` per crate**, with a reason, instead of editing the shared table.

## Profiles
- **Release uses `lto = "fat"` and `codegen-units = 1`**, plus `strip = true` for shipped binaries.
- **A bench profile keeps `debug = true`** so profilers show symbol names.
- **A size-optimised profile (`opt-level = "s"`, `panic = "abort"`) is separate** so native libraries never abort.
- **Target-specific `rustflags` live in `.cargo/config.toml`**, not on command lines.
- **A tool with heavy dependencies of its own is its own workspace.**

## Unsafe and FFI
- **Every crate declares `#![forbid(unsafe_code)]` except boundary crates.** Boundary crates use `#![deny(unsafe_code)]` crate-wide and `#[allow(unsafe_code)]` on one `ffi` module, because `forbid` cannot be locally overridden. A CI grep (or `cargo-geiger`) holds that unsafe appears only there.
- **Each unsafe export documents `# Safety`**, and each unsafe block carries a `// SAFETY:` comment.
- **Every `extern "C"` function runs its body under a panic guard** (`catch_unwind`) that returns an error value, so a panic never unwinds into C; threads the library spawns are guarded likewise.
- **Integers cross the boundary as fixed-width types** (`u32`, `i64`), never `usize`.
- **Failures report a reason through an out-pointer**, and exported handles are taken by shared reference with interior locking.

## Tests
- **A test must be able to fail**: remove the guarded line and watch it go red; do not test `std`, serde or Cargo. `cargo-mutants` on core crates backs this.
- **Integration tests live in `crates/<crate>/tests/`**, helpers in `tests/common/mod.rs`.
- **Property tests use `proptest` with committed regression seeds.**
- **Slow or download-dependent tests are `#[ignore = "needs X: <command>"]`**, and CI runs them with `-- --ignored`.
- **Committed generated artefacts (golden files, cbindgen headers) are verified by a test that fails on diff**, and `BLESS=1` rewrites them.
- **Feature variants are tested separately**: `--all-features`, then `--no-default-features` into a separate `--target-dir`.
- **Benchmarks compile in CI and assert ratios**, not absolute timings.
- **Cross-language shared rules (such as regexes) are tested from one fixture file**, since `\w`, `\d` and `\b` differ between Rust and ASCII-only engines.
