"""Tests for safe file helpers and cipher file operations."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from easy_py_crypt import (
    Atbash,
    Caesar,
    FileOperationError,
    OutputExistsError,
    SameFileError,
    Vigenere,
    read_text_file,
    suggest_copy_path,
    transform_file,
    write_text_file,
)
from easy_py_crypt.files import as_path, copy_name, same_file


class TestReadTextFile:
    def test_reads_and_preserves_line_endings(self, tmp_path: Path) -> None:
        path = tmp_path / "notes.txt"
        path.write_bytes("Первая строка\r\nSecond line\nThird\rEnd".encode())
        assert read_text_file(path) == "Первая строка\r\nSecond line\nThird\rEnd"
        assert read_text_file(str(path)) == "Первая строка\r\nSecond line\nThird\rEnd"

    def test_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(FileOperationError, match="does not exist"):
            read_text_file(tmp_path / "missing.txt")

    def test_directory(self, tmp_path: Path) -> None:
        with pytest.raises(FileOperationError, match="is a directory"):
            read_text_file(tmp_path)

    def test_invalid_utf8(self, tmp_path: Path) -> None:
        path = tmp_path / "binary.dat"
        path.write_bytes(b"ok \xff\xfe bad")
        with pytest.raises(FileOperationError, match="not valid UTF-8"):
            read_text_file(path)

    def test_os_error_is_wrapped(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        path = tmp_path / "notes.txt"
        path.write_text("hello", encoding="utf-8")

        def deny(self: Path, *args: object, **kwargs: object) -> object:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(Path, "open", deny)
        with pytest.raises(FileOperationError, match="Could not read"):
            read_text_file(path)

    def test_as_path_expands_user(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        assert as_path("~/notes.txt") == tmp_path / "notes.txt"


class TestWriteTextFile:
    def test_writes_new_file_without_newline_translation(self, tmp_path: Path) -> None:
        target = tmp_path / "out.txt"
        written = write_text_file(target, "a\r\nb\nc")
        assert written == target
        assert target.read_bytes() == b"a\r\nb\nc"

    def test_existing_destination_requires_overwrite(self, tmp_path: Path) -> None:
        target = tmp_path / "out.txt"
        target.write_text("keep", encoding="utf-8")
        with pytest.raises(OutputExistsError, match="already exists"):
            write_text_file(target, "new")
        assert target.read_text(encoding="utf-8") == "keep"
        assert write_text_file(target, "new", overwrite=True) == target
        assert target.read_text(encoding="utf-8") == "new"

    def test_directory_destination(self, tmp_path: Path) -> None:
        with pytest.raises(FileOperationError, match="is a directory"):
            write_text_file(tmp_path, "data")
        with pytest.raises(FileOperationError, match="is a directory"):
            write_text_file(tmp_path, "data", overwrite=True)

    def test_missing_parent_and_file_parent(self, tmp_path: Path) -> None:
        with pytest.raises(FileOperationError, match="does not exist"):
            write_text_file(tmp_path / "missing" / "out.txt", "data")
        blocker = tmp_path / "blocker"
        blocker.write_text("file", encoding="utf-8")
        with pytest.raises(FileOperationError, match="not a directory"):
            write_text_file(blocker / "out.txt", "data")

    def test_dangling_symlink_is_not_overwritten(self, tmp_path: Path) -> None:
        target = tmp_path / "out.txt"
        try:
            target.symlink_to(tmp_path / "nowhere.txt")
        except OSError:  # pragma: no cover - platform without symlink support
            pytest.skip("symlinks are not supported")
        with pytest.raises(OutputExistsError):
            write_text_file(target, "data")
        assert not (tmp_path / "nowhere.txt").exists()
        assert write_text_file(target, "data", overwrite=True) == target
        assert (tmp_path / "nowhere.txt").read_text(encoding="utf-8") == "data"

    def test_os_error_is_wrapped(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        def deny(self: Path, *args: object, **kwargs: object) -> object:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(Path, "open", deny)
        with pytest.raises(FileOperationError, match="Could not write"):
            write_text_file(tmp_path / "out.txt", "data")


class TestSameFile:
    def test_same_and_different_paths(self, tmp_path: Path) -> None:
        first = tmp_path / "a.txt"
        second = tmp_path / "b.txt"
        first.write_text("a", encoding="utf-8")
        second.write_text("b", encoding="utf-8")
        assert same_file(first, first)
        assert same_file(first, str(first))
        assert same_file(first, tmp_path / "." / "a.txt")
        assert not same_file(first, second)
        assert not same_file(tmp_path / "x.txt", tmp_path / "y.txt")

    def test_relative_and_symlink_and_hardlink(self, tmp_path: Path) -> None:
        folder = tmp_path / "folder"
        folder.mkdir()
        original = folder / "notes.txt"
        original.write_text("data", encoding="utf-8")
        local = folder / "sub"
        local.mkdir()
        assert same_file(original, local / ".." / "notes.txt")
        try:
            link = folder / "link.txt"
            link.symlink_to(original)
        except OSError:  # pragma: no cover - platform without symlink support
            pytest.skip("symlinks are not supported")
        assert same_file(original, link)
        hardlink = folder / "hard.txt"
        os.link(original, hardlink)
        assert same_file(original, hardlink)

    def test_missing_paths_compare_by_location(self, tmp_path: Path) -> None:
        assert same_file(tmp_path / "x.txt", tmp_path / "." / "x.txt")
        assert not same_file(tmp_path / "x.txt", tmp_path / "y.txt")


class TestCopyNames:
    def test_copy_name(self, tmp_path: Path) -> None:
        assert copy_name(tmp_path / "notes.txt", "encrypted") == tmp_path / "notes.encrypted.txt"
        assert copy_name(tmp_path / "notes", "encrypted") == tmp_path / "notes.encrypted"
        assert copy_name(tmp_path / "archive.tar.gz", "decrypted", 2) == (
            tmp_path / "archive.tar.decrypted-2.gz"
        )
        assert copy_name("~/notes.md", "encrypted") == Path.home() / "notes.encrypted.md"

    def test_suggest_copy_path_avoids_collisions(self, tmp_path: Path) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("data", encoding="utf-8")
        assert suggest_copy_path(source, "encrypted") == tmp_path / "notes.encrypted.txt"
        (tmp_path / "notes.encrypted.txt").write_text("taken", encoding="utf-8")
        assert suggest_copy_path(source, "encrypted") == tmp_path / "notes.encrypted-2.txt"
        (tmp_path / "notes.encrypted-2.txt").write_text("taken", encoding="utf-8")
        assert suggest_copy_path(source, "encrypted") == tmp_path / "notes.encrypted-3.txt"


class TestCipherFileOperations:
    def test_encrypt_and_decrypt_file_auto_copies(self, tmp_path: Path) -> None:
        source = tmp_path / "notes.txt"
        original = b"Hello, world!\r\nSecond line.\r\n"
        source.write_bytes(original)
        cipher = Caesar(shift=7, language="en")

        encrypted_path = cipher.encrypt_file(source)
        assert encrypted_path == tmp_path / "notes.encrypted.txt"
        assert encrypted_path.read_bytes() == b"Olssv, dvysk!\r\nZljvuk spul.\r\n"
        assert source.read_bytes() == original

        decrypted_path = cipher.decrypt_file(encrypted_path)
        assert decrypted_path == tmp_path / "notes.encrypted.decrypted.txt"
        assert decrypted_path.read_bytes() == original
        assert source.read_bytes() == original

    def test_explicit_destination_and_suffixless_source(self, tmp_path: Path) -> None:
        source = tmp_path / "notes"
        source.write_text("Привет, мир!\n", encoding="utf-8")
        cipher = Vigenere(key="ТАЙНА", language="ru")
        encrypted_path = cipher.encrypt_file(source, tmp_path / "cipher.txt")
        assert encrypted_path.read_text(encoding="utf-8") == "Вртпее, мтю!\n"
        assert source.read_text(encoding="utf-8") == "Привет, мир!\n"
        decrypted_path = cipher.decrypt_file(encrypted_path)
        assert decrypted_path == tmp_path / "cipher.decrypted.txt"
        assert decrypted_path.read_text(encoding="utf-8") == "Привет, мир!\n"

    def test_auto_copy_skips_existing_destinations(self, tmp_path: Path) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("Hello, world!", encoding="utf-8")
        first = tmp_path / "notes.encrypted.txt"
        first.write_text("existing", encoding="utf-8")
        written = Atbash(language="en").encrypt_file(source)
        assert written == tmp_path / "notes.encrypted-2.txt"
        assert first.read_text(encoding="utf-8") == "existing"
        assert written.read_text(encoding="utf-8") == "Svool, dliow!"

    def test_never_overwrites_source(self, tmp_path: Path) -> None:
        source = tmp_path / "notes.txt"
        original = "Hello, world!\r\n"
        source.write_bytes(original.encode())
        cipher = Caesar(shift=3, language="en")

        with pytest.raises(SameFileError, match="Refusing to replace the source"):
            cipher.encrypt_file(source, source)
        with pytest.raises(SameFileError):
            cipher.encrypt_file(source, source, overwrite=True)
        with pytest.raises(SameFileError):
            cipher.encrypt_file(source, tmp_path / "." / "notes.txt", overwrite=True)

        link = tmp_path / "link.txt"
        try:
            link.symlink_to(source)
        except OSError:  # pragma: no cover - platform without symlink support
            pytest.skip("symlinks are not supported")
        with pytest.raises(SameFileError):
            cipher.decrypt_file(source, link, overwrite=True)

        assert source.read_bytes() == original.encode()

    def test_existing_destination_requires_overwrite(self, tmp_path: Path) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("Hello", encoding="utf-8")
        destination = tmp_path / "copy.txt"
        destination.write_text("old", encoding="utf-8")
        cipher = Atbash(language="en")
        with pytest.raises(OutputExistsError):
            cipher.encrypt_file(source, destination)
        assert destination.read_text(encoding="utf-8") == "old"
        assert cipher.encrypt_file(source, destination, overwrite=True) == destination
        assert destination.read_text(encoding="utf-8") == "Svool"
        assert source.read_text(encoding="utf-8") == "Hello"

    def test_errors_do_not_create_output(self, tmp_path: Path) -> None:
        missing = tmp_path / "missing.txt"
        destination = tmp_path / "out.txt"
        with pytest.raises(FileOperationError):
            Caesar(shift=3, language="en").encrypt_file(missing, destination)
        assert not destination.exists()

        bad = tmp_path / "bad.txt"
        bad.write_bytes(b"\xff\xfe")
        with pytest.raises(FileOperationError):
            Atbash(language="en").encrypt_file(bad, destination)
        assert not destination.exists()

    def test_transform_file_uses_custom_transform(self, tmp_path: Path) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("abc\n", encoding="utf-8")
        result = transform_file(
            str.upper,
            str(source),
            None,
            marker="shout",
            overwrite=False,
        )
        assert result == tmp_path / "notes.shout.txt"
        assert result.read_text(encoding="utf-8") == "ABC\n"
        assert source.read_text(encoding="utf-8") == "abc\n"
