# Contributing to easy-py-crypt

Thank you for your interest in improving easy-py-crypt! Contributions of bug fixes, documentation,
tests, new languages, and new classical ciphers are welcome.

## Development setup

The project requires **Python 3.11+** and uses [uv](https://docs.astral.sh/uv/) for dependency
management and tooling.

```bash
git clone https://github.com/EarlOfCornwall/easy-py-crypt.git
cd easy-py-crypt
uv sync --all-groups
```

Run the checks before opening a pull request:

```bash
uv run ruff format --check src tests scripts
uv run ruff check src tests scripts
uv run mypy src
uv run pytest
uv run pytest --cov=easy_py_crypt --cov-report=term-missing --cov-fail-under=95
uv run python scripts/benchmark.py --quick
```

The full benchmark (`uv run python scripts/benchmark.py`) also checks automatic detection and takes
about a minute.

## Guidelines

- **Keep the public API simple and readable.** Cipher usage should stay along the lines of
  `Caesar(shift=7).encrypt(text)`, `.decrypt(text)`, `Caesar.crack(text)`, and
  `CipherGuesser().guess(text)`.
- **Preserve user data.** Any file-related feature must keep the source file read-only, write
  results to a copy, preserve line endings, and require explicit confirmation before replacing an
  existing destination.
- **Add tests.** New ciphers and languages need round-trip tests, validation tests, and analysis
  tests; user-facing changes need CLI/TUI tests.
- **Keep docs bilingual.** Update `README.md` and `README.ru.md` (and `CHANGELOG.md`) when behavior
  or usage changes.
- **Do not commit local planning files** (`AGENT.md`, `AGENTS.md`, `PLAN.md`, `SPEC.md`), downloaded
  corpora in `.corpus/`, virtual environments, or build artifacts. See `.gitignore`.
- **Do not publish to PyPI** as part of routine contributions; release publishing is maintainer-only
  (and currently not configured for PyPI).

## Adding a cipher or language

- Ciphers: subclass the frozen `Cipher` dataclass, declare parameters with
  `field(metadata=param(...))`, implement `_encrypt`/`_decrypt`, optionally `_propose`, and
  decorate the class with `@register_cipher`. See `src/easy_py_crypt/ciphers/` for examples.
- Languages: create a validated JSON profile (see `src/easy_py_crypt/languages/data/`) or register
  a `LanguageProfile` at runtime with `register_language()`. Include the source and license of any
  statistical data, and make sure you have the right to redistribute it (for example CC BY-SA 4.0
  for Wikipedia-derived data).

## Commit and pull request conventions

- Use clear, focused commits, preferably in the Conventional Commits style (`feat: ...`, `fix: ...`,
  `docs: ...`, `test: ...`, `chore: ...`).
- Keep each pull request scoped to one logical change and describe what changed and how it was
  tested.
- By contributing, you agree that your code contributions are licensed under the project's MIT
  License, and that data contributions may be distributed under their stated license (for example
  CC BY-SA 4.0).
