"""4.0: what the native interfaces (SwiftUI on iOS, Compose on Android) need from the core beyond
the API the web interface already uses. No I/O at import.

«Diseños» (Personalization) chooses how the app looks on this device: «Web», the web interface as
in 3.x; «Clásico», the native interface with TeleGraph's own look; or «Moderno», the native
interface with the system's controls. The catalogue, shared by every TeleGraph 4 product, is in
``designs.py``; here the core keeps the choice and tells the app shell."""

import math
import re

from . import designs as catalogue
from .designs import MARKER, WELCOME

# The web interface's palettes (web/app.js PALETTES) and its danger colour (app.css).
PALETTES = {
    'dark': {'bg': '#08100c', 'text': '#8cf5a6', 'line': '#294d34', 'selected': '#1d3928', 'danger': '#ff8f8f'},
    'light': {'bg': '#f4f8f3', 'text': '#14532d', 'line': '#b2c9b7', 'selected': '#d4ebd9', 'danger': '#b42318'},
}
SWIPES = ('none', 'menu', 'read', 'archive', 'pin', 'mute', 'profile', 'folders')
# The sections of Settings (web/app.js SETTINGS_SECTIONS) design_settings can open in the web interface.
SETTINGS_TABS = ('appearance', 'customization', 'chats', 'notifications', 'account', 'premium', 'logos', 'accessibility', 'advanced', 'data')
# 4.0: Personalization options only the native designs («Clásico», «Moderno») can offer, with their
# defaults first: the system's translucent material, vibration, the speed of movements and the
# floating button.
NATIVE_OPTIONS = {
    'material': ('solid', 'translucent'),
    'haptics': (True, False),
    'motion': ('normal', 'fast', 'gentle'),
    'floating_button': (True, False),
    'close_picker': (True, False),
    # 4.0.1: the folders under each chat of the list and Modern's transparent bars. (4.0.1's bottom tabs,
    # «tab_bar», are Appearance's «Navegación» since 4.1: see legacy_navigation.)
    'folder_tags': (False, True),
    'transparent': (False, True),
}


def legacy_navigation(stored):
    """4.1: what Appearance's «Navegación» starts as for an appearance file of 4.0.1, which had its own
    «Pestañas inferiores» (native «tab_bar», on unless turned off): «tabs» or «menu» while that file still
    has it (or has no native options at all, as a new install), None once a save of 4.1 dropped it."""
    native = stored.get('native') if isinstance(stored, dict) else None
    if not isinstance(native, dict):
        return 'tabs'
    if 'tab_bar' not in native:
        return None
    return 'menu' if native['tab_bar'] is False else 'tabs'


def native_options(values):
    """The native options with anything unknown or invalid back at its default."""
    values = values if isinstance(values, dict) else {}
    return {key: values.get(key) if any(values.get(key) is choice or (type(choice) is str and values.get(key) == choice)
                                        for choice in choices) else choices[0]
            for key, choices in NATIVE_OPTIONS.items()}


def blend(a, b, weight):
    """web/app.js blend(), with its Math.round (halves go up), so both interfaces get one colour."""
    a, b = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(math.floor(x * (1 - weight) + y * weight + .5) for x, y in zip(a, b))


def interface_look(values, appearance, theme):
    """What the native lists, bars and sheets take from Personalization beyond the watch's palette,
    worked out as web/app.js applySettings and presentation.js do, so both interfaces look the same:
    separator and selection colours, corners, effects, background, «Composición de la interfaz»
    and the two swipe actions."""
    from .presentation import validated
    palette = dict(PALETTES['light' if theme == 'light' else 'dark'])
    text, background = values.get('text_color') or '', values.get('background_color') or ''
    if text:
        palette['text'] = text
    if background:
        palette['bg'] = background
    if text or background:
        palette['selected'] = blend(palette['bg'], palette['text'], .19)
        palette['line'] = blend(palette['bg'], palette['text'], .30)
    accent = values.get('accent_color') or ''
    if accent:
        palette['selected'] = blend(palette['bg'], accent, .35)

    def colour(key):
        value = values.get(key)
        return value if isinstance(value, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', value) else ''

    def radius(key):
        number = values.get(key)
        return number if type(number) is int and number > 0 else 0

    effects = appearance.get('effects') or {}
    effects = {key: value for key, value in effects.items() if key.startswith(('text_', 'button_', 'menu_'))}
    swipe = lambda key, default: appearance.get(key) if appearance.get(key) in SWIPES else default
    # Raw preferences also contain the desktop defaults, which turn list activity off.
    from .core import mobile_features
    presentation = validated(appearance.get('presentation'))
    # The watch clamps its type to fit a tiny display. Phones and tablets honour
    # every step. Keep the existing default and the 12 → 17 pt/sp reference.
    # Above that reference each step adds one point to the body.
    from tg_ascii.preferences import DEFAULT_FONT_SIZE, FONT_SIZE_RANGE
    size = values.get('font_size')
    if type(size) is not int or not FONT_SIZE_RANGE[0] <= size <= FONT_SIZE_RANGE[1]:
        size = DEFAULT_FONT_SIZE
    return {
        'scale': size / 12 if size <= 12 else (17 + size - 12) / 17,
        'line': palette['line'], 'selected': palette['selected'], 'danger': palette['danger'], 'accent': accent,
        'button_radius': radius('button_radius'), 'menu_radius': radius('menu_radius'),
        'bubble_radius': radius('bubble_radius'),
        # «Color de burbujas recibidas / enviadas» (the web's --bubble-in and --bubble-out), or "".
        'bubble_in': colour('bubble_in_color'), 'bubble_out': colour('bubble_out_color'),
        'uppercase': effects.get('text_uppercase') is True, 'strike': effects.get('text_strike') is True,
        # Every effect of Personalization › Effects (core.effects_json): message text, buttons, panels.
        'effects': effects,
        'background': appearance.get('background') or '', 'dim': appearance.get('dim', 55),
        'swipe_right': swipe('swipe_right', 'read'), 'swipe_left': swipe('swipe_left', 'menu'),
        'presentation': presentation, 'color_stops': appearance.get('color_stops', {}),
        'list_activity': mobile_features(values)['chat_list_activity'],
        'native_dialogs': appearance.get('native_dialogs') is True,
        # The bottom tabs follow Appearance's «Navegación» (one setting for every design).
        'native': {**native_options(appearance.get('native')), 'tab_bar': presentation['navigation'] == 'tabs'},
    }


def qr_matrix(url):
    """The sign-in QR code as rows of dark (True) and light modules, quiet zone included,
    so each interface draws it natively."""
    import qrcode
    code = qrcode.QRCode(border=2)
    code.add_data(url)
    code.make(fit=True)
    return [[bool(cell) for cell in row] for row in code.get_matrix()]


class WindowVisibility:
    """The visible scenes/tasks, observed on the UI thread; only the last one's exit hides the app."""

    def __init__(self, core, resume):
        self.core = core
        self.resume = resume
        self.visible = {'main'}
        self.observed_secondary = False

    def changed(self, source, visible):
        import asyncio
        was_visible = bool(self.visible)
        self.observed_secondary |= source != 'main'
        if visible:
            self.visible.add(source)
        else:
            self.visible.discard(source)
        any_visible = bool(self.visible)
        if self.observed_secondary:
            self.core.host_windows_visible = any_visible
        if any_visible and (not was_visible or (source == 'main' and visible)):
            self.resume()
        elif was_visible and not any_visible:
            asyncio.run_coroutine_threadsafe(self.core.api_app_hidden(), self.core.loop)


class NativeInterface:
    """Mixin of ``Core``."""

    native_interface_changed = None  # set by the app shell: rebuilds the window with the other interface
    # «Ajustes» from a native design: the web interface is shown for its Settings, with the way back.
    visiting_web = False
    # Phase 3n: the section of Settings the native design asked for (one it does not draw yet).
    visiting_tab = None

    def design(self):
        """The design chosen on this device: the default (web) without the marker."""
        try:
            return catalogue.chosen((self.root / MARKER).read_text('utf-8'))
        except OSError:
            return catalogue.DEFAULT

    def native_interface_enabled(self):
        return catalogue.BY_ID[self.design()].native

    def designs(self):
        """Every design, and whether this device can show it: the native ones need the app shell
        (SwiftUI on iOS, Compose on Android); the web one is everywhere."""
        return catalogue.listing(getattr(self, 'system', ''), self.native_interface_changed is not None)

    async def api_native_look(self):
        """The interface's palette and text style (the same the watches use) and the rest of
        Personalization (interface_look). Also while locked: it holds no messages, only colours,
        the app's name, sizes and layout choices."""
        look = self.watch_appearance()
        look['design'] = self.design()
        values = self.prefs.values if self.prefs else {}
        look['theme'] = values.get('theme') or 'dark'
        shown = getattr(self, 'system_theme', 'dark') if look['theme'] == 'system' else look['theme']
        look.update(interface_look(values, self.appearance(), shown))
        return look

    def welcome_pending(self):
        """The first time the app opens (on a device with more than one design to choose from):
        the welcome screen that shows each design and the language."""
        if (self.root / WELCOME).exists():
            return False
        return sum(1 for item in self.designs() if item['available']) > 1

    async def api_designs(self):
        """«Diseños»: the designs there are, the one in use on this device, whether the web
        interface is only being visited for Settings from a native design (and at which section) and
        whether the welcome screen is still to be answered."""
        return {'current': self.design(), 'designs': self.designs(), 'visiting': self.visiting_web,
                'tab': self.visiting_tab if self.visiting_web else None, 'welcome': self.welcome_pending()}

    async def api_welcome(self, design):
        """The welcome screen's answer: it is not shown again, and the chosen design is used."""
        if not any(item['id'] == design and item['available'] for item in self.designs()):
            raise ValueError('design')
        marker = self.root / WELCOME
        marker.touch(mode=0o600)
        result = await self.api_design(design)
        return {**result, 'welcome': False}

    async def api_design_settings(self, tab=None):
        """A section of Settings the native designs do not draw yet (``tab``, as web/app.js SETTINGS_SECTIONS
        names it; Personalization when none): the web interface shows it and its bar leads back
        (design_return)."""
        changed = self.native_interface_changed
        if changed is None or not catalogue.BY_ID[self.design()].native:
            raise ValueError('design')
        if tab is not None and tab not in SETTINGS_TABS:
            raise ValueError('tab')
        self.visiting_web = True
        self.visiting_tab = tab
        changed(False)
        self.emit('designs', await self.api_designs())
        return True

    async def api_design_return(self):
        """Back from Settings to the native design in use."""
        changed, native = self.native_interface_changed, catalogue.BY_ID[self.design()].native
        if self.visiting_web:
            self.visiting_web, self.visiting_tab = False, None
            if changed is not None and native:
                changed(True)
        return await self.api_designs()

    async def api_design(self, design):
        """Use another design on this device. Between the web and a native design the app shell
        swaps the interface at once; between two native designs the native interface follows the
        `appearance` event (native_look carries the design)."""
        if not any(item['id'] == design and item['available'] for item in self.designs()):
            raise ValueError('design')
        was = self.design()
        marker = self.root / MARKER
        if design == catalogue.DEFAULT:
            marker.unlink(missing_ok=True)
        else:
            marker.touch(mode=0o600)
            marker.write_text(design, 'utf-8')
        native, changed = catalogue.BY_ID[design].native, self.native_interface_changed
        visiting, self.visiting_web = self.visiting_web, False
        if visiting and native:
            # Chosen in the Settings visited from a native design: back to the native interface.
            self.emit('appearance', self.appearance())
            if changed is not None:
                changed(True)
        elif catalogue.BY_ID[was].native != native:
            if changed is not None:
                changed(native)
        elif design != was:
            self.emit('appearance', self.appearance())
        return {'current': design, 'designs': self.designs(), 'visiting': False, 'welcome': self.welcome_pending()}


class AppleRoot:
    """The shell's view of TGNativeRoot.swift (through rubicon) for one window."""

    def __init__(self, root, window):
        self.root, self.window = root, window

    @property
    def supported(self):
        return bool(self.root.supported)

    @property
    def attached(self):
        return bool(self.root.attached)

    def attach(self, port, token):
        return bool(self.root.attachToWindow_port_token_(self.window, port, token))

    def detach(self):
        self.root.detachFromWindow_(self.window)

    def set_port(self, port, token):
        self.root.setPort_token_(port, token)


class AndroidRoot:
    """The shell's view of TGNativeRoot.kt (through Chaquopy) for the app's activity."""

    def __init__(self, root, activity):
        self.root, self.activity = root, activity

    @property
    def supported(self):
        return bool(self.root.isSupported(self.activity))

    @property
    def attached(self):
        return bool(self.root.isAttached())

    def attach(self, port, token):
        return bool(self.root.attach(self.activity, port, token))

    def detach(self):
        self.root.detach(self.activity)

    def set_port(self, port, token):
        self.root.setPort(port, token)
