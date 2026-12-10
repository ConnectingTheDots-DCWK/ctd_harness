Conventions for GitHub Actions workflows, composite actions and Dependabot configuration (`.github/workflows/**`, `.github/actions/**`, `.github/dependabot.yml`).

## Permissions and credentials

- **Top-level `permissions: contents: read`, elevated per job.** A compromised step then holds only what its job needs.
- **`id-token: write` and `contents: write` appear only on the job that publishes or releases.** OIDC tokens are never minted for build or test jobs.
- **`actions/checkout` sets `persist-credentials: false`** unless the job pushes. The token is otherwise left in `.git/config` for every later step.
- **Untrusted input (PR titles, branch names, issue text) is passed through `env:`, never interpolated into `run:`.** Shell injection via `${{ }}` is the classic workflow exploit; zizmor flags it.
- **`pull_request_target` and `workflow_run` never check out or execute PR code with secrets in scope.**
- **No long-lived registry or cloud tokens in secrets where OIDC trusted publishing exists.**

## Pinning and linting

- **Third-party actions are pinned by full commit SHA with a trailing `# vX.Y.Z` comment.** A tag can be moved; a SHA cannot.
- **`actions/*`, `github/*` and `ConnectingTheDots-DCWK/*` reusable workflows use a major tag** (`@v4`).
- **Dependabot `github-actions` updates both kinds; zizmor runs in CI with the org policy** (`templates/.github/zizmor.yml`) and enforces the pinning split.
- **Tool versions come from one pin file read by CI** (`.tool-versions`, `mise.toml`, `rust-toolchain.toml`, `package.json`), never repeated in the workflow.
- **Own composite actions replace abandoned third-party ones**, with a header saying why.

## Runners, concurrency and cost

- **Runner images are pinned (`ubuntu-24.04`), not `latest`**, so OS and toolchain floors change by commit.
- **`runs-on: ${{ vars.CI_RUNNER || 'ubuntu-24.04' }}`** lets a repository variable redirect jobs when hosted quota runs out.
- **`concurrency` groups per ref (`${{ github.workflow }}-${{ github.ref }}`), `cancel-in-progress: true` for checks and `false` for publish and release.**
- **`timeout-minutes` on every job.**
- **`fetch-depth: 0` only where history is read, with a comment saying why.** Secret scans and changelog diffs are the usual reasons.
- **Run-internal artifacts use `retention-days: 1`**; artifact storage is billed org-wide.
- **Expensive builds (release, native, packaging) are `workflow_dispatch` or tag-triggered**, never on every push.

## Caching

- **Cache keys derive from lockfile or pin-file hashes** (`hashFiles('**/Cargo.lock')`), so a dependency change invalidates the cache.
- **Install a tool only when the cached version differs from the pin.**
- **LFS: `lfs: false` at checkout, then fetch only needed paths behind a cache keyed on LFS object ids.**
- **Submodules are initialised by explicit path**, not `recursive`.

## Check workflows

- **Triggers: `push` on the default branch, `pull_request`, `workflow_dispatch`.** Public repositories run the full test suite on every PR, because contributors' forks never run our local hooks; private repositories may rely on local hooks alone.
- **CI calls the same `tool/check.sh` entry the local hooks call**, so there is one definition of green.
- **`fail-fast: false` on matrices**; cross-built targets that cannot run tests say so in a comment (`test: false`).
- **Path-filtered matrices (`dorny/paths-filter` or equivalent) compute changed units**; a change to the workflows themselves or a manual dispatch runs everything, and one aggregate job is the single required check.
- **PR checks never depend on a deployed origin**; production link checks run on schedule or `main`.
- **Warnings are errors in CI** where the language supports it.
- **Skip with a `::notice::`, not red, when a prerequisite is not pinned or published**; the toolchain is never downgraded to force green.

## Secret scan

- **A `secrets` workflow runs TruffleHog at one pinned version on every push and PR, weekly on a schedule and on dispatch.** A credential unverifiable today may verify later.
- **It checks out with `fetch-depth: 0` and `lfs: false`, and fails on verified, unknown and unverified findings.**
- **Exclusions live in one reviewed `exclude.txt` of whole files**, shared with the pre-commit hook.

## Release workflows

- **Releases run only on `workflow_dispatch`** with inputs `version`, `draft` (default true) and `prerelease`.
- **A cheap `preflight` job on a small runner gates every expensive job.** It refuses: not on the default branch; tag or release already exists; no changelog section for the version; tag differs from the manifest version; prerelease flag disagrees with the version suffix; lockfile or notices out of date.
- **The order is tag, draft release, verify, publish.** The tag is annotated `v<version>`, or `<component>-v<version>` for every unit when the repo releases several, never mixed.
- **Release notes are the changelog section for that version**, extracted by script.
- **Archives ship with `SHA256SUMS`**; a verify step checks all expected assets and digests exist before the draft is published.
- **Publishing uses OIDC trusted publishing**; where the registry accepts OIDC only from a tag ref, the workflow re-dispatches itself on the tag.
- **Failure after tagging rolls back the tag and release** (`trap ... ERR`) so the run can be repeated.
- **A published release is never replaced or re-uploaded; the fix ships as the next version.** Tag protection and immutable releases enforce this in repository settings.
- **Release logic lives in the org's reusable workflow, called with `uses:`**; only the build matrix and the publish step stay local.

## Reuse

- **Reusable workflows (`workflow_call`) and composite actions are called, not copied.** Pin them by major tag; a copied workflow drifts.
- **Generated workflows are not hand-edited**; the generating config changes instead. zizmor still lints them: their findings go in the repo's `.github/zizmor.yml` as per-file `ignore:` entries with a comment naming the generator.
- **Workflow headers state what the file does, what it deliberately does not do and any one-time repository setting**, in a few lines with no incident history.

## Dependabot

- **One `updates` entry per ecosystem in use, plus `github-actions`**, each `schedule.interval: weekly` on Monday.
- **Minor and patch updates are grouped (`groups`); all actions form one group.** Major bumps arrive as separate PRs.
- **`open-pull-requests-limit` is set explicitly (3 to 5).**
- **`commit-message.prefix` carries the whole convention head, e.g. `chore(deps): ⬆️` (and `ci(deps): ⬆️` for actions), with no `include: scope`**, so bot commits pass the commit-msg check.
- **`labels` are listed explicitly from labels that exist**; otherwise Dependabot invents them or fails.
- **A dependency that must move in lockstep with generated code or a committed artefact is `ignore`d in every ecosystem**, with a comment saying when to lift it.
- **Submodule paths are not listed**; pointer bumps are manual.
- **Security updates are enabled in repository settings**, not in the file.
