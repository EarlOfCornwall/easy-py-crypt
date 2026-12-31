"""Small shared helpers for classical cipher implementations."""

from __future__ import annotations

from collections.abc import Callable

from ..languages.base import LanguageProfile


def preserve_case(original: str, replacement: str) -> str:
    """Give ``replacement`` the case of the original character."""
    return replacement.upper() if original.isupper() else replacement


def translate_letters(
    text: str,
    profile: LanguageProfile,
    transform: Callable[[int, int], str],
) -> str:
    """Replace alphabet letters of ``text``, preserving case and punctuation.

    ``transform(letter_index, letter_position)`` returns the lowercase
    replacement.  ``letter_position`` counts only transformed letters.
    """
    index = profile.index
    out: list[str] = []
    position = 0
    for ch in text:
        letter_index = index.get(ch.lower())
        if letter_index is None:
            out.append(ch)
            continue
        out.append(preserve_case(ch, transform(letter_index, position)))
        position += 1
    return "".join(out)


def alphabet_letters(text: str, profile: LanguageProfile) -> list[tuple[int, str]]:
    """Return ``(original_position, lowercase_letter)`` for letters in the alphabet."""
    index = profile.index
    result: list[tuple[int, str]] = []
    for pos, ch in enumerate(text):
        low = ch.lower()
        if low in index:
            result.append((pos, low))
    return result


def normalized_letters(text: str, profile: LanguageProfile) -> str:
    """Return only alphabet letters in lowercase, keeping their order."""
    return "".join(ch.lower() for ch in text if ch.lower() in profile.letter_set)
