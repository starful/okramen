"""Hide old frontmatter that ended up at the top of an article body.

Some content files were regenerated with a new frontmatter block but kept
the previous one's "lang: / title: / summary:" lines as plain text right
under it, so readers saw raw YAML at the top of the page. This strips
that block at render time; the files themselves are left as they are.
"""
from __future__ import annotations

import re

_KEY_LINE = re.compile(r"^(lang|title|slug|summary|description|seo_title|seo_description|date|category|tags|thumbnail)\s*:\s", re.I)


def strip_leaked_frontmatter(content: str) -> str:
    text = content or ""
    lines = text.lstrip("\n").split("\n")
    if not lines or not _KEY_LINE.match(lines[0]):
        return text
    i = 0
    while i < len(lines):
        line = lines[i]
        if _KEY_LINE.match(line) or (i > 0 and line.startswith(("  ", "\t")) and line.strip()):
            i += 1
            continue
        break
    if i < 2:  # a single "Title: ..." line can be real prose
        return text
    return "\n".join(lines[i:]).lstrip("\n")
