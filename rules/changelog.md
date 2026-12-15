# Changelog conventions

- **The changelog is curated and written for the consumer** of the package or app, not for maintainers; it is not a commit log.
- **Entries sit in Keep a Changelog groups**: Added, Changed, Deprecated, Removed, Fixed, Security; empty groups are omitted.
- **Unreleased work goes under `## Unreleased`**; a release renames that heading to `## <version>` (optionally with a date) and leaves no `Unreleased` section behind, so the release tooling can extract the section by heading.
- **Each entry is one or two lines**: what changed for the consumer, in plain words and the present or past tense used throughout the file.
- **Library entries name the affected public symbol** in backticks, with a changed default in parentheses, e.g. ``Added `Widget.dense` (default `false`).``
- **App entries describe what the user sees or can now do**, not the code that produces it.
- **Rationale, implementation detail, pinning tests and internal refactors stay out**; reasons go to docs or ADRs, because a changelog that explains itself stops being read.
- **Breaking changes are flagged** with a leading `**Breaking:**` and, where possible, the migration in one line.
- **Deprecations say what replaces the symbol** and, when known, the release that removes it.
- **Security entries describe the effect and the fixed version**, never exploit detail.
- **An outside contributor is credited at the end of their entry**, `(by @handle)` or the name they prefer; the maintainer's and Claude's own work carries no credit. A contribution we reworked still names its author.
- **The entry is added in the same PR as the user-noticeable change**, not reconstructed at release time.
- **Only one `CHANGELOG.md` is the source of truth** per released unit; release notes are extracted from it, never rewritten by hand.
- **British English, no emoji, no PR or issue numbers as the only description**; a link is allowed after the sentence.
- **A length lint is recommended** (for example, a `tool/` script failing on entries longer than two lines or on unknown group headings), run in the check script and CI.

```markdown
## Unreleased

### Added
- `Client.retry` accepts a `backoff` callback (default: exponential).

### Fixed
- `Parser.parse` no longer throws on an empty input (by @contributor).

### Removed
- **Breaking:** `Config.legacyMode`; remove it from your configuration.
```
