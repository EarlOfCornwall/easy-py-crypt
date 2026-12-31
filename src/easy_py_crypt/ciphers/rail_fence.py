"""Rail Fence (zigzag) transposition cipher over letters only."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from math import log2
from typing import TYPE_CHECKING, ClassVar

from ..errors import InvalidParameterError
from ._utils import normalized_letters
from .base import Cipher, Proposal, param
from .registry import register_cipher

if TYPE_CHECKING:
    from ..analysis.scoring import LanguageScorer
    from ..languages.base import LanguageProfile

MAX_ANALYZED_RAILS = 8


@register_cipher
@dataclass(frozen=True, kw_only=True)
class RailFence(Cipher):
    """Write letters in a zigzag over ``rails`` rows and read row by row.

    Only letters are rearranged: spaces, punctuation, digits, and line breaks
    keep their positions, which makes the cipher convenient for formatted text
    and files.

    >>> RailFence(rails=3, language="en").encrypt("WEAREDISCOVEREDFLEEATONCE")
    'WECRLTEERDSOEEFEAOCAIVDEN'
    """

    rails: int = field(
        default=3,
        metadata=param(
            "int",
            label="Rails",
            help="Number of zigzag rows (at least 2).",
            minimum=2,
            maximum=16,
        ),
    )

    slug: ClassVar[str] = "rail_fence"
    name: ClassVar[str] = "Rail Fence cipher"
    summary: ClassVar[str] = (
        "Writes letters in a zigzag across several rails and reads them row by row."
    )
    analyzable: ClassVar[bool] = True

    def __post_init__(self) -> None:
        super().__post_init__()
        if isinstance(self.rails, bool) or not isinstance(self.rails, int):
            raise InvalidParameterError("rails must be an integer.")
        if self.rails < 2:
            raise InvalidParameterError("rails must be at least 2.")

    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        return _encrypt_text(text, profile, self.rails)

    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        return _decrypt_text(text, profile, self.rails)

    @classmethod
    def _propose(
        cls,
        text: str,
        profile: LanguageProfile,
        scorer: LanguageScorer,
    ) -> Iterable[Proposal]:
        letters = normalized_letters(text, profile)
        length = len(letters)
        if length < 3:
            return
        candidates = list(range(2, min(MAX_ANALYZED_RAILS, length - 1) + 1))
        if not candidates:
            return
        key_bits = log2(len(candidates))
        for rails in candidates:
            yield Proposal(
                params={"rails": rails},
                text=_decrypt_text(text, profile, rails),
                key_bits=key_bits,
            )


def _rail_indices(length: int, rails: int) -> list[int]:
    if rails <= 1:
        return [0] * length
    cycle = 2 * rails - 2
    result: list[int] = []
    for position in range(length):
        step = position % cycle
        result.append(step if step < rails else cycle - step)
    return result


def _letter_positions(text: str, profile: LanguageProfile) -> list[int]:
    letters = profile.letter_set
    return [pos for pos, ch in enumerate(text) if ch.lower() in letters]


def _encrypt_text(text: str, profile: LanguageProfile, rails: int) -> str:
    positions = _letter_positions(text, profile)
    length = len(positions)
    if length < 2:
        return text
    pattern = _rail_indices(length, rails)
    buckets: list[list[str]] = [[] for _ in range(rails)]
    for position, rail in zip(positions, pattern, strict=True):
        buckets[rail].append(text[position])
    ordered = [letter for bucket in buckets for letter in bucket]
    out = list(text)
    for position, letter in zip(positions, ordered, strict=True):
        out[position] = letter
    return "".join(out)


def _decrypt_text(text: str, profile: LanguageProfile, rails: int) -> str:
    positions = _letter_positions(text, profile)
    length = len(positions)
    if length < 2:
        return text
    pattern = _rail_indices(length, rails)
    counts = [0] * rails
    for rail in pattern:
        counts[rail] += 1
    cipher_letters = [text[position] for position in positions]
    buckets: list[list[str]] = []
    start = 0
    for count in counts:
        buckets.append(cipher_letters[start : start + count])
        start += count
    pointers = [0] * rails
    original: list[str] = []
    for rail in pattern:
        original.append(buckets[rail][pointers[rail]])
        pointers[rail] += 1
    out = list(text)
    for position, letter in zip(positions, original, strict=True):
        out[position] = letter
    return "".join(out)
