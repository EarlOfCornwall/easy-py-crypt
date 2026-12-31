"""Property-based tests for cipher invariants."""

from __future__ import annotations

import string
from collections import Counter

from hypothesis import given, settings
from hypothesis import strategies as st

from easy_py_crypt import Affine, Atbash, Caesar, RailFence, Substitution, Vigenere

EN = "abcdefghijklmnopqrstuvwxyz"
RU = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
EN_COPRIME = (1, 3, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25)
RU_COPRIME = (1, 2, 4, 5, 7, 8, 10, 13, 14, 16, 17, 19, 20, 23, 25, 26, 28, 29, 31, 32)

EN_TEXT = st.text(
    alphabet=list(string.ascii_letters + " .,!?;:-—()[]{}0123456789\n\t\"'éüßΩжЯ"),
    max_size=120,
)
RU_TEXT = st.text(
    alphabet=list(RU + RU.upper() + " .,!?;:-—()[]{}0123456789\n\t\"'abcXYZёЁ"),
    max_size=120,
)

SETTINGS = settings(max_examples=60, deadline=None)


@SETTINGS
@given(text=EN_TEXT, shift=st.integers(-40, 40))
def test_caesar_round_trip_en(text: str, shift: int) -> None:
    cipher = Caesar(shift=shift, language="en")
    encrypted = cipher.encrypt(text)
    assert len(encrypted) == len(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() in EN:
            assert result.lower() in EN
            assert result.isupper() == original.isupper()
        else:
            assert result == original


@SETTINGS
@given(text=RU_TEXT, shift=st.integers(-40, 40))
def test_caesar_round_trip_ru(text: str, shift: int) -> None:
    cipher = Caesar(shift=shift, language="ru")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() in RU:
            assert result.lower() in RU
            assert result.isupper() == original.isupper()
        else:
            assert result == original


@SETTINGS
@given(text=EN_TEXT)
def test_atbash_involution_en(text: str) -> None:
    cipher = Atbash(language="en")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    assert cipher.encrypt(encrypted) == text


@SETTINGS
@given(text=RU_TEXT)
def test_atbash_involution_ru(text: str) -> None:
    cipher = Atbash(language="ru")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    assert cipher.encrypt(encrypted) == text


@SETTINGS
@given(text=EN_TEXT, a=st.sampled_from(EN_COPRIME), b=st.integers(-30, 60))
def test_affine_round_trip_en(text: str, a: int, b: int) -> None:
    cipher = Affine(a=a, b=b, language="en")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() in EN:
            assert result.isupper() == original.isupper()
            assert result.lower() in EN
        else:
            assert result == original


@SETTINGS
@given(text=RU_TEXT, a=st.sampled_from(RU_COPRIME), b=st.integers(-40, 80))
def test_affine_round_trip_ru(text: str, a: int, b: int) -> None:
    cipher = Affine(a=a, b=b, language="ru")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() in RU:
            assert result.isupper() == original.isupper()
            assert result.lower() in RU
        else:
            assert result == original


@SETTINGS
@given(
    text=EN_TEXT,
    key=st.text(alphabet=list(EN), min_size=1, max_size=12),
)
def test_vigenere_round_trip_en(text: str, key: str) -> None:
    cipher = Vigenere(key=key, language="en")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() in EN:
            assert result.isupper() == original.isupper()
            assert result.lower() in EN
        else:
            assert result == original


@SETTINGS
@given(
    text=RU_TEXT,
    key=st.text(alphabet=list(RU), min_size=1, max_size=12),
)
def test_vigenere_round_trip_ru(text: str, key: str) -> None:
    cipher = Vigenere(key=key, language="ru")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text


@SETTINGS
@given(text=EN_TEXT, rails=st.integers(2, 20))
def test_rail_fence_round_trip_en(text: str, rails: int) -> None:
    cipher = RailFence(rails=rails, language="en")
    encrypted = cipher.encrypt(text)
    assert len(encrypted) == len(text)
    assert Counter(encrypted) == Counter(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() not in EN:
            assert result == original


@SETTINGS
@given(text=RU_TEXT, rails=st.integers(2, 20))
def test_rail_fence_round_trip_ru(text: str, rails: int) -> None:
    cipher = RailFence(rails=rails, language="ru")
    encrypted = cipher.encrypt(text)
    assert Counter(encrypted) == Counter(text)
    assert cipher.decrypt(encrypted) == text


@SETTINGS
@given(text=EN_TEXT, seed=st.integers(0, 10**9))
def test_substitution_round_trip_en(text: str, seed: int) -> None:
    key = Substitution.generate_key("en", seed=seed)
    assert sorted(key) == sorted(EN)
    cipher = Substitution(key=key, language="en")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() in EN:
            assert result.lower() in EN
            assert result.isupper() == original.isupper()
        else:
            assert result == original


@SETTINGS
@given(text=RU_TEXT, seed=st.integers(0, 10**9))
def test_substitution_round_trip_ru(text: str, seed: int) -> None:
    key = Substitution.generate_key("ru", seed=seed)
    assert sorted(key) == sorted(RU)
    cipher = Substitution(key=key, language="ru")
    encrypted = cipher.encrypt(text)
    assert cipher.decrypt(encrypted) == text
    for original, result in zip(text, encrypted, strict=True):
        if original.lower() not in RU:
            assert result == original


@SETTINGS
@given(
    shift=st.integers(0, 10_000),
    text=st.text(alphabet=list(EN + EN.upper() + " !?"), max_size=80),
)
def test_caesar_shifts_add_modulo_alphabet_size(shift: int, text: str) -> None:
    once = Caesar(shift=shift, language="en").encrypt(text)
    twice = Caesar(shift=shift, language="en").encrypt(once)
    combined = Caesar(shift=2 * shift, language="en").encrypt(text)
    assert twice == combined
    assert combined == Caesar(shift=(2 * shift) % 26, language="en").encrypt(text)


@SETTINGS
@given(
    text=EN_TEXT,
    rails=st.integers(2, 12),
)
def test_rail_fence_decrypt_of_encrypt_is_unique(text: str, rails: int) -> None:
    cipher = RailFence(rails=rails, language="en")
    encrypted = cipher.encrypt(text)
    decrypted = cipher.decrypt(encrypted)
    assert cipher.encrypt(decrypted) == encrypted
    # Encrypting then decrypting twice leaves the text unchanged.
    assert cipher.decrypt(cipher.encrypt(decrypted)) == decrypted
