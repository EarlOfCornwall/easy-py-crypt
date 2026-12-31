"""Base class, parameter metadata, and proposals for classical ciphers."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import MISSING, dataclass, fields
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from ..errors import InvalidParameterError
from ..languages import LanguageProfile, get_language, resolve_language

if TYPE_CHECKING:
    from ..analysis.engine import Guess
    from ..analysis.scoring import LanguageScorer

ParamKind = Literal["int", "str"]

#: Parameter names that would clash with reserved CLI options.
RESERVED_PARAMETER_NAMES = frozenset(
    {"language", "input", "output", "json", "force", "help", "text", "ui_lang"}
)


def param(
    kind: ParamKind,
    *,
    label: str,
    help: str,
    minimum: int | None = None,
    maximum: int | None = None,
    placeholder: str | None = None,
) -> dict[str, Any]:
    """Describe a cipher parameter for CLI options, TUI forms, and docs."""
    return {
        "param": ParamSpec(
            name="",
            kind=kind,
            label=label,
            help=help,
            minimum=minimum,
            maximum=maximum,
            placeholder=placeholder,
        )
    }


@dataclass(frozen=True)
class ParamSpec:
    """Public description of one cipher parameter."""

    name: str
    kind: ParamKind
    label: str
    help: str
    minimum: int | None = None
    maximum: int | None = None
    placeholder: str | None = None
    default: Any = None
    required: bool = False


@dataclass(frozen=True)
class CipherSpec:
    """Public description of a cipher, used to build CLI options and TUI forms."""

    slug: str
    name: str
    summary: str
    params: tuple[ParamSpec, ...]
    analyzable: bool


@dataclass(frozen=True)
class Proposal:
    """A candidate decryption produced by a cipher's analyzer.

    ``params`` are constructor parameters for the cipher that would turn
    ``text`` back into the original ciphertext (for example ``{"shift": 7}``).
    ``key_bits`` is an estimate of the key's description length, used as a
    complexity penalty when candidates are ranked.
    """

    params: dict[str, Any]
    text: str
    key_bits: float = 0.0


@dataclass(frozen=True, kw_only=True)
class Cipher(ABC):
    """Base class for all ciphers.

    A cipher instance holds a configuration (key parameters and language).
    ``encrypt`` and ``decrypt`` transform strings, ``crack`` ranks keys for a
    ciphertext, and ``encrypt_file`` / ``decrypt_file`` create transformed
    copies of text files without touching the original.
    """

    language: str = "auto"

    slug: ClassVar[str] = ""
    name: ClassVar[str] = ""
    summary: ClassVar[str] = ""
    analyzable: ClassVar[bool] = False

    def __post_init__(self) -> None:
        if not isinstance(self.language, str):
            raise InvalidParameterError("language must be a language code or 'auto'.")
        if self.language != "auto":
            get_language(self.language)

    @classmethod
    def spec(cls) -> CipherSpec:
        """Return the public description of this cipher and its parameters."""
        if not cls.slug:
            raise ValueError(f"{cls.__name__} does not define a slug.")
        param_specs: list[ParamSpec] = []
        for dc_field in fields(cls):
            if dc_field.name == "language":
                continue
            meta = dc_field.metadata.get("param")
            if not isinstance(meta, ParamSpec):
                raise ValueError(f"Parameter {dc_field.name!r} has no metadata=param(...).")
            has_default = dc_field.default is not MISSING
            default = dc_field.default if has_default else None
            param_specs.append(
                ParamSpec(
                    name=dc_field.name,
                    kind=meta.kind,
                    label=meta.label,
                    help=meta.help,
                    minimum=meta.minimum,
                    maximum=meta.maximum,
                    placeholder=meta.placeholder,
                    default=default,
                    required=not has_default and dc_field.default_factory is MISSING,
                )
            )
        return CipherSpec(
            slug=cls.slug,
            name=cls.name,
            summary=cls.summary,
            params=tuple(param_specs),
            analyzable=cls.analyzable,
        )

    @classmethod
    def _propose(
        cls,
        text: str,
        profile: LanguageProfile,
        scorer: LanguageScorer,
    ) -> Iterable[Proposal]:
        """Yield candidate decryptions. Built-in ciphers override this method."""
        return ()

    @classmethod
    def crack(
        cls,
        text: str,
        *,
        language: str = "auto",
        limit: int = 5,
    ) -> list[Guess]:
        """Rank key variants that decrypt ``text`` with this cipher.

        Returns up to ``limit`` :class:`~easy_py_crypt.Guess` objects sorted
        from most to least likely.  ``params`` of each guess can be passed to
        the cipher constructor.
        """
        from ..analysis.engine import crack_cipher

        return crack_cipher(cls, text, language=language, limit=limit)

    def encrypt(self, text: str) -> str:
        """Encrypt ``text``, preserving case and characters outside the alphabet."""
        if not isinstance(text, str):
            raise TypeError("text must be a string.")
        profile = resolve_language(text, self.language)
        return self._encrypt(text, profile)

    def decrypt(self, text: str) -> str:
        """Decrypt ``text``, preserving case and characters outside the alphabet."""
        if not isinstance(text, str):
            raise TypeError("text must be a string.")
        profile = resolve_language(text, self.language)
        return self._decrypt(text, profile)

    def encrypt_file(
        self,
        source: str | os.PathLike[str],
        destination: str | os.PathLike[str] | None = None,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Encrypt a UTF-8 text file into a copy and return the copy's path.

        With no ``destination``, ``notes.txt`` becomes ``notes.encrypted.txt``.
        The source file is never modified; writing onto it is refused.
        """
        from ..files import transform_file

        return transform_file(
            self.encrypt, source, destination, marker="encrypted", overwrite=overwrite
        )

    def decrypt_file(
        self,
        source: str | os.PathLike[str],
        destination: str | os.PathLike[str] | None = None,
        *,
        overwrite: bool = False,
    ) -> Path:
        """Decrypt a UTF-8 text file into a copy and return the copy's path.

        With no ``destination``, ``notes.enc.txt`` becomes
        ``notes.enc.decrypted.txt``.  The source file is never modified.
        """
        from ..files import transform_file

        return transform_file(
            self.decrypt, source, destination, marker="decrypted", overwrite=overwrite
        )

    @abstractmethod
    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        raise NotImplementedError

    @abstractmethod
    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        raise NotImplementedError


__all__ = [
    "RESERVED_PARAMETER_NAMES",
    "Cipher",
    "CipherSpec",
    "ParamSpec",
    "Proposal",
    "param",
]
