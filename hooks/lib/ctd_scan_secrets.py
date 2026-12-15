"""ctd-scan-secrets: TruffleHog over what is about to be committed, pushed or already in history.

  ctd-scan-secrets --staged            pre-commit: the staged blobs, as they will be committed
  ctd-scan-secrets --since <ref>       pre-push and CI: commits after <ref> up to HEAD
  ctd-scan-secrets --all               the full history of the current checkout

Excludes are regular expressions matched against repo-relative paths (TruffleHog's own
--exclude-paths dialect): the built-in DEFAULT_EXCLUDES plus the lines of the optional
consumer file tool/trufflehog/exclude.txt (blank lines and '#' comments ignored).
The optional consumer file tool/trufflehog/config.yaml is passed as TruffleHog's --config, so
a repository can add detectors for token formats of its own.
Anything after '--' goes to trufflehog unchanged.

Exit 0 clean, 1 secrets found, 2 trufflehog missing or failed to run. A scan is never
skipped: a skipped scan is indistinguishable from a clean one.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Lockfiles hold hashes that look like high-entropy keys.
DEFAULT_EXCLUDES = [
    r"(^|/)mise\.lock$",
    r"(^|/)Cargo\.lock$",
    r"(^|/)package-lock\.json$",
    r"(^|/)pnpm-lock\.yaml$",
    r"(^|/)yarn\.lock$",
    r"(^|/)pubspec\.lock$",
    r"(^|/)poetry\.lock$",
    r"(^|/)uv\.lock$",
]
CONSUMER_EXCLUDES = Path("tool/trufflehog/exclude.txt")
CONSUMER_CONFIG = Path("tool/trufflehog/config.yaml")
INSTALL_HINT = (
    "trufflehog is not installed, so nothing can be scanned for secrets.\n"
    "Install it at the version mise.toml pins: add `aqua:trufflesecurity/trufflehog` under\n"
    "[tools] and run `mise install` (or see https://github.com/trufflesecurity/trufflehog)."
)
FOUND_EXIT = 183  # trufflehog --fail


def load_excludes(root: Path) -> list[str]:
    patterns = list(DEFAULT_EXCLUDES)
    path = root / CONSUMER_EXCLUDES
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                patterns.append(line)
    return patterns


def config_args(root: Path) -> list[str]:
    path = root / CONSUMER_CONFIG
    return [f"--config={path}"] if path.is_file() else []


def tool_env() -> dict[str, str]:
    """Environment for git and trufflehog: PATH widened, GIT_* of a hook run removed.

    Git started from a desktop editor has a minimal PATH, so mise shims go first (the
    mise.toml pin wins over a system copy) and the usual install directories are appended. GIT_DIR and GIT_INDEX_FILE would point tools at the
    wrong repository from a worktree or submodule commit.
    """
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE")}
    home = Path.home()
    data = env.get("MISE_DATA_DIR") or str(Path(env.get("XDG_DATA_HOME") or home / ".local" / "share") / "mise")
    shims = Path(data) / "shims"
    extra = [home / ".local" / "bin", Path("/usr/local/bin"), Path("/opt/homebrew/bin"), home / "go" / "bin"]
    present = [str(d) for d in extra if d.is_dir()]
    first = [str(shims)] if shims.is_dir() else []
    env["PATH"] = os.pathsep.join([*first, env.get("PATH", ""), *present])
    return env


def find_trufflehog(env: dict[str, str]) -> str | None:
    return shutil.which("trufflehog", path=env["PATH"])


def git(args: list[str], root: Path, env: dict[str, str] | None = None) -> bytes:
    # Callers pass the hook's own env for index-reading commands, so GIT_INDEX_FILE holds.
    done = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, timeout=120)
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def repo_root() -> Path:
    out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         timeout=30)
    if out.returncode != 0:
        raise RuntimeError("not inside a git repository")
    return Path(out.stdout.strip())


def write_exclude_file(patterns: list[str], directory: Path) -> Path:
    path = directory / "exclude.txt"
    path.write_text("\n".join(patterns) + "\n", encoding="utf-8")
    return path


def export_staged(root: Path, patterns: list[str], dest: Path) -> int:
    """Write the staged (index) version of each non-excluded file under dest; return the count."""
    raw = git(["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"], root)
    compiled = [re.compile(p) for p in patterns]
    names = [n for n in raw.decode("utf-8", errors="surrogateescape").split("\0")
             if n and not any(c.search(n) for c in compiled)]
    if names:
        done = subprocess.run(
            ["git", "checkout-index", f"--prefix={dest.as_posix()}/", "-z", "--stdin"],
            cwd=root, input="\0".join(names).encode("utf-8", errors="surrogateescape"),
            capture_output=True, timeout=300)
        if done.returncode != 0:
            raise RuntimeError("git checkout-index failed: " + done.stderr.decode(errors="replace"))
    return len(names)


def run_trufflehog(binary: str, args: list[str], root: Path, env: dict[str, str]) -> int:
    # --no-update: a scan otherwise replaces its own binary, drifting from the pin.
    cmd = [binary, *args, "--no-update", "--fail"]
    code = subprocess.run(cmd, cwd=root, env=env).returncode
    if code == 0:
        return 0
    return 1 if code == FOUND_EXIT else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ctd-scan-secrets", description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--staged", action="store_true", help="scan the staged changes")
    mode.add_argument("--since", metavar="REF", help="scan commits after REF")
    mode.add_argument("--all", action="store_true", help="scan the full history")
    args, extra = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    extra = [a for a in extra if a != "--"]

    env = tool_env()
    binary = find_trufflehog(env)
    if binary is None:
        print(INSTALL_HINT, file=sys.stderr)
        return 2
    try:
        root = repo_root()
        patterns = load_excludes(root)
        extra = [*config_args(root), *extra]
        with tempfile.TemporaryDirectory(prefix="ctd-scan-") as tmp:
            tmpdir = Path(tmp)
            exclude = write_exclude_file(patterns, tmpdir)
            if args.staged:
                staged = tmpdir / "staged"
                staged.mkdir()
                if export_staged(root, patterns, staged) == 0:
                    return 0
                scan = ["filesystem", str(staged), *extra]
            elif args.since:
                git(["rev-parse", "--verify", f"{args.since}^{{commit}}"], root)
                scan = ["git", "file://.", "--since-commit", args.since, "--branch", "HEAD",
                        f"--exclude-paths={exclude}", *extra]
            else:
                scan = ["git", "file://.", f"--exclude-paths={exclude}", *extra]
            code = run_trufflehog(binary, scan, root, env)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"ctd-scan-secrets: {exc}", file=sys.stderr)
        return 2
    if code == 1:
        print("ctd-scan-secrets: secrets found. Remove them and rotate anything real; if a\n"
              "finding is a false positive, add its path as a regex to tool/trufflehog/exclude.txt.",
              file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
