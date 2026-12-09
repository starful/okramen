from flask import Flask, jsonify, render_template, abort, send_from_directory, send_file, redirect, request, Response
from flask_compress import Compress
from flask import make_response
import json
import os
import copy
import re
import logging
import io
import urllib.request
from datetime import datetime, timezone
from xml.sax.saxutils import escape
import urllib.parse

try:
    from .content_new import enrich_item
except ImportError:
    from content_new import enrich_item
try:
    from .guide_service import load_guides as load_guide_index, load_guide_post, render_guide_content
except ImportError:
    from guide_service import load_guides as load_guide_index, load_guide_post, render_guide_content
try:
    from .ramen_service import prepare_ramen_card_post, prepare_ramen_detail_post, render_ramen_content
except ImportError:
    from ramen_service import prepare_ramen_card_post, prepare_ramen_detail_post, render_ramen_content
try:
    from .seo_service import attach_seo_fields, card_path, og_image_context, share_context, truncate_text
except ImportError:
    from seo_service import attach_seo_fields, card_path, og_image_context, share_context, truncate_text
try:
    from .legacy_redirects import (
        resolve_card_redirect,
        resolve_guide_redirect,
        resolve_ramen_redirect,
    )
except ImportError:
    from legacy_redirects import (
        resolve_card_redirect,
        resolve_guide_redirect,
        resolve_ramen_redirect,
    )
from werkzeug.utils import safe_join
try:
    from . import ramen_hubs
except ImportError:
    import ramen_hubs

try:
    # Cloud Run / gunicorn package import path (app.__init__)
    from .ramen_practical import slug_to_shop_name
except ImportError:
    # Local script execution path (python app/__init__.py)
    from ramen_practical import slug_to_shop_name

app = Flask(__name__)
Compress(app)

try:
    from .reactions import reactions_bp
except ImportError:
    from reactions import reactions_bp

app.register_blueprint(reactions_bp)

logger = logging.getLogger(__name__)
SITE_URL = os.environ.get("SITE_URL", "https://okramen.net").rstrip("/")
GCS_ASSET_PREFIX = "okramen"


def _gcs_image_url(filename: str) -> str:
    return f"https://storage.googleapis.com/ok-project-assets/{GCS_ASSET_PREFIX}/{filename}"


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


def _jpeg_bytes(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=78, optimize=True, progressive=True)
    return buf.getvalue()

# [설정] 경로 설정
BASE_DIR = app.root_path
STATIC_DIR = os.path.join(BASE_DIR, 'static')
DATA_FILE = os.path.join(STATIC_DIR, 'json', 'ramen_data.json') 
CONTENT_DIR = os.path.join(BASE_DIR, 'content')
GUIDE_DIR = os.path.join(CONTENT_DIR, 'guides')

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


@app.before_request
def seo_url_normalization():
    if request.method != "GET":
        return None
    p = request.path
    if p.startswith("/static/") or p.startswith("/api/"):
        return None
    if request.headers.get("X-Forwarded-Proto", "").lower() == "http":
        return redirect(request.url.replace("http://", "https://", 1), code=301)
    args = request.args
    keys = set(args.keys())
    if p == "/guide" and keys == {"lang"} and args.get("lang") == "en":
        return redirect("/guide", code=301)
    return None


def _safe_iso_date(value, fallback):
    """Normalize date-like values to YYYY-MM-DD for sitemap lastmod."""
    if not value:
        return fallback
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y.%m.%d"):
        try:
            return datetime.strptime(text[:10], fmt).date().isoformat()
        except ValueError:
            continue
    return fallback


def _file_lastmod(path, fallback):
    if not os.path.exists(path):
        return fallback
    ts = os.path.getmtime(path)
    return datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()


# GSC priority shops: internal linking + homepage spotlight (P1/P4)
FEATURED_RAMEN_IDS = [
    "honke_daiichi-asahi_en",
    "menya_musashi_shinjuku_en",
    "ramen_shingen_en",
    "bankara_ramen_en",
    "muteppou_kyoto_en",
    "fuunji_shinjuku_en",
]

GUIDE_RELATED_SHOPS = {
    "regional_ramen_en": [
        "honke_daiichi-asahi_en",
        "ramen_shingen_en",
        "kitakata_ramen_bannai_en",
        "menya_musashi_shinjuku_en",
    ],
    "regional_ramen_ko": [
        "honke_daiichi-asahi_ko",
        "ramen_shingen_ko",
        "kitakata_ramen_bannai_ko",
    ],
    "tonkotsu_intensity_en": [
        "muteppou_kyoto_en",
        "menya_musashi_shinjuku_en",
        "bankara_ramen_en",
    ],
    "tonkotsu_intensity_ko": ["muteppou_kyoto_ko", "bankara_ramen_ko"],
    "tsukemen_art_en": ["fuunji_shinjuku_en"],
    "tsukemen_art_ko": ["fuunji_shinjuku_ko"],
    "ramen_etiquette_en": ["fuunji_shinjuku_en", "menya_musashi_shinjuku_en"],
    "chashu_styles_en": ["honke_daiichi-asahi_en", "bankara_ramen_en"],
}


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


try:
    from .family_sites import cross_links_for, inject_family_context
except ImportError:
    from family_sites import cross_links_for, inject_family_context

FAMILY_SITE_ID = "okramen"


@app.context_processor
def inject_site_url():
    lang = request.args.get("lang", "en") if request else "en"
    return {
        "site_url": SITE_URL,
        **inject_family_context(FAMILY_SITE_ID, lang),
    }

# --- Routes ---

@app.route('/')
def index():
    maps_api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    return render_template(
        "index.html",
        guides=CACHED_GUIDES,
        maps_api_key=maps_api_key,
        featured_ramens=_ramen_cards(FEATURED_RAMEN_IDS),
        crawl_ramen_links=_crawl_ramen_links(limit=60, lang="en"),
    )

@app.route('/api/ramens')
def api_ramens():
    _ensure_ramen_cache()
    payload = copy.deepcopy(CACHED_DATA)
    payload["ramens"] = [_public_ramen(r) for r in payload.get("ramens", [])]
    response = jsonify(payload)
    # Prevent raw API endpoints from being indexed as content pages.
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _ramen_base_id(item_id: str) -> str:
    if item_id.endswith("_en") or item_id.endswith("_ko"):
        return item_id.rsplit("_", 1)[0]
    return item_id


@app.route("/compare")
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
    for row in CACHED_DATA.get("ramens", []):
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


@app.route("/area/<slug>")
def area_hub(slug):
    area = ramen_hubs.AREAS.get(slug)
    if area is None:
        abort(404)
    lang = _hub_lang()
    _ensure_ramen_cache()
    rows = [r for r in ramen_hubs.shop_rows(CACHED_DATA.get("ramens", []), lang) if r["area"] == slug]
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


@app.route("/finder")
def ramen_finder():
    lang = _hub_lang()
    _ensure_ramen_cache()
    rows = ramen_hubs.shop_rows(CACHED_DATA.get("ramens", []), lang)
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

@app.route('/guide')
def guide_list_all():
    lang = request.args.get('lang', 'en')
    return render_template('guide_index.html', guides=CACHED_GUIDES, lang=lang)

@app.route('/guide/<guide_id>')
def guide_detail(guide_id):
    post = load_guide_post(GUIDE_DIR, guide_id, logger=logger)
    if post is None:
        return redirect(resolve_guide_redirect(guide_id), code=301)
    post = attach_seo_fields(post, "OKRamen Guide")
    content_html = render_guide_content(post)
    related_shops = _ramen_cards(GUIDE_RELATED_SHOPS.get(guide_id, []))
    share_ctx = share_context(SITE_URL, guide_id, post.get("title", "OKRamen Guide"), post.get("lang", "en"), f"/guide/{guide_id}")
    lang = post.get("lang", "en")
    try:
        from .a8_affiliate import a8_banners_context
    except ImportError:
        from a8_affiliate import a8_banners_context
    try:
        from .amazon_affiliate import amazon_context
    except ImportError:
        from amazon_affiliate import amazon_context
    return render_template(
        "guide_detail.html",
        post=post,
        content=content_html,
        related_shops=related_shops,
        cross_site_links=cross_links_for(FAMILY_SITE_ID, lang),
        **inject_family_context(FAMILY_SITE_ID, lang),
        **share_ctx,
        **a8_banners_context(lang=lang),
        **amazon_context(
            kind="instant" if "instant" in guide_id.lower() else "guide",
            lang=lang,
        ),
    )

@app.route('/ramen/<ramen_id>')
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
    try:
        from .a8_affiliate import a8_banners_context
    except ImportError:
        from a8_affiliate import a8_banners_context
    try:
        from .amazon_affiliate import amazon_context
    except ImportError:
        from amazon_affiliate import amazon_context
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
        **a8_banners_context(
            lang=lang,
            lat=post.get("lat"),
            lng=post.get("lng"),
        ),
        **amazon_context(kind="shop", lang=lang),
    )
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


@app.route('/social/<slug>.jpg')
def social_image(slug):
    """Serve ramen thumbnail on-site for OG/Twitter (1200×630 JPEG, no redirect)."""
    safe = re.sub(r"[^a-z0-9_-]", "", slug.lower())
    if not safe:
        abort(404)
    gcs_url = _gcs_image_url(f"{safe}.jpg")
    try:
        with urllib.request.urlopen(gcs_url, timeout=15) as resp:
            raw = resp.read()
            if not raw:
                abort(404)
    except Exception:
        abort(404)

    try:
        from PIL import Image, ImageOps

        img = Image.open(io.BytesIO(raw)).convert("RGB")
        data = _jpeg_bytes(ImageOps.fit(img, (1200, 630), Image.Resampling.LANCZOS))
    except Exception:
        data = raw

    return Response(
        data,
        mimetype="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )

@app.route('/static/images/<path:filename>')
def serve_images(filename):
    """이미지는 GCS가 기준 — okadmin 업로드 즉시 반영."""
    images_root = os.path.join(STATIC_DIR, 'images')
    if any(x in filename for x in ['favicon', 'apple-touch']):
        try:
            local_path = safe_join(images_root, filename)
        except ValueError:
            abort(404)
        if local_path and os.path.isfile(local_path):
            return send_file(local_path)
    url = f"https://storage.googleapis.com/ok-project-assets/okramen/{filename}"
    if request.query_string:
        url = f"{url}?{request.query_string.decode()}"
    return redirect(url, code=302)

@app.route('/robots.txt')
def robots_txt():
    return send_from_directory(STATIC_DIR, 'robots.txt')

@app.route('/ads.txt')
def ads_txt():
    return send_from_directory(STATIC_DIR, 'ads.txt', mimetype='text/plain')

@app.route('/sitemap.xml')
def sitemap_xml():
    """라멘/가이드 URL을 반영한 동적 사이트맵 생성."""
    host = SITE_URL
    pages = []
    now_iso = datetime.now(timezone.utc).date().isoformat()
    about_lastmod = _file_lastmod(os.path.join(BASE_DIR, "templates", "about.html"), now_iso)
    privacy_lastmod = _file_lastmod(os.path.join(BASE_DIR, "templates", "privacy.html"), now_iso)
    contact_lastmod = _file_lastmod(os.path.join(BASE_DIR, "templates", "contact.html"), now_iso)

    # 메인 및 정적 페이지
    pages.append({"loc": f"{host}/", "priority": "1.0", "changefreq": "daily", "lastmod": now_iso})
    pages.append({"loc": f"{host}/guide", "priority": "0.8", "changefreq": "daily", "lastmod": now_iso})
    pages.append({"loc": f"{host}/guide?lang=ko", "priority": "0.6", "changefreq": "daily", "lastmod": now_iso})
    pages.append({"loc": f"{host}/about.html", "priority": "0.4", "changefreq": "monthly", "lastmod": about_lastmod})
    pages.append({"loc": f"{host}/contact.html", "priority": "0.35", "changefreq": "yearly", "lastmod": contact_lastmod})
    pages.append({"loc": f"{host}/privacy.html", "priority": "0.3", "changefreq": "yearly", "lastmod": privacy_lastmod})

    # 도구 · 지역 허브
    hub_lastmod = _file_lastmod(os.path.join(BASE_DIR, "ramen_hubs.py"), now_iso)
    for suffix in ("", "?lang=ko"):
        pages.append({"loc": f"{host}/finder{suffix}", "priority": "0.8", "changefreq": "weekly", "lastmod": hub_lastmod})
        for area_slug in ramen_hubs.AREA_ORDER:
            pages.append({"loc": f"{host}/area/{area_slug}{suffix}", "priority": "0.85", "changefreq": "weekly", "lastmod": hub_lastmod})

    # 라멘 가게 페이지 (CACHED_DATA 기준; lastmod = md file mtime when present)
    if 'ramens' in CACHED_DATA:
        for ramen in CACHED_DATA['ramens']:
            link = ramen.get('link')
            if not link:
                continue
            ramen_id = ramen.get("id") or ""
            md_path = os.path.join(CONTENT_DIR, f"{ramen_id}.md") if ramen_id else ""
            fallback = _safe_iso_date(ramen.get("published"), now_iso)
            ramen_lastmod = _file_lastmod(md_path, fallback) if md_path else fallback
            priority = "0.85" if ramen_id in FEATURED_RAMEN_IDS else "0.7"
            pages.append({
                "loc": f"{host}{link}",
                "priority": priority,
                "changefreq": "weekly",
                "lastmod": ramen_lastmod,
            })

    # 가이드 페이지 (CACHED_GUIDES 기준)
    for lang in ['en', 'ko']:
        for guide in CACHED_GUIDES.get(lang, []):
            guide_id = guide.get('id')
            if not guide_id:
                continue
            md_path = os.path.join(GUIDE_DIR, f"{guide_id}.md")
            fallback = _safe_iso_date(guide.get("published"), now_iso)
            guide_lastmod = _file_lastmod(md_path, fallback)
            pages.append({"loc": f"{host}/guide/{guide_id}", "priority": "0.9", "changefreq": "weekly", "lastmod": guide_lastmod})

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for page in pages:
        lines.extend([
            "  <url>",
            f"    <loc>{escape(page['loc'])}</loc>",
            f"    <lastmod>{page['lastmod']}</lastmod>",
            f"    <changefreq>{page['changefreq']}</changefreq>",
            f"    <priority>{page['priority']}</priority>",
            "  </url>",
        ])
    lines.append("</urlset>")
    response = make_response("\n".join(lines))
    response.headers["Content-Type"] = "application/xml"
    return response

@app.route('/about.html')
def about():
    return render_template('about.html')

@app.route('/privacy.html')
def privacy():
    return render_template('privacy.html')

@app.route('/contact.html')
@app.route('/contact')
def contact():
    return render_template('contact.html')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=True)

# Anonymous visit log for Starful HQ「이용자 보기」
from pathlib import Path as _VisitPath
try:
    from visitkit.flask_api import register_visitlog as _register_visitlog
except ImportError:
    import sys as _sys
    _sys.path.insert(0, str(_VisitPath(__file__).resolve().parents[1]))
    from visitkit.flask_api import register_visitlog as _register_visitlog
_register_visitlog(app, site_id="okramen", db_path=_VisitPath(__file__).resolve().parents[1] / "data" / "visitlog.sqlite3")

