"""ctd-check-changelog [--release VERSION] [FILE]: Keep a Changelog structure (rules/changelog.md).

Default (FILE defaults to CHANGELOG.md) checks:
  - `## Unreleased`, when present, comes first (a release renames it, so it may be absent);
  - release headings are `## <MAJOR.MINOR.PATCH>[-rc.N|-prev.N]`, optionally ` - YYYY-MM-DD` or
    ` (YYYY-MM-DD)`, written without a leading `v`, in strictly descending order;
  - `###` headings are Added, Changed, Deprecated, Removed, Fixed or Security, once per section,
    never empty; bullets sit under a group;
  - in `## Unreleased` only, an entry (bullet plus its continuation lines) is at most two lines,
    carries no emoji and is not just a PR or issue number. Released sections are history: only
    their headings are checked, so adopting the rule never means rewriting old notes.

`--release VERSION` instead asserts that a section for that version exists and has content,
and prints its body (without the heading) to stdout, for the GitHub release notes.

Output `file:line: message`; exit 1 on findings, 2 on usage errors.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from conventions import contains_emoji

GROUPS = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
MAX_ENTRY_LINES = 2
_SEMVER = r"(\d+)\.(\d+)\.(\d+)(?:-(rc|prev)\.(\d+))?"
_RELEASE = re.compile(r"^##\s+\[?" + _SEMVER + r"\]?(?:\s+-\s+\d{4}-\d\d-\d\d|\s+\(\d{4}-\d\d-\d\d\))?\s*$")
_BULLET = re.compile(r"^(\s*)[-*+]\s+(.*)$")
_REF_DEF = re.compile(r"^\[[^\]]+\]:\s+\S+")
_ONLY_NUMBER = re.compile(r"^\W*(?:pr|issue|pull request)?\s*#\d+\W*$", re.I)


def version_key(m: re.Match) -> tuple:
    major, minor, patch, label, n = m.groups()
    # A release outranks its own prereleases; prev sorts below rc.
    pre = (1, "", 0) if label is None else (0, label, int(n))
    return (int(major), int(minor), int(patch), pre)


def heading_version(line: str) -> str | None:
    m = _RELEASE.match(line)
    if not m:
        return None
    base = "{}.{}.{}".format(*m.groups()[:3])
    return base if m.group(4) is None else f"{base}-{m.group(4)}.{m.group(5)}"


def sections(lines: list[str]) -> list[tuple[int, str, list[int]]]:
    """(heading line number, heading text, [line numbers of body]) for each `## ` section."""
    out: list[tuple[int, str, list[int]]] = []
    for i, line in enumerate(lines):
        if line.startswith("## "):
            out.append((i + 1, line, []))
        elif out and not line.startswith("# "):
            out[-1][2].append(i + 1)
    return out


def check(lines: list[str]) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    secs = sections(lines)
    if any(h.strip() == "## Unreleased" for _, h, _ in secs) and secs[0][1].strip() != "## Unreleased":
        out.append((secs[0][0], "`## Unreleased` must be the first section"))
    prev_key, prev_ver = None, None
    for ln, head, body in secs:
        if head.strip() == "## Unreleased":
            out.extend(check_body(lines, body))
        else:
            m = _RELEASE.match(head)
            if not m:
                out.append((ln, f"heading {head.strip()!r} is not `## Unreleased` or `## <version>[ - YYYY-MM-DD]`"))
            else:
                key = version_key(m)
                if prev_key is not None and key >= prev_key:
                    out.append((ln, f"{heading_version(head)} is not older than {prev_ver} above it"))
                prev_key, prev_ver = key, heading_version(head)
    return out


def check_body(lines: list[str], body: list[int]) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    group: str | None = None
    group_line, group_has = 0, False
    seen: set[str] = set()
    entry: list[int] = []

    def end_entry() -> None:
        if not entry:
            return
        text = " ".join(lines[i - 1].strip() for i in entry)
        if len(entry) > MAX_ENTRY_LINES:
            out.append((entry[0], f"entry is {len(entry)} lines, at most {MAX_ENTRY_LINES}"))
        if _ONLY_NUMBER.match(re.sub(r"^[-*+]\s+", "", text)):
            out.append((entry[0], "entry is only a PR or issue number; say what changed"))
        if contains_emoji(text):
            out.append((entry[0], "emoji in a changelog entry"))
        entry.clear()

    def end_group() -> None:
        if group and not group_has:
            out.append((group_line, f"empty group `### {group}`; omit empty groups"))

    for ln in body:
        line = lines[ln - 1]
        if line.startswith("### "):
            end_entry()
            end_group()
            group, group_line, group_has = line[4:].strip(), ln, False
            if group not in GROUPS:
                out.append((ln, f"unknown group `### {group}`; allowed: {', '.join(GROUPS)}"))
            elif group in seen:
                out.append((ln, f"group `### {group}` appears twice in this section"))
            seen.add(group)
        elif line.startswith("#"):
            end_entry()
            out.append((ln, "heading level not used by Keep a Changelog here"))
        elif not line.strip() or line.strip().startswith("<!--") or _REF_DEF.match(line):
            end_entry()
        elif _BULLET.match(line) and not (entry and len(_BULLET.match(line).group(1)) > 0):
            end_entry()
            if group is None:
                out.append((ln, "entry outside a group; put it under `### Added`, `### Fixed`, ..."))
            group_has = True
            entry.append(ln)
        elif entry:
            entry.append(ln)
        else:
            out.append((ln, "text outside an entry; changelog sections hold group headings and bullets"))
    end_entry()
    end_group()
    return out


def release_body(lines: list[str], version: str) -> tuple[str | None, str]:
    for ln, head, body in sections(lines):
        if heading_version(head) == version:
            text = "\n".join(lines[i - 1] for i in body).strip("\n")
            text = "\n".join(x for x in text.splitlines() if not _REF_DEF.match(x)).strip()
            return text, ""
    return None, f"no section `## {version}`"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    release, path = None, "CHANGELOG.md"
    while argv:
        a = argv.pop(0)
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        if a == "--release" and argv:
            release = argv.pop(0)
            release = release[1:] if release.startswith("v") else release
        elif a.startswith("-"):
            print(f"ctd-check-changelog: unknown option {a}", file=sys.stderr)
            return 2
        else:
            path = a
    p = Path(path)
    if not p.is_file():
        print(f"ctd-check-changelog: {path} not found", file=sys.stderr)
        return 2
    lines = p.read_text(encoding="utf-8").splitlines()
    if release is not None:
        body, err = release_body(lines, release)
        if body is None:
            print(f"{path}:1: {err}")
            return 1
        if not body:
            print(f"{path}:1: section `## {release}` is empty; release notes need content")
            return 1
        print(body)
        return 0
    findings = check(lines)
    for ln, msg in findings:
        print(f"{path}:{ln}: {msg}")
    return 1 if findings else 0
