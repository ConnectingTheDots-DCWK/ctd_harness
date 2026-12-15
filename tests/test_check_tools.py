import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import ctd_check_changelog as cl  # noqa: E402
import ctd_check_imports as ci  # noqa: E402
import ctd_check_version as cv  # noqa: E402
import ctd_lint_claude_md as lint  # noqa: E402


def run(main, args, cwd):
    out, err = io.StringIO(), io.StringIO()
    old = os.getcwd()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(args)
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


class Tmp(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.root = Path(self._t.name).resolve()
        (self.root / ".git").mkdir()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p


class LintClaudeMd(Tmp):
    def test_clean_file(self):
        self.write("a/b.py", "")
        self.write("CLAUDE.md", "# Repo\n\nSee [a](a/b.py) and `a/b.py`.\n")
        self.assertEqual(run(lint.main, [], self.root)[0], 0)

    def test_backticked_names_and_path_tails(self):
        self.write("lib/src/text/counts.dart", "")
        self.write("CLAUDE.md", "`assertions.dart`, `Speed.nativeScripts` and `src/text/counts.dart` are fine; "
                                "`src/gone/x.dart` is not.\n")
        out = run(lint.main, [], self.root)[1]
        self.assertIn("path does not exist: src/gone/x.dart", out)
        for ok in ("assertions.dart", "nativeScripts", "src/text/counts.dart"):
            self.assertNotIn(f"exist: {ok}", out)

    def test_caps_by_kind(self):
        self.write("CLAUDE.md", "- x\n" * 101)
        self.write("mod/CLAUDE.md", "- x\n" * 150)
        self.write("pkg/pubspec.yaml", "name: p\n")
        self.write("pkg/CLAUDE.md", "- x\n" * 81)
        code, out, _ = run(lint.main, [], self.root)
        self.assertEqual(code, 1)
        self.assertIn("CLAUDE.md:101: root CLAUDE.md has 101 lines", out)
        self.assertIn("pkg/CLAUDE.md:81: package", out)
        self.assertNotIn("mod/CLAUDE.md", out)

    def test_byte_cap(self):
        self.write("CLAUDE.md", ("word " * 20 + "\n") * 60)
        self.assertIn("bytes", run(lint.main, [], self.root)[1])

    def test_links_and_paths(self):
        self.write("CLAUDE.md", "[x](docs/none.md) `src/gone.py` `src/*.py` [ok](https://e.org) [h](#top)\n"
                   "```\n`src/in_fence.py`\n```\n")
        _, out, _ = run(lint.main, [], self.root)
        self.assertIn("CLAUDE.md:1: link target does not exist: docs/none.md", out)
        self.assertIn("path does not exist: src/gone.py", out)
        self.assertEqual(out.count("\n"), 2)

    def test_imports_resolve_from_the_importing_file(self):
        self.write("src/m/CLAUDE.md", "# m\n")
        self.write("include/p/m/CLAUDE.md", "@../../../src/m/CLAUDE.md\n")
        self.write("include/p/n/CLAUDE.md", "@../../src/n/CLAUDE.md\n")
        self.write("CLAUDE.md", "Uses @types/node, mails a@b.org; `@../x/gone` is code. @docs/gone.md\n")
        out = run(lint.main, [], self.root)[1]
        self.assertIn("include/p/n/CLAUDE.md:1: import target does not exist: @../../src/n/CLAUDE.md", out)
        self.assertIn("CLAUDE.md:1: import target does not exist: @docs/gone.md", out)
        self.assertNotIn("include/p/m/", out)
        for ok in ("types/node", "b.org", "x/gone"):
            self.assertNotIn(ok, out)

    def test_ordered_list_items_are_not_paragraphs(self):
        long = " ".join(["word"] * 120)
        self.write("CLAUDE.md", f"1. {long}\n2. {long}\n")
        self.assertNotIn("paragraph has", run(lint.main, [], self.root)[1])

    def test_paths_outside_the_repository(self):
        self.write("CLAUDE.md", "<!-- ctd-external-paths: apps/ packages/ -->\n"
                   "`../site/x.ts` [s](../site/y.md) `apps/app/lib/main.dart` `packages/p/a.dart` `src/gone.py`\n"
                   "`../../escape/z.ts` from root, and `lib/../gone.py`.\n")
        out = run(lint.main, [], self.root)[1]
        self.assertIn("path does not exist: src/gone.py", out)
        self.assertNotIn("site", out)
        self.assertNotIn("apps/", out)
        self.assertNotIn("packages/", out)
        self.assertNotIn("escape", out)
        self.assertIn("lib/../gone.py", out)

    def test_history_issue_emoji(self):
        self.write("CLAUDE.md", "Counts as of 2025-01-03.\nBuilt in wave 3.\nSee #12 and org/r#12.\nOk \U0001F600\n")
        _, out, _ = run(lint.main, [], self.root)
        for needle in (":1:", ":2:", ":3:", ":4:"):
            self.assertIn("CLAUDE.md" + needle, out)
        self.assertEqual(out.count("bare issue"), 1)

    def test_git_repo_lints_module_named_build_not_ignored_output(self):
        import shutil, subprocess
        shutil.rmtree(self.root / ".git")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write(".gitignore", "/build/\n")
        self.write("build/CLAUDE.md", "- x\n" * 500)
        self.write("lib/src/build/CLAUDE.md", "- x\n" * 151)
        out = run(lint.main, [], self.root)[1]
        self.assertIn("lib/src/build/CLAUDE.md:151:", out)
        self.assertNotIn("\nbuild/CLAUDE.md", "\n" + out)

    def test_gitignored_paths_are_not_checked(self):
        import shutil, subprocess
        shutil.rmtree(self.root / ".git")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write(".gitignore", ".cache/\nout/\n")
        self.write("CLAUDE.md", "`.cache/models/x.bin` and `out/web/` appear later; `src/gone.py` does not.\n")
        out = run(lint.main, [], self.root)[1]
        self.assertIn("src/gone.py", out)
        self.assertNotIn(".cache", out)
        self.assertNotIn("out/web", out)

    def test_skips_dependencies(self):
        self.write("node_modules/x/CLAUDE.md", "- x\n" * 500)
        self.assertEqual(run(lint.main, [], self.root)[0], 0)


class CheckImports(Tmp):
    RULES = """rules:
  - name: core-pure   # comment
    why: no host
    files: ["packages/core/**"]
    forbid_imports: ["dart:io", flutter, "node:fs"]
  - name: one-site
    why: seam only
    files: ["**"]
    forbid_imports:
      - third_party
    allow_files: ["packages/core/seam.dart"]
"""

    def setUp(self):
        super().setUp()
        self.write("import-rules.yaml", self.RULES)

    def test_dart(self):
        self.write("packages/core/a.dart",
                   "// import 'dart:io';\nimport 'package:flutter/material.dart';\n"
                   "import 'package:flutter_test/x.dart';\nexport 'package:third_party/t.dart';\n"
                   "final s = \"import 'dart:io';\";\n")
        self.write("packages/core/seam.dart", "import 'package:third_party/t.dart';\n")
        code, out, _ = run(ci.main, [], self.root)
        self.assertEqual(code, 1)
        self.assertIn("packages/core/a.dart:2: [core-pure] packages/core/** must not import package:flutter/material.dart", out)
        self.assertIn("a.dart:4: [one-site]", out)
        self.assertEqual(out.count("\n"), 2)

    def test_js_and_py(self):
        self.write("packages/core/a.ts",
                   "import {\n  a,\n} from 'node:fs';\nconst x = require('flutter');\n"
                   "/* import 'flutter' */\nconst m = await import('third_party');\n")
        self.write("packages/core/b.py", "import os, third_party.sub as t\nfrom flutter import x\n'''\nimport flutter\n'''\n")
        _, out, _ = run(ci.main, [], self.root)
        self.assertIn("a.ts:3: [core-pure]", out)
        self.assertIn("a.ts:4: [core-pure]", out)
        self.assertIn("a.ts:6: [one-site]", out)
        self.assertIn("b.py:1: [one-site]", out)
        self.assertIn("b.py:2: [core-pure]", out)
        self.assertNotIn("b.py:4", out)
        self.assertNotIn("a.ts:5", out)

    def test_relative_and_regex(self):
        self.write("import-rules.json", json.dumps({"rules": [
            {"name": "no-internals", "why": "internals are not API", "files": ["apps/**"],
             "forbid_regex": "/src/", "layer": "apps"},
            {"name": "no-up", "why": "x", "files": ["packages/core/**"], "forbid_imports": ["packages/app"]}]}))
        self.write("apps/a.dart", "import 'package:lib/src/x.dart';\nimport 'package:lib/lib.dart';\n")
        self.write("packages/core/b.py", "from ...app import y\nfrom . import z\n")
        self.write("packages/core/c.ts", "import x from '../app/y';\n")
        code, out, _ = run(ci.main, ["--config", "import-rules.json"], self.root)
        self.assertIn("apps/a.dart:1: [no-internals] apps must not import", out)
        self.assertNotIn("a.dart:2", out)
        self.assertNotIn("b.py:1", out)  # ...app climbs to packages/app? two levels up from packages/core
        self.assertIn("c.ts:1: [no-up]", out)

    def test_dead_rule_and_explicit_files(self):
        self.write("packages/other/a.dart", "import 'dart:io';\n")
        code, out, _ = run(ci.main, [], self.root)
        self.assertEqual(code, 1)
        self.assertIn("[core-pure] matches no file", out)
        code, out, _ = run(ci.main, ["packages/other/a.dart"], self.root)
        self.assertEqual(code, 0, out)

    def test_config_errors(self):
        self.write("bad.yaml", "rules:\n  - name: x\n    files: ['a']\n    forbid_imports: [b]\n")
        self.assertEqual(run(ci.main, ["--config", "bad.yaml"], self.root)[0], 2)
        self.write("bad.yaml", "rules:\n  - name: x\n    why: y\n    files: ['a']\n    forbid_imports: [b]\n"
                   "    allow_files: ['a/*.dart']\n")
        self.assertEqual(run(ci.main, ["--config", "bad.yaml"], self.root)[0], 2)
        (self.root / "import-rules.yaml").unlink()
        self.assertEqual(run(ci.main, [], self.root)[0], 2)


GOOD = """# Changelog

## Unreleased

### Added
- `Client.retry` accepts a `backoff` callback (default: exponential).

## 1.2.0 - 2026-01-02

### Fixed
- `Parser.parse` no longer throws on an empty input.
  A second line is fine.

## 1.2.0-rc.1

### Changed
- Something.

## 1.1.0
### Removed
- **Breaking:** `Config.legacyMode`.

[1.1.0]: https://example.org/1.1.0
"""


class CheckChangelog(Tmp):
    def check(self, text):
        self.write("CHANGELOG.md", text)
        return run(cl.main, [], self.root)

    def test_good(self):
        self.assertEqual(self.check(GOOD)[0], 0, self.check(GOOD)[1])

    def test_findings(self):
        _, out, _ = self.check(
            "## Unreleased\n\n### Stuff\n- a\n- b\n  c\n  d\n- #12\n\n### Added\n\n## 1.0.0\n\n## 1.1.0\n- orphan\n\n## v2.0\n")
        for needle in ("unknown group `### Stuff`", "entry is 3 lines", "only a PR",
                       "empty group `### Added`", "is not older than 1.0.0", "is not `## Unreleased`"):
            self.assertIn(needle, out)

    def test_released_history_is_not_linted(self):
        prose = "# Changelog\n\n## 1.0.0\n\nA paragraph of prose.\n\n- a\n  long\n  entry\n\n## 0.9.0\n"
        self.assertEqual(self.check(prose)[0], 0, self.check(prose)[1])
        self.assertIn("entry outside a group", self.check("## Unreleased\n- orphan\n\n## 1.0.0\n")[1])

    def test_unreleased_first(self):
        self.assertIn("must be the first", self.check("## 1.0.0\n\n## Unreleased\n")[1])

    def test_release_mode(self):
        self.write("CHANGELOG.md", GOOD)
        code, out, _ = run(cl.main, ["--release", "v1.2.0"], self.root)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("### Fixed"))
        self.assertNotIn("rc.1", out)
        self.assertEqual(run(cl.main, ["--release", "9.9.9"], self.root)[0], 1)
        self.write("CHANGELOG.md", "## Unreleased\n\n## 1.0.0\n\n## 0.9.0\n- x\n")
        code, out, _ = run(cl.main, ["--release", "1.0.0"], self.root)
        self.assertEqual(code, 1)
        self.assertIn("empty", out)


class CheckVersion(Tmp):
    def unit(self, rel="", version="1.2.3", changelog="1.2.3"):
        pre = rel + "/" if rel else ""
        self.write(pre + "pubspec.yaml", f"name: x\nversion: {version}+7\n")
        self.write(pre + "CHANGELOG.md", f"## Unreleased\n\n## {changelog}\n")

    def test_agree(self):
        self.unit()
        self.write("package.json", '{"version": "1.2.3"}')
        self.write("Cargo.toml", '[package]\nname = "x"\nversion = "1.2.3" # c\n[workspace.package]\nversion="1.2.3"\n')
        self.write("pyproject.toml", '[project]\nname = "x"\nversion = "1.2.3"\n')
        self.write("App.csproj", "<Project><PropertyGroup><Version>1.2.3</Version></PropertyGroup></Project>")
        self.assertEqual(run(cv.main, [], self.root)[0], 0)
        self.assertEqual(run(cv.main, ["--tag", "v1.2.3"], self.root)[0], 0)

    def test_disagree(self):
        self.unit(changelog="1.2.2")
        self.write("package.json", '{"version": "1.2.4"}')
        code, out, _ = run(cv.main, [], self.root)
        self.assertEqual(code, 1)
        self.assertIn("versions disagree", out)
        self.assertIn("package.json = 1.2.4", out)

    def test_tag(self):
        self.unit()
        self.assertEqual(run(cv.main, ["--tag", "v1.2.4"], self.root)[0], 1)
        self.assertEqual(run(cv.main, ["--tag", "x-v1.2.3"], self.root)[0], 1)
        self.assertEqual(run(cv.main, ["--tag", "latest"], self.root)[0], 1)

    def test_workspace_root_without_version_checks_its_units(self):
        self.write("package.json", '{"private": true}')
        self.unit("packages/a")
        self.unit("packages/b", version="2.0.0", changelog="2.0.0")
        self.assertEqual(run(cv.main, [], self.root)[0], 0)
        self.unit("packages/b", version="2.0.1", changelog="2.0.0")
        code, out, _ = run(cv.main, [], self.root)
        self.assertEqual(code, 1)
        self.assertIn("2.0.1", out)

    def test_monorepo_units(self):
        self.unit("packages/a")
        self.unit("packages/b", version="2.0.0", changelog="2.0.0")
        self.assertEqual(run(cv.main, ["--unit", "packages/a", "--unit", "packages/b"], self.root)[0], 0)
        self.assertEqual(run(cv.main, ["--unit", "packages/b", "--tag", "b-v2.0.0"], self.root)[0], 0)
        self.assertEqual(run(cv.main, ["--unit", "packages/b", "--tag", "v2.0.0"], self.root)[0], 1)
        self.assertEqual(run(cv.main, ["--unit", "packages/b", "--tag", "a-v2.0.0"], self.root)[0], 1)

    def test_missing_pieces(self):
        self.assertEqual(run(cv.main, [], self.root)[0], 2)
        self.write("pubspec.yaml", "version: 1.0.0\n")
        self.assertEqual(run(cv.main, [], self.root)[0], 1)  # no changelog
        self.assertEqual(run(cv.main, ["--no-changelog"], self.root)[0], 0)


if __name__ == "__main__":
    unittest.main()
