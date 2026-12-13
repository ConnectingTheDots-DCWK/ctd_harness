# Starting a new repository

The path from an idea to a repo that already follows the conventions. Every step that creates or changes something on GitHub is outward-facing: show the plan (name, visibility, commands) and run it only after the user confirms.

## 1. Decide, then confirm with the user

- **Name:** lowercase, `snake_case` like most org repos (`fl_panel`, `dart_read_time`); a Dart package's repo name matches its pub name.
- **Visibility:** public unless the user says otherwise. Public repos run their tests in PR CI and get secret scanning for free; private ones may rely on local hooks.
- **Languages and shape:** pure Dart package or Flutter app, single crate or Rust workspace, library or app. This picks the templates and lint sets (`templates-map.md`).
- **Licence:** the user's call; the org's habit is MIT in a single `LICENSE` for Dart and Flutter packages (pub.dev reads that file), and `MIT OR Apache-2.0` (`LICENSE-MIT` plus `LICENSE-APACHE`) for Rust, Python and the rest.
- **Releasable units:** one (tags `v<ver>`) or several (`<component>-v<ver>` for every unit).

## 2. Read the conventions that apply

The always-on core already covers git, docs style, security and testing. Language rules load only when a matching file is touched, so read them **before** scaffolding: `${CLAUDE_PLUGIN_ROOT}/rules/index.json` maps globs to rule files; read the `rules/*.md` for each chosen language, plus `testing.md`, `github-workflows.md`, `changelog.md` and `git-hooks-config.md`. Skills to load as their moment comes: `ctd:claude-md-authoring` (CLAUDE.md), `ctd:docs-site` (README skeleton in `references/readme.md`), `ctd:release` (before the first release), `ctd:architecture-seams` (package layout).

## 3. Create the repository

```sh
gh repo create ConnectingTheDots-DCWK/<name> --public --description "<one line>"   # or --private
git init -b main && git remote add origin https://github.com/ConnectingTheDots-DCWK/<name>.git
```

The **root commit** is the one commit that goes straight to `main`: README (one paragraph is enough), the licence files and nothing else, as `chore: 🎉 initial commit`. Push it before the ruleset exists (step 6); everything after reaches `main` through pull requests.

## 4. Scaffold on a branch

Branch `chore/bootstrap-repo`, then follow the main flow in `SKILL.md` from step 3 with nothing to remove:

- base templates and the language templates (`templates-map.md`), merged where the toolchain generated a file (`dart create`, `cargo new`, `npm init`);
- `tool/check.sh` as the one definition of green, called by hooks and CI alike; tests on `pull_request` for a public repo;
- `CHANGELOG.md` with `## Unreleased`, a short root CLAUDE.md from `claude-md-authoring/references/root.md` (domain only; it may start nearly empty);
- no copies of the org issue forms, PR template, SECURITY.md or CONTRIBUTING.md (`ctd:gh-labels-templates`).

Wire hooks (`mise trust && mise install`, `pre-commit install` for the three hook types), run `bash tool/check.sh` and `pre-commit run --all-files`, commit in conventional slices, push, open the PR. Verify with `verification.md`.

## 5. Labels (before Dependabot's first pull request)

```sh
ctd-sync-labels --dry-run --repo ConnectingTheDots-DCWK/<name>   # the org set; read the plan
ctd-sync-labels --repo ConnectingTheDots-DCWK/<name>
```

Dependabot's `labels:` must name labels that exist, so this runs right after the repo is created. Area labels the repo needs (`area: parser`) go in its own `.github/labels.json` (the org set plus its own).

## 6. Settings and ruleset (after the bootstrap PR merges)

```sh
ctd-repo-settings --repo ConnectingTheDots-DCWK/<name>           # plan only
ctd-repo-settings --repo ConnectingTheDots-DCWK/<name> --apply
```

The baseline: merge commit and squash allowed, rebase off, merged branches deleted, secret scanning and push protection (public), Dependabot alerts, and the `default` ruleset on the default branch: no deletion, no force-push, pull request required, and required checks for the harness scans the repo's workflows call (`secrets / trufflehog`, `actions-lint / zizmor`). It runs after the merge because required checks are read from the workflows on the default branch; run earlier, the repo gets the rest and no required check, and a second run adds them. Test jobs are not required unless the user asks (`--checks`).

## 7. Report

List what was created (repo, visibility, templates, labels, settings) and what was not run. The user merges the bootstrap PR, with a merge commit.
