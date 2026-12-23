"""OK Ramen Flask application."""

from flask import Flask, redirect, request
from flask_compress import Compress

from .config import FAMILY_SITE_ID, SITE_URL
from .family_sites import inject_family_context
from .reactions import reactions_bp
from .routes import register_routes

app = Flask(__name__)
Compress(app)

app.register_blueprint(reactions_bp)
register_routes(app)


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


@app.context_processor
def inject_site_url():
    lang = request.args.get("lang", "en") if request else "en"
    return {
        "site_url": SITE_URL,
        **inject_family_context(FAMILY_SITE_ID, lang),
    }


# Anonymous visit log for Starful HQ「이용자 보기」
from pathlib import Path as _VisitPath
try:
    from visitkit.flask_api import register_visitlog as _register_visitlog
except ImportError:
    import sys as _sys
    _sys.path.insert(0, str(_VisitPath(__file__).resolve().parents[1]))
    from visitkit.flask_api import register_visitlog as _register_visitlog
_register_visitlog(app, site_id="okramen", db_path=_VisitPath(__file__).resolve().parents[1] / "data" / "visitlog.sqlite3")
