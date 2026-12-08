# Branch and merge flow

- **Features and versions merge with a merge commit**, never squash or rebase, so history stays navigable and `git log --first-parent` reads as the list of changes and releases.
- **Branch names** follow conventionalbranch.org: `release/<version>` for a version branch, `hotfix/<name>` for an urgent fix, plus `feature/`, `bugfix/`, `chore/`. Signing or publish jobs that allow-list branches use the same patterns; change both together.
- **Releases are cut from `main`.** Tags are created on `main` only, and the workflow refuses otherwise.
- **Long-lived version branch** (when a version is developed over weeks): features merge into `release/<version>`; patches are cut off it; when it lands on `main`, that merge is a merge commit.
- **Forward-merge**: after a release or hotfix lands on `main`, merge `main` into every open release branch through a PR merged as a merge commit. A squash loses the ancestry and the same conflicts return.
- **Hotfix**: branch `hotfix/<name>` from the released tag or `main`, fix, bump PATCH, run the normal checklist, then forward-merge.
- **Submodules**: a pointer names a commit on the dependency's default branch, bumped in its own commit after the dependency PR merged.
- **Release PR title** follows the commit convention: `chore(release): 🔖 v1.7.0` (for component tags, `chore(release): 🔖 <component>-v1.7.0`). The commit body lists what was verified.
- **Version bumps**: MAJOR for breaking changes, MINOR for additions, PATCH for fixes; where a repo versions a contract (formats, protocol) separately from implementation, MAJOR.MINOR follows the contract and each component counts its own PATCH.
- **Prereleases**: `X.Y.Z-rc.N` (candidate) and `X.Y.Z-prev.N` (preview) are GitHub prereleases, never offered to installed apps as updates; a candidate version is reverted to the final number before the final cut.
