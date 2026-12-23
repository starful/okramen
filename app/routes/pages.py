"""Home, compare, the map data and the fixed pages."""

from __future__ import annotations

import copy
import os

from flask import Blueprint, jsonify, render_template, request

from .. import ramen_store
from ..config import FEATURED_RAMEN_IDS
from ..ramen_store import (
    CACHED_GUIDES,
    _crawl_ramen_links,
    _ensure_ramen_cache,
    _public_ramen,
    _ramen_base_id,
    _ramen_cards,
)

pages_bp = Blueprint("pages", __name__)


@pages_bp.route('/')
def index():
    maps_api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    return render_template(
        "index.html",
        guides=CACHED_GUIDES,
        maps_api_key=maps_api_key,
        featured_ramens=_ramen_cards(FEATURED_RAMEN_IDS),
        crawl_ramen_links=_crawl_ramen_links(limit=60, lang="en"),
    )


@pages_bp.route('/api/ramens')
def api_ramens():
    _ensure_ramen_cache()
    payload = copy.deepcopy(ramen_store.CACHED_DATA)
    payload["ramens"] = [_public_ramen(r) for r in payload.get("ramens", [])]
    response = jsonify(payload)
    # Prevent raw API endpoints from being indexed as content pages.
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@pages_bp.route("/compare")
def compare_page():
    lang = request.args.get("lang", "en")
    if lang not in ("en", "ko"):
        lang = "en"
    raw_ids = [x.strip() for x in (request.args.get("ids") or "").split(",") if x.strip()]
    ids = []
    for rid in raw_ids:
        base = _ramen_base_id(rid)
        if base not in ids:
            ids.append(base)
        if len(ids) >= 3:
            break
    _ensure_ramen_cache()
    by_base = {}
    for row in ramen_store.CACHED_DATA.get("ramens", []):
        if row.get("lang") != lang:
            continue
        base = _ramen_base_id(row.get("id", ""))
        by_base[base] = _public_ramen(row)
        by_base[base]["base_id"] = base
    selected = [by_base[i] for i in ids if i in by_base]
    meta_title = "라멘 비교 | OKRamen" if lang == "ko" else "Compare ramen shops | OKRamen"
    meta_desc = (
        "선택한 라멘 가게를 스타일·지역·요약으로 비교합니다."
        if lang == "ko"
        else "Compare selected ramen shops by style, area, and summary."
    )
    return render_template(
        "compare.html",
        lang=lang,
        selected=selected,
        meta_title=meta_title,
        meta_desc=meta_desc,
    )


@pages_bp.route('/about.html')
def about():
    return render_template('about.html')


@pages_bp.route('/privacy.html')
def privacy():
    return render_template('privacy.html')


@pages_bp.route('/terms.html')
def terms():
    return render_template('terms.html')


@pages_bp.route('/contact.html')
@pages_bp.route('/contact')
def contact():
    return render_template('contact.html')
