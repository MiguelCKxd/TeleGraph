"""4.0 phase 5: texts the parity review found missing in every interface (web and native)."""
from collections import ChainMap


# Stories: «1 new» beside «{count} new», as «1 story» goes beside «{count} stories».
ONE_NEW = {
    'en': '1 new', 'es': '1 nueva', 'ca': '1 nova', 'ca-valencia': '1 nova', 'ru': 'Новая: 1', 'pl': 'Nowa: 1',
    'uk': 'Нова: 1', 'zh-Hans': '1 条新动态', 'ko': '새 스토리 1개', 'ja': '新着1件', 'it': '1 nuova', 'pt': '1 nova',
    'el': '1 νέα', 'eu': '1 berri', 'gl': '1 nova', 'oc-aran': '1 naua', 'an': '1 nueva', 'de': '1 neu',
    'fr': '1 nouvelle', 'ar': 'جديدة: 1', 'nl': '1 nieuw', 'fi': '1 uusi', 'be': 'Новая: 1', 'ro': '1 nouă',
    'sv': '1 ny', 'nb': '1 ny', 'hi': '1 नई', 'th': 'ใหม่ 1', 'bn': '১টি নতুন', 'fil': '1 bago', 'ur': '1 نئی',
    'vi': '1 mới', 'he': '1 חדש',
}
for dialect in ('es-x-chileno', 'es-x-andaluz'):
    ONE_NEW[dialect] = ONE_NEW['es']


def install(catalogues):
    for language, text in ONE_NEW.items():
        if language != 'en' and language in catalogues:
            catalogues[language] = ChainMap({'1 new': text}, catalogues[language])
