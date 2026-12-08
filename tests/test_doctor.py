from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import ctd_doctor as doc  # noqa: E402

CONFIG = """\
default_install_hook_types: [pre-commit, commit-msg]
repos:
  - repo: https://example.com/x
    rev: v1
    hooks:
      - id: lint
      - id: build
        stages: [pre-push]
  - repo: https://github.com/ConnectingTheDots-DCWK/ctd_harness
    hooks:
      - id: ctd-commit-msg
"""


class Doctor(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def test_declared_hook_types(self):
        self.assertEqual(doc.declared_hook_types(CONFIG), {"pre-commit", "commit-msg", "pre-push"})
        self.assertEqual(doc.declared_hook_types("repos:\n  - repo: x\n    hooks:\n      - id: a\n"),
                         {"pre-commit"})
        legacy = "repos:\n- repo: x\n  hooks:\n  - id: a\n    stages:\n      - push\n"
        self.assertEqual(doc.declared_hook_types(legacy), {"pre-commit", "pre-push"})

    def test_hooks_reported_missing_then_present(self):
        import subprocess
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / ".pre-commit-config.yaml").write_text(CONFIG, encoding="utf-8")
        results = doc.check_hooks(self.root)
        self.assertEqual(len(results), 3)
        self.assertFalse(any(ok for ok, _t, _f in results))
        hooks = self.root / ".git" / "hooks"
        (hooks / "pre-commit").write_text("#!/bin/sh\n# pre-commit stub\n", encoding="utf-8")
        by_text = {t: ok for ok, t, _f in doc.check_hooks(self.root)}
        self.assertTrue(by_text["git pre-commit hook installed"])
        self.assertFalse(by_text["git pre-push hook installed"])

    def test_claude_settings(self):
        self.assertFalse(doc.check_claude(self.root)[0][0])
        settings = self.root / ".claude"
        settings.mkdir()
        (settings / "settings.json").write_text(json.dumps({"enabledPlugins": {doc.PLUGIN: True}}), encoding="utf-8")
        self.assertTrue(doc.check_claude(self.root)[0][0])
        (settings / "settings.json").write_text(json.dumps({"enabledPlugins": {doc.PLUGIN: False}}), encoding="utf-8")
        self.assertFalse(doc.check_claude(self.root)[0][0])

    def test_version_matching(self):
        self.assertTrue(doc.version_matches("3.99.0", "3.99.0"))
        self.assertTrue(doc.version_matches("20", "20.11.0"))
        self.assertTrue(doc.version_matches("temurin-21.0.2", "21.0.2"))
        self.assertFalse(doc.version_matches("3.99.0", "3.99.3"))
        self.assertFalse(doc.version_matches("2", "20.1.0"))

    def test_installed_versions_from_mise_json(self):
        text = json.dumps({"node": [{"version": "20.1.0", "installed": True},
                                    {"version": "18.0.0", "installed": False}]})
        self.assertEqual(doc.installed_versions(text), {"node": ["20.1.0"]})
        self.assertEqual(doc.installed_versions("not json"), {})


if __name__ == "__main__":
    unittest.main()
