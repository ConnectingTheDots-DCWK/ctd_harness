#!/usr/bin/env python3
"""Digest and drift check for a directory of shared conformance fixtures.

  fixture_digest.py check  <fixtures-dir> <contracts.json> [--name NAME]
  fixture_digest.py update <fixtures-dir> <contracts.json> [--name NAME]
  fixture_digest.py print  <fixtures-dir>

The digest is SHA-256 over the sorted relative paths and file contents, with
CRLF normalised to LF so checkouts on different platforms agree. The contracts
file is JSON: {"<name>": {"digest": "<hex>", "frozen": false}}. `check` exits 1
on drift or when a frozen entry would change; `update` refuses to change a
frozen entry. Standard library only.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def digest(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        rel = p.relative_to(root).as_posix()
        h.update(rel.encode() + b"\0")
        h.update(p.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["check", "update", "print"])
    ap.add_argument("fixtures", type=Path)
    ap.add_argument("contracts", type=Path, nargs="?")
    ap.add_argument("--name", help="contract key (default: directory name)")
    a = ap.parse_args()
    if not a.fixtures.is_dir():
        print(f"not a directory: {a.fixtures}", file=sys.stderr)
        return 2
    now = digest(a.fixtures)
    if a.mode == "print":
        print(now)
        return 0
    if a.contracts is None:
        ap.error("contracts file required")
    name = a.name or a.fixtures.resolve().name
    data = load(a.contracts)
    entry = data.get(name, {})
    if a.mode == "check":
        if entry.get("digest") == now:
            return 0
        why = "frozen contract changed" if entry.get("frozen") else "fixtures drifted"
        print(f"{name}: {why} (recorded {entry.get('digest')}, now {now}); "
              "regenerate, review the diff, then run update", file=sys.stderr)
        return 1
    if entry.get("frozen") and entry.get("digest") != now:
        print(f"{name}: frozen; cut a new version instead of editing", file=sys.stderr)
        return 1
    entry["digest"] = now
    entry.setdefault("frozen", False)
    data[name] = entry
    a.contracts.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
