# Per-ecosystem notes

Each publish job holds `id-token: write` (OIDC) only on that job; workflow default is `contents: read`. Run a dry run first, but treat it as incomplete.

## pub.dev
- Enable automated publishing for the repository and tag pattern in the package admin page; OIDC is accepted only from a tag ref, and a tag pushed with `GITHUB_TOKEN` starts no workflow, so the dispatch workflow re-dispatches itself on the tag with release creation off.
- `.pubignore` replaces `.gitignore` for publishing; repeat the ignores. `dart pub publish --dry-run` does not resolve imports, so inspect the archive.
- Versions are permanent; retract (`dart pub` retract in the admin page) and ship a patch.

## crates.io
- Use trusted publishing (OIDC) where configured, otherwise a scoped token as a secret on the publish job only.
- Publish dependency crates first and wait for the index before the dependents; `cargo publish --dry-run` per crate; check `cargo package --list`.
- Releases are permanent; `cargo yank` withdraws a version from new resolution.

## npm
- Publish with trusted publishing and provenance (`npm publish --provenance`, `id-token: write`); no long-lived `NPM_TOKEN` when avoidable.
- Check `npm pack --dry-run` contents and the `files` allow-list; prereleases use a dist-tag other than `latest`.
- Unpublish is restricted; use `npm deprecate` and ship a patch.

## NuGet
- Use trusted publishing (OIDC login to nuget.org) where available, otherwise a scoped API key as a secret.
- `dotnet pack`, inspect the `.nupkg`, and test from a local feed in a throwaway consumer; push the `.snupkg` symbols too.
- Packages cannot be deleted, only unlisted; ship a patch.
