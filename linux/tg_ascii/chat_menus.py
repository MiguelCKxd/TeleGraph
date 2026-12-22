"""Shared chat tools for the chat-list context menu and the in-chat ⋯ menu (1.4).

Both menus now offer the same tools. Exclusive entries stay where they make
sense: the list keeps "Select", "Preview chat — unread" and the new "Mark as
read"; the in-chat menu gets the new "Select messages".

Chat tools that act on the open chat (search, shared media, calls, …) can be
started from the list for another chat: that chat is opened first, then the
tool runs once it is the active one.
"""
from .action_menus import action_text
from .i18n import tr

OPEN_TIMEOUT_MS = 4000


def run_in_chat(app, peer, action):
    if app.active == peer:
        return action()
    widget = getattr(app, 'chat_list', None)
    if widget is None or not widget.exists(str(peer)):
        return None
    account = app.ui_account
    widget.selection_set(str(peer))
    widget.see(str(peer))
    waited = [0]

    def ready():
        if account != app.ui_account or getattr(app, 'closed', False):
            return
        if app.active == peer and not getattr(app, 'busy', False):
            action()
        elif waited[0] < OPEN_TIMEOUT_MS:
            waited[0] += 50
            app.root.after(50, ready)
    app.root.after(50, ready)
    return None


def in_chat_entries(app, peer, *, include_pin=True):
    """Tools of the in-chat ⋯ menu, for ``peer`` (opened first when needed)."""
    from .advanced_features import feature_enabled
    from .chat_capabilities import chat_capabilities
    from .desktop_calls import call_allowed
    caps = chat_capabilities(app, peer)
    active = peer == app.active
    wrap = lambda callback: (lambda: run_in_chat(app, peer, callback))
    entries = [(action_text('info'), wrap(app.contact_info)), (action_text('search'), wrap(app.search_chat)),
               (action_text('shared'), wrap(app.shared_media))]
    if caps.kind != 'secret':
        entries.append((action_text('pinned'), wrap(app.pinned_dialog)))
    if include_pin:
        entries.append((action_text('pin'), wrap(app.toggle_pin)))
    if caps.kind == 'secret':
        entries.extend([
            (action_text('secret_key'), wrap(lambda: app.secret_chat_dialog(peer))),
            (action_text('rekey'), wrap(lambda: app.rekey_secret_chat_action(peer))),
            (action_text('close_secret'), wrap(lambda: app.close_secret_chat_action(peer))),
        ])
    elif caps.kind == 'user':
        entries.append((action_text('start_secret'), lambda: app.start_secret_chat(peer)))
    if caps.allows('schedule'):
        entries.append((action_text('scheduled', tr('Reminders' if caps.kind == 'self' else 'Scheduled messages')), wrap(app.scheduled_messages)))
    for label, video in (('Call', False), ('Video call', True)):
        if call_allowed(app, peer, video=video):
            entries.append((action_text('video' if video else 'call'), wrap(lambda v=video: app.start_call(video=v))))
    if call_allowed(app, peer):
        entries.append((action_text('conference'), wrap(lambda: app.start_group_call(conference=True))))
    elif not app.demo:
        full = getattr(app.service.backend, '_capability_full', {}).get(peer)
        if feature_enabled(app, 'calls') and getattr(full, 'call', None) is not None:
            entries.append((action_text('group_call'), wrap(app.channel_call_settings)))
        elif feature_enabled(app, 'calls') and caps.kind in ('group', 'channel'):
            entity = getattr(app.service.backend, '_capability_entities', {}).get(peer)
            if getattr(entity, 'creator', False) or getattr(getattr(entity, 'admin_rights', None), 'manage_call', False):
                entries.append((action_text('group_call'), wrap(lambda: app.start_group_call(create=True))))
    if not app.demo and caps.kind in ('group', 'channel') and feature_enabled(app, 'calls'):
        entries.append((action_text('calls'), wrap(app.channel_call_settings)))
    if caps.allows('wallpaper'):
        entries.append((action_text('wallpaper'), wrap(app.choose_wallpaper)))
    # 3.3: the owner can turn a group's topics on or off.
    from .desktop_forums import topics_toggle_entry
    toggle = topics_toggle_entry(app, peer) if caps.kind == 'group' else None
    if toggle:
        entries.append((action_text('topics', toggle[0]), *toggle[1:]))
    if active:
        # Bot shortcuts depend on the open chat's header state.
        for label, callback in [('Bot commands', app.commands_menu), ('Open Mini App', app.open_bot_app)]:
            if not getattr(app.bot_buttons.get(label), 'flow_hidden', True):
                entries.append((action_text('bot' if label == 'Bot commands' else 'mini_app'), callback))
    if app.preferences.values['local_pins']:
        entries.append((action_text('local_pin'), wrap(app.toggle_local_pin)))
    # 3.5: export the whole chat, as Telegram Desktop does. It does not need the chat open.
    from .desktop_export import menu_entry
    export = menu_entry(app, peer)
    if export:
        entries.append((action_text('export', export[0]), *export[1:]))
    return entries


def list_entries(app, peer, chat, *, include_pin=True):
    """Tools of the chat-list context menu that are not list-exclusive."""
    from .chat_capabilities import chat_capabilities
    from telethon import utils
    backend, account = app.service.backend, app.ui_account
    caps = chat_capabilities(app, peer)

    def done(_):
        if account == app.ui_account:
            app.refresh()

    def perform(operation):
        if not app.busy and account == app.ui_account:
            app.call(operation(), done, tr('Guardando...'))

    def folders():
        def loaded(records):
            if account != app.ui_account:
                return
            if not records:
                app.status.set(tr('No folders yet. Create one in Folders.'))
                return
            from .app_dialogs import popup_menu
            from .desktop_folders import FolderLabel
            from .telegram_features import matches_folder
            popup_menu(app.root, [(FolderLabel(app, f, '✓ ' if matches_folder(chat, f) else ''),
                lambda folder=f, include=not matches_folder(chat, f): perform(lambda: backend.folder_membership(folder, peer, include)))
                for f in records])
        app.call(backend.folders(), loaded, tr('Cargando...'))

    folder = app.selected_folder()
    pinned = any(utils.get_peer_id(p) == peer for p in folder.pinned_peers) if folder else chat.pinned
    entries = [(action_text('mute', tr('Unmute' if chat.muted else 'Mute')),
                lambda: perform(lambda: backend.mute_chat(peer, False)) if chat.muted else app.mute_menu(peer))]
    if include_pin:
        entries.append((action_text('pin'), lambda: perform(lambda: backend.pin_in_folder(folder, peer, not pinned)
                                                                if folder else backend.pin(peer, not chat.pinned))))
    local = app.preferences.values['local_pins'] and peer in app.local_pin_ids()
    if local or (pinned and not folder):
        from .secret_chats import is_secret_peer
        def move(direction):
            if local:
                order = list(app.local_pins.values[account])
                visible = {c.id for c in app.chats if c.archived == chat.archived}
                peers = [p for p in order if p in visible]
                target = peers.index(peer) + direction
                if 0 <= target < len(peers):
                    a, b = order.index(peer), order.index(peers[target])
                    order[a], order[b] = order[b], order[a]
                    app.local_pins.save_order(account, order)
                    app.render_chats()
            else:
                perform(lambda: backend.move_pinned(peer, direction, chat.archived))
        if local or not is_secret_peer(peer):
            entries.extend([(action_text('move_up'), lambda: move(-1)), (action_text('move_down'), lambda: move(1))])
    entries += [(action_text('archive', tr('Unarchive' if chat.archived else 'Archive')), lambda: perform(lambda: backend.archive_chat(peer, not chat.archived))),
                (action_text('folder'), folders)]
    if caps.can_join or caps.can_leave:
        entries.append((action_text('membership', tr('Unirse' if caps.can_join else 'Salir del grupo o canal')),
                        lambda: app.membership_action(peer, leave=caps.can_leave)))
    if caps.allows('clear_history'):
        entries.append((action_text('clear'), lambda: app.chat_history_action(peer, True)))
    entries.append((action_text('delete_chat'), lambda: app.chat_history_action(peer, False)))
    return entries


def mark_chat_read(app, peer):
    """List-exclusive: read everything in a chat without opening it."""
    if app.busy or app.demo:
        return
    account, backend = app.ui_account, app.service.backend

    async def read():
        from .secret_chats import is_secret_peer
        if is_secret_peer(peer):
            await backend.mark_read(peer, None)
            return True
        latest = await backend.client.get_messages(peer, limit=1)
        if latest:
            await backend.mark_read(peer, latest[0].id)
        return True

    def done(_):
        if account != app.ui_account:
            return
        for chat in app.chats:
            if chat.id == peer:
                chat.unread = 0
        app.render_chats()
        app.status.set(tr('Chat marked as read.'))
    app.call(read(), done, tr('Saving...'))


def select_messages(app):
    """In-chat exclusive: enter message selection mode with nothing selected."""
    if app.active is None or app.busy:
        return
    app.selection_kind = 'messages'
    app.selection_scope = (app.ui_account, app.active)
    app.selected_messages, app.selected_chats = set(), set()
    app.refresh_selection()
    app.status.set(tr('Click messages to select them.'))
