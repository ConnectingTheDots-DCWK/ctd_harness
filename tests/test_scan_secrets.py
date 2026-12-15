from __future__ import annotations

import os
import re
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

    def add_config(self, text="detectors: []\n"):
        path = self.repo / "tool" / "trufflehog" / "config.yaml"
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")

    def test_config_reaches_every_mode(self):
        self.add_config()
        git(self.repo, "add", "-A")
        for mode in (["--staged"], ["--since", "HEAD"], ["--all"]):
            with self.subTest(mode=mode):
                self.assertEqual(self.run_scan(*mode), 0)
                line = self.log.read_text(encoding="utf-8").splitlines()[0]
                self.assertRegex(line, r"--config=\S*tool[/\\]trufflehog[/\\]config\.yaml")

    def test_absent_config_adds_no_flag(self):
        self.assertEqual(self.run_scan("--all"), 0)
        self.assertNotIn("--config", self.log.read_text(encoding="utf-8"))

    def test_default_excludes_present(self):
        self.assertTrue(any("mise" in p for p in scan.load_excludes(self.repo)))


# Assembled at run time, so the repository's own scan never meets a complete token.
TOKEN = "ctdtest_" + "k3v9x2m7q4" * 2
DETECTOR = '''\
detectors:
  - name: CtdTest
    keywords: [ctdtest_]
    regex:
      token: '\\b(ctdtest_[a-z0-9]{20})\\b'
'''


class RealTruffleHog(unittest.TestCase):
    """Runs the real scanner; CI sets CTD_REQUIRE_TRUFFLEHOG so it cannot be skipped there."""

    def setUp(self):
        if scan.find_trufflehog(scan.tool_env()) is None:
            if os.environ.get("CTD_REQUIRE_TRUFFLEHOG"):
                self.fail("trufflehog is required but not installed")
            self.skipTest("trufflehog is not installed")
        self.repo = Path(tempfile.mkdtemp())
        git(self.repo, "init", "-q")
        (self.repo / "a.txt").write_text(f"token = {TOKEN}\n", encoding="utf-8")

    def scan_staged(self, config=None):
        if config is not None:
            path = self.repo / scan.CONSUMER_CONFIG
            path.parent.mkdir(parents=True)
            path.write_text(config, encoding="utf-8")
        git(self.repo, "add", "-A")
        return subprocess.run([sys.executable, str(ROOT / "bin" / "ctd-scan-secrets"), "--staged"],
                              cwd=self.repo, capture_output=True, text=True, timeout=120)

    def test_custom_detector_fires(self):
        done = self.scan_staged(DETECTOR)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("CtdTest", done.stdout)

    def test_without_config_the_token_is_unknown(self):
        done = self.scan_staged()
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_broken_config_is_an_error(self):
        done = self.scan_staged("detectors: [\n")
        self.assertEqual(done.returncode, 2, done.stderr)


class WorkflowAgreesWithHook(unittest.TestCase):
    def workflow_args(self, with_config):
        """Run the workflow's argument step in a scratch checkout and return the scanner arguments."""
        text = (ROOT / ".github" / "workflows" / "secrets.yml").read_text(encoding="utf-8")
        step = text[text.index("- name: Build scanner arguments"):text.index("- name: Scan the pushed")]
        script = step.split("run: |\n", 1)[1]
        work = Path(tempfile.mkdtemp())
        (work / ".git").mkdir()
        if with_config:
            path = work / scan.CONSUMER_CONFIG
            path.parent.mkdir(parents=True)
            path.write_text("detectors: []\n", encoding="utf-8")
        out = work / "output"
        env = {**os.environ, "GITHUB_OUTPUT": str(out), "EXCLUDE_PATHS": "", "WANTED_VERSION": ""}
        subprocess.run(["bash", "-e", "-c", script], cwd=work, env=env, check=True, timeout=60)
        return re.search(r"^extra=(.*)$", out.read_text(encoding="utf-8"), re.M).group(1).split()

    @unittest.skipIf(os.name == "nt", "the workflow runs on Linux only")
    def test_ci_reads_the_same_config(self):
        # Relative, because the action's container mounts the workspace elsewhere.
        self.assertIn(f"--config={scan.CONSUMER_CONFIG.as_posix()}", self.workflow_args(True))
        self.assertFalse([a for a in self.workflow_args(False) if a.startswith("--config")])

    def test_ci_excludes_match_the_hook(self):
        text = (ROOT / ".github" / "workflows" / "secrets.yml").read_text(encoding="utf-8")
        block = text[text.index("printf '%s\\n'"):text.index('> "$excludes"')]
        self.assertEqual(re.findall(r"'(\(\^\|/\)[^']+)'", block), scan.DEFAULT_EXCLUDES)


if __name__ == "__main__":
    unittest.main()
