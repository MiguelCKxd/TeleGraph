"""Mobile language packs and localized, offline language pickers."""
from functools import lru_cache
import json
from pathlib import Path


# Keep the codes used by preferences, the phone and Watch in sync. The names
# here remain recognizable if someone accidentally changes the interface.
PACKS = {
    'af': 'Afrikaans', 'az': 'Azərbaycanca', 'bg': 'Български', 'bs': 'Bosanski',
    'cbk': 'Chavacano', 'cs': 'Čeština', 'cy': 'Cymraeg', 'da': 'Dansk',
    'eo': 'Esperanto', 'et': 'Eesti', 'fa': 'فارسی', 'ga': 'Gaeilge',
    'gu': 'ગુજરાતી', 'hr': 'Hrvatski', 'hu': 'Magyar', 'id': 'Bahasa Indonesia',
    'is': 'Íslenska', 'kk': 'Қазақша', 'kn': 'ಕನ್ನಡ', 'lt': 'Lietuvių',
    'lv': 'Latviešu', 'mk': 'Македонски', 'ml': 'മലയാളം', 'mn': 'Монгол',
    'mr': 'मराठी', 'ms': 'Bahasa Melayu', 'mt': 'Malti', 'ne': 'नेपाली',
    'nn': 'Norsk nynorsk', 'pa': 'ਪੰਜਾਬੀ', 'pa-Arab': 'پنجابی (شاہ مکھی)', 'ps': 'پښتو',
    'sd': 'سنڌي', 'si': 'සිංහල', 'sk': 'Slovenčina', 'sl': 'Slovenščina',
    'sq': 'Shqip', 'sr': 'Српски', 'sw': 'Kiswahili', 'ta': 'தமிழ்',
    'te': 'తెలుగు', 'tr': 'Türkçe', 'uz': 'Oʻzbekcha', 'zh-Hant': '繁體中文',
}


def install(i18n, catalogues):
    # Register after the mobile overlays so that the optional JSON packs stay
    # lazy. The core shares a bounded cache between all its Catalogue objects.
    from tg_ascii.translations_extended import Catalogue
    directory = Path(__file__).with_name('locales')
    for code, name in PACKS.items():
        catalogues[code] = Catalogue(directory / (code + '.json'))
        i18n.LANGUAGES[code] = name
    # Moldova has its own preference and date locale, with the Romanian texts.
    i18n.LANGUAGES['ro-MD'] = 'Română (Republica Moldova)'
    catalogues['ro-MD'] = catalogues['ro']
    i18n.RTL_LANGUAGES = i18n.RTL_LANGUAGES.union(('fa', 'pa-Arab', 'ps', 'sd'))
    i18n.LANGUAGES.pop('de', None)


@lru_cache(maxsize=1)
def _names(language):
    # ICU collation and display names are generated at build time, without
    # requiring an ICU binding or mutating the process locale on the phone.
    data = json.loads(Path(__file__).with_name('language_names.json').read_bytes())
    return data.get(language, data['en'])


def choices():
    from tg_ascii.i18n import LANGUAGES, get_language
    names = _names(get_language())
    rows = []
    for code, local in names.items():
        native = LANGUAGES.get(code)
        if not native:
            continue
        label = native if native.casefold() == local.casefold() else f'{local} · {native}'
        rows.append([code, label])
    return rows


def device_language(locale, languages):
    """Match platform BCP 47 tags without losing the script or region."""
    parts = (locale or '').split('.')[0].replace('_', '-').lower().split('-')
    base = parts[0]
    if not base or base == 'de':
        return None
    tags = {key.lower(): key for key in languages}
    if '-'.join(parts) in tags:
        return tags['-'.join(parts)]
    if base == 'es' and len(parts) > 1 and 'es' not in parts[1:]:
        return tags.get('es-419', tags.get('es'))
    if base == 'zh':
        traditional = 'hant' in parts or ('hans' not in parts and bool({'hk', 'mo', 'tw'}.intersection(parts)))
        return tags.get('zh-hant' if traditional else 'zh-hans')
    if base == 'pa' and ('arab' in parts or ('pk' in parts and 'guru' not in parts)):
        return tags.get('pa-arab')
    if base == 'ro' and 'md' in parts:
        return tags.get('ro-md')
    if base == 'ca' and 'valencia' in parts:
        return tags.get('ca-valencia')
    alias = {'in': 'id', 'iw': 'he', 'mo': 'ro-md', 'no': 'nb', 'oc': 'oc-aran', 'tl': 'fil'}
    return tags.get(alias.get(base, base))
