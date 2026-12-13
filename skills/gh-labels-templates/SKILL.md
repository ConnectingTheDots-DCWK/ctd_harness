---
name: gh-labels-templates
description: Labels, issue forms and PR templates for ConnectingTheDots repos. Use when syncing labels, adding or customising an issue form, a PR template, SECURITY.md or CONTRIBUTING.md.
---

# Labels, issue forms and templates

## What the org gives every repo

The org `.github` repository holds defaults that GitHub applies to **every repository that has none of its own**: `.github/ISSUE_TEMPLATE/` (bug and feature forms, blank issues off), `pull_request_template.md`, `SECURITY.md`, `CONTRIBUTING.md`. A new repo adds none of these. Do not copy them "to be safe": a copy drifts.

Inheritance is per file: a repo's own `ISSUE_TEMPLATE/` folder replaces the org's forms entirely (all of them, `config.yml` included), and its own `pull_request_template.md` replaces the org's. GitHub has no inheritance for labels, workflows or rulesets.

## When a repo needs its own

- **Issue form:** the repo has inputs the generic form cannot ask (a platform matrix, a corpus, a version of a dependency), or extra kinds (research, release checklist). Copy the org's `bug.yml`, `feature.yml` and `config.yml` into `.github/ISSUE_TEMPLATE/` (all three, since the folder replaces the set), then add or alter fields. Keep `labels:` pointing at labels that exist, and keep `blank_issues_enabled: false` and the org `config.yml` contact links (the security report link above all).
- **PR template:** the repo has extra verification (benchmarks, accuracy numbers, ADR). Start from the org's, keep its checklist lines (conventional title, tests, changelog) and add the repo's.
- **SECURITY.md:** the repo has a threat model worth stating (what counts as a vulnerability). Keep private reporting through GitHub Security Advisories and "supported versions = latest release" unless the repo truly differs; enable private vulnerability reporting in the repo settings (only when asked: settings changes need a request).
- **CONTRIBUTING.md:** setup that differs from the generic (toolchain, commands). Link to the harness for conventions rather than restating them.

Templates are domain-free in the org repo; product names and domain terms belong only in a repo's own copy.

## Labels

Labels are **not inherited**. The org set is `labels.json` in the org `.github` repo; each repo applies it with the plugin tool:

```sh
ctd-sync-labels --dry-run --repo ConnectingTheDots-DCWK/<repo>   # print the plan
ctd-sync-labels --repo ConnectingTheDots-DCWK/<repo>
```

Without a path the tool reads the repo's `.github/labels.json`, else the org set. A file is `[{name, color, description}]`, or `{"labels": [...], "rename": {"old": "new"}}`. Behaviour:

- creates missing labels, edits colour or description that differ, matches names case-insensitively (so `Type: Bug` becomes `type: bug` in place);
- renames old names to org ones (GitHub's `bug`, `enhancement`, `documentation`, `question`, `duplicate`, `wontfix`; `Priority: *` to `P1`-`P4`; `Type: Development` to `type: feature`, `Type: Maintenance` to `type: chore`) unless the file has its own `rename` map or keeps the old name; issues keep their label;
- a rename whose target already exists is a **merge**: every issue and pull request gets the target label, then the old label is deleted;
- deletes nothing else unless `--prune` is given: run `--dry-run --prune` first and read the list;
- needs `gh` authenticated with write access; a missing `gh` is an error (exit 2), a failed call exit 1.

Label families: `type: *` (matches Conventional Commit types, plus question, research, release), `P1`-`P4`, `status: *`, `dependencies` and `github_actions` (Dependabot), `good first issue`, `help wanted`. A repo that needs area labels (`area: parser`) keeps them in its own `.github/labels.json`, listing the org set plus its own, and syncs that file. Dependabot's `labels:` in `dependabot.yml` must name labels that exist, so sync labels before enabling it.

Syncing changes repository settings: do it when asked, and say which repo and which operations ran.
