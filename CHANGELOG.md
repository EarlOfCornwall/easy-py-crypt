# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-31

Initial release.

### Added

- Python package `easy_py_crypt` with six classical ciphers: Caesar, Atbash, Affine, Vigenère,
  Rail Fence, and monoalphabetic substitution.
- Automatic cipher detection (`CipherGuesser`, `guess()`) that considers the "plaintext (no
  cipher)" hypothesis, deduplicates equivalent decryptions, and ranks candidates with confidence
  levels.
- Single-cipher cracking (`Cipher.crack()`) for all built-in ciphers, including Vigenère key
  recovery and deterministic hill-climbing substitution analysis.
- Language profiles for English (26 letters) and Russian (33 letters, including `ё`) with bundled
  JSON statistical data and runtime registration via `register_language()`.
- Extensible cipher registry with `register_cipher()`; cipher parameters are described with
  dataclass metadata and exposed automatically in the CLI and TUI.
- Safe UTF-8 text-file transforms (`encrypt_file()`, `decrypt_file()`, `transform_file()`) that
  preserve line endings, create automatically named copies, refuse to overwrite the source file,
  and require explicit permission to replace existing destinations.
- Command-line interface (`epc` / `easy-py-crypt`) with `ciphers`, `languages`, `encrypt`,
  `decrypt`, `crack`, and `tui` commands, stdin/file input, `--output`/`--force`, and JSON output.
- Bilingual (English / Russian) Textual TUI with encrypt/decrypt and cipher-analysis tabs, live
  language switching, dynamic parameter fields, key generation for substitution, file load/save
  dialogs, help dialog, compact terminal layout, and keyboard shortcuts.
- Test suite covering ciphers, language profiles, scoring, analysis, file safety, CLI, TUI, and
  Hypothesis property-based round-trip tests, plus a corpus-backed benchmark quality gate.
- Documentation in English and Russian, contributor and security guides, CI workflow, issue and
  pull-request templates.
