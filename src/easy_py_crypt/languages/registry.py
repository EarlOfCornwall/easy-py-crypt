"""Language profile registry and script-based language resolution."""

from __future__ import annotations

from collections.abc import Iterable

from ..errors import AmbiguousLanguageError, LanguageNotDetectedError, UnknownLanguageError
from .base import LanguageProfile

_LANGUAGES: dict[str, LanguageProfile] = {}


def register_language(profile: LanguageProfile, *, replace: bool = False) -> LanguageProfile:
    """Register a language profile, making it available to all interfaces.

    Parameters
    ----------
    profile:
        A validated :class:`LanguageProfile`.
    replace:
        Allow replacing an already registered language with the same code.
    """
    if not isinstance(profile, LanguageProfile):
        raise TypeError("profile must be a LanguageProfile instance.")
    existing = _LANGUAGES.get(profile.code)
    if existing is not None and not replace:
        raise ValueError(f"Language {profile.code!r} is already registered.")
    _LANGUAGES[profile.code] = profile
    return profile


def get_language(code: str) -> LanguageProfile:
    """Return a registered language profile by code."""
    try:
        return _LANGUAGES[code]
    except KeyError:
        available = ", ".join(sorted(_LANGUAGES)) or "none"
        raise UnknownLanguageError(
            f"Unknown language {code!r}. Available languages: {available}."
        ) from None


def available_languages() -> tuple[LanguageProfile, ...]:
    """Return registered language profiles in registration order."""
    return tuple(_LANGUAGES.values())


def language_codes() -> tuple[str, ...]:
    return tuple(_LANGUAGES)


def matching_languages(text: str) -> list[LanguageProfile]:
    """Return profiles that share at least one letter with ``text``."""
    return [profile for profile in _LANGUAGES.values() if profile.contains_letters(text)]


def resolve_language(text: str, language: str = "auto") -> LanguageProfile:
    """Resolve an explicit or automatically detected language for one text.

    ``"auto"`` picks the only registered profile whose alphabet occurs in the
    text.  Mixed-script text requires an explicit language.
    """
    if language != "auto":
        return get_language(language)
    matches = matching_languages(text)
    if not matches:
        available = ", ".join(_LANGUAGES) or "none"
        raise LanguageNotDetectedError(
            "No supported language letters were found in the text. "
            f"Available languages: {available}."
        )
    if len(matches) > 1:
        raise AmbiguousLanguageError([profile.code for profile in matches])
    return matches[0]


def _ensure_languages(codes: Iterable[str], text: str) -> list[LanguageProfile]:
    profiles = [get_language(code) for code in codes]
    if not profiles:
        raise LanguageNotDetectedError("No languages were selected for analysis.")
    return [profile for profile in profiles if profile.contains_letters(text)]
