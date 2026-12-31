"""Safe UTF-8 text file helpers used by the package API, CLI, and TUI.

All helpers preserve line endings exactly (no newline translation) and never
allow transforming a file in place: results are always written to a copy.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from .errors import FileOperationError, OutputExistsError, SameFileError

PathLike = str | os.PathLike[str]


def as_path(value: PathLike) -> Path:
    """Expand ``~`` and return a :class:`~pathlib.Path`."""
    return Path(value).expanduser()


def read_text_file(source: PathLike) -> str:
    """Read a UTF-8 text file, preserving its line endings exactly."""
    path = as_path(source)
    if not path.exists():
        raise FileOperationError(f"Input file does not exist: {path}")
    if path.is_dir():
        raise FileOperationError(f"Input path is a directory, not a file: {path}")
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return handle.read()
    except UnicodeDecodeError as exc:
        raise FileOperationError(
            f"Input file is not valid UTF-8 text: {path} ({exc.reason} at byte {exc.start})."
        ) from exc
    except OSError as exc:
        raise FileOperationError(f"Could not read {path}: {exc.strerror or exc}") from exc


def write_text_file(destination: PathLike, text: str, *, overwrite: bool = False) -> Path:
    """Write UTF-8 text without newline translation.

    By default an existing destination is never replaced.  Use
    ``overwrite=True`` only after the caller has confirmed the replacement.
    """
    path = as_path(destination)
    if path.exists():
        if path.is_dir():
            raise FileOperationError(f"Output path is a directory: {path}")
        if not overwrite:
            raise OutputExistsError(
                f"Output file already exists: {path}. Choose another name or allow overwriting."
            )
    parent = path.parent
    if not parent.exists():
        raise FileOperationError(f"Output directory does not exist: {parent}")
    if not parent.is_dir():
        raise FileOperationError(f"Output directory is not a directory: {parent}")
    mode = "w" if overwrite else "x"
    try:
        with path.open(mode, encoding="utf-8", newline="") as handle:
            handle.write(text)
    except FileExistsError as exc:
        raise OutputExistsError(
            f"Output file already exists: {path}. Choose another name or allow overwriting."
        ) from exc
    except OSError as exc:
        raise FileOperationError(f"Could not write {path}: {exc.strerror or exc}") from exc
    return path


def same_file(source: PathLike, destination: PathLike) -> bool:
    """Return whether two paths refer to the same file location."""
    src = as_path(source)
    dst = as_path(destination)
    try:
        if src.exists() and dst.exists():
            return os.path.samefile(src, dst)
    except OSError:
        pass
    return src.resolve(strict=False) == dst.resolve(strict=False)


def copy_name(source: PathLike, marker: str, index: int | None = None) -> Path:
    """Build a copy path like ``notes.encrypted.txt`` next to ``source``."""
    src = as_path(source)
    suffix = f"-{index}" if index is not None else ""
    if src.suffix:
        name = f"{src.stem}.{marker}{suffix}{src.suffix}"
    else:
        name = f"{src.name}.{marker}{suffix}"
    return src.with_name(name)


def suggest_copy_path(source: PathLike, marker: str) -> Path:
    """Return a non-existing copy path next to ``source``.

    ``notes.txt`` → ``notes.encrypted.txt`` (then ``notes.encrypted-2.txt``,
    and so on, if earlier suggestions already exist).
    """
    src = as_path(source)
    candidate = copy_name(src, marker)
    if not candidate.exists():
        return candidate
    for index in range(2, 1000):
        candidate = copy_name(src, marker, index)
        if not candidate.exists():
            return candidate
    return copy_name(src, marker)


def transform_file(
    transform: Callable[[str], str],
    source: PathLike,
    destination: PathLike | None,
    *,
    marker: str,
    overwrite: bool = False,
) -> Path:
    """Apply ``transform`` to a text file and write the result to a copy.

    With no ``destination`` a safe name next to the source is generated.
    Transforming a file onto itself is always refused.
    """
    src = as_path(source)
    dest = suggest_copy_path(src, marker) if destination is None else as_path(destination)
    if same_file(src, dest):
        raise SameFileError(
            f"Refusing to replace the source file {src}; choose a different destination "
            "to keep the original and create a copy."
        )
    text = read_text_file(src)
    result = transform(text)
    return write_text_file(dest, result, overwrite=overwrite)
