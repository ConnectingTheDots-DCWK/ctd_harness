# Keeping docs in sync with code

Principle: a fact has one source; everything else is generated, linked or tested against it.

## Mechanisms

- **Facts from source.** Copy from README, changelog, specs, tool descriptions, help strings. Code wins on disagreement.
- **Generated reference.** One script produces node, command or API reference from the definitions' description fields. Hand-written prose lives outside the served content. A test refuses a missing description. The generator re-runs at every release even if nothing was added and reports orphan outputs. CI regenerates and fails on a diff.
- **Single link table.** Every doc URL the product emits is an entry in one table (an enum or links module). A test resolves each entry against the docs source and skips itself when that source is absent. UI panels say one sentence and link out; links are a trailing line with an outbound marker, not a button.
- **Tests tying docs to code.** The reference page's headings are read by a test in the product repo, so exposing a tool without documenting it fails. Each tool description ends with a link to its docs section.
- **No second lists.** Vocabularies derive from what parses them; a test compares copies to the source.
- **Checkable claims.** Make no claim the product cannot back; state privacy and security scope feature by feature.

## Checks worth adding (scripts, so they cost no context)

| Check | Catches |
|---|---|
| Regenerate-and-diff | Stale generated reference |
| Changelog entry to page map | Features without docs |
| Diátaxis lint | Wrong page type or missing closing section |
| Referenced-path lint | CLAUDE.md or ADR links to missing files or tests |
| Spellcheck, en-GB for prose with an identifier allowlist | Spelling drift without renaming code |
| Translation drift | Source pages newer than their translated twin |
| External host grep | Fonts or CDNs contradicting a privacy claim |
