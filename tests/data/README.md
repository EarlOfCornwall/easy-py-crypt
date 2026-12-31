# Test corpus fixtures

This directory contains small English and Russian text excerpts used as deterministic inputs for
the test suite and the benchmark quality gate:

- `corpus_en.txt` — five paragraphs from the English Wikipedia articles
  [Moon](https://en.wikipedia.org/wiki/Moon), [Ocean](https://en.wikipedia.org/wiki/Ocean),
  [Painting](https://en.wikipedia.org/wiki/Painting), [Chess](https://en.wikipedia.org/wiki/Chess),
  and [Bicycle](https://en.wikipedia.org/wiki/Bicycle).
- `corpus_ru.txt` — five paragraphs from the Russian Wikipedia articles
  [Луна](https://ru.wikipedia.org/wiki/Луна), [Океан](https://ru.wikipedia.org/wiki/Океан),
  [Живопись](https://ru.wikipedia.org/wiki/Живопись), [Шахматы](https://ru.wikipedia.org/wiki/Шахматы),
  and [Велосипед](https://ru.wikipedia.org/wiki/Велосипед).

The excerpts were retrieved through the public Wikipedia API (`action=query&prop=extracts&
explaintext=1`) on 2026-12-31 and cleaned of formatting/stress marks. They are licensed under
**Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)**:
https://creativecommons.org/licenses/by-sa/4.0/.

The same license applies to the bundled language profiles derived from Wikipedia extracts in
`src/easy_py_crypt/languages/data/`; see the project README for details. The MIT license of the
project's source code does not replace these data licenses.
