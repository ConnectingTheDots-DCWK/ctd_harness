---
name: organisation
description: ConnectingTheDots values, team and project map. Use when a change may affect another of our repos, when scoping or prioritising, or when a request may conflict with our values.
---

# Who we are and how our projects connect

The values' own words live on https://connecting-the-dots.dev; `references/values.md` says what each asks of a piece of work, with an example. The map lives in the harness's `context/ecosystem.json` and nowhere else.

## A change that may reach another project

1. **Is it visible outside this repository?** Public API, package name or version, file or wire format, release assets and their names, URLs, workflow inputs, hook ids, licence. If none of these moves, stop here.
2. **List what depends on it:** `ctd-ecosystem show <repository or product>`. Follow the list one step further when a dependant re-exports or republishes what changed.
3. **Look at the dependant** when you can read it: does it use the part that changed? Say "affected", "not affected" or "could not check", never a guess.
4. **Prefer the change that breaks nobody:** add beside the old one, deprecate, remove in the next major version.
5. **Report it** in the PR body and the final summary: each affected project, what it needs, and in which order (upstream is released first; `ctd:release`).

```markdown
## Reaches

- `ripple_effect_dart_integration`: affected, move the engine pin and release a patch
- `ripple_effect_c_cpp_integration`: not affected, does not ship this target
```

Reporting is the whole step: open issues, branches or PRs in another repository only when the maintainer asks.

The map covers public repositories and products by name. What connects closed repositories is in their own CLAUDE.md, and stays there: never copy it into a public file, issue or PR.

## Scoping for this team

One maintainer and Claude, with contributions as a welcome extra.

- **Count upkeep, not only the build.** A dependency, a platform or an option is paid for on every later release. Name that cost when proposing one.
- **Finish before starting.** A smaller thing released beats two half done; say what you would leave out.
- **Automate a check or drop it.** A step somebody must remember will be forgotten. No rotations, sign-offs or second reviewers.
- **"Help wanted" is an invitation, not a plan.** Work that has to happen has the maintainer or Claude behind it.
- **Make contributing easy anyway:** a README that builds, a quick and kind answer, credit by name.

## Keeping the map true

- A repository created, renamed, archived or made public, or a dependency between ours added or dropped, changes `context/ecosystem.json` in the harness, in a PR of its own.
- `ctd-ecosystem check` compares the map with GitHub, read-only. Run it after such a change and before a harness release.
- A link needs evidence: a file in the public repository that proves it, or `public-site`. Record what exists, not what is planned.
