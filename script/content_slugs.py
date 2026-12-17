"""Shared slug helpers for the ramen content/image pipeline scripts."""
from __future__ import annotations

import os

LANG_SUFFIXES = ("_ko", "_en", "_ja")


def slugify_shop_name(name: str) -> str:
    return name.lower().replace(" ", "_").replace("'", "").replace(",", "")


def safe_names_from_content_dir(content_dir: str, lang_suffixes=LANG_SUFFIXES) -> set[str]:
    """Base slugs (language suffix stripped) for every markdown file on disk."""
    safe_names: set[str] = set()
    if not os.path.exists(content_dir):
        return safe_names
    for fname in os.listdir(content_dir):
        if not fname.endswith(".md"):
            continue
        base = fname.replace(".md", "")
        for suffix in lang_suffixes:
            if base.endswith(suffix):
                safe_names.add(base[: -len(suffix)])
                break
    return safe_names
