"""Public result models for cipher analysis."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class ConfidenceLevel(StrEnum):
    """Coarse, human-friendly confidence label."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(frozen=True)
class Guess:
    """One ranked decryption hypothesis.

    Attributes
    ----------
    cipher:
        Cipher slug, or ``"plaintext"`` when the input already looks like text.
    cipher_name:
        Human-readable cipher name (English).
    params:
        Parameters for the cipher constructor, e.g. ``{"shift": 7}``.
    language:
        Language code used to score the decryption.
    text:
        Decrypted text (or the original input for the plaintext hypothesis).
    score:
        Language-likeness in bits per letter after subtracting the key
        complexity penalty.  Higher is better.
    confidence:
        Relative confidence in ``[0, 1]``.  It is computed from the margin to
        competing hypotheses and from how language-like the text is; it is a
        heuristic, not a calibrated probability.
    level:
        Coarse confidence label derived from ``confidence``.
    """

    cipher: str
    cipher_name: str
    params: dict[str, Any]
    language: str
    text: str
    score: float
    confidence: float
    level: ConfidenceLevel

    @property
    def is_plaintext(self) -> bool:
        return self.cipher == "plaintext"

    def to_dict(self) -> dict[str, Any]:
        return {
            "cipher": self.cipher,
            "cipher_name": self.cipher_name,
            "params": dict(self.params),
            "language": self.language,
            "text": self.text,
            "score": round(self.score, 6),
            "confidence": round(self.confidence, 6),
            "level": self.level.value,
        }


@dataclass(frozen=True)
class AnalysisReport:
    """Ranked hypotheses returned by :meth:`CipherGuesser.guess`."""

    text: str
    guesses: tuple[Guess, ...]

    @property
    def best(self) -> Guess | None:
        """The most likely guess, or ``None`` if there are no hypotheses."""
        return self.guesses[0] if self.guesses else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "guesses": [guess.to_dict() for guess in self.guesses],
            "best": self.best.to_dict() if self.best is not None else None,
        }
