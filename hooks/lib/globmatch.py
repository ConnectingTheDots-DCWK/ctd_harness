"""Path globs with ** support (fnmatch lets * cross '/', which rules out precise scoping).

  **/  any number of directories, including none
  **   anything, including '/'
  *    anything except '/'
  ?    one character except '/'
  {a,b} alternatives
"""

from __future__ import annotations

import functools
import re


@functools.lru_cache(maxsize=512)
def compile_glob(glob: str) -> re.Pattern[str]:
    out, i, n = [], 0, len(glob)
    depth = 0
    while i < n:
        c = glob[i]
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
            continue
        if glob.startswith("**", i):
            out.append(".*")
            i += 2
            continue
        if c == "*":
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        elif c == "{":
            out.append("(?:")
            depth += 1
        elif c == "}" and depth:
            out.append(")")
            depth -= 1
        elif c == "," and depth:
            out.append("|")
        else:
            out.append(re.escape(c))
        i += 1
    return re.compile("".join(out) + r"\Z")


def matches(path: str, glob: str) -> bool:
    return compile_glob(glob).match(path) is not None


def matches_any(path: str, globs) -> bool:
    return any(matches(path, g) for g in globs)
