"""ctd-sync-labels: sync a repository's GitHub labels from a labels.json.

  ctd-sync-labels [--repo owner/name] [--dry-run] [--prune] [labels.json]

labels.json is a list of {name, color, description}, or an object
{"labels": [...], "rename": {"old name": "new name"}}. Labels are not
inherited from the org `.github` repository, so each repo is synced with this.
Nothing is deleted unless --prune is given. Talks to GitHub only through `gh`.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

Gh = Callable[[List[str]], str]
Op = Tuple[str, ...]  # ("create"|"edit"|"rename"|"delete", name, ...)


class LabelsError(Exception):
    pass


def load_labels(path: Path) -> Tuple[List[Dict[str, str]], Dict[str, str]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LabelsError(f"cannot read {path}: {exc}") from exc
    rename: Dict[str, str] = {}
    if isinstance(data, dict):
        rename = data.get("rename", {})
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
        # Rename only when the target is absent, so a half-done run can be repeated.
        if old.lower() in have and new.lower() not in have and old.lower() != new.lower():
            have[new.lower()] = dict(have.pop(old.lower()), name=new)
            ops.append(("rename", old, new))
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
    if op[0] == "rename":
        return f"rename  {op[1]} -> {op[2]}"
    return f"{op[0]:<7}  {op[1]}"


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
    ap.add_argument("labels_json", nargs="?", default=".github/labels.json")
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
        desired, rename = load_labels(Path(ns.labels_json))
        out = run(["label", "list", "--json", "name,color,description", "--limit", "1000", *repo])
        existing = json.loads(out or "[]")
        ops = plan(existing, desired, rename, ns.prune)
        for op in ops:
            print(("would " if ns.dry_run else "") + describe(op))
            if not ns.dry_run:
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
