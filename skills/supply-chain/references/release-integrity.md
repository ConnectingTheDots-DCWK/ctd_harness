# Release integrity recipe

Order for a release workflow dispatched by a human (`workflow_dispatch`, `draft: true` by default):

1. **Preflight** (small runner): default branch; tag and release absent; changelog section present; tag equals manifest version (and every other file stating it); prerelease flag matches version suffix; lockfile and notices current; `tool/check.sh` green.
2. **Build** (`needs: preflight`): matrix with `fail-fast: false`; a product writes its SBOM here and scans it next (`sbom.md`); artefacts uploaded with short retention.
3. **Tag**: annotated `v<version>` (or `<component>-v<version>` for every unit in a multi-unit repo).
4. **Draft release**: notes extracted from the changelog section; archives plus `SHA256SUMS` (plus signed manifest where programs consume it).
5. **Verify**: all expected assets present, names as consumers expect, digests present and matching; archive contents listed (nothing missing, nothing stray such as build output); install into a throwaway consumer.
6. **Publish** via OIDC from a job holding `id-token: write`. If the registry accepts OIDC only from a tag ref, the workflow re-dispatches itself on the tag with release creation off.
7. **Undraft** the release once publishing succeeded.

Rollback: any failure after step 3 deletes the tag and the draft (`trap '...' ERR`) so the run can be repeated. After publishing, nothing is replaced or re-uploaded; ship the next patch version. Tag protection rulesets and the immutable-releases setting enforce this.

Archive checks: list contents rather than relying on a dry run (it does not resolve everything a build hook imports); ignore files may replace `.gitignore` for packaging, so repeat the ignores; fail when the archive exceeds an agreed size.
