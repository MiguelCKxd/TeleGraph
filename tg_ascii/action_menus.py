"""Per-device action visibility and order for the desktop context menus.

IDs are attached to the original captions, never inferred from translated
strings. The existing builders still decide permissions, callbacks, checked
states and dynamic labels. The editor uses only a catalogue, never live data.
"""

LABELS = {
    'new_window': 'Open chat in new window', 'select': 'Select',
    'preview': 'Preview chat — unread', 'read': 'Mark as read', 'unread': 'Mark as unread',
    'mute': 'Mute', 'unmute': 'Unmute', 'pin': 'Fijar / Desfijar',
    'move_up': 'Move up', 'move_down': 'Move down', 'archive': 'Archive', 'unarchive': 'Unarchive',
    'folder': 'Add to folder', 'membership': 'Unirse', 'clear': 'Clear history', 'delete_chat': 'Delete chat',
    'info': 'Informacion', 'search': 'Search in chat', 'shared': 'Shared media', 'pinned': 'Pinned messages',
    'secret_key': 'Clave de cifrado y autodestrucción', 'rekey': 'Rotar clave ahora (PFS)',
    'close_secret': 'Cerrar chat secreto', 'start_secret': 'Iniciar chat secreto',
    'scheduled': 'Scheduled messages', 'call': 'Call', 'video': 'Video call',
    'conference': 'Conference call', 'group_call': 'Group call', 'calls': 'Calls and video',
    'wallpaper': 'Chat background', 'topics': 'Topics', 'bot': 'Bot commands', 'mini_app': 'Open Mini App',
    'local_pin': 'Pin locally / Unpin locally', 'export': 'Export chat history',
    'close_chat': 'Close chat', 'as_messages': 'View as messages', 'as_chats': 'View as chats',
    'select_messages': 'Select messages', 'select_all': 'Select all',
    'copy': 'Copy text', 'window': 'Open in new window', 'save': 'Save to Saved Messages',
    'reply': 'Reply', 'react': 'Reactions', 'forward': 'Forward message', 'edit': 'Edit message',
    'delete_self': 'Delete for me', 'delete': 'Delete for everyone', 'translate': 'Translation / AI',
    'tag': 'Tag message', 'star': 'Send Star reaction', 'sound': 'Save as notification sound',
    'profile': 'Add to profile', 'pack': 'View pack', 'via': 'Bot',
    'poll': 'Poll', 'checklist': 'Checklist', 'location': 'Location', 'contact': 'Contact',
    'gift': 'Gift', 'article': 'Article', 'archived': 'Archived chats', 'contacts': 'Contactos',
    'downloads': 'Downloads', 'new_chat': 'Nuevo chat', 'new_secret': 'Nuevo chat secreto',
    'channel': 'New channel', 'group': 'Nuevo grupo', 'folders': 'Carpetas', 'saved': 'Saved Messages',
}
CLOUD = ('identity', 'shortcuts', 'calendar', 'tags', 'forum_view', 'protect', 'admin',
         'invites', 'moderation', 'stats', 'tools')
LIST = ('mute', 'pin', 'move_up', 'move_down', 'archive', 'folder', 'membership', 'clear', 'delete_chat')
SHARED = ('info', 'search', 'shared', 'pinned', 'secret_key', 'rekey', 'close_secret', 'start_secret',
          'scheduled', 'call', 'video', 'conference', 'group_call', 'calls', 'wallpaper', 'topics',
          'bot', 'mini_app', 'local_pin', 'export')
MEDIA = ('poll', 'checklist', 'location', 'contact', 'gift', 'article')

# Order is the natural order of each builder with all possible actions present.
# Menus with conditional insertions keep their exact live order until reordered.
MENUS = {
    'menu_chat': ('Chats', ('new_window', 'select', 'preview', 'read', *LIST, *SHARED)),
    'menu_message': ('Messages', ('select', 'quote', 'tag', 'save', 'window', 'gif', 'effects', 'via', 'tags',
                                  'copy', 'info', 'comments', 'conference', 'reply', 'react', 'pinned', 'forward',
                                  'edit', 'delete_self', 'delete', 'translate', *MEDIA, 'star', 'sound', 'profile', 'pack')),
    'menu_chats': ('Chat list header', ('archived', 'contacts', 'posts', 'home', 'downloads', 'new_chat',
                                       'new_secret', 'channel', 'group', 'folders', 'saved')),
    'menu_conversation': ('Chat header', ('new_window', 'close_chat', 'as_messages', 'as_chats', *CLOUD,
                                         *SHARED[:4], 'pin', *SHARED[4:], 'select_messages', *LIST[:1], *LIST[2:])),
    'menu_chat_selection': ('Selected chats', ('select_all', 'archive', 'unarchive', 'mute', 'unmute',
                                              'read', 'unread', 'folder', 'delete_chat')),
    'menu_message_selection': ('Selected messages', ('select_all', 'window', 'copy', 'forward', 'save',
                                                    'delete_self', 'delete')),
}


class ActionTitle(str):
    """Remain an ordinary label for native Tk, app and user-provided menus."""


def action_text(key, text=None):
    if text is None:
        from .i18n import tr
        if key == 'quote':
            from .interface_layout import telegram_caption
            text = telegram_caption('Quote fragment…', 'Citar fragmento…')
        elif key == 'comments':
            from .interface_layout import caption
            text = caption('Comments', 'Comentarios')
        elif key in LABELS:
            text = tr(LABELS[key])
        else:
            from .desktop_cloud import title
            text = title(key)
    value = ActionTitle(text)
    value.action_id = key
    return value


def normalized(kind, value):
    """Bound settings imports and ignore duplicates, foreign or damaged IDs."""
    if not isinstance(value, str) or not value or len(value) > 4096:
        return ''
    allowed = set(MENUS[kind][1])
    accepted = []
    for token in value.split(','):
        key = token.removeprefix('-')
        if key in allowed:
            accepted.append(token)
            allowed.remove(key)
    return ','.join(accepted)


def decode(kind, value):
    source = normalized(kind, value)
    tokens = source.split(',') if source else []
    order = [token.removeprefix('-') for token in tokens]
    hidden = {token[1:] for token in tokens if token.startswith('-')}
    known = set(order)
    order.extend(key for key in MENUS[kind][1] if key not in known)
    return order, hidden


def encode(kind, order, hidden):
    order = tuple(order)
    if order == MENUS[kind][1] and not hidden:
        return ''
    return ','.join(('-' if key in hidden else '') + key for key in order)


def arrange(values, kind, entries):
    """Filter built entries only. Never synthesize a permission-dependent action."""
    stored = values.get(kind)
    if not stored:
        return entries
    order, hidden = decode(kind, stored)
    rank = {key: i for i, key in enumerate(order)}
    group = 0
    visible = []
    for entry in entries:
        if entry is None:
            group += 1
            continue
        key = getattr(entry[0], 'action_id', None)
        if key not in hidden:
            visible.append((rank.get(key, len(rank)), group, entry))
    if tuple(order) != MENUS[kind][1]:
        visible.sort(key=lambda row: row[0])
    result = []
    seen = set()
    for _, section, entry in visible:
        if result and section not in seen:
            result.append(None)
        seen.add(section)
        result.append(entry)
    if not result:
        from .i18n import tr
        result.append((tr('Cancel'), lambda: None))
    return result


def display_title(kind, key):
    from .i18n import tr
    text = action_text(key)
    if kind in ('menu_chat', 'menu_conversation', 'menu_chats'):
        alternate = {'mute': 'Unmute', 'archive': 'Unarchive', 'membership': 'Salir del grupo o canal',
                     'scheduled': 'Reminders', 'archived': 'Todos los chats'}.get(key)
        if alternate:
            return text + ' / ' + tr(alternate)
    if kind == 'menu_message' and key in MEDIA:
        return tr('Open') + ' · ' + text
    return text


class ActionMenuEditor:
    """An isolated draft, persisted only when Save is pressed."""
    def __init__(self, app):
        from tkinter import ttk
        from .app_dialogs import Choice
        from .i18n import tr
        from .scrolling import FlowFrame
        self.app = app
        self.window, frame = app.dialog('Action menus', '530x530')
        self.original = {key: app.preferences.values.get(key, '') for key in MENUS}
        self.drafts = dict(self.original)
        self.drag = None
        self.kind = None
        self.choice = Choice(frame, values=[tr(label) for label, _ in MENUS.values()])
        self.choice.pack(fill='x', pady=(0, 6))
        self.choice.current(0)
        self.choice.bind('<<ComboboxSelected>>', self.choose)
        ttk.Label(frame, text=tr('Tap to show or hide an action. Drag to reorder.'),
                  wraplength=355).pack(fill='x', pady=4)
        footer = FlowFrame(frame)
        footer.pack(side='bottom', fill='x', pady=6)
        for label, command in [('Cancel', self.window.destroy), ('Save', self.save)]:
            ttk.Button(footer, text=tr(label), command=command).pack(side='left')
        bar = FlowFrame(frame)
        bar.pack(side='bottom', fill='x', pady=5)
        for label, command in [('Move up', lambda: self.move(-1)), ('Move down', lambda: self.move(1)),
                               ('Reset', self.reset), ('Preview', self.preview)]:
            button = ttk.Button(bar, text=tr(label), command=command)
            button.pack(side='left')
            if label == 'Preview':
                self.preview_button = button
        box = ttk.Frame(frame)
        box.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(box, show='tree', height=10, selectmode='browse', columns=('status', 'grip'))
        self.tree.column('#0', width=260, minwidth=160)
        self.tree.column('grip', width=32, stretch=False, anchor='center')
        self.status = tr('Visible'), tr('Hidden')
        scroll = ttk.Scrollbar(box, orient='vertical', command=self.tree.yview)
        scroll.pack(side='right', fill='y')
        horizontal = ttk.Scrollbar(box, orient='horizontal', command=self.tree.xview)
        horizontal.pack(side='bottom', fill='x')
        self.tree.configure(yscrollcommand=scroll.set, xscrollcommand=horizontal.set)
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<ButtonPress-1>', self.press)
        self.tree.bind('<B1-Motion>', self.motion)
        self.tree.bind('<ButtonRelease-1>', self.release)
        self.tree.bind('<space>', self.toggle)
        self.tree.bind('<Return>', self.toggle)
        self.tree.bind('<Shift-Up>', lambda _: self.move(-1))
        self.tree.bind('<Shift-Down>', lambda _: self.move(1))
        self.choose()

    def remember(self):
        if self.kind:
            self.drafts[self.kind] = encode(self.kind, self.tree.get_children(), self.hidden)

    def choose(self, _=None):
        self.remember()
        self.kind = tuple(MENUS)[self.choice.current()]
        self.populate(self.drafts[self.kind])

    def populate(self, value):
        from tkinter import font, ttk
        self.drag = None
        order, self.hidden = decode(self.kind, value)
        self.tree.delete(*self.tree.get_children())
        self.titles = {key: display_title(self.kind, key) for key in order}
        face = font.Font(root=self.tree, font=ttk.Style(self.tree).lookup('Treeview', 'font') or 'TkDefaultFont')
        width = 160
        for key in order:
            self.tree.insert('', 'end', iid=key, text=self.row(key), values=self.state(key))
            width = max(width, face.measure(self.row(key)) + 36)
        self.tree.column('#0', width=width, minwidth=width)
        self.tree.column('status', width=max(map(face.measure, self.status)) + 15, anchor='e', stretch=False)
        self.focus(order[0])

    def row(self, key):
        return ('○' if key in self.hidden else '✓') + '    ' + self.titles[key]

    def state(self, key):
        return self.status[key in self.hidden], '≡'

    def focus(self, key):
        self.tree.focus(key)
        self.tree.selection_set(key)
        self.tree.see(key)

    def toggle(self, _=None):
        key = self.tree.focus()
        if key:
            self.hidden.symmetric_difference_update([key])
            self.tree.item(key, text=self.row(key), values=self.state(key))
        return 'break'

    def press(self, event):
        from .desktop_gestures import DragGate
        key = self.tree.identify_row(event.y)
        self.drag = None
        if key:
            self.tree.focus_set()
            self.focus(key)
            gate = DragGate(self.tree, event.x, event.y)
            gate.distance = gate.distance or 5
            self.drag = key, gate
        return 'break'

    def motion(self, event):
        if self.drag:
            key, gate = self.drag
            if gate.ready(event.x, event.y):
                height = self.tree.winfo_height()
                if event.y < 0 or event.y >= height:
                    self.tree.yview_scroll(-1 if event.y < 0 else 1, 'units')
                target = self.tree.identify_row(max(2, min(event.y, height - 3)))
                if target and target != key:
                    self.tree.move(key, '', self.tree.index(target))
        return 'break'

    def release(self, event):
        drag, self.drag = self.drag, None
        if drag:
            key, gate = drag
            if not gate.ready(event.x, event.y) and self.tree.identify_row(event.y) == key:
                self.toggle()
        return 'break'

    def move(self, delta):
        key = self.tree.focus()
        if key:
            dest = max(0, min(len(self.titles) - 1, self.tree.index(key) + delta))
            self.tree.move(key, '', dest)
            self.focus(key)
        return 'break'

    def reset(self):
        self.populate('')

    def preview(self):
        from .app_dialogs import popup_menu
        self.remember()
        separators = {'menu_chat': {'mute', 'info'}, 'menu_conversation': {'mute'}}
        items = []
        for key in MENUS[self.kind][1]:
            if key in separators.get(self.kind, ()):
                items.append(None)
            items.append((action_text(key, self.titles[key]), lambda: None))
        popup_menu(self.window, arrange(self.drafts, self.kind, items), anchor=self.preview_button)

    def save(self):
        self.remember()
        changes = {key: value for key, value in self.drafts.items() if self.original[key] != value}
        try:
            self.app.preferences.save(changes)
        except (OSError, ValueError) as error:
            self.app.show_error(error)
            return
        self.window.destroy()
