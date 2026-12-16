# Which template, where

All paths are under `${CLAUDE_PLUGIN_ROOT}/templates/` and land at the same relative path in the repo unless noted.

| Template | Applies | Notes |
|---|---|---|
| `.editorconfig`, `.gitattributes` | always | `.gitattributes`: add `-text` for byte-compared files, LFS patterns with a why-comment |
| `mise.toml` | always | keep only the tools the repo uses; one pin per tool; CI reads it |
| `.pre-commit-config.yaml` | always | includes `ctd-commit-msg`, `ctd-branch-name`; add language hooks with `files` regexes |
| `.claude/settings.json` | always | declares the `ctd@connectingthedots` plugin so contributors get it |
| `.github/dependabot.yml` | always | one entry per ecosystem actually present, plus `github-actions` |
| `.github/zizmor.yml` | always | org pinning policy for the zizmor CI job |
| `.github/workflows/security.yml` | always | calls the org reusable secret-scan and zizmor workflows |
| `.github/workflows/sbom.yml` | products only, once a release carries an SBOM | weekly vulnerability scan of the latest release |
| `dart/analysis_options.pure.yaml` | pure Dart package | save as `analysis_options.yaml` |
| `dart/analysis_options.flutter.yaml` | Flutter package or app | save as `analysis_options.yaml` |

A published Dart package with a `.pubignore` also lists `tool/`, `mise.toml` and `CLAUDE.md` there (a `.pubignore` replaces `.gitignore` for pub; dotfiles are already left out); check with `dart pub publish --dry-run`.
| `web/biome.jsonc`, `web/.prettierrc.json` | web / TypeScript | biome lints; prettier for what biome does not format |
| `rust/workspace-lints.toml` | Rust workspace | merge into the root `Cargo.toml` `[workspace.lints]`; members opt in with `lints.workspace = true` |
| `rust/rust-toolchain.toml` | Rust | the single toolchain pin |
| `csharp/Directory.Build.props` | C# | repo root |
| `cpp/.clang-tidy`, `cpp/.clang-format`, `cpp/.cmake-format.yaml` | C / C++ | repo root; set `Standard` and `HeaderFilterRegex` for the repo |
| `cpp/CMakePresets.json` | C / C++ with CMake | repo root; keep the platforms the repo supports |
| `cpp/cmake/BuildTypes.cmake` | C / C++ with CMake | `include()` after `project()`; `ctd_configure_target()` on each own target |
| `cpp/tool/check.sh` | C / C++ with CMake | `tool/check.sh`; adjust `sources` and `default_preset` |
| `cpp/.github/workflows/ci.yml` | C / C++ with CMake and vcpkg | `.github/workflows/ci.yml`; add system packages and platform legs |
| `python/ruff.toml` | Python | repo root, or the package that holds Python |

A template that does not exist yet is reported, not invented. Where the repo has a stricter setting than the template, keep it and note it in the PR.
