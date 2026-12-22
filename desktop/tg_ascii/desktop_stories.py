"""3.5 (11): the desktop Stories tab. Accounts are grouped with what is new first; every action
Telegram allows on a story is one click or one key away (menu, buttons and right click)."""
import time
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from types import SimpleNamespace

from . import story_actions as actions
from .i18n import tr


def can_watch_live(app):
    from .app_lock import is_locked
    from .advanced_features import feature_enabled
    from .calls import engine_available
    return (not getattr(app, 'demo', False) and not is_locked(app) and
            feature_enabled(app, 'stories') and feature_enabled(app, 'calls') and engine_available())


def supported_stories(app, groups):
    """Do not show stale live rows if the call engine was disabled during a fetch."""
    if not any(item.get('kind') == 'live' for group in groups for item in group['stories']) or can_watch_live(app):
        return groups
    visible = []
    for group in groups:
        rows = [item for item in group['stories'] if item.get('kind') != 'live']
        if rows:
            unread = not group['own'] and any(item['id'] > group['read_max'] for item in rows)
            visible.append(dict(group, stories=rows, unread=unread))
    return visible


def story_author_button(parent, requests, peer, name, portrait=None):
    """Reuse the cached avatar. The only possible network read is an explicit unknown-chat tap."""
    from PIL import ImageTk
    from .app_lock import is_locked
    from .desktop_discovery import account_current
    from .desktop_story_shelf import story_photo
    from .appearance import app_palette

    app, account, backend = requests.app, requests.account, requests.backend
    target = app if hasattr(app, 'open_resolved') else getattr(app, 'app', app)
    cache = getattr(target, 'avatar_images', {})
    source = cache.get((account, peer, 'avatar'))
    shelf = getattr(target, 'story_shelf', None)
    if getattr(shelf, 'account', None) == account:
        group = shelf.groups.get(peer, {})
        portrait = portrait or group.get('portrait')
        name = name or group.get('name')
    if not source and portrait:
        from .desktop_list_preview import picture
        source = picture(portrait, 34, parent)
    chat = getattr(target, '_chat_by_id', {}).get(peer) if target.ui_account == account else None
    if not name:
        me = getattr(getattr(backend, 'account_profile', None), 'user', None)
        if me is not None and me.id == peer:
            from telethon.utils import get_display_name
            name = get_display_name(me)
        name = name or getattr(chat, 'name', None) or str(peer)
    name = ' '.join(name.split())
    color = app_palette(app.preferences.values)['line']
    with story_photo(source, 34, color, name, peer, compact=True) as image:
        photo = ImageTk.PhotoImage(image, master=parent)

    def valid():
        return (requests.valid() and parent.winfo_exists() and not is_locked(app)
                and account_current(app, account, backend)
                and (app is target or account_current(target, account, backend)))

    def open_chat(result):
        if valid() and result.id == peer:
            requests.window.destroy()
            target.open_resolved(result)

    def activate():
        if not valid() or 'story-author' in requests.jobs:
            return
        if app.preferences.values.get('story_open_profile', False):
            requests.window.destroy()
            target.show_contact_profile(peer)
            return
        current = getattr(target, '_chat_by_id', {}).get(peer)
        if current is None:
            current = next((item for item in getattr(target, 'chats', ()) if item.id == peer), None)
        if current is not None:
            open_chat(current)
        else:
            requests.submit('story-author', backend.resolve_chat(peer), open_chat,
                            lambda exc: app.show_error(exc) if valid() else None)

    before = parent.pack_slaves()
    button = ttk.Button(parent, text=name, image=photo, compound='left', command=activate)
    button.photo = photo
    button.bind('<Destroy>', lambda _: setattr(button, 'photo', None), add='+')
    button.pack(anchor='w', padx=12, pady=(8, 2), **({'before': before[0]} if before else {}))
    return button


def ago(timestamp):
    if not timestamp:
        return ''
    minutes = max(0, int(time.time() - timestamp) // 60)
    if minutes < 1:
        return tr('just now')
    if minutes < 60:
        return tr('{count} min ago').format(count=minutes)
    return tr('{count} h ago').format(count=minutes // 60)


class StoriesTab:
    def __init__(self, app, page):
        self.app, self.page = app, page
        self.groups, self.rows = [], {}
        self.show_hidden = tk.BooleanVar(value=False)
        self.loaded, self.account = False, None
        from .scrolling import FlowFrame
        top = FlowFrame(page)
        top.pack(fill='x', pady=(0, 6))
        ttk.Button(top, text=tr('Publish story'), command=app.new_story).pack(side='left')
        if not getattr(app, 'demo', False):
            from .desktop_cloud import direct_button
            for tool in ('stories', 'friends', 'story_editor'):
                direct_button(top, app, tool).pack(side='left')
        ttk.Button(top, text='↻ ' + tr('Refresh'), command=self.load).pack(side='left', padx=6)
        ttk.Checkbutton(top, text=tr('Hidden stories'), variable=self.show_hidden,
                        command=self.load).pack(side='left', padx=6)
        self.summary = ttk.Label(top, style='Muted.TLabel')
        self.summary.pack(side='right')
        frame = ttk.Frame(page)
        frame.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(frame, columns=('when', 'info'), show='tree headings', selectmode='browse')
        self.tree.heading('#0', text=tr('Stories'))
        self.tree.heading('when', text=tr('Posted'))
        self.tree.heading('info', text=tr('Reactions and views'))
        self.tree.column('#0', width=300)
        self.tree.column('when', width=110, anchor='center')
        self.tree.column('info', width=180)
        self.tree.tag_configure('unread', font=('TkDefaultFont', 0, 'bold'))
        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar = ttk.Scrollbar(frame, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        self.tree.bind('<Double-1>', self.double_click)
        self.tree.bind('<Return>', lambda _: self.view())
        self.tree.bind('<<TreeviewSelect>>', lambda _: self.update_actions())
        for sequence in ('<Button-3>', '<Button-2>', '<Control-Button-1>'):
            self.tree.bind(sequence, self.context_menu)
        self.react_button = ttk.Menubutton(page, text=tr('React'))
        self.react_menu = tk.Menu(self.react_button, tearoff=False)
        for emoji in actions.QUICK_REACTIONS:
            self.react_menu.add_command(label=emoji, command=lambda e=emoji: self.react(e))
        self.react_menu.add_separator()
        self.react_menu.add_command(label=tr('Remove reaction'), command=lambda: self.react(None))
        self.react_button['menu'] = self.react_menu
        bar = ttk.Frame(page)
        bar.pack(fill='x', pady=(6, 0))
        self.react_button.pack(in_=bar, side='left')
        self.buttons = {}
        for key, label in self.button_specs():
            button = ttk.Button(bar, text=tr(label), command=getattr(self, key))
            button.pack(side='left', padx=(6, 0))
            self.buttons[key] = button
        self.update_actions()

    @staticmethod
    def button_specs():
        return [('view', 'View'), ('reply', 'Reply'), ('share', 'Share'), ('copy_link', 'Copy link'),
                ('open_chat', 'Open chat'), ('toggle_hidden', 'Hide stories'), ('report', 'Report'),
                ('viewers', 'Viewers'), ('toggle_pinned', 'Keep on profile'), ('delete', 'Delete story')]

    # -- data ------------------------------------------------------------------------------
    def context(self):
        return self.app.ui_account, self.app.service.backend

    def valid(self, context):
        return (context[0] == self.app.ui_account and context[1] is self.app.service.backend
                and self.page.winfo_exists())

    def client(self):
        client = getattr(self.app.service.backend, 'client', None)
        if client is None or getattr(self.app, 'demo', False):
            self.app.show_error(ValueError(tr('Stories need a connected Telegram account.')))
            return None
        return client

    def load(self):
        from .advanced_features import feature_enabled
        if getattr(self.app, 'busy', False) or not feature_enabled(self.app, 'stories'):
            return
        client = self.client()
        if client is None:
            return
        context, hidden = self.context(), self.show_hidden.get()

        def loaded(groups):
            if self.valid(context) and hidden == self.show_hidden.get():
                self.show(groups)
        self.app.call(actions.list_stories(client, hidden=hidden, live=can_watch_live(self.app)), loaded, tr('Cargando...'))

    def show(self, groups):
        groups = supported_stories(self.app, groups)
        selected = self.selected()
        keep = (selected[0]['peer'], selected[1]['id'] if selected[1] else None) if selected else None
        self.groups, self.rows, self.loaded = groups, {}, True
        self.account = self.app.ui_account
        self.loaded_backend = self.app.service.backend
        self.tree.delete(*self.tree.get_children())
        new = 0
        for group in groups:
            gid = f"g{group['peer']}"
            mark = '● ' if group['unread'] else ''
            label = mark + (tr('Your stories') if group['own'] else group['name'])
            count = len(group['stories'])
            if any(row['kind'] == 'live' for row in group['stories']):
                label += ' · ' + tr('Live')
            self.tree.insert('', 'end', iid=gid, text=label, open=group['own'] or group['unread'],
                             values=(ago(max(s['date'] or 0 for s in group['stories'])),
                                     tr('{count} stories').format(count=count) if count != 1 else tr('1 story')),
                             tags=('unread',) if group['unread'] else ())
            self.rows[gid] = (group, None)
            for story in group['stories']:
                sid = f"s{group['peer']}:{story['id']}"
                fresh = not group['own'] and story['id'] > group['read_max']
                new += fresh
                kind = tr('Live') if story['kind'] == 'live' else tr('Video') if story['kind'] == 'video' else tr('Photo')
                text = ('● ' if fresh else '') + kind + (' · ' + story['caption'][:80] if story['caption'] else '')
                self.tree.insert(gid, 'end', iid=sid, text=text,
                                 values=(ago(story['date']), self.describe(story)),
                                 tags=('unread',) if fresh else ())
                self.rows[sid] = (group, story)
        if not groups:
            self.tree.insert('', 'end', iid='empty', text=tr('No active stories.'))
        self.summary.configure(text=tr('{count} new').format(count=new) if new else '')
        shelf = getattr(self.app, 'story_shelf', None)
        if shelf and not self.show_hidden.get():
            shelf.show(groups)
        if keep:
            target = f's{keep[0]}:{keep[1]}' if keep[1] else f'g{keep[0]}'
            if self.tree.exists(target):
                self.tree.selection_set(target)
                self.tree.see(target)
        self.update_actions()
        self.app.status.set(tr('Doble clic para abrir una historia.'))

    @staticmethod
    def describe(story):
        parts = []
        if story['reaction']:
            parts.append(tr('You reacted {emoji}').format(emoji=story['reaction']))
        if story['own'] and story['views'] is not None:
            parts.append(tr('{count} views').format(count=story['views']))
            parts.extend(f"{r['emoji']} {r['count']}" for r in story['reactions'][:3])
        if story['pinned']:
            parts.append('📌')
        return '  '.join(parts)

    def selected(self):
        """(group, story) for the selection; a group row means its first story."""
        selection = self.tree.selection()
        row = self.rows.get(selection[0]) if selection else None
        if row and row[1] is None and row[0]['stories']:
            return row[0], row[0]['stories'][0]
        return row

    def update_actions(self):
        row = self.selected()
        group, story = row if row else (None, None)
        own = bool(group and group['own'])
        enabled = {
            'view': story is not None,
            'reply': story is not None and not own and group['kind'] == 'user',
            'share': story is not None and not story['noforwards'],
            'copy_link': story is not None and (own or bool(group['username'])),
            'open_chat': group is not None and not own,
            'toggle_hidden': group is not None and not own,
            'report': story is not None and not own,
            'viewers': story is not None and own,
            'toggle_pinned': story is not None and own,
            'delete': story is not None and own,
        }
        live = bool(story and story.get('kind') == 'live')
        self.buttons['view'].configure(text=tr('Join call') if live else tr('View'))
        if live:
            enabled['view'] = can_watch_live(self.app)
            for key in ('reply', 'share', 'copy_link', 'viewers', 'toggle_pinned', 'delete'):
                enabled[key] = False
        for key, button in self.buttons.items():
            button.state(['!disabled'] if enabled[key] else ['disabled'])
        self.react_button.state(['!disabled'] if story is not None and not own and not live else ['disabled'])
        if group is not None:
            self.buttons['toggle_hidden'].configure(text=tr('Show stories') if group['hidden'] else tr('Hide stories'))
        if story is not None:
            self.buttons['toggle_pinned'].configure(text=tr('Remove from profile') if story['pinned'] else tr('Keep on profile'))
        return enabled

    def context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return
        self.tree.selection_set(item)
        enabled = self.update_actions()
        menu = tk.Menu(self.tree, tearoff=False)
        row = self.selected()
        if row and row[0]['own'] and row[1] and row[1].get('kind') != 'live':
            from .desktop_cloud import show, title
            story_id = row[1]['id']
            menu.add_command(label=title('story_editor'), command=lambda: show(self.app, 'story_editor',
                             initial={'story_id': story_id}) if self.account == self.app.ui_account else None)
        if self.react_button.instate(['!disabled']):
            menu.add_cascade(label=tr('React'), menu=self.react_menu)
        for key, _ in self.button_specs():
            if enabled[key]:
                menu.add_command(label=self.buttons[key].cget('text'), command=getattr(self, key))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def run(self, coroutine, done, status=None):
        context = self.context()

        def finished(result):
            if self.valid(context):
                done(result)
        self.app.call(coroutine, finished, status or tr('Enviando...'))

    # -- actions ---------------------------------------------------------------------------
    def double_click(self, event):
        # Expanding a group or double-clicking blank space is never consent to
        # join the first broadcast or a previously selected one.
        target = self.tree.identify_row(event.y)
        if target and target in self.tree.selection() and target in self.rows and self.rows[target][1]:
            self.view()
        elif target and target in self.tree.selection():
            row = self.selected()
            if row and row[1] and row[1].get('kind') != 'live':
                self.view()

    def view(self):
        row = self.selected()
        if (row and row[1] and self.account == self.app.ui_account
                and self.loaded_backend is self.app.service.backend):
            self.view_item(*row, explicit=True)

    def join_live(self, group, story, context, explicit):
        if not can_watch_live(self.app):
            return
        if not explicit:
            # On the avatar ring a skipped StoryItem may be the first hint
            # that the content is live. Ask before joining the audience.
            if not messagebox.askyesno(tr('Live'), tr('Join call'), parent=self.page.winfo_toplevel()):
                return
        if self.valid(context) and can_watch_live(self.app):
            self.app.start_group_call(peer=group['peer'], live_story_id=story['id'], view_only=True)

    def view_item(self, group, story, *, explicit=False):
        client = self.client()
        if client is None:
            return
        context = self.context()
        if story.get('kind') == 'live':
            self.join_live(group, story, context, explicit)
            return

        def fetched(item):
            from telethon import types
            if isinstance(item.media, types.MessageMediaVideoStream):
                self.join_live(group, story, context, False)
                return
            kind = 'image' if isinstance(item.media, types.MessageMediaPhoto) else 'video'
            document = getattr(item.media, 'document', None)
            seen = None if group['own'] else SimpleNamespace(peer=group['peer'], id=story['id'])
            def viewed():
                if not self.valid(context):
                    return
                shelf = getattr(self.app, 'story_shelf', None)
                if shelf:
                    shelf.read(group['peer'], story['id'])
                current = next((g for g in self.groups if g['peer'] == group['peer']), None)
                if current and story['id'] > current['read_max']:
                    current['read_max'] = story['id']
                    current['unread'] = any(s['id'] > story['id'] for s in current['stories'])
                    self.show(self.groups)
            self.app.media_dialog(item.media, tr('Historia'), kind, item.caption or '',
                                  getattr(document, 'size', 0) or 0, story=seen, peer=group['peer'],
                                  story_item=item, viewed=viewed, story_name=group['name'],
                                  story_portrait=group.get('portrait'))
        self.run(actions.story_item(client, group['peer'], story['id']), fetched, tr('Cargando...'))

    def react(self, emoji):
        row, client = self.selected(), self.client()
        if not row or client is None or row[0]['own']:
            return
        group, story = row

        def done(result):
            story['reaction'] = result['reaction']
            self.show(self.groups)
            self.app.status.set(tr('Reaction sent.') if emoji else tr('Reaction removed.'))
        self.run(actions.react(client, group['peer'], story['id'], emoji), done)

    def reply(self):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        group, story = row
        text = simpledialog.askstring(tr('Reply'), tr('Reply to {name}’s story').format(name=group['name']),
                                      parent=self.page)
        if text and text.strip():
            self.run(actions.reply(client, group['peer'], story['id'], text),
                     lambda _: self.app.status.set(tr('Reply sent.')))

    def share(self):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        group, story = row
        from .chat_capabilities import chat_capabilities
        window, frame = self.app.dialog('Share story', '420x480')
        targets = [chat for chat in self.app.chats if chat_capabilities(self.app, chat.id, chat=chat).writable]
        listing = tk.Listbox(frame, exportselection=False)
        listing.pack(fill='both', expand=True)
        for chat in targets:
            listing.insert('end', chat.name)
        comment = ttk.Entry(frame)
        ttk.Label(frame, text=tr('Comment (optional)')).pack(anchor='w', pady=(6, 0))
        comment.pack(fill='x')

        def send(_=None):
            if not listing.curselection():
                return
            chat = targets[listing.curselection()[0]]

            def done(_):
                if window.winfo_exists():
                    window.destroy()
                self.app.status.set(tr('Story shared.'))
            self.run(actions.share(client, group['peer'], story['id'], chat.id, comment.get()), done)
        listing.bind('<Double-1>', send)
        ttk.Button(frame, text=tr('Enviar >'), command=send).pack(fill='x', pady=6)

    def copy_link(self):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        group, story = row

        def done(result):
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(result['link'])
            self.app.status.set(tr('Link copied.'))
        self.run(actions.link(client, group['peer'], story['id']), done, tr('Cargando...'))

    def open_chat(self):
        row = self.selected()
        if not row:
            return
        backend = self.app.service.backend
        self.app.call(backend.resolve_chat(row[0]['peer']), self.app.open_resolved, tr('Cargando...'))

    def toggle_hidden(self):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        group = row[0]
        hide = not group['hidden']
        if hide and not messagebox.askyesno(tr('Hide stories'), tr('Hide stories from {name}? You can see them again under Hidden stories.').format(
                name=group['name']), parent=self.page):
            return

        def done(_):
            self.app.status.set(tr('Stories hidden.') if hide else tr('Stories shown again.'))
            self.load()
        self.run(actions.set_hidden(client, group['peer'], hide), done)

    def report(self, option='', title=None):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        group, story = row

        def answered(result):
            if result['status'] == 'done':
                self.app.status.set(tr('Report sent. Thank you.'))
            elif result['status'] == 'comment':
                text = simpledialog.askstring(tr('Report'), tr('Add a comment for Telegram') +
                                              ('' if result['optional'] else ' *'), parent=self.page)
                if text is None or (not result['optional'] and not text.strip()):
                    return
                self.run(actions.report(client, group['peer'], story['id'], result['option'], text), answered)
            else:
                self.choose_report(result, lambda value: self.run(
                    actions.report(client, group['peer'], story['id'], value), answered))
        self.run(actions.report(client, group['peer'], story['id'], option), answered, tr('Cargando...'))

    def choose_report(self, result, chosen):
        window, frame = self.app.dialog('Report', '420x420')
        ttk.Label(frame, text=result['title'], wraplength=380).pack(anchor='w', pady=(0, 8))
        for option in result['options']:
            ttk.Button(frame, text=option['text'], command=lambda value=option['option']: (
                window.destroy(), chosen(value))).pack(fill='x', pady=2)

    def viewers(self):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        story = row[1]

        def shown(result):
            window, frame = self.app.dialog('Viewers', '420x480')
            ttk.Label(frame, text=tr('{views} views · {reactions} reactions · {forwards} shares').format(
                views=result['views'], reactions=result['reactions'], forwards=result['forwards'])).pack(anchor='w')
            listing = ttk.Treeview(frame, columns=('when', 'reaction'), show='tree headings')
            listing.heading('#0', text=tr('Name'))
            listing.heading('when', text=tr('Seen'))
            listing.heading('reaction', text=tr('React'))
            listing.column('when', width=90)
            listing.column('reaction', width=60, anchor='center')
            listing.pack(fill='both', expand=True, pady=6)
            for index, viewer in enumerate(result['rows']):
                listing.insert('', 'end', iid=str(index), text=viewer['name'],
                               values=(ago(viewer['date']), viewer['reaction'] or ''))
            if not result['rows']:
                ttk.Label(frame, text=tr('Nobody has seen this story yet.'), style='Muted.TLabel').pack(anchor='w')
        self.run(actions.viewers(client, story['id']), shown, tr('Cargando...'))

    def toggle_pinned(self):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        story = row[1]

        def done(result):
            story['pinned'] = result['pinned']
            self.show(self.groups)
            self.app.status.set(tr('Kept on your profile.') if result['pinned'] else tr('Removed from your profile.'))
        self.run(actions.set_pinned(client, story['id'], not story['pinned']), done)

    def delete(self):
        row, client = self.selected(), self.client()
        if not row or client is None:
            return
        if not messagebox.askyesno(tr('Delete story'), tr('Delete this story for everyone?'), parent=self.page):
            return
        self.run(actions.delete(client, row[1]['id']), lambda _: (self.app.status.set(tr('Story deleted.')), self.load()))
