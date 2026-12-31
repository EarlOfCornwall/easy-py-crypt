"""Ranking engine shared by cipher-specific cracking and the cipher detector."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from ..ciphers.base import Cipher
from ..errors import (
    AnalysisNotSupportedError,
    EmptyInputError,
    InvalidParameterError,
    LanguageNotDetectedError,
)
from ..languages import LanguageProfile, get_language, matching_languages
from .models import AnalysisReport, ConfidenceLevel, Guess
from .scoring import LanguageScorer

PLAINTEXT_SLUG = "plaintext"
PLAINTEXT_NAME = "Plaintext (no cipher)"

#: Temperature (in bits) that softens the relative-confidence softmax.
CONFIDENCE_TEMPERATURE = 6.0
HIGH_THRESHOLD = 0.80
MEDIUM_THRESHOLD = 0.50


@dataclass(frozen=True)
class _Candidate:
    cipher_cls: type[Cipher] | None
    cipher: str
    cipher_name: str
    params: dict[str, Any]
    profile: LanguageProfile
    text: str
    raw_quality: float
    adjusted: float
    letter_count: int
    priority: int


def _validate_limit(limit: int) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise InvalidParameterError("limit must be a positive integer.")


def _validate_text(text: str) -> None:
    if not isinstance(text, str):
        raise TypeError("text must be a string.")
    if not text.strip():
        raise EmptyInputError("Text is empty.")


def _confidence_level(confidence: float) -> ConfidenceLevel:
    if confidence >= HIGH_THRESHOLD:
        return ConfidenceLevel.HIGH
    if confidence >= MEDIUM_THRESHOLD:
        return ConfidenceLevel.MEDIUM
    return ConfidenceLevel.LOW


def _run_engine(
    text: str,
    profiles: Sequence[LanguageProfile],
    cipher_items: Sequence[tuple[type[Cipher], int]],
    *,
    include_plaintext: bool,
    limit: int,
) -> list[Guess]:
    scorers = {profile.code: LanguageScorer(profile) for profile in profiles}
    deduped: dict[tuple[str, str], _Candidate] = {}

    def consider(candidate: _Candidate) -> None:
        key = (
            candidate.profile.code,
            "".join(
                ch.lower() for ch in candidate.text if ch.lower() in candidate.profile.letter_set
            ),
        )
        if not key[1]:
            return
        existing = deduped.get(key)
        if existing is None:
            deduped[key] = candidate
            return
        better = candidate.adjusted > existing.adjusted + 1e-9
        tied = abs(candidate.adjusted - existing.adjusted) <= 1e-9
        if better or (tied and candidate.priority < existing.priority):
            deduped[key] = candidate

    for profile in profiles:
        scorer = scorers[profile.code]
        if include_plaintext:
            plain_score = scorer.score(text)
            if plain_score.letter_count:
                consider(
                    _Candidate(
                        cipher_cls=None,
                        cipher=PLAINTEXT_SLUG,
                        cipher_name=PLAINTEXT_NAME,
                        params={},
                        profile=profile,
                        text=text,
                        raw_quality=plain_score.quality,
                        adjusted=plain_score.quality,
                        letter_count=plain_score.letter_count,
                        priority=-1,
                    )
                )
        if not profile.contains_letters(text):
            continue
        for cipher_cls, priority in cipher_items:
            if not cipher_cls.analyzable:
                continue
            for proposal in cipher_cls._propose(text, profile, scorer):
                score = scorer.score(proposal.text)
                if score.letter_count == 0:
                    continue
                adjusted = score.quality - proposal.key_bits / score.letter_count
                consider(
                    _Candidate(
                        cipher_cls=cipher_cls,
                        cipher=cipher_cls.slug,
                        cipher_name=cipher_cls.name,
                        params=dict(proposal.params),
                        profile=profile,
                        text=proposal.text,
                        raw_quality=score.quality,
                        adjusted=adjusted,
                        letter_count=score.letter_count,
                        priority=priority,
                    )
                )

    candidates = list(deduped.values())
    if not candidates:
        return []
    candidates.sort(
        key=lambda c: (
            -c.adjusted,
            c.priority,
            c.profile.code,
            c.cipher,
            repr(sorted(c.params.items())),
        )
    )
    top = candidates[0]
    exponent = top.letter_count / CONFIDENCE_TEMPERATURE
    weights = [math.exp((candidate.adjusted - top.adjusted) * exponent) for candidate in candidates]
    total_weight = sum(weights)
    guesses: list[Guess] = []
    for candidate, weight in zip(candidates, weights, strict=True):
        posterior = weight / total_weight
        quality = scorers[candidate.profile.code].quality_factor(candidate.raw_quality)
        confidence = posterior * quality
        guesses.append(
            Guess(
                cipher=candidate.cipher,
                cipher_name=candidate.cipher_name,
                params=candidate.params,
                language=candidate.profile.code,
                text=candidate.text,
                score=candidate.adjusted,
                confidence=confidence,
                level=_confidence_level(confidence),
            )
        )
    return guesses[:limit]


def _profiles_for_analysis(
    text: str,
    language: str,
) -> list[LanguageProfile]:
    if language == "auto":
        matches = matching_languages(text)
        if not matches:
            raise LanguageNotDetectedError(
                "No letters of a supported language were found in the text."
            )
        return matches
    profile = get_language(language)
    if not profile.contains_letters(text):
        raise EmptyInputError(f"The text has no {profile.name} letters to analyze.")
    return [profile]


def crack_cipher(
    cipher_cls: type[Cipher],
    text: str,
    *,
    language: str = "auto",
    limit: int = 5,
) -> list[Guess]:
    """Implementation of :meth:`easy_py_crypt.Cipher.crack`."""
    _validate_text(text)
    _validate_limit(limit)
    if not cipher_cls.analyzable:
        raise AnalysisNotSupportedError(
            f"Cipher {cipher_cls.slug!r} does not support automatic analysis."
        )
    profiles = _profiles_for_analysis(text, language)
    return _run_engine(
        text,
        profiles,
        [(cipher_cls, 0)],
        include_plaintext=False,
        limit=limit,
    )


def analyze_text(
    text: str,
    *,
    profiles: Sequence[LanguageProfile],
    cipher_items: Sequence[tuple[type[Cipher], int]],
    limit: int,
) -> AnalysisReport:
    """Run the detector for the given profiles and ciphers."""
    _validate_text(text)
    _validate_limit(limit)
    active = [profile for profile in profiles if profile.contains_letters(text)]
    if not active:
        codes = ", ".join(profile.code for profile in profiles) or "none"
        raise LanguageNotDetectedError(
            f"No letters matching the selected languages ({codes}) were found in the text."
        )
    guesses = _run_engine(
        text,
        active,
        cipher_items,
        include_plaintext=True,
        limit=limit,
    )
    return AnalysisReport(text=text, guesses=tuple(guesses))
