# README and public repo docs

## README for consumers

README is short and is not a feature list: one paragraph per area, then links to the docs site and changelog. A shipped feature is a docs page plus a changelog entry; the README changes only if an area paragraph does. Maintainer notes live in CLAUDE.md, which is excluded from published packages.

## Public repo skeleton

```markdown
# <name>

<One paragraph: what this repo is, and what it is not.>

## I want to...

| I want to... | Go here |
|---|---|
| <install it> | <link> |
| <report a bug> | <link> |
| <read the docs> | <link> |

## What is here

| Path | Contents |
|---|---|
| `<path>` | <one line> |

## Licence

<Licence statement and link.>
```

Link to authoritative copies instead of duplicating them.

## Public doc set for a library or binding

README, LICENSE, SECURITY, CHANGELOG, a consuming guide (`docs/consuming.md`), a contract page transcribed from upstream where one exists, and a runnable example directory.

## Other conventions

- A licence file that points to the canonical copy still counts as the LICENSE file; the trade-off is that GitHub licence detection will not recognise a pointer.
- Reversible config choices (for example a temporary redirect) state the why, the exact retirement steps, and post-deploy `curl` checks with the expected status.
- Bug-report guidance is three lines: steps, actual, expected, plus version and whether it reproduces on a fresh state.
- CONTRIBUTING opens with thanks, a quick path (browser edit link) and a full path, lists pre-PR commands, and ends with licence terms.
- Tables for file maps and layouts; no emoji in documentation prose.
- Changelog: curated, consumer-facing, one voice; see the ctd changelog rule.
