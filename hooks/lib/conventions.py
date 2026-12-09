"""ConnectingTheDots git conventions as checks: commit subjects and branch names.

Shared by the Claude hooks (ctd_hooks.py) and the git hooks humans run
(bin/ctd-check-commit-msg, bin/ctd-check-branch), so both enforce one rule.
Standard library only; Python 3.9+.
"""

from __future__ import annotations

import re
import unicodedata

# Conventional Commits 1.0.0 types (the @commitlint/config-conventional set).
TYPES = ("feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert")

_HEADER = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^()\s][^()]*)\))?(?P<bang>!)?: (?P<rest>.*)$"
)
# Messages git or GitHub write themselves, and autosquash markers.
_EXEMPT = re.compile(r'^(Merge |Revert "|fixup! |squash! |amend! )')
_SHORTCODE = re.compile(r"^:[a-z0-9_+-]+:")

# conventionalbranch.org 1.0.0: lowercase alphanumerics separated by single hyphens or dots.
_BRANCH_PREFIXES = ("feature", "feat", "bugfix", "fix", "hotfix", "release", "chore")
_BRANCH = re.compile(
    r"^(?P<prefix>[a-z]+)/(?P<name>[a-z0-9]+(?:[.-][a-z0-9]+)*)$"
)
_BRANCH_EXEMPT = re.compile(r"^(main|master|develop|gh-pages|dependabot/.+)$")

COMMIT_FORMAT = "type(scope): <emoji> subject"
COMMIT_EXAMPLE = "feat(ports): ✨ ports can have a shape of their own"


def _is_emoji(ch: str) -> bool:
    cp = ord(ch)
    if unicodedata.category(ch) == "So":
        return True
    return (
        0x1F000 <= cp <= 0x1FAFF
        or 0x2600 <= cp <= 0x27BF
        or 0x2300 <= cp <= 0x23FF
        or 0x2B00 <= cp <= 0x2BFF
        or 0x2190 <= cp <= 0x21FF
        or 0x25A0 <= cp <= 0x25FF
        or cp in (0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, 0x2934, 0x2935, 0x3030, 0x303D)
    )


# Symbols that render as emoji without U+FE0F (Emoji_Presentation outside the pictograph planes).
_EMOJI_PRESENTATION = {0x231A, 0x231B, 0x23E9, 0x23EA, 0x23EB, 0x23EC, 0x23F0, 0x23F3, 0x25FD, 0x25FE,
                       0x2614, 0x2615, 0x267F, 0x2693, 0x26A1, 0x26AA, 0x26AB, 0x26BD, 0x26BE, 0x26C4,
                       0x26C5, 0x26CE, 0x26D4, 0x26EA, 0x26F2, 0x26F3, 0x26F5, 0x26FA, 0x26FD, 0x2705,
                       0x270A, 0x270B, 0x2728, 0x274C, 0x274E, 0x2753, 0x2754, 0x2755, 0x2757, 0x2795,
                       0x2796, 0x2797, 0x27B0, 0x27BF, 0x2B1B, 0x2B1C, 0x2B50, 0x2B55}


def contains_emoji(text: str) -> bool:
    """Strict test for prose: pictographs, emoji-presentation symbols, or a symbol followed by
    U+FE0F. Arrows, (c), box drawing and other plain symbols are not emoji here, unlike in a
    commit subject, where any symbol in the emoji blocks counts."""
    for i, ch in enumerate(text):
        cp = ord(ch)
        if 0x1F000 <= cp <= 0x1FAFF or cp in _EMOJI_PRESENTATION:
            return True
        if cp == 0xFE0F and i and not text[i - 1].isalnum():
            return True
    return False


def _strip_emoji(text: str) -> str | None:
    """Return the text after one leading emoji (with its modifiers), or None."""
    if not text or not _is_emoji(text[0]):
        return None
    i = 1
    while i < len(text):
        cp = ord(text[i])
        if cp in (0xFE0F, 0xFE0E, 0x20E3) or 0x1F3FB <= cp <= 0x1F3FF or 0xE0020 <= cp <= 0xE007F:
            i += 1
        elif cp == 0x200D and i + 1 < len(text):  # zero-width joiner: the next symbol is part of it
            i += 2
        else:
            break
    return text[i:]


def check_commit_subject(subject: str) -> str | None:
    """Return None if the subject follows the convention, else the reason it doesn't."""
    subject = subject.rstrip("\n")
    if _EXEMPT.match(subject):
        return None
    m = _HEADER.match(subject)
    if not m:
        return (
            f"the commit subject must follow Conventional Commits with an emoji after the colon: "
            f"'{COMMIT_FORMAT}', e.g. '{COMMIT_EXAMPLE}'"
        )
    if m["type"] not in TYPES:
        return f"'{m['type']}' is not a Conventional Commits type; use one of: {', '.join(TYPES)}"
    rest = m["rest"]
    if _SHORTCODE.match(rest):
        return "write the emoji itself, not a :shortcode: (shortcodes only render on GitHub)"
    after = _strip_emoji(rest)
    if after is None:
        return f"put an emoji right after 'type(scope): ', e.g. '{COMMIT_EXAMPLE}'"
    if not after.startswith(" ") or not after.strip():
        return "the emoji must be followed by a space and a subject"
    return None


def check_commit_message(message: str) -> str | None:
    """Check a full message: comments and leading blank lines are ignored, the subject is checked."""
    lines = [ln for ln in message.splitlines() if not ln.startswith("#")]
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        return None  # empty message: git aborts the commit itself
    return check_commit_subject(lines[0])


def check_branch(name: str) -> str | None:
    """Return None if the branch name follows conventionalbranch.org, else the reason it doesn't."""
    if _BRANCH_EXEMPT.match(name):
        return None
    m = _BRANCH.match(name)
    if not m or m["prefix"] not in _BRANCH_PREFIXES:
        return (
            "branch names follow conventionalbranch.org: "
            f"<{'|'.join(_BRANCH_PREFIXES)}>/<lowercase-words-with-hyphens>, e.g. feature/port-shapes "
            "or release/1.6.0; stacked branches stay flat (feature/foo-bar, not feature/foo/bar)"
        )
    if "." in m["name"] and m["prefix"] != "release":
        return "dots are only allowed in release/ branch names (release/1.6.0)"
    return None
