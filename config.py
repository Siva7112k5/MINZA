"""Application configuration for local development, testing, and serverless production."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _normalize_database_url(raw_url: str | None) -> str | None:
    """Normalize provider database URLs for SQLAlchemy + PyMySQL compatibility."""
    if not raw_url:
        return None
    url = raw_url.strip()
    if url.startswith("mysql://"):
        url = "mysql+pymysql://" + url[len("mysql://") :]
    return url


def _build_engine_options(database_url: str) -> dict:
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
    elif os.environ.get("MYSQL_SSL_REQUIRED", "").lower() in {"1", "true", "yes"}:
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

    _default_sqlite = f"sqlite:///{(BASE_DIR / 'instance' / 'minza_dev.db').as_posix()}"
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.environ.get("DATABASE_URL")) or _default_sqlite
    SQLALCHEMY_ENGINE_OPTIONS = _build_engine_options(SQLALCHEMY_DATABASE_URI)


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

    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_ENGINE_OPTIONS = (
        _build_engine_options(SQLALCHEMY_DATABASE_URI)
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
