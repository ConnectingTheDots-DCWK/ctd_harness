from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import ctd_pre_push as pp  # noqa: E402


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def marker_cmd(name, code=0):
    """argv that appends its name to ran.txt in the cwd, then exits with code."""
    src = f"open('ran.txt','a').write('{name}\\n'); raise SystemExit({code})"
    return [sys.executable, "-c", src]


class PrePush(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = self.tmp / "remote.git"
        self.repo = self.tmp / "repo"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "remote", "add", "origin", str(self.remote))
        self.write("README.md", "x")
        self.commit("base")
        git(self.repo, "push", "-q", "origin", "main")
        git(self.repo, "fetch", "-q", "origin")
        git(self.repo, "remote", "set-head", "origin", "main")
        self.main_sha = git(self.repo, "rev-parse", "HEAD")

    def write(self, rel, text="x"):
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit(self, msg):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", msg)

    def config(self, steps):
        path = self.repo / "tool" / "pre_push.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"steps": steps}), encoding="utf-8")
        return path

    def push(self, *argv, stdin_lines=(), env=None):
        cwd = os.getcwd()
        os.chdir(self.repo)
        try:
            with mock.patch("sys.stdin") as stdin, mock.patch.dict(os.environ, env or {}):
                stdin.isatty.return_value = False
                stdin.read.return_value = "\n".join(stdin_lines)
                return pp.main(list(argv))
        finally:
            os.chdir(cwd)

    def ran(self):
        f = self.repo / "ran.txt"
        return f.read_text(encoding="utf-8").split() if f.exists() else []

    def steps(self):
        return [
            {"name": "web", "paths": ["web/**"], "run": marker_cmd("web")},
            {"name": "docs", "paths": ["docs/**", "*.md"], "run": marker_cmd("docs")},
            {"name": "always", "run": marker_cmd("always")},
        ]

    def test_existing_branch_runs_only_matching_steps_in_order(self):
        self.config(self.steps())
        self.write("web/app.js")
        self.write("web/other.js")
        self.commit("web")
        sha = git(self.repo, "rev-parse", "HEAD")
        line = f"refs/heads/main {sha} refs/heads/main {self.main_sha}"
        self.assertEqual(self.push("origin", stdin_lines=[line]), 0)
        self.assertEqual(self.ran(), ["web", "always"])

    def test_new_branch_diffs_against_default_branch_merge_base(self):
        self.config(self.steps())
        git(self.repo, "checkout", "-q", "-b", "feature/x")
        self.write("docs/a.md")
        self.commit("docs")
        sha = git(self.repo, "rev-parse", "HEAD")
        line = f"refs/heads/feature/x {sha} refs/heads/feature/x {'0' * 40}"
        self.assertEqual(self.push("origin", stdin_lines=[line]), 0)
        self.assertEqual(self.ran(), ["docs", "always"])

    def test_stops_at_first_failure_and_names_it(self):
        steps = self.steps()
        steps[0]["run"] = marker_cmd("web", 3)
        self.config(steps)
        self.assertEqual(self.push("--all"), 1)
        self.assertEqual(self.ran(), ["web"])

    def test_all_runs_everything(self):
        self.config(self.steps())
        self.assertEqual(self.push("--all"), 0)
        self.assertEqual(self.ran(), ["web", "docs", "always"])

    def test_no_stdin_runs_everything(self):
        self.config(self.steps())
        self.assertEqual(self.push("origin"), 0)
        self.assertEqual(self.ran(), ["web", "docs", "always"])

    def test_pre_commit_refs_are_used(self):
        self.config(self.steps())
        self.write("web/a.js")
        self.commit("web")
        env = {"PRE_COMMIT_FROM_REF": self.main_sha, "PRE_COMMIT_TO_REF": "HEAD"}
        self.assertEqual(self.push(env=env), 0)
        self.assertEqual(self.ran(), ["web", "always"])

    def test_branch_delete_carries_nothing(self):
        self.config(self.steps())
        line = f"(delete) {'0' * 40} refs/heads/old {self.main_sha}"
        self.assertEqual(self.push("origin", stdin_lines=[line]), 0)
        self.assertEqual(self.ran(), [])

    def test_bad_config_is_exit_two(self):
        self.config([{"name": "x", "run": "not-a-list"}])
        self.assertEqual(self.push("--all"), 2)

    def test_no_default_config_is_a_no_op(self):
        self.assertEqual(self.push("--all"), 0)

    def test_missing_explicit_config_is_exit_two(self):
        self.assertEqual(self.push("--all", "--config", str(self.repo / "nope.json")), 2)

    def test_missing_command_fails(self):
        self.config([{"name": "ghost", "run": ["definitely-not-a-command-xyz"]}])
        self.assertEqual(self.push("--all"), 1)


if __name__ == "__main__":
    unittest.main()
