---
name: persisted-formats
description: Use when designing or changing anything persisted (file formats, settings, caches, stores, save or wire formats): versioning, migrations, atomic writes, refusing newer files, defaults, tests.
---

# Persisted formats

Anything that outlives the process is a contract with every build that will ever read it. Work through the steps in order when adding or changing a persisted format.

## 1. Declare the format

1. **Give every format an integer version, stored in the file.** One document-wide version beats per-section versions.
2. **Keep the version, the model and the migrations together** in one format object or module, so the declaration cannot drift from the code.
3. **Declare the class** (table below). Write it in the format's source, next to the version.
4. **Persist facts, not prose.** Store enums, codes and data; the UI picks wording at read time.
5. **Persist enums by name, never by index,** and write names as string literals, never from identifiers, `runtimeType` or `toString()` (renaming and obfuscation change them). Freeze wire names when UI vocabulary changes.

## 2. Class table: what to do with a bad file

Each format declares exactly one class. The class decides the reader's behaviour.

| Class | Examples | Newer than reader | Unreadable or broken | Rewrite allowed |
|---|---|---|---|---|
| Authored | documents, projects, settings a user typed in | Refuse: read-only, all writes latched, say so in the UI and logs | Refuse: report, keep the file, never write over it | Only after a successful read of the current version |
| Cache or index | derived indexes, downloads, compiled output | Degrade to empty | Degrade to empty, log it | Yes, rebuild from source |
| Evidence or log | audit records, consent records, crash reports | Keep the file, skip unknown entries, never delete before the age cap | Read leniently (consent reads as "not given"); never repair | Append or expire by age cap only |
| Telemetry | counters, queues of events | Drop or keep until the age cap | Drop the entry, continue | Yes, bounded by count and age |

When unsure, treat the format as authored: refusing is recoverable, overwriting is not.

## 3. Read path

1. **Gate on the version before reading any field.** Newer than the reader means the class rule above.
2. **A missing version stamp on a format that always had one is broken, not old.** Only a format that predates versioning may treat a bare shape as version 0, and says so as a named constant.
3. **Migrate with pure Map-to-Map steps** (version N to N+1), independent of model types, each testable with literal inputs. There is one reader, for the current version only.
4. **Decode with typed readers** that report the field path in errors. Non-finite numbers are typed errors; do not use signed integers as JSON keys.
5. **Preserve unknown keys** through a read-modify-write where the class is authored.
6. **Never write on load.** Opening a file must not change it.
7. **Unknown stored values read as the safe state,** never as a grant or an enabled feature.

## 4. Write path

1. **Write atomically:** temp file in the same directory, flush, rename over the target. Never write in place.
2. **Serialise writes:** one write slot per file, last write wins; disposal waits for the in-flight write.
3. **Never overwrite what could not be read,** nor a file that changed on disk under unsaved edits. Keep an "unreadable" latch that blocks every write, including the one on shutdown.
4. **Guard mutators twice:** an early return at the call site and a backstop in the persist step.
5. **Skip no-op writes** by comparing the new value with the stored one.
6. **Make flush return a result** (saved, conflict, refused) so callers cannot ignore a conflict.
7. **Snapshot before destructive rewrites** (migration of an authored file): copy to a recoverable backup first.
8. **Stage downloads and caches beside the destination,** rename, then stamp completion. Guard each filesystem sweep step; directories vanish between check and use.

## 5. Defaults: two patterns

Name which one a field uses.

- **Write defaults explicitly.** For user-facing content where the default may change later: every field is written, so a new default cannot reinterpret old files.
- **Absent means default (or legacy).** For additive flags whose absence has a fixed legacy meaning: write the key only when non-default, so unchanged files stay byte-identical. Document the legacy meaning as a constant. Never change what absent means.

## 6. When to bump the version

Bump only for changes an older build would misread or corrupt. Adding an optional key an older build can ignore, or something it merely cannot display, needs no bump.

## 7. Tests (required)

- **Round trip:** write, read, write again; bytes identical.
- **Golden file per version:** a committed sample of each released version migrates to the current model.
- **Newer-than-reader:** refused or degraded per class, and no write occurs.
- **Corrupt and truncated input:** reported, file untouched.
- **Unknown keys and enum values:** survive or fall back as declared.
- **One encoder per format:** all writers produce identical bytes (test it).
- **Twin artifacts** (a constant or schema duplicated across languages) share one fixture file read by both sides.

## Checklist

- [ ] Version stored and gated before field access
- [ ] Class declared; behaviour matches the table
- [ ] Migrations are Map-to-Map with literal tests
- [ ] Atomic, serialised writes; unreadable latch
- [ ] Defaults pattern named per field
- [ ] Golden, round-trip and refuse-newer tests pass

Language adapters: `references/adapters.md`. Envelopes, lenient readers and settings stores: `references/patterns.md`.
