"""Shop pages, share cards, area pages and the finder."""

from __future__ import annotations

import json
import urllib.parse

from flask import Blueprint, abort, redirect, render_template, request

from .. import ramen_hubs, ramen_store
from ..amazon_affiliate import amazon_context
from ..config import CONTENT_DIR, FAMILY_SITE_ID, GUIDE_DIR, SITE_URL
from ..family_sites import cross_links_for, inject_family_context
from ..legacy_redirects import resolve_card_redirect, resolve_ramen_redirect
from ..pick_links import pick_links_context
from ..ramen_service import prepare_ramen_card_post, prepare_ramen_detail_post, render_ramen_content
from ..ramen_store import CACHED_GUIDES, _ensure_ramen_cache, _related_ramens_for_post, _thumbnail_with_v
from ..seo_service import attach_seo_fields, card_path, og_image_context, share_context

ramen_bp = Blueprint("ramen", __name__)


def build_maps_search_url(lat: float, lng: float, label: str = "") -> str:
    """Open Google Maps search near coordinates (not an official place permalink)."""
    label = (label or "").strip()
    if label:
        q = f"{label} @ {lat},{lng}"
    else:
        q = f"{lat},{lng}"
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(q, safe="")


def _detail_trust_copy(lang: str) -> tuple[str, str]:
    """(editorial_note, illustration_note) — aligned with okcafejp item_generator."""
    if str(lang or "en").lower() == "ko":
        return (
            "본 글은 여행 계획용 에디토리얼 콘텐츠입니다. 매장 공식 페이지가 아니므로 영업 시간·위치·메뉴·가격은 방문 전 지도 링크 또는 현지에서 반드시 확인해 주세요.",
            "상단 이미지는 이해를 돕기 위한 AI 생성 예시 이미지이며, 실제 매장의 인테리어·메뉴와 다를 수 있습니다.",
        )
    return (
        "This page is editorial trip-planning content, not the venue's official site. Always confirm hours, access, menus, and prices on site or via Maps before visiting.",
        "The lead image is an AI-generated illustration and may not show this venue's real interior or offerings.",
    )


def _enrich_ramen_detail_post(post) -> None:
    """Ensure maps_url and transparency notes (okcafe-style) without requiring frontmatter on every file."""
    lang = str(post.get("lang") or "en")
    if not post.get("editorial_note") or not post.get("illustration_note"):
        ed, ill = _detail_trust_copy(lang)
        if not post.get("editorial_note"):
            post["editorial_note"] = ed
        if not post.get("illustration_note"):
            post["illustration_note"] = ill
    if post.get("maps_url"):
        return
    try:
        lat = float(post.get("lat") or 0)
        lng = float(post.get("lng") or 0)
    except (TypeError, ValueError):
        lat, lng = 0.0, 0.0
    if lat == 0.0 and lng == 0.0:
        return
    label = str(post.get("shop_name") or post.get("title") or "").strip()
    post["maps_url"] = build_maps_search_url(lat, lng, label)


def _hub_lang():
    lang = request.args.get("lang", "en")
    return lang if lang in ("en", "ko") else "en"


def _guide_links(base_ids, lang):
    by_id = {g.get("id"): g for g in CACHED_GUIDES.get(lang, [])}
    out = []
    for base in base_ids:
        g = by_id.get(f"{base}_{lang}")
        if g:
            out.append({"link": f"/guide/{g['id']}", "title": g.get("title") or base})
    return out


@ramen_bp.route('/ramen/<ramen_id>')
def ramen_detail(ramen_id):
    post, base_id = prepare_ramen_detail_post(CONTENT_DIR, ramen_id, _thumbnail_with_v)
    if post is None:
        return redirect(resolve_ramen_redirect(ramen_id), code=301)
    post = attach_seo_fields(post, "OKRamen Japan Guide")
    _enrich_ramen_detail_post(post)
    content_html = render_ramen_content(post)
    related_ramens = _related_ramens_for_post(post, limit=4)
    lang_q = "?lang=ko" if post.get("lang") == "ko" else ""
    area_slug = ramen_hubs.area_for(post.get("lat"), post.get("lng"))
    area_hub = None
    if area_slug in ramen_hubs.AREAS:
        area_hub = {
            "href": f"/area/{area_slug}{lang_q}",
            "name": ramen_hubs.AREAS[area_slug]["name"]["ko" if lang_q else "en"],
        }
    finder_href = f"/finder{lang_q}"
    share_ctx = share_context(
        SITE_URL,
        ramen_id,
        post.get("seo_title") or post.get("shop_name") or post.get("title", "OKRamen"),
        post.get("lang", "en"),
        f"/ramen/{ramen_id}",
        base_id=base_id,
    )
    lang = post.get("lang", "en")
    return render_template(
        "detail.html",
        post=post,
        content=content_html,
        related_ramens=related_ramens,
        area_hub=area_hub,
        finder_href=finder_href,
        cross_site_links=cross_links_for(
            FAMILY_SITE_ID, lang, address=post.get("address")
        ),
        **inject_family_context(FAMILY_SITE_ID, lang),
        **og_image_context(SITE_URL, base_id),
        **share_ctx,
        **pick_links_context(
            lang=lang,
            lat=post.get("lat"),
            lng=post.get("lng"),
        ),
        **amazon_context(kind="shop", lang=lang),
    )


@ramen_bp.route('/card/<ramen_id>')
def ramen_social_card(ramen_id):
    """Lightweight share landing page for X/OG crawlers."""
    post, base_id = prepare_ramen_card_post(CONTENT_DIR, ramen_id)
    if post is None:
        return redirect(
            resolve_card_redirect(ramen_id, CONTENT_DIR, GUIDE_DIR), code=301
        )
    lang = post.get('lang', 'en')
    post = attach_seo_fields(post, "OKRamen Japan Guide")

    page_path = f"/ramen/{ramen_id}"

    return render_template(
        'social_card.html',
        lang=lang,
        title=post.get('shop_name') or post.get('title', 'OKRamen'),
        seo_title=post.get('seo_title', 'OKRamen'),
        seo_desc=post.get('seo_description', post.get('summary', '')),
        page_url=f"{SITE_URL}{page_path}",
        card_url=f"{SITE_URL}{card_path(ramen_id)}",
        **og_image_context(SITE_URL, base_id),
    )


@ramen_bp.route("/area/<slug>")
def area_hub(slug):
    area = ramen_hubs.AREAS.get(slug)
    if area is None:
        abort(404)
    lang = _hub_lang()
    _ensure_ramen_cache()
    rows = [r for r in ramen_hubs.shop_rows(ramen_store.CACHED_DATA.get("ramens", []), lang) if r["area"] == slug]
    groups = [
        (ramen_hubs.label(k, lang), items)
        for k, items in ramen_hubs.group_by_style(rows)
    ]
    itemlist_json = json.dumps({
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": area["title"][lang],
        "numberOfItems": len(rows),
        "itemListElement": [
            {"@type": "ListItem", "position": i, "url": f"{SITE_URL}{r['link']}", "name": r["name"]}
            for i, r in enumerate((r for _k, items in ramen_hubs.group_by_style(rows) for r in items), 1)
        ],
    }, ensure_ascii=False).replace("</", "<\\/")
    other_areas = [
        {"slug": a, "name": ramen_hubs.AREAS[a]["name"][lang]}
        for a in ramen_hubs.AREA_ORDER if a != slug
    ]
    return render_template(
        "area.html",
        lang=lang,
        slug=slug,
        area=area,
        name=area["name"][lang],
        page_title=area["title"][lang],
        meta_desc=area["description"][lang],
        intro=area["intro"][lang],
        tips=area["tips"][lang],
        groups=groups,
        shop_count=len(rows),
        guides=_guide_links(area["guides"], lang),
        other_areas=other_areas,
        itemlist_json=itemlist_json,
    )


@ramen_bp.route("/finder")
def ramen_finder():
    lang = _hub_lang()
    _ensure_ramen_cache()
    rows = ramen_hubs.shop_rows(ramen_store.CACHED_DATA.get("ramens", []), lang)
    counts = ramen_hubs.area_counts(rows)
    areas = [
        {"slug": a, "name": ramen_hubs.AREAS[a]["name"][lang], "count": counts.get(a, 0)}
        for a in ramen_hubs.AREA_ORDER
    ]
    if counts.get("other"):
        areas.append({"slug": "other", "name": ramen_hubs.OTHER_LABEL[lang], "count": counts["other"]})
    styles = [{"key": k, "label": ramen_hubs.label(k, lang)} for k in ramen_hubs.STYLE_KEYS]
    features = [{"key": k, "label": ramen_hubs.label(k, lang)} for k in ramen_hubs.FEATURE_KEYS]
    return render_template(
        "finder.html",
        lang=lang,
        rows=rows,
        areas=areas,
        styles=styles,
        features=features,
        style_label={k: ramen_hubs.label(k, lang) for k in ramen_hubs.STYLE_KEYS + ramen_hubs.FEATURE_KEYS},
    )
