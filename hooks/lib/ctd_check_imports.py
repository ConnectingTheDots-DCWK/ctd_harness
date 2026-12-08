"""ctd-check-imports [--config FILE] [--root DIR] [files...]: config-driven import boundaries.

Rules file (YAML subset or JSON; default: import-rules.{yaml,yml,json} or tool/import_rules.*):
  rules:
    - name: pure-core-no-io          required, unique
      why: the core runs without a host    required
      layer: core                    optional label for the importer in messages (default: first `files` glob)
      files: ["packages/core/**"]    required, repo-relative globs (globmatch syntax) of importing files
      except_files: [...]            optional globs removed from the scope
      forbid_imports: ["dart:io", "flutter"]   names; matches the import, or a prefix of it at a
                                     "/" or "." boundary ("flutter" matches package:flutter/x.dart,
                                     "os" matches os.path, "node:fs" matches node:fs and fs)
      forbid_regex: "/src/"          regex (or list), searched in the specifier and resolved path
      allow_files: ["a/seam.dart"]   whole files exempt from this rule; globs are rejected

Relative imports are resolved to repo-relative paths (extension kept as written), so a
forbid_imports entry such as "packages/core/src" also matches relative reaches. Package and
alias imports (`package:x/y`, `@/y`, tsconfig paths) are matched by name, not mapped to directories.

Whole-tree mode (no file arguments) also fails a rule whose scope matches no file, so a renamed
directory cannot disable it. Output: `file:line: [rule] <layer> must not import <target> (why)`.
Exit 1 on violations or dead rules, 2 on usage or config errors.
"""
from __future__ import annotations

import json
import posixpath
import re
import sys
from pathlib import Path

from globmatch import matches_any

SKIP_DIRS = {".git", "node_modules", "build", "dist", "target", ".dart_tool", "__pycache__",
             ".venv", "venv", ".next", "coverage"}
LANGS = {".dart": "dart", ".ts": "js", ".tsx": "js", ".mts": "js", ".cts": "js", ".js": "js",
         ".jsx": "js", ".mjs": "js", ".cjs": "js", ".py": "py"}
CONFIG_NAMES = ["import-rules.yaml", "import-rules.yml", "import-rules.json",
                "tool/import_rules.yaml", "tool/import_rules.yml", "tool/import_rules.json"]
KEYS = {"name", "why", "layer", "files", "except_files", "forbid_imports", "forbid_regex", "allow_files"}


class ConfigError(Exception):
    pass


# ---- config -------------------------------------------------------------------------------

def _scalar(s: str):
    s = s.strip()
    if s[:1] in "\"'" and s[-1:] == s[:1] and len(s) >= 2:
        return json.loads(s) if s[0] == '"' else s[1:-1]
    if s.startswith("["):
        return _inline_list(s)
    return {"true": True, "false": False}.get(s, s)


def _inline_list(s: str) -> list:
    inner = s.strip()[1:-1]
    items = re.findall(r"""\s*("(?:[^"\\]|\\.)*"|'[^']*'|[^,]+?)\s*(?:,|$)""", inner)
    return [_scalar(i) for i in items if i.strip()]


def _strip_comment(line: str) -> str:
    q = None
    for i, c in enumerate(line):
        if q:
            q = None if c == q else q
        elif c in "\"'":
            q = c
        elif c == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
    return line


def parse_yaml_subset(text: str) -> dict:
    """Just enough YAML for the rules file: `rules:` then a list of flat mappings."""
    rules: list[dict] = []
    cur: dict | None = None
    key = ""
    rule_indent = -1
    seen_rules = False
    for n, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw).rstrip()
        s = line.strip()
        if not s:
            continue
        indent = len(line) - len(line.lstrip())
        if s == "rules:" and not seen_rules:
            seen_rules = True
        elif not seen_rules:
            raise ConfigError(f"line {n}: expected `rules:`")
        elif s.startswith("- ") and (rule_indent < 0 or indent == rule_indent):
            rule_indent = indent
            cur = {}
            rules.append(cur)
            key = _kv(cur, s[2:], n)
        elif s.startswith("- ") and cur is not None and isinstance(cur.get(key), list):
            cur[key].append(_scalar(s[2:]))
        elif cur is not None and ":" in s:
            key = _kv(cur, s, n)
        else:
            raise ConfigError(f"line {n}: cannot parse {s!r}")
    return {"rules": rules}


def _kv(cur: dict, s: str, n: int) -> str:
    k, sep, v = s.partition(":")
    if not sep:
        raise ConfigError(f"line {n}: expected `key: value`, got {s!r}")
    k = k.strip()
    cur[k] = _scalar(v) if v.strip() else []
    return k


def load_config(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    data = json.loads(text) if path.suffix == ".json" else parse_yaml_subset(text)
    rules = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(rules, list) or not rules:
        raise ConfigError("no rules")
    names = set()
    for r in rules:
        for k in r:
            if k not in KEYS:
                raise ConfigError(f"rule {r.get('name', '?')}: unknown key {k!r}")
        for k in ("name", "why", "files"):
            if not r.get(k):
                raise ConfigError(f"rule {r.get('name', '?')}: missing {k!r}")
        if r["name"] in names:
            raise ConfigError(f"duplicate rule name {r['name']!r}")
        names.add(r["name"])
        for k in ("files", "except_files", "forbid_imports", "allow_files", "forbid_regex"):
            v = r.get(k, [])
            r[k] = [v] if isinstance(v, str) else list(v)
        if not r["forbid_imports"] and not r["forbid_regex"]:
            raise ConfigError(f"rule {r['name']}: needs forbid_imports or forbid_regex")
        if any(re.search(r"[*?{}\[]", a) for a in r["allow_files"]):
            raise ConfigError(f"rule {r['name']}: allow_files names whole files, not patterns")
        r["_rx"] = [re.compile(x) for x in r["forbid_regex"]]
    return rules


# ---- scanning -----------------------------------------------------------------------------

def blank_comments(text: str, lang: str) -> tuple[str, list[bool]]:
    """Blank out comments (keeping newlines) and report which characters sit inside strings."""
    out, ins = list(text), [False] * len(text)
    i, n = 0, len(text)
    line_c = "#" if lang == "py" else "//"
    while i < n:
        c = text[i]
        if text.startswith(line_c, i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out[i:j] = " " * (j - i)
            i = j
        elif lang != "py" and text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out[i:j] = [" " if ch != "\n" else "\n" for ch in text[i:j]]
            i = j
        elif c in "\"'`":
            q = c * 3 if text.startswith(c * 3, i) and c != "`" else c
            j = i + len(q)
            while j < n and not text.startswith(q, j):
                if text[j] == "\\":
                    j += 1
                elif text[j] == "\n" and len(q) == 1 and c != "`":
                    break
                j += 1
            end = min(j + len(q), n)
            for k in range(i + len(q), min(j, n)):
                ins[k] = True
            i = end
        else:
            i += 1
    return "".join(out), ins


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def scan(text: str, lang: str) -> list[tuple[int, str]]:
    """Return (line, raw specifier) for every import in the file."""
    clean, ins = blank_comments(text, lang)
    found: list[tuple[int, str]] = []

    def add(m: re.Match, g: int, outside_check: bool = True) -> None:
        if outside_check and ins[m.start()]:
            return
        found.append((_line(clean, m.start(g)), m.group(g)))

    if lang == "dart":
        for m in re.finditer(r"^[ \t]*(?:import|export)\s+r?(['\"])(.+?)\1", clean, re.M):
            add(m, 2)
    elif lang == "js":
        for m in re.finditer(r"^[ \t]*(?:import|export)\b[^'\"`;]*?\bfrom\s*(['\"])(.+?)\1", clean, re.M | re.S):
            add(m, 2)
        for m in re.finditer(r"^[ \t]*import\s*(['\"])(.+?)\1", clean, re.M):
            add(m, 2)
        for m in re.finditer(r"\b(?:require|import)\s*\(\s*(['\"])(.+?)\1\s*\)", clean):
            add(m, 2)
    else:
        for m in re.finditer(r"^[ \t]*import\s+([\w.]+(?:\s+as\s+\w+)?(?:\s*,\s*[\w.]+(?:\s+as\s+\w+)?)*)", clean, re.M):
            if not ins[m.start()]:
                for part in m.group(1).split(","):
                    found.append((_line(clean, m.start(1)), part.split()[0]))
        for m in re.finditer(r"^[ \t]*from\s+(\.*[\w.]*)\s+import\b([^\n]*)", clean, re.M):
            if ins[m.start()]:
                continue
            ln = _line(clean, m.start(1))
            found.append((ln, m.group(1)))
            if m.group(1).strip(".") == "" and not m.group(2).strip().startswith("*"):
                for name in re.findall(r"\b[A-Za-z_]\w*\b", m.group(2).replace(" as ", " ")):
                    found.append((ln, m.group(1) + name))
    return found


def candidates(raw: str, lang: str, rel: str) -> list[str]:
    """Names an import can be matched by: the raw text, the scheme-less name, the resolved path."""
    cands = [raw]
    for scheme in ("package:", "node:"):
        if raw.startswith(scheme):
            cands.append(raw[len(scheme):])
    d = posixpath.dirname(rel)
    if lang == "py" and raw.startswith("."):
        dots = len(raw) - len(raw.lstrip("."))
        base = d
        for _ in range(dots - 1):
            base = posixpath.dirname(base)
        rest = raw.lstrip(".").replace(".", "/")
        cands.append(posixpath.normpath(posixpath.join(base, rest)) if rest else base or ".")
    elif raw.startswith(("./", "../")) or (lang == "dart" and ":" not in raw and not raw.startswith("/")):
        cands.append(posixpath.normpath(posixpath.join(d, raw)))
    return cands


def name_matches(entry: str, cand: str) -> bool:
    return cand == entry or cand.startswith((entry + "/", entry + "."))


def check_file(rel: str, text: str, rules: list[dict]) -> list[str]:
    lang = LANGS[Path(rel).suffix]
    applicable = [r for r in rules if in_scope(rel, r)]
    if not applicable:
        return []
    out = []
    for line, raw in scan(text, lang):
        cands = candidates(raw, lang, rel)
        for r in applicable:
            if any(name_matches(e, c) for e in r["forbid_imports"] for c in cands) or \
               any(rx.search(c) for rx in r["_rx"] for c in cands):
                layer = r.get("layer") or r["files"][0]
                out.append(f"{rel}:{line}: [{r['name']}] {layer} must not import {raw} ({r['why']})")
    return out


def in_scope(rel: str, r: dict) -> bool:
    return (matches_any(rel, r["files"]) and not matches_any(rel, r["except_files"])
            and rel not in r["allow_files"])


def repo_root(start: Path) -> Path:
    for d in (start, *start.parents):
        if (d / ".git").exists():
            return d
    return start


def tree(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*")
                  if p.suffix in LANGS and p.is_file()
                  and not SKIP_DIRS.intersection(p.relative_to(root).parts[:-1]))


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    config: Path | None = None
    root = repo_root(Path.cwd())
    files: list[str] = []
    while argv:
        a = argv.pop(0)
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        if a in ("--config", "--root") and argv:
            v = Path(argv.pop(0)).resolve()
            config, root = (v, root) if a == "--config" else (config, v)
        else:
            files.append(a)
    if config is None:
        config = next((root / c for c in CONFIG_NAMES if (root / c).is_file()), None)
    if config is None or not config.is_file():
        print("ctd-check-imports: no rules file; pass --config or add import-rules.yaml "
              "(format: skills/architecture-seams/references/import-checker.md)", file=sys.stderr)
        return 2
    try:
        rules = load_config(config)
    except (ConfigError, ValueError, OSError) as e:
        print(f"ctd-check-imports: {config}: {e}", file=sys.stderr)
        return 2
    whole = not files
    cwd = Path.cwd()
    rels = tree(root) if whole else []
    for f in files:
        p = (cwd / f).resolve()
        try:
            rel = p.relative_to(root).as_posix()
        except ValueError:
            print(f"ctd-check-imports: {f} is outside {root}", file=sys.stderr)
            return 2
        if p.suffix in LANGS and p.is_file():
            rels.append(rel)
    failed = False
    if whole:
        for r in rules:
            if not any(matches_any(x, r["files"]) and not matches_any(x, r["except_files"]) for x in rels):
                print(f"{config.name}: [{r['name']}] matches no file; was a directory renamed?")
                failed = True
    for rel in rels:
        for v in check_file(rel, (root / rel).read_text(encoding="utf-8", errors="replace"), rules):
            print(v)
            failed = True
    return 1 if failed else 0
