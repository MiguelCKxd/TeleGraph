"""Device-local presentation options exposed by Appearance/Personalization."""
import re

DEFAULTS = {
    'controls': 'brackets', 'navigation': 'menu', 'header_alignment': 'left',
    'separators': 'dashed', 'separator_inset': 0, 'separator_intensity': 10, 'row_height': 0,
    'avatar_size': 0, 'title_weight': 700, 'title_color': '', 'secondary_color': '',
    'panel_color': '', 'separator_color': '', 'badge_color': '', 'control_color': '',
    'show_online': True, 'private_sender_names': True, 'bubble_border': True,
    'list_title_mode': 'app', 'list_status': True, 'header_stories': False, 'account_menu_status':'badge',
    'bubble_width': 88, 'list_title': '', 'primary_action': 'menu', 'text_decoration': True,
    'message_font_size': 0, 'header_font_size': 0, 'name_font_size': 0,
    'preview_font_size': 0, 'metadata_font_size': 0, 'message_line_height': 0,
    'message_gap': 0, 'message_padding_x': 0, 'message_padding_y': 0, 'button_height': 44,
    'preview_lines': 2, 'bubble_alignment': 'direction',
    'list_avatars': True, 'list_times': True, 'list_badges': True, 'compact_list': False,
    # 5.1.1: «Tamaño de los chats» (default: Telegram's own size) and the optional margin bands.
    'list_size': 100, 'margin_bands': 'none',
    # 5.1.1 (2): «Tamaño de las fotos», a percentage of Telegram's photo at the chosen chat size.
    'list_avatar_size': 100,
    # 5.1.1 (2): the «Archivados» row over the chat list; hidden from its menu, as in Telegram, and back from the list's.
    'archive_row': True,
    # 5.2: preserve the old bar and the list's own surface unless explicitly requested.
    'chat_top_gradient': False,
    'top_gradient': False, 'pinned_background': False, 'telegram_blur': False, 'peer_colors': True,
    'tab_overflow': 'custom', 'header_left': '', 'header_right': '',
    'default_photo_quality': 'sd', 'default_video_quality': 'original',
    'format_position': 'below', 'format_visibility': 'selection',
    'large_emoji': True, 'suggest_animated_emoji': True, 'sticker_suggestions': 'all',
    'dynamic_pack_order': False,
    'tab_style': 'current', 'tab_order': '', 'tab_search': False, 'tab_labels': True, 'tab_color': '',
    # 5.1.1: the in-chat search the app had until 5.1 (a sheet) instead of Telegram's, in the chat itself.
    'classic_chat_search': False,
    'incoming_text_color': '', 'outgoing_text_color': '',
    'incoming_metadata_color': '', 'outgoing_metadata_color': '',
}
CHOICES = {'controls': ('brackets', 'plain', 'icons'), 'navigation': ('menu', 'tabs'),
           'header_alignment': ('left', 'center'), 'separators': ('dashed', 'solid', 'none'),
           'account_menu_status': ('badge','unicode','photo'),
           'list_title_mode': ('app', 'chats', 'account', 'custom'),
           'primary_action': ('menu', 'compose'),
           'bubble_alignment': ('direction', 'start', 'end', 'center'),
           'tab_overflow': ('custom', 'more'),
           'default_photo_quality': ('sd', 'hd', 'original'),
           'default_video_quality': ('original', '480', '720', '1080'),
           'format_position': ('menu', 'above', 'below'),
           'format_visibility': ('always', 'keyboard', 'typing', 'selection'),
           'sticker_suggestions': ('all', 'installed', 'none'),
           'tab_style': ('current', 'telegram', 'custom'),
           'margin_bands': ('none', 'top', 'bottom', 'both')}
RANGES = {'separator_inset': (0, 160), 'separator_intensity': (0, 100), 'row_height': (0, 160), 'avatar_size': (0, 96),
          'title_weight': (400, 800), 'bubble_width': (50, 100),
          'message_gap': (0, 48), 'message_padding_x': (0, 40), 'message_padding_y': (0, 32),
          'button_height': (44, 80), 'preview_lines': (1, 4), 'list_avatar_size': (70, 150)}
# Zero inherits the existing size; nonzero values remain readable and bounded.
OPTIONAL_RANGES = {'message_font_size': (8, 72), 'header_font_size': (8, 72),
                   'name_font_size': (8, 64), 'preview_font_size': (8, 48),
                   'metadata_font_size': (8, 40), 'message_line_height': (100, 240)}


# 5.1.1: «Tamaño de los chats» is a percentage of Telegram's own row (100); the five sizes of the first 5.1.1 builds
# and 5.0.1.1's «Lista de chats compacta» become their percentage.
LIST_SIZE_RANGE = (70, 150)
LIST_SIZE_NAMES = {'smallest': 70, 'smaller': 85, 'default': 100, 'larger': 120, 'largest': 140}


def list_size(source):
    """The chat list's size as a percentage within LIST_SIZE_RANGE; 100 when it is missing or unreadable."""
    value = source.get('list_size')
    if isinstance(value, str):
        return LIST_SIZE_NAMES.get(value, 100)
    if type(value) in (int, float) and value == value:
        low, high = LIST_SIZE_RANGE
        return int(min(max(round(value), low), high))
    return 85 if source.get('compact_list') is True else 100


TABS = ('chats', 'contacts', 'calls', 'stories', 'news', 'settings')


def tab_order(value):
    """Visible tabs, left to right. Empty retains each client's default, including legacy hidden tabs."""
    if not isinstance(value, str) or not value or len(value) > len(','.join(TABS)):
        return ''
    tabs = value.split(',')
    if len(tabs) != len(set(tabs)) or any(key not in TABS for key in tabs):
        return ''
    # With neither destination there is no route back to Settings to change the order.
    return value if 'chats' in tabs or 'settings' in tabs else ''


HEADER_ACTIONS = {'edit', 'stories', 'compose', 'search', 'saved', 'archive', 'contacts',
                  'calls', 'news', 'downloads', 'settings', 'camera'}


def validated(value):
    source = value if isinstance(value, dict) else {}
    result = DEFAULTS.copy()
    result['tab_order'] = tab_order(source.get('tab_order'))
    used = set()
    for key in ('header_left', 'header_right'):
        actions = source.get(key)
        if isinstance(actions, str) and len(actions) <= 128:
            result[key] = ','.join(action for action in dict.fromkeys(actions.split(','))
                                   if action in HEADER_ACTIONS and action not in used)
            used.update(result[key].split(','))
    if isinstance(source.get('list_title'), str):
        result['list_title'] = ' '.join(source['list_title'].split())[:80]
        # Before 5.3 a nonempty string was the whole choice. Keep the text even
        # while another title is selected, so switching back never erases it.
        if result['list_title'] and 'list_title_mode' not in source:
            result['list_title_mode'] = 'custom'
    for key, choices in CHOICES.items():
        if source.get(key) in choices:
            result[key] = source[key]
    for key, (low, high) in RANGES.items():
        number = source.get(key)
        if type(number) is int and low <= number <= high:
            result[key] = number
    for key, (low, high) in OPTIONAL_RANGES.items():
        number = source.get(key)
        if type(number) is int and (number == 0 or low <= number <= high):
            result[key] = number
    for key, default in DEFAULTS.items():
        if isinstance(default, bool) and type(source.get(key)) is bool:
            result[key] = source[key]
        elif key.endswith('_color'):
            color = source.get(key)
            if isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color):
                result[key] = color.lower()
    # Up through 5.2.1 custom separator colours were opaque.
    if 'separator_intensity' not in source and result['separator_color']:
        result['separator_intensity'] = 100
    # 5.1.1: «Lista de chats compacta» became «Tamaño de los chats»: a compact list kept from 5.0.1.1 is the
    # smaller size, and the old switch stays off so the size alone decides.
    result['list_size'] = list_size(source)
    # 5.1.1: two preview lines, as in Telegram. Settings from before 5.1.1 (no «Tamaño de los chats» yet) kept the
    # old single line only because it was the default, unless the compact list asked for it.
    if 'list_size' not in source and result['preview_lines'] == 1 and source.get('compact_list') is not True:
        result['preview_lines'] = 2
    result['compact_list'] = False
    return result
