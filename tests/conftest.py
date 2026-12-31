"""Shared fixtures and helpers for the test suite."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from easy_py_crypt.ciphers import registry as cipher_registry
from easy_py_crypt.languages import registry as language_registry

DATA_DIR = Path(__file__).parent / "data"


@pytest.fixture(scope="session")
def corpus_en() -> str:
    """English sample corpus (five Wikipedia paragraphs, CC BY-SA 4.0)."""
    return (DATA_DIR / "corpus_en.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def corpus_ru() -> str:
    """Russian sample corpus (five Wikipedia paragraphs, CC BY-SA 4.0)."""
    return (DATA_DIR / "corpus_ru.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def sample_en(corpus_en: str) -> str:
    """A medium-length English text (two paragraphs, ~420 letters)."""
    return corpus_en.split("\n\n")[0]


@pytest.fixture(scope="session")
def sample_ru(corpus_ru: str) -> str:
    """A medium-length Russian text (first two paragraphs, ~440 letters)."""
    paragraphs = corpus_ru.split("\n\n")
    return paragraphs[0] + "\n\n" + paragraphs[1]


@pytest.fixture
def clean_registries(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Restore global cipher and language registries after a test."""
    monkeypatch.setattr(cipher_registry, "_CIPHERS", dict(cipher_registry._CIPHERS))
    monkeypatch.setattr(cipher_registry, "_DISPLAY_ORDER", tuple(cipher_registry._DISPLAY_ORDER))
    monkeypatch.setattr(language_registry, "_LANGUAGES", dict(language_registry._LANGUAGES))
    yield
