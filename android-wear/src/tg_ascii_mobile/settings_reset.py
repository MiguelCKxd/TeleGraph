"""Explicit local preference resets, independent from accounts and app data."""
import asyncio
from copy import deepcopy

from tg_ascii.color_gradients import GRADIENT_KEYS
from tg_ascii.preferences import DEFAULTS, write_json
from tg_ascii.visual_effects import EFFECT_DEFAULTS

APPEARANCE_PREFS = ('language', 'theme', 'font_size', 'font_size_chosen', 'font_family', 'app_display_name',
                    'text_color', 'background_color', 'accent_color', 'bubble_in_color',
                    'bubble_out_color', 'bubbles', *GRADIENT_KEYS)
CUSTOMIZATION_PREFS = ('reduce_animations', 'bubble_radius', 'button_radius', 'menu_radius',
                       'interface_background', 'custom_icon', 'official_icon_label',
                       'logo_theme', 'logo_variant', 'logo_color', 'telegram_backgrounds',
                       *EFFECT_DEFAULTS)
APPEARANCE_LOOK = ('adaptive_incoming', 'incoming_source', 'font', 'layout', 'side_width', 'windows', 'presentation')
# 4.0: «native» is the native designs' own options (material, movements, vibration, floating button),
# which Personalization shows with the designs.
CUSTOMIZATION_LOOK = ('background', 'dim', 'chats', 'chat_sync', 'background_sync', 'effects',
                       'icon', 'brand_logo', 'brand_photo', 'official_logo', 'native_dialogs', 'native')


async def reset_settings(core, scope, account):
    if scope not in ('appearance', 'customization', 'all'):
        raise ValueError('Invalid settings scope.')
    lock = core.__dict__.setdefault('_settings_reset_lock', asyncio.Lock())
    async with lock:
        core.check_active_account(account)
        if core.locked or core.stage != 'ready':
            raise PermissionError('Open and unlock the active account.')
        if core.__dict__.get('_writing_wallpapers'):
            raise RuntimeError('Wallpaper change in progress')
        # Native icon confirmation can suspend this operation. Do it before
        # changing any other preference, then revalidate the account.
        if scope in ('customization', 'all') and core.appearance()['icon'] != 'default':
            await core.api_appearance({'icon': 'default'}, account=account)
            core.check_active_account(account)
            if core.locked:
                raise PermissionError('Open and unlock the active account.')
            if core.__dict__.get('_writing_wallpapers'):
                raise RuntimeError('Wallpaper change in progress')
        keys = DEFAULTS if scope == 'all' else APPEARANCE_PREFS if scope == 'appearance' else CUSTOMIZATION_PREFS
        values = {key: deepcopy(DEFAULTS[key]) for key in keys}
        changes = {key: value for key, value in values.items() if core.prefs.values.get(key) != value}
        core.prefs.save(values)
        keys = core.APPEARANCE if scope == 'all' else APPEARANCE_LOOK if scope == 'appearance' else CUSTOMIZATION_LOOK
        stored = core.stored_appearance()
        # Accessibility, menus and the translation target are independent of appearance.
        retained = {}
        if scope == 'appearance':
            from .presentation import INDEPENDENT_KEYS, validated
            before = validated(stored.get('presentation'))
            retained = {k: before[k] for k in INDEPENDENT_KEYS}
        stored.update({key: deepcopy(core.APPEARANCE[key]) for key in keys})
        if scope == 'customization' and isinstance(stored.get('presentation'), dict):
            from .presentation import MENU_KEYS
            for key in MENU_KEYS:
                stored['presentation'].pop(key, None)
        if retained:
            stored['presentation'].update(retained)
        if scope != 'all' and isinstance(stored.get('color_stops'), dict):
            prefixes = ('s:', 'p:') if scope == 'appearance' else ('e:', 'c:')
            if scope == 'customization' and isinstance(stored.get('presentation'), dict):
                from .color_stops import motion_exceptions, FIELDS
                ui = stored['presentation']
                ui['color_motion_exceptions'] = motion_exceptions(
                    ui.get('color_motion_exceptions'), {k for k in FIELDS if not k.startswith(prefixes)})
            stored['color_stops'] = {k: v for k, v in stored['color_stops'].items() if not k.startswith(prefixes)}
        if 'background' in keys:
            # 4.1: every account's own interface background goes too.
            stored.pop('backgrounds', None)
        write_json(core.appearance_path(), stored)
        if 'adaptive_incoming' in keys:
            for path in (core.root / 'chat-wallpapers').glob('*/incoming-bubbles.json'):
                write_json(path, {})
        if scope in ('customization', 'all'):
            # Reset local per-account choices without editing a Telegram
            # wallpaper or deleting the user's source image, session or cache.
            for path in (core.root / 'chat-wallpapers').glob('*/settings.json'):
                write_json(path, {})
        if scope == 'all':
            # 4.3 (punto 23): every account's own notification settings go too.
            core.account_notify.clear()
            core.auto_download.forget()  # 4.3 (punto 21).
            vocabulary = core.siri_vocabulary
            write_json(vocabulary.path, {})
            vocabulary.accounts = {}
            vocabulary.sync(core)
        look = core.save_appearance(core.appearance())
        core.keep_connected()
        await core.apply_settings_changes(changes, request_permission=False)
        return {'settings': core.settings_snapshot(), 'appearance': look}
