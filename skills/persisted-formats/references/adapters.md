# Language adapters

The core rules are language-neutral. These notes cover only what differs.

## Dart

- Atomic write: write `path.tmp` in the same directory, then `File.rename`. Compare paths with `path.equals`, not string equality.
- Version gate: parse to `Map<String, Object?>`, read the version with a typed helper, run migrations on the map, only then build the model.
- Enums: persist `enum.name`; read with a lenient lookup that falls back to a declared default. Never use `.index`, `runtimeType` or `toString()` for wire names (release obfuscation renames them). A lint on those is better than prose.
- Make `flush` return a sealed result type.
- Tests that touch real files use a temp directory and tear it down.

## Rust

- Atomic write: `tempfile::NamedTempFile::new_in(dir)`, write, `sync_all`, `persist(target)`. Same filesystem is required for rename to be atomic.
- Version gate: deserialise to `serde_json::Value` (or `toml::Value`), check `version`, migrate on the value, then `from_value` into the model. Do not use `deny_unknown_fields` on authored formats you want to round trip.
- Enums: `#[serde(rename_all = "snake_case")]` plus `#[serde(other)]` for a safe unknown variant where the class allows it.
- Errors: a `thiserror` enum with kinds (`TooNew { found, supported }`, `Corrupt { path }`), not strings.

## TypeScript

- Atomic write (Node): write to a temp file in the same directory, `fsync`, `fs.rename`. In a browser, `localStorage` writes are atomic per key; use prefixed keys, never rename them, and migrate on change.
- Version gate: parse to `unknown`, validate with a schema library (Zod or similar) after migrating; never trust `JSON.parse` output as typed.
- Enums: string literal unions persisted by value; read with a guard that falls back to a default.
- Keep migrations as plain functions `(raw: Record<string, unknown>) => Record<string, unknown>` in an ordered list.
