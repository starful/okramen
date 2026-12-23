"""Shop and guide data cached in memory, and the card lists built from it."""

from __future__ import annotations

import copy
import json
import logging
import os
import re

from .config import CONTENT_DIR, DATA_FILE, FEATURED_RAMEN_IDS, GUIDE_DIR
from .content_new import enrich_item
from .guide_service import load_guides as load_guide_index
from .ramen_practical import slug_to_shop_name
from .seo_service import truncate_text

logger = logging.getLogger(__name__)


def _thumbnail_cache_v(published_or_date: str | None) -> str:
    v = str(published_or_date or "").strip()[:10]
    return v if len(v) >= 8 else ""


def _thumbnail_with_v(url: str, cache_v: str | None = None) -> str:
    if not url:
        return url
    v = _thumbnail_cache_v(cache_v)
    base = url.split("?", 1)[0]
    return f"{base}?v={v}" if v else base


def _public_ramen(row: dict) -> dict:
    out = copy.deepcopy(row)
    out["thumbnail"] = _thumbnail_with_v(out.get("thumbnail", ""), out.get("published"))
    out["youtube_id"] = str(out.get("youtube_id") or "").strip()
    return out


# 1. 라멘 가게 정보 캐싱 (JSON mtime 변경 시 자동 재로드)
CACHED_DATA = {"ramens": []}
_CACHE_MTIME: float = 0.0


_YT_ID_RE = re.compile(r"^youtube_id:\s*['\"]?([A-Za-z0-9_-]{6,64})['\"]?\s*$", re.M)


def _youtube_ids_from_content(content_dir: str) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        names = os.listdir(content_dir)
    except OSError:
        return out
    for name in names:
        if not name.endswith(".md"):
            continue
        path = os.path.join(content_dir, name)
        try:
            with open(path, encoding="utf-8") as f:
                head = f.read(1200)
        except OSError:
            continue
        match = _YT_ID_RE.search(head)
        if match:
            out[name[:-3]] = match.group(1)
    return out


def _ensure_ramen_cache() -> None:
    global CACHED_DATA, _CACHE_MTIME
    if not os.path.exists(DATA_FILE):
        return
    try:
        mtime = os.path.getmtime(DATA_FILE)
    except OSError:
        return
    try:
        for name in os.listdir(CONTENT_DIR):
            if name.endswith(".md"):
                mtime = max(mtime, os.path.getmtime(os.path.join(CONTENT_DIR, name)))
    except OSError:
        pass
    if mtime <= _CACHE_MTIME:
        return
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            CACHED_DATA = json.load(f)
        yt_ids = _youtube_ids_from_content(CONTENT_DIR)
        for row in CACHED_DATA.get("ramens") or []:
            rid = str(row.get("id") or "")
            row["youtube_id"] = yt_ids.get(rid) or str(row.get("youtube_id") or "").strip()
        _CACHE_MTIME = mtime
    except (OSError, json.JSONDecodeError) as exc:
        logger.exception("Failed to load cached ramen data: %s", exc)
        CACHED_DATA = {"ramens": []}


_ensure_ramen_cache()

# 2. 가이드 데이터 캐싱 (날짜순 정렬 및 이미지 배정)
CACHED_GUIDES = load_guide_index(GUIDE_DIR, logger=logger)


def _ramen_index_by_id():
    _ensure_ramen_cache()
    return {r["id"]: r for r in CACHED_DATA.get("ramens", []) if r.get("id")}


def _ramen_cards(ramen_ids):
    """Lightweight card dicts for templates (title truncated for UI)."""
    _ensure_ramen_cache()
    by_id = _ramen_index_by_id()
    cards = []
    for rid in ramen_ids:
        r = by_id.get(rid)
        if not r:
            continue
        title = str(r.get("title") or rid)
        label = slug_to_shop_name(r["id"])
        cards.append(
            enrich_item(
                {
                    "id": r["id"],
                    "link": r.get("link") or f"/ramen/{r['id']}",
                    "title": title,
                    "short_title": truncate_text(label or title, 72),
                    "address": r.get("address", ""),
                    "thumbnail": _thumbnail_with_v(r.get("thumbnail", ""), r.get("published")),
                    "youtube_id": str(r.get("youtube_id") or "").strip(),
                    "published": r.get("published", ""),
                }
            )
        )
    return cards


def _crawl_ramen_links(limit=60, lang="en"):
    """SSR link list for crawlers (homepage); priority IDs first, then newest EN."""
    by_id = _ramen_index_by_id()
    ordered_ids = []
    for rid in FEATURED_RAMEN_IDS:
        r = by_id.get(rid)
        if r and r.get("lang") == lang:
            ordered_ids.append(rid)
    newest = sorted(
        [r for r in CACHED_DATA.get("ramens", []) if r.get("lang") == lang and r.get("link")],
        key=lambda x: str(x.get("published", "")),
        reverse=True,
    )
    for r in newest:
        if r["id"] not in ordered_ids:
            ordered_ids.append(r["id"])
    links = []
    for rid in ordered_ids[:limit]:
        r = by_id[rid]
        links.append(
            {
                "link": r.get("link"),
                "label": truncate_text(slug_to_shop_name(rid), 55),
            }
        )
    return links


def _related_ramens_for_post(post, limit=4):
    """Same-language shops in the same region (address prefix) for detail cross-links."""
    lang = str(post.get("lang") or "en")
    pid = str(post.get("id") or "")
    addr = str(post.get("address") or "")
    region = addr.split(",")[0].strip() if addr else ""
    if not region:
        return []
    matches = []
    for r in CACHED_DATA.get("ramens", []):
        if r.get("lang") != lang or r.get("id") == pid:
            continue
        if region not in str(r.get("address") or ""):
            continue
        matches.append(r)
    matches.sort(key=lambda x: str(x.get("published", "")), reverse=True)
    return _ramen_cards([r["id"] for r in matches[:limit]])


def _ramen_base_id(item_id: str) -> str:
    if item_id.endswith("_en") or item_id.endswith("_ko"):
        return item_id.rsplit("_", 1)[0]
    return item_id
