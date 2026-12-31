"""Textual user interface for easy-py-crypt.

The interface is bilingual (English / Russian) and can switch language at
runtime.  All file operations go through the safe helpers in
:mod:`easy_py_crypt.files`: results are saved as copies and the loaded source
file is never overwritten.
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any, ClassVar

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import (
    Button,
    DataTable,
    Input,
    Label,
    Select,
    Static,
    TabbedContent,
    TabPane,
    TextArea,
)

from ..analysis import AnalysisReport, CipherGuesser, Guess
from ..ciphers import (
    ParamSpec,
    Substitution,
    analyzable_ciphers,
    available_ciphers,
    cipher_class,
)
from ..errors import EasyCryptError
from ..files import suggest_copy_path
from ..languages import available_languages, resolve_language
from .i18n import normalize_ui_language, translate
from .modals import HelpScreen, LoadedFile, LoadFileScreen, SaveCopyScreen

GUESS_LIMIT = 5
COMPACT_HEIGHT = 34


class EasyCryptApp(App[None]):
    """Bilingual terminal application for ciphers and cipher detection."""

    TITLE = "easy-py-crypt"
    SUB_TITLE = "Classical ciphers & cryptanalysis"
    CSS_PATH = "app.tcss"

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("f1", "show_help", "Help"),
        Binding("f5", "run_current", "Run"),
        Binding("ctrl+s", "save_copy", "Save copy"),
        Binding("ctrl+l", "load_file", "Load file"),
        Binding("ctrl+q", "quit_app", "Quit"),
    ]

    def __init__(self, ui_lang: str = "auto") -> None:
        self.ui_lang = normalize_ui_language(ui_lang)
        self._source_path: Path | None = None
        self._last_marker = "encrypted"
        self._guesses: tuple[Guess, ...] = ()
        self._report: AnalysisReport | None = None
        self._param_specs: tuple[ParamSpec, ...] = ()
        self._current_cipher = available_ciphers()[0].slug
        self._direction = "encrypt"
        super().__init__()

    # ------------------------------------------------------------------ helpers
    def _t(self, key: str, **values: object) -> str:
        return translate(self.ui_lang, key, **values)

    def _localized_or(self, key: str, fallback: str) -> str:
        text = translate(self.ui_lang, key)
        return fallback if text == key else text

    def _cipher_name(self, slug: str) -> str:
        try:
            spec = cipher_class(slug).spec()
        except EasyCryptError:
            return slug
        return self._localized_or(f"cipher.{slug}.name", spec.name)

    def _cipher_summary(self, slug: str) -> str:
        try:
            spec = cipher_class(slug).spec()
        except EasyCryptError:
            return ""
        return self._localized_or(f"cipher.{slug}.summary", spec.summary)

    def _param_label(self, slug: str, spec: ParamSpec) -> str:
        return self._localized_or(f"param.{slug}.{spec.name}.label", spec.label)

    def _param_help(self, slug: str, spec: ParamSpec) -> str:
        return self._localized_or(f"param.{slug}.{spec.name}.help", spec.help)

    def _language_options(self) -> list[tuple[str, str]]:
        options: list[tuple[str, str]] = [(self._t("lang.auto"), "auto")]
        for profile in available_languages():
            options.append((f"{profile.native_name} ({profile.code})", profile.code))
        return options

    def _cipher_options(self) -> list[tuple[str, str]]:
        return [(self._cipher_name(cls.slug), cls.slug) for cls in available_ciphers()]

    def _analysis_cipher_options(self) -> list[tuple[str, str]]:
        options: list[tuple[str, str]] = [(self._t("analysis.all_ciphers"), "all")]
        for cls in analyzable_ciphers():
            options.append((self._cipher_name(cls.slug), cls.slug))
        return options

    def _source_badge(self) -> str:
        if self._source_path is None:
            return self._t("input.no_source")
        raw = str(self._source_path)
        if len(raw) > 64:
            raw = "…" + raw[-63:]
        return self._t("input.source", name=raw)

    def _update_source_label(self) -> None:
        self.query_one("#source-label", Static).update(self._source_badge())

    def _notify_error(self, message: str) -> None:
        self.notify(
            self._t("error.prefix", message=message),
            severity="error",
            markup=False,
            timeout=7,
        )

    def _set_select_options(self, selector: str, options: list[tuple[str, str]]) -> None:
        select = self.query_one(selector, Select)
        current = select.value
        select.set_options(options)
        if select.value is not current and select.value != current:
            select.value = current

    # ------------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        with Horizontal(id="top-bar"):
            yield Static(self._t("brand"), id="brand", markup=False)
            yield Static(self._t("tagline"), id="tagline", markup=False)
            yield Static("", id="top-spacer")
            yield Button(
                self._t("help"),
                id="help-btn",
                compact=True,
                tooltip=self._t("help_tooltip"),
            )
            yield Button(
                self._t("lang_toggle"),
                id="lang-toggle",
                compact=True,
                tooltip=self._t("lang_toggle_tooltip"),
            )

        with Vertical(id="input-card"):
            with Horizontal(id="input-toolbar"):
                yield Static(self._t("input.title"), id="input-title", markup=False)
                yield Static(self._source_badge(), id="source-label", markup=False)
                yield Static("", id="input-spacer")
                yield Button(self._t("input.load"), id="load-btn", compact=True)
                yield Button(self._t("input.clear"), id="clear-btn", compact=True)
            yield TextArea(
                "",
                id="input-text",
                placeholder=self._t("input.placeholder"),
                soft_wrap=True,
                show_line_numbers=False,
            )

        with TabbedContent(id="workspace-tabs", initial="tab-cipher"):
            with (
                TabPane(self._t("tab.cipher"), id="tab-cipher"),
                Vertical(id="cipher-pane"),
            ):
                with Horizontal(id="cipher-row"):
                    with Vertical(classes="field"):
                        yield Label(
                            self._t("field.operation"),
                            id="direction-label",
                            classes="field-label",
                            markup=False,
                        )
                        yield Select(
                            [
                                (self._t("dir.encrypt"), "encrypt"),
                                (self._t("dir.decrypt"), "decrypt"),
                            ],
                            value="encrypt",
                            allow_blank=False,
                            id="direction-select",
                        )
                    with Vertical(classes="field"):
                        yield Label(
                            self._t("field.cipher"),
                            id="cipher-label",
                            classes="field-label",
                            markup=False,
                        )
                        yield Select(
                            self._cipher_options(),
                            value=self._current_cipher,
                            allow_blank=False,
                            id="cipher-select",
                        )
                    with Vertical(classes="field"):
                        yield Label(
                            self._t("field.language"),
                            id="cipher-language-label",
                            classes="field-label",
                            markup=False,
                        )
                        yield Select(
                            self._language_options(),
                            value="auto",
                            allow_blank=False,
                            id="cipher-language-select",
                        )
                    yield Button(
                        self._t("button.encrypt"),
                        variant="primary",
                        id="run-btn",
                    )
                with Horizontal(id="params-row"):
                    yield Horizontal(id="params-box")
                    yield Button(
                        self._t("button.generate_key"),
                        id="generate-key-btn",
                        classes="hidden",
                    )
                yield Static(
                    self._cipher_summary(self._current_cipher),
                    id="cipher-summary",
                    markup=False,
                )
                with Horizontal(id="result-toolbar"):
                    yield Static(
                        self._t("result.title"),
                        id="result-title",
                        markup=False,
                    )
                    yield Static("", id="result-spacer")
                    yield Button(
                        self._t("button.save_copy"),
                        id="save-copy-btn",
                        compact=True,
                        disabled=True,
                    )
                yield TextArea(
                    "",
                    id="output-text",
                    placeholder=self._t("result.placeholder"),
                    soft_wrap=True,
                    read_only=True,
                    show_cursor=False,
                )
            with (
                TabPane(self._t("tab.analyze"), id="tab-analyze"),
                Vertical(id="analyze-pane"),
            ):
                with Horizontal(id="analyze-row"):
                    with Vertical(classes="field"):
                        yield Label(
                            self._t("analysis.cipher_filter"),
                            id="analysis-cipher-label",
                            classes="field-label",
                            markup=False,
                        )
                        yield Select(
                            self._analysis_cipher_options(),
                            value="all",
                            allow_blank=False,
                            id="analysis-cipher-select",
                        )
                    with Vertical(classes="field"):
                        yield Label(
                            self._t("field.language"),
                            id="analysis-language-label",
                            classes="field-label",
                            markup=False,
                        )
                        yield Select(
                            self._language_options(),
                            value="auto",
                            allow_blank=False,
                            id="analysis-language-select",
                        )
                    yield Button(
                        self._t("button.analyze"),
                        variant="primary",
                        id="analyze-btn",
                    )
                yield Static(
                    self._t("analysis.hint"),
                    id="analysis-hint",
                    markup=False,
                )
                yield DataTable(
                    id="guess-table",
                    cursor_type="row",
                    zebra_stripes=True,
                )
                yield Static(
                    self._t("preview.title"),
                    id="preview-title",
                    markup=False,
                )
                yield TextArea(
                    "",
                    id="guess-preview",
                    placeholder=self._t("preview.placeholder"),
                    soft_wrap=True,
                    read_only=True,
                    show_cursor=False,
                )

        yield Static(self._t("status.hints"), id="status-bar", markup=False)

    async def on_mount(self) -> None:
        self._mount_guess_columns()
        await self._rebuild_params(preserve=False)
        self._update_compact_mode()
        self.query_one("#input-text", TextArea).focus()

    def _update_compact_mode(self, height: int | None = None) -> None:
        current_height = self.size.height if height is None else height
        # Always mark the base workspace screen, even while a modal is open.
        self.screen_stack[0].set_class(current_height < COMPACT_HEIGHT, "compact")

    def on_resize(self, event: events.Resize) -> None:
        # ``self.size`` is updated after this handler runs, so use event.size.
        self._update_compact_mode(event.size.height)

    # ------------------------------------------------------------------ params
    async def _rebuild_params(self, *, preserve: bool) -> None:
        box = self.query_one("#params-box", Horizontal)
        values: dict[str, str] = {}
        if preserve:
            for spec in self._param_specs:
                with contextlib.suppress(NoMatches):
                    values[spec.name] = self.query_one(f"#param-{spec.name}", Input).value
        await box.remove_children()
        slug = self._current_cipher
        specs = cipher_class(slug).spec().params
        self._param_specs = specs
        widgets: list[Vertical] = []
        for spec in specs:
            if spec.name in values:
                value = values[spec.name]
            elif spec.required:
                value = ""
            else:
                value = str(spec.default)
            css_class = "param-int" if spec.kind == "int" else "param-str"
            widgets.append(
                Vertical(
                    Label(
                        self._param_label(slug, spec),
                        classes="field-label",
                        markup=False,
                    ),
                    Input(
                        value=value,
                        placeholder=spec.placeholder or "",
                        id=f"param-{spec.name}",
                        classes=css_class,
                        tooltip=self._param_help(slug, spec),
                    ),
                    classes="field param-field",
                )
            )
        if widgets:
            await box.mount_all(widgets)
        self.query_one("#cipher-summary", Static).update(self._cipher_summary(slug))
        self.query_one("#generate-key-btn", Button).set_class(slug != "substitution", "hidden")

    def _collect_params(self) -> dict[str, Any] | None:
        slug = self._current_cipher
        params: dict[str, Any] = {}
        for spec in self._param_specs:
            try:
                raw = self.query_one(f"#param-{spec.name}", Input).value.strip()
            except NoMatches:
                continue
            label = self._param_label(slug, spec)
            if spec.kind == "int":
                if not raw:
                    if spec.required:
                        self._notify_error(self._t("error.required_param", label=label))
                        return None
                    continue
                try:
                    number = int(raw)
                except ValueError:
                    self._notify_error(self._t("error.int_param", label=label))
                    return None
                if (spec.minimum is not None and number < spec.minimum) or (
                    spec.maximum is not None and number > spec.maximum
                ):
                    self._notify_error(
                        self._t(
                            "error.range_param",
                            label=label,
                            minimum=spec.minimum if spec.minimum is not None else "—",
                            maximum=spec.maximum if spec.maximum is not None else "—",
                        )
                    )
                    return None
                params[spec.name] = number
            else:
                if spec.required and not raw:
                    self._notify_error(self._t("error.required_param", label=label))
                    return None
                params[spec.name] = raw
        return params

    # ------------------------------------------------------------------ actions
    def _input_text_or_none(self) -> str | None:
        text = self.query_one("#input-text", TextArea).text
        if not text.strip():
            self._notify_error(self._t("error.empty_input"))
            return None
        return text

    def _run_transform(self) -> None:
        text = self._input_text_or_none()
        if text is None:
            return
        params = self._collect_params()
        if params is None:
            return
        language = str(self.query_one("#cipher-language-select", Select).value)
        try:
            cls = cipher_class(self._current_cipher)
            cipher = cls(language=language, **params)
            result = cipher.encrypt(text) if self._direction == "encrypt" else cipher.decrypt(text)
        except (EasyCryptError, ValueError) as exc:
            self._notify_error(str(exc))
            return
        output = self.query_one("#output-text", TextArea)
        output.load_text(result)
        self._last_marker = "encrypted" if self._direction == "encrypt" else "decrypted"
        self.query_one("#save-copy-btn", Button).disabled = False
        self.query_one("#save-copy-btn", Button).tooltip = None
        key = "notify.encrypted" if self._direction == "encrypt" else "notify.decrypted"
        self.notify(self._t(key), markup=False)

    def _generate_key(self) -> None:
        language = str(self.query_one("#cipher-language-select", Select).value)
        if language == "auto":
            text = self.query_one("#input-text", TextArea).text
            try:
                language = resolve_language(text, "auto").code
            except EasyCryptError:
                language = "en"
        try:
            key = Substitution.generate_key(language)
        except EasyCryptError as exc:
            self._notify_error(str(exc))
            return
        try:
            key_input = self.query_one("#param-key", Input)
        except NoMatches:
            return
        key_input.value = key
        key_input.cursor_position = len(key)
        self.notify(
            self._t("notify.key_generated", language=language),
            markup=False,
        )

    def _run_analysis(self) -> None:
        text = self._input_text_or_none()
        if text is None:
            return
        language = str(self.query_one("#analysis-language-select", Select).value)
        cipher_filter = str(self.query_one("#analysis-cipher-select", Select).value)
        languages = None if language == "auto" else [language]
        ciphers = None if cipher_filter == "all" else [cipher_filter]
        try:
            report = CipherGuesser(
                languages=languages,
                ciphers=ciphers,
                limit=GUESS_LIMIT,
            ).guess(text)
        except (EasyCryptError, ValueError) as exc:
            self._notify_error(str(exc))
            return
        self._report = report
        self._guesses = report.guesses
        self._render_guesses()
        self.notify(
            self._t("notify.analysis_done", count=len(report.guesses)),
            markup=False,
        )

    def _mount_guess_columns(self) -> None:
        table = self.query_one("#guess-table", DataTable)
        table.clear(columns=True)
        for key in ("rank", "cipher", "key", "language", "score", "confidence"):
            table.add_column(self._t(f"col.{key}"), key=key)

    def _render_guesses(self, selected: int = 0) -> None:
        table = self.query_one("#guess-table", DataTable)
        self._mount_guess_columns()
        for index, guess in enumerate(self._guesses):
            table.add_row(
                str(index + 1),
                self._guess_cipher_name(guess),
                self._format_params(guess.params),
                guess.language,
                f"{guess.score:.2f}",
                f"{self._t('level.' + guess.level.value)} ({guess.confidence * 100:.0f}%)",
                key=str(index),
            )
        if self._guesses:
            chosen = max(0, min(selected, len(self._guesses) - 1))
            table.move_cursor(row=chosen, animate=False)
            self._show_guess(chosen)
        else:
            preview = self.query_one("#guess-preview", TextArea)
            preview.load_text("")
            preview.placeholder = self._t("preview.placeholder")

    def _guess_cipher_name(self, guess: Guess) -> str:
        if guess.is_plaintext:
            return self._t("plaintext.name")
        try:
            cipher_class(guess.cipher)
        except EasyCryptError:
            return guess.cipher_name
        return self._cipher_name(guess.cipher)

    @staticmethod
    def _format_params(params: dict[str, Any]) -> str:
        if not params:
            return "—"
        parts = [f"{key}={value}" for key, value in params.items()]
        text = ", ".join(parts)
        return text if len(text) <= 26 else text[:25] + "…"

    def _show_guess(self, index: int) -> None:
        if 0 <= index < len(self._guesses):
            preview = self.query_one("#guess-preview", TextArea)
            preview.load_text(self._guesses[index].text)

    def _clear_workspace(self) -> None:
        self.query_one("#input-text", TextArea).load_text("")
        self.query_one("#output-text", TextArea).load_text("")
        self.query_one("#guess-preview", TextArea).load_text("")
        self._source_path = None
        self._guesses = ()
        self._report = None
        self._update_source_label()
        save_button = self.query_one("#save-copy-btn", Button)
        save_button.disabled = True
        table = self.query_one("#guess-table", DataTable)
        table.clear()
        preview = self.query_one("#guess-preview", TextArea)
        preview.placeholder = self._t("preview.placeholder")

    # ------------------------------------------------------------------ files
    def action_load_file(self) -> None:
        self.push_screen(
            LoadFileScreen(self.ui_lang),
            callback=self._on_file_loaded,
        )

    def _on_file_loaded(self, loaded: LoadedFile | None) -> None:
        if loaded is None:
            return
        self._source_path = loaded.path
        self.query_one("#input-text", TextArea).load_text(loaded.text)
        self._update_source_label()
        self.notify(
            self._t(
                "notify.file_loaded",
                name=loaded.path.name,
                chars=len(loaded.text),
            ),
            markup=False,
        )

    def action_save_copy(self) -> None:
        output = self.query_one("#output-text", TextArea).text
        if not output:
            self._notify_error(self._t("error.no_result"))
            return
        if self._source_path is not None:
            suggested = suggest_copy_path(self._source_path, self._last_marker)
        else:
            suggested = Path.cwd() / f"result.{self._last_marker}.txt"
        self.push_screen(
            SaveCopyScreen(
                result_text=output,
                source_path=self._source_path,
                suggested_path=suggested,
                ui_lang=self.ui_lang,
            ),
            callback=self._on_copy_saved,
        )

    def _on_copy_saved(self, written: Path | None) -> None:
        if written is None:
            return
        self.notify(self._t("notify.saved", path=written), markup=False)

    # ------------------------------------------------------------------ language
    async def _toggle_language(self) -> None:
        self.ui_lang = "ru" if self.ui_lang == "en" else "en"
        await self._apply_language()

    async def _apply_language(self) -> None:
        self.query_one("#brand", Static).update(self._t("brand"))
        self.query_one("#tagline", Static).update(self._t("tagline"))
        help_button = self.query_one("#help-btn", Button)
        help_button.label = self._t("help")
        help_button.tooltip = self._t("help_tooltip")
        lang_button = self.query_one("#lang-toggle", Button)
        lang_button.label = self._t("lang_toggle")
        lang_button.tooltip = self._t("lang_toggle_tooltip")

        self.query_one("#input-title", Static).update(self._t("input.title"))
        self.query_one("#load-btn", Button).label = self._t("input.load")
        self.query_one("#clear-btn", Button).label = self._t("input.clear")
        self._update_source_label()
        self.query_one("#input-text", TextArea).placeholder = self._t("input.placeholder")

        self.query_one("#direction-label", Label).update(self._t("field.operation"))
        self.query_one("#cipher-label", Label).update(self._t("field.cipher"))
        self.query_one("#cipher-language-label", Label).update(self._t("field.language"))
        self.query_one("#analysis-cipher-label", Label).update(self._t("analysis.cipher_filter"))
        self.query_one("#analysis-language-label", Label).update(self._t("field.language"))

        tabs = self.query_one("#workspace-tabs", TabbedContent)
        for pane_id, key in (
            ("#tab-cipher", "tab.cipher"),
            ("#tab-analyze", "tab.analyze"),
        ):
            pane = tabs.query_one(pane_id, TabPane)
            tab = tabs.get_tab(pane)
            tab.label = self._t(key)

        self._set_select_options(
            "#direction-select",
            [
                (self._t("dir.encrypt"), "encrypt"),
                (self._t("dir.decrypt"), "decrypt"),
            ],
        )
        self._set_select_options("#cipher-select", self._cipher_options())
        self._set_select_options("#cipher-language-select", self._language_options())
        self._set_select_options("#analysis-language-select", self._language_options())
        self._set_select_options("#analysis-cipher-select", self._analysis_cipher_options())

        run_key = "button.encrypt" if self._direction == "encrypt" else "button.decrypt"
        self.query_one("#run-btn", Button).label = self._t(run_key)
        self.query_one("#generate-key-btn", Button).label = self._t("button.generate_key")
        self.query_one("#result-title", Static).update(self._t("result.title"))
        self.query_one("#save-copy-btn", Button).label = self._t("button.save_copy")
        self.query_one("#output-text", TextArea).placeholder = self._t("result.placeholder")
        self.query_one("#preview-title", Static).update(self._t("preview.title"))
        self.query_one("#analyze-btn", Button).label = self._t("button.analyze")
        self.query_one("#analysis-hint", Static).update(self._t("analysis.hint"))
        self.query_one("#guess-preview", TextArea).placeholder = self._t("preview.placeholder")
        self.query_one("#status-bar", Static).update(self._t("status.hints"))

        await self._rebuild_params(preserve=True)
        if self._guesses:
            table = self.query_one("#guess-table", DataTable)
            selected = table.cursor_row if table.row_count else 0
            self._render_guesses(selected)
        else:
            self._mount_guess_columns()

    # ------------------------------------------------------------------ events
    async def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id
        if button_id == "run-btn":
            self._run_transform()
        elif button_id == "save-copy-btn":
            self.action_save_copy()
        elif button_id == "load-btn":
            self.action_load_file()
        elif button_id == "clear-btn":
            self._clear_workspace()
        elif button_id == "lang-toggle":
            await self._toggle_language()
        elif button_id == "help-btn":
            self.action_show_help()
        elif button_id == "generate-key-btn":
            self._generate_key()
        elif button_id == "analyze-btn":
            self._run_analysis()
        event.stop()

    async def on_select_changed(self, event: Select.Changed) -> None:
        event.stop()
        select_id = event.select.id
        value = event.value
        if value is Select.BLANK or value is None:
            return
        # ``Select.set_options`` temporarily resets the value to the first
        # option and queues Changed messages.  Ignore stale messages whose
        # value no longer matches what the widget currently holds.
        current_value = event.select.value
        if current_value is Select.BLANK or current_value is None:
            return
        if str(current_value) != str(value):
            return
        text_value = str(value)
        if select_id == "direction-select":
            self._direction = text_value
            key = "button.encrypt" if text_value == "encrypt" else "button.decrypt"
            self.query_one("#run-btn", Button).label = self._t(key)
        elif select_id == "cipher-select":
            if text_value == self._current_cipher:
                return
            self._current_cipher = text_value
            await self._rebuild_params(preserve=False)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        value = event.row_key.value
        if value is None:
            return
        try:
            index = int(value)
        except ValueError:
            return
        self._show_guess(index)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        value = event.row_key.value
        if value is None:
            return
        try:
            index = int(value)
        except ValueError:
            return
        self._show_guess(index)

    # ------------------------------------------------------------------ bindings
    def action_show_help(self) -> None:
        self.push_screen(HelpScreen(self.ui_lang))

    def action_run_current(self) -> None:
        tabs = self.query_one("#workspace-tabs", TabbedContent)
        if tabs.active == "tab-analyze":
            self._run_analysis()
        else:
            self._run_transform()

    def action_quit_app(self) -> None:
        self.exit()


def run_tui(*, ui_lang: str = "auto") -> None:
    """Launch the interactive Textual interface."""
    EasyCryptApp(ui_lang=ui_lang).run()
