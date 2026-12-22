"""Local appearance overrides for an account. Never part of Telegram theme settings."""
import re

from tg_ascii.preferences import read_json, write_json

SOURCES = ('auto', 'telegraph', 'telegram')
SCOPES = ('adaptive_incoming_chat', 'adaptive_incoming_theme', 'incoming_source_chat', 'incoming_source_theme')


def official_color(accent, tinted):
    # Telegram-iOS DefaultDarkTintedPresentationTheme and PresentationThemeSettings.
    if not tinted or not isinstance(accent, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', accent):
        return '#1d1d1d'
    import colorsys
    if accent.lower() == '#0088ff':
        accent = '#2ea6ff'
    h, s, b = colorsys.rgb_to_hsv(*(value / 255 for value in bytes.fromhex(accent[1:])))
    rgb = colorsys.hsv_to_rgb(min(1., h * 1.024), s * 0.585, max(0.18, b) * 0.25)
    return '#' + ''.join(f'{int(x * 255 + 0.5):02x}' for x in rgb)


def update_palettes(themes):
    # Enrich cached pre-selector palettes in memory only. Do not fetch the
    # gallery, mutate the theme on Telegram or replace the manual colors.
    for entry in themes.values():
        dark = entry.get('dark') if isinstance(entry, dict) else None
        if not isinstance(dark, dict) or 'incoming_telegram' in dark:
            continue
        base = str(dark.get('incoming') or '').lower()
        tinted = base == '#25354a' or str(dark.get('id', entry.get('id', ''))).endswith(':tinted')
        dark.update(incoming_tinted=tinted,
                    incoming_telegram=official_color(dark.get('accent'), tinted),
                    incoming_custom=bool(dark.get('incoming_colors')) or base not in ('', '#25354a', '#182533'))


def _choice(scope, value):
    if scope.startswith('incoming_source_'):
        return value in SOURCES
    return type(value) is bool


def _valid(scope, key):
    if not isinstance(key, str) or not key or len(key) > 160:
        return False
    if scope.endswith('_chat'):
        return re.fullmatch(r'-?[1-9][0-9]{0,19}', key) is not None
    # Numeric ids, aliases for colour variants, and collectible slugs.
    return key not in ('__proto__', 'constructor', 'prototype') and key.isprintable() and key == key.strip()


def exceptions(folder):
    raw = read_json(folder / 'incoming-bubbles.json', {})
    result = {}
    for scope in SCOPES:
        key = scope + 's'
        entries = raw.get(key) if isinstance(raw, dict) else None
        result[key] = {k: v for k, v in entries.items() if _choice(scope, v) and _valid(scope, k)
                       } if isinstance(entries, dict) else {}
    return result


def apply_changes(folder, current, values):
    """Update just the requested entries, preserving concurrent edits and explicit False."""
    default = values.get('adaptive_incoming', current['adaptive_incoming'])
    source = values.get('incoming_source', current.get('incoming_source', 'auto'))
    if type(default) is not bool or source not in SOURCES:
        raise ValueError('Invalid setting.')
    overrides = {}
    for scope in SCOPES:
        if scope not in values:
            continue
        change = values[scope]
        field = 'source' if scope.startswith('incoming_source_') else 'enabled'
        if not isinstance(change, dict) or not _valid(scope, change.get('target')) or field not in change:
            raise ValueError('Invalid setting.')
        key, enabled = change['target'], change[field]
        if enabled is not None and not _choice(scope, enabled):
            raise ValueError('Invalid setting.')
        if not overrides:
            overrides = exceptions(folder)
        entries = overrides[scope + 's']
        if enabled is None:
            entries.pop(key, None)
        else:
            entries[key] = enabled
    if overrides:
        write_json(folder / 'incoming-bubbles.json', overrides)
        current.update(overrides)
    current['adaptive_incoming'] = default
    current['incoming_source'] = source
