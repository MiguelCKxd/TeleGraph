"""Local colour ramps shared by the three phone UIs. No Telegram profile palettes."""
import re
from .presentation import DEFAULTS

_HEX = re.compile(r'#[0-9a-fA-F]{6}')
LEGACY = {'s:' + role + '_color': role + '_end_color' for role in ('accent', 'bubble_in', 'bubble_out')}
CONTACT = {'c:contact_' + key for key in ('background', 'text', 'accent', 'border_color')}
FIELDS = {'p:' + key for key in DEFAULTS if key.endswith('_color')} | set(LEGACY) | {
    's:text_color', 's:background_color',
    'e:text_underline_color', 'e:text_shadow_color', 'e:text_border_color',
    'e:button_border_color', 'e:menu_border_color', 'e:button_shadow_color', 'e:menu_shadow_color',
}


def motion_exceptions(value, allowed=None):
    """Only store the roles whose animation differs from the general switch."""
    if not isinstance(value, str) or len(value) > 4096:
        return ''
    fields = FIELDS | CONTACT if allowed is None else allowed
    return ','.join(sorted(fields.intersection(value.split(','))))


def checked(colors, minimum=0):
    return (isinstance(colors, list) and minimum <= len(colors) <= 4 and
            all(isinstance(color, str) and _HEX.fullmatch(color) for color in colors))


def validated(stored, allowed=FIELDS):
    if not isinstance(stored, dict):
        return {}
    return {key: [color.lower() for color in colors] for key, colors in stored.items()
            if key in allowed and checked(colors, 2)}


def edit(look, patch, *, contacts=False):
    """Update just the requested roles. Keep scalar fields usable by solid-only clients."""
    allowed = CONTACT if contacts else FIELDS
    if not isinstance(patch, dict) or patch.keys() - allowed or not all(checked(v) for v in patch.values()):
        raise ValueError('Invalid gradient.')
    stops = dict(look.get('color_stops') or {})
    prefs = {}
    for key, colors in patch.items():
        name = key[2:]
        dest = look['presentation'] if key.startswith('p:') else look['effects'] if key.startswith('e:') else prefs
        dest[name] = colors[0].lower() if colors else ''
        if key in LEGACY:
            prefs[LEGACY[key]] = colors[-1].lower() if len(colors) >= 2 else ''
        if len(colors) >= 2:
            stops[key] = [color.lower() for color in colors]
        else:
            stops.pop(key, None)
            presentation = look.get('presentation') or {}
            if 'color_motion_exceptions' in presentation:
                presentation['color_motion_exceptions'] = motion_exceptions(
                    presentation['color_motion_exceptions'], (FIELDS | CONTACT) - {key})
    look['color_stops'] = stops
    return prefs


def reconcile(look, prefs):
    """Old pickers still edit the two endpoints. Never revive a cleared colour."""
    stops = validated(look.get('color_stops'), FIELDS | CONTACT)
    for key, colors in list(stops.items()):
        source = look['presentation'] if key.startswith('p:') else look['effects'] if key.startswith('e:') else prefs
        first = source.get(key[2:])
        last = source.get(LEGACY[key]) if key in LEGACY else colors[-1]
        if not checked([first, last]):
            del stops[key]
            ui = look.get('presentation')
            if isinstance(ui, dict) and 'color_motion_exceptions' in ui:
                ui['color_motion_exceptions'] = motion_exceptions(ui['color_motion_exceptions'], (FIELDS | CONTACT) - {key})
        else:
            colors[0], colors[-1] = first.lower(), last.lower()
    look['color_stops'] = stops


def with_stops(paints, stored):
    """Old watch/TV clients can still decode start, end and ink."""
    for role, paint in paints.items():
        colors = stored.get('s:' + role + '_color')
        if not checked(colors, 3):
            continue
        # The two scalar settings remain authoritative for old clients.
        ramp = [paint['start'], *colors[1:-1], paint['end']]
        def brightness(color):
            def linear(channel):
                x = int(channel, 16) / 255
                return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
            return sum(linear(color[i:i + 2]) * weight for i, weight in ((1, .2126), (3, .7152), (5, .0722)))
        levels = [brightness(stop) for stop in ramp]
        paint.update(colors=ramp, ink='#ffffff' if 1.05 / (max(levels) + .05) > (min(levels) + .05) / .05 else '#000000')
    return paints
