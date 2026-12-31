"""Language profiles and registry.

Built-in languages live as JSON files in ``languages/data`` and are discovered
automatically.  Add a new ``*.json`` file with a valid profile to make the
language available everywhere, or call :func:`register_language` at runtime.
"""

from __future__ import annotations

import json
from importlib import resources

from .base import LanguageProfile
from .registry import (
    available_languages,
    get_language,
    language_codes,
    matching_languages,
    register_language,
    resolve_language,
)

__all__ = [
    "LanguageProfile",
    "available_languages",
    "get_language",
    "language_codes",
    "matching_languages",
    "register_language",
    "resolve_language",
]


def _load_builtin_languages() -> None:
    data_dir = resources.files(__package__).joinpath("data")
    for entry in sorted(data_dir.iterdir(), key=lambda item: item.name):
        if not entry.name.endswith(".json"):
            continue
        payload = json.loads(entry.read_text(encoding="utf-8"))
        register_language(LanguageProfile.from_dict(payload))


_load_builtin_languages()
