from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import ctd_sync_labels as sl  # noqa: E402


class FakeGh:
    """Stands in for the gh CLI: answers `label list`, records the rest."""

    def __init__(self, existing, fail_on=None):
        self.existing, self.calls, self.fail_on = existing, [], fail_on

    def __call__(self, args):
        self.calls.append(args)
        if args[:2] == ["label", "list"]:
            return json.dumps(self.existing)
        if self.fail_on and args[1] == self.fail_on:
            raise subprocess.CalledProcessError(1, args, "", "boom")
        return ""


class SyncLabelsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, data):
        p = Path(self.tmp.name) / "labels.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        return str(p)

    def run_main(self, argv, gh):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sl.main(argv, gh=gh)
        return code, out.getvalue(), err.getvalue()

    def test_creates_edits_and_leaves_matching(self):
        gh = FakeGh([
            {"name": "bug", "color": "D73A4A", "description": "x"},
            {"name": "old", "color": "000000", "description": ""},
        ])
        path = self.write([
            {"name": "bug", "color": "d73a4a", "description": "x"},
            {"name": "old", "color": "ffffff", "description": "now"},
            {"name": "new", "color": "#00ff00", "description": "d"},
        ])
        code, out, _ = self.run_main([path, "--repo", "o/r"], gh)
        self.assertEqual(code, 0)
        writes = [c for c in gh.calls if c[1] != "list"]
        self.assertEqual(writes, [
            ["label", "edit", "old", "--name", "old", "--color", "ffffff", "--description", "now", "--repo", "o/r"],
            ["label", "create", "new", "--color", "00ff00", "--description", "d", "--repo", "o/r"],
        ])
        self.assertIn("--repo", gh.calls[0])

    def test_dry_run_changes_nothing(self):
        gh = FakeGh([])
        path = self.write([{"name": "a", "color": "fff000", "description": ""}])
        code, out, _ = self.run_main([path, "--dry-run"], gh)
        self.assertEqual(code, 0)
        self.assertIn("would create", out)
        self.assertEqual([c for c in gh.calls if c[1] != "list"], [])

    def test_in_sync_is_a_noop(self):
        gh = FakeGh([{"name": "a", "color": "fff000", "description": "d"}])
        path = self.write([{"name": "a", "color": "fff000", "description": "d"}])
        code, out, _ = self.run_main([path], gh)
        self.assertEqual((code, len(gh.calls)), (0, 1))
        self.assertIn("in sync", out)

    def test_rename_then_converge(self):
        existing = [{"name": "Old", "color": "fff000", "description": "d"}]
        desired = [{"name": "New", "color": "fff000", "description": "d"}]
        ops = sl.plan(existing, desired, {"Old": "New"})
        self.assertEqual(ops, [("rename", "Old", "New")])
        # target already present: the rename is skipped, nothing is lost
        both = existing + desired
        self.assertEqual(sl.plan(both, desired, {"Old": "New"}), [])

    def test_never_deletes_without_prune(self):
        existing = [{"name": "extra", "color": "000000", "description": ""}]
        self.assertEqual(sl.plan(existing, [], {}), [])
        self.assertEqual(sl.plan(existing, [], {}, prune=True), [("delete", "extra")])
        gh = FakeGh(existing)
        self.run_main([self.write([]), "--prune"], gh)
        self.assertEqual(gh.calls[-1], ["label", "delete", "extra", "--yes"])

    def test_object_form_with_rename(self):
        path = self.write({"labels": [{"name": "b", "color": "000000", "description": ""}], "rename": {"a": "b"}})
        labels, rename = sl.load_labels(Path(path))
        self.assertEqual((labels[0]["name"], rename), ("b", {"a": "b"}))

    def test_bad_input_is_usage_error(self):
        code, _, err = self.run_main([str(Path(self.tmp.name) / "missing.json")], FakeGh([]))
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)
        dup = self.write([{"name": "A"}, {"name": "a"}])
        self.assertEqual(self.run_main([dup], FakeGh([]))[0], 2)

    def test_gh_failure_exits_1(self):
        gh = FakeGh([], fail_on="create")
        path = self.write([{"name": "a", "color": "fff000", "description": ""}])
        code, _, err = self.run_main([path], gh)
        self.assertEqual(code, 1)
        self.assertIn("boom", err)

    def test_missing_gh_is_environment_error(self):
        path = self.write([])
        import os
        old = os.environ["PATH"]
        os.environ["PATH"] = ""
        try:
            code, _, err = self.run_main([path], None)
        finally:
            os.environ["PATH"] = old
        self.assertEqual(code, 2)
        self.assertIn("gh CLI", err)


if __name__ == "__main__":
    unittest.main()
