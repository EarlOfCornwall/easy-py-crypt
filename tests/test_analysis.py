"""Tests for scoring, cipher cracking, and automatic cipher detection."""

from __future__ import annotations

import math
from dataclasses import dataclass

import pytest

from easy_py_crypt import (
    Affine,
    AnalysisNotSupportedError,
    AnalysisReport,
    Atbash,
    Caesar,
    CipherGuesser,
    ConfidenceLevel,
    EmptyInputError,
    Guess,
    InvalidParameterError,
    LanguageNotDetectedError,
    LanguageProfile,
    RailFence,
    Substitution,
    UnknownCipherError,
    UnknownLanguageError,
    Vigenere,
    get_language,
    guess,
    register_cipher,
    register_language,
)
from easy_py_crypt.analysis.engine import _confidence_level
from easy_py_crypt.analysis.scoring import WORD_WEIGHT, LanguageScorer, TextScore
from easy_py_crypt.ciphers.base import Cipher


def letter_stream(text: str, profile: LanguageProfile) -> str:
    return "".join(ch.lower() for ch in text if ch.lower() in profile.letter_set)


class TestScoring:
    def test_natural_text_scores_above_random_text(self) -> None:
        for code, natural, random_text in (
            (
                "en",
                "The quick brown fox jumps over the lazy dog. The and of to in is that.",
                "qxz jkw vbp fgh mnt rty lcd sdf zxc vbn",
            ),
            (
                "ru",
                "Съешь же ещё этих мягких французских булок, да выпей чаю.",
                "йцук енг шщзх фыва прол джэ ячсм ить бю",
            ),
        ):
            scorer = LanguageScorer(get_language(code))
            natural_score = scorer.score(natural)
            random_score = scorer.score(random_text)
            assert natural_score.letter_count > 0
            assert random_score.letter_count > 0
            assert natural_score.quality > random_score.quality + 1.0
            assert natural_score.lm_bpc > random_score.lm_bpc

    def test_score_components(self) -> None:
        profile = get_language("en")
        scorer = LanguageScorer(profile)
        text = "The and of to in, THE! and-of."
        result = scorer.score(text)
        assert isinstance(result, TextScore)
        assert result.letter_count == len(letter_stream(text, profile))
        assert result.word_coverage == 1.0
        assert math.isclose(result.quality, result.lm_bpc + WORD_WEIGHT, abs_tol=1e-12)
        assert math.isclose(result.quality, result.lm_bpc + 0.8, abs_tol=1e-12)

    def test_unknown_words_reduce_coverage(self) -> None:
        scorer = LanguageScorer(get_language("en"))
        known = scorer.score("the and of")
        unknown = scorer.score("zzx qqq vvv")
        assert known.word_coverage == 1.0
        assert unknown.word_coverage == 0.0
        assert known.quality > unknown.quality

    def test_no_letters(self) -> None:
        scorer = LanguageScorer(get_language("en"))
        for text in ("", "12345 !!!\n", "Привет"):
            result = scorer.score(text)
            assert result.letter_count == 0
            assert result.word_coverage == 0.0
            assert result.quality == float("-inf")
            assert result.lm_bpc == float("-inf")

    def test_quality_factor_clamps_and_interpolates(self) -> None:
        scorer = LanguageScorer(get_language("en"))
        assert scorer.quality_factor(scorer.random_score) == 0.0
        assert scorer.quality_factor(scorer.reference_score) == 1.0
        assert scorer.quality_factor(scorer.random_score - 5.0) == 0.0
        assert scorer.quality_factor(scorer.reference_score + 5.0) == 1.0
        midpoint = (scorer.random_score + scorer.reference_score) / 2
        assert scorer.quality_factor(midpoint) == pytest.approx(0.5)
        quarter = scorer.random_score + 0.25 * (scorer.reference_score - scorer.random_score)
        assert 0.0 < scorer.quality_factor(quarter) < 0.5

    def test_fallback_baselines_are_estimated(self) -> None:
        profile = LanguageProfile.from_dict(
            {
                "code": "zz",
                "name": "Test",
                "native_name": "Test",
                "alphabet": "abc",
                "unigrams": {"a": 10, "b": 5, "c": 1},
                "bigrams": {"ab": 6, "bc": 4, "ca": 1},
                "trigrams": {"abc": 2, "bca": 1},
                "words": {"ab": 3},
            }
        )
        scorer = LanguageScorer(profile)
        assert scorer.random_score < 0
        assert scorer.reference_score == pytest.approx(scorer.random_score + 2.0)

    def test_reference_score_is_bumped_above_random(self) -> None:
        profile = LanguageProfile.from_dict(
            {
                "code": "zz",
                "name": "Test",
                "native_name": "Test",
                "alphabet": "abc",
                "unigrams": {"a": 10, "b": 5, "c": 1},
                "reference_score": -5.0,
                "random_score": -1.0,
            }
        )
        scorer = LanguageScorer(profile)
        assert scorer.random_score == -1.0
        assert scorer.reference_score == -0.5

    def test_profile_without_unigram_counts_weights(self) -> None:
        profile = LanguageProfile.from_dict(
            {
                "code": "zz",
                "name": "Test",
                "native_name": "Test",
                "alphabet": "ab",
                "unigrams": {"a": 0, "b": 0},
            }
        )
        with pytest.raises(ValueError, match="no unigram counts"):
            LanguageScorer(profile)

    def test_builtin_baselines_are_sane(self) -> None:
        for code in ("en", "ru"):
            profile = get_language(code)
            scorer = LanguageScorer(profile)
            assert scorer.random_score == profile.random_score
            assert scorer.reference_score == profile.reference_score
            assert scorer.reference_score > scorer.random_score + 2.0


class TestCracking:
    @pytest.mark.parametrize(
        ("samples", "language"),
        [
            (
                "The Moon is the only natural satellite of Earth. "
                "It orbits Earth in an elliptical path.",
                "en",
            ),
            (
                "Луна — единственный естественный спутник Земли. Он обращается вокруг Земли.",
                "ru",
            ),
        ],
    )
    def test_caesar_crack(self, samples: str, language: str) -> None:
        ciphertext = Caesar(shift=7, language=language).encrypt(samples)
        guesses = Caesar.crack(ciphertext, language=language, limit=3)
        assert len(guesses) == 3
        assert guesses[0].cipher == "caesar"
        assert guesses[0].cipher_name == "Caesar cipher"
        assert guesses[0].params == {"shift": 7}
        assert guesses[0].text == samples
        assert guesses[0].language == language
        assert guesses[0].level is ConfidenceLevel.HIGH
        assert guesses[0].confidence > 0.8
        assert all(guess.cipher == "caesar" for guess in guesses)
        assert not any(guess.is_plaintext for guess in guesses)

    @pytest.mark.parametrize(
        ("text", "language"),
        [
            ("The Moon is the only natural satellite of Earth.", "en"),
            ("Луна — единственный естественный спутник Земли.", "ru"),
        ],
    )
    def test_atbash_crack(self, text: str, language: str) -> None:
        ciphertext = Atbash(language=language).encrypt(text)
        top = Atbash.crack(ciphertext, language=language, limit=1)[0]
        assert top.params == {}
        assert top.text == text
        assert top.cipher == "atbash"
        assert top.confidence > 0.8

    def test_affine_crack(self) -> None:
        text = (
            "The Moon is the only natural satellite of Earth. It orbits Earth in an "
            "elliptical path with distances varying between perigee and apogee."
        )
        ciphertext = Affine(a=5, b=8, language="en").encrypt(text)
        guesses = Affine.crack(ciphertext, language="en", limit=3)
        assert guesses[0].params == {"a": 5, "b": 8}
        assert guesses[0].text == text
        assert guesses[0].confidence > 0.8

    def test_rail_fence_crack(self) -> None:
        text = (
            "The Moon is the only natural satellite of Earth. It orbits Earth in an "
            "elliptical path with distances varying between perigee and apogee."
        )
        ciphertext = RailFence(rails=5, language="en").encrypt(text)
        top = RailFence.crack(ciphertext, language="en", limit=3)[0]
        assert top.params == {"rails": 5}
        assert top.text == text
        assert top.confidence > 0.8

    def test_vigenere_crack_en(self, sample_en: str) -> None:
        text = sample_en[:324]
        ciphertext = Vigenere(key="SECRET", language="en").encrypt(text)
        guesses = Vigenere.crack(ciphertext, language="en", limit=3)
        assert guesses[0].params == {"key": "secret"}
        assert guesses[0].text == text
        assert guesses[0].confidence > 0.8
        assert len(guesses) == 3
        assert all(guess.cipher == "vigenere" for guess in guesses)
        assert guesses[0].score >= guesses[1].score >= guesses[2].score

    def test_vigenere_crack_ru(self, corpus_ru: str) -> None:
        text = corpus_ru.split("\n\n")[0]
        ciphertext = Vigenere(key="ТАЙНА", language="ru").encrypt(text)
        guesses = Vigenere.crack(ciphertext, language="ru", limit=2)
        assert guesses[0].params == {"key": "тайна"}
        assert guesses[0].text == text
        assert guesses[0].confidence > 0.8
        assert len(guesses) == 2

    def test_substitution_crack_en(self, sample_en: str) -> None:
        key = Substitution.generate_key("en", seed=6)
        ciphertext = Substitution(key=key, language="en").encrypt(sample_en)
        guesses = Substitution.crack(ciphertext, language="en", limit=3)
        top = guesses[0]
        assert top.cipher == "substitution"
        assert top.text == sample_en
        assert top.level is ConfidenceLevel.HIGH
        assert top.confidence > 0.8
        assert len(top.params["key"]) == 26
        assert Substitution(key=top.params["key"], language="en").encrypt(sample_en) == ciphertext
        scores = [guess.score for guess in guesses]
        assert scores == sorted(scores, reverse=True)

    def test_substitution_crack_ru(self, sample_ru: str) -> None:
        key = Substitution.generate_key("ru", seed=1)
        ciphertext = Substitution(key=key, language="ru").encrypt(sample_ru)
        top = Substitution.crack(ciphertext, language="ru", limit=2)[0]
        assert top.text == sample_ru
        assert top.level is ConfidenceLevel.HIGH
        assert len(top.params["key"]) == 33
        assert Substitution(key=top.params["key"], language="ru").encrypt(sample_ru) == ciphertext

    def test_substitution_is_deterministic(self) -> None:
        text = (
            "Cryptography is the practice and study of techniques for secure communication "
            "in the presence of adversarial behavior."
        )
        key = Substitution.generate_key("en", seed=4)
        ciphertext = Substitution(key=key, language="en").encrypt(text)
        first = Substitution.crack(ciphertext, language="en", limit=5)
        second = Substitution.crack(ciphertext, language="en", limit=5)
        assert [(g.params, g.text, g.score) for g in first] == [
            (g.params, g.text, g.score) for g in second
        ]
        assert 1 <= len(first) <= 5

    def test_crack_operations_support_files_and_short_inputs(self) -> None:
        assert RailFence.crack("ab", language="en") == []
        assert RailFence.crack("a!b", language="en") == []
        # Ciphers that produce proposals still work on one-letter inputs.
        for cipher_cls, text in (
            (Caesar, "a"),
            (Atbash, "a"),
            (Affine, "a"),
        ):
            guesses = cipher_cls.crack(text, language="en", limit=1)
            assert len(guesses) == 1
            assert guesses[0].cipher == cipher_cls.slug

    def test_crack_with_auto_language(self, sample_en: str) -> None:
        text = sample_en[:160]
        ciphertext = Caesar(shift=4, language="en").encrypt(text)
        guesses = Caesar.crack(ciphertext, language="auto", limit=1)
        assert len(guesses) == 1
        assert guesses[0].language == "en"
        assert guesses[0].params == {"shift": 4}
        assert guesses[0].text == text

    def test_custom_analyzer_deduplicates_equivalent_plaintexts(self) -> None:
        from dataclasses import dataclass

        from easy_py_crypt import Proposal

        @dataclass(frozen=True, kw_only=True)
        class TwoWay(Caesar):
            slug = "two_way"
            name = "Two-way"
            summary = "Test cipher with equivalent proposals."
            analyzable = True

            @classmethod
            def _propose(cls, text, profile, scorer):
                yield Proposal(params={"shift": 1}, text="HELLO WORLD", key_bits=500.0)
                yield Proposal(params={"shift": 2}, text="hello world", key_bits=1.0)

        guesses = TwoWay.crack("KHOOR ZRUOG", language="en", limit=5)
        assert len(guesses) == 1
        assert guesses[0].params == {"shift": 2}
        assert guesses[0].text == "hello world"

    def test_empty_proposals_are_handled(self) -> None:
        from dataclasses import dataclass

        from easy_py_crypt import Proposal

        @dataclass(frozen=True, kw_only=True)
        class Letterless(Caesar):
            slug = "letterless"
            name = "Letterless"
            summary = "Test cipher with letterless proposals."
            analyzable = True

            @classmethod
            def _propose(cls, text, profile, scorer):
                yield Proposal(params={"shift": 0}, text="12345 !!!", key_bits=0.0)

        assert Letterless.crack("abc", language="en") == []

    def test_crack_validation(self) -> None:
        for bad in ("", "   ", "\n\t"):
            with pytest.raises(EmptyInputError, match="Text is empty"):
                Caesar.crack(bad, language="en")
        with pytest.raises(TypeError):
            Caesar.crack(None)  # type: ignore[arg-type]
        for limit in (0, -1, True, "2"):
            with pytest.raises(InvalidParameterError, match="positive integer"):
                Caesar.crack("abc", language="en", limit=limit)  # type: ignore[arg-type]
        with pytest.raises(LanguageNotDetectedError):
            Caesar.crack("12345 !?", language="auto")
        with pytest.raises(EmptyInputError, match="no English letters"):
            Caesar.crack("Привет", language="en")
        with pytest.raises(UnknownLanguageError):
            Caesar.crack("Hello", language="xx")

    def test_crack_requires_analyzable_cipher(self, clean_registries: None) -> None:
        @dataclass(frozen=True, kw_only=True)
        class NotAnalyzable(Caesar):
            slug = "not_analyzable"
            name = "Not analyzable"
            summary = "Cipher without an analyzer."
            analyzable = False

        register_cipher(NotAnalyzable)
        with pytest.raises(AnalysisNotSupportedError, match="does not support"):
            NotAnalyzable.crack("abc", language="en")
        with pytest.raises(AnalysisNotSupportedError):
            CipherGuesser(ciphers=["not_analyzable"])

        # Base class implementation is a no-op generator when called directly.
        @dataclass(frozen=True, kw_only=True)
        class Unregistered(Cipher):
            slug = "unregistered"
            name = "Unregistered"
            summary = "Not registered."

            def _encrypt(self, text: str, profile: LanguageProfile) -> str:
                return text

            def _decrypt(self, text: str, profile: LanguageProfile) -> str:
                return text

        assert list(Unregistered._propose("abc", get_language("en"), object())) == []  # type: ignore[arg-type]


class TestDetector:
    def test_full_detector_finds_vigenere(self, sample_en: str) -> None:
        plain = sample_en[:324]
        ciphertext = Vigenere(key="SECRET", language="en").encrypt(plain)
        report = CipherGuesser(limit=5).guess(ciphertext)
        assert report.text == ciphertext
        best = report.best
        assert best is not None
        assert best.cipher == "vigenere"
        assert best.params == {"key": "secret"}
        assert best.text == plain
        assert best.language == "en"
        assert best.level is ConfidenceLevel.HIGH
        assert best.confidence > 0.8
        assert best.is_plaintext is False
        assert report.guesses[0] is best
        assert len(report.guesses) <= 5
        scores = [g.score for g in report.guesses]
        assert scores == sorted(scores, reverse=True)
        assert any(g.confidence < 0.01 for g in report.guesses[1:])

    def test_detector_ranks_plaintext_first(self, sample_en: str) -> None:
        text = sample_en[:324]
        report = CipherGuesser(
            languages=["en"],
            ciphers=["caesar", "atbash", "affine", "rail_fence"],
            limit=5,
        ).guess(text)
        best = report.best
        assert best is not None
        assert best.is_plaintext
        assert best.cipher == "plaintext"
        assert best.cipher_name == "Plaintext (no cipher)"
        assert best.params == {}
        assert best.text == text
        assert best.language == "en"
        assert best.level is ConfidenceLevel.HIGH
        assert best.confidence > 0.8
        # Caesar shift 0 reproduces the input and must be deduplicated with plaintext.
        expected_stream = letter_stream(text, get_language("en"))
        matching = [
            g
            for g in report.guesses
            if letter_stream(g.text, get_language("en")) == expected_stream
        ]
        assert len(matching) == 1
        assert matching[0].is_plaintext

    def test_detector_finds_caesar_in_russian(self, corpus_ru: str) -> None:
        text = corpus_ru.split("\n\n")[0]
        ciphertext = Caesar(shift=7, language="ru").encrypt(text)
        report = CipherGuesser(
            languages=["ru"],
            ciphers=["caesar", "rail_fence"],
            limit=3,
        ).guess(ciphertext)
        best = report.best
        assert best is not None
        assert best.cipher == "caesar"
        assert best.params == {"shift": 7}
        assert best.language == "ru"
        assert best.text == text
        assert best.confidence > 0.8
        assert len(report.guesses) == 3

    def test_detector_respects_language_and_cipher_filters(self, sample_en: str) -> None:
        ciphertext = Atbash(language="en").encrypt(sample_en[:150])
        report = CipherGuesser(languages=["en"], ciphers=["atbash"], limit=2).guess(ciphertext)
        assert [g.cipher for g in report.guesses] == ["atbash", "plaintext"]
        assert all(g.language == "en" for g in report.guesses)

        with pytest.raises(LanguageNotDetectedError, match="No letters matching"):
            CipherGuesser(languages=["ru"]).guess("Hello, world!")
        with pytest.raises(LanguageNotDetectedError):
            CipherGuesser(languages=["en"]).guess("Привет, мир!")
        with pytest.raises(LanguageNotDetectedError):
            CipherGuesser(languages=["en", "ru"]).guess("12345 !!!")

    def test_detector_validation(self) -> None:
        with pytest.raises(EmptyInputError):
            CipherGuesser().guess("   ")
        with pytest.raises(TypeError):
            CipherGuesser().guess(123)  # type: ignore[arg-type]
        with pytest.raises(InvalidParameterError, match="positive integer"):
            CipherGuesser(limit=0)
        with pytest.raises(InvalidParameterError, match="positive integer"):
            CipherGuesser(limit=True)
        with pytest.raises(InvalidParameterError, match="languages"):
            CipherGuesser(languages=[])
        with pytest.raises(InvalidParameterError, match="ciphers"):
            CipherGuesser(ciphers=[])
        with pytest.raises(UnknownLanguageError):
            CipherGuesser(languages=["xx"])
        with pytest.raises(UnknownCipherError):
            CipherGuesser(ciphers=["missing"])

    def test_guesser_deduplicates_options(self, sample_en: str) -> None:
        text = sample_en[:150]
        ciphertext = Atbash(language="en").encrypt(text)
        report = CipherGuesser(languages=["en", "en"], ciphers=["atbash", "atbash"], limit=5).guess(
            ciphertext
        )
        assert report.best is not None
        assert report.best.cipher == "atbash"
        assert [g.cipher for g in report.guesses] == ["atbash", "plaintext"]

    def test_guess_convenience_wrapper(self, sample_en: str) -> None:
        plain = sample_en[:200]
        ciphertext = Caesar(shift=11, language="en").encrypt(plain)
        report = guess(ciphertext, languages=["en"], ciphers=["caesar"], limit=2)
        assert isinstance(report, AnalysisReport)
        assert report.best is not None
        assert report.best.cipher == "caesar"
        assert report.best.params == {"shift": 11}
        assert report.best.text == plain

    def test_detector_with_custom_language(self, clean_registries: None) -> None:
        profile = LanguageProfile.from_dict(
            {
                "code": "xx",
                "name": "Testish",
                "native_name": "Testish",
                "alphabet": "abc",
                "unigrams": {"a": 10, "b": 5, "c": 2},
                "bigrams": {"ab": 6, "bc": 5, "ca": 4, "aa": 2, "bb": 1},
                "trigrams": {"abc": 4, "bca": 4, "cab": 4, "aba": 2, "bcb": 1},
                "words": {"ab": 3, "cab": 2, "abc": 1},
            }
        )
        register_language(profile)
        text = "abcab cab abca cab ab abcab"
        ciphertext = Caesar(shift=1, language="xx").encrypt(text)
        guesses = Caesar.crack(ciphertext, language="xx", limit=3)
        assert guesses[0].params == {"shift": 1}
        assert guesses[0].text == text
        report = CipherGuesser(languages=["xx"], ciphers=["caesar"]).guess(ciphertext)
        assert report.best is not None
        assert report.best.cipher == "caesar"
        assert report.best.params == {"shift": 1}
        assert report.best.text == text
        assert report.best.language == "xx"


class TestModels:
    def test_confidence_level_thresholds(self) -> None:
        assert _confidence_level(1.0) is ConfidenceLevel.HIGH
        assert _confidence_level(0.8) is ConfidenceLevel.HIGH
        assert _confidence_level(0.7999) is ConfidenceLevel.MEDIUM
        assert _confidence_level(0.5) is ConfidenceLevel.MEDIUM
        assert _confidence_level(0.4999) is ConfidenceLevel.LOW
        assert _confidence_level(0.0) is ConfidenceLevel.LOW
        assert ConfidenceLevel.HIGH.value == "high"
        assert ConfidenceLevel("medium") is ConfidenceLevel.MEDIUM

    def test_guess_and_report_serialization(self) -> None:
        guess_obj = Guess(
            cipher="caesar",
            cipher_name="Caesar cipher",
            params={"shift": 3},
            language="en",
            text="Hello",
            score=-3.12345678,
            confidence=0.91234567,
            level=ConfidenceLevel.HIGH,
        )
        payload = guess_obj.to_dict()
        assert payload == {
            "cipher": "caesar",
            "cipher_name": "Caesar cipher",
            "params": {"shift": 3},
            "language": "en",
            "text": "Hello",
            "score": -3.123457,
            "confidence": 0.912346,
            "level": "high",
        }
        payload["params"]["shift"] = 99
        assert guess_obj.params == {"shift": 3}
        assert guess_obj.is_plaintext is False

        report = AnalysisReport(text="Khoor", guesses=(guess_obj,))
        report_payload = report.to_dict()
        assert report_payload["text"] == "Khoor"
        assert report_payload["best"] == guess_obj.to_dict()
        assert report_payload["guesses"] == [guess_obj.to_dict()]
        assert report.best is guess_obj

    def test_empty_report(self) -> None:
        report = AnalysisReport(text="???", guesses=())
        assert report.best is None
        assert report.to_dict() == {"text": "???", "guesses": [], "best": None}
        plain = Guess(
            cipher="plaintext",
            cipher_name="Plaintext (no cipher)",
            params={},
            language="en",
            text="Hello",
            score=-3.0,
            confidence=1.0,
            level=ConfidenceLevel.HIGH,
        )
        assert plain.is_plaintext
