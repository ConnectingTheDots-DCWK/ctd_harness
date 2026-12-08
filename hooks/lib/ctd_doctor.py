"""ctd-doctor: check this clone against what the repository asks of a contributor.

Prints a checklist ([ok], [missing]) with the command that fixes each miss:
  - every tool pinned in mise.toml is installed at the pinned version
    (`mise ls --json` when mise exists, else `<tool> --version` as a best effort);
  - the git hooks .pre-commit-config.yaml needs are installed (pre-commit, pre-push, commit-msg);
  - .claude/settings.json enables ctd@connectingthedots.

Exit 0 everything present, 1 something missing, 2 not in a git repository.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from ctd_mise_pin import find_mise_toml, tool_pins

PLUGIN = "ctd@connectingthedots"
HOOK_TYPES = {"pre-commit", "pre-push", "commit-msg"}
# Legacy stage names pre-commit still accepts.
STAGE_ALIASES = {"commit": "pre-commit", "push": "pre-push"}
# Hook ids of this harness, whose stage lives in its .pre-commit-hooks.yaml, not the consumer's file.
HARNESS_STAGES = {"ctd-commit-msg": "commit-msg", "ctd-pre-push": "pre-push"}
INSTALL_HOOKS = "pre-commit install --hook-type pre-commit --hook-type pre-push --hook-type commit-msg"

Check = tuple[bool, str, str]  # ok, description, fix


def run(cmd: list[str], cwd: Path | None = None) -> str | None:
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (done.stdout + done.stderr) if done.returncode == 0 else None


def version_matches(pin: str, found: str) -> bool:
    """A pin like '20' or 'temurin-21' accepts '20.11.0' / '21.0.2' by prefix; 'latest' accepts any."""
    pin = pin.removeprefix("v")
    if pin in ("latest", "lts"):
        return True
    found = found.removeprefix("v")
    return found == pin or found.startswith(pin + ".") or pin.split("-")[-1] == found \
        or found.startswith(pin.split("-")[-1] + ".")


def installed_versions(mise_json: str | None) -> dict[str, list[str]]:
    if not mise_json:
        return {}
    try:
        data = json.loads(mise_json)
    except ValueError:
        return {}
    return {tool: [e["version"] for e in entries if e.get("installed")]
            for tool, entries in data.items() if isinstance(entries, list)}


def check_tools(root: Path) -> list[Check]:
    toml = find_mise_toml(root)
    if toml is None:
        return []
    try:
        pins = tool_pins(toml.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [(False, f"{toml.name} is readable ({exc})", "fix the TOML syntax")]
    if not pins:
        return []
    mise = shutil.which("mise")
    if mise is None:
        return [(False, f"mise is installed (needed for {len(pins)} pinned tools)",
                 "https://mise.jdx.dev/getting-started.html")]
    have = installed_versions(run([mise, "ls", "--json"], cwd=toml.parent))
    results: list[Check] = []
    for tool, versions in sorted(pins.items()):
        pin = versions[0] if versions else "latest"
        name = f"{tool} {pin}"
        installed = have.get(tool, [])
        ok = any(version_matches(pin, v) for v in installed)
        if not ok and not installed:  # mise has no record: ask the binary itself, best effort
            out = run([tool.split(":")[-1].split("/")[-1], "--version"])
            ok = bool(out) and any(version_matches(pin, v) for v in re.findall(r"\d+(?:\.\d+)+", out))
        results.append((ok, f"{name} installed", "mise install"))
    return results


def declared_hook_types(config: str) -> set[str]:
    """Hook types the pre-commit config needs installed (a heuristic over the YAML text)."""
    needed: set[str] = set()
    if re.search(r"^\s*-\s+id:", config, re.M):
        needed.add("pre-commit")
    for m in re.finditer(r"^\s*(?:stages|default_install_hook_types)\s*:\s*(.*)$(?P<block>(?:\n\s*-.*)*)",
                         config, re.M):
        text = m.group(1) + m.group("block")
        for word in re.findall(r"[a-z][a-z-]+", text):
            needed.add(STAGE_ALIASES.get(word, word))
    for hook_id, stage in HARNESS_STAGES.items():
        if re.search(rf"^\s*-\s+id:\s*{re.escape(hook_id)}\b", config, re.M):
            needed.add(stage)
    return needed & HOOK_TYPES


def check_hooks(root: Path) -> list[Check]:
    config = root / ".pre-commit-config.yaml"
    if not config.is_file():
        return []
    needed = declared_hook_types(config.read_text(encoding="utf-8"))
    out = run(["git", "rev-parse", "--git-path", "hooks"], cwd=root)
    hooks_dir = (root / out.strip()) if out else None
    results: list[Check] = []
    for hook in sorted(needed):
        path = hooks_dir / hook if hooks_dir else None
        ok = bool(path and path.is_file() and "pre-commit" in path.read_text(encoding="utf-8", errors="replace"))
        results.append((ok, f"git {hook} hook installed", INSTALL_HOOKS))
    return results


def check_claude(root: Path) -> list[Check]:
    fix = "claude plugin install ctd@connectingthedots --scope project"
    path = root / ".claude" / "settings.json"
    try:
        enabled = json.loads(path.read_text(encoding="utf-8")).get("enabledPlugins", {})
        ok = isinstance(enabled, dict) and enabled.get(PLUGIN) is True
    except (OSError, ValueError, AttributeError):
        ok = False
    return [(ok, f".claude/settings.json enables {PLUGIN}", fix)]


def main(argv: list[str] | None = None) -> int:
    if (sys.argv[1:] if argv is None else argv):
        print("usage: ctd-doctor (no arguments; run from inside the clone)", file=sys.stderr)
        return 2
    out = run(["git", "rev-parse", "--show-toplevel"])
    if out is None:
        print("ctd-doctor: not inside a git repository", file=sys.stderr)
        return 2
    root = Path(out.strip())
    checks = check_tools(root) + check_hooks(root) + check_claude(root)
    for ok, text, _fix in checks:
        print(f"  [{'ok' if ok else 'missing'}] {text}")
    fixes = list(dict.fromkeys(fix for ok, _t, fix in checks if not ok))
    if fixes:
        print("\nTo fix:")
        for fix in fixes:
            print(f"  {fix}")
        return 1
    print("\nEverything this repository asks for is here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
