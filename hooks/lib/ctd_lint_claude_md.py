"""ctd-lint-claude-md [files...]: check CLAUDE.md files against rules/claude-md.md.

Kinds (the rule names them but does not say how to tell them apart, so this tool decides):
  root     the CLAUDE.md in the repository root              <= 100 lines, 5 KB
  package  a CLAUDE.md in a directory holding a manifest     <= 80 lines, 4 KB
           (pubspec.yaml, Cargo.toml, package.json, pyproject.toml, *.csproj)
  module   any other CLAUDE.md                               <= 150 lines, 8 KB
A first-lines comment `<!-- ctd-kind: module -->` (or root, package) overrides the guess.

Paths that leave the repository (`../site/x.ts` from the root, as in a submodule) are not
checked. Paths into another repository are declared with a comment listing their prefixes:
`<!-- ctd-external-paths: apps/ packages/ -->`; tokens starting with one are not checked.
Paths git ignores (`.cache/models/`, `out/`) exist only after a step and are not checked.

Also checked (fenced code is ignored): relative markdown links and path-like backticked
tokens resolve; `@path` imports resolve from the importing file's directory (Claude Code's
import syntax; only a path starting `./` or `../`, or one ending `.md`, is taken for one, so
`@types/node` is not); "as of <date>" and "wave N" history narration; bare `#123` issue
references; emoji; paragraphs over 100 words (the rule says about 80).

Output `file:line: message`; exit 1 when anything is reported, 2 on usage errors.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from conventions import contains_emoji

CAPS = {"root": (100, 5120), "module": (150, 8192), "package": (80, 4096)}
SKIP_DIRS = {".git", "node_modules", "build", "dist", "target", ".dart_tool", "__pycache__",
             ".venv", "venv", ".next", "coverage"}
MANIFESTS = ("pubspec.yaml", "Cargo.toml", "package.json", "pyproject.toml")
MAX_PARAGRAPH_WORDS = 100

_KIND_OVERRIDE = re.compile(r"<!--\s*ctd-kind:\s*(root|module|package)\s*-->")
_EXTERNAL = re.compile(r"<!--\s*ctd-external-paths:\s*(.*?)\s*-->")
_LINK = re.compile(r"(?<!\!)\[[^\]\n]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_TICK = re.compile(r"`([^`\n]+)`")
_IMPORT = re.compile(r"(?:^|(?<=\s))@((?:\.{1,2}/)+[\w.@/-]+|[\w.-]+(?:/[\w.-]+)*\.md)(?=[\s,;:)]|$)")
_PATH = re.compile(r"^(?:\.{1,2}/)?[\w.@-]+(?:/[\w.@-]+)*(?:/|\.[A-Za-z]\w*)$")
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_HISTORY = [
    (re.compile(r"\bas of\s+(?:\d{4}|\d{1,2}[/.-]\d|v?\d+\.\d+|" + _MONTH + r"\b|today|now|writing)", re.I),
     "'as of <date>' is a perishable fact; link the authority or use 'verified on <date>; re-check when <trigger>'"),
    (re.compile(r"\b(?:wave|phase|sprint)\s+\d+\b", re.I), "history narration ('wave N'); belongs in an ADR or the changelog"),
    (re.compile(r"\b(?:currently|now)\s+(?:at|on)\s+v?\d+\.\d+", re.I), "version number in prose rots; link the manifest"),
    (re.compile(r"\b(?:was|were)\s+(?:renamed|moved|migrated)\b|\bused to be\b", re.I),
     "history narration; delete it or move it to an ADR or the changelog"),
]
_BARE_ISSUE = re.compile(r"(?<![\w/&#])#\d+\b")


def repo_root(start: Path) -> Path:
    for d in (start, *start.parents):
        if (d / ".git").exists():
            return d
    return start


def kind_of(path: Path, root: Path, text: str) -> str:
    m = _KIND_OVERRIDE.search("\n".join(text.splitlines()[:5]))
    if m:
        return m.group(1)
    if path.parent == root:
        return "root"
    d = path.parent
    if any((d / m).exists() for m in MANIFESTS) or any(d.glob("*.csproj")):
        return "package"
    return "module"


def find_all(root: Path) -> list[Path]:
    # Tracked and untracked-but-not-ignored files: a module named build/ is still linted, an
    # ignored build/ output is not. Without git, fall back to walking with SKIP_DIRS.
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "--",
                              "CLAUDE.md", "**/CLAUDE.md"], capture_output=True, text=True,
                             encoding="utf-8", check=True).stdout
        return sorted({root / f for f in out.splitlines() if (root / f).exists()})
    except (OSError, subprocess.CalledProcessError):
        pass
    found = []
    for p in sorted(root.rglob("CLAUDE.md")):
        if not SKIP_DIRS.intersection(p.relative_to(root).parts[:-1]):
            found.append(p)
    return found


def _resolve(target: str, base: Path, root: Path) -> bool:
    target = target.split("#", 1)[0].split("?", 1)[0]
    if not target:
        return True
    cands = [root / target[1:]] if target.startswith("/") else [base / target, root / target]
    return any(c.exists() for c in cands)


def _external(target: str, base: Path, root: Path, prefixes: tuple[str, ...]) -> bool:
    """True when the path points outside this repository, so it cannot be checked here."""
    if prefixes and target.removeprefix("./").startswith(prefixes):
        return True
    if target.startswith("/") or ".." not in target.split("/"):
        return False
    resolved = (base / target.split("#", 1)[0]).resolve()
    try:
        resolved.relative_to(root.resolve())
        return False
    except ValueError:
        return True


def _ignored(target: str, root: Path) -> bool:
    """True for a path git ignores (a download cache, build output): it exists only after a step."""
    try:
        return subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--no-index", target.removeprefix("./")],
                              capture_output=True).returncode == 0
    except OSError:
        return False


_TRACKED: dict[Path, list[str]] = {}


def _tail_exists(target: str, root: Path) -> bool:
    if root not in _TRACKED:
        try:
            out = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True,
                                 encoding="utf-8", check=True).stdout
            _TRACKED[root] = [("/" + f) for f in out.splitlines()]
        except (OSError, subprocess.CalledProcessError):
            _TRACKED[root] = [("/" + p.relative_to(root).as_posix()) for p in root.rglob("*")
                              if ".git" not in p.parts]
    tail = "/" + target.strip("./").rstrip("/")
    return any(f.endswith(tail) or ("/" + f.strip("/") + "/").find(tail + "/") >= 0 for f in _TRACKED[root])


def lint(path: Path, root: Path) -> list[tuple[int, str]]:
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    out: list[tuple[int, str]] = []
    kind = kind_of(path, root, text)
    max_lines, max_bytes = CAPS[kind]
    if len(lines) > max_lines:
        out.append((max_lines + 1, f"{kind} CLAUDE.md has {len(lines)} lines, cap is {max_lines}; shard or cut"))
    if len(data) > max_bytes:
        out.append((1, f"{kind} CLAUDE.md is {len(data)} bytes, cap is about {max_bytes}; shard or cut"))

    prefixes = tuple(p for m in _EXTERNAL.finditer(text) for p in m.group(1).split())
    in_fence, para, para_start = False, [], 0

    def flush(end: int) -> None:
        words = sum(len(x.split()) for x in para)
        if words > MAX_PARAGRAPH_WORDS and not re.match(r"\s*(?:[|\-*#>]|\d+[.)]\s)", para[0]):
            out.append((para_start, f"paragraph has {words} words, the rule allows about 80"))
        para.clear()

    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            flush(n)
            continue
        if in_fence:
            continue
        if line.strip():
            if not para:
                para_start = n
            para.append(line)
        else:
            flush(n)
        base = path.parent
        for m in _LINK.finditer(line):
            t = m.group(1)
            if (not re.match(r"^(?:[a-z][a-z0-9+.-]*:|#)", t, re.I) and not _resolve(t, base, root)
                    and not _external(t, base, root, prefixes)):
                out.append((n, f"link target does not exist: {t}"))
        for m in _TICK.finditer(line):
            t = m.group(1)
            # A backticked token is only taken for a path when it has a directory part, and it
            # resolves if it is relative to the file or the root, or is the tail of a tracked path
            # (`src/x.dart` written inside lib/). Bare names and dotted identifiers are too often code.
            if ("/" in t.rstrip("/") and _PATH.match(t) and not _resolve(t, base, root)
                    and not _external(t, base, root, prefixes) and not _tail_exists(t, root)
                    and not _ignored(t, root)):
                out.append((n, f"path does not exist: {t}"))
        prose = _TICK.sub("", line)
        for m in _IMPORT.finditer(prose):
            t = m.group(1)
            if not (base / t).exists() and not _external(t, base, root, prefixes):
                out.append((n, f"import target does not exist: @{t}"))
        for rx, msg in _HISTORY:
            if rx.search(prose):
                out.append((n, msg))
        if _BARE_ISSUE.search(prose):
            out.append((n, "bare issue number is ambiguous; write org/repo#123"))
        if contains_emoji(line):
            out.append((n, "emoji in an agent document"))
    flush(len(lines))
    return sorted(out)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if any(a in ("-h", "--help") for a in argv):
        print(__doc__)
        return 0
    cwd = Path.cwd()
    root = repo_root(cwd)
    files = [Path(a).resolve() for a in argv] if argv else find_all(root)
    missing = [str(f) for f in files if not f.is_file()]
    if missing:
        print("ctd-lint-claude-md: no such file: " + ", ".join(missing), file=sys.stderr)
        return 2
    failed = False
    for f in files:
        froot = repo_root(f.parent) if argv else root
        try:
            shown = f.relative_to(cwd)
        except ValueError:
            shown = f
        for line, msg in lint(f, froot):
            print(f"{shown.as_posix()}:{line}: {msg}")
            failed = True
    return 1 if failed else 0
