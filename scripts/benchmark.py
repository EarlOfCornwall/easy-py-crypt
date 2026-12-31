#!/usr/bin/env python3
"""Accuracy and latency quality gate for easy-py-crypt.

The benchmark runs deterministic, corpus-backed checks:

* round trips for every built-in cipher in English and Russian;
* single-cipher cracking (top-1 must be the original cipher and plaintext,
  with high confidence);
* automatic detection over all ciphers plus the "plaintext" hypothesis;
* language-model sanity checks (natural text must score well above a
  deterministic letter shuffle).

Every accuracy gate is exact (100% of cases must pass).  Timings are reported
for information and are not used as pass/fail thresholds, so the gate is stable
across machines.  Exit status is 0 when all enabled gates pass and 1 otherwise.

Usage::

    uv run python scripts/benchmark.py            # full benchmark
    uv run python scripts/benchmark.py --quick    # skip detector (~35s faster)
    uv run python scripts/benchmark.py --json
"""

from __future__ import annotations

import argparse
import json
import random
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from easy_py_crypt import (
    CipherGuesser,
    Substitution,
    cipher_class,
    get_language,
)
from easy_py_crypt.analysis.scoring import LanguageScorer

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "tests" / "data"

TOP_CONFIDENCE_GATE = 0.80
SCORE_SEPARATION_GATE = 1.0


@dataclass(frozen=True)
class BenchmarkCase:
    language: str
    cipher: str
    plaintext: str
    params: dict[str, Any]


@dataclass
class Check:
    group: str
    name: str
    expected: str
    actual: str
    passed: bool
    seconds: float
    confidence: float | None = None
    level: str | None = None
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GateSummary:
    group: str
    passed: int
    total: int
    seconds: float
    required_rate: float = 1.0
    skipped: bool = False

    @property
    def rate(self) -> float:
        return 1.0 if self.total == 0 else self.passed / self.total

    @property
    def ok(self) -> bool:
        return self.skipped or self.rate + 1e-12 >= self.required_rate

    def to_dict(self) -> dict[str, Any]:
        return {
            "group": self.group,
            "passed": self.passed,
            "total": self.total,
            "rate": self.rate,
            "seconds": round(self.seconds, 4),
            "required_rate": self.required_rate,
            "skipped": self.skipped,
            "ok": self.ok,
        }


@dataclass
class BenchmarkReport:
    checks: list[Check] = field(default_factory=list)
    gates: list[GateSummary] = field(default_factory=list)
    quick: bool = False

    @property
    def ok(self) -> bool:
        return all(gate.ok for gate in self.gates)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "quick": self.quick,
            "gates": [gate.to_dict() for gate in self.gates],
            "checks": [check.to_dict() for check in self.checks],
        }


def _paragraphs(filename: str) -> list[str]:
    return (DATA_DIR / filename).read_text(encoding="utf-8").strip().split("\n\n")


def load_cases() -> list[BenchmarkCase]:
    """Build the deterministic benchmark corpus from the test fixtures."""
    en_paragraphs = _paragraphs("corpus_en.txt")
    ru_paragraphs = _paragraphs("corpus_ru.txt")
    en_text = en_paragraphs[0]
    ru_text = ru_paragraphs[0]
    ru_long = ru_paragraphs[0] + "\n\n" + ru_paragraphs[1]

    return [
        BenchmarkCase("en", "caesar", en_text, {"shift": 7}),
        BenchmarkCase("ru", "caesar", ru_text, {"shift": 7}),
        BenchmarkCase("en", "atbash", en_text, {}),
        BenchmarkCase("ru", "atbash", ru_text, {}),
        BenchmarkCase("en", "affine", en_text, {"a": 5, "b": 8}),
        BenchmarkCase("ru", "affine", ru_text, {"a": 5, "b": 8}),
        BenchmarkCase("en", "vigenere", en_text, {"key": "SECRET"}),
        BenchmarkCase("ru", "vigenere", ru_text, {"key": "ТАЙНА"}),
        BenchmarkCase("en", "rail_fence", en_text, {"rails": 5}),
        BenchmarkCase("ru", "rail_fence", ru_text, {"rails": 5}),
        BenchmarkCase(
            "en",
            "substitution",
            en_text,
            {"key": Substitution.generate_key("en", seed=6)},
        ),
        BenchmarkCase(
            "ru",
            "substitution",
            ru_long,
            {"key": Substitution.generate_key("ru", seed=1)},
        ),
    ]


def run_round_trips(report: BenchmarkReport, cases: list[BenchmarkCase]) -> None:
    started = time.perf_counter()
    for case in cases:
        name = f"{case.language}/{case.cipher}"
        cipher_cls = cipher_class(case.cipher)
        cipher = cipher_cls(language=case.language, **case.params)
        t0 = time.perf_counter()
        encrypted = cipher.encrypt(case.plaintext)
        decrypted = cipher.decrypt(encrypted)
        elapsed = time.perf_counter() - t0
        report.checks.append(
            Check(
                group="round_trip",
                name=name,
                expected="exact round trip",
                actual="exact round trip" if decrypted == case.plaintext else "mismatch",
                passed=decrypted == case.plaintext,
                seconds=elapsed,
                detail=f"{len(case.plaintext)} chars -> {len(encrypted)} chars",
            )
        )
    report.gates.append(
        GateSummary(
            "round_trip",
            sum(c.passed for c in report.checks if c.group == "round_trip"),
            len(cases),
            time.perf_counter() - started,
        )
    )


def run_cracks(report: BenchmarkReport, cases: list[BenchmarkCase]) -> None:
    started = time.perf_counter()
    for case in cases:
        name = f"{case.language}/{case.cipher}"
        cipher_cls = cipher_class(case.cipher)
        cipher = cipher_cls(language=case.language, **case.params)
        ciphertext = cipher.encrypt(case.plaintext)
        t0 = time.perf_counter()
        guesses = cipher_cls.crack(ciphertext, language=case.language, limit=5)
        elapsed = time.perf_counter() - t0
        best = guesses[0] if guesses else None
        text_ok = best is not None and best.text == case.plaintext
        cipher_ok = best is not None and best.cipher == case.cipher
        confident = best is not None and best.confidence >= TOP_CONFIDENCE_GATE
        passed = cipher_ok and text_ok and confident
        detail = "top-1 matches original"
        if best is None:
            detail = "no guesses returned"
        elif not cipher_ok:
            detail = f"top-1 cipher was {best.cipher}"
        elif not text_ok:
            detail = "top-1 text differs from plaintext"
        elif not confident:
            detail = f"confidence {best.confidence:.3f} below {TOP_CONFIDENCE_GATE:.2f}"
        report.checks.append(
            Check(
                group="crack",
                name=name,
                expected=case.cipher,
                actual=best.cipher if best is not None else "none",
                passed=passed,
                seconds=elapsed,
                confidence=best.confidence if best is not None else None,
                level=best.level.value if best is not None else None,
                detail=detail,
            )
        )
    report.gates.append(
        GateSummary(
            "crack",
            sum(c.passed for c in report.checks if c.group == "crack"),
            len(cases),
            time.perf_counter() - started,
        )
    )


def run_detection(report: BenchmarkReport, cases: list[BenchmarkCase]) -> None:
    started = time.perf_counter()
    detector_cases: list[tuple[str, str, str, str]] = []
    for case in cases:
        # One "plaintext" control per language, paired with the main sample.
        if case.cipher == "caesar":
            detector_cases.append(
                (f"{case.language}/plaintext", case.language, case.plaintext, case.plaintext)
            )
        cipher_cls = cipher_class(case.cipher)
        ciphertext = cipher_cls(language=case.language, **case.params).encrypt(case.plaintext)
        detector_cases.append(
            (
                f"{case.language}/{case.cipher}",
                case.language,
                ciphertext,
                case.plaintext,
            )
        )
    total = len(detector_cases)
    for name, language, text, plaintext in detector_cases:
        expected = name.split("/", 1)[1]
        t0 = time.perf_counter()
        analysis = CipherGuesser(limit=3).guess(text)
        elapsed = time.perf_counter() - t0
        best = analysis.best
        cipher_ok = best is not None and best.cipher == expected
        language_ok = best is not None and best.language == language
        text_ok = best is not None and best.text == plaintext
        confident = best is not None and best.confidence >= TOP_CONFIDENCE_GATE
        passed = cipher_ok and language_ok and text_ok and confident
        detail = "top-1 matches original"
        if best is None:
            detail = "no hypotheses returned"
        elif not cipher_ok:
            detail = f"top-1 cipher was {best.cipher}"
        elif not language_ok:
            detail = f"top-1 language was {best.language}"
        elif not text_ok:
            detail = "top-1 text differs from plaintext"
        elif not confident:
            detail = f"confidence {best.confidence:.3f} below {TOP_CONFIDENCE_GATE:.2f}"
        report.checks.append(
            Check(
                group="detector",
                name=name,
                expected=expected,
                actual=best.cipher if best is not None else "none",
                passed=passed,
                seconds=elapsed,
                confidence=best.confidence if best is not None else None,
                level=best.level.value if best is not None else None,
                detail=detail,
            )
        )
    report.gates.append(
        GateSummary(
            "detector",
            sum(c.passed for c in report.checks if c.group == "detector"),
            total,
            time.perf_counter() - started,
        )
    )


def _shuffle_letters(text: str, profile_code: str) -> str:
    profile = get_language(profile_code)
    letters = [ch for ch in text if ch.lower() in profile.letter_set]
    rng = random.Random(20261231)
    rng.shuffle(letters)
    iterator = iter(letters)
    return "".join(next(iterator) if ch.lower() in profile.letter_set else ch for ch in text)


def run_scoring_sanity(report: BenchmarkReport, cases: list[BenchmarkCase]) -> None:
    started = time.perf_counter()
    seen: set[str] = set()
    for case in cases:
        if case.language in seen or case.cipher != "caesar":
            continue
        seen.add(case.language)
        profile = get_language(case.language)
        scorer = LanguageScorer(profile)
        natural = scorer.score(case.plaintext)
        shuffled = scorer.score(_shuffle_letters(case.plaintext, case.language))
        separation = natural.quality - shuffled.quality
        baselines_ok = scorer.reference_score >= scorer.random_score + 2.0
        passed = separation >= SCORE_SEPARATION_GATE and baselines_ok
        report.checks.append(
            Check(
                group="scoring",
                name=f"{case.language}/separation",
                expected=f">= {SCORE_SEPARATION_GATE:.1f} bits/letter vs shuffle",
                actual=f"{separation:.2f} bits/letter",
                passed=passed,
                seconds=0.0,
                detail=(
                    f"natural={natural.quality:.2f}, shuffled={shuffled.quality:.2f}, "
                    f"reference={scorer.reference_score:.2f}, random={scorer.random_score:.2f}"
                ),
            )
        )
    report.gates.append(
        GateSummary(
            "scoring",
            sum(c.passed for c in report.checks if c.group == "scoring"),
            len(seen),
            time.perf_counter() - started,
        )
    )


def run_benchmark(*, quick: bool = False) -> BenchmarkReport:
    report = BenchmarkReport(quick=quick)
    cases = load_cases()
    run_round_trips(report, cases)
    run_cracks(report, cases)
    if quick:
        report.gates.append(
            GateSummary("detector", 0, len(cases) + 2, 0.0, required_rate=1.0, skipped=True)
        )
    else:
        run_detection(report, cases)
    run_scoring_sanity(report, cases)
    return report


def _print_human(report: BenchmarkReport) -> None:
    titles = {
        "round_trip": "Round trips",
        "crack": "Single-cipher cracking",
        "detector": "Automatic detection (all ciphers + plaintext)",
        "scoring": "Language-model sanity",
    }
    print("easy-py-crypt benchmark / quality gate")
    print("=" * 42)
    for group in ("round_trip", "crack", "detector", "scoring"):
        gate = next(g for g in report.gates if g.group == group)
        print(f"\n{titles[group]} — {gate.passed}/{gate.total} ({gate.rate * 100:.1f}%)")
        if gate.skipped:
            print("  skipped (--quick)")
            continue
        for check in report.checks:
            if check.group != group:
                continue
            status = "PASS" if check.passed else "FAIL"
            extra = f"confidence={check.confidence:.3f}" if check.confidence is not None else ""
            print(
                f"  [{status}] {check.name:<22} {check.seconds:7.3f}s  {check.actual:<18} {extra}"
            )
            if not check.passed:
                print(f"         expected {check.expected}: {check.detail}")

    print("\nSummary")
    print("-" * 42)
    for gate in report.gates:
        if gate.skipped:
            print(f"  {gate.group:<12} skipped (--quick)")
        else:
            status = "PASS" if gate.ok else "FAIL"
            print(
                f"  {gate.group:<12} {gate.passed:>2}/{gate.total:<2} "
                f"({gate.rate * 100:5.1f}%)  {gate.seconds:6.2f}s  [{status}]"
            )
    print("\nQuality gates:", "PASSED" if report.ok else "FAILED")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Skip the slow detector benchmark (round trips, cracking, scoring still run).",
    )
    parser.add_argument("--json", action="store_true", help="Print the report as JSON.")
    args = parser.parse_args(argv)

    report = run_benchmark(quick=args.quick)
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_human(report)
    return 0 if report.ok else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
