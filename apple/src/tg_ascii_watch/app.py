"""TG-ASCII on Wear OS: the mobile app's core (tg_ascii_mobile.core, the
desktop's tg_ascii underneath) with a small native Toga interface for a
round screen. Watches have no WebView, so nothing here uses the web UI.

Screens: sign-in (QR code to scan from Telegram on the phone, or phone
number + code), chat list, and a chat with the latest messages, quick
replies and a text field (keyboard, handwriting or voice on the watch).
"""
import asyncio
import io
import json
import queue
import re
import sys
import textwrap
import time
from datetime import datetime

import toga
from toga.style import Pack

BG, PANEL, FG, MUTED, STRONG, DANGER = '#08100c', '#0e1b13', '#8cf5a6', '#80a98c', '#bdffcd', '#ff8f8f'
MONO = 'monospace'
PALETTE = {BG: 'bg', PANEL: 'panel', FG: 'text', MUTED: 'muted', STRONG: 'strong'}
# Toga on Android only resolves generic families; every phone choice maps to one.
TYPEFACES = {'courier': 'monospace', 'mono': 'monospace', 'sf_mono': 'monospace', 'typewriter': 'monospace',
             'sans': 'sans-serif', 'system': 'sans-serif', 'humanist': 'sans-serif', 'rounded': 'sans-serif',
             'sf': 'sans-serif', 'sf_rounded': 'sans-serif', 'sf_compact': 'sans-serif', 'condensed': 'sans-serif',
             'light': 'sans-serif', 'medium': 'sans-serif', 'smallcaps': 'sans-serif',
             'serif': 'serif', 'classic': 'serif', 'book': 'serif', 'new_york': 'serif', 'noto_serif': 'serif',
             'casual': 'cursive', 'handwriting': 'cursive'}
# 3.2: Wear OS system families (fonts.xml aliases) applied natively on top.
ANDROID_FAMILIES = {'condensed': 'sans-serif-condensed', 'light': 'sans-serif-light', 'medium': 'sans-serif-medium',
                    'smallcaps': 'sans-serif-smallcaps', 'typewriter': 'serif-monospace', 'casual': 'casual',
                    'handwriting': 'cursive', 'noto_serif': 'serif'}
QUICK = ('👍', '❤', '😂', 'OK', '¿?')
KEEP = 120  # messages kept on the watch screen, earlier pages included (bounded memory)
VOICE = 'wear'  # 3.6: the watch's voice recording (capture key in the core)
# Round screens: keep everything inside the circle.
SIDE, TOP = 32, 30
BUTTON_INSET = 5  # characters taken by a button's own side padding
# 5.1: the advance of a monospace character (0.6 em) per Toga point (96/72 sp), in dp.
POINT_WIDTH = 0.6 * 96 / 72
# 5.1: the watch's width in dp and the system text size (Settings > Display), read from Android.
# Unknown (0) until the app has started: the characters per line then follow the font size alone.
SCREEN = {'width': 0, 'font_scale': 1.0}
# The chat and the screens opened from it: they keep following the chat's messages.
CHAT_SCREENS = ('chat', 'translation_language', 'message_dates', 'contact_card', 'secret_info', 'voice', 'bot_link', 'edit_message', 'poll_votes', 'compact')
# How close to the end a reader must be for a new message to scroll the chat (dp, the composer's height).
FOLLOW_DISTANCE = 260


def round_wrap(text, size, inset=0):
    """Wrap to the round screen's width. Toga labels and buttons do not wrap by themselves;
    the font is monospace, so the characters per line follow from the font size and, once known,
    from the watch's width and the system text size (small watches and larger text stay inside)."""
    if SCREEN['width'] > 0:
        usable = SCREEN['width'] - 2 * SIDE
        advance = POINT_WIDTH * size * SCREEN['font_scale']
        # At high font scales the old six-character floor exceeded the viewport.
        width = max(6 if inset else 2, int(usable / advance) - inset)
        if inset:
            width = max(2, min(width, int((usable - 32) / advance)))
    else:
        width = max(12 - inset, int(250 / size) - inset)
    lines = []
    for line in str(text).split('\n'):
        if len(line) > width and _WATCH_EMOJI.fullmatch(line):
            lines.append(line)  # A single family, flag or joined emoji is one glyph.
        else:
            lines.append(textwrap.fill(line, width) if line else '')
    return '\n'.join(lines)


def tr(text):
    try:
        from tg_ascii.i18n import tr as translate
        return translate(text)
    except Exception:
        return text


def watch_can_translate(message):
    return (message.get('translatable') and not message.get('service')
            and not message.get('protected') and not message.get('expires_at'))


def translation_target(look):
    """The phone resolves auto to its app language. Older phones still ask."""
    from tg_ascii.message_translation import watch_language
    target = (look or {}).get('translation_language')
    if ((look or {}).get('translation_mode') in ('auto', 'fixed') and isinstance(target, str)
            and target != 'de' and re.fullmatch('[a-z]{2,3}', target)):
        return watch_language(target)
    return None


def translation_choices():
    """One row per Telegram language, even for regional display variants."""
    from tg_ascii.i18n import LANGUAGES
    from tg_ascii.message_translation import watch_language
    from tg_ascii_mobile.languages import choices
    try:
        labels = choices()
    except (OSError, ValueError):
        labels = list(LANGUAGES.items())
    codes = {}
    for key, name in labels:
        target = watch_language(key)
        if target != 'de' and (key == target or target not in codes):
            codes[target] = name
    return list(codes.items())


def describe(widget, text):
    """5.1: what TalkBack reads for a widget whose caption has symbols."""
    try:
        widget._impl.native.setContentDescription(str(text))
    except Exception:
        pass  # Not on Android (tests).
    return widget


def decorative(view):
    """5.1: TalkBack skips a picture whose text is next to it (the logo above the name, an avatar)."""
    try:
        view._impl.native.setImportantForAccessibility(2)  # View.IMPORTANT_FOR_ACCESSIBILITY_NO
    except Exception:
        pass
    return view


def spoken(text):
    """TalkBack's reading of a caption with the watch's markers, or None when the caption reads well."""
    text = str(text)
    if '\n' in text:
        heading, details = text.split('\n', 1)
        if title := spoken(heading):
            return title + ', ' + details
    words = text
    offline = words.endswith('  ○')
    if offline:
        words = words[:-3]
    pending = []
    for token, label in (('☑', 'Unread poll votes'), ('♡', 'Unread reactions'), ('@', 'Unread mentions')):
        head, separator, number = words.rpartition('  ' + token)
        if separator and number.isdecimal():
            pending.insert(0, number + ' ' + tr(label))
            words = head
    count = re.fullmatch(r'(.*)  \[(.+)\]', words, re.S)
    if count:
        words = count.group(1) + ', ' + ('' if count.group(2) == '•' else count.group(2) + ' ') + tr('unread')
    if pending:
        words += ', ' + ', '.join(pending)
    if words.startswith('< '):
        words = tr('Volver') + ', ' + words[2:]
    elif words.startswith('↻ '):
        words = words[2:]
    if offline:
        words += ', ' + tr('Sin conexion')
    return None if words == text else words


# Wear has no WebView. Hand off only the public main-app link after showing its destination.
def bot_link(chat):
    username = chat.get('bot_username')
    if (chat.get('bot_has_main_app') and chat.get('kind') == 'bot' and isinstance(username, str)
            and re.fullmatch('[a-zA-Z0-9_]{1,32}', username)):
        return f'https://t.me/{username}?startapp'


def bot_audience(chat):
    users = chat.get('bot_active_users')
    return f"{users:,} {tr('monthly users')}" if chat.get('kind') == 'bot' and type(users) is int and users > 0 else ''


# Count emoji clusters instead of UTF-16 units. A family, a flag and a keycap each take one slot.
_WATCH_EMOJI = re.compile(
    r'(?:[0-9#*]\ufe0f?\u20e3|[\U0001f1e6-\U0001f1ff]{2}|'
    r'[\U0001f000-\U0001faff\u2600-\u27bf\u00a9\u00ae]\ufe0f?[\U0001f3fb-\U0001f3ff]?'
    r'(?:\u200d[\U0001f000-\U0001faff\u2600-\u27bf]\ufe0f?[\U0001f3fb-\U0001f3ff]?)*)')


def watch_gradient(surface, paint, labels=()):
    """Use one native drawable per visible surface, with no wallpaper or bitmap transfer."""
    if not paint:
        return
    try:
        from android.graphics import Color
        from android.graphics.drawable import GradientDrawable
        from java import jarray
        stops = paint.get('colors') or (paint['start'], paint['end'])
        colors = jarray('I')([Color.parseColor(value) for value in stops])
        drawable = GradientDrawable(GradientDrawable.Orientation.TL_BR, colors)
        ink = Color.parseColor(paint['ink'])
        native = surface._impl.native
        children = [label._impl.native for label in labels]
        native.setBackground(drawable)
        if not children:
            native.setTextColor(ink)
        for label in children:
            label.setBackgroundColor(Color.TRANSPARENT)
            label.setTextColor(ink)
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        # Standalone tests and older Toga backends keep their own flat surface.
        return


def watch_emoji_size(message, look=None):
    if look and look.get('large_emoji') is False:
        return 0
    if message.get('service') or message.get('kind') or message.get('formats'):
        return 0
    text = (message.get('text') or '').strip()
    if not text or _WATCH_EMOJI.sub('', text).strip():
        return 0
    lines = text.splitlines()
    count = max(len(lines), *(len(_WATCH_EMOJI.findall(line)) for line in lines))
    return max(11, min(48, int(94 * (1, .84, .69, .53, .46, .38, .32, .27, .24, .21)[min(10, count) - 1]),
                       (SCREEN['width'] - 2 * SIDE if SCREEN['width'] else 160) // (2 * count)))


def message_clock(message, look):
    """Use the original timestamp when a companion changes how times are displayed."""
    fallback = message.get('time') or ''
    seconds, stamp = look.get('show_seconds'), message.get('date')
    if type(seconds) is not bool or type(stamp) not in (int, float):
        return fallback
    try:
        return datetime.fromtimestamp(stamp).strftime('%H:%M:%S' if seconds else '%H:%M')
    except (OSError, OverflowError, ValueError):
        return fallback


def visible_clock(message, look):
    """Render expiry in the device's timezone without a per-message timer or further requests."""
    label = message_clock(message, look)
    if message.get('protected'):
        label += '  🔒'
    stamp = message.get('expires_at')
    if type(stamp) is int and stamp > 0:
        try:
            label += '  ⏳ ' + datetime.fromtimestamp(stamp).strftime('%d/%m %H:%M')
        except (OSError, OverflowError, ValueError):
            pass
    return label


def pending_badges(row):
    """Use the chat or forum response as-is. No per-chat queries or read receipts."""
    mentions, reactions = row.get('mentions'), row.get('unread_reactions', row.get('reactions'))
    text = ''
    if type(mentions) is int and mentions > 0:
        text += f'  @{mentions}'
    if type(reactions) is int and reactions > 0:
        text += f'  ♡{reactions}'
    votes = row.get('poll_votes')
    if type(votes) is int and votes > 0:
        text += f'  ☑{votes}'
    return text


def topic_caption(topic):
    label = topic['title']
    if topic.get('closed'):
        label += ' · ' + tr('Tema cerrado')
    if topic.get('has_draft') or topic.get('draft'):
        label += ' · ' + tr('Draft')
    count = topic.get('unread_count', 0)
    return label + (f'  [{count}]' if count else '') + pending_badges(topic)


def watch_timer(loop, delay, callback, *args):
    """Arm the next timer even when a native touch, scroll or text callback wakes an idle watch.

    Toga Android 0.5.7 schedules its Java Handler on call_soon and after asyncio tasks.
    call_later alone only queues a Python timer. A final native event can otherwise
    leave the timer waiting for the next unrelated event. Toga replaces the pending
    wakeup for this loop, so a sequence of scrolls only schedules one native wakeup.
    """
    handle = loop.call_later(delay, callback, *args)
    wake = getattr(loop, 'enqueue_android_wakeup_for_delayed_tasks', None)
    if callable(wake):
        wake()
    return handle


def fit_compact_button(widget, text, *, back=False, columns=1):
    """Measure in the actual Android typeface and font scale, including on narrow Legacy watches."""
    width = (int(SCREEN['width']) - 2 * SIDE) // columns
    if width < 48:
        return widget
    try:
        view = widget._impl.native
        density = view.getResources().getDisplayMetrics().density
        limit = round(width * density)
        margin = round(5 * density)
        minimum = round(48 * density)
        view.setSingleLine(False)
        view.setMinHeight(max(minimum, view.getMinHeight()))
        view.setMinWidth(max(minimum, min(view.getMinWidth(), limit)))
        view.setMaxWidth(limit)
        view.setPaddingRelative(margin, view.getPaddingTop(), margin, view.getPaddingBottom())
        # Toga measures with UNSPECIFIED. Set the width before asking it to measure the wrapped text.
        # A long chat name can use the entire round viewport for the Back button.
        # Only this heading may be shortened. The spoken name and actions are complete.
        view.setMaxLines(2 if back else max(4, len(text)))
        if back:
            from android.text import TextUtils
            view.setEllipsize(TextUtils.TruncateAt.END)
        view.setText(text)
        widget.refresh()
    except Exception:
        pass  # The ordinary button and accessibility label are still usable.
    return widget


def quick_rows(app, items, action, size=11):
    """Fit pairs inside the margins. Use one column when two touch targets cannot fit."""
    width = SCREEN['width']
    columns = 1 if width and width - 2 * SIDE < 96 else 2
    for start in range(0, len(items), columns):
        buttons = []
        for item in items[start:start + columns]:
            button = app.button(item, lambda item=item: action(item), size=size)
            buttons.append(fit_compact_button(button, item, columns=columns))
        yield toga.Box(children=buttons, style=Pack(direction='row'))


class CompactTelegram:
    """One watch visit. The current chat, account and topic are never taken from an action."""
    PAGES = {'calendar', 'day', 'open_media', 'identity', 'shortcuts', 'shortcut', 'quick_send',
             'gif', 'gif_apply', 'effects', 'forum_view', 'forum_timeline', 'forum_open'}
    LIMIT = 12

    def __init__(self, app, chat, topic):
        self.app, self.owner, self.peer = app, app.active_account, chat['id']
        self.root = (topic or {}).get('id')
        self.visit = app.navigation
        self.serial = self.count = 0
        self.busy = False
        self.can_choose = chat.get('can_send_as') is True
        self.forum = chat if not topic and chat.get('forum') else None
        self.sender = chat.get('sender_name') or ''
        self.pages = []
        self.pending = self.card = None
        self.error = ''
        self.update(topic or chat)

    def update(self, row):
        if type(row.get('mentions')) is int and row['mentions'] >= 0:
            self.count = row['mentions']
        if 'can_send_as' in row:
            self.can_choose = row['can_send_as'] is True
        if 'sender_name' in row:
            self.sender = row['sender_name'] or ''

    def current(self):
        app = self.app
        return (getattr(app, '_compact', None) is self and app.navigation == self.visit and self.owner
                and self.owner == app.active_account == app.core.account and not getattr(app.core, 'locked', False)
                and self.peer == app.open_peer and self.root == (app.topic or {}).get('id')
                and app.open_kind != 'secret' and
                (self.forum is not None and app.screen in ('topics', 'compact') or
                 self.forum is None and app.chat_ready and app.screen in ('chat', 'compact')))

    def live(self, serial):
        return self.current() and not getattr(self.app, '_hidden', False) and serial == self.serial

    def button(self, label, action, color=FG):
        serial = self.serial
        widget = self.app.button(label, lambda: self.live(serial) and not self.busy and action(), size=10, color=color)
        return fit_compact_button(widget, label)

    def window(self, page, offset):
        if self.current() and not self.busy and self.pages and page is self.pages[-1] and 0 <= offset < len(page['rows']):
            page['offset'] = offset
            self.draw()

    def mention_button(self):
        widget = self.button('@ ' + tr('Next mention') + ' · ' + str(self.count), self.next_mention, STRONG)
        return self.with_hold(widget, self.ask_all)

    def with_hold(self, widget, action):
        # Keep a visible menu alternative for TalkBack and older Wear OS releases.
        try:
            from java import dynamic_proxy
            from android.view import View
            panel, serial = self, self.serial
            class Hold(dynamic_proxy(View.OnLongClickListener)):
                def onLongClick(self, view):
                    if panel.live(serial) and not panel.busy:
                        action()
                    return True
            widget._impl.native.setOnLongClickListener(Hold())
        except (ImportError, AttributeError, TypeError):
            pass
        return widget

    def show_local_reply(self, ident):
        if not self.current() or self.busy or self.app.screen != 'chat':
            return
        original = next((row for row in self.app.messages if row.get('id') == ident), None)
        if (original is not None and original.get('peer', self.peer) == self.peer
                and original.get('topic_id', self.root) == self.root and not original.get('service')):
            self.card = (original, False)
            self.draw()

    def back(self):
        if not self.current() or self.app.screen != 'compact':
            return
        self.error = ''
        if self.busy:
            self.busy = False
            self.pages.clear()
        elif self.pending:
            self.pending = None
            if self.pages or self.card:
                return self.draw()
        elif self.card and self.pages:
            self.card = None
            return self.draw()
        elif len(self.pages) > 1:
            self.pages.pop()
            return self.draw()
        self.pending = self.card = None
        self.pages.clear()
        self.serial += 1
        if self.forum is not None:
            self.app._compact = None
            self.app.open_topics(self.forum, show_view=False)
        else:
            self.app.show_chat(scroll_to_latest=False)

    def ask_all(self):
        if self.current() and self.count and not self.busy:
            self.pending = {'title': tr('Mark all mentions as read'), 'page': 'all'}
            self.draw()

    def next_mention(self):
        if self.current() and self.count and not self.busy:
            self.load({'page': 'next'})

    def choose(self, action, more=False):
        if not self.current() or self.busy or not isinstance(action, dict):
            return
        page = action.get('page')
        if page not in self.PAGES or page == 'identity' and action.get('args', {}).get('choose'):
            return
        if action.get('confirm') or page in ('quick_send', 'gif_apply'):
            self.pending = action
            self.draw()
        else:
            self.load(action, more)

    def confirm(self):
        if self.pending and not self.busy and self.current():
            action, self.pending = self.pending, None
            if action.get('page') == 'gif_apply':
                action = {**action, 'args': {**(action.get('args') or {}), 'confirmed': True}}
            self.load(action)

    def load(self, action, more=False):
        if not self.current() or self.busy or getattr(self.app, '_hidden', False):
            return
        target = action.get('page')
        mentions = target in ('next', 'all')
        if not mentions and target not in self.PAGES:
            return
        if target == 'quick_send' and not may_write(self.app):
            self.app.toast(tr('Este chat es de solo lectura.'))
            return
        if target == 'gif_apply' and (action.get('args') or {}).get('confirmed') is not True:
            return
        if self.forum is not None and target not in ('forum_view', 'forum_timeline', 'forum_open'):
            return
        if self.pages and self.pages[-1].get('action') == action and not more:
            return
        self.busy, self.card, self.error = True, None, ''
        self.draw()
        serial = self.serial
        before = self.count

        def failed(message):
            if self.current() and self.serial == serial:
                self.busy, self.error = False, message
                self.draw()

        def completed(body):
            if not self.current() or self.serial != serial:
                return
            self.busy = False
            if not isinstance(body, dict):
                return failed(tr('Error'))
            if mentions:
                if before == self.count:
                    self.count = self.counter(body)
                if target == 'all' or not self.count:
                    return self.back()
                if before != self.count and self.count != body.get('count'):
                    return failed(tr('This message is no longer available in this chat.'))
                if not self.accept_card(body, True):
                    return failed(tr('This message is no longer available in this chat.'))
            elif body.get('done'):
                if self.forum is not None and type(body.get('forum_as_messages')) is bool:
                    self.forum['forum_as_messages'] = body['forum_as_messages']
                if body.get('notice'):
                    self.app.toast(body['notice'])
                self.pages.clear()
                return self.back()
            elif body.get('open'):
                destination = body['open']
                if self.forum is not None and isinstance(destination, dict) and target == 'forum_open':
                    topic = destination.get('topic_id')
                    message = destination.get('id')
                    if (destination.get('peer') != self.peer or type(topic) is not int or not 0 < topic < 2**31
                            or type(message) is not int or message <= 0):
                        return failed(tr('This message is no longer available in this chat.'))
                    forum = self.forum
                    self.app._compact = None
                    record = next((t for t in self.app.topic_rows if t.get('id') == topic),
                                  {'id': topic, 'title': destination.get('name') or forum['name']})
                    return self.app.open_chat(forum, record)
                if (not isinstance(destination, dict) or destination.get('peer') != self.peer
                        or destination.get('topic_id') != self.root or not self.accept_card(destination, False)):
                    return failed(tr('This message is no longer available in this chat.'))
            else:
                # No offscreen image data, no widget per item for a long list of shortcuts or a busy month.
                rows = [{k: row[k] for k in ('title', 'detail', 'action', 'actions', 'selected', 'emoji') if k in row}
                        for row in body.get('rows') or () if isinstance(row, dict)]
                if more and self.pages:
                    old = self.pages[-1]
                    if rows:
                        old['offset'] = len(old['rows']) // self.LIMIT * self.LIMIT
                        old['rows'].extend(rows)
                    old['more'] = body.get('more')
                else:
                    if action.get('replace') and self.pages:
                        self.pages.pop()
                    self.pages.append({**body, 'rows': rows, 'offset': 0, 'action': action})
            self.draw()

        args = dict(peer=self.peer, topic_id=self.root, account=self.owner, done=completed, failed=failed)
        if mentions:
            self.app.run('mentions', action=target, include_message=target == 'next', **args)
        else:
            self.app.run('telegram_panel', page=target, args={**(action.get('args') or {}), 'compact': True}, **args)

    def counter(self, data):
        count = data.get('count')
        if type(count) is int and count >= 0:
            if self.root is not None:
                self.app.topic['mentions'] = count
            return count
        return self.count

    def accept_card(self, data, mention):
        ident, item = data.get('id'), data.get('message')
        if (type(ident) is not int or ident <= 0 or not isinstance(item, dict) or type(item.get('id')) is not int
                or item['id'] != ident or item.get('topic_id') != self.root or item.get('peer', self.peer) != self.peer):
            return False
        self.card = (item, mention)
        return True

    def acknowledge(self, serial, widget):
        if not self.live(serial) or self.app.screen != 'compact' or not self.card or not self.card[1]:
            return
        item = self.card[0]
        if (item.get('voice') or item.get('round')) and item.get('media_unread', True):
            return
        # A layout pass, a background window, or a label outside the circle is not a read receipt.
        if not watch_label_visible(widget):
            return
        before, ident = self.count, item['id']
        self.card = (item, False)
        def received(result):
            if self.current() and before == self.count and isinstance(result, dict):
                self.count = self.counter(result)
                if self.serial == serial and self.app.screen == 'compact':
                    self.draw()
        self.app.run('mentions', account=self.owner, peer=self.peer, topic_id=self.root,
                     action='seen', ids=[ident], done=received, failed=lambda error: None)

    def draw(self):
        if not self.current():
            return
        app = self.app
        app.screen = 'compact'
        self.serial += 1
        serial = self.serial
        header = '< ' + app.open_name
        items = [fit_compact_button(app.button(header, lambda: self.live(serial) and self.back(), color=STRONG), header, back=True)]
        visible, key = None, None
        if self.busy:
            items.append(app.label(tr('Cargando...'), 11, MUTED))
        elif self.pending:
            items += [app.label(self.pending.get('confirm') or self.pending.get('title') or tr('Confirm'), 11, STRONG),
                      self.button(tr('Confirm'), self.confirm, STRONG), self.button(tr('Cancelar'), self.back)]
        else:
            if self.error:
                items.append(app.label(self.error, 11, DANGER))
            if self.card:
                item, mention = self.card
                key = ('compact-card', self.visit, self.peer, self.root, item['id'])
                word = app.message_text(item) or item.get('kind') or tr('Mensaje')
                label = app.label(word, 11, STRONG)
                items += [label, app.label(visible_clock(item, app.look), 9, MUTED)]
                if mention and not getattr(app, '_hidden', False):
                    visible = label
            elif self.pages:
                page = self.pages[-1]
                items.append(app.label(page.get('title') or tr('Telegram tools'), 12, STRONG))
                if page.get('info'):
                    items.append(app.label(page['info'], 10, MUTED))
                start = page['offset']
                end = start + self.LIMIT
                if start:
                    items.append(self.button(tr('Previous'), lambda: self.window(page, start - self.LIMIT)))
                for row in page['rows'][start:end]:
                    label = ('✓ ' if row.get('selected') else '') + ' '.join(filter(None, (row.get('emoji'), row.get('title'))))
                    if row.get('action') and row['action'].get('page') in self.PAGES:
                        items.append(self.button(label, lambda a=row['action']: self.choose(a)))
                    else:
                        items.append(app.label(label, 11, STRONG))
                    if row.get('detail'):
                        items.append(app.label(row['detail'], 10, MUTED))
                    for action in row.get('actions') or []:
                        if action.get('page') in self.PAGES:
                            items.append(self.button(action['title'], lambda a=action: self.choose(a)))
                if end < len(page['rows']):
                    items.append(self.button(tr('Next'), lambda: self.window(page, end)))
                more = page.get('more') if end >= len(page['rows']) else None
                for action in [*(page.get('buttons') or []), page.get('submit'), more]:
                    if (action and action.get('page') in self.PAGES
                            and (action is not page.get('submit') or not page.get('fields'))):
                        items.append(self.button(action['title'], lambda a=action: self.choose(a, a is page.get('more'))))
            if self.count and not self.pages:
                items += [self.mention_button(), self.button(tr('Mark all mentions as read'), self.ask_all)]
        app.page(*items, key=key)
        scroll = app.main_window.content
        if visible is not None:
            handle = watch_timer(app.loop, .35, self.acknowledge, serial, visible)

            def moved(_widget, **kwargs):
                nonlocal handle
                if self.live(serial) and self.card and self.card[1]:
                    handle.cancel()
                    handle = watch_timer(app.loop, .35, self.acknowledge, serial, visible)

            if scroll is not None:
                scroll.on_scroll = moved
        elif key is not None and scroll is not None:
            scroll.on_scroll = None


def watch_label_visible(widget):
    try:
        from android.graphics import Rect
        native, area = widget._impl.native, Rect()
        return (native.isShown() and native.hasWindowFocus() and native.getGlobalVisibleRect(area)
                and area.width() > 0 and area.height() >= min(32, native.getHeight()) > 0)
    except Exception:
        return False


class PendingPollVotes:
    """A poll may be older than the watch's history. Use the same response, keeping that history untouched."""

    def __init__(self, app, row):
        self.app, self.owner, self.peer = app, app.active_account, app.open_peer
        self.topic = (app.topic or {}).get('id')
        self.navigation = app.navigation
        self.count = self.serial = 0
        self.count_at_request = None
        self.busy = self.offer = False
        self.message = None
        self.error = ''
        self.update(row)

    def update(self, row):
        count = row.get('poll_votes')
        if type(count) is int and count >= 0:
            self.count = count

    def current(self):
        app = self.app
        return (getattr(app, '_polls', None) is self and app.navigation == self.navigation and self.owner
                and app.active_account == app.core.account == self.owner and not app.core.locked
                and app.open_peer == self.peer and app.open_kind != 'secret' and app.chat_ready
                and (app.topic or {}).get('id') == self.topic and app.screen in ('chat', 'poll_votes'))

    def back(self):
        if self.current() and self.app.screen == 'poll_votes':
            self.message = None
            self.offer = False
            self.app.show_chat(scroll_to_latest=False)

    def menu(self):
        if self.current() and self.app.screen == 'chat' and self.count and not self.busy:
            self.message, self.offer, self.error = None, True, ''
            self.draw()

    def poll_rows(self, message):
        app, poll = self.app, message['poll']
        clock = message_clock(message, app.look)
        try:
            clock = datetime.fromtimestamp(message['date']).strftime('%x') + '  ' + clock
        except (KeyError, OSError, TypeError, ValueError, OverflowError):
            pass
        yield app.label(clock, 10, MUTED)
        yield app.label(poll['question'], 12, STRONG, True)
        for answer in poll.get('answers') or ():
            if not isinstance(answer, dict) or not answer.get('text'):
                continue
            text = ('✓ ' if answer.get('chosen') else '• ') + answer['text']
            if not poll.get('hidden_results') or poll.get('closed'):
                text += '  ·  ' + str(answer.get('voters', 0))
            yield app.label(text, 11)

    def draw(self):
        app = self.app
        app.screen = 'poll_votes'
        self.serial += 1
        serial = self.serial
        rows = [app.button('< ' + app.open_name[:22], self.back, color=STRONG),
                app.label(tr('Unread poll votes') + ' · ' + str(self.count), 11, STRONG)]
        if self.busy:
            rows.append(app.label(tr('Cargando...'), 10, MUTED))
        else:
            if self.error:
                rows.append(app.label(self.error, 10, MUTED))
            if self.message:
                rows.extend(self.poll_rows(self.message))
            if self.offer:
                rows += [app.button(tr('Mark all poll votes as read'), lambda: self.request(True, serial), color=STRONG),
                         app.button(tr('Cancelar'), self.back, color=MUTED)]
            if self.count:
                rows.append(app.button(tr('Next poll'), lambda: self.request(False, serial)))
        app.page(*rows)

    def request(self, mark=False, serial=None):
        app = self.app
        if not self.current() or self.busy or not self.count or getattr(app, '_hidden', False):
            return
        if serial is None:
            if mark or app.screen != 'chat':
                return
        elif app.screen != 'poll_votes' or serial != self.serial or (mark and not self.offer):
            return
        if not mark:
            self.message, self.offer = None, False
        self.busy, self.error = True, ''
        self.count_at_request = self.count
        self.draw()
        app.run('poll_votes', done=lambda result: self.finish(mark, result),
                failed=lambda error: self.finish(mark, error=error), peer=self.peer, account=self.owner,
                topic_id=self.topic, action='all' if mark else 'next', include_message=not mark)

    def finish(self, mark, result=None, error=''):
        self.busy = False
        if not self.current():
            return
        app = self.app
        count = result.get('count') if isinstance(result, dict) else None
        if self.count != self.count_at_request:
            # A live counter supersedes the older request and its "last poll" prompt.
            self.message, self.offer = None, False
            if app.screen != 'poll_votes':
                app.show_chat(scroll_to_latest=False)
            elif self.count:
                self.draw()
            else:
                self.back()
            return
        if type(count) is int and count >= 0:
            self.count = count
            if self.topic is not None:
                app.topic['poll_votes'] = count
        else:
            error = error or tr('Error')
        if app.screen != 'poll_votes':
            # Back during an in-flight request. Never reopen the poll.
            app.show_chat(scroll_to_latest=False)
            return
        if not self.count:
            self.back()
            return
        if error or mark:
            self.error = error or tr('Error')
            self.draw()
            return
        ident, message = result.get('id'), result.get('message')
        # Only offer to mark everything when the exact last poll was successfully located.
        self.offer, self.message = False, None
        if (type(ident) is int and ident > 0 and isinstance(message, dict) and type(message.get('id')) is int
                and message['id'] == ident
                and message.get('topic_id') == self.topic and isinstance(message.get('poll'), dict)
                and message['poll'].get('question')):
            self.message = message
            self.offer = result.get('last') is True
        else:
            self.error = tr('This message is no longer available in this chat.')
        self.draw()


def complex_draft(record):
    # A single-line text field cannot round-trip spans, attachments, custom emoji, or a reply.
    return any(record.get(key) for key in ('formats', 'custom', 'files', 'reply', 'unsupported')) or any(
        c in record.get('text', '') for c in ('\r', '\n'))


class TopicDraft:
    """One visit to a topic, kept across redraws. Never save a programmatic field change."""

    def __init__(self, app):
        self.app = app
        self.owner, self.peer, self.root = app.active_account, app.open_peer, app.topic['id']
        self.timer = self.field = self.saving = None
        self.protected = self.received = self.dirty = self.sending = False
        self.saved = ''
        self.version = 0
        self.echoes = []

    def current(self):
        app = self.app
        return (getattr(app, '_topic_draft', None) is self and app.active_account == self.owner == app.core.account
                and not app.core.locked
                and self.owner is not None and app.open_peer == self.peer and (app.topic or {}).get('id') == self.root)

    def cancel(self):
        if self.timer is not None:
            self.timer.cancel()
            self.timer = None

    def detach(self, save=True):
        self.cancel()
        if save:
            self.flush()
        self.field = self.app._topic_draft = None
        self.app.chat_draft = ''

    def edit(self, field):
        if self.field is not field or not self.current() or self.app.screen != 'chat':
            return
        text = field.value or ''
        if self.app.chat_draft == text:
            return
        self.app.chat_draft = text
        self.version += 1
        self.dirty = True
        self.schedule()

    def schedule(self):
        self.cancel()
        if not self.sending and not self.protected and self.dirty and self.app.chat_ready:
            self.timer = watch_timer(self.app.loop, 0.45, self.flush)

    def flush(self):
        self.cancel()
        if (not self.current() or self.protected or not self.dirty or not self.app.chat_ready or
                not self.app.topic.get('can_send') or getattr(self.app.core, 'locked', False)):
            return
        text, version = self.app.chat_draft, self.version
        if self.saving == version or (self.sending and not text):
            return
        self.saving = version
        # The core queues the event before completing a write, but the watch
        # can drain that queue after the next local edit has already saved.
        echo = (version, text, time.monotonic())
        self.echoes.append(echo)
        del self.echoes[:-8]

        def saved(result):
            if self.current() and self.version == version and not self.protected:
                self.saved = text
                self.dirty = False

        def failed(message):
            if echo in self.echoes:
                self.echoes.remove(echo)
            if self.current() and self.version == version:
                self.saving = None
                self.app.toast(message)

        self.app.run('draft', done=saved, failed=failed, peer=self.peer, account=self.owner,
                     thread_root=self.root, text=text)

    def receive(self, record, initial=False):
        if not self.current() or (initial and self.received) or not isinstance(record, dict):
            return False
        text = record.get('text')
        if not isinstance(text, str):
            return False
        self.received = True
        protected = complex_draft(record)
        if not initial and not self.protected and not protected:
            now = time.monotonic()
            self.echoes = [echo for echo in self.echoes if now - echo[2] < 15]
            for echo in self.echoes:
                if echo[1] == text:
                    self.echoes.remove(echo)
                    if echo[0] < self.version:
                        return False
                    break
        # A late opening snapshot or an echo of a previous edit cannot replace local input.
        clean = not self.dirty and not self.sending and self.app.chat_draft == self.saved
        was_protected, self.protected = self.protected, protected
        self.saved = '' if self.protected else text
        if self.protected:
            self.cancel()
            if self.saving is not None:
                self.version += 1
                self.saving = None
        if clean:
            self.app.chat_draft = self.saved
            if self.field is not None and self.field.value != self.saved:
                self.field.value = self.saved
        elif initial or was_protected:
            self.schedule()
        return was_protected != self.protected

    def begin_send(self):
        self.cancel()
        self.version += 1
        self.dirty = False
        self.sending = True

    def sent(self, result):
        if self.current():
            self.sending = False
            self.saved = ''
            self.schedule()

    def failed_send(self, text):
        if not self.current():
            return
        self.sending = False
        if not self.app.chat_draft:
            self.app.chat_draft = text
        self.dirty = True
        self.schedule()


def cancel_open_timer(app):
    timer, app._open_timer = getattr(app, '_open_timer', None), None
    if timer is not None:
        timer.cancel()


def leave_topic(app, save=True):
    cancel_open_timer(app)
    older, app._older_task = getattr(app, '_older_task', None), None
    if older is not None and not older.done():
        older.cancel()
    app._polls = None
    app._compact = None
    app._opening_topics = None
    draft = getattr(app, '_topic_draft', None)
    if draft:
        draft.detach(save)


def prune_translations(app):
    translations = getattr(app, 'translations', None)
    if translations:
        for missing in translations.keys() - {str(row['id']) for row in app.messages}:
            del translations[missing]


def may_write(app):
    if getattr(app, 'topic', None):
        return bool(app.topic.get('can_send'))
    return getattr(app, '_can_send', None) is not False


def same_owner(app, owner):
    core = getattr(app, 'core', None)
    return (owner is not None and owner == getattr(app, 'active_account', owner) == getattr(core, 'account', owner)
            and not getattr(core, 'locked', False))


def clear_visit(app):
    """Drop private state even if the next account's list is slow or fails to load."""
    app._account_epoch = object()
    app._pending_list = app._pending_redraw = None
    app._list_request = app._live_list = None
    app._topic_widgets, app.topic_rows, app.news_page_data = {}, [], {}
    app._stories_owner, app.story_groups = None, []
    app.chats, app.messages, app.translations, app.outbox, app.chat_draft = [], [], {}, [], ''
    app._senders = app._picture_page = app._intro = app._intro_image = None
    app.open_peer = app.topic = app.forum_chat = app.pending_open = None
    app.open_name, app.open_kind, app.chat_ready = '', None, False
    app._page_key, app._positions, app._list_start = None, {}, 0
    app.navigation += 1


def watch_session(app, owner, stage):
    core = getattr(app, 'core', None)
    return (owner is not None and owner == app.active_account == getattr(core, 'account', owner)
            and app.stage == stage == getattr(core, 'stage', stage) and not getattr(core, 'locked', False))


def watch_list_excerpt(chat):
    """Only show a server-sanitized list preview. Older caches don't declare spoilers."""
    if (chat.get('protected') or chat.get('kind') == 'secret' or chat.get('restricted')
            or not isinstance(chat.get('preview_formats'), list)):
        return ''
    for span in chat['preview_formats']:
        if not isinstance(span, (list, tuple)) or len(span) < 3 or span[2] == 'spoiler':
            return '•••'
    text = ' '.join((chat.get('preview') or '').split())
    if not text:
        return ''
    return text if len(text) <= 28 else text[:27].rstrip() + '…'


def watch_stories_title(app):
    """Only the existing Stories button advertises stories, and only while its snapshot is fresh."""
    title = tr('Stories')
    if (not getattr(app, 'active_account', None) or getattr(app, 'stage', None) != 'ready'
            or getattr(app, '_stories_owner', None) != app.active_account
            or time.monotonic() - getattr(app, '_stories_time', 0) >= 60 or app.core.locked):
        return title
    fresh = sum(len(app.fresh_stories(group)) for group in getattr(app, 'story_groups', ()))
    return (title + ' · ' + tr('{count} new').format(count=fresh)) if fresh else title


LIST_SIZE = 40


def list_start(app):
    last = max(0, len(app.chats) - 1) // LIST_SIZE * LIST_SIZE
    return min(getattr(app, '_list_start', 0), last)


def chat_rows(chats, start=0):
    rows = []
    for chat in chats[start:start + LIST_SIZE]:
        unread = chat.get('unread') or ('•' if chat.get('unread_mark') else '')
        badge = '✓ ' if chat.get('verified') else ''
        title = badge + chat['name'][:26]
        if audience := bot_audience(chat):
            title += ' · ' + audience
        title += f'  [{unread}]' if unread else ''
        badges = pending_badges(chat)
        excerpt = watch_list_excerpt(chat)
        rows.append((chat['id'], title + badges + ('\n' + excerpt if excerpt else ''), bool(unread or badges)))
    return rows


def queue_senders(app, senders):
    if not senders or getattr(app, '_hidden', False) or app.screen != 'chat':
        return
    owner, peer, _ = senders.scope
    now = time.monotonic()
    # The latest messages appear first on entry. Recheck the page before any network call.
    for uid in reversed(app._chat_pictures):
        if uid not in senders.loading and senders.retry.get(uid, 0) <= now:
            app.loop.create_task(app.load_sender(uid, owner, peer, senders))


def after_layout(app, page, work):
    """5.1: run work once, after Android lays the page out and before that frame is drawn, so a
    rebuilt page never shows a frame at the wrong scroll position (no jump from the top)."""
    try:
        from java import dynamic_proxy, jclass
        native = page._impl.native
        observer = native.getViewTreeObserver()
    except Exception:
        return  # Not on Android (tests), or the page has already gone.
    done = False
    def detach():
        nonlocal done
        if done:
            return
        done = True
        app._cancel_predraw = None
        try:
            if observer.isAlive():
                observer.removeOnPreDrawListener(listener)
        except Exception:
            pass  # The view tree was already detached.

    class Ready(dynamic_proxy(jclass('android.view.ViewTreeObserver$OnPreDrawListener'))):
        def onPreDraw(self):
            # Called from Android: an exception here would end the app.
            if not done:
                detach()
                try:
                    work()
                except Exception as error:
                    print('watch layout:', type(error).__name__)
            return True

    try:
        if cancel := getattr(app, '_cancel_predraw', None):
            cancel()
        listener = Ready()
        observer.addOnPreDrawListener(listener)
        app._cancel_predraw = detach
    except Exception as error:
        print('watch layout:', type(error).__name__)


def restore_chat_scroll(app, position, screen='chat'):
    """Wait for layout, never pull a reader back after a scroll or a page change."""
    page = app.main_window.content
    expected = page.vertical_position
    # The same ScrollContainer is reused. A queued pre-draw from its former content cannot be
    # cancelled by cancelling a timer and must not overwrite the position of a newer redraw.
    request = app._scroll_request = object()

    def restore(laid_out=False):
        nonlocal expected
        if app._scroll_request is not request or app.main_window.content is not page or app.screen != screen:
            return
        try:
            # Right after the layout nobody can have scrolled yet: Android may only have clamped
            # the old position to the new height.
            if not laid_out and page.vertical_position != expected:
                # The reader took over. Even returning to the same offset must not rearm us.
                app._scroll_request = None
                return
            target = page.max_vertical_position if position is None else min(position, page.max_vertical_position)
            if target != page.vertical_position:
                page.vertical_position = target
            expected = page.vertical_position
        except (RuntimeError, ValueError):
            pass  # The Android widget has already detached.

    app._scroll_callbacks = (watch_timer(app.loop, 0.25, restore), watch_timer(app.loop, 0.8, restore))
    after_layout(app, page, lambda: restore(True))


class Events(queue.Queue):
    """A core subscriber: events reach the app's (UI) loop."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.pending_bytes = 0
        self.scheduled = False

    def would_overflow(self, data):
        from tg_ascii_mobile.event_queue import MAX_EVENTS, MAX_EVENT_BYTES
        with self.mutex:
            return self._qsize() >= MAX_EVENTS or self.pending_bytes + sys.getsizeof(data) > MAX_EVENT_BYTES

    def _put(self, data):
        self.pending_bytes += 0 if data is None else sys.getsizeof(data)
        super()._put(data)

    def _get(self):
        data = super()._get()
        self.pending_bytes -= 0 if data is None else sys.getsizeof(data)
        return data

    def get_nowait(self):
        # Core purges before lock/overflow. The UI may drain the last entry
        # between its empty() and get_nowait() calls on another thread.
        try:
            return super().get_nowait()
        except queue.Empty:
            return None

    def put_nowait(self, data):
        super().put_nowait(data)
        with self.mutex:
            if self.scheduled:
                return
            self.scheduled = True
        self.app.loop.call_soon_threadsafe(self.drain)

    def drain(self):
        # Apply every event, but update the visible page only once per UI turn.
        redraw = None
        list_page = None

        def request_chat(scroll_to_latest=True):
            nonlocal redraw
            # A new message in the batch still scrolls when an edit or a read receipt follows it.
            earlier = bool(redraw and redraw[0] == self.app.navigation and redraw[1])
            redraw = (self.app.navigation, scroll_to_latest or earlier)

        def request_list():
            nonlocal list_page
            list_page = (self.app.navigation, self.app.active_account)

        try:
            for _ in range(20):
                try:
                    data = super().get_nowait()
                except queue.Empty:
                    break
                if data is None:
                    self.app.core.loop.call_soon_threadsafe(self.app.core.subscribers.add, self)
                    self.app.resync_events()
                else:
                    try:
                        self.app.on_event(json.loads(data), redraw_chat=request_chat, redraw_list=request_list)
                    except Exception as error:
                        # 5.1: one malformed event must not drop the rest of the batch or its redraw.
                        print('watch event:', type(error).__name__, error)
            if list_page:
                self.app.refresh_chat_list(list_page)
            if (redraw and redraw[0] == self.app.navigation and self.app.screen == 'chat'
                    and not self.app.core.locked):
                if getattr(self.app, '_hidden', False):
                    self.app._pending_redraw = redraw
                else:
                    self.app.show_chat(scroll_to_latest=redraw[1])
        finally:
            with self.mutex:
                pending = bool(self._qsize())
                if not pending:
                    self.scheduled = False
            if pending:
                self.app.loop.call_soon(self.drain)


class TgAsciiWatch(toga.App):
    def startup(self):
        from tg_ascii_mobile.app import data_folder, device_locale
        from tg_ascii_mobile.runtime import get_core
        self.core = get_core(data_folder(self.paths.data, 'Android'), 'Wear OS', device_locale(), wait=False)
        self.core.in_background = False
        self.phone_look = None
        self.phone_revision = 0
        self.wear_link_available = False
        self.use_phone_style = True
        self.effective_icon = None
        self.look_path = self.core.root / 'mobile' / 'wear-look.json'
        self.load_wear_look()
        self.core.subscribers.add(Events(self))
        self.stage, self.chats, self.open_peer, self.messages, self.screen = 'loading', [], None, [], None
        self.active_account = self.topic = self.forum_chat = self.voice = None
        self.navigation = 0
        self.chat_ready = False
        self.main_window = toga.MainWindow(title=self.formal_name)
        self.update_screen_metrics()
        self.show_note(tr('Conectando...'))
        self.main_window.show()
        self.adapt_chrome()

        async def ready():
            try:
                # The window and a cold notification share this future.
                await asyncio.wait_for(asyncio.shield(asyncio.wrap_future(self.core.started)),
                                       timeout=self.core.START_TIMEOUT)
            except Exception:
                self.show_note(tr('Error') + ' · ' + tr('Restart the app'))
                return
            await self.refresh()

        self.loop.create_task(ready())

    @property
    def look(self):
        return self.phone_look if self.use_phone_style and self.phone_look else {}

    @property
    def display_name(self):
        values = self.core.prefs.values if self.core.prefs else {}
        return self.look.get('name') or values.get('app_display_name') or 'TeleGraph'

    def colour(self, value):
        if value == STRONG and self.core.prefs and self.core.prefs.values.get('accent_color'):
            return self.core.prefs.values['accent_color']
        return self.look.get(PALETTE.get(value), value)

    def load_wear_look(self):
        from tg_ascii_mobile.wear_sync import decode_appearance

        try:
            stored = self.look_path.read_text('utf-8')
            values = json.loads(stored)
            self.use_phone_style = values.get('enabled') is not False
            decoded = decode_appearance(stored)
            if decoded:
                self.phone_revision, self.phone_look = decoded
        except (AttributeError, OSError, ValueError):
            pass

    def save_wear_look(self):
        self.look_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = self.look_path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'enabled': self.use_phone_style, 'revision': self.phone_revision,
                                         'appearance': self.phone_look}), encoding='utf-8')
        temporary.replace(self.look_path)

    def apply_wear_look(self):
        from android.graphics import Color

        activity = self._impl.native
        activity.getWindow().getDecorView().setBackgroundColor(Color.parseColor(self.colour(BG)))
        icon = self.look.get('icon') or self.core.appearance()['icon']
        if icon != self.effective_icon and self.core.native_icon is not None:
            self.effective_icon = icon
            self.core.native_icon(icon, lambda ok: self.loop.call_soon_threadsafe(self.icon_applied, icon, ok))
        if self.screen == 'chats':
            self.show_chats()
        elif self.screen == 'chat':
            self.show_chat(scroll_to_latest=False)
        elif self.screen == 'logos':
            self.show_logos()
        elif self.stage == 'phone':
            self.show_phone()

    def icon_applied(self, icon, ok):
        if not ok and self.effective_icon == icon:
            self.effective_icon = None

    def receive_wear_look(self, result):
        if not result or result[0] < self.phone_revision:
            return
        revision, look = result
        previous = self.phone_look or {}
        for key in ('show_seconds', 'large_emoji'):
            if key not in look and key in previous:
                look = {**look, key: previous[key]}
        if (revision, look) != (self.phone_revision, self.phone_look):
            self.phone_revision, self.phone_look = revision, look
            self.save_wear_look()
            if self.use_phone_style:
                self.apply_wear_look()

    def change_wear_link(self, widget):
        self.use_phone_style = widget.value
        self.save_wear_look()
        self.apply_wear_look()

    # -- plumbing -----------------------------------------------------------------
    async def call(self, method, **params):
        owner = self.active_account

        async def dispatch():
            # These handlers have no account parameter. Check on the core loop, immediately
            # before the handler selects its backend, even if the UI has not seen 'stage'.
            if method in ('edit', 'close') or method.startswith('secret_'):
                if not owner or self.core.account != owner or self.core.stage != 'ready':
                    raise PermissionError('The active account changed.')
            return await self.core.call(method, params)

        future = asyncio.run_coroutine_threadsafe(dispatch(), self.core.loop)
        return await asyncio.wrap_future(future)

    def run(self, method, done=None, failed=None, **params):
        account = getattr(self, 'active_account', None)
        epoch = getattr(self, '_account_epoch', None)

        def current():
            return (epoch is getattr(self, '_account_epoch', None)
                    and account == getattr(self, 'active_account', None)
                    and (account is None or same_owner(self, account)))

        async def task():
            if (method in ('edit', 'close') or method.startswith('secret_')) and not current():
                return
            try:
                result = await self.call(method, **params)
            except Exception as exc:
                if current():
                    from tg_ascii.auth import error_message
                    (failed or self.toast)(error_message(exc))
                return
            if done and current():
                done(result)
        self.loop.create_task(task())

    async def refresh(self):
        navigation = self.navigation
        for _ in range(100):
            try:
                snapshot = await self.call('state')
                break
            except Exception:
                await asyncio.sleep(0.2)
        else:
            # 5.1: never «Connecting...» for good: say so and offer to try again.
            if navigation == self.navigation and self.screen == 'note':
                self.show_note(tr('Sin conexion'), retry=True)
            return
        if navigation != self.navigation:
            return
        if snapshot.get('locked') or getattr(getattr(self, 'core', None), 'locked', False):
            self.show_locked()
            return
        self.stage, self.active_account = snapshot['stage'], snapshot.get('account')
        if self.stage == 'choose_account':
            # One account at a time on the watch: open the last one used.
            accounts = snapshot.get('accounts') or []
            current = next((item['key'] for item in accounts if item.get('current')), accounts[0]['key'] if accounts else None)
            if current:
                self.run('choose_account', key=current, ask=True)
            return
        self.route()

    def resync_events(self):
        if getattr(self, 'voice', None) is not None:
            self.voice = None
            self.run('voice_cancel', capture=VOICE)
        leave_topic(self)
        clear_visit(self)
        self.active_account, self.stage = None, 'loading'
        self.show_note(tr('Conectando...'))
        self.loop.create_task(self.refresh())

    def show_locked(self):
        leave_topic(self, save=False)
        clear_visit(self)
        self.active_account = None
        if getattr(self, 'voice', None) is not None:
            # Locked while recording: the microphone stops and nothing is sent.
            self.voice = None
            asyncio.run_coroutine_threadsafe(self.core.cancel_current_voice(), self.core.loop)
        field = self.text_input(password=True, on_confirm=lambda widget: self.run('unlock', pin=widget.value or ''))
        self.screen = 'locked'
        self.page(self.label(tr('Unlock'), 13, STRONG), field,
                  self.button(tr('Unlock'), lambda: self.run('unlock', pin=field.value or '')))

    def on_event(self, packet, redraw_chat=None, redraw_list=None):
        kind, data = packet.get('type'), packet.get('data')
        if kind == 'lock':
            if data:
                self.show_locked()
            else:
                self.resync_events()
            return
        if getattr(getattr(self, 'core', None), 'locked', False) or (kind == 'stage' and data.get('locked')):
            if self.screen != 'locked':
                self.show_locked()
            return
        account = getattr(self, 'active_account', None)
        if kind != 'stage' and 'account' in packet:
            if packet['account'] != account or account != getattr(getattr(self, 'core', None), 'account', account):
                return
        compact = getattr(self, '_compact', None)
        if compact and compact.current():
            if kind in ('chat', 'chat_patch', 'chats'):
                row = next((c for c in data if c['id'] == compact.peer), None) if kind == 'chats' else data
                if row and row.get('id') == compact.peer:
                    old = compact.count, compact.can_choose, compact.sender
                    compact.update(row if compact.root is None else {k:v for k,v in row.items() if k != 'mentions'})
                    if old != (compact.count, compact.can_choose, compact.sender) and self.screen == 'chat':
                        (redraw_chat or self.show_chat)(scroll_to_latest=False)
            if (self.screen == 'compact' and kind == 'delete' and data.get('peer') == compact.peer
                    and compact.card and compact.card[0]['id'] in (data.get('ids') or ())):
                compact.card = compact.pending = None
                compact.error = tr('This message is no longer available in this chat.')
                compact.draw()
        polls = getattr(self, '_polls', None)
        if polls and polls.current():
            if polls.topic is None and kind in ('chat', 'chat_patch', 'chats'):
                row = next((c for c in data if c['id'] == polls.peer), None) if kind == 'chats' else data
                if row and row.get('id') == polls.peer:
                    old_count = polls.count
                    polls.update(row)
                    if not polls.busy and old_count != polls.count:
                        if self.screen == 'chat':
                            (redraw_chat or self.show_chat)(scroll_to_latest=False)
                        elif not polls.count:
                            polls.back()
                        else:
                            if polls.message:
                                # A new vote can invalidate the "last poll" prompt while it is visible.
                                polls.offer = False
                            polls.draw()
            if (self.screen == 'poll_votes' and kind == 'delete' and data.get('peer') == polls.peer
                    and polls.message and polls.message['id'] in (data.get('ids') or ())):
                polls.message, polls.offer = None, False
                polls.error = tr('This message is no longer available in this chat.')
                polls.draw()
        if kind == 'stage':
            changed = data['stage'] != self.stage or data.get('account') != self.active_account
            if changed:
                leave_topic(self, save=False)
                continuing = (self.stage == 'loading' and data['stage'] == 'ready'
                              and account and account == data.get('account'))
                if continuing:
                    # Keep the tapped row and the scroll offset until the live snapshot arrives.
                    self.navigation += 1
                else:
                    clear_visit(self)
                    if getattr(self, 'voice', None) is not None:
                        self.voice = None
                        self.run('voice_cancel', capture=VOICE)
                    self.screen = None
                    if data['stage'] in ('choose_account', 'ready'):
                        self.show_note(tr('Cargando...'))
            self.stage, self.active_account = data['stage'], data.get('account')
            if self.stage == 'choose_account':
                self.loop.create_task(self.refresh())
                return
            if changed or self.stage != 'ready':
                self.route(data.get('error', ''))
        elif kind == 'qr' and self.stage == 'qr':
            if 'error' in data:
                self.stage = 'phone'
                self.show_phone(data['error'] or tr('Sin conexion'))
            else:
                self.show_qr(data['url'])
        elif kind == 'chats':
            self._live_list = object()
            self.update_chat_list(data, redraw_list)
        elif kind == 'chat':
            index = next((i for i, c in enumerate(self.chats) if c['id'] == data['id']), 0)
            chats = [chat for chat in self.chats if chat['id'] != data['id']]
            if not data.get('archived'):
                pinned = sum(1 for chat in chats if chat.get('pinned'))
                chats.insert(index if data.get('pinned') else pinned, data)
            self.update_chat_list(chats, redraw_list)
        elif kind == 'chat_patch':
            # 5.1: a row changed in place (read on the phone, opened here, a draft): same position.
            index = next((i for i, c in enumerate(self.chats) if c['id'] == data.get('id')), None)
            if index is not None:
                chats = list(self.chats)
                chats[index] = data
                self.update_chat_list(chats, redraw_list)
        # 5.1: the chat keeps receiving its messages behind the screens opened from it (contact card,
        # message details, voice), so nothing is missing when the person comes back to it.
        elif kind == 'message' and self.screen in CHAT_SCREENS and data['peer'] == self.open_peer:
            message = data.get('message')
            if message and (not self.topic or message.get('topic_id') == self.topic['id']) and not any(item['id'] == message['id'] for item in self.messages):
                self.messages.append(data['message'])
                if len(self.messages) > KEEP:
                    del self.messages[:-KEEP]
                    self.no_older = False
                    prune_translations(self)
                if self.screen == 'chat':
                    (redraw_chat or self.show_chat)()
        elif kind == 'history' and self.screen in CHAT_SCREENS and not self.topic and data['peer'] == self.open_peer:
            cancel_open_timer(self)
            latest = data['messages'][-KEEP:]
            oldest = latest[0]['id'] if latest else None
            # Earlier pages loaded on the watch stay above the refreshed latest page.
            earlier = [m for m in self.messages if oldest is not None and m['id'] < oldest]
            merged = (earlier + latest)[-KEEP:]
            changed = merged != self.messages or not self.history_loaded or self.chat_error
            if changed and getattr(self, 'translations', None):
                old = {row['id']: row for row in self.messages}
                for key in self.translations.keys() - {str(row['id']) for row in merged}:
                    del self.translations[key]
                for row in merged:
                    before = old.get(row['id'], {})
                    if (not watch_can_translate(row) or before.get('text') != row.get('text')
                            or before.get('edited_at') != row.get('edited_at')):
                        self.translations.pop(str(row['id']), None)
            if len(earlier) + len(latest) > KEEP:
                self.no_older = False
            self.messages, self.history_loaded, self.chat_error = merged, True, ''
            if changed:
                prune_translations(self)
            if changed and self.screen == 'chat':
                (redraw_chat or self.show_chat)(scroll_to_latest=not earlier)
        elif kind == 'history_error' and self.screen in CHAT_SCREENS and not self.topic and data.get('peer') == self.open_peer:
            if not self.messages:
                cancel_open_timer(self)
                self.chat_error = data.get('error') or tr('Could not load this chat.')
                if self.screen == 'chat':
                    (redraw_chat or self.show_chat)()
        elif kind in ('edit', 'delete', 'read') and self.screen in CHAT_SCREENS and data.get('peer') == self.open_peer:
            # 5.1: edited and deleted messages, and read receipts, as on the phone.
            if self.apply_message_change(kind, data) and self.screen == 'chat':
                (redraw_chat or self.show_chat)(scroll_to_latest=False)
        elif (kind == 'header' and self.screen in CHAT_SCREENS and not self.topic
              and data.get('peer') == self.open_peer and type(data.get('can_send')) is bool):
            before = may_write(self)
            self._can_send = data['can_send']
            if before != may_write(self) and self.screen == 'chat' and self.chat_ready:
                (redraw_chat or self.show_chat)(scroll_to_latest=False)
        elif kind == 'outbox' and self.screen in CHAT_SCREENS and data.get('peer') == self.open_peer:
            self._live_outbox = True
            if self.set_outbox(data.get('items') or []) and self.screen == 'chat':
                (redraw_chat or self.show_chat)()
        elif kind == 'draft' and account and isinstance(data, dict) and data.get('peer') == self.open_peer:
            root, record = data.get('thread_root'), data.get('record')
            if (data.get('account', account) != account or type(root) is not int or root <= 0 or
                    not isinstance(record, dict) or not isinstance(record.get('text'), str)):
                return
            draft = getattr(self, '_topic_draft', None)
            if draft and draft.root == root and self.screen in CHAT_SCREENS:
                if draft.receive(record) and self.screen == 'chat':
                    (redraw_chat or self.show_chat)(scroll_to_latest=False)
            elif self.screen == 'topics' and self.core.account == account:
                visible = bool(record.get('has_draft') or record['text'] or complex_draft(record))
                opening = getattr(self, '_opening_topics', None)
                if opening is not None:
                    opening[root] = visible
                if root not in getattr(self, '_topic_widgets', {}):
                    return
                topic, button = self._topic_widgets[root]
                if bool(topic.get('has_draft') or topic.get('draft')) != visible:
                    topic['has_draft'] = visible
                    topic['draft'] = ''
                    label = topic_caption(topic)
                    button.text = label
                    self.wrap_button(button, label, 11)
                    describe(button, spoken(label) or label)
        elif kind == 'forum_topics' and self.screen == 'topics' and self.forum_chat and data.get('peer') == self.open_peer:
            self.open_topics(self.forum_chat)
        elif kind == 'connection' and self.screen == 'chats':
            (redraw_list or self.show_chats)()
        elif kind == 'connection' and self.screen == 'chat':
            self.update_chat_header()
        elif kind == 'notification_route':
            self.open_notification_chat()
        elif kind == 'toast':
            self.toast(data.get('text', ''))

    def apply_message_change(self, kind, data):
        """An edit, a deletion or a read receipt for the open chat. True when what is shown changed."""
        if kind == 'edit':
            message = data.get('message')
            index = next((i for i, item in enumerate(self.messages) if message and item['id'] == message.get('id')), None)
            if index is None or self.messages[index] == message:
                return False
            if (not watch_can_translate(message) or
                    self.message_text(self.messages[index]) != self.message_text(message)):
                self.translations.pop(str(message['id']), None)  # The translation was of the old text.
            self.messages[index] = message
            return True
        if kind == 'delete':
            gone = set(data.get('ids') or ())
            for ident in gone:
                self.translations.pop(str(ident), None)
            kept = [item for item in self.messages if item['id'] not in gone]
            if len(kept) == len(self.messages):
                return False
            self.messages = kept
            return True
        maximum = data.get('max_id') or 0
        changed = False
        for item in self.messages:
            if item.get('out') and not item.get('read') and item['id'] <= maximum:
                item['read'] = changed = True
        # Only the bubbles show ✓✓.
        return changed and bool(self.look.get('bubbles'))

    def set_outbox(self, items):
        """5.1: messages still waiting to go (offline, or uploading) stay visible under the chat."""
        thread = self.topic['id'] if self.topic else None
        pending = [{'key': item.get('key'), 'text': item.get('text') or '', 'error': item.get('error') or '',
                    'files': bool(item.get('files')), 'sender_name': item.get('sender_name') or ''}
                   for item in items if isinstance(item, dict) and item.get('thread_root') == thread]
        if pending == getattr(self, 'outbox', []):
            return False
        self.outbox = pending
        return True

    def route(self, error=''):
        if self.stage == 'ready':
            owner = self.active_account
            token = self._list_request = object()
            snapshot = getattr(self, '_live_list', None)

            def received(rows):
                if self._list_request is token and watch_session(self, owner, 'ready'):
                    self.got_chats(rows if getattr(self, '_live_list', None) is snapshot else self.chats)

            def failed(reason):
                if self._list_request is not token or not watch_session(self, owner, 'ready'):
                    return
                if self.chats:
                    self.got_chats(self.chats)
                elif self.screen in (None, 'note'):
                    self.show_note(reason or tr('Sin conexion'), retry=self.route)

            self.run('chats', done=received, failed=failed)
        elif self.stage == 'phone':
            self.show_phone(error)
        elif self.stage == 'code':
            self.show_secret('login.code', 'code', tr('Codigo de Telegram'), error)
        elif self.stage == 'password':
            self.show_secret('login.password', 'password', tr('Contraseña de verificacion en dos pasos'), error, password=True)
        elif self.stage == 'signup':
            self.page(self.label(tr('New account'), 15, STRONG),
                      self.label('Telegram (Android / iOS)', 11),
                      self.button(tr('Sign in again'), lambda: self.run('login_back')))
        elif self.stage == 'qr':
            self.show_note(tr('Cargando...'))
        elif self.stage == 'error':
            self.show_note(error or tr('Error'), retry=True)
        else:
            self.show_note(tr('Conectando...'))
            if self.stage == 'loading' and self.active_account:
                self.show_kept_chats()

    def show_kept_chats(self):
        """3.6: while Telegram connects, the chats kept on the watch (the offline copy) at once."""
        navigation, owner = self.navigation, self.active_account

        def kept(chats):
            if (navigation == self.navigation and self.stage == 'loading' and chats
                    and self.screen in (None, 'note') and watch_session(self, owner, 'loading')):
                self.chats = chats
                self.show_chats()
        self.run('chats', done=kept)

    def got_chats(self, chats):
        if self.screen == 'chats':
            self.update_chat_list(chats)
        else:
            self.chats = chats
            # 5.1: nor the screens opened from a chat, nor the accent colours (a reconnection used to close them).
            if self.screen not in CHAT_SCREENS + ('topics', 'logos', 'accents', 'news', 'news_source', 'news_settings', 'stories', 'story'):
                self.show_chats()
        pending, self.pending_open = getattr(self, 'pending_open', None), None
        if pending and self.stage == 'ready':
            self.open_list_chat(*pending)
        else:
            self.open_notification_chat()  # Started from a notification: its chat once the list is there.

    def open_notification_chat(self):
        """5.1: a notification tapped on the watch opens its chat, as on the phone (one account at a time
        here: a notification of another account opens the app)."""
        owner = self.active_account
        if not watch_session(self, owner, 'ready') or getattr(self, 'voice', None) is not None:
            return  # A voice message being recorded is not thrown away.
        if getattr(self, '_taking_route', False):
            self._route_again = True
            return
        self._taking_route = True
        self._route_again = False
        visit = getattr(self, 'navigation', None)

        async def take():
            try:
                route = await self.call('take_notification_chat')
            except Exception:
                route = None
            finally:
                self._taking_route = False
                if self._route_again:
                    # Start after this route has changed navigation. Several taps share one retry.
                    self._route_again = False
                    self.loop.call_soon(self.open_notification_chat)
            if (not isinstance(route, dict) or route.get('account') != owner
                    or not watch_session(self, owner, 'ready') or visit != getattr(self, 'navigation', None)
                    or getattr(self, 'voice', None) is not None):
                return
            peer = route.get('peer')
            if self.open_peer == peer and self.screen in CHAT_SCREENS:
                if self.screen != 'chat':
                    self.show_chat()
                return
            chat = next((item for item in self.chats if item['id'] == peer), None) or {'id': peer, 'name': ''}
            self.open_chat(chat)
        self.loop.create_task(take())

    # -- layout helpers --------------------------------------------------------------
    def protect_content(self):
        """Own only the FLAG_SECURE bit this visit raised. The legacy shell has the same activity API."""
        try:
            window = self._impl.native.getWindow()
            secure = 0x2000
            active = self.screen not in ('chats', 'accounts', 'login') and self.open_peer is not None
            protected = active and (any(c.get('protected') and c.get('id') == self.open_peer for c in self.chats)
                                    or any(m.get('protected') for m in getattr(self, 'messages', ())))
            if protected and not (window.getAttributes().flags & secure):
                window.addFlags(secure)
                self._owns_secure = True
            elif not protected and getattr(self, '_owns_secure', False):
                window.clearFlags(secure)
                self._owns_secure = False
        except (AttributeError, RuntimeError, TypeError):
            pass

    def page(self, *children, scroll=True, key=None):
        """Show a new page. key names a page that is drawn again (the chat list of an account, one opened
        chat): drawn again, it reuses its scroll view and keeps its place; left for another screen, its
        place is kept for the way back."""
        if cancel := getattr(self, '_cancel_predraw', None):
            cancel()
        for callback in getattr(self, '_scroll_callbacks', ()):
            callback.cancel()
        self._scroll_callbacks = ()
        self._scroll_request = None
        if not key or key[0] != 'chat':
            self._senders = self._picture_page = None
        self._pending_redraw = None
        self._pending_list = self._list_widgets = None
        self._list_context = None
        self._chat_pictures = {}
        self._chat_header = None
        self.protect_content()
        previous, previous_key = self.main_window.content, getattr(self, '_page_key', None)
        reuse = scroll and key is not None and key == previous_key and isinstance(previous, toga.ScrollContainer)
        if previous_key is not None and not reuse:
            self.remember_position(previous_key, previous)
        box = toga.Box(children=list(children),
                       style=Pack(direction='column', background_color=self.colour(BG), margin=(TOP, SIDE, TOP + 10, SIDE)))
        if reuse:
            previous.content = box
            content = previous
        else:
            content = toga.ScrollContainer(content=box, horizontal=False, style=Pack(background_color=self.colour(BG), flex=1)) if scroll else box
            self.main_window.content = content
        self._page_key, self._page_reused = (key if scroll else None), reuse
        if scroll:
            self.focus_for_rotary(content)
        self.keep_screen_on(self.screen == 'voice')
        return box

    def remember_position(self, key, content):
        try:
            position = content.vertical_position
        except (AttributeError, RuntimeError, ValueError):
            return
        if not hasattr(self, '_positions'):
            self._positions = {}
        self._positions[key[0]] = (key, position)  # One per kind: the list, the chat.

    def saved_position(self, key):
        saved = getattr(self, '_positions', {}).get(key[0])
        return saved[1] if saved and saved[0] == key else None

    def focus_for_rotary(self, content):
        """5.1: the crown or bezel scrolls the page. Android sends rotary input to the focused view, and
        in touch mode nothing has focus: the scroll view takes it (before its buttons and fields)."""
        try:
            native = content._impl.native
            if native.findFocus() is not None:
                return
            native.setFocusableInTouchMode(True)
            native.setDescendantFocusability(0x20000)  # ViewGroup.FOCUS_BEFORE_DESCENDANTS
            native.setDefaultFocusHighlightEnabled(False)
            native.requestFocus()
        except Exception:
            pass  # Not on Android (tests): touch scrolling is unaffected.

    def keep_screen_on(self, on):
        """5.1: the screen stays on while a voice message is recorded (Android stops the microphone of an app
        in the background)."""
        if getattr(self, '_screen_kept_on', False) == on:
            return
        try:
            window = self._impl.native.getWindow()
            if on:
                window.addFlags(0x80)  # WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
            else:
                window.clearFlags(0x80)
            self._screen_kept_on = on
        except Exception:
            pass

    def update_screen_metrics(self):
        """5.1: the watch's width and the system text size, for wrapping. True when they changed."""
        try:
            resources = self._impl.native.getResources()
            metrics = resources.getDisplayMetrics()
            width = metrics.widthPixels / (metrics.densityDpi / 160)  # Toga's CSS pixels
            scale = float(resources.getConfiguration().fontScale) or 1.0
        except Exception:
            return False
        changed = abs(SCREEN['width'] - width) >= 1 or abs(SCREEN['font_scale'] - scale) >= 0.01
        SCREEN.update(width=width, font_scale=scale)
        return changed

    def text_style(self, size=11, color=FG, bold=False, **extra):
        look = self.look
        return Pack(color=self.colour(color), background_color=self.colour(BG),
                    font_family=TYPEFACES.get(look.get('font'), MONO),
                    font_size=round(size * look.get('scale', 1)),
                    font_weight='bold' if bold or look.get('bold') else 'normal',
                    font_style='italic' if look.get('italic') else 'normal', **extra)

    def system_family(self, widget, bold=False):
        """Apply a Wear OS family Toga cannot name (condensed, casual...)."""
        alias = ANDROID_FAMILIES.get(self.look.get('font'))
        if not alias:
            return widget
        try:
            from android.graphics import Typeface
            style = (Typeface.BOLD if bold or self.look.get('bold') else 0) | (Typeface.ITALIC if self.look.get('italic') else 0)
            widget._impl.native.setTypeface(Typeface.create(alias, style))
        except Exception:
            pass  # The generic family from text_style stays.
        return widget

    def label(self, text, size=11, color=FG, bold=False, *, inset_dp=0, **extra):
        style = self.text_style(size, color, bold, margin_bottom=4, **extra)
        width = int(SCREEN['width']) - 2 * SIDE - inset_dp
        if width >= 32:
            # Toga measures with UNSPECIFIED. Give Android the actual column width before
            # measuring, so it can wrap text in the chosen typeface without splitting emoji.
            label = self.system_family(toga.Label(str(text), style=style), bold)
            try:
                view = label._impl.native
                view.setMaxWidth(int(width * view.getResources().getDisplayMetrics().density))
                label.refresh()
                return label
            except (AttributeError, RuntimeError, TypeError, ValueError):
                label.text = round_wrap(text, size * self.look.get('scale', 1))
                return label
        return self.system_family(toga.Label(round_wrap(text, size * self.look.get('scale', 1)), style=style), bold)

    def button(self, text, action, color=FG, size=11):
        widget = toga.Button(text, on_press=lambda widget: action(),
                             style=self.text_style(size, color, margin_bottom=5))
        widget.style.background_color = self.colour(PANEL)
        try:
            widget._impl.native.setAllCaps(False)  # Material buttons are upper case by default.
        except Exception:
            pass
        self.wrap_button(widget, text, size)
        words = spoken(text)
        if words:
            describe(widget, words)
        return self.system_family(widget)

    def wrap_button(self, widget, text, size):
        # Use the same round-screen width for a new button and a changed unread count.
        caption = round_wrap(text, size * self.look.get('scale', 1), BUTTON_INSET)
        if caption != text or '\n' in text:
            try:
                # toga.Button drops everything after a line break, and Wear OS's button style
                # shows one line: set the wrapped caption natively and let Toga measure it again.
                # Give badges room on the smallest round screens at larger font sizes.
                lines = max(4, caption.count('\n') + 1)
                if getattr(self, 'screen', None) == 'chats':
                    # Keep the complete heading with or without a two-line excerpt.
                    first = round_wrap(text.split('\n', 1)[0], size * self.look.get('scale', 1), BUTTON_INSET)
                    lines = first.count('\n') + (3 if '\n' in text else 1)
                widget._impl.native.setMaxLines(lines)
                widget._impl.native.setText(caption)
                widget.refresh()
            except Exception:
                pass

    def text_input(self, *, password=False, size=12, margin_bottom=6, **kwargs):
        from android.content.res import ColorStateList
        from android.graphics import Color

        control = toga.PasswordInput if password else toga.TextInput
        widget = control(style=self.text_style(size, margin_bottom=margin_bottom), **kwargs)
        # Android themes hint text and the underline independently of typed text.
        tint = Color.parseColor(self.colour(MUTED))
        widget._impl.native.setHintTextColor(tint)
        widget._impl.native.setBackgroundTintList(ColorStateList.valueOf(tint))
        return self.system_family(widget)

    def toast(self, text):
        if not text:
            return
        try:
            from android.widget import Toast
            Toast.makeText(self._impl.native, str(text), Toast.LENGTH_SHORT).show()
        except Exception:
            print('watch:', text)

    # -- screens -----------------------------------------------------------------------
    def logo_row(self):
        from tg_ascii.logos import png_bytes
        look = self.look.get('brand_logo') or self.core.appearance()['brand_logo']
        logo = toga.Image(png_bytes(look['variant'], look['theme'], 128, color=look['color']))
        view = decorative(toga.ImageView(logo, style=Pack(width=64, height=64)))
        return toga.Box(children=[view], style=Pack(direction='row', justify_content='center'))

    def show_note(self, text, retry=False):
        self.screen = 'note'
        children = [self.logo_row(), self.label(self.display_name, 13, STRONG, True, text_align='center'), self.label(text, 11, MUTED, text_align='center')]
        if retry:
            children.append(self.button(tr('Reintentar'), retry if callable(retry) else lambda: self.run('retry')))
            children.append(self.button(tr('App logos'), self.show_logos))
        self.page(*children)

    def show_phone(self, error=''):
        self.screen = 'login'
        phone = self.text_input(placeholder='+34…',
                                on_confirm=lambda widget: self.run('login.phone', phone=(widget.value or '').strip()))
        children = [self.logo_row(), self.label(self.display_name, 13, STRONG, True, text_align='center'),
                    self.button(tr('Entrar con codigo QR'), self.start_qr),
                    self.label(tr('Numero de telefono'), 10, MUTED), phone,
                    self.button(tr('Continuar'), lambda: self.run('login.phone', phone=phone.value.strip())),
                    self.button(tr('App logos'), self.show_logos),
                    self.button(tr('Accent color'), self.show_accents)]
        if error:
            children.insert(1, self.label(error, 10, DANGER))
        self.page(*children)

    def show_secret(self, method, field, title, error='', password=False):
        self.screen = 'login'
        widget = self.text_input(password=password,
                                 on_confirm=lambda field_widget: self.run(method, **{field: (field_widget.value or '').strip()}))
        children = [self.label(title, 11, STRONG, True), widget,
                    self.button(tr('Continuar'), lambda: self.run(method, **{field: widget.value.strip()}))]
        if error:
            children.insert(1, self.label(error, 10, DANGER))
        self.page(*children)

    def start_qr(self):
        # The page keeps the 'qr' stage itself; so does the watch.
        self.stage = 'qr'
        self.show_note(tr('Cargando...'))
        self.run('login.qr')

    def show_qr(self, url):
        import qrcode
        self.screen = 'login'
        picture = qrcode.make(url, border=2, box_size=6).convert('RGB')
        data = io.BytesIO()
        picture.save(data, format='PNG')
        # 5.1: the whole code fits small watches (192 dp leave 128 dp inside the margins), or it cannot be scanned.
        side = min(150, int(SCREEN['width']) - SIDE * 2) if SCREEN['width'] > SIDE * 2 + 60 else 150
        image = toga.ImageView(toga.Image(data.getvalue()), style=Pack(width=side, height=side, margin_bottom=6))
        describe(image, tr('Sign-in QR code'))
        def cancel():
            self.stage = 'phone'
            self.run('login.qr_cancel', done=lambda _: self.route())
        self.page(image, self.label(tr('Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo.'), 9, MUTED),
                  self.button(tr('Volver'), cancel))

    def close_logos(self):
        if self.stage == 'ready':
            self.show_chats()
        else:
            self.route()

    def chat_list_context(self):
        from tg_ascii.i18n import get_language
        start = list_start(self)
        presentation = (self.active_account, self.display_name, get_language(), self.colour(STRONG),
                        watch_stories_title(self), start, start + LIST_SIZE < len(self.chats))
        offline = self.core.connection in ('offline', 'reconnecting') or self.stage != 'ready'
        return presentation, offline

    def update_chat_list(self, chats, redraw=None):
        previous, self.chats = self.chats, chats
        if self.screen != 'chats':
            return
        if redraw:
            redraw()
        elif (self._list_context != self.chat_list_context()
              or chat_rows(previous, list_start(self)) != chat_rows(chats, list_start(self))):
            self.show_chats()

    def refresh_chat_list(self, page):
        if (self.screen != 'chats' or self.core.locked or page != (self.navigation, self.active_account)
                or not self._list_widgets):
            return
        if getattr(self, '_hidden', False):
            self._pending_list = page
            return
        # Keep the ScrollContainer and its native scroll position when the same chats are shown.
        context = self.chat_list_context()
        title, buttons, previous = self._list_widgets
        rows = chat_rows(self.chats, list_start(self))
        if context == self._list_context and rows == previous:
            return
        presentation, offline = context
        if (not rows or presentation != self._list_context[0]
                or [row[0] for row in rows] != [row[0] for row in previous]):
            self.show_chats()
            return
        if self._list_context[1] != offline:
            title.text = round_wrap(self.display_name + ('  ○' if offline else ''), 13 * self.look.get('scale', 1))
            describe(title, spoken(self.display_name + ('  ○' if offline else '')) or self.display_name)
        for button, old, row in zip(buttons, previous, rows):
            if old != row:
                _, text, unread = row
                button.text = text
                self.wrap_button(button, text, 11)
                describe(button, spoken(text) or text)
                if old[2] != unread:
                    button.style.color = self.colour(STRONG if unread else FG)
        self._list_widgets = title, buttons, rows
        self._list_context = context

    def open_list_chat(self, account, ident):
        if self.screen != 'chats' or not same_owner(self, account):
            return
        if self.stage != 'ready':
            # Still connecting: the chat opens as soon as the account is ready.
            self.pending_open = (account, ident)
            self.toast(tr('Conectando...'))
            return
        chat = next((item for item in self.chats if item['id'] == ident), None)
        if chat is not None:
            self.open_chat(chat)

    def show_chats(self):
        self.screen = 'chats'
        context = self.chat_list_context()
        offline = context[1]
        heading = self.label(self.display_name + ('  ○' if offline else ''), 13, STRONG, True, text_align='center')
        if getattr(self, 'look', {}).get('gradients') and not (self.core.prefs and self.core.prefs.values.get('accent_color')):
            watch_gradient(heading, self.look['gradients'].get('accent'))
        if offline:
            describe(heading, spoken(self.display_name + '  ○'))
        children = [self.logo_row(), heading,
                    self.button(tr('Noticias'), self.open_news),
                    self.button(watch_stories_title(self), self.open_stories),
                    self.button(tr('App logos'), self.show_logos),
                    self.button(tr('Accent color'), self.show_accents)]
        if not self.chats:
            children.append(self.label(tr('Cargando...') if not offline else tr('Sin conexion'), 10, MUTED, text_align='center'))
        owner = self.active_account
        start = self._list_start = list_start(self)
        rows = chat_rows(self.chats, start)
        buttons = [self.button(title, lambda ident=ident: self.open_list_chat(owner, ident),
                               color=STRONG if unread else FG) for ident, title, unread in rows]

        def move(delta):
            if self.screen == 'chats' and self._list_start == start and same_owner(self, owner):
                self._list_start = max(0, start + delta)
                self.show_chats()

        if start:
            children.append(self.button(tr('Previous'), lambda: move(-LIST_SIZE)))
        children.extend(buttons)
        if start + LIST_SIZE < len(self.chats):
            children.append(self.button(tr('Next'), lambda: move(LIST_SIZE)))
        key = ('chats', owner, start) if start else ('chats', owner)
        self.page(*children, key=key)
        self._list_widgets = heading, buttons, rows
        self._list_context = context
        # 5.1: back from a chat (or News, Stories...), the list is where it was left.
        position = None if self._page_reused else self.saved_position(key)
        if position:
            restore_chat_scroll(self, position, screen='chats')

    def news_control(self, widget, text, lines=None):
        # Android's intrinsic width for a long caption may be wider than a round screen.
        width = max(60, self.main_window.size.width - SIDE * 2)
        widget.style.width = width
        native = widget._impl.native
        native.setSingleLine(False)
        native.setHorizontallyScrolling(False)
        if lines:
            from android.text import TextUtils
            native.setMaxLines(lines)
            native.setEllipsize(TextUtils.TruncateAt.END)
        native.setText(text)
        from android.view import View
        from math import ceil
        density = native.getResources().getDisplayMetrics().density
        spec = View.MeasureSpec
        native.measure(spec.makeMeasureSpec(round(width * density), spec.EXACTLY),
                       spec.makeMeasureSpec(0, spec.UNSPECIFIED))
        widget.style.height = ceil(native.getMeasuredHeight() / density)
        widget.refresh()
        return widget

    def news_button(self, text, action):
        return self.news_control(self.button(text, action), text, lines=3)

    def news_label(self, text, *args):
        return self.news_control(self.label(text, *args), text)

    def open_news(self, section='added'):
        import uuid
        self.navigation += 1
        self.news_visit = uuid.uuid4().hex
        self.news_section, self.news_page_data, self.news_step = section, {}, 0
        self.load_news(0)

    def refresh_news(self):
        # A new visit from the newest posts; the previous visit's memory is released.
        self.run('watch', request={'op': 'news_close', 'visit': self.news_visit, 'account': self.active_account})
        self.open_news(self.news_section)

    def close_news(self):
        self.navigation += 1
        self.run('watch', request={'op': 'news_close', 'visit': self.news_visit, 'account': self.active_account})
        self.news_page_data = {}
        self.show_chats()

    def load_news(self, step, row=None):
        self.navigation += 1
        navigation = self.navigation
        self.screen = 'news_source' if row else 'news'
        back = self.draw_news if row else self.close_news
        self.page(self.news_button('< ' + tr('Noticias'), back), self.news_label(tr('Cargando...')))
        body = {'visit': self.news_visit, 'section': self.news_section, 'account': self.active_account,
                'op': 'news_source' if row else 'news', 'step': step}
        if row:
            body.update(peer=row['peer'], id=row['id'], thumbnail=self.look.get('photo_previews') is not False)
        async def load():
            try:
                data = await self.call('watch', request=body)
                if data.get('error'):
                    raise ValueError(data['error'])
            except Exception:
                if self.navigation == navigation and same_owner(self, body['account']):
                    self.page(self.news_button('< ' + tr('Noticias'), back), self.news_label(tr('Sin conexion')),
                              self.news_button(tr('Reintentar'), lambda: self.load_news(step, row)))
                return
            if self.navigation != navigation or not same_owner(self, body['account']):
                return
            if row:
                widgets = [self.news_button('< ' + tr('Noticias'), self.draw_news), self.news_label(row['channel'], 12, STRONG)]
                if data.get('status') == 'ok':
                    widgets.append(self.news_label(data.get('text') or data.get('media') or tr('Mensaje')))
                    if data.get('image'):
                        import base64
                        try:
                            image = toga.Image(base64.b64decode(data['image'], validate=True))
                            widgets.append(describe(toga.ImageView(image=image, style=Pack(height=88)), tr('Foto')))
                        except (ValueError, TypeError, OSError):
                            widgets.append(self.news_label(tr('Media unavailable.')))
                    widgets.append(self.news_button(tr('Abrir canal'), lambda: self.open_chat(
                        {'name': row['channel'], 'id': row['peer'], 'kind': 'channel'})))
                else:
                    widgets.append(self.news_label(tr('No disponible')))
                self.page(*widgets)
                return
            self.news_step, self.news_page_data = step, data
            self.draw_news()
        self.loop.create_task(load())

    def draw_news(self):
        self.navigation += 1
        self.screen = 'news'
        data = self.news_page_data
        widgets = [self.news_button('⚙ ' + tr('Ajustes'), self.news_preferences),
                   self.news_button('↻ ' + tr('Actualizar'), self.refresh_news)]
        ad = data.get('ad')
        if ad:
            attribution = 'Recomendado' if ad.get('recommended') else 'Patrocinado'
            label = self.news_label(tr(attribution) + ' · ' + ad['title'], 13, STRONG, True)
            widgets.extend([label, self.news_label(ad['text'])])
            widgets.extend(self.news_label(value, 10, MUTED) for value in (ad.get('info'), ad.get('additional_info')) if value)
            widgets.append(self.news_button(ad['button'] or tr('Open'), lambda: self.watch_ad(ad, True)))
        else:
            widgets.extend([self.news_label(tr('Añadidos' if self.news_section == 'added' else 'Para ti'), 13, STRONG, True),
                            self.news_button(tr('Para ti' if self.news_section == 'added' else 'Añadidos'),
                                        lambda: self.open_news('for_you' if self.news_section == 'added' else 'added'))])
            for row in data.get('rows', []):
                title = row['channel'] + '\n' + (row['text'] or row['media'] or tr('Mensaje'))
                widgets.append(self.news_button(title[:85], lambda row=row: self.load_news(self.news_step, row)))
            if not data.get('rows'):
                state = data.get('status')
                message = 'Noticias requiere Telegram Premium.' if state == 'premium_required' else (
                    'Sin resultados.' if state == 'ok' else 'Noticias no está disponible en esta cuenta.')
                widgets.append(self.news_label(tr(message), 11, MUTED))
        if data.get('more'):
            widgets.append(self.news_button(tr('Más'), lambda: self.load_news(self.news_step + 1)))
        widgets.append(self.news_button('< ' + tr('Chats'), self.close_news))
        self.page(*widgets)
        if ad:
            self.loop.create_task(self.watch_ad_if_visible(label, ad, self.navigation))

    def news_preferences(self):
        self.navigation += 1
        self.screen = 'news_settings'
        visit, owner = self.navigation, self.active_account
        back = self.news_button('< ' + tr('Noticias'), self.refresh_news)

        def display(data):
            if self.navigation != visit or owner != self.active_account or self.screen != 'news_settings':
                return
            widgets = [back]
            def change(key, value):
                if visit == self.navigation and owner == self.active_account:
                    self.page(back, self.news_label(tr('Cargando...')))
                    self.run('news_update', account=owner, changes={key: value},
                             done=lambda result: display({**data, **result}), failed=error)
            archived = data.get('include_archived', True)
            widgets.append(self.news_button(('✓ ' if archived else '') + tr('Include archived channels'),
                                             lambda: change('include_archived', not archived)))
            selected = set(data.get('selected') or [])
            for category in data.get('categories') or []:
                ident = category.get('id')
                if isinstance(ident, int):
                    widgets.append(self.news_button(('✓ ' if ident in selected else '') + category['title'],
                        lambda current=ident: change('selected', sorted(selected ^ {current}))))
            self.page(*widgets)

        def error(text):
            if self.navigation == visit and owner == self.active_account:
                self.page(back, self.news_label(text), self.news_button(tr('Reintentar'), self.news_preferences))
        self.page(back, self.news_label(tr('Cargando...')))
        self.run('news_settings', account=owner, details=True, done=display, failed=error)

    async def watch_ad_if_visible(self, label, ad, navigation):
        # Wait for the newly mounted native label to be laid out before recording its impression.
        await asyncio.sleep(.15)
        if navigation != self.navigation or self.screen != 'news':
            return
        from android.graphics import Rect
        rect, native = Rect(), label._impl.native
        if native.hasWindowFocus() and native.isShown() and native.getGlobalVisibleRect(rect) and rect.height() >= max(1, native.getHeight() // 2):
            self.watch_ad(ad, False)

    def watch_ad(self, ad, clicked):
        navigation = self.navigation
        def finish(result):
            if navigation != self.navigation or not clicked or not result.get('url'):
                return
            from android.content import Intent
            from android.net import Uri
            try:
                self._impl.native.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(result['url'])))
            except Exception:
                self.toast(tr('No disponible'))
        self.run('watch', done=finish, request={'op': 'news_ad', 'visit': self.news_visit,
                 'account': self.active_account, 'id': ad['id'], 'clicked': clicked})

    # -- stories (3.5, build 11) ------------------------------------------------------
    def open_stories(self):
        """Active stories through the phone, grouped by account with what is new first."""
        self.navigation += 1
        navigation, owner = self.navigation, self.active_account
        self.screen = 'stories'

        def current():
            return (self.screen == 'stories' and self.navigation == navigation
                    and watch_session(self, owner, 'ready'))

        self.page(self.button('< ' + tr('Chats'), self.show_chats, color=STRONG),
                  self.label(tr('Cargando...'), 10, MUTED, text_align='center'))

        def current():
            return self.navigation == navigation and self.screen == 'stories' and same_owner(self, owner)

        async def load():
            if not current():
                return
            try:
                answer = await self.call('watch', request={'op': 'stories', 'account': owner})
                if (not isinstance(answer, dict) or 'groups' not in answer
                        or answer.get('account', owner) != owner):
                    raise ValueError((answer or {}).get('error') if isinstance(answer, dict) else tr('Sin conexion'))
                groups = answer['groups']
            except Exception as exc:
                from tg_ascii.auth import error_message
                if current():
                    self.page(self.button('< ' + tr('Chats'), self.show_chats, color=STRONG),
                              self.label(error_message(exc), 10, MUTED, text_align='center'),
                              self.button(tr('Reintentar'), self.open_stories))
                return
            if not current() or answer.get('account', owner) != owner:
                return
            self.story_groups = groups
            self._stories_owner, self._stories_time = owner, time.monotonic()
            self.draw_stories()
        self.loop.create_task(load())

    @staticmethod
    def fresh_stories(group):
        return [s for s in group['stories'] if not group['own'] and s['id'] > group['read_max']]

    def draw_stories(self):
        self.navigation += 1
        self.screen = 'stories'
        widgets = [self.button('< ' + tr('Chats'), self.show_chats, color=STRONG),
                   self.button('↻ ' + tr('Actualizar'), self.open_stories)]
        for index, group in enumerate(getattr(self, 'story_groups', [])):
            fresh = len(self.fresh_stories(group))
            count = len(group['stories'])
            detail = tr('{count} new').format(count=fresh) if fresh else (
                tr('1 story') if count == 1 else tr('{count} stories').format(count=count))
            name = tr('Your stories') if group['own'] else group['name']
            widgets.append(self.button(('● ' if fresh else '') + name[:24] + '\n' + detail,
                                       lambda index=index: self.open_story(index), color=STRONG if fresh else FG))
        if not getattr(self, 'story_groups', None):
            widgets.append(self.label(tr('No active stories.'), 10, MUTED, text_align='center'))
        self.page(*widgets)

    def open_story(self, group_index, story_index=None):
        groups = getattr(self, 'story_groups', [])
        if not 0 <= group_index < len(groups):
            self.draw_stories()
            return
        group = groups[group_index]
        if story_index is None:
            fresh = self.fresh_stories(group)
            story_index = group['stories'].index(fresh[0]) if fresh else 0
        if not 0 <= story_index < len(group['stories']):
            # Past the last story of this account: the next account, or back to the list.
            if story_index >= len(group['stories']) and group_index + 1 < len(groups):
                self.open_story(group_index + 1)
            else:
                self.draw_stories()
            return
        story = group['stories'][story_index]
        self.navigation += 1
        navigation, owner = self.navigation, self.active_account
        self.screen = 'story'

        def current():
            return self.navigation == navigation and self.screen == 'story' and same_owner(self, owner)

        name = tr('Your stories') if group['own'] else group['name']
        widgets = [self.button('< ' + tr('Stories'), self.draw_stories, color=STRONG),
                   self.label('%s · %d/%d' % (name[:22], story_index + 1, len(group['stories'])), 11, STRONG, True,
                              text_align='center')]
        picture = describe(toga.ImageView(style=Pack(height=120, margin_bottom=4)), tr('Story'))
        widgets.append(picture)
        caption = self.label(story['caption'] or (tr('Video') if story['kind'] == 'video' else ''), 10, FG)
        widgets.append(caption)
        reaction_row = toga.Box(style=Pack(direction='column'))
        widgets.append(reaction_row)

        def refresh_reaction():
            reaction_row.clear()
            if story['reaction']:
                reaction_row.add(self.label(tr('You reacted {emoji}').format(emoji=story['reaction']), 10, MUTED))
                if not group['own']:
                    reaction_row.add(self.button(tr('Remove reaction'), lambda: react(None)))

        def react(emoji):
            if current():
                self.react_story(group, story, emoji, navigation, refresh_reaction)

        refresh_reaction()
        if group['own'] and story.get('views') is not None:
            widgets.append(self.label(tr('{count} views').format(count=story['views']), 10, MUTED))
        if not group['own']:
            widgets.extend(quick_rows(self, ('❤️', '👍', '🔥', '😂'), react))
            if group['kind'] == 'user':
                field = self.text_input(placeholder=tr('Reply privately…'), size=11, margin_bottom=5)

                sending = False

                def reply(_widget=None):
                    nonlocal sending
                    original = field.value or ''
                    text = original.strip()
                    if not text or sending or not current():
                        return
                    if len(text) > 4096:
                        self.toast(tr('Texto demasiado largo. Limite: ') + '4096')
                        return
                    sending = True

                    def failed(reason):
                        nonlocal sending
                        sending = False
                        if current():
                            self.toast(reason)

                    def sent(result):
                        nonlocal sending
                        sending = False
                        if not current():
                            return
                        if not isinstance(result, dict) or not result.get('ok'):
                            reason = result.get('error') if isinstance(result, dict) else None
                            failed(reason or tr('Sin conexion'))
                            return
                        if field.value == original:
                            field.value = ''
                        self.toast(tr('Reply sent.'))
                    self.run('watch', done=sent, failed=failed, request={'op': 'story_reply', 'peer': group['peer'],
                                                                      'id': story['id'], 'text': text, 'account': owner})
                field.on_confirm = reply
                widgets.extend([field, self.button(tr('Enviar'), reply)])
        if story_index > 0:
            widgets.append(self.button(tr('Previous'), lambda: self.open_story(group_index, story_index - 1)))
        widgets.append(self.button(tr('Next'), lambda: self.open_story(group_index, story_index + 1)))
        self.page(*widgets)
        if not group['own'] and story['id'] > group['read_max']:
            group['read_max'] = story['id']
            group['unread'] = bool(self.fresh_stories(group))
            self.run('watch', request={'op': 'story_seen', 'peer': group['peer'], 'id': story['id'], 'account': owner})

        async def preview():
            if not current():
                return
            try:
                data = await self.call('watch', request={'op': 'story_preview', 'peer': group['peer'], 'id': story['id'],
                                                          'account': owner})
            except Exception:
                data = {}
            if not current():
                return
            if isinstance(data, dict) and data.get('image'):
                import base64
                try:
                    picture.image = toga.Image(base64.b64decode(data['image'], validate=True))
                    return
                except (ValueError, TypeError, OSError):
                    pass
            caption.text = caption.text or tr('Media unavailable.')
        self.loop.create_task(preview())

    def react_story(self, group, story, emoji, navigation, refresh_reaction):
        if (self.navigation != navigation or self.screen != 'story' or not same_owner(self, self.active_account)
                or getattr(self, '_stories_owner', None) != self.active_account):
            return
        def done(result):
            if not isinstance(result, dict) or result.get('error'):
                self.toast((result or {}).get('error') if isinstance(result, dict) else tr('No disponible'))
                return
            story['reaction'] = result.get('reaction')
            self.toast(tr('Reaction sent.') if emoji else tr('Reaction removed.'))
            if navigation == self.navigation and self.screen == 'story':
                refresh_reaction()  # Keep the draft, scroll and already downloaded preview.
        self.run('watch', done=done, request={'op': 'story_react', 'peer': group['peer'], 'id': story['id'],
                                              'emoji': emoji, 'account': self.active_account})

    def show_accents(self):
        # 5.1: its own screen, with a way back; signed out, it returns to the sign-in screen, not the chats.
        self.screen = 'accents'
        choices = [('Default', ''), ('Blue', '#58aaff'), ('Orange', '#ffb347'), ('Pink', '#ff9ad5'), ('Red', '#ff7777')]
        self.page(self.button('< ' + tr('Volver'), self.close_logos),
                  self.label(tr('Accent color'), 13, STRONG),
                  *[self.button(tr(label), lambda value=value: self.run('settings', values={'accent_color': value},
                              done=lambda _: self.close_accents())) for label, value in choices])

    def close_accents(self):
        if self.screen == 'accents':
            self.close_logos()

    def show_logos(self, appearance=None):
        from tg_ascii.logos import LOGO_PALETTES, VARIANTS, png_bytes
        self.screen = 'logos'
        appearance = appearance or self.core.appearance()
        selected = self.look.get('brand_logo') or appearance['brand_logo']
        variants = {label: key for key, label in VARIANTS.items()}
        color_labels = {'default': tr('Default'), 'light': tr('Light'), 'orange': tr('Orange'),
                        'blue': tr('Blue'), 'red': tr('Red'), 'pink': tr('Pink'), 'monochrome': tr('Monochrome')}
        colors = {label: key for key, label in color_labels.items() if key in LOGO_PALETTES}
        themes = {tr('Dark'): 'dark', tr('Light'): 'light'}
        variant = toga.Selection(items=list(variants), value=VARIANTS[selected['variant']])
        color = toga.Selection(items=list(colors), value=color_labels[selected['color']])
        theme = toga.Selection(items=list(themes), value=next(label for label, key in themes.items() if key == selected['theme']))
        preview = toga.ImageView(style=Pack(width=76, height=76))
        preview_row = toga.Box(children=[preview], style=Pack(direction='row', justify_content='center'))

        def chosen():
            return {'variant': variants[variant.value], 'color': colors[color.value], 'theme': themes[theme.value]}

        def draw(_widget=None):
            current = chosen()
            preview.image = toga.Image(png_bytes(current['variant'], current['theme'], 128, color=current['color']))

        for control in (variant, color, theme):
            control.on_change = draw
        draw()
        def refresh(value):
            self.effective_icon = value['icon']
            if self.screen == 'logos':
                self.show_logos(value)

        controls = [self.button('< ' + tr('Volver'), self.close_logos)]
        if self.wear_link_available:
            controls.append(toga.Switch(tr('Use phone appearance'), value=self.use_phone_style,
                                        on_change=self.change_wear_link, style=self.text_style()))
        if self.wear_link_available and self.use_phone_style:
            controls.append(preview_row)
            if self.phone_look is None:
                controls.append(self.label(tr('Waiting for phone appearance…'), 10, MUTED))
        else:
            controls.extend([
                variant, color, theme, preview_row,
                self.button(tr('Apply'), lambda: self.run('appearance', done=refresh, values={'brand_logo': chosen(), 'apply_native_logo': True})),
            ])
        self.page(*controls)

    def open_linked(self, chat):
        navigation = self.navigation
        def opened(link):
            if navigation != self.navigation:
                return
            if link:
                self.open_chat({'id': link['peer'], 'name': link['title'], 'kind': link['kind'], 'forum': link['forum']})
            else:
                self.toast(tr('Sin resultados.'))
        self.run('linked_discussion', done=opened, peer=chat['id'], account=self.active_account)

    def open_topics(self, chat, cursor=None, *, show_view=True):
        leave_topic(self)
        self._topic_widgets = {}
        pending = self._opening_topics = {}
        if cursor is None:
            self.topic_rows = []
        self.navigation += 1
        navigation = self.navigation
        self.open_peer, self.forum_chat, self.topic = chat['id'], chat, None
        self.open_name, self.open_kind = chat['name'], chat.get('kind')
        self._compact = None
        self.screen = 'topics'
        owner = self.active_account

        def current():
            return (self.navigation == navigation and self.screen == 'topics' and self.open_peer == chat['id']
                    and owner is not None and owner == self.active_account == self.core.account and not self.core.locked)

        def draw(next_cursor=None, error=None):
            self._opening_topics = None
            children = [self.button('< ' + chat['name'][:22], lambda: current() and self.close_chat(), color=STRONG)]
            if chat.get('forum') and self.open_kind == 'group':
                def panel(page):
                    if current():
                        self._compact = CompactTelegram(self, chat, None)
                        self._compact.choose({'page': page})
                children.append(self.button(tr('Forum view'), lambda: panel('forum_view')))
                children.append(self.button(tr('Messages'), lambda: panel('forum_timeline')))
            if chat.get('has_link'):
                children.append(self.button(tr('Linked discussion / channel'), lambda: current() and self.open_linked(chat)))
            for topic in self.topic_rows:
                if topic['id'] in pending:
                    topic.update(has_draft=pending[topic['id']], draft='')
                button = self.button(topic_caption(topic), lambda item=topic: current() and self.open_chat(chat, item))
                self._topic_widgets[topic['id']] = (topic, button)
                children.append(button)
            if error:
                children += [self.label(error, 10, MUTED),
                             self.button(tr('Reintentar'), lambda: current() and self.open_topics(chat, cursor))]
            elif next_cursor:
                children.append(self.button(tr('More topics'), lambda: current() and self.open_topics(chat, next_cursor)))
            elif not self.topic_rows:
                children.append(self.label(tr('Sin resultados.'), 10, MUTED))
            self.page(*children)

        async def load():
            from tg_ascii.auth import error_message
            if not current():
                return
            try:
                page = await self.call('forum_topics', peer=chat['id'], account=owner, cursor=cursor, open_view=True)
            except Exception as exc:
                if current():
                    draw(error=error_message(exc))
                return
            if current():
                known = {t['id'] for t in self.topic_rows}
                self.topic_rows.extend(t for t in page['topics'] if t['id'] not in known)
                draw(page['next_cursor'])
                if (cursor is None and show_view and chat.get('forum_as_messages') and chat.get('forum')
                        and self.open_kind == 'group' and current() and not getattr(self, '_hidden', False)):
                    self._compact = CompactTelegram(self, chat, None)
                    self._compact.choose({'page': 'forum_timeline'})

        self.page(self.button('< ' + chat['name'][:22], lambda: current() and self.close_chat(), color=STRONG),
                  self.label(tr('Cargando...')))
        self.loop.create_task(load())

    def open_chat(self, chat, topic=None):
        leave_topic(self)
        self._topic_widgets = {}
        if self.screen in ('news', 'news_source', 'news_settings'):
            self.run('watch', request={'op': 'news_close', 'visit': self.news_visit, 'account': self.active_account})
            self.news_page_data = {}
        if chat.get('forum') and topic is None:
            self.open_topics(chat)
            return
        self.navigation += 1
        navigation = self.navigation
        self.forum_chat, self.topic = (chat if topic else None), topic
        owner = self.active_account
        self.open_peer, self.open_name, self.messages = chat['id'], topic['title'] if topic else chat['name'], []
        self.open_kind = chat.get('kind')
        self._polls = PendingPollVotes(self, topic or chat) if self.open_kind != 'secret' else None
        self._compact = CompactTelegram(self, chat, topic) if self.open_kind != 'secret' else None
        self._intro, self._intro_image, self._intro_requested, self._intro_busy = None, None, False, False
        self.chat_draft, self.translations, self.outbox = '', {}, []
        self._topic_draft = TopicDraft(self) if topic else None
        self._can_send, self._live_outbox = None, False
        self.chat_ready = self.translating = False
        self.history_loaded, self.chat_error, self.loading_older, self.no_older = False, '', False, False
        self.show_chat()

        def current():
            return (self.navigation == navigation and self.open_peer == chat['id'] and owner is not None
                    and owner == self.active_account == self.core.account and not self.core.locked)

        def redraw(latest):
            if self.screen == 'chat':
                if getattr(self, '_hidden', False):
                    self._pending_redraw = (navigation, latest)
                else:
                    self.show_chat(scroll_to_latest=latest)

        def give_up():
            # No answer from Telegram in time (offline, or the read failed before this screen listened).
            if current() and not self.history_loaded and not self.messages and not self.chat_error:
                self.chat_error = tr('Could not load this chat.')
                redraw(False)
        self._open_timer = watch_timer(self.loop, 30, give_up)

        def opened(data):
            if not current():
                return
            if data.get('forum'):
                self.open_topics(data.get('chat') or chat)
                return
            self.chat_ready = True
            if not topic and self._can_send is None:
                self._can_send = data.get('can_send')
            if data.get('chat') and data['chat'].get('kind'):
                self.open_kind = data['chat']['kind']
            if not topic and data.get('chat') and data['chat'].get('name'):
                self.open_name = data['chat']['name']  # Opened from a notification: the name it has now.
            if data.get('topic'):
                self.topic = data['topic']
            if self._polls:
                self._polls.update(self.topic or data.get('chat') or {})
            if self._compact:
                self._compact.update(self.topic or data.get('chat') or {})
            # A history or live message may already have arrived while opening. The cache
            # must never replace a fresh page or an incoming message with an empty list.
            if not self.history_loaded:
                by_id = {m['id']: m for m in data.get('messages') or []}
                by_id.update((m['id'], m) for m in self.messages)
                self.messages = [by_id[mid] for mid in sorted(by_id)[-KEEP:]]
            if not self._live_outbox and isinstance(data.get('outbox'), dict):
                self.set_outbox(data['outbox'].get('items') or [])
            elif not self._live_outbox and topic and isinstance(data.get('outbox'), list):
                self.set_outbox(data['outbox'])
            if topic:
                if self._topic_draft:
                    self._topic_draft.receive(data.get('draft'), initial=True)
                self.history_loaded = True
            if self.messages or self.history_loaded:
                cancel_open_timer(self)
            redraw(True)

        def failed(error):
            # 5.1: say why at once and offer to try again, instead of «Loading...» for 30 seconds.
            if not current():
                return
            cancel_open_timer(self)
            if not self.messages:
                self.chat_error = error or tr('Could not load this chat.')
                redraw(False)
            else:
                self.toast(error)
        if topic:
            self.run('forum_open', done=opened, failed=failed, peer=chat['id'], topic_id=topic['id'],
                     account=self.active_account)
        else:
            self.run('open', done=opened, failed=failed, peer=chat['id'], account=owner)

    def open_bot_link(self, chat):
        url = bot_link(chat)
        if not url or chat.get('id') != self.open_peer:
            return
        visit, owner = self.navigation, self.active_account
        self.screen = 'bot_link'
        def launch():
            if self.navigation != visit or self.active_account != owner or self.screen != 'bot_link':
                return
            from android.content import Intent
            from android.net import Uri
            try:
                self._impl.native.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
            except Exception:
                self.toast(tr('No disponible'))
            self.show_chat(scroll_to_latest=False)
        self.page(self.button('< ' + tr('Volver'), lambda: self.show_chat(scroll_to_latest=False)),
                  self.label(url), self.button(tr('Open'), launch))

    def watch_greeting(self):
        owner, peer, visit = self.active_account, self.open_peer, self.navigation
        self._intro_requested = True

        def current():
            return (self.navigation == visit and self.open_peer == peer and self.active_account == owner
                    and self.screen in CHAT_SCREENS and not self.messages and not self.outbox)

        async def fetch():
            try:
                intro = await self.call('greeting', account=owner, peer=peer)
                if not current() or not intro:
                    return
                self._intro = intro
                if self.screen == 'chat':
                    self.show_chat()
                ident = (intro.get('sticker') or {}).get('id')
                if ident and current():
                    photo = await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(
                        self.core.sticker_file(ident), self.core.loop))
                    if photo and current():
                        self._intro_image = toga.Image(str(photo))
                        if self.screen == 'chat':
                            self.show_chat()
            except (ValueError, OSError, RuntimeError, LookupError, TimeoutError):
                return
        self.loop.create_task(fetch())

    def send_greeting(self, owner, peer, visit, sticker):
        if (self.navigation != visit or owner != self.active_account or peer != self.open_peer or self.screen != 'chat'
                or self.messages or self.outbox or self._intro_busy or not self.chat_ready or not may_write(self)):
            return
        self._intro_busy = True

        def failed(message):
            if self.navigation == visit and self.active_account == owner:
                self._intro_busy = False
                self.toast(message)
        self.run('send_sticker', peer=peer, account=owner, id=sticker, failed=failed)

    def message_text(self, message):
        if message.get('service'):
            return message.get('text') or ''
        text = (message.get('caption') if message.get('visual') else message.get('text')) or ''
        if message.get('visual'):
            kind = {'photo': tr('Foto'), 'image': tr('Foto'), 'video': tr('Vídeo'), 'sticker': 'Sticker'}.get(message.get('kind'), message.get('kind') or '')
            text = (f'{text} [{kind}]' if message.get('caption_above') else f'[{kind}] {text}').strip()
        preview = message.get('webpage')
        if isinstance(preview, dict):
            title = preview.get('title') or preview.get('site')
            if title and title not in text:
                text = (f'{title}\n{text}' if message.get('caption_above') else f'{text}\n{title}').strip()
        quote = message.get('quote_text') or message.get('reply_quote')
        if quote:
            text = f'↩ {quote}\n{text}'
        effect = message.get('effect_emoji')
        return f'{text} {effect}'.strip() if effect else text

    def sender_picture(self, message, pictures):
        """One bitmap and one core lookup per sender on the current page."""
        from tg_ascii.default_avatar import path as default_path
        uid = int(message['sender_id'])
        if uid not in pictures:
            cached = getattr(self, '_senders', None)
            image = cached.images.get(uid) if cached else None
            if cached:
                if not hasattr(cached, 'initials'):
                    cached.initials = {}
                name, color = message.get('sender') or '', message.get('color')
                previous = cached.initials.get(uid)
                if not previous or previous[:2] != (name, color):
                    cached.initials[uid] = (name, color, None)
                    cached.retry.pop(uid, None)
                image = image or cached.initials[uid][2]
            elif image is None:
                initials = default_path(self.core.root / 'watch-placeholders', uid, message.get('sender') or '', 48,
                                        color=message.get('color'))
                image = toga.Image(str(initials))
            pictures[uid] = (image, [])
        image, views = pictures[uid]
        picture = decorative(toga.ImageView(image, style=Pack(width=24, height=24)))
        views.append(picture)
        return picture

    async def load_sender(self, uid, owner, peer, page):
        # Do not keep old widgets alive across a network wait.
        def current():
            return (self._picture_page is page and self.screen == 'chat' and same_owner(self, owner)
                    and self.open_peer == peer and not getattr(self, '_hidden', False) and uid in self._chat_pictures)
        if not current():
            return
        cache = getattr(self, '_senders', None)
        if cache:
            if uid in cache.loading or cache.retry.get(uid, 0) > time.monotonic():
                return
            cache.loading.add(uid)

        async def lookup():
            if self.core.account == owner and not self.core.locked:
                return await self.core.avatar_file(uid)

        def display(image):
            for picture in self._chat_pictures[uid][1]:
                if picture.image is not image:
                    picture.image = image

        # Do not submit a whole group's downloads to the core. Its shared downloads are
        # shielded, so tasks already submitted would continue after leaving the conversation.
        if not hasattr(self, '_photo_slots'):
            self._photo_slots = asyncio.Semaphore(4)
            self._initials_slots = (asyncio.Lock(), asyncio.Lock())
        try:
            # Two local workers. Identical placeholder paths always use the same lock.
            # Slow downloads must not hold up the other senders' initials.
            initials = getattr(cache, 'initials', {})
            if uid in initials and initials[uid][2] is None and uid not in cache.images:
                async with self._initials_slots[uid % 2]:
                    if not current():
                        return
                    from tg_ascii.default_avatar import path as default_path
                    name, color, _ = initials[uid]
                    try:
                        path = await asyncio.to_thread(default_path, self.core.root / 'watch-placeholders',
                                                       uid, name, 48, color=color)
                        if not current():
                            return
                        if initials[uid][:2] == (name, color):
                            fallback = toga.Image(str(path))
                            initials[uid] = (name, color, fallback)
                            display(fallback)
                    except (ValueError, OSError, RuntimeError):
                        pass  # A placeholder failure must not block a real photo.
            async with self._photo_slots:
                if not current():
                    return
                path = await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(lookup(), self.core.loop))
                if not current():
                    return
                if path:
                    image = toga.Image(str(path))
                    if cache:
                        cache.images[uid] = image
                    display(image)
                elif cache:
                    cache.images.pop(uid, None)
                    if uid in initials:
                        display(initials[uid][2])
                if cache:
                    cache.retry[uid] = time.monotonic() + (30 if path else 5)
        except (ValueError, OSError, RuntimeError):
            if cache and current():
                cache.retry[uid] = time.monotonic() + 5
        finally:
            if cache:
                cache.loading.discard(uid)

    def show_dates(self, message):
        owner, peer = self.active_account, self.open_peer
        if not same_owner(self, owner) or message not in self.messages:
            return
        token = self._details_token = object()
        self.screen = 'message_dates'

        def display(details):
            if (self.screen != 'message_dates' or peer != self.open_peer or token is not self._details_token
                    or not same_owner(self, owner) or message not in self.messages):
                return
            rows = [self.button('< ' + tr('Volver'), lambda: self.show_chat(scroll_to_latest=False))]
            readers = details.get('readers') or []
            read = details.get('read') or (datetime.fromtimestamp(readers[0]['date']).strftime('%x %X') if readers else '')
            if read:
                rows.append(self.label(tr('Read time') + ' · ' + read, 10, MUTED))
            if message.get('edited_at'):
                rows.append(self.label(tr('Edited') + ' · ' + datetime.fromtimestamp(message['edited_at']).strftime('%x %X'), 10, MUTED))
            rows.append(self.label(self.message_text(message)))
            # The watch text field only edits plain messages. Never drop formatted entities.
            if (isinstance(message.get('edit_text'), str) and not message.get('edit_formats', message.get('formats'))
                    and not message.get('edit_custom', message.get('custom_spans')) and not message.get('custom_emojis')):
                rows.append(self.button(tr('Editar'), lambda: self.edit_message(message)))
            if message.get('kind') == 'audio' and not message.get('voice') and not message.get('protected'):
                rows.append(self.button(tr('Add to profile'), lambda: self.run('profile_music_save',
                    account=owner, id=str(message['id']), peer=peer, done=lambda _: self.toast(tr('Saved.')))))

            self.page(*rows)
        display({})
        if message.get('out'):
            self.run('message_read_details', done=display, account=owner, peer=peer, id=message['id'], group=self.open_kind == 'group')

    def edit_message(self, message):
        visit, owner, peer = self.navigation, self.active_account, self.open_peer
        if self.open_kind == 'secret' or message not in self.messages:
            return
        token = self._edit_token = object()
        self.screen = 'edit_message'
        busy = False
        def current():
            return (self.screen == 'edit_message' and self._edit_token is token and visit == self.navigation
                    and same_owner(self, owner) and peer == self.open_peer)
        def back(result=None):
            if current():
                self.show_chat(scroll_to_latest=False)
        def failed(error):
            nonlocal busy
            busy = False
            if current():
                self.toast(error)
        def submit():
            nonlocal busy
            if busy or not current():
                return
            if (message not in self.messages or (message.get('edit_until') and
                    message['edit_until'] <= datetime.now().timestamp())):
                back()
                return
            text = field.value or ''
            if not text.strip() and message.get('kind') in (None, '', 'webpage'):
                return
            if text == message['edit_text']:
                back()
                return
            busy = True
            self.run('edit', peer=peer, id=message['id'], text=text, formats=[], custom=[], done=back, failed=failed)
        field = self.text_input(value=message['edit_text'], placeholder=tr('Escribe un mensaje'),
                                on_confirm=lambda _: submit(), size=11, margin_bottom=5)
        self.page(self.button('< ' + tr('Volver'), back), field, self.button(tr('Save'), submit))

    def chat_title(self):
        offline = self.core.connection in ('offline', 'reconnecting')
        return '< ' + self.open_name[:22] + ('  ○' if offline else '')

    def update_chat_header(self):
        """5.1: the chat's title shows the connection (○ offline) without rebuilding the chat."""
        header, title = getattr(self, '_chat_header', None) or (None, None)
        if header is None or self.screen != 'chat' or title == self.chat_title():
            return
        title = self.chat_title()
        header.text = title
        self.wrap_button(header, title, 11)
        describe(header, spoken(title) or title)
        self._chat_header = header, title

    def show_chat(self, scroll_to_latest=True):
        # 5.1: the same chat is rebuilt inside the same scroll view, so it keeps its place instead of
        # flashing from the top; a reader who scrolled up to older messages is not pulled down by a
        # new message (their own messages still scroll); back from details, the chat is where it was.
        key = ('chat', self.navigation)
        current = self.main_window.content
        reuse = getattr(self, '_page_key', None) == key and isinstance(current, toga.ScrollContainer)
        position, following = self.saved_position(key), True
        if reuse:
            try:
                position = current.vertical_position
                following = current.max_vertical_position - position <= FOLLOW_DISTANCE
            except (AttributeError, RuntimeError, ValueError):
                pass
        newest = self.messages[-1] if self.messages else None
        sent_now = bool(newest and newest.get('out') and getattr(self, '_drawn_newest', None) != (key, newest.get('id')))
        self.screen = 'chat'
        self._secret_token = None

        draft = getattr(self, '_topic_draft', None)
        owner, peer, visit = self.active_account, self.open_peer, self.navigation
        editor = self._composer_token = object()

        def current_editor():
            return (self._composer_token is editor and self.navigation == visit and self.screen == 'chat'
                    and self.open_peer == peer and self.active_account == owner == self.core.account
                    and owner is not None and not getattr(self.core, 'locked', False))

        def save_draft(widget):
            if not current_editor():
                return
            if draft:
                draft.edit(widget)
            else:
                self.chat_draft = widget.value or ''

        def send(text, from_field=False):
            if not current_editor() or draft and (not draft.current() or draft.field is not field or draft.sending):
                return
            original = text or ''
            text = original.strip()
            if not text or not self.chat_ready or not may_write(self):
                return
            if len(text) > 4096:
                self.toast(tr('Texto demasiado largo. Limite: ') + '4096')
                return
            topic_id = self.topic['id'] if self.topic else None
            navigation = self.navigation
            # The direct chat editor is local. It never imports the existing Telegram draft.
            options = {} if draft else {'preserve_draft': True}
            if draft:
                if draft.protected or not from_field:
                    options['preserve_draft'] = True
                if from_field:
                    draft.begin_send()
                    options['done'] = draft.sent
            if from_field:
                # 5.1: the field empties at once, as on the phone, so a second tap cannot send it twice;
                # until Telegram has it, the message waits under the chat (outbox).
                self.chat_draft = ''
                field.value = ''

            def failed(error):
                if (navigation != self.navigation or self.open_peer != peer or owner != self.active_account
                        or owner != self.core.account or getattr(self.core, 'locked', False)):
                    return
                self.toast(error)
                if from_field and draft and draft.current():
                    draft.failed_send(original)
                    if self.screen == 'chat':
                        self.show_chat(scroll_to_latest=False)
                elif from_field and not draft and not self.chat_draft:
                    self.chat_draft = original  # Preserve whitespace when restoring a failed send.
                    if self.screen == 'chat':
                        self.show_chat(scroll_to_latest=False)
            self.run('send', failed=failed, peer=peer, text=text, thread_root=topic_id,
                     topic_id=topic_id, account=owner, **options)

        writable = self.chat_ready and may_write(self)
        field = None
        if writable:
            field = self.text_input(value=self.chat_draft, placeholder=tr('Escribe un mensaje'),
                                    on_change=save_draft, on_confirm=lambda widget: send(widget.value, True),
                                    size=11, margin_bottom=5)
        if draft:
            draft.field = field
        is_secret = getattr(self, 'open_kind', None) == 'secret'
        title = self.chat_title()
        header = self.button(title, self.close_chat, color=STRONG)
        children = [header]
        compact = getattr(self, '_compact', None)
        if compact and compact.current():
            compact.serial += 1
            children.append(compact.button(tr('Media calendar'), lambda: compact.choose({'page': 'calendar'})))
            if compact.count:
                children.append(compact.button(tr('Mark all mentions as read'), compact.ask_all))
        polls = getattr(self, '_polls', None)
        if polls and polls.count and polls.current():
            children.append(self.button(tr('Unread poll votes') + ' · ' + str(polls.count), polls.menu, size=10))
        chat = next((c for c in self.chats if c['id'] == self.open_peer), {})
        if getattr(self, 'open_kind', None) in ('user', 'secret') and not chat.get('self'):
            children.append(self.button(tr('Contact card'), self.show_contact_card))
        if not self.topic and (audience := bot_audience(chat)):
            children.append(self.label(audience, 10, MUTED))
        if not self.topic and bot_link(chat):
            children.append(self.button(tr('Open'), lambda: self.open_bot_link(chat), color=STRONG))
        if chat.get('has_link') and not self.topic:
            children.append(self.button(tr('Linked discussion / channel'), lambda: self.open_linked(chat)))
        if chat.get('pinned') and not is_secret:
            for direction, label in [(-1, 'Move pin up'), (1, 'Move pin down')]:
                children.append(self.button(tr(label), lambda step=direction: self.run(
                    'move_pin', peer=self.open_peer, direction=step, account=self.core.account)))
        if not is_secret and writable and self.core.native_voice is not None:
            children.append(self.button('🎤 ' + tr('Voice message'),
                                        lambda: current_editor() and may_write(self) and self.start_voice(), size=10))
        if is_secret:
            children.append(self.button('🔒 ' + tr('Clave de cifrado y autodestrucción'), self.show_secret_info, color=MUTED, size=10))
        elif getattr(self, 'open_kind', None) == 'user':
            children.append(self.button('🔒 ' + tr('Iniciar chat secreto'), self.start_secret_chat, color=MUTED, size=10))
        if not self.messages:
            if getattr(self, 'chat_error', ''):
                children.append(self.label(self.chat_error, 10, MUTED))
                chat_row = next((c for c in self.chats if c['id'] == self.open_peer), None) or {
                    'id': self.open_peer, 'name': self.open_name, 'kind': self.open_kind}
                children.append(self.button(tr('Reintentar'), lambda: self.open_chat(chat_row, self.topic)))
            elif getattr(self, 'history_loaded', False):
                if (writable and self.open_kind == 'user' and not self.topic and not chat.get('self')
                        and not self.outbox and getattr(self, '_intro_requested', None) is False):
                    self.watch_greeting()
                intro = getattr(self, '_intro', None) if writable and not self.outbox else None
                if intro:
                    if intro.get('title') or not intro.get('business'):
                        children.append(self.label(intro.get('title') or tr('No messages yet'), 12, STRONG, True))
                    if intro.get('description') or not intro.get('business'):
                        children.append(self.label(intro.get('description') or tr('Send a message or tap the sticker'), 10))
                    sticker = intro.get('sticker') or {}
                    if sticker.get('id'):
                        if self._intro_image:
                            children.append(decorative(toga.ImageView(image=self._intro_image, style=Pack(height=88))))
                        target = self.active_account, self.open_peer, self.navigation, sticker['id']
                        children.append(self.button((sticker.get('emoji') or '👋') + ' ' + tr('Enviar'),
                                                    lambda: self.send_greeting(*target)))
                else:
                    children.append(self.label(tr('No messages in this chat.'), 10, MUTED))
            else:
                children.append(self.label(tr('Cargando...'), 10, MUTED))
        elif not self.topic and not is_secret and not getattr(self, 'no_older', False):
            children.append(self.button(tr('Cargando...') if getattr(self, 'loading_older', False)
                                        else tr('Older messages'), self.load_older, color=MUTED, size=10))
        translatable = []
        pictures = {}
        # A burst of receipts, edits and new messages rebuilds the widgets. Keep the decoded
        # avatars (never their views) and in-flight work only for this account and chat visit.
        senders = getattr(self, '_senders', None)
        if not reuse or not senders or senders.scope != (owner, peer, visit):
            from types import SimpleNamespace
            senders = self._senders = SimpleNamespace(scope=(owner, peer, visit), images={}, initials={},
                                                      retry={}, loading=set())
        visible = self.messages
        loaded = {row.get("id") for row in visible}
        bubbles = self.look.get('bubbles', False)
        def join(first, second):
            if self.open_kind != 'group' or not first or not second or first.get('service') or second.get('service'):
                return False
            if first.get('sender_id') is None or (first.get('sender_id'), first.get('out')) != (second.get('sender_id'), second.get('out')):
                return False
            a, b = first.get('date'), second.get('date')
            return bool(a and b and abs(a-b) <= 900 and datetime.fromtimestamp(a).date() == datetime.fromtimestamp(b).date())

        for index, message in enumerate(visible):
            ident = str(message['id'])
            who = tr('Tu') if message.get('out') else (message.get('sender') or '')
            first = index == 0 or not join(visible[index-1], message)
            last = index == len(visible)-1 or not join(message, visible[index+1])
            clock = visible_clock(message, self.look)
            avatar = (self.open_kind == 'group' and not message.get('out') and last
                      and message.get('sender_id') is not None)
            inset = 8 + (24 if avatar else 0)
            pieces = []
            if first and who:
                bot = message.get('via_username') or message.get('via_bot')
                pieces.append(self.label(' · '.join(filter(None, [who, message.get('member_tag'),
                    '@' + bot.lstrip('@') if bot else ''])), 9, MUTED, inset_dp=inset))
            if not bubbles:
                pieces.append(self.label(clock, 9, MUTED, inset_dp=inset))
            large = watch_emoji_size(message, self.look) if (ident not in self.translations and
                not message.get('quote_text') and not message.get('reply_quote') and not message.get('effect_emoji')) else 0
            pieces.append(self.label(self.translations.get(ident) or self.message_text(message),
                                     large or 11, STRONG if message.get('out') else FG, inset_dp=inset))
            status_words = [clock] if bubbles else []
            if bubbles and message.get('out'):
                clock += '  ✓✓' if message.get('read') else '  ✓'
                status_words.append(tr('Read') if message.get('read') else tr('Sent'))
            show_details = not is_secret and (message.get('out') or message.get('edited_at') or message.get('kind') == 'audio')
            if show_details:
                details = self.button((clock + '  ' if bubbles else '') + 'ⓘ',
                                      lambda row=message: self.show_dates(row), size=9, color=MUTED)
                # TalkBack would read the symbols: say what the button opens.
                describe(details, ', '.join(status_words + [tr('Read time') if message.get('out') else tr('Edited')]))
                pieces.append(details)
            elif bubbles:
                pieces.append(describe(self.label(clock, 9, MUTED, inset_dp=inset), ', '.join(status_words)))
            background = self.colour(PANEL if bubbles and not large else BG)
            column = toga.Box(children=pieces, style=Pack(direction='column', flex=1, background_color=background, padding=4))
            if bubbles and not large and not message.get('service') and message.get('kind') != 'sticker':
                role = 'bubble_out' if message.get('out') else 'bubble_in'
                paint = self.look.get('gradients', {}).get(role)
                if paint:
                    watch_gradient(column, paint, pieces[:-1] if show_details else pieces)
            if avatar:
                children.append(toga.Box(children=[self.sender_picture(message, pictures), column], style=Pack(
                    direction='row', align_items='end', background_color=background, margin_bottom=3)))
            else:
                children.append(column)
            if compact and compact.current() and not message.get('service'):
                if ((message.get('gif') or message.get('kind') == 'gif') and not message.get('protected')
                        and not chat.get('protected')):
                    def saved_gif(mid=message['id']):
                        compact.choose({'page': 'gif', 'args': {'message_id': mid}})
                    compact.with_hold(column, saved_gif)
                    children.append(compact.button(tr('Saved GIFs'), saved_gif))
                reply = message.get('reply_to')
                if (type(reply) is int and reply in loaded and message.get('quote_peer') in (None, self.open_peer)
                        and (message.get('quote_text') or message.get('reply_quote'))):
                    children.append(compact.button('↩ ' + tr('Mensaje'), lambda mid=reply: compact.show_local_reply(mid)))
                if message.get('effect_id'):
                    children.append(compact.button(tr('Message effects'), lambda mid=message['id']:
                        compact.choose({'page': 'effects', 'args': {'message_id': mid}})))
            if not is_secret and watch_can_translate(message):
                translatable.append(message['id'])
                label = tr('Show original') if ident in self.translations else tr('Translate')
                children.append(self.button(label, lambda ident=ident: current_editor() and self.toggle_translation(ident), color=MUTED))
        for item in getattr(self, 'outbox', []):
            # 5.1: sent from here or the phone but not in Telegram yet (offline, uploading) or refused.
            state = self.label(('⚠ ' + tr('Not sent')) if item['error'] else ('◷ ' + tr('Pending')), 9,
                               DANGER if item['error'] else MUTED)
            sender = (item.get('sender_name') or '').strip()
            caption = (sender + ' · ' if sender else '') + (item['text'] or tr('Sending...'))
            children.append(toga.Box(children=[self.label(caption, 11, STRONG), state],
                                     style=Pack(direction='column', background_color=self.colour(PANEL if bubbles else BG),
                                                padding=4)))
        if translatable and not is_secret:
            children.append(self.button(tr('Translate chat'), lambda: current_editor() and
                                        self.translate_chat(translatable, chat=True)))
            if self.translations:
                def originals():
                    if current_editor() and not self.translating:
                        self.translations.clear()
                        self.show_chat(scroll_to_latest=False)
                children.append(self.button(tr('Show originals'), originals, color=MUTED))
        if polls and polls.count and polls.current():
            children.append(self.button(tr('Next poll') + ' · ' + str(polls.count), polls.request, color=STRONG))
        if compact and compact.current():
            if compact.count:
                children.append(compact.mention_button())
            if writable and compact.can_choose:
                sender = tr('Send as') + (' · ' + compact.sender if compact.sender else '')
                children.append(compact.button(sender, lambda: compact.choose({'page': 'identity'})))
            if writable and self.open_kind == 'user' and not chat.get('self') and not self.topic:
                children.append(compact.button(tr('Quick replies'), lambda: compact.choose({'page': 'shortcuts'})))
        if writable:
            rows = list(quick_rows(self, QUICK, send, size=12))
            if draft and draft.protected:
                children.append(self.label(tr('This draft contains content that can only be edited in Telegram.'), 10, MUTED))
            children += [*rows, field, self.button(tr('Enviar'), lambda: send(field.value, True))]
        elif self.chat_ready:
            children.append(self.label(tr('Este chat es de solo lectura.'), 10, MUTED))
        box = self.page(*children, key=key)
        self._chat_header = header, title
        self._drawn_newest = (key, newest.get('id')) if newest else None
        self._chat_pictures, self._picture_page = pictures, senders
        for collection in (senders.images, senders.retry, senders.initials):
            for uid in collection.keys() - pictures.keys():
                del collection[uid]
        queue_senders(self, senders)
        if scroll_to_latest and (following or sent_now or not reuse):
            restore_chat_scroll(self, None)
        else:
            restore_chat_scroll(self, position)
        return box

    def load_older(self):
        if self.loading_older or not self.messages or self.open_peer is None:
            return
        self.loading_older = True
        peer, navigation, first = self.open_peer, self.navigation, self.messages[0]['id']
        owner = self.active_account
        self.show_chat(scroll_to_latest=False)

        async def load():
            if navigation != self.navigation or peer != self.open_peer or not same_owner(self, owner):
                return
            try:
                # Include forum resolution and sender lookups in the deadline.
                async with asyncio.timeout(30):
                    rows = await self.call('watch', request={'op': 'messages', 'peer': peer, 'before': first,
                                                             'account': owner})
            except Exception as exc:
                from tg_ascii.auth import error_message
                rows = {'error': error_message(exc)}
            if navigation != self.navigation or peer != self.open_peer or not same_owner(self, owner):
                return
            self.loading_older = False
            core = getattr(self, 'core', None)
            if getattr(core, 'locked', False) or owner != getattr(core, 'account', owner):
                return
            if isinstance(rows, dict):
                self.toast(rows.get('error') or tr('Could not load this chat.'))
            else:
                known = {m['id'] for m in self.messages}
                added = []
                for item in rows:
                    if 0 < item['id'] < first and item['id'] not in known:
                        added.append(item)
                        known.add(item['id'])
                added.sort(key=lambda item: item['id'])
                self.no_older = not added
                # Older rows use the watch format; the chat screen reads the same fields.
                # The page just loaded stays; past the limit the newest rows give way (they come back
                # with the next refresh) instead of the rows the person asked for.
                self.messages = (added + self.messages)[:KEEP]
                prune_translations(self)
            # A late page must never close a contact card, a translation or message details.
            if self.screen == 'chat':
                if getattr(self, '_hidden', False):
                    self._pending_redraw = (navigation, False)
                else:
                    self.show_chat(scroll_to_latest=False)
        self._older_task = self.loop.create_task(load())

    def toggle_translation(self, ident):
        if self.translating:
            return
        if ident in self.translations:
            self.translations.pop(ident)
            self.show_chat(scroll_to_latest=False)
        else:
            self.translate_chat([int(ident)])

    def translate_chat(self, ids, chat=False):
        if (self.translating or self.screen != 'chat' or self.open_peer is None
                or self.open_kind == 'secret' or self.open_peer < -2_000_000_000_000):
            return
        owner, peer, visit = self.active_account, self.open_peer, self.navigation
        topic = (self.topic or {}).get('id')
        translations = self.translations

        def current():
            return (owner is not None and owner == self.active_account == self.core.account and not self.core.locked
                    and peer == self.open_peer and topic == (self.topic or {}).get('id') and visit == self.navigation
                    and self.translations is translations and self.screen in CHAT_SCREENS)

        def content():
            return {row['id']: (row.get('text'), row.get('edited_at')) for row in self.messages
                    if watch_can_translate(row)}

        if not current():
            return
        before = content()
        selected = [ident for ident in dict.fromkeys(ids) if type(ident) is int and ident > 0 and ident in before]
        if not selected:
            return

        async def translate(language):
            try:
                result = {}
                for start in range(0, len(selected), 25):
                    if not current():
                        return
                    existing = content()
                    batch = [i for i in selected[start:start + 25] if existing.get(i) == before[i]]
                    if not batch:
                        continue
                    request = dict(op='translate', account=owner, peer=peer, ids=batch, chat=chat, language=language)
                    if topic is not None:
                        request['topic_id'] = topic
                    values = await self.call('watch', request=request)
                    if not current():
                        return
                    if values.get('error'):
                        self.toast(values['error'])
                        return
                    result.update((i, values[str(i)]) for i in batch if values.get(str(i)))
                existing = content()
                fresh = {str(i): text for i, text in result.items() if existing.get(i) == before[i]}
                if fresh:
                    translations.update(fresh)
                    if self.screen == 'chat':
                        self.show_chat(scroll_to_latest=False)
                elif self.screen == 'chat':
                    self.toast(tr('Sin resultados.'))
            except Exception as exc:
                from tg_ascii.auth import error_message
                if current():
                    self.toast(error_message(exc))
            finally:
                if self.translations is translations:
                    self.translating = False

        def start(language):
            if current() and self.screen == 'chat' and not self.translating:
                self.translating = True
                self.loop.create_task(translate(language))

        # Language is a functional setting. The separate Wear style switch
        # only controls the colours, typeface and other visual preferences.
        target = translation_target(self.phone_look)
        if target:
            start(target)
            return
        options = translation_choices()
        self.screen = 'translation_language'
        picker = self._language_picker = object()

        def choose(language=None):
            if not current() or self.screen != 'translation_language' or self._language_picker is not picker:
                return
            self.show_chat(scroll_to_latest=False)
            if language:
                start(language)

        def draw(offset):
            if not current() or self.screen != 'translation_language' or self._language_picker is not picker:
                return
            # Keep native views bounded on low-memory watches.
            items = [self.button('< ' + tr('Volver'), choose), self.label(tr('Translation language'), 12, STRONG)]
            if offset:
                items.append(self.button(tr('Previous'), lambda: draw(offset - 8)))
            for code, name in options[offset:offset + 8]:
                items.append(self.button(name, lambda code=code: choose(code)))
            if offset + 8 < len(options):
                items.append(self.button(tr('Next'), lambda: draw(offset + 8)))
            self.page(*items)

        draw(0)

    def start_secret_chat(self):
        if self.open_peer is None:
            return
        visit, owner = self.navigation, self.active_account
        def opened(chat):
            if (visit == self.navigation and same_owner(self, owner) and self.screen == 'chat'
                    and chat and chat.get('id')):
                self.open_chat(chat)
        self.toast(tr('Starting secret chat...'))
        self.run('secret_start', done=opened, peer=self.open_peer)

    def show_contact_card(self):
        from tg_ascii.contact_facts import display_rows
        peer, navigation = self.open_peer, self.navigation
        self.screen = 'contact_card'
        def draw(facts):
            if self.screen != 'contact_card' or self.open_peer != peer or self.navigation != navigation:
                return
            rows = [self.button('< ' + self.open_name[:20], lambda: self.show_chat(scroll_to_latest=False), color=STRONG)]
            for label, value in display_rows(facts):
                rows += [self.label(label, 10, MUTED), self.label(value, 12, STRONG)]
            self.page(*rows)
        draw({})
        self.run('contact_facts', done=draw, account=self.active_account, peer=peer)

    def show_secret_info(self):
        if self.open_peer is None:
            return
        peer, visit, owner = self.open_peer, self.navigation, self.active_account
        token = self._secret_token = object()

        def current():
            return (self.open_peer == peer and self.navigation == visit and self._secret_token is token
                    and same_owner(self, owner) and self.screen in ('chat', 'secret_info'))

        def render_info(info):
            if not current() or not info:
                return
            self.screen = 'secret_info'
            emojis = '  '.join(info.get('fingerprint_emojis') or ()) or '🔒'
            ttl_val = int(info.get('ttl') or 0)
            children = [
                self.button('< ' + self.open_name[:20], lambda: self.show_chat(scroll_to_latest=False), color=STRONG),
                self.label(emojis, 15, STRONG, True, text_align='center'),
                self.label(info.get('fingerprint_hex') or '', 9, MUTED, text_align='center'),
                self.label(f"MTProto {info.get('layer', 144)} · TTL: {ttl_val}s", 9, MUTED, text_align='center'),
            ]
            for sec, lbl in ((0, tr('Desactivado')), (5, '5s'), (30, '30s'), (60, '1m'), (3600, '1h')):
                children.append(self.button(
                    ('✓ ' if ttl_val == sec else '') + f'TTL {lbl}',
                    lambda sec=sec: current() and self.run('secret_ttl', done=render_info, peer=peer, seconds=sec),
                    color=STRONG if ttl_val == sec else FG, size=10))
            children.append(self.button(
                tr('Rotar clave ahora (PFS)'),
                lambda: current() and self.run('secret_rekey', done=render_info, peer=peer), size=10))
            children.append(self.button(
                tr('Cerrar chat secreto'),
                lambda: current() and self.run('secret_discard', done=lambda _: current() and self.close_chat(),
                                             peer=peer, delete_history=True),
                color=DANGER, size=10))
            self.page(*children)

        self.run('secret_info', done=render_info, peer=peer)

    # -- voice messages (3.6) --------------------------------------------------------------
    def start_voice(self):
        """Record a voice message for the open chat; it is sent with «Enviar»."""
        # The recorder is part of the chat visit, like the contact card. The voice
        # object already distinguishes two recordings, including late permission callbacks.
        if (self.screen != 'chat' or self.voice is not None or not may_write(self)
                or not same_owner(self, self.active_account)):
            return
        voice = self.voice = {'navigation': self.navigation, 'peer': self.open_peer, 'topic': self.topic,
                              'account': self.active_account, 'recording': False, 'seconds': None}
        self.screen = 'voice'
        self.draw_voice()

        async def start():
            if self.voice is not voice or self.screen != 'voice' or not same_owner(self, voice['account']):
                return
            try:
                await self.call('voice_start', capture=VOICE, account=voice['account'])
            except Exception as exc:
                if self.voice is voice:
                    self.voice_failed(exc)
                return
            if self.voice is not voice or self.screen != 'voice' or not same_owner(self, voice['account']):
                if self.voice is voice:
                    self.voice = None
                # A newer recording owns the microphone now (same capture): only release an abandoned one.
                if self.voice is None:
                    await self.call('voice_cancel', capture=VOICE)
                return
            voice['recording'] = True
            self.draw_voice()
            while self.voice is voice and voice['recording'] and self.screen == 'voice':
                await asyncio.sleep(1)
                if self.voice is not voice or not voice['recording'] or self.screen != 'voice' or not same_owner(self, voice['account']):
                    return
                try:
                    level = await self.call('voice_level', capture=VOICE)
                except Exception as exc:
                    if self.voice is voice and voice['recording']:
                        self.voice_failed(exc)
                    return
                if self.voice is voice and voice['recording'] and level.get('recording') is False:
                    self.voice_failed(ValueError(tr('Nothing was recorded.')))
                    return
                if self.voice is voice and voice['recording'] and voice['seconds'] is not None:
                    voice['seconds'].text = f"{int(level.get('seconds') or 0) // 60}:{int(level.get('seconds') or 0) % 60:02d}"
        self.loop.create_task(start())

    def draw_voice(self):
        voice = self.voice
        rows = [self.label('🎤 ' + tr('Voice message'), 13, STRONG, True, text_align='center')]
        if voice['recording']:
            voice['seconds'] = self.label('0:00', 15, FG, True, text_align='center')
            rows += [self.label(tr('Recording…'), 10, MUTED, text_align='center'), voice['seconds'],
                     self.button(tr('Enviar'), self.send_voice, color=STRONG)]
        else:
            voice['seconds'] = None
            rows.append(self.label(tr('Cargando...'), 10, MUTED, text_align='center'))
        rows.append(self.button(tr('Cancelar'), self.cancel_voice, color=MUTED))
        self.page(*rows)

    def send_voice(self):
        voice = self.voice
        if not voice or not voice['recording']:
            return
        voice['recording'] = False
        self.page(self.label(tr('Saving…'), 11, MUTED, text_align='center'))
        topic_id = voice['topic']['id'] if voice['topic'] else None

        async def send():
            try:
                if self.voice is not voice:
                    return
                recorded = await self.call('voice_stop', capture=VOICE)
                if self.voice is not voice or not same_owner(self, voice['account']) or not may_write(self):
                    # Back while MediaRecorder.stop() ran. Discard these keys only, never
                    # cancel another capture which may already own the microphone.
                    keys = list(dict.fromkeys(k for k in (recorded['key'], recorded.get('preview')) if k))
                    if self.voice is voice:
                        self.voice = None
                        if same_owner(self, voice['account']):
                            self.toast(tr('Este chat es de solo lectura.'))
                            self.back_from_voice(voice)
                    await self.call('discard_files', keys=keys)
                    return
                await self.call('send_voice', peer=voice['peer'], key=recorded['key'], duration=recorded['duration'],
                                preview=recorded.get('preview'), thread_root=topic_id, topic_id=topic_id,
                                account=voice['account'])
            except Exception as exc:
                if self.voice is voice:
                    self.voice_failed(exc)
                return
            if self.voice is voice:
                self.voice = None
                self.toast(tr('Enviado.'))
                self.back_from_voice(voice, sent=True)
        self.loop.create_task(send())

    def cancel_voice(self):
        voice, self.voice = getattr(self, 'voice', None), None
        if voice is None:
            return
        self.run('voice_cancel', capture=VOICE)
        self.back_from_voice(voice)

    def voice_failed(self, exc):
        from tg_ascii.auth import error_message
        voice, self.voice = self.voice, None
        self.run('voice_cancel', capture=VOICE)
        self.toast(error_message(exc))
        self.back_from_voice(voice)

    def back_from_voice(self, voice, sent=False):
        """Back to the chat the recording was for, unless the watch has moved on."""
        if self.screen == 'voice' and self.open_peer == voice['peer'] and self.active_account == voice['account']:
            self.show_chat(scroll_to_latest=sent)

    def close_chat(self):
        leave_topic(self)
        self._topic_widgets = {}
        self.navigation += 1
        if self.topic and self.forum_chat:
            self.open_topics(self.forum_chat)
            return
        if self.open_peer is not None:
            self.run('close', peer=self.open_peer, account=self.active_account)
        self.open_peer = self.forum_chat = self.topic = None
        self.show_chats()

    # -- Android chrome and the back gesture (swipe right on Wear OS) --------------------------
    def resume_display(self):
        self._hidden = False
        page, self._pending_list = getattr(self, '_pending_list', None), None
        if page:
            self.refresh_chat_list(page)
        redraw, self._pending_redraw = getattr(self, '_pending_redraw', None), None
        if redraw and redraw[0] == self.navigation and self.screen == 'chat' and not self.core.locked:
            self.show_chat(scroll_to_latest=redraw[1])
        elif not self.core.locked:
            queue_senders(self, getattr(self, '_senders', None))

    def metrics_changed(self):
        if self.core.locked:
            return
        if self.screen == 'chats':
            self.show_chats()
        elif self.screen == 'chat':
            self.show_chat(scroll_to_latest=False)
        elif self.screen == 'compact' and self._compact and self._compact.current() and not self._compact.busy:
            self._compact.draw()
        elif self.screen == 'poll_votes' and self._polls and self._polls.current():
            self._polls.draw()

    def adapt_chrome(self):
        try:
            activity = self._impl.native
            bar = activity.getSupportActionBar()
            if bar is not None:
                bar.hide()
            from android.graphics import Color
            window = activity.getWindow()
            window.getDecorView().setBackgroundColor(Color.parseColor(BG))
            from tg_ascii_mobile.app import TgAsciiMobile
            TgAsciiMobile.install_icon_switcher(self, activity)
            TgAsciiMobile.install_android_opener(self, activity)
            from tg_ascii_mobile import voice_native
            voice_native.install_android(self, activity)  # 3.6: voice messages from the watch
            from tg_ascii_mobile.notify_native import install_wear_notifications
            install_wear_notifications(self, activity)
            try:
                self.install_back(activity)
            except Exception as error:
                # A missing callback must not disable foreground/lock handling.
                print('watch back:', type(error).__name__)
            from tg_ascii_mobile.wear_sync import PACKAGE, watch_listener
            def visible(widget=None, **kwargs):
                if not getattr(self, '_hidden', False) or getattr(self, '_show_pending', None):
                    return
                token = self._show_pending = object()
                owner = self.active_account

                def display(locked):
                    if self._show_pending is not token:
                        return
                    self._show_pending = None
                    self._hidden = False
                    if locked or self.core.locked:
                        if self.screen != 'locked':
                            self.show_locked()
                        return
                    if self.update_screen_metrics():
                        self.metrics_changed()
                    self.resume_display()

                async def foreground():
                    try:
                        state = await self.core.api_app_visible()
                    except Exception:
                        # Recheck the core lock even if a separate resume hook failed.
                        self.loop.call_soon_threadsafe(display, self.core.locked)
                        return
                    locked = state['locked']
                    self.loop.call_soon_threadsafe(display, locked)
                    # No periodic probes on the watch. Core.resume coalesces recovery.
                    if (not locked and self.core.stage == 'ready' and owner == self.core.account
                            and self.core.connection == 'offline' and not self.core.in_background):
                        try:
                            await self.core.resume()
                        except Exception as error:
                            print('watch resume:', type(error).__name__)

                asyncio.run_coroutine_threadsafe(foreground(), self.core.loop)

            def hidden(widget=None, **kwargs):
                self._show_pending = None
                if draft := getattr(self, '_topic_draft', None):
                    draft.flush()
                self._hidden = True
                asyncio.run_coroutine_threadsafe(self.core.api_app_hidden(), self.core.loop)

            self.main_window.on_show = visible
            self.main_window.on_hide = hidden
            if activity.getPackageName() == PACKAGE:
                start, stop = watch_listener(self, activity, self.receive_wear_look)
                self.wear_link_available = True
                def show(widget=None, **kwargs):
                    visible()
                    start()
                def hide(widget=None, **kwargs):
                    hidden()
                    stop()
                self.main_window.on_show = show
                self.main_window.on_hide = hide
                self.apply_wear_look()
                start()
        except Exception as exc:
            print('watch chrome:', exc)

    def install_back(self, activity):
        from android.os import Build
        from java import dynamic_proxy, jclass

        app = self

        def go_back():
            if app.screen == 'compact' and app._compact:
                app._compact.back()
            elif app.screen == 'poll_votes' and app._polls:
                app._polls.back()
            elif app.screen in ('secret_info', 'contact_card', 'message_dates', 'translation_language',
                                 'bot_link', 'edit_message'):
                app.show_chat(scroll_to_latest=False)
            elif app.screen == 'accents':
                app.close_logos()
            elif app.screen == 'voice':
                app.cancel_voice()
            elif app.screen in ('chat', 'topics'):
                app.close_chat()
            elif app.screen == 'news_settings':
                app.refresh_news()
            elif app.screen == 'news_source':
                app.draw_news()
            elif app.screen == 'news':
                app.close_news()
            elif app.screen == 'logos':
                app.close_logos()
            elif app.screen == 'story':
                app.draw_stories()
            elif app.screen == 'stories':
                app.show_chats()
            elif app.stage == 'qr':
                app.stage = 'phone'
                app.run('login.qr_cancel', done=lambda _: app.route())
            else:
                activity.moveTaskToBack(True)

        if Build.VERSION.SDK_INT < 33:
            from org.tgas.launcher import WatchBack

            class CompatBack(dynamic_proxy(jclass('java.lang.Runnable'))):
                def run(self):
                    app.loop.call_soon(go_back)

            self._back = CompatBack()
            WatchBack.install(activity, self._back)
            return

        from android.window import OnBackInvokedCallback, OnBackInvokedDispatcher

        class Back(dynamic_proxy(OnBackInvokedCallback)):
            def onBackInvoked(self):
                app.loop.call_soon(go_back)

        self._back = Back()
        activity.getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
            OnBackInvokedDispatcher.PRIORITY_DEFAULT, self._back)


def main():
    return TgAsciiWatch('TeleGraph Watch', 'org.tgas.tg_ascii_watch')
