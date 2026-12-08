"""Vercel serverless WSGI entry point."""

import os
import sys
from pathlib import Path

# Ensure repository root is importable when Vercel invokes api/index.py
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app  # noqa: E402

app = create_app(os.environ.get("FLASK_CONFIG"))
