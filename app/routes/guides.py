"""Guide list and guide pages."""

from __future__ import annotations

import logging

from flask import Blueprint, redirect, render_template, request

from ..amazon_affiliate import amazon_context
from ..config import FAMILY_SITE_ID, GUIDE_DIR, GUIDE_RELATED_SHOPS, SITE_URL
from ..family_sites import cross_links_for, inject_family_context
from ..guide_service import load_guide_post, render_guide_content
from ..legacy_redirects import resolve_guide_redirect
from ..pick_links import pick_links_context
from ..ramen_store import CACHED_GUIDES, _ramen_cards
from ..seo_service import attach_seo_fields, share_context

logger = logging.getLogger(__name__)
guides_bp = Blueprint("guides", __name__)


@guides_bp.route('/guide')
def guide_list_all():
    lang = request.args.get('lang', 'en')
    return render_template('guide_index.html', guides=CACHED_GUIDES, lang=lang)


@guides_bp.route('/guide/<guide_id>')
def guide_detail(guide_id):
    post = load_guide_post(GUIDE_DIR, guide_id, logger=logger)
    if post is None:
        return redirect(resolve_guide_redirect(guide_id), code=301)
    post = attach_seo_fields(post, "OKRamen Guide")
    content_html = render_guide_content(post)
    related_shops = _ramen_cards(GUIDE_RELATED_SHOPS.get(guide_id, []))
    share_ctx = share_context(SITE_URL, guide_id, post.get("title", "OKRamen Guide"), post.get("lang", "en"), f"/guide/{guide_id}")
    lang = post.get("lang", "en")
    return render_template(
        "guide_detail.html",
        post=post,
        content=content_html,
        related_shops=related_shops,
        cross_site_links=cross_links_for(FAMILY_SITE_ID, lang),
        **inject_family_context(FAMILY_SITE_ID, lang),
        **share_ctx,
        **pick_links_context(lang=lang),
        **amazon_context(
            kind="instant" if "instant" in guide_id.lower() else "guide",
            lang=lang,
        ),
    )
