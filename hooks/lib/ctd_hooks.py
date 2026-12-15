#!/usr/bin/env python3
"""Claude Code hooks of the ctd plugin.

  session-start   adds context/core.md (always-on conventions) and what depends on this
                  repository (context/ecosystem.json); on compact or clear,
                  forgets which path-scoped rules were sent so they load again
  post-tool-use   after Read/Edit/Write of a file, adds every rules/*.md whose globs
                  (rules/index.json) match it, once per session; registered once per slot
                  (post-tool-use <slot>) so several large rules fit under the per-output cap
  pre-tool-use    denies Bash git commands that break the git conventions: commit
                  subject format, branch names, staging a .env file; and `rm -r` of a
                  Dart package's build/ or .dart_tool/

The hooks act only in ConnectingTheDots repositories (see is_active), because org
managed settings enable the plugin in every session of every org member.
Reads the hook event as JSON on stdin; standard library only; Python 3.9+.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conventions  # noqa: E402
import ctd_ecosystem  # noqa: E402
import globmatch  # noqa: E402

PLUGIN_ROOT = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parents[2])
ORG = "ConnectingTheDots-DCWK"
PLUGIN_ID = "ctd@connectingthedots"
MAX_CONTEXT = 9500  # Claude Code caps one additionalContext string at 10,000 chars
SESSION_TTL = 7 * 24 * 3600


# ---------------------------------------------------------------- activation

def _git_config(start: Path) -> str:
    """Text of the repository's git config (following worktree .git files), or ''."""
    for d in [start, *start.parents]:
        dot = d / ".git"
        if dot.is_dir():
            cfg = dot / "config"
            return cfg.read_text(encoding="utf-8", errors="replace") if cfg.is_file() else ""
        if dot.is_file():
            m = re.match(r"gitdir:\s*(.+)", dot.read_text(encoding="utf-8", errors="replace").strip())
            if not m:
                return ""
            gitdir = (d / m.group(1)).resolve()
            common = gitdir / "commondir"
            if common.is_file():
                gitdir = (gitdir / common.read_text(encoding="utf-8").strip()).resolve()
            cfg = gitdir / "config"
            return cfg.read_text(encoding="utf-8", errors="replace") if cfg.is_file() else ""
    return ""


def is_active(project: Path) -> bool:
    if os.environ.get("CTD_FORCE") == "1":
        return True
    if os.environ.get("CTD_DISABLE") == "1":
        return False
    if re.search(rf"github\.com[:/]{ORG}/", _git_config(project), re.IGNORECASE):
        return True
    settings = project / ".claude" / "settings.json"
    try:
        return PLUGIN_ID in settings.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def repo_name(project: Path) -> str | None:
    """The repository's name on GitHub, from its `origin` (a fork keeps the name)."""
    section = re.search(r'^\[remote "origin"\]([^\[]*)', _git_config(project), re.M)
    url = re.search(r"^\s*url\s*=\s*(\S+)", section.group(1), re.M) if section else None
    name = re.search(r"github\.com[:/][^/]+/([^/]+?)(?:\.git)?/?$", url.group(1), re.I) if url else None
    return name.group(1) if name else None


# ---------------------------------------------------------------- session state

def _data_dir() -> Path:
    base = os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.join(tempfile.gettempdir(), "ctd-plugin")
    return Path(base) / "sessions"


def _session_dir(session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id or "unknown")
    return _data_dir() / safe


def _reset_session(session_id: str) -> None:
    shutil.rmtree(_session_dir(session_id), ignore_errors=True)


def _prune_old_sessions() -> None:
    root = _data_dir()
    if not root.is_dir():
        return
    cutoff = time.time() - SESSION_TTL
    for d in root.iterdir():
        try:
            if d.is_dir() and d.stat().st_mtime < cutoff:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


# ---------------------------------------------------------------- output

def _emit_context(event: str, text: str) -> None:
    json.dump({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}, sys.stdout)


def _deny(reason: str) -> None:
    json.dump({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": f"ConnectingTheDots git conventions (ctd plugin): {reason}.",
    }}, sys.stdout)


def _project(event: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd())


# ---------------------------------------------------------------- session-start

def _repo_block(project: Path) -> str | None:
    """This repository's part of the ecosystem map; a broken map never costs the core text."""
    name = repo_name(project)
    if not name:
        return None
    try:
        return ctd_ecosystem.repo_block(ctd_ecosystem.load(PLUGIN_ROOT / "context" / "ecosystem.json"), name)
    except ctd_ecosystem.EcosystemError as exc:
        print(f"ctd hook session-start: {exc}", file=sys.stderr)
        return None


def session_start(event: dict) -> None:
    source = event.get("source", "startup")
    if source in ("compact", "clear"):
        _reset_session(event.get("session_id", ""))
    elif source == "startup":
        _prune_old_sessions()
    if not is_active(_project(event)):
        return
    core = PLUGIN_ROOT / "context" / "core.md"
    if core.is_file():
        text = core.read_text(encoding="utf-8").rstrip()
        block = _repo_block(_project(event))
        if block:
            text += f"\n\n{block}"
        _emit_context("SessionStart", text[:MAX_CONTEXT])


# ---------------------------------------------------------------- post-tool-use

def load_index() -> list[dict]:
    try:
        return json.loads((PLUGIN_ROOT / "rules" / "index.json").read_text(encoding="utf-8"))["rules"]
    except (OSError, ValueError, KeyError):
        return []


def rel_path(file_path: str, project: Path) -> str:
    p = Path(file_path)
    if not p.is_absolute():
        p = project / p
    try:
        return p.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def _when_holds(when: dict | None, path: str, project: Path) -> bool:
    """A rule's optional `when`: the nearest `nearest` file above the path contains `contains`."""
    if not when:
        return True
    p = Path(path) if Path(path).is_absolute() else project / path
    root = project.resolve()
    for d in p.resolve().parents:
        candidate = d / when["nearest"]
        if candidate.is_file():
            try:
                return when["contains"] in candidate.read_text(encoding="utf-8", errors="replace")
            except OSError:
                return False
        if d == root:
            break
    return False


def rules_for(path: str, index: list[dict], project: Path) -> list[dict]:
    return [r for r in index
            if globmatch.matches_any(path, r.get("globs", [])) and _when_holds(r.get("when"), path, project)]


RULE_SLOTS = 3  # hooks.json registers post-tool-use once per slot; each output has its own size cap


def post_tool_use(event: dict, slot: int = 0) -> None:
    project = _project(event)
    if not is_active(project):
        return
    tool_input = event.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not file_path:
        return
    path = rel_path(file_path, project)
    sdir = _session_dir(event.get("session_id", ""))
    parts, used = [], 0
    for i, rule in enumerate(rules_for(path, load_index(), project)):
        if i % RULE_SLOTS != slot:
            continue  # another slot owns it
        marker = sdir / f"{rule['id']}.sent"
        if marker.exists():
            continue
        try:
            body = (PLUGIN_ROOT / "rules" / rule["file"]).read_text(encoding="utf-8").strip()
        except OSError:
            continue
        block = (f"[ctd:{rule['id']}] ConnectingTheDots conventions for {', '.join(rule['globs'])} "
                 f"(they apply to {path} and every matching file for the rest of this session):\n\n{body}")
        if used + len(block) > MAX_CONTEXT:
            continue  # stays unsent; the next matching file brings it
        parts.append(block)
        used += len(block) + 2
        sdir.mkdir(parents=True, exist_ok=True)
        marker.touch()
    if parts:
        _emit_context("PostToolUse", "\n\n".join(parts))


# ---------------------------------------------------------------- pre-tool-use (git guard)

_GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
_SEPARATORS = {"&&", "||", ";", "|", "&", ";;", "(", ")", "|&"}
_HEREDOC = re.compile(r"^\$\(\s*cat\s+<<-?\s*['\"]?(\w+)['\"]?\s*\n(.*?)\n\s*\1\s*\)\s*$", re.S)


def _top_level_newlines_to_semicolons(cmd: str) -> str:
    out, quote, i = [], None, 0
    while i < len(cmd):
        c = cmd[i]
        if c == "\\" and quote != "'" and i + 1 < len(cmd):
            out.append(cmd[i:i + 2])
            i += 2
            continue
        if quote:
            if c == quote:
                quote = None
        elif c in "'\"":
            quote = c
        elif c == "\n":
            c = " ; "
        out.append(c)
        i += 1
    return "".join(out)


def simple_commands(cmd: str) -> list[list[str]]:
    """The simple commands of a shell command line as argv lists, leading VAR=value removed."""
    try:
        lex = shlex.shlex(_top_level_newlines_to_semicolons(cmd), posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        return []
    segments, cur = [], []
    for t in tokens:
        if t in _SEPARATORS:
            segments.append(cur)
            cur = []
        else:
            cur.append(t)
    segments.append(cur)
    out = []
    for seg in segments:
        while seg and re.match(r"^\w+=", seg[0]):
            seg = seg[1:]
        if seg:
            out.append(seg)
    return out


def git_invocations(cmd: str) -> list[list[str]]:
    """Each `git <subcommand> args...` in a shell command, global options removed."""
    found = []
    for seg in simple_commands(cmd):
        if os.path.basename(seg[0]) != "git":
            continue
        args, i = seg[1:], 0
        while i < len(args) and args[i].startswith("-"):
            i += 2 if args[i] in _GIT_VALUE_OPTS else 1
        if i < len(args):
            found.append(args[i:])
    return found


def _commit_message(args: list[str], cwd: Path) -> str | None:
    i = 1
    while i < len(args):
        a = args[i]
        if a in ("-m", "--message") and i + 1 < len(args):
            return args[i + 1]
        if a.startswith("--message="):
            return a.split("=", 1)[1]
        if a.startswith("-m") and len(a) > 2:
            return a[2:]
        if re.match(r"^-[a-zA-Z]*m$", a) and i + 1 < len(args):  # clustered, e.g. -am "msg"
            return args[i + 1]
        if a in ("-F", "--file") and i + 1 < len(args) and args[i + 1] != "-":
            try:
                return (cwd / args[i + 1]).read_text(encoding="utf-8")
            except OSError:
                return None
        i += 1
    return None


def _branch_created(args: list[str]) -> str | None:
    sub, rest = args[0], args[1:]
    if sub == "checkout":
        for i, a in enumerate(rest):
            if a in ("-b", "-B") and i + 1 < len(rest):
                return rest[i + 1]
    elif sub == "switch":
        for i, a in enumerate(rest):
            if a in ("-c", "-C", "--create", "--force-create") and i + 1 < len(rest):
                return rest[i + 1]
    elif sub == "worktree" and rest[:1] == ["add"]:
        for i, a in enumerate(rest):
            if a in ("-b", "-B") and i + 1 < len(rest):
                return rest[i + 1]
    elif sub == "branch":
        names = [a for a in rest if not a.startswith("-")]
        flags = [a for a in rest if a.startswith("-")]
        if any(f in ("-d", "-D", "--delete", "-l", "--list", "-a", "-r", "--show-current",
                     "--contains", "--merged", "--no-merged", "-u", "--set-upstream-to",
                     "--unset-upstream", "--edit-description", "-c", "-C", "--copy") for f in flags):
            return None
        if any(f in ("-m", "-M", "--move") for f in flags):
            return names[-1] if len(names) >= 1 else None  # rename: the new name is last
        return names[0] if names else None
    return None


_ENV_FILE = re.compile(r"(^|/)\.env(\.[^/]+)?$")
_ENV_OK = re.compile(r"\.(example|sample|template|dist)$")


def check_bash(cmd: str, cwd: Path) -> str | None:
    for args in git_invocations(cmd):
        sub = args[0]
        if sub == "commit":
            msg = _commit_message(args, cwd)
            if msg is not None:
                m = _HEREDOC.match(msg.strip())
                if m:
                    msg = m.group(2)
                if "$(" not in msg and "`" not in msg:
                    reason = conventions.check_commit_message(msg)
                    if reason:
                        return reason
        branch = _branch_created(args)
        if branch:
            reason = conventions.check_branch(branch)
            if reason:
                return f"'{branch}': {reason}"
        if sub == "add":
            for a in args[1:]:
                if _ENV_FILE.search(a) and not _ENV_OK.search(a):
                    return f"'{a}' looks like an environment file with secrets; never commit it (commit a .env.example instead)"
    return None


_PROTECTED_BUILD_DIRS = {"build", ".dart_tool"}


def check_rm(cmd: str, cwd: Path) -> str | None:
    """Deleting a Dart package's build/ or .dart_tool/ by hand leaves stale native-assets
    build stamps behind, after which hook builds are silently skipped; `flutter clean` doesn't."""
    for seg in simple_commands(cmd):
        if seg[0] == "cd" and len(seg) == 2:  # follow `cd dir && rm ...`
            cwd = cwd / seg[1]
            continue
        if os.path.basename(seg[0]) != "rm" or not any(
                a.startswith("-") and not a.startswith("--") and "r" in a.lower() or a == "--recursive"
                for a in seg[1:]):
            continue
        for a in seg[1:]:
            if a.startswith("-"):
                continue
            target = (cwd / a.rstrip("/\\")).resolve()
            if target.name in _PROTECTED_BUILD_DIRS and (target.parent / "pubspec.yaml").is_file():
                return (f"don't delete {a} of a Dart package by hand: it leaves stale build stamps that make "
                        "native-assets builds skip; run `fvm flutter clean` (or `dart run` a clean script) instead")
    return None


def pre_tool_use(event: dict) -> None:
    project = _project(event)
    if not is_active(project):
        return
    cmd = (event.get("tool_input") or {}).get("command") or ""
    cwd = Path(event.get("cwd") or project)
    reason = check_rm(cmd, cwd) if "rm" in cmd else None
    if not reason and "git" in cmd:
        reason = check_bash(cmd, cwd)
    if reason:
        _deny(reason)


# ---------------------------------------------------------------- main

HANDLERS = {"session-start": session_start, "post-tool-use": post_tool_use, "pre-tool-use": pre_tool_use}


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3) or argv[1] not in HANDLERS:
        print(f"usage: ctd_hooks.py {{{'|'.join(HANDLERS)}}} [slot] < event.json", file=sys.stderr)
        return 2
    try:
        event = json.load(sys.stdin)
    except ValueError:
        event = {}
    try:
        if argv[1] == "post-tool-use":
            post_tool_use(event, int(argv[2]) if len(argv) == 3 else 0)
        else:
            HANDLERS[argv[1]](event)
    except Exception as exc:  # a broken hook must never block the session
        print(f"ctd hook {argv[1]} failed: {exc!r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
