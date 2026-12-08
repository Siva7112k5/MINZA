"""Station discovery and detail blueprint package."""

from flask import Blueprint

stations_bp = Blueprint("stations", __name__)

from app.stations import routes  # noqa: E402, F401
