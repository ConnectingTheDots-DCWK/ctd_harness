"""ctd-pre-push: a git pre-push runner driven by the repository's tool/pre_push.json.

Schema (an ordered list; steps run in order, each at most once, stopping at the first failure):

  {"steps": [
    {"name": "web build", "paths": ["web/**", "package.json"], "run": ["pnpm", "build"]},
    {"name": "docs links", "run": ["python3", "tool/check_links.py"]}
  ]}

  name   label printed when the step runs or fails
  paths  globs (hooks/lib/globmatch.py: ** crosses '/', * does not); the step runs when a
         pushed file matches one. Omitted or empty: the step always runs.
  run    argv list, run from the repository root without a shell

Changed files come from the pre-push stdin (local ref, local sha, remote ref, remote sha), one
line per ref. A new branch is compared with the merge-base with the remote's default branch;
when no base can be found, or with --all, every step runs. Under pre-commit (which feeds
stdin itself) PRE_COMMIT_FROM_REF and PRE_COMMIT_TO_REF are used instead.

  ctd-pre-push [--all] [--dry-run] [--config FILE] [remote] [url]

Exit 0 all steps passed, 1 a step failed, 2 bad config or git failure.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from globmatch import matches_any

ZERO = "0" * 40
DEFAULT_CONFIG = "tool/pre_push.json"


class ConfigError(Exception):
    pass


def load_steps(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    steps = data.get("steps") if isinstance(data, dict) else None
    if not isinstance(steps, list):
        raise ConfigError(f'{path}: expected {{"steps": [...]}}')
    for i, step in enumerate(steps):
        where = f"{path}: steps[{i}]"
        if not isinstance(step, dict):
            raise ConfigError(f"{where} is not an object")
        run = step.get("run")
        if not (isinstance(run, list) and run and all(isinstance(a, str) for a in run)):
            raise ConfigError(f'{where}: "run" must be a non-empty list of strings')
        if not isinstance(step.get("name"), str) or not step["name"]:
            raise ConfigError(f'{where}: "name" must be a non-empty string')
        paths = step.get("paths", [])
        if not (isinstance(paths, list) and all(isinstance(p, str) for p in paths)):
            raise ConfigError(f'{where}: "paths" must be a list of globs')
    return steps


def select_steps(steps: list[dict], changed: set[str] | None) -> list[dict]:
    """Steps to run; changed None means everything."""
    return [s for s in steps
            if changed is None or not s.get("paths") or any(matches_any(f, s["paths"]) for f in changed)]


def git_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE")}


def git(args: list[str], root: Path) -> str | None:
    """Stdout of a git command, or None if it fails."""
    done = subprocess.run(["git", *args], cwd=root, env=git_env(), capture_output=True, text=True,
                          encoding="utf-8", timeout=120)
    return done.stdout if done.returncode == 0 else None


def has_commit(root: Path, sha: str) -> bool:
    return git(["cat-file", "-e", f"{sha}^{{commit}}"], root) is not None


def default_base(root: Path, remote: str) -> str | None:
    head = git(["symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD"], root)
    candidates = ([head.strip()] if head else []) + [f"{remote}/main", f"{remote}/master"]
    return next((c for c in candidates if git(["rev-parse", "--verify", "-q", c], root)), None)


def changed_between(root: Path, base: str, tip: str) -> set[str] | None:
    out = git(["diff", "--name-only", base, tip], root)
    return None if out is None else {line for line in out.splitlines() if line}


def changed_from_pushes(root: Path, lines: list[str], remote: str) -> set[str] | None:
    """Files carried by the pushed refs; None when any ref cannot be scoped (run everything)."""
    changed: set[str] = set()
    for line in lines:
        parts = line.split()
        if len(parts) != 4:
            continue
        _lref, local_sha, _rref, remote_sha = parts
        if local_sha == ZERO:  # deleting a branch carries no files
            continue
        if remote_sha != ZERO and has_commit(root, remote_sha):
            base = remote_sha
        else:  # new branch, or a remote commit we do not have
            default = default_base(root, remote)
            base = git(["merge-base", default, local_sha], root) if default else None
            base = base.strip() if base else None
        files = changed_between(root, base, local_sha) if base else None
        if files is None:
            return None
        changed |= files
    return changed


def determine_changed(root: Path, stdin_lines: list[str], remote: str) -> set[str] | None:
    from_ref, to_ref = os.environ.get("PRE_COMMIT_FROM_REF"), os.environ.get("PRE_COMMIT_TO_REF")
    if from_ref and to_ref and has_commit(root, from_ref):
        return changed_between(root, from_ref, to_ref)
    if stdin_lines:
        return changed_from_pushes(root, stdin_lines, remote)
    return None


def run_steps(steps: list[dict], root: Path) -> int:
    for step in steps:
        print(f"pre-push: {step['name']}: {' '.join(step['run'])}", flush=True)
        try:
            code = subprocess.run(step["run"], cwd=root, env=git_env()).returncode
        except OSError as exc:
            print(f"pre-push: step '{step['name']}' could not start: {exc}", file=sys.stderr)
            return 1
        if code != 0:
            print(f"pre-push: step '{step['name']}' failed (exit {code}); later steps did not run.",
                  file=sys.stderr)
            return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ctd-pre-push", description=__doc__.split("\n")[0])
    parser.add_argument("--all", action="store_true", help="run every step")
    parser.add_argument("--dry-run", action="store_true", help="print the steps instead of running")
    parser.add_argument("--config", type=Path, help=f"default: {DEFAULT_CONFIG} in the repo root")
    parser.add_argument("remote", nargs="?", default="origin")
    parser.add_argument("url", nargs="?")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    toplevel = git(["rev-parse", "--show-toplevel"], Path.cwd())
    if toplevel is None:
        print("ctd-pre-push: not inside a git repository", file=sys.stderr)
        return 2
    root = Path(toplevel.strip())
    if args.config is None and not (root / DEFAULT_CONFIG).exists():
        # The base template enables this hook everywhere; a repo with nothing to build
        # or test simply has no table yet.
        print(f"pre-push: no {DEFAULT_CONFIG}; nothing to run.")
        return 0
    try:
        steps = load_steps(args.config or root / DEFAULT_CONFIG)
    except ConfigError as exc:
        print(f"ctd-pre-push: {exc}", file=sys.stderr)
        return 2

    changed: set[str] | None = None
    if not args.all:
        lines = [] if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read().splitlines()
        changed = determine_changed(root, lines, args.remote)
        if changed is not None and not changed:
            print("pre-push: the push carries no changed files; nothing to run.")
            return 0
    chosen = select_steps(steps, changed)
    if args.dry_run:
        for step in chosen:
            print(step["name"])
        return 0
    if not chosen:
        print("pre-push: no step matches the pushed files.")
        return 0
    return run_steps(chosen, root)


if __name__ == "__main__":
    sys.exit(main())
