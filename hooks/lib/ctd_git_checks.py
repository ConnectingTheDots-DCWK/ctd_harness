"""Git hook entry points for the commit and branch conventions (see conventions.py)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import conventions


def main_commit_msg(argv: list[str] | None = None) -> int:
    """commit-msg hook: ctd-check-commit-msg <message-file>. Exit 1 with the reason on a bad subject."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: ctd-check-commit-msg <commit-message-file>", file=sys.stderr)
        return 2
    reason = conventions.check_commit_message(Path(argv[0]).read_text(encoding="utf-8", errors="replace"))
    if reason:
        print(f"commit message rejected: {reason}", file=sys.stderr)
        return 1
    return 0


def main_branch(argv: list[str] | None = None) -> int:
    """ctd-check-branch [name]: check a branch name (default: the current branch). Exit 1 with the reason."""
    argv = sys.argv[1:] if argv is None else argv
    name = argv[0] if argv else subprocess.run(
        ["git", "branch", "--show-current"], capture_output=True, text=True, check=True).stdout.strip()
    if not name:
        return 0  # detached HEAD
    reason = conventions.check_branch(name)
    if reason:
        print(f"branch '{name}' rejected: {reason}", file=sys.stderr)
        return 1
    return 0
