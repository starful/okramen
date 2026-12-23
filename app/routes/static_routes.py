"""Images, robots.txt, ads.txt and the sitemap."""

from __future__ import annotations

import io
import os
import re
import urllib.request
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from flask import Blueprint, Response, abort, make_response, redirect, request, send_file, send_from_directory
from werkzeug.utils import safe_join

from .. import ramen_hubs, ramen_store
from ..config import (
    BASE_DIR,
    CONTENT_DIR,
    FEATURED_RAMEN_IDS,
    GCS_ASSET_PREFIX,
    GUIDE_DIR,
    SITE_URL,
    STATIC_DIR,
)
from ..ramen_store import CACHED_GUIDES

static_bp = Blueprint("static_routes", __name__)


def _gcs_image_url(filename: str) -> str:
    return f"https://storage.googleapis.com/ok-project-assets/{GCS_ASSET_PREFIX}/{filename}"


def _jpeg_bytes(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=78, optimize=True, progressive=True)
    return buf.getvalue()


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


@static_bp.route('/social/<slug>.jpg')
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


@static_bp.route('/static/images/<path:filename>')
def serve_images(filename):
    """이미지는 GCS가 기준 — 업로드 즉시 반영."""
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


@static_bp.route('/robots.txt')
def robots_txt():
    return send_from_directory(STATIC_DIR, 'robots.txt')


@static_bp.route('/ads.txt')
def ads_txt():
    return send_from_directory(STATIC_DIR, 'ads.txt', mimetype='text/plain')


@static_bp.route('/sitemap.xml')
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

    # 라멘 가게 페이지 (ramen_store.CACHED_DATA 기준; lastmod = md file mtime when present)
    if 'ramens' in ramen_store.CACHED_DATA:
        for ramen in ramen_store.CACHED_DATA['ramens']:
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
