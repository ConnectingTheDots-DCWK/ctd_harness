---
name: release
description: Cut a release of a ConnectingTheDots repo (version bump, changelog, tag, draft release, publish, rollback). Use when preparing, cutting or diagnosing a release.
---

# Releasing

State the current step as you go. Never tick a step that was not run in this session; say "not run" instead.

Details: `references/flow.md` (branches, tags, merge rules), `references/integrity.md` (digests, manifests, notices), `references/ecosystems.md` (pub.dev, crates.io, npm, NuGet).

## Checklist

1. **Scope.** Name the unit(s) being released and the version (`MAJOR.MINOR.PATCH`; `-rc.N` or `-prev.N` suffix for prereleases, nothing else).
2. **Dependencies first.** Release upstream units before downstream ones. Bump the downstream pin to the published upstream version, regenerate lockfiles, and confirm no pin points at an unpublished artefact.
3. **Version, stated once.** The version lives in one place, or a `tool/` script (`version:check`) holds every copy equal (manifest, lockfile, in-code constant, build number, metadata). Run it.
4. **Changelog.** Rename `## Unreleased` to `## <version>`; check every entry follows the changelog rule. The section must exist before dispatch, since it becomes the release notes.
5. **Stale prose.** Re-check platform floors, install commands and version numbers in README and docs; keep each number in as few places as possible.
6. **Green on main.** The full check passes locally and CI on the release commit is green. A skipped platform is the maintainer's call and is said out loud.
7. **Release PR.** Branch `release/<version>` (or `hotfix/<name>`), PR titled `chore(release): 🔖 v<version>`, merged with a **merge commit**, never squashed.
8. **Dispatch from main.** Release workflows run on `workflow_dispatch` only, with `version`, `draft` (default true) and `prerelease` inputs.
9. **Preflight refuses** (cheap first job; builds `needs: preflight`):
   - not on the default branch;
   - tag or release already exists (published releases are never replaced; ship the next patch);
   - no changelog section for the version;
   - tag differs from the manifest version, or versions disagree across files;
   - prerelease flag disagrees with the version suffix;
   - unpublished or unpinned prerequisite, or a lockfile / notices mismatch.
10. **Tag, then draft.** Create an annotated tag (`git tag -a`), then a draft GitHub release whose notes are the changelog section and whose assets carry digests (see integrity reference).
11. **SBOM (products).** The build attached one `*.cdx.json` per platform and its scan passed before anything is published. A product without `tool/sbom/sbom.json` gets one first (`ctd:supply-chain`, `references/sbom.md`); libraries skip this step.
12. **Inspect the draft.** A human checks assets, digests and notes before anything is published.
13. **Publish** from CI, using OIDC / trusted publishing wherever the registry supports it; no long-lived tokens when avoidable. Then publish the draft release.
14. **Verify as a consumer.** Install the published artefact into a throwaway project (or upgrade over the previous version on a clean machine) and run it.
15. **Name the follow-ups.** `ctd-ecosystem show <repo>` lists what depends on this one; say in the summary what each needs now (`ctd:organisation`).
16. **Forward-merge** `main` into any open release branch with a merge commit (see flow reference).

## Rollback

If anything fails after the tag exists, delete the tag and draft release (workflows do this in an error trap) so the run can be re-dispatched. If a registry publish already succeeded, it cannot be replaced: yank or retract where the registry allows, and ship the next patch version. A published release is never edited or re-uploaded.

## Tags

- One unit per repo: `v<version>`.
- Several units released from one repo: `<component>-v<version>` for **every** unit, never a mix with bare `v<version>`.
- Always annotated. A version containing `-` is a GitHub prerelease.

## Notes

- Release history is read with `git log --first-parent`; release from `main`.
- Expensive builds are never triggered by push, PR or tag alone; a person dispatches them after preflight.
- Scripts live in `tool/`, are Python (stdlib only) or shell, and are also what CI calls.
