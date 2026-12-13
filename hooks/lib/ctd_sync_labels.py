"""ctd-sync-labels: sync a repository's GitHub labels from a labels.json.

  ctd-sync-labels [--repo owner/name] [--dry-run] [--prune] [labels.json]

labels.json is a list of {name, color, description}, or an object
{"labels": [...], "rename": {"old name": "new name"}}. Without a path the tool
reads `.github/labels.json`, else the org set (labels.json in the org `.github`
repository). Labels are not inherited, so each repo is synced with this.
A file without its own rename map gets ORG_RENAMES (GitHub's defaults and older
label schemes to the org names). A rename whose target already exists is a
merge: issues and pull requests get the target label, then the old one is
deleted. Nothing else is deleted unless --prune is given. Talks to GitHub only
through `gh`.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote
from typing import Callable, Dict, List, Optional, Tuple

Gh = Callable[[List[str]], str]
Op = Tuple[str, ...]  # ("create"|"edit"|"rename"|"merge"|"delete", name, ...)
ORG = "ConnectingTheDots-DCWK"
# Old name -> org name; compared case-insensitively, applied only when the old label exists.
ORG_RENAMES = {
    "bug": "type: bug", "enhancement": "type: enhancement", "documentation": "type: docs",
    "question": "type: question", "duplicate": "status: duplicate", "wontfix": "status: refused",
    "Priority: Critical": "P1", "Priority: High": "P2", "Priority: Medium": "P3", "Priority: Low": "P4",
    "Type: Development": "type: feature", "Type: Maintenance": "type: chore",
}


class LabelsError(Exception):
    pass


def load_labels(path: Path, text: Optional[str] = None) -> Tuple[List[Dict[str, str]], Dict[str, str]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8") if text is None else text)
    except (OSError, ValueError) as exc:
        raise LabelsError(f"cannot read {path}: {exc}") from exc
    rename: Dict[str, str] = dict(ORG_RENAMES)
    if isinstance(data, dict):
        rename = data.get("rename", rename)
        data = data.get("labels", [])
    if not isinstance(data, list) or not isinstance(rename, dict):
        raise LabelsError(f"{path}: expected a list of labels or {{labels, rename}}")
    labels = []
    for i, item in enumerate(data):
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"]:
            raise LabelsError(f"{path}: entry {i} has no name")
        labels.append({
            "name": item["name"],
            "color": str(item.get("color", "")).lstrip("#").lower(),
            "description": str(item.get("description", "")),
        })
    names = [label["name"].lower() for label in labels]
    if len(names) != len(set(names)):
        raise LabelsError(f"{path}: duplicate label names (GitHub compares case-insensitively)")
    return labels, {str(k): str(v) for k, v in rename.items()}


def plan(existing: List[Dict[str, str]], desired: List[Dict[str, str]],
         rename: Dict[str, str], prune: bool = False) -> List[Op]:
    """Operations that bring `existing` to `desired`; pure, so tests need no gh."""
    have = {e["name"].lower(): e for e in existing}
    want = {d["name"].lower(): d for d in desired}
    ops: List[Op] = []
    for old, new in rename.items():
        cur = have.get(old.lower())
        if cur is None or old.lower() == new.lower() or old.lower() in want:
            continue  # absent, case-only (an edit does it), or a label the file keeps
        if new.lower() in have:
            # Target exists: move the items over, then drop the old label (repeatable: it is gone after).
            ops.append(("merge", cur["name"], have[new.lower()]["name"]))
            have.pop(old.lower())
        else:
            have[new.lower()] = dict(have.pop(old.lower()), name=new)
            ops.append(("rename", cur["name"], new))
    for d in desired:
        cur = have.get(d["name"].lower())
        if cur is None:
            ops.append(("create", d["name"], d["color"], d["description"]))
        elif (cur["name"] != d["name"] or cur.get("color", "").lower() != d["color"]
              or cur.get("description", "") != d["description"]):
            ops.append(("edit", cur["name"], d["name"], d["color"], d["description"]))
    if prune:
        for key, cur in have.items():
            if key not in want:
                ops.append(("delete", cur["name"]))
    return ops


def gh_args(op: Op) -> List[str]:
    kind = op[0]
    if kind == "create":
        return ["label", "create", op[1], "--color", op[2], "--description", op[3]]
    if kind == "edit":
        return ["label", "edit", op[1], "--name", op[2], "--color", op[3], "--description", op[4]]
    if kind == "rename":
        return ["label", "edit", op[1], "--name", op[2]]
    return ["label", "delete", op[1], "--yes"]


def describe(op: Op) -> str:
    if op[0] in ("rename", "merge"):
        return f"{op[0]:<7}  {op[1]} -> {op[2]}"
    return f"{op[0]:<7}  {op[1]}"


def merge(run: Gh, op: Op, repo: Optional[str]) -> None:
    """Give every issue and pull request labelled op[1] the label op[2], then delete op[1]."""
    target = repo or "{owner}/{repo}"  # gh api fills these from the current repository
    out = run(["api", "--paginate", f"repos/{target}/issues?state=all&per_page=100&labels={quote(op[1], safe='')}",
               "-q", ".[].number"])
    for number in out.split():
        run(["api", "-X", "POST", f"repos/{target}/issues/{number}/labels", "-f", f"labels[]={op[2]}"])
    run(["label", "delete", op[1], "--yes", *(["--repo", repo] if repo else [])])


def org_labels(run: Gh) -> str:
    return run(["api", "-H", "Accept: application/vnd.github.raw", f"repos/{ORG}/.github/contents/labels.json"])


def real_gh(args: List[str]) -> str:
    exe = shutil.which("gh")
    if exe is None:
        raise LabelsError("the gh CLI is not on PATH; install it from https://cli.github.com and run `gh auth login`")
    proc = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, args, proc.stdout, proc.stderr)
    return proc.stdout


def main(argv: Optional[List[str]] = None, gh: Optional[Gh] = None) -> int:
    ap = argparse.ArgumentParser(prog="ctd-sync-labels", description=__doc__.split("\n\n")[0])
    ap.add_argument("labels_json", nargs="?", help="default: .github/labels.json, else the org set")
    ap.add_argument("--repo", help="owner/name (default: the current repository)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan, change nothing")
    ap.add_argument("--prune", action="store_true", help="also delete labels not in the file")
    try:
        ns = ap.parse_args(argv if argv is not None else sys.argv[1:])
    except SystemExit as exc:
        return 2 if exc.code else 0
    run = gh or real_gh
    repo = ["--repo", ns.repo] if ns.repo else []
    try:
        path = Path(ns.labels_json or ".github/labels.json")
        if ns.labels_json is None and not path.exists():
            path = Path(f"{ORG}/.github/labels.json")
            desired, rename = load_labels(path, org_labels(run))
        else:
            desired, rename = load_labels(path)
        out = run(["label", "list", "--json", "name,color,description", "--limit", "1000", *repo])
        existing = json.loads(out or "[]")
        ops = plan(existing, desired, rename, ns.prune)
        for op in ops:
            print(("would " if ns.dry_run else "") + describe(op))
            if ns.dry_run:
                continue
            if op[0] == "merge":
                merge(run, op, ns.repo)
            else:
                run(gh_args(op) + repo)
    except LabelsError as exc:
        print(f"ctd-sync-labels: {exc}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as exc:
        print(f"ctd-sync-labels: gh {' '.join(exc.cmd)} failed: {(exc.stderr or '').strip()}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"ctd-sync-labels: unexpected gh output: {exc}", file=sys.stderr)
        return 1
    if not ops:
        print("labels already in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main())
