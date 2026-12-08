# Root CLAUDE.md template (cap: 100 lines / 5 KB)

The root is an index plus repo-wide facts. Everything else lives in module files.

```markdown
# <repo name>

<One paragraph: what this repo is, who it serves, and what it is not.>
Generic conventions come from the ctd plugin and are not repeated here.

## Where things live

| Path | Scope (one sentence) |
|---|---|
| `<dir>/` | <what it owns>; see `<dir>/CLAUDE.md` |

## Cross-area reading

| Change type | Read |
|---|---|
| <e.g. rename a public concept> | `<dir-a>/CLAUDE.md`, `<dir-b>/CLAUDE.md` |

## Verifying a change

```sh
<command>   # what it checks
<command>   # the one that defines green
```

## Repo-wide decisions

- **<Rule as a bold sentence.>** <One line of why.> Guard: `<path/to/test or lint>`.

## Not here, and why

- <Declined feature or approach>: <one-line reason>, see <ADR>.

## Where the prose lives

- Decisions: `docs/adrs/`. Contracts: `docs/specs/`. Plans: `docs/plans/`.
```

Notes:
- The routing table has one line per row; generate it from the tree or frontmatter where possible.
- Toolchain pins belong in a config file and a hook, not in prose; say only "pinned by <file>".
- No release state, counts or dates.
