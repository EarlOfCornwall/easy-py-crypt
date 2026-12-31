"""easy-py-crypt: classical ciphers and automatic cryptanalysis.

Quick example::

    from easy_py_crypt import Caesar, CipherGuesser

    secret = Caesar(shift=7, language="ru").encrypt("Привет, мир!")
    report = CipherGuesser(languages=["ru"]).guess(secret)
    print(report.best.params, report.best.text)
"""

from __future__ import annotations

__version__ = "0.1.0"

from .analysis import AnalysisReport, CipherGuesser, ConfidenceLevel, Guess, guess
from .ciphers import (
    Affine,
    Atbash,
    Caesar,
    Cipher,
    CipherSpec,
    ParamSpec,
    Proposal,
    RailFence,
    Substitution,
    Vigenere,
    analyzable_ciphers,
    available_ciphers,
    cipher_class,
    cipher_slugs,
    cipher_specs,
    get_cipher,
    register_cipher,
)
from .errors import (
    AmbiguousLanguageError,
    AnalysisNotSupportedError,
    EasyCryptError,
    EmptyInputError,
    FileOperationError,
    InvalidKeyError,
    InvalidParameterError,
    LanguageNotDetectedError,
    OutputExistsError,
    SameFileError,
    UnknownCipherError,
    UnknownLanguageError,
)
from .files import (
    read_text_file,
    suggest_copy_path,
    transform_file,
    write_text_file,
)
from .languages import (
    LanguageProfile,
    available_languages,
    get_language,
    language_codes,
    register_language,
)

__all__ = [
    "Affine",
    "AmbiguousLanguageError",
    "AnalysisNotSupportedError",
    "AnalysisReport",
    "Atbash",
    "Caesar",
    "Cipher",
    "CipherGuesser",
    "CipherSpec",
    "ConfidenceLevel",
    "EasyCryptError",
    "EmptyInputError",
    "FileOperationError",
    "Guess",
    "InvalidKeyError",
    "InvalidParameterError",
    "LanguageNotDetectedError",
    "LanguageProfile",
    "OutputExistsError",
    "ParamSpec",
    "Proposal",
    "RailFence",
    "SameFileError",
    "Substitution",
    "UnknownCipherError",
    "UnknownLanguageError",
    "Vigenere",
    "__version__",
    "analyzable_ciphers",
    "available_ciphers",
    "available_languages",
    "cipher_class",
    "cipher_slugs",
    "cipher_specs",
    "get_cipher",
    "get_language",
    "guess",
    "language_codes",
    "read_text_file",
    "register_cipher",
    "register_language",
    "suggest_copy_path",
    "transform_file",
    "write_text_file",
]
