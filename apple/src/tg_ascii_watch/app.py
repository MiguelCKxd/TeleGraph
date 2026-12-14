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
import sys
import textwrap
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


def round_wrap(text, size, inset=0):
    """Wrap to the round screen's width. Toga labels and buttons do not wrap by themselves;
    the font is monospace, so the characters per line follow from the font size."""
    width = max(12 - inset, int(250 / size) - inset)
    return '\n'.join(textwrap.fill(line, width) if line else '' for line in str(text).split('\n'))


def tr(text):
    try:
        from tg_ascii.i18n import tr as translate
        return translate(text)
    except Exception:
        return text


def chat_rows(chats):
    rows = []
    for chat in chats[:40]:
        unread = chat.get('unread') or ('•' if chat.get('unread_mark') else '')
        title = chat['name'][:26] + (f'  [{unread}]' if unread else '')
        rows.append((chat['id'], title, bool(unread)))
    return rows


def restore_chat_scroll(app, position):
    """Wait for layout, never pull a reader back after a scroll or a page change."""
    page = app.main_window.content
    expected = page.vertical_position

    def restore():
        nonlocal expected
        if app.main_window.content is not page or app.screen != 'chat':
            return
        try:
            if page.vertical_position != expected:
                return
            target = page.max_vertical_position if position is None else min(position, page.max_vertical_position)
            if target != expected:
                page.vertical_position = target
                expected = page.vertical_position
        except (RuntimeError, ValueError):
            pass  # The Android widget has already detached.

    app._scroll_callbacks = (app.loop.call_later(0.25, restore), app.loop.call_later(0.8, restore))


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
            redraw = (self.app.navigation, scroll_to_latest)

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
                    self.app.on_event(json.loads(data), redraw_chat=request_chat, redraw_list=request_list)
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
        self.core = get_core(data_folder(self.paths.data, 'Android'), 'Wear OS', device_locale())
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
        self.show_note(tr('Conectando...'))
        self.main_window.show()
        self.adapt_chrome()
        self.loop.create_task(self.refresh())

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
            self.show_chat()
        elif self.screen == 'logos':
            self.show_logos()
        elif self.stage == 'phone':
            self.show_phone()

    def icon_applied(self, icon, ok):
        if not ok and self.effective_icon == icon:
            self.effective_icon = None

    def receive_wear_look(self, result):
        if result and result[0] >= self.phone_revision and result != (self.phone_revision, self.phone_look):
            self.phone_revision, self.phone_look = result
            self.save_wear_look()
            if self.use_phone_style:
                self.apply_wear_look()

    def change_wear_link(self, widget):
        self.use_phone_style = widget.value
        self.save_wear_look()
        self.apply_wear_look()

    # -- plumbing -----------------------------------------------------------------
    async def call(self, method, **params):
        future = asyncio.run_coroutine_threadsafe(self.core.call(method, params), self.core.loop)
        return await asyncio.wrap_future(future)

    def run(self, method, done=None, **params):
        account = getattr(self, 'active_account', None)
        async def task():
            try:
                result = await self.call(method, **params)
            except Exception as exc:
                from tg_ascii.auth import error_message
                self.toast(error_message(exc))
                return
            if done and account == getattr(self, 'active_account', None):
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
            return
        if navigation != self.navigation:
            return
        if snapshot.get('locked'):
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
        self.news_page_data = {}
        self.navigation += 1
        self.open_peer = self.topic = self.forum_chat = self.screen = None
        self.messages = []
        self.loop.create_task(self.refresh())

    def show_locked(self):
        self.news_page_data = {}
        self.navigation += 1
        self.active_account = self.open_peer = self.topic = self.forum_chat = None
        self.chats, self.messages, self.translations, self.chat_draft = [], [], {}, ''
        self.pending_open = None
        if getattr(self, 'voice', None) is not None:
            # Locked while recording: the microphone stops and nothing is sent.
            self.voice = None
            asyncio.run_coroutine_threadsafe(self.core.cancel_current_voice(), self.core.loop)
        field = self.text_input(password=True)
        self.page(self.label(tr('Unlock'), 13, STRONG), field,
                  self.button(tr('Unlock'), lambda: self.run('unlock', pin=field.value or '')))
        self.screen = 'locked'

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
        if account is not None and packet.get('account', account) != account and kind not in ('stage', 'lock'):
            return
        if kind == 'stage':
            if data['stage'] == 'choose_account':
                if self.screen in ('news', 'news_source'):
                    self.navigation += 1
                    self.news_page_data = {}
                    self.screen = None
                    self.show_note(tr('Cargando...'))
                self.loop.create_task(self.refresh())
                return
            changed = data['stage'] != self.stage or data.get('account') != self.active_account
            if changed:
                if getattr(self, 'voice', None) is not None:
                    self.voice = None  # another account or stage: the recording is dropped
                    self.run('voice_cancel', capture=VOICE)
                self.news_page_data = {}
                self.navigation += 1
                self.open_peer = self.topic = self.forum_chat = None
                self.messages = []
                self.screen = None
            self.stage, self.active_account = data['stage'], data.get('account')
            if changed or self.stage != 'ready':
                self.route(data.get('error', ''))
        elif kind == 'qr' and self.stage == 'qr':
            self.show_qr(data['url'])
        elif kind == 'chats':
            self.update_chat_list(data, redraw_list)
        elif kind == 'chat':
            index = next((i for i, c in enumerate(self.chats) if c['id'] == data['id']), 0)
            chats = [chat for chat in self.chats if chat['id'] != data['id']]
            if not data.get('archived'):
                pinned = sum(1 for chat in chats if chat.get('pinned'))
                chats.insert(index if data.get('pinned') else pinned, data)
            self.update_chat_list(chats, redraw_list)
        elif kind == 'message' and self.screen == 'chat' and data['peer'] == self.open_peer:
            message = data.get('message')
            if message and (not self.topic or message.get('topic_id') == self.topic['id']) and not any(item['id'] == message['id'] for item in self.messages):
                self.messages.append(data['message'])
                del self.messages[:-KEEP]
                (redraw_chat or self.show_chat)()
        elif kind == 'history' and self.screen == 'chat' and not self.topic and data['peer'] == self.open_peer:
            latest = data['messages'][-KEEP:]
            oldest = latest[0]['id'] if latest else None
            # Earlier pages loaded on the watch stay above the refreshed latest page.
            earlier = [m for m in self.messages if oldest is not None and m['id'] < oldest]
            merged = (earlier + latest)[-KEEP:]
            changed = merged != self.messages or not self.history_loaded or self.chat_error
            self.messages, self.history_loaded, self.chat_error = merged, True, ''
            if changed:
                (redraw_chat or self.show_chat)(scroll_to_latest=not earlier)
        elif kind == 'history_error' and self.screen == 'chat' and not self.topic and data.get('peer') == self.open_peer:
            if not self.messages:
                self.chat_error = data.get('error') or tr('Could not load this chat.')
                (redraw_chat or self.show_chat)()
        elif kind == 'forum_topics' and self.screen == 'topics' and self.forum_chat and data.get('peer') == self.open_peer:
            self.open_topics(self.forum_chat)
        elif kind == 'connection' and self.screen == 'chats':
            (redraw_list or self.show_chats)()
        elif kind == 'toast':
            self.toast(data.get('text', ''))

    def route(self, error=''):
        if self.stage == 'ready':
            self.run('chats', done=self.got_chats)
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
        navigation = self.navigation

        def kept(chats):
            if navigation == self.navigation and self.stage == 'loading' and chats and self.screen is None:
                self.chats = chats
                self.show_chats()
        self.run('chats', done=kept)

    def got_chats(self, chats):
        if self.screen == 'chats':
            self.update_chat_list(chats)
        else:
            self.chats = chats
            if self.screen not in ('chat', 'topics', 'logos', 'news', 'news_source', 'stories', 'story'):
                self.show_chats()
        pending, self.pending_open = getattr(self, 'pending_open', None), None
        if pending and self.stage == 'ready':
            self.open_list_chat(*pending)

    # -- layout helpers --------------------------------------------------------------
    def page(self, *children, scroll=True):
        for callback in getattr(self, '_scroll_callbacks', ()):
            callback.cancel()
        self._scroll_callbacks = ()
        self._pending_redraw = None
        self._pending_list = self._list_widgets = None
        self._list_context = None
        self._chat_pictures = {}
        box = toga.Box(children=list(children),
                       style=Pack(direction='column', background_color=self.colour(BG), margin=(TOP, SIDE, TOP + 10, SIDE)))
        content = toga.ScrollContainer(content=box, horizontal=False, style=Pack(background_color=self.colour(BG), flex=1)) if scroll else box
        self.main_window.content = content
        return box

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

    def label(self, text, size=11, color=FG, bold=False, **extra):
        # Labels do not wrap by themselves: wrap to the round screen's width
        # (monospace, so characters per line follow from the font size).
        return self.system_family(toga.Label(round_wrap(text, size * self.look.get('scale', 1)),
                                             style=self.text_style(size, color, bold, margin_bottom=4, **extra)), bold)

    def button(self, text, action, color=FG, size=11):
        widget = toga.Button(text, on_press=lambda widget: action(),
                             style=self.text_style(size, color, margin_bottom=5))
        widget.style.background_color = self.colour(PANEL)
        try:
            widget._impl.native.setAllCaps(False)  # Material buttons are upper case by default.
        except Exception:
            pass
        self.wrap_button(widget, text, size)
        return self.system_family(widget)

    def wrap_button(self, widget, text, size):
        # Use the same round-screen width for a new button and a changed unread count.
        caption = round_wrap(text, size * self.look.get('scale', 1), BUTTON_INSET)
        if caption != text:
            try:
                # toga.Button drops everything after a line break, and Wear OS's button style
                # shows one line: set the wrapped caption natively and let Toga measure it again.
                widget._impl.native.setMaxLines(3)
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
        return toga.Box(children=[toga.ImageView(logo, style=Pack(width=64, height=64))],
                            style=Pack(direction='row', justify_content='center'))

    def show_note(self, text, retry=False):
        self.screen = 'note'
        children = [self.logo_row(), self.label(self.display_name, 13, STRONG, True, text_align='center'), self.label(text, 11, MUTED, text_align='center')]
        if retry:
            children.append(self.button(tr('Reintentar'), lambda: self.run('retry')))
            children.append(self.button(tr('App logos'), self.show_logos))
        self.page(*children)

    def show_phone(self, error=''):
        self.screen = 'login'
        phone = self.text_input(placeholder='+34…')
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
        widget = self.text_input(password=password)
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
        image = toga.ImageView(toga.Image(data.getvalue()), style=Pack(width=150, height=150, margin_bottom=6))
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
        presentation = (self.active_account, self.display_name, get_language(), self.colour(STRONG))
        offline = self.core.connection in ('offline', 'reconnecting') or self.stage != 'ready'
        return presentation, offline

    def update_chat_list(self, chats, redraw=None):
        previous, self.chats = self.chats, chats
        if self.screen != 'chats':
            return
        if redraw:
            redraw()
        elif self._list_context != self.chat_list_context() or chat_rows(previous) != chat_rows(chats):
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
        rows = chat_rows(self.chats)
        if context == self._list_context and rows == previous:
            return
        presentation, offline = context
        if (not rows or presentation != self._list_context[0]
                or [row[0] for row in rows] != [row[0] for row in previous]):
            self.show_chats()
            return
        if self._list_context[1] != offline:
            title.text = round_wrap(self.display_name + ('  ○' if offline else ''), 13 * self.look.get('scale', 1))
        for button, old, row in zip(buttons, previous, rows):
            if old != row:
                _, text, unread = row
                button.text = text
                self.wrap_button(button, text, 11)
                if old[2] != unread:
                    button.style.color = self.colour(STRONG if unread else FG)
        self._list_widgets = title, buttons, rows
        self._list_context = context

    def open_list_chat(self, account, ident):
        if self.stage != 'ready':
            # Still connecting: the chat opens as soon as the account is ready.
            self.pending_open = (account, ident)
            self.toast(tr('Conectando...'))
            return
        if self.screen == 'chats' and self.active_account == account:
            chat = next((item for item in self.chats if item['id'] == ident), None)
            if chat is not None:
                self.open_chat(chat)

    def show_chats(self):
        self.screen = 'chats'
        context = self.chat_list_context()
        offline = context[1]
        heading = self.label(self.display_name + ('  ○' if offline else ''), 13, STRONG, True, text_align='center')
        children = [self.logo_row(), heading,
                    self.button(tr('Noticias'), self.open_news),
                    self.button(tr('Stories'), self.open_stories),
                    self.button(tr('App logos'), self.show_logos),
                    self.button(tr('Accent color'), self.show_accents)]
        if not self.chats:
            children.append(self.label(tr('Cargando...') if not offline else tr('Sin conexion'), 10, MUTED, text_align='center'))
        owner = self.active_account
        rows = chat_rows(self.chats)
        buttons = [self.button(title, lambda ident=ident: self.open_list_chat(owner, ident),
                               color=STRONG if unread else FG) for ident, title, unread in rows]
        self.page(*children, *buttons)
        self._list_widgets = heading, buttons, rows
        self._list_context = context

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
                if self.navigation == navigation:
                    self.page(self.news_button('< ' + tr('Noticias'), back), self.news_label(tr('Sin conexion')),
                              self.news_button(tr('Reintentar'), lambda: self.load_news(step, row)))
                return
            if self.navigation != navigation or self.active_account != body['account']:
                return
            if row:
                widgets = [self.news_button('< ' + tr('Noticias'), self.draw_news), self.news_label(row['channel'], 12, STRONG)]
                if data.get('status') == 'ok':
                    widgets.append(self.news_label(data.get('text') or data.get('media') or tr('Mensaje')))
                    if data.get('image'):
                        import base64
                        image = toga.Image(base64.b64decode(data['image']))
                        widgets.append(toga.ImageView(image=image, style=Pack(height=88)))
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
        widgets = [self.news_button('↻ ' + tr('Actualizar'), self.refresh_news)]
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
        self.page(self.button('< ' + tr('Chats'), self.show_chats, color=STRONG),
                  self.label(tr('Cargando...'), 10, MUTED, text_align='center'))

        async def load():
            try:
                answer = await self.call('watch', request={'op': 'stories', 'account': owner})
                if not isinstance(answer, dict) or 'groups' not in answer:
                    raise ValueError((answer or {}).get('error') if isinstance(answer, dict) else tr('Sin conexion'))
                groups = answer['groups']
            except Exception as exc:
                from tg_ascii.auth import error_message
                if self.navigation == navigation:
                    self.page(self.button('< ' + tr('Chats'), self.show_chats, color=STRONG),
                              self.label(error_message(exc), 10, MUTED, text_align='center'),
                              self.button(tr('Reintentar'), self.open_stories))
                return
            if self.navigation != navigation or self.active_account != owner:
                return
            self.story_groups = groups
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
        name = tr('Your stories') if group['own'] else group['name']
        widgets = [self.button('< ' + tr('Stories'), self.draw_stories, color=STRONG),
                   self.label('%s · %d/%d' % (name[:22], story_index + 1, len(group['stories'])), 11, STRONG, True,
                              text_align='center')]
        picture = toga.ImageView(style=Pack(height=120, margin_bottom=4))
        widgets.append(picture)
        caption = self.label(story['caption'] or (tr('Video') if story['kind'] == 'video' else ''), 10, FG)
        widgets.append(caption)
        if story['reaction']:
            widgets.append(self.label(tr('You reacted {emoji}').format(emoji=story['reaction']), 10, MUTED))
        if group['own'] and story.get('views') is not None:
            widgets.append(self.label(tr('{count} views').format(count=story['views']), 10, MUTED))
        if not group['own']:
            reactions = toga.Box(style=Pack(direction='row', margin_bottom=4))
            for emoji in ('❤️', '👍', '🔥', '😂'):
                reactions.add(self.button(emoji, lambda emoji=emoji: self.react_story(group, story, emoji, navigation)))
            widgets.append(reactions)
            if story['reaction']:
                widgets.append(self.button(tr('Remove reaction'), lambda: self.react_story(group, story, None, navigation)))
            if group['kind'] == 'user':
                field = self.text_input(placeholder=tr('Reply privately…'), size=11, margin_bottom=5)

                def reply(_widget=None):
                    text = (field.value or '').strip()
                    if not text:
                        return
                    def sent(result):
                        if isinstance(result, dict) and result.get('error'):
                            self.toast(result['error'])
                            return
                        field.value = ''
                        self.toast(tr('Reply sent.'))
                    self.run('watch', done=sent, request={'op': 'story_reply', 'peer': group['peer'], 'id': story['id'],
                                                          'text': text, 'account': owner})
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
            try:
                data = await self.call('watch', request={'op': 'story_preview', 'peer': group['peer'], 'id': story['id'],
                                                          'account': owner})
            except Exception:
                data = {}
            if self.navigation != navigation or self.active_account != owner:
                return
            if isinstance(data, dict) and data.get('image'):
                import base64
                picture.image = toga.Image(base64.b64decode(data['image']))
            else:
                caption.text = caption.text or tr('Media unavailable.')
        self.loop.create_task(preview())

    def react_story(self, group, story, emoji, navigation):
        def done(result):
            if not isinstance(result, dict) or result.get('error'):
                self.toast((result or {}).get('error') if isinstance(result, dict) else tr('No disponible'))
                return
            story['reaction'] = result.get('reaction')
            self.toast(tr('Reaction sent.') if emoji else tr('Reaction removed.'))
            if navigation == self.navigation and self.screen == 'story':
                self.open_story(self.story_groups.index(group), group['stories'].index(story))
        self.run('watch', done=done, request={'op': 'story_react', 'peer': group['peer'], 'id': story['id'],
                                              'emoji': emoji, 'account': self.active_account})

    def show_accents(self):
        choices = [('Default', ''), ('Blue', '#58aaff'), ('Orange', '#ffb347'), ('Pink', '#ff9ad5'), ('Red', '#ff7777')]
        self.page(self.label(tr('Accent color'), 13, STRONG),
                  *[self.button(tr(label), lambda value=value: self.run('settings', values={'accent_color': value},
                              done=lambda _: self.show_chats())) for label, value in choices])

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

    def open_topics(self, chat, cursor=None):
        if cursor is None:
            self.topic_rows = []
        self.navigation += 1
        navigation = self.navigation
        self.open_peer, self.forum_chat, self.topic = chat['id'], chat, None
        self.screen = 'topics'

        def draw(next_cursor=None, error=None):
            children = [self.button('< ' + chat['name'][:22], self.close_chat, color=STRONG)]
            if chat.get('has_link'):
                children.append(self.button(tr('Linked discussion / channel'), lambda: self.open_linked(chat)))
            for topic in self.topic_rows:
                unread = topic.get('unread_count', 0)
                label = topic['title'] + (f' [{unread}]' if unread else '')
                if topic.get('closed'):
                    label += ' · ' + tr('Tema cerrado')
                children.append(self.button(label, lambda item=topic: self.open_chat(chat, item)))
            if error:
                children += [self.label(error, 10, MUTED), self.button(tr('Reintentar'), lambda: self.open_topics(chat, cursor))]
            elif next_cursor:
                children.append(self.button(tr('More topics'), lambda: self.open_topics(chat, next_cursor)))
            elif not self.topic_rows:
                children.append(self.label(tr('Sin resultados.'), 10, MUTED))
            self.page(*children)

        async def load():
            from tg_ascii.auth import error_message
            try:
                page = await self.call('forum_topics', peer=chat['id'], account=self.active_account, cursor=cursor, open_view=True)
            except Exception as exc:
                if self.navigation == navigation:
                    draw(error=error_message(exc))
                return
            if self.navigation == navigation:
                known = {t['id'] for t in self.topic_rows}
                self.topic_rows.extend(t for t in page['topics'] if t['id'] not in known)
                draw(page['next_cursor'])

        self.page(self.button('< ' + chat['name'][:22], self.close_chat, color=STRONG), self.label(tr('Cargando...')))
        self.loop.create_task(load())

    def open_chat(self, chat, topic=None):
        if self.screen == 'news_source':
            self.run('watch', request={'op': 'news_close', 'visit': self.news_visit, 'account': self.active_account})
            self.news_page_data = {}
        if chat.get('forum') and topic is None:
            self.open_topics(chat)
            return
        self.navigation += 1
        navigation = self.navigation
        self.forum_chat, self.topic = (chat if topic else None), topic
        self.open_peer, self.open_name, self.messages = chat['id'], topic['title'] if topic else chat['name'], []
        self.open_kind = chat.get('kind')
        self.chat_draft, self.translations = '', {}
        self.chat_ready = self.translating = False
        self.history_loaded, self.chat_error, self.loading_older, self.no_older = False, '', False, False
        self.show_chat()

        def give_up():
            # No answer from Telegram in time (offline, or the read failed before this screen listened).
            if self.navigation == navigation and self.screen == 'chat' and not self.history_loaded and not self.messages:
                self.chat_error = tr('Could not load this chat.')
                self.show_chat()
        self.loop.call_later(30, give_up)

        def opened(data):
            if self.navigation != navigation:
                return
            if data.get('forum'):
                self.open_topics(data.get('chat') or chat)
                return
            self.chat_ready = True
            if data.get('chat') and data['chat'].get('kind'):
                self.open_kind = data['chat']['kind']
            if data.get('topic'):
                self.topic = data['topic']
            self.messages = (data.get('messages') or [])[-KEEP:]
            if topic:
                self.history_loaded = True
            self.show_chat()
        if topic:
            self.run('forum_open', done=opened, peer=chat['id'], topic_id=topic['id'], account=self.active_account)
        else:
            self.run('open', done=opened, peer=chat['id'])

    def message_text(self, message):
        if message.get('service'):
            return message.get('text') or ''
        text = (message.get('caption') if message.get('visual') else message.get('text')) or ''
        if message.get('visual'):
            kind = {'photo': tr('Foto'), 'image': tr('Foto'), 'video': tr('Vídeo'), 'sticker': 'Sticker'}.get(message.get('kind'), message.get('kind') or '')
            text = f'[{kind}] {text}'.strip()
        return text

    def sender_picture(self, message, pictures):
        """One bitmap and one core lookup per sender on the current page."""
        from tg_ascii.default_avatar import path as default_path
        uid = int(message['sender_id'])
        if uid not in pictures:
            initials = default_path(self.core.root / 'watch-placeholders', uid, message.get('sender') or '', 48,
                                    color=message.get('color'))
            pictures[uid] = (toga.Image(str(initials)), [])
        image, views = pictures[uid]
        picture = toga.ImageView(image, style=Pack(width=24, height=24))
        views.append(picture)
        return picture

    async def load_sender(self, uid, owner, peer, page):
        # Do not keep old widgets alive across a network wait.
        def current():
            return (self._picture_page is page and self.screen == 'chat' and self.core.account == owner
                    and self.open_peer == peer and not self.core.locked and uid in self._chat_pictures)
        if not current():
            return
        try:
            path = await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(self.core.avatar_file(uid), self.core.loop))
            if path and current():
                image = toga.Image(str(path))
                for picture in self._chat_pictures[uid][1]:
                    picture.image = image
        except (ValueError, OSError, RuntimeError):
            pass

    def show_dates(self, message):
        owner, peer = self.core.account, self.open_peer
        self.screen = 'message_dates'
        def display(details):
            if self.screen != 'message_dates' or peer != self.open_peer or owner != self.core.account:
                return
            rows = [self.button('< ' + tr('Volver'), self.show_chat)]
            readers = details.get('readers') or []
            read = details.get('read') or (datetime.fromtimestamp(readers[0]['date']).strftime('%x %X') if readers else '')
            if read:
                rows.append(self.label(tr('Read time') + ' · ' + read, 10, MUTED))
            if message.get('edited_at'):
                rows.append(self.label(tr('Edited') + ' · ' + datetime.fromtimestamp(message['edited_at']).strftime('%x %X'), 10, MUTED))
            rows.append(self.label(self.message_text(message)))
            self.page(*rows)
        display({})
        if message.get('out'):
            self.run('message_read_details', done=display, account=owner, peer=peer, id=message['id'], group=self.open_kind == 'group')

    def show_chat(self, scroll_to_latest=True):
        position = getattr(self.main_window.content, 'vertical_position', 0)
        self.screen = 'chat'

        def save_draft(widget):
            self.chat_draft = widget.value or ''

        field = self.text_input(value=self.chat_draft, placeholder=tr('Escribe un mensaje'),
                                on_change=save_draft, size=11, margin_bottom=5)

        def send(text):
            text = (text or '').strip()
            if text and self.chat_ready and (not self.topic or self.topic.get('can_send')):
                topic_id = self.topic['id'] if self.topic else None
                navigation = self.navigation
                def sent(_):
                    if navigation == self.navigation and self.chat_draft.strip() == text:
                        self.chat_draft = field.value = ''
                self.run('send', done=sent, peer=self.open_peer, text=text, thread_root=topic_id,
                         topic_id=topic_id, account=self.active_account)
        is_secret = getattr(self, 'open_kind', None) == 'secret'
        children = [self.button('< ' + self.open_name[:22], self.close_chat, color=STRONG)]
        chat = next((c for c in self.chats if c['id'] == self.open_peer), {})
        if getattr(self, 'open_kind', None) in ('user', 'secret') and not chat.get('self'):
            children.append(self.button(tr('Contact card'), self.show_contact_card))
        if chat.get('has_link') and not self.topic:
            children.append(self.button(tr('Linked discussion / channel'), lambda: self.open_linked(chat)))
        if chat.get('pinned') and not is_secret:
            for direction, label in [(-1, 'Move pin up'), (1, 'Move pin down')]:
                children.append(self.button(tr(label), lambda step=direction: self.run(
                    'move_pin', peer=self.open_peer, direction=step, account=self.core.account)))
        if (not is_secret and self.chat_ready and self.core.native_voice is not None
                and (not self.topic or self.topic.get('can_send'))):
            children.append(self.button('🎤 ' + tr('Voice message'), self.start_voice, size=10))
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
                children.append(self.label(tr('No messages in this chat.'), 10, MUTED))
            else:
                children.append(self.label(tr('Cargando...'), 10, MUTED))
        elif not self.topic and not is_secret and not getattr(self, 'no_older', False):
            children.append(self.button(tr('Cargando...') if getattr(self, 'loading_older', False)
                                        else tr('Older messages'), self.load_older, color=MUTED, size=10))
        translatable = []
        pictures = {}
        visible = self.messages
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
            bubbles = self.look.get('bubbles', False)
            first = index == 0 or not join(visible[index-1], message)
            last = index == len(visible)-1 or not join(message, visible[index+1])
            clock = message.get('time', '')
            pieces = []
            if first and who:
                pieces.append(self.label(who, 9, MUTED))
            if not bubbles:
                pieces.append(self.label(clock, 9, MUTED))
            pieces.append(self.label(self.translations.get(ident) or self.message_text(message),
                                     11, STRONG if message.get('out') else FG))
            if bubbles and message.get('out'):
                clock += '  ✓✓' if message.get('read') else '  ✓'
            show_details = not is_secret and (message.get('out') or message.get('edited_at'))
            if show_details:
                pieces.append(self.button((clock + '  ' if bubbles else '') + 'ⓘ',
                                          lambda row=message: self.show_dates(row), size=9, color=MUTED))
            elif bubbles:
                pieces.append(self.label(clock, 9, MUTED))
            background = self.colour(PANEL if bubbles else BG)
            column = toga.Box(children=pieces, style=Pack(direction='column', flex=1, background_color=background, padding=4))
            if self.open_kind == 'group' and not message.get('out') and last and message.get('sender_id') is not None:
                children.append(toga.Box(children=[self.sender_picture(message, pictures), column], style=Pack(
                    direction='row', align_items='end', background_color=background, margin_bottom=3)))
            else:
                children.append(column)
            if not is_secret and not message.get('service') and message.get('translatable'):
                translatable.append(message['id'])
                label = tr('Show original') if ident in self.translations else tr('Translate')
                children.append(self.button(label, lambda ident=ident: self.toggle_translation(ident), color=MUTED))
        if translatable and not is_secret:
            children.append(self.button(tr('Translate chat'), lambda: self.translate_chat(translatable, chat=True)))
        rows = [toga.Box(children=[self.button(item, lambda item=item: send(item), size=12) for item in QUICK[index:index + 2]],
                         style=Pack(direction='row', background_color=self.colour(BG))) for index in range(0, len(QUICK), 2)]
        if self.chat_ready and (not self.topic or self.topic.get('can_send')):
            children += [*rows, field, self.button(tr('Enviar'), lambda: send(field.value))]
        elif self.chat_ready:
            children.append(self.label(tr('Este chat es de solo lectura.'), 10, MUTED))
        box = self.page(*children)
        self._chat_pictures, self._picture_page = pictures, object()
        for uid in pictures:
            self.loop.create_task(self.load_sender(uid, self.core.account, self.open_peer, self._picture_page))
        restore_chat_scroll(self, None if scroll_to_latest else position)
        return box

    def load_older(self):
        if self.loading_older or not self.messages or self.open_peer is None:
            return
        self.loading_older = True
        peer, navigation, first = self.open_peer, self.navigation, self.messages[0]['id']
        self.show_chat(scroll_to_latest=False)

        async def load():
            try:
                rows = await self.call('watch', request={'op': 'messages', 'peer': peer, 'before': first,
                                                         'account': self.active_account})
            except Exception as exc:
                from tg_ascii.auth import error_message
                rows = {'error': error_message(exc)}
            if navigation != self.navigation or peer != self.open_peer:
                return
            self.loading_older = False
            if isinstance(rows, dict):
                self.toast(rows.get('error') or tr('Could not load this chat.'))
            else:
                known = {m['id'] for m in self.messages}
                added = [m for m in rows if m['id'] not in known]
                self.no_older = not added
                # Older rows use the watch format; the chat screen reads the same fields.
                # The page just loaded stays; past the limit the newest rows give way (they come back
                # with the next refresh) instead of the rows the person asked for.
                self.messages = (added + self.messages)[:KEEP]
            self.show_chat(scroll_to_latest=False)
        self.loop.create_task(load())

    def toggle_translation(self, ident):
        if ident in self.translations:
            self.translations.pop(ident)
            self.show_chat(scroll_to_latest=False)
        else:
            self.translate_chat([int(ident)])

    def translate_chat(self, ids, chat=False):
        if self.translating or self.open_peer is None:
            return
        self.translating = True
        peer = self.open_peer
        translations = self.translations

        async def translate():
            try:
                values = await self.call('watch', request={'op': 'translate', 'peer': peer, 'ids': ids, 'chat': chat})
                if self.open_peer == peer and self.translations is translations:
                    if values.get('error'):
                        self.toast(values['error'])
                    elif values:
                        translations.update(values)
                        self.show_chat(scroll_to_latest=False)
                    else:
                        self.toast(tr('Sin resultados.'))
            except Exception as exc:
                from tg_ascii.auth import error_message
                if self.translations is translations:
                    self.toast(error_message(exc))
            finally:
                if self.translations is translations:
                    self.translating = False

        self.loop.create_task(translate())

    def start_secret_chat(self):
        if self.open_peer is None:
            return
        self.toast(tr('Starting secret chat...'))
        self.run('secret_start', done=lambda chat: self.open_chat(chat) if chat and chat.get('id') else None, peer=self.open_peer)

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
        peer = self.open_peer

        def render_info(info):
            if self.open_peer != peer or not info:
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
                    lambda sec=sec: self.run('secret_ttl', done=render_info, peer=peer, seconds=sec),
                    color=STRONG if ttl_val == sec else FG, size=10))
            children.append(self.button(
                tr('Rotar clave ahora (PFS)'),
                lambda: self.run('secret_rekey', done=render_info, peer=peer), size=10))
            children.append(self.button(
                tr('Cerrar chat secreto'),
                lambda: self.run('secret_discard', done=lambda _: self.close_chat(), peer=peer, delete_history=True),
                color=DANGER, size=10))
            self.page(*children)

        self.run('secret_info', done=render_info, peer=peer)

    # -- voice messages (3.6) --------------------------------------------------------------
    def start_voice(self):
        """Record a voice message for the open chat; it is sent with «Enviar»."""
        self.navigation += 1
        voice = self.voice = {'navigation': self.navigation, 'peer': self.open_peer, 'topic': self.topic,
                              'account': self.active_account, 'recording': False, 'seconds': None}
        self.screen = 'voice'
        self.draw_voice()

        async def start():
            try:
                await self.call('voice_start', capture=VOICE, account=voice['account'])
            except Exception as exc:
                if self.voice is voice:
                    self.voice_failed(exc)
                return
            if self.voice is not voice or self.screen != 'voice':
                await self.call('voice_cancel', capture=VOICE)
                return
            voice['recording'] = True
            self.draw_voice()
            while self.voice is voice and voice['recording'] and self.screen == 'voice':
                await asyncio.sleep(1)
                try:
                    level = await self.call('voice_level', capture=VOICE)
                except Exception:
                    continue
                if self.voice is voice and voice['seconds'] is not None:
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
                recorded = await self.call('voice_stop', capture=VOICE)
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
                self.back_from_voice(voice)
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

    def back_from_voice(self, voice):
        """Back to the chat the recording was for, unless the watch has moved on."""
        if self.screen == 'voice' and self.open_peer == voice['peer'] and self.active_account == voice['account']:
            self.show_chat(scroll_to_latest=True)

    def close_chat(self):
        self.navigation += 1
        if self.topic and self.forum_chat:
            self.open_topics(self.forum_chat)
            return
        if self.open_peer is not None:
            self.run('close', peer=self.open_peer)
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
            self.install_back(activity)
            from tg_ascii_mobile.wear_sync import PACKAGE, watch_listener
            def visible(widget=None, **kwargs):
                asyncio.run_coroutine_threadsafe(self.core.api_app_visible(), self.core.loop)
                self.resume_display()

            def hidden(widget=None, **kwargs):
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
        try:
            from java import dynamic_proxy
            from android.window import OnBackInvokedCallback, OnBackInvokedDispatcher
        except ImportError:
            return
        app = self

        class Back(dynamic_proxy(OnBackInvokedCallback)):
            def onBackInvoked(self):
                def go_back():
                    if app.screen in ('secret_info', 'contact_card'):
                        app.show_chat(scroll_to_latest=False)
                    elif app.screen == 'voice':
                        app.cancel_voice()
                    elif app.screen in ('chat', 'topics'):
                        app.close_chat()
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
                app.loop.call_soon(go_back)
        self._back = Back()
        activity.getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
            OnBackInvokedDispatcher.PRIORITY_DEFAULT, self._back)


def main():
    return TgAsciiWatch('TeleGraph Watch', 'org.tgas.tg_ascii_watch')
