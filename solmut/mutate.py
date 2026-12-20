"""Find mutation sites in Solidity source and rewrite one at a time."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

# (pattern, replacement, label). Ordered so a two character operator is replaced
# before the single character one it contains, and so a bare comparison does not
# match inside "==", ">=", "<=" or "=>".
MUTATIONS: List[Tuple[str, str, str]] = [
    (r"<=", "<", "le->lt"),
    (r"(?<![<>=!])<(?![<=])", "<=", "lt->le"),
    (r">=", ">", "ge->gt"),
    (r"(?<![<>=!])>(?![>=])", ">=", "gt->ge"),
    (r"==", "!=", "eq->ne"),
    (r"!=", "==", "ne->eq"),
    (r"&&", "||", "and->or"),
    (r"\|\|", "&&", "or->and"),
    (r" \+ ", " - ", "plus->minus"),
    (r" - ", " + ", "minus->plus"),
    (r"\btrue\b", "false", "true->false"),
    (r"\bfalse\b", "true", "false->true"),
]


@dataclass
class Site:
    path: str
    line: int          # 1-based
    column: int        # 0-based, inside the line
    label: str
    replacement: str
    original: str      # the matched text

    def key(self) -> str:
        return f"{self.path}:{self.line} {self.label}"


def _strip_non_code(source: str) -> str:
    """Blank out comments and string literals, keeping offsets and newlines.

    A mutation inside a comment or a string cannot change behaviour, and counting
    it as a survivor would make the score look worse than the tests are. The
    blanking keeps every offset, so a site found in the stripped text can be
    applied to the original.
    """
    out = list(source)
    i, n = 0, len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            while i < n and source[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if ch == "/" and nxt == "*":
            out[i] = out[i + 1] = " "
            i += 2
            while i < n and not (source[i] == "*" and i + 1 < n and source[i + 1] == "/"):
                if source[i] != "\n":
                    out[i] = " "
                i += 1
            if i < n:
                out[i] = " "
                if i + 1 < n:
                    out[i + 1] = " "
                i += 2
            continue
        if ch in "\"'":
            quote = ch
            out[i] = " "
            i += 1
            while i < n:
                if source[i] == "\\":
                    out[i] = " "
                    if i + 1 < n:
                        out[i + 1] = " "
                    i += 2
                    continue
                if source[i] == quote:
                    out[i] = " "
                    i += 1
                    break
                if source[i] != "\n":
                    out[i] = " "
                i += 1
            continue
        i += 1
    return "".join(out)


def find_sites(path: str, source: str) -> List[Site]:
    """Every mutation site in one file, in source order."""
    stripped = _strip_non_code(source)
    sites: List[Site] = []
    for pattern, replacement, label in MUTATIONS:
        for match in re.finditer(pattern, stripped):
            start = match.start()
            line = stripped.count("\n", 0, start) + 1
            column = start - (stripped.rfind("\n", 0, start) + 1)
            sites.append(Site(path, line, column, label, replacement, match.group(0)))
    sites.sort(key=lambda s: (s.line, s.column, s.label))
    return sites


def apply_site(source: str, site: Site) -> Optional[str]:
    """The source with this one site mutated, or None if the site no longer fits."""
    lines = source.split("\n")
    if not 1 <= site.line <= len(lines):
        return None
    line = lines[site.line - 1]
    at = site.column
    if line[at:at + len(site.original)] != site.original:
        return None
    lines[site.line - 1] = line[:at] + site.replacement + line[at + len(site.original):]
    return "\n".join(lines)
