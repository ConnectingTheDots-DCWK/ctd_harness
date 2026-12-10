"""ctd-check-version [--unit DIR]... [--tag TAG] [--component NAME] [--no-changelog]: versions agree.

A unit is a directory released as one artefact (default `.`). Every version source found directly
in it must be equal, build metadata after `+` ignored:
  pubspec.yaml `version:`           package.json `"version"`
  Cargo.toml `[package]` and `[workspace.package]` `version` (`version.workspace = true` is skipped)
  *.csproj and Directory.Build.props `<Version>` (else `<VersionPrefix>`)
  pyproject.toml `[project]` `version` (`dynamic` versions are skipped)
  CHANGELOG.md: the first `## <version>` heading, the newest released section.
A unit with no manifest is a usage error (exit 2); a changelog with only `## Unreleased` has no
released version yet, which is fine unless `--tag` asks for one.

Monorepos: pass `--unit packages/foo` once per unit; each is checked on its own and manifests of
other units are never read. `--tag` needs exactly one unit and accepts `v<ver>` or
`<component>-v<ver>` (a leading `refs/tags/` is dropped). The component is `--component` or the
unit directory's name; a bare `v<ver>` tag is valid only for the root unit `.` without
`--component`, because a repo releasing several units tags every one of them with its component.

Output `file: message` per disagreement; exit 1 on any, 2 on usage errors.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_SEMVER = r"\d+\.\d+\.\d+(?:-(?:rc|prev)\.\d+)?"
_TAG = re.compile(r"^(?:(?P<comp>[A-Za-z0-9._-]*[A-Za-z0-9_])-)?v(?P<ver>" + _SEMVER + r")$")


def _strip_build(v: str) -> str:
    return v.split("+", 1)[0].strip()


def _toml_sections(text: str) -> dict[str, dict[str, str]]:
    """Section name -> raw `key = value` strings; enough for `version` and `dynamic`."""
    out: dict[str, dict[str, str]] = {}
    cur = ""
    for line in text.splitlines():
        line = re.sub(r"""\s#[^"']*$""", "", line).strip()
        m = re.match(r"^\[\[?([^\]]+)\]\]?$", line)
        if m:
            cur = m.group(1).strip()
            out.setdefault(cur, {})
        elif "=" in line:
            k, _, v = line.partition("=")
            out.setdefault(cur, {})[k.strip()] = v.strip()
    return out


def _unquote(v: str) -> str | None:
    m = re.match(r"""^["']([^"']+)["']""", v)
    return m.group(1) if m else None


def manifest_versions(unit: Path) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []

    def add(name: str, v: str | None) -> None:
        if v:
            found.append((name, _strip_build(v)))

    f = unit / "pubspec.yaml"
    if f.is_file():
        m = re.search(r"^version:\s*['\"]?([^\s'\"#]+)", f.read_text(encoding="utf-8"), re.M)
        add(f.name, m.group(1) if m else None)
    f = unit / "package.json"
    if f.is_file():
        v = json.loads(f.read_text(encoding="utf-8")).get("version")
        add(f.name, v if isinstance(v, str) else None)
    f = unit / "Cargo.toml"
    if f.is_file():
        secs = _toml_sections(f.read_text(encoding="utf-8"))
        for sec in ("package", "workspace.package"):
            add(f"{f.name} [{sec}]", _unquote(secs.get(sec, {}).get("version", "")))
    f = unit / "pyproject.toml"
    if f.is_file():
        secs = _toml_sections(f.read_text(encoding="utf-8")).get("project", {})
        add(f.name, _unquote(secs.get("version", "")))
    for f in sorted([*unit.glob("*.csproj"), unit / "Directory.Build.props"]):
        if f.is_file():
            t = f.read_text(encoding="utf-8")
            m = re.search(r"<Version>\s*([^<\s]+)\s*</Version>", t) or \
                re.search(r"<VersionPrefix>\s*([^<\s]+)\s*</VersionPrefix>", t)
            add(f.name, m.group(1) if m else None)
    return found


def changelog_version(path: Path) -> str | None:
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^##\s+\[?(" + _SEMVER + r")\]?(?:\s|$)", line)
        if m:
            return m.group(1)
    return None


def check_unit(unit: Path, tag: re.Match | None, component: str, use_changelog: bool) -> list[str] | None:
    """Return findings, or None when the unit has no version source at all."""
    sources = manifest_versions(unit)
    if not sources:
        return None
    errs: list[str] = []
    changelog = unit / "CHANGELOG.md"
    top = None
    if use_changelog:
        if changelog.is_file():
            top = changelog_version(changelog)
            if top:
                sources.append((changelog.name + " (top release)", top))
            elif tag is not None:
                errs.append(f"{changelog}: no released section to match the tag")
        else:
            errs.append(f"{changelog}: missing (use --no-changelog if this unit has none)")
    if tag is not None:
        want = tag.group("ver")
        sources.append((f"tag {tag.group(0)}", want))
        if tag.group("comp") != (component or None):
            errs.append(f"tag {tag.group(0)}: expected a {'`' + component + '-v<version>`' if component else '`v<version>`'} tag for this unit")
    versions = {v for _, v in sources}
    if len(versions) > 1:
        listing = ", ".join(f"{n} = {v}" for n, v in sources)
        errs.append(f"{unit}: versions disagree: {listing}")
    return errs


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    units: list[str] = []
    tag_s = component = None
    use_changelog = True
    while argv:
        a = argv.pop(0)
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        if a == "--unit" and argv:
            units.append(argv.pop(0))
        elif a == "--tag" and argv:
            tag_s = argv.pop(0)
        elif a == "--component" and argv:
            component = argv.pop(0)
        elif a == "--no-changelog":
            use_changelog = False
        else:
            print(f"ctd-check-version: bad argument {a!r}", file=sys.stderr)
            return 2
    if not units:
        units = ["."]
        if tag_s is None and check_unit(Path("."), None, component or "", use_changelog) is None:
            # A workspace root without a version of its own (a pnpm or Cargo workspace, a
            # monorepo): check each directory that holds a CHANGELOG.md and a versioned manifest.
            found = sorted({str(p.parent) for p in Path(".").glob("**/CHANGELOG.md")
                            if not {"node_modules", ".git", "build", "target", "dist"}.intersection(p.parts)
                            and check_unit(p.parent, None, p.parent.name, use_changelog) is not None})
            units = found or units
    tag = None
    if tag_s is not None:
        tag = _TAG.match(re.sub(r"^refs/tags/", "", tag_s))
        if tag is None:
            print(f"ctd-check-version: tag {tag_s!r} is not v<version> or <component>-v<version>", file=sys.stderr)
            return 1
        if len(units) != 1:
            print("ctd-check-version: --tag needs exactly one --unit", file=sys.stderr)
            return 2
    failed = False
    for u in units:
        unit = Path(u)
        comp = component or ("" if unit.resolve() == Path.cwd().resolve() or u == "." else unit.resolve().name)
        errs = check_unit(unit, tag, comp, use_changelog)
        if errs is None:
            print(f"ctd-check-version: no pubspec.yaml, Cargo.toml, package.json, *.csproj, "
                  f"Directory.Build.props or pyproject.toml version in {unit}", file=sys.stderr)
            return 2
        for e in errs:
            print(e)
        failed = failed or bool(errs)
    return 1 if failed else 0
