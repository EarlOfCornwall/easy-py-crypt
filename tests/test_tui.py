"""Tests for the bilingual Textual TUI and its helper modules."""

from __future__ import annotations

import locale
from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Input,
    Label,
    Select,
    Static,
    TabbedContent,
    TextArea,
)

from easy_py_crypt.tui.app import COMPACT_HEIGHT, EasyCryptApp, run_tui
from easy_py_crypt.tui.i18n import (
    CATALOGS,
    DEFAULT_LANGUAGE,
    detect_ui_language,
    normalize_ui_language,
    translate,
)
from easy_py_crypt.tui.modals import HelpScreen, LoadFileScreen, SaveCopyScreen

RU_ALPHABET = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"


async def settle(pilot: Pilot[None], times: int = 2) -> None:
    for _ in range(times):
        await pilot.pause()


def notifications(app: EasyCryptApp) -> list[tuple[str, str]]:
    return [(str(item.message), item.severity) for item in app._notifications]


def last_notification(app: EasyCryptApp) -> tuple[str, str]:
    items = notifications(app)
    assert items, "expected at least one notification"
    return items[-1]


def select_options(select: Select) -> list[tuple[str, object]]:
    return [(str(prompt), value) for prompt, value in select._options if value is not Select.NULL]


class TestI18n:
    def test_catalogs_match_and_have_no_empty_values(self) -> None:
        assert set(CATALOGS) == {"en", "ru"}
        assert set(CATALOGS["en"]) == set(CATALOGS["ru"])
        assert len(CATALOGS["en"]) > 90
        for catalog in CATALOGS.values():
            for key, value in catalog.items():
                assert key
                assert value.strip()

    def test_translate_and_formatting(self) -> None:
        assert translate("en", "help") == "Help"
        assert translate("ru", "help") == "Справка"
        assert translate("ru", "notify.key_generated", language="en") == (
            "Сгенерирован ключ для языка en. Его можно изменить."
        )
        assert translate("en", "notify.file_loaded", name="notes.txt", chars=5) == (
            "Loaded notes.txt (5 characters)."
        )
        assert translate("en", "error.prefix", message="boom") == "Error: boom"
        assert translate("en", "does.not.exist") == "does.not.exist"

    def test_translate_falls_back_to_english(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(CATALOGS, "ru", {})
        assert translate("ru", "help") == "Help"
        monkeypatch.setitem(CATALOGS, "ru", {"help": "Справка"})
        assert translate("ru", "help") == "Справка"
        assert translate("ru", "brand") == "easy-py-crypt"

    def test_detect_ui_language_from_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
            monkeypatch.delenv(variable, raising=False)
        monkeypatch.setattr(locale, "getlocale", lambda: (None, None))
        assert detect_ui_language() == DEFAULT_LANGUAGE == "en"

        monkeypatch.setenv("LANG", "ru_RU.UTF-8")
        assert detect_ui_language() == "ru"

        monkeypatch.setenv("LC_MESSAGES", "en_US.UTF-8")
        assert detect_ui_language() == "en"

        monkeypatch.setenv("LC_ALL", "ru_RU.UTF-8")
        assert detect_ui_language() == "ru"

        monkeypatch.setenv("LC_ALL", "en_GB.UTF-8")
        assert detect_ui_language() == "en"

        monkeypatch.delenv("LC_MESSAGES")
        monkeypatch.delenv("LANG")
        monkeypatch.setenv("LC_ALL", "de_DE.UTF-8")
        monkeypatch.setattr(locale, "getlocale", lambda: ("ru_RU", "UTF-8"))
        assert detect_ui_language() == "ru"

        monkeypatch.setattr(locale, "getlocale", lambda: ("de_DE", "UTF-8"))
        assert detect_ui_language() == "en"

        monkeypatch.setattr(locale, "getlocale", lambda: ("ru_RU", "UTF-8"))
        assert detect_ui_language() == "ru"

    def test_detect_handles_locale_errors(self, monkeypatch: pytest.MonkeyPatch) -> None:
        for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
            monkeypatch.delenv(variable, raising=False)

        def broken_getlocale() -> tuple[str | None, str | None]:
            raise ValueError("unknown locale")

        monkeypatch.setattr(locale, "getlocale", broken_getlocale)
        assert detect_ui_language() == "en"

        monkeypatch.setenv("LANG", "")
        monkeypatch.setattr(locale, "getlocale", lambda: (None, None))
        assert detect_ui_language() == "en"

    def test_normalize_ui_language(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert normalize_ui_language("en") == "en"
        assert normalize_ui_language("ru") == "ru"
        monkeypatch.setenv("LC_ALL", "ru_RU.UTF-8")
        assert normalize_ui_language("auto") == "ru"
        monkeypatch.setenv("LC_ALL", "en_US.UTF-8")
        assert normalize_ui_language("auto") == "en"
        with pytest.raises(ValueError, match="Unsupported interface language"):
            normalize_ui_language("de")
        with pytest.raises(ValueError, match="Unsupported interface language"):
            EasyCryptApp(ui_lang="fr")

    def test_run_tui_launches_app_with_language(self, monkeypatch: pytest.MonkeyPatch) -> None:
        launched: list[str] = []

        class FakeApp:
            def __init__(self, *, ui_lang: str) -> None:
                self.ui_lang = ui_lang

            def run(self) -> None:
                launched.append(self.ui_lang)

        monkeypatch.setattr("easy_py_crypt.tui.app.EasyCryptApp", FakeApp)
        run_tui(ui_lang="ru")
        run_tui()
        assert launched == ["ru", "auto"]


class TestLayoutAndBindings:
    async def test_initial_layout_large_and_compact(self) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(120, 40)) as pilot:
            await settle(pilot)
            assert app.ui_lang == "en"
            assert app.size.height >= COMPACT_HEIGHT
            assert not app.screen.has_class("compact")
            assert str(app.query_one("#brand", Static).content) == "easy-py-crypt"
            assert str(app.query_one("#tagline", Static).content).startswith("classical ciphers")
            assert str(app.query_one("#source-label", Static).content) == "No file loaded"
            assert app.query_one("#input-text", TextArea).has_focus
            assert str(app.query_one("#run-btn", Button).label) == "Encrypt"
            assert str(app.query_one("#analyze-btn", Button).label) == "Analyze"
            assert app.query_one("#cipher-select", Select).value == "caesar"
            assert app.query_one("#direction-select", Select).value == "encrypt"
            assert app.query_one("#cipher-language-select", Select).value == "auto"
            assert app.query_one("#param-shift", Input).value == "3"
            assert app.query_one("#generate-key-btn", Button).has_class("hidden")
            assert app.query_one("#save-copy-btn", Button).disabled
            assert app.query_one("#output-text", TextArea).read_only
            assert app.query_one("#guess-preview", TextArea).read_only
            assert app.query_one("#workspace-tabs", TabbedContent).active == "tab-cipher"

            table = app.query_one("#guess-table", DataTable)
            assert [str(column.label) for column in table.columns.values()] == [
                "#",
                "Cipher",
                "Key",
                "Lang",
                "Score",
                "Confidence",
            ]
            assert table.row_count == 0

            assert select_options(app.query_one("#cipher-select", Select)) == [
                ("Caesar cipher", "caesar"),
                ("Atbash cipher", "atbash"),
                ("Affine cipher", "affine"),
                ("Vigenère cipher", "vigenere"),
                ("Rail Fence cipher", "rail_fence"),
                ("Monoalphabetic substitution", "substitution"),
            ]
            assert select_options(app.query_one("#cipher-language-select", Select)) == [
                ("Auto-detect", "auto"),
                ("English (en)", "en"),
                ("Русский (ru)", "ru"),
            ]
            assert select_options(app.query_one("#analysis-cipher-select", Select))[0] == (
                "All supported ciphers",
                "all",
            )
            assert [
                value
                for _label, value in select_options(
                    app.query_one("#analysis-cipher-select", Select)
                )
            ] == [
                "all",
                "caesar",
                "atbash",
                "affine",
                "vigenere",
                "rail_fence",
                "substitution",
            ]

            await pilot.resize_terminal(80, 24)
            await settle(pilot, 3)
            assert app.size.height == 24 < COMPACT_HEIGHT
            assert app.screen.has_class("compact")
            for selector in (
                "#top-bar",
                "#input-card",
                "#workspace-tabs",
                "#status-bar",
                "#guess-table",
                "#output-text",
                "#guess-preview",
            ):
                region = app.query_one(selector).region
                assert region.y >= 0, selector
                assert region.x >= 0, selector
                assert region.y + region.height <= 24, selector
                assert region.x + region.width <= 80, selector

            await pilot.resize_terminal(130, 45)
            await settle(pilot, 3)
            assert app.size.height == 45 >= COMPACT_HEIGHT
            assert not app.screen.has_class("compact")

    async def test_compact_class_stays_in_sync_while_modal_is_open(self) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(80, 24)) as pilot:
            await settle(pilot)
            assert app.screen.has_class("compact")
            await pilot.press("f1")
            await settle(pilot)
            assert isinstance(app.screen, HelpScreen)
            assert app.screen_stack[0].has_class("compact")
            await pilot.resize_terminal(130, 45)
            await settle(pilot, 3)
            assert not app.screen_stack[0].has_class("compact")
            await pilot.press("escape")
            await settle(pilot)
            assert not isinstance(app.screen, HelpScreen)
            assert not app.screen.has_class("compact")

    async def test_help_modal_and_keyboard_shortcuts(self) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(120, 45)) as pilot:
            await settle(pilot)
            app.query_one("#input-text", TextArea).load_text("Hello")
            app.query_one("#input-text", TextArea).focus()
            await pilot.press("f5")
            await settle(pilot)
            assert app.query_one("#output-text", TextArea).text == "Khoor"
            assert last_notification(app)[1] == "information"

            await pilot.press("f1")
            await settle(pilot)
            assert isinstance(app.screen, HelpScreen)
            assert str(app.screen.query_one(".modal-title", Static).content) == "Help & shortcuts"
            body = str(app.screen.query_one(".modal-body", Static).content)
            assert "WORKFLOW" in body
            assert "SHORTCUTS" in body
            assert "F1" in body
            close_button = app.screen.query_one("#close-btn", Button)
            assert close_button.has_focus
            assert str(close_button.label) == "Close"
            await pilot.press("escape")
            await settle(pilot)
            assert not isinstance(app.screen, HelpScreen)

            app.query_one("#help-btn", Button).press()
            await settle(pilot)
            assert isinstance(app.screen, HelpScreen)
            await pilot.press("f1")
            await settle(pilot)
            assert not isinstance(app.screen, HelpScreen)

            app.query_one("#help-btn", Button).press()
            await settle(pilot)
            assert isinstance(app.screen, HelpScreen)
            app.screen.query_one("#close-btn", Button).press()
            await settle(pilot)
            assert not isinstance(app.screen, HelpScreen)

            # F5 runs whichever tab is active.
            app.clear_notifications()
            app.query_one("#workspace-tabs", TabbedContent).active = "tab-analyze"
            app.query_one("#analysis-cipher-select", Select).value = "caesar"
            app.query_one("#analysis-language-select", Select).value = "en"
            await settle(pilot)
            app.query_one("#input-text", TextArea).focus()
            await pilot.press("f5")
            await settle(pilot, 3)
            assert app.query_one("#guess-table", DataTable).row_count == 5
            assert last_notification(app) == (
                "Analysis complete: 5 hypotheses.",
                "information",
            )

            await pilot.press("ctrl+q")
            await settle(pilot)
            assert app._exit is True


class TestCipherWorkspace:
    async def test_transform_encrypt_decrypt_and_validation(self) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(120, 45)) as pilot:
            await settle(pilot)

            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert last_notification(app) == (
                "Error: Enter, paste, or load some text first.",
                "error",
            )
            assert app.query_one("#output-text", TextArea).text == ""

            app.clear_notifications()
            app.query_one("#input-text", TextArea).load_text("Hello, world!")
            app.query_one("#param-shift", Input).value = "abc"
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert last_notification(app) == ("Error: Shift must be a whole number.", "error")
            assert app.query_one("#output-text", TextArea).text == ""
            assert app.query_one("#save-copy-btn", Button).disabled

            app.clear_notifications()
            app.query_one("#param-shift", Input).value = "0"
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert last_notification(app) == (
                "Error: Shift must be between 1 and 32.",
                "error",
            )
            assert app.query_one("#output-text", TextArea).text == ""

            app.clear_notifications()
            app.query_one("#param-shift", Input).value = "7"
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert app.query_one("#output-text", TextArea).text == "Olssv, dvysk!"
            assert last_notification(app) == (
                "Text encrypted. Review the result and save it as a copy.",
                "information",
            )
            assert not app.query_one("#save-copy-btn", Button).disabled
            assert app._last_marker == "encrypted"

            app.clear_notifications()
            direction = app.query_one("#direction-select", Select)
            direction.value = "decrypt"
            await settle(pilot)
            assert app._direction == "decrypt"
            assert str(app.query_one("#run-btn", Button).label) == "Decrypt"
            app.query_one("#input-text", TextArea).load_text("Olssv, dvysk!")
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert app.query_one("#output-text", TextArea).text == "Hello, world!"
            assert last_notification(app) == (
                "Text decrypted. Review the result and save it as a copy.",
                "information",
            )
            assert app._last_marker == "decrypted"

            # Required parameter and cipher-level key validation.
            app.clear_notifications()
            app.query_one("#cipher-select", Select).value = "vigenere"
            await settle(pilot, 3)
            assert app.query_one("#param-key", Input).value == ""
            assert app.query_one("#param-key", Input).has_class("param-str")
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert last_notification(app) == ("Error: Keyword is required.", "error")

            app.clear_notifications()
            app.query_one("#param-key", Input).value = "123"
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            message, severity = last_notification(app)
            assert severity == "error"
            assert message.startswith("Error: ")
            assert "not a letter" in message
            assert "Vigenère" in message

            # Empty optional int parameters fall back to their default; range
            # validation runs before the cipher is constructed.
            app.clear_notifications()
            direction.value = "encrypt"
            await settle(pilot)
            app.query_one("#cipher-select", Select).value = "rail_fence"
            await settle(pilot, 3)
            app.query_one("#input-text", TextArea).load_text("Hello, world!")
            app.query_one("#param-rails", Input).value = ""
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert app.query_one("#output-text", TextArea).text == "Holel, wrdlo!"
            assert last_notification(app)[0].startswith("Text encrypted.")

            app.clear_notifications()
            app.query_one("#param-rails", Input).value = "1"
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert last_notification(app) == (
                "Error: Rails must be between 2 and 16.",
                "error",
            )

            # Language auto-detection fails clearly for letterless input.
            app.clear_notifications()
            app.query_one("#input-text", TextArea).load_text("12345 !!!")
            app.query_one("#cipher-select", Select).value = "caesar"
            await settle(pilot, 3)
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            message, severity = last_notification(app)
            assert severity == "error"
            assert "No supported language letters were found" in message

            # Mixed-script text requires an explicit language.
            app.clear_notifications()
            app.query_one("#input-text", TextArea).load_text("Hello Привет")
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            message, severity = last_notification(app)
            assert severity == "error"
            assert "Multiple languages match the text" in message

    async def test_cipher_switching_and_key_generation(self) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(120, 45)) as pilot:
            await settle(pilot)
            plain = "Привет, мир! Это тестовый текст."
            app.query_one("#input-text", TextArea).load_text(plain)
            app.query_one("#cipher-select", Select).value = "substitution"
            await settle(pilot, 3)

            assert app.query_one("#param-key", Input).value == ""
            assert app.query_one("#param-key", Input).has_class("param-str")
            key_button = app.query_one("#generate-key-btn", Button)
            assert not key_button.has_class("hidden")
            summary = str(app.query_one("#cipher-summary", Static).content)
            assert "permutation" in summary

            # Auto language comes from the Russian input text.
            key_button.press()
            await settle(pilot)
            generated = app.query_one("#param-key", Input).value
            assert len(generated) == 33
            assert set(generated) == set(RU_ALPHABET)
            assert generated == generated.lower()
            assert last_notification(app) == (
                "Generated a key for ru. You can edit it.",
                "information",
            )

            app.clear_notifications()
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            encrypted = app.query_one("#output-text", TextArea).text
            assert encrypted != plain
            assert len(encrypted) == len(plain)
            assert app.query_one("#param-key", Input).value == generated

            # Decrypt the result with the same key.
            app.query_one("#direction-select", Select).value = "decrypt"
            await settle(pilot)
            app.query_one("#input-text", TextArea).load_text(encrypted)
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert app.query_one("#output-text", TextArea).text == plain

            # Explicit English language generates a 26-letter key.
            app.query_one("#cipher-language-select", Select).value = "en"
            await settle(pilot)
            app.query_one("#generate-key-btn", Button).press()
            await settle(pilot)
            english_key = app.query_one("#param-key", Input).value
            assert len(english_key) == 26
            assert set(english_key) == set("abcdefghijklmnopqrstuvwxyz")
            assert last_notification(app) == (
                "Generated a key for en. You can edit it.",
                "information",
            )

            # Switching away hides the key generator and shows the new params.
            app.query_one("#cipher-select", Select).value = "rail_fence"
            await settle(pilot, 3)
            assert app.query_one("#generate-key-btn", Button).has_class("hidden")
            assert app.query_one("#param-rails", Input).value == "3"
            assert app._current_cipher == "rail_fence"
            assert [spec.name for spec in app._param_specs] == ["rails"]

            # No text and auto language falls back to English for key generation.
            app.query_one("#input-text", TextArea).load_text("")
            app.query_one("#cipher-select", Select).value = "substitution"
            app.query_one("#cipher-language-select", Select).value = "auto"
            await settle(pilot, 3)
            app.query_one("#generate-key-btn", Button).press()
            await settle(pilot)
            fallback_key = app.query_one("#param-key", Input).value
            assert len(fallback_key) == 26
            assert last_notification(app) == (
                "Generated a key for en. You can edit it.",
                "information",
            )

    async def test_runtime_language_switch_preserves_state(self) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(130, 45)) as pilot:
            await settle(pilot)
            text = "Khoor, zruog! The science of cryptography has a long and fascinating history."
            app.query_one("#input-text", TextArea).load_text(text)

            app.query_one("#cipher-select", Select).value = "affine"
            await settle(pilot, 3)
            assert [spec.name for spec in app._param_specs] == ["a", "b"]
            app.query_one("#param-a", Input).value = "5"
            app.query_one("#param-b", Input).value = "8"
            app.query_one("#cipher-language-select", Select).value = "en"
            await settle(pilot)

            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            output = app.query_one("#output-text", TextArea).text
            assert output
            assert output != text
            assert not app.query_one("#save-copy-btn", Button).disabled

            # Switch direction to decrypt so the button label must follow it.
            app.query_one("#direction-select", Select).value = "decrypt"
            await settle(pilot)
            assert str(app.query_one("#run-btn", Button).label) == "Decrypt"

            # Run analysis once so translated table rows are re-rendered too.
            tabs = app.query_one("#workspace-tabs", TabbedContent)
            tabs.active = "tab-analyze"
            app.query_one("#analysis-cipher-select", Select).value = "caesar"
            app.query_one("#analysis-language-select", Select).value = "en"
            await settle(pilot)
            app.query_one("#analyze-btn", Button).press()
            await settle(pilot, 3)
            assert app.query_one("#guess-table", DataTable).row_count == 5
            table = app.query_one("#guess-table", DataTable)
            table.move_cursor(row=1)
            await settle(pilot)
            preview_second = app.query_one("#guess-preview", TextArea).text
            assert preview_second == app._guesses[1].text

            app.clear_notifications()
            app.query_one("#lang-toggle", Button).press()
            await settle(pilot, 3)
            assert app.ui_lang == "ru"
            assert str(app.query_one("#brand", Static).content) == "easy-py-crypt"
            assert str(app.query_one("#tagline", Static).content) == (
                "классические шифры и криптоанализ"
            )
            assert str(app.query_one("#help-btn", Button).label) == "Справка"
            assert str(app.query_one("#lang-toggle", Button).label) == "English"
            assert str(app.query_one("#input-title", Static).content) == "Исходный текст"
            assert str(app.query_one("#load-btn", Button).label) == "Открыть файл…"
            assert str(app.query_one("#clear-btn", Button).label) == "Очистить"
            assert str(app.query_one("#direction-label", Label).content) == "Операция"
            assert str(app.query_one("#cipher-label", Label).content) == "Шифр"
            assert str(app.query_one("#cipher-language-label", Label).content) == "Язык"
            assert str(app.query_one("#analysis-cipher-label", Label).content) == "Шифры"
            assert str(app.query_one("#analysis-language-label", Label).content) == "Язык"
            assert str(app.query_one("#run-btn", Button).label) == "Расшифровать"
            assert str(app.query_one("#generate-key-btn", Button).label) == "Сгенерировать ключ"
            assert str(app.query_one("#save-copy-btn", Button).label) == "Сохранить копию…"
            assert str(app.query_one("#analyze-btn", Button).label) == "Анализировать"
            assert str(app.query_one("#preview-title", Static).content) == "Расшифрованный текст"
            assert "F1 Справка" in str(app.query_one("#status-bar", Static).content)
            assert app.query_one("#input-text", TextArea).placeholder == translate(
                "ru", "input.placeholder"
            )

            tab_labels = {
                pane_id: str(tabs.get_tab(tabs.query_one(pane_id)).label)
                for pane_id in ("#tab-cipher", "#tab-analyze")
            }
            assert tab_labels == {
                "#tab-cipher": "Шифрование / Расшифровка",
                "#tab-analyze": "Анализ шифра",
            }
            assert tabs.active == "tab-analyze"

            # Selections and parameter values survive the switch.
            assert app.query_one("#cipher-select", Select).value == "affine"
            assert app.query_one("#direction-select", Select).value == "decrypt"
            assert app.query_one("#cipher-language-select", Select).value == "en"
            assert app.query_one("#analysis-cipher-select", Select).value == "caesar"
            assert app.query_one("#analysis-language-select", Select).value == "en"
            assert app.query_one("#param-a", Input).value == "5"
            assert app.query_one("#param-b", Input).value == "8"
            param_labels = [str(label.content) for label in app.query("#params-box .field-label")]
            assert param_labels == ["Множитель (a)", "Сдвиг (b)"]
            assert app.query_one("#input-text", TextArea).text == text
            assert app.query_one("#output-text", TextArea).text == output

            # Guesses are re-rendered with Russian headers and names.
            table = app.query_one("#guess-table", DataTable)
            assert [str(column.label) for column in table.columns.values()] == [
                "№",
                "Шифр",
                "Ключ",
                "Яз.",
                "Оценка",
                "Уверенность",
            ]
            assert table.row_count == 5
            assert table.cursor_row == 1
            first_row = [str(cell) for cell in table.get_row_at(0)]
            assert first_row[0] == "1"
            assert first_row[1] == "Открытый текст (без шифра)"
            assert first_row[3] == "en"
            assert first_row[5].startswith("Высокая (")
            second_row = [str(cell) for cell in table.get_row_at(1)]
            assert second_row[1] == "Шифр Цезаря"
            assert second_row[5].startswith(("Высокая", "Средняя", "Низкая"))
            assert app.query_one("#guess-preview", TextArea).text == preview_second

            # The analysis tab still works after switching language.
            app.query_one("#analyze-btn", Button).press()
            await settle(pilot, 3)
            assert last_notification(app) == ("Анализ завершён: гипотез — 5.", "information")

            # Switch back to English.
            app.query_one("#lang-toggle", Button).press()
            await settle(pilot, 3)
            assert app.ui_lang == "en"
            assert str(app.query_one("#run-btn", Button).label) == "Decrypt"
            assert str(app.query_one("#help-btn", Button).label) == "Help"
            assert app.query_one("#cipher-select", Select).value == "affine"
            assert app.query_one("#param-a", Input).value == "5"
            assert app.query_one("#param-b", Input).value == "8"
            assert [str(label.content) for label in app.query("#params-box .field-label")] == [
                "Multiplier (a)",
                "Shift (b)",
            ]
            table = app.query_one("#guess-table", DataTable)
            assert [str(column.label) for column in table.columns.values()] == [
                "#",
                "Cipher",
                "Key",
                "Lang",
                "Score",
                "Confidence",
            ]
            first_row = [str(cell) for cell in table.get_row_at(0)]
            assert first_row[1] == "Plaintext (no cipher)"
            assert first_row[5].startswith("High (")
            # Re-running the analysis above moved the preview back to the top row.
            assert table.cursor_row == 0
            assert app.query_one("#guess-preview", TextArea).text == text
            assert table.row_count == 5

            # Returning to the cipher tab keeps the translated cipher summary.
            tabs.active = "tab-cipher"
            await settle(pilot)
            assert "Maps each letter" in str(app.query_one("#cipher-summary", Static).content)

    async def test_analysis_tab_table_preview_and_errors(self) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(130, 45)) as pilot:
            await settle(pilot)
            tabs = app.query_one("#workspace-tabs", TabbedContent)
            tabs.active = "tab-analyze"
            await settle(pilot)

            app.query_one("#analyze-btn", Button).press()
            await settle(pilot)
            assert last_notification(app) == (
                "Error: Enter, paste, or load some text first.",
                "error",
            )

            app.clear_notifications()
            app.query_one("#analysis-cipher-select", Select).value = "caesar"
            app.query_one("#analysis-language-select", Select).value = "en"
            await settle(pilot)
            text = "Khoor, zruog! The science of cryptography has a long and fascinating history."
            app.query_one("#input-text", TextArea).load_text(text)
            preview = app.query_one("#guess-preview", TextArea)
            assert preview.text == ""
            assert preview.placeholder.startswith("Run the analysis")

            app.query_one("#analyze-btn", Button).press()
            await settle(pilot, 3)
            assert last_notification(app) == (
                "Analysis complete: 5 hypotheses.",
                "information",
            )
            table = app.query_one("#guess-table", DataTable)
            assert table.row_count == 5
            assert table.cursor_row == 0
            row0 = [str(cell) for cell in table.get_row_at(0)]
            assert row0[0] == "1"
            assert row0[1] == "Plaintext (no cipher)"
            assert row0[2] == "—"
            assert row0[3] == "en"
            assert row0[4].startswith("-")
            assert row0[5].startswith("High (")
            assert preview.text == text

            guesses = app._guesses
            assert len(guesses) == 5
            assert guesses[0].is_plaintext
            assert [guess.score for guess in guesses] == sorted(
                (guess.score for guess in guesses), reverse=True
            )
            assert all(guess.cipher == "caesar" for guess in guesses[1:])

            row1 = [str(cell) for cell in table.get_row_at(1)]
            assert row1[0] == "2"
            assert row1[1] == "Caesar cipher"
            assert row1[2].startswith("shift=")

            table.focus()
            table.move_cursor(row=1)
            await settle(pilot)
            assert preview.text == guesses[1].text
            assert preview.text != text

            table.move_cursor(row=3)
            await settle(pilot)
            assert preview.text == guesses[3].text

            # Row selection via Enter keeps the preview in sync.
            await pilot.press("enter")
            await settle(pilot)
            assert preview.text == guesses[3].text

            # Analysis errors are reported as notifications.
            app.clear_notifications()
            app.query_one("#input-text", TextArea).load_text("12345 !!!")
            app.query_one("#analyze-btn", Button).press()
            await settle(pilot)
            message, severity = last_notification(app)
            assert severity == "error"
            assert "No letters matching the selected languages" in message

            # An unsupported filter choice resets cleanly after filtering again.
            app.clear_notifications()
            app.query_one("#input-text", TextArea).load_text(text)
            app.query_one("#analysis-language-select", Select).value = "auto"
            await settle(pilot)
            app.query_one("#analyze-btn", Button).press()
            await settle(pilot, 3)
            assert app.query_one("#guess-table", DataTable).row_count == 5
            assert all(guess.language == "en" for guess in app._guesses)


class TestFileWorkflow:
    async def test_load_file_and_save_copy_never_overwrite_source(self, tmp_path: Path) -> None:
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(130, 45)) as pilot:
            await settle(pilot)
            source = tmp_path / "notes.txt"
            original = "Hello, world!\r\nSecond line.\r\n"
            source.write_bytes(original.encode("utf-8"))
            bad = tmp_path / "bad.txt"
            bad.write_bytes(b"hello \xff\xfe")

            # Saving before any result is refused and does not open a modal.
            await pilot.press("ctrl+s")
            await settle(pilot)
            assert last_notification(app) == (
                "Error: Run an encrypt or decrypt operation first — there is no result to save.",
                "error",
            )
            assert not isinstance(app.screen, SaveCopyScreen)

            app.clear_notifications()
            await pilot.press("ctrl+l")
            await settle(pilot)
            assert isinstance(app.screen, LoadFileScreen)
            dialog = app.screen
            assert str(dialog.query_one(".modal-title", Static).content) == "Load text file"
            assert "UTF-8" in str(dialog.query_one(".modal-hint", Static).content)
            path_input = dialog.query_one("#file-path-input", Input)
            assert path_input.has_focus

            await pilot.press("enter")
            await settle(pilot)
            assert str(dialog.query_one("#modal-error", Static).content) == ("Enter a file path.")

            path_input.value = f"  {tmp_path / 'missing.txt'}  "
            await pilot.press("enter")
            await settle(pilot)
            error = str(dialog.query_one("#modal-error", Static).content)
            assert error.startswith("Error: ")
            assert "does not exist" in error

            path_input.value = str(tmp_path)
            await pilot.press("enter")
            await settle(pilot)
            assert "is a directory" in str(dialog.query_one("#modal-error", Static).content)

            path_input.value = str(bad)
            await pilot.press("enter")
            await settle(pilot)
            assert "not valid UTF-8" in str(dialog.query_one("#modal-error", Static).content)

            path_input.value = str(source)
            dialog.query_one("#submit-btn", Button).press()
            await settle(pilot, 3)
            assert not isinstance(app.screen, LoadFileScreen)
            assert app._source_path == source
            assert app.query_one("#input-text", TextArea).text == original
            assert str(app.query_one("#source-label", Static).content) == (
                "Source: " + ("…" + str(source)[-63:] if len(str(source)) > 64 else str(source))
            )
            assert last_notification(app) == (
                f"Loaded notes.txt ({len(original)} characters).",
                "information",
            )
            assert source.read_bytes() == original.encode("utf-8")

            # Encrypt the loaded text and save the suggested copy.
            app.clear_notifications()
            app.query_one("#param-shift", Input).value = "7"
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            encrypted = "Olssv, dvysk!\r\nZljvuk spul.\r\n"
            assert app.query_one("#output-text", TextArea).text == encrypted
            assert app._last_marker == "encrypted"

            await pilot.press("ctrl+s")
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            save_dialog = app.screen
            save_input = save_dialog.query_one("#file-path-input", Input)
            checkbox = save_dialog.query_one("#overwrite-checkbox", Checkbox)
            suggested = tmp_path / "notes.encrypted.txt"
            assert save_input.value == str(suggested)
            assert save_input.has_focus
            assert checkbox.value is False
            assert str(save_dialog.query_one(".modal-title", Static).content) == (
                "Save result as a copy"
            )
            assert str(checkbox.label) == "Allow replacing an existing destination file"

            await pilot.press("enter")
            await settle(pilot, 3)
            assert not isinstance(app.screen, SaveCopyScreen)
            assert suggested.read_bytes() == encrypted.encode("utf-8")
            assert source.read_bytes() == original.encode("utf-8")
            assert last_notification(app) == (f"Saved copy to {suggested}", "information")

            # Next suggestion skips existing copies.
            await pilot.press("ctrl+s")
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            save_dialog = app.screen
            save_input = save_dialog.query_one("#file-path-input", Input)
            checkbox = save_dialog.query_one("#overwrite-checkbox", Checkbox)
            assert save_input.value == str(tmp_path / "notes.encrypted-2.txt")

            # Empty destination, missing directory errors keep the modal open.
            save_input.value = "   "
            save_dialog.query_one("#submit-btn", Button).press()
            await settle(pilot)
            assert str(save_dialog.query_one("#modal-error", Static).content) == (
                "Enter a file path."
            )

            save_input.value = str(tmp_path / "missing-dir" / "copy.txt")
            save_dialog.query_one("#submit-btn", Button).press()
            await settle(pilot)
            assert "Output directory does not exist" in str(
                save_dialog.query_one("#modal-error", Static).content
            )

            # The source file is refused even when overwrite is enabled.
            checkbox.value = True
            save_input.value = str(source)
            save_dialog.query_one("#submit-btn", Button).press()
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            assert "must differ from the source file" in str(
                save_dialog.query_one("#modal-error", Static).content
            )
            assert source.read_bytes() == original.encode("utf-8")

            # Existing destinations require explicit overwrite permission.
            checkbox.value = False
            save_input.value = str(suggested)
            save_dialog.query_one("#submit-btn", Button).press()
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            assert "already exists" in str(save_dialog.query_one("#modal-error", Static).content)
            assert suggested.read_bytes() == encrypted.encode("utf-8")

            suggested.write_bytes(b"old contents")
            checkbox.value = True
            save_dialog.query_one("#submit-btn", Button).press()
            await settle(pilot, 3)
            assert not isinstance(app.screen, SaveCopyScreen)
            assert suggested.read_bytes() == encrypted.encode("utf-8")
            assert source.read_bytes() == original.encode("utf-8")

            # A second encryption marker results in a new suggested name.
            app.query_one("#direction-select", Select).value = "decrypt"
            await settle(pilot)
            app.query_one("#input-text", TextArea).load_text("Olssv, dvysk!")
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert app.query_one("#output-text", TextArea).text == "Hello, world!"
            await pilot.press("ctrl+s")
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            save_dialog = app.screen
            assert save_dialog.query_one("#file-path-input", Input).value.startswith(
                str(tmp_path / "notes.decrypted")
            )
            await pilot.press("escape")
            await settle(pilot)
            assert not isinstance(app.screen, SaveCopyScreen)
            assert source.read_bytes() == original.encode("utf-8")

    async def test_save_inline_result_clear_and_cancel_modals(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        app = EasyCryptApp(ui_lang="en")
        async with app.run_test(size=(120, 45)) as pilot:
            await settle(pilot)

            # Escape and Cancel close the load modal without touching input.
            app.query_one("#input-text", TextArea).load_text("Hello")
            await pilot.press("ctrl+l")
            await settle(pilot)
            assert isinstance(app.screen, LoadFileScreen)
            await pilot.press("escape")
            await settle(pilot)
            assert not isinstance(app.screen, LoadFileScreen)
            assert app.query_one("#input-text", TextArea).text == "Hello"

            app.query_one("#load-btn", Button).press()
            await settle(pilot)
            assert isinstance(app.screen, LoadFileScreen)
            app.screen.query_one("#file-path-input", Input).value = str(tmp_path / "whatever.txt")
            app.screen.query_one("#cancel-btn", Button).press()
            await settle(pilot)
            assert not isinstance(app.screen, LoadFileScreen)
            assert app._source_path is None
            assert not (tmp_path / "whatever.txt").exists()

            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert app.query_one("#output-text", TextArea).text == "Khoor"

            # Without a source file the suggestion lives in the working dir.
            await pilot.press("ctrl+s")
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            save_dialog = app.screen
            save_input = save_dialog.query_one("#file-path-input", Input)
            assert save_input.value == str(tmp_path / "result.encrypted.txt")
            save_input.value = str(tmp_path / "inline-copy.txt")
            await pilot.press("enter")
            await settle(pilot, 3)
            assert not isinstance(app.screen, SaveCopyScreen)
            assert (tmp_path / "inline-copy.txt").read_text(encoding="utf-8") == "Khoor"
            assert last_notification(app) == (
                f"Saved copy to {tmp_path / 'inline-copy.txt'}",
                "information",
            )

            # Opening and cancelling a save dialog creates nothing.
            await pilot.press("ctrl+s")
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            await pilot.press("escape")
            await settle(pilot)
            assert not isinstance(app.screen, SaveCopyScreen)

            # Save button opens the same dialog.
            app.query_one("#save-copy-btn", Button).press()
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            app.screen.query_one("#cancel-btn", Button).press()
            await settle(pilot)
            assert not isinstance(app.screen, SaveCopyScreen)

            # Clearing resets all workspace state.
            app.query_one("#clear-btn", Button).press()
            await settle(pilot)
            assert app.query_one("#input-text", TextArea).text == ""
            assert app.query_one("#output-text", TextArea).text == ""
            assert app.query_one("#guess-preview", TextArea).text == ""
            assert app.query_one("#save-copy-btn", Button).disabled
            assert app._source_path is None
            assert app._guesses == ()
            assert app._report is None
            assert app.query_one("#guess-table", DataTable).row_count == 0
            assert str(app.query_one("#source-label", Static).content) == "No file loaded"

            app.clear_notifications()
            await pilot.press("ctrl+s")
            await settle(pilot)
            assert last_notification(app)[1] == "error"
            assert not isinstance(app.screen, SaveCopyScreen)

    async def test_russian_interface_and_modals(self, tmp_path: Path) -> None:
        app = EasyCryptApp(ui_lang="ru")
        async with app.run_test(size=(120, 45)) as pilot:
            await settle(pilot)
            assert str(app.query_one("#input-title", Static).content) == "Исходный текст"
            assert str(app.query_one("#source-label", Static).content) == "Файл не загружен"
            assert str(app.query_one("#load-btn", Button).label) == "Открыть файл…"
            assert str(app.query_one("#run-btn", Button).label) == "Зашифровать"
            assert str(app.query_one("#help-btn", Button).label) == "Справка"
            assert str(app.query_one("#lang-toggle", Button).label) == "English"

            await pilot.press("f1")
            await settle(pilot)
            assert isinstance(app.screen, HelpScreen)
            assert str(app.screen.query_one(".modal-title", Static).content) == (
                "Справка и горячие клавиши"
            )
            body = str(app.screen.query_one(".modal-body", Static).content)
            assert "КАК РАБОТАТЬ" in body
            assert "ГОРЯЧИЕ КЛАВИШИ" in body
            await pilot.press("escape")
            await settle(pilot)

            source = tmp_path / "заметки.txt"
            original = "Hello, world!\r\nВторая строка.\r\n"
            source.write_bytes(original.encode("utf-8"))

            await pilot.press("ctrl+l")
            await settle(pilot)
            assert isinstance(app.screen, LoadFileScreen)
            dialog = app.screen
            assert str(dialog.query_one(".modal-title", Static).content) == (
                "Открыть текстовый файл"
            )
            assert str(dialog.query_one("#submit-btn", Button).label) == "Открыть"
            assert str(dialog.query_one("#cancel-btn", Button).label) == "Отмена"
            dialog.query_one("#file-path-input", Input).value = str(source)
            await pilot.press("enter")
            await settle(pilot, 3)
            assert not isinstance(app.screen, LoadFileScreen)
            assert app.query_one("#input-text", TextArea).text == original
            assert str(app.query_one("#source-label", Static).content) == (
                "Источник: " + ("…" + str(source)[-63:] if len(str(source)) > 64 else str(source))
            )
            assert last_notification(app) == (
                f"Файл {source.name} загружен (символов: {len(original)}).",
                "information",
            )

            app.clear_notifications()
            app.query_one("#cipher-language-select", Select).value = "en"
            app.query_one("#param-shift", Input).value = "7"
            await settle(pilot)
            app.query_one("#run-btn", Button).press()
            await settle(pilot)
            assert last_notification(app) == (
                "Текст зашифрован. Проверьте результат и сохраните его как копию.",
                "information",
            )
            assert app.query_one("#output-text", TextArea).text.startswith("Olssv, dvysk!")

            await pilot.press("ctrl+s")
            await settle(pilot)
            assert isinstance(app.screen, SaveCopyScreen)
            save_dialog = app.screen
            assert str(save_dialog.query_one(".modal-title", Static).content) == (
                "Сохранить результат как копию"
            )
            checkbox = save_dialog.query_one("#overwrite-checkbox", Checkbox)
            assert str(checkbox.label) == ("Разрешить замену существующего файла назначения")
            await pilot.press("enter")
            await settle(pilot, 3)
            assert not isinstance(app.screen, SaveCopyScreen)
            expected_copy = tmp_path / "заметки.encrypted.txt"
            assert expected_copy.exists()
            assert last_notification(app) == (
                f"Копия сохранена: {expected_copy}",
                "information",
            )
            assert source.read_bytes() == original.encode("utf-8")
