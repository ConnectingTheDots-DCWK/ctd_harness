# Package CLAUDE.md template (cap: 80 lines / 4 KB)

For a small, bounded unit (a package, crate or library). The README serves consumers; this file serves contributors and states why, not the API.

```markdown
# <package>

<One sentence: identity and purpose.> Root: `<relative path>/CLAUDE.md`.
Knows nothing of <consuming app or sibling>; <such code> belongs in <place>.

## What is here

| Path | Purpose and constraint |
|---|---|
| `<path>` | <one line> |

## Rules

- **<Bold rule.>** <One line of why.> Guard: `<test path>`.

## Traps

- **<Name>.** Symptom, cause, fix, guard test.

## Not here, and why

- <Declined feature>: <reason>.

## Check

```sh
<command>
```
```

Notes:
- Exclude this file from the published artifact (for example an ignore file for the package manager).
- Public surface lives in the README, not here.
- Planned obsolescence is stated here with a link to the plan and "keep changes minimal until then".
