"""ctd-mise-pin <tool>: print the version mise.toml pins for <tool>.

CI and hooks read the pin from here instead of spelling the version a second time.
The [tools] table may hold "1.2.3", ["1.2.3", "1.2"] (the first is printed) or
{ version = "1.2.3", ... }. <tool> is the exact key (`aqua:foo/bar`, `node`) or, failing
that, a name that ends one key after ':' or '/' (`bar`), when exactly one key does.

  ctd-mise-pin aqua:trufflesecurity/trufflehog
  ctd-mise-pin --file path/to/mise.toml node

Exit 0 printed, 1 no pin for the tool, 2 no readable mise.toml.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - exercised through parse_tools_minimal
    tomllib = None

CANDIDATES = ("mise.toml", ".mise.toml", ".config/mise.toml", "mise/config.toml")
_STRING = re.compile(r'"((?:[^"\\]|\\.)*)"|\'([^\']*)\'')


def _strip_comment(line: str) -> str:
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            return line[:i]
    return line


def _unquote(token: str) -> str:
    token = token.strip()
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
        return token[1:-1]
    return token


def parse_tools_minimal(text: str) -> dict[str, list[str]]:
    """The [tools] table of a mise.toml, enough TOML for the three value shapes."""
    entries: list[str] = []
    in_tools, pending, depth = False, "", 0
    for raw in text.splitlines():
        line = _strip_comment(raw).strip()
        if not pending:
            header = re.match(r"^\[\s*([^\[\]]+?)\s*\]$", line)
            if header:
                in_tools = header.group(1) == "tools"
                continue
            if not in_tools or not line:
                continue
        pending += " " + line
        stripped = _STRING.sub('""', pending)
        depth = stripped.count("[") + stripped.count("{") - stripped.count("]") - stripped.count("}")
        if depth <= 0:
            entries.append(pending.strip())
            pending = ""
    pins: dict[str, list[str]] = {}
    for entry in entries:
        key, sep, value = entry.partition("=")
        if not sep:
            continue
        value = value.strip()
        if value.startswith("{"):
            m = re.search(r"\bversion\s*=\s*(\"[^\"]*\"|'[^']*')", value)
            versions = [_unquote(m.group(1))] if m else []
        elif value.startswith("["):
            versions = [a or b for a, b in _STRING.findall(value)]
        else:
            versions = [_unquote(value)]
        pins[_unquote(key)] = versions
    return pins


def tool_pins(text: str) -> dict[str, list[str]]:
    """Map each key of [tools] to its list of pinned versions (possibly empty)."""
    if tomllib is None:
        return parse_tools_minimal(text)
    tools = tomllib.loads(text).get("tools", {})
    pins: dict[str, list[str]] = {}
    for key, value in tools.items():
        if isinstance(value, dict):
            value = value.get("version", [])
        values = value if isinstance(value, list) else [value]
        pins[key] = [str(v) for v in values]
    return pins


def find_mise_toml(start: Path) -> Path | None:
    for directory in (start, *start.parents):
        for name in CANDIDATES:
            if (directory / name).is_file():
                return directory / name
    return None


def lookup(pins: dict[str, list[str]], tool: str) -> list[str] | None:
    if tool in pins:
        return pins[tool]
    matches = [k for k in pins if k.endswith((":" + tool, "/" + tool))]
    return pins[matches[0]] if len(matches) == 1 else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ctd-mise-pin", description=__doc__.split("\n")[0])
    parser.add_argument("tool")
    parser.add_argument("--file", type=Path, help="mise.toml to read (default: nearest above cwd)")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    path = args.file or find_mise_toml(Path.cwd())
    try:
        if path is None:
            raise OSError("no mise.toml found at or above the current directory")
        pins = tool_pins(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # tomllib.TOMLDecodeError is a ValueError
        print(f"ctd-mise-pin: {exc}", file=sys.stderr)
        return 2
    versions = lookup(pins, args.tool)
    if not versions:
        print(f"ctd-mise-pin: no pin for {args.tool} in {path}", file=sys.stderr)
        return 1
    print(versions[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
