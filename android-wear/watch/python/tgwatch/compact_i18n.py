"""Interface strings for the shared forum modules in the standalone watch zip."""
import os

from tg_ascii.forum_labels import LABELS


def get_language():
    return os.environ.get('TGWATCH_LANGUAGE', 'en')


def tr(value):
    language = get_language()
    return LABELS.get(language, LABELS['en']).get(value, value)
