"""4.0: the real local server (server.py) with a synthetic core, for looking at the native screens in
a simulator without any account or network. Not used by the app.

    python tools/native_preview.py [port] [token]

With the main screen ready, type export_watch for Ana or export_tv for Bruno.

Sign-in: any phone; code 12345 (another code fails); password «secret»; PIN 1234 when locked.
Typing ``lock`` / ``unlock`` / ``choose`` / ``phone`` / ``ready`` on stdin jumps to that state;
``message`` brings a new message to the fourth chat, ``typing`` shows Ana typing; every chat opens
with a made-up conversation (Ana's is long, to load earlier pages) where sending, replying, editing,
deleting and reacting work, and the other side «reads» what is sent; ``toast`` shows a short notice; ``look`` switches
to a personalised look (with «Burbujas») and ``look0`` back to the default one; ``classic`` and ``modern`` change the
design (the app's «Diseños» does the same through ``design``; «Web» only logs, as there is no
page here). Contacts (phase 3b): adding, editing and deleting work; ``@noticiastec`` resolves to a
channel; a new group that includes Hugo says that someone could not be invited."""
import threading
import asyncio
import copy
import json
import os
import random
import sys
import time
from uuid import uuid4

from tg_ascii_mobile import designs as catalogue
from tg_ascii_mobile.native_ui import qr_matrix
from tg_ascii_mobile.server import Server

# 4.2: the folder editor's calls, answered by FakeCore.folder_editor_call.
FOLDER_EDITOR_CALLS = ('folder_overview', 'suggested_folders', 'set_folder_tags', 'folder_details', 'save_folder',
                       'delete_folder', 'reorder_folders', 'folder_links', 'save_folder_link', 'delete_folder_link',
                       'folder_link_preview', 'join_folder_link', 'folder_updates', 'answer_folder_updates',
                       'folder_leave_suggestions', 'folder_unjoined')

ACCOUNTS = [{'key': 'account', 'label': '+34 600 000 001', 'alias': 'Personal', 'user_id': 101, 'current': False,
             'failure': '', 'premium': False},
            {'key': 'work', 'label': '+34 600 000 002', 'alias': '', 'user_id': 102, 'current': False,
             'failure': '', 'premium': False}]



def _chat(peer, name, preview, minutes, *, kind='user', unread=0, pinned=False, muted=False, out=False,
          status='', online=False, color=None, draft='', archived=False, own=False, link=False):
    return {'status': status, 'id': peer, 'name': name, 'unread': unread, 'pinned': pinned, 'kind': kind,
            'muted': muted, 'archived': archived, 'forum': False, 'has_link': link, 'color': color,
            'protected': False, 'username': None, 'emoji_status': None, 'emoji_status_until': None, 'photo': None,
            'delete_received': False, 'delete_local': True, 'online': online, 'unread_mark': False,
            'preview': preview, 'out': out, 'date': int(time.time()) - minutes * 60, 'emojis': [], 'self': own,
            'draft': draft,
            # 4.3: a person offline whose last seen shows may get a message «when online».
            'send_when_online': kind == 'user' and not online and not own}


def sample_premium():
    """Phase 3o: Telegram Premium as premium_settings answers, with Telegram's colours of names and profiles."""
    names = ['#e17076', '#faa774', '#a695e7', '#7bc862', '#6ec9cb', '#65aadd', '#ee7aae']
    return {'premium': False, 'emoji_status': None, 'name_color': 3, 'profile_color': None,
            'name_colors': [{'id': index, 'colors': [colour]} for index, colour in enumerate(names)]
            + [{'id': 7, 'colors': ['#e17076', '#faa774']}, {'id': 8, 'colors': ['#a695e7', '#6ec9cb', '#ee7aae']}],
            'profile_colors': [{'id': index, 'colors': [colour, '#ffffff']} for index, colour in enumerate(names[:5])],
            'privacy': {'hide_read_marks': False, 'archive_and_mute_new_noncontact_peers': True,
                        'new_noncontact_peers_require_premium': False}}


def sample_sessions():
    """Phase 3o: this device and two others (documentation addresses only)."""
    now = int(time.time())
    return [{'hash': '0', 'current': True, 'device': 'iPhone', 'platform': 'iOS', 'system': '26.2',
             'app': 'TeleGraph 4.0', 'ip': '192.0.2.10', 'place': 'Madrid, ES', 'active': now,
             'created': now - 86400 * 30, 'calls': True, 'secret_chats': True},
            {'hash': '7340032001', 'current': False, 'device': 'MacBook Air', 'platform': 'macOS', 'system': '26.1',
             'app': 'Telegram Desktop 6.2', 'ip': '192.0.2.20', 'place': 'Madrid, ES', 'active': now - 3600 * 5,
             'created': now - 86400 * 90, 'calls': True, 'secret_chats': False},
            {'hash': '7340032002', 'current': False, 'device': 'Chrome 131', 'platform': 'Web', 'system': 'Windows 11',
             'app': 'Telegram Web A', 'ip': '198.51.100.7', 'place': 'Valencia, ES', 'active': now - 86400 * 6,
             'created': now - 86400 * 200, 'calls': False, 'secret_chats': False}]


def sample_chats():
    """A list with every kind of row: pinned, unread, muted, drafts, ticks, groups and channels."""
    return [
        _chat(900, 'Saved Messages', 'Lista de la compra', 3, pinned=True, out=True, own=True),
        _chat(201, 'Ana García', '¿Quedamos mañana a las 10?', 2, pinned=True, unread=2, online=True),
        _chat(-1001000000301, 'Equipo TeleGraph', 'Luis: la 4.0 ya está lista', 15, kind='group',
              pinned=True, unread=14),
        _chat(202, 'Bruno Díaz', 'Perfecto, gracias', 40, out=True, status='read'),
        _chat(-1001000000302, 'Noticias de tecnología', 'Así será la red 6G…', 90, kind='channel', unread=120,
              muted=True, link=True),
        _chat(203, 'Carmen Ruiz', 'Te paso el documento', 60 * 5, draft='Vale, lo miro esta tarde'),
        _chat(204, 'David López', 'Foto', 60 * 26, out=True, status='sent'),
        _chat(-1001000000303, 'Familia', 'Mamá: ¿venís el domingo?', 60 * 30, kind='group', muted=True),
        _chat(205, 'Elena Martín', 'Jajaja', 60 * 24 * 3),
        _chat(206, 'Fernando Gil', 'Nos vemos', 60 * 24 * 12, out=True, status='read', color=2),
        _chat(207, 'Gloria', 'Gracias por todo', 60 * 24 * 40),
        _chat(208, 'Hugo Navarro', 'Ok', 60 * 24 * 60, status='failed', out=True),
    ]


def _story(ident, minutes, caption='', kind='photo', **extra):
    """story_actions.story_row for a sample story posted `minutes` ago."""
    now = int(time.time())
    row = {'id': ident, 'kind': kind, 'caption': caption, 'date': now - minutes * 60, 'expires': now + 86400 - minutes * 60,
           'reaction': None, 'own': False, 'pinned': False, 'noforwards': False, 'public': True, 'close_friends': False,
           'edited': False, 'views': None, 'reactions_count': None, 'reactions': []}
    row.update(extra)
    return row


def sample_stories():
    """Phase 3q: what story_actions.list_stories finds, the hidden ones too: yours (seen by twelve people), Ana's
    three (two new, one a video), the channel's (seen, with a link), Bruno's (seen) and Elena's, hidden."""
    def group(peer, name, stories, *, own=False, kind='user', username='', read=0, hidden=False):
        return {'peer': peer, 'name': name, 'own': own, 'kind': kind, 'username': username,
                'unread': any(story['id'] > read for story in stories), 'read_max': read, 'hidden': hidden,
                'stories': stories}
    return [
        group(101, 'Miguel', [_story(31, 50, 'Probando las historias de la 4.0', own=True, views=12, reactions_count=3,
                                     reactions=[{'emoji': '❤️', 'count': 2}, {'emoji': '🔥', 'count': 1}])], own=True,
              username='miguel', read=31),
        group(-1001000000302, 'Noticias de tecnología', [_story(71, 300, 'Resumen del día')], kind='channel',
              username='noticiastec', read=71),
        group(201, 'Ana García', [_story(11, 200, 'Desayuno'), _story(12, 25, 'Camino al trabajo', kind='video'),
                                  _story(13, 4, '¡Qué vistas!', edited=True)], read=11),
        group(202, 'Bruno Díaz', [_story(21, 600, noforwards=True)], read=21),
        group(205, 'Elena Martín', [_story(51, 90, 'Concierto')], hidden=True),
    ]


def _contact(peer, name, status=''):
    """A contact as Core.api_contacts shapes it."""
    first, _, last = name.partition(' ')
    handle = first.lower().translate(str.maketrans('áéíóú', 'aeiou'))
    return {'id': peer, 'name': name, 'first': first, 'last': last, 'phone': '34600' + str(peer).rjust(6, '0'),
            'username': handle, 'status': status or 'últ. vez hace 2 horas', 'emoji_status': None, 'kind': 'user'}


def sample_contacts():
    """The people of the sample list, and three more without a chat yet."""
    return [_contact(201, 'Ana García', 'en línea'), _contact(202, 'Bruno Díaz'), _contact(203, 'Carmen Ruiz'),
            _contact(204, 'David López'), _contact(205, 'Elena Martín'), _contact(206, 'Fernando Gil'),
            _contact(207, 'Gloria', 'hace mucho tiempo'), _contact(208, 'Hugo Navarro'),
            _contact(211, 'Irene Sanz', 'últ. vez ayer'), _contact(212, 'Javier Moreno'),
            _contact(213, 'Laura Vidal', 'en línea')]


def sample_archived():
    return [_chat(301, 'Antiguo grupo', 'Archivado hace tiempo', 60 * 24 * 90, kind='group', archived=True),
            _chat(302, 'Boletín', 'Número 42', 60 * 24 * 5, kind='channel', archived=True, unread=3)]


# Phase 3e: a group with topics, added with the command «forum» (the sample list stays as the tests count it).
FORUM = -1001000000350
TOPIC_SAMPLES = (('General', {'general': True, 'pinned': True, 'can_hide': True, 'icon_color': 0x6FB9F0}),
                 ('Avisos', {'unread_count': 2, 'icon_color': 0xFFD67E}),
                 ('Solo lectura', {'closed': True, 'can_send': False, 'icon_color': 0xCB86DB}),
                 ('Viajes', {'icon_color': 0x8EEE98}),
                 ('Fotos', {'unread_count': 5, 'icon_color': 0xFF93B2}),
                 ('Compras', {'icon_color': 0xFB6F5F}))


# An answer of null (a topic that is gone), told apart from «not one of these methods».
NULL = object()


def _topic(ident, title, **extra):
    """A topic as forum_topics.py _topic_row shapes it (this account created the group)."""
    row = {'id': ident, 'title': title, 'icon_color': 0x6FB9F0, 'icon_emoji_id': None, 'closed': False, 'hidden': False,
           'pinned': False, 'unread_count': 0, 'top_message': 0, 'general': False, 'read_inbox_max_id': 0,
           'read_outbox_max_id': 0, 'can_edit': True, 'can_hide': False, 'can_delete': ident != 1, 'can_pin': True,
           'can_send': True}
    row.update(extra)
    return row


def _message(ident, text, minutes, *, out=False, sender='', sender_id=None, color=None, **extra):
    """A message as Core.message_json shapes it."""
    date = int(time.time()) - minutes * 60
    message = {'id': ident, 'sender': '' if out else sender, 'text': text, 'caption': None, 'visual': False,
               'w': 0, 'h': 0, 'album': None, 'time': time.strftime('%H:%M', time.localtime(date)), 'date': date,
               'out': out, 'kind': None, 'filename': None, 'size': None, 'reply_to': None, 'thread_root': None,
               'topic_id': None, 'read': True, 'sender_id': None if out else sender_id, 'color': color,
               'service': False, 'forwarded': None, 'edited_at': None, 'edited': False, 'protected': False,
               'reactions': [], 'poll': None, 'keyboard': None, 'custom_emojis': [], 'sticker_id': None,
               'comments': None, 'formats': [], 'webpage': None, 'translatable': bool(text.strip())}
    message.update(extra)
    kind = message['kind']
    editable = (out and not message['service'] and not message['forwarded'] and not message.get('round')
                and kind in (None, '', 'webpage', 'image', 'photo', 'file', 'video', 'audio', 'gif'))
    message['edit_text'] = ((message['caption'] or '') if message['visual'] else text) if editable else None
    message['edit_media'] = ('all' if not message['album'] else kind if kind in ('audio', 'file') else 'visual'
                             ) if editable and not message.get('voice') else None
    message['edit_until'] = None
    return message


def _poll(question, answers, *, quiz=False, correct=(), multiple=False, creator=False, solution='', closed=False,
          open_answers=False):
    """Phase 3f: a poll as core.poll_json shapes it. What only a vote shows (the right answer of a
    quiz and its explanation) waits under ``_quiz`` until then."""
    import base64
    rows = [{'option': base64.b64encode(bytes([index])).decode(), 'text': text, 'voters': voters, 'chosen': False,
             'correct': False} for index, (text, voters) in enumerate(answers)]
    return {'question': question, 'answers': rows, 'total': sum(voters for _, voters in answers), 'closed': closed,
            'multiple': multiple, 'quiz': quiz, 'revoting': not quiz, 'open_answers': open_answers, 'hidden_results': False,
            'shuffle': False, 'creator': creator, 'solution': '', 'attached_media': None, 'solution_media': None,
            'voted': False, '_quiz': {'correct': list(correct), 'solution': solution}}


def _poll_summary(poll):
    """The text the core gives a poll message (advanced_media_summary), shown where polls are not drawn."""
    lines = [('☑ ' if poll['quiz'] else '▤ ') + poll['question']]
    lines += [('✓ ' if item['chosen'] else '○ ') + item['text'] + ' — %d' % item['voters'] for item in poll['answers']]
    return '\n'.join(lines)


CHATTER = ['¿Qué tal todo?', 'Bien, liado con el trabajo', '¿Has visto lo nuevo de TeleGraph?',
           'Sí, la versión nativa va muy fluida', 'Me encanta poder elegir el diseño',
           'Yo uso el Moderno', 'Yo el Clásico, con el verde de siempre', 'Jajaja',
           'Mañana te cuento más', 'Vale, hablamos']

# Phase 3j: the channel's discussion group, what its comments say, and a bot's buttons in the team's group.
CHANNEL, DISCUSSION = -1001000000302, -1001000000304
COMMENTS = ['¡Por fin!', 'Muy interesante', '¿Se sabe la fecha?', 'Yo lo probé ayer y va genial',
            'Gracias por compartir', 'No me convence del todo', '👏👏', 'A ver qué tal la batería']
BOT_KEYS = [[('Madrid', 'callback'), ('Barcelona', 'callback')], [('Abrir la web', 'url'), ('Copiar el código', 'copy')],
            [('Ver a Ana', 'profile'), ('Compartir mi teléfono', 'phone')], [('Pagar con contraseña', 'callback')]]


# Phase 3k: the self-destruct timer's choices (secret_chats.TTL_CHOICES).
SECRET_TTLS = (0, 1, 5, 10, 30, 60, 3600, 86400, 604800)
# Phase 3l: «Fondos de Telegram» as wallpaper_gallery lists them: two fills, a vector pattern and a picture.
WALLPAPER_GALLERY = [
    {'id': '7001', 'name': 'bosque', 'colors': ['#1f4d3a', '#6fae7c'], 'has_file': False, 'pattern': False,
     'motion': False, 'blur': False, 'intensity': None, 'rotation': 45},
    {'id': '7002', 'name': 'atardecer', 'colors': ['#f6a96b', '#c0587e', '#5b3f8f', '#2b2d6e'], 'has_file': False,
     'pattern': False, 'motion': True, 'blur': False, 'intensity': None, 'rotation': None},
    {'id': '7003', 'name': 'garabatos', 'colors': ['#d6e2d1', '#9cc3a0'], 'has_file': True, 'pattern': True,
     'motion': False, 'blur': False, 'intensity': 45, 'rotation': 0},
    {'id': '7004', 'name': 'montañas', 'colors': [], 'has_file': True, 'pattern': False,
     'motion': False, 'blur': False, 'intensity': None, 'rotation': None},
    # 4.1: the dark ones, as the night versions of Telegram's chat themes give them.
    {'id': '7003-d0', 'name': 'garabatos', 'colors': ['#16241c', '#28463a'], 'has_file': True, 'pattern': True,
     'motion': False, 'blur': False, 'intensity': -55, 'rotation': 0, 'dark': True},
    {'id': '7005-d1', 'name': 'noche', 'colors': ['#0e1626', '#23284f', '#3b1f47', '#101a2c'], 'has_file': False,
     'pattern': False, 'motion': True, 'blur': False, 'intensity': None, 'rotation': None, 'dark': True},
]
# The «garabatos» pattern, as Telegram sends it (a gzipped SVG that web_pattern redraws).
# A tall pattern of 120-point tiles (as Telegram's: portrait, groups with transforms, filled and stroked paths).
_PATTERN_TILE = ('<path d="M10 20 L18 8 L26 20 Z"/><path d="M60 14 m-7 0 a7 7 0 1 0 14 0 a7 7 0 1 0 -14 0"/>'
                 '<path d="M92 10 h16 v16 h-16 Z"/><path d="M12 70 q12 -14 24 0 t24 0" fill="none" stroke="black" '
                 'stroke-width="3" stroke-linecap="round"/>'
                 '<path d="M84 62 L90 74 L104 76 L94 86 L96 100 L84 93 L72 100 L74 86 L64 76 L78 74 Z"/>'
                 '<path d="M30 104 m-6 0 a6 6 0 1 0 12 0 a6 6 0 1 0 -12 0"/>')
PATTERN_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 960">'
               + ''.join('<g transform="translate(%d %d)%s">%s</g>' % (
                   x * 120, y * 120, ' rotate(180 60 60)' if (x + y) % 2 else '', _PATTERN_TILE)
                   for y in range(8) for x in range(4))
               + '</svg>')
# The account with Telegram Premium (automatic translation, a background for both people); «work» has none.
PREMIUM = {'account'}


def _keyboard(rows):
    """A bot's buttons as Core.keyboard_json gives them (the last row's needs a password: not supported)."""
    return [[{'text': text, 'kind': kind, 'row': r, 'column': c, 'signature': '%02x%02x' % (r, c),
              'supported': 'contraseña' not in text} for c, (text, kind) in enumerate(row)] for r, row in enumerate(rows)]


def _png(width, height, round_, hue):
    """A small PNG (no Pillow needed): a gradient, or a transparent disc for a sticker."""
    import colorsys
    import struct
    import zlib
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            mix = (x / width + y / height) / 2
            red, green, blue = colorsys.hsv_to_rgb(((hue + mix * 60) % 360) / 360, .55, .55 + .4 * mix)
            alpha = 255
            if round_:
                dx, dy = (x - width / 2) / (width / 2), (y - height / 2) / (height / 2)
                alpha = 255 if dx * dx + dy * dy <= 1 else 0
            rows += bytes((int(red * 255), int(green * 255), int(blue * 255), alpha))
    chunk = lambda kind, data: (struct.pack('>I', len(data)) + kind + data
                                + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(rows), 6)) + chunk(b'IEND', b''))


def sample_profile(chat, blocked=False):
    """What Core.api_profile returns for the sample chats (the fields the native profile reads)."""
    kind = chat['kind']
    person = kind == 'user' and not chat.get('self')
    group = kind == 'group'
    # 4.3 (point 17): Bruno wears an emoji status, whose pack the card opens.
    data = {'id': chat['id'], 'name': chat['name'], 'usernames': [], 'card': {},
            'emoji_status': '8508' if chat['id'] == 202 else None, 'phone': '',
            'about': '', 'status': '', 'members': None, 'common': 0, 'link': '', 'muted': chat['muted'],
            'kind': kind, 'is_self': bool(chat.get('self')), 'contact': person, 'forum': False, 'creator': False,
            'member': True, 'blocked': blocked, 'first': chat['name'].split(' ')[0], 'last': '',
            'mutual_contact': None, 'telegram_id': chat['id'] if person else None, 'birthday': '', 'bot': False, 'premium': False,
            'verified': False, 'scam': False, 'fake': False, 'deleted': False, 'note': '', 'online': 0, 'admins': 0,
            'can_leave': not person, 'can_join': False, 'personal_photo': False, 'has_photo': False, 'photo_id': None,
            'rights': {'can_view_members': group}, 'share_link': '', 'banner': {}, 'contact_kind': 'contact' if person else kind,
            'is_secret': False, 'secret': None, 'user_id': chat['id'] if person else None, 'joined': None}
    if kind == 'secret':
        # Phase 3k: as the core's profile of a secret chat: the person's, with «🔒» and the chat's id.
        data.update(kind='user', is_secret=True, contact=False, can_leave=False, first=chat['name'].split(' ')[1],
                    status='cifrado de extremo a extremo')
        return data
    if person:
        # 4.0: when they joined Telegram. Ana's month comes from Telegram; the rest are estimated from
        # realistic IDs (the sample ones are tiny), Bruno's past the newest known point.
        from tg_ascii_mobile.account_age import joined
        realistic = {202: 8_600_000_000, 203: 104_000_000, 204: 1_000_000_000}.get(chat['id'], chat['id'] * 30_000_000)
        data['joined'] = joined('03.2015' if chat['id'] == 201 else None, realistic)
        handle = chat['name'].split(' ')[0].lower().translate(str.maketrans('áéíóú', 'aeiou'))
        data.update(usernames=[handle], phone='34600' + str(chat['id']).rjust(6, '0'),
                    status='en línea' if chat['online'] else 'últ. vez hace 2 horas', common=2,
                    about='Me gusta probar las apps nuevas antes que nadie.', share_link='https://t.me/' + handle)
        # Phase 3s: everyone takes calls; Carmen does not take video calls.
        data.update(phone_calls_available=True, video_calls_available=chat['id'] != 203)
        if chat['id'] == 201:
            data.update(birthday='14 de marzo', premium=True, banner={'colors': ['#3d6fd6', '#6a3fb5']},
                        note='La conocí en el curso de diseño.')
    elif group:
        data.update(members=3, online=2, admins=1, status='3 miembros, 2 en línea',
                    about='Grupo para coordinar TeleGraph 4.0.')
    elif kind == 'channel':
        data.update(members=12840, status='12.840 suscriptores', link='https://t.me/noticiastec',
                    usernames=['noticiastec'], about='Las noticias de tecnología del día.', verified=True)
    return data


# Phase 3m: who is in each group or channel and what the account may change there. The team's group is
# a supergroup the account made; the family's is a basic group of someone else; the account edits the channel.
TEAM, FAMILY = -1001000000301, -1001000000303
FIRST_NAMES = ['Luis', 'Marta', 'Nuria', 'Óscar', 'Paula', 'Raúl', 'Sara', 'Tomás', 'Úrsula', 'Víctor', 'Ainhoa',
               'Bernardo', 'Cristina', 'Diego', 'Eva', 'Félix', 'Gema', 'Héctor', 'Inés', 'Jorge', 'Lucía', 'Mario',
               'Noelia', 'Pablo', 'Rocío']
LAST_NAMES = ['Romero', 'Ibáñez', 'Castro', 'Peña', 'Serrano', 'Ortega', 'Molina', 'Rey', 'Vega', 'Cano']


def _member(ident, name, role='Member', rank='', status='', admin=None, banned=None, until=None):
    return {'id': ident, 'name': name, 'role': role, 'rank': rank, 'status': status,
            'admin': dict(admin or {}), 'banned': dict(banned or {}), 'until': until}


def sample_community(peer, kind):
    """A group's or channel's members and what the account may do there (Core.api_profile's rights)."""
    from tg_ascii.community_management import ADMIN_RIGHTS
    everything = {key: True for key in ADMIN_RIGHTS}
    me = _member(101, 'Tú', 'Member', status='en línea')
    if peer == TEAM:
        me.update(role='Owner')
        people = [me, _member(701, 'Luis Romero', 'Administrator', 'Android', 'en línea',
                              admin={'change_info': True, 'delete_messages': True, 'ban_users': True, 'invite_users': True,
                                     'pin_messages': True, 'manage_call': True}),
                  _member(201, 'Ana García', 'Administrator', '', 'en línea', admin={'pin_messages': True, 'invite_users': True})]
        people += [_member(ident, name, status='últ. vez hace 2 horas') for ident, name in
                   [(202, 'Bruno Díaz'), (203, 'Carmen Ruiz'), (204, 'David López'), (205, 'Elena Martín'),
                    (206, 'Fernando Gil'), (207, 'Gloria')]]
        people.append(_member(208, 'Hugo Navarro', 'Restricted', status='últ. vez ayer',
                              banned={'send_photos': True, 'send_videos': True, 'embed_links': True}))
        people += [_member(710 + index, FIRST_NAMES[(index + 1) % len(FIRST_NAMES)] + ' ' + LAST_NAMES[(index * 3) % len(LAST_NAMES)],
                           status='últ. vez hace %d días' % (index % 6 + 2)) for index in range(50)]
        people.append(_member(790, 'Ofertas 24h', 'Removed', banned={'view_messages': True}))
        return {'members': people, 'creator': True, 'channel': True, 'own': everything, 'about': 'Grupo para coordinar TeleGraph 4.0.',
                'usernames': [], 'ttl': 0, 'slowmode': 0, 'reactions': 'all', 'photo': False, 'linked': None,
                'defaults': {'pin_messages': False, 'change_info': False}, 'invite': 'https://t.me/+EquipoTeleGraph'}
    if peer == CHANNEL:
        me.update(role='Administrator', rank='Editor', admin={'change_info': True, 'post_messages': True, 'edit_messages': True,
                                                             'delete_messages': True, 'ban_users': True, 'invite_users': True})
        people = [_member(720, 'Redacción', 'Owner'), me]
        people += [_member(730 + index, FIRST_NAMES[(index * 7) % len(FIRST_NAMES)] + ' ' + LAST_NAMES[index % len(LAST_NAMES)],
                           status='últ. vez hace %d horas' % (index % 9 + 2)) for index in range(30)]
        people.append(_member(791, 'Spam Bot', 'Removed', banned={'view_messages': True}))
        return {'members': people, 'creator': False, 'channel': True, 'own': me['admin'], 'about': 'Las noticias de tecnología del día.',
                'usernames': ['noticiastec'], 'ttl': 0, 'slowmode': 0, 'reactions': 'some', 'photo': True, 'linked': DISCUSSION,
                'defaults': {}, 'invite': 'https://t.me/+NoticiasTec'}
    if peer == FAMILY:
        people = [_member(740, 'Mamá', 'Owner', status='en línea'), _member(741, 'Papá', 'Administrator', status='hace poco'), me,
                  _member(205, 'Elena Martín', status='últ. vez hace 2 horas'), _member(207, 'Gloria', status='hace mucho tiempo')]
        return {'members': people, 'creator': False, 'channel': False, 'own': {}, 'about': '', 'usernames': [], 'ttl': 0,
                'slowmode': 0, 'reactions': 'all', 'photo': False, 'linked': None,
                'defaults': {'change_info': False, 'pin_messages': False}, 'invite': ''}
    people = [_member(750, 'Administración', 'Owner'), me]
    return {'members': people, 'creator': False, 'channel': kind == 'channel' or peer < -1000000000000, 'own': {}, 'about': '',
            'usernames': [], 'ttl': 0, 'slowmode': 0, 'reactions': 'all', 'photo': False,
            'linked': CHANNEL if peer == DISCUSSION else None, 'defaults': {'change_info': False, 'pin_messages': False},
            'invite': ''}


def sample_prefs():
    """Core's prefs.values on a new install (tg_ascii.preferences.DEFAULTS), in the preview's language."""
    from tg_ascii.i18n import get_language
    from tg_ascii.preferences import DEFAULTS
    return dict(copy.deepcopy(DEFAULTS), language=get_language())


def _notify(**changes):
    """Telegram's notification settings of a kind of chat or one chat, as notification_settings.read_settings."""
    return dict({'show_previews': True, 'silent': False, 'stories_muted': False, 'stories_hide_sender': False,
                 'mute_until': None, 'sound': 'default', 'stories_sound': 'default'}, **changes)


def sample_notification_history():
    """Core.api_notification_history's rows, the newest first."""
    now = time.time()
    # As the core keeps them (notification_history.record): where it came from, a digest, and «title: text»
    # only for what was shown.
    rows = [(now - 120, 'in_app', 'live', 'a1', 'Ana García: ¿Quedamos a las 6?'),
            (now - 3600, 'submitted', 'push', 'b2', 'Equipo TeleGraph: Luis: subo la versión'),
            (now - 3700, 'duplicate', 'push', 'b2', ''),
            (now - 86400 * 2, 'received', 'push', 'c3', ''),
            (now - 86400 * 9, 'failed', 'push', 'd4', '')]
    return [{'stamp': stamp, 'phase': phase, 'source': source, 'event': event, 'content': content, 'id': 90 - index}
            for index, (stamp, phase, source, event, content) in enumerate(rows)]


def sample_download_history():
    """MobileDownloads.api_download_history's rows: a file still in the app, one saved to Files, a failure."""
    now = time.time()
    # 4.1: Ana's photo (message 1078), so the history shows its thumbnail.
    return [{'stamp': now - 120, 'peer': 201, 'message_id': 1078, 'name': 'IMG_2041.jpg', 'total': 1_843_200,
             'state': 'ready', 'error': None, 'id': 32, 'job': None, 'saved': 'save_gallery', 'available': False,
             'located': True},
            {'stamp': now - 600, 'peer': 201, 'message_id': 1003, 'name': 'presupuesto.pdf', 'total': 482133,
             'state': 'ready', 'error': None, 'id': 31, 'job': None, 'saved': None, 'available': False, 'located': False},
            {'stamp': now - 7200, 'peer': 202, 'message_id': 2002, 'name': 'fotos-viaje.zip', 'total': 18874368,
             'state': 'ready', 'error': None, 'id': 30, 'job': None, 'saved': 'save', 'available': False, 'located': True},
            {'stamp': now - 86400 * 3, 'peer': -1001000000302, 'message_id': 3001, 'name': 'informe.mp4', 'total': 0,
             'state': 'failed', 'error': 'network', 'id': 29, 'job': None, 'saved': None, 'available': False,
             'located': False}]


def sample_shared(peer, kind):
    """Shared media as Core.api_shared_media shapes it: messages of that kind, newest first."""
    base = 50000 + (abs(peer) % 1000) * 100
    if kind in ('polls',):
        return []
    count = {'photos': 60, 'photos_only': 40, 'videos': 20, 'files': 6, 'audio': 3, 'voice': 4,
             'links': 5, 'gifs': 8}.get(kind, 0)
    items = []
    for index in range(count):
        ident = base + count - index
        minutes = 60 * 9 * (index + 1)
        if kind in ('photos', 'photos_only', 'videos', 'gifs'):
            video = kind == 'videos' or (kind == 'photos' and index % 5 == 2)
            wide = index % 3
            items.append(_message(ident, '', minutes, sender='Ana', visual=True,
                                  kind='video' if video or kind == 'gifs' else 'image',
                                  w=(1280, 960, 720)[wide], h=(960, 1280, 720)[wide], caption=''))
        elif kind == 'files':
            name = ('presupuesto.pdf', 'plano-salon.png', 'notas.txt', 'contrato.docx', 'fotos.zip', 'tabla.xlsx')[index % 6]
            items.append(_message(ident, '[Archivo] ' + name, minutes, sender='Ana', kind='file', filename=name,
                                  size=(48213, 1203112, 812, 90233, 15422881, 30112)[index % 6]))
        elif kind == 'audio':
            items.append(_message(ident, '', minutes, sender='Luis', kind='audio', filename=f'cancion-{index + 1}.mp3',
                                  size=4_200_000, title=('Mañana', 'Verano', 'Lluvia')[index % 3], performer='Grupo X',
                                  duration=210 + index * 7))
        elif kind == 'voice':
            items.append(_message(ident, '', minutes, sender='Ana', kind='audio', voice=True, duration=8 + index * 5))
        elif kind == 'links':
            url = ('https://telegra.ph/novedades', 'https://www.example.com/articulo', 'github.com/telegraph/app',
                   'https://es.wikipedia.org/wiki/Telegrafo', 'https://maps.example.com/sitio')[index % 5]
            items.append(_message(ident, 'Mira esto: ' + url, minutes, sender='Luis'))
    return items


def _pending(key, text, state, error, minutes):
    """Phase 3g: an outbox item as Core.outbox_items shapes it."""
    return {'key': key, 'text': text, 'state': state, 'files': False, 'full': text, 'error': error, 'reply_to': None,
            'created': time.time() - minutes * 60, 'thread_root': None, 'topic_id': None, 'photo_quality': None}


# Phase 3g: what «Reactions» offers (the chat allows all of them).
REACTIONS = ['👍', '👎', '❤️', '🔥', '🥰', '👏', '😁', '🤔', '🤯', '😱', '🤬', '😢', '🎉', '🤩', '🤮', '💩', '🙏', '👌', '🕊',
             '🤡', '🥱', '🥴', '😍', '🐳', '❤️‍🔥', '🌚', '🌭', '💯', '🤣', '⚡', '🍌', '🏆', '💔', '🤨', '😐', '🍓', '🍾', '💋',
             '🖕', '😈', '😴', '😭', '🤓', '👻', '👨‍💻', '👀', '🎃', '🙈', '😇', '😨', '🤝', '✍', '🤗', '🫡', '🎅', '🎄', '☃',
             '💅', '🤪', '🗿', '🆒', '💘', '🙉', '🦄', '😘', '💊', '🙊', '😎', '👾', '🤷‍♂', '🤷', '🤷‍♀', '😡']

# Phase 3h: sticker packs and custom emoji packs (each document: its id and its emoji). «Perros felices» is not
# saved: it comes from Ana's sticker and from searching. Ids are documents', apart from the messages'.
STICKER_PACKS = [
    {'id': '7001', 'title': 'Gatos de oficina', 'emoji': False, 'installed': True,
     'documents': [('8001', '😺'), ('8002', '😹'), ('8003', '😻'), ('8004', '🙀'), ('8005', '😿'), ('8006', '😾')]},
    {'id': '7002', 'title': 'Café y lunes', 'emoji': False, 'installed': True,
     'documents': [('8101', '☕'), ('8102', '😴'), ('8103', '💪'), ('8104', '🎉')]},
    {'id': '7003', 'title': 'Perros felices', 'emoji': False, 'installed': False,
     'documents': [('8201', '🐶'), ('8202', '🐕'), ('8203', '🦴')]},
    {'id': '7101', 'title': 'Caritas', 'emoji': True, 'installed': True,
     'documents': [('8501', '😀'), ('8502', '😎'), ('8503', '🥳'), ('8504', '😍'), ('8505', '🤔'), ('8506', '😴'),
                   ('8507', '👍'), ('8508', '❤️')]},
    {'id': '7102', 'title': 'Corazones', 'emoji': True, 'installed': True,
     'documents': [('8601', '❤️'), ('8602', '💙'), ('8603', '💚'), ('8604', '💛')]},
]


def _custom_spans(custom, text):
    """The custom emoji of a message or draft, as Core.api_send checks them: [start, end, id, alt] in code
    points, each over its own alt text."""
    points, spans = list(text), []
    for item in custom or ():
        start, end, ident, alt = int(item[0]), int(item[1]), str(item[2]), str(item[3])
        if not (0 <= start < end <= len(points)) or ''.join(points[start:end]) != alt or not ident.isdigit():
            raise ValueError('custom emoji')
        spans.append([start, end, ident, alt])
    return spans


FORMAT_STYLES = {'bold', 'italic', 'underline', 'strike', 'spoiler', 'code', 'link', 'quote', 'collapsed_quote'}


def _format_spans(spans, text):
    """Phase 3i: the formatting of a message or draft, as Core.outgoing_format checks it: [start, end, style,
    argument] in code points over the text, a link's address an http(s) or tg one."""
    points, result = len(text), []
    for item in spans or ():
        start, end, style = int(item[0]), int(item[1]), str(item[2])
        argument = str(item[3]) if len(item) > 3 and item[3] is not None else ''
        if not (0 <= start < end <= points) or style not in FORMAT_STYLES:
            raise ValueError('format')
        if style == 'link' and not argument.lower().startswith(('https://', 'http://', 'tg://')):
            raise ValueError('link')
        result.append([start, end, style, argument])
    return result


def _utf16(spans, text):
    """Code point spans as a message's `formats`: UTF-16, as the web's strings count."""
    def at(index):
        return len(text[:index].encode('utf-16-le')) // 2
    return [[at(start), at(end), style, argument] for start, end, style, argument in spans]


def _spans_of(text, *pieces):
    """A sample message's formatting: (words, style[, argument]) over the first time each comes."""
    spans = []
    for piece in pieces:
        words, style = piece[0], piece[1]
        start = text.index(words)
        spans.append([start, start + len(words), style, piece[2] if len(piece) > 2 else ''])
    return _utf16(spans, text)


def sample_history(chat):
    """A made-up conversation that ends in the chat's preview: a long one with Ana (pages to load),
    with a reply, an edited message, reactions, a forward, a photo and a service message."""
    peer, name = chat['id'], chat['name']
    group = chat['kind'] != 'user'
    people = [('Luis', 7101, 1), ('Marta', 7102, 4), ('Sergio', 7103, 6)] if group else [(name, peer, chat['color'])]
    count = 80 if peer == 201 else 14
    messages = []
    for index in range(count):
        ident = 1000 + index
        out = index % 3 == 1
        who, sender_id, color = people[index % len(people)]
        minutes = (count - index) * 37 + int((time.time() - chat['date']) / 60)
        messages.append(_message(ident, CHATTER[index % len(CHATTER)], minutes, out=out, sender=who,
                                 sender_id=sender_id, color=color))
    tail = messages[-6:]
    tail[0].update(reply_to=tail[0]['id'] - 2, text='Eso mismo te iba a decir')
    tail[1].update(edited=True, edited_at=tail[1]['date'] + 60, text='Lo he corregido: nos vemos a las 10')
    tail[2].update(reactions=[['👍', 2, False], ['❤️', 1, True]])
    tail[3].update(forwarded='Noticias de tecnología', text='La 4.0 ya está disponible')
    tail[4].update(kind='image', visual=True, w=1280, h=960, text='', caption='Mira esto')
    if count > 20:  # Ana's: a portrait video, a sticker, a file, a song and a voice message as well
        messages[-12].update(kind='video', visual=True, w=720, h=1280, text='', caption='', filename='video.mp4')
        messages[-9].update(kind='sticker', visual=True, w=512, h=512, text='', caption='', sticker_id='8201')
        messages[-23].update(reactions=[['8508', 3, False], ['🔥', 1, False]])  # a custom emoji reaction
        messages[-15].update(kind='file', text='[Archivo] presupuesto.pdf (48,213 bytes)', filename='presupuesto.pdf', size=48213)
        messages[-17].update(kind='audio', text='', filename='cancion.mp3', size=4_200_000, title='Mañana',
                             performer='Grupo X', duration=210)
        messages[-19].update(kind='audio', text='', voice=True, duration=12)
        messages[-21].update(kind='image', visual=True, w=960, h=1280, text='', caption='La terraza')
        # 4.3 (point 9): an album of four pictures with its text on the second, and one of two of mine.
        for offsets, album, out in (((-29, -28, -27, -26), '9001', False), ((-32, -31), '9002', True)):
            first = messages[offsets[0]]
            for offset, (w, h) in zip(offsets, ((1280, 960), (960, 1280), (1080, 1080), (1280, 720))):
                messages[offset].update(kind='image', visual=True, w=w, h=h, text='', caption='', album=album, out=out,
                                        sender='' if out else first['sender'], sender_id=None if out else first['sender_id'],
                                        color=first['color'], reply_to=None, read=True)
        messages[-28].update(caption='Las fotos de la excursión', reactions=[['😍', 2, False]])
        messages[-32]['caption'] = 'Antes y después'
        # Phase 3i: formatting, links in the words, and quotes (a collapsed one).
        text = ('Recuerda: mañana a las 10 en la sala nueva. Código: ABC-123. Ya no vale el de ayer. '
                'Sorpresa: es su cumpleaños 🎂. Más en la web.')
        messages[-7].update(text=text, formats=_spans_of(text, ('mañana a las 10', 'bold'), ('sala nueva', 'italic'),
                                                         ('ABC-123', 'code'), ('Ya no vale el de ayer.', 'strike'),
                                                         ('Sorpresa', 'underline'), ('es su cumpleaños 🎂', 'spoiler'),
                                                         ('la web', 'link', 'https://telegram.org')))
        messages[-8].update(text='Mira https://telegram.org/blog, escribe a @noticiastec o busca #TeleGraph')
        text = ('Te copio lo que dijo Luis:\nLa versión nativa llega con la 4.0.\nVale, pues esperamos.\n'
                'Notas de la reunión: punto uno, revisar los diseños. Punto dos, probar en tabletas. Punto tres, '
                'medir el arranque. Punto cuatro, traducirlo todo. Punto cinco, preparar la versión. Punto seis, '
                'publicar las notas de la versión.')
        messages[-10].update(text=text, formats=_spans_of(text, ('La versión nativa llega con la 4.0.', 'quote'),
                                                          ('Notas de la reunión' + text.split('Notas de la reunión')[1], 'collapsed_quote')))
    if peer == -1001000000301:  # phase 3f: a poll to vote in and a quiz of mine
        messages[-8].update(kind='poll', poll=_poll('¿Qué diseño usas más?', [('Clásico', 2), ('Moderno', 2), ('Web', 1)]))
        messages[-10].update(kind='poll', poll=_poll('¿En qué año salió Telegram?', [('2011', 1), ('2013', 3), ('2015', 0)],
                                                     quiz=True, correct=[1], creator=True,
                                                     solution='Telegram salió en agosto de 2013.'))
        for item in (messages[-8], messages[-10]):
            item['text'] = _poll_summary(item['poll'])
        # Phase 3j: a bot's question with its buttons.
        messages[-7].update(sender='Bot del tiempo', sender_id=7201, color=3, out=False, text='El tiempo de hoy: ¿qué ciudad?',
                            keyboard=_keyboard(BOT_KEYS))
    if peer == -1001000000302:  # an article to read whole
        messages[-7].update(kind='article', text='La 4.0 nativa, por dentro\nTeleGraph estrena pantallas nativas en iOS y Android.')
        # Phase 3j: each post with its comments in the discussion group.
        for index, item in enumerate(messages):
            if not item['service']:
                item['comments'] = (0, 3, 1, 12, 0, 2, 5)[index % 7]
    if peer == 202:  # phase 3s: a conference invitation (Telegram's service message) to join
        from tg_ascii.i18n import tr
        messages[-3].update(kind='conference', service=True, text='📞 ' + tr('Conference call'), out=False)
    if group:
        messages.insert(2, _message(999, 'Luis se unió al grupo', messages[2]['date'] // 60, service=True))
    last = messages[-1]
    last.update(text=chat['preview'].split(': ', 1)[-1], out=chat['out'], date=chat['date'],
                time=time.strftime('%H:%M', time.localtime(chat['date'])),
                read=chat['status'] == 'read' or not chat['out'])
    last['sender'] = '' if chat['out'] else people[-1][0] if group else name
    return messages


def sample_voice_chats():
    """Phase 3s: what group_call_info answers for each group or channel: the team's call is on (you manage it),
    the channel's is scheduled in two hours (you only follow it), the family has none (you may start one)."""
    return {-1001000000301: {'call_id': 77, 'active': True, 'scheduled': None, 'admin': True, 'subscribed': False,
                             'rtmp': False, 'title': 'Reunión de la 4.0', 'participants_count': 3},
            -1001000000302: {'call_id': 78, 'active': False, 'scheduled': int(time.time()) + 7200, 'admin': False,
                             'subscribed': False, 'rtmp': False, 'title': 'Directo de la semana', 'participants_count': 0},
            -1001000000303: {'call_id': None, 'active': False, 'scheduled': None, 'admin': True, 'subscribed': False,
                             'rtmp': False, 'title': '', 'participants_count': 0}}


def sample_call_history():
    """Phase 3s: Core.api_calls's rows, newest first: answered, missed, video and a conference."""
    from tg_ascii.i18n import tr
    now = int(time.time())
    rows = [(201, 'Ana García', 20, True, False, 312, 'ended', False), (202, 'Bruno Díaz', 95, False, False, None, 'missed', False),
            (203, 'Carmen Ruiz', 60 * 5, True, True, 1260, 'ended', False), (202, 'Bruno Díaz', 60 * 22, True, False, 0, 'busy', True),
            (205, 'Elena Martín', 60 * 27, False, True, 64, 'ended', False), (201, 'Ana García', 60 * 50, False, False, None, 'missed', False),
            (206, 'Fernando Gil', 60 * 24 * 3, True, False, 45, 'ended', False), (204, 'David López', 60 * 24 * 4, False, False, 610, 'ended', False),
            (207, 'Gloria', 60 * 24 * 6, True, False, None, 'declined', False), (208, 'Hugo Navarro', 60 * 24 * 9, False, True, None, 'missed', False),
            (201, 'Ana García', 60 * 24 * 12, True, True, 1800, 'ended', False), (203, 'Carmen Ruiz', 60 * 24 * 20, False, False, 95, 'ended', False)]
    labels = {'missed': 'Missed call', 'busy': 'Line busy', 'declined': 'Call declined'}
    return [{'id': 5000 + index, 'peer': peer, 'name': name, 'date': now - minutes * 60, 'outgoing': outgoing, 'video': video,
             'duration': duration, 'outcome': outcome, 'outcome_label': tr(labels[outcome]) if outcome in labels else '',
             'conference': conference, 'missed': outcome == 'missed'}
            for index, (peer, name, minutes, outgoing, video, duration, outcome, conference) in enumerate(rows)]


def call_frame(kind, token):
    """Phase 3s: a made-up camera picture (base64 JPEG) that moves: someone's (blue) or yours (green)."""
    import base64
    import io
    from PIL import Image, ImageDraw
    width, height = (320, 240) if kind != 'local' else (180, 240)
    colours = {'remote': ((30, 60, 120), (240, 200, 160)), 'local': ((30, 90, 60), (250, 230, 190)),
               'screen': ((235, 235, 240), (60, 90, 200))}
    back, face = colours.get(kind, ((90, 50, 110), (240, 210, 170)))
    image = Image.new('RGB', (width, height), back)
    draw = ImageDraw.Draw(image)
    shift = int(10 * __import__('math').sin(time.time() * 2 + (hash(token) % 7)))
    if kind == 'screen':
        for row in range(5):
            draw.rectangle((20, 30 + row * 40, 300, 50 + row * 40), fill=face if row else (200, 60, 60))
    else:
        draw.ellipse((width // 2 - 45 + shift, 50, width // 2 + 45 + shift, 140), fill=face)
        draw.rectangle((width // 2 - 70 + shift, 150, width // 2 + 70 + shift, height), fill=face)
    out = io.BytesIO()
    image.save(out, format='JPEG', quality=70)
    return base64.b64encode(out.getvalue()).decode()


class PreviewCore:
    def __init__(self, token):
        self.token = token
        self.account = None
        self.locked = False
        self.stage = 'phone'
        self.error = ''
        self.subscribers = set()
        self.qr = None
        self.chats = sample_chats()
        self.histories = {}
        self.shared = {}
        self.saved_states = {}
        self.contact_notes = {}
        self.contact_pictures = {}
        self.card_preferences = {}
        self.card_color_stops = {}
        self.window_layouts = {}
        self.search_history = {}
        self.blocked = {}
        self.drafts = {('account', chat['id'], None): {'text': chat['draft']}
                       for chat in self.chats if chat['draft']}
        # Phase 3g: Hugo has one message that could not be sent and one waiting for the connection.
        self.outbox = {208: [_pending('h1', '¿Te llegó el presupuesto?', 'failed', 'Sin conexión', 47),
                             _pending('h2', 'Te llamo esta tarde', 'waiting', '', 12)]}
        self.transcribing = set()
        # Phase 3h: saved packs, the stickers sent lately and the favourite ones, and the custom emoji reactions used.
        self.packs = copy.deepcopy(STICKER_PACKS)
        self.recent_stickers = ['8003', '8101', '8001']
        self.favourite_stickers = ['8104', '8002']
        self.custom_reactions = ['8508', '8602']
        # Phase 3c: pinned messages (the latest first); Ana has an old one, outside the first page.
        self.pins = {201: [1012]}
        # Phase 3e: each forum's topics, as the core lists them.
        self.topics = {}
        self.next_topic = 100
        # Chats whose cache holds the messages around one that was gone to: opening sends the newest again.
        self.around = set()
        # Phase 3j: each channel post's root in the discussion group (its comments answer it), and back.
        self.roots = {}
        self.posts = {}
        # Phase 3k: each secret chat's key and timer (as secret_info gives them), and each chat's export.
        self.secrets = {}
        self.next_secret = 0
        self.exports = {}
        # Phase 3l: the chat backgrounds (as chat-wallpapers/settings.json), the ones Telegram keeps for each chat,
        # the interface's picture (``background`` on stdin) and each chat's automatic translation with its cache.
        self.walls = {}
        self.chat_themes = {}
        self.cloud_themes = {}
        self.telegram_walls = {}
        self.wall_folder = None
        self.gallery_open = False
        self.interface_picture = None
        # Phase 3p: App logos' own picture (set_logo_photo), as mobile-logos.
        self.logo_photo = None
        # Phase 3q: the stories (sample_stories).
        self.story_groups = sample_stories()
        self.next_story = 90
        self.chat_translations = {}
        self.translated = {}
        # Phase 3m: each group's and channel's members, rights and settings (sample_community), made when first asked.
        self.communities = {}
        # Phase 3n: Settings as Core keeps them (prefs.values and the appearance file), Telegram's notification
        # settings, both histories and the cache.
        self.prefs = sample_prefs()
        self.look_values = {}
        self.notify = {'private': _notify(), 'groups': _notify(), 'channels': _notify(mute_until=2147483647)}
        self.reaction_notify = {'messages': 'all', 'stories': 'contacts', 'poll_votes': 'off', 'show_previews': True,
                                'sound': 'default'}
        self.contacts_joining = True
        self.notification_rows = sample_notification_history()
        self.download_rows = sample_download_history()
        self.cache_bytes = 48 * 1024 * 1024 + 734003
        # Phase 3d: the files waiting to be sent (as Core.staging_path keeps them) and the voice being recorded.
        self.staging = None
        self.voice = None
        # Phase 3f: each chat's messages for later and what went without sound.
        self.scheduled = {}
        self.silent = []
        self.downloads = {}
        self.download_revision = 0
        self.next_id = 5000
        self.custom_look = False
        self.design = 'classic'
        self.archived = sample_archived()
        self.contacts = sample_contacts()
        # Chats found by username or made by a new contact, not (yet) in the list.
        self.extra = []
        self.next_user = 600
        self.next_community = 400
        # 4.0.1: Telegram's folder tag colours (0-6, or None): the tags of the chat list.
        self.folders = [{'id': 2, 'title': 'Personal', 'chats': [900, 201, 202, 203, 205, 206], 'pins': [201],
                         'emojis': [], 'still': False, 'color': 5},
                        {'id': 3, 'title': 'Trabajo', 'chats': [-1001000000301, 201, 204, 207, 208], 'pins': [],
                         'emojis': [], 'still': False, 'color': 1, 'shared': True}]
        # 4.3 point 18: the shared folder «Trabajo» also has a channel and a group you are not in.
        self.folder_unjoined = [{'id': -1001000000401, 'name': 'Diseño TeleGraph', 'kind': 'channel', 'photo': None},
                                {'id': -1001000000402, 'name': 'Pruebas 4.3', 'kind': 'group', 'photo': None}]
        # 4.2: Ajustes › Carpetas (where «All chats» goes, Telegram's folder tags, its recommended folders).
        self.folder_all_chats = 0
        self.folder_tags = True
        # 4.2 point 10: what the camera reads (the command «qrperson» switches to a person's code) and the look of
        # this account's own QR code.
        self.qr_scan = 'tg://login?token=AQIDBAUGBwgJCgsMDQ4PEA'
        self.qr_style = None
        self.folder_suggestions = [
            {'title': 'No leídos', 'description': 'Nuevos mensajes de todos los chats.', 'icon': '✅',
             'rules': {'contacts': True, 'non_contacts': True, 'groups': True, 'broadcasts': True, 'bots': True,
                       'exclude_read': True}, 'include': [], 'exclude': []},
            {'title': 'Personales', 'description': 'Solo mensajes de chats personales.', 'icon': '👤',
             'rules': {'contacts': True, 'non_contacts': True}, 'include': [], 'exclude': []}]
        # Phase 3o: Settings › Cuenta (my profile, the app lock, Siri) and Telegram Premium, and the devices.
        self.pin = '1234'
        self.lock_state = {'enabled': True, 'biometric': False, 'delay': 0, 'biometric_available': True}
        self.me = {'first': 'Alex', 'last': 'Ríos', 'about': 'Con TeleGraph 4.0', 'username': 'alex_preview',
                   'phone': '+34 600 000 001'}
        self.premium = sample_premium()
        self.sessions = sample_sessions()
        self.ttl_days = 183
        self.siri = {201, 202}
        # Phase 3s: the call on now, a group's voice chat, the voice chats of the groups and the history.
        self.phone_call = None
        self.group_call = None
        self.group_people = []
        self.recording = False
        self.serial = 0
        # Phase 3w: the reply tokens of the notices shown (reply_to_notice) and the chat of a tapped
        # Android notification (take_notification_chat).
        self.notices = {}
        self.notification_route = None
        self.voice_chats = sample_voice_chats()
        self.call_history = sample_call_history()

    def snapshot(self, window_account=None):
        from tg_ascii.i18n import get_language, is_rtl
        accounts = [dict(item, current=item['key'] == self.account) for item in ACCOUNTS]
        private = self.locked or (window_account is not None and window_account != self.account)
        return {'stage': self.stage, 'connection': 'online' if self.stage == 'ready' else 'connecting',
                # The language of `strings`, as Core.snapshot.
                'language': get_language(), 'rtl': is_rtl(), 'version': '4.0 (vista previa)', 'system': 'iOS',
                'locked': self.locked, 'lock_enabled': self.lock_state['enabled'], 'lock': dict(self.lock_state),
                'error': '' if private else self.error, 'account': None if private else self.account,
                'accounts': [] if private else accounts, 'settings': {'theme': self.prefs.get('theme')} if private else self.settings_snapshot(),
                'appearance': self.appearance_record() if self.stage == 'ready' and not private else {},
                **({'downloads': self.download_status()} if self.stage == 'ready' and not private and self.downloads else {})}

    # -- downloads (download_manager.MobileDownloads): made-up files that arrive in a few steps ------------
    def download_status(self):
        return {'account': self.account, 'revision': self.download_revision,
                'items': [copy.deepcopy(job) for job in reversed(self.downloads.values())]}

    def publish_download(self, job):
        self.download_revision += 1
        job['revision'] = self.download_revision
        if job['total']:
            job['percent'] = 100 if job['state'] in ('ready', 'opening') else min(99, job['bytes'] * 100 // job['total'])
        self.emit('downloads', self.download_status())

    def download_step(self, ident, attempt):
        job = self.downloads.get(ident)
        if job is None or job['attempt'] != attempt or job['state'] not in ('queued', 'downloading'):
            return
        job['state'] = 'downloading'
        job['bytes'] = min(job['total'], job['bytes'] + max(1, job['total'] // 6))
        if job['bytes'] >= job['total']:
            job['state'] = 'ready'
        self.publish_download(job)
        if job['state'] == 'downloading':
            # TG_PREVIEW_DOWNLOAD_STEP: seconds between steps (a sixth of the file each), to watch a download longer.
            self.later(float(os.environ.get('TG_PREVIEW_DOWNLOAD_STEP') or .4), lambda: self.download_step(ident, attempt))

    async def download_call(self, name, params):
        await asyncio.sleep(.1)
        if params.get('account') != self.account:
            raise ValueError('The active account changed.')
        if name == 'download_status':
            return self.download_status()
        if name == 'download_start':
            peer, message = int(params['peer']), int(params['id'])
            for job in self.downloads.values():
                if (job['peer'], job['message_id']) == (peer, message):
                    return copy.deepcopy(job)
            found = self.message(peer, message)
            ident = 'd%d' % (len(self.downloads) + 1)
            name = params.get('name') or found.get('filename') or ('foto-%d.jpg' % message if found.get('visual') else 'archivo')
            job = {'id': ident, 'account': self.account, 'peer': peer, 'message_id': message, 'name': name,
                   'state': 'queued', 'bytes': 0, 'total': found.get('size') or 2_400_000, 'percent': 0, 'error': None,
                   'attempt': 1, 'revision': 0, 'started_revision': self.download_revision + 1, 'action': None}
            self.downloads[ident] = job
            self.publish_download(job)
            self.later(.3, lambda: self.download_step(ident, 1))
            return copy.deepcopy(job)
        job = self.downloads.get(params.get('id'))
        if job is None:
            raise LookupError('download')
        if name == 'download_pause':
            job['state'] = 'paused'
        elif name == 'download_resume':
            job['state'] = 'downloading'
            self.later(.3, lambda: self.download_step(job['id'], job['attempt']))
        elif name == 'download_cancel':
            job['state'], job['bytes'] = 'cancelled', 0
        elif name == 'download_retry':
            job.update(state='queued', bytes=0, error=None, attempt=job['attempt'] + 1)
            attempt = job['attempt']
            self.later(.3, lambda: self.download_step(job['id'], attempt))
        elif name in ('download_dismiss', 'download_delete'):
            self.downloads.pop(job['id'], None)
            self.download_revision += 1
            self.emit('downloads', self.download_status())
            return {'removed': True, 'id': job['id']}
        elif name == 'download_open':
            if job['state'] != 'ready':
                raise ValueError('The download is not ready.')
            job['state'], job['action'] = 'opening', params.get('action')
            self.publish_download(job)
            await asyncio.sleep(.6)
            print('download_open: the app would %s %s now' % (params.get('action'), job['name']), flush=True)
            job['state'] = 'ready'
            self.publish_download(job)
            return {'opened': True}
        else:
            raise LookupError(name)
        self.publish_download(job)
        return copy.deepcopy(job)

    def look(self):
        """The default look (dark palette, defaults of Personalization), or after `look` a personalised
        one: accent colour, round corners, icons, solid separators, compose action, left swipe archives, right swipe opens the profile."""
        from tg_ascii_mobile.native_ui import interface_look
        values, appearance = dict(self.prefs), dict(self.look_values)
        if self.custom_look:
            values.update({'accent_color': '#ffb000', 'button_radius': 14, 'menu_radius': 18, 'bubble_radius': 16,
                           'bubble_out_color': '#2f5bd8'})
            appearance.update({'swipe_left': 'archive', 'swipe_right': 'profile', 'presentation': {
                'controls': 'icons', 'separators': 'solid', 'primary_action': 'compose', 'header_alignment': 'center',
                'list_title': 'Mis chats', 'row_height': 84, 'preview_lines': 2, 'show_online': False,
                'title_color': '#ffd27a', 'badge_color': '#ff8a3d', 'avatar_size': 44},
                'effects': {'button_border': 2, 'menu_border': 2, 'text_uppercase': True,
                            'text_underline': 2, 'text_underline_color': '#ff8a3d'},
                'native': {'material': 'translucent', 'motion': 'fast', 'floating_button': False}})
        appearance = dict(appearance, background=self.interface_picture.name if self.interface_picture else '',
                          dim=appearance.get('dim', 55))
        if not self.custom_look:
            appearance['presentation'] = self.presentation_values()
        # Core.watch_appearance: the palette, the name, the size and the switches; then interface_look.
        theme = 'light' if values.get('theme') == 'light' else 'dark'
        look = dict({'bg': '#f4f8f3', 'panel': '#ffffff', 'text': '#14532d', 'muted': '#4a6854', 'strong': '#0b4521'}
                    if theme == 'light' else {'bg': '#08100c', 'panel': '#0e1b13', 'text': '#8cf5a6', 'muted': '#80a98c',
                                              'strong': '#bdffcd'})
        text, background = values.get('text_color') or '', values.get('background_color') or ''
        if text:
            look['text'] = look['strong'] = text
        if background:
            look['bg'] = background
        if text or background:
            blend = lambda a, b, weight: '#%02x%02x%02x' % tuple(
                round(x + (y - x) * weight) for x, y in zip(*([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))))
            look['panel'] = blend(look['bg'], look['text'], .05)
            look['muted'] = blend(look['bg'], look['text'], .70)
        if values.get('accent_color'):
            look['strong'] = values['accent_color']
        effects = appearance.get('effects') or {}
        look.update(name=values.get('app_display_name') or 'TeleGraph',
                    bold=bool(effects.get('text_bold')), italic=bool(effects.get('text_italic')), font=appearance.get('font', ''),
                    reduce_animations=bool(values.get('reduce_animations')), theme=values.get('theme') or 'dark')
        from tg_ascii.color_gradients import gradients
        from tg_ascii_mobile import color_stops
        if paints := gradients(values, theme == 'light'):
            look['gradients'] = color_stops.with_stops(paints, appearance.get('color_stops', {}))
        look.update(interface_look(values, appearance, theme))
        look['bubbles'] = self.custom_look or bool(values.get('bubbles'))
        look['design'] = self.design
        look['brand_logo'] = self.brand_logo(appearance.get('brand_logo'))
        return look

    def designs(self):
        return {'current': self.design, 'designs': catalogue.listing('iOS', True), 'visiting': False}

    def emit(self, kind, data):
        if self.locked and kind not in ('stage', 'connection', 'lock'):
            return
        text = json.dumps({'type': kind, 'data': data, 'account': None if self.locked else self.account}, ensure_ascii=False)
        for queue in tuple(self.subscribers):
            account = getattr(queue, 'window_account', None)
            if kind == 'companion_export_request' and account is not None:
                continue
            inactive = account is not None and account != self.account
            if (kind == 'lock' and self.locked) or (kind == 'stage' and inactive):
                while not queue.empty():
                    queue.get_nowait()
            if inactive:
                if kind in ('stage', 'lock'):
                    queue.put_nowait(json.dumps({'type': kind, 'data': self.snapshot(account) if kind == 'stage' else data,
                                                 'account': None}))
            else:
                queue.put_nowait(text)

    def set_stage(self, stage):
        self.stage = stage
        if stage == 'ready':
            for chat in self.chats + self.archived:
                chat['draft'] = self.drafts.get((self.account, chat['id'], None), {}).get('text', '')
        self.emit('stage', self.snapshot())

    def find(self, peer):
        for chat in self.chats + self.archived + self.extra:
            if chat['id'] == peer:
                return chat
        if peer == DISCUSSION:  # phase 3j: the channel's discussion group, outside the list
            chat = _chat(DISCUSSION, 'Noticias de tecnología · Debate', '', 0, kind='group', link=True)
            self.extra.append(chat)
            self.histories.setdefault(DISCUSSION, [])
            return chat
        for contact in self.contacts:
            if contact['id'] == peer:
                chat = _chat(peer, contact['name'], '', 0)
                self.extra.append(chat)
                return chat
        raise ValueError('chat')

    def new_community(self, title, kind, forum=False):
        """A group or channel just created: it arrives at the top of the list."""
        self.next_community += 1
        chat = _chat(-1001000000000 - self.next_community, title, '', 0, kind=kind)
        chat['forum'] = forum
        self.chats.append(chat)
        self.reorder()
        self.emit_chats()
        return chat

    # -- phase 3m: members and administration of groups and channels (Core.api_members, api_member, api_group_change...)
    def community(self, peer):
        peer = int(peer)
        if peer not in self.communities:
            self.communities[peer] = sample_community(peer, self.find(peer)['kind'])
        return self.communities[peer]

    def community_can(self, community, right):
        return community['creator'] or bool(community['own'].get(right))

    def community_rights(self, peer):
        """What Core.api_profile says the account may change (profile_details.profile_fields)."""
        chat, community = self.find(peer), self.community(peer)
        group = chat['kind'] == 'group'
        can = lambda right: self.community_can(community, right)
        rights = {'can_edit_info': can('change_info') or group and community['defaults'].get('change_info', True),
                  'can_change_username': community['channel'] and community['creator'],
                  'can_set_ttl': can('delete_messages'), 'can_ban': can('ban_users'),
                  'can_manage_reactions': can('change_info'), 'can_invite': can('invite_users'),
                  'can_view_members': group or can('ban_users') or can('invite_users')}
        return rights

    def community_profile(self, data):
        peer = data['id']
        chat, community = self.find(peer), self.community(peer)
        rights = self.community_rights(peer)
        people = [item for item in community['members'] if item['role'] != 'Removed']
        admins = [item for item in people if item['role'] in ('Owner', 'Administrator')]
        online = sum(1 for item in people if item['status'] == 'en línea')
        data.update(rights=rights, creator=community['creator'], forum=bool(chat.get('forum')),
                    add_admins=self.community_can(community, 'add_admins'),
                    can_add_members=rights['can_invite'] or data['kind'] == 'group' and community['defaults'].get('invite_users', True),
                    can_link_discussion=data['kind'] == 'channel' and rights['can_edit_info'],
                    is_channel=community['channel'], ttl=community['ttl'], slowmode=community['slowmode'],
                    linked_chat=community['linked'], reactions=community['reactions'], has_photo=community['photo'],
                    permissions={key: community['defaults'].get(key, True) for key in self.permission_keys()},
                    about=community['about'], usernames=list(community['usernames']), members=len(people), admins=len(admins),
                    online=online)
        if peer != CHANNEL:
            data['link'] = community['invite']
        data['status'] = '%d miembros, %d en línea' % (len(people), online) if data['kind'] == 'group' else \
            '%s suscriptores' % format(12840 + len(people), ',').replace(',', '.')
        return data

    @staticmethod
    def permission_keys():
        from tg_ascii.profile_details import PERMISSIONS
        return list(PERMISSIONS)

    def community_member(self, peer, user):
        community = self.community(peer)
        found = next((item for item in community['members'] if item['id'] == int(user)), None)
        if found is None:
            raise ValueError('member')
        return community, found

    def member_details(self, peer, user):
        """Core.api_member: the member's role, what the account may do with them and their rights."""
        from types import SimpleNamespace
        from tg_ascii.community_management import admin_fields
        from tg_ascii.i18n import tr
        from tg_ascii.profile_details import PERMISSIONS
        community, found = self.community_member(peer, user)
        chat = self.find(peer)
        admin = found['role'] == 'Administrator'
        protected = found['role'] == 'Owner' or found['id'] == 101
        editable = not protected and (community['creator'] or not admin)
        fields = admin_fields(SimpleNamespace(megagroup=chat['kind'] == 'group', forum=bool(chat.get('forum')))) \
            if community['channel'] else {}
        can_ban = editable and not admin and self.community_can(community, 'ban_users')
        return {'role': found['role'], 'rank': found['rank'],
                'can_admin': editable and self.community_can(community, 'add_admins') and (community['channel'] or community['creator']),
                'can_ban': can_ban, 'basic': not community['channel'],
                'can_restrict': can_ban and community['channel'] and chat['kind'] == 'group',
                'admin_rights': [[key, tr(label), bool(found['admin'].get(key)), community['creator'] or bool(community['own'].get(key))]
                                 for key, label in fields.items()],
                'permissions': [[key, tr(label), not found['banned'].get(key)] for key, label in PERMISSIONS.items()],
                'until': found['until']}

    def community_call(self, name, peer, params):
        """Phase 3m: a group's or channel's members, its management and its linked chats; None for other names."""
        from tg_ascii.i18n import tr
        refused = PermissionError(tr('Telegram does not allow this action for your account.'))
        if name == 'members':
            community = self.community(peer)
            query = str(params.get('query') or '').strip().casefold()
            mode = params.get('mode') or 'members'
            if params.get('admins'):
                people = [item for item in community['members'] if item['role'] in ('Owner', 'Administrator')]
            else:
                wanted = {'restricted': ('Restricted',), 'removed': ('Removed',)}.get(mode, ('Owner', 'Administrator', 'Member', 'Restricted'))
                people = [item for item in community['members'] if item['role'] in wanted and query in item['name'].casefold()]
            offset = int(params.get('offset') or 0)
            page = people[offset:offset + 50]
            return {'items': [{key: item[key] for key in ('id', 'name', 'role', 'rank', 'status')} for item in page],
                    'next': offset + len(page), 'more': bool(page) and offset + len(page) < len(people)}
        if name == 'member':
            return self.member_details(peer, params.get('user'))
        if name == 'member_admin':
            details = self.member_details(peer, params.get('user'))
            if not details['can_admin']:
                raise refused
            _community, found = self.community_member(peer, params.get('user'))
            changes = params.get('changes') or {}
            if details['basic']:
                found['role'] = 'Administrator' if changes.get('administrator') else 'Member'
            else:
                found['admin'].update({key: bool(value) for key, value in changes.items()})
                found['role'] = 'Administrator' if any(found['admin'].values()) else 'Member'
                if params.get('rank') is not None:
                    found['rank'] = str(params['rank'])[:16]
            if found['role'] == 'Member':
                found['rank'] = ''
            return True
        if name == 'member_restrict':
            details = self.member_details(peer, params.get('user'))
            if not details['can_ban']:
                raise refused
            community, found = self.community_member(peer, params.get('user'))
            action, duration = params.get('action') or 'restrict', params.get('duration')
            until = int(time.time()) + int(duration) if duration else None
            if details['basic'] and action != 'remove':
                raise ValueError(tr('This action requires a supergroup.'))
            if action == 'restrict':
                found['banned'].update({key: not allowed for key, allowed in (params.get('changes') or {}).items()})
                found['role'] = 'Restricted' if any(found['banned'].values()) else 'Member'
                found['until'] = until if found['role'] == 'Restricted' else None
            elif action == 'ban':
                found.update(role='Removed', banned={'view_messages': True}, until=until, admin={}, rank='')
            elif action == 'unban' and found['role'] == 'Restricted':
                found.update(role='Member', banned={}, until=None)
            else:
                community['members'].remove(found)
            return True
        if name == 'community_permissions':
            from tg_ascii.profile_details import PERMISSIONS
            community = self.community(peer)
            if self.find(peer)['kind'] != 'group' or not self.community_can(community, 'ban_users'):
                raise refused
            return [[key, tr(label), community['defaults'].get(key, True)] for key, label in PERMISSIONS.items()]
        if name == 'group_change':
            community, chat = self.community(peer), self.find(peer)
            field, value = params.get('field'), params.get('value')
            if field == 'title':
                if not str(value or '').strip():
                    raise ValueError(tr('Invalid chat title.'))
                chat['name'] = str(value).strip()
                self.emit_chats()
            elif field == 'about':
                community['about'] = str(value or '')
            elif field == 'username':
                community['usernames'] = [str(value).strip().lstrip('@')] if str(value or '').strip() else []
            elif field == 'photo':
                key = params.get('key')
                if key:
                    self.attachment_call('discard_files', None, {'keys': [key]})
                community['photo'] = bool(key)
            elif field in ('ttl', 'slowmode'):
                community[field] = int(value or 0)
            elif field == 'reactions':
                community['reactions'] = str(value)
            elif field == 'permissions':
                community['defaults'].update({key: bool(allowed) for key, allowed in (value or {}).items()})
            elif field == 'invite':
                community['invite'] = 'https://t.me/+' + ''.join(random.choice('ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789')
                                                                 for _ in range(16))
                return {'link': community['invite']}
            else:
                raise ValueError(field)
            return True
        if name == 'members_add':
            community = self.community(peer)
            users = [int(item) for item in params.get('users') or []]
            if not users:
                raise ValueError(tr('Selecciona participantes en la lista.'))
            present = {item['id'] for item in community['members'] if item['role'] != 'Removed'}
            missing = 0
            for ident in users:
                contact = next((item for item in self.contacts if item['id'] == ident), None)
                if ident == 213:  # Laura's privacy does not let others add her
                    missing += 1
                elif contact and ident not in present:
                    community['members'].append(_member(ident, contact['name'], status=contact['status']))
            return {'missing': missing}
        if name == 'discussion_groups':
            community = self.community(peer)
            if self.find(peer)['kind'] != 'channel' or not self.community_can(community, 'change_info'):
                raise refused
            linked = community['linked']
            return {'linked': None if linked is None else -1000000000000 - linked,
                    'items': [{'id': DISCUSSION, 'name': 'Noticias de tecnología · Debate', 'basic': False},
                              {'id': TEAM, 'name': self.find(TEAM)['name'], 'basic': False},
                              {'id': 301, 'name': 'Antiguo grupo', 'basic': True}]}
        if name == 'set_discussion':
            community = self.community(peer)
            linked = community['linked']
            if (None if linked is None else -1000000000000 - linked) != params.get('expected'):
                raise ValueError(tr('The linked discussion changed. Reopen this panel.'))
            group = params.get('group')
            community['linked'] = int(group) if group else None
            return True
        if name == 'forum_toggle':
            chat = self.find(peer)
            if not self.community(peer)['creator']:
                raise refused
            chat['forum'] = bool(params.get('enabled'))
            self.emit_chats()
            return copy.deepcopy(chat)
        return None

    # -- phase 3n: Settings (Core.api_settings, api_appearance, the notification settings, both histories, app data) --
    SETTINGS_KEYS = ('language', 'theme', 'font_size', 'enter_send', 'offline_copy', 'ascii_text', 'show_seconds',
                     'notifications', 'notify_preview', 'bubbles', 'compact', 'ask_account_startup', 'animated_emoji',
                     'reduce_animations', 'notify_sound', 'notify_active', 'inline_media', 'local_pins',
                     'history_retention_days', 'app_display_name', 'bubble_in_color', 'bubble_out_color', 'accent_color',
                     'bubble_in_end_color', 'bubble_out_end_color', 'accent_end_color',
                     'text_color', 'background_color', 'bubble_radius', 'button_radius', 'menu_radius')

    def settings_snapshot(self):
        """Core.settings_snapshot."""
        from tg_ascii.preferences import FONT_SIZE_RANGE, RADIUS_RANGE
        from tg_ascii_mobile.core import mobile_features
        snapshot = {key: self.prefs.get(key) for key in self.SETTINGS_KEYS}
        snapshot.update(font_min=FONT_SIZE_RANGE[0], font_max=FONT_SIZE_RANGE[1], radius_max=RADIUS_RANGE[1],
                        photo_previews=self.prefs.get('photo_previews', True))
        snapshot['advanced_features'] = mobile_features(self.prefs)
        snapshot['quick_reaction'] = str((self.prefs.get('mobile_quick_reactions') or {}).get(self.account)
                                         or self.prefs.get('quick_reaction') or '👍')
        return snapshot

    def save_settings(self, values):
        """Core.api_settings: the known keys only; Complex features on unless turned off."""
        from tg_ascii.i18n import LANGUAGES, set_language
        from tg_ascii.preferences import FONT_SIZE_RANGE
        from tg_ascii_mobile.core import MOBILE_FEATURES, MOBILE_FEATURES_OFF
        snapshot = self.settings_snapshot()
        changes = {key: value for key, value in (values or {}).items()
                   if key in snapshot and key not in ('advanced_features', 'font_min', 'font_max', 'radius_max')}
        if 'language' in changes and changes['language'] not in LANGUAGES:
            raise ValueError('language')
        if 'font_size' in changes:
            changes['font_size'] = max(FONT_SIZE_RANGE[0], min(FONT_SIZE_RANGE[1], int(changes['font_size'])))
        if isinstance((values or {}).get('advanced_features'), dict):
            stored = dict(self.prefs.get('mobile_features') or {})
            stored.update({key: value for key, value in values['advanced_features'].items()
                           if key in MOBILE_FEATURES + MOBILE_FEATURES_OFF and type(value) is bool})
            changes['mobile_features'] = stored
        self.prefs.update(changes)
        if 'color_stops' in self.look_values:
            from tg_ascii_mobile.color_stops import reconcile
            reconcile(self.look_values, self.prefs)
        set_language(self.prefs['language'])
        self.emit('settings', self.settings_snapshot())
        return self.settings_snapshot()

    def save_look(self, values):
        """Core.api_appearance: what the native settings change in the appearance file."""
        from tg_ascii_mobile.native_ui import native_options
        from tg_ascii_mobile.presentation import validated
        look = self.look_values
        # Core.save_appearance stores the whole appearance: the navigation shown and native options without 4.0.1's own.
        look['presentation'] = self.presentation_values()
        look['native'] = native_options(look.get('native'))
        if 'dim' in values:
            look['dim'] = max(0, min(100, int(values['dim'])))
        for key in ('swipe_left', 'swipe_right'):
            if values.get(key) in ('none', 'menu', 'read', 'archive', 'pin', 'mute', 'profile', 'folders'):
                look[key] = values[key]
        if values.get('layout') in ('auto', 'single', 'double'):
            look['layout'] = values['layout']
        if 'side_width' in values:  # phase 4a: the divider between the list and the chat (Core.api_appearance)
            look['side_width'] = max(0, min(4000, int(values['side_width'] or 0)))
        if isinstance(values.get('font'), str):
            look['font'] = values['font']
        for key in ('watch_own', 'native_dialogs', 'keep_connected', 'background_sync'):
            if key in values:
                look[key] = bool(values[key])
        if isinstance(values.get('brand_logo'), dict):  # phase 3p: App logos › Apply
            look['brand_logo'] = self.brand_logo(values['brand_logo'])
            self.logo_photo = None
            if values.get('apply_native_logo'):
                logo = look['brand_logo']
                print(f"apply_native_logo: the app would change its icon now ({logo['variant']}, {logo['color']}, "
                      f"{logo['theme']})", flush=True)
        if values.get('brand_photo') == '':
            self.logo_photo = None
        if isinstance(values.get('effects'), dict):
            look['effects'] = {**look.get('effects', {}), **values['effects']}
        if isinstance(values.get('native'), dict):
            look['native'] = native_options({**look.get('native', {}), **values['native']})
        motion = look['presentation'].get('animate_color_stops', False)
        if isinstance(values.get('presentation'), dict):
            look['presentation'] = validated(values['presentation'])
        if isinstance(values.get('presentation_changes'), dict):  # 5.1.1 (2): the archive's row hidden or shown
            look['presentation'] = validated({**look['presentation'], **values['presentation_changes']})
        if look['presentation'].get('animate_color_stops', False) != motion:
            look['presentation']['color_motion_exceptions'] = ''
        if 'color_stops' in values or 'color_stops' in look:
            from tg_ascii_mobile import color_stops
            patch = values.get('color_stops', {})
            if isinstance(patch, dict) and any(k.startswith('e:') for k in patch):
                look.setdefault('effects', {})
            changes = color_stops.edit(look, patch)
            self.prefs.update(changes)
            color_stops.reconcile(look, self.prefs)
            if changes:
                self.emit('settings', self.settings_snapshot())
        return self.appearance_record()

    def reset_settings(self, scope):
        """settings_reset.reset_settings: this section's preferences and appearance back at their defaults."""
        from tg_ascii.i18n import set_language
        from tg_ascii.preferences import DEFAULTS
        from tg_ascii_mobile.settings_reset import APPEARANCE_LOOK, APPEARANCE_PREFS, CUSTOMIZATION_LOOK, CUSTOMIZATION_PREFS
        if scope not in ('appearance', 'customization', 'all'):
            raise ValueError('Invalid settings scope.')
        keys = DEFAULTS if scope == 'all' else APPEARANCE_PREFS if scope == 'appearance' else CUSTOMIZATION_PREFS
        self.prefs.update({key: copy.deepcopy(DEFAULTS[key]) for key in keys if key in DEFAULTS})
        if scope == 'all':
            self.look_values = {}
            self.custom_look = False
        else:
            for key in APPEARANCE_LOOK if scope == 'appearance' else CUSTOMIZATION_LOOK:
                self.look_values.pop(key, None)
            if scope == 'customization':
                self.custom_look = False
            if 'color_stops' in self.look_values:
                prefixes = ('s:', 'p:') if scope == 'appearance' else ('e:',)
                self.look_values['color_stops'] = {key: colors for key, colors in self.look_values['color_stops'].items()
                                                   if not key.startswith(prefixes)}
        if scope in ('customization', 'all'):
            self.card_color_stops.pop(self.account, None)
        set_language(self.prefs['language'])
        self.emit('settings', self.settings_snapshot())
        return {'settings': self.settings_snapshot(), 'appearance': self.appearance_record()}

    def history_range(self, rows, params):
        """«Delete by period»: a preset or [start, end]; what stays."""
        now = time.time()
        if params.get('period'):
            spans = {'hour': 3600, 'day': 86400, 'week': 86400 * 7, 'month': 86400 * 28}
            if params['period'] == 'all':
                return []
            if params['period'] not in spans:
                raise ValueError('period')
            start, end = now - spans[params['period']], now
        else:
            start, end = float(params['start']), float(params['end'])
            if end < start:
                raise ValueError('period')
        return [row for row in rows if not start <= row['stamp'] <= end]

    async def account_edit_call(self, name, params):
        """4.1 point 15: «Edit profile» (AccountEditor); None for other names."""
        from tg_ascii_mobile.account_edit import EMOJI_BACKGROUNDS, PRIVACY_BASES
        calls = ('account_details', 'save_account', 'set_birthday', 'set_profile_privacy', 'my_channels',
                 'set_personal_channel', 'set_automation', 'set_my_photo', 'emoji_photo_options', 'emoji_photo_emoji',
                 'set_emoji_photo', 'delete_my_photo', 'set_style', 'style_gifts', 'style_icons')
        if name not in calls:
            return None
        if params.get('account') not in (None, self.account):
            raise ValueError('The active account changed.')
        edit = self.__dict__.setdefault('account_edit', {
            'birthday': {'day': 25, 'month': 11, 'year': 1990}, 'personal_channel': None, 'automation': None,
            'privacy': {'about': {'base': 'Everyone', 'exceptions': False}, 'birthday': {'base': 'Contacts only', 'exceptions': False}},
            'photo': False, 'name_style': {'color': 5, 'background_emoji_id': None, 'collectible': None, 'colors': None},
            'profile_style': {'color': 3, 'background_emoji_id': None, 'collectible': None, 'colors': None}})
        channels = [{'id': '-1001777000001', 'name': 'Diario de TeleGraph', 'username': 'telegraph_diario'}]

        def details():
            return {**{key: self.me.get(key, '') for key in ('first', 'last', 'about', 'username')},
                    'phone': '34600111222', 'premium': self.account in PREMIUM, **copy.deepcopy(edit)}
        await asyncio.sleep(.3)
        if name == 'save_account':
            for key in ('first', 'last', 'about', 'username'):
                self.me[key] = str(params.get(key, self.me.get(key, ''))).strip()
            self.me['username'] = self.me['username'].lstrip('@')
        elif name == 'set_birthday':
            edit['birthday'] = None if params.get('day') is None else {
                'day': int(params['day']), 'month': int(params['month']), 'year': int(params['year']) if params.get('year') else None}
        elif name == 'set_profile_privacy':
            if params.get('field') not in edit['privacy'] or params.get('base') not in PRIVACY_BASES:
                raise ValueError('Invalid privacy setting')
            edit['privacy'][params['field']] = {'base': params['base'], 'exceptions': False}
        elif name == 'my_channels':
            return channels
        elif name == 'set_personal_channel':
            edit['personal_channel'] = next(({'id': item['id'], 'name': item['name']} for item in channels
                                             if item['id'] == str(params.get('peer'))), None)
        elif name == 'set_automation':
            bot = str(params.get('username') or '').strip().lstrip('@')
            if bot and not bot.lower().endswith('bot'):
                raise ValueError('Choose a bot')
            edit['automation'] = {'id': '9001', 'name': bot, 'username': bot} if bot else None
        elif name in ('set_my_photo', 'set_emoji_photo'):
            edit['photo'] = True
            # 4.1: what the last photo was made of, as the test of the «Stickers» tab reads it.
            edit['photo_from'] = 'sticker' if params.get('sticker') else 'emoji' if name == 'set_emoji_photo' else 'picture'
        elif name == 'delete_my_photo':
            edit['photo'] = False
        elif name == 'emoji_photo_options':
            return {'backgrounds': [list(colours) for colours in EMOJI_BACKGROUNDS]}
        elif name in ('emoji_photo_emoji', 'style_icons'):
            emoji = [document for pack in STICKER_PACKS if pack['emoji'] for document in pack['documents']]
            return [{'id': ident, 'emoji': alt, 'animated': False, 'video': False} for ident, alt in emoji]
        elif name == 'style_gifts':
            return []
        elif name == 'set_style':
            key = 'profile_style' if params.get('field') == 'profile_color' else 'name_style'
            edit[key] = {'color': params.get('color'), 'background_emoji_id': params.get('background_emoji'),
                         'collectible': params.get('collectible'), 'colors': None}
        return details()

    async def account_call(self, name, params):
        """Phase 3o: «Cuenta», «Telegram Premium» and «Dispositivos»; None for other names."""
        from tg_ascii.i18n import tr
        if name in ('my_profile', 'save_my_profile'):
            await asyncio.sleep(.3)
            if name == 'save_my_profile':
                for key in ('first', 'last', 'about', 'username'):
                    self.me[key] = str(params.get(key, self.me[key]))
                self.me['username'] = self.me['username'].strip().lstrip('@')
            return dict(self.me)
        if name == 'lock_info':
            return dict(self.lock_state)
        if name == 'lock_set':
            if self.lock_state['enabled'] and params.get('current') != self.pin:
                raise ValueError(tr('Incorrect app password.'))
            if len(str(params.get('pin', ''))) < 4:
                raise ValueError(tr('PIN o contraseña') + ': 4+')
            self.pin = str(params['pin'])
            self.lock_state['enabled'] = True
            return dict(self.lock_state)
        if name == 'lock_options':
            if not self.lock_state['enabled']:
                raise ValueError('lock')
            if params.get('biometric') is not None:
                self.lock_state['biometric'] = bool(params['biometric'])
            if params.get('delay') is not None and int(params['delay']) in (0, 60, 300, 3600):
                self.lock_state['delay'] = int(params['delay'])
            return dict(self.lock_state)
        if name == 'lock_remove':
            if params.get('pin') != self.pin:
                raise ValueError(tr('Incorrect app password.'))
            self.lock_state['enabled'] = False
            self.lock_state['biometric'] = False
            return dict(self.lock_state)
        if name == 'lock_now':
            if not self.lock_state['enabled']:
                return False
            self.locked = True
            self.emit('lock', True)
            return True
        if name in ('alias', 'account_reorder', 'logout', 'account_add'):
            return self.account_change(name, params)
        if name == 'siri_chats':
            if params.get('account') != self.account:
                raise PermissionError('Open and unlock the active account.')
            peers = params.get('peers')
            if peers is None:
                return [{'id': chat['id'], 'name': chat['name'], 'selected': chat['id'] in self.siri}
                        for chat in self.chats if chat['name'] and not chat.get('secret')]
            self.siri = set(peers)
            print('siri_chats: %d chats for Siri' % len(self.siri), flush=True)
            return True
        answer = await self.account_edit_call(name, params)
        if answer is not None:
            return answer
        if name == 'premium_settings':
            await asyncio.sleep(.4)
            return copy.deepcopy(self.premium)
        if name == 'set_emoji_status':
            await asyncio.sleep(.2)
            if params.get('id'):
                until = time.time() + int(params['duration']) if params.get('duration') else None
                self.premium['emoji_status'] = {'id': str(params['id']), 'until': until}
            else:
                self.premium['emoji_status'] = None
            return copy.deepcopy(self.premium)
        if name == 'set_color':
            if params.get('field') not in ('name_color', 'profile_color'):
                raise ValueError(params.get('field'))
            color = params.get('color')
            self.premium[params['field']] = None if color is None else int(color)
            return copy.deepcopy(self.premium)
        if name == 'global_privacy':
            self.premium['privacy'].update({key: bool(value) for key, value in (params.get('changes') or {}).items()
                                            if key in self.premium['privacy']})
            return copy.deepcopy(self.premium)
        if name == 'devices':
            await asyncio.sleep(.4)
            return {'sessions': copy.deepcopy(self.sessions), 'ttl_days': self.ttl_days}
        if name == 'device_end':
            self.sessions = [item for item in self.sessions if item['hash'] != str(params.get('hash')) or item['current']]
            return True
        if name == 'devices_end_others':
            self.sessions = [item for item in self.sessions if item['current']]
            return True
        if name == 'devices_ttl':
            self.ttl_days = int(params['days'])
            return True
        if name == 'device_flags':
            for item in self.sessions:
                if item['hash'] == str(params.get('hash')):
                    for key in ('calls', 'secret_chats'):
                        if params.get(key) is not None:
                            item[key] = bool(params[key])
            return True
        if name == 'scan_qr':
            # The camera would read another device's login code (or, after «qrperson», Bruno's QR code).
            await asyncio.sleep(.5)
            return {'text': self.qr_scan, 'login': self.qr_scan.startswith('tg://login')}
        if name in ('qr_code', 'set_qr_style', 'qr_gifts', 'qr_export', 'qr_person'):
            return await self.qr_call(name, params)
        if name == 'scan_qr_photo':
            return {'text': '', 'login': False}
        if name == 'approve_login':
            print('approve_login: %s' % params.get('url'), flush=True)
            return True
        return None

    def account_change(self, name, params):
        """An alias, a new order, signing out or adding an account (as Core: the list, or a new login)."""
        if name == 'alias':
            for item in ACCOUNTS:
                if item['key'] == params.get('key'):
                    item['alias'] = str(params.get('alias') or '').strip()
        elif name == 'account_reorder':
            order = list(params.get('keys') or [])
            ACCOUNTS.sort(key=lambda item: order.index(item['key']) if item['key'] in order else len(order))
        elif name == 'logout':
            print('logout: the app would sign out of «%s» now' % params.get('key'), flush=True)
            return True
        elif name == 'account_add':
            print('account_add: the app would start a new sign-in now', flush=True)
            return 'phone'
        accounts = [dict(item, current=item['key'] == self.account) for item in ACCOUNTS]
        self.emit('accounts', accounts)
        return accounts

    def settings_call(self, name, params):
        """Phase 3n: Settings' own calls; None for other names."""
        from tg_ascii.i18n import tr
        # 4.3 point 23: each account's own notification switches.
        if name in ('account_notifications', 'set_account_notifications'):
            own = self.__dict__.setdefault('account_notify', {})
            if name == 'set_account_notifications':
                own.setdefault(params['account'], {})[params['name']] = bool(params['value'])
            defaults = {'notifications': True, 'notify_preview': True, 'notify_sound': True, 'notify_active': False}
            return [{'key': item['key'], 'label': item.get('alias') or item['label'], 'current': item['key'] == self.account,
                     **defaults, **own.get(item['key'], {})} for item in ACCOUNTS]
        account = params.get('account')
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        if name == 'settings':
            return self.save_settings(params.get('values')) if params.get('values') else self.settings_snapshot()
        # 4.3 point 22: «Guardar en Fotos», as Telegram's server would answer (one chat with its own setting).
        # 4.3 point 21: automatic media download, each account's own.
        if name in ('auto_download', 'set_auto_download', 'reset_auto_download'):
            from tg_ascii_mobile import exceptions as rules
            store = self.__dict__.setdefault('auto_download_data', {})
            key = params.get('account') or self.account
            own = rules.clean_settings(store.get(key))
            if name == 'set_auto_download':
                media, field, value = params.get('media'), params['name'], params['value']
                if media is None:
                    own['enabled'] = bool(value)
                else:
                    own[media][field] = int(value) if field == 'max_size' else bool(value)
                store[key] = own
            elif name == 'reset_auto_download':
                store.pop(key, None)
                own = rules.clean_settings(None)
            return own
        if name in ('auto_save', 'set_auto_save', 'set_auto_save_exception', 'clear_auto_save_exceptions',
                    'remove_auto_save_exception'):
            data = self.__dict__.get('auto_save_data')
            if data is None:
                size = 100 << 20
                data = self.__dict__['auto_save_data'] = {
                    'users': {'photos': True, 'videos': False, 'video_max_size': size},
                    'chats': {'photos': False, 'videos': False, 'video_max_size': size},
                    'broadcasts': {'photos': False, 'videos': False, 'video_max_size': size},
                    'exceptions': [{'peer': -1001000000301, 'name': 'Equipo TeleGraph', 'photos': True, 'videos': True,
                                    'video_max_size': size}]}
            values = {key: params.get(key) for key in ('photos', 'videos')}
            values = {key: bool(value) for key, value in values.items()}
            if name == 'set_auto_save':
                data[params['kind']] = {**values, 'video_max_size': int(params['video_max_size'])}
            elif name == 'set_auto_save_exception':
                peer = int(params['peer'])
                found = next((item for item in data['exceptions'] if item['peer'] == peer), None)
                if found is None:
                    chat = self.find(peer) or {'name': str(peer)}
                    found = {'peer': peer, 'name': chat['name']}
                    data['exceptions'].append(found)
                found.update(values, video_max_size=int(params['video_max_size']))
            elif name == 'remove_auto_save_exception':
                data['exceptions'] = [item for item in data['exceptions'] if item['peer'] != int(params['peer'])]
            elif name == 'clear_auto_save_exceptions':
                data['exceptions'] = []
            return data
        if name == 'appearance':
            values = params.get('values') or {}
            if isinstance(values.get('windows'), list):
                from tg_ascii_mobile.core import window_layout
                if account != self.account:
                    raise ValueError('The active account changed.')
                self.window_layouts[account] = window_layout(values['windows'], account)
            return self.save_look(values)
        if name == 'languages':
            from tg_ascii_mobile import languages, strings
            strings.install()
            return languages.choices()
        if name in ('cache_size', 'clear_cache'):
            from tg_ascii.app_data import human_size
            size = human_size(self.cache_bytes)
            if name == 'clear_cache':
                self.cache_bytes = 0
            return size
        if name == 'reset_settings':
            return self.reset_settings(params.get('scope'))
        # Phase 3p: Personalization's interface picture and App logos.
        if name == 'logo_catalogue':
            from tg_ascii.logos import LOGO_PALETTES, VARIANTS
            return {'variants': [list(item) for item in VARIANTS.items()], 'colors': list(LOGO_PALETTES)}
        if name == 'set_logo_photo':
            self.logo_photo = self.own_picture(params.get('key'), 'mobile-logos')
            return self.appearance_record()
        if name == 'set_background':
            if params.get('target', 'interface') != 'interface' or str(params.get('sync') or '') not in ('', 'devices'):
                raise ValueError('Invalid background')
            old, self.interface_picture = self.interface_picture, self.own_picture(params.get('key'), 'mobile-background')
            if old is not None:
                old.unlink(missing_ok=True)
            if params.get('sync'):
                print('set_background: the picture would go to the account\'s Telegram backgrounds now', flush=True)
            look = self.appearance_record()
            self.emit('appearance', look)
            return look
        if name == 'clear_background':
            self.interface_picture = None
            look = self.appearance_record()
            self.emit('appearance', look)
            return look
        if name == 'delete_all':
            print('delete_all: the app would sign every account out and wipe its data now', flush=True)
            return True
        if name == 'restart':
            self.emit('stage', self.snapshot())
            return True
        if name == 'quit':
            print('quit: Android would close the app now', flush=True)
            return True
        if name == 'default_reaction_choices':
            current = self.settings_snapshot()['quick_reaction']
            return {'standard': ['👍', '❤️', '😂', '😮', '😢', '🙏', '🔥', '🎉', '👏', '🤔'],
                    'quick': ['😭', '💘', '🫡', '🥲', '❤️', '😈', '🔥'],
                    'custom': [current] if current.isdecimal() else [], 'current': current}
        if name == 'set_default_reaction':
            value = str(params.get('value') or '').strip()
            if not value or len(value) > 32:
                raise ValueError('reaction')
            self.prefs['mobile_quick_reactions'] = {**(self.prefs.get('mobile_quick_reactions') or {}), self.account: value}
            self.emit('settings', self.settings_snapshot())
            # The second account cannot sync it (as when Telegram refuses it): kept on this device only.
            return {'current': value, 'synced': self.account != 'work'}
        if name == 'notify_preferences':
            peer = params.get('peer')
            if peer is None:
                return copy.deepcopy({key: self.notify[key] for key in ('private', 'groups', 'channels')})
            chat = self.find(int(peer))
            return copy.deepcopy(self.notify.get(int(peer)) or _notify(
                mute_until=2147483647 if chat.get('muted') else None))
        if name == 'save_notify_preferences':
            target, changes = params.get('target'), params.get('changes') or {}
            known = {'show_previews', 'silent', 'stories_muted', 'stories_hide_sender', 'mute_until', 'sound', 'stories_sound'}
            if set(changes) - known:
                raise ValueError('Invalid notification setting.')
            if target in ('private', 'groups', 'channels'):
                self.notify[target].update(changes)
            else:
                peer = int(target)
                chat = self.find(peer)
                current = self.notify.get(peer) or _notify(mute_until=2147483647 if chat.get('muted') else None)
                current.update(changes)
                self.notify[peer] = current
                if 'mute_until' in changes:
                    chat['muted'] = bool(changes['mute_until']) and changes['mute_until'] > time.time()
                    self.emit_chats()
            return True
        if name == 'notify_exceptions':
            def kind(chat):
                return {'user': 'private', 'channel': 'channels'}.get(chat.get('kind'), 'groups')
            gone = self.__dict__.setdefault('notify_gone', set())
            return [{'id': peer, 'name': self.find(peer)['name'], 'kind': kind(self.find(peer)),
                     'muted': bool((self.notify[peer].get('mute_until') or 0) > time.time())}
                    for peer in self.notify if isinstance(peer, int)] + \
                   [{'id': chat['id'], 'name': chat['name'], 'kind': kind(chat), 'muted': True}
                    for chat in self.chats if chat.get('muted') and chat['id'] not in self.notify and chat['id'] not in gone]
        # 4.3 point 21: an exception goes back to the defaults; all of them, or every one of a kind.
        if name in ('remove_notify_exception', 'clear_notify_exceptions'):
            gone = self.__dict__.setdefault('notify_gone', set())
            peers = [int(params['peer'])] if name == 'remove_notify_exception' else \
                [peer for peer in self.notify if isinstance(peer, int)] + [chat['id'] for chat in self.chats if chat.get('muted')]
            for peer in peers:
                self.notify.pop(peer, None)
                gone.add(peer)
                chat = self.find(peer)
                if chat and chat.get('muted'):
                    chat['muted'] = False
            self.emit_chats()
            return True if name == 'remove_notify_exception' else len(peers)
        # 4.3 point 21: privacy with «Always allow» / «Never allow».
        if name in ('privacy_rules', 'set_privacy_rule'):
            from tg_ascii.messaging_features import PRIVACY_KEYS
            from tg_ascii_mobile import exceptions as rules
            store = self.__dict__.get('privacy_data')
            if store is None:
                store = self.__dict__['privacy_data'] = {
                    label: {'base': 'Contacts only' if label in ('Last seen and online', 'Phone number', 'Calls') else 'Everyone',
                            'allow': [], 'deny': []} for label in PRIVACY_KEYS}
                store['Last seen and online']['deny'] = [{'id': 202, 'name': self.find(202)['name']}]
                store['Phone number'] = {'base': 'Nobody', 'allow': [], 'deny': []}
            def row(label):
                own = store[label]
                return {'key': label, 'everyone_or_contacts': label in rules.EVERYONE_OR_CONTACTS, 'base': own['base'],
                        'allow': own['allow'], 'deny': own['deny'], 'allow_chats': 0, 'deny_chats': 0}
            if name == 'privacy_rules':
                return [row(label) for label in PRIVACY_KEYS]
            label, base = params['key'], params['base']
            if label not in store or base not in rules.PRIVACY_BASES:
                raise ValueError('Invalid privacy setting')
            people = lambda ids: [{'id': int(peer), 'name': (self.find(int(peer)) or {'name': str(peer)})['name']} for peer in ids or ()]
            store[label] = {'base': base, 'allow': [] if base == 'Everyone' else people(params.get('allow')),
                            'deny': [] if base == 'Nobody' else people(params.get('deny'))}
            return row(label)
        if name == 'notify_reactions_and_contacts':
            return {'reactions': copy.deepcopy(self.reaction_notify), 'contacts_joining': self.contacts_joining}
        if name == 'save_notify_reactions':
            changes = params.get('changes') or {}
            for key, value in changes.items():
                if key in ('messages', 'stories', 'poll_votes') and value in ('off', 'contacts', 'all') or \
                        key == 'show_previews' and type(value) is bool or key == 'sound':
                    self.reaction_notify[key] = value
                else:
                    raise ValueError('Invalid reaction notification setting.')
            return True
        if name == 'save_notify_contacts':
            if type(params.get('enabled')) is not bool:
                raise ValueError('Invalid notification setting.')
            self.contacts_joining = params['enabled']
            return True
        if name == 'notify_reset':
            self.notify = {'private': _notify(), 'groups': _notify(), 'channels': _notify()}
            return True
        if name == 'notification_status':
            enabled = self.prefs.get('notifications', True)
            return {'state': 'registered' if enabled else 'disabled', 'phase': None, 'error': None, 'provider': 'APNs',
                    'permission': 'granted', 'token_received': True, 'registered_accounts': 2, 'connected_accounts': 2,
                    'pending_accounts': 0, 'sandbox': True, 'privacy_warning': None, 'privacy_warning_accounts': 0}
        if name == 'notification_history':
            return copy.deepcopy(self.notification_rows)
        if name == 'notification_history_delete':
            ids = set(params.get('ids') or ())
            self.notification_rows = [row for row in self.notification_rows if row['id'] not in ids]
            return True
        if name == 'notification_history_delete_range':
            self.notification_rows = self.history_range(self.notification_rows, params)
            return True
        if name == 'notification_history_clear':
            self.notification_rows = []
            return True
        if name == 'download_history':
            return copy.deepcopy(self.download_rows)
        if name == 'download_history_delete':
            ids = set(params.get('rows') or ())
            self.download_rows = [row for row in self.download_rows if row['id'] not in ids]
            return True
        if name == 'download_history_delete_range':
            self.download_rows = self.history_range(self.download_rows, params)
            return True
        if name == 'download_history_clear':
            self.download_rows = []
            return True
        if name == 'download_history_locate':
            found = next((row for row in self.download_rows if row['id'] == int(params.get('row'))), None)
            if found is None:
                raise LookupError('download')
            print('download_history_locate: the app would open', 'Files' if found['located'] else 'nothing', flush=True)
            return {'opened': bool(found['located'])}
        return None

    def contact_call(self, name, peer, params):
        """Phase 3b: contacts, groups in common and new groups and channels; None for other names."""
        from tg_ascii.i18n import tr
        if name == 'contacts':
            return copy.deepcopy(sorted(self.contacts, key=lambda item: item['name'].lower()))
        if name == 'add_contact':
            first, last = str(params.get('first') or '').strip(), str(params.get('last') or '').strip()
            full = (first + ' ' + last).strip()
            if not full:
                raise ValueError(tr('First name'))
            if peer is not None:
                found = next((item for item in self.contacts if item['id'] == peer), None)
                if found:
                    found.update(name=full, first=first, last=last)
                else:
                    self.contacts.append(dict(_contact(peer, full), first=first, last=last))
                for chat in self.chats + self.extra:
                    if chat['id'] == peer:
                        chat['name'] = full
                self.emit_chats()
                return True
            digits = ''.join(char for char in str(params.get('phone') or '') if char.isdigit())
            if len(digits) < 5:
                raise ValueError(tr('Phone number'))
            self.next_user += 1
            self.contacts.append(dict(_contact(self.next_user, full, 'hace poco'), first=first, last=last,
                                      phone=digits, username=''))
            self.extra.append(_chat(self.next_user, full, '', 0))
            return {'id': self.next_user}
        if name == 'delete_contact':
            self.contacts = [item for item in self.contacts if item['id'] != peer]
            return {'queued': False, 'message': None}
        if name == 'common_chats':
            return [{'id': -1001000000301, 'name': 'Equipo TeleGraph', 'kind': 'group'},
                    {'id': -1001000000303, 'name': 'Familia', 'kind': 'group'}]
        if name == 'create_group':
            title = str(params.get('title') or '').strip()
            if not title:
                raise ValueError(tr('Nombre del grupo:'))
            people = [int(item) for item in params.get('people') or []]
            chat = self.new_community(title, 'group')
            return {'id': chat['id'], 'name': title, 'kind': 'group', 'missing': people.count(208)}
        if name == 'create_community':
            title = str(params.get('title') or '').strip()
            if not title:
                raise ValueError(tr('Title'))
            channel = bool(params.get('channel'))
            chat = self.new_community(title, 'channel' if channel else 'group', not channel and bool(params.get('forum')))
            return copy.deepcopy(chat)
        return None

    def emit_chats(self):
        self.emit('chats', copy.deepcopy(self.chats))

    def reorder(self):
        """Pinned first, in their own order; the rest by date, as Telegram's list."""
        pinned = [chat for chat in self.chats if chat['pinned']]
        rest = sorted((chat for chat in self.chats if not chat['pinned']), key=lambda chat: -(chat['date'] or 0))
        self.chats = pinned + rest

    # Phase 3q: stories (MobileStories), with server.py's /story.
    STORY_CALLS = ('stories', 'story_read', 'story_react', 'story_reply', 'story_share', 'story_link', 'story_hide',
                   'story_viewers', 'story_pin', 'story_delete', 'story_report', 'publish_story')

    def story_backend(self, account):
        """MobileStories.story_backend: the same object while this account may see stories."""
        from tg_ascii_mobile.core import mobile_features
        if self.locked or not mobile_features(self.prefs).get('stories') or account != self.account:
            raise PermissionError('Stories unavailable')
        return self

    def story(self, peer, ident):
        for group in self.story_groups:
            if group['peer'] == int(peer):
                for story in group['stories']:
                    if story['id'] == int(ident):
                        return group, story
        raise LookupError('story')

    async def story_file(self, account, peer, ident, directory):
        """A story's photo (a tall gradient) or video (TG_PREVIEW_VIDEO), in the server's folder."""
        import os
        import pathlib
        import shutil
        self.story_backend(account)
        try:
            _, story = self.story(peer, ident)
        except LookupError:
            return None
        await asyncio.sleep(.3)
        video = os.environ.get('TG_PREVIEW_VIDEO')
        if story['kind'] == 'video' and video and pathlib.Path(video).is_file():
            return pathlib.Path(shutil.copy(video, directory / 'story.mp4'))
        path = directory / 'story.png'
        path.write_bytes(_png(216, 384, False, (int(ident) * 53) % 360))
        return path

    # Phase 3r: «Noticias» (MobileNews.api_news_page), from the channel's own posts so that «Abrir publicación»
    # finds them; a sponsored post in each section and Premium only on the account that has it.
    NEWS_CALLS = ('news_page', 'news_kept', 'news_ad_event', 'tv_share_news', 'news_settings',
                  'news_preview', 'news_action', 'news_hidden', 'news_update')
    NEWS_ADS = {
        'added': {'id': 'a1b2c3d4e5f60718', 'title': 'TeleGraph para equipos', 'recommended': False,
                  'text': 'Chats de trabajo ordenados por carpetas, en el móvil y en el ordenador.',
                  'url': 'https://telegram.org/', 'button': 'Saber más', 'info': 'Anunciante: Ejemplo S.L.',
                  'additional_info': 'Se muestra según los canales que sigues.'},
        'for_you': {'id': '0f1e2d3c4b5a6978', 'title': 'Fotografía de viaje', 'recommended': True,
                    'text': 'Las mejores fotos de la semana, cada lunes.', 'url': 'https://telegram.org/',
                    'button': '', 'info': '', 'additional_info': ''},
    }
    NEWS_POLICY = {'added': {'posts_between': 4, 'first_after_posts': 2, 'start_delay': None, 'between_delay': None},
                   'for_you': {'posts_between': 3, 'first_after_posts': 1, 'start_delay': None, 'between_delay': None}}

    def news_row(self, post):
        """news_feed._posts for one of the channel's posts."""
        kind = post.get('kind')
        media = 'photo' if kind == 'image' else 'video/mp4' if kind == 'video' else ''
        text = (post.get('caption') or post.get('text') or '') if media else (post.get('text') or '')
        return {'peer': CHANNEL, 'id': post['id'], 'channel': self.find(CHANNEL)['name'], 'text': text, 'media': media,
                'can_share': bool(text), 'preview_safe': bool(post.get('visual')), 'date': post['date'],
                'views': 4270 + post['id'], 'duration': 32 if media == 'video/mp4' else 0,
                'protected': False, 'unread': True}

    # -- phase 3s: calls ------------------------------------------------------------------------
    CALL_METHODS = ('call_state', 'call_action', 'call_frames', 'call_pip', 'group_call_state', 'group_call_info',
                    'group_call_manage', 'group_call_action', 'group_call_details', 'group_call_frames',
                    'conference_invitation', 'calls')

    def call_snapshot(self, token, state, peer, video=False):
        """Core.call_json of a private call."""
        return {'token': token, 'state': state, 'peer': peer, 'video': video, 'remote_video': False, 'screen': False,
                'muted': False, 'emojis': '', 'error': '', 'can_pip': True, 'can_share_screen': True}

    def call_moves(self, token, state, **changes):
        """The call goes on to `state` (if it is still this call) and the app hears it."""
        if not self.phone_call or self.phone_call['token'] != token:
            return
        self.phone_call.update(state=state, **changes)
        snapshot = dict(self.phone_call)
        if state in ('ended', 'idle'):
            self.phone_call = None
        self.emit('native_call', snapshot)

    def group_snapshot(self, token, state, peer, *, video=False, conference=False, manage=False):
        """Core.group_call_json."""
        chat = next((item for item in self.chats if item['id'] == peer), None)
        return {'token': token, 'state': state, 'peer': peer, 'video': video, 'remote_video': False, 'screen': False,
                'muted': True, 'emojis': '', 'error': '', 'name': chat['name'] if chat and not conference else '',
                'conference': conference, 'can_pip': True, 'can_manage': manage, 'can_share_screen': True,
                'view_only': False}

    def group_moves(self, token, state, **changes):
        if not self.group_call or self.group_call['token'] != token:
            return
        self.group_call.update(state=state, **changes)
        snapshot = dict(self.group_call)
        if state in ('ended', 'idle'):
            self.group_call = None
            self.group_people = []
        self.emit('group_call', snapshot)

    async def calls_call(self, name, params):
        """What Core answers about calls (phase 3s); None when ``name`` is not one of them."""
        from tg_ascii.i18n import tr
        if name not in self.CALL_METHODS:
            return None
        await asyncio.sleep(.15)
        if name == 'call_state':
            return {'available': True, 'call': copy.deepcopy(self.phone_call)}
        if name == 'group_call_state':
            return {'available': True, 'call': copy.deepcopy(self.group_call)}
        if name == 'call_action':
            action, token = params.get('action'), params.get('token')
            if action == 'start':
                if self.phone_call or self.group_call:
                    raise ValueError(tr('Another call is already active'))
                self.serial += 1
                token = 'c%d' % self.serial
                self.phone_call = self.call_snapshot(token, 'preparing', int(params['peer']), bool(params.get('video')))
                self.later(1, lambda: self.call_moves(token, 'ringing'))
                self.later(3.5, lambda: self.call_moves(token, 'connecting'))
                self.later(4.5, lambda: self.call_moves(token, 'active', emojis='🐶 🍕 🚀 🎸',
                                                        remote_video=self.phone_call['video'] if self.phone_call else False))
                return copy.deepcopy(self.phone_call)
            if not self.phone_call or token != self.phone_call['token']:
                raise ValueError(tr('This call is no longer active'))
            if action == 'accept':
                self.phone_call.update(state='connecting', video=bool(params.get('video')))
                self.later(1, lambda: self.call_moves(token, 'active', emojis='🦊 🍋 🚲 🎈', remote_video=True))
            elif action == 'end':
                self.phone_call.update(state='ended')
                snapshot, self.phone_call = dict(self.phone_call), None
                print('call_action: the call with %s ended' % snapshot['peer'], flush=True)
                return snapshot
            elif action == 'mute':
                self.phone_call['muted'] = bool(params.get('value'))
            elif action == 'camera':
                if self.phone_call['screen']:
                    raise ValueError(tr('Stop sharing screen'))
                self.phone_call['video'] = bool(params.get('value'))
            elif action == 'screen':
                self.phone_call.update(screen=bool(params.get('value')), video=False)
            else:
                raise ValueError('call action')
            return copy.deepcopy(self.phone_call)
        if name == 'call_frames':
            call = self.phone_call
            if not call or call['token'] != params.get('token') or call['state'] != 'active':
                return {}
            frames = {}
            if call['remote_video']:
                frames['remote'] = call_frame('remote', call['token'])
            if call['video'] or call['screen']:
                frames['local'] = call_frame('screen' if call['screen'] else 'local', call['token'])
            return frames
        if name == 'call_pip':
            print('call_pip: the system would show the call in Picture in Picture now', flush=True)
            return True
        if name == 'group_call_info':
            info = self.voice_chats.get(int(params['peer']))
            if info is None:
                raise ValueError(tr('Calls are unavailable on this device.'))
            return copy.deepcopy(info)
        if name == 'group_call_manage':
            peer, action = int(params['peer']), params.get('action')
            info = self.voice_chats[peer]
            if action == 'subscribe':
                info['subscribed'] = bool(params.get('value'))
            elif action == 'start':
                info.update(active=True, scheduled=None, participants_count=1)
            elif action in ('cancel', 'end'):
                info.update(call_id=None, active=False, scheduled=None, participants_count=0)
            else:
                raise ValueError('group call action')
            return copy.deepcopy(info)
        if name == 'group_call_action':
            return self.group_call_action(params)
        if name == 'group_call_details':
            if not self.group_call or self.group_call['token'] != params.get('token'):
                return {'items': [], 'next': None, 'control': {}}
            info = self.voice_chats.get(self.group_call['peer'], {})
            return {'items': copy.deepcopy(self.group_people), 'next': None,
                    'control': {'title': info.get('title', ''), 'recording': self.recording, 'scheduled': None}}
        if name == 'group_call_frames':
            call = self.group_call
            if not call or call['token'] != params.get('token') or call['state'] != 'active':
                return {}
            cameras = {str(person['id']): call_frame('screen' if person['screen'] else 'remote', str(person['id']))
                       for person in self.group_people if (person['video'] or person['screen']) and not person['is_self']}
            result = {'tiles': list(cameras), 'cameras': cameras}
            if call['video'] or call['screen']:
                result['local'] = call_frame('screen' if call['screen'] else 'local', call['token'])
            return result
        if name == 'conference_invitation':
            return {'joinable': True, 'state': 'active', 'title': '', 'count': 2,
                    'participants': ['Bruno Díaz', 'Elena Martín']}
        if name == 'calls':
            rows = [row for row in self.call_history if row['missed'] or not params.get('missed')]
            start = int((params.get('offset') or {}).get('index') or 0) if isinstance(params.get('offset'), dict) else 0
            page = rows[start:start + 5]
            more = start + 5 < len(rows)
            return {'items': copy.deepcopy(page), 'next': {'index': start + 5} if more else None, 'more': more}
        return None

    def group_call_action(self, params):
        from tg_ascii.i18n import tr
        action, token = params.get('action'), params.get('token')
        if action in ('join', 'create', 'conference', 'invitation'):
            if self.phone_call or self.group_call:
                raise ValueError(tr('Another call is already active'))
            peer = int(params['peer'])
            info = self.voice_chats.get(peer, {})
            self.serial += 1
            token = 'g%d' % self.serial
            conference = action in ('conference', 'invitation')
            self.group_call = self.group_snapshot(token, 'connecting', peer, video=bool(params.get('video')),
                                                  conference=conference, manage=bool(info.get('admin')) or action == 'conference')
            if action == 'create':
                info.update(call_id=79, active=True, title='', participants_count=1)
            me = {'id': 900, 'name': self.me['first'] + ' ' + self.me['last'], 'is_self': True, 'invitation': False,
                  'raised_hand': False, 'video': bool(params.get('video')), 'screen': False, 'muted': True,
                  'can_set_volume': False, 'volume': 100}
            others = [] if action == 'create' else [
                {'id': 202, 'name': 'Bruno Díaz', 'is_self': False, 'invitation': False, 'raised_hand': False,
                 'video': True, 'screen': False, 'muted': False, 'can_set_volume': True, 'volume': 100},
                {'id': 205, 'name': 'Elena Martín', 'is_self': False, 'invitation': False, 'raised_hand': True,
                 'video': False, 'screen': True, 'muted': True, 'can_set_volume': True, 'volume': 80},
                {'id': 206, 'name': 'Fernando Gil', 'is_self': False, 'invitation': True, 'raised_hand': False,
                 'video': False, 'screen': False, 'muted': True, 'can_set_volume': False, 'volume': 100}]
            self.group_people = [me, *others]
            self.later(1.2, lambda: self.group_moves(token, 'active'))
            return copy.deepcopy(self.group_call)
        call = self.group_call
        if not call or token != call['token']:
            raise ValueError(tr('This call is no longer active'))
        value = params.get('value')
        me = next(person for person in self.group_people if person['is_self'])
        if action in ('leave', 'end_all'):
            if action == 'end_all':
                self.voice_chats.get(call['peer'], {}).update(call_id=None, active=False, participants_count=0)
            call['state'] = 'ended'
            snapshot, self.group_call, self.group_people = dict(call), None, []
            print('group_call_action: %s' % action, flush=True)
            return snapshot
        if action == 'mute':
            call['muted'] = me['muted'] = bool(value)
        elif action == 'camera':
            call['video'] = me['video'] = bool(value)
        elif action == 'screen':
            call.update(screen=bool(value), video=False)
            me.update(screen=bool(value), video=False)
        elif action == 'raise_hand':
            me['raised_hand'] = bool(value)
        elif action in ('mute_participant', 'participant_volume', 'invite', 'view'):
            user = int(params.get('user') or 0)
            person = next((item for item in self.group_people if item['id'] == user), None)
            if action == 'invite':
                if person is None:
                    found = next((item for item in self.contacts if item['id'] == user), None) or self.find(user)
                    self.group_people.append({'id': user, 'name': found['name'], 'is_self': False, 'invitation': True,
                                              'raised_hand': False, 'video': False, 'screen': False, 'muted': True,
                                              'can_set_volume': False, 'volume': 100})
            elif person is None:
                raise ValueError(tr('This call is no longer active'))
            elif action == 'mute_participant':
                person['muted'] = bool(value)
            elif action == 'participant_volume':
                if type(value) is not int or not 0 <= value <= 200:
                    raise ValueError(tr('Invalid local volume'))
                person['volume'] = value
            else:
                print('group_call_action: view %s%s' % (user, ' (screen)' if value else ''), flush=True)
        elif action == 'record':
            self.recording = bool(value)
        else:
            raise ValueError('group call action')
        return copy.deepcopy(call)

    async def news_call(self, name, params):
        """What MobileNews answers; None when ``name`` is not one of its calls."""
        if name not in self.NEWS_CALLS:
            return None
        await asyncio.sleep(.4)
        if params.get('account') != self.account:
            raise PermissionError('News unavailable')
        if name == 'tv_share_news':
            print('tv_share_news: the Apple TV would show %s/%s' % (params.get('peer'), params.get('id')), flush=True)
            return True
        settings = self.__dict__.setdefault('_news_settings', {}).setdefault(self.account, dict(
            section='added', expanded=False, include_archived=True, translate_to='', skip_languages=[],
            folder_ids=[], selected=[1, 4], folders=[{'id': 2, 'title': 'Personal'}, {'id': 3, 'title': 'Trabajo'}],
            categories=[dict(id=i, title=name, emoji=icon, emoji_id='') for i, (name, icon) in enumerate([
                ('IA', '🤖'), ('Cripto', '💎'), ('Biotecnología', '🧬'), ('Juegos', '🕹️'), ('Deportes', '⚽'),
                ('Salud', '💙'), ('Psicología', '🧠'), ('Política', '🏛️'), ('Inspiración', '✨')], 1)]))
        hidden = self.__dict__.setdefault('_news_hidden', {}).setdefault(self.account, {-1000000031234: 'Viajes en tren'})
        excluded = self.__dict__.setdefault('_news_excluded', {}).setdefault(self.account, set())
        if name == 'news_settings':
            return dict(settings)
        if name == 'news_update':
            settings.update(params['changes'])
            return dict(settings)
        if name == 'news_hidden':
            return dict(channels=[dict(peer=key, channel=title) for key, title in hidden.items()
                                  if params.get('query', '').casefold() in title.casefold()], next='')
        if name == 'news_action':
            action = params['action']
            peer, ident = params.get('peer'), params.get('id')
            if action == 'less':
                excluded.add((peer, ident))
            elif action == 'hide_channel':
                hidden[peer] = self.find(peer)['name']
            elif action == 'show_channel':
                hidden.pop(peer, None)
            elif action == 'read_all':
                settings['read'] = True
            return True
        if name == 'news_preview':
            return dict(rows=[self.news_row(p) for p in self.history(CHANNEL) if not p['service']][-4:])
        section = params.get('section')
        if section not in ('added', 'for_you'):
            raise ValueError('Invalid news page')
        kept = self.__dict__.setdefault('kept_news', {})
        if name == 'news_kept':
            # 4.1: what MobileNews kept from the section's last first page.
            return {'rows': [dict(row) for row in kept.get((self.account, section), ())]}
        if name == 'news_ad_event':
            if params.get('ad_id') != self.NEWS_ADS[section]['id'] or type(params.get('clicked', False)) is not bool:
                raise PermissionError('Sponsored message unavailable')
            print('news_ad_event: %s %s' % (section, 'clicked' if params.get('clicked') else 'viewed'), flush=True)
            return True
        if self.account not in PREMIUM:
            return {'status': 'premium_required'}
        posts = [post for post in reversed(self.history(CHANNEL)) if not post['service']]
        first = params.get('first', True)
        if section == 'for_you':
            rows = [self.news_row(post) for post in posts[1::3]]
            more = False
            cursor = None
        else:
            # Pages of five, from the newest: the cursor is the oldest one sent ([date, channel, id]).
            cursor = params.get('cursor')
            if cursor:
                posts = [post for post in posts if (post['date'], post['id']) < (cursor[0], cursor[2])]
            rows = [self.news_row(post) for post in posts[:5]]
            more = len(posts) > 5
            cursor = [rows[-1]['date'], 1000000302, rows[-1]['id']] if more else None
        query = params.get('query', '').casefold()
        rows = [r for r in rows if r['peer'] not in hidden and (r['peer'], r['id']) not in excluded
                and query in (r['text'] + r['channel']).casefold()]
        for row in rows:
            row['unread'] = not settings.get('read')
            if section == 'for_you' and settings['translate_to'] and row['text']:
                row['original'] = row['text']
                row['text'] = '[' + settings['translate_to'].upper() + '] ' + row['text']
        if query:
            first = False
        if first and not params.get('cursor'):
            kept[(self.account, section)] = [dict(row) for row in rows]
        return {'status': 'ok', 'rows': rows, 'cursor': cursor, 'more': more,
                'interests_at': 1 if first and section == 'for_you' else -1,
                'sponsored': [dict(self.NEWS_ADS[section])] if first else [],
                'ad_policy': dict(self.NEWS_POLICY[section]) if first else {}}

    async def story_call(self, name, params):
        """What MobileStories answers; None when ``name`` is not one of its calls."""
        if name not in self.STORY_CALLS:
            return None
        await asyncio.sleep(.2)
        self.story_backend(params.get('account'))
        if name == 'stories':
            hidden = bool(params.get('hidden'))
            groups = [group for group in self.story_groups if group['hidden'] == hidden and group['stories']]
            groups.sort(key=lambda group: (not group['own'], not group['unread']))
            return copy.deepcopy(groups)
        if name == 'publish_story':
            path = self.staged(params.get('key'))
            if params.get('audience', 'contacts') not in ('contacts', 'everyone', 'close'):
                raise ValueError('Invalid story audience')
            self.next_story += 1
            own = next(group for group in self.story_groups if group['own'])
            own['stories'].append(_story(self.next_story, 0, str(params.get('caption') or ''),
                                         kind='video' if path.suffix.lower() in ('.mp4', '.mov') else 'photo',
                                         own=True, views=0, reactions_count=0,
                                         close_friends=params.get('audience') == 'close'))
            own['read_max'] = self.next_story
            path.unlink(missing_ok=True)
            print('publish_story: %s' % params.get('audience', 'contacts'), flush=True)
            return True
        if name == 'story_hide':
            for group in self.story_groups:
                if group['peer'] == int(params['peer']):
                    group['hidden'] = bool(params.get('hidden', True))
            return {'hidden': bool(params.get('hidden', True))}
        if name in ('story_viewers', 'story_pin', 'story_delete'):
            own = next(group for group in self.story_groups if group['own'])
            group, story = self.story(own['peer'], params['id'])
        else:
            group, story = self.story(params['peer'], params['id'])
        if name == 'story_read':
            if not group['own'] and story['id'] > group['read_max']:
                group['read_max'] = story['id']
                group['unread'] = any(item['id'] > story['id'] for item in group['stories'])
            print('story_read: %s/%s' % (group['peer'], story['id']), flush=True)
            return True
        if name == 'story_react':
            story['reaction'] = params.get('emoji') or None
            return {'reaction': story['reaction']}
        if name == 'story_reply':
            if not str(params.get('text') or '').strip():
                raise ValueError('text')
            print('story_reply: %s/%s %s' % (group['peer'], story['id'], params['text']), flush=True)
            return True
        if name == 'story_share':
            if story['noforwards']:
                raise PermissionError('This story cannot be shared.')
            print('story_share: %s/%s -> %s' % (group['peer'], story['id'], params.get('target')), flush=True)
            return True
        if name == 'story_link':
            if not (group['own'] or group['username']):
                raise ValueError('No public link')
            return {'link': 'https://t.me/%s/s/%s' % (group['username'], story['id'])}
        if name == 'story_viewers':
            now = int(time.time())
            rows = [{'peer': 201, 'name': 'Ana García', 'date': now - 600, 'reaction': '❤️'},
                    {'peer': 202, 'name': 'Bruno Díaz', 'date': now - 1800, 'reaction': None},
                    {'peer': 205, 'name': 'Elena Martín', 'date': now - 2400, 'reaction': '🔥'}]
            return {'views': story['views'] or 0, 'reactions': story['reactions_count'] or 0, 'forwards': 1,
                    'rows': rows if story['views'] else [], 'next': ''}
        if name == 'story_pin':
            story['pinned'] = bool(params.get('pinned', True))
            return {'pinned': story['pinned']}
        if name == 'story_delete':
            group['stories'].remove(story)
            return True
        # story_report: Telegram's reasons, then a comment for «Other», then it is sent.
        option, message = str(params.get('option') or ''), str(params.get('message') or '')
        if not option:
            return {'status': 'choose', 'title': 'Denunciar historia',
                    'options': [{'text': 'Spam', 'option': 'c3BhbQ'}, {'text': 'Violencia', 'option': 'dmlvbGVuY2U'},
                                {'text': 'Otro motivo', 'option': 'b3RoZXI'}]}
        if option == 'b3RoZXI' and not message:
            return {'status': 'comment', 'optional': False, 'option': option}
        print('story_report: %s/%s %s %s' % (group['peer'], story['id'], option, message), flush=True)
        return {'status': 'done'}

    def preview_card(self, data):
        from tg_ascii.contact_appearance import validated_contact
        peer = data['id']
        owner = (self.account, peer)
        data['card'] = validated_contact(self.card_preferences.get(self.account, {}))
        if self.card_color_stops.get(self.account):
            data['card']['color_stops'] = copy.deepcopy(self.card_color_stops[self.account])
            ui = self.presentation_values()
            data['card'].update({k: ui[k] for k in ('animate_color_stops', 'color_motion_exceptions')})
        if owner in self.contact_notes:
            data['note'] = self.contact_notes[owner]
        if peer == 201:
            post = next(item for item in self.history(CHANNEL) if item['kind'] == 'article')
            data.update(has_photo=True, photo_id='9100000000000000000',
                        personal_channel=CHANNEL, personal_channel_message=post['id'])
        if owner in self.contact_pictures:
            # As in Telegram, keep the 64-bit identifier as a decimal string over JSON.
            ident = int(self.contact_pictures[owner].name.split('-')[1], 16)
            data.update(personal_photo=True, has_photo=True, photo_id=str(ident))
        return data

    async def profile_gallery_file(self, peer, photo_id, account, offset, thumbnail=False):
        if account != self.account or self.locked:
            raise PermissionError('The active account changed.')
        if int(peer) != 201 or str(photo_id) not in self.preview_photo_ids():
            return None
        return self.preview_avatar_image(str(photo_id), thumbnail)

    @staticmethod
    def preview_photo_ids():
        return [str(9100000000000000000 - index) for index in range(1, 4)]

    def preview_avatar_image(self, ident, thumbnail):
        from pathlib import Path
        import tempfile
        folder = Path(tempfile.gettempdir()) / 'tg-native-preview-media'
        folder.mkdir(exist_ok=True)
        size = 120 if thumbnail else 480
        path = folder / f'avatar-{ident}-{size}.png'
        if not path.is_file():
            path.write_bytes(_png(size, size, False, (int(ident) * 97) % 360))
        return path

    async def qr_call(self, name, params):
        """4.2 point 10: the QR code of a person or of this account, its look, and a scanned person."""
        from tg_ascii_mobile import qr_card
        if name == 'qr_code':
            peer = params.get('peer')
            chat = self.find(int(peer)) if peer is not None else None
            username = 'miguel_ck' if peer is None else (chat or {}).get('name', 'contacto').split()[0].lower() + '_tg'
            link = 'https://t.me/' + username
            result = {'link': link, 'label': '@' + username.upper(), 'name': (chat or {}).get('name', 'Miguel'),
                      'matrix': qr_card.qr_code_matrix(link), 'mine': peer is None}
            if peer is None:
                result.update(style=copy.deepcopy(self.qr_style), colors=[list(pair) for pair in qr_card.COLORS])
            return result
        if name == 'set_qr_style':
            self.qr_style = qr_card.clean_style(params.get('style'))
            # None (Telegram's default look) is an answer too.
            return NULL if self.qr_style is None else copy.deepcopy(self.qr_style)
        if name == 'qr_gifts':
            return []
        if name == 'qr_export':
            print('qr_export: %s %s' % (params.get('action'), params.get('key')), flush=True)
            return {'opened': True, 'name': str(params.get('key'))}
        target = qr_card.qr_target(str(params.get('text') or ''))
        if target is None:
            return {'link': str(params.get('text') or '')}
        return {'chat': copy.deepcopy(self.find(202))}

    async def folder_editor_call(self, name, params):
        """4.2: Ajustes › Carpetas over the preview's folders (their rules, icon and links kept beside them)."""
        def peer_row(ident):
            chat = self.find(ident) or {}
            return {'id': ident, 'name': chat.get('name', str(ident)), 'kind': chat.get('kind', 'user'),
                    'photo': chat.get('photo')}

        def folder(ident):
            found = next((item for item in self.folders if item['id'] == int(ident)), None)
            if found is None:
                raise ValueError('Folder no longer exists. Refresh and try again.')
            return found

        rules = ('contacts', 'non_contacts', 'groups', 'broadcasts', 'bots', 'exclude_muted', 'exclude_read',
                 'exclude_archived')
        if name == 'folder_overview':
            return {'folders': copy.deepcopy(self.folders), 'all_chats': self.folder_all_chats,
                    'tags': self.folder_tags, 'suggested': copy.deepcopy(self.folder_suggestions)}
        if name == 'suggested_folders':
            return copy.deepcopy(self.folder_suggestions)
        if name == 'set_folder_tags':
            self.folder_tags = bool(params['enabled'])
            return self.folder_tags
        if name == 'folder_details':
            item = folder(params['folder']) if params.get('folder') is not None else {}
            return {'id': item.get('id'), 'title': item.get('title', ''), 'emojis': copy.deepcopy(item.get('emojis', [])),
                    'icon': item.get('icon', ''), 'color': item.get('color'), 'shared': item.get('shared', False),
                    'rules': {key: bool(item.get('rules', {}).get(key)) for key in rules},
                    'include': [peer_row(ident) for ident in item.get('include', item.get('chats', []))],
                    'exclude': [peer_row(ident) for ident in item.get('exclude', [])],
                    'icons': ['💬', '✅', '👤', '👥', '📢', '🤖', '⭐', '📁', '💼', '🏠', '❤', '🎮', '🎵', '🎨',
                              '✈', '⚽', '🎓', '💰', '📈', '💡', '👑', '🌹', '🎭', '🍸', '🐱', '📕', '👌', '🔔'],
                    'title_limit': 12, 'peer_limit': 100}
        if name == 'save_folder':
            title = str(params['title']).strip()
            if not title or len(title) > 12:
                raise ValueError('The folder name must have 1 to 12 characters.')
            include = [int(ident) for ident in params.get('include') or []]
            chosen = {key: bool((params.get('rules') or {}).get(key)) for key in rules}
            if not include and not any(chosen[key] for key in rules[:5]):
                raise ValueError('Choose chats or at least one chat type.')
            if params.get('folder') is None:
                item = {'id': max([1] + [entry['id'] for entry in self.folders]) + 1, 'pins': [], 'emojis': [],
                        'still': False}
                self.folders.append(item)
            else:
                item = folder(params['folder'])
            exclude = [int(ident) for ident in params.get('exclude') or []]
            kinds = {'groups': 'group', 'broadcasts': 'channel', 'bots': 'bot'}
            typed = [chat['id'] for chat in self.chats if any(chosen[key] and chat.get('kind') == kind
                                                              for key, kind in kinds.items())]
            item.update(title=title, icon=params.get('icon') or '', color=params.get('color'), rules=chosen,
                        include=include, exclude=exclude,
                        chats=[ident for ident in dict.fromkeys(include + typed) if ident not in exclude])
            return {'id': item['id'], 'folders': copy.deepcopy(self.folders)}
        if name == 'delete_folder':
            self.folders = [item for item in self.folders if item['id'] != int(params['folder'])]
            return copy.deepcopy(self.folders)
        if name == 'reorder_folders':
            by_id = {item['id']: item for item in self.folders}
            self.folders = [by_id[int(ident)] for ident in params['order']]
            return copy.deepcopy(self.folders)
        if name in ('folder_links', 'save_folder_link', 'delete_folder_link'):
            item = folder(params['folder'])
            links = item.setdefault('links', [])
            if name == 'save_folder_link':
                peers = [int(ident) for ident in params['peers']]
                if not peers:
                    raise ValueError('Selecciona al menos un chat.')
                url = params.get('url') or 'https://t.me/addlist/preview%d%d' % (item['id'], len(links) + 1)
                links[:] = [entry for entry in links if entry['url'] != url] + [
                    {'url': url, 'title': params.get('title') or '', 'peers': peers, 'revoked': False}]
                item['shared'] = True
            if name == 'delete_folder_link':
                links[:] = [entry for entry in links if entry['url'] != params['url']]
            shareable = [ident for ident in item.get('include', item['chats']) if ident < 0]
            return {'links': copy.deepcopy(links), 'shareable': [peer_row(ident) for ident in shareable]}
        if name == 'folder_link_preview':
            return {'folder': None, 'title': 'Lectura', 'icon': '📕', 'peers': [peer_row(-1001000000301)], 'joined': []}
        if name == 'join_folder_link':
            self.folders.append({'id': max([1] + [entry['id'] for entry in self.folders]) + 1, 'title': 'Lectura',
                                 'chats': [int(ident) for ident in params['peers']], 'pins': [], 'emojis': [],
                                 'still': False, 'color': None, 'icon': '📕', 'shared': True})
            return copy.deepcopy(self.folders)
        if name in ('folder_updates', 'folder_leave_suggestions'):
            item = folder(params['folder'])
            return [peer_row(ident) for ident in item['chats'] if ident < 0] if item.get('shared') else []
        if name == 'answer_folder_updates':
            return copy.deepcopy(self.folders)
        if name == 'folder_unjoined':
            return copy.deepcopy(self.folder_unjoined) if folder(params['folder']).get('shared') else []
        raise ValueError('Unknown folder call: ' + name)

    async def profile_list_call(self, name, params):
        from tg_ascii.contact_appearance import CONTACT_DEFAULTS, validated_contact
        if 'account' in params and params['account'] != self.account:
            raise ValueError('The active account changed.')
        peer = params.get('peer')
        owner = (self.account, peer)
        if name == 'profile_photos':
            photos = self.preview_photo_ids() if peer == 201 else []
            offset = int(params.get('offset', 0))
            items = [{'id': photo, 'kind': 'image', 'offset': pos}
                     for pos, photo in enumerate(photos[offset:offset + 2], offset)]
            return {'items': items, 'next': offset + 2 if offset + 2 < len(photos) else None}
        if name == 'open_profile_photo':
            photo, action = params.get('photo'), params['action']
            path = (await self.profile_gallery_file(peer, photo, self.account, params.get('offset', 0))
                    if photo else await self.avatar_file(peer, big=True))
            if not path or action not in ('save', 'save_gallery', 'share'):
                raise ValueError('No photo.')
            print(f'open_profile_photo: {action} {peer}', flush=True)
            return {'opened': True}
        if name == 'contact_note':
            self.contact_notes[owner] = str(params['text'])[:4096]
            return True
        if name == 'contact_photo':
            if params.get('key'):
                source = self.staged(params['key'])
                if params.get('suggest'):
                    source.unlink()
                else:
                    previous = self.contact_pictures.get(owner)
                    if previous:
                        previous.unlink(missing_ok=True)
                    target = source.with_name('avatar-' + source.name)
                    source.rename(target)
                    self.contact_pictures[owner] = target
            elif owner in self.contact_pictures:
                self.contact_pictures.pop(owner).unlink(missing_ok=True)
            return True
        if name == 'suggest_birthday':
            from datetime import date
            date(params.get('year') or 2000, params['month'], params['day'])
            print(f'suggest_birthday: {peer}', flush=True)
            return True
        if name == 'profile_tab':
            kind, offset = params['kind'], params.get('offset', 0)
            rows = {
                'similar': [{'id': CHANNEL, 'name': self.find(CHANNEL)['name'], 'member': True}],
                'posts': [{'id': 12, 'caption': 'Un paseo', 'kind': 'photo', 'date': 1704067200},
                          {'id': 11, 'caption': 'En la playa', 'kind': 'video', 'date': 1688169600}],
                'profile_music': [{'id': '901', 'title': 'Mañana', 'performer': 'Grupo X', 'duration': 210},
                                  {'id': '902', 'title': 'Mar', 'performer': 'Luz', 'duration': 194}],
                'gifts': [{'title': 'Una estrella', 'sticker': '8201', 'stars': 15, 'from': 'Bruno', 'date': 1704067200},
                          {'title': 'Un corazón', 'stars': 10, 'from': 'Carmen', 'date': 1688169600}],
            }[kind]
            if (kind == 'similar' and self.find(peer)['kind'] != 'channel') or (kind != 'similar' and peer != 201):
                return {'items': [], 'next': None}
            start = 1 if offset == 'next-gift' else int(offset or 0)
            return {'items': rows[start:start + 1], 'next': ('next-gift' if kind == 'gifts' else start + 1)
                    if start + 1 < len(rows) else None}
        if name == 'contact_card_appearance':
            from tg_ascii_mobile import color_stops
            values = validated_contact(self.card_preferences.get(self.account, {}))
            ui = self.presentation_values()
            look = {'color_stops': copy.deepcopy(self.card_color_stops.get(self.account, {})), 'presentation': ui}
            if params.get('changes') is not None:
                changes = dict(params['changes'])
                if 'color_motion_exceptions' in changes:
                    keep = color_stops.motion_exceptions(ui['color_motion_exceptions'], color_stops.FIELDS)
                    local = color_stops.motion_exceptions(changes.pop('color_motion_exceptions'), color_stops.CONTACT)
                    ui['color_motion_exceptions'] = color_stops.motion_exceptions(keep + ',' + local)
                changes.update(color_stops.edit(look, changes.pop('color_stops', {}), contacts=True))
                values.update(changes)
                if validated_contact(values) != values:
                    raise ValueError('Invalid contact card settings.')
                color_stops.reconcile(look, values)
                self.card_preferences[self.account] = values
                self.card_color_stops[self.account] = look['color_stops']
                self.look_values['presentation'] = ui
            return copy.deepcopy({'values': values, 'defaults': CONTACT_DEFAULTS, 'color_stops': look['color_stops'],
                                  'animate_color_stops': ui['animate_color_stops'],
                                  'color_motion_exceptions': ui['color_motion_exceptions']})
        if name == 'personal_channel_preview':
            item = self.message(peer, params['id'])
            return {'text': (item['caption'] or item['text']).splitlines()[0], 'emojis': item['custom_emojis']}
        if name == 'recent_searches':
            key = (self.account, params['scope'])
            rows = self.search_history.setdefault(key, [])
            if params.get('clear'):
                rows.clear()
            elif query := str(params.get('query') or '').strip():
                rows[:] = [query] + [item for item in rows if item.casefold() != query.casefold()][:19]
            return rows.copy()
        if name == 'frequent_peers':
            return [{'id': peer, 'name': self.find(peer)['name']} for peer in (201, TEAM, 202)]
        if name == 'folder_membership':
            folder = next(item for item in self.folders if item['id'] == params['folder'])
            if params.get('include', True):
                if peer not in folder['chats']:
                    folder['chats'].append(peer)
            else:
                folder['chats'] = [item for item in folder['chats'] if item != peer]
                folder['pins'] = [item for item in folder['pins'] if item != peer]
            return copy.deepcopy(self.folders)
        if name == 'chats_batch':
            action, value = params['action'], params.get('value', True)
            for selected in params['peers'][:200]:
                if self.account != params['account'] or self.locked:
                    raise ValueError('The active account changed.')
                if action == 'folder':
                    await self.profile_list_call('folder_membership', {'folder': value, 'peer': selected})
                else:
                    method, extra = {'read': ('mark_read_chat' if value else 'mark_unread', {'unread': True}),
                                     'archive': ('archive_chat', {'archived': value}), 'mute': ('mute_chat', {'muted': value}),
                                     'pin': ('pin_chat', {'pinned': value}), 'delete': ('delete_chat', {})}[action]
                    await self.chat_call(method, {'peer': selected, **extra})
            return {'done': min(200, len(params['peers']))}
        if name in ('tv_share', 'tv_disconnect'):
            if name == 'tv_share' and self.find(peer)['kind'] == 'secret':
                raise ValueError('Este chat no está disponible para compartir.')
            print(f'{name}: {peer}', flush=True)
            return True
        return None

    async def avatar_file(self, peer, big=False):
        if self.locked:
            return None
        picture = self.contact_pictures.get((self.account, int(peer)))
        if picture:
            return picture
        return self.preview_avatar_image('9100000000000000000', not big) if int(peer) == 201 else None

    # server.py stream_video: a sample video plays TG_PREVIEW_VIDEO as if it were already in the media cache.
    backend = None

    def media_folder(self):
        import os
        import pathlib
        import tempfile
        video = os.environ.get('TG_PREVIEW_VIDEO')
        return pathlib.Path(video).parent if video else pathlib.Path(tempfile.gettempdir()) / 'tg-native-preview-media'

    async def _media_index(self, folder):
        import os
        import pathlib
        video = os.environ.get('TG_PREVIEW_VIDEO')
        core = self

        class Index(dict):
            def get(self, key, default=None):
                peer, _, ident = key.rpartition('-')
                try:
                    message = core.message(int(peer), int(ident))
                except ValueError:
                    return default
                return pathlib.Path(video).name if video and message.get('kind') in ('video', 'gif') else default
        return Index()

    async def sticker_file(self, ident):
        """Phase 3h: a sticker's or custom emoji's picture (server.py /sticker): a round blob of its own colour,
        smaller for a custom emoji."""
        import pathlib
        import tempfile
        pack = self.pack_of(str(ident))
        if pack is None:
            raise LookupError('sticker')
        folder = pathlib.Path(tempfile.gettempdir()) / 'tg-native-preview-media'
        folder.mkdir(exist_ok=True)
        path = folder / f'sticker-{ident}.png'
        if not path.is_file():
            size = 96 if pack['emoji'] else 256
            path.write_bytes(_png(size, size, True, (int(ident) * 67) % 360))
        await asyncio.sleep(.1)
        return path

    async def sticker_animation(self, ident):
        """5.0.1.1: Ana's sticker (8201) and the custom emoji reaction (8508) move, so the native players can be
        checked with a real Lottie animation; the other samples stand still."""
        import json
        import pathlib
        import tempfile
        if str(ident) not in ('8201', '8508'):
            return None
        folder = pathlib.Path(tempfile.gettempdir()) / 'tg-native-preview-media'
        path = folder / f'sticker-{ident}.json'
        try:
            folder.mkdir(exist_ok=True)
        except OSError:
            return None  # no writable temp: the sticker stands still, as the others
        if not path.is_file():
            static = lambda value: {'a': 0, 'k': value}  # noqa: E731
            turn = {'a': 1, 'k': [{'t': 0, 's': [0], 'i': {'x': [0.5], 'y': [0.5]}, 'o': {'x': [0.5], 'y': [0.5]}},
                                  {'t': 60, 's': [360]}]}
            bar = {'ty': 'gr', 'it': [
                {'ty': 'rc', 'd': 1, 's': static([300, 120]), 'p': static([0, 0]), 'r': static(30)},
                {'ty': 'fl', 'c': static([0.2, 0.6, 1, 1]), 'o': static(100)},
                {'ty': 'tr', 'p': static([0, 0]), 'a': static([0, 0]), 's': static([100, 100]), 'r': static(0),
                 'o': static(100)}]}
            layer = {'ddd': 0, 'ind': 1, 'ty': 4, 'nm': 'bar', 'sr': 1, 'ao': 0, 'ip': 0, 'op': 60, 'st': 0, 'bm': 0,
                     'ks': {'o': static(100), 'r': turn, 'p': static([256, 256, 0]), 'a': static([0, 0, 0]),
                            's': static([100, 100, 100])}, 'shapes': [bar]}
            try:
                path.write_text(json.dumps({'v': '5.7.4', 'fr': 30, 'ip': 0, 'op': 60, 'w': 512, 'h': 512,
                                            'nm': 'turn', 'ddd': 0, 'assets': [], 'layers': [layer]}))
            except OSError:
                return None
        return path

    def document_emoji(self, ident):
        return next(alt for item, alt in self.pack_of(ident)['documents'] if item == ident)

    def pack_of(self, ident):
        return next((pack for pack in self.packs if any(item[0] == ident for item in pack['documents'])), None)

    def sticker_call(self, name, params):
        """Phase 3h: the sticker and custom emoji picker, a pack and saving it. None for other names."""
        def document(ident):
            return {'id': ident, 'emoji': self.document_emoji(ident), 'animated': False, 'video': False}

        def pack_json(pack):
            docs = pack['documents']
            return {'id': pack['id'], 'title': pack['title'], 'count': len(docs), 'emoji': pack['emoji'],
                    'cover': docs[0][0] if docs else '', 'hash': '1', 'short_name': 'Preview' + str(pack['id']),
                    'installed': pack['installed'], 'previews': [document(i) for i, _ in docs[:5]]}

        def find(ident):
            pack = next((item for item in self.packs if item['id'] == str(ident)), None)
            if pack is None:
                raise LookupError('pack')
            return pack
        if name == 'sticker_library':
            section = params.get('section', 'installed')
            if section == 'settings':
                return {'current': self.settings_snapshot().get('quick_reaction', '👍')}
            packs = [pack_json(p) for p in self.packs if p['emoji'] == bool(params.get('custom'))
                     and (section == 'featured' or (p['installed'] if section == 'installed' else p.get('archived')))
                     and params.get('query', '').casefold() in p['title'].casefold()]
            return {'packs': packs, 'count': len(packs), 'unread': 0, 'next': None}
        if name == 'sticker_suggestions':
            return [document(i) for p in self.packs if p['emoji'] == bool(params.get('custom'))
                    and (not params.get('installed') or p['installed']) for i, _ in p['documents']][:8]
        if name == 'sticker_manage':
            action = params['action']
            items = [find(i) for i in params.get('ids', [])]
            if action == 'reorder':
                self.packs = items + [p for p in self.packs if p not in items]
            elif action == 'clear_recent':
                if not params.get('custom'):
                    self.recent_stickers = []
            elif action != 'read':
                for p in items:
                    p['installed'] = action in ('install', 'unarchive')
                    p['archived'] = action == 'archive'
            return {'ok': True}
        if name == 'sticker_packs':
            custom = bool(params.get('custom'))
            return [pack_json(pack) for pack in self.packs if pack['installed'] and pack['emoji'] == custom]
        if name == 'sticker_documents':
            pack = params.get('pack')
            if pack is None:
                return [document(ident) for ident in self.recent_stickers]
            if pack == 'gifs':
                return [dict(document(ident), video=True) for ident in self.recent_stickers]
            if pack == 'favourites':
                return [document(ident) for ident in self.favourite_stickers]
            if pack == 'recent_emoji':
                return [{'id': None, 'emoji': '😂', 'standard': True}, document('8503'),
                        {'id': None, 'emoji': '❤️', 'standard': True}, {'id': None, 'emoji': '👍', 'standard': True},
                        document('8601')]
            return [document(ident) for ident, _ in find(pack)['documents']]
        if name == 'message_packs':
            sets = {}
            for ident in params['ids']:
                pack = self.pack_of(str(ident))
                if pack and pack['id'] not in sets:
                    sets[pack['id']] = self.sticker_call('sticker_pack_of', {'id': ident})
            return list(sets.values())
        if name == 'sticker_search' and params.get('custom') == 'gifs':
            docs = self.sticker_call('sticker_documents', {'pack': 'gifs'})
            if params.get('offset') == 'opaque:2':
                return {'documents': docs[2:], 'next': None}
            return {'documents': docs[:2], 'next': 'opaque:2'}
        if name == 'sticker_search':
            query, custom = str(params.get('query') or '').strip().lower(), bool(params.get('custom'))
            offset = int(params.get('offset') or 0)
            packs = [pack for pack in self.packs if pack['emoji'] == custom and query and query in pack['title'].lower()]
            found = [ident for pack in packs for ident, _ in pack['documents']]
            found += [ident for pack in self.packs if pack['emoji'] == custom and pack not in packs
                      for ident, alt in pack['documents'] if alt == query]
            page = found[offset:offset + 4]
            return {'documents': [document(ident) for ident in page], 'packs': [pack_json(pack) for pack in packs],
                    'next': offset + 4 if offset + 4 < len(found) else None}
        if name == 'sticker_pack_of':
            pack = self.pack_of(str(params.get('id')))
            if pack is None:
                raise LookupError('sticker')
            return {'pack': pack_json(pack), 'installed': pack['installed'],
                    'documents': [document(ident) for ident, _ in pack['documents']]}
        if name == 'install_pack':
            pack = find(params.get('id'))
            pack['installed'] = True
            # Telegram makes room for «Perros felices» by archiving an older pack.
            return {'archived': pack['id'] == '7003'}
        if name == 'send_sticker':
            peer, ident = params.get('peer'), str(params.get('id'))
            thread = int(params['thread_root']) if params.get('thread_root') else None
            if self.pack_of(ident) is None or self.pack_of(ident)['emoji']:
                raise LookupError('sticker')
            self.writable(peer, thread)
            self.next_id += 1
            self.recent_stickers = [ident] + [item for item in self.recent_stickers if item != ident]
            self.arrive(peer, _message(self.next_id, '', 0, out=True, read=False, kind='sticker', visual=True, w=512, h=512,
                                       sticker_id=ident, reply_to=params.get('reply_to'), topic_id=thread))
            self.find(peer)['preview'] = 'Sticker ' + self.document_emoji(ident)
            return True
        return None

    async def media_file(self, peer, ident, thumbnail, **options):
        """A made-up picture for a photo, video or sticker of the sample chats: a diagonal gradient
        in the message's proportions (a sticker is a round blob), written once to a temporary folder."""
        import os
        import pathlib
        import tempfile
        message = self.message(peer, ident)
        # TG_PREVIEW_AUDIO: a sound file the sample songs and voice notes play.
        audio = os.environ.get('TG_PREVIEW_AUDIO')
        if message is not None and message.get('kind') == 'audio' and not thumbnail and audio and pathlib.Path(audio).is_file():
            return pathlib.Path(audio)
        if message is None or not message.get('visual'):
            return None
        if message.get('replaced') and pathlib.Path(message['replaced']).is_file():
            return pathlib.Path(message['replaced'])
        # TG_PREVIEW_VIDEO: a video file the sample videos play (their thumbnails stay pictures).
        video = os.environ.get('TG_PREVIEW_VIDEO')
        if video and not thumbnail and message['kind'] in ('video', 'gif') and pathlib.Path(video).is_file():
            return pathlib.Path(video)
        folder = pathlib.Path(tempfile.gettempdir()) / 'tg-native-preview-media'
        folder.mkdir(exist_ok=True)
        path = folder / f"{peer}-{ident}-{message['kind']}.png"
        if not path.is_file():
            width, height = message.get('w') or 320, message.get('h') or 240
            scale = 320 / max(width, height)
            path.write_bytes(_png(max(1, int(width * scale)), max(1, int(height * scale)), message['kind'] == 'sticker',
                                  (ident * 47) % 360))
        await asyncio.sleep(.3)
        return path

    def writer_call(self, name, params):
        """Deterministic editor for screenshots and UI tests. No account data or Telegram calls."""
        from tg_ascii_mobile.ai_writer import _slug
        if params.get('account') != self.account:
            raise ValueError('The active account changed.')
        libraries = self.__dict__.setdefault('_tone_libraries', {})

        def sample(key, title, emoji, slug='', **extra):
            return dict(key=key, title=title, emoji_id=emoji, slug=slug, link='https://t.me/addstyle/' + slug if slug else '',
                        **{'creator': False, 'saved': True, 'prompt': '', 'display_author': False, 'author': '', **extra})

        tones = libraries.setdefault(self.account, {
            'default:formal': sample('default:formal', 'Formal', '8502'),
            'default:short': sample('default:short', 'Breve', '8501'),
            'default:tribal': sample('default:tribal', 'Tribal', '8504'),
            'default:corp': sample('default:corp', 'Corporativo', '8505'),
            'default:biblical': sample('default:biblical', 'Bíblico', '8506'),
            'default:viking': sample('default:viking', 'Vikingo', '8507'),
            'default:zen': sample('default:zen', 'Zen', '8508'),
            'id:7101': sample('id:7101', 'Cercano', '8503', 'cercano', creator=True, prompt='Usa un tono cercano y amable.'),
        })
        if name == 'ai_tones':
            return dict(tones=[dict(row) for row in tones.values() if row['saved']], title_max=12, prompt_max=1024, examples=3)

        def answer(text, formats=(), custom=()):
            positions = [0]
            for ch in text:
                positions.append(positions[-1] + (2 if ord(ch) > 0xffff else 1))
            return dict(text=text, formats=[[positions[a], positions[b], kind, arg] for a, b, kind, arg in formats],
                        draft_formats=formats, custom=custom, emojis=[[ident, alt] for a, b, ident, alt in custom])

        key = params.get('tone') or ''
        if name == 'ai_write':
            text = params['text']
            if key and key not in tones:
                raise ValueError('Unknown tone')
            prefix = ''
            if params.get('language'):
                prefix += '[' + params['language'].upper() + '] '
            if key or params.get('prompt'):
                prefix += 'Por favor, confirma la reunión.\n'
            if params.get('proofread') or key:
                text = text.replace('miercoles', 'miércoles').replace('cafeteria', 'cafetería')
            if params.get('emojify'):
                text += ' ✨'

            def shift(items):
                return [[a + len(prefix), b + len(prefix), *rest] for a, b, *rest in items]

            return answer(prefix + text, shift(params.get('formats', ())), shift(params.get('custom', ())))
        action = params['action']
        values = params.get('values') or {}
        if action == 'applied':
            return {'ok': True}
        if action in ('chat_style', 'set_chat_style'):
            styles = self.__dict__.setdefault('_ai_chat_styles', {})
            location = self.account, values['peer']
            defaults = dict(enabled=False, tone='', language='', proofread=False, emojify=False)
            if action == 'set_chat_style':
                if values['enabled']:
                    styles[location] = {k: values.get(k, v) for k, v in defaults.items()}
                else:
                    styles.pop(location, None)
            return dict(styles.get(location, defaults))
        if action == 'resolve':
            slug = _slug(key)
            saved = next((row for row in tones.values() if row['slug'] == slug), None)
            if not saved:
                key = 'id:' + str(7400 + len(tones))
                saved = tones[key] = sample(key, 'Creativo', '8504', slug, author='Ana Demo', saved=False)
            return {'tone': dict(saved)}
        if action == 'create':
            next_id = self.__dict__.get('_tone_serial', 8000) + 1
            self._tone_serial = next_id
            key = 'id:' + str(next_id)
            tones[key] = sample(key, values['title'], values['emoji_id'], 'demo' + str(next_id), creator=True)
        tone = tones[key]
        if action == 'example':
            num = int(values.get('num', 0))
            before, after = [('¿Nos vemos?', '¿Podríamos reunirnos?'), ('Avísame', 'Quedo a la espera de tu respuesta.'),
                             ('Vale', 'De acuerdo.')][num]
            return dict(before=answer(before), after=answer(after))
        if action in ('create', 'update') and tone['creator']:
            tone.update({field: values[field] for field in ('title', 'emoji_id', 'prompt', 'display_author')})
            return {'tone': dict(tone)}
        if action == 'delete' and tone['creator']:
            del tones[key]
        elif action in ('save', 'remove'):
            tone['saved'] = action == 'save'
        else:
            raise ValueError('Unknown tone operation')
        return {'ok': True}


    async def chat_call(self, name, params):
        """The chat list's methods (phase 2a); None when ``name`` is not one of them."""
        # The real core writes a draft to disk first: it takes a moment longer, as there.
        await asyncio.sleep(.3 if name == 'draft' else .15)
        if name in ('ai_tones', 'ai_tone', 'ai_write'):
            return self.writer_call(name, params)
        if name == 'compose_ai':
            text = str(params['text'])
            mode = params.get('mode', 'proofread')
            if mode == 'translate':
                text = '[' + str(params.get('language') or 'en').upper() + '] ' + text
            elif mode == 'emojify':
                text += ' ✨'
            elif mode == 'proofread':
                text = text.strip()
                text = text[:1].upper() + text[1:]
                if text and text[-1] not in '.!?':
                    text += '.'
            else:
                raise ValueError('Unknown compose mode.')
            return {'text': text, 'emojis': copy.deepcopy(params.get('emojis') or []), 'formats': []}
        if name in ('profile_photos', 'open_profile_photo', 'contact_note', 'contact_photo', 'suggest_birthday',
                    'profile_tab', 'contact_card_appearance', 'personal_channel_preview', 'recent_searches',
                    'frequent_peers', 'folder_membership', 'chats_batch', 'tv_share', 'tv_disconnect'):
            return await self.profile_list_call(name, params)
        if name == 'chats':
            return copy.deepcopy(self.chats)
        if name == 'archived':
            return copy.deepcopy(self.archived)
        if name == 'archived_unread':  # 5.1: the «Archivados» row over the list (Core.archived_unread)
            unread = [chat for chat in self.archived if chat['unread'] or chat['unread_mark']]
            return {'chats': len(unread), 'unmuted': any(not chat['muted'] for chat in unread), 'total': len(self.archived)}
        if name == 'folders':
            return copy.deepcopy(self.folders)
        if name in FOLDER_EDITOR_CALLS:
            return await self.folder_editor_call(name, params)
        if name == 'search_global':
            query = str(params.get('query') or '').strip().lower()
            if len(query) < 2:
                return {'chats': [], 'messages': []}
            people = [_chat(401, 'Canal ' + query.title(), '', 0, kind='channel')]
            messages = [{'peer': chat['id'], 'name': chat['name'],
                         'message': {'id': 1, 'text': chat['preview'], 'date': chat['date']}}
                        for chat in self.chats if query in chat['preview'].lower()]
            return {'chats': people, 'messages': messages}
        answer = self.sticker_call(name, params)
        if answer is not None:
            return answer
        peer = params.get('peer')
        if name == 'read':  # 4.3: «Marcar como leído» from a chat's «Vista previa» (Core.api_read)
            chat = self.find(peer)
            chat['unread'], chat['unread_mark'] = 0, False
            print('read: %s marked as read' % chat['name'], flush=True)
            self.emit_chats()
            return {'read': True}
        if name == 'mark_read_chat':
            chat = self.find(peer)
            chat['unread'], chat['unread_mark'] = 0, False
            self.emit_chats()
            return {'read': True}
        if name == 'mark_unread':
            self.find(peer)['unread_mark'] = bool(params.get('unread'))
            self.emit_chats()
            return {'queued': False}
        if name == 'mute_chat':
            self.find(peer)['muted'] = bool(params.get('muted'))
            self.emit_chats()
            return {'queued': False}
        if name == 'pin_chat':
            chat = self.find(peer)
            chat['pinned'] = bool(params.get('pinned'))
            self.chats.remove(chat)
            self.chats.insert(0, chat)
            self.reorder()
            self.emit_chats()
            return {'queued': False}
        if name == 'archive_chat':
            chat = self.find(peer)
            archived = bool(params.get('archived'))
            (self.chats if chat in self.chats else self.archived).remove(chat)
            chat['archived'], chat['pinned'] = archived, False
            (self.archived if archived else self.chats).insert(0, chat)
            self.reorder()
            self.emit_chats()
            return {'queued': False}
        if name == 'move_pin':
            direction = params.get('direction')
            pinned = [chat for chat in self.chats if chat['pinned']]
            chat = self.find(peer)
            if direction not in (-1, 1) or chat not in pinned:
                raise ValueError('Invalid move')
            index = pinned.index(chat)
            target = index + direction
            if 0 <= target < len(pinned):
                pinned[index], pinned[target] = pinned[target], pinned[index]
                self.chats = pinned + self.chats[len(pinned):]
                self.emit_chats()
            return True
        if name == 'folder_pin':
            folder = next(item for item in self.folders if item['id'] == params.get('folder'))
            pins = folder['pins']
            if params.get('direction') is None:
                if peer in pins:
                    pins.remove(peer)
                if params.get('pinned'):
                    pins.insert(0, peer)
            else:
                index = pins.index(peer)
                target = index + params['direction']
                if 0 <= target < len(pins):
                    pins[index], pins[target] = pins[target], pins[index]
            return copy.deepcopy(self.folders)
        if name == 'resolve':
            from tg_ascii.i18n import tr
            value = str(params.get('value') or '').strip().lstrip('@')
            if len(value) < 3:
                raise ValueError(tr('Sin resultados.'))
            if value.lower() == 'noticiastec':
                return copy.deepcopy(self.find(-1001000000302))
            try:
                return copy.deepcopy(self.find(500 + len(value)))
            except ValueError:
                chat = _chat(500 + len(value), '@' + value, '', 0)
                self.extra.append(chat)
                return copy.deepcopy(chat)
        if name == 'saved_messages':
            return {'id': 900}
        if name == 'contact_facts':
            if params.get('account') != self.account:
                return {}
            contact = any(item['id'] == peer for item in self.contacts)
            # Ana has both dates, Bruno just a message and Carmen just a saved-contact date.
            dates = {}
            if peer in (201, 203) and contact:
                dates['saved_contact_at'] = 1609502400
            if peer in (201, 202):
                dates['first_message_at'] = 1643803200
            if contact:
                dates['mutual_contact'] = peer == 201
            return dates
        if name == 'profile':
            data = sample_profile(self.find(peer), self.blocked.get(peer, False))
            if data['kind'] in ('group', 'channel'):
                self.community_profile(data)
            if data['kind'] == 'user' and not data['is_self']:
                found = next((item for item in self.contacts if item['id'] == peer), None)
                data['contact'] = found is not None
                if found:
                    data.update(first=found['first'], last=found['last'], mutual_contact=peer == 201)
            return self.preview_card(data)
        answer = self.community_call(name, peer, params)
        if answer is not None:
            return answer
        answer = self.contact_call(name, peer, params)
        if answer is not None:
            return answer
        if name == 'shared_media':
            kind = params.get('kind') or 'photos'
            items = self.shared_items(peer, kind)
            offset = int(params.get('offset') or 0)
            page = [item for item in items if not offset or item['id'] < offset][:50]
            await asyncio.sleep(.25)
            return copy.deepcopy(page)
        if name == 'block':
            self.blocked[peer] = bool(params.get('blocked'))
            return True
        if name == 'join':
            self.folder_unjoined = [row for row in self.folder_unjoined if row['id'] != int(peer)]
            return True
        answer = self.thread_call(name, peer, params)
        if answer is not None:
            return answer
        answer = await self.backdrop_call(name, params)
        if answer is not None:
            return answer
        answer = self.privacy_call(name, peer, params)
        if answer is not None:
            return answer
        answer = self.conversation_call(name, peer, params)
        if answer is not None:
            return answer
        if name == 'reconnect':
            return 'online'
        return None

    # ---- phase 3j: a bot's buttons, a post's comments, and clearing, leaving or deleting a chat

    def discussion(self, channel, post):
        """The root of [post]'s comments in the discussion group, made with them the first time."""
        key = (channel, post)
        if key not in self.roots:
            source = self.message(channel, post)
            group = self.history(DISCUSSION)
            self.next_id += 1
            root = _message(self.next_id, source['text'], int(time.time() - source['date']) // 60, sender=self.find(channel)['name'],
                            sender_id=channel, forwarded=self.find(channel)['name'])
            group.append(root)
            people = [('Luis', 7101, 1), ('Marta', 7102, 4), ('Sergio', 7103, 6)]
            count = source.get('comments') or 0
            for index in range(count):
                who, sender_id, color = people[index % len(people)]
                self.next_id += 1
                group.append(_message(self.next_id, COMMENTS[index % len(COMMENTS)], (count - index) * 3, sender=who,
                                      sender_id=sender_id, color=color, thread_root=root['id']))
            self.roots[key] = root['id']
            self.posts[root['id']] = key
        return self.roots[key]

    def comments_page(self, root, before=None):
        items = [item for item in self.history(DISCUSSION) if item.get('thread_root') == root
                 and (before is None or item['id'] < before)]
        page = items[-8:]
        more = len(items) > len(page)
        return {'messages': copy.deepcopy(page), 'next': page[0]['id'] if more else None, 'more': more}

    def placed(self, peer, message):
        """A message written in a thread: a forum's topic, or (outside forums) a post's comments, whose post
        then counts one more."""
        thread = message.get('topic_id')
        if thread is not None and not self.find(peer)['forum']:
            message['topic_id'], message['thread_root'] = None, thread
            self.commented(thread)
        return message

    def commented(self, root):
        """A comment arrived: its post counts one more (Telegram edits the post)."""
        if root not in self.posts:
            return
        channel, post = self.posts[root]
        message = self.message(channel, post)
        message['comments'] = (message.get('comments') or 0) + 1
        self.emit('edit', {'peer': channel, 'message': copy.deepcopy(message)})

    def thread_call(self, name, peer, params):
        """Phase 3j's methods; None for other names."""
        from tg_ascii.i18n import tr
        if name == 'bot_button':
            message = self.message(peer, int(params.get('id')))
            row, column = int(params.get('row')), int(params.get('column'))
            key = next((key for line in message.get('keyboard') or () for key in line
                        if key['row'] == row and key['column'] == column and key['signature'] == params.get('signature')), None)
            if key is None or not key['supported']:
                raise ValueError(tr('This button is no longer available.'))
            text = key['text']
            if key['kind'] == 'callback':
                weather = {'Madrid': '18 °C y sol', 'Barcelona': '21 °C, nubes y claros'}[text]
                message['text'] = 'El tiempo en %s: %s' % (text, weather)
                message['edited'] = True
                self.later(.2, lambda: self.emit('edit', {'peer': peer, 'message': copy.deepcopy(message)}))
                return {'notice': text + ': ' + weather, **({'alert': True} if text == 'Barcelona' else {})}
            if key['kind'] == 'url':
                return {'url': 'https://telegram.org'}
            if key['kind'] == 'copy':
                return {'copy': 'TG-4000'}
            if key['kind'] == 'profile':
                return {'profile': 201}
            return {'notice': 'This button needs the desktop app.'}
        if name == 'comments':
            root = self.discussion(peer, int(params.get('id')))
            found = next(item for item in self.history(DISCUSSION) if item['id'] == root)
            page = self.comments_page(root)
            return {'peer': DISCUSSION, 'root_id': root, 'root': copy.deepcopy(found),
                    'draft': self.draft_record(DISCUSSION, root),
                    'outbox': [dict(item) for item in self.outbox.get(DISCUSSION, ()) if item.get('thread_root') == root],
                    **page, **self.translation_state(DISCUSSION, page['messages'], root)}
        if name == 'comments_older':
            root = int(params.get('root_id'))
            page = self.comments_page(root, int(params.get('offset') or 0) or None)
            return {**page, **self.translation_state(DISCUSSION, page['messages'], root)}
        if name == 'linked_discussion':
            if peer == CHANNEL:
                group = self.find(DISCUSSION)
            elif peer == DISCUSSION:
                group = self.find(CHANNEL)
            else:
                return NULL
            return {'peer': group['id'], 'title': group['name'], 'forum': False, 'kind': group['kind']}
        if name == 'clear_chat':
            chat = self.find(peer)
            self.histories[peer] = []
            self.pins.pop(peer, None)
            chat.update(preview='', unread=0, unread_mark=False, status='', out=False)
            self.emit_chats()
            return {'queued': False, 'message': None}
        if name in ('leave_chat', 'delete_chat'):
            chat = self.find(peer)
            for rows in (self.chats, self.archived):
                if chat in rows:
                    rows.remove(chat)
            # It can still be looked at (its profile), as in Telegram.
            if chat not in self.extra:
                self.extra.append(chat)
            for folder in self.folders:
                folder['chats'] = [item for item in folder['chats'] if item != peer]
                folder['pins'] = [item for item in folder['pins'] if item != peer]
            self.emit_chats()
            return {'queued': False, 'message': None}
        return None

    # ---- phase 3k: secret chats and exporting a chat

    def secret_info(self, peer):
        from tg_ascii.i18n import tr
        if peer not in self.secrets:
            raise ValueError(tr('No hay sesión de chat secreto activa.'))
        return dict(self.secrets[peer])

    def publish_export(self, job):
        job['revision'] += 1
        self.emit('chat_export', {key: value for key, value in job.items() if not key.startswith('_')})

    def export_step(self, key, ident):
        """One step of a made-up export: ten messages (and two files) every half second."""
        job = self.exports.get(key)
        if job is None or job['id'] != ident or job['state'] != 'working':
            return
        job['phase'] = 'messages'
        job['messages'] = min(job['_total'], job['messages'] + 10)
        if job['_media']:
            job['files'] += 2
            job['bytes'] += 2 * 350_000
            job['skipped'] += 1 if job['bytes'] > job['_max'] else 0
        job['bytes'] += 12_000
        if job['messages'] >= job['_total']:
            job.update(state='ready', phase='done')
        self.publish_export(job)
        if job['state'] == 'working':
            self.later(.5, lambda: self.export_step(key, ident))

    # -- phase 3l: chat backgrounds (wallpapers.py) and automatic translation (chat_translations.py) --------
    def appearance_record(self):
        """What Core.appearance gives the pages: the interface's picture, every chat background and the rest
        of the appearance file (swipes, typeface, view, Composition of the interface...)."""
        from tg_ascii_mobile.native_ui import native_options
        from tg_ascii_mobile.presentation import validated
        look = self.look_values
        return {'background': self.interface_picture.name if self.interface_picture else '', 'dim': look.get('dim', 55),
                'chats': {}, 'chat_sync': {}, 'chat_wallpapers': copy.deepcopy(self.walls),
                'chat_themes': copy.deepcopy(self.chat_themes.get(self.account, {})),
                'windows': copy.deepcopy(self.window_layouts.get(self.account, [])),
                'swipe_right': look.get('swipe_right', 'read'), 'swipe_left': look.get('swipe_left', 'menu'),
                'font': look.get('font', ''), 'layout': look.get('layout', 'auto'), 'side_width': look.get('side_width', 0),
                'keep_connected': look.get('keep_connected', False),
                'background_sync': look.get('background_sync', False), 'native_dialogs': look.get('native_dialogs', False),
                'watch_own': look.get('watch_own', False), 'effects': copy.deepcopy(look.get('effects', {})),
                'native': native_options(look.get('native')), 'presentation': self.presentation_values(),
                'color_stops': copy.deepcopy(look.get('color_stops', {})),
                'brand_logo': self.brand_logo(look.get('brand_logo')),
                'brand_photo': self.logo_photo.name if self.logo_photo else ''}

    def presentation_values(self):
        """Core.appearance's «Composición de la interfaz», with 4.1's navigation as a file of 4.0.1 had it."""
        from tg_ascii_mobile.native_ui import legacy_navigation
        from tg_ascii_mobile.presentation import validated
        presentation = validated(self.look_values.get('presentation'))
        navigation = legacy_navigation(self.look_values)
        if navigation is not None:
            presentation['navigation'] = navigation
        return presentation

    @staticmethod
    def brand_logo(values=None):
        """Core.brand_logo: the logo's variant, colour and theme, anything unknown at the default icon's."""
        from tg_ascii.logos import LOGO_PALETTES, VARIANTS
        from tg_ascii_mobile.native_logos import NATIVE_LOGOS
        variant, theme, color = NATIVE_LOGOS['default']
        result = {'variant': variant, 'theme': theme, 'color': color}
        for key, allowed in (('variant', VARIANTS), ('color', LOGO_PALETTES), ('theme', ('dark', 'light'))):
            if isinstance((values or {}).get(key), str) and values[key] in allowed:
                result[key] = values[key]
        return result

    async def brand_logo_file(self, variant, theme, color):
        """/logo (Core.brand_logo_file): TeleGraph's logo drawn in a temporary folder."""
        from tg_ascii.logos import LOGO_PALETTES, VARIANTS, brand_asset_path
        if variant not in VARIANTS or theme not in ('dark', 'light') or color not in LOGO_PALETTES:
            return None
        return await asyncio.to_thread(brand_asset_path, self.wallpaper_folder(), variant, theme, color, size=1024)

    def official_logo_file(self, key):
        return None

    def logo_photo_file(self, name):
        """/logo?photo= (Core.logo_photo_file): App logos' own picture."""
        picture = self.logo_photo
        return picture if picture is not None and name == picture.name and picture.is_file() else None

    def own_picture(self, key, folder):
        """Core.background_image: a copy of a chosen picture, oriented, at most 2560 px, JPEG, named by a uuid."""
        import uuid
        from PIL import Image, ImageOps
        source = self.staged(key)
        target = self.wallpaper_folder() / folder / (uuid.uuid4().hex + '.jpg')
        target.parent.mkdir(exist_ok=True)
        try:
            with Image.open(source) as image:
                image = ImageOps.exif_transpose(image).convert('RGB')
                image.thumbnail((2560, 2560))
                image.save(target, format='JPEG', quality=88)
        finally:
            source.unlink(missing_ok=True)
        return target

    def background_file(self, name):
        """/background: the interface's picture of Personalization."""
        picture = self.interface_picture
        return picture if picture is not None and name == picture.name and picture.is_file() else None

    def wallpaper_folder(self):
        import pathlib
        import tempfile
        if self.wall_folder is None:
            self.wall_folder = pathlib.Path(tempfile.mkdtemp(prefix='tg-preview-walls-'))
            (self.wall_folder / 'previews').mkdir()
        return self.wall_folder

    def chat_wallpaper_file(self, account, name, preview=False):
        """/chat-wallpaper (ChatWallpapers.chat_wallpaper_file)."""
        import re
        if account != self.account or self.wall_folder is None or not re.fullmatch(r'[a-f0-9]{32}\.(jpg|svg)', str(name)):
            return None
        path = (self.wall_folder / 'previews' if preview else self.wall_folder) / str(name)
        return path if path.is_file() else None

    def landscape(self):
        """The «montañas» picture: a sky and two rows of mountains."""
        from PIL import Image, ImageDraw
        path = self.wallpaper_folder() / 'mountains.jpg'
        if not path.is_file():
            image = Image.new('RGB', (900, 1200))
            draw = ImageDraw.Draw(image)
            for y in range(1200):
                t = y / 1199
                draw.line([(0, y), (900, y)], fill=(round(40 + 150 * t), round(90 + 110 * t), round(160 + 60 * t)))
            draw.polygon([(0, 760), (220, 430), (420, 720), (640, 380), (900, 700), (900, 1200), (0, 1200)], fill=(70, 92, 120))
            draw.polygon([(0, 950), (260, 700), (520, 940), (760, 760), (900, 860), (900, 1200), (0, 1200)], fill=(38, 64, 58))
            image.save(path, format='JPEG', quality=88)
        return path

    def render_backdrop(self, source, record, options, picture):
        """The picture (jpg) or the vector pattern (svg) the real core renders (wallpaper_render, web_pattern)."""
        import gzip
        import uuid
        from types import SimpleNamespace
        from telethon import types
        from tg_ascii.wallpaper_render import render_wallpaper
        from tg_ascii_mobile.wallpapers import COLOR_FIELDS, wallpaper_options, web_pattern
        base = types.WallPaperSettings(motion=record.get('motion'), blur=record.get('blur'), intensity=record.get('intensity'),
                                       rotation=record.get('rotation'),
                                       **{field: int(color[1:], 16) for field, color in zip(COLOR_FIELDS, record.get('colors') or ())})
        settings = wallpaper_options(options or {}, base)
        folder = self.wallpaper_folder()
        name = uuid.uuid4().hex
        if source == 'gallery' and record.get('pattern'):
            pattern = folder / 'pattern.tgv'
            with gzip.open(pattern, 'wb') as stream:
                stream.write(PATTERN_SVG.encode())
            target = folder / (name + '.svg')
            web_pattern(pattern, target, settings)
        else:
            document = picture is not None
            render_wallpaper(SimpleNamespace(settings=settings, document=document, pattern=False), picture, folder / (name + '.jpg'))
            target = folder / (name + '.jpg')
        return target, bool(settings.motion)

    def theme_catalogue(self, general):
        rows = []
        for i, (name, emoji, accent, outgoing, colors) in enumerate((
                ('Aurora', '🌷', '#c3377d', ['#f1888d', '#cb3e88'], ['#f8e9dc', '#f7bdd2']),
                ('Laguna', '🐳', '#267fd1', ['#2974e3', '#6752ca'], ['#abe4e2', '#97b5ea']),
                ('Jardín', '🌿', '#219571', ['#21c09e', '#27864b'], ['#dfeca6', '#99cda9']))):
            day = dict(accent=accent, outbox=accent, incoming='#ffffff', outgoing=outgoing,
                       colors=colors, pattern='7003', intensity=45, animated=True)
            night = dict(day, incoming='#232b37', accent=outgoing[0], colors=['#162334', '#373453'], intensity=-45)
            rows.append(dict(id=str(9000 + i), name=name, emoticon=emoji, light=day, dark=night))
        return rows + (list(self.cloud_themes.get(self.account, {}).values()) if general else [])

    async def preview_chat_theme(self, name, params):
        target = str(params.get('target', 'all'))
        mode = 'dark' if params.get('dark') else 'light'
        if name == 'chat_themes':
            return copy.deepcopy(self.theme_catalogue(target == 'all'))
        themes = self.chat_themes.setdefault(self.account, {})
        key = params['theme_id']
        if name == 'save_chat_theme':
            own = self.cloud_themes.setdefault(self.account, {})
            key = key or uuid4().hex
            row = own.setdefault(key, dict(id=key, emoticon='', creator=True, link='https://t.me/addtheme/' + key))
            row['name'] = params['name']
            row[mode] = dict(params['settings'], incoming='#232b37' if mode == 'dark' else '#ffffff')
        if key:
            row = copy.deepcopy(next(item for item in self.theme_catalogue(target == 'all') if item['id'] == key))
            for variant in ([mode] if target == 'all' else ['light', 'dark']):
                if variant not in row:
                    continue
                palette = row[variant]
                record = next((item for item in WALLPAPER_GALLERY if item['id'] == palette.get('pattern')), {})
                file, _ = await asyncio.to_thread(self.render_backdrop, 'gallery', record, palette, None)
                palette['file'] = file.name
            self.walls.pop(target, None)
            if target == 'all':
                themes.setdefault(target, {})[mode] = dict(row[mode], **{k: row[k] for k in row if k not in ('light', 'dark')})
            else:
                themes[target] = row
        elif target == 'all':
            themes.get(target, {}).pop(mode, None)
        else:
            themes.pop(target, None)
        look = self.appearance_record()
        self.emit('appearance', look)
        return look

    def telegram_wall(self, peer):
        """The background Telegram has for a chat: what was synced to it, or Ana's own (the «atardecer»)."""
        if peer not in self.telegram_walls and peer == '201':
            target, motion = self.render_backdrop('gallery', WALLPAPER_GALLERY[1], {}, None)
            self.telegram_walls[peer] = {'file': target.name, 'motion': motion}
        return self.telegram_walls.get(peer)

    def translation_key(self, peer, root=None):
        return peer if root is None else (peer, root)

    def translation_state(self, peer, messages, root=None):
        """Core.translation_state: the chat's language and the translations already kept for these messages."""
        key = self.translation_key(peer, root)
        language = self.chat_translations.get(key)
        translated = {}
        if language:
            for item in messages:
                hit = self.translated.get((key, language, item['id']))
                if hit and hit[0] == (item.get('text') or item.get('caption') or ''):
                    translated[str(item['id'])] = copy.deepcopy(hit[1])
        return {'translate': language, 'translated': translated}

    async def backdrop_call(self, name, params):
        """Phase 3l's methods; None for other names."""
        from tg_ascii.i18n import tr
        if name in ('wallpaper_gallery', 'wallpaper_preview', 'apply_chat_wallpaper', 'remote_chat_wallpaper',
                    'follow_chat_wallpapers', 'chat_themes', 'apply_chat_theme', 'save_chat_theme') \
                and params.get('account') != self.account:
            raise ValueError('The active account changed.')
        if name in ('chat_themes', 'apply_chat_theme', 'save_chat_theme'):
            return await self.preview_chat_theme(name, params)
        if name == 'wallpaper_gallery':
            await asyncio.sleep(.3)
            self.gallery_open = True
            return copy.deepcopy(WALLPAPER_GALLERY)
        if name == 'wallpaper_preview':
            # 4.1: the gallery's small picture of a background (MobileCore.api_wallpaper_preview).
            import hashlib
            from types import SimpleNamespace
            from tg_ascii_mobile.wallpapers import gallery_preview
            record = next((item for item in WALLPAPER_GALLERY if item['id'] == str(params.get('id'))), None)
            if record is None or not self.gallery_open:
                raise ValueError('Reopen the wallpaper gallery')
            name = hashlib.sha256(record['id'].encode()).hexdigest()[:32] + '.jpg'
            target = self.wallpaper_folder() / 'previews' / name
            if not target.is_file():
                await asyncio.sleep(.2)
                colors = [int(color[1:], 16) for color in record['colors']] + [None] * 4
                settings = SimpleNamespace(background_color=colors[0], second_background_color=colors[1],
                                           third_background_color=colors[2], fourth_background_color=colors[3],
                                           intensity=record['intensity'], rotation=record['rotation'] or 0)
                source = self.landscape() if record['has_file'] and not record['pattern'] else None
                shown = SimpleNamespace(settings=settings, pattern=record['pattern'])
                await asyncio.to_thread(gallery_preview, shown, source, target)
            return name
        if name == 'follow_chat_wallpapers':
            self.walls['_follow'] = bool(params.get('enabled'))
            look = self.appearance_record()
            self.emit('appearance', look)
            return look
        if name == 'remote_chat_wallpaper':
            peer = str(int(params.get('peer')))
            await asyncio.sleep(.4)
            mine = self.walls.get(peer) or {}
            if not (self.walls.get('_follow') or mine.get('sync')):
                return NULL
            return copy.deepcopy(self.telegram_wall(peer)) or NULL
        if name == 'apply_chat_wallpaper':
            return await self.apply_wallpaper(params)
        if name == 'set_chat_translation':
            peer = int(params.get('peer'))
            root = int(params['thread_root']) if params.get('thread_root') else None
            language = str(params.get('language') or '') or None
            if self.find(peer)['kind'] == 'secret':
                raise ValueError('Secret chat messages cannot be translated by Telegram.')
            if language and self.account not in PREMIUM:
                raise ValueError(tr('Automatic chat translation requires Telegram Premium.'))
            key = self.translation_key(peer, root)
            if language:
                self.chat_translations[key] = language
            else:
                self.chat_translations.pop(key, None)
            messages = [item for item in self.history(peer) if root is None or item.get('thread_root') == root]
            result = self.translation_state(peer, messages, root)
            self.emit('chat_translation', {'account': self.account, 'peer': peer, 'thread_root': root, **result})
            return result
        return None

    async def apply_wallpaper(self, params):
        """ChatWallpapers.api_apply_chat_wallpaper: a preview, or the chat's (or every chat's) background."""
        import shutil
        from tg_ascii.i18n import tr
        target, source = str(params.get('target') or 'all'), str(params.get('source') or 'fill')
        sync, preview, options = str(params.get('sync') or ''), bool(params.get('preview')), params.get('options') or {}
        if sync not in ('', 'devices', 'both') or (target == 'all' and sync == 'both') or \
                (source == 'interface' and (sync or target == 'all')):
            raise ValueError('Invalid wallpaper scope')
        target = 'all' if target == 'all' else str(int(target))
        folder = self.wallpaper_folder()
        old = self.walls.get(target) or {}
        record, picture, original, key = {}, None, None, params.get('key')
        if source == 'gallery':
            record = next((item for item in WALLPAPER_GALLERY if item['id'] == str(params.get('catalog_id'))), None)
            if record is None or not self.gallery_open:
                raise ValueError('Reopen the wallpaper gallery')
            picture = self.landscape() if record['has_file'] and not record['pattern'] else None
        elif source == 'image':
            if key:
                picture = self.staged(key)
            elif old.get('original') and (folder / old['original']).is_file():
                picture = original = folder / old['original']
            else:
                raise ValueError('Choose an image')
        elif source not in ('fill', 'reset', 'interface'):
            raise ValueError('Invalid wallpaper source')
        await asyncio.sleep(.5 if preview else .8)
        made, motion = (None, False) if source in ('reset', 'interface') else self.render_backdrop(source, record, options, picture)
        if preview:
            if made is None:
                raise ValueError('Select a wallpaper')
            made.replace(folder / 'previews' / made.name)
            return {'file': made.name, 'motion': motion}
        if sync == 'both':
            if self.find(int(target))['kind'] != 'user':
                raise ValueError('Both participants requires a private chat')
            if self.account not in PREMIUM:
                made and made.unlink(missing_ok=True)
                raise ValueError(tr('Setting a background for both people requires Telegram Premium. You can apply it just for yourself.'))
        if made is not None:
            self.walls[target] = {'file': made.name, 'motion': motion, 'sync': sync, 'source': source, 'options': options,
                                  'catalog_id': str(params.get('catalog_id')) if source == 'gallery' else None}
            if source == 'image':
                if key:
                    original = folder / (made.stem[::-1] + '.jpg')
                    shutil.copy(picture, original)
                    self.attachment_call('discard_files', None, {'keys': [key]})
                self.walls[target]['original'] = original.name
        elif source == 'interface':
            self.walls[target] = {'interface': True}
        else:
            self.walls.pop(target, None)
        if sync and target != 'all':
            if made is not None:
                copied = folder / (made.stem[::-1][:16] + made.stem[:16] + made.suffix)
                shutil.copy(made, copied)
                self.telegram_walls[target] = {'file': copied.name, 'motion': motion}
            else:
                self.telegram_walls.pop(target, None)
        if old.get('file') and old.get('file') != (self.walls.get(target) or {}).get('file'):
            (folder / old['file']).unlink(missing_ok=True)
        look = self.appearance_record()
        self.emit('appearance', look)
        return look

    def privacy_call(self, name, peer, params):
        """Phase 3k's methods (secret chats and exports); None for other names."""
        from tg_ascii.i18n import tr
        if name == 'secret_start':
            from tg_ascii.secret_chats import format_ttl, secret_peer_id
            from tg_ascii.secret_tl import SECRET_LAYER, key_visual_fingerprint, secret_key_hash
            person = self.find(peer)
            if person['kind'] != 'user' or person['self']:
                raise ValueError(tr('Choose a person, not a channel or group.'))
            self.next_secret += 1
            ident = secret_peer_id(self.next_secret)
            look = key_visual_fingerprint(secret_key_hash(bytes((self.next_secret * 37 + index * 11) % 256 for index in range(256))))
            self.secrets[ident] = {'chat_id': self.next_secret, 'peer_id': ident, 'user_id': peer, 'user_name': person['name'],
                                   'is_admin': True, 'state': 'active', 'ttl': 0, 'ttl_label': format_ttl(0),
                                   'layer': SECRET_LAYER, 'peer_layer': SECRET_LAYER, 'key_fingerprint': 'A1B2C3D4E5F60718',
                                   'emojis': look['emojis'], 'hex': look['hex'], 'grid': look['grid'],
                                   'in_seq_no': 0, 'out_seq_no': 0, 'key_use_count': 0}
            notice = tr('🔒 Chat secreto establecido (cifrado de extremo a extremo).')
            chat = _chat(ident, '🔒 ' + person['name'], notice, 0, kind='secret')
            self.histories[ident] = [_message(1, notice, 0, service=True)]
            self.chats.insert(len([item for item in self.chats if item['pinned']]), chat)
            self.emit_chats()
            return copy.deepcopy(chat)
        if name == 'secret_info':
            return {**self.secret_info(peer), 'ttl_choices': list(SECRET_TTLS)}
        if name == 'secret_ttl':
            from tg_ascii.secret_chats import format_ttl
            info = self.secrets[peer] if peer in self.secrets else self.secret_info(peer)
            info.update(ttl=max(0, int(params.get('seconds') or 0)))
            info['ttl_label'] = format_ttl(info['ttl'])
            return dict(info)
        if name == 'secret_rekey':
            self.secret_info(peer)
            self.secrets[peer]['key_use_count'] = 0
            return dict(self.secrets[peer])
        if name == 'secret_screenshot':
            self.secret_info(peer)
            return True
        if name == 'secret_discard':
            self.secret_info(peer)
            self.secrets.pop(peer)
            self.histories.pop(peer, None)
            self.chats = [chat for chat in self.chats if chat['id'] != peer]
            self.emit_chats()
            return True
        if name.startswith('export_'):
            account = params.get('account')
            if account != self.account:
                raise PermissionError('account')
            if type(peer) is not int or not peer or peer <= -2_000_000_000_000:
                raise ValueError('unsupported_chat')
            key = (account, peer)
            job = self.exports.get(key)
            if name == 'export_info':
                chat = self.find(peer)
                return {'peer': peer, 'account': account, 'name': chat['name'],
                        'job': {k: v for k, v in job.items() if not k.startswith('_')} if job else None}
            if name == 'export_start':
                limit, media, kind = params.get('max_file_bytes', 20 * 1024 * 1024), params.get('include_media', False), params.get('format', 'html')
                if (kind not in ('html', 'json', 'both') or type(media) is not bool or type(limit) is not int
                        or not 1 <= limit <= 4 * 1024 ** 3):
                    raise ValueError('invalid_export_options')
                if job is None:
                    self.next_id += 1
                    job = self.exports[key] = {
                        'account': account, 'peer': peer, 'id': 'export%d' % self.next_id, 'state': 'working', 'revision': 0,
                        'phase': 'preparing', 'messages': 0, 'files': 0, 'bytes': 0, 'skipped': 0, 'error': None,
                        'retry_after': 0, 'scope': 'own' if self.find(peer)['kind'] == 'channel' else 'all',
                        '_total': len(self.history(peer)), '_media': media, '_max': limit}
                    ident = job['id']
                    self.later(.5, lambda: self.export_step(key, ident))
                return {k: v for k, v in job.items() if not k.startswith('_')}
            if job is None or job['id'] != params.get('id'):
                raise LookupError('export')
            if name == 'export_status':
                return {k: v for k, v in job.items() if not k.startswith('_')}
            if name == 'export_cancel':
                if job['state'] == 'working':
                    job['state'] = 'cancelled'
                    self.publish_export(job)
                return {k: v for k, v in job.items() if not k.startswith('_')}
            if name == 'export_discard':
                self.exports.pop(key)
                return True
            if name == 'export_open':
                if job['state'] != 'ready' or params.get('action', 'share') not in ('share', 'choose', 'save'):
                    raise ValueError('destination_unavailable')
                print('export_open: the system would %s TeleGraph.zip now' % params.get('action', 'share'), flush=True)
                return {'opened': True}
        return None

    def _saved_state(self):
        return self.saved_states.setdefault(self.account, {
            'chats': False, 'pins': [201, -1001000000301], 'names': {'❤️': 'Favoritos', '📚': 'Estudios'},
            'tags': {1003: ['❤️', '📚'], 1004: ['📚'], 1013: ['❤️']}})

    def history(self, peer):
        if peer not in self.histories:
            chat = self.find(peer)
            self.histories[peer] = self.forum_history(peer) if chat['forum'] else sample_history(chat)
        if peer == 900:
            tags = self._saved_state()['tags']
            for row in self.histories[peer]:
                if row['id'] in tags:
                    row.update(saved_tags=tags[row['id']][:], legacy_reactions=False,
                               reactions=[[v, 1, True] for v in tags[row['id']]])
        return self.histories[peer]

    def forum_history(self, peer):
        """Phase 3e: messages in each topic; General's are many (a page before to load)."""
        topics = self.topics_of(peer)
        people = [('Luis', 7101, 1), ('Marta', 7102, 4), ('Sergio', 7103, 6)]
        messages = []
        for index in range(80):
            topic = topics[0] if index % 2 == 0 else topics[1 + (index // 2) % (len(topics) - 1)]
            who, sender_id, color = people[index % len(people)]
            messages.append(_message(1000 + index, topic['title'] + ': ' + CHATTER[(index // 2) % len(CHATTER)], (80 - index) * 23,
                                     out=index % 5 == 2, sender=who, sender_id=sender_id, color=color, topic_id=topic['id']))
        for topic in topics:
            mine = [item['id'] for item in messages if item['topic_id'] == topic['id']]
            topic['top_message'] = mine[-1] if mine else 0
        notice = next(item for item in messages if item['topic_id'] == 2)
        notice['text'] = 'Avisos: el sábado hay mantenimiento del servidor'
        self.pins[peer] = [notice['id']]
        return messages

    def topics_of(self, peer):
        if peer not in self.topics:
            self.topics[peer] = [_topic(index + 1, title, **extra) for index, (title, extra) in enumerate(TOPIC_SAMPLES)]
        return self.topics[peer]

    def topic(self, peer, ident):
        from tg_ascii.i18n import tr
        found = next((item for item in self.topics_of(peer) if item['id'] == int(ident)), None)
        if found is None:
            raise ValueError(tr('This topic is no longer available.'))
        return found

    def forum_call(self, name, peer, params):
        """Phase 3e: a group's topics and the conversation of each one. None for other names."""
        from tg_ascii.i18n import tr
        if name == 'forum_topics':
            rows = sorted(self.topics_of(peer), key=lambda item: not item['pinned'])
            for row in rows:
                row['draft'] = self.draft_record(peer, row['id'])['text']
            query = str(params.get('query') or '').strip().lower()
            if query:
                return {'topics': copy.deepcopy([item for item in rows if query in item['title'].lower()]),
                        'next_cursor': None, 'can_create': True}
            offset = int((params.get('cursor') or {}).get('offset') or 0)
            page = rows[offset:offset + 3]
            more = offset + 3 < len(rows)
            return {'topics': copy.deepcopy(page), 'next_cursor': {'offset': offset + 3} if more else None, 'can_create': True}
        if name == 'forum_topic_info':
            found = next((item for item in self.topics_of(peer) if item['id'] == int(params.get('topic_id'))), None)
            return NULL if found is None else copy.deepcopy(found)
        if name in ('forum_open', 'forum_older'):
            topic = self.topic(peer, params.get('topic_id'))
            items = [item for item in self.history(peer) if item.get('topic_id') == topic['id']]
            if name == 'forum_older':
                before = int((params.get('before') or {}).get('before') or 0)
                items = [item for item in items if item['id'] < before]
            page = items[-30:]
            more = len(items) > len(page)
            answer = {'messages': copy.deepcopy(page), 'next': {'before': page[0]['id']} if more else None, 'more': more}
            if name == 'forum_older':
                return answer
            if topic['unread_count']:
                topic['unread_count'] = 0
                self.later(.4, lambda: self.emit('forum_topics', {'peer': peer, 'topic_id': topic['id']}))
            thread = topic['id']
            return dict(answer, peer=peer, topic=copy.deepcopy(topic), draft=self.draft_record(peer, thread),
                        outbox=[dict(item) for item in self.outbox.get(peer, ()) if item.get('thread_root') == thread])
        if name == 'forum_manage':
            action = params.get('action')
            rows = self.topics_of(peer)
            if action == 'create':
                title = str(params.get('title') or '').strip()
                if not title:
                    raise ValueError(tr('Nombre del tema'))
                self.next_topic += 1
                self.next_id += 1
                row = _topic(self.next_topic, title, icon_color=0x8EEE98, top_message=self.next_id)
                rows.insert(len([item for item in rows if item['pinned']]), row)
                self.history(peer).append(_message(self.next_id, 'Has creado el tema «%s»' % title, 0, service=True,
                                                   topic_id=row['id']))
                self.later(.2, lambda: self.emit('forum_topics', {'peer': peer}))
                return copy.deepcopy(row)
            topic = self.topic(peer, params.get('topic_id'))
            if action == 'edit':
                if params.get('title') is not None:
                    title = str(params.get('title')).strip()
                    if not title:
                        raise ValueError(tr('Nombre del tema'))
                    topic['title'] = title
                for flag in ('closed', 'hidden'):
                    if params.get(flag) is not None:
                        topic[flag] = bool(params.get(flag))
            elif action == 'pin':
                topic['pinned'] = bool(params.get('pinned'))
            elif action == 'delete':
                rows.remove(topic)
                self.histories[peer] = [item for item in self.history(peer) if item.get('topic_id') != topic['id']]
            else:
                raise ValueError('action')
            self.later(.2, lambda: self.emit('forum_topics', {'peer': peer, 'topic_id': topic['id']}))
            return True
        return None

    def shared_items(self, peer, kind):
        """The chat's shared media of one kind (newest first), made up once."""
        key = (peer, kind)
        if key not in self.shared:
            self.shared[key] = sample_shared(peer, kind)
        return self.shared[key]

    def message(self, peer, ident):
        found = next((item for item in self.history(peer) if item['id'] == ident), None)
        if found is None:
            found = next((item for (owner, _), items in self.shared.items() if owner == peer
                          for item in items if item['id'] == ident), None)
        if found is None:
            raise ValueError('message')
        return found

    def staging_path(self, name):
        """A new file for an attachment (Core.staging_path): the server's /upload writes it."""
        import re
        import tempfile
        import uuid
        from pathlib import Path
        if self.staging is None:
            self.staging = Path(tempfile.mkdtemp(prefix='tg-preview-staging-'))
        clean = re.sub(r'[^\w.\- ]+', '_', Path(str(name)).name).strip(' .')[:120] or 'file'
        return self.staging / f'{uuid.uuid4().hex[:12]}-{clean}'

    def staged(self, key):
        """The file behind an attachment's key (Core.staged): /staged serves it."""
        from pathlib import Path
        path = (self.staging / Path(str(key)).name) if self.staging is not None else None
        if path is None or not path.is_file():
            raise ValueError('unknown attachment')
        return path

    def staged_record(self, key):
        path = self.staged(key)
        return {'key': path.name, 'name': path.name.partition('-')[2] or path.name, 'size': path.stat().st_size}

    def draft_record(self, peer, thread=None):
        record = self.drafts.get((self.account, peer, thread)) or {}
        files = []
        for key in record.get('files', ()):
            try:
                files.append(self.staged_record(key))
            except ValueError:
                continue
        return {'text': record.get('text', ''), 'formats': record.get('formats', []), 'custom': record.get('custom', []),
                'reply': record.get('reply'),
                'files': files,
                **({'photo_quality': record['photo_quality']} if record.get('photo_quality') else {})}

    def outbox_items(self, peer):
        return {'account': self.account, 'peer': peer, 'items': list(self.outbox.get(peer, ()))}

    def later(self, seconds, work):
        async def run():
            await asyncio.sleep(seconds)
            work()
        asyncio.get_running_loop().create_task(run())

    def conversation_call(self, name, peer, params):
        """Phase 2b: one chat's conversation. None when ``name`` is not one of its methods."""
        thread = int(params['thread_root']) if params.get('thread_root') else None
        if name in ('system_window', 'window_open', 'window_send', 'window_close'):
            if params.get('account') != self.account:
                raise ValueError('The active account changed.')
            if name == 'system_window':
                return {'opened': False}  # The standalone preview has no platform window host.
            if name == 'window_close':
                return True
            chat = self.find(peer)
            if chat['forum']:
                return {'forum': True, 'chat': copy.deepcopy(chat)}
            if name == 'window_open':
                opened = self.conversation_call('open', peer, params)
                return {key: value for key, value in opened.items() if key not in ('peer', 'outbox')}
            if params.get('keys'):
                return self.conversation_call('send_files', peer, dict(params, caption=params.get('text', '')))
            return self.conversation_call('send', peer, params)
        if name == 'open':
            chat = self.find(peer)
            if params.get('read') is False:
                print('open: %s as a preview (not marked as read)' % chat['name'], flush=True)
            if chat['forum']:  # as Core.open: a group with topics opens as its list of topics
                return {'peer': peer, 'forum': True, 'chat': copy.deepcopy(chat)}
            history = self.history(peer)
            if params.get('read', True) and (chat['unread'] or chat['unread_mark']):
                chat['unread'], chat['unread_mark'] = 0, False
                self.emit('chat', copy.deepcopy(chat))
            status = 'en línea' if chat['online'] else 'últ. vez hace un rato' if chat['kind'] in ('user', 'secret') else '3 miembros'
            self.later(.4, lambda: self.emit('header', {'peer': peer, 'status': status}))
            if peer in self.around:  # as Core.reload_and_read after api_context replaced the cache
                self.around.discard(peer)
                self.later(.5, lambda: self.emit('history', {'peer': peer, 'messages': copy.deepcopy(self.history(peer)[-30:]),
                                                             **self.translation_state(peer, self.history(peer)[-30:])}))
            return {'peer': peer, 'messages': copy.deepcopy(history[-30:]), 'draft': self.draft_record(peer),
                    'outbox': self.outbox_items(peer), 'chat': copy.deepcopy(chat),
                    **self.translation_state(peer, history[-30:])}
        if name == 'older':
            before = int(params.get('before'))
            earlier = [item for item in self.history(peer) if item['id'] < before]
            return {'messages': copy.deepcopy(earlier[-30:]), **self.translation_state(peer, earlier[-30:])}
        if name in ('close', 'typing', 'read'):
            return True
        if name == 'draft':
            files = [self.staged(key).name for key in (params.get('files') or ())[:10]]
            self.drafts[self.account, peer, thread] = {
                'text': str(params.get('text') or ''), 'reply': params.get('reply'), 'files': files,
                'photo_quality': params.get('photo_quality') if files else None,
                'custom': _custom_spans(params.get('custom'), str(params.get('text') or '')),
                'formats': _format_spans(params.get('formats'), str(params.get('text') or ''))}
            if thread is None:
                self.find(peer)['draft'] = self.drafts[self.account, peer, None]['text']
            self.emit('draft', {'account': self.account, 'peer': peer, 'thread_root': thread, 'record': self.draft_record(peer, thread)})
            if thread is None:
                self.emit_chats()
            return True
        if name == 'send':
            text = str(params.get('text') or '')
            if not text.strip():
                raise ValueError('empty')
            self.writable(peer, thread)
            if params.get('schedule'):
                return self.schedule(peer, thread, params, _message(0, text, 0, out=True, reply_to=params.get('reply_to'),
                                                                    topic_id=thread))
            if params.get('silent'):
                self.silent.append(text)
            self.next_id += 1
            ident, key = self.next_id, 'k%d' % self.next_id
            self.outbox.setdefault(peer, []).append({'key': key, 'text': text, 'state': 'sending', 'files': False,
                                                     'full': text, 'error': '', 'reply_to': params.get('reply_to'),
                                                     'created': time.time(), 'thread_root': thread, 'topic_id': thread,
                                                     'photo_quality': None})
            self.forget_draft(peer, thread)
            self.emit('outbox', self.outbox_items(peer))
            emojis = [[ident_, alt] for _, _, ident_, alt in _custom_spans(params.get('custom'), text)]
            formats = _utf16(_format_spans(params.get('spans'), text), text)

            def delivered():
                self.outbox[peer] = [item for item in self.outbox.get(peer, ()) if item['key'] != key]
                message = self.placed(peer, _message(ident, text, 0, out=True, read=False, reply_to=params.get('reply_to'),
                                                     topic_id=thread, custom_emojis=emojis, formats=formats))
                self.history(peer).append(message)
                chat = self.find(peer)
                chat.update(preview=text, date=message['date'], out=True, status='sent')
                self.emit('outbox', self.outbox_items(peer))
                self.emit('message', {'peer': peer, 'message': copy.deepcopy(message)})
                self.emit('chat', copy.deepcopy(chat))

                def seen():
                    message['read'] = True
                    chat['status'] = 'read'
                    self.emit('read', {'peer': peer, 'max_id': ident})
                    self.emit('chat', copy.deepcopy(chat))
                self.later(2, seen)
            self.later(.6, delivered)
            return {'key': key}
        if name == 'edit':
            message = self.message(peer, int(params.get('id')))
            # 4.0.2: with «media», a staged picture replaces the photo, and without «text» the caption stays.
            if params.get('media'):
                message['replaced'] = str(self.staged(params['media']))
            if params.get('text') is None and params.get('media'):
                text = str(message.get('caption' if message.get('visual') else 'text') or '')
            else:
                text = str(params.get('text') or '')
            custom = _custom_spans(params.get('custom'), text)
            message['caption' if message.get('visual') else 'text'] = text
            if params.get('formats') is not None:
                message['formats'] = _utf16(_format_spans(params['formats'], text), text)
            message.update(edit_text=text, edited=True, edited_at=int(time.time()), custom_spans=custom,
                           custom_emojis=[[doc, alt] for _, _, doc, alt in custom])
            self.later(.3, lambda: self.emit('edit', {'peer': peer, 'message': copy.deepcopy(message)}))
            return True
        if name == 'delete':
            ident = int(params.get('id'))
            self.histories[peer] = [item for item in self.history(peer) if item['id'] != ident]
            self.later(.3, lambda: self.emit('delete', {'peer': peer, 'ids': [ident]}))
            return True
        if name == 'react':
            message = self.message(peer, int(params.get('id')))
            value = str(params.get('value') or '')
            mine = next((item for item in message['reactions'] if item[2]), None)
            reactions = [list(item) for item in message['reactions']]
            if mine is not None:
                for item in reactions:
                    if item[0] == mine[0]:
                        item[1], item[2] = item[1] - 1, False
            if value and (mine is None or mine[0] != value):
                found = next((item for item in reactions if item[0] == value), None)
                if found is None:
                    reactions.append([value, 1, True])
                else:
                    found[1], found[2] = found[1] + 1, True
            message['reactions'] = [item for item in reactions if item[1] > 0]
            self.later(.3, lambda: self.emit('edit', {'peer': peer, 'message': copy.deepcopy(message)}))
            return True
        if name == 'search_messages':
            return self.search_messages(peer, thread, params)
        return self.message_tools_call(name, peer, params)

    def search_messages(self, peer, thread, params):
        """Phase 3i: «Buscar en el chat» as Core.api_search_messages answers it: the newest first; with a day
        (and its bounds here), only that day's, or its very first message when there are no words."""
        query = str(params.get('query') or '').strip().casefold()
        messages = [item for item in self.history(peer) if thread is None or thread in (item.get('topic_id'), item.get('thread_root'))]
        if params.get('date'):
            lower, upper = params.get('day_bounds') or (None, None)
            if type(lower) is not int or type(upper) is not int or not 0 < upper - lower <= 172800:
                raise ValueError('Invalid date range.')
            messages = [item for item in messages if lower <= item['date'] < upper]
            if not query:
                return copy.deepcopy(messages[:1])
        found = [item for item in messages if not item['service'] and query and
                 query in ((item.get('text') or '') + ' ' + (item.get('caption') or '')).casefold()]
        return copy.deepcopy(list(reversed(found))[:100])

    def writable(self, peer, thread):
        """A topic that cannot be written to refuses, as Telegram does (a post's comments can be written to)."""
        from tg_ascii.i18n import tr
        if thread is not None and self.find(peer)['forum'] and not self.topic(peer, thread)['can_send']:
            raise ValueError(tr('No puedes enviar mensajes a este tema'))

    def forget_draft(self, peer, thread):
        previous = self.drafts.pop((self.account, peer, thread), None)
        if thread is None:
            self.find(peer)['draft'] = ''
        if previous:
            self.emit('draft', {'account': self.account, 'peer': peer, 'thread_root': thread,
                                'record': self.draft_record(peer, thread)})

    def deliver(self, peer, key, messages):
        """What the outbox does with a message that carries files: it waits, then arrives."""
        def delivered():
            self.outbox[peer] = [item for item in self.outbox.get(peer, ()) if item['key'] != key]
            self.emit('outbox', self.outbox_items(peer))
            chat = self.find(peer)
            for message in messages:
                self.placed(peer, message)
                self.history(peer).append(message)
                self.emit('message', {'peer': peer, 'message': copy.deepcopy(message)})
            last = messages[-1]
            chat.update(preview=last['caption'] or last['text'] or last['filename'] or '', date=last['date'], out=True, status='sent')
            self.emit('chat', copy.deepcopy(chat))
        self.later(.8, delivered)

    def attachment_call(self, name, peer, params):
        """Phase 3d: files that go with a message and voice messages. None for other names."""
        from tg_ascii.i18n import tr
        if name == 'pick_files':
            # No system picker reaches this core: a picture of its own, as if one had been chosen.
            target = self.staging_path('foto.png' if params.get('kind') in ('gallery', 'camera') else 'documento.pdf')
            target.write_bytes(_png(96, 72, False, 200) if target.suffix == '.png' else b'%PDF-1.4 preview\n' * 40)
            return [self.staged_record(target.name)]
        if name == 'discard_files':
            for key in params.get('keys') or ():
                try:
                    self.staged(key).unlink()
                except (ValueError, OSError):
                    pass
            return True
        if name == 'send_files':
            if params.get('photo_quality') not in (None, 'sd', 'hd', 'original'):
                raise ValueError('photo_quality')
            records = [self.staged_record(key) for key in (params.get('keys') or ())[:100]]
            if not records:
                raise ValueError('empty')
            caption = str(params.get('caption') or '')
            own = [str(text or '') for text in (params.get('captions') or ())] + [''] * len(records)
            thread = int(params['thread_root']) if params.get('thread_root') else None
            self.writable(peer, thread)
            if params.get('schedule'):
                first = records[0]['name']
                return self.schedule(peer, thread, params, _message(0, caption or '[Archivo] ' + first, 0, out=True, kind='file',
                                                                    filename=first, topic_id=thread))
            if params.get('silent'):
                self.silent.append(caption or records[0]['name'])
            self.next_id += 1
            key = 'k%d' % self.next_id
            self.outbox.setdefault(peer, []).append({'key': key, 'text': caption, 'state': 'sending', 'files': True,
                                                     'full': caption, 'error': '', 'reply_to': params.get('reply_to'),
                                                     'created': time.time(), 'thread_root': thread, 'topic_id': thread,
                                                     'photo_quality': params.get('photo_quality')})
            self.forget_draft(peer, thread)
            self.emit('outbox', self.outbox_items(peer))
            messages = []
            for index, record in enumerate(records):
                self.next_id += 1
                picture = record['name'].lower().endswith(('.jpg', '.jpeg', '.png', '.webp')) and params.get('photo_quality') != 'original'
                # 4.3: as Telegram, albums of up to 10; the bar's text on the first, each photo's own on it.
                text = caption if index == 0 else own[index]
                messages.append(_message(self.next_id, '' if picture else '[Archivo] ' + record['name'], 0, out=True, read=False,
                                         reply_to=params.get('reply_to') if index == 0 else None,
                                         kind='image' if picture else 'file', visual=picture, w=1280 if picture else 0,
                                         h=960 if picture else 0, caption=text,
                                         album=('a%d-%d' % (self.next_id - index, index // 10)) if len(records) > 1 else None,
                                         filename=record['name'], size=record['size'], topic_id=thread,
                                         formats=_utf16(_format_spans(params.get('spans'), caption), caption) if index == 0 else []))
            self.deliver(peer, key, messages)
            return {'key': key}
        if name == 'voice_start':
            if self.voice is not None:
                raise ValueError(tr('Could not start recording.'))
            self.voice = {'capture': params.get('capture'), 'started': time.monotonic()}
            return {'recording': True}
        if name == 'voice_level':
            voice = self.voice
            if voice is None or voice['capture'] != params.get('capture'):
                return {'recording': False, 'level': 0, 'seconds': 0}
            seconds = time.monotonic() - voice['started']
            return {'recording': True, 'level': round(.5 + .45 * abs(((seconds * 3) % 2) - 1) - .25, 3), 'seconds': round(seconds, 1)}
        if name == 'voice_stop':
            voice = self.voice
            if voice is None or voice['capture'] != params.get('capture'):
                raise ValueError(tr('Nothing was recorded.'))
            self.voice = None
            from tg_ascii_mobile import opus_mux
            target = self.staging_path('voice.ogg')
            packets = [b'\xf8\xff\xfe'] * max(1, round(50 * (time.monotonic() - voice['started'])))
            target.write_bytes(opus_mux.write_ogg(packets, pre_skip=0))
            preview = target.with_suffix('.caf')
            seconds = opus_mux.ogg_to_caf(target, preview)
            if params.get('previous'):
                seconds = opus_mux.append_recording(self.staged(params['previous']), target, preview)
            return {'key': target.name, 'preview': preview.name, 'duration': round(seconds, 1)}
        if name == 'voice_cancel':
            if self.voice is not None and self.voice['capture'] == params.get('capture'):
                self.voice = None
            return self.attachment_call('discard_files', peer, {'keys': [key for key in params.get('keys') or () if key]})
        if name == 'send_video_note':
            from tg_ascii_mobile.video_notes import video_duration
            path = self.staged(params.get('key'))
            seconds = video_duration(path)
            thread = int(params['thread_root']) if params.get('thread_root') else None
            self.writable(peer, thread)
            self.next_id += 1
            self.arrive(peer, _message(self.next_id, '', 0, out=True, read=False, reply_to=params.get('reply_to'),
                                       kind='video', visual=True, w=384, h=384, round=True, duration=max(1, round(seconds)),
                                       filename='video.mp4', replaced=str(path), size=path.stat().st_size, topic_id=thread))
            return {'key': 'k%d' % self.next_id}
        if name == 'send_voice':
            record = self.staged_record(params.get('key'))
            thread = int(params['thread_root']) if params.get('thread_root') else None
            self.writable(peer, thread)
            self.next_id += 1
            key = 'k%d' % self.next_id
            self.outbox.setdefault(peer, []).append({'key': key, 'text': '', 'state': 'sending', 'files': True, 'full': '',
                                                     'error': '', 'reply_to': params.get('reply_to'), 'created': time.time(),
                                                     'thread_root': thread, 'topic_id': thread, 'photo_quality': None})
            self.emit('outbox', self.outbox_items(peer))
            self.next_id += 1
            self.deliver(peer, key, [_message(self.next_id, '', 0, out=True, read=False, reply_to=params.get('reply_to'),
                                              kind='audio', voice=True, duration=max(1, round(float(params.get('duration') or 0))),
                                              filename=record['name'], size=record['size'], caption='', topic_id=thread)])
            return {'key': key}
        return None

    @staticmethod
    def scheduled_moment(value):
        """The page's time for later as Core.scheduled_at takes it, or Telegram's date of «Send when online»."""
        from datetime import datetime, timedelta, timezone
        from tg_ascii.outbox import SCHEDULE_WHEN_ONLINE, SCHEDULED_ONLINE_DATE
        if value == SCHEDULE_WHEN_ONLINE:
            return datetime.fromtimestamp(SCHEDULED_ONLINE_DATE, timezone.utc)
        moment = datetime.fromisoformat(str(value))
        if moment <= datetime.now() + timedelta(seconds=30):
            raise ValueError('The scheduled time must be in the future.')
        return moment

    def scheduled_list(self, peer, thread):
        """The chat's messages for later with the words an edit starts from (none for a sticker), as the core."""
        listed = []
        for item in self.scheduled.get(peer, ()):
            if thread is None or item.get('topic_id') == thread:
                words = None if item.get('kind') in ('sticker', 'round', 'poll') else (
                    item.get('caption') or '' if item.get('visual') else item.get('text', ''))
                from tg_ascii.outbox import SCHEDULED_ONLINE_DATE
                listed.append(dict(copy.deepcopy(item), words=words,
                                   when_online=item.get('scheduled') == SCHEDULED_ONLINE_DATE))
        return listed

    def schedule(self, peer, thread, params, message):
        """Phase 3f: a message for later waits in its chat's scheduled list (Core.scheduled_at refuses the past)."""
        moment = self.scheduled_moment(params['schedule'])
        self.next_id += 1
        message.update(id=self.next_id, scheduled=int(moment.timestamp()), date=int(moment.timestamp()),
                       time=moment.strftime('%H:%M'))
        self.scheduled.setdefault(peer, []).append(message)
        self.scheduled[peer].sort(key=lambda item: item['scheduled'])
        self.forget_draft(peer, thread)
        if thread is None:
            self.emit_chats()
        return {'key': 'k%d' % self.next_id}

    def arrive(self, peer, message):
        """A message of mine that went at once: in the history, the chat's row and an event."""
        self.history(peer).append(self.placed(peer, message))
        chat = self.find(peer)
        chat.update(preview=message['text'].split('\n')[0], date=message['date'], out=True, status='sent')
        self.later(.3, lambda: (self.emit('message', {'peer': peer, 'message': copy.deepcopy(message)}),
                                self.emit('chat', copy.deepcopy(chat))))

    def compose_call(self, name, peer, params):
        """Phase 3f: polls, checklists, articles, contact cards and messages for later. None for other names."""
        from tg_ascii.i18n import tr
        thread = int(params['thread_root']) if params.get('thread_root') else None
        if name in ('send_poll', 'send_checklist', 'send_article', 'send_contact'):
            self.writable(peer, thread)
            self.next_id += 1
            extra = dict(out=True, reply_to=params.get('reply_to'), topic_id=thread)
            if name == 'send_poll':
                question = str(params.get('question') or '').strip()
                answers = [str(item).strip() for item in params.get('answers') or ()]
                if not params.get('quiz'):
                    answers = [item for item in answers if item]
                if not question or len(answers) < 2 or not all(answers):
                    raise ValueError(tr('Telegram did not accept the poll'))
                if params.get('quiz') and not params.get('correct'):
                    raise ValueError(tr('Choose the correct answer'))
                poll = _poll(question, [(item, 0) for item in answers], quiz=bool(params.get('quiz')),
                             correct=params.get('correct') or (), multiple=bool(params.get('multiple')), creator=True,
                             solution=str(params.get('solution') or ''), open_answers=bool(params.get('open_answers')))
                poll['revoting'] = not params.get('quiz') and params.get('revoting', True) is not False
                poll['shuffle'] = bool(params.get('shuffle'))
                poll['hidden_results'] = bool(params.get('hidden_results'))
                poll['_sent'] = {key: params.get(key) for key in ('anonymous', 'subscribers_only', 'countries', 'close_period')}
                message = _message(self.next_id, _poll_summary(poll), 0, kind='poll', poll=poll, **extra)
            elif name == 'send_checklist':
                items = [str(item).strip() for item in params.get('items') or () if str(item).strip()][:30]
                if not str(params.get('title') or '').strip() or not items:
                    raise ValueError('empty')
                message = _message(self.next_id, '\n'.join([str(params['title']).strip()] + ['☐ ' + item for item in items]), 0,
                                   kind='checklist', **extra)
            elif name == 'send_article':
                source = str(params.get('source') or '').strip()
                if not source:
                    raise ValueError('empty')
                if params.get('format') not in (None, 'markdown', 'html'):
                    raise ValueError('format')
                title = source.split('\n')[0].lstrip('# ').strip() or tr('Artículo')
                message = _message(self.next_id, title, 0, kind='article', _source=source,
                                   _options={'format': params.get('format'), 'rtl': bool(params.get('rtl')),
                                             'noautolink': bool(params.get('noautolink'))}, **extra)
            else:
                phone = ''.join(ch for ch in str(params.get('phone') or '') if ch.isdigit())
                if len(phone) < 5:
                    raise ValueError(tr('Phone number'))
                name_text = ' '.join(part for part in (str(params.get('first') or '').strip(),
                                                       str(params.get('last') or '').strip()) if part)
                message = _message(self.next_id, '\n'.join((tr('Contact'), name_text, '+' + phone)), 0, kind='contact', **extra)
            self.arrive(peer, message)
            return {'queued': False, 'message': copy.deepcopy(message)} if name in ('send_poll', 'send_contact') else True
        if name in ('vote', 'poll_answer', 'poll_close'):
            message = self.message(peer, int(params.get('id')))
            poll = message.get('poll')
            if poll is None:
                raise ValueError('poll')
            if poll['closed']:
                raise ValueError(tr('Closed poll'))
            if name == 'vote':
                chosen = set(params.get('options') or ())
                if poll['voted'] and not poll['revoting']:
                    raise ValueError(tr('You already voted'))
                if len(chosen) > 1 and not poll['multiple']:
                    raise ValueError('options')
                was = poll['voted']
                for answer in poll['answers']:
                    if answer['chosen']:
                        answer['voters'] -= 1
                    answer['chosen'] = answer['option'] in chosen
                    answer['voters'] += answer['chosen']
                poll['voted'] = bool(chosen)
                poll['total'] += int(poll['voted']) - int(was)
            elif name == 'poll_answer':
                text = str(params.get('answer') or '').strip()
                if not text or not poll['open_answers']:
                    raise ValueError('answer')
                import base64
                poll['answers'].append({'option': base64.b64encode(bytes([len(poll['answers'])])).decode(), 'text': text,
                                        'voters': 0, 'chosen': False, 'correct': False})
            else:
                poll['closed'] = True
            if poll['quiz'] and (poll['voted'] or poll['closed']):
                for index, answer in enumerate(poll['answers']):
                    answer['correct'] = index in poll['_quiz']['correct']
                poll['solution'] = poll['_quiz']['solution']
            message['text'] = _poll_summary(poll)
            self.later(.3, lambda: self.emit('edit', {'peer': peer, 'message': copy.deepcopy(message)}))
            return {'queued': False, 'message': copy.deepcopy(message)}
        if name == 'article':
            message = self.message(peer, int(params.get('id')))
            if message.get('kind') != 'article':
                raise ValueError('article')
            text = message.get('_source') or (message['text'] + '\n\n' + '\n\n'.join(CHATTER[:4]))
            return {'text': text, 'photos': 0 if message.get('_source') else 2, 'own': message['out']}
        if name in ('date_reminder', 'note_reminder'):
            from tg_ascii_mobile.reminders import schedule_options
            schedule_options(params['when'], params.get('repeat_period', 0), params.get('silent', False))
            if params['account'] != self.account or name == 'note_reminder' and peer != 900:
                raise ValueError('account')
            item = (copy.deepcopy(self.message(peer, int(params['message']))) if name == 'date_reminder'
                    else dict(text=params['text'], kind='text', out=True))
            self.next_id += 1
            item.update(id=self.next_id, scheduled=int(params['when']), date=int(params['when']),
                        repeat_period=params.get('repeat_period', 0), silent=params.get('silent', False))
            self.scheduled.setdefault(900, []).append(item)
            self.scheduled[900].sort(key=lambda row: row['scheduled'])
            return {'ok': True, 'id': self.next_id}
        if name == 'scheduled':
            return self.scheduled_list(peer, thread)
        if name == 'scheduled_edit':
            # 4.3: new words and a new time for a message for later (Core.api_scheduled_edit).
            ident = int(params.get('id'))
            found = next((item for item in self.scheduled.get(peer, ()) if item['id'] == ident), None)
            if found is None:
                raise ValueError(tr('This message is no longer available in this chat.'))
            moment = self.scheduled_moment(params['schedule'])
            if params.get('text') is not None:
                found['caption' if found.get('visual') else 'text'] = str(params['text'])
            found.update(scheduled=int(moment.timestamp()), date=int(moment.timestamp()), time=moment.strftime('%H:%M'))
            self.scheduled[peer].sort(key=lambda item: item['scheduled'])
            return self.scheduled_list(peer, thread)
        if name == 'scheduled_action':
            ident = int(params.get('id'))
            found = next((item for item in self.scheduled.get(peer, ()) if item['id'] == ident), None)
            if found is None:
                raise ValueError(tr('This message is no longer available in this chat.'))
            self.scheduled[peer].remove(found)
            if params.get('send_now'):
                found.pop('scheduled', None)
                found.update(date=int(time.time()), time=time.strftime('%H:%M'), read=False)
                self.arrive(peer, found)
            return self.scheduled_list(peer, None)
        return None

    async def article_photo(self, peer, ident, index):
        """Phase 3f: a photo of a sample article (its carousel), made up as the other pictures."""
        import pathlib
        import tempfile
        message = self.message(peer, ident)
        if message is None or message.get('kind') != 'article' or not 0 <= index < 2:
            raise LookupError('photo')
        folder = pathlib.Path(tempfile.gettempdir()) / 'tg-native-preview-media'
        folder.mkdir(exist_ok=True)
        path = folder / f'{peer}-{ident}-article-{index}.png'
        if not path.is_file():
            path.write_bytes(_png(320, 200, False, (ident * 31 + index * 120) % 360))
        return path

    async def poll_attachment(self, peer, ident, part, thumbnail):
        return None

    def menu_call(self, name, peer, params):
        """Phase 3g: what a message's menu asks (translation, Telegram AI, transcription, reports, every reaction
        and when it was read) and what the outbox does. None for other names."""
        from tg_ascii.i18n import tr
        if name in ('outbox_retry', 'outbox_edit', 'outbox_remove'):
            items = self.outbox.get(peer, [])
            item = next((entry for entry in items if entry['key'] == params.get('key')), None)
            if name == 'outbox_edit':
                text = str(params.get('text') or '').strip()
                if not text:
                    raise ValueError(tr('Write a message…'))
                if item is None:
                    return False
                if item['state'] == 'sending' or item['files']:
                    raise RuntimeError(tr('Enviando...'))
                item.update(text=text, full=text)
                if item['state'] == 'failed':
                    item.update(state='waiting', error='')
            elif name == 'outbox_remove' and item is not None and item['state'] != 'sending':
                items.remove(item)
            elif name == 'outbox_retry' and item is not None and item['state'] == 'failed':
                item.update(state='sending', error='')

                def delivered():
                    if item not in self.outbox.get(peer, ()):
                        return
                    self.outbox[peer].remove(item)
                    self.next_id += 1
                    message = _message(self.next_id, item['full'], 0, out=True, read=False)
                    self.history(peer).append(message)
                    chat = self.find(peer)
                    chat.update(preview=item['full'], date=message['date'], out=True, status='sent')
                    self.emit('outbox', self.outbox_items(peer))
                    self.emit('message', {'peer': peer, 'message': copy.deepcopy(message)})
                    self.emit('chat', copy.deepcopy(chat))
                self.later(1, delivered)
            self.emit('outbox', self.outbox_items(peer))
            return True
        if name == 'translate':
            known = {item['id']: item for item in self.history(peer)}
            language = str(params.get('language') or 'en')
            key = self.translation_key(peer, int(params['thread_root']) if params.get('thread_root') else None)
            if params.get('chat') and self.chat_translations.get(key) != language:
                return {}  # as Core.api_translate: the chat is no longer translated into this language
            result = {str(ident): {'text': '[' + language.upper() + '] ' + (known[ident]['text'] or known[ident]['caption'] or ''),
                                   'emojis': [], 'formats': []}
                      for ident in (int(item) for item in params.get('ids') or ()) if ident in known}
            if params.get('chat'):
                for ident, value in result.items():
                    item = known[int(ident)]
                    self.translated[(key, language, int(ident))] = (item['text'] or item['caption'] or '', copy.deepcopy(value))
            return result
        if name == 'summarize':
            message = self.message(peer, int(params.get('id')))
            body = message['text'] or message['caption'] or ''
            return {'text': '• ' + body[:60] + ('…' if len(body) > 60 else '') + '\n• (' + str(params.get('language')) + ')',
                    'emojis': [], 'formats': []}
        if name == 'transcribe':
            ident = int(params.get('id'))
            self.message(peer, ident)
            first = (peer, ident) not in self.transcribing
            self.transcribing.add((peer, ident))
            whole = 'Hola, te llamo en cinco minutos y lo hablamos con calma.'
            if first:
                # 4.3: as Telegram's UpdateTranscribedAudio, the rest arrives a moment later.
                asyncio.get_running_loop().call_later(1.5, lambda: self.emit('transcript', {
                    'peer': int(peer), 'id': ident, 'text': whole, 'pending': False}))
            return {'text': 'Hola, te llamo en cinco minutos' if first else whole, 'pending': first}
        if name == 'report_message':
            self.message(peer, int(params.get('id')))
            option, comment = str(params.get('option') or ''), str(params.get('comment') or '')
            if not option:
                return {'title': 'Denunciar', 'options': [{'text': 'Spam', 'option': '01'},
                                                          {'text': 'Violencia', 'option': '02'},
                                                          {'text': 'Otro motivo', 'option': '03'}]}
            if option == '03' and not comment:
                return {'comment': True, 'optional': False, 'option': '03'}
            return {'reported': True}
        if name == 'reactions':
            self.message(peer, int(params.get('id')))
            return {'standard': list(REACTIONS), 'custom': list(self.custom_reactions),
                    'quick': ['😭', '💘', '🫡', '🥲', '❤️', '😈', '🔥']}
        if name == 'reaction_list':
            # 4.3 (point 10): who reacted, one person per reaction counted, from the sample people.
            message = self.message(peer, int(params.get('id')))
            wanted = str(params.get('value') or '')
            names = ['Ana García', 'Bruno Díaz', 'Carmen Ruiz', 'David López', 'Elena Martín', 'Fernando Gil']
            people = []
            for value, count, chosen in message['reactions']:
                if wanted and value != wanted:
                    continue
                for index in range(count):
                    mine = chosen and index == 0
                    people.append({'peer': 7101 + len(people), 'name': 'Tú' if mine else names[len(people) % len(names)],
                                   'value': value, 'date': message['date'] + 3600 * (len(people) + 1), 'mine': mine,
                                   'big': False})
            people.sort(key=lambda item: -item['date'])
            return {'people': people, 'total': len(people), 'next': None}
        if name == 'message_read_details':
            message = self.message(peer, int(params.get('id')))
            if params.get('group'):
                return {'readers': [{'id': 7101 + index, 'date': message['date'] + 90 * (index + 1)} for index in range(3)]}
            if not message['read']:
                raise ValueError(tr('Not read yet.'))
            date = time.localtime(message['date'] + 120)
            read = time.strftime('%H:%M:%S' if self.prefs.get('show_seconds') else '%H:%M', date)
            return {'read': read, 'today': read if date[:3] == time.localtime()[:3] else None}
        return None

    def message_tools_call(self, name, peer, params):
        """Phase 3c: several messages at once, pinned messages, the messages around one, forwarding and
        contact cards. None when ``name`` is none of them."""
        from tg_ascii.i18n import tr
        answer = self.attachment_call(name, peer, params)
        if answer is None:
            answer = self.forum_call(name, peer, params)
        if answer is None:
            answer = self.compose_call(name, peer, params)
        if answer is None:
            answer = self.menu_call(name, peer, params)
        if answer is not None:
            return answer
        if name == 'delete_many':
            gone = {int(item) for item in params.get('ids') or ()}
            self.histories[peer] = [item for item in self.history(peer) if item['id'] not in gone]
            self.pins[peer] = [item for item in self.pins.get(peer, ()) if item not in gone]
            self.later(.3, lambda: self.emit('delete', {'peer': peer, 'ids': sorted(gone)}))
            return {'queued': False, 'message': None}
        if name == 'pinned':
            known = {item['id']: item for item in self.history(peer)}
            thread = int(params['thread_root']) if params.get('thread_root') else None
            return copy.deepcopy([known[ident] for ident in self.pins.get(peer, ())
                                  if ident in known and (thread is None or known[ident].get('topic_id') == thread)])
        if name == 'pin_message':
            ident = int(params.get('id'))
            self.message(peer, ident)
            rest = [item for item in self.pins.get(peer, ()) if item != ident]
            self.pins[peer] = rest if params.get('unpin') else [ident, *rest]
            return {'queued': False, 'message': None}
        if name == 'context':
            ident = int(params.get('id'))
            thread = int(params['topic_id']) if params.get('topic_id') else None
            # Phase 3j: a post's comments (thread_root), with the post's copy above them.
            if thread is None and params.get('thread_root'):
                thread = int(params['thread_root'])
                history = [item for item in self.history(peer) if item.get('thread_root') == thread or item['id'] == thread]
            else:
                history = [item for item in self.history(peer) if thread is None or item.get('topic_id') == thread]
            index = next((place for place, item in enumerate(history) if item['id'] == ident), None)
            if index is None:
                raise ValueError(tr('This message is no longer available in this chat.'))
            around = copy.deepcopy(history[max(0, index - 10):index + 11])
            if thread is not None:  # a topic's: with where the page before starts
                return {'messages': around, 'next': {'before': around[0]['id']} if index > 10 else None, 'more': index > 10}
            self.around.add(peer)
            return around
        if name in ('forward', 'forward_many', 'save_to_saved'):
            ids = [int(params['id'])] if name != 'forward_many' else sorted(int(item) for item in params.get('ids') or ())
            destination = 900 if name == 'save_to_saved' or params.get('destination') == 'me' else int(params['destination'])
            target, source = self.find(destination), self.find(peer)
            if target['kind'] == 'channel':
                raise ValueError(tr('Este chat es de solo lectura.'))
            for ident in ids:
                original = self.message(peer, ident)
                self.next_id += 1
                copied = dict(copy.deepcopy(original), id=self.next_id, out=True, sender='', sender_id=None, read=True,
                              forwarded=original['forwarded'] or original['sender'] or source['name'], reply_to=None,
                              reactions=[], date=int(time.time()), time=time.strftime('%H:%M'), topic_id=params.get('topic_id'))
                self.history(destination).append(copied)
                target.update(preview=copied['text'] or copied['caption'] or '', date=copied['date'], out=True, status='sent')
                self.emit('message', {'peer': destination, 'message': copy.deepcopy(copied)})
            self.emit('chat', copy.deepcopy(target))
            return {'queued': False, 'message': None}
        if name == 'share_contacts':
            destination = int(params['target'])
            target = self.find(destination)
            for person in [int(item) for item in params.get('people') or ()][:50]:
                self.next_id += 1
                card = _message(self.next_id, '[Contacto] ' + self.find(person)['name'], 0, out=True, kind='contact',
                                topic_id=params.get('topic_id'))
                self.history(destination).append(card)
                target.update(preview=card['text'], date=card['date'], out=True, status='sent')
                self.emit('message', {'peer': destination, 'message': copy.deepcopy(card)})
            self.emit('chat', copy.deepcopy(target))
            return True
        return None

    def saved_call(self, name, params):
        if self.account != params.get('account') or self.locked:
            raise ValueError('The active account changed.')
        premium = self.account in PREMIUM
        state = self._saved_state()
        if name == 'saved_view':
            if params.get('chats') is not None:
                state['chats'] = bool(params['chats'])
            return state['chats']
        origins = [201, -1001000000301, 900, 2666000, -1001000000302]
        peer = params.get('peer')
        peer = int(peer) if peer is not None else None
        rows = list(reversed(self.history(900)))
        source = lambda row: origins[(row['id'] - 1000) % len(origins)]
        if name == 'saved_dialogs':
            dialogs = []
            for key in state['pins'] + [k for k in origins if k not in state['pins']]:
                latest = next((r for r in rows if source(r) == key), None)
                if latest:
                    dialogs.append({'id': key, 'name': self.find(key)['name'] if key != 2666000 else 'Hidden Author',
                                    'preview': latest['text'] or latest.get('caption') or 'Foto', 'date': latest['date'],
                                    'pinned': key in state['pins'], 'self': key == 900, 'anonymous': key == 2666000})
            return dict(dialogs=dialogs, next='', me=900, premium=premium)
        rows = [r for r in rows if peer is None or peer == source(r)]
        if name == 'saved_history':
            query = (params.get('query') or '').casefold()
            tags = set(params.get('tags') or [])
            offset = int(params.get('offset') or 0)
            matches = []
            for row in rows:
                values = state['tags'].get(row['id'], [])
                if ((not offset or row['id'] < offset) and tags.issubset(values)
                        and query in (row['text'] or row.get('caption') or '').casefold()):
                    matches.append(dict(row, saved_tags=values, legacy_reactions=False))
            return {'messages': matches[:8], 'next': matches[7]['id'] if len(matches) > 8 else 0,
                    'me': 900, 'premium': premium}
        if name == 'saved_tags':
            values = [tag for row in rows for tag in state['tags'].get(row['id'], [])]
            tags = [dict(value=v, title=state['names'].get(v, ''), count=values.count(v)) for v in dict.fromkeys(values)]
            return dict(tags=tags, defaults=['❤️', '📚', '⭐', '🔥', '👍'], premium=premium)
        result = True
        if name == 'saved_pin':
            pins = [v for v in state['pins'] if v != peer]
            state['pins'] = [peer] + pins if params['pinned'] else pins
        elif name == 'saved_order':
            state['pins'] = list(params['peers'])
        elif name == 'saved_tag_title' and premium:
            state['names'][params['value']] = params.get('title') or ''
        elif name == 'saved_tag' and premium:
            ident, value = int(params['id']), params['value']
            values = [v for v in state['tags'].get(ident, []) if v != value]
            if params['enabled']:
                values.append(value)
            state['tags'][ident] = values
            updated = next((r for r in self.history(900) if r['id'] == ident), None)
            if updated:
                self.emit('edit', dict(peer=900, message=copy.deepcopy(updated)))
            result = dict(saved_tags=values)
        else:
            raise ValueError('Unavailable')
        self.emit('saved_changed', {})
        return result

    def discovery_call(self, name, params):
        if params.get('account', self.account) != self.account:
            raise ValueError('The active account changed.')
        settings = self.__dict__.setdefault('_discovery', {}).setdefault(self.account, {})
        if name == 'birthdays':
            from datetime import date, timedelta
            today = date.today()
            return [dict(id=peer, name=self.find(peer)['name'], when=delta, day=day.day, month=day.month, year=None)
                    for peer, delta in ((201, 0), (202, 1), (203, -1)) for day in [today + timedelta(days=delta)]]
        if name == 'global_page':
            query = str(params.get('query', '')).strip().lower()
            offset = int(params.get('offset') or 0)
            rows = self.archived if params.get('archived') else self.chats
            kind = params.get('kind', 'all')
            scope = {'groups': 'group', 'users': 'user', 'channels': 'channel'}.get(params.get('scope'))
            rows = [c for c in rows if not scope or c['kind'] == scope]
            chats = [c for c in rows if query in c['name'].lower()] if query and not offset and kind == 'all' else []
            found = [dict(peer=c['id'], name=c['name'], message=m) for c in rows for m in self.history(c['id'])
                     if query in str(m.get('text') or '').lower()
                     and (kind == 'all' or kind.rstrip('s') == m.get('kind'))
                     and (params.get('min_date') or 0) <= m['date'] <= (params.get('max_date') or 2**31)]
            return dict(chats=chats, messages=found[offset:offset+10], next=str(offset+10) if len(found)>offset+10 else '')
        if name == 'poll_votes':
            peer, topic = int(params['peer']), params.get('topic_id')
            row = self.topic(peer, topic) if topic else self.find(peer)
            if params.get('action') == 'all':
                row['poll_votes'] = 0
            ids = [m['id'] for m in self.history(peer) if not topic or topic == m.get('topic_id')]
            count = row.get('poll_votes', 0)
            key = ('poll', peer, topic)
            index = settings.get(key, 0)
            pending = ids[-count:] if count else []
            last = index + 1 >= len(pending)
            settings[key] = 0 if last else index+1
            return dict(id=pending[index % len(pending)] if pending else None, count=count, last=last)
        if name.startswith('business_'):
            info = settings.setdefault('business', dict(allowed=True, timezone='Europe/Madrid',
                zones=[dict(id='Europe/Madrid', name='Madrid', offset=3600), dict(id='UTC', name='UTC', offset=0)],
                hours=[[540, 840], [960, 1200], [10000, 10140]], address='Calle Mayor', lat=None, lon=None))
            if name == 'business_info':
                return copy.deepcopy(info)
            for k in (('hours', 'timezone') if name == 'business_hours' else ('address', 'lat', 'lon')):
                info[k] = params.get(k)
            return True
        items = settings.setdefault('tones', [{'id': 'ringtone:5001', 'title': 'Campanita'},
                                              {'id': 'ringtone:5002', 'title': 'Aviso suave'}])
        if name == 'ringtones':
            return copy.deepcopy(items)
        if name == 'tone_library':
            return dict(items=copy.deepcopy(items), max_size=307200, max_duration=5, max_count=100)
        if name == 'tone_preview':
            import base64, io, math, wave
            stream = io.BytesIO()
            with wave.open(stream, 'wb') as audio:
                audio.setparams((1, 1, 8000, 0, 'NONE', ''))
                audio.writeframes(bytes(int(128 + 12 * math.sin(i * 0.3)) for i in range(1600)))
            return dict(base64=base64.b64encode(stream.getvalue()).decode(), mime='audio/wav', filename='preview.wav')
        if params['action'] == 'remove':
            items[:] = [r for r in items if r['id'] != params['tone']]
        else:
            items.append(dict(id='ringtone:' + str(time.time_ns()), title=params.get('filename') or 'Audio'))
        return True

    async def call(self, name, params):
        if name in ('birthdays', 'business_info', 'business_hours', 'business_location', 'global_page',
                    'poll_votes', 'tone_library', 'tone_change', 'tone_preview', 'ringtones'):
            return self.discovery_call(name, params)
        if name in ('saved_dialogs', 'saved_history', 'saved_tags', 'saved_tag', 'saved_tag_title',
                    'saved_view', 'saved_order', 'saved_pin'):
            return self.saved_call(name, params)
        from tg_ascii.i18n import tr
        if name == 'state':
            return self.snapshot(params.get('window_account'))
        if name == 'strings':
            from tg_ascii_mobile import strings
            strings.install()
            keys = [key for key in params.get('keys') or () if isinstance(key, str)]
            if params.get('include_web'):
                keys = list(dict.fromkeys((*strings.web_keys(), *keys)))
            return {key: tr(key) for key in keys}
        if name == 'native_look':
            return self.look()
        if name == 'login_phone':
            await asyncio.sleep(.6)
            self.set_stage('code')
            return 'code'
        if name == 'login_code':
            await asyncio.sleep(.6)
            if params.get('code') != '12345':
                raise ValueError(tr('Código incorrecto.'))
            self.set_stage('password')
            return 'password'
        if name == 'login_password':
            await asyncio.sleep(.6)
            if params.get('password') != 'secret':
                raise ValueError(tr('Contraseña incorrecta.'))
            self.account = 'account'
            self.set_stage('ready')
            return 'ready'
        if name == 'login_qr':
            async def show():
                await asyncio.sleep(.8)
                url = 'tg://login?token=AQID' + 'x' * 40
                self.emit('qr', {'url': url, 'matrix': qr_matrix(url)})
            asyncio.get_running_loop().create_task(show())
            return 'qr'
        if name == 'login_qr_cancel':
            return True
        if name == 'login_signup_help':
            self.set_stage('signup')
            return True
        if name == 'login_back':
            self.set_stage('phone')
            return True
        if name == 'unlock':
            await asyncio.sleep(.4)
            if params.get('pin') != self.pin:
                raise ValueError(tr('Incorrect app password.'))
            self.locked = False
            self.emit('lock', False)
            return True
        if name in ('choose_account', 'account_select'):
            self.account = params['key']
            self.set_stage('loading')
            await asyncio.sleep(.8)
            self.set_stage('ready')
            return True
        if name == 'designs':
            return self.designs()
        if name == 'design':
            if params.get('design') == 'web':
                print('design: the app would show «Web» now', flush=True)
            elif params.get('design') in ('classic', 'modern'):
                self.design = params['design']
                self.emit('appearance', self.appearance_record())
            else:
                raise ValueError('design')
            return self.designs()
        if name == 'design_settings':
            print('design_settings: the app would show the web Settings now' +
                  (' at «%s»' % params['tab'] if params.get('tab') else ''), flush=True)
            return True
        if name == 'design_return':
            return self.designs()
        if name == 'retry':
            self.set_stage('phone')
            return 'phone'
        if name == 'expect_external':  # phase 3w: another app comes to the front; the core does not lock
            print('expect_external: %s s' % params.get('seconds', 120), flush=True)
            return True
        if name == 'take_notification_chat':  # phase 3w: the chat of the Android notification tapped
            route, self.notification_route = self.notification_route, None
            return None if self.locked or self.stage not in ('choose_account', 'ready') else route
        if name == 'reply_to_notice':
            return self.reply_to_notice(params.get('token'), params.get('text'))
        if name == 'languages' or self.stage == 'ready' and not self.locked:
            answer = self.settings_call(name, params)
            if answer is not None:
                return answer
        if self.stage == 'ready' and not self.locked:
            answer = await self.account_call(name, params)
            if answer is not None:
                return None if answer is NULL else answer
        if self.stage == 'ready' and not self.locked:
            answer = await self.story_call(name, params)
            if answer is not None:
                return answer
        if self.stage == 'ready' and not self.locked:
            answer = await self.news_call(name, params)
            if answer is not None:
                return answer
        if self.stage == 'ready' and not self.locked:
            answer = await self.calls_call(name, params)
            if answer is not None:
                return None if answer is NULL else answer
        if self.stage == 'ready' and not self.locked and name.startswith('download_'):
            return await self.download_call(name, params)
        if self.stage == 'ready' and not self.locked:
            answer = await self.chat_call(name, params)
            if answer is not None:
                return None if answer is NULL else answer
        raise LookupError(name)

    def notice(self, word):
        """Phase 3w: a new message while the app is open, as core.py emits it (message_notice): Ana's
        (with a reply), Luis's in «Equipo TeleGraph», or one of the other account («work»)."""
        self.serial += 1
        token = 'notice-%d' % self.serial
        if word == 'notice_group':
            notice = {'account': self.account, 'peer': -1001000000301, 'title': 'Luis Romero',
                      'body': '¿Probamos los avisos dentro de la app?', 'sender': 701,
                      'conversation': 'Equipo TeleGraph', 'reply': token}
        elif word == 'notice_work':
            other = next(item['key'] for item in ACCOUNTS if item['key'] != self.account)
            notice = {'account': other, 'peer': 205, 'title': 'Elena Martín', 'body': 'Te escribo a la otra cuenta',
                      'sender': None, 'conversation': ''}
        else:
            notice = {'account': self.account, 'peer': 201, 'title': 'Ana García',
                      'body': '¿Te viene bien a las 10 o lo dejamos para las 11?', 'sender': 201,
                      'conversation': '', 'reply': token}
        if notice.get('reply'):
            self.notices[token] = notice
        self.emit('message_notice', notice)

    def reply_to_notice(self, token, text):
        """«Reply» on a notice (notification_reply.reply_to_banner): «offline» as the text fails for the
        connection, so the retry can be tried; the token works once."""
        if self.locked:
            return 'locked'
        notice = self.notices.get(token) if isinstance(token, str) else None
        if notice is None or notice['account'] != self.account:
            return 'unavailable'
        if not isinstance(text, str) or not text.strip():
            return 'invalid'
        if text.strip().lower() == 'offline':
            return 'offline'
        del self.notices[token]
        print('reply_to_notice: %s %s' % (notice['peer'], text), flush=True)
        self.next_id += 1
        message = _message(self.next_id, text, 0, out=True, read=False)
        self.history(notice['peer']).append(message)
        chat = self.find(notice['peer'])
        chat.update(preview=text, date=message['date'], out=True, status='sent')
        self.emit('message', {'peer': notice['peer'], 'message': copy.deepcopy(message)})
        self.emit('chat', copy.deepcopy(chat))
        return 'sent'

    def command(self, word):
        if word in ('notice', 'notice_group', 'notice_work'):
            self.notice(word)
        elif word == 'revoke':  # phase 3w: the replies of every notice shown stop working
            tokens, self.notices = list(self.notices), {}
            self.emit('notice_revoked', tokens)
        elif word in ('route', 'route_work'):  # phase 3w: an Android notification of Ana (or of the other account) tapped
            account = self.account if word == 'route' else next(item['key'] for item in ACCOUNTS if item['key'] != self.account)
            self.notification_route = {'account': account, 'peer': 201 if word == 'route' else 205}
            self.emit('notification_route', {})
        elif word == 'lock':
            self.locked = True
            self.emit('lock', True)
        elif word == 'unlock':
            self.locked = False
            self.emit('lock', False)
        elif word == 'choose':
            self.account = None
            self.set_stage('choose_account')
        elif word in ('phone', 'ready'):
            self.account = 'account' if word == 'ready' else None
            self.set_stage(word)
        elif word in ('export_watch', 'export_tv') and self.stage == 'ready' and self.account:
            watch = word == 'export_watch'
            self.emit('companion_export_request', {'account': self.account, 'peer': 201 if watch else 202,
                                                   'source': 'apple_watch' if watch else 'apple_tv',
                                                   'request_id': str(uuid4())})
        elif word == 'message':
            chat = self.chats[3] if len(self.chats) > 3 else self.chats[-1]
            chat.update(preview='Un mensaje nuevo', unread=chat['unread'] + 1, date=int(time.time()), out=False)
            self.next_id += 1
            message = _message(self.next_id, 'Un mensaje nuevo', 0, sender=chat['name'], sender_id=chat['id'])
            self.history(chat['id']).append(message)
            self.emit('message', {'peer': chat['id'], 'message': copy.deepcopy(message)})
            self.emit('chat', copy.deepcopy(chat))
            self.chats.remove(chat)
            self.chats.insert(len([item for item in self.chats if item['pinned']]), chat)
        elif word == 'toast':  # 5.1: a short notice, to see it over a sheet or the viewer
            self.emit('toast', {'text': 'Aviso de prueba'})
        elif word in ('classic', 'modern'):
            self.design = word
            self.emit('appearance', self.appearance_record())
        elif word == 'background':  # phase 3l: an interface picture in Personalization, or none again
            if self.interface_picture is None:
                from PIL import Image, ImageDraw
                path = self.wallpaper_folder() / 'mobile-background' / ('ab' * 16 + '.jpg')
                path.parent.mkdir(exist_ok=True)
                image = Image.new('RGB', (900, 1200), (24, 40, 64))
                draw = ImageDraw.Draw(image)
                for index in range(0, 1200, 60):
                    draw.ellipse((index % 900 - 80, index - 80, index % 900 + 80, index + 80), outline=(90, 140, 200), width=6)
                image.save(path, format='JPEG', quality=85)
                self.interface_picture = path
            else:
                self.interface_picture = None
            self.emit('appearance', self.appearance_record())
        elif word == 'follow':  # phase 3l: «Usar los fondos de chat de Telegram cuando estén disponibles»
            self.walls['_follow'] = not self.walls.get('_follow')
            self.emit('appearance', self.appearance_record())
        elif word in ('look', 'look0'):
            self.custom_look = word == 'look'
            self.emit('appearance', self.appearance_record())
        elif word.startswith('present '):
            # 5.1.1 (2): «present list_size=150 preview_lines=4 …» sets «Composición de la interfaz» as Settings does.
            from tg_ascii_mobile.presentation import validated
            changes = {}
            for pair in word.split()[1:]:
                key, _, value = pair.partition('=')
                try:
                    changes[key] = json.loads(value)
                except ValueError:
                    changes[key] = value
            self.look_values['presentation'] = validated({**self.presentation_values(), **changes})
            self.emit('appearance', self.appearance_record())
        elif word == 'typing' or word.startswith('typing '):
            # 4.0.1: «typing voice» (photo, round, file…) says what Ana is doing, as chat_activity.py's codes.
            action = word.split(' ', 1)[1] if ' ' in word else 'typing'
            self.emit('typing', {'peer': 201, 'status': 'typing', 'action': action})
        elif word == 'activity':
            # Use the mobile setting, on by default, just like Settings.
            from tg_ascii_mobile.core import mobile_features
            features = dict(self.prefs.get('mobile_features') or {})
            features['chat_list_activity'] = not mobile_features(self.prefs)['chat_list_activity']
            self.prefs['mobile_features'] = features
            self.emit('appearance', self.appearance_record())
        elif word == 'tabs':
            # 4.1: Appearance's «Navegación» between the list's menu and the bottom tabs.
            from tg_ascii_mobile.native_ui import native_options
            look = self.look_values
            presentation = self.presentation_values()
            presentation['navigation'] = 'menu' if presentation['navigation'] == 'tabs' else 'tabs'
            look['presentation'] = presentation
            look['native'] = native_options(look.get('native'))
            self.emit('appearance', self.appearance_record())
        elif word in ('tags', 'transparent'):
            # 4.0.1: the native options of points 4 and 6 switched on and off, as Personalization does.
            key = {'tags': 'folder_tags', 'transparent': 'transparent'}[word]
            from tg_ascii_mobile.native_ui import native_options
            look = self.look_values
            options = native_options(look.get('native'))
            options[key] = not options[key]
            look['native'] = options
            self.emit('appearance', self.appearance_record())
        elif word == 'qrperson':
            # 4.2: the camera reads Bruno's QR code instead of a login code.
            self.qr_scan = 'https://t.me/bruno_preview'
        elif word == 'translucent':
            # 4.0.2: Personalization's «Translúcido» on and off (with «transparent», Modern's chat of glass).
            from tg_ascii_mobile.native_ui import native_options
            look = self.look_values
            options = native_options(look.get('native'))
            options['material'] = 'solid' if options.get('material') == 'translucent' else 'translucent'
            look['native'] = options
            self.emit('appearance', self.appearance_record())
        elif word in ('incoming', 'incoming_video') and self.phone_call is None:  # phase 3s: Bruno calls
            self.serial += 1
            self.phone_call = self.call_snapshot('c%d' % self.serial, 'incoming', 202, video=word == 'incoming_video')
            self.emit('native_call', dict(self.phone_call))
        elif word == 'forum' and not any(chat['id'] == FORUM for chat in self.chats):
            chat = _chat(FORUM, 'Comunidad TeleGraph', 'Fotos: ¡Qué buena pinta!', 2, kind='group', unread=7)
            chat['forum'] = True
            self.chats.append(chat)
            self.reorder()
            self.emit_chats()


async def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    from tg_ascii_mobile import strings
    strings.install()
    if os.environ.get('TG_PREVIEW_LANGUAGE'):  # the app's language, as Settings sets it (en by default)
        from tg_ascii.i18n import set_language
        set_language(os.environ['TG_PREVIEW_LANGUAGE'])
    core = PreviewCore(sys.argv[2] if len(sys.argv) > 2 else 'preview')
    server = Server(core)
    await server.start(port)
    print(f'preview core on 127.0.0.1:{server.port}', flush=True)
    loop = asyncio.get_running_loop()
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            await asyncio.sleep(3600)
        core.command(line.strip())


if __name__ == '__main__':
    asyncio.run(main())
