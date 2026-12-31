"""High-level cipher detector."""

from __future__ import annotations

from collections.abc import Sequence

from ..ciphers import Cipher, available_ciphers, cipher_class
from ..errors import AnalysisNotSupportedError, InvalidParameterError
from ..languages import LanguageProfile, available_languages, get_language
from .engine import analyze_text
from .models import AnalysisReport


class CipherGuesser:
    """Detect the likely cipher and key for an unknown ciphertext.

    Parameters
    ----------
    languages:
        Language codes to try.  ``None`` (default) uses every registered
        language whose letters occur in the text.
    ciphers:
        Cipher slugs to try.  ``None`` (default) uses every registered
        cipher that supports automatic analysis.
    limit:
        Maximum number of ranked guesses to return.

    Examples
    --------
    >>> guesser = CipherGuesser(languages=["en"], ciphers=["caesar"])
    >>> report = guesser.guess("Khoor, zruog!")
    >>> report.best.params
    {'shift': 3}
    """

    def __init__(
        self,
        *,
        languages: Sequence[str] | None = None,
        ciphers: Sequence[str] | None = None,
        limit: int = 5,
    ) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise InvalidParameterError("limit must be a positive integer.")
        self.limit = limit

        if languages is None:
            self._language_profiles: tuple[LanguageProfile, ...] | None = None
            self._language_codes: tuple[str, ...] | None = None
        else:
            codes = tuple(dict.fromkeys(languages))
            if not codes:
                raise InvalidParameterError("languages must contain at least one language code.")
            for code in codes:
                get_language(code)
            self._language_codes = codes
            self._language_profiles = tuple(get_language(code) for code in codes)

        if ciphers is None:
            self._cipher_items = _all_analyzable_items()
        else:
            slugs = tuple(dict.fromkeys(ciphers))
            if not slugs:
                raise InvalidParameterError("ciphers must contain at least one cipher slug.")
            priorities = {cls.slug: index for index, cls in enumerate(available_ciphers())}
            items: list[tuple[type[Cipher], int]] = []
            for slug in slugs:
                cls = cipher_class(slug)
                if not cls.analyzable:
                    raise AnalysisNotSupportedError(
                        f"Cipher {slug!r} does not support automatic analysis."
                    )
                items.append((cls, priorities.get(slug, len(priorities))))
            self._cipher_items = tuple(items)

    def guess(self, text: str) -> AnalysisReport:
        """Analyze ``text`` and return ranked hypotheses."""
        profiles = (
            tuple(self._language_profiles)
            if self._language_profiles is not None
            else available_languages()
        )
        return analyze_text(
            text,
            profiles=profiles,
            cipher_items=self._cipher_items,
            limit=self.limit,
        )


def _all_analyzable_items() -> tuple[tuple[type[Cipher], int], ...]:
    return tuple((cls, index) for index, cls in enumerate(available_ciphers()) if cls.analyzable)


def guess(
    text: str,
    *,
    languages: Sequence[str] | None = None,
    ciphers: Sequence[str] | None = None,
    limit: int = 5,
) -> AnalysisReport:
    """Convenience wrapper around :class:`CipherGuesser`."""
    return CipherGuesser(languages=languages, ciphers=ciphers, limit=limit).guess(text)
