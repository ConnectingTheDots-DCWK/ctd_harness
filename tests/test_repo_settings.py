from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import ctd_repo_settings as rs  # noqa: E402

CALLER = """\
name: Security
on: [pull_request]
jobs:
  secrets:
    uses: ConnectingTheDots-DCWK/ctd_harness/.github/workflows/secrets.yml@v0
    with:
      full-history: false

  actions-lint:
    uses: "ConnectingTheDots-DCWK/ctd_harness/.github/workflows/actions-lint.yml@v0"  # org lint
"""

BASELINE_REPO = {
    "visibility": "public", "owner": {"type": "Organization"},
    "allow_merge_commit": True, "allow_squash_merge": True, "allow_rebase_merge": False,
    "delete_branch_on_merge": True,
    "security_and_analysis": {"secret_scanning": {"status": "enabled"},
                              "secret_scanning_push_protection": {"status": "enabled"}},
}


def missing(args):
    return subprocess.CalledProcessError(1, args, "", "Not Found (HTTP 404)")


class FakeGh:
    """Answers the reads ctd-repo-settings makes; records the writes."""

    def __init__(self, repo, rulesets=(), workflows=None, alerts=True):
        self.repo, self.rulesets, self.alerts = repo, list(rulesets), alerts
        self.workflows = workflows if workflows is not None else {"security.yml": CALLER}
        self.writes = []

    def __call__(self, args, stdin=None):
        if args[0] == "repo":
            return "o/r\n"
        if "-X" in args:
            self.writes.append((args[2], args[3], json.loads(stdin) if stdin else None))
            return "{}"
        path = args[-1]
        if path == "repos/o/r":
            return json.dumps(self.repo)
        if path == "repos/o/r/rulesets":
            return json.dumps([{"id": r["id"], "name": r["name"], "source_type": "Repository"} for r in self.rulesets])
        if path.startswith("repos/o/r/rulesets/"):
            return json.dumps(next(r for r in self.rulesets if str(r["id"]) == path.rsplit("/", 1)[1]))
        if path == "repos/o/r/vulnerability-alerts":
            if self.alerts:
                return ""
            raise missing(args)
        if path == "repos/o/r/contents/.github/workflows":
            if not self.workflows:
                raise missing(args)
            return json.dumps([{"type": "file", "name": n, "path": f".github/workflows/{n}"} for n in self.workflows])
        if path.startswith("repos/o/r/contents/.github/workflows/"):
            return self.workflows[path.rsplit("/", 1)[1]]
        raise AssertionError(f"unexpected gh call {args}")


def run_main(argv, gh):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = rs.main(argv, gh=gh)
    return code, out.getvalue(), err.getvalue()


class ChecksFromWorkflowsTest(unittest.TestCase):
    def test_caller_jobs_name_the_checks(self):
        self.assertEqual(rs.checks_from_workflows([CALLER]), ["secrets / trufflehog", "actions-lint / zizmor"])

    def test_self_repository_and_other_callers(self):
        local = "jobs:\n  scan:\n    uses: $/.github/workflows/secrets.yml\n"
        other = "jobs:\n  scan:\n    uses: someone/else/.github/workflows/secrets.yml@v1\n"
        self.assertEqual(rs.checks_from_workflows([local]), ["scan / trufflehog"])
        self.assertEqual(rs.checks_from_workflows([other]), [])


class RepoSettingsTest(unittest.TestCase):
    def test_fresh_repo_plans_everything_and_changes_nothing(self):
        repo = dict(BASELINE_REPO, delete_branch_on_merge=False, allow_rebase_merge=True, security_and_analysis={})
        gh = FakeGh(repo, alerts=False)
        code, out, _ = run_main([], gh)
        self.assertEqual(code, 0)
        for line in ("would set delete_branch_on_merge = true", "would set allow_rebase_merge = false",
                     "would enable secret scanning", "would enable secret scanning push protection",
                     "would enable Dependabot alerts", "would create ruleset 'default'",
                     "would require check 'secrets / trufflehog'", "would require check 'actions-lint / zizmor'"):
            self.assertIn(line, out)
        self.assertEqual(gh.writes, [])

    def test_apply_creates_the_ruleset(self):
        gh = FakeGh(dict(BASELINE_REPO, delete_branch_on_merge=False), alerts=False)
        code, _, _ = run_main(["--apply"], gh)
        self.assertEqual(code, 0)
        methods = [(m, p) for m, p, _ in gh.writes]
        self.assertEqual(methods, [("PATCH", "repos/o/r"), ("PUT", "repos/o/r/vulnerability-alerts"),
                                   ("POST", "repos/o/r/rulesets")])
        self.assertEqual(gh.writes[0][2], {"delete_branch_on_merge": True})
        ruleset = gh.writes[2][2]
        self.assertEqual([r["type"] for r in ruleset["rules"]],
                         ["deletion", "non_fast_forward", "pull_request", "required_status_checks"])
        self.assertEqual({a["actor_type"] for a in ruleset["bypass_actors"]}, {"OrganizationAdmin", "RepositoryRole"})
        checks = ruleset["rules"][3]["parameters"]["required_status_checks"]
        self.assertTrue(all(c["integration_id"] == rs.ACTIONS_APP_ID for c in checks))

    def test_existing_ruleset_only_gains(self):
        stricter = {"type": "pull_request", "parameters": dict(rs.PULL_REQUEST_DEFAULTS, require_code_owner_review=True)}
        extra = {"type": "required_status_checks", "parameters": {
            "strict_required_status_checks_policy": True, "do_not_enforce_on_create": False,
            "required_status_checks": [{"context": "test", "integration_id": 1}]}}
        ruleset = {"id": 7, "name": "default", "target": "branch", "enforcement": "active",
                   "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
                   "bypass_actors": [], "rules": [{"type": "deletion"}, stricter, extra]}
        gh = FakeGh(BASELINE_REPO, rulesets=[ruleset])
        code, _, _ = run_main(["--apply"], gh)
        self.assertEqual(code, 0)
        [(method, path, body)] = gh.writes
        self.assertEqual((method, path), ("PUT", "repos/o/r/rulesets/7"))
        rules = {r["type"]: r for r in body["rules"]}
        self.assertTrue(rules["pull_request"]["parameters"]["require_code_owner_review"])
        params = rules["required_status_checks"]["parameters"]
        self.assertTrue(params["strict_required_status_checks_policy"])
        self.assertEqual([c["context"] for c in params["required_status_checks"]],
                         ["test", "secrets / trufflehog", "actions-lint / zizmor"])
        self.assertIn("non_fast_forward", rules)

    def test_baseline_is_a_noop(self):
        rules = [{"type": "deletion"}, {"type": "non_fast_forward"},
                 {"type": "pull_request", "parameters": dict(rs.PULL_REQUEST_DEFAULTS)},
                 {"type": "required_status_checks", "parameters": {"required_status_checks": [
                     {"context": "secrets / trufflehog"}, {"context": "actions-lint / zizmor"}]}}]
        ruleset = {"id": 7, "name": "default", "target": "branch", "enforcement": "active",
                   "conditions": {}, "bypass_actors": [], "rules": rules}
        gh = FakeGh(BASELINE_REPO, rulesets=[ruleset])
        code, out, _ = run_main(["--apply"], gh)
        self.assertEqual((code, gh.writes), (0, []))
        self.assertIn("already at the baseline", out)

    def test_no_workflows_means_no_required_checks(self):
        gh = FakeGh(BASELINE_REPO, workflows={})
        code, out, _ = run_main(["--apply"], gh)
        self.assertEqual(code, 0)
        body = gh.writes[0][2]
        self.assertNotIn("required_status_checks", [r["type"] for r in body["rules"]])
        self.assertIn("no required checks", out)

    def test_explicit_checks_and_private_repo(self):
        repo = dict(BASELINE_REPO, visibility="private", security_and_analysis={})
        gh = FakeGh(repo)
        code, out, _ = run_main(["--checks", "ci / test"], gh)
        self.assertEqual(code, 0)
        self.assertIn("would require check 'ci / test'", out)
        self.assertNotIn("trufflehog", out)
        self.assertIn("skip secret scanning", out)

    def test_gh_failure_exits_1(self):
        def broken(args, stdin=None):
            raise subprocess.CalledProcessError(1, args, "", "boom")
        code, _, err = run_main(["--repo", "o/r"], broken)
        self.assertEqual(code, 1)
        self.assertIn("boom", err)


if __name__ == "__main__":
    unittest.main()
