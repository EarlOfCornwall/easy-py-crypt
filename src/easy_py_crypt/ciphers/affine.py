"""Affine cipher: ``E(x) = (a*x + b) mod N``."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from math import gcd, log2
from typing import TYPE_CHECKING, ClassVar

from ..errors import InvalidKeyError, InvalidParameterError
from ._utils import normalized_letters, translate_letters
from .base import Cipher, Proposal, param
from .registry import register_cipher

if TYPE_CHECKING:
    from ..analysis.scoring import LanguageScorer
    from ..languages.base import LanguageProfile


@register_cipher
@dataclass(frozen=True, kw_only=True)
class Affine(Cipher):
    """Encrypt letters with a linear map modulo the alphabet size.

    ``a`` must be coprime to the alphabet size (26 or 33); otherwise the
    transformation cannot be inverted.  ``b`` is an arbitrary shift.

    >>> Affine(a=5, b=8, language="en").encrypt("affine cipher")
    'ihhwvc swfrcp'
    """

    a: int = field(
        default=5,
        metadata=param(
            "int",
            label="Multiplier (a)",
            help="Must be coprime to the alphabet size (26 for English, 33 for Russian).",
            minimum=1,
            maximum=32,
        ),
    )
    b: int = field(
        default=8,
        metadata=param(
            "int",
            label="Shift (b)",
            help="Added after multiplication; reduced modulo the alphabet size.",
            minimum=0,
            maximum=32,
        ),
    )

    slug: ClassVar[str] = "affine"
    name: ClassVar[str] = "Affine cipher"
    summary: ClassVar[str] = (
        "Maps each letter x to (a·x + b) mod N, where a is coprime to the alphabet size N."
    )
    analyzable: ClassVar[bool] = True

    def __post_init__(self) -> None:
        super().__post_init__()
        if isinstance(self.a, bool) or not isinstance(self.a, int):
            raise InvalidParameterError("a must be an integer.")
        if isinstance(self.b, bool) or not isinstance(self.b, int):
            raise InvalidParameterError("b must be an integer.")

    def _inverse_a(self, profile: LanguageProfile) -> int:
        size = len(profile.alphabet)
        a_mod = self.a % size
        if gcd(a_mod, size) != 1:
            raise InvalidKeyError(
                f"Affine multiplier a={self.a} is not coprime to the {profile.name} "
                f"alphabet size {size}; the key cannot be inverted."
            )
        return pow(a_mod, -1, size)

    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        size = len(profile.alphabet)
        alphabet = profile.alphabet
        a_mod = self.a % size
        b_mod = self.b % size

        def transform(letter_index: int, _position: int) -> str:
            return alphabet[(a_mod * letter_index + b_mod) % size]

        return translate_letters(text, profile, transform)

    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        size = len(profile.alphabet)
        alphabet = profile.alphabet
        inv = self._inverse_a(profile)
        b_mod = self.b % size

        def transform(letter_index: int, _position: int) -> str:
            return alphabet[(inv * (letter_index - b_mod)) % size]

        return translate_letters(text, profile, transform)

    @classmethod
    def _propose(
        cls,
        text: str,
        profile: LanguageProfile,
        scorer: LanguageScorer,
    ) -> Iterable[Proposal]:
        if not normalized_letters(text, profile):
            return
        alphabet = profile.alphabet
        size = len(alphabet)
        valid_a = [a for a in range(1, size) if gcd(a, size) == 1]
        key_bits = log2(len(valid_a) * size)
        for a in valid_a:
            if a == 1:
                # Identity and plain Caesar shifts are reported by those ciphers.
                continue
            inv = pow(a, -1, size)
            for b in range(size):
                if a == size - 1 and b == size - 1:
                    # Exact Atbash is reported by the keyless Atbash cipher.
                    continue
                table = [alphabet[(inv * (i - b)) % size] for i in range(size)]

                def transform(letter_index: int, _position: int, t: list[str] = table) -> str:
                    return t[letter_index]

                yield Proposal(
                    params={"a": a, "b": b},
                    text=translate_letters(text, profile, transform),
                    key_bits=key_bits,
                )
