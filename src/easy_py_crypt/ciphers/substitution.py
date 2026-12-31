"""Monoalphabetic substitution cipher with hill-climbing analysis."""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

from ..errors import InvalidKeyError, InvalidParameterError
from ..languages import available_languages, get_language
from ._utils import normalized_letters, translate_letters
from .base import Cipher, Proposal, param
from .registry import register_cipher

if TYPE_CHECKING:
    from ..analysis.scoring import LanguageScorer
    from ..languages.base import LanguageProfile

MAX_PROPOSALS = 5


@register_cipher
@dataclass(frozen=True, kw_only=True)
class Substitution(Cipher):
    """Replace each plaintext letter with a fixed permutation letter.

    ``key`` is the full ciphertext alphabet aligned with the plaintext
    alphabet: for English, key ``"bcdefghijklmnopqrstuvwxyza"`` is a Caesar
    shift by one.  Use :meth:`generate_key` to create a random key.

    >>> key = Substitution.generate_key("en", seed=7)
    >>> cipher = Substitution(key=key, language="en")
    >>> cipher.decrypt(cipher.encrypt("Meet me at noon!"))
    'Meet me at noon!'
    """

    key: str = field(
        metadata=param(
            "str",
            label="Key",
            help="Full permutation of the alphabet (26 letters for English, 33 for Russian).",
            placeholder="qwertyuiopasdfghjklzxcvbnm",
        )
    )

    slug: ClassVar[str] = "substitution"
    name: ClassVar[str] = "Monoalphabetic substitution"
    summary: ClassVar[str] = (
        "Replaces every letter with a fixed, secret permutation of the alphabet."
    )
    analyzable: ClassVar[bool] = True

    def __post_init__(self) -> None:
        super().__post_init__()
        if not isinstance(self.key, str):
            raise InvalidParameterError("key must be a string.")
        if not self.key:
            raise InvalidKeyError(
                "Substitution key must not be empty. "
                "Use Substitution.generate_key(language) to create one."
            )
        if self.language != "auto":
            _cipher_letters(self.key, get_language(self.language))
        else:
            lowered = self.key.lower()
            matches = any(
                len(lowered) == len(profile.alphabet) and set(lowered) == set(profile.alphabet)
                for profile in available_languages()
            )
            if not matches:
                raise InvalidKeyError(
                    "Substitution key must be a full permutation of a supported alphabet "
                    "(26 letters for English, 33 for Russian). "
                    "Use Substitution.generate_key(language) to create one."
                )

    @classmethod
    def generate_key(cls, language: str = "en", *, seed: int | None = None) -> str:
        """Return a random substitution key for ``language``."""
        profile = get_language(language)
        letters = list(profile.alphabet)
        random.Random(seed).shuffle(letters)
        return "".join(letters)

    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        cipher_letters = _cipher_letters(self.key, profile)

        def transform(letter_index: int, _position: int) -> str:
            return cipher_letters[letter_index]

        return translate_letters(text, profile, transform)

    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        cipher_letters = _cipher_letters(self.key, profile)
        inverse = [""] * len(profile.alphabet)
        for plain_index, cipher_letter in enumerate(cipher_letters):
            inverse[profile.index[cipher_letter]] = profile.alphabet[plain_index]

        def transform(letter_index: int, _position: int) -> str:
            return inverse[letter_index]

        return translate_letters(text, profile, transform)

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
        stream = [index[ch] for ch in letters]

        seed_bytes = hashlib.sha256(f"substitution:{profile.code}:{letters}".encode()).digest()
        rng = random.Random(int.from_bytes(seed_bytes[:8], "big"))
        restarts = 5 if length >= 80 else 4 if length >= 20 else 3
        search = _SubstitutionSearch(text, profile, scorer, stream)
        frequency_mapping = _frequency_mapping(stream, size, scorer.unigram_probs)

        solutions: dict[tuple[int, ...], float] = {}
        for run in range(restarts):
            if run == 0:
                mapping = frequency_mapping.copy()
            else:
                mapping = list(range(size))
                rng.shuffle(mapping)
            score, result = search.climb(mapping)
            marker = tuple(result)
            if marker not in solutions or score > solutions[marker]:
                solutions[marker] = score

        ranked = sorted(solutions.items(), key=lambda item: (-item[1], item[0]))[:MAX_PROPOSALS]
        key_bits = math.lgamma(size + 1) / math.log(2.0)
        for mapping_tuple, _score in ranked:
            mapping = list(mapping_tuple)
            inverse = [0] * size
            for cipher_index, plain_index in enumerate(mapping):
                inverse[plain_index] = cipher_index
            key = "".join(alphabet[cipher_index] for cipher_index in inverse)
            yield Proposal(
                params={"key": key},
                text=search.decode(mapping),
                key_bits=key_bits,
            )


def _cipher_letters(key: str, profile: LanguageProfile) -> list[str]:
    lowered = key.lower()
    alphabet = profile.alphabet
    size = len(alphabet)
    if len(lowered) != size or set(lowered) != set(alphabet):
        raise InvalidKeyError(
            f"Substitution key must be a permutation of the {profile.name} alphabet "
            f"({size} letters). Use Substitution.generate_key({profile.code!r})."
        )
    return list(lowered)


def _frequency_mapping(stream: list[int], size: int, unigram_probs: tuple[float, ...]) -> list[int]:
    """Seed mapping: most frequent cipher letters get most frequent plain letters."""
    counts = [0] * size
    for symbol in stream:
        counts[symbol] += 1
    cipher_order = sorted(range(size), key=lambda symbol: (-counts[symbol], symbol))
    plain_order = sorted(range(size), key=lambda symbol: (-unigram_probs[symbol], symbol))
    mapping = [0] * size
    for cipher_symbol, plain_symbol in zip(cipher_order, plain_order, strict=True):
        mapping[cipher_symbol] = plain_symbol
    return mapping


def _token_symbols(text: str, profile: LanguageProfile) -> dict[tuple[int, ...], int]:
    """Count ciphertext word tokens as tuples of alphabet indices."""
    index = profile.index
    counts: dict[tuple[int, ...], int] = {}
    token: list[int] = []
    for ch in text:
        symbol = index.get(ch.lower())
        if symbol is None:
            if token:
                key = tuple(token)
                counts[key] = counts.get(key, 0) + 1
                token = []
        else:
            token.append(symbol)
    if token:
        key = tuple(token)
        counts[key] = counts.get(key, 0) + 1
    return counts


class _SubstitutionSearch:
    """Incremental hill-climbing over the exact language score.

    The objective is ``letter_count * scorer.score(decoded).quality``: the
    interpolated character trigram log-likelihood plus the common-word
    coverage bonus.  Swapping the plaintext assignments of two cipher symbols
    only changes trigram terms and word tokens that touch those symbols, so
    each candidate swap is evaluated without rescoring the whole text.
    """

    def __init__(
        self,
        text: str,
        profile: LanguageProfile,
        scorer: LanguageScorer,
        stream: list[int],
    ) -> None:
        from ..analysis.scoring import WORD_WEIGHT

        self.text = text
        self.profile = profile
        self.scorer = scorer
        self.stream = stream
        self.length = len(stream)
        self.size = len(profile.alphabet)
        self.initial_log = scorer.unigram_log
        self.pair_log = scorer.bigram_pair_log
        self.triple_log = scorer.trigram_log
        self.word_weight = WORD_WEIGHT

        index = profile.index
        self.word_tuples = frozenset(
            tuple(index[letter] for letter in word) for word in scorer.word_set
        )
        self.token_counts = _token_symbols(text, profile)
        tokens_by_symbol: list[set[tuple[int, ...]]] = [set() for _ in range(self.size)]
        for token in self.token_counts:
            for symbol in set(token):
                tokens_by_symbol[symbol].add(token)
        self.tokens_by_symbol = [frozenset(tokens) for tokens in tokens_by_symbol]

        positions: list[list[int]] = [[] for _ in range(self.size)]
        for pos, symbol in enumerate(stream):
            positions[symbol].append(pos)
        term_ends: list[frozenset[int]] = []
        for symbol in range(self.size):
            ends: set[int] = set()
            for pos in positions[symbol]:
                for end in (pos, pos + 1, pos + 2):
                    if 2 <= end < self.length:
                        ends.add(end)
            term_ends.append(frozenset(ends))
        self.term_ends_by_symbol = term_ends
        self.first_symbol = stream[0]
        self.second_symbol = stream[1] if self.length >= 2 else -1

    def decode(self, mapping: list[int]) -> str:
        """Decode the original text with ``mapping[cipher_symbol] = plain_symbol``."""
        alphabet = self.profile.alphabet
        table = [alphabet[mapping[symbol]] for symbol in range(self.size)]

        def transform(letter_index: int, _position: int) -> str:
            return table[letter_index]

        return translate_letters(self.text, self.profile, transform)

    def _known_letters(self, mapping: list[int]) -> int:
        known = 0
        for token, count in self.token_counts.items():
            if tuple(mapping[symbol] for symbol in token) in self.word_tuples:
                known += len(token) * count
        return known

    def climb(self, mapping: list[int]) -> tuple[float, list[int]]:
        """Run steepest-ascent swaps until no improving swap remains."""
        stream = self.stream
        size = self.size
        length = self.length
        initial_log = self.initial_log
        pair_log = self.pair_log
        triple_log = self.triple_log
        first = self.first_symbol
        second = self.second_symbol

        lm_score = initial_log[mapping[first]]
        if length >= 2:
            lm_score += pair_log[mapping[first]][mapping[second]]
        for end in range(2, length):
            a = mapping[stream[end - 2]]
            b = mapping[stream[end - 1]]
            c = mapping[stream[end]]
            lm_score += triple_log[(a * size + b) * size + c]
        word_score = self.word_weight * self._known_letters(mapping)
        score = lm_score + word_score

        while True:
            best_gain = 1e-9
            best_pair: tuple[int, int] | None = None
            for x in range(size):
                mx = mapping[x]
                for y in range(x + 1, size):
                    my = mapping[y]
                    after = mapping.copy()
                    after[x], after[y] = my, mx
                    gain = 0.0
                    if first == x:
                        gain += initial_log[my] - initial_log[mx]
                    elif first == y:
                        gain += initial_log[mx] - initial_log[my]
                    if length >= 2 and (first in (x, y) or second in (x, y)):
                        gain += (
                            pair_log[after[first]][after[second]]
                            - pair_log[mapping[first]][mapping[second]]
                        )
                    for end in self.term_ends_by_symbol[x] | self.term_ends_by_symbol[y]:
                        a0 = stream[end - 2]
                        b0 = stream[end - 1]
                        c0 = stream[end]
                        gain += (
                            triple_log[(after[a0] * size + after[b0]) * size + after[c0]]
                            - triple_log[(mapping[a0] * size + mapping[b0]) * size + mapping[c0]]
                        )
                    if self.token_counts:
                        for token in self.tokens_by_symbol[x] | self.tokens_by_symbol[y]:
                            old_known = (
                                tuple(mapping[symbol] for symbol in token) in self.word_tuples
                            )
                            new_known = tuple(after[symbol] for symbol in token) in self.word_tuples
                            if old_known != new_known:
                                weight = len(token) * self.token_counts[token]
                                gain += self.word_weight * weight * (1 if new_known else -1)
                    if gain > best_gain:
                        best_gain = gain
                        best_pair = (x, y)
            if best_pair is None:
                break
            x, y = best_pair
            mapping[x], mapping[y] = mapping[y], mapping[x]
            score += best_gain
        return score, mapping
