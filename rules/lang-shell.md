Conventions for tool scripts in Bash and PowerShell (`.sh`, `.bash`, `.ps1`), normally under `tool/`.

## Bash structure
- **Shebang is `#!/usr/bin/env bash`, followed by `set -euo pipefail`.** Failures stop the script rather than flow into later steps.
- **A header comment states purpose, usage and why the script exists.**
- **The repo root is resolved from the script's own location, never from the working directory.** For example `ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"`; scripts then work from any directory and from git hooks.
- **Required arguments use `${1:?usage: ...}`; failures go through a `die()` helper that writes to stderr and exits non-zero.**
- **Required tools are checked up front with `command -v`.** A missing tool is an error that names the install command, never a silent skip.
- **Errors say the remedy, not only the symptom.**
- **Temporary files and directories come from `mktemp` and are removed with `trap ... EXIT`.**
- **Variables are quoted (`"$var"`), arrays are used for argument lists, and `[[ ]]` is preferred over `[ ]`.** Unquoted expansion breaks on spaces and globs.
- **In CI, pipe `printf` rather than `yes` into a command.** `yes` raises SIGPIPE, which `pipefail` reports as failure.
- **Scripts that touch the working tree or deploy offer `--dry-run` and refuse on a dirty or unpushed state.**
- **Parse structured data with a real tool (`jq`, `mise ... --json`), not `awk` or `sed` over TOML or JSON.** Fragile parsing breaks on format changes.

## Hook and wrapper scripts
- **Every local git hook runs through one wrapper such as `bash tool/hook.sh <cmd>`.** Editor-launched git has a minimal PATH, and the wrapper prepends (never replaces) version-manager shims and common install directories when a tool is missing.
- **The wrapper unsets `GIT_DIR` and `GIT_INDEX_FILE` before invoking third-party tools.** Worktree and submodule commits otherwise point tools at the wrong repository.
- **A hook fails, never skips, when a required scanner or tool is missing.** A skipped check is indistinguishable from a passing one.
- **Hooks that scope work to changed paths read `PRE_COMMIT_FROM_REF` and `PRE_COMMIT_TO_REF`, falling back to everything when absent.**

## Checks
- **`shellcheck` runs in pre-commit and CI over every shell script; suppressions use `# shellcheck disable=SCxxxx` with a reason.**
- **Shell formatting is checked with `shfmt -d` (2-space indent, `-i 2`).** Check-only, like every other formatter.
- **Scripts keep LF line endings (`.gitattributes` `eol=lf`) and the executable bit.** CRLF breaks the shebang on Unix.
- **Shell is for glue; logic beyond a screen of code moves to stdlib-only Python or `.mjs` with `node:` built-ins.** Those languages are testable.

## PowerShell
- **Scripts start with `Set-StrictMode -Version Latest` and `$ErrorActionPreference = 'Stop'`.** This is the equivalent of `set -euo pipefail`.
- **The root comes from `$PSScriptRoot`, not the current location.**
- **Native-command failures are checked via `$LASTEXITCODE`, since `Stop` does not cover them.**
- **Paths are built with `Join-Path`; scripts target PowerShell 7 (`pwsh`) and stay cross-platform unless the task is Windows-only.**
- **`PSScriptAnalyzer` runs in CI over `.ps1` files.**
