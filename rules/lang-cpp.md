Applies to C and C++ sources, headers and CMake files. Templates: `templates/cpp/` (`ctd:repo-bootstrap`).

## Formatting and analysis
- **One `.clang-format` covers C and C++** (Allman braces) and spells out every layout key, `Standard` and `BraceWrapping` included, so it means the same under the next LLVM major. `BreakBeforeBraces: Custom`, never `Allman` plus a `BraceWrapping` block, which `Allman` ignores.
- **`clang-format`, `clang-tidy` and `cmake-format` are pinned in `mise.toml`** (PyPI wheels), `clang-format` and `clang-tidy` at the same LLVM major. Hooks run them through `tool/hook.sh`, CI through mise-action, so both read the one pin. Check-only: `--dry-run --Werror`, `cmake-format --check`.
- **`.clang-tidy` uses a trimmed allow-list** (`-*`, then `clang-analyzer-*`, `bugprone-*`, `performance-*` and a few `modernize-`, `misc-` and `readability-` checks) with `WarningsAsErrors: '*'`, so every enabled check is one someone acts on. Replacing a repo's broad existing `.clang-tidy` with it is the owner's decision, not a template copy.
- **`HeaderFilterRegex` is limited to the project's own headers**, keeping vendored code out of the report.
- **clang-tidy runs in CI on one Clang leg**, over the compile database of a built preset, not on every matrix entry.
- **Source holds no typographic punctuation** (em and en dashes, ellipses, curly quotes), checked by a `pygrep` hook. pygrep matches bytes: alternate the literal characters, never a character class or `\u` escapes.
- **Whitespace, line-ending and end-of-file checks run in pre-commit**; line endings follow the shared `.gitattributes` baseline (ctd git hook config rule).

## Build types and flags
- **Four build types: `Debug` (debugger), `Dev` (-O2 with debug info and frame pointers, the daily build), `Release` (hardened, LTO) and `Sanitizers` (ASan + UBSan, or TSan with `CTD_SANITIZER=thread`, since the two cannot share a build; ASan only on MSVC).** `cmake/BuildTypes.cmake` declares them and maps `Dev` to prebuilt dependencies' Release and `Sanitizers` to their Debug.
- **Flags are applied per target with `ctd_configure_target(<target>)`, never globally**, so vendored code never gets them.
- **The warning set is the same in every build type:** a warning only Release shows is found late. GCC/Clang: `-Wall -Wextra -Wpedantic -Wformat=2 -Wshadow -Wundef -Wcast-qual -Wdouble-promotion -Wconversion -Wsign-conversion`, plus `-Wnon-virtual-dtor -Woverloaded-virtual -Wold-style-cast` for C++ only (`$<COMPILE_LANGUAGE:CXX>`). MSVC: `/W4 /permissive- /Zc:preprocessor /Zc:__cplusplus` plus the `/w14xxx` set.
- **Warnings-as-errors is an opt-in option** (`CTD_WARNINGS_AS_ERRORS`, through the `COMPILE_WARNING_AS_ERROR` target property): CI turns it on, consumers are never forced into it.
- **Release hardening:** `-fstack-protector-strong`, `-U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=2`, `-z relro -z now` on Linux; `/sdl /guard:cf`, and `/Qspectre` behind `CTD_MSVC_SPECTRE` (off in CI, whose images lack the Spectre-mitigated libraries), on MSVC. LTO through `INTERPROCEDURAL_OPTIMIZATION_RELEASE`.
- **Position independence comes from `POSITION_INDEPENDENT_CODE` plus `check_pie_supported()`:** `-fPIC` for libraries, `-fPIE` and `-pie` for executables. A raw `-fPIE` flag, appended after CMake's `-fPIC`, wins and breaks every shared library. Hidden visibility with inlines hidden in every build type; exports go through an export header.
- **The MSVC frontend is tested with `MSVC`, not the compiler id:** clang-cl reports `Clang` and sets `MSVC`. cl-only flags (`/Zc:preprocessor`, `/Qspectre`) are gated on `$<CXX_COMPILER_ID:MSVC>`; `/EHsc` is explicit; `_CRT_SECURE_NO_WARNINGS` and `_CRT_NONSTDC_NO_WARNINGS` are defined, because `/sdl` makes C4996 an error for portable CRT calls.
- **`/RTC1` is never combined with `/fsanitize=address`;** the MSVC runtime comes from `CMAKE_MSVC_RUNTIME_LIBRARY`, not a hand-written `/MD` flag.
- **Passing tests do not show the flags were applied:** a broken frontend test emits none and everything stays green. `tool/check.sh` fails when the compile database lacks `-Wall` or `/W4`.
- **Emscripten's compiler id is `Clang`:** test `EMSCRIPTEN` before the compiler id, or its `-s` settings never apply.
- **Quote `#` in compiler flags** so CMake does not treat it as a comment.

## CMake and presets
- **`CMakePresets.json` holds configure, build and test presets per platform and build type, plus a sanitiser preset per toolchain**; every tree is `out/build/<preset>`, so CI and developers run the same configuration, and `tool/check.sh` drives `cmake --preset`, `cmake --build --preset`, `ctest --preset`.
- **`cmake_minimum_required` is the consumer floor**, separate from the CMake version `mise.toml` pins for the repo's own checks.
- **Installed libraries ship a `find_package` config with `SameMinorVersion` compatibility.**
- **Vendored dependencies are marked `SYSTEM`** so their warnings stay out of the build.
- **`configure_file` writes into the binary directory**, which is added to the include path; never next to its `.in`, where it dirties the tree and needs hook excludes.
- **A tool that ships with an SDK rather than a package manager** (`glslc` from the Vulkan SDK) is found with `find_program(... REQUIRED)` and run as a build step; `tool/hook.sh` gets an `ensure` line for it.

## vcpkg
- **Manifest mode:** `vcpkg.json` lists dependencies with `version>=` floors; `vcpkg-configuration.json` pins the registry baseline, the one pin file, never repeated in CI.
- **CI bootstraps vcpkg at the baseline commit**, never the runner's preinstalled copy, which moves with the image and brings its own CMake. The commit pins the ports, the vcpkg tool and the CMake that builds them; a repo that must pin the tool apart from the baseline says why beside the pin.
- **The binary cache (`VCPKG_DEFAULT_BINARY_CACHE`) is cached keyed on `vcpkg.json` and `vcpkg-configuration.json`** and the preset; Dependabot's `vcpkg` ecosystem moves the baseline and floors.
- **Locally, a missing `VCPKG_ROOT` skips the build with a message; in CI it fails.**

## Cross-compilation
- **iOS leaves `CMAKE_SYSTEM_PROCESSOR` empty**, so the architecture is named explicitly.
- **Emscripten builds use one exception model per link**, set directory-wide, and `-fwasm-exceptions` pairs with `-sSUPPORT_LONGJMP=wasm`.

## API and memory
- **Data from a C interface is copied out of the foreign batch** before the call returns, so no foreign pointer escapes.
- **Headers that must serve both exception and `-fno-exceptions` builds are tested in both modes.**

## Tests
- **Each module has its own test executable (`<module>/tests/`) and benchmark executable (`<module>/bench/`); `tests/` at the root holds tests that cross modules.** Every test executable is registered with `add_test` or `gtest_discover_tests`; the test preset sets `noTestsAction: error`, so a build that registers none fails.
- **Benchmarks build in CI and are not run as tests.**
- **A test must be able to fail**: remove the guarded behaviour and watch it go red. A new sanitiser preset is shown to fail on planted undefined behaviour.
