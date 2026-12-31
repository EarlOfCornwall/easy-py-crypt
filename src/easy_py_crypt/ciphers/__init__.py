"""Built-in ciphers and the cipher registry."""

from __future__ import annotations

from .affine import Affine
from .atbash import Atbash
from .base import Cipher, CipherSpec, ParamSpec, Proposal, param
from .caesar import Caesar
from .rail_fence import RailFence
from .registry import (
    analyzable_ciphers,
    available_ciphers,
    cipher_class,
    cipher_slugs,
    cipher_specs,
    get_cipher,
    register_cipher,
)
from .substitution import Substitution
from .vigenere import Vigenere

__all__ = [
    "Affine",
    "Atbash",
    "Caesar",
    "Cipher",
    "CipherSpec",
    "ParamSpec",
    "Proposal",
    "RailFence",
    "Substitution",
    "Vigenere",
    "analyzable_ciphers",
    "available_ciphers",
    "cipher_class",
    "cipher_slugs",
    "cipher_specs",
    "get_cipher",
    "param",
    "register_cipher",
]
