# SBOM recipe for a product

An SBOM lists the third-party code inside a product, with versions and licences. Customers ask for it, and the weekly scan uses it to notice advisories published after a release. It covers **products only**: whatever a user installs or runs. Libraries, bindings, docs and landing pages have none; whoever ships the final product lists them.

## Describe the product: `tool/sbom/sbom.json`

```json
{
  "name": "my-app",
  "cargo": [{ "manifest": "Cargo.toml", "packages": ["my-ffi"], "features": ["audio"] }],
  "dart": [{ "path": ".", "packages": ["my_app"] }],
  "npm": [{ "path": "ui", "packages": ["preact"] }],
  "vcpkg": [{ "installed": "build/release/vcpkg_installed", "not-shipped": ["gtest"], "cpes": { "some-port": "vendor:product" } }],
  "components": [
    {
      "name": "libgit2", "version": "1.9.7", "cpe": "libgit2:libgit2",
      "licence": "GPL-2.0-only WITH GCC-exception-2.0", "source": "https://github.com/libgit2/libgit2",
      "files": ["lib/libgit2.so*", "git2.dll"], "platforms": ["linux-x64", "windows-x64"],
      "evidence": { "file": "native/pins.txt", "text": "libgit2 1.9.7" }
    }
  ],
  "own": ["my-app", "my-app.exe", "lib/libmy_*.so", "lib/lib*_plugin.so"]
}
```

| Field | Read from | Write |
|---|---|---|
| `cargo` | `cargo tree` for the platform, without build, development and macro crates | the crates that end up in the app; `features` and `default-features: false` as the release build passes them |
| `dart` | `.dart_tool/package_graph.json` and `pubspec.lock`, after `pub get` | the app package; its development dependencies are left out |
| `npm` | `pnpm list --prod` (pnpm only) | `packages` when build tools sit in `dependencies`: only those named, and what they need, are listed |
| `vcpkg` | the SPDX file of each installed port | `not-shipped` for test and benchmark ports |
| `components` | this list | every prebuilt library that comes from no package manager, or hides inside a package: FFmpeg, PDFium, ONNX Runtime, the Flutter engine |
| `own` | globs in the bundle | our binaries, and glue built from a package that is already listed |

- **`evidence`** is a file in the repository where the version is pinned. A bump there fails the next build until the component follows. `text` is what to look for when the version alone is ambiguous; it contains the version.
- **`cpe`** is the `vendor:product` name advisories use, a list when there are several, or `"none"`. Search https://nvd.nist.gov/products/cpe/search; never guess, because a wrong name gives a clean scan. `hooks/data/vcpkg-cpes.json` in the harness holds the common vcpkg ports.
- **Static libraries leave no file to find.** One linked into a binary (often through a `-sys` crate), or fetched by CMake, is declared by hand and no check will remind you.
- Our own packages, found by path, are left out, so private package names stay private.

## Generate and publish it

In each platform's build job, after the build:

```yaml
- id: sbom
  uses: ConnectingTheDots-DCWK/ctd_harness/.github/actions/sbom@v0
  with:
    platform: linux-x64
    version: ${{ needs.preflight.outputs.version }}
    bundle: apps/editor/build/linux/x64/release/bundle
```

Upload `steps.sbom.outputs.file` with the build's artefacts, so it is attached to the release and covered by `SHA256SUMS`. Before the draft is published, scan it in the same run:

```yaml
scan:
  needs: build
  uses: ConnectingTheDots-DCWK/ctd_harness/.github/workflows/sbom-scan.yml@v0
  with:
    artifact: sbom
```

`templates/.github/workflows/sbom.yml` scans the latest release every week. A closed-source product runs both from its private repository (`release-repo` when releases are published elsewhere), so open findings stay out of public logs.

## Act on a finding

The run fails at severity high or above (`fail-on`).

1. Update the package, and release when users are affected.
2. If it cannot be reached in our product, accept it in `tool/sbom/grype.yaml`. A rule without a `reason` is refused:

   ```yaml
   ignore:
     - vulnerability: GHSA-xxxx-xxxx-xxxx
       package:
         name: zip
       reason: we only write archives; the flaw is in reading them
   ```

3. **"Not scanned"** names packages without advisory data to compare with: `cpe` is `"none"`, or the version is a date. Follow their releases by hand. PDFium and ONNX Runtime are in this group.

To run it locally: `ctd-sbom generate --platform linux-x64 --version 1.2.3 --bundle <dir>`, then `ctd-sbom scan <file>`.
