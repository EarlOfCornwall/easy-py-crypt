"""Modal dialogs for loading files, saving copies, and viewing help."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Input, Label, Static

from ..errors import EasyCryptError, OutputExistsError
from ..files import as_path, read_text_file, same_file, write_text_file
from .i18n import translate


@dataclass(frozen=True)
class LoadedFile:
    """Result returned by :class:`LoadFileScreen`."""

    path: Path
    text: str


class LoadFileScreen(ModalScreen[LoadedFile | None]):
    """Dialog that reads a UTF-8 text file chosen by the user."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, ui_lang: str) -> None:
        super().__init__()
        self.ui_lang = ui_lang

    def _t(self, key: str, **values: object) -> str:
        return translate(self.ui_lang, key, **values)

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-container", id="load-dialog"):
            yield Static(self._t("modal.load.title"), classes="modal-title", markup=False)
            yield Static(self._t("modal.load.hint"), classes="modal-hint", markup=False)
            yield Label(self._t("modal.load.path"), classes="field-label", markup=False)
            yield Input(
                placeholder=self._t("modal.load.placeholder"),
                id="file-path-input",
            )
            yield Static("", id="modal-error", classes="form-error")
            with Horizontal(classes="modal-buttons"):
                yield Button(
                    self._t("modal.load.confirm"),
                    variant="primary",
                    id="submit-btn",
                )
                yield Button(self._t("modal.cancel"), id="cancel-btn")

    def on_mount(self) -> None:
        self.query_one("#file-path-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._submit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "submit-btn":
            self._submit()
        elif event.button.id == "cancel-btn":
            self.action_cancel()

    def _show_error(self, message: str) -> None:
        self.query_one("#modal-error", Static).update(message)

    def _submit(self) -> None:
        raw = self.query_one("#file-path-input", Input).value.strip()
        if not raw:
            self._show_error(self._t("error.path_required"))
            return
        path = as_path(raw)
        try:
            text = read_text_file(path)
        except EasyCryptError as exc:
            self._show_error(self._t("error.prefix", message=exc))
            return
        self.dismiss(LoadedFile(path=path, text=text))

    def action_cancel(self) -> None:
        self.dismiss(None)


class SaveCopyScreen(ModalScreen[Path | None]):
    """Dialog that writes a result to a copy, never to the loaded source."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "cancel", "Cancel")]

    def __init__(
        self,
        *,
        result_text: str,
        source_path: Path | None,
        suggested_path: Path,
        ui_lang: str,
    ) -> None:
        super().__init__()
        self.result_text = result_text
        self.source_path = source_path
        self.suggested_path = suggested_path
        self.ui_lang = ui_lang

    def _t(self, key: str, **values: object) -> str:
        return translate(self.ui_lang, key, **values)

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-container", id="save-dialog"):
            yield Static(self._t("modal.save.title"), classes="modal-title", markup=False)
            yield Static(self._t("modal.save.hint"), classes="modal-hint", markup=False)
            yield Label(self._t("modal.save.path"), classes="field-label", markup=False)
            path_input = Input(value=str(self.suggested_path), id="file-path-input")
            yield path_input
            yield Checkbox(
                self._t("modal.save.overwrite"),
                value=False,
                compact=True,
                id="overwrite-checkbox",
            )
            yield Static("", id="modal-error", classes="form-error")
            with Horizontal(classes="modal-buttons"):
                yield Button(
                    self._t("modal.save.confirm"),
                    variant="primary",
                    id="submit-btn",
                )
                yield Button(self._t("modal.cancel"), id="cancel-btn")

    def on_mount(self) -> None:
        path_input = self.query_one("#file-path-input", Input)
        path_input.focus()
        # Place the cursor at the end without selecting the whole path, so the
        # user can tweak the suggested filename right away.
        path_input.cursor_position = len(path_input.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self._submit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "submit-btn":
            self._submit()
        elif event.button.id == "cancel-btn":
            self.action_cancel()

    def _show_error(self, message: str) -> None:
        self.query_one("#modal-error", Static).update(message)

    def _submit(self) -> None:
        raw = self.query_one("#file-path-input", Input).value.strip()
        if not raw:
            self._show_error(self._t("error.path_required"))
            return
        destination = as_path(raw)
        if self.source_path is not None and same_file(self.source_path, destination):
            self._show_error(self._t("error.source_same"))
            return
        overwrite = self.query_one("#overwrite-checkbox", Checkbox).value
        try:
            written = write_text_file(destination, self.result_text, overwrite=overwrite)
        except OutputExistsError:
            self._show_error(self._t("error.exists"))
            return
        except EasyCryptError as exc:
            self._show_error(self._t("error.prefix", message=exc))
            return
        self.dismiss(written)

    def action_cancel(self) -> None:
        self.dismiss(None)


class HelpScreen(ModalScreen[None]):
    """Dialog listing the workflow, safety rules, and keyboard shortcuts."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "close", "Close"),
        Binding("f1", "close", "Close"),
    ]

    def __init__(self, ui_lang: str) -> None:
        super().__init__()
        self.ui_lang = ui_lang

    def _t(self, key: str, **values: object) -> str:
        return translate(self.ui_lang, key, **values)

    def compose(self) -> ComposeResult:
        with VerticalScroll(classes="modal-container", id="help-dialog"):
            yield Static(self._t("help.title"), classes="modal-title", markup=False)
            yield Static(self._t("help.body"), classes="modal-body", markup=False)
            with Horizontal(classes="modal-buttons"):
                yield Button(self._t("modal.close"), variant="primary", id="close-btn")

    def on_mount(self) -> None:
        self.query_one("#close-btn", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self.action_close()

    def action_close(self) -> None:
        self.dismiss(None)
