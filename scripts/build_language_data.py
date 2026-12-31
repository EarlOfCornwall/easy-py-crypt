#!/usr/bin/env python3
"""Build the bundled Russian and English language profiles.

The script downloads plain-text extracts from Wikipedia (CC BY-SA 4.0), cleans
stress marks, splits every article into train/validation parts, counts letters,
bigrams, trigrams and words, and writes compact JSON profiles.

Usage::

    uv run python scripts/build_language_data.py            # uses cached corpus if present
    uv run python scripts/build_language_data.py --refresh  # re-downloads the corpus

The downloaded corpus is cached in ``.corpus/`` (git-ignored); only the
generated profiles in ``src/easy_py_crypt/languages/data/`` are committed.
"""

from __future__ import annotations

import argparse
import json
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "src" / "easy_py_crypt" / "languages" / "data"
CACHE_DIR = ROOT / ".corpus"
USER_AGENT = (
    "easy-py-crypt/0.1 (https://github.com/EarlOfCornwall/easy-py-crypt; "
    "educational cryptography project)"
)

TITLES = {
    "en": [
        "Cryptography",
        "Algorithm",
        "Mathematics",
        "Computer",
        "Internet",
        "Science",
        "History",
        "Language",
        "Music",
        "Association football",
        "World War II",
        "Astronomy",
        "Biology",
        "Chemistry",
        "Physics",
        "Economics",
        "Philosophy",
        "Literature",
        "Geography",
        "Medicine",
        "Artificial intelligence",
        "Machine learning",
    ],
    "ru": [
        "Криптография",
        "Алгоритм",
        "Математика",
        "Компьютер",
        "Интернет",
        "Наука",
        "История",
        "Язык",
        "Музыка",
        "Футбол",
        "Вторая мировая война",
        "Астрономия",
        "Биология",
        "Химия",
        "Физика",
        "Экономика",
        "Философия",
        "Литература",
        "География",
        "Медицина",
        "Искусственный интеллект",
        "Машинное обучение",
    ],
}

TOP_TRIGRAMS = 8000
TOP_WORDS = 2500
VALIDATION_SHARE = 0.1


@dataclass(frozen=True)
class Spec:
    code: str
    name: str
    native_name: str
    alphabet: str


SPECS = {
    "en": Spec(
        code="en",
        name="English",
        native_name="English",
        alphabet="abcdefghijklmnopqrstuvwxyz",
    ),
    "ru": Spec(
        code="ru",
        name="Russian",
        native_name="Русский",
        alphabet="абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
    ),
}


def clean_wiki_text(text: str) -> str:
    """Remove stress marks and invisible characters, keep sentence layout."""
    text = unicodedata.normalize("NFC", text)
    for mark in ("\u0301", "\u0300", "\u00ad", "\u200b", "\u2060", "\ufeff"):
        text = text.replace(mark, "")
    return text


def fetch_article(lang: str, title: str) -> str:
    params = {
        "action": "query",
        "prop": "extracts",
        "explaintext": "1",
        "redirects": "1",
        "format": "json",
        "formatversion": "2",
        "titles": title,
    }
    url = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, 7):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.load(response)
            break
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 6:
                raise
            wait = int(error.headers.get("Retry-After", "0") or 0) or 5 * attempt
            print(f"    rate limited, waiting {wait}s...")
            time.sleep(wait)
    else:  # pragma: no cover - loop always breaks or raises
        raise RuntimeError("failed to fetch article")
    pages = payload.get("query", {}).get("pages", [])
    if not pages or "missing" in pages[0]:
        raise RuntimeError(f"Article not found: {lang}:{title}")
    return str(pages[0].get("extract", ""))


def load_corpus(lang: str, refresh: bool) -> str:
    cache = CACHE_DIR / f"{lang}.txt"
    if cache.exists() and not refresh:
        return cache.read_text(encoding="utf-8")
    article_dir = CACHE_DIR / lang
    article_dir.mkdir(parents=True, exist_ok=True)
    parts: list[str] = []
    for index, title in enumerate(TITLES[lang], start=1):
        cached = article_dir / f"{index:02d}.txt"
        if cached.exists() and not refresh:
            extract = cached.read_text(encoding="utf-8")
        else:
            extract = clean_wiki_text(fetch_article(lang, title))
            cached.write_text(extract, encoding="utf-8")
            time.sleep(1.0)
        print(f"  [{lang} {index:>2}/{len(TITLES[lang])}] {title}: {len(extract):,} chars")
        parts.append(extract)
    text = "\n\n".join(parts)
    cache.write_text(text, encoding="utf-8")
    return text


def count_features(
    text: str, alphabet: str
) -> tuple[Counter[str], Counter[str], Counter[str], Counter[str]]:
    allowed = set(alphabet)
    unigrams: Counter[str] = Counter()
    bigrams: Counter[str] = Counter()
    trigrams: Counter[str] = Counter()
    words: Counter[str] = Counter()
    token: list[str] = []

    def flush() -> None:
        if token:
            words["".join(token)] += 1
            token.clear()

    # Character n-grams are counted over the continuous letter stream (word
    # boundaries are ignored), matching the way ciphers and the substitution
    # cracker score decrypted text.  Word tokens are still split at boundaries.
    prev2 = ""
    prev = ""
    for ch in text.lower():
        if ch not in allowed:
            flush()
            continue
        token.append(ch)
        unigrams[ch] += 1
        if prev:
            bigrams[prev + ch] += 1
        if prev2:
            trigrams[prev2 + prev + ch] += 1
        prev2, prev = prev, ch
    flush()
    return unigrams, bigrams, trigrams, words


def build_profile(key: str, corpus: str) -> dict[str, object]:
    from easy_py_crypt.analysis.scoring import LanguageScorer
    from easy_py_crypt.languages.base import LanguageProfile

    spec = SPECS[key]
    train_parts: list[str] = []
    valid_parts: list[str] = []
    for article in corpus.split("\n\n"):
        cut = int(len(article) * (1.0 - VALIDATION_SHARE))
        train_parts.append(article[:cut])
        valid_parts.append(article[cut:])
    train_text = "\n\n".join(train_parts)
    valid_text = "\n\n".join(valid_parts)

    ui, bi, tri, words = count_features(train_text, spec.alphabet)
    payload: dict[str, object] = {
        "code": spec.code,
        "name": spec.name,
        "native_name": spec.native_name,
        "alphabet": spec.alphabet,
        "unigrams": {letter: ui.get(letter, 0) for letter in spec.alphabet},
        "bigrams": dict(sorted(bi.items())),
        "trigrams": dict(tri.most_common(TOP_TRIGRAMS)),
        "words": dict(words.most_common(TOP_WORDS)),
        "source": "Derived from Wikipedia article extracts (CC BY-SA 4.0), snapshot 2026-12-31.",
        "license": "CC BY-SA 4.0 (derived statistical data)",
        "reference_score": None,
        "random_score": None,
    }

    profile = LanguageProfile.from_dict(payload)
    scorer = LanguageScorer(profile)

    import random

    rng = random.Random(f"random-baseline:{spec.code}")
    random_scores = []
    for _ in range(8):
        sample = "".join(rng.choice(spec.alphabet) for _ in range(300))
        random_scores.append(scorer.score(sample).quality)
    random_score = sum(random_scores) / len(random_scores)
    reference_score = scorer.score(valid_text).quality

    payload["random_score"] = round(random_score, 6)
    payload["reference_score"] = round(reference_score, 6)

    letters_total = sum(ui.values())
    print(
        f"{spec.code}: {letters_total:,} training letters, "
        f"{len(words):,} unique words, reference={reference_score:.3f}, "
        f"random={random_score:.3f}"
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="re-download corpus from Wikipedia")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(exist_ok=True)
    for key in ("en", "ru"):
        print(f"Loading corpus: {key}")
        corpus = load_corpus(key, args.refresh)
        payload = build_profile(key, corpus)
        target = DATA_DIR / f"{key}.json"
        target.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {target.relative_to(ROOT)} ({target.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
