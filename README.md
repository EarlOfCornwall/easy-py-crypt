# easy-py-crypt

**Classical ciphers, automatic cipher detection, and cryptanalysis for Russian and English — as a Python package, a CLI, and a bilingual terminal UI.**

**English** · [Русский](README.ru.md)

[![CI](https://github.com/EarlOfCornwall/easy-py-crypt/actions/workflows/ci.yml/badge.svg)](https://github.com/EarlOfCornwall/easy-py-crypt/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

> **Educational tool.** Classical ciphers are for learning, history, puzzles, and CTF-style
> challenges. They are **not secure** for protecting real secrets. Use modern authenticated
> encryption (for example AES-GCM or XChaCha20-Poly1305) for real data.

---

## Features

- **Six classical ciphers**: Caesar, Atbash, Affine, Vigenère, Rail Fence, and monoalphabetic
  substitution.
- **Automatic cracker & detector**: `Caesar.crack(text)` ranks keys for one cipher;
  `CipherGuesser().guess(text)` tries every analyzable cipher *and* the "plaintext (no cipher)"
  hypothesis, deduplicates equivalent results, and returns ranked guesses with confidence levels.
- **Russian and English out of the box** (Russian includes `ё`). Add more languages at runtime
  with JSON statistical profiles.
- **Safe by design with files**: load a UTF-8 text file, transform it into a copy, and never
  overwrite the source — automatically named copies like `notes.encrypted.txt`, preserved line
  endings, and explicit overwrite confirmation for existing destinations.
- **Three ways to use it**:
  - Python API: `Caesar(shift=7).encrypt(text)`.
  - CLI (`epc`): human-readable tables or `--json`.
  - Bilingual Textual TUI (`epc tui`): tabs for encrypt/decrypt and cipher analysis, live RU/EN
    language switch, load-file/save-copy dialogs, keyboard shortcuts.
- **Extensible**: register custom ciphers and languages.

---

## Installation

Requires **Python 3.11 or newer**.

The package is not published on PyPI yet. Install from source:

```bash
git clone https://github.com/EarlOfCornwall/easy-py-crypt.git
cd easy-py-crypt

# Recommended for development and running the TUI (uses uv):
uv sync --all-groups
uv run epc --help

# Or install as a regular package with pip:
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install .
epc --help
```

Once released on PyPI, installation will be `pip install easy-py-crypt`.

The distribution name is `easy-py-crypt`, the import name is `easy_py_crypt`, and two equivalent
console commands are installed: `epc` and `easy-py-crypt`.

---

## Quick start (Python)

```python
from easy_py_crypt import Atbash, Caesar, CipherGuesser, Vigenere, guess

# Encrypt and decrypt
cipher = Caesar(shift=7)
secret = cipher.encrypt("Meet me at noon!")       # 'Tlla tl ha uvvu!'
assert cipher.decrypt(secret) == "Meet me at noon!"

# Russian works with the same API
ru = Caesar(shift=7, language="ru")
encrypted_ru = ru.encrypt("Привет, мир!")         # 'Цчпилщ, упч!'
assert ru.decrypt(encrypted_ru) == "Привет, мир!"

# Crack a single cipher: returns ranked Guess objects, best first
for candidate in Caesar.crack(secret, language="en", limit=3):
    print(candidate.params, candidate.text, round(candidate.confidence, 3), candidate.level)

# Or detect the cipher automatically (tries every cipher + plaintext)
ciphertext = Vigenere(key="SECRET", language="en").encrypt(
    "The science of cryptography has a long and fascinating history."
)
report = CipherGuesser(limit=5).guess(ciphertext)
best = report.best
print(best.cipher, best.params, best.text)
# vigenere {'key': 'secret'} The science of cryptography has a long and fascinating history.

# Shortcut wrapper
same_report = guess("Khoor, zruog!", languages=["en"])
assert same_report.best is not None
```

Every `Guess` carries `cipher`, `cipher_name`, `params`, `language`, `text`, `score`, `confidence`
and `level` (`high`, `medium`, `low`). Pass `guess.params` straight back to the cipher constructor:

```python
from easy_py_crypt import Vigenere

ciphertext = "..."
best = CipherGuesser(languages=["en"], ciphers=["vigenere"]).guess(ciphertext).best
assert best is not None
plaintext = Vigenere(key=best.params["key"], language=best.language).decrypt(ciphertext)
```

### Working with text files

Cipher objects can transform files directly. The source file is only read and the result is written
to a separate copy; line endings (`\n`, `\r\n`) are preserved and the file must be UTF-8.

```python
from easy_py_crypt import Caesar

cipher = Caesar(shift=7, language="en")

# notes.txt -> notes.encrypted.txt (auto-named copy next to the source)
encrypted_path = cipher.encrypt_file("notes.txt")

# notes.encrypted.txt -> notes.encrypted.decrypted.txt
decrypted_path = cipher.decrypt_file(encrypted_path)

# Custom destination is allowed, but never the source file:
# cipher.encrypt_file("notes.txt", "notes.txt") raises SameFileError
# Existing destinations require overwrite=True explicitly:
cipher.encrypt_file("notes.txt", "copy.txt", overwrite=True)
```

The same helpers are available directly: `read_text_file`, `write_text_file`, `suggest_copy_path`
and `transform_file`.

---

## Command line (`epc`)

```text
epc ciphers [--json]                       List ciphers, parameters, and analysis support
epc languages [--json]                     List supported languages and alphabets
epc encrypt CIPHER [TEXT] [options]        Encrypt text from an argument, stdin, or --input
epc decrypt CIPHER [TEXT] [options]        Decrypt text from an argument, stdin, or --input
epc crack [TEXT] [options]                 Detect the cipher or rank keys for one cipher
epc tui [--ui-lang {auto,en,ru}]           Open the interactive bilingual terminal UI
```

### Examples

```bash
# Inspect what is available
epc ciphers
epc languages
epc ciphers --json

# Inline text
epc encrypt caesar "Meet me at noon!" --shift 7
epc decrypt caesar "Tlla tl ha uvvu!" --shift 7

# Russian
epc encrypt vigenere "Привет, мир!" --key ТАЙНА --language ru
epc decrypt vigenere "Вртпее, мтю!" --key ТАЙНА --language ru --json

# Piped input
printf 'Khoor, zruog!' | epc decrypt caesar --shift 3

# Files: read --input, write a copy with --output; source is never overwritten
epc encrypt caesar --input notes.txt --output notes.encrypted.txt --shift 7
epc decrypt caesar --input notes.encrypted.txt            # prints to stdout
epc encrypt caesar --input notes.txt --output notes.txt   # refused: source file
epc encrypt caesar --input notes.txt --output out.txt --force   # replace existing copy only

# Crack one cipher (table + best plaintext preview) or detect automatically
epc crack --cipher caesar "Tlla tl ha uvvu!" --language en --limit 3
epc crack "Wkh vflhqfh ri fubswrjudskb kdv d orqj dqg idvflqdwlqj klvwrub." --language en --limit 5
epc crack --json --limit 3 "Wkh vflhqfh ri fubswrjudskb kdv d orqj dqg idvflqdwlqj klvwrub."

# Launch the TUI
epc tui
epc tui --ui-lang ru
```

`--language` accepts `auto` (default; detected from the text), `en`, or `ru`. Cipher parameters are
generated dynamically from the cipher registry: use `epc encrypt caesar --help`,
`epc encrypt vigenere --help`, and so on for details.

Example JSON output:

```json
{
  "cipher": "caesar",
  "cipher_name": "Caesar cipher",
  "direction": "encrypt",
  "params": {
    "shift": 7
  },
  "language": "ru",
  "text": "Цчпилщ, упч!"
}
```

When `TEXT` is omitted and `--input` is not given, the command reads UTF-8 text from standard input.
If no text is available (interactive terminal with no argument), it exits with a usage error.
Errors go to stderr as `Error: ...` and exit with status 1; with `--json`, errors are printed to
stdout as `{"error": {"type": "...", "message": "..."}}`.

---

## Bilingual terminal UI

```bash
epc tui                # auto-selects English or Russian from the locale
epc tui --ui-lang ru   # force Russian
epc tui --ui-lang en   # force English
```

The interface can switch between **English and Russian at runtime** with the language button in
the top right without losing typed text, selected cipher, parameters, or analysis results.

- **Encrypt / Decrypt tab** — choose direction, cipher, language (`Auto-detect`, `English`,
  `Русский`), and cipher parameters. Substitution has a **Generate key** button.
- **Cipher analysis tab** — run detection with all ciphers or restrict to one cipher, see ranked
  hypotheses in a table, and preview each decrypted candidate by selecting its row.
- **Load file…** — pick a UTF-8 text file (only read; line endings preserved). The source path is
  shown in the input header.
- **Save as copy…** — save the result to a new file with a suggested copy name. The source file is
  always refused as a destination, and overwriting an existing destination requires ticking an
  explicit checkbox.
- **Compact layout** — adapts to small terminals (down to 80×24); summary and hint text collapse
  to keep all controls reachable.

### Keyboard shortcuts

| Key | Action |
| --- | --- |
| `F1` | Open help and shortcuts |
| `F5` | Run the current tab (encrypt/decrypt or analyze) |
| `Ctrl+L` | Load a text file |
| `Ctrl+S` | Save the result as a copy |
| `Ctrl+Q` | Quit |
| `Tab` / `Shift+Tab` | Move focus |
| `Esc` | Close a dialog |

---

## Supported ciphers

All ciphers preserve letter case and leave punctuation, digits, spaces, and other non-alphabet
characters unchanged.

| Slug | Name | Parameters (default) | Auto-crack |
| --- | --- | --- | --- |
| `caesar` | Caesar cipher | `shift` (3), 1–32 | yes — all shifts |
| `atbash` | Atbash cipher | none | yes — deterministic |
| `affine` | Affine cipher | `a` (5), `b` (8) | yes — all valid `(a, b)` keys |
| `vigenere` | Vigenère cipher | `key` (required) | yes — key length and letters |
| `rail_fence` | Rail Fence cipher | `rails` (3), 2–16 | yes — rail counts |
| `substitution` | Monoalphabetic substitution | `key` (required full-alphabet permutation) | yes — hill climbing with restarts |

Use `Substitution.generate_key(language, seed=None)` to create a random key for a language;
tests and reproducible examples can pass a seed.

### How detection and scoring work

- Each language has a statistical profile (letter unigrams, bigrams, trigrams, common words) plus
  reference and random baselines.
- Decryptions are scored in **bits per letter** using an interpolated character trigram model and
  coverage of common words. Candidate scores subtract `key_bits / letter_count` to prefer simpler
  keys when plaintext quality is similar.
- **Plaintext (no cipher)** is included as a hypothesis in detection. Results that decrypt to the
  same letter stream (for example Caesar shift 0 vs. unchanged plaintext) are deduplicated.
- **Confidence** combines the relative margin over competing hypotheses with how language-like the
  text is, yielding `high`, `medium`, or `low`. It is a heuristic, not a calibrated probability.
- Vigenère analysis tries key lengths up to 16, picks each key letter by unigram fit, and then
  refines the whole key with coordinate ascent on the language score. Substitution analysis uses
  deterministic hill climbing over letter permutations with several restarts.
- **Limitations**: very short texts (a few letters) cannot be identified reliably; mixed-language
  text needs an explicit language; ciphers outside the supported set will produce low-confidence
  guesses.

---

## Supported languages

| Code | Language | Native name | Letters | Notes |
| --- | --- | --- | --- | --- |
| `en` | English | English | 26 | `a`–`z` |
| `ru` | Russian | Русский | 33 | `а`–`я` including `ё` |

Language profiles are bundled JSON files in `src/easy_py_crypt/languages/data/` and are loaded
automatically. The built-in profiles are derived statistical data from Wikipedia article extracts
(snapshot 2026-12-31) under **CC BY-SA 4.0**; see [License and data attribution](#license-and-data-attribution).

### Adding a language

Create a JSON profile (or build a `LanguageProfile` from a dictionary) and register it:

```python
from easy_py_crypt import Caesar, LanguageProfile, register_language

profile = LanguageProfile.from_dict(
    {
        "code": "xx",
        "name": "Testish",
        "native_name": "Testish",
        "alphabet": "abc",
        "unigrams": {"a": 10, "b": 5, "c": 2},
        "bigrams": {"ab": 6, "bc": 5, "ca": 4},
        "trigrams": {"abc": 4, "bca": 4, "cab": 4},
        "words": {"ab": 3, "cab": 2},
    }
)
register_language(profile)

secret = Caesar(shift=1, language="xx").encrypt("abcab cab")
print(Caesar.crack(secret, language="xx", limit=3)[0].text)  # abcab cab
```

Required fields: `code`, `name`, `native_name`, `alphabet`, `unigrams`. Optional: `bigrams`,
`trigrams`, `words`, `source`, `license`, `reference_score`, `random_score`. When baselines are
omitted, the scorer estimates them from the profile. `LanguageProfile.from_file(path)` loads a
profile from JSON.

### Adding a cipher

Subclass the frozen `Cipher` dataclass, describe parameters with `param(...)`, implement
`_encrypt` / `_decrypt`, and optionally `_propose` for automatic cracking. Registering the class
automatically exposes it in the registry, CLI, and TUI:

```python
from dataclasses import dataclass, field
from typing import ClassVar

from easy_py_crypt import Cipher, LanguageProfile, Proposal, register_cipher
from easy_py_crypt.ciphers import param


@register_cipher
@dataclass(frozen=True, kw_only=True)
class Rot13(Cipher):
    slug: ClassVar[str] = "rot13"
    name: ClassVar[str] = "ROT13"
    summary: ClassVar[str] = "Caesar shift by half the alphabet, its own inverse."
    analyzable: ClassVar[bool] = False

    def _shared(self, text: str, profile: LanguageProfile) -> str:
        half = len(profile.alphabet) // 2
        index = profile.index
        out = []
        for ch in text:
            low = ch.lower()
            if low in index:
                new = profile.alphabet[(index[low] + half) % len(profile.alphabet)]
                out.append(new.upper() if ch.isupper() else new)
            else:
                out.append(ch)
        return "".join(out)

    def _encrypt(self, text: str, profile: LanguageProfile) -> str:
        return self._shared(text, profile)

    def _decrypt(self, text: str, profile: LanguageProfile) -> str:
        return self._shared(text, profile)
```

Ciphers without parameters keep the class `analyzable = False`; ciphers with an `_propose` class
method can return `Proposal(params=..., text=..., key_bits=...)` candidates and set
`analyzable = True`.

---

## File safety guarantees

The library, CLI, and TUI share the same rules:

1. Input files must be valid UTF-8; line endings (`\n`, `\r\n`, or mixed) are preserved exactly.
2. Results are always written to a copy. Auto-generated names use
   `name.encrypted.ext`, `name.decrypted.ext`, then `name.encrypted-2.ext`, and so on if a copy
   already exists.
3. Transforming a file onto itself is always refused — including via symlinks, hard links, or
   paths containing `..`, and even in the CLI with `--force`.
4. Existing destination files are never replaced unless overwrite is explicitly requested:
   `overwrite=True` in Python, `--force` in the CLI, or the checkbox in the TUI save dialog.

---

## Development

```bash
uv sync --all-groups

uv run ruff check src tests scripts   # lint
uv run ruff format --check src tests scripts
uv run mypy src                       # static type checking
uv run pytest                         # tests
uv run pytest --cov=easy_py_crypt --cov-report=term-missing
uv run python scripts/benchmark.py    # full accuracy/latency quality gate (~1 min)
uv run python scripts/benchmark.py --quick   # skips the slow detector benchmark
```

The test suite covers ciphers, language profiles, scoring, cracking, automatic detection, file
safety, property-based round-trip tests (Hypothesis), the CLI, and the Textual TUI (using Textual's
`run_test` pilot). The benchmark checks 100% round-trip and top-1 accuracy for single-cipher
cracking and automatic detection on English and Russian corpus samples.

### Language data and test fixtures

- `scripts/build_language_data.py` rebuilds the bundled language profiles from cached Wikipedia
  extracts in `.corpus/` (or `--refresh` downloads them). Only the generated JSON profiles are
  committed.
- `tests/data/corpus_en.txt` and `tests/data/corpus_ru.txt` are Wikipedia excerpts used as
  deterministic test and benchmark texts (CC BY-SA 4.0). See
  [tests/data/README.md](tests/data/README.md) for sources and attribution.

### Project layout

```text
src/easy_py_crypt/
  analysis/        scoring, ranking engine, CipherGuesser, result models
  ciphers/         base class, registry, and six built-in ciphers
  languages/       LanguageProfile, registry, bundled JSON profiles
  tui/             Textual app, modals, RU/EN i18n catalog, styles
  cli.py           epc command-line interface
  files.py         safe newline-preserving file helpers
  errors.py        public exception hierarchy
tests/             pytest suite, Hypothesis properties, corpus fixtures
scripts/           language-data builder and benchmark/quality gate
```

---

## Documentation

- [README (Русский)](README.ru.md)
- [CHANGELOG.md](CHANGELOG.md)
- [CONTRIBUTING.md](CONTRIBUTING.md)
- [SECURITY.md](SECURITY.md)
- [tests/data/README.md](tests/data/README.md)

---

## License and data attribution

Source code and documentation are released under the [MIT License](LICENSE).

Bundled language profiles (`src/easy_py_crypt/languages/data/*.json`) are derived statistical data
from Wikipedia article extracts (snapshot 2026-12-31) and are provided under **CC BY-SA 4.0**
(https://creativecommons.org/licenses/by-sa/4.0/). Test corpus fixtures in `tests/data/` are
excerpts from Wikipedia under the same license; see [tests/data/README.md](tests/data/README.md).
These data licenses apply to the derived statistical data and test excerpts, not to the MIT-licensed
source code.
