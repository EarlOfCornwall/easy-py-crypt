"""Command-line interface for easy-py-crypt (``epc``).

The CLI builds cipher options dynamically from the cipher registry, so a newly
registered cipher becomes available without editing this module.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich_argparse import RichHelpFormatter

from . import __version__
from .analysis import AnalysisReport, CipherGuesser, Guess
from .ciphers import (
    Cipher,
    CipherSpec,
    ParamSpec,
    analyzable_ciphers,
    available_ciphers,
    cipher_class,
)
from .errors import EasyCryptError, FileOperationError, SameFileError
from .files import as_path, read_text_file, same_file, write_text_file
from .languages import available_languages, language_codes, resolve_language

PROG = "epc"

EXAMPLES = """Examples:
  epc encrypt caesar "Привет, мир!" --shift 7
  epc decrypt vigenere "..." --key КЛЮЧ --language ru
  epc encrypt caesar --input notes.txt --output notes.enc.txt --shift 7
  epc decrypt caesar --input notes.enc.txt            # prints to stdout
  printf 'Khoor, zruog!' | epc crack --language en
  epc crack --cipher caesar "Khoor, zruog!" --limit 3
  epc tui                                               # interactive interface

File safety: results are written to a separate file; use --output PATH. The
source file is never overwritten, and an existing destination requires --force.
"""


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected an integer, got {value!r}") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def _console(stderr: bool = False) -> Console:
    return Console(stderr=stderr, highlight=False, soft_wrap=False)


def _emit_json(payload: Any) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _param_metavar(param_spec: ParamSpec) -> str:
    return param_spec.name.replace("_", "-").upper()


def _add_cipher_parameters(parser: argparse.ArgumentParser, spec: CipherSpec) -> None:
    for param_spec in spec.params:
        flag = "--" + param_spec.name.replace("_", "-")
        help_text = param_spec.help
        if not param_spec.required:
            help_text = f"{help_text} (default: {param_spec.default})"
        kwargs: dict[str, Any] = {
            "dest": param_spec.name,
            "help": help_text,
            "metavar": _param_metavar(param_spec),
        }
        if param_spec.kind == "int":
            kwargs["type"] = int
        else:
            kwargs["type"] = str
        if param_spec.required:
            kwargs["required"] = True
        else:
            kwargs["default"] = param_spec.default
        if param_spec.placeholder and param_spec.kind == "str":
            kwargs["metavar"] = param_spec.placeholder
        parser.add_argument(flag, **kwargs)


def _add_transform_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    mode: str,
    cipher_cls: type[Cipher],
) -> None:
    spec = cipher_cls.spec()
    verb = "Encrypt" if mode == "encrypt" else "Decrypt"
    parser = subparsers.add_parser(
        spec.slug,
        help=spec.name,
        description=f"{spec.name}: {spec.summary}",
        formatter_class=RichHelpFormatter,
    )
    parser.add_argument(
        "text",
        nargs="?",
        help="Text to process. Omit it to read stdin or use --input FILE.",
    )
    parser.add_argument("-i", "--input", metavar="FILE", help="Read UTF-8 text from FILE.")
    parser.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help=(
            "Write the result to a copy at FILE instead of stdout. "
            "The source file is never overwritten."
        ),
    )
    _add_cipher_parameters(parser, spec)
    parser.add_argument(
        "-l",
        "--language",
        choices=["auto", *language_codes()],
        default="auto",
        help="Alphabet language (default: auto-detect from the text).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print a machine-readable JSON object.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow replacing an existing --output file (never the source file).",
    )
    parser.set_defaults(func=_cmd_transform, mode=mode, cipher_cls=cipher_cls, verb=verb)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            "Classical ciphers, automatic cipher detection, and cryptanalysis for "
            "Russian and English."
        ),
        epilog=EXAMPLES,
        formatter_class=RichHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", title="commands", metavar="COMMAND")
    parser.set_defaults(func=None)

    # ciphers -----------------------------------------------------------------
    ciphers_parser = subparsers.add_parser(
        "ciphers",
        help="List available ciphers and their parameters.",
        description="List available ciphers, their parameters, and auto-analysis support.",
        formatter_class=RichHelpFormatter,
    )
    ciphers_parser.add_argument("--json", action="store_true", help="Print JSON.")
    ciphers_parser.set_defaults(func=_cmd_ciphers)

    # languages ---------------------------------------------------------------
    languages_parser = subparsers.add_parser(
        "languages",
        help="List supported languages.",
        description="List supported languages and their alphabets.",
        formatter_class=RichHelpFormatter,
    )
    languages_parser.add_argument("--json", action="store_true", help="Print JSON.")
    languages_parser.set_defaults(func=_cmd_languages)

    # encrypt / decrypt -------------------------------------------------------
    for mode, help_text in (
        ("encrypt", "Encrypt text with a selected cipher."),
        ("decrypt", "Decrypt text with a selected cipher."),
    ):
        mode_parser = subparsers.add_parser(
            mode,
            help=help_text,
            description=help_text,
            formatter_class=RichHelpFormatter,
        )
        cipher_subparsers = mode_parser.add_subparsers(
            dest="cipher",
            title="ciphers",
            metavar="CIPHER",
            required=True,
        )
        for cipher_cls in available_ciphers():
            _add_transform_parser(cipher_subparsers, mode, cipher_cls)

    # crack -------------------------------------------------------------------
    crack_parser = subparsers.add_parser(
        "crack",
        help="Guess the cipher and rank decryption variants.",
        description=(
            "Rank probable decryptions of a text. Without --cipher every cipher that "
            "supports automatic analysis is tried, together with the hypothesis that "
            "the text is not encrypted."
        ),
        formatter_class=RichHelpFormatter,
    )
    crack_parser.add_argument(
        "text",
        nargs="?",
        help="Ciphertext to analyse. Omit it to read stdin or use --input FILE.",
    )
    crack_parser.add_argument("-i", "--input", metavar="FILE", help="Read UTF-8 text from FILE.")
    crack_parser.add_argument(
        "--cipher",
        choices=[cls.slug for cls in analyzable_ciphers()],
        help="Restrict analysis to one cipher and rank its key variants.",
    )
    crack_parser.add_argument(
        "-l",
        "--language",
        choices=["auto", *language_codes()],
        default="auto",
        help="Alphabet language (default: auto-detect all matching languages).",
    )
    crack_parser.add_argument(
        "--limit",
        type=_positive_int,
        default=5,
        metavar="N",
        help="Maximum number of ranked variants to show (default: 5).",
    )
    crack_parser.add_argument("--json", action="store_true", help="Print a JSON report.")
    crack_parser.set_defaults(func=_cmd_crack)

    # tui ---------------------------------------------------------------------
    tui_parser = subparsers.add_parser(
        "tui",
        help="Open the interactive bilingual terminal interface.",
        description="Open the interactive terminal interface (Textual).",
        formatter_class=RichHelpFormatter,
    )
    tui_parser.add_argument(
        "--ui-lang",
        choices=["auto", "en", "ru"],
        default="auto",
        help="Interface language (default: auto from the system locale).",
    )
    tui_parser.set_defaults(func=_cmd_tui)

    return parser


def _read_stdin() -> str:
    buffer = getattr(sys.stdin, "buffer", None)
    if buffer is not None:
        raw = cast(bytes, buffer.read())
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise FileOperationError(
                f"Standard input is not valid UTF-8 text ({exc.reason} at byte {exc.start})."
            ) from exc
    return str(sys.stdin.read())


def _read_text_argument(args: argparse.Namespace, parser: argparse.ArgumentParser) -> str:
    text = getattr(args, "text", None)
    input_path = getattr(args, "input", None)
    if text is not None and input_path is not None:
        parser.error("TEXT and --input cannot be used together.")
    if input_path is not None:
        return read_text_file(input_path)
    if text is not None and text != "-":
        return str(text)
    if sys.stdin.isatty():
        parser.error("Provide TEXT, --input FILE, or pipe text through standard input.")
    return _read_stdin()


def _params_from_args(args: argparse.Namespace, cipher_cls: type[Cipher]) -> dict[str, Any]:
    return {spec.name: getattr(args, spec.name) for spec in cipher_cls.spec().params}


def _cmd_ciphers(args: argparse.Namespace, _parser: argparse.ArgumentParser) -> int:
    specs = [cls.spec() for cls in available_ciphers()]
    if args.json:
        _emit_json(
            [
                {
                    "slug": spec.slug,
                    "name": spec.name,
                    "summary": spec.summary,
                    "analyzable": spec.analyzable,
                    "params": [
                        {
                            "name": param.name,
                            "kind": param.kind,
                            "label": param.label,
                            "help": param.help,
                            "default": param.default,
                            "required": param.required,
                            "minimum": param.minimum,
                            "maximum": param.maximum,
                        }
                        for param in spec.params
                    ],
                }
                for spec in specs
            ]
        )
        return 0
    table = Table(title="Available ciphers", header_style="bold cyan")
    table.add_column("Slug", style="bold")
    table.add_column("Cipher")
    table.add_column("Parameters")
    table.add_column("Auto-analysis", justify="center")
    for spec in specs:
        if spec.params:
            params = ", ".join(
                f"{param.name}={param.default}"
                if not param.required
                else f"{param.name} (required)"
                for param in spec.params
            )
        else:
            params = "—"
        table.add_row(
            spec.slug,
            spec.name,
            params,
            "[green]yes[/green]" if spec.analyzable else "[dim]no[/dim]",
        )
    _console().print(table)
    return 0


def _cmd_languages(args: argparse.Namespace, _parser: argparse.ArgumentParser) -> int:
    profiles = available_languages()
    if args.json:
        _emit_json(
            [
                {
                    "code": profile.code,
                    "name": profile.name,
                    "native_name": profile.native_name,
                    "alphabet": profile.alphabet,
                    "letters": len(profile.alphabet),
                    "source": profile.source,
                    "license": profile.license,
                }
                for profile in profiles
            ]
        )
        return 0
    table = Table(title="Supported languages", header_style="bold cyan")
    table.add_column("Code", style="bold")
    table.add_column("Language")
    table.add_column("Native name")
    table.add_column("Letters", justify="right")
    for profile in profiles:
        table.add_row(
            profile.code,
            profile.name,
            profile.native_name,
            str(len(profile.alphabet)),
        )
    _console().print(table)
    return 0


def _cmd_transform(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    cipher_cls: type[Cipher] = args.cipher_cls
    text = _read_text_argument(args, parser)
    params = _params_from_args(args, cipher_cls)
    cipher = cipher_cls(language=args.language, **params)
    resolved = resolve_language(text, args.language).code
    result = cipher.encrypt(text) if args.mode == "encrypt" else cipher.decrypt(text)

    output_path: Path | None = None
    if args.output:
        output_path = as_path(args.output)
        if args.input is not None and same_file(args.input, output_path):
            raise SameFileError(
                f"Refusing to replace the source file {as_path(args.input)}; "
                "choose a different --output to keep the original and create a copy."
            )
        output_path = write_text_file(output_path, result, overwrite=args.force)

    if args.json:
        payload: dict[str, Any] = {
            "cipher": cipher.slug,
            "cipher_name": cipher.name,
            "direction": args.mode,
            "params": params,
            "language": resolved,
            "text": result,
        }
        if output_path is not None:
            payload["output"] = str(output_path)
        _emit_json(payload)
        return 0
    if output_path is not None:
        if sys.stdout.isatty():
            _console().print(
                f"[green]✓[/green] Saved {args.verb.lower()}ed text to "
                f"[bold]{escape(str(output_path))}[/bold]"
            )
        return 0
    sys.stdout.write(result)
    return 0


def _format_params(params: dict[str, Any]) -> str:
    if not params:
        return "—"
    return ", ".join(f"{key}={value}" for key, value in params.items())


def _confidence_label(guess: Guess) -> str:
    return f"{guess.level.value.title()} ({guess.confidence * 100:.0f}%)"


def _cmd_crack(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    text = _read_text_argument(args, parser)
    if args.cipher:
        cipher_cls = cipher_class(args.cipher)
        guesses = cipher_cls.crack(text, language=args.language, limit=args.limit)
        report = AnalysisReport(text=text, guesses=tuple(guesses))
    else:
        languages = None if args.language == "auto" else [args.language]
        guesser = CipherGuesser(languages=languages, limit=args.limit)
        report = guesser.guess(text)

    if args.json:
        _emit_json(report.to_dict())
        return 0

    console = _console()
    if not report.guesses:
        console.print(
            "[yellow]No variants found.[/yellow] The text may be too short or contain "
            "no letters for this cipher."
        )
        return 0

    table = Table(
        title=(
            f"Top variants — {args.cipher}"
            if args.cipher
            else "Cipher hypotheses (most likely first)"
        ),
        header_style="bold cyan",
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Cipher", style="bold")
    table.add_column("Key")
    table.add_column("Lang", justify="center")
    table.add_column("Score", justify="right")
    table.add_column("Confidence")
    for index, guess in enumerate(report.guesses, start=1):
        level_style = {
            "high": "green",
            "medium": "yellow",
            "low": "red",
        }[guess.level.value]
        table.add_row(
            str(index),
            guess.cipher_name,
            escape(_format_params(guess.params)),
            guess.language,
            f"{guess.score:.2f}",
            f"[{level_style}]{_confidence_label(guess)}[/{level_style}]",
        )
    console.print(table)

    best = report.best
    assert best is not None
    title = (
        f"Best guess: {best.cipher_name} · {_format_params(best.params)} · "
        f"{best.language} · {best.level.value} confidence"
    )
    body = best.text if len(best.text) <= 1600 else best.text[:1600] + "…"
    border = {
        "high": "green",
        "medium": "yellow",
        "low": "red",
    }[best.level.value]
    console.print(Panel(Text(body), title=Text(title), border_style=border))
    if best.level.value == "low":
        console.print(
            "[yellow]Low confidence:[/yellow] the text may be too short, use an "
            "unsupported cipher, or contain mixed languages."
        )
    return 0


def _cmd_tui(args: argparse.Namespace, _parser: argparse.ArgumentParser) -> int:
    from .tui import run_tui

    run_tui(ui_lang=args.ui_lang)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the ``epc`` console script."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.func is None:
        parser.print_help()
        return 0
    try:
        return int(args.func(args, parser) or 0)
    except EasyCryptError as exc:
        if getattr(args, "json", False):
            _emit_json({"error": {"type": type(exc).__name__, "message": str(exc)}})
        else:
            _console(stderr=True).print(f"[bold red]Error:[/bold red] {escape(str(exc))}")
        return 1
    except BrokenPipeError:
        with contextlib.suppress(OSError):
            sys.stdout.close()
        return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
