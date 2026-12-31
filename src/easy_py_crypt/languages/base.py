"""Language profile model.

A language profile bundles everything the ciphers and the analyzer need to know
about a language: its alphabet, letter and n-gram counts, and a list of common
words.  Built-in profiles are plain JSON files; third-party profiles can be
created from a dictionary or a file and registered at runtime.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from types import MappingProxyType
from typing import Any

_CODE_RE = re.compile(r"^[a-z][a-z0-9_-]{1,15}$")


def _readonly_counts(values: Mapping[str, int], label: str) -> Mapping[str, int]:
    result: dict[str, int] = {}
    for key, value in values.items():
        if not isinstance(key, str) or not key:
            raise ValueError(f"{label}: keys must be non-empty strings.")
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{label}[{key!r}]: counts must be non-negative integers.")
        result[key] = value
    return MappingProxyType(result)


@dataclass(frozen=True)
class LanguageProfile:
    """Statistical and alphabetic description of one language.

    ``alphabet`` is a lowercase string with unique characters.  All characters
    must have a single-character uppercase form so that ciphers can preserve
    letter case.
    """

    code: str
    name: str
    native_name: str
    alphabet: str
    unigrams: Mapping[str, int] = field(default_factory=dict, repr=False, compare=False)
    bigrams: Mapping[str, int] = field(default_factory=dict, repr=False, compare=False)
    trigrams: Mapping[str, int] = field(default_factory=dict, repr=False, compare=False)
    words: Mapping[str, int] = field(default_factory=dict, repr=False, compare=False)
    source: str = ""
    license: str = ""
    reference_score: float | None = None
    random_score: float | None = None

    def __post_init__(self) -> None:
        if not _CODE_RE.fullmatch(self.code):
            raise ValueError(
                f"Language code must match ^[a-z][a-z0-9_-]{{1,15}}$ (got {self.code!r})."
            )
        if not self.name.strip() or not self.native_name.strip():
            raise ValueError("Language name and native_name must not be empty.")
        if not isinstance(self.alphabet, str) or len(self.alphabet) < 2:
            raise ValueError("Alphabet must contain at least two letters.")
        letters = list(self.alphabet)
        if len(set(letters)) != len(letters):
            raise ValueError("Alphabet letters must be unique.")
        for letter in letters:
            if letter != letter.lower() or len(letter) != 1:
                raise ValueError(
                    f"Alphabet letters must be single lowercase characters: {letter!r}."
                )
            if len(letter.upper()) != 1:
                raise ValueError(f"Letter {letter!r} has no single-character uppercase form.")
        allowed = set(letters)

        unigrams = _readonly_counts(self.unigrams, "unigrams")
        if not unigrams:
            raise ValueError("unigrams must not be empty.")
        if set(unigrams) - allowed:
            raise ValueError("unigrams contain characters outside the alphabet.")
        bigrams = _readonly_counts(self.bigrams, "bigrams")
        for key in bigrams:
            if len(key) != 2 or set(key) - allowed:
                raise ValueError(f"Invalid bigram key: {key!r}.")
        trigrams = _readonly_counts(self.trigrams, "trigrams")
        for key in trigrams:
            if len(key) != 3 or set(key) - allowed:
                raise ValueError(f"Invalid trigram key: {key!r}.")
        words = _readonly_counts(self.words, "words")
        for key in words:
            if not key or set(key) - allowed:
                raise ValueError(f"Invalid word key: {key!r}.")

        object.__setattr__(self, "unigrams", unigrams)
        object.__setattr__(self, "bigrams", bigrams)
        object.__setattr__(self, "trigrams", trigrams)
        object.__setattr__(self, "words", words)

    @cached_property
    def index(self) -> Mapping[str, int]:
        """Map each alphabet letter to its position."""
        return MappingProxyType({letter: i for i, letter in enumerate(self.alphabet)})

    @cached_property
    def letter_set(self) -> frozenset[str]:
        return frozenset(self.alphabet)

    def count_letters(self, text: str) -> int:
        """Count characters of ``text`` that belong to this profile's alphabet."""
        letters = self.letter_set
        return sum(1 for ch in text if ch.lower() in letters)

    def contains_letters(self, text: str) -> bool:
        return self.count_letters(text) > 0

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> LanguageProfile:
        """Build and validate a profile from a JSON-like mapping."""
        required = ("code", "name", "native_name", "alphabet", "unigrams")
        missing = [key for key in required if key not in data]
        if missing:
            raise ValueError(f"Language profile is missing fields: {', '.join(missing)}.")
        reference = data.get("reference_score")
        random = data.get("random_score")
        return cls(
            code=str(data["code"]),
            name=str(data["name"]),
            native_name=str(data["native_name"]),
            alphabet=str(data["alphabet"]),
            unigrams=data["unigrams"],
            bigrams=data.get("bigrams") or {},
            trigrams=data.get("trigrams") or {},
            words=data.get("words") or {},
            source=str(data.get("source", "")),
            license=str(data.get("license", "")),
            reference_score=float(reference) if reference is not None else None,
            random_score=float(random) if random is not None else None,
        )

    @classmethod
    def from_file(cls, path: str | Path) -> LanguageProfile:
        """Load a profile from a UTF-8 JSON file."""
        with Path(path).open(encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, Mapping):
            raise ValueError("Language profile JSON must contain an object.")
        return cls.from_dict(data)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "code": self.code,
            "name": self.name,
            "native_name": self.native_name,
            "alphabet": self.alphabet,
            "unigrams": dict(self.unigrams),
            "bigrams": dict(self.bigrams),
            "trigrams": dict(self.trigrams),
            "words": dict(self.words),
            "source": self.source,
            "license": self.license,
            "reference_score": self.reference_score,
            "random_score": self.random_score,
        }
