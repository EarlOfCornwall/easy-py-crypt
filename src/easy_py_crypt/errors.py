"""Exceptions raised by :mod:`easy_py_crypt`."""

from __future__ import annotations


class EasyCryptError(Exception):
    """Base class for all library-specific errors."""


class UnknownCipherError(EasyCryptError):
    """Raised when a cipher slug is not registered."""


class AnalysisNotSupportedError(EasyCryptError):
    """Raised when automatic analysis is requested for a cipher without an analyzer."""


class UnknownLanguageError(EasyCryptError):
    """Raised when a language code is not registered."""


class LanguageNotDetectedError(EasyCryptError):
    """Raised when automatic detection cannot find a supported language in the text."""


class AmbiguousLanguageError(EasyCryptError):
    """Raised when automatic detection finds more than one possible language."""

    def __init__(self, matches: list[str], message: str | None = None) -> None:
        self.matches = matches
        if message is None:
            codes = ", ".join(matches)
            message = (
                f"Multiple languages match the text ({codes}). "
                "Pass an explicit language=... to choose one."
            )
        super().__init__(message)


class InvalidParameterError(EasyCryptError, ValueError):
    """Raised when a cipher parameter is invalid."""


class InvalidKeyError(InvalidParameterError):
    """Raised when a cipher key is malformed for the selected language."""


class EmptyInputError(EasyCryptError, ValueError):
    """Raised when the input has no letters that can be analysed."""


class FileOperationError(EasyCryptError):
    """Raised when reading or writing a text file fails."""


class OutputExistsError(FileOperationError):
    """Raised when the destination file already exists and overwriting is disabled."""


class SameFileError(FileOperationError):
    """Raised when source and destination point to the same file."""
