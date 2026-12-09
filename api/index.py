"""Vercel serverless WSGI entry point."""

import html
import os
import re
import sys
import traceback
from pathlib import Path

# Ensure repository root is importable when Vercel invokes api/index.py
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _redact_secrets(text: str) -> str:
    """Mask embedded credentials in database URIs before displaying or logging."""
    return re.sub(r"://([^:@/\s]+):([^@/\s]+)@", r"://\1:***@", text)


try:
    from app import create_app

    app = create_app(os.environ.get("FLASK_CONFIG"))
except Exception as exc:
    from flask import Flask

    err_type = type(exc).__name__
    err_msg = _redact_secrets(str(exc))
    tb_redacted = _redact_secrets(traceback.format_exc())
    print(f"[MINZA startup error] {err_type}: {err_msg}\n{tb_redacted}", file=sys.stderr)

    app = Flask(__name__)

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def startup_error(path: str):
        return (
            "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            "<title>MINZA Startup Configuration</title>"
            "<style>body{font-family:system-ui,-apple-system,sans-serif;background:#f9fafb;color:#111827;padding:40px 20px;}"
            ".box{max-width:640px;margin:0 auto;background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:28px;}"
            "code{background:#f3f4f6;padding:2px 6px;border-radius:4px;font-size:13px;word-break:break-word;}"
            "</style></head><body><div class='box'>"
            "<h1 style='margin-top:0;font-size:20px;'>MINZA Startup Error</h1>"
            f"<p><strong>{html.escape(err_type)}:</strong> <code>{html.escape(err_msg)}</code></p>"
            "<p style='color:#4b5563;font-size:14px;'>Check your Vercel Project Settings &rarr; Environment Variables "
            "(<code>FLASK_CONFIG</code>, <code>SECRET_KEY</code>, <code>DATABASE_URL</code>, <code>AUTO_INIT_DB</code>) "
            "and check Vercel Deployment Logs for full details.</p>"
            "</div></body></html>",
            500,
        )
