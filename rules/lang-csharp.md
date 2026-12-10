Applies to C# sources and MSBuild project files.

## Build settings
- **A root `Directory.Build.props` sets the shared build policy**: `Nullable` enable, `ImplicitUsings` disable, `TreatWarningsAsErrors` true, `EnforceCodeStyleInBuild` true, `AnalysisLevel` `latest-recommended`, `Deterministic` true, `GenerateDocumentationFile` true with `CS1591` in `NoWarn` (without it the build never reports unused usings, IDE0005).
- **`global.json` pins the SDK**, and `.config/dotnet-tools.json` pins local tools, so hooks and CI use identical versions.
- **Projects inherit shared properties and do not repeat them**; per-project overrides carry a comment saying why.
- **Generated code is excluded from analysis** (`generated_code = true` in `.editorconfig`, or the file header marker).

## Style
- **Style is defined in `.editorconfig` and enforced in the build** (`EnforceCodeStyleInBuild`), not by review. Severities are set as `dotnet_diagnostic.IDExxxx.severity`; the `option = value:warning` suffix is not enforced by the build.
- **The `.editorconfig` baseline**: `root = true`, UTF-8, LF, final newline, trimmed trailing whitespace (except Markdown), 4-space indent, 2 for `csproj`, `props`, JSON and YAML.
- **Braces are Allman style and always required.**
- **`var` is used when the type is apparent from the right-hand side.**
- **`System` usings come first, and there is no `this.` qualification.**
- **Namespaces are block-scoped unless the target language version rules it out**, in which case the repo's `.editorconfig` says so.
- **Line endings follow the shared `.gitattributes` baseline** (ctd git hook config rule), with binary assets listed explicitly.

## Quality gates
- **CI runs `dotnet format --verify-no-changes`**, and the same check runs in pre-commit.
- **Warnings are fixed, not suppressed**; a `#pragma warning disable` or `[SuppressMessage]` names the rule and the reason.

## Native interop
- **P/Invoke signatures are blittable only**, which keeps them valid under NativeAOT and IL2CPP.
- **Handle wrappers check `IsClosed` and throw `ObjectDisposedException`** after disposal.
- **New fields on public types are added as `init` properties**, so existing callers still compile.
- **The native-library runtime identifier is chosen from OS and architecture**, not from the distribution RID.

## Tests
- **Tests target a current LTS .NET** even when the library targets an older framework.
- **A test must be able to fail**: remove the guarded behaviour and watch it go red.
