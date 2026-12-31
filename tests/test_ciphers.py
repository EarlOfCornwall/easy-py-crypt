"""Tests for the built-in classical ciphers and the cipher registry."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from easy_py_crypt import (
    Affine,
    AmbiguousLanguageError,
    AnalysisNotSupportedError,
    Atbash,
    Caesar,
    Cipher,
    InvalidKeyError,
    InvalidParameterError,
    LanguageNotDetectedError,
    RailFence,
    Substitution,
    UnknownCipherError,
    UnknownLanguageError,
    Vigenere,
    analyzable_ciphers,
    available_ciphers,
    cipher_class,
    cipher_slugs,
    cipher_specs,
    get_cipher,
    register_cipher,
)
from easy_py_crypt.ciphers import Proposal, param


class TestCaesar:
    def test_known_vectors(self) -> None:
        assert Caesar(shift=3).encrypt("Hello, world!") == "Khoor, zruog!"
        assert Caesar(shift=3).decrypt("Khoor, zruog!") == "Hello, world!"
        assert Caesar(shift=7).encrypt("Hello, world!") == "Olssv, dvysk!"
        assert Caesar(shift=7, language="ru").encrypt("Привет, мир!") == "Цчпилщ, упч!"
        assert Caesar(shift=7, language="ru").decrypt("Цчпилщ, упч!") == "Привет, мир!"

    def test_auto_detects_language(self) -> None:
        assert Caesar(shift=1).encrypt("abc xyz") == "bcd yza"
        assert Caesar(shift=1).encrypt("абв где") == "бвг деё"

    def test_shift_wraps_and_preserves_layout(self) -> None:
        cipher = Caesar(shift=30, language="en")
        text = "Abc Xyz!\n\t123 — Ёж"
        encrypted = cipher.encrypt(text)
        assert encrypted.startswith("Efg Bcd!")
        assert "\n\t123 — " in encrypted
        assert cipher.decrypt(encrypted) == text

    def test_shift_zero_is_identity(self) -> None:
        assert Caesar(shift=0, language="en").encrypt("Hello!") == "Hello!"

    def test_validation(self) -> None:
        with pytest.raises(InvalidParameterError):
            Caesar(shift="3")  # type: ignore[arg-type]
        with pytest.raises(InvalidParameterError):
            Caesar(shift=True)
        with pytest.raises(UnknownLanguageError):
            Caesar(shift=3, language="xx")
        with pytest.raises(InvalidParameterError):
            Caesar(language=123)  # type: ignore[arg-type]

    def test_text_type_and_empty_input(self) -> None:
        cipher = Caesar(shift=3, language="en")
        with pytest.raises(TypeError):
            cipher.encrypt(None)  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            cipher.decrypt(b"abc")  # type: ignore[arg-type]
        assert cipher.encrypt("") == ""
        assert cipher.decrypt("") == ""

    def test_auto_language_errors(self) -> None:
        with pytest.raises(LanguageNotDetectedError):
            Caesar(shift=3).encrypt("12345 !!!")
        with pytest.raises(AmbiguousLanguageError) as excinfo:
            Caesar(shift=3).encrypt("Hello Привет")
        assert excinfo.value.matches == ["en", "ru"]
        assert "Multiple languages match" in str(excinfo.value)


class TestAtbash:
    def test_known_vectors(self) -> None:
        assert Atbash(language="en").encrypt("Hello, world!") == "Svool, dliow!"
        assert Atbash(language="ru").encrypt("Привет, мир!") == "Поцэъм, тцо!"

    def test_is_involution(self) -> None:
        for language, text in (
            ("en", "The quick brown fox jumps over 13 lazy dogs!"),
            ("ru", "Съешь же ещё этих мягких французских булок, да выпей чаю."),
        ):
            cipher = Atbash(language=language)
            encrypted = cipher.encrypt(text)
            assert encrypted != text
            assert cipher.decrypt(encrypted) == text
            assert cipher.encrypt(encrypted) == text

    def test_spec_has_no_parameters(self) -> None:
        spec = Atbash.spec()
        assert spec.slug == "atbash"
        assert spec.params == ()
        assert spec.analyzable


class TestAffine:
    def test_known_vectors(self) -> None:
        assert Affine(a=5, b=8, language="en").encrypt("affine cipher") == "ihhwvc swfrcp"
        assert Affine(a=5, b=8, language="en").decrypt("ihhwvc swfrcp") == "affine cipher"
        assert Affine(a=5, b=8, language="ru").encrypt("Привет, мир!") == "Хъусад, жуъ!"
        assert Affine(a=5, b=8, language="ru").decrypt("Хъусад, жуъ!") == "Привет, мир!"

    def test_round_trip_various_keys(self) -> None:
        text = "Attack at dawn! 42 times."
        for a in (1, 3, 5, 7, 11, 15, 17, 19, 21, 23, 25):
            for b in (0, 1, 8, 25):
                cipher = Affine(a=a, b=b, language="en")
                assert cipher.decrypt(cipher.encrypt(text)) == text

    def test_modular_parameters(self) -> None:
        assert Affine(a=31, b=34, language="en").encrypt("abc") == Affine(
            a=5, b=8, language="en"
        ).encrypt("abc")
        assert Affine(a=1, b=0, language="en").encrypt("abc") == "abc"

    def test_non_coprime_multiplier(self) -> None:
        cipher = Affine(a=2, b=1, language="en")
        assert cipher.encrypt("abc") == "bdf"
        with pytest.raises(InvalidKeyError, match="not coprime"):
            cipher.decrypt("bdf")
        # With language="auto" the key is validated lazily once the profile is known.
        auto = Affine(a=13, b=0)
        with pytest.raises(InvalidKeyError):
            auto.decrypt("hello")

    def test_validation(self) -> None:
        with pytest.raises(InvalidParameterError):
            Affine(a="5", b=1)  # type: ignore[arg-type]
        with pytest.raises(InvalidParameterError):
            Affine(a=5, b=True)


class TestVigenere:
    def test_known_vectors(self) -> None:
        assert Vigenere(key="KEY", language="en").encrypt("ATTACKATDAWN") == "KXRKGIKXBKAL"
        assert Vigenere(key="KEY", language="en").decrypt("KXRKGIKXBKAL") == "ATTACKATDAWN"
        assert Vigenere(key="SECRET", language="en").encrypt("Hello, world!") == "Zincs, pgvnu!"
        assert Vigenere(key="ТАЙНА", language="ru").encrypt("Привет, мир!") == "Вртпее, мтю!"
        assert Vigenere(key="ТАЙНА", language="ru").decrypt("Вртпее, мтю!") == "Привет, мир!"

    def test_key_is_case_insensitive_and_skips_non_letters(self) -> None:
        upper = Vigenere(key="SECRET", language="en")
        lower = Vigenere(key="secret", language="en")
        text = "Meet me at 10:30, by the old oak!"
        assert upper.encrypt(text) == lower.encrypt(text)
        assert upper.decrypt(lower.encrypt(text)) == text

    def test_auto_language(self) -> None:
        cipher = Vigenere(key="ключ")
        assert cipher.decrypt(cipher.encrypt("Секретное сообщение")) == "Секретное сообщение"

    def test_invalid_keys(self) -> None:
        with pytest.raises(InvalidKeyError):
            Vigenere(key="")
        with pytest.raises(InvalidParameterError):
            Vigenere(key=123)  # type: ignore[arg-type]
        for bad_key in ("KEY 1", "KEY-2", "ключ"):
            with pytest.raises(InvalidKeyError):
                Vigenere(key=bad_key, language="en")
        auto = Vigenere(key="ключ")
        with pytest.raises(InvalidKeyError):
            auto.encrypt("English text only")
        with pytest.raises(InvalidKeyError):
            Vigenere(key="key!").encrypt("Привет")


class TestRailFence:
    def test_known_vectors(self) -> None:
        assert (
            RailFence(rails=3, language="en").encrypt("WEAREDISCOVEREDFLEEATONCE")
            == "WECRLTEERDSOEEFEAOCAIVDEN"
        )
        assert (
            RailFence(rails=3, language="en").decrypt("WECRLTEERDSOEEFEAOCAIVDEN")
            == "WEAREDISCOVEREDFLEEATONCE"
        )
        assert RailFence(rails=4, language="en").encrypt("Hello, world!") == "Hoewr, lolld!"
        assert RailFence(rails=4, language="ru").encrypt("Привет, мир!") == "Пмртии, ерв!"

    def test_non_letters_keep_positions(self) -> None:
        cipher = RailFence(rails=3, language="en")
        text = "Hello, world!\nHow are you? 123"
        encrypted = cipher.encrypt(text)
        for index, char in enumerate(text):
            if not char.isalpha():
                assert encrypted[index] == char
        assert encrypted != text
        assert cipher.decrypt(encrypted) == text

    def test_short_and_edge_inputs(self) -> None:
        cipher = RailFence(rails=5, language="en")
        assert cipher.encrypt("") == ""
        assert cipher.encrypt("a") == "a"
        assert cipher.encrypt("a!b?") == cipher.encrypt("a!b?")
        assert cipher.decrypt(cipher.encrypt("a!b?")) == "a!b?"
        assert cipher.decrypt(cipher.encrypt("abcdefghij")) == "abcdefghij"

    def test_validation(self) -> None:
        with pytest.raises(InvalidParameterError):
            RailFence(rails=1)
        with pytest.raises(InvalidParameterError):
            RailFence(rails=0)
        with pytest.raises(InvalidParameterError):
            RailFence(rails=-3)
        with pytest.raises(InvalidParameterError):
            RailFence(rails=True)
        with pytest.raises(InvalidParameterError):
            RailFence(rails="3")  # type: ignore[arg-type]


class TestSubstitution:
    def test_generate_key(self) -> None:
        key_en = Substitution.generate_key("en", seed=7)
        assert len(key_en) == 26
        assert set(key_en) == set("abcdefghijklmnopqrstuvwxyz")
        assert key_en == Substitution.generate_key("en", seed=7)
        assert key_en != Substitution.generate_key("en", seed=8)
        key_ru = Substitution.generate_key("ru")
        assert len(key_ru) == 33
        assert set(key_ru) == set("абвгдеёжзийклмнопрстуфхцчшщъыьэюя")
        assert len(Substitution.generate_key()) == 26
        with pytest.raises(UnknownLanguageError):
            Substitution.generate_key("xx")

    def test_round_trip(self) -> None:
        for language, text in (
            ("en", "Meet me at noon! The password is: apple."),
            ("ru", "Встретимся в полдень! Пароль — «яблоко»."),
        ):
            key = Substitution.generate_key(language, seed=11)
            cipher = Substitution(key=key, language=language)
            encrypted = cipher.encrypt(text)
            assert encrypted != text
            assert cipher.decrypt(encrypted) == text
            # Non-alphabet characters are left untouched.
            for source, target in zip(text, encrypted, strict=True):
                if not source.isalpha():
                    assert source == target

    def test_caesar_equivalent_key(self) -> None:
        key = "bcdefghijklmnopqrstuvwxyza"
        cipher = Substitution(key=key, language="en")
        assert cipher.encrypt("Hello, world!") == Caesar(shift=1).encrypt("Hello, world!")

    def test_uppercase_key_is_accepted(self) -> None:
        key = Substitution.generate_key("en", seed=3).upper()
        cipher = Substitution(key=key, language="en")
        assert cipher.decrypt(cipher.encrypt("Test")) == "Test"

    def test_auto_language_key_validation(self) -> None:
        key_en = Substitution.generate_key("en", seed=1)
        key_ru = Substitution.generate_key("ru", seed=1)
        assert (
            Substitution(key=key_en).decrypt(Substitution(key=key_en).encrypt("Hello")) == "Hello"
        )
        assert Substitution(key=key_ru).encrypt("Привет") != "Привет"
        with pytest.raises(InvalidKeyError):
            Substitution(key="abc")
        with pytest.raises(InvalidKeyError):
            Substitution(key=key_en).encrypt("Привет")
        with pytest.raises(InvalidKeyError):
            Substitution(key=key_ru).encrypt("Hello")

    def test_invalid_keys(self) -> None:
        with pytest.raises(InvalidKeyError):
            Substitution(key="")
        with pytest.raises(InvalidParameterError):
            Substitution(key=123)  # type: ignore[arg-type]
        with pytest.raises(InvalidKeyError):
            Substitution(key="abcdefghijklmnopqrstuvwxy", language="en")
        with pytest.raises(InvalidKeyError):
            Substitution(key="abcdefghijklmnopqrstuvwxyy", language="en")
        with pytest.raises(InvalidKeyError):
            Substitution(key=Substitution.generate_key("en"), language="ru")


class TestCipherMetadata:
    def test_builtin_cipher_registry(self) -> None:
        assert cipher_slugs() == (
            "caesar",
            "atbash",
            "affine",
            "vigenere",
            "rail_fence",
            "substitution",
        )
        assert [cls.slug for cls in available_ciphers()] == list(cipher_slugs())
        assert [cls.slug for cls in analyzable_ciphers()] == list(cipher_slugs())
        assert [spec.slug for spec in cipher_specs()] == list(cipher_slugs())
        assert cipher_class("caesar") is Caesar
        assert isinstance(get_cipher("caesar", shift=9), Caesar)
        assert get_cipher("caesar", shift=9) == Caesar(shift=9)

    def test_specs_describe_parameters(self) -> None:
        specs = {spec.slug: spec for spec in cipher_specs()}
        assert all(spec.name and spec.summary for spec in specs.values())
        assert [param.name for param in specs["caesar"].params] == ["shift"]
        shift = specs["caesar"].params[0]
        assert shift.kind == "int"
        assert shift.default == 3
        assert not shift.required
        assert (shift.minimum, shift.maximum) == (1, 32)

        vigenere = specs["vigenere"].params[0]
        assert (vigenere.name, vigenere.kind, vigenere.required) == ("key", "str", True)
        assert vigenere.default is None
        assert vigenere.placeholder == "KEY"

        assert [p.name for p in specs["affine"].params] == ["a", "b"]
        assert [p.default for p in specs["affine"].params] == [5, 8]
        assert [p.name for p in specs["rail_fence"].params] == ["rails"]
        assert [p.name for p in specs["substitution"].params] == ["key"]
        assert specs["atbash"].params == ()

    def test_get_cipher_errors(self) -> None:
        with pytest.raises(UnknownCipherError, match="Unknown cipher"):
            get_cipher("enigma")
        with pytest.raises(UnknownCipherError):
            cipher_class("missing")
        with pytest.raises(InvalidParameterError, match="Invalid parameters"):
            get_cipher("caesar", bogus=1)
        with pytest.raises(InvalidParameterError):
            get_cipher("caesar", shift=3, unknown=None)

    def test_cipher_metadata_errors(self) -> None:
        @dataclass(frozen=True, kw_only=True)
        class NoSlug(Cipher):
            name = "No slug"
            summary = "Missing slug"

            def _encrypt(self, text: str, profile: object) -> str:
                return text

            def _decrypt(self, text: str, profile: object) -> str:
                return text

        with pytest.raises(ValueError, match="does not define a slug"):
            NoSlug.spec()

        @dataclass(frozen=True, kw_only=True)
        class MissingMetadata(Cipher):
            slug = "missing_metadata"
            name = "Missing metadata"
            summary = "A field lacks param metadata."
            amount: int = 1

            def _encrypt(self, text: str, profile: object) -> str:
                return text

            def _decrypt(self, text: str, profile: object) -> str:
                return text

        with pytest.raises(ValueError, match="metadata=param"):
            MissingMetadata.spec()

    def test_abstract_base_cannot_be_instantiated(self) -> None:
        with pytest.raises(TypeError):
            Cipher()  # type: ignore[abstract]


class TestCipherRegistration:
    def test_register_custom_cipher(self, clean_registries: None) -> None:
        @dataclass(frozen=True, kw_only=True)
        class Reverse(Cipher):
            """Toy reversible cipher used to exercise registration."""

            amount: int = field(
                default=1,
                metadata=param("int", label="Amount", help="Shift amount."),
            )

            slug = "reverse_test"
            name = "Test cipher"
            summary = "Toy cipher for registry tests."
            analyzable = False

            def _encrypt(self, text: str, profile: object) -> str:
                return text[::-1]

            def _decrypt(self, text: str, profile: object) -> str:
                return text[::-1]

        assert register_cipher(Reverse) is Reverse
        # Re-registering the same class is a no-op.
        assert register_cipher(Reverse) is Reverse
        assert cipher_slugs()[-1] == "reverse_test"
        assert "reverse_test" not in [cls.slug for cls in analyzable_ciphers()]
        assert isinstance(get_cipher("reverse_test"), Reverse)
        spec = Reverse.spec()
        assert spec.params[0].name == "amount"
        assert spec.params[0].default == 1
        assert Reverse().encrypt("abc") == "cba"
        with pytest.raises(AnalysisNotSupportedError):
            Reverse.crack("abc")

    def test_duplicate_and_replace(self, clean_registries: None) -> None:
        @dataclass(frozen=True, kw_only=True)
        class Replacement(Caesar):
            slug = "caesar"
            name = "Replacement Caesar"
            summary = "Replacement used in a registry test."

        with pytest.raises(ValueError, match="already registered"):
            register_cipher(Replacement)
        register_cipher(Replacement, replace=True)
        assert cipher_class("caesar") is Replacement
        # Built-ins keep their display position after replacement.
        assert cipher_slugs()[0] == "caesar"

    def test_register_rejects_bad_classes(self) -> None:
        with pytest.raises(TypeError):
            register_cipher(object)  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            register_cipher(Cipher)  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            register_cipher(Caesar(shift=3))  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_slug", ["", "UPPER", "has-dash", "1digit", "with space"])
    def test_register_rejects_bad_slug(self, bad_slug: str) -> None:
        @dataclass(frozen=True, kw_only=True)
        class BadSlug(Cipher):
            slug = bad_slug
            name = "Bad slug"
            summary = "Bad slug test."

            def _encrypt(self, text: str, profile: object) -> str:
                return text

            def _decrypt(self, text: str, profile: object) -> str:
                return text

        with pytest.raises(ValueError, match="Invalid cipher slug"):
            register_cipher(BadSlug)

    def test_register_rejects_reserved_slug_and_empty_metadata(self) -> None:
        @dataclass(frozen=True, kw_only=True)
        class Reserved(Caesar):
            slug = "plaintext"

        with pytest.raises(ValueError, match="reserved"):
            register_cipher(Reserved)

        @dataclass(frozen=True, kw_only=True)
        class EmptyName(Caesar):
            slug = "empty_name"
            name = "   "

        with pytest.raises(ValueError, match="name and a summary"):
            register_cipher(EmptyName)

    def test_register_rejects_reserved_parameter_names(self) -> None:
        @dataclass(frozen=True, kw_only=True)
        class ReservedParam(Cipher):
            slug = "reserved_param"
            name = "Reserved parameter"
            summary = "Uses a reserved parameter name."
            text: str = field(default="x", metadata=param("str", label="Text", help="Bad name."))

            def _encrypt(self, value: str, profile: object) -> str:
                return value

            def _decrypt(self, value: str, profile: object) -> str:
                return value

        with pytest.raises(ValueError, match="reserved parameter names: text"):
            register_cipher(ReservedParam)


def test_proposal_defaults() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        Caesar(shift=1).encrypt(object())  # type: ignore[arg-type]
    proposal = Proposal(params={"shift": 1}, text="abc")
    assert proposal.key_bits == 0.0
