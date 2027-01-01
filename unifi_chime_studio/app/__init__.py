"""UniFi Chime Studio backend package."""

from __future__ import annotations

import re
from pathlib import Path

_FALLBACK_VERSION = "1.3.0"


def _load_app_version() -> str:
    """Read the app version directly from config.yaml as the single source of truth."""
    config_path = Path(__file__).resolve().parents[1] / "config.yaml"
    if config_path.exists():
        try:
            text = config_path.read_text(encoding="utf-8")
            match = re.search(r'(?m)^version:\s*["\']?([^"\'\s#]+)["\']?', text)
            if match:
                return match.group(1)
        except OSError:
            pass
    return _FALLBACK_VERSION


APP_VERSION: str = _load_app_version()
