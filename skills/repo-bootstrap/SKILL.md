---
name: repo-bootstrap
description: Bring a ConnectingTheDots repo (new or existing) onto the ctd harness via a chore/ rollout PR. Use when adopting the harness, onboarding a repo or syncing its config with the templates.
---

# Bootstrapping a repo onto the harness

Templates live in `${CLAUDE_PLUGIN_ROOT}/templates`. Report each step as run or not run; never tick one you did not run. Details: `references/templates-map.md` (which template, where, when), `references/existing-repo.md` (migrating a hand-rolled kit), `references/verification.md` (the checklist).

## Flow

1. **Branch.** From the default branch: `chore/adopt-ctd-harness`. Clean tree first; one PR, several commits, each conventional (`chore(harness): 🔧 ...`).
2. **Survey.** Languages present, public or private, existing hook kit (`tool/hook.sh`, `tool/trufflehog/`, `mise_pin.sh`, doctor and pre_push scripts), `scripts/` directory, CLAUDE.md size, release workflows. Decide which templates apply (map reference).
3. **Copy templates** that apply, byte for byte, from `${CLAUDE_PLUGIN_ROOT}/templates`: base set (`.editorconfig`, `.gitattributes`, `mise.toml`, `.pre-commit-config.yaml`, `.claude/settings.json`, `.github/dependabot.yml`, `.github/zizmor.yml`, `.github/workflows/security.yml`), then per language (Dart, web, Rust, C#, C/C++, Python). An existing file is merged, not overwritten: keep repo-specific entries (excludes, tool pins, ecosystems), take the template's structure, and say why each difference stays.
4. **Edit the copies only where the repo differs:** pins in `mise.toml` for the tools it uses, `dependabot.yml` ecosystems and directories, hook `files` regexes, `CODEOWNERS`. Every `exclude` keeps a reason comment.
5. **Remove the hand-copied kit** the templates replace, only when equivalent: confirm the replacement covers each check the old file ran (secret scan, PATH handling, pin check, scoped pre-push), then delete `tool/hook.sh`, `tool/trufflehog/`, `mise_pin.sh`, doctor and pre_push scripts, and fix every reference (docs, CI, CLAUDE.md). A check with no replacement stays, and is listed in the PR.
6. **Move `scripts/` into `tool/`** with `git mv`; update callers (workflows, hooks, docs, package scripts). Scripts are Python (stdlib) or shell.
7. **Wire hooks:** `mise trust && mise install`, then `pre-commit install --hook-type commit-msg --hook-type pre-push --hook-type pre-commit` (with Git LFS, `git lfs install --local --force` first). The config includes `ctd-commit-msg` and `ctd-branch-name` from the harness at a released `rev`.
8. **Workflows:** call the harness reusable workflows at their major tag (`ConnectingTheDots-DCWK/ctd_harness/.github/workflows/{secrets,actions-lint,release-notes}.yml@v0`; `templates/.github/workflows/security.yml` is the caller for the first two), never copies; drop local copies they replace. **Public repos run their tests in PR CI** through the same check entry the hooks use (`tool/check.sh`); private repos may rely on local hooks. Run zizmor with `.github/zizmor.yml`.
9. **Slim CLAUDE.md** with the `ctd:claude-md-authoring` skill: keep domain knowledge only, delete what core.md or a rule already states.
10. **Labels and templates:** the org `.github` repo supplies issue forms, PR template, SECURITY.md and CONTRIBUTING.md; delete near-identical local copies, keep ones with real extras (`ctd:gh-labels-templates`); a kept `ISSUE_TEMPLATE/config.yml` carries the org's contact links, the security one included. Sync labels only when asked.
11. **Verify** with `references/verification.md`: `ctd-doctor` and the repo's own check command, then paste results into the PR.
12. **PR:** title follows the commit convention (`chore(harness): 🔧 adopt the ctd harness`); body lists templates adopted, files deleted with their replacements, deliberate deviations and what was not run. Merge with a **merge commit** (a rollout PR is several commits), only when asked. Branch protection, secrets and org settings are not touched.

## New repo

Same flow with nothing to remove: copy the base set and the language templates, `tool/check.sh` as the one definition of green, a short CLAUDE.md from `claude-md-authoring/references/root.md`, `CHANGELOG.md` with `## Unreleased`, README, licence files. First commit on a `chore/` branch is allowed; the default branch only receives merges.
