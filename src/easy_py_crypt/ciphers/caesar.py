"""Caesar cipher: every letter is shifted by a fixed offset."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from math import log2
from typing import TYPE_CHECKING, ClassVar

from ..errors import InvalidParameterError
from ._utils import normalized_letters, translate_letters
from .base import Cipher, Proposal, param
from .registry import register_cipher

if TYPE_CHECKING:
    from ..analysis.scoring import LanguageScorer
    from ..languages.base import LanguageProfile


@register_cipher
@dataclass(frozen=True, kw_only=True)
class Caesar(Cipher):
    """Shift every letter by ``shift`` positions in the selected alphabet.

    >>> Caesar(shift=3).encrypt("Hello, world!")
    'Khoor, zruog!'
    """

    shift: int = field(
        default=3,
        metadata=param(
            "int",
            label="Shift",
            help="Number of alphabet positions each letter moves forward.",
            minimum=1,
            maximum=32,
        ),
    )

    slug: ClassVar[str] = "caesar"
    name: ClassVar[str] = "Caesar cipher"
    summary: ClassVar[str] = (
        "Shifts every letter forward by a fixed number of positions in the alphabet."
    )
    analyzable: ClassVar[bool] = True

    def __post_init__(self) -> None:
        super().__post_init__()
        if isinstance(self.shift, bool) or not isinstance(self.shift, int):
            raise InvalidParameterError("shift must be an integer.")

    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        return _shift_text(text, profile, self.shift)

    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        return _shift_text(text, profile, -self.shift)

    @classmethod
    def _propose(
        cls,
        text: str,
        profile: LanguageProfile,
        scorer: LanguageScorer,
    ) -> Iterable[Proposal]:
        size = len(profile.alphabet)
        if not normalized_letters(text, profile):
            return
        key_bits = log2(size)
        for shift in range(size):
            yield Proposal(
                params={"shift": shift},
                text=_shift_text(text, profile, -shift),
                key_bits=key_bits,
            )


def _shift_text(text: str, profile: LanguageProfile, shift: int) -> str:
    alphabet = profile.alphabet
    size = len(alphabet)

    def transform(letter_index: int, _position: int) -> str:
        return alphabet[(letter_index + shift) % size]

    return translate_letters(text, profile, transform)
