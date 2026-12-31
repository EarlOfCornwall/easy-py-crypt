"""Tests for language profiles and the language registry."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from easy_py_crypt import (
    AmbiguousLanguageError,
    LanguageNotDetectedError,
    LanguageProfile,
    UnknownLanguageError,
    available_languages,
    get_language,
    language_codes,
    register_language,
)
from easy_py_crypt.languages import matching_languages, resolve_language

MINI_DATA: dict[str, Any] = {
    "code": "xx",
    "name": "Testish",
    "native_name": "Testish",
    "alphabet": "abc",
    "unigrams": {"a": 10, "b": 5, "c": 1},
    "bigrams": {"ab": 6, "bc": 4, "ca": 1},
    "trigrams": {"abc": 2, "bca": 1},
    "words": {"ab": 3, "cab": 1},
    "source": "unit test",
    "license": "MIT",
    "reference_score": -1.5,
    "random_score": -3.0,
}


def mini_profile(**overrides: Any) -> LanguageProfile:
    data = dict(MINI_DATA)
    data.update(overrides)
    return LanguageProfile.from_dict(data)


class TestBuiltinLanguages:
    def test_registered_languages(self) -> None:
        assert language_codes() == ("en", "ru")
        profiles = available_languages()
        assert [profile.code for profile in profiles] == ["en", "ru"]

        english = get_language("en")
        assert english.name == "English"
        assert english.native_name == "English"
        assert english.alphabet == "abcdefghijklmnopqrstuvwxyz"
        assert len(english.index) == 26
        assert english.index["a"] == 0
        assert english.index["z"] == 25
        assert "q" in english.letter_set
        assert sum(english.unigrams.values()) > 500_000
        assert len(english.trigrams) >= 5000
        assert len(english.words) >= 2000

        russian = get_language("ru")
        assert russian.name == "Russian"
        assert russian.native_name == "Русский"
        assert len(russian.alphabet) == 33
        assert "ё" in russian.alphabet
        assert russian.index["ё"] == 6
        assert sum(russian.unigrams.values()) > 400_000

    def test_profiles_have_metadata_and_separation(self) -> None:
        for profile in available_languages():
            assert profile.source
            assert "CC BY-SA 4.0" in profile.license
            assert profile.reference_score is not None
            assert profile.random_score is not None
            assert profile.reference_score > profile.random_score + 2.0

    def test_text_helpers(self) -> None:
        english = get_language("en")
        assert english.count_letters("Hello, мир! 123") == 5
        assert english.contains_letters("Hello")
        assert not english.contains_letters("Привет 123")
        assert english.letter_set is english.letter_set
        assert english.index is english.index

    def test_unknown_language(self) -> None:
        with pytest.raises(UnknownLanguageError, match="Unknown language 'xx'"):
            get_language("xx")
        with pytest.raises(UnknownLanguageError):
            get_language("EN")


class TestProfileModel:
    def test_from_dict_and_to_dict_round_trip(self, tmp_path: Path) -> None:
        profile = mini_profile()
        assert profile.code == "xx"
        assert profile.count_letters("ABBA cab!") == 7
        assert profile.reference_score == -1.5
        assert profile.random_score == -3.0
        payload = profile.to_dict()
        assert payload == {
            "code": "xx",
            "name": "Testish",
            "native_name": "Testish",
            "alphabet": "abc",
            "unigrams": {"a": 10, "b": 5, "c": 1},
            "bigrams": {"ab": 6, "bc": 4, "ca": 1},
            "trigrams": {"abc": 2, "bca": 1},
            "words": {"ab": 3, "cab": 1},
            "source": "unit test",
            "license": "MIT",
            "reference_score": -1.5,
            "random_score": -3.0,
        }
        json.dumps(payload)  # must be JSON-serialisable
        path = tmp_path / "xx.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        loaded = LanguageProfile.from_file(path)
        assert loaded == profile
        assert loaded.unigrams == profile.unigrams

    def test_from_dict_defaults(self) -> None:
        profile = LanguageProfile.from_dict(
            {
                "code": "mini",
                "name": "Mini",
                "native_name": "Mini",
                "alphabet": "ab",
                "unigrams": {"a": 1, "b": 1},
            }
        )
        assert dict(profile.bigrams) == {}
        assert dict(profile.trigrams) == {}
        assert dict(profile.words) == {}
        assert profile.source == ""
        assert profile.license == ""
        assert profile.reference_score is None
        assert profile.random_score is None

    def test_from_dict_missing_fields(self) -> None:
        with pytest.raises(ValueError, match="missing fields: code"):
            LanguageProfile.from_dict({"name": "X", "native_name": "X", "alphabet": "ab"})
        with pytest.raises(ValueError, match="missing fields"):
            LanguageProfile.from_dict({})

    def test_from_file_requires_json_object(self, tmp_path: Path) -> None:
        path = tmp_path / "bad.json"
        path.write_text("[1, 2, 3]", encoding="utf-8")
        with pytest.raises(ValueError, match="must contain an object"):
            LanguageProfile.from_file(path)

    def test_counts_are_read_only(self) -> None:
        profile = mini_profile()
        with pytest.raises(TypeError):
            profile.unigrams["a"] = 99  # type: ignore[index]
        with pytest.raises(TypeError):
            profile.words["a"] = 1  # type: ignore[index]

    @pytest.mark.parametrize(
        ("overrides", "message"),
        [
            ({"code": "X"}, "Language code must match"),
            ({"code": "x"}, "Language code must match"),
            ({"code": "1x"}, "Language code must match"),
            ({"code": "abcdefghijklmnopq"}, "Language code must match"),
            ({"name": "  "}, "must not be empty"),
            ({"native_name": ""}, "must not be empty"),
            ({"alphabet": "a"}, "at least two letters"),
            ({"alphabet": "aba"}, "must be unique"),
            ({"alphabet": "aBc"}, "single lowercase characters"),
            ({"alphabet": "abß"}, "no single-character uppercase"),
            ({"unigrams": {}}, "unigrams must not be empty"),
            ({"unigrams": {"a": -1, "b": 1, "c": 1}}, "non-negative integers"),
            ({"unigrams": {"a": True, "b": 1, "c": 1}}, "non-negative integers"),
            ({"unigrams": {"a": "1", "b": 1, "c": 1}}, "non-negative integers"),
            ({"unigrams": {"a": 1, "b": 1, "c": 1, "d": 1}}, "outside the alphabet"),
            ({"unigrams": {"a": 1, "b": 1, "c": 1, "": 1}}, "keys must be non-empty"),
            ({"unigrams": {1: 1, "a": 1, "b": 1, "c": 1}}, "keys must be non-empty"),
            ({"bigrams": {"ab": 1, "aa": 4, "abcd": 1}}, "Invalid bigram key"),
            ({"bigrams": {"ad": 1}}, "Invalid bigram key"),
            ({"trigrams": {"abc": 1, "ab": 2}}, "Invalid trigram key"),
            ({"trigrams": {"abd": 1}}, "Invalid trigram key"),
            ({"words": {"": 1}}, "keys must be non-empty"),
            ({"words": {"abz": 1}}, "Invalid word key"),
        ],
    )
    def test_validation_errors(self, overrides: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            mini_profile(**overrides)


class TestRegistry:
    def test_register_and_replace(self, clean_registries: None) -> None:
        profile = mini_profile()
        assert register_language(profile) is profile
        assert "xx" in language_codes()
        assert get_language("xx") is profile
        with pytest.raises(ValueError, match="already registered"):
            register_language(mini_profile(name="Duplicate"))

        replacement = mini_profile(name="Replacement")
        register_language(replacement, replace=True)
        assert get_language("xx") is replacement
        assert get_language("xx").name == "Replacement"
        assert language_codes() == ("en", "ru", "xx")

    def test_register_requires_profile_instance(self) -> None:
        with pytest.raises(TypeError, match="LanguageProfile"):
            register_language(MINI_DATA)  # type: ignore[arg-type]

    def test_resolve_language(self) -> None:
        assert resolve_language("Hello", "en").code == "en"
        assert resolve_language("Привет", "auto").code == "ru"
        assert resolve_language("Hello", "auto").code == "en"
        with pytest.raises(LanguageNotDetectedError, match="No supported language"):
            resolve_language("12345 !?", "auto")
        with pytest.raises(AmbiguousLanguageError) as excinfo:
            resolve_language("Hello Привет", "auto")
        assert excinfo.value.matches == ["en", "ru"]
        assert "Multiple languages match the text (en, ru)" in str(excinfo.value)
        custom = AmbiguousLanguageError(["xx", "yy"], "custom message")
        assert custom.matches == ["xx", "yy"]
        assert str(custom) == "custom message"
        with pytest.raises(UnknownLanguageError):
            resolve_language("Hello", "xx")

    def test_matching_languages(self, clean_registries: None) -> None:
        assert [p.code for p in matching_languages("Hello, мир!")] == ["en", "ru"]
        assert [p.code for p in matching_languages("Hello")] == ["en"]
        assert matching_languages("123 !?") == []
        register_language(mini_profile(alphabet="abc", unigrams={"a": 1, "b": 1, "c": 1}))
        assert [p.code for p in matching_languages("cab")] == ["en", "xx"]
        assert [p.code for p in matching_languages("cab р")] == ["en", "ru", "xx"]
