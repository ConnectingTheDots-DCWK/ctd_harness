from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hooks" / "lib"))
import ctd_sbom as sbom  # noqa: E402

TREE = """\
app v0.1.0 (/work/app)|
time v0.1.40|MIT/Apache-2.0
serde v1.0.0|MIT OR Apache-2.0
serde v1.0.0|MIT OR Apache-2.0 (*)
forked v2.0.0 (https://github.com/x/forked?rev=abc#abc)|MIT
"""
GRAPH = {"packages": [
    {"name": "app", "dependencies": ["http", "ours", "flutter"], "devDependencies": ["linter"]},
    {"name": "http", "dependencies": ["async"]}, {"name": "async", "dependencies": ["http"]},
    {"name": "ours", "dependencies": []}, {"name": "flutter", "dependencies": []},
    {"name": "linter", "dependencies": ["analyzer"]}, {"name": "analyzer"},
]}
LOCK = """\
packages:
  async:
    dependency: transitive
    description:
      name: async
      url: "https://pub.dev"
    source: hosted
    version: "2.8.0"
  flutter:
    dependency: "direct main"
    description: flutter
    source: sdk
    version: "0.0.0"
  http:
    dependency: "direct main"
    description:
      name: http
      url: "https://pub.dev"
    source: hosted
    version: "0.13.2"
  linter:
    dependency: "direct dev"
    source: hosted
    version: "1.0.0"
  ours:
    dependency: "direct main"
    source: path
    version: "1.0.0"
sdks:
  dart: ">=3.0.0"
"""
PNPM = [{"name": "web", "dependencies": {
    "css-what": {"from": "css-what", "version": "6.2.2"},
    "@scope/ui": {"from": "@scope/ui", "version": "1.0.0", "dependencies": {"deep": {"from": "deep", "version": "3.0.0"}}},
    "sibling": {"from": "sibling", "version": "link:../sibling"},
}}]


def fake_run(cmd, cwd):
    if cmd[0] == "cargo":
        fake_run.cargo = cmd
        return TREE
    if cmd[0] == "pnpm":
        return json.dumps(PNPM)
    raise AssertionError(cmd)


class Product(unittest.TestCase):
    """A product with every stack, each resolved by a stand-in package manager."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.write(".dart_tool/package_graph.json", json.dumps(GRAPH))
        self.write("pubspec.lock", LOCK)
        for name, version, licence in (("curl", "7.80.0#2", "curl"), ("gtest", "1.17.0", "BSD-3-Clause"),
                                       ("vcpkg-cmake", "2024-04-23", "MIT"), ("stb", "2024-07-29#1", "LicenseRef-vcpkg-null")):
            self.port(name, version, licence)
        self.write("deps/zlib.txt", "zlib 1.2.11")
        self.config = {
            "name": "app",
            "cargo": [{"packages": ["app"]}], "dart": [{"packages": ["app"]}], "npm": [{}],
            "vcpkg": [{"installed": "vcpkg_installed", "not-shipped": ["gtest"]}],
            "components": [{"name": "zlib", "version": "1.2.11", "cpe": "zlib:zlib", "licence": "Zlib",
                            "source": "https://zlib.net", "files": ["lib/libz.so*"], "evidence": {"file": "deps/zlib.txt"}}],
            "own": ["app"],
        }

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))

    def port(self, name, version, licence="MIT"):
        self.write(f"vcpkg_installed/x64-linux/share/{name}/vcpkg.spdx.json", json.dumps({"packages": [
            {"SPDXID": "SPDXRef-port", "name": name, "versionInfo": version, "licenseConcluded": licence},
            {"SPDXID": "SPDXRef-binary", "name": f"{name}:x64-linux", "versionInfo": "abihash"}]}))

    def generate(self, platform="linux-x64", bundle=None):
        bom = sbom.generate(self.config, self.root, platform, "1.0.0", bundle, fake_run)
        return {c["name"]: c for c in bom["components"]}


class Generate(Product):
    def test_lists_what_ships_from_every_stack(self):
        parts = self.generate()
        self.assertEqual(set(parts), {"time", "serde", "forked", "http", "async", "css-what", "@scope/ui", "deep", "curl", "stb", "zlib"})
        self.assertEqual(parts["time"]["purl"], "pkg:cargo/time@0.1.40")
        self.assertEqual(parts["time"]["licenses"], [{"expression": "MIT OR Apache-2.0"}])
        self.assertEqual(parts["http"]["purl"], "pkg:pub/http@0.13.2")
        self.assertEqual(parts["@scope/ui"]["purl"], "pkg:npm/%40scope/ui@1.0.0")

    def test_cargo_is_asked_for_the_platform_without_build_tools(self):
        self.generate("windows-x64")
        self.assertIn("x86_64-pc-windows-msvc", fake_run.cargo)
        self.assertIn("normal,no-proc-macro", fake_run.cargo)

    def test_vcpkg_port_revision_is_not_part_of_the_library_version(self):
        curl = self.generate()["curl"]
        self.assertEqual(curl["version"], "7.80.0#2")
        self.assertEqual(curl["cpe"], "cpe:2.3:a:haxx:curl:7.80.0:*:*:*:*:*:*:*")
        self.assertIn({"name": "syft:cpe23", "value": "cpe:2.3:a:curl:curl:7.80.0:*:*:*:*:*:*:*"}, curl["properties"])

    def test_vcpkg_unknown_licence_is_left_out(self):
        self.assertNotIn("licenses", self.generate()["stb"])

    def test_a_date_version_is_not_scannable_even_with_a_cpe(self):
        self.config["vcpkg"][0]["cpes"] = {"stb": "nothings:stb_image.h"}
        self.assertEqual(sbom.unscannable({"components": [self.generate()["stb"]]}), ["stb 2024-07-29#1"])

    def test_npm_packages_narrow_the_list_to_what_is_bundled(self):
        self.config["npm"] = [{"packages": ["css-what"]}]
        parts = self.generate()
        self.assertIn("css-what", parts)
        self.assertNotIn("deep", parts)

    def assert_incomplete(self, text, **kwargs):
        with self.assertRaises(sbom.Incomplete) as caught:
            self.generate(**kwargs)
        self.assertIn(text, str(caught.exception))

    def test_a_port_without_cpe_entry_is_an_error(self):
        self.port("newlib", "1.0")
        self.assert_incomplete("newlib")
        self.config["vcpkg"][0]["cpes"] = {"newlib": "none"}
        self.assertIn("newlib", self.generate())

    def test_a_not_shipped_port_must_exist(self):
        self.config["vcpkg"][0]["not-shipped"] = ["gtets"]
        self.assert_incomplete("gtets")

    def test_an_empty_source_is_an_error(self):
        self.config["vcpkg"] = [{"installed": "elsewhere"}]
        self.assert_incomplete("vcpkg[0] yields no packages")

    def test_a_package_outside_the_graph_is_an_error(self):
        self.config["dart"] = [{"packages": ["typo"]}]
        self.assert_incomplete("typo")
        self.config["dart"], self.config["npm"] = [], [{"packages": ["prettier"]}]
        self.assert_incomplete("prettier")

    def test_a_component_whose_pin_moved_is_an_error(self):
        self.write("deps/zlib.txt", "zlib 1.3.1")
        self.assert_incomplete("no longer says")

    def test_evidence_text_must_hold_the_version(self):
        self.config["components"][0]["evidence"]["text"] = "zlib"
        self.assert_incomplete("does not hold the version")

    def test_a_component_of_another_platform_is_left_out(self):
        self.config["components"][0]["platforms"] = ["windows-x64"]
        self.assertNotIn("zlib", self.generate())
        self.assertIn("zlib", self.generate("windows-x64"))

    def test_undeclared_native_binaries_are_found_by_content(self):
        for name, data in (("app", b"\x7fELF...."), ("lib/libz.so.1", b"\x7fELF...."), ("data/readme.txt", b"text")):
            self.write(f"bundle/{name}", data)
        self.generate(bundle=self.root / "bundle")
        self.write("bundle/lib/crash_handler", b"\xcf\xfa\xed\xfe....")
        self.write("bundle/odd.dll", b"MZ......")
        self.assert_incomplete("lib/crash_handler\n  odd.dll", bundle=self.root / "bundle")


class CommandLine(Product):
    def call(self, *argv, run=fake_run):
        self.out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.err):
            return sbom.main([str(a) for a in argv], run)

    def generate_file(self):
        self.write("sbom.json", json.dumps(self.config))
        return self.call("generate", "--platform", "linux-x64", "--version", "1.0.0", "--config", self.root / "sbom.json",
                         "--root", self.root, "--out", self.root / "dist")

    def test_writes_one_file_per_platform_and_says_the_bundle_was_not_checked(self):
        self.assertEqual(self.generate_file(), 0, self.err.getvalue())
        path = self.root / "dist" / "app-1.0.0-linux-x64.cdx.json"
        self.assertEqual(self.out.getvalue().strip(), str(path))
        self.assertIn("no --bundle", self.err.getvalue())
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["metadata"]["component"]["version"], "1.0.0")

    def test_config_mistakes_are_named(self):
        self.config["rust"] = []
        del self.config["components"][0]["licence"]
        self.assertEqual(self.generate_file(), 2)
        self.assertIn("unknown field `rust`", self.err.getvalue())
        self.assertIn("needs licence", self.err.getvalue())

    def test_no_config_points_at_the_docs(self):
        self.assertEqual(self.call("generate", "--platform", "linux-x64", "--version", "1", "--config", self.root / "no.json"), 2)
        self.assertIn("ctd:supply-chain", self.err.getvalue())

    def scan(self, severity, *argv, ignores=None):
        self.assertEqual(self.generate_file(), 0)
        match = {"artifact": {"name": "zlib", "version": "1.2.11"},
                 "vulnerability": {"id": "CVE-1", "severity": severity, "fix": {"versions": ["1.2.12"]}}}

        def grype(cmd, cwd):
            self.grype = cmd
            return json.dumps({"matches": [match, match] if severity else [], "ignoredMatches": None})
        path = self.root / "grype.yaml"
        if ignores is not None:
            path.write_text(ignores, encoding="utf-8")
        return self.call("scan", self.root / "dist" / "app-1.0.0-linux-x64.cdx.json", "--ignores", path, *argv, run=grype)

    def test_threshold_decides_the_exit_code(self):
        self.assertEqual(self.scan("High"), 1)
        self.assertEqual(self.scan("Medium"), 0)
        self.assertEqual(self.scan("Medium", "--fail-on", "medium"), 1)
        self.assertEqual(self.scan(""), 0)

    def test_report_lists_findings_once_and_what_was_not_scanned(self):
        summary = self.root / "summary.md"
        self.scan("Critical", "--summary", summary)
        text = summary.read_text(encoding="utf-8")
        self.assertEqual(text.count("| critical | zlib | 1.2.11 | CVE-1 | 1.2.12 |"), 1)
        self.assertIn("**Not scanned** (no advisory data to compare with): stb 2024-07-29#1.", text)

    def test_an_accepted_finding_needs_a_reason(self):
        rule = "# why we accept\nignore:\n  - vulnerability: CVE-1\n"
        self.assertEqual(self.scan("", ignores=rule), 2)
        self.assertIn("needs a `reason`", self.err.getvalue())
        self.assertEqual(self.scan("", ignores=rule + "    reason: not reachable\n"), 0)
        self.assertIn("--config", self.grype)

    def test_an_empty_sbom_is_not_a_clean_one(self):
        self.write("empty.cdx.json", '{"components": []}')
        self.assertEqual(self.call("scan", self.root / "empty.cdx.json"), 2)

    def test_a_missing_grype_is_an_error(self):
        def missing(cmd, cwd):
            raise sbom.SbomError("grype is not on PATH")
        self.generate_file()
        self.assertEqual(self.call("scan", self.root / "dist" / "app-1.0.0-linux-x64.cdx.json", run=missing), 2)


class CpeMap(unittest.TestCase):
    def test_every_entry_is_well_formed(self):
        for port, entry in json.loads(sbom.CPE_MAP.read_text(encoding="utf-8")).items():
            with self.subTest(port=port):
                sbom.cpe_names(entry)


class RealGrype(Product):
    """One known-vulnerable package per stack; CI sets CTD_REQUIRE_GRYPE so it cannot be skipped there."""

    def test_every_stack_is_matched(self):
        if shutil.which("grype") is None:
            if os.environ.get("CTD_REQUIRE_GRYPE"):
                self.fail("grype is required but not installed")
            self.skipTest("grype is not installed")
        bom = sbom.generate(self.config, self.root, "linux-x64", "1.0.0", None, fake_run)
        self.write("app.cdx.json", json.dumps(bom))
        done = subprocess.run([sys.executable, str(ROOT / "bin" / "ctd-sbom"), "scan", "app.cdx.json"],
                              cwd=self.root, capture_output=True, text=True, encoding="utf-8", timeout=600)
        self.assertEqual(done.returncode, 1, done.stderr)
        for stack, package in (("Rust", "time"), ("Dart", "http"), ("npm", "css-what"), ("C++", "curl"), ("declared", "zlib")):
            with self.subTest(stack=stack):
                self.assertRegex(done.stdout, rf"\| {package} \|")


if __name__ == "__main__":
    unittest.main()
