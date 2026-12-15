# Migrating a repo with its own kit

Do the migration in commits that can be reviewed one at a time: (1) templates added, (2) old kit removed, (3) `scripts/` to `tool/`, (4) workflows, (5) CLAUDE.md.

## Is the old file equivalent?

List what each old script does, then tick it off against the template.

| Old | Replaced by | Check before deleting |
|---|---|---|
| `tool/hook.sh` PATH wrapper | the template config's hook entries | the entries still find tools launched from an editor (mise shims on PATH); `GIT_DIR` handling is kept if worktrees are used |
| `tool/trufflehog/` | the secret-scan hook and `security.yml` | same pinned version in `mise.toml`; only the scan script goes: `exclude.txt` stays, each entry with a reason, and custom detectors (often in `.trufflehog.yaml`) move to `tool/trufflehog/config.yaml` |
| `mise_pin.sh` | `mise.toml` read by hooks and CI | every pin in the script appears in `mise.toml` |
| doctor scripts | `ctd-doctor` | any repo-specific check moves into `tool/check.sh` or stays as a script |
| pre_push scripts | pre-push hooks in the config, scoped by `PRE_COMMIT_FROM_REF` and `PRE_COMMIT_TO_REF` | build and tests still run on push; skip-with-message when a pin is absent |

If an old script does more, keep that part (smaller), name it in the PR, and do not pretend the replacement covers it.

## Moving scripts/

`git mv scripts tool` (merge into an existing `tool/`); `grep -rn "scripts/" .` over workflows, hooks, docs, package manifests, CLAUDE.md and justfiles; fix each. Executable bits survive `git mv`; check with `git ls-files -s tool`.

## Workflows

Replace a local copy of a secret scan, zizmor, release preflight or similar with a `uses:` call to the org reusable workflow at its major tag. Keep the build matrix and publish step local. Add the PR-triggered test job to public repos if missing.

## CLAUDE.md

Run the `ctd:claude-md-authoring` slimming procedure: delete what `context/core.md` or a rule already says, keep domain facts, commands and gotchas the code does not show.

## Lessons from the pilot

- **A hook entry's environment guard becomes `bash tool/hook.sh <command>`;** keep the guard's reason as one comment line in the config, the story moves to hook.sh.
- **`tool/check.sh` must work both ways:** pinned tool locally (`fvm dart`, mise), the CI-installed one when `CI` is set. Run it once with `CI=1` before pushing.
- **New lints in the language template can surface findings;** fix a handful in the PR (own commit), otherwise keep the lint off with a dated TODO and say so in the PR.
- **Dependabot `labels:` must name labels the repo has;** leave them out to get Dependabot's defaults.
- **Pre-push:** a repo whose push runs one test command keeps it as a local `stages: [pre-push]` hook; `ctd-pre-push` with `tool/pre_push.json` is for several steps scoped by path. Without the table, `ctd-pre-push` does nothing.
- **`ctd-check-changelog` holds existing `## Unreleased` entries to the 1-2 line rule;** trim them in their own `docs(changelog)` commit. Released sections are not checked. When trimming would rewrite dozens of entries, comment the hook out with a dated TODO and say so in the PR.
- **Leave `ctd-check-version` out when the version lives in a custom MSBuild property** (`<RippleVersion>`); the tool reads `<Version>` only.
- **Paths in another repository** (a parent of a submodule, an engine source tree) are declared with `<!-- ctd-external-paths: apps/ packages/ -->` in that CLAUDE.md; `../` paths that leave the repo are skipped on their own.
- **Sharding CLAUDE.md moves text, it does not rewrite it:** sections go verbatim into module files with the module header; only what the conventions already say is dropped, and the PR lists it.
- **Existing LFS patterns broader than the rule allows** (a bare `*.png`) are not narrowed by editing `.gitattributes`: files already in LFS would then check out as pointer text. Keep the pattern with a comment saying why and naming the follow-up, or move the files out deliberately with `git lfs migrate export --include=<pattern> --everything` (a history rewrite, only when asked) and then narrow it.
- **A generated file written into the source tree** (`configure_file` beside its `.in`) is moved to the binary directory rather than excluded from the whitespace hooks; until it moves, the hook exclude names the generator.

## C and C++

- **Compare the repo's build types, flags and presets with `templates/cpp/` before copying:** keep whatever is stricter, port the rest into `cmake/BuildTypes.cmake` and `CMakePresets.json`, and list the differences in the PR.
- **A broad existing `.clang-tidy` stays until the owner decides;** the trimmed template is stricter in practice, and switching surfaces findings. Check `CheckOptions` keys are options, not check names, which do nothing.
- **Replacing the runner's vcpkg with one bootstrapped at the baseline** can change the CMake that builds ports; run the CI job once before merging.
