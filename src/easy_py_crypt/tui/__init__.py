"""Interactive bilingual terminal interface."""

from __future__ import annotations

from .app import EasyCryptApp, run_tui
from .i18n import CATALOGS, detect_ui_language, normalize_ui_language, translate

__all__ = [
    "CATALOGS",
    "EasyCryptApp",
    "detect_ui_language",
    "normalize_ui_language",
    "run_tui",
    "translate",
]
