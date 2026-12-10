from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hooks" / "lib"))
import ctd_scan_secrets as scan  # noqa: E402

# A stand-in trufflehog: logs its argv, lists files under a filesystem target, exits $STUB_EXIT.
# On Windows PATH lookup needs an executable extension, so a .cmd shim calls the .py.
STUB = """\
import os, sys
from pathlib import Path
log = Path(os.environ["STUB_LOG"])
args = sys.argv[1:]
lines = [" ".join(args)]
if args and args[0] == "filesystem":
    lines += sorted(p.relative_to(args[1]).as_posix() for p in Path(args[1]).rglob("*") if p.is_file())
log.write_text("\\n".join(lines), encoding="utf-8")
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
"""


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                   cwd=cwd, check=True, capture_output=True)


class ScanSecrets(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "stub.py").write_text(STUB, encoding="utf-8")
        if os.name == "nt":
            (self.bin / "trufflehog.cmd").write_text(f'@"{sys.executable}" "%~dp0stub.py" %*\n', encoding="utf-8")
        else:
            exe = self.bin / "trufflehog"
            exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{self.bin}/stub.py" "$@"\n', encoding="utf-8")
            exe.chmod(0o755)
        self.log = self.tmp / "log.txt"
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "a.txt").write_text("a", encoding="utf-8")
        git(self.repo, "add", "a.txt")
        git(self.repo, "commit", "-qm", "first")
        self.env = {"PATH": str(self.bin) + os.pathsep + os.environ["PATH"], "STUB_LOG": str(self.log)}

    def run_scan(self, *argv, extra_env=None):
        env = {**self.env, **(extra_env or {})}
        cwd = os.getcwd()
        os.chdir(self.repo)
        try:
            with mock.patch.dict(os.environ, env):
                return scan.main(list(argv))
        finally:
            os.chdir(cwd)

    def test_staged_scans_index_content_and_applies_excludes(self):
        (self.repo / "new.txt").write_text("staged", encoding="utf-8")
        (self.repo / "Cargo.lock").write_text("lock", encoding="utf-8")
        (self.repo / "tool" / "trufflehog").mkdir(parents=True)
        (self.repo / "tool" / "trufflehog" / "exclude.txt").write_text("# why\n^skipme/\n", encoding="utf-8")
        (self.repo / "skipme").mkdir()
        (self.repo / "skipme" / "x.txt").write_text("x", encoding="utf-8")
        git(self.repo, "add", "-A")
        (self.repo / "new.txt").write_text("changed after staging", encoding="utf-8")  # unstaged edit
        self.assertEqual(self.run_scan("--staged"), 0)
        listed = self.log.read_text(encoding="utf-8").splitlines()
        self.assertIn("new.txt", listed)
        self.assertNotIn("Cargo.lock", listed)
        self.assertNotIn("skipme/x.txt", listed)
        self.assertIn("--fail", listed[0])

    def test_staged_with_nothing_staged_skips_the_binary_run(self):
        self.assertEqual(self.run_scan("--staged"), 0)
        self.assertFalse(self.log.exists())

    def test_since_and_all_modes(self):
        self.assertEqual(self.run_scan("--since", "HEAD"), 0)
        line = self.log.read_text(encoding="utf-8")
        self.assertIn("--since-commit HEAD", line)
        self.assertIn("--exclude-paths=", line)
        self.assertEqual(self.run_scan("--all"), 0)
        self.assertNotIn("--since-commit", self.log.read_text(encoding="utf-8"))

    def test_bad_ref_is_an_error(self):
        self.assertEqual(self.run_scan("--since", "no-such-ref"), 2)

    def test_findings_exit_one(self):
        self.assertEqual(self.run_scan("--all", extra_env={"STUB_EXIT": "183"}), 1)
        self.assertEqual(self.run_scan("--all", extra_env={"STUB_EXIT": "5"}), 2)

    def test_missing_trufflehog_is_an_error(self):
        # An empty PATH dir plus a git that is still reachable by absolute location.
        empty = self.tmp / "empty"
        empty.mkdir()
        with mock.patch.object(scan, "tool_env", return_value={"PATH": str(empty)}):
            with mock.patch("sys.stderr") as err:
                self.assertEqual(self.run_scan("--all"), 2)
        self.assertIn("mise", "".join(c.args[0] for c in err.write.call_args_list))

    def test_default_excludes_present(self):
        self.assertTrue(any("mise" in p for p in scan.load_excludes(self.repo)))


class WorkflowAgreesWithHook(unittest.TestCase):
    def test_ci_excludes_match_the_hook(self):
        import re
        text = (ROOT / ".github" / "workflows" / "secrets.yml").read_text(encoding="utf-8")
        block = text[text.index("printf '%s\\n'"):text.index('> "$excludes"')]
        self.assertEqual(re.findall(r"'(\(\^\|/\)[^']+)'", block), scan.DEFAULT_EXCLUDES)


if __name__ == "__main__":
    unittest.main()
