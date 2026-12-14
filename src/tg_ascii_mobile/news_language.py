"""Local language filtering for feed.translatePosts. Never send text to a detection service."""
from functools import lru_cache


@lru_cache(maxsize=1)
def _detector():
    # Keep profiles out of startup and out of the watch. Detection happens on a worker thread.
    from langdetect.detector_factory import DetectorFactory, PROFILES_DIRECTORY
    factory = DetectorFactory()
    factory.seed = 0
    # Chaquopy extracts package data next to __file__ on first import.
    factory.load_profile(PROFILES_DIRECTORY)
    return factory


def _base(language):
    value = language.replace('_', '-').split('-')[0].lower()
    return {'nb': 'no', 'nn': 'no', 'fil': 'tl'}.get(value, value)


def to_translate(rows, settings):
    from langdetect import LangDetectException
    excluded = {_base(lang) for lang in [settings['translate_to'], *settings['skip_languages']]}
    try:
        factory = _detector()
    except LangDetectException:
        return []
    result = []
    for row in rows:
        if not row.get('text') or row.get('protected') or '••' in row['text']:
            continue
        detector = factory.create()
        detector.append(row['text'][:1500])
        try:
            candidates = detector.get_probabilities()
        except LangDetectException:
            continue
        # Prefer the original when a short or mixed-language message could be in an excluded language.
        if candidates and not any(_base(candidate.lang) in excluded for candidate in candidates):
            result.append(row)
    return result


def batches(rows):
    """Match the count and UTF-16 budget of Telegram's News translation requests."""
    group, length = [], 0
    for row in rows:
        size = len(row['text'].encode('utf-16-le')) // 2
        if size > 32000:
            continue
        if len(group) == 20 or length + size > 32000:
            yield group
            group, length = [], 0
        group.append(row)
        length += size
    if group:
        yield group
