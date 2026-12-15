#!/usr/bin/env bash
# Template: tool/check.sh for a CMake + vcpkg repository (rules/lang-cpp.md).
# The one definition of green, run by the hooks, by CI and by hand.
#
#   bash tool/check.sh                 format, then build and test the default preset
#   bash tool/check.sh format          clang-format and cmake-format, checked, never applied
#   bash tool/check.sh test [preset]   configure, build and ctest one preset (default below)
#   bash tool/check.sh tidy [preset]   clang-tidy over the project's sources of a built preset
#
# Locally every tool is mise.toml's, through tool/hook.sh (mise's shims first).
# In CI (`CI` set) the workflow has installed the same pins, and the tools are the
# ones on PATH; CI also turns warnings into errors (CTD_WARNINGS_AS_ERRORS) and
# leaves out /Qspectre, whose libraries CI images lack (CTD_MSVC_SPECTRE).
#
# A build needs vcpkg (VCPKG_ROOT). Locally a missing VCPKG_ROOT skips the build
# with a message; in CI it fails.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

default_preset=linux-debug
# The project's own sources, for format and tidy; vendored trees stay out.
units=('src/*.c' 'src/*.cpp' 'tests/*.cpp')
sources=("${units[@]}" 'src/*.h' 'src/*.hpp' 'include/*.h' 'include/*.hpp')

# Every tool runs as `"${r[@]}" <tool>`. `env` rather than an empty array in CI:
# an empty array under `set -u` is an error in the bash 3.2 macOS ships.
if [[ -n "${CI:-}" ]]; then r=(env); else r=(bash tool/hook.sh); fi

die() {
  echo "check: $*" >&2
  exit 1
}

has_vcpkg() {
  [[ -n "${VCPKG_ROOT:-}" ]] && return 0
  [[ -n "${CI:-}" ]] && die "VCPKG_ROOT is not set"
  echo "check: VCPKG_ROOT is not set; skipped the $1 build (export it to run it)." >&2
  return 1
}

format() {
  git ls-files -z "${sources[@]}" | xargs -0 -r "${r[@]}" clang-format --dry-run --Werror
  git ls-files -z 'CMakeLists.txt' '*/CMakeLists.txt' '*.cmake' | xargs -0 -r "${r[@]}" cmake-format --check
}

test_preset() {
  local preset=${1:-$default_preset}
  has_vcpkg "$preset" || return 0
  "${r[@]}" cmake --preset "$preset" ${CI:+-DCTD_WARNINGS_AS_ERRORS=ON -DCTD_MSVC_SPECTRE=OFF}
  flags_applied "$preset"
  "${r[@]}" cmake --build --preset "$preset"
  "${r[@]}" ctest --preset "$preset"
}

# Passing tests do not show that ctd_configure_target() reached the compiler: a broken
# frontend test emits no flags and everything stays green. The compile database must
# carry the warning set (multi-config Visual Studio trees have none and are skipped).
flags_applied() {
  local db="out/build/$1/compile_commands.json"
  [[ -f "$db" ]] || return 0
  grep -q -e '-Wall' -e '/W4' "$db" || die "no -Wall or /W4 in $db: ctd_configure_target() emitted no flags"
}

# mise.toml's clang-tidy, never a system one: a newer LLVM reports more.
tidy() {
  local preset=${1:-clang-sanitizers}
  [[ -f "out/build/$preset/compile_commands.json" ]] || die "build $preset first: bash tool/check.sh test $preset"
  git ls-files -z "${units[@]}" |
    xargs -0 -r -P "$(getconf _NPROCESSORS_ONLN)" -n 8 "${r[@]}" clang-tidy -p "out/build/$preset" --quiet
}

case "${1:-all}" in
all)
  format
  test_preset
  ;;
format) format ;;
test) test_preset "${2:-}" ;;
tidy) tidy "${2:-}" ;;
*) die "unknown step '$1'; see the header of tool/check.sh" ;;
esac
