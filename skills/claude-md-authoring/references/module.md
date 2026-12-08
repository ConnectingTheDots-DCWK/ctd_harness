# Module CLAUDE.md template (cap: 150 lines / 8 KB)

One file per module or feature directory, read when working there.

```markdown
# <module name>

<One sentence of scope naming the directory `<path>/`.> Root: `<relative path>/CLAUDE.md`.

See also:
- `<sibling>/CLAUDE.md` (mandatory): <why it matters here>
- `<other>/CLAUDE.md` (optional): <why>

## What is here

<Short list or table: file or concept, one line each.>

## Boundary

- **This module knows nothing about <X>.** <Where such code belongs.>
- <Capability> can, and must not be asked to, <thing>. <Why.>

## Rules

- **<Bold rule.>** <One line of why.> Guard: `<test path>` / `<lint>` / manual.

## Traps

- **<Name>.** Symptom: <...>. Cause: <verified cause>. Fix: <...>. Guard: `<test>`.

## Not here, and why

- <Rejected alternative>: <reason>, see <ADR>.

## Check

```sh
<command that runs this module's checks>
```
```

Notes:
- If the module deviates from an ADR, say so and state what remains true.
- A file over 150 lines opens with a short key-rules block, or is sharded.
- Link specs by section number rather than restating them.
