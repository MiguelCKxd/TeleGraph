"""Generate the Apple Watch text table (watch/watch_strings.json) from the app's catalogues.

The watch writes each text as ``L("es", "en")``; this table gives the other languages, keyed by the
English side, so the watch follows the same catalogues as the phone. Run it after changing a watch
text or a translation (a test checks that the table is up to date)."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'watch' / 'TGASCIIWatch'
TABLE = ROOT / 'watch' / 'watch_strings.json'
CALL = re.compile(r'\bL\("((?:[^"\\]|\\.)*)",\s*"((?:[^"\\]|\\.)*)"')


def watch_texts():
    """The English side of every ``L(es, en)`` in the watch sources, in order."""
    texts = {}
    for path in sorted(SOURCE.glob('*.swift')):
        for _, english in CALL.findall(path.read_text('utf-8')):
            if '\\(' in english:
                raise ValueError(f'{path.name}: use L(es, en, count:) instead of interpolation: {english}')
            texts.setdefault(english.replace('\\"', '"'), None)
    return list(texts)


def table_text():
    sys.path.insert(0, str(ROOT / 'src'))
    from tg_ascii import i18n
    from tg_ascii.translations import CATALOGUES
    from tg_ascii_mobile import strings
    strings.install()
    previous = i18n.get_language()
    table = {}
    try:
        for code in i18n.LANGUAGES:
            if code == 'en' or code == 'es' or code.startswith('es-'):
                continue  # The watch writes Spanish and English in place.
            i18n.set_language(code)
            row = {text: i18n.tr(text) for text in watch_texts()}
            # Keep intentional matches (e.g. "Video") distinct from a missing translation.
            table[code] = {text: value for text, value in row.items()
                           if value != text or CATALOGUES[code].get(i18n.TRANSLATIONS.get(text, text)) == value}
    finally:
        i18n.set_language(previous)
    return json.dumps(table, ensure_ascii=False, indent=0, sort_keys=True) + '\n'


def swift_source(text):
    """WatchStrings.swift for the watch target (written at build time by add_watch_target.py)."""
    if '"""#' in text:
        raise ValueError('The table cannot be embedded in a raw Swift string')
    return ('import Foundation\n\n'
            '/// Generated from watch/watch_strings.json: the watch texts in every app language but Spanish and\n'
            '/// English, keyed by the English text. Decoded once, on first use.\n'
            'enum WatchStrings {\n'
            '    static let table: [String: [String: String]] = {\n'
            '        let data = Data(json.utf8)\n'
            '        return (try? JSONSerialization.jsonObject(with: data)) as? [String: [String: String]] ?? [:]\n'
            '    }()\n\n'
            '    private static let json = #"""\n' + text + '"""#\n'
            '}\n')


if __name__ == '__main__':
    data = table_text()
    if not TABLE.exists() or TABLE.read_text('utf-8') != data:
        TABLE.write_text(data, encoding='utf-8')
