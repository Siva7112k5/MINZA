"""Vercel serverless WSGI entry point."""

import os
import sys
from pathlib import Path

# Ensure repository root is importable when Vercel invokes api/index.py
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app  # noqa: E402

try:
    app = create_app(os.environ.get("FLASK_CONFIG"))
except RuntimeError as exc:
    # Surface missing environment variable errors cleanly instead of opaque 500 FUNCTION_INVOCATION_FAILED
    from flask import Flask

    err_msg = str(exc)
    print(f"[MINZA startup configuration error] {err_msg}", file=sys.stderr)
    app = Flask(__name__)

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def config_error(path: str):
        return (
            f"<h1>MINZA Configuration Required</h1>"
            f"<p>{err_msg}</p>"
            f"<p>Add the required environment variables in Vercel Project Settings &rarr; Environment Variables and redeploy.</p>",
            500,
        )
