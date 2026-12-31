"""Language-likeness scoring used by ciphers and the cipher detector.

The score is expressed in bits per letter (higher is more language-like) and
combines an interpolated character trigram model with the share of letters that
belong to frequent dictionary words.  The same score is comparable across
ciphers and languages because it is normalised per letter.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from ..languages.base import LanguageProfile

# Interpolation weights for the character language model.
W_UNIGRAM = 0.20
W_BIGRAM = 0.35
W_TRIGRAM = 0.45
SMOOTHING = 0.25

# Weight of the common-word coverage bonus (in bits per letter).
WORD_WEIGHT = 0.80


@dataclass(frozen=True)
class TextScore:
    """Breakdown of a language-likeness score."""

    quality: float
    lm_bpc: float
    word_coverage: float
    letter_count: int


class LanguageScorer:
    """Precomputed scoring tables for one :class:`LanguageProfile`."""

    def __init__(self, profile: LanguageProfile) -> None:
        self.profile = profile
        self.alphabet = profile.alphabet
        self.size = len(profile.alphabet)
        self.index = {letter: i for i, letter in enumerate(profile.alphabet)}
        n = self.size
        alph = self.alphabet

        uni_counts = [int(profile.unigrams.get(letter, 0)) for letter in alph]
        total_uni = sum(uni_counts)
        if total_uni <= 0:
            raise ValueError(f"Language {profile.code!r} has no unigram counts.")
        p1 = [(count + SMOOTHING) / (total_uni + SMOOTHING * n) for count in uni_counts]
        self.p1 = tuple(p1)
        self.unigram_probs = tuple(p1)

        prefix_bi = [0] * n
        bi_counts = [[0] * n for _ in range(n)]
        for bigram, count in profile.bigrams.items():
            a = self.index[bigram[0]]
            b = self.index[bigram[1]]
            bi_counts[a][b] += count
            prefix_bi[a] += count
        p2 = [
            [(bi_counts[a][b] + SMOOTHING) / (prefix_bi[a] + SMOOTHING * n) for b in range(n)]
            for a in range(n)
        ]
        self.p2 = tuple(tuple(row) for row in p2)

        p3 = [0.0] * (n * n * n)
        for a in range(n):
            for b in range(n):
                prefix = prefix_bi[a]  # approximation: each stored bigram can be extended
                base = (a * n + b) * n
                prefix_letters = alph[a] + alph[b]
                for c in range(n):
                    tri_count = profile.trigrams.get(prefix_letters + alph[c], 0)
                    p3[base + c] = (tri_count + SMOOTHING) / (prefix + SMOOTHING * n)
        self.p3 = tuple(p3)

        # Precomputed log-probabilities for the hill-climbing substitution
        # cracker.  They mirror the character model in ``score`` exactly, which
        # lets the cracker evaluate swaps incrementally.
        self.unigram_log = tuple(math.log2(value) for value in p1)
        self.bigram_pair_log = tuple(
            tuple(
                math.log2((W_UNIGRAM * p1[c] + W_BIGRAM * p2[prev][c]) / (W_UNIGRAM + W_BIGRAM))
                for c in range(n)
            )
            for prev in range(n)
        )
        self.trigram_log = tuple(
            math.log2(W_UNIGRAM * p1[c] + W_BIGRAM * p2[b][c] + W_TRIGRAM * p3[(a * n + b) * n + c])
            for a in range(n)
            for b in range(n)
            for c in range(n)
        )
        self.word_set = frozenset(profile.words)

        if profile.random_score is not None:
            self.random_score = float(profile.random_score)
        else:
            self.random_score = self._estimate_random_score()
        if profile.reference_score is not None:
            self.reference_score = float(profile.reference_score)
        else:
            self.reference_score = self.random_score + 2.0
        if self.reference_score <= self.random_score:
            self.reference_score = self.random_score + 0.5

    def _estimate_random_score(self) -> float:
        rng = random.Random(f"random-baseline:{self.profile.code}")
        samples = []
        length = 300
        for _ in range(8):
            letters = "".join(rng.choice(self.alphabet) for _ in range(length))
            samples.append(self._lm_bpc(letters))
        return sum(samples) / len(samples)

    def _lm_bpc(self, letters: str) -> float:
        """Character-model bits per letter for an already-filtered letter string."""
        idx = self.index
        p1, p2, p3 = self.p1, self.p2, self.p3
        n = self.size
        w1, w2, w3 = W_UNIGRAM, W_BIGRAM, W_TRIGRAM
        mix12 = w1 + w2
        total = 0.0
        prev2 = -1
        prev = -1
        count = 0
        log2 = math.log2
        for ch in letters:
            c = idx[ch]
            if prev < 0:
                p = p1[c]
            elif prev2 < 0:
                p = (w1 * p1[c] + w2 * p2[prev][c]) / mix12
            else:
                p = w1 * p1[c] + w2 * p2[prev][c] + w3 * p3[(prev2 * n + prev) * n + c]
            total += log2(p)
            prev2, prev = prev, c
            count += 1
        return total / count if count else float("-inf")

    def score(self, text: str) -> TextScore:
        """Score a piece of text whose punctuation and case are still present."""
        idx = self.index
        p1, p2, p3 = self.p1, self.p2, self.p3
        n = self.size
        w1, w2, w3 = W_UNIGRAM, W_BIGRAM, W_TRIGRAM
        mix12 = w1 + w2
        log2 = math.log2
        word_set = self.word_set

        total = 0.0
        letters = 0
        known_letters = 0
        token: list[str] = []
        token_len = 0
        prev2 = -1
        prev = -1

        def flush_token() -> None:
            nonlocal known_letters, token, token_len
            if token_len and "".join(token) in word_set:
                known_letters += token_len
            token = []
            token_len = 0

        for ch in text:
            low = ch.lower()
            c = idx.get(low)
            if c is None:
                flush_token()
                continue
            token.append(low)
            token_len += 1
            letters += 1
            if prev < 0:
                p = p1[c]
            elif prev2 < 0:
                p = (w1 * p1[c] + w2 * p2[prev][c]) / mix12
            else:
                p = w1 * p1[c] + w2 * p2[prev][c] + w3 * p3[(prev2 * n + prev) * n + c]
            total += log2(p)
            prev2, prev = prev, c
        flush_token()

        if letters == 0:
            return TextScore(float("-inf"), float("-inf"), 0.0, 0)
        lm_bpc = total / letters
        coverage = known_letters / letters
        return TextScore(lm_bpc + WORD_WEIGHT * coverage, lm_bpc, coverage, letters)

    def quality_factor(self, raw_quality: float) -> float:
        """Map a raw quality score to roughly 0 (random) .. 1 (natural text)."""
        span = self.reference_score - self.random_score
        value = (raw_quality - self.random_score) / span
        value = min(1.0, max(0.0, value))
        return value * value * (3.0 - 2.0 * value)
