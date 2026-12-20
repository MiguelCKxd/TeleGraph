"""Desktop Mini Apps. Keep signed launch data exclusively in an ephemeral browser."""
import asyncio
import re
import sys
import time
from urllib.parse import urlsplit

from telethon import functions, types, utils

from .app_dialogs import messagebox
from .app_lock import is_locked
from .i18n import tr


def public_bot_username(user):
    if not getattr(user, 'bot', False) or getattr(user, 'deleted', False):
        return None
    names = [getattr(user, 'username', None)]
    names.extend(getattr(alias, 'username', None) for alias in getattr(user, 'usernames', None) or ()
                 if getattr(alias, 'active', False))
    return next((name for name in names if isinstance(name, str) and
                 re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,31}', name)), None)


def public_link(user):
    name = public_bot_username(user)
    if name:
        return 'https://t.me/' + name + ('?startapp' if getattr(user, 'bot_has_main_app', False) else '')


def origin(url):
    parts = urlsplit(url)
    host = parts.hostname or ''
    if (parts.scheme != 'https' or parts.username is not None or parts.password is not None
            or not re.fullmatch(r'(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,63}', host)
            or host.endswith(('.localhost', '.local', '.internal', '.lan', '.home', '.localdomain', '.home.arpa'))):
        raise ValueError('Invalid bot application')
    return host, parts.port or 443


async def launch(client, peer, main):
    user = await client.get_entity(types.PeerUser(peer))
    if not isinstance(user, types.User) or not user.bot or user.id != peer or user.deleted:
        raise ValueError(tr('Choose a bot first.'))
    target, bot = utils.get_input_peer(user), utils.get_input_user(user)
    if user.bot_has_main_app:
        request = functions.messages.RequestMainWebViewRequest(target, bot, 'macos')
    elif not main:
        full = await client(functions.users.GetFullUserRequest(bot))
        menu = getattr(full.full_user.bot_info, 'menu_button', None)
        if not isinstance(menu, types.BotMenuButton):
            raise ValueError(tr('This bot has no Mini App menu.'))
        origin(menu.url)
        request = functions.messages.RequestWebViewRequest(target, bot, 'macos', from_bot_menu=True, url=menu.url)
    else:
        raise ValueError(tr('This bot has no Mini App menu.'))
    result = await client(request)
    origin(result.url)
    return result, target, bot


def open_bot_app(app, entity):
    """The row supplies a user. The in-chat menu can also supply just a peer id."""
    if app.demo or app.busy or app.closing or is_locked(app):
        return
    peer = getattr(entity, 'id', entity)
    if type(peer) is not int or peer <= 0:
        return
    account, backend = app.ui_account, app.service.backend
    client = backend.client

    def current():
        return (not app.closing and app.stage == 'ready' and not is_locked(app)
                and app.ui_account == account and app.service.backend is backend and backend.client is client)

    def external(user):
        if not current():
            return
        link = public_link(user)
        if not link:
            return app.show_error(ValueError(tr('This bot has no Mini App menu.')))
        if messagebox.askyesno(tr('Abrir enlace externo'), link, parent=app.root) and current():
            app.open_link(link)

    def fallback(_error=None):
        if current():
            app.worker.submit(client.get_entity(types.PeerUser(peer)), external,
                              lambda error: app.show_error(error) if current() else None)

    if sys.platform != 'darwin':
        return fallback()
    try:
        from .bot_webkit import Viewer
    except (ImportError, OSError):
        return fallback()
    if not messagebox.askyesno(tr('Open Mini App'), tr('Open Mini App') + ' · ' +
                               (getattr(entity, 'first_name', '') or str(peer)) + '?', parent=app.root) or not current():
        return

    def show(answer):
        if not current():
            return
        result, target, bot = answer
        try:
            window = Viewer.alloc().init()
            window.present(result, getattr(entity, 'first_name', '') or tr('Open Mini App'))
        except Exception:
            return fallback()
        last = time.monotonic()

        def poll():
            nonlocal last
            if not current() or window.finished:
                window.dispose()
                return
            if result.query_id is not None and time.monotonic() - last >= 50:
                last = time.monotonic()
                app.worker.submit(client(functions.messages.ProlongWebViewRequest(target, bot, result.query_id)),
                                  lambda active: None if active else window.dispose(), lambda _: None)
            app.root.after(350, poll)
        poll()

    app.worker.submit(asyncio.wait_for(launch(client, peer, isinstance(entity, types.User)), 30), show, fallback)
