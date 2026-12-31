"""Tests for the ``epc`` command-line interface."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from easy_py_crypt import Atbash, Caesar, Substitution, Vigenere, __version__, cli

SAMPLE_EN = (
    "The Moon is the only natural satellite of Earth. It orbits Earth in an "
    "elliptical path with distances varying between perigee and apogee. "
    "It completes an orbit in relation to Earth and the Sun every 29.5 days."
)
SAMPLE_RU = (
    "Луна — единственный естественный спутник Земли. Самый близкий к Солнцу "
    "спутник планеты, так как у ближайших к Солнцу планет их нет."
)


class BytesStdin:
    """Minimal stdin stub that exposes a binary buffer."""

    def __init__(self, data: bytes) -> None:
        self.buffer = io.BytesIO(data)

    def isatty(self) -> bool:
        return False


class TtyStdin:
    """Minimal interactive stdin stub."""

    def isatty(self) -> bool:
        return True

    def read(self) -> str:  # pragma: no cover - should never be called
        raise AssertionError("interactive stdin must not be read")


class TtyStdout(io.StringIO):
    """String stream that pretends to be an interactive terminal."""

    def isatty(self) -> bool:
        return True


class BrokenStdout:
    """Stdout stub whose close() fails, to exercise BrokenPipe handling."""

    def close(self) -> None:
        raise OSError("broken pipe")


class TestInfoCommands:
    def test_no_command_prints_help(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main([]) == 0
        output = capsys.readouterr().out
        assert "Classical ciphers" in output
        for command in ("ciphers", "languages", "encrypt", "decrypt", "crack", "tui"):
            assert command in output

    def test_version_flag(self, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as excinfo:
            cli.main(["--version"])
        assert excinfo.value.code == 0
        assert capsys.readouterr().out.strip() == f"epc {__version__}"

    def test_ciphers_table(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["ciphers"]) == 0
        output = capsys.readouterr().out
        assert "Available ciphers" in output
        assert "Caesar cipher" in output
        assert "Vigenère cipher" in output
        assert "shift=3" in output
        assert "key (required)" in output
        assert "—" in output

    def test_ciphers_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["ciphers", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert [item["slug"] for item in payload] == [
            "caesar",
            "atbash",
            "affine",
            "vigenere",
            "rail_fence",
            "substitution",
        ]
        assert all(item["analyzable"] for item in payload)
        caesar = payload[0]
        assert caesar["name"] == "Caesar cipher"
        assert caesar["summary"]
        assert caesar["params"] == [
            {
                "name": "shift",
                "kind": "int",
                "label": "Shift",
                "help": "Number of alphabet positions each letter moves forward.",
                "default": 3,
                "required": False,
                "minimum": 1,
                "maximum": 32,
            }
        ]
        atbash = payload[1]
        assert atbash["params"] == []
        vigenere = payload[3]["params"][0]
        assert vigenere["name"] == "key"
        assert vigenere["required"] is True
        assert vigenere["default"] is None

    def test_languages_table(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["languages"]) == 0
        output = capsys.readouterr().out
        assert "Supported languages" in output
        assert "English" in output
        assert "Русский" in output
        assert "en" in output
        assert "ru" in output
        assert "33" in output

    def test_languages_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["languages", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert [item["code"] for item in payload] == ["en", "ru"]
        english, russian = payload
        assert english["name"] == "English"
        assert english["native_name"] == "English"
        assert english["alphabet"] == "abcdefghijklmnopqrstuvwxyz"
        assert english["letters"] == 26
        assert "Wikipedia" in english["source"]
        assert "CC BY-SA 4.0" in english["license"]
        assert russian["native_name"] == "Русский"
        assert russian["letters"] == 33
        assert "ё" in russian["alphabet"]


class TestTransform:
    def test_encrypt_and_decrypt_inline(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["encrypt", "caesar", "Hello, world!", "--shift", "7"]) == 0
        assert capsys.readouterr().out == "Olssv, dvysk!"
        assert cli.main(["decrypt", "caesar", "Olssv, dvysk!", "--shift", "7"]) == 0
        assert capsys.readouterr().out == "Hello, world!"

    def test_all_ciphers_inline(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["encrypt", "atbash", "Hello, world!"]) == 0
        assert capsys.readouterr().out == "Svool, dliow!"
        assert cli.main(["decrypt", "atbash", "Svool, dliow!"]) == 0
        assert capsys.readouterr().out == "Hello, world!"

        assert cli.main(["encrypt", "affine", "affine cipher", "--a", "5", "--b", "8"]) == 0
        assert capsys.readouterr().out == "ihhwvc swfrcp"
        assert cli.main(["decrypt", "affine", "ihhwvc swfrcp", "--a", "5", "--b", "8"]) == 0
        assert capsys.readouterr().out == "affine cipher"

        assert cli.main(["encrypt", "vigenere", "ATTACKATDAWN", "--key", "KEY"]) == 0
        assert capsys.readouterr().out == "KXRKGIKXBKAL"
        assert cli.main(["decrypt", "vigenere", "KXRKGIKXBKAL", "--key", "key"]) == 0
        assert capsys.readouterr().out == "ATTACKATDAWN"

        assert cli.main(["encrypt", "rail_fence", "WEAREDISCOVEREDFLEEATONCE", "--rails", "3"]) == 0
        assert capsys.readouterr().out == "WECRLTEERDSOEEFEAOCAIVDEN"
        assert cli.main(["decrypt", "rail_fence", "WECRLTEERDSOEEFEAOCAIVDEN", "--rails", "3"]) == 0
        assert capsys.readouterr().out == "WEAREDISCOVEREDFLEEATONCE"

        key = Substitution.generate_key("en", seed=5)
        assert cli.main(["encrypt", "substitution", "Meet me at noon!", "--key", key]) == 0
        encrypted = capsys.readouterr().out
        assert encrypted != "Meet me at noon!"
        assert cli.main(["decrypt", "substitution", encrypted, "--key", key]) == 0
        assert capsys.readouterr().out == "Meet me at noon!"

    def test_russian_inline_and_defaults(self, capsys: pytest.CaptureFixture[str]) -> None:
        expected = Caesar(shift=7, language="ru").encrypt("Привет, мир!")
        assert (
            cli.main(["encrypt", "caesar", "Привет, мир!", "--shift", "7", "--language", "ru"]) == 0
        )
        assert capsys.readouterr().out == expected
        assert cli.main(["decrypt", "caesar", expected, "--shift", "7", "--language", "ru"]) == 0
        assert capsys.readouterr().out == "Привет, мир!"

        # Default parameters come from the dataclass fields.
        assert cli.main(["encrypt", "caesar", "Hello"]) == 0
        assert capsys.readouterr().out == "Khoor"
        assert cli.main(["encrypt", "rail_fence", "Hello, world!"]) == 0
        assert capsys.readouterr().out == "Holel, wrdlo!"
        assert cli.main(["encrypt", "affine", "Hello"]) == 0
        assert capsys.readouterr().out == "Rclla"

    def test_json_output(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert (
            cli.main(
                [
                    "encrypt",
                    "caesar",
                    "Привет",
                    "--shift",
                    "7",
                    "--language",
                    "ru",
                    "--json",
                ]
            )
            == 0
        )
        raw = capsys.readouterr().out
        assert "Привет" not in raw  # plaintext is not echoed back
        payload = json.loads(raw)
        assert payload == {
            "cipher": "caesar",
            "cipher_name": "Caesar cipher",
            "direction": "encrypt",
            "params": {"shift": 7},
            "language": "ru",
            "text": "Цчпилщ",
        }

    def test_stdin_text(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdin", io.StringIO("Khoor, zruog!"))
        assert cli.main(["decrypt", "caesar", "--shift", "3"]) == 0
        assert capsys.readouterr().out == "Hello, world!"

        monkeypatch.setattr(sys, "stdin", io.StringIO("abc"))
        assert cli.main(["encrypt", "atbash", "-"]) == 0
        assert capsys.readouterr().out == "zyx"

    def test_stdin_utf8_bytes(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdin", BytesStdin("Привет, мир!".encode()))
        expected = Caesar(shift=1, language="ru").encrypt("Привет, мир!")
        assert cli.main(["encrypt", "caesar", "--shift", "1"]) == 0
        assert capsys.readouterr().out == expected

    def test_stdin_invalid_utf8(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdin", BytesStdin(b"hello \xff\xfe"))
        assert cli.main(["encrypt", "caesar", "--shift", "1"]) == 1
        captured = capsys.readouterr()
        assert "not valid UTF-8" in captured.err
        assert captured.out == ""

        monkeypatch.setattr(sys, "stdin", BytesStdin(b"hello \xff\xfe"))
        assert cli.main(["encrypt", "caesar", "--shift", "1", "--json"]) == 1
        captured = capsys.readouterr()
        payload = json.loads(captured.out)
        assert payload["error"]["type"] == "FileOperationError"
        assert "not valid UTF-8" in payload["error"]["message"]
        assert captured.err == ""

    def test_no_input(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdin", TtyStdin())
        with pytest.raises(SystemExit) as excinfo:
            cli.main(["encrypt", "caesar"])
        assert excinfo.value.code == 2
        assert "Provide TEXT, --input FILE, or pipe text" in capsys.readouterr().err

        monkeypatch.setattr(sys, "stdin", io.StringIO(""))
        assert cli.main(["crack", "--language", "en"]) == 1
        assert "Text is empty" in capsys.readouterr().err

    def test_text_and_input_conflict(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("Hello", encoding="utf-8")
        with pytest.raises(SystemExit) as excinfo:
            cli.main(["encrypt", "caesar", "Hello", "--input", str(source)])
        assert excinfo.value.code == 2
        assert "cannot be used together" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("argv", "message"),
        [
            (["encrypt", "vigenere", "hello", "--key", "123"], "not a letter"),
            (["encrypt", "vigenere", "hello", "--key", ""], "must not be empty"),
            (["encrypt", "rail_fence", "hello", "--rails", "1"], "at least 2"),
            (
                ["decrypt", "affine", "hello", "--a", "2", "--b", "1", "--language", "en"],
                "not coprime",
            ),
            (
                ["decrypt", "substitution", "hello", "--key", "abc", "--language", "en"],
                "permutation",
            ),
            (["encrypt", "caesar", "12345", "--language", "auto"], "No supported language"),
        ],
    )
    def test_parameter_and_language_errors(
        self,
        argv: list[str],
        message: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert "Error:" in captured.err
        assert message in captured.err
        assert captured.out == ""

    def test_transform_error_as_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["encrypt", "vigenere", "hello", "--key", "123", "--json"]) == 1
        captured = capsys.readouterr()
        payload = json.loads(captured.out)
        assert payload["error"]["type"] == "InvalidKeyError"
        assert "not a letter" in payload["error"]["message"]
        assert captured.err == ""

    @pytest.mark.parametrize(
        "argv",
        [
            ["encrypt", "caesar", "hello", "--shift", "abc"],
            ["encrypt", "caesar", "hello", "--language", "xx"],
            ["encrypt", "vigenere", "hello"],
            ["encrypt", "unknown", "hello"],
            ["crack", "--limit", "0", "hello"],
        ],
    )
    def test_argparse_errors(self, argv: list[str]) -> None:
        with pytest.raises(SystemExit) as excinfo:
            cli.main(argv)
        assert excinfo.value.code == 2


class TestFileHandling:
    def test_file_input_and_output(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        source = tmp_path / "notes.txt"
        original = "Hello, world!\r\nSecond line.\r\n"
        source.write_bytes(original.encode())
        destination = tmp_path / "notes.enc.txt"
        assert (
            cli.main(
                [
                    "encrypt",
                    "caesar",
                    "--input",
                    str(source),
                    "--output",
                    str(destination),
                    "--shift",
                    "7",
                    "--json",
                ]
            )
            == 0
        )
        payload = json.loads(capsys.readouterr().out)
        assert payload["output"] == str(destination)
        assert payload["language"] == "en"
        assert payload["text"] == "Olssv, dvysk!\r\nZljvuk spul.\r\n"
        assert destination.read_bytes() == b"Olssv, dvysk!\r\nZljvuk spul.\r\n"
        assert source.read_bytes() == original.encode()

        # Without --output the result goes to stdout.
        assert cli.main(["decrypt", "caesar", "--input", str(destination), "--shift", "7"]) == 0
        assert capsys.readouterr().out == original

    def test_saved_message_on_tty(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("Hello", encoding="utf-8")
        destination = tmp_path / "out.txt"
        fake_stdout = TtyStdout()
        monkeypatch.setattr(sys, "stdout", fake_stdout)
        assert (
            cli.main(
                [
                    "encrypt",
                    "caesar",
                    "--input",
                    str(source),
                    "--output",
                    str(destination),
                    "--shift",
                    "3",
                ]
            )
            == 0
        )
        printed = fake_stdout.getvalue()
        assert "Saved encrypted text to" in printed
        assert destination.name in printed
        assert destination.read_text(encoding="utf-8") == "Khoor"

    def test_source_file_is_never_overwritten(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("Hello", encoding="utf-8")
        argv = [
            "encrypt",
            "caesar",
            "--input",
            str(source),
            "--output",
            str(source),
            "--shift",
            "3",
            "--force",
        ]
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert "Refusing to replace the source file" in captured.err
        assert source.read_text(encoding="utf-8") == "Hello"

        assert cli.main([*argv, "--json"]) == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["error"]["type"] == "SameFileError"

        # Equivalent path with ".." is also refused.
        alias = tmp_path / "sub" / ".." / "notes.txt"
        (tmp_path / "sub").mkdir()
        assert (
            cli.main(
                [
                    "encrypt",
                    "caesar",
                    "--input",
                    str(source),
                    "--output",
                    str(alias),
                    "--shift",
                    "3",
                ]
            )
            == 1
        )
        assert "Refusing to replace the source file" in capsys.readouterr().err
        assert source.read_text(encoding="utf-8") == "Hello"

    def test_existing_output_requires_force(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("Hello", encoding="utf-8")
        destination = tmp_path / "out.txt"
        destination.write_text("old", encoding="utf-8")
        base = [
            "encrypt",
            "caesar",
            "--input",
            str(source),
            "--output",
            str(destination),
            "--shift",
            "3",
        ]
        assert cli.main(base) == 1
        assert "already exists" in capsys.readouterr().err
        assert destination.read_text(encoding="utf-8") == "old"
        assert source.read_text(encoding="utf-8") == "Hello"

        assert cli.main([*base, "--force"]) == 0
        assert destination.read_text(encoding="utf-8") == "Khoor"
        assert source.read_text(encoding="utf-8") == "Hello"

    def test_inline_text_with_output(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        destination = tmp_path / "out.txt"
        assert cli.main(["encrypt", "atbash", "Hello", "--output", str(destination)]) == 0
        assert capsys.readouterr().out == ""
        assert destination.read_text(encoding="utf-8") == "Svool"

    def test_file_errors(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        source = tmp_path / "notes.txt"
        source.write_text("Hello", encoding="utf-8")
        assert cli.main(["encrypt", "caesar", "--input", str(tmp_path / "missing.txt")]) == 1
        assert "does not exist" in capsys.readouterr().err

        destination = tmp_path / "missing-dir" / "out.txt"
        assert (
            cli.main(
                [
                    "encrypt",
                    "caesar",
                    "--input",
                    str(source),
                    "--output",
                    str(destination),
                ]
            )
            == 1
        )
        assert "Output directory does not exist" in capsys.readouterr().err
        assert not destination.exists()


class TestCrackCommand:
    def test_crack_single_cipher_table(self, capsys: pytest.CaptureFixture[str]) -> None:
        ciphertext = Caesar(shift=3, language="en").encrypt(
            "The science of cryptography has a long and fascinating history."
        )
        assert (
            cli.main(
                ["crack", "--cipher", "caesar", ciphertext, "--language", "en", "--limit", "3"]
            )
            == 0
        )
        output = capsys.readouterr().out
        assert "Top variants — caesar" in output
        assert "shift=3" in output
        assert "Best guess: Caesar cipher · shift=3 · en · high confidence" in output
        assert "The science of cryptography" in output

    def test_crack_confidence_levels(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["crack", "--cipher", "caesar", "Khoor", "--language", "en"]) == 0
        low = capsys.readouterr().out
        assert "Low confidence:" in low
        assert "shift=3" in low

        assert cli.main(["crack", "--cipher", "caesar", "Khoor, zruog!", "--language", "en"]) == 0
        medium = capsys.readouterr().out
        assert "shift=3" in medium
        assert "Low confidence:" not in medium

    def test_crack_single_cipher_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        ciphertext = Atbash(language="en").encrypt(SAMPLE_EN)
        assert (
            cli.main(
                [
                    "crack",
                    "--cipher",
                    "atbash",
                    ciphertext,
                    "--language",
                    "en",
                    "--limit",
                    "1",
                    "--json",
                ]
            )
            == 0
        )
        payload = json.loads(capsys.readouterr().out)
        assert payload["text"] == ciphertext
        assert len(payload["guesses"]) == 1
        best = payload["best"]
        assert best["cipher"] == "atbash"
        assert best["cipher_name"] == "Atbash cipher"
        assert best["params"] == {}
        assert best["language"] == "en"
        assert best["text"] == SAMPLE_EN
        assert best["level"] == "high"
        assert best["score"] == payload["guesses"][0]["score"]

    def test_crack_detector_table_and_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        ciphertext = Vigenere(key="SECRET", language="en").encrypt(SAMPLE_EN[:324])
        assert cli.main(["crack", ciphertext, "--language", "en", "--limit", "2", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert len(payload["guesses"]) == 2
        assert payload["best"]["cipher"] == "vigenere"
        assert payload["best"]["params"] == {"key": "secret"}
        assert payload["best"]["text"] == SAMPLE_EN[:324]
        assert payload["best"]["confidence"] > 0.8

        assert cli.main(["crack", ciphertext, "--language", "en", "--limit", "2"]) == 0
        output = capsys.readouterr().out
        assert "Cipher hypotheses (most likely first)" in output
        assert "Vigenère cipher" in output
        assert "key=secret" in output
        assert "Best guess: Vigenère cipher" in output

    def test_crack_plaintext_detection_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert (
            cli.main(["crack", SAMPLE_EN[:324], "--language", "en", "--limit", "1", "--json"]) == 0
        )
        payload = json.loads(capsys.readouterr().out)
        best = payload["best"]
        assert best["cipher"] == "plaintext"
        assert best["cipher_name"] == "Plaintext (no cipher)"
        assert best["params"] == {}
        assert best["level"] == "high"

    def test_crack_no_variants(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["crack", "--cipher", "rail_fence", "ab", "--language", "en"]) == 0
        assert "No variants found." in capsys.readouterr().out

        assert (
            cli.main(
                [
                    "crack",
                    "--cipher",
                    "rail_fence",
                    "ab",
                    "--language",
                    "en",
                    "--json",
                ]
            )
            == 0
        )
        payload = json.loads(capsys.readouterr().out)
        assert payload["guesses"] == []
        assert payload["best"] is None

    def test_crack_errors_as_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli.main(["crack", "--cipher", "caesar", "--language", "en", "--json", "12345"]) == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["error"]["type"] == "EmptyInputError"

    def test_crack_russian_input_file(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        source = tmp_path / "cipher.txt"
        source.write_text(SAMPLE_RU, encoding="utf-8")
        ciphertext = Caesar(shift=7, language="ru").encrypt(SAMPLE_RU)
        source.write_text(ciphertext, encoding="utf-8")
        assert (
            cli.main(
                [
                    "crack",
                    "--cipher",
                    "caesar",
                    "--input",
                    str(source),
                    "--language",
                    "ru",
                    "--limit",
                    "1",
                    "--json",
                ]
            )
            == 0
        )
        payload = json.loads(capsys.readouterr().out)
        assert payload["best"]["params"] == {"shift": 7}
        assert payload["best"]["text"] == SAMPLE_RU
        assert payload["best"]["language"] == "ru"


class TestTuiAndProcess:
    def test_tui_command_invokes_runner(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[str] = []
        monkeypatch.setattr(
            "easy_py_crypt.tui.run_tui",
            lambda *, ui_lang="auto": calls.append(ui_lang),
        )
        assert cli.main(["tui", "--ui-lang", "ru"]) == 0
        assert cli.main(["tui"]) == 0
        assert calls == ["ru", "auto"]

    def test_broken_pipe_is_ignored(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def broken(*_args: object, **_kwargs: object) -> int:
            raise BrokenPipeError

        class StubParser:
            def parse_args(self, argv: object) -> object:
                return type("Args", (), {"func": staticmethod(broken), "json": False})()

        monkeypatch.setattr(cli, "_build_parser", lambda: StubParser())
        monkeypatch.setattr(sys, "stdout", BrokenStdout())
        assert cli.main(["ciphers"]) == 0

    def test_console_script_entry_point(self) -> None:
        executable = Path(sys.executable).with_name("epc")
        if not executable.exists() or shutil.which(str(executable)) is None:
            pytest.skip("console script is not installed in this environment")
        completed = subprocess.run(
            [str(executable), "--version"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert completed.returncode == 0
        assert completed.stdout.strip() == f"epc {__version__}"
