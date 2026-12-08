"""Flask application factory, error handlers, CLI commands, and blueprint registration."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import click
from flask import Flask, render_template

from app.extensions import csrf, db, login_manager, migrate
from app.models import User
from app.seed import ensure_admin_from_env, seed_demo_stations
from config import CONFIG_MAP, ProductionConfig, resolve_config_name


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the MINZA Flask application."""
    app = Flask(__name__, instance_relative_config=True)

    active_name = config_name or resolve_config_name()
    config_cls = CONFIG_MAP.get(active_name, CONFIG_MAP["development"])
    app.config.from_object(config_cls)

    if config_cls is ProductionConfig:
        ProductionConfig.validate()

    # Ensure instance directory exists for local SQLite development (skip read-only serverless FS)
    if (
        not os.environ.get("VERCEL")
        and app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///")
    ):
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register Blueprints
    from app.admin import admin_bp
    from app.auth import auth_bp
    from app.bookings import bookings_bp
    from app.main import main_bp
    from app.stations import stations_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(stations_bp)
    app.register_blueprint(bookings_bp)
    app.register_blueprint(admin_bp)

    # Register Error Handlers
    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(_err):
        try:
            db.session.rollback()
        except Exception:
            pass
        return render_template("errors/500.html"), 500

    # Register CLI commands
    _register_cli(app)

    # Auto-initialize local SQLite dev database or explicit AUTO_INIT_DB cold start
    running_alembic = any(arg == "db" for arg in sys.argv[1:])
    should_auto_init = (
        not running_alembic
        and os.environ.get("SKIP_AUTO_INIT") != "1"
        and (
            active_name == "development"
            or os.environ.get("AUTO_INIT_DB", "").lower() in {"1", "true", "yes"}
        )
    )
    if should_auto_init:
        with app.app_context():
            db.create_all()
            seed_demo_stations()
            ensure_admin_from_env()

    return app


def _register_cli(app: Flask) -> None:
    """Register database initialization and admin bootstrap commands."""

    @app.cli.command("init-db")
    def init_db_command():
        """Create database tables and seed Coimbatore demo stations."""
        db.create_all()
        created = seed_demo_stations()
        _, admin_msg = ensure_admin_from_env()
        click.echo(f"Database initialized. Seeded {created} demo stations.")
        click.echo(admin_msg)

    @app.cli.command("seed-db")
    def seed_db_command():
        """Seed Coimbatore demo stations if empty."""
        created = seed_demo_stations()
        click.echo(f"Seeded {created} demo stations.")

    @app.cli.command("create-admin")
    @click.option("--name", default="MINZA Administrator", help="Admin full name")
    @click.option("--email", prompt=True, help="Admin email address")
    @click.option("--phone", default="+919842000001", help="Admin phone number")
    @click.password_option(help="Admin password (min 8 chars)")
    def create_admin_command(name: str, email: str, phone: str, password: str):
        """Create an administrator account interactively."""
        normalized = email.strip().lower()
        if User.query.filter_by(email=normalized).first():
            click.echo(f"User {normalized} already exists.", err=True)
            raise SystemExit(1)
        if len(password) < 8:
            click.echo("Password must be at least 8 characters.", err=True)
            raise SystemExit(1)

        user = User(
            full_name=name.strip(),
            email=normalized,
            phone=phone.strip(),
            role="admin",
            is_active_account=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Created admin account: {normalized}")
