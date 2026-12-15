---
name: supply-chain
description: Use when hardening or setting up CI supply chain: action pinning, zizmor, TruffleHog, OIDC publishing, digests, SECURITY.md, licence notices, SBOM, Dependabot.
---

# Supply-chain hardening

Work through the sections that apply. Each ends with the check that holds the rule; prefer adding the check to restating the rule in prose. Longer recipes are in `references/`.

## 1. Pin actions

1. Third-party actions: full 40-character SHA plus a trailing comment with the release tag.

   ```yaml
   - uses: example/some-action@0123456789abcdef0123456789abcdef01234567 # v2.3.1
   ```

2. `actions/*`, `github/*` and `ConnectingTheDots-DCWK/*` reusable workflows: major tag (`@v4`).
3. Resolve a tag to a SHA with `gh api repos/<owner>/<repo>/commits/<tag> --jq .sha` (dereference annotated tags with `git ls-remote <url> '<tag>^{}'`). Check that the comment version is the version the SHA belongs to.
4. Dependabot's `github-actions` ecosystem updates both kinds and rewrites the version comment.

## 2. Lint workflows with zizmor

1. Copy `templates/.github/zizmor.yml` from the harness to `.github/zizmor.yml`. It encodes the pinning split above (`unpinned-uses` policies).
2. Run `zizmor .github/` locally (pinned install via the repo's tool manager) and in a CI job with `permissions: contents: read` plus `security-events: write` only if uploading SARIF.
3. Fix findings rather than suppressing them; an inline `# zizmor: ignore[rule]` carries a reason.
4. Expected clean-ups: `persist-credentials: false` on checkout, no `${{ }}` interpolation in `run:`, narrow `permissions`, no `pull_request_target` with PR code.

## 3. Scan for secrets

1. One TruffleHog version, pinned in the repo's tool pin file; the local hook and CI read the same pin.
2. Pre-commit: the `ctd-scan-secrets` hook scans staged changes and fails with an install hint when the binary is missing.
3. CI: a `secrets` workflow on push, pull request, weekly schedule and dispatch; `fetch-depth: 0`, `lfs: false`; fails on verified, unknown and unverified results. Private repositories are scanned too.
4. `tool/trufflehog/exclude.txt` lists whole files holding deliberate fakes: never directories or patterns, one reason per line. Adding a line is a review decision. Hook and CI share the file.
5. `tool/trufflehog/config.yaml` (optional) adds [custom detectors](https://github.com/trufflesecurity/trufflehog/blob/main/pkg/custom_detectors/CUSTOM_DETECTORS.md) for token formats the repo issues itself. Hook and CI pick it up when it exists; a file TruffleHog cannot parse fails the scan. It is committed, so `verify` headers and `auth` never hold real credentials; without `verify`, matches are reported as unverified and still fail.
6. A found secret is rotated first, then removed; history rewriting is a separate decision.

## 4. Publish without stored credentials

1. Use OIDC trusted publishing: npm with `--provenance`, NuGet trusted publishing, pub.dev automated publishing, PyPI trusted publishers, crates.io trusted publishing.
2. `id-token: write` only on the publish job; top-level `contents: read`.
3. The first version of a new package is published by hand so trusted publishing can be configured against it.
4. Guard steps before publish: tag does not exist, changelog section exists, tag equals manifest version, `check` is green.
5. Order and rollback: see `references/release-integrity.md`.

## 5. Digests and signed manifests

1. Every release ships `SHA256SUMS`; the verify job confirms every expected asset and digest exists before the draft is published.
2. Binaries fetched at build time are pinned by digest in the tree and verified after download.
3. When programs consume releases, also publish a manifest (version, per-asset digest) with a detached signature over its exact bytes; the public key is committed, a verifier with an empty key list verifies nothing, and unsigned or tree-built artefacts are refused by the release job.
4. Signing keys are used by few jobs, only from allow-listed branches.
5. Consumers also check the archive as a user meets it: list its contents and install it into a throwaway consumer.

## 6. SECURITY.md

1. Use the org default where it exists; a repo needing its own states supported versions, private reporting route (GitHub private vulnerability reporting), acknowledgement target, scope, and what is and is not promised.
2. The issue chooser's `contact_links` points security reports to the advisory form, not to public issues.
3. Enable private vulnerability reporting, Dependabot security updates and secret scanning push protection in repository settings.

## 7. Licence notices

1. Generate third-party notices from the lockfile with a tool pinned at one version (for example `cargo-about`, `cargo-deny`, `license-checker`, `dotnet-project-licenses`, `pip-licenses`); never hand-write them.
2. Stamp the output with a digest of the lockfile; a CI job and a hook run the generator in check mode so a dependency bump fails until notices are regenerated.
3. A licence outside the accepted list fails generation. For linkable libraries, `cargo-deny` style policy: permissive licences only, no yanked versions, no wildcard requirements, no unknown sources.
4. Vendored code keeps its own `NOTICE` with origin and licence.

## 8. Dependabot hygiene

1. Template: `templates/.github/dependabot.yml`. One entry per ecosystem in use, plus `github-actions` and `pre-commit`.
2. Weekly on Monday, grouped minor and patch, one group for all actions, `open-pull-requests-limit` 3 to 5.
3. `commit-message.prefix` in the commit convention, for example `chore(deps): <emoji>` and `ci(deps): <emoji>`.
4. `labels` only from labels that exist in the repository.
5. Dependencies tied to generated code are ignored in every ecosystem with a comment on when to lift the ignore, and bumped by hand together.
6. Lockfiles are committed for applications and CI uses frozen installs (`--locked`, `--frozen-lockfile`, `npm ci`).

## 9. SBOM and vulnerability scan (products only)

1. A product describes what it ships in `tool/sbom/sbom.json`: the packages of each stack, and every prebuilt native library with version, licence and the file that pins it. Libraries and bindings have none.
2. The release build runs the `sbom` action per platform and attaches the result to the release. It fails on anything undeclared rather than writing an incomplete list.
3. `sbom-scan.yml` runs before publishing and weekly on the latest release; high or above fails. An accepted finding carries a reason.
4. "Not scanned" in the report is not "clean": those packages are followed by hand.

## References

- `references/sbom.md`: the config, the workflow steps, acting on a finding.

- `references/release-integrity.md`: release order, rollback, archive checks.
