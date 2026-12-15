"""ctd-sbom: what is inside a product we ship, and the known vulnerabilities in it.

  ctd-sbom generate --platform <p> --version <v> [--bundle <dir>] [--out <dir>]
                                 after a release build: write <name>-<v>-<p>.cdx.json (CycloneDX)
  ctd-sbom scan <file>... [--fail-on <severity>] [--summary <file>]
                                 run Grype over SBOMs and print a table

The product is described in tool/sbom/sbom.json (format: the ctd:supply-chain skill,
references/sbom.md). Each stack is read from what its package manager resolved for the
build, because a lockfile also lists development tools and other platforms' packages.
Our own packages, found by path, are left out: the list is of third-party code.

`generate` refuses to write an incomplete list: an empty source, a vcpkg port without a
CPE entry, a declared component whose version moved, or an unknown native binary in the
bundle is an error. `scan` lists what Grype cannot match, so no finding is not mistaken
for checked. Accepted findings live in tool/sbom/grype.yaml, each with a reason.

Exit 0 ok, 1 incomplete (generate) or findings at the threshold (scan), 2 could not run.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import quote

import globmatch

Run = Callable[[List[str], Path], str]
Component = Dict[str, Any]

CONFIG = Path("tool/sbom/sbom.json")
IGNORES = Path("tool/sbom/grype.yaml")
CPE_MAP = Path(__file__).resolve().parents[1] / "data" / "vcpkg-cpes.json"
NO_CPE = "none"
UNSCANNED = "ctd:not-scannable"
# platform -> the Rust target it is built for
PLATFORMS = {
    "linux-x64": "x86_64-unknown-linux-gnu", "linux-arm64": "aarch64-unknown-linux-gnu",
    "windows-x64": "x86_64-pc-windows-msvc", "windows-arm64": "aarch64-pc-windows-msvc",
    "macos-x64": "x86_64-apple-darwin", "macos-arm64": "aarch64-apple-darwin",
    "android-arm64": "aarch64-linux-android", "ios-arm64": "aarch64-apple-ios",
}
SEVERITIES = ["negligible", "low", "medium", "high", "critical"]
FIELDS = {"name", "cargo", "dart", "npm", "vcpkg", "components", "own"}
COMPONENT_FIELDS = {"name", "version", "cpe", "licence", "source", "evidence"}
# ELF, PE, Mach-O (both byte orders, 32 and 64 bit, universal), static library
MAGIC = (b"\x7fELF", b"MZ", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf",
         b"\xfe\xed\xfa\xce", b"\xca\xfe\xba\xbe", b"!<arch>\n")


class SbomError(Exception):
    """The command could not run."""


class Incomplete(Exception):
    """The SBOM would miss something or state something untrue."""


def real_run(cmd: List[str], cwd: Path) -> str:
    exe = shutil.which(cmd[0])
    if exe is None:
        raise SbomError(f"{cmd[0]} is not on PATH")
    done = subprocess.run([exe, *cmd[1:]], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if done.returncode != 0:
        raise SbomError(f"`{' '.join(cmd)}` failed: {done.stderr.strip()}")
    return done.stdout


def read_json(path: Path, hint: str = "") -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SbomError(f"cannot read {path}: {exc}{hint}") from exc


# ---------------------------------------------------------------- config

def load_config(path: Path) -> Dict[str, Any]:
    data = read_json(path, "\nA product describes what it ships there; see the ctd:supply-chain skill, references/sbom.md.")
    if not isinstance(data, dict):
        raise SbomError(f"{path}: expected an object")
    errors = [f"unknown field `{k}`" for k in sorted(set(data) - FIELDS)]
    if not isinstance(data.get("name"), str) or not data["name"]:
        errors.append("`name` is missing")
    for key, required in (("cargo", "packages"), ("dart", "packages"), ("npm", None), ("vcpkg", "installed")):
        for i, entry in enumerate(data.get(key, [])):
            if not isinstance(entry, dict) or (required and not entry.get(required)):
                errors.append(f"{key}[{i}] needs `{required}`" if required else f"{key}[{i}] must be an object")
    for i, comp in enumerate(data.get("components", [])):
        missing = sorted(COMPONENT_FIELDS - set(comp))
        if missing:
            errors.append(f"components[{i}] ({comp.get('name', '?')}) needs {', '.join(missing)}")
        for name in sorted(set(comp.get("platforms", [])) - set(PLATFORMS)):
            errors.append(f"components[{i}] ({comp.get('name', '?')}): unknown platform {name}")
    if errors:
        raise SbomError(f"{path}: " + "; ".join(errors))
    return data


# ---------------------------------------------------------------- components

def component(name: str, version: str, purl: Optional[str] = None, cpes: Optional[List[str]] = None,
              licence: Optional[str] = None, source: Optional[str] = None, scannable: bool = True) -> Component:
    out: Component = {"type": "library", "bom-ref": purl or f"{name}@{version}", "name": name, "version": version}
    if licence and licence not in ("NOASSERTION", "NONE", "LicenseRef-vcpkg-null"):  # vcpkg's "not known"
        out["licenses"] = [{"expression": licence.replace("/", " OR ")}]
    if cpes:
        # CycloneDX has room for one CPE; Grype reads the others from Syft's property.
        out["cpe"] = cpes[0]
    if purl:
        out["purl"] = purl
    if source:
        out["externalReferences"] = [{"type": "distribution", "url": source}]
    properties = [{"name": "syft:cpe23", "value": c} for c in (cpes or [])[1:]]
    if not scannable:
        properties.append({"name": UNSCANNED, "value": "true"})
    if properties:
        out["properties"] = properties
    return out


def cpe_names(entry: Any) -> List[str]:
    names = entry if isinstance(entry, list) else [entry]
    if names == [NO_CPE]:
        return []
    for name in names:
        if not isinstance(name, str) or not re.fullmatch(r"[^\s:]+:[^\s:]+", name):
            raise SbomError(f"CPE entry {name!r} is neither `vendor:product` nor `{NO_CPE}`")
    return names


def with_cpes(entry: Any, version: str) -> Tuple[List[str], bool]:
    """(CPEs, whether Grype can judge them). A date cannot be compared with an advisory's versions."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", version):
        return [], False
    escaped = re.sub(r"([^\w.\-])", r"\\\1", version)
    cpes = [f"cpe:2.3:a:{name}:{escaped}:*:*:*:*:*:*:*" for name in cpe_names(entry)]
    return cpes, bool(cpes)


def from_cargo(entry: Dict[str, Any], root: Path, platform: str, run: Run) -> List[Component]:
    cmd = ["cargo", "tree", "--locked", "--manifest-path", entry.get("manifest", "Cargo.toml"),
           "--target", PLATFORMS[platform], "--edges", "normal,no-proc-macro",
           "--prefix", "none", "--format", "{p}|{l}"]
    for package in entry["packages"]:
        cmd += ["--package", package]
    if entry.get("features"):
        cmd += ["--features", ",".join(entry["features"])]
    if entry.get("default-features") is False:
        cmd.append("--no-default-features")
    out = []
    for line in run(cmd, root).splitlines():
        if not line.strip():
            continue
        package, _, licence = line.partition("|")
        m = re.match(r"(\S+) v(\S+)(?: \((.*)\))?$", package.strip())
        if m is None:
            raise SbomError(f"cannot read this line of cargo tree: {line!r}")
        name, version, origin = m.groups()
        if origin and "://" not in origin:
            continue  # a path: our own crate
        licence = re.sub(r" \(\*\)$", "", licence).strip()
        out.append(component(name, version, f"pkg:cargo/{name}@{quote(version)}", licence=licence))
    return out


def lock_sources(text: str) -> Dict[str, Tuple[str, str]]:
    """pubspec.lock as package -> (source, version); pub writes the file, so its layout is fixed."""
    out: Dict[str, Tuple[str, str]] = {}
    name, fields = "", {}
    for line in text.splitlines():
        m = re.match(r"^  (\w+):$", line)
        if m:
            name, fields = m.group(1), {}
            continue
        m = re.match(r'^    (source|version): "?([^"]+)"?$', line)
        if m and name:
            fields[m.group(1)] = m.group(2)
            if len(fields) == 2:
                out[name] = (fields["source"], fields["version"])
    return out


def from_dart(entry: Dict[str, Any], root: Path) -> List[Component]:
    base = root / entry.get("path", ".")
    hint = "\nRun `flutter pub get` (or `dart pub get`) first."
    graph = {p["name"]: p.get("dependencies", [])
             for p in read_json(base / ".dart_tool" / "package_graph.json", hint)["packages"]}
    try:
        locked = lock_sources((base / "pubspec.lock").read_text(encoding="utf-8"))
    except OSError as exc:
        raise SbomError(f"cannot read pubspec.lock: {exc}{hint}") from exc
    seen, queue = set(), list(entry["packages"])
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        if name not in graph:
            raise Incomplete(f"dart: {name} is not in the package graph of {base}")
        seen.add(name)
        queue += graph[name]
    out = []
    for name in sorted(seen):
        source, version = locked.get(name, ("path", ""))  # a workspace member is not in the lockfile
        if source in ("hosted", "git"):
            out.append(component(name, version, f"pkg:pub/{name}@{quote(version)}"))
    return out


def from_npm(entry: Dict[str, Any], root: Path, run: Run) -> List[Component]:
    listed = json.loads(run(["pnpm", "list", "--prod", "--depth", "Infinity", "--json", "--lockfile-only"],
                            root / entry.get("path", ".")))
    top = {k: v for project in listed for k, v in project.get("dependencies", {}).items()}
    wanted = entry.get("packages", sorted(top))
    for name in wanted:
        if name not in top:
            raise Incomplete(f"npm: {name} is not a production dependency of {entry.get('path', '.')}")
    out, queue = [], [(name, top[name]) for name in wanted]
    while queue:
        name, info = queue.pop()
        queue += list(info.get("dependencies", {}).items())
        name, version = info.get("from", name), info["version"]
        if version.startswith(("link:", "file:")):
            continue  # a workspace package of ours
        out.append(component(name, version, f"pkg:npm/{quote(name, safe='/')}@{quote(version)}"))
    return out


def from_vcpkg(entry: Dict[str, Any], root: Path, known: Dict[str, Any]) -> List[Component]:
    installed = root / entry["installed"]
    known = {**known, **entry.get("cpes", {})}
    skipped = set(entry.get("not-shipped", []))
    ports: Dict[str, Tuple[str, Optional[str]]] = {}
    # vcpkg writes one SPDX file per port it installed.
    for path in sorted(installed.glob("*/share/*/vcpkg.spdx.json")):
        for package in read_json(path)["packages"]:
            if package["SPDXID"] == "SPDXRef-port" and not package["name"].startswith("vcpkg-"):
                ports[package["name"]] = (package["versionInfo"], package.get("licenseConcluded"))
    missing = sorted(skipped - set(ports))
    if missing:
        raise Incomplete(f"vcpkg: `not-shipped` names ports that are not installed: {', '.join(missing)}")
    shipped = {name: v for name, v in ports.items() if name not in skipped}
    unmapped = sorted(set(shipped) - set(known))
    if unmapped:
        raise Incomplete(f"vcpkg: no CPE entry for {', '.join(unmapped)}. Find the `vendor:product` pair advisories use "
                         f"(https://nvd.nist.gov/products/cpe/search) and add it to `cpes`, or \"{NO_CPE}\" when there is none")
    out = []
    for name, (full, licence) in shipped.items():
        version = full.partition("#")[0]  # `#n` is the port's revision, not the library's version
        cpes, scannable = with_cpes(known[name], version)
        out.append(component(name, full, f"pkg:vcpkg/{name}@{quote(full, safe='')}", cpes, licence, scannable=scannable))
    return out


def from_declared(declared: List[Dict[str, Any]], root: Path, platform: str) -> List[Component]:
    out, errors = [], []
    for comp in declared:
        if platform not in comp.get("platforms", PLATFORMS):
            continue
        evidence = comp["evidence"]
        text = evidence.get("text", comp["version"])
        try:
            found = text in (root / evidence["file"]).read_text(encoding="utf-8")
        except OSError as exc:
            raise Incomplete(f"{comp['name']}: cannot read its evidence: {exc}") from exc
        if comp["version"] not in text:
            errors.append(f"{comp['name']}: the evidence text does not hold the version {comp['version']}")
        elif not found:
            errors.append(f"{comp['name']}: {evidence['file']} no longer says {text!r}; update the component")
        cpes, scannable = with_cpes(comp["cpe"], comp["version"])
        out.append(component(comp["name"], comp["version"], None, cpes, comp["licence"], comp["source"], scannable))
    if errors:
        raise Incomplete("; ".join(errors))
    return out


def unknown_binaries(bundle: Path, config: Dict[str, Any], platform: str) -> List[str]:
    """Native binaries in the bundle that no component's `files` and no `own` glob matches."""
    globs = list(config.get("own", []))
    for comp in config.get("components", []):
        if platform in comp.get("platforms", PLATFORMS):
            globs += comp.get("files", [])
    out = []
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as file:
            native = file.read(8).startswith(MAGIC)
        name = path.relative_to(bundle).as_posix()
        if native and not globmatch.matches_any(name, globs):
            out.append(name)
    return out


def generate(config: Dict[str, Any], root: Path, platform: str, version: str,
             bundle: Optional[Path], run: Run = real_run) -> Dict[str, Any]:
    known = read_json(CPE_MAP)
    readers: Dict[str, Callable[[Dict[str, Any]], List[Component]]] = {
        "cargo": lambda e: from_cargo(e, root, platform, run),
        "dart": lambda e: from_dart(e, root),
        "npm": lambda e: from_npm(e, root, run),
        "vcpkg": lambda e: from_vcpkg(e, root, known),
    }
    found: Dict[str, Component] = {}
    for key, reader in readers.items():
        for i, entry in enumerate(config.get(key, [])):
            parts = reader(entry)
            if not parts:
                raise Incomplete(f"{key}[{i}] yields no packages")
            found.update((c["bom-ref"], c) for c in parts)
    found.update((c["bom-ref"], c) for c in from_declared(config.get("components", []), root, platform))
    if not found:
        raise Incomplete("nothing is listed: name the product's sources in the config")
    if bundle is not None:
        if not bundle.is_dir():
            raise SbomError(f"the bundle {bundle} is not a directory")
        unknown = unknown_binaries(bundle, config, platform)
        if unknown:
            raise Incomplete("native binaries nobody declared; add each to a component's `files`, or to `own`:\n  "
                             + "\n  ".join(unknown))
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    now = datetime.datetime.fromtimestamp(int(epoch), datetime.timezone.utc) if epoch else datetime.datetime.now(datetime.timezone.utc)
    return {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "metadata": {
            "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": {"components": [{"type": "application", "name": "ctd-sbom"}]},
            "supplier": {"name": "ConnectingTheDots"},
            "component": {"type": "application", "bom-ref": "product", "name": config["name"], "version": version,
                          "properties": [{"name": "ctd:platform", "value": platform}]},
        },
        "components": [found[ref] for ref in sorted(found)],
    }


# ---------------------------------------------------------------- scan

def unscannable(bom: Dict[str, Any]) -> List[str]:
    return [f"{c['name']} {c['version']}" for c in bom["components"]
            if any(p["name"] == UNSCANNED for p in c.get("properties", []))]


def ignores_without_reason(text: str) -> bool:
    """Whether any rule under `ignore:` lacks a reason, comments aside."""
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    rules = re.findall(r"^\s*- \w", "\n".join(lines), re.M)
    reasons = re.findall(r"^\s*(?:- )?reason:\s*\S", "\n".join(lines), re.M)
    return len(reasons) < len(rules)


def scan(path: Path, ignores: Optional[Path], run: Run = real_run) -> Tuple[List[Dict[str, str]], Dict[str, Any], int]:
    """(findings, the SBOM, how many matches were ignored)."""
    bom = read_json(path)
    if not bom.get("components"):
        raise SbomError(f"{path} lists no components, so a scan of it proves nothing")
    cmd = ["grype", f"sbom:{path.resolve()}", "--output", "json", "--quiet"]
    if ignores is not None:
        cmd += ["--config", str(ignores.resolve())]
    result = json.loads(run(cmd, Path.cwd()))
    findings: Dict[Tuple[str, ...], Dict[str, str]] = {}
    for match in result["matches"]:
        artifact, vulnerability = match["artifact"], match["vulnerability"]
        key = (artifact["name"], artifact["version"], vulnerability["id"])
        findings[key] = {"package": key[0], "version": key[1], "id": key[2],
                         "severity": vulnerability["severity"].lower(),
                         "fixed": ", ".join((vulnerability.get("fix") or {}).get("versions") or []) or "unknown"}
    rank = {name: i for i, name in enumerate(SEVERITIES)}
    ordered = sorted(findings.values(), key=lambda f: (-rank.get(f["severity"], -1), f["package"], f["id"]))
    return ordered, bom, len(result.get("ignoredMatches") or [])


def report(path: Path, findings: List[Dict[str, str]], bom: Dict[str, Any], ignored: int) -> str:
    lines = [f"### {path.name}", "", f"{len(bom['components'])} packages, {len(findings)} findings, {ignored} accepted earlier."]
    if findings:
        lines += ["", "| Severity | Package | Version | Advisory | Fixed in |", "|---|---|---|---|---|"]
        lines += [f"| {f['severity']} | {f['package']} | {f['version']} | {f['id']} | {f['fixed']} |" for f in findings]
    blind = unscannable(bom)
    if blind:
        lines += ["", f"**Not scanned** (no advisory data to compare with): {', '.join(blind)}."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- command line

def main(argv: Optional[List[str]] = None, run: Run = real_run) -> int:
    parser = argparse.ArgumentParser(prog="ctd-sbom", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate", help="write the SBOM of one platform's build")
    gen.add_argument("--platform", required=True, choices=sorted(PLATFORMS))
    gen.add_argument("--version", required=True)
    gen.add_argument("--bundle", type=Path, help="the built app, searched for undeclared native binaries")
    gen.add_argument("--config", type=Path, default=CONFIG)
    gen.add_argument("--root", type=Path, default=Path("."), help="repository the config's paths start from")
    gen.add_argument("--out", type=Path, default=Path("."))
    chk = commands.add_parser("scan", help="look the packages of SBOMs up in Grype's database")
    chk.add_argument("files", nargs="+", type=Path)
    chk.add_argument("--fail-on", choices=SEVERITIES, default="high")
    chk.add_argument("--ignores", type=Path, default=IGNORES, help="Grype config with the accepted findings")
    chk.add_argument("--summary", type=Path, help="append the report to this file too")
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            config = load_config(args.config)
            bom = generate(config, args.root, args.platform, args.version, args.bundle, run)
            args.out.mkdir(parents=True, exist_ok=True)
            path = args.out / f"{config['name']}-{args.version}-{args.platform}.cdx.json"
            path.write_text(json.dumps(bom, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            if args.bundle is None:
                print("ctd-sbom: no --bundle, so undeclared native binaries were not looked for", file=sys.stderr)
            print(path)
            return 0
        ignores = args.ignores if args.ignores.is_file() else None
        if ignores is not None and ignores_without_reason(ignores.read_text(encoding="utf-8")):
            raise SbomError(f"{ignores}: every ignored finding needs a `reason`")
        failed = False
        for path in args.files:
            findings, bom, ignored = scan(path, ignores, run)
            text = report(path, findings, bom, ignored)
            print(text)
            if args.summary:
                with args.summary.open("a", encoding="utf-8") as file:
                    file.write(text + "\n")
            failed = failed or any(f["severity"] in SEVERITIES[SEVERITIES.index(args.fail_on):] for f in findings)
        if failed:
            print(f"ctd-sbom: findings of severity {args.fail_on} or above. Update the package, or accept the finding "
                  f"in {IGNORES.as_posix()} with a reason.", file=sys.stderr)
        return 1 if failed else 0
    except Incomplete as exc:
        print(f"ctd-sbom: {exc}", file=sys.stderr)
        return 1
    except (SbomError, OSError, ValueError, KeyError) as exc:
        print(f"ctd-sbom: {type(exc).__name__ + ': ' if isinstance(exc, (KeyError, ValueError)) else ''}{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
