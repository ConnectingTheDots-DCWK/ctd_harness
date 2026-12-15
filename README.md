# ctd_harness

The shared Claude Code plugin of [ConnectingTheDots](https://github.com/ConnectingTheDots-DCWK): the conventions every one of our repositories follows, delivered so an agent only loads what applies to the files it is working on. A repository's own `CLAUDE.md` keeps only its domain knowledge.

This repository is both the plugin `ctd` and the marketplace `connectingthedots`.

## Install

Org members get the plugin through the organization's managed settings. Contributors get it from the repository they cloned, whose `.claude/settings.json` declares it; run once per clone:

```sh
claude plugin install ctd@connectingthedots --scope project
```

Or by hand:

```sh
claude plugin marketplace add ConnectingTheDots-DCWK/ctd_harness
claude plugin install ctd@connectingthedots
```

The hooks act only in ConnectingTheDots repositories: a git remote under `ConnectingTheDots-DCWK`, or a project `.claude/settings.json` that enables `ctd@connectingthedots` (forks). Elsewhere the plugin stays silent. `CTD_DISABLE=1` turns it off; `CTD_FORCE=1` turns it on anywhere.

## How it loads

| Tier | What | When it enters context |
|---|---|---|
| Always-on | `context/core.md`, and the current repository's part of `context/ecosystem.json` | session start (and again after compaction) |
| Path-scoped | `rules/*.md`, mapped by `rules/index.json` | the first time a matching file is read or edited in a session |
| On demand | `skills/*` | when the task calls for it; only the description is listed up front |
| Zero context | hooks, `bin/`, `.pre-commit-hooks.yaml`, reusable workflows, `templates/` | never: they act instead of being read |

The git conventions are enforced twice: a Claude hook denies non-conforming `git commit` messages, branch names and staged `.env` files, and the same checks run for humans as git hooks:

```yaml
# .pre-commit-config.yaml
- repo: https://github.com/ConnectingTheDots-DCWK/ctd_harness
  rev: v0.1.5
  hooks:
    - id: ctd-commit-msg
    - id: ctd-branch-name
```

## Tools

Each is a `bin/` command inside Claude sessions and a pre-commit hook id elsewhere (`.pre-commit-hooks.yaml`); `--help` gives the details.

| Command | Checks or does |
|---|---|
| `ctd-check-commit-msg`, `ctd-check-branch` | commit subject and branch name conventions |
| `ctd-scan-secrets` | TruffleHog over staged changes, a range or the whole history, with the repository's own detectors from `tool/trufflehog/config.yaml` |
| `ctd-pre-push` | runs the checks `tool/pre_push.json` maps to the changed paths |
| `ctd-lint-claude-md` | CLAUDE.md size caps and links |
| `ctd-check-changelog` | changelog structure; `--release <ver>` prints a version's notes |
| `ctd-check-version` | manifests, changelog and tag agree on the version |
| `ctd-check-imports` | import boundaries from `import-rules.yaml` |
| `ctd-mise-pin`, `ctd-doctor` | read a tool pin; check a contributor's setup |
| `ctd-sbom` | write the SBOM of a product's build; look its packages up in Grype's vulnerability database |
| `ctd-sync-labels` | sync a repository's labels from `labels.json` (default: the org set) through `gh` |
| `ctd-repo-settings` | bring a repository's GitHub settings and `default` ruleset to the org baseline (`--apply`) |

`ctd-ecosystem` is for Claude sessions and this repository only: `show [name]` prints how our projects connect, and `check` compares that map with GitHub.

Reusable workflows: `secrets.yml`, `actions-lint.yml`, `release-notes.yml`, `sbom-scan.yml` (call them `@v0`). Action: `.github/actions/sbom`. Starting configs for a repository are in `templates/`; the `ctd:repo-bootstrap` skill applies them.

## Develop

```sh
python3 -m unittest discover -s tests   # hook and convention tests
python3 tool/check_budget.py           # context budgets
claude plugin validate .
claude --plugin-dir .                  # try it in a session
```

Hooks are Python 3.9+, standard library only.

## License

Licensed under either of [Apache License, Version 2.0](LICENSE-APACHE) or [MIT license](LICENSE-MIT) at your option.
