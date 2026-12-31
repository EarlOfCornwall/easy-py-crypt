"""Atbash cipher: the alphabet is mirrored."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from ._utils import normalized_letters, translate_letters
from .base import Cipher, Proposal
from .registry import register_cipher

if TYPE_CHECKING:
    from ..analysis.scoring import LanguageScorer
    from ..languages.base import LanguageProfile


@register_cipher
@dataclass(frozen=True, kw_only=True)
class Atbash(Cipher):
    """Mirror letters within the alphabet: A ↔ Z, Б ↔ Я, and so on.

    >>> Atbash(language="en").encrypt("Hello!")
    'Svool!'
    """

    slug: ClassVar[str] = "atbash"
    name: ClassVar[str] = "Atbash cipher"
    summary: ClassVar[str] = "Replaces each letter with its mirror image in the alphabet."
    analyzable: ClassVar[bool] = True

    def _transform(self, text: str, profile: LanguageProfile) -> str:
        size = len(profile.alphabet)

        def mirror(letter_index: int, _position: int) -> str:
            return profile.alphabet[size - 1 - letter_index]

        return translate_letters(text, profile, mirror)

    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        return self._transform(text, profile)

    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        return self._transform(text, profile)

    @classmethod
    def _propose(
        cls,
        text: str,
        profile: LanguageProfile,
        scorer: LanguageScorer,
    ) -> Iterable[Proposal]:
        if not normalized_letters(text, profile):
            return
        cipher = cls(language=profile.code)
        yield Proposal(params={}, text=cipher._transform(text, profile), key_bits=0.0)
