# easy-py-crypt

**Классические шифры, автоматическое определение шифра и криптоанализ для русского и английского текста — в виде Python-библиотеки, CLI и двуязычного терминального интерфейса.**

[English](README.md) · **Русский**

[![CI](https://github.com/EarlOfCornwall/easy-py-crypt/actions/workflows/ci.yml/badge.svg)](https://github.com/EarlOfCornwall/easy-py-crypt/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

> **Учебный инструмент.** Классические шифры предназначены для обучения, истории, головоломок и
> CTF-задач. Они **не обеспечивают безопасность** реальных секретов. Для настоящих данных
> используйте современное аутентифицированное шифрование (например, AES-GCM или
> XChaCha20-Poly1305).

---

## Возможности

- **Шесть классических шифров**: Цезарь, Атбаш, Аффинный, Виженер, Rail Fence («зигзаг») и
  моноалфавитная замена.
- **Автоматический взлом и определение шифра**: `Caesar.crack(text)` ранжирует ключи для одного
  шифра; `CipherGuesser().guess(text)` проверяет все анализируемые шифры *и* гипотезу
  «открытый текст (без шифра)», убирает дубликаты и возвращает упорядоченные гипотезы с уровнями
  уверенности.
- **Русский и английский из коробки** (в русском алфавите учитывается `ё`). Другие языки можно
  добавить в рантайме с помощью JSON-профилей.
- **Безопасная работа с файлами**: загрузка текстового файла UTF-8, преобразование в копию без
  изменения исходника, автоматические имена вроде `notes.encrypted.txt`, сохранение переводов
  строк и явное подтверждение перезаписи существующих файлов.
- **Три способа использования**:
  - Python API: `Caesar(shift=7).encrypt(text)`.
  - CLI (`epc`): удобные таблицы или `--json`.
  - Двуязычный TUI на Textual (`epc tui`): вкладки шифрования/расшифровки и анализа шифра,
    переключение RU/EN на лету, диалоги загрузки файла и сохранения копии, горячие клавиши.
- **Расширяемость**: регистрация собственных шифров и языков.

---

## Установка

Требуется **Python 3.11 или новее**.

Пакет пока не опубликован на PyPI. Установка из исходников:

```bash
git clone https://github.com/EarlOfCornwall/easy-py-crypt.git
cd easy-py-crypt

# Рекомендуется для разработки и запуска TUI (используется uv):
uv sync --all-groups
uv run epc --help

# Или обычная установка через pip:
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install .
epc --help
```

После публикации на PyPI установка будет выполняться командой `pip install easy-py-crypt`.

Имя дистрибутива — `easy-py-crypt`, имя для импорта — `easy_py_crypt`; устанавливаются две
эквивалентные консольные команды: `epc` и `easy-py-crypt`.

---

## Быстрый старт (Python)

```python
from easy_py_crypt import Atbash, Caesar, CipherGuesser, Vigenere, guess

# Шифрование и расшифровка
cipher = Caesar(shift=7)
secret = cipher.encrypt("Meet me at noon!")       # 'Tlla tl ha uvvu!'
assert cipher.decrypt(secret) == "Meet me at noon!"

# Русский текст работает через тот же API
ru = Caesar(shift=7, language="ru")
encrypted_ru = ru.encrypt("Привет, мир!")         # 'Цчпилщ, упч!'
assert ru.decrypt(encrypted_ru) == "Привет, мир!"

# Взлом одного шифра: возвращает упорядоченные Guess, лучшая гипотеза первая
for candidate in Caesar.crack(secret, language="en", limit=3):
    print(candidate.params, candidate.text, round(candidate.confidence, 3), candidate.level)

# Или автоматическое определение шифра (все шифры + открытый текст)
ciphertext = Vigenere(key="SECRET", language="en").encrypt(
    "The science of cryptography has a long and fascinating history."
)
report = CipherGuesser(limit=5).guess(ciphertext)
best = report.best
print(best.cipher, best.params, best.text)
# vigenere {'key': 'secret'} The science of cryptography has a long and fascinating history.

# Краткая функция-обёртка
same_report = guess("Khoor, zruog!", languages=["en"])
assert same_report.best is not None
```

Каждый объект `Guess` содержит поля `cipher`, `cipher_name`, `params`, `language`, `text`, `score`,
`confidence` и `level` (`high`, `medium`, `low`). Параметры `best.params` можно сразу передать
конструктору шифра:

```python
from easy_py_crypt import Vigenere

ciphertext = "..."
best = CipherGuesser(languages=["en"], ciphers=["vigenere"]).guess(ciphertext).best
assert best is not None
plaintext = Vigenere(key=best.params["key"], language=best.language).decrypt(ciphertext)
```

### Работа с текстовыми файлами

Шифры умеют преобразовывать файлы напрямую. Исходный файл только читается, результат записывается
в отдельную копию; переводы строк (`\n`, `\r\n`) сохраняются, файл должен быть в UTF-8.

```python
from easy_py_crypt import Caesar

cipher = Caesar(shift=7, language="en")

# notes.txt -> notes.encrypted.txt (копия рядом с исходником создаётся автоматически)
encrypted_path = cipher.encrypt_file("notes.txt")

# notes.encrypted.txt -> notes.encrypted.decrypted.txt
decrypted_path = cipher.decrypt_file(encrypted_path)

# Можно указать своё имя, но не исходный файл:
# cipher.encrypt_file("notes.txt", "notes.txt") вызовет SameFileError
# Для перезаписи существующего файла нужно явно указать overwrite=True:
cipher.encrypt_file("notes.txt", "copy.txt", overwrite=True)
```

Те же вспомогательные функции доступны напрямую: `read_text_file`, `write_text_file`,
`suggest_copy_path` и `transform_file`.

---

## Командная строка (`epc`)

```text
epc ciphers [--json]                       Список шифров, параметров и поддержки анализа
epc languages [--json]                     Список поддерживаемых языков и алфавитов
epc encrypt CIPHER [TEXT] [options]        Шифрование текста из аргумента, stdin или --input
epc decrypt CIPHER [TEXT] [options]        Расшифровка текста из аргумента, stdin или --input
epc crack [TEXT] [options]                 Определение шифра или перебор ключей одного шифра
epc tui [--ui-lang {auto,en,ru}]           Интерактивный двуязычный терминальный интерфейс
```

### Примеры

```bash
# Что доступно
epc ciphers
epc languages
epc ciphers --json

# Текст аргументом
epc encrypt caesar "Meet me at noon!" --shift 7
epc decrypt caesar "Tlla tl ha uvvu!" --shift 7

# Русский текст
epc encrypt vigenere "Привет, мир!" --key ТАЙНА --language ru
epc decrypt vigenere "Вртпее, мтю!" --key ТАЙНА --language ru --json

# Ввод из конвейера
printf 'Khoor, zruog!' | epc decrypt caesar --shift 3

# Файлы: чтение --input, запись копии --output; исходник не перезаписывается
epc encrypt caesar --input notes.txt --output notes.encrypted.txt --shift 7
epc decrypt caesar --input notes.encrypted.txt            # вывод в stdout
epc encrypt caesar --input notes.txt --output notes.txt   # отказ: это исходный файл
epc encrypt caesar --input notes.txt --output out.txt --force   # заменить только существующую копию

# Взлом одного шифра (таблица + лучший расшифрованный текст) или автоопределение
epc crack --cipher caesar "Tlla tl ha uvvu!" --language en --limit 3
epc crack "Wkh vflhqfh ri fubswrjudskb kdv d orqj dqg idvflqdwlqj klvwrub." --language en --limit 5
epc crack --json --limit 3 "Wkh vflhqfh ri fubswrjudskb kdv d orqj dqg idvflqdwlqj klvwrub."

# Запуск TUI
epc tui
epc tui --ui-lang ru
```

`--language` принимает `auto` (по умолчанию; язык определяется по тексту), `en` или `ru`.
Параметры шифров генерируются динамически из реестра: подробности смотрите в
`epc encrypt caesar --help`, `epc encrypt vigenere --help` и т. д.

Пример JSON-вывода:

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

Если `TEXT` не указан и нет `--input`, команда читает текст UTF-8 из стандартного ввода. Если
текста нет (интерактивный терминал без аргумента), выводится ошибка использования. Ошибки
печатаются в stderr в виде `Error: ...`, код возврата — 1; с `--json` ошибка выводится в stdout как
`{"error": {"type": "...", "message": "..."}}`.

---

## Двуязычный терминальный интерфейс

```bash
epc tui                # язык интерфейса выбирается по локали (en или ru)
epc tui --ui-lang ru   # принудительно русский
epc tui --ui-lang en   # принудительно английский
```

Интерфейс можно **переключать между русским и английским на лету** кнопкой языка в правом верхнем
углу: введённый текст, выбранный шифр, параметры и результаты анализа сохраняются.

- **Вкладка «Шифрование / Расшифровка»** — выбор операции, шифра, языка (`Авто (определить)`,
  `English`, `Русский`) и параметров. Для шифра замены есть кнопка **«Сгенерировать ключ»**.
- **Вкладка «Анализ шифра»** — запуск определения по всем шифрам или по одному выбранному,
  таблица гипотез по убыванию правдоподобия и предпросмотр расшифровки при выборе строки.
- **«Открыть файл…»** — выбор текстового файла UTF-8 (только чтение, переводы строк сохраняются).
  Путь к исходному файлу показывается в заголовке поля ввода.
- **«Сохранить копию…»** — сохранение результата в новый файл с предложенным именем копии.
  Исходный файл всегда запрещён как путь назначения, а для замены существующего файла нужно явно
  установить флажок.
- **Компактная раскладка** — адаптируется к небольшим терминалам (до 80×24): сводка и подсказки
  сворачиваются, чтобы все элементы управления оставались доступны.

### Горячие клавиши

| Клавиша | Действие |
| --- | --- |
| `F1` | Справка и горячие клавиши |
| `F5` | Запустить текущую вкладку (шифрование/расшифровка или анализ) |
| `Ctrl+L` | Открыть текстовый файл |
| `Ctrl+S` | Сохранить результат как копию |
| `Ctrl+Q` | Выход |
| `Tab` / `Shift+Tab` | Переход между полями |
| `Esc` | Закрыть диалог |

---

## Поддерживаемые шифры

Все шифры сохраняют регистр букв, а знаки препинания, цифры, пробелы и символы вне алфавита
оставляют без изменений.

| Код | Название | Параметры (по умолчанию) | Автовзлом |
| --- | --- | --- | --- |
| `caesar` | Шифр Цезаря | `shift` (3), 1–32 | да — все сдвиги |
| `atbash` | Шифр Атбаш | нет | да — детерминированно |
| `affine` | Аффинный шифр | `a` (5), `b` (8) | да — все допустимые ключи `(a, b)` |
| `vigenere` | Шифр Виженера | `key` (обязателен) | да — длина ключа и его буквы |
| `rail_fence` | Rail Fence («зигзаг») | `rails` (3), 2–16 | да — перебор числа рядов |
| `substitution` | Моноалфавитная замена | `key` (обязательна перестановка алфавита) | да — восхождение по рельефу с рестартами |

Для генерации случайного ключа замены используйте `Substitution.generate_key(language, seed=None)`;
в тестах и воспроизводимых примерах можно передать `seed`.

### Как работают определение и оценка

- Для каждого языка хранится статистический профиль (униграммы, биграммы, триграммы, частые слова)
  и опорные оценки для естественного и случайного текста.
- Расшифровки оцениваются в **битах на букву** по интерполированной триграммной модели и доле
  покрытия частых слов. Из оценки кандидата вычитается `key_bits / letter_count`, чтобы при
  близком качестве текста предпочитать более простой ключ.
- В режиме определения учитывается гипотеза **«Открытый текст (без шифра)»**. Результаты,
  дающие одинаковую последовательность букв (например, сдвиг Цезаря 0 и исходный текст),
  объединяются.
- **Уверенность** сочетает отрыв от конкурирующих гипотез и «похожесть на язык»; уровень —
  `high`, `medium` или `low`. Это эвристика, а не откалиброванная вероятность.
- Для Виженера перебираются длины ключа до 16, каждая буква ключа подбирается по униграммам, а
  затем весь ключ уточняется покоординатным подъёмом по языковой оценке. Для замены используется
  детерминированное восхождение по перестановкам букв с несколькими рестартами.
- **Ограничения**: очень короткие тексты (несколько букв) надёжно не определяются; для
  смешанного русского и английского текста нужно явно указать язык; для шифров вне списка
  уверенность будет низкой.

---

## Поддерживаемые языки

| Код | Язык | Родное название | Букв | Примечание |
| --- | --- | --- | --- | --- |
| `en` | Английский | English | 26 | `a`–`z` |
| `ru` | Русский | Русский | 33 | `а`–`я`, включая `ё` |

Профили языков лежат в `src/easy_py_crypt/languages/data/` в виде JSON и загружаются
автоматически. Встроенные профили — производные статистические данные из статей Википедии
(снимок от 2026-12-31), распространяемые по лицензии **CC BY-SA 4.0**; см.
[«Лицензия и атрибуция данных»](#лицензия-и-атрибуция-данных).

### Добавление языка

Создайте JSON-профиль (или `LanguageProfile` из словаря) и зарегистрируйте его:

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

Обязательные поля: `code`, `name`, `native_name`, `alphabet`, `unigrams`. Необязательные:
`bigrams`, `trigrams`, `words`, `source`, `license`, `reference_score`, `random_score`. Если
опорные оценки не заданы, они вычисляются по профилю. `LanguageProfile.from_file(path)` загружает
профиль из JSON-файла.

### Добавление шифра

Наследуйте замороженный датакласс `Cipher`, опишите параметры через `param(...)`, реализуйте
`_encrypt` / `_decrypt` и при необходимости `_propose` для автоматического взлома. После
регистрации шифр автоматически появляется в реестре, CLI и TUI:

```python
from dataclasses import dataclass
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

Шифры без параметров оставляют `analyzable = False`; если реализовать классовый метод
`_propose`, возвращающий кандидатов `Proposal(params=..., text=..., key_bits=...)`, можно указать
`analyzable = True` и подключить шифр к автовзлому и определению.

---

## Гарантии безопасности файлов

Библиотека, CLI и TUI используют одни и те же правила:

1. Входные файлы должны быть корректным UTF-8; переводы строк (`\n`, `\r\n` или смешанные)
   сохраняются без изменений.
2. Результат всегда записывается в копию. Автоматические имена: `name.encrypted.ext`,
   `name.decrypted.ext`, затем `name.encrypted-2.ext` и далее, если такие копии уже существуют.
3. Преобразование файла «самого в себя» всегда запрещено — в том числе через символические и
   жёсткие ссылки или пути с `..`, и даже в CLI с `--force`.
4. Существующий файл назначения не перезаписывается без явного разрешения: `overwrite=True` в
   Python, `--force` в CLI или флажок в диалоге сохранения TUI.

---

## Разработка

```bash
uv sync --all-groups

uv run ruff check src tests scripts   # линтер
uv run ruff format --check src tests scripts
uv run mypy src                       # статическая проверка типов
uv run pytest                         # тесты
uv run pytest --cov=easy_py_crypt --cov-report=term-missing
uv run python scripts/benchmark.py    # полный бенчмарк/контроль качества (~1 мин)
uv run python scripts/benchmark.py --quick   # без медленного бенчмарка определения
```

Тесты покрывают шифры, языковые профили, оценку текста, взлом, автоматическое определение,
безопасность файлов, имущественные тесты обратимых преобразований (Hypothesis), CLI и TUI на
Textual (через `run_test`). Бенчмарк проверяет 100% обратимость и точность top-1 для взлома
отдельных шифров и автоматического определения на английских и русских корпусных примерах.

### Языковые данные и тестовые корпуса

- `scripts/build_language_data.py` пересобирает встроенные профили из кэшированных статей
  Википедии в `.corpus/` (или скачивает их с `--refresh`). В репозиторий коммитятся только
  сгенерированные JSON-профили.
- `tests/data/corpus_en.txt` и `tests/data/corpus_ru.txt` — фрагменты статей Википедии для
  детерминированных тестов и бенчмарка (CC BY-SA 4.0). Источники и атрибуция описаны в
  [tests/data/README.md](tests/data/README.md).

### Структура проекта

```text
src/easy_py_crypt/
  analysis/        оценка, движок ранжирования, CipherGuesser, модели результатов
  ciphers/         базовый класс, реестр и шесть встроенных шифров
  languages/       LanguageProfile, реестр, встроенные JSON-профили
  tui/             приложение Textual, модальные окна, каталог RU/EN, стили
  cli.py           командный интерфейс epc
  files.py         безопасные файловые функции с сохранением переводов строк
  errors.py        публичная иерархия исключений
tests/             тесты pytest, property-тесты Hypothesis, корпуса
scripts/           сборка языковых данных и бенчмарк/контроль качества
```

---

## Документация

- [README (English)](README.md)
- [CHANGELOG.md](CHANGELOG.md)
- [CONTRIBUTING.md](CONTRIBUTING.md)
- [SECURITY.md](SECURITY.md)
- [tests/data/README.md](tests/data/README.md)

---

## Лицензия и атрибуция данных

Исходный код и документация распространяются по лицензии [MIT](LICENSE).

Встроенные языковые профили (`src/easy_py_crypt/languages/data/*.json`) являются производными
статистическими данными из статей Википедии (снимок от 2026-12-31) и предоставляются по лицензии
**CC BY-SA 4.0** (https://creativecommons.org/licenses/by-sa/4.0/). Тестовые корпуса в
`tests/data/` — фрагменты статей Википедии под той же лицензией; подробности в
[tests/data/README.md](tests/data/README.md). Эти лицензии относятся к производным данным и
тестовым фрагментам, но не к исходному коду под MIT.
