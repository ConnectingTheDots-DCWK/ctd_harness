Conventions for local git hook configuration: `.pre-commit-config.yaml`, `tool/hook.sh`, `.gitattributes`, `.gitmodules`.

## Principles

- **Hooks are checkers, not fixers.** Formatters run in check mode (`--check`, `--set-exit-if-changed`); a rewriting hook turns one failed commit into two.
- **Only whitespace and end-of-file fixers may rewrite**, and they exclude every path whose bytes another program owns (generated, vendored, fixtures, lockfiles, byte-hashed documents). Such paths also get `-text` in `.gitattributes`.
- **Each local hook declares a `files` regex** so it runs only when relevant paths changed; `pass_filenames: false` for whole-repo checks, `always_run` for the secret scan.
- **CI repeats what the hooks check**, which catches `--no-verify` and contributors without hooks.

## Cost split

- **Pre-commit stays fast (seconds):** hygiene, secret scan, check-only format, cheap scoped lints, commit-msg and branch-name checks. A slow commit hook gets bypassed and then guards nothing.
- **Pre-push runs builds and tests**, scoped to changed paths using `PRE_COMMIT_FROM_REF` and `PRE_COMMIT_TO_REF`, falling back to everything on a new branch or when the refs are absent.
- **Pre-push skips with a message, not a failure, when a prerequisite pin is absent.**
- **Setup is `pre-commit install --hook-type pre-commit --hook-type pre-push --hook-type commit-msg` per clone.** With Git LFS, `git lfs install --local --force` comes first; the reverse order silently replaces the LFS hook.

## The PATH wrapper

- **Every `language: system` hook entry runs through `bash tool/hook.sh <command>`** (copy `templates/tool/hook.sh`). Editor-launched git has a minimal PATH, and a missing binary otherwise surfaces as a misleading failure. The harness `ctd-*` hooks install their own environment and don't need it.
- **The wrapper prepends (never replaces) PATH** with version-manager shims and common install dirs (mise, fvm, cargo, node, pnpm, volta, brew, scanner).
- **The wrapper unsets `GIT_DIR` and `GIT_INDEX_FILE`.** Worktree and submodule commits pass both, and tools then read the wrong repository.
- **A tool missing from PATH fails with an install hint**; the secret scan never silently skips.
- **pre-commit does not pass submodule gitlinks to hooks**; checks reacting to a pointer bump use `always_run` or read `git diff --name-only` between the refs.

## Hygiene set

- **The base set from `pre-commit-hooks`:** `trailing-whitespace` (excluding `*.md`, where two spaces are a hard break), `end-of-file-fixer`, `check-yaml`, `check-json`, `check-merge-conflict`, `check-case-conflict`, `mixed-line-ending`, `check-added-large-files`.
- **`check-added-large-files` uses `--maxkb=1024` by default**; a repo overrides it with a comment stating why. Anything over the cap is a decision: LFS or a download step.
- **Every `exclude` carries a comment** naming the reason.
- **`codespell` and a secret scan (TruffleHog at one pinned version) belong to the base config.**
- **`.env` and `.env.*` are gitignored except `.env.example`**; the plugin's Claude hook refuses staged `.env` files.

## Org hooks

- **Commit-message and branch-name checks come from this harness repository**, so humans and Claude run the same rules:

  ```yaml
  - repo: https://github.com/ConnectingTheDots-DCWK/ctd_harness
    rev: v0.1.0   # keep current with `pre-commit autoupdate`
    hooks:
      - id: ctd-commit-msg
      - id: ctd-branch-name
  ```

- **`ctd-commit-msg` holds Conventional Commits with an emoji after the colon; `ctd-branch-name` holds conventionalbranch.org names.** Neither is duplicated as local regexes.

## .gitattributes and LFS

- **`.gitattributes` starts from `* text=auto eol=lf`,** so Windows checkouts match CI, plus explicit `eol=lf` for scripts and YAML and `eol=crlf` for `.bat`/`.cmd`; this is the one baseline for every language (template: `templates/.gitattributes`).
- **Byte-compared files (fixtures, generated headers, frozen legal documents) are `-text`,** because `text=auto` would otherwise convert them on checkout.
- **Binary files are marked `binary`** (or `-diff -merge`) explicitly.
- **LFS tracks media under specific paths or extensions, never a bare `*.png`.** Build and test inputs stay plain blobs.
- **A comment at the top of `.gitattributes` says why each LFS pattern exists.**
- **Generated files carry `linguist-generated`**, keeping them out of review diffs.

## Submodules

- **A submodule pointer names a commit on the dependency's default branch**, never an unmerged branch head. `git submodule status` checks it.
- **Pointer bumps are their own commit**, made after the submodule PR merged.
- **`.gitmodules` uses https URLs**, and CI initialises only the submodules the build needs, by explicit path.
- **A package meant to be published separately is its own repository**, with its own hooks and tests.
