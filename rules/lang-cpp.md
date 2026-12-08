Applies to C and C++ sources, headers and CMake files.

## Formatting and analysis
- **One `.clang-format` covers C and C++** (Allman braces), enforced by a pre-commit hook; CMake files go through `cmake-format --check`.
- **`clang-format` and `clang-tidy` are pinned to the same LLVM major version**, recorded in one place that hooks and CI both read.
- **`.clang-tidy` uses a trimmed allow-list** (`-*`, then `clang-analyzer-*`, `bugprone-*`, `performance-*` and a few `modernize-`, `misc-` and `readability-` checks) with `WarningsAsErrors: '*'`, so every enabled check is one someone acts on.
- **`HeaderFilterRegex` is limited to the project's own headers**, keeping vendored code out of the report.
- **clang-tidy runs in CI on one Clang leg**, not on every matrix entry.
- **Whitespace, line-ending and end-of-file checks run in pre-commit**; line endings follow the shared `.gitattributes` baseline (ctd git hook config rule).

## CMake
- **`CMakePresets.json` holds one preset per platform and per sanitiser**, so CI and developers run the same configuration.
- **`cmake_minimum_required` is the consumer floor**, separate from the tool version CI pins.
- **Installed libraries ship a `find_package` config with `SameMinorVersion` compatibility.**
- **Warnings-as-errors is an opt-in option**: CI turns it on, consumers are never forced into it.
- **Vendored dependencies are marked `SYSTEM`** so their warnings stay out of the build.
- **CI caches downloaded toolchains keyed on the hash of the pin file.**
- **Quote `#` in compiler flags** so CMake does not treat it as a comment.

## Cross-compilation
- **iOS leaves `CMAKE_SYSTEM_PROCESSOR` empty**, so the architecture is named explicitly.
- **Emscripten builds use one exception model per link**, set directory-wide, and `-fwasm-exceptions` pairs with `-sSUPPORT_LONGJMP=wasm`.

## API and memory
- **Data from a C interface is copied out of the foreign batch** before the call returns, so no foreign pointer escapes.
- **Headers that must serve both exception and `-fno-exceptions` builds are tested in both modes.**

## Tests
- **A test must be able to fail**: remove the guarded behaviour and watch it go red.
