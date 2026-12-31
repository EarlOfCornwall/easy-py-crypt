"""Vigenère cipher: a sequence of Caesar shifts derived from a keyword."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from math import log2
from typing import TYPE_CHECKING, ClassVar

from ..errors import InvalidKeyError, InvalidParameterError
from ..languages import get_language
from ._utils import normalized_letters, translate_letters
from .base import Cipher, Proposal, param
from .registry import register_cipher

if TYPE_CHECKING:
    from ..analysis.scoring import LanguageScorer
    from ..languages.base import LanguageProfile

MAX_KEY_LENGTH = 16
REFINE_PASSES = 2


@register_cipher
@dataclass(frozen=True, kw_only=True)
class Vigenere(Cipher):
    """Encrypt with a repeating keyword of alphabet-index shifts.

    >>> Vigenere(key="KEY", language="en").encrypt("ATTACKATDAWN")
    'KXRKGIKXBKAL'
    """

    key: str = field(
        metadata=param(
            "str",
            label="Key",
            help="A non-empty keyword made only of letters of the selected alphabet.",
            placeholder="KEY",
        )
    )

    slug: ClassVar[str] = "vigenere"
    name: ClassVar[str] = "Vigenère cipher"
    summary: ClassVar[str] = (
        "Repeats a keyword and shifts every letter by the alphabet index of the next key letter."
    )
    analyzable: ClassVar[bool] = True

    def __post_init__(self) -> None:
        super().__post_init__()
        if not isinstance(self.key, str):
            raise InvalidParameterError("key must be a string.")
        if not self.key:
            raise InvalidKeyError("Vigenère key must not be empty.")
        if self.language != "auto":
            _key_values(self.key, get_language(self.language))

    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        values = _key_values(self.key, profile)
        return _transform(text, profile, values, direction=1)

    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        values = _key_values(self.key, profile)
        return _transform(text, profile, values, direction=-1)

    @classmethod
    def _propose(
        cls,
        text: str,
        profile: LanguageProfile,
        scorer: LanguageScorer,
    ) -> Iterable[Proposal]:
        letters = normalized_letters(text, profile)
        length = len(letters)
        if length == 0:
            return
        alphabet = profile.alphabet
        size = len(alphabet)
        index = profile.index
        unigram_log = scorer.unigram_log
        stream = [index[ch] for ch in letters]
        key_bits_per_letter = log2(size)
        max_key_length = min(MAX_KEY_LENGTH, max(1, length // 2))

        for key_length in range(1, max_key_length + 1):
            key_values: list[int] = []
            for column in range(key_length):
                column_values = stream[column::key_length]
                best_shift = 0
                best_sum = float("-inf")
                for shift in range(size):
                    total = 0.0
                    for value in column_values:
                        total += unigram_log[(value - shift) % size]
                    if total > best_sum + 1e-12:
                        best_sum = total
                        best_shift = shift
                key_values.append(best_shift)

            if key_length > 1 and _minimal_period(key_values) < key_length:
                continue

            refined_values, refined_text = _refine_key(key_values, text, profile, scorer)
            if key_length > 1 and _minimal_period(refined_values) < key_length:
                continue

            key = "".join(alphabet[value] for value in refined_values)
            yield Proposal(
                params={"key": key},
                text=refined_text,
                key_bits=key_length * key_bits_per_letter,
            )


def _key_values(key: str, profile: LanguageProfile) -> list[int]:
    index = profile.index
    values: list[int] = []
    for ch in key:
        position = index.get(ch.lower())
        if position is None:
            raise InvalidKeyError(
                f"Vigenère key contains {ch!r}, which is not a letter of the "
                f"{profile.name} alphabet ({profile.alphabet})."
            )
        values.append(position)
    return values


def _transform(text: str, profile: LanguageProfile, values: list[int], *, direction: int) -> str:
    alphabet = profile.alphabet
    size = len(alphabet)
    key_length = len(values)

    def apply(letter_index: int, position: int) -> str:
        shift = values[position % key_length]
        return alphabet[(letter_index + direction * shift) % size]

    return translate_letters(text, profile, apply)


def _minimal_period(values: list[int]) -> int:
    length = len(values)
    for period in range(1, length + 1):
        if length % period == 0 and all(values[i] == values[i % period] for i in range(length)):
            return period
    return length


def _refine_key(
    key_values: list[int],
    text: str,
    profile: LanguageProfile,
    scorer: LanguageScorer,
) -> tuple[list[int], str]:
    """Greedy coordinate ascent on the full language score."""
    size = len(profile.alphabet)
    values = key_values.copy()
    current_text = _transform(text, profile, values, direction=-1)
    current_quality = scorer.score(current_text).quality
    for _ in range(REFINE_PASSES):
        improved = False
        for position in range(len(values)):
            original = values[position]
            best_value = original
            best_quality = current_quality
            best_text = current_text
            for shift in range(size):
                if shift == original:
                    continue
                values[position] = shift
                trial_text = _transform(text, profile, values, direction=-1)
                quality = scorer.score(trial_text).quality
                if quality > best_quality + 1e-9:
                    best_quality = quality
                    best_value = shift
                    best_text = trial_text
            values[position] = best_value
            if best_value != original:
                current_quality = best_quality
                current_text = best_text
                improved = True
        if not improved:
            break
    return values, current_text
