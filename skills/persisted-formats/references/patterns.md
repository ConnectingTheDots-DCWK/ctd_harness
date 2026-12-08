# Patterns

## Envelope plus payload

When a payload belongs to another component, store two independent versions: the envelope's and the payload's. If either is newer than the reader, apply the class rule. A bare legacy shape without an envelope is version 0 only if declared so.

## Lenient raw readers versus strict codecs

Indexing and scanning tools may read raw maps leniently. Display and rewrite go through the strict, gated codec. A raw-JSON writer must gate the version itself, keep the trailing newline, and avoid codec round trips. Test any lenient walker against the real codec.

## Conflict handling for editable documents

- Clean in memory and the file moved on disk: reload.
- Dirty in memory and the file moved on disk: conflict; block the write and ask.
- Do not rely on file modification times across clones or checkouts; compare content or a sorted-key sidecar.

## Settings and stores

- App-wide preferences, per-project facts and ephemeral state each get their own store.
- A preference that describes the reader never travels inside an exported artefact.
- Tests override the settings provider; they never fall back to a real default store.

## Caches

- Do not cache what one document can answer; derive instead.
- Serialise async mutators of a stateful index so readers never see an intermediate cleared state.
- Stable ids over paths; on ambiguous matches mint a new id rather than guess.
- Persisted indexes contain no paths outside the project root.

## Migration step shape

```
migrate(map, from):
    while from < CURRENT:
        map = STEPS[from](map)    # pure, Map -> Map
        from += 1
    return map
```

Each step has a literal before/after test. Never edit a released step; add a new one.
