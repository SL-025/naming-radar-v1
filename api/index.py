"""Vercel entry point: exposes the Flask app as `app`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from naming_radar.webapp import app  # noqa: E402,F401
