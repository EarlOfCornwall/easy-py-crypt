"""Cipher registry shared by the library, detector, CLI, and TUI."""

from __future__ import annotations

import re
from typing import Any

from ..errors import InvalidParameterError, UnknownCipherError
from .base import RESERVED_PARAMETER_NAMES, Cipher, CipherSpec

_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_CIPHERS: dict[str, type[Cipher]] = {}
_RESERVED_SLUGS = frozenset({"plaintext"})
_DISPLAY_ORDER = ("caesar", "atbash", "affine", "vigenere", "rail_fence", "substitution")


def _ordered_ciphers() -> tuple[type[Cipher], ...]:
    preferred = [_CIPHERS[slug] for slug in _DISPLAY_ORDER if slug in _CIPHERS]
    extras = [cls for slug, cls in _CIPHERS.items() if slug not in _DISPLAY_ORDER]
    return (*preferred, *extras)


def register_cipher(cls: type[Cipher], *, replace: bool = False) -> type[Cipher]:
    """Register a cipher class so every interface can discover it.

    The class must define ``slug``, ``name``, and ``summary``.  Parameters must
    be dataclass fields described with ``field(metadata=param(...))``.  Can be
    used as a decorator.
    """
    if not isinstance(cls, type) or not issubclass(cls, Cipher) or cls is Cipher:
        raise TypeError("register_cipher expects a concrete Cipher subclass.")
    if not _SLUG_RE.fullmatch(cls.slug):
        raise ValueError(f"Invalid cipher slug {cls.slug!r}: use lowercase letters, digits, '_'.")
    if cls.slug in _RESERVED_SLUGS:
        raise ValueError(f"Cipher slug {cls.slug!r} is reserved.")
    if not cls.name.strip() or not cls.summary.strip():
        raise ValueError(f"Cipher {cls.slug!r} must define a name and a summary.")
    spec = cls.spec()
    reserved = sorted(param.name for param in spec.params if param.name in RESERVED_PARAMETER_NAMES)
    if reserved:
        raise ValueError(
            f"Cipher {cls.slug!r} uses reserved parameter names: {', '.join(reserved)}."
        )
    existing = _CIPHERS.get(cls.slug)
    if existing is cls:
        return cls
    if existing is not None and not replace:
        raise ValueError(f"Cipher slug {cls.slug!r} is already registered by {existing.__name__}.")
    _CIPHERS[cls.slug] = cls
    return cls


def get_cipher(slug: str, **params: Any) -> Cipher:
    """Create a registered cipher by slug: ``get_cipher("caesar", shift=7)``."""
    try:
        cls = _CIPHERS[slug]
    except KeyError:
        available = ", ".join(cipher_slugs()) or "none"
        raise UnknownCipherError(
            f"Unknown cipher {slug!r}. Available ciphers: {available}."
        ) from None
    try:
        return cls(**params)
    except TypeError as exc:
        raise InvalidParameterError(f"Invalid parameters for cipher {slug!r}: {exc}") from exc


def cipher_class(slug: str) -> type[Cipher]:
    """Return a registered cipher class by slug."""
    try:
        return _CIPHERS[slug]
    except KeyError:
        available = ", ".join(cipher_slugs()) or "none"
        raise UnknownCipherError(
            f"Unknown cipher {slug!r}. Available ciphers: {available}."
        ) from None


def available_ciphers() -> tuple[type[Cipher], ...]:
    """Return registered cipher classes, built-ins in a stable display order."""
    return _ordered_ciphers()


def cipher_slugs() -> tuple[str, ...]:
    return tuple(cls.slug for cls in _ordered_ciphers())


def cipher_specs() -> tuple[CipherSpec, ...]:
    return tuple(cls.spec() for cls in _ordered_ciphers())


def analyzable_ciphers() -> tuple[type[Cipher], ...]:
    return tuple(cls for cls in _ordered_ciphers() if cls.analyzable)
