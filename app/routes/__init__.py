"""Route blueprint registration."""

from __future__ import annotations

from flask import Flask

from .guides import guides_bp
from .pages import pages_bp
from .ramen import ramen_bp
from .static_routes import static_bp


def register_routes(app: Flask) -> None:
    app.register_blueprint(static_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(guides_bp)
    app.register_blueprint(ramen_bp)
