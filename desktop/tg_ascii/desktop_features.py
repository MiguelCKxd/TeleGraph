"""Desktop controls for accounts, contacts, profile, folders and media."""
from .action_menus import action_text, arrange
from . import APP_NAME
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
from .scrolling import FlowFrame
from .app_dialogs import filedialog, messagebox, simpledialog, Choice, CheckList, scrollable

from telethon import utils
from .desktop_plus import DesktopPlus
from .backend import display
from .i18n import tr, set_language, get_language, LANGUAGES
from .media_viewer import enable_drop, show_image


from .desktop_folders import DesktopFolders, FolderPicker


from .desktop_settings import DesktopSettings


from .attachments import AttachmentComposer
from .desktop_customization import DesktopCustomization
from .desktop_peer_tools import DesktopPeerTools
from .desktop_calls import DesktopCalls


_DISPLAY_CONTROLS={code:None for code in (*range(32),127) if code not in (9,10)}


class DesktopFeatures(DesktopCalls, DesktopPeerTools, DesktopCustomization, AttachmentComposer, DesktopSettings, DesktopFolders, DesktopPlus):
    def text_display(self, value, one_line=False):
        # Preserve ordinary Unicode/emoji while suppressing control characters.
        text = str(value)
        if getattr(self, 'preferences', None) and self.preferences.values['ascii_text']:
            text = display(text)
        else:
            text = text.translate(_DISPLAY_CONTROLS)
        return text.replace('\n', ' ') if one_line else text

    def stash_account(self):
        if hasattr(self, 'draft_manager'):
            self.draft_manager.snapshot()
        self.save_custom_draft()
        if self.active is not None and hasattr(self, 'editor') and self.editor.winfo_exists():
            self.drafts[self.active] = (self.editor.get('1.0', 'end-1c'), self.attachment)
        self.account_states[self.ui_account] = {
            'active': self.active, 'messages': self.messages, 'drafts': self.drafts,
            'chats': self.chats, 'folders': list(getattr(self, 'folder_records', None) or []),
            'archive_view': bool(getattr(self, 'archive_view', False)),
            'resume_history': self.active is not None and
                              getattr(self, '_history_loading', None) == (self.ui_account, self.active)}

    def account_event(self, event):
        owner = getattr(self, '_linked_owner', None)
        if owner is not None and not getattr(self, '_forwarding_account_event', False):
            owner.account_event(event)
            return
        account, peer, message = event
        if account not in self.service.entries: return
        from .interface_windows import forward_chat_event
        forward_chat_event(self, account, peer, message)
        if getattr(self, '_linked_owner', None) is None and hasattr(self, 'notify_seen'): self.notify_message(account, peer, message)
        if account == self.ui_account and self.stage == 'ready':
            self.incoming((peer, message))
            from .desktop_saved import changed
            changed(self, account, 'message', (peer, message))
        else:
            self.account_unread[account] = self.account_unread.get(account, 0) + (not message.outgoing)
            state = self.account_states.get(account)
            if state and state['active'] == peer:
                merged = {m.id: m for m in state['messages'] + [message]}
                state['messages'] = sorted(merged.values(), key=lambda m: m.id)[-200:]
            self.update_account_picker()

    def update_account_picker(self):
        if not hasattr(self, 'account_picker') or not self.account_picker.winfo_exists():
            return
        self.account_keys = list(self.service.entries)
        labels = [self.account_label(key) +
                  (' ★' if self.service.entries.get(key, {}).get('premium') else '') +
                  (f' [{self.account_unread.get(key, 0)}]' if self.account_unread.get(key) else '') +
                  (' !' if key in self.service.failures else '') for key in self.account_keys]
        self.account_picker.configure(values=labels)
        if self.ui_account in self.account_keys:
            self.account_picker.current(self.account_keys.index(self.ui_account))
        if hasattr(self.account_picker, 'prepare_statuses'):
            self.account_picker.prepare_statuses()

    def account_label(self, key):
        return account_label(self, key)

    def account_selected(self, event=None):
        index = self.account_picker.current()
        if self.busy or index < 0 or getattr(self, '_switching_account', False):
            self.update_account_picker()
            return
        key = self.account_keys[index]
        if key != self.ui_account:
            self.switch_account(key)

    def switch_account(self, key=None):
        if getattr(self, '_chat_only', False):
            return
        if self.busy or getattr(self, '_switching_account', False):
            # One switch at a time, also once the busy grace has unlocked the
            # window: an older switch finishing late would otherwise point the
            # account service at a different account than the one on screen.
            return
        if key is None and getattr(self, '_linked_owner', None) is not None:
            self._linked_owner.root.deiconify()
            self._linked_owner.root.lift()
            self._linked_owner.switch_account()
            return
        menu = getattr(self.root, '_context_menu', None)
        if menu: menu.destroy()
        if getattr(self, '_linked_owner', None) is not None:
            self._view_generation = getattr(self, '_view_generation', 0) + 1
            self.worker.cancel_pending()
        if self.stage == 'ready':
            self.stash_account()
        self.cancel_qr()
        from .preload import stop as stop_preload
        stop_preload(self)
        old = self.ui_account
        from .desktop_story_session import suspend_live
        suspend_live(self)
        from .desktop_downloads import stop
        stop(self)
        for popup in self.popups:
            if popup.winfo_exists():
                popup.destroy()
        self.popups = []
        self._split_return = None
        self._switching_account = True
        self._resolve_request = None
        from .desktop_cloud import refresh_posts_access
        refresh_posts_access(self)
        prepare = getattr(self.service, 'prepare_switch', None)
        def switched(stage):
            self._switching_account = False
            if prepare is not None:
                target, stage = stage
                if key is not None and (target not in self.service.entries or
                                        target in getattr(self, '_logging_out_accounts', ())):
                    self.update_account_picker()
                    return
                # During the busy grace the user could edit or open a different chat.
                if self.stage == 'ready' and old in self.service.entries:
                    self.stash_account()
                self.service.current = target
                if stage == 'ready' and getattr(self, '_linked_owner', None) is None:
                    async def remember():
                        if self.service.current == target and target in self.service.entries:
                            self.service.persist()
                    self.worker.submit(remember(), lambda _: None, self.show_error)
            self.ui_account = self.service.current
            self._history_request_token = self._history_loading = None
            self._history_key, self._history_changes = None, []
            self._read_hold_until = 0
            state = self.account_states.get(self.ui_account, {})
            self.active = state.get('active')
            self.messages = state.get('messages', [])
            self.chats = state.get('chats', [])
            self.drafts = state.get('drafts', {})
            # Folders belong to one account: never show (or save into this
            # account's offline copy) the folders of the previous one.
            self.folder_records = state.get('folders', [])
            self.archive_view = state.get('archive_view', False)
            if hasattr(self, 'draft_manager'):
                self.draft_manager.restore_account()
            self.attachment = None
            self.account_unread[self.ui_account] = 0
            resume = self.active if stage == 'ready' and state.get('resume_history') else None
            if resume is not None:
                if self.messages:
                    self.__dict__.setdefault('_history_cache', {})[self.ui_account, resume] = self.messages[-200:]
                self.active, self.messages = None, []
            self.login_stage(stage)
            if resume is not None:
                self.choose_chat(_resume_peer=resume)
        def failed(exc):
            self._switching_account = False
            self.service.current = old
            refresh_posts_access(self)
            self.show_error(exc)
            self.update_account_picker()
        if prepare is not None:
            operation = prepare(key)
        else:
            operation = self.service.add() if key is None else self.service.select(key)
        # Adding a login keeps the window locked through the whole handshake.
        self.call(operation, switched, tr('Conectando a Telegram...'), failed, grace=key is not None)

    def add_language_picker(self, parent):
        codes = list(LANGUAGES)
        picker = Choice(parent, values=list(LANGUAGES.values()), width=18)
        picker.current(codes.index(get_language()))
        picker.pack(anchor='e', pady=(0, 12))
        picker.bind('<<ComboboxSelected>>', lambda _: self.change_language(codes[picker.current()]))
        return picker

    def change_language(self, language):
        if self.busy:
            return
        try:
            self.preferences.save({'language': language})
        except OSError as exc:
            self.show_error(exc)
            return
        phone = self.login_value.get() if self.stage == 'phone' else None
        set_language(language)
        self.rebuild_screen()
        if phone is not None: self.login_value.set(phone)

    def rebuild_screen(self):
        if not getattr(self, '_chat_only', False):
            self.apply_optional_services()
        if hasattr(self,'animation_player'):
            self.animation_player.stop();del self.animation_player
        self.configure_style()
        if self.stage == 'ready':
            selection = (getattr(self, 'selection_kind', None), getattr(self, 'selection_scope', None),
                         set(getattr(self, 'selected_messages', ())), set(getattr(self, 'selected_chats', ())))
            self.stash_account()
            # A new look (language, theme, design) keeps what the user was
            # doing: the search, the folder, the open tab and the place read.
            view = self.read_view_state()
            self.build_chats()
            self.selection_kind, self.selection_scope, self.selected_messages, self.selected_chats = selection
            if self.selection_valid(): self.refresh_selection()
            self.restore_draft()
            self.restore_view_state(view)
            self.render_chats()
            self.render_messages(view['follow'])
            if not view['follow']:
                def place():
                    target = self.bubble_view if getattr(self, '_canvas_chat_view', False) and hasattr(self, 'bubble_view') else self.history
                    try:
                        if target.winfo_exists(): target.yview_moveto(view['fraction'])
                    except tk.TclError:
                        pass
                self.root.after_idle(place)
            for window in tuple(getattr(self, '_chat_windows', ())):
                if hasattr(window, 'update_appearance'):
                    window.update_appearance()
        elif self.stage == 'choose_account':
            self.begin_startup()
        else:
            self.login_stage(self.stage)

    def read_view_state(self):
        state = {'search': '', 'folder': 0, 'tab': None, 'follow': True, 'fraction': 1.0}
        try:
            if getattr(self, 'search', None) is not None:
                state['search'] = self.search.get()
            if hasattr(self, 'folder_picker'):
                state['folder'] = max(0, int(self.folder_picker.current()))
            notebook = getattr(self, 'notebook', None)
            if notebook is not None and notebook.winfo_exists():
                state['tab'] = notebook.index('current')
            from .scrolling import near_bottom
            view = self.bubble_view if getattr(self, '_canvas_chat_view', False) and hasattr(self, 'bubble_view') else getattr(self, 'history', None)
            if view is not None and view.winfo_exists():
                state['follow'] = near_bottom(view)
                state['fraction'] = float(view.yview()[0])
        except (tk.TclError, ValueError, TypeError, AttributeError):
            pass
        return state

    def restore_view_state(self, state):
        try:
            if state['search'] and getattr(self, 'search', None) is not None:
                self.search.set(state['search'])
            if state['folder'] and hasattr(self, 'folder_picker') and state['folder'] <= len(self.folder_records):
                self.folder_picker.current(state['folder'])
            notebook = getattr(self, 'notebook', None)
            if state['tab'] is not None and notebook is not None and state['tab'] < notebook.index('end'):
                notebook.select(state['tab'])
        except (tk.TclError, ValueError, TypeError, AttributeError):
            pass

    def build_account_bar(self, parent):
        bar = FlowFrame(parent)
        self.account_bar=bar
        bar.pack(fill='x', pady=(0, 4))
        self.logo_label = ttk.Label(bar)
        self.logo_label.pack(side='left', padx=(0, 12))
        self.refresh_logo()
        from .desktop_account_picker import AccountPicker
        self.account_picker = AccountPicker(bar, self)
        self.account_picker.pack(side='left')
        self.account_picker.bind('<<ComboboxSelected>>', self.account_selected)
        self.update_account_picker()
        ttk.Button(bar, text=tr('+ Cuenta'), command=lambda: self.switch_account()).pack(side='left', padx=8)


    def build_feature_controls(self, sidebar, conversation):
        if getattr(self, '_chat_only', False):
            self.drop_available = enable_drop(self.root, [self.editor, self.history], self.dropped_files)
            self.setup_actions(None, conversation)
            return
        self.folder_picker = FolderPicker(sidebar,self)
        self.folder_picker.current(0)
        self.folder_picker.pack(fill='x', before=sidebar.winfo_children()[0], pady=(0, 4))
        self.update_folder_picker()
        from .app_dialogs import popup_menu
        from .desktop_cloud import posts_available, show, title
        more=ttk.Button(sidebar,text=tr('More')+' ▾')
        def chats_menu():
            archived = getattr(self, 'archive_view', False)
            rows = [
                (action_text('archived', tr('Todos los chats') if archived else tr('Archived chats')),
                 self.show_main_chats if archived else self.show_archived_chats),
                (action_text('contacts'), self.open_contacts),
            ]
            if posts_available(self):
                rows.append((action_text('posts', title('posts')),
                             lambda: show(self, 'posts', prefill=self.search.get().strip())))
            if not self.demo:
                rows.append((action_text('home', title('home')), lambda: show(self, 'home')))
            from .desktop_downloads import center
            rows.extend([(action_text('downloads'), lambda: center(self).show()),
                         (action_text('new_chat'), self.new_chat), (action_text('new_secret'), self.new_secret_chat),
                         (action_text('channel'), self.new_channel), (action_text('group'), self.new_supergroup),
                         (action_text('folders'), self.folder_dialog), (action_text('saved'), self.saved_messages)])
            popup_menu(self.root, arrange(self.preferences.values, 'menu_chats', rows), anchor=more)
        more.configure(command=chats_menu)
        more.pack(fill='x',pady=3)
        self.drop_available = enable_drop(self.root, [self.editor, self.history], self.dropped_files)
        self.setup_actions(sidebar, conversation)
        self.build_story_tab()
        from .advanced_features import feature_enabled
        from .desktop_story_shelf import StoryShelf
        self.story_shelf = StoryShelf(self, sidebar) if feature_enabled(self, 'stories') else None
        self.build_call_history_tab()
        self.build_settings_tab()

    def show_archived_chats(self):
        """1.5.5: the list shows only archived chats until 'All chats'."""
        self.archive_view=True
        self.render_chats()

    def show_main_chats(self):
        self.archive_view=False
        self.render_chats()

    def selected_folder(self):
        index = self.folder_picker.current() if hasattr(self, 'folder_picker') else 0
        return self.folder_records[index - 1] if index > 0 and index <= len(self.folder_records) else None

    def update_folder_picker(self):
        if hasattr(self, 'folder_picker'):
            self.folder_picker.set_records(self.folder_records)

    def dialog(self, title, size='520x500', unique=True):
        # Only a window opened here with the same title is replaced. Photo and
        # video viewers share the file viewer's title, and a voice recording
        # in progress opts out: opening something else must not close them.
        for previous in self.popups:
            if (unique and previous.winfo_exists() and previous.title() == tr(title)
                    and getattr(previous, '_replaceable_dialog', None) == tr(title)): previous.destroy()
        self.popups = [w for w in self.popups if w.winfo_exists()]
        window = tk.Toplevel(self.root)
        window.title(tr(title))
        window._replaceable_dialog = tr(title)
        window.configure(bg='#08100c')
        width,height=map(int,size.split('x'))
        window.geometry(f'{min(width,window.winfo_screenwidth()-48)}x{min(height,window.winfo_screenheight()-80)}')
        window.minsize(320,260)
        window.transient(self.root)
        window.bind('<Escape>', lambda _: window.destroy())
        from .transitions import fade_in
        fade_in(self, window)
        # 3.2: swipe right (or Command-[ / Alt-Left) closes the dialog, like going back.
        from .back_gesture import install as install_back
        install_back(window, window.destroy)
        from .scrolling import Viewport
        viewport=Viewport(window,minimum=(320,260));viewport.pack(fill='both',expand=True)
        frame=viewport.content;frame.configure(padding=12,style='Surface.TFrame')
        from .scrolling import fit_to_content
        fit_to_content(window,viewport)
        self.popups.append(window)
        from .themes import apply_widget
        # A dialog can close before idle; register the command on its live root.
        self.root._root().after_idle(lambda: apply_widget(window) if window.winfo_exists() else None)
        from .app_lock import hide_locked_dialog
        hide_locked_dialog(self,window)
        return window, frame

    def field(self, frame, label, value='', emoji=False):
        variable = tk.StringVar(value=value)
        variable.label = ttk.Label(frame, text=tr(label))
        variable.label.pack(anchor='w', pady=(8, 3))
        if emoji:
            from .native_emoji import search_entry
            search_entry(frame,self,variable)
        else:
            variable.entry=ttk.Entry(frame,textvariable=variable);variable.entry.pack(fill='x')
        return variable

    def new_chat(self):
        if self.busy:
            return
        account, backend = self.ui_account, self.service.backend
        value = simpledialog.askstring(tr('Nuevo chat'), tr('Usuario (@nombre) o telefono (+prefijo):'), parent=self.root)
        if value and account == self.ui_account and backend is self.service.backend:
            self.resolve_and_open(value)

    def resolve_and_open(self, peer):
        # Busy grace can expire before Telegram replies. A new search or a
        # different account must never receive this result (including errors).
        account, backend = self.ui_account, self.service.backend
        request = self._resolve_request = object()
        def valid():
            return (self._resolve_request is request and account == self.ui_account
                    and backend is self.service.backend and not self.closed and not self.closing)
        self.call(backend.resolve_chat(peer), lambda chat: self.open_resolved(chat) if valid() else None,
                  tr('Cargando...'), lambda exc: self.show_error(exc) if valid() else None)

    def new_secret_chat(self):
        if self.busy:
            return
        value = simpledialog.askstring(tr('Nuevo chat secreto'), tr('Usuario (@nombre) o telefono (+prefijo):'), parent=self.root)
        if value:
            self.start_secret_chat(value.strip())

    def open_resolved(self, chat):
        if getattr(self, '_chat_only', False):
            if chat.id == self._pinned_peer:
                self.refresh()
            else:
                from .interface_windows import navigate_from_chat_window
                navigate_from_chat_window(self, chat=chat)
            return
        self._split_return = None
        if not any(c.id == chat.id for c in self.chats):
            self.chats.append(chat)
        self.notebook.select(self.chat_page)
        self.search.set('')
        self.folder_picker.current(0)
        self.render_chats()
        self.chat_list.selection_set(str(chat.id))
        self.choose_chat()

    def new_channel(self):
        from .desktop_community import create_community
        create_community(self,True)

    def new_supergroup(self):
        from .desktop_community import create_community
        create_community(self,False)

    def open_contacts(self):
        if self.busy:
            return
        account, backend = self.ui_account, self.service.backend
        def loaded(contacts):
            if (account, backend) != (self.ui_account, self.service.backend):
                return
            window, frame = self.dialog('Contactos', '560x660')
            if getattr(self, '_split', None):
                self._split.contact_window(window)
            # 1.4.0.1: search box. Filters by name, @username or phone; the
            # selection of hidden contacts is kept while the query changes.
            from .contact_search import contact_matches
            query = tk.StringVar(master=window)
            search_row = ttk.Frame(frame); search_row.pack(fill='x', pady=(0, 6))
            ttk.Label(search_row, text=tr('Search contacts')).pack(side='left', padx=(0, 6))
            search_entry = ttk.Entry(search_row, textvariable=query); search_entry.pack(side='left', fill='x', expand=True)
            from .advanced_features import feature_enabled
            from .desktop_discovery import install_birthdays
            install_birthdays(self, window, search_row)
            if feature_enabled(self, 'contact_list_details') and not self.demo:
                # 1.4 (Complex features, off by default): photo, activity and
                # Premium emoji status for every contact.
                from .contact_list_view import DetailedContacts
                listing = DetailedContacts(frame, self, contacts)
                shown = list(range(len(contacts)))
                def apply_filter(*_):
                    text = query.get()
                    listing.set_filter([index for index, person in enumerate(contacts) if contact_matches(person, text)])
                def selected_indices(): return list(listing.curselection())
            else:
                listing = CheckList(frame, selectmode='extended', exportselection=False,
                                     bg='#0e1b13', fg='#8cf5a6', selectbackground='#284f35')
                listing.pack(fill='both', expand=True)
                scrollbar = ttk.Scrollbar(frame, command=listing.yview)
                listing.configure(yscrollcommand=scrollbar.set)
                scrollbar.pack(side='right', fill='y')
                shown = list(range(len(contacts)))
                checked = set()
                def apply_filter(*_):
                    # Remember checks by contact, rebuild the visible rows.
                    checked.difference_update(shown[i] for i in range(len(shown)))
                    checked.update(shown[i] for i in listing.checked)
                    text = query.get()
                    shown[:] = [index for index, person in enumerate(contacts) if contact_matches(person, text)]
                    listing.delete(0, 'end'); listing.labels, listing.checked = [], set()
                    for row, index in enumerate(shown):
                        person = contacts[index]
                        listing.insert('end', utils.get_display_name(person) or str(person.id))
                        if index in checked: listing.toggle(row)
                for person in contacts:
                    listing.insert('end', utils.get_display_name(person) or str(person.id))
                def selected_indices():
                    # Checked contacts hidden by the current search still count.
                    visible = {shown[row] for row in listing.checked}
                    return sorted((checked - set(shown)) | visible)
            trace = query.trace_add('write', apply_filter)
            window.bind('<Destroy>', lambda event: query.trace_remove('write', trace) if event.widget is window else None, add='+')
            search_entry.focus_set()
            def selected_people():
                return [contacts[index] for index in selected_indices()]
            def cards(_=None):
                people = selected_people()
                if people:
                    from .contact_tools import open_contact_cards
                    open_contact_cards(self, [person.id for person in people])
                return 'break'
            def share():
                people = selected_people()
                if people:
                    from .contact_tools import share_contacts_dialog
                    share_contacts_dialog(self, people)
            listing.bind('<Double-Button-1>', cards)
            def chat():
                people = selected_people()
                if self.busy or not people: return
                person = people[0]
                self._split_return = None
                window.destroy()
                def resolved(chat):
                    if account == self.ui_account and backend is self.service.backend:
                        self.open_resolved(chat)
                self.call(backend.resolve_chat(person.id), resolved, tr('Cargando...'))
            def group():
                if self.busy: return
                selected = [person.id for person in selected_people()]
                if not selected:
                    messagebox.showinfo(APP_NAME, tr('Selecciona participantes en la lista.'), parent=window)
                    return
                title = simpledialog.askstring(tr('Nuevo grupo'), tr('Nombre del grupo:'), parent=window)
                if not title: return
                def created(result):
                    if window.winfo_exists(): window.destroy()
                    chat, missing = result
                    self.open_resolved(chat)
                    if missing:
                        messagebox.showinfo(APP_NAME, tr('Grupo creado; algunos usuarios no pudieron ser invitados.'), parent=self.root)
                self.call(self.service.backend.create_group(title, selected), created, tr('Creando grupo...'))
            def secret_chat():
                people = selected_people()
                if self.busy or not people: return
                person = people[0]
                window.destroy()
                self.start_secret_chat(person.id)
            ttk.Button(frame, text=tr('Abrir chat'), command=chat).pack(fill='x', pady=6)
            ttk.Button(frame, text=tr('Iniciar chat secreto'), command=secret_chat).pack(fill='x', pady=(0, 6))
            ttk.Button(frame, text=tr('Contact card'), command=cards).pack(fill='x')
            ttk.Button(frame, text=tr('Share contact'), command=share).pack(fill='x', pady=6)
            ttk.Button(frame, text=tr('Nuevo grupo con seleccionados'), command=group).pack(fill='x')
            ttk.Button(frame, text=tr('Añadir contacto'), command=lambda: self.add_contact_dialog(window)).pack(fill='x', pady=6)
            # Checkbox selection is independent of the Open chat action.
        self.call(self.service.backend.contacts(), loaded, tr('Cargando...'))

    def add_contact_dialog(self, previous=None):
        if self.busy: return
        if previous and previous.winfo_exists(): previous.destroy()
        window, frame = self.dialog('Añadir contacto', '500x400')
        first, last, phone = self.field(frame, 'Nombre'), self.field(frame, 'Apellidos'), self.field(frame, 'Telefono internacional')
        # 1.4, like the official apps: optionally also store the person in the
        # operating system's address book. Defaults to the account's sync setting.
        from .device_contacts import native_supported
        device = tk.BooleanVar(master=window, value=False)
        if native_supported() and not self.demo:
            from .contact_sync import load_state
            device.set(load_state(self.service.root, self.ui_account)['enabled'])
            ttk.Checkbutton(frame, text=tr('Also save to this device’s contacts'), variable=device).pack(fill='x', pady=(10, 0))
        def save():
            if self.busy: return
            values = (first.get(), last.get(), phone.get())
            store_on_device = bool(device.get())
            def saved(user):
                if window.winfo_exists(): window.destroy()
                self.status.set(tr('Contacto guardado.'))
                if store_on_device:
                    import asyncio
                    from .device_contacts import save_device_contact
                    self.worker.submit(asyncio.to_thread(save_device_contact, *values),
                        lambda _: self.status.set(tr('Contact saved on Telegram and on this device.')),
                        lambda error: self.show_error(error))
                self.open_contacts()
            self.call(self.service.backend.add_contact(*values), saved, tr('Guardando...'))
        ttk.Button(frame, text=tr('Guardar contacto'), command=save).pack(fill='x', pady=20)
        ttk.Button(frame, text=tr('Add by username'), command=lambda: self.add_username_contact(window)).pack(fill='x')

    def contact_info(self):
        self.show_contact_profile()

    def toggle_pin(self):
        if self.busy or self.active is None: return
        chat = next((c for c in self.chats if c.id == self.active), None)
        if chat:
            self.call(self.service.backend.pin(chat.id, not chat.pinned), lambda _: self.refresh(), tr('Guardando...'))

    def edit_profile(self):
        if self.busy: return
        from .customization_sync import label, sync_enabled
        from .profile_customization import apply_profile_identity, apply_profile_photo, clear_design, refresh_profile_photos
        account, backend = self.ui_account, self.service.backend
        def current():
            return account == self.ui_account and backend is self.service.backend
        def loaded(profile):
            if not current(): return
            window, frame = self.dialog('Mi perfil', '570x650')
            body = scrollable(frame)
            def valid():
                return current() and window.winfo_exists()
            if not self.demo:
                from .desktop_business import business_dialog
                ttk.Button(body, text=tr('Telegram Business'), command=lambda: business_dialog(self)
                           if valid() else None).pack(fill='x', pady=4)
                from .profile_tabs import choose_profile_music
                ttk.Button(body, text=tr('Add music'), command=lambda: choose_profile_music(
                    self, account, backend, valid)).pack(fill='x', pady=4)
            mode = tk.StringVar()
            def update_mode():
                mode.set(label('Name, biography and photo synchronize with Telegram.',
                    'Nombre, biografía y foto se sincronizan con Telegram.') if sync_enabled(self.preferences) else label(
                    'Local only: other people and devices keep seeing your Telegram profile.',
                    'Solo local: otras personas y dispositivos siguen viendo tu perfil de Telegram.'))
            update_mode()
            ttk.Label(body, textvariable=mode, wraplength=480).pack(fill='x', pady=8)
            if profile.get('local_profile_fields'):
                ttk.Label(body, text=label('This profile has local overrides.', 'Este perfil tiene cambios locales.'),
                          wraplength=480).pack(fill='x')
            first = self.field(body, 'Nombre', profile['first_name'])
            last = self.field(body, 'Apellidos', profile['last_name'])
            about = self.field(body, 'Biografia', profile['about'])
            def finished(_, photo_changed=False):
                if not valid(): return
                update_mode()
                self.status.set(tr('Perfil actualizado.'))
                if photo_changed:
                    refresh_profile_photos(self, account, profile['id'])
            def save():
                if valid() and not self.busy:
                    update_mode()
                    operation = backend.update_profile(first.get(), last.get(), about.get()) if self.demo else apply_profile_identity(
                        backend, first.get(), last.get(), about.get(), sync_enabled(self.preferences))
                    self.call(operation, finished, tr('Guardando...'))
            def save_username():
                if valid() and not self.busy:
                    self.call(backend.update_username(username.get()), finished, tr('Guardando...'))
            def photo():
                if self.busy or not valid(): return
                filename = filedialog.askopenfilename(parent=window, filetypes=[(tr('Imagenes'), '*.png *.jpg *.jpeg')])
                if filename and valid() and not self.busy:
                    update_mode()
                    operation = backend.update_photo(filename) if self.demo else apply_profile_photo(backend, filename, sync_enabled(self.preferences))
                    self.call(operation, lambda result: finished(result, photo_changed=True), tr('Guardando...'),timeout=None)
            def restore():
                if not valid() or self.busy: return
                had_photo = 'photo' in getattr(backend, 'local_profile_design', {})
                async def reset():
                    clear_design(backend)
                def done(_):
                    if valid():
                        finished(None, photo_changed=had_photo)
                        window.destroy()
                        self.edit_profile()
                self.call(reset(), done, tr('Guardando...'))
            ttk.Button(body, text=tr('Guardar nombre y biografia'), command=save).pack(fill='x', pady=12)
            ttk.Button(body, text=tr('Cambiar foto'), command=photo).pack(fill='x', pady=6)
            if not self.demo and profile.get('is_self') and profile.get('premium'):
                from .desktop_greeting import edit_intro
                ttk.Button(body, text=tr('Business introduction'),
                           command=lambda: edit_intro(self, profile, account, backend) if valid() else None).pack(fill='x', pady=6)
            if not self.demo:
                ttk.Button(body, text=label('Use Telegram profile · remove local overrides',
                    'Usar perfil de Telegram · quitar cambios locales'), command=restore).pack(fill='x', pady=6)
            ttk.Separator(body).pack(fill='x', pady=12)
            ttk.Label(body, text=label('Username · always synchronized with Telegram',
                'Nombre de usuario · siempre sincronizado con Telegram'), wraplength=480).pack(fill='x')
            username = self.field(body, 'Nombre de usuario', profile['username'])
            ttk.Label(body, text=label('This is your public address; it cannot be changed only on this device.',
                'Esta es tu dirección pública; no se puede cambiar solo en este dispositivo.'), wraplength=480).pack(fill='x')
            ttk.Button(body, text=tr('Cambiar nombre de usuario'), command=save_username).pack(fill='x', pady=6)
        self.call(backend.profile(), loaded, tr('Cargando...'))

    def dropped_files(self, filenames):
        if self.busy or self.active is None or self.stage != 'ready':
            self.status.set(tr('Primero elige un chat y espera a que termine la operacion.'))
            return
        self.prepare_attachments(filenames)

    def emoji_picker(self):
        if not self.busy and self.active is not None: self.native_emoji()

    def view_message_media(self, message, peer=None):
        if self.busy: return
        peer=self.active if peer is None else peer
        if message.media_kind == 'conference':
            return self.join_conference_message(message, peer=peer)
        if message.media_kind in ('poll','checklist','location','contact','gift','article'):
            return self.open_advanced_message(message,peer)
        from .menu_style import uses_system
        from .desktop_media_lifetime import export_blocked
        kind = {'audio': 'audio_player', 'voice': 'audio_player', 'video': 'video_player', 'gif': 'video_player',
                'video_note': 'video_player', 'image': 'image_viewer', 'photo': 'image_viewer'}.get(message.media_kind, 'file_viewer')
        from .custom_menus import handled
        if handled(kind, self, message, peer):
            return  # 1.5.2: the user's own viewer (menus/<kind>/menu.py)
        if uses_system(kind) and not export_blocked(message,self,peer) and not self.demo and hasattr(self, 'open_message_natively'):
            return self.open_message_natively(message, peer)  # 1.5.1 Settings › Menus
        if message.media_kind == 'audio': return self.play_message_audio(message,peer)
        if message.media_kind in ('video', 'gif', 'video_note'):
            from .media_gallery import open_chat_gallery
            return open_chat_gallery(self,message,peer)
        backend,account = self.service.backend,self.ui_account
        async def fetch():
            from .desktop_media_lifetime import source_message
            return await source_message(backend,peer,message.id)
        def ready(media):
            if account!=self.ui_account or backend is not self.service.backend:return
            self.media_dialog(media, message.filename, message.media_kind, message.text, message.size,message=message,peer=peer)
        self.call(fetch(), ready, tr('Cargando...'))

    def media_dialog(self, media, filename='', kind='file', caption='', size=0, story=None,*,message=None,peer=None,
                     story_item=None, viewed=None, story_name=None, story_portrait=None):
        backend,account = self.service.backend,self.ui_account
        window, frame = self.dialog('Visor de archivos', '560x340')
        from .contact_profile import ProfileRequests
        from .media_formats import preview_available,thumbnail_preview,download_name
        requests=ProfileRequests(self,window,account,backend)
        from .desktop_media_lifetime import ViewerMedia,export_blocked
        peer=self.active if peer is None else peer
        source=message if message is not None else media
        if story_item is not None:
            # A story and a chat message may share their positive Telegram ID.
            from types import SimpleNamespace
            expires = getattr(story_item, 'expire_date', None)
            source = SimpleNamespace(id=-story_item.id, media=media, noforwards=bool(story_item.noforwards),
                                     expires_at=expires.timestamp() if expires else None)
        blocked=export_blocked(source,self,peer) or export_blocked(media,self,peer)
        current_lease=[None];viewer_window=[None]
        window.bind('<Destroy>',lambda event:requests.close() if event.widget is window else None,add='+')
        def valid():return requests.valid()
        if story_name is not None:
            from .desktop_stories import story_author_button
            story_author_button(frame, requests, peer, story_name, story_portrait)
        else:
            ttk.Label(frame, text=filename or tr('Archivo adjunto'), wraplength=510).pack(anchor='w', pady=12)
        ttk.Label(frame, text=caption[:500], wraplength=510).pack(anchor='w')
        if size: ttk.Label(frame, text=f'{size:,} bytes', style='Muted.TLabel').pack(anchor='w', pady=8)
        from .desktop_composition import gif
        if message and gif(message) and not blocked and not self.demo and hasattr(message, 'media_kind'):
            from .desktop_cloud import show, title
            ttk.Button(frame, text=title('gif'), command=lambda: show(self, 'gif', peer,
                       initial={'message_id': message.id}) if valid() else None).pack(fill='x', pady=4)
        def preview():
            if not valid() or 'preview' in requests.jobs:return
            thumbnail = thumbnail_preview(media,kind) and (story_item is None or size > 64*1024*1024)
            if size > 64 * 1024 * 1024 and not thumbnail:
                self.show_error(ValueError(tr('Archivo demasiado grande para la vista previa. Guardalo primero.')))
                return
            if current_lease[0] is not None:current_lease[0].close()
            if viewer_window[0] is not None and viewer_window[0].winfo_exists():viewer_window[0].destroy()
            def expired():
                requests.reset()
                if viewer_window[0] is not None and viewer_window[0].winfo_exists():viewer_window[0].destroy()
            lease=current_lease[0]=ViewerMedia(self,window,account,backend,peer,getattr(source,'id',0),source,expired)
            try:lease.update(media)
            except PermissionError as error:lease.expire();self.show_error(error);return
            def loaded(path):
                if not valid():return
                lease.check()
                if story_item is None and not lease.restricted and not thumbnail and kind in ('image','photo') and __import__('tg_ascii.menu_style',fromlist=['x']).uses_system('image_viewer'):
                    from .native_open import open_with_system
                    lease.retain_copy()
                    open_with_system(path,filename,on_error=lambda error:self.worker.events.put((self.show_error,error)),
                        on_done=lambda:self.worker.events.put((lambda _:lease.release_copy(close=True),None)))
                    return
                try:
                    viewer = show_image(window, path, caption[:300], thumbnail, name=filename or None,
                                        on_error=lambda error:self.worker.events.put((self.show_error,error)))
                    viewer_window[0]=viewer;lease.attach(viewer);lease.viewed()
                    if story_name is not None:
                        story_author_button(viewer, requests, peer, story_name, story_portrait)
                    if lease.export_blocked:viewer._open_native=lambda:self.show_error(PermissionError(tr('Protected content')))
                    if window.winfo_exists(): window.grab_release()
                    self.popups.append(viewer)
                    if story is not None:
                        def displayed():
                            if valid() and lease.active() and not thumbnail:
                                self.call(backend.view_story(story), lambda _: viewed() if viewed else None,
                                          tr('Historia abierta.'))
                        viewer._first_frame = displayed
                except (ImportError, OSError, ValueError) as exc:
                    self.show_error(exc)
            requests.submit('preview',lease.download(media,thumbnail=thumbnail),loaded,self.show_error,timeout=None)
        def save():
            if not valid() or 'save' in requests.jobs:return
            if blocked:self.show_error(PermissionError(tr('Protected content')));return
            # A basename only: never trust a remote attachment's path.
            base = download_name(media,filename)
            destination = filedialog.asksaveasfilename(parent=window, initialfile=base)
            if destination and valid():
                from .desktop_downloads import enqueue
                enqueue(self,message,peer,Path(destination),media=media,filename=base,
                        done=lambda _:self.status.set(tr('Archivo guardado.')))
        if preview_available(media,kind,filename):
            ttk.Button(frame, text=tr('Ver imagen / vista previa'), command=preview).pack(fill='x', pady=12)
        ttk.Button(frame, text=tr('Guardar archivo como...'), command=save,state='disabled' if blocked else 'normal').pack(fill='x', pady=6)
        if story_item is not None:
            preview()

    def build_story_tab(self):
        from .advanced_features import feature_enabled
        if not feature_enabled(self,'stories'):
            self.stories_loaded=False;self.story_records=[]
            ttk.Label(self.story_page,text=tr('Las historias están desactivadas. Puedes activarlas en Funciones complejas.'),wraplength=520).pack(fill='x',pady=20)
            ttk.Button(self.story_page,text=tr('Funciones complejas'),command=self.complex_settings).pack(anchor='w')
            return
        from .desktop_stories import StoriesTab
        self.stories_tab = StoriesTab(self, self.story_page)
        self.stories_loaded = False
        self.story_records = []
        def selected(_):
            if self.notebook.select()==str(self.chat_page):self.adapt_chat_layout()
            else:self.viewport.minimum=(440,420);self.viewport.fit_content()
            if self.notebook.select() == str(self.story_page) and (not self.stories_tab.loaded or self.stories_tab.account != self.ui_account) and not self.busy:
                self.load_stories()
        self.notebook.bind('<<NotebookTabChanged>>', selected, add='+')

    def load_stories(self):
        tab = getattr(self, 'stories_tab', None)
        if tab is not None:
            tab.load()

    def open_story(self, event=None):
        tab = getattr(self, 'stories_tab', None)
        if tab is not None:
            tab.view()


def account_label(app, key, default=None):
    """1.5.4: the alias chosen in this window's settings, else Telegram's name."""
    owner = getattr(app, '_linked_owner', None) or app
    values = getattr(getattr(owner, 'preferences', None), 'values', None)
    aliases = values.get('account_aliases') if isinstance(values, dict) else None
    labels = getattr(getattr(app, 'service', None), 'labels', {}) or {}
    return (aliases or {}).get(key) or labels.get(key, tr('Cuenta') if default is None else default)
