"""ctd-repo-settings: bring a GitHub repository's settings to the org baseline.

  ctd-repo-settings [--repo owner/name] [--apply] [--checks a,b | --no-checks]

Prints the plan and changes nothing unless --apply is given. The baseline:
merge commits and squash allowed, rebase off, merged branches deleted; secret
scanning and push protection on (public repos: private ones need GitHub
Advanced Security); Dependabot alerts on; a `default` branch ruleset on the
default branch that blocks deletion and force-pushes, requires a pull request
(merge or squash) and requires the org scan checks. Only adds: rules, check
contexts and stricter options already on the ruleset are kept.

Required checks default to the ones the repo's workflows produce by calling the
harness's reusable secrets.yml (`<job> / trufflehog`) and actions-lint.yml
(`<job> / zizmor`); a repo whose workflows call neither gets no required check,
because a check that never reports blocks every pull request. Talks to GitHub
only through `gh`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from typing import Callable, Dict, List, Optional, Tuple

Gh = Callable[..., str]  # gh(args, stdin=None) -> stdout
ACTIONS_APP_ID = 15368  # GitHub Actions: a required check only counts when this app reports it
ADMIN_ROLE_ID = 5  # the repository "admin" role
RULESET_NAME = "default"
REPO_FIELDS = {
    "allow_merge_commit": True,
    "allow_squash_merge": True,
    "allow_rebase_merge": False,
    "delete_branch_on_merge": True,
}
SECURITY_FEATURES = ("secret_scanning", "secret_scanning_push_protection")
REUSABLE = {"secrets.yml": "trufflehog", "actions-lint.yml": "zizmor"}  # workflow -> its job id
PULL_REQUEST_DEFAULTS = {
    "required_approving_review_count": 0,
    "dismiss_stale_reviews_on_push": False,
    "require_code_owner_review": False,
    "require_last_push_approval": False,
    "required_review_thread_resolution": False,
    "allowed_merge_methods": ["merge", "squash"],
}
_JOB = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")
_USES = re.compile(r"^\s+uses:\s*['\"]?(\S+?)['\"]?\s*(?:#.*)?$")


class SettingsError(Exception):
    pass


def checks_from_workflows(texts: List[str]) -> List[str]:
    """Check contexts produced by jobs that call the harness's reusable scans."""
    found: List[str] = []
    for text in texts:
        job = None
        for line in text.splitlines():
            m = _JOB.match(line)
            if m:
                job = m.group(1)
                continue
            m = _USES.match(line)
            if not (m and job):
                continue
            target = m.group(1).split("@")[0]
            local = target.startswith(("./", "$/"))
            if not (local or "/ctd_harness/" in target):
                continue
            called = REUSABLE.get(target.rsplit("/", 1)[-1])
            if called and f"{job} / {called}" not in found:
                found.append(f"{job} / {called}")
    return found


def plan_repo(repo: Dict) -> Tuple[Dict, List[str]]:
    """PATCH body for the repository and the lines describing it."""
    body: Dict = {}
    notes: List[str] = []
    for key, want in REPO_FIELDS.items():
        if repo.get(key) != want:
            body[key] = want
            notes.append(f"set {key} = {str(want).lower()}")
    if repo.get("visibility") == "public":
        current = repo.get("security_and_analysis") or {}
        sa = {f: {"status": "enabled"} for f in SECURITY_FEATURES
              if (current.get(f) or {}).get("status") != "enabled"}
        if sa:
            body["security_and_analysis"] = sa
            notes += [f"enable {f.replace('_', ' ')}" for f in sa]
    else:
        notes.append("skip secret scanning (private repo: needs GitHub Advanced Security)")
    return body, notes


def plan_ruleset(existing: Optional[Dict], checks: List[str], org_owned: bool) -> Tuple[Optional[Dict], List[str]]:
    """Ruleset body to create or update (None when nothing changes)."""
    notes: List[str] = []
    if existing is None:
        bypass = [{"actor_id": ADMIN_ROLE_ID, "actor_type": "RepositoryRole", "bypass_mode": "always"}]
        if org_owned:
            bypass.insert(0, {"actor_id": None, "actor_type": "OrganizationAdmin", "bypass_mode": "always"})
        body = {"name": RULESET_NAME, "target": "branch", "enforcement": "active",
                "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
                "bypass_actors": bypass, "rules": []}
        notes.append(f"create ruleset '{RULESET_NAME}' on the default branch")
    else:
        body = {k: existing[k] for k in ("name", "target", "enforcement", "conditions", "bypass_actors")}
        body["rules"] = [dict(r) for r in existing.get("rules", [])]
        if existing.get("enforcement") != "active":
            body["enforcement"] = "active"
            notes.append(f"set ruleset '{RULESET_NAME}' enforcement = active")
    rules = body["rules"]
    types = {r["type"] for r in rules}
    for kind in ("deletion", "non_fast_forward"):
        if kind not in types:
            rules.append({"type": kind})
            notes.append(f"add rule {kind}")
    if "pull_request" not in types:
        rules.append({"type": "pull_request", "parameters": dict(PULL_REQUEST_DEFAULTS)})
        notes.append("add rule pull_request (merge or squash, no approvals)")
    if checks:
        rsc = next((r for r in rules if r["type"] == "required_status_checks"), None)
        if rsc is None:
            rsc = {"type": "required_status_checks", "parameters": {
                "strict_required_status_checks_policy": False, "do_not_enforce_on_create": False,
                "required_status_checks": []}}
            rules.append(rsc)
        have = {c["context"] for c in rsc["parameters"]["required_status_checks"]}
        for ctx in checks:
            if ctx not in have:
                rsc["parameters"]["required_status_checks"].append({"context": ctx, "integration_id": ACTIONS_APP_ID})
                notes.append(f"require check '{ctx}'")
    return (body if notes else None), notes


def real_gh(args: List[str], stdin: Optional[str] = None) -> str:
    exe = shutil.which("gh")
    if exe is None:
        raise SettingsError("the gh CLI is not on PATH; install it from https://cli.github.com and run `gh auth login`")
    proc = subprocess.run([exe, *args], input=stdin, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, args, proc.stdout, proc.stderr)
    return proc.stdout


def _workflow_texts(gh: Gh, repo: str) -> List[str]:
    try:
        listing = json.loads(gh(["api", f"repos/{repo}/contents/.github/workflows"]) or "[]")
    except subprocess.CalledProcessError:
        return []  # no workflows directory
    texts = []
    for item in listing:
        if item.get("type") == "file" and item["name"].endswith((".yml", ".yaml")):
            texts.append(gh(["api", "-H", "Accept: application/vnd.github.raw", f"repos/{repo}/contents/{item['path']}"]))
    return texts


def _alerts_enabled(gh: Gh, repo: str) -> bool:
    try:
        gh(["api", f"repos/{repo}/vulnerability-alerts"])  # 204 when on, 404 when off
        return True
    except subprocess.CalledProcessError:
        return False


def main(argv: Optional[List[str]] = None, gh: Optional[Gh] = None) -> int:
    ap = argparse.ArgumentParser(prog="ctd-repo-settings", description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", help="owner/name (default: the current repository)")
    ap.add_argument("--apply", action="store_true", help="make the changes (default: print the plan)")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--checks", help="comma-separated required check names, instead of the detected ones")
    group.add_argument("--no-checks", action="store_true", help="require no status checks")
    try:
        ns = ap.parse_args(argv if argv is not None else sys.argv[1:])
    except SystemExit as exc:
        return 2 if exc.code else 0
    run = gh or real_gh
    try:
        name = ns.repo or run(["repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"]).strip()
        repo = json.loads(run(["api", f"repos/{name}"]))
        if ns.no_checks:
            checks: List[str] = []
        elif ns.checks:
            checks = [c.strip() for c in ns.checks.split(",") if c.strip()]
        else:
            checks = checks_from_workflows(_workflow_texts(run, name))
        rulesets = json.loads(run(["api", f"repos/{name}/rulesets"]) or "[]")
        found = next((r for r in rulesets if r.get("name") == RULESET_NAME
                      and r.get("source_type", "Repository") == "Repository"), None)
        existing = json.loads(run(["api", f"repos/{name}/rulesets/{found['id']}"])) if found else None

        repo_body, notes = plan_repo(repo)
        alerts = _alerts_enabled(run, name)
        if not alerts:
            notes.append("enable Dependabot alerts")
        rs_body, rs_notes = plan_ruleset(existing, checks, (repo.get("owner") or {}).get("type") == "Organization")
        notes += rs_notes
        if not checks and not ns.no_checks:
            notes.append("no required checks: no workflow calls the harness secrets.yml or actions-lint.yml")

        changes = bool(repo_body or rs_body is not None or not alerts)
        prefix = "" if ns.apply else "would "
        print(f"{name}:")
        for note in notes:
            print(f"  {note if note.startswith(('no required', 'skip')) else prefix + note}")
        if not changes:
            print("  settings already at the baseline")
        if not ns.apply or not changes:
            return 0
        if repo_body:
            run(["api", "-X", "PATCH", f"repos/{name}", "--input", "-"], json.dumps(repo_body))
        if not alerts:
            run(["api", "-X", "PUT", f"repos/{name}/vulnerability-alerts"])
        if rs_body is not None:
            path = f"repos/{name}/rulesets" + (f"/{found['id']}" if found else "")
            run(["api", "-X", "PUT" if found else "POST", path, "--input", "-"], json.dumps(rs_body))
    except SettingsError as exc:
        print(f"ctd-repo-settings: {exc}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as exc:
        print(f"ctd-repo-settings: gh {' '.join(exc.cmd)} failed: {(exc.stderr or '').strip()}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"ctd-repo-settings: unexpected gh output: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
