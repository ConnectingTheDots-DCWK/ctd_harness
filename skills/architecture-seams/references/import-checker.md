# Config-driven import checker

## Rules file (YAML or JSON)

```yaml
rules:
  - name: pure-core-no-io
    why: the core must build for every target and run in tests without a host
    files: ["packages/core/**"]
    forbid_imports: ["dart:io", "flutter", "node:fs", "std::fs"]
  - name: no-internal-reach
    why: internals are not API
    files: ["**"]
    forbid_regex: "/src/"
    except_files: ["packages/*/**"]        # a package may use its own internals
  - name: single-import-site
    why: one seam file wraps this dependency
    files: ["**"]
    forbid_imports: ["third_party_audio"]
    allow_files: ["packages/audio/lib/seam.dart", "packages/audio/test/seam_test.dart"]
```

`ctd-check-imports` (harness `bin/`, pre-commit id `ctd-check-imports`) implements this format. It reads `import-rules.{yaml,yml,json}` or `tool/import_rules.*` (`--config` overrides); `layer:` optionally names the importer in messages; `allow_files` takes exact paths, never globs. Package and alias imports are matched by name, relative imports by resolved repo path.

## Behaviour

- Takes explicit file paths (from a hook) or none (whole tree).
- Parses import statements per language into package names and resolves relative paths; matches names, not substrings.
- Prints every violation as `file:line: [rule-name] <layer> must not import <target> (why)` and exits non-zero.
- In whole-tree mode a rule that matches no file is an error, so renamed directories cannot silently disable it.

## Wiring

- Pre-commit: a local hook, check-only, passing changed files.
- CI: the same command without arguments inside the aggregate check.
- Existing tools cover part of this: ESLint `no-restricted-imports` or `import/no-restricted-paths` for TypeScript, `cargo-deny` and workspace manifests for Rust crates, `dependency_validator` style checks for Dart. Use them where they express the rule; use the script for the rest.

## Mutation proof

After writing a rule, add a forbidden import on purpose and confirm the checker fails, then remove it.
