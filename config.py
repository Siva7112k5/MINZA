"""Application configuration for local development, testing, and serverless production."""

from __future__ import annotations

import os
from datetime import timedelta
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _clean_env(name: str) -> str | None:
    """Read an environment variable and strip accidental whitespace or wrapping quotes."""
    val = os.environ.get(name)
    if val is None:
        return None
    cleaned = val.strip()
    if len(cleaned) >= 2 and (
        (cleaned[0] == '"' and cleaned[-1] == '"')
        or (cleaned[0] == "'" and cleaned[-1] == "'")
    ):
        cleaned = cleaned[1:-1].strip()
    return cleaned or None


def _normalize_database_url(raw_url: str | None) -> tuple[str | None, bool]:
    """Normalize provider database URLs and extract TLS intent for PyMySQL."""
    if not raw_url:
        return None, False
    url = raw_url.strip()
    if len(url) >= 2 and (
        (url[0] == '"' and url[-1] == '"') or (url[0] == "'" and url[-1] == "'")
    ):
        url = url[1:-1].strip()
    if url.startswith("mysql://"):
        url = "mysql+pymysql://" + url[len("mysql://") :]

    parsed = urlparse(url)
    if not parsed.query:
        return url, False

    ssl_requested = False
    clean_params = []
    for k, v in parse_qsl(parsed.query, keep_blank_values=True):
        kl = k.lower()
        if kl in {"ssl-mode", "ssl_mode", "sslmode", "sslaccept", "ssl"}:
            if v.lower() not in {"disabled", "disable", "false", "0"}:
                ssl_requested = True
            continue
        clean_params.append((k, v))

    cleaned_url = urlunparse(parsed._replace(query=urlencode(clean_params)))
    return cleaned_url, ssl_requested


def _build_engine_options(database_url: str, ssl_requested: bool = False) -> dict:
    """Return SQLAlchemy engine options tailored for MySQL serverless vs SQLite."""
    if database_url.startswith("sqlite"):
        return {"pool_pre_ping": True}

    options: dict = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "pool_size": 5,
        "max_overflow": 5,
    }
    ssl_ca = os.environ.get("MYSQL_SSL_CA")
    if ssl_ca:
        options["connect_args"] = {"ssl": {"ca": ssl_ca}}
    elif ssl_requested or os.environ.get("MYSQL_SSL_REQUIRED", "").lower() in {
        "1",
        "true",
        "yes",
    }:
        options["connect_args"] = {"ssl": {}}
    return options


class BaseConfig:
    """Shared defaults across all environments."""

    APP_NAME = "MINZA"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # Booking business rules
    MIN_LEAD_MINUTES = 0
    SLOT_STEP_MINUTES = 30
    ALLOWED_DURATIONS = (30, 60, 90, 120, 180)
    CHARGING_EFFICIENCY_FACTOR = 0.85


class DevelopmentConfig(BaseConfig):
    """Local development configuration with SQLite fallback."""

    DEBUG = True
    SECRET_KEY = os.environ.get("SECRET_KEY") or "minza-local-dev-secret-change-in-production"
    MINZA_ADMIN_NAME = os.environ.get("MINZA_ADMIN_NAME") or "MINZA Administrator"
    MINZA_ADMIN_EMAIL = os.environ.get("MINZA_ADMIN_EMAIL") or "admin@gmail.com"
    MINZA_ADMIN_PHONE = os.environ.get("MINZA_ADMIN_PHONE") or "+919842000001"
    MINZA_ADMIN_PASSWORD = os.environ.get("MINZA_ADMIN_PASSWORD") or "admin@123"

    _default_sqlite = f"sqlite:///{(BASE_DIR / 'instance' / 'minza_dev.db').as_posix()}"
    _dev_url, _dev_ssl = _normalize_database_url(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_DATABASE_URI = _dev_url or _default_sqlite
    SQLALCHEMY_ENGINE_OPTIONS = _build_engine_options(SQLALCHEMY_DATABASE_URI, _dev_ssl)


class TestingConfig(BaseConfig):
    """Automated test suite configuration."""

    TESTING = True
    DEBUG = False
    SECRET_KEY = "minza-test-secret-key"
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}


class ProductionConfig(BaseConfig):
    """Production / Vercel serverless configuration requiring external DB & secrets."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True

    SECRET_KEY = _clean_env("SECRET_KEY")
    MINZA_ADMIN_NAME = _clean_env("MINZA_ADMIN_NAME")
    MINZA_ADMIN_EMAIL = _clean_env("MINZA_ADMIN_EMAIL")
    MINZA_ADMIN_PHONE = _clean_env("MINZA_ADMIN_PHONE")
    MINZA_ADMIN_PASSWORD = _clean_env("MINZA_ADMIN_PASSWORD")
    _prod_url, _prod_ssl = _normalize_database_url(_clean_env("DATABASE_URL"))
    SQLALCHEMY_DATABASE_URI = _prod_url
    SQLALCHEMY_ENGINE_OPTIONS = (
        _build_engine_options(SQLALCHEMY_DATABASE_URI, _prod_ssl)
        if SQLALCHEMY_DATABASE_URI
        else {}
    )

    @classmethod
    def validate(cls) -> None:
        if not cls.SECRET_KEY:
            raise RuntimeError(
                "SECRET_KEY environment variable is required in production."
            )
        if not cls.SQLALCHEMY_DATABASE_URI:
            raise RuntimeError(
                "DATABASE_URL environment variable (MySQL) is required in production. "
                "Local SQLite is not persistent in serverless deployments."
            )


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def resolve_config_name() -> str:
    """Determine active config name from environment."""
    explicit = os.environ.get("FLASK_CONFIG") or os.environ.get("FLASK_ENV")
    if explicit and explicit.lower() in CONFIG_MAP:
        return explicit.lower()
    if os.environ.get("VERCEL"):
        return "production"
    return "development"
