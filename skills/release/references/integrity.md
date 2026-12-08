# Artefact integrity

- **SHA-256 digests on every release.** Generate `SHA256SUMS` over all archives (`sha256sum * > SHA256SUMS`) and attach it; consumers may pin digests in-tree.
- **Manifest for programmatic consumers** (updaters, installers): JSON with version, compatibility range and per-archive digest. A detached signature over the manifest's exact bytes is recommended; clients refuse an asset without a digest and two assets for one platform.
- **Verify before publishing the draft**: list the assets through the API and check that each has a digest and the expected name (`<name>-<version>-<target>.<ext>`).
- **Third-party notices.** Generate the notices file from lockfiles in CI; a check pins it to the lockfile so a dependency bump fails until the notices are regenerated and re-read.
- **Frozen documents** (licences, legal or contract texts) are not edited casually; a change moves its pinned hash in the same diff, and bundled copies are byte-for-byte checked against a hash manifest.
- **Check the package as a consumer meets it.** List archive contents (dry runs do not resolve imports), check ignore files for what ships (some registries use their own ignore file instead of `.gitignore`), and install from a local feed into a throwaway app.
- **Large binary assets** are fetched (for example `git lfs pull`) before packaging, so pointer files are never zipped into installers.
- **Retention**: run-internal artefacts use short retention; artefacts needed later (debug symbols) are archived outside CI storage.
- **Immutability**: never replace or re-upload assets of a published release.
