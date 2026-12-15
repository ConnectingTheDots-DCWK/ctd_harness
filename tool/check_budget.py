#!/usr/bin/env python3
"""Context budgets of the ctd plugin; exit 1 on any breach.

  context/core.md                 <= 9,000 chars (added to every session)
  context/ecosystem.json          each repository's block <= 700 chars, and core + block fits one hook output
  each rules/*.md                 <= 9,000 chars (added when a matching file is touched)
  rules/index.json                every entry names an existing file, has globs, and ids are unique
  skills/*/SKILL.md               < 500 lines; description + when_to_use <= 200 chars (always listed)
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hooks" / "lib"))
import ctd_ecosystem  # noqa: E402
from ctd_hooks import MAX_CONTEXT  # noqa: E402

LIMIT_TEXT = 9000
LIMIT_DESC = 200
LIMIT_SKILL_LINES = 500

errors, rows = [], []


def chars(p: Path) -> int:
    return len(p.read_text(encoding="utf-8"))


core = ROOT / "context" / "core.md"
n = chars(core)
rows.append(("always-on", "context/core.md", n))
if n > LIMIT_TEXT:
    errors.append(f"context/core.md is {n} chars (limit {LIMIT_TEXT})")

ecosystem = ctd_ecosystem.load(ROOT / "context" / "ecosystem.json")
blocks = {node["id"]: len(ctd_ecosystem.repo_block(ecosystem, node["id"]) or "") for node in ecosystem["nodes"]}
largest = max(blocks, key=lambda name: blocks[name])
rows.append(("per repo", f"largest block, {largest}", blocks[largest]))
if blocks[largest] > ctd_ecosystem.MAX_BLOCK:
    errors.append(f"the block of {largest} is {blocks[largest]} chars (limit {ctd_ecosystem.MAX_BLOCK})")
if n + 2 + blocks[largest] > MAX_CONTEXT:
    errors.append(f"core.md and the block of {largest} exceed one hook output ({MAX_CONTEXT} chars)")

index = json.loads((ROOT / "rules" / "index.json").read_text(encoding="utf-8"))["rules"]
ids = [r["id"] for r in index]
if len(ids) != len(set(ids)):
    errors.append("rules/index.json has duplicate ids")
listed = set()
for r in index:
    f = ROOT / "rules" / r["file"]
    listed.add(f.name)
    if not r.get("globs"):
        errors.append(f"rule {r['id']} has no globs")
    if not f.is_file():
        errors.append(f"rule {r['id']}: rules/{r['file']} is missing")
        continue
    n = chars(f)
    rows.append(("path-scoped", f"rules/{r['file']}", n))
    if n > LIMIT_TEXT:
        errors.append(f"rules/{r['file']} is {n} chars (limit {LIMIT_TEXT})")
for f in (ROOT / "rules").glob("*.md"):
    if f.name not in listed:
        errors.append(f"rules/{f.name} is not in rules/index.json, so it never loads")

for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
    text = skill.read_text(encoding="utf-8")
    fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    rel = skill.relative_to(ROOT).as_posix()
    if not fm:
        errors.append(f"{rel} has no frontmatter")
        continue
    meta = dict(re.findall(r"^(\w[\w-]*):\s*(.*)$", fm.group(1), re.M))
    desc = (meta.get("description", "") + " " + meta.get("when_to_use", "")).strip()
    lines = text.count("\n")
    rows.append(("skill", rel, len(desc)))
    if not meta.get("description"):
        errors.append(f"{rel} has no description")
    if len(desc) > LIMIT_DESC:
        errors.append(f"{rel}: description + when_to_use is {len(desc)} chars (limit {LIMIT_DESC})")
    if lines >= LIMIT_SKILL_LINES:
        errors.append(f"{rel} is {lines} lines (limit {LIMIT_SKILL_LINES - 1}); move detail to references/")

for kind, path, n in rows:
    unit = "desc chars" if kind == "skill" else "chars"
    print(f"{kind:12} {n:6} {unit:10} {path}")
always = chars(core) + sum(n for k, _, n in rows if k == "skill")
print(f"\nalways-on: ~{always} chars (~{always // 4} tokens) = core + skill descriptions")
for e in errors:
    print(f"error: {e}", file=sys.stderr)
sys.exit(1 if errors else 0)
