"""Bilingual (English / Russian) interface strings for the TUI."""

from __future__ import annotations

import locale
import os

DEFAULT_LANGUAGE = "en"
UI_LANGUAGES = ("en", "ru")

EN: dict[str, str] = {
    "brand": "easy-py-crypt",
    "tagline": "classical ciphers & cryptanalysis",
    "lang_toggle": "Русский",
    "lang_toggle_tooltip": "Switch the interface language to Russian",
    "help": "Help",
    "help_tooltip": "Help and keyboard shortcuts (F1)",
    "input.title": "Input text",
    "input.no_source": "No file loaded",
    "input.source": "Source: {name}",
    "input.load": "Load file…",
    "input.clear": "Clear",
    "input.placeholder": "Type or paste text here, or load a UTF-8 text file…",
    "tab.cipher": "Encrypt / Decrypt",
    "tab.analyze": "Cipher analysis",
    "field.operation": "Operation",
    "field.cipher": "Cipher",
    "field.language": "Language",
    "field.key": "Key",
    "dir.encrypt": "Encrypt",
    "dir.decrypt": "Decrypt",
    "lang.auto": "Auto-detect",
    "button.encrypt": "Encrypt",
    "button.decrypt": "Decrypt",
    "button.analyze": "Analyze",
    "button.generate_key": "Generate key",
    "button.save_copy": "Save as copy…",
    "result.title": "Result",
    "result.placeholder": "The result will appear here.",
    "analysis.cipher_filter": "Ciphers",
    "analysis.all_ciphers": "All supported ciphers",
    "analysis.hint": (
        "Analyses the text in the Input box above. Results are ranked by "
        "language-likeness; key complexity is taken into account. Select a row "
        "to preview its decryption."
    ),
    "col.rank": "#",
    "col.cipher": "Cipher",
    "col.key": "Key",
    "col.language": "Lang",
    "col.score": "Score",
    "col.confidence": "Confidence",
    "preview.title": "Decrypted preview",
    "preview.placeholder": "Run the analysis and select a row to preview the decrypted text.",
    "plaintext.name": "Plaintext (no cipher)",
    "level.high": "High",
    "level.medium": "Medium",
    "level.low": "Low",
    "status.hints": ("F1 Help   Ctrl+L Load file   F5 Run   Ctrl+S Save copy   Ctrl+Q Quit"),
    "notify.saved": "Saved copy to {path}",
    "notify.file_loaded": "Loaded {name} ({chars} characters).",
    "notify.encrypted": "Text encrypted. Review the result and save it as a copy.",
    "notify.decrypted": "Text decrypted. Review the result and save it as a copy.",
    "notify.analysis_done": "Analysis complete: {count} hypotheses.",
    "notify.key_generated": "Generated a key for {language}. You can edit it.",
    "error.prefix": "Error: {message}",
    "error.empty_input": "Enter, paste, or load some text first.",
    "error.no_result": "Run an encrypt or decrypt operation first — there is no result to save.",
    "error.path_required": "Enter a file path.",
    "error.int_param": "{label} must be a whole number.",
    "error.range_param": "{label} must be between {minimum} and {maximum}.",
    "error.required_param": "{label} is required.",
    "error.source_same": (
        "The destination must differ from the source file. The source file is never overwritten."
    ),
    "error.source_same_short": "Destination is the same as the source file.",
    "error.exists": (
        "That file already exists. Choose another name or tick the box to allow replacement."
    ),
    "modal.cancel": "Cancel",
    "modal.close": "Close",
    "modal.load.title": "Load text file",
    "modal.load.hint": (
        "Enter the path of a UTF-8 text file. Line endings are preserved and "
        "the file is only read, never modified."
    ),
    "modal.load.path": "File path",
    "modal.load.placeholder": "/path/to/notes.txt",
    "modal.load.confirm": "Load",
    "modal.save.title": "Save result as a copy",
    "modal.save.hint": (
        "The result is written to a separate file. The loaded source file is never overwritten."
    ),
    "modal.save.path": "Destination path",
    "modal.save.overwrite": "Allow replacing an existing destination file",
    "modal.save.confirm": "Save copy",
    "help.title": "Help & shortcuts",
    "help.body": (
        "WORKFLOW\n"
        "1. Type or paste text, or load a UTF-8 file. The source file is only read.\n"
        "2. On the Encrypt / Decrypt tab choose the cipher, language, and parameters, "
        "then run it.\n"
        "3. Save the result as a copy. If the destination exists, you must explicitly "
        "allow replacement — the source file is always protected.\n"
        "4. On the Cipher analysis tab, run automatic detection for one cipher or all "
        "ciphers and preview each ranked hypothesis.\n\n"
        "SHORTCUTS\n"
        "F1 — Help    Ctrl+L — Load file    F5 — Run    Ctrl+S — Save copy\n"
        "Ctrl+Q — Quit    Tab / Shift+Tab — Move focus    Esc — Close dialog\n\n"
        "NOTE\n"
        "Classical ciphers are for education, history, and puzzles — they are not "
        "secure for protecting real secrets. Use modern authenticated encryption "
        "for real data."
    ),
    "cipher.caesar.name": "Caesar cipher",
    "cipher.caesar.summary": (
        "Shifts every letter forward by a fixed number of positions in the alphabet."
    ),
    "cipher.atbash.name": "Atbash cipher",
    "cipher.atbash.summary": "Replaces each letter with its mirror image in the alphabet.",
    "cipher.affine.name": "Affine cipher",
    "cipher.affine.summary": (
        "Maps each letter x to (a·x + b) mod N, where a is coprime to the alphabet size N."
    ),
    "cipher.vigenere.name": "Vigenère cipher",
    "cipher.vigenere.summary": (
        "Repeats a keyword and shifts every letter by the alphabet index of the next key letter."
    ),
    "cipher.rail_fence.name": "Rail Fence cipher",
    "cipher.rail_fence.summary": (
        "Writes letters in a zigzag across several rails and reads them row by row."
    ),
    "cipher.substitution.name": "Monoalphabetic substitution",
    "cipher.substitution.summary": (
        "Replaces every letter with a fixed, secret permutation of the alphabet."
    ),
    "param.caesar.shift.label": "Shift",
    "param.caesar.shift.help": "Number of alphabet positions each letter moves forward.",
    "param.affine.a.label": "Multiplier (a)",
    "param.affine.a.help": (
        "Must be coprime to the alphabet size (26 for English, 33 for Russian)."
    ),
    "param.affine.b.label": "Shift (b)",
    "param.affine.b.help": "Added after multiplication; reduced modulo the alphabet size.",
    "param.vigenere.key.label": "Keyword",
    "param.vigenere.key.help": (
        "A non-empty keyword made only of letters of the selected alphabet."
    ),
    "param.rail_fence.rails.label": "Rails",
    "param.rail_fence.rails.help": "Number of zigzag rows (at least 2).",
    "param.substitution.key.label": "Key (full alphabet permutation)",
    "param.substitution.key.help": (
        "Full permutation of the alphabet (26 letters for English, 33 for Russian)."
    ),
}

RU: dict[str, str] = {
    "brand": "easy-py-crypt",
    "tagline": "классические шифры и криптоанализ",
    "lang_toggle": "English",
    "lang_toggle_tooltip": "Переключить язык интерфейса на английский",
    "help": "Справка",
    "help_tooltip": "Справка и горячие клавиши (F1)",
    "input.title": "Исходный текст",
    "input.no_source": "Файл не загружен",
    "input.source": "Источник: {name}",
    "input.load": "Открыть файл…",
    "input.clear": "Очистить",
    "input.placeholder": "Введите или вставьте текст сюда либо откройте текстовый файл UTF-8…",
    "tab.cipher": "Шифрование / Расшифровка",
    "tab.analyze": "Анализ шифра",
    "field.operation": "Операция",
    "field.cipher": "Шифр",
    "field.language": "Язык",
    "field.key": "Ключ",
    "dir.encrypt": "Зашифровать",
    "dir.decrypt": "Расшифровать",
    "lang.auto": "Авто (определить)",
    "button.encrypt": "Зашифровать",
    "button.decrypt": "Расшифровать",
    "button.analyze": "Анализировать",
    "button.generate_key": "Сгенерировать ключ",
    "button.save_copy": "Сохранить копию…",
    "result.title": "Результат",
    "result.placeholder": "Здесь появится результат.",
    "analysis.cipher_filter": "Шифры",
    "analysis.all_ciphers": "Все поддерживаемые шифры",
    "analysis.hint": (
        "Анализируется текст из поля «Исходный текст» выше. Гипотезы упорядочены "
        "по правдоподобию языка с учётом сложности ключа. Выберите строку, чтобы "
        "увидеть расшифровку."
    ),
    "col.rank": "№",
    "col.cipher": "Шифр",
    "col.key": "Ключ",
    "col.language": "Яз.",
    "col.score": "Оценка",
    "col.confidence": "Уверенность",
    "preview.title": "Расшифрованный текст",
    "preview.placeholder": "Запустите анализ и выберите строку, чтобы увидеть расшифровку.",
    "plaintext.name": "Открытый текст (без шифра)",
    "level.high": "Высокая",
    "level.medium": "Средняя",
    "level.low": "Низкая",
    "status.hints": (
        "F1 Справка   Ctrl+L Открыть файл   F5 Запустить   Ctrl+S Сохранить копию   Ctrl+Q Выход"
    ),
    "notify.saved": "Копия сохранена: {path}",
    "notify.file_loaded": "Файл {name} загружен (символов: {chars}).",
    "notify.encrypted": "Текст зашифрован. Проверьте результат и сохраните его как копию.",
    "notify.decrypted": "Текст расшифрован. Проверьте результат и сохраните его как копию.",
    "notify.analysis_done": "Анализ завершён: гипотез — {count}.",
    "notify.key_generated": "Сгенерирован ключ для языка {language}. Его можно изменить.",
    "error.prefix": "Ошибка: {message}",
    "error.empty_input": "Сначала введите, вставьте или загрузите текст.",
    "error.no_result": (
        "Сначала выполните шифрование или расшифровку — пока нет результата для сохранения."
    ),
    "error.path_required": "Укажите путь к файлу.",
    "error.int_param": "{label}: необходимо целое число.",
    "error.range_param": "{label}: допустимое значение от {minimum} до {maximum}.",
    "error.required_param": "{label}: обязательное поле.",
    "error.source_same": (
        "Файл назначения должен отличаться от исходного файла. "
        "Исходный файл никогда не перезаписывается."
    ),
    "error.source_same_short": "Файл назначения совпадает с исходным файлом.",
    "error.exists": (
        "Такой файл уже существует. Выберите другое имя или отметьте замену существующего файла."
    ),
    "modal.cancel": "Отмена",
    "modal.close": "Закрыть",
    "modal.load.title": "Открыть текстовый файл",
    "modal.load.hint": (
        "Укажите путь к текстовому файлу UTF-8. Переводы строк сохраняются; "
        "файл только читается и никогда не изменяется."
    ),
    "modal.load.path": "Путь к файлу",
    "modal.load.placeholder": "/путь/к/заметкам.txt",
    "modal.load.confirm": "Открыть",
    "modal.save.title": "Сохранить результат как копию",
    "modal.save.hint": (
        "Результат записывается в отдельный файл. Загруженный исходный файл "
        "никогда не перезаписывается."
    ),
    "modal.save.path": "Путь назначения",
    "modal.save.overwrite": "Разрешить замену существующего файла назначения",
    "modal.save.confirm": "Сохранить копию",
    "help.title": "Справка и горячие клавиши",
    "help.body": (
        "КАК РАБОТАТЬ\n"
        "1. Введите или вставьте текст либо откройте файл UTF-8. Исходный файл только читается.\n"
        "2. На вкладке «Шифрование / Расшифровка» выберите шифр, язык и параметры и "
        "запустите операцию.\n"
        "3. Сохраните результат как копию. Если файл назначения уже существует, его "
        "замену нужно явно разрешить — исходный файл всегда защищён.\n"
        "4. На вкладке «Анализ шифра» запустите автоматическое определение для одного "
        "или всех шифров и просмотрите гипотезы по порядку.\n\n"
        "ГОРЯЧИЕ КЛАВИШИ\n"
        "F1 — справка    Ctrl+L — открыть файл    F5 — запустить    Ctrl+S — сохранить копию\n"
        "Ctrl+Q — выход    Tab / Shift+Tab — переход по полям    Esc — закрыть окно\n\n"
        "ВАЖНО\n"
        "Классические шифры предназначены для обучения, истории и головоломок — они не "
        "защищают реальные секреты. Для настоящих данных используйте современное "
        "аутентифицированное шифрование."
    ),
    "cipher.caesar.name": "Шифр Цезаря",
    "cipher.caesar.summary": (
        "Сдвигает каждую букву вперёд на фиксированное число позиций в алфавите."
    ),
    "cipher.atbash.name": "Шифр Атбаш",
    "cipher.atbash.summary": "Заменяет каждую букву зеркальной буквой алфавита.",
    "cipher.affine.name": "Аффинный шифр",
    "cipher.affine.summary": (
        "Отображает букву x в (a·x + b) mod N, где a взаимно просто с размером алфавита N."
    ),
    "cipher.vigenere.name": "Шифр Виженера",
    "cipher.vigenere.summary": (
        "Повторяет ключевое слово и сдвигает каждую букву на индекс очередной буквы ключа."
    ),
    "cipher.rail_fence.name": "Шифр Rail Fence (зигзаг)",
    "cipher.rail_fence.summary": (
        "Записывает буквы зигзагом по нескольким рядам и читает их построчно."
    ),
    "cipher.substitution.name": "Моноалфавитная замена",
    "cipher.substitution.summary": (
        "Заменяет каждую букву фиксированной секретной перестановкой алфавита."
    ),
    "param.caesar.shift.label": "Сдвиг",
    "param.caesar.shift.help": "На сколько позиций вперёд сдвигается каждая буква алфавита.",
    "param.affine.a.label": "Множитель (a)",
    "param.affine.a.help": (
        "Должен быть взаимно прост с размером алфавита (26 для английского, 33 для русского)."
    ),
    "param.affine.b.label": "Сдвиг (b)",
    "param.affine.b.help": ("Прибавляется после умножения и берётся по модулю размера алфавита."),
    "param.vigenere.key.label": "Ключевое слово",
    "param.vigenere.key.help": ("Непустое слово, состоящее только из букв выбранного алфавита."),
    "param.rail_fence.rails.label": "Число рядов",
    "param.rail_fence.rails.help": "Количество рядов зигзага (не менее 2).",
    "param.substitution.key.label": "Ключ (перестановка алфавита)",
    "param.substitution.key.help": (
        "Полная перестановка алфавита (26 букв для английского, 33 для русского)."
    ),
}

CATALOGS: dict[str, dict[str, str]] = {"en": EN, "ru": RU}


def detect_ui_language() -> str:
    """Pick ``en`` or ``ru`` from the environment locale (defaults to ``en``)."""
    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(variable)
        if value:
            locale_name = value.lower()
            if locale_name.startswith("ru"):
                return "ru"
            if locale_name.startswith("en"):
                return "en"
    try:
        locale_language, _encoding = locale.getlocale()
    except ValueError:
        locale_language = None
    if locale_language and locale_language.lower().startswith("ru"):
        return "ru"
    return DEFAULT_LANGUAGE


def normalize_ui_language(value: str) -> str:
    """Resolve ``auto``/``en``/``ru`` into a supported interface language."""
    if value == "auto":
        return detect_ui_language()
    if value in CATALOGS:
        return value
    raise ValueError(f"Unsupported interface language: {value!r}")


def translate(ui_lang: str, key: str, **values: object) -> str:
    """Translate ``key`` for ``ui_lang``, falling back to English and then the key."""
    catalog = CATALOGS.get(ui_lang, EN)
    template = catalog.get(key, EN.get(key, key))
    if values:
        return template.format(**values)
    return template
