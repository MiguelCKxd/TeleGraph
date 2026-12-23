from .action_menus import action_text, arrange
from .timestamps import message_time
"""Modern interaction layer. Captures account/peer before every asynchronous action."""
from pathlib import Path
import asyncio
from datetime import datetime, timedelta, timezone
import time
import uuid
import tkinter as tk
from tkinter import ttk
from .desktop_actions import DesktopActions
from .app_dialogs import Choice, CheckList, scrollable, filedialog, messagebox
from .i18n import tr
from .preferences import read_json, write_json
from .ui_work import bind_text_action

def _avatar_slot(parent):
    """Keep title and history fixed while the 40 px profile picture arrives."""
    slot = ttk.Frame(parent, width=42, height=42)
    slot.pack(side='left', padx=(0, 8))
    slot.pack_propagate(False)
    picture = ttk.Label(slot, anchor='center')
    picture.pack(fill='both', expand=True)
    return picture


class PendingPage(list):
    """Per-request journal. Cancelled or superseded callbacks release their records."""
    def __init__(self, view, account, peer):
        from weakref import WeakValueDictionary
        super().__init__()
        self.account, self.peer = account, peer
        if not hasattr(view, '_pending_pages'):
            view._pending_pages = WeakValueDictionary()
        view._pending_pages[id(self)] = self

    def reconcile(self, rows):
        from .telegram_extras import reconcile_history
        return reconcile_history(rows, self, self.peer)


ART_TIMEOUT = 60
EMOJI_CONCURRENCY = 4


from .interactions import DesktopInteractions
from .desktop_bot_buttons import DesktopBotButtons
from .resources import cache_entries, network_slots
from .preferences import animated_emoji_enabled


_LOCAL_MINUTE = '%Y-%m-%d %H:%M'
_REPEAT = ((0, 'Never'), (1, 'Every day'), (7, 'Every week'), (14, 'Every two weeks'),
           (30, 'Every month'), (91, 'Every three months'), (182, 'Every six months'), (365, 'Every year'))


def _time_field(frame, initial):
    ttk.Label(frame, text=tr('Local date and time (YYYY-MM-DD HH:MM)'), wraplength=420).pack(fill='x')
    entry = ttk.Entry(frame)
    entry.insert(0, initial.astimezone().strftime(_LOCAL_MINUTE))
    entry.pack(fill='x', pady=8)
    return entry


def date_dialog(app, previous, apply):
    stamp, _, flags = str(previous or '').partition(':')
    initial = datetime.fromtimestamp(int(stamp), timezone.utc) if stamp else datetime.now()
    window, frame = app.dialog('Date', '460x270')
    value = _time_field(frame, initial)
    def save():
        try:
            if previous and value.get() == initial.astimezone().strftime(_LOCAL_MINUTE):
                window.destroy()
                return
            date = datetime.strptime(value.get().strip(), _LOCAL_MINUTE).astimezone()
            if date.timestamp() < 0 or date.timestamp() > time.time() + 1098 * 86400:
                raise ValueError
        except (ValueError, OverflowError, OSError):
            return messagebox.showerror(tr('Date'), tr('Invalid text formatting.'), parent=window)
        if apply(str(int(date.timestamp())) + (':' + flags if flags else '')):
            window.destroy()
    ttk.Button(frame, text=tr('Save' if previous else 'Add date'), command=save).pack(fill='x', pady=4)
    if previous:
        ttk.Button(frame, text=tr('Remove date'), command=lambda: apply() and window.destroy()).pack(fill='x', pady=4)
    ttk.Button(frame, text=tr('Cancel'), command=window.destroy).pack(fill='x', pady=4)


async def _submit_reminder(backend, peer, when, days, silent, *, message=None, text='', formats=(), custom=(),
                           reply=None, current=lambda: True):
    # This operation always targets Saved Messages. Never enqueue an ambiguous
    # write or convert a past schedule into an immediate send on reconnection.
    from telethon import functions, types
    from .secret_chats import is_secret_peer
    from .message_tools import formatted_entities
    if not current() or days not in dict(_REPEAT) or type(silent) is not bool or not peer or is_secret_peer(peer):
        raise ValueError(tr('Invalid reminder.'))
    if days and not await asyncio.wait_for(backend.premium_enabled(), 20):
        raise ValueError(tr('Repeating reminders require Telegram Premium.'))
    client = backend.client
    if message is not None:
        if not 0 < message < 2**31:
            raise ValueError(tr('Invalid reminder.'))
        origin = await asyncio.wait_for(client.get_input_entity(peer), 15)
    elif peer != getattr(client, '_self_id', None) or not text.strip() or len(text.encode('utf-16-le')) // 2 > 4096:
        raise ValueError(tr('Invalid reminder.'))
    if not current() or not time.time() + 15 <= int(when.timestamp()) < 2**31 - 2:
        raise ValueError(tr('Choose a later time.'))
    params = dict(schedule_date=when.astimezone(timezone.utc), schedule_repeat_period=days * 86400 or None, silent=silent)
    if message is not None:
        request = functions.messages.ForwardMessagesRequest(from_peer=origin, id=[message], to_peer=types.InputPeerSelf(), **params)
    else:
        request = functions.messages.SendMessageRequest(peer=types.InputPeerSelf(), message=text,
            entities=formatted_entities(text, formats, custom),
            reply_to=types.InputReplyToMessage(reply) if reply else None, **params)
    result = await asyncio.wait_for(client(request), 40)
    for update in getattr(result, 'updates', ()):
        if isinstance(update, types.UpdateNewScheduledMessage):
            return update.message.id
    raise ValueError(tr('Check your reminders in Saved Messages.'))


def reminder_dialog(app, *, message=None, initial=None, draft=False, after=None):
    account, peer, backend = app.ui_account, app.active, app.service.backend
    window, frame = app.dialog('Reminder', '480x420')
    note = None
    if message is None and not draft:
        ttk.Label(frame, text=tr('Message')).pack(anchor='w')
        note = tk.Text(frame, height=4, wrap='word')
        note.pack(fill='x', pady=4)
        note.focus_set()
    soon = datetime.now().astimezone() + timedelta(minutes=5)
    value = _time_field(frame, initial if initial and initial.timestamp() >= time.time()+75 else soon)
    ttk.Label(frame, text=tr('Repeat')).pack(anchor='w')
    repeat = ttk.Combobox(frame, values=[tr(label) for _,label in _REPEAT], state='readonly')
    repeat.current(0)
    repeat.pack(fill='x', pady=4)
    silent = ttk.Checkbutton(frame, text=tr('Send without sound'))
    silent.pack(anchor='w', pady=4)
    def current():
        return (not getattr(app, 'closed', False) and app.ui_account == account and app.active == peer
                and app.service.backend is backend and (not hasattr(app, 'valid') or app.valid()))
    def snapshot():
        return dict(text=app.editor.get('1.0', 'end-1c'), formats=app.snapshot_formats(),
                    custom=app.snapshot_custom(), reply=getattr(app, 'reply_drafts', {}).get((account, peer)))
    def submit():
        if app.busy or not current(): return
        from .messaging_features import parse_schedule
        try: when = parse_schedule(value.get())
        except ValueError as exc:
            return messagebox.showerror(tr('Reminder'), str(exc), parent=window)
        if message is not None:
            row = next((item for item in app.messages if item.id == message.id), None)
            if row is None or row.protected or row.edited_at != message.edited_at:
                return messagebox.showerror(tr('Reminder'), tr('Invalid reminder.'), parent=window)
            options = dict(message=message.id)
        elif draft:
            if app.attachment: return
            options = snapshot()
        else:
            options = dict(text=note.get('1.0', 'end-1c'))
        if not message and not options['text'].strip():
            return messagebox.showerror(tr('Reminder'), tr('Invalid reminder.'), parent=window)
        save.configure(state='disabled')
        def completed(_):
            if window.winfo_exists(): window.destroy()
            if not current(): return
            if draft and not app.attachment and snapshot() == options:
                app.stop_typing()
                for name in ('format_drafts', 'rich_drafts', 'reply_drafts'):
                    getattr(app, name, {}).pop((account, peer), None)
                app.drafts.pop(peer, None)
                app.editor.delete('1.0', 'end')
                app.editor.edit_reset()
                app.format_tags = {}
                app.update_reply()
                app.draft_manager.sent(account, peer)
            app.status.set(tr('You created a reminder in Saved Messages.'))
            if after: after()
        def failed(exc):
            if save.winfo_exists(): save.configure(state='normal')
            if current(): app.show_error(exc)
        app.call(_submit_reminder(backend, peer, when, _REPEAT[repeat.current()][0], silent.instate(['selected']),
                                  current=current, **options), completed, tr('Saving...'), failure=failed)
    save = ttk.Button(frame, text=tr('Create a reminder'), command=submit)
    save.pack(fill='x', pady=5)
    ttk.Button(frame, text=tr('Cancel'), command=window.destroy).pack(fill='x', pady=4)


def _calendar_text(date):
    def stamp(value): return value.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    return '\r\n'.join(('BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//TeleGraph//Reminder//EN',
        'BEGIN:VEVENT', 'UID:' + stamp(date) + '@telegraph.local', 'DTSTAMP:' + stamp(datetime.now(timezone.utc)),
        'DTSTART:' + stamp(date), 'DTEND:' + stamp(date + timedelta(hours=1)), 'SUMMARY:TeleGraph',
        'END:VEVENT', 'END:VCALENDAR', ''))


def date_actions(app, message, argument):
    from .app_dialogs import popup_menu
    from .bubbles import format_date_label
    from .chat_capabilities import chat_capabilities
    from .native_open import launch
    import tempfile
    account, peer = app.ui_account, app.active
    date = datetime.fromtimestamp(int(argument.partition(':')[0]), timezone.utc)
    def current():
        if (app.ui_account, app.active) != (account, peer): return False
        return any(item.id == message.id and not item.protected and item.edited_at == message.edited_at for item in app.messages)
    def copy():
        if not current(): return
        app.root.clipboard_clear()
        app.root.clipboard_append(format_date_label(argument, '', full=True))
        app.status.set(tr('Date copied to clipboard.'))
    def calendar():
        try:
            folder = tempfile.TemporaryDirectory(prefix='telegraph-calendar-')
            app.media_temps.append(folder)
            path = Path(folder.name) / 'TeleGraph.ics'
            path.write_bytes(_calendar_text(date).encode('utf-8'))
            launch(path)
        except OSError as exc: app.show_error(exc)
    actions = [(tr('Add to calendar'), calendar)]
    if current():
        actions.insert(0, (tr('Copy date'), copy))
        if not app.demo and chat_capabilities(app, peer).allows_message('forward', message):
            actions.append((tr('Create a reminder'), lambda: current() and reminder_dialog(app, message=message, initial=date)))
    popup_menu(app.root, actions)


def privacy_global_fields(premium, config, settings):
    """Account/config-gated controls; existing flags can always be turned off."""
    fields = {'hide_read_marks': 'Hide read time'}
    for key, label, flag in (
            ('archive_and_mute_new_noncontact_peers', 'Archive and mute new non-contacts', 'autoarchive_setting_available'),
            ('new_noncontact_peers_require_premium', 'Require Premium for new non-contacts', 'new_noncontact_peers_require_premium_without_ownpremium')):
        if premium or config.get(flag) is True or getattr(settings, key, False) is True:
            fields[key] = label
    return fields


def _keep_end_on_resize(self,last):
    """A chat shown up to its last message stays there when the view gets
    shorter (reply bar, attachments, a taller composer, a smaller window):
    Tk keeps the top edge and the newest message used to be cut off."""
    view=getattr(self,'bubble_view',None) if getattr(self,'_canvas_chat_view',False) else getattr(self,'history',None)
    root=getattr(self,'root',None)
    if view is None or root is None:return
    try:height=view.winfo_height()
    except (tk.TclError,AttributeError):return
    at_end=float(last)>=1.0
    previous=getattr(view,'_end_state',None)
    if previous is not None and previous[0]!=height and previous[1] and not at_end:
        view._end_state = state = (height, True)
        def scope():
            return (getattr(self, 'ui_account', None), getattr(self, 'active', None),
                    getattr(self, '_history_request_token', None))
        visit = scope()
        def settle():
            try:
                if visit == scope() and view._end_state is state and view.winfo_exists():
                    view.yview_moveto(1)
            except tk.TclError:pass
        root.after_idle(settle)
        return
    view._end_state=(height,at_end)


def _retry_older_later(self,delay=0.6):
    """Someone waiting at the top of a chat gets the older page once the
    app is free again, without having to scroll once more."""
    if getattr(self,'_older_retry_timer',None) is not None or self.demo:return
    scope=(self.ui_account,self.active)
    def again():
        self._older_retry_timer=None
        if (self.ui_account,self.active)!=scope or getattr(self,'closed',False):return
        view=self.bubble_view if getattr(self,'_canvas_chat_view',False) else self.history
        try:at_top=float(view.yview()[0])<.01 and view.winfo_ismapped()
        except tk.TclError:return
        if at_top and getattr(self,'_allow_history_load',False):self.load_older()
    root=getattr(self,'root',None)
    if root is None:return
    try:self._older_retry_timer=root.after(max(100,int(delay*1000)),again)
    except tk.TclError:self._older_retry_timer=None


class DesktopModern(DesktopBotButtons, DesktopInteractions, DesktopActions):
    def init_modern(self):
        self.message_palettes={}; self.palette_pending=set(); self.reply_cache={}; self.reply_pending=set()
        self.wallpaper_path=None; self.media_requests={}; self.presence_last={}; self.typing_last={}
        self.wallpapers_file=self.preferences.path.parent/'wallpapers.json'
        owner = getattr(self, '_linked_owner', None)
        self.wallpapers = owner.wallpapers if owner is not None else {} if self.demo else read_json(self.wallpapers_file,{})
        self._preview_only=False; self._header_key=None; self._search_timer=None; self._typing_stop=None
        if owner is None:
            self.root.after(1000,self.presence_tick)

    def setup_actions(self,sidebar,conversation):
        super().setup_actions(sidebar,conversation)
        self._header_key=None
        # Existing buttons are placed above the history, and bot-only controls start hidden.
        row=self.action_row
        row.pack_forget()
        from .scrolling import FlowFrame
        self.bot_row=FlowFrame(conversation)
        self.bot_buttons={}
        for label,widget in self.action_buttons.items():
            if label in ('Bot commands','Open Mini App'):
                widget.destroy()
                button=ttk.Button(self.bot_row,text=tr(label),command=self.commands_menu if label=='Bot commands' else self.open_bot_app)
                button.flow_hidden=True; self.bot_buttons[label]=button
        from .bubbles import BubbleView
        self.bubble_view=BubbleView(self.history_canvas,self,bg='#08100c')
        self.conversation_scroll_panel=conversation
        conversation._scroll_target=self.history
        if sidebar is not None:
            sidebar._scroll_target=self.chat_list
        self.history_bar.configure(command=self.scroll_messages)
        self.bubble_view.configure(yscrollcommand=self.scroll_position)
        self.history.configure(yscrollcommand=self.scroll_position)
        self.down_button=ttk.Button(self.history_canvas,text='↓',width=3,command=self.latest_messages)
        from .reaction_navigation import ReactionNavigator
        self.reaction_nav = ReactionNavigator(self, self.history_canvas)
        from .desktop_poll_votes import PollNavigator
        self.poll_nav = PollNavigator(self, self.history_canvas)
        from .desktop_mentions import MentionNavigator
        self.mention_nav = MentionNavigator(self, self.history_canvas)
        self.header_details=ttk.Frame(conversation); self.header_details.pack(fill='x',before=self.history_canvas,pady=(0,4))
        self.header_avatar = _avatar_slot(self.header_details)
        self.chat_title_label.pack_forget()
        names=ttk.Frame(self.header_details); names.pack(side='left',fill='x',expand=True)
        from .desktop_alignment import explicit, physical_anchor
        header_alignment = explicit(self.preferences.values, 'align_chat_header')
        name_row=ttk.Frame(names)
        header_anchor = physical_anchor(name_row, header_alignment)
        name_row.pack(anchor=header_anchor)
        self.header_name=ttk.Label(name_row,textvariable=self.title,width=22,anchor=header_anchor,cursor='hand2')
        physical_anchor(self.header_name, header_alignment)
        self.header_name.pack(side='left')
        from .desktop_saved import in_saved, title_clicked
        def header_action(event):
            if event.widget is self.header_name:
                title_clicked(self)
            elif in_saved(self):
                self.show_contact_profile()
            return 'break'
        self.header_name.configure(takefocus=True)
        for binding in ('<ButtonRelease-1>', '<Return>', '<space>'):
            self.header_name.bind(binding, header_action)
            self.header_avatar.bind(binding, header_action)
        self.header_status_emoji=ttk.Label(name_row); self.header_status_emoji.pack(side='left',padx=6)
        self.activity=tk.StringVar()
        activity_label = ttk.Label(names,textvariable=self.activity,style='Muted.TLabel')
        activity_label.pack(anchor=physical_anchor(activity_label, header_alignment))
        self.pinned_button=ttk.Button(self.header_details,text='⋯',width=3,command=self.chat_tools_menu)
        self.pinned_button.pack(side='right',before=self.header_avatar.master)
        # Modern hides action_row: call controls must belong to the visible
        # conversation header. Reuse the capability-aware attribute names.
        for name, title, video in (('video_call_button', 'Video call', True),
                                   ('call_button', 'Call', False)):
            previous = getattr(self, name, None)
            if previous is not None:
                previous.destroy()
            button = ttk.Button(self.header_details, text=tr(title),
                                command=lambda v=video: self.start_call(video=v))
            button.pack(side='right')
            setattr(self, name, button)
            self.action_buttons[title] = button
        # 5.1.1: search inside the chat from its header (Ctrl+F / ⌘F), as in Telegram Desktop.
        ttk.Button(self.header_details, text=tr('Search'), command=self.search_chat).pack(side='right')
        from .desktop_list_heading import chat_gradient
        chat_gradient(self, self.header_details)
        from .desktop_chat_search import install as install_chat_search
        install_chat_search(self, conversation, self.header_details)
        if sidebar is not None:
            from .desktop_discovery import install_filters
            install_filters(self)
            self.search.trace_add('write',lambda *_:self.schedule_global_search())
            self.global_results=ttk.Treeview(sidebar,show='tree',height=5,selectmode='browse')
            self.global_results.bind('<Double-Button-1>',lambda _:self.open_search_result())
            self.global_results.bind('<Return>',lambda _:self.open_search_result())
            self.search_records={}
            self.search_offset=None
            self.search_more=ttk.Button(sidebar,text=tr('More'),
                                        command=lambda:self.run_global_search(self.search_offset is not None))
            if not self.demo:
                from .desktop_cloud import title, show
                self._public_posts = ttk.Button(sidebar, text=title('posts'),
                    command=lambda: show(self, 'posts', prefill=self.search.get().strip()))
        self.editor.bind('<KeyRelease>',self.typing_changed,add='+')
        self.editor.bind('<<Paste>>',lambda _:self.root.after_idle(self.typing_changed),add='+')
        self.setup_interactions()
        self.setup_bot_keyboard(conversation)

    def scroll_messages(self,*args):
        target=self.bubble_view if getattr(self,'_canvas_chat_view',self.preferences.values['bubbles']) else self.history
        target.yview(*args)
    def scroll_position(self,first,last):
        self.history_bar.set(first,last)
        _keep_end_on_resize(self,last)
        canvas=getattr(self,'bubble_view',None)
        if canvas is not None:
            from .interface_background import pin_canvas_background
            pin_canvas_background(canvas)
        if hasattr(self,'down_button'):
            from .scrolling import near_bottom
            view=getattr(self,'bubble_view',None) if getattr(self,'_canvas_chat_view',False) else getattr(self,'history',None)
            if float(last)<1.0 and not near_bottom(view): self.down_button.place(relx=1,rely=1,x=-28,y=-12,anchor='se')
            else: self.down_button.place_forget()
        if hasattr(self, 'reaction_nav') and self.reaction_nav.count:
            self.reaction_nav.sync()
        if hasattr(self, 'poll_nav') and self.poll_nav.count:
            self.poll_nav.sync()
        if hasattr(self, 'mention_nav') and self.mention_nav.count:
            self.mention_nav.sync()
        if float(first)<.01 and getattr(self,'_allow_history_load',False): self.load_older()
        if hasattr(self,'preview_cache'):
            from .read_visibility import schedule
            schedule(self)
    def latest_messages(self):
        if not self.demo and getattr(self,'_jumped',False):
            account,peer,backend=self.ui_account,self.active,self.service.backend
            visit = getattr(self, '_history_request_token', None)
            jump = getattr(self, '_jump_request', None)
            scope = (account, peer, backend, visit, jump)
            if getattr(self, '_latest_loading', None) == scope: return
            self._latest_loading = scope
            changes = PendingPage(self, account, peer)
            def finish():
                if self._latest_loading is not scope:
                    return False
                self._latest_loading = None
                return ((account, peer) == (self.ui_account, self.active) and backend is self.service.backend
                        and visit is getattr(self, '_history_request_token', None)
                        and jump is getattr(self, '_jump_request', None)
                        and not getattr(self, 'closed', False) and not getattr(self, 'closing', False)
                        and getattr(self, '_jumped', False))
            def loaded(items):
                if not finish(): return
                self.messages = changes.reconcile(items)
                self._jumped=False; self.render_messages(True)
            def failed(exc):
                if finish(): self.show_error(exc)
            self.call(backend.history(peer),loaded,tr('Loading...'),failed)
        elif getattr(self,'_canvas_chat_view',self.preferences.values['bubbles']): self.bubble_view.yview_moveto(1)
        else: self.history.see('end')
    def retry_older_later(self,delay=0.6):
        _retry_older_later(self,delay)
    def load_older(self):
        if self.demo or not self.messages or getattr(self, '_saved_browser', None) is not None: return
        if self.busy: _retry_older_later(self); return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        # While a chat opens on its saved messages, its fresh history replaces
        # them: an older page fetched meanwhile would be dropped.
        if getattr(self,'_history_loading',None)==(account,peer): _retry_older_later(self); return
        visit=getattr(self,'_history_request_token',None)
        scope=(account,peer,backend,visit)
        if getattr(self,'_older_scope',None)!=scope:
            previous=getattr(self,'_older_job',None)
            if previous is not None:previous.cancel()
            self._older_scope=scope;self._older_pending=False;self._older_retry_at=0
        if getattr(self,'_older_pending',False):return
        # After a failed page (offline, rate limit) every scroll event at the
        # top used to repeat the request immediately. Back off briefly instead.
        wait=getattr(self,'_older_retry_at',0)-time.monotonic()
        if wait>0: _retry_older_later(self,wait); return
        before=min(m.id for m in self.messages)
        if getattr(self,'_oldest_loaded',None)==(account,peer,before): return
        self._older_pending=True
        token=self._older_token=object()
        changes = PendingPage(self, account, peer)
        def current():
            return (token is self._older_token and (account,peer)==(self.ui_account,self.active)
                    and backend is self.service.backend and visit is getattr(self,'_history_request_token',None)
                    and not getattr(self,'closed',False) and not getattr(self,'closing',False))
        def loaded(items):
            if not current():return
            self._older_pending=False;self._older_job=None
            if not items: self._oldest_loaded=(account,peer,before); return
            self.messages=changes.reconcile(items + self.messages)
            # Both views keep the message being read in place (no half-screen
            # jump in the text view, no jump at all if the user scrolled away).
            self.render_messages(False)
        def failed(exc):
            if not current():return
            self._older_pending=False;self._older_job=None
            from .flood_control import FLOOD_ERRORS,wait_seconds
            delay=wait_seconds(exc) if isinstance(exc,FLOOD_ERRORS) else 3
            self._older_retry_at=time.monotonic()+min(delay,60)
        self._older_job=self.worker.submit(backend.older_messages(peer,before),loaded,failed)

    def update_modern_view(self,follow):
        key = (self.ui_account, self.active)
        opening = key != self._header_key
        from .interface_background import chat_backdrop
        from .visual_effects import text_effects_enabled
        from .line_breaking import needs_canvas, apply_text_widget
        canvas_view=self.preferences.values['bubbles'] or bool(chat_backdrop(self)) or text_effects_enabled(self.preferences.values) or needs_canvas(self.preferences.values)
        if not canvas_view:apply_text_widget(self,self.history)
        self._canvas_chat_view=canvas_view
        self.refresh_bot_keyboard()
        self.conversation_scroll_panel._scroll_target=self.bubble_view if canvas_view else self.history
        self.ensure_message_accents()
        self._allow_history_load=False
        if canvas_view:
            self.history.pack_forget(); self.bubble_view.pack(fill='both',expand=True)
            self.bubble_view.render(self.messages,follow)
        else:
            self.bubble_view.pack_forget(); self.history.pack(fill='both',expand=True,padx=4,pady=4)
        self.root.after_idle(lambda:setattr(self,'_allow_history_load',True))
        if opening:
            self._header_key=key; self.stop_typing(); self.refresh_header()

    def refresh_header(self):
        self.update_chat_capabilities()
        if hasattr(self,'bot_row'):
            self.bot_row.pack_forget()
            for button in self.bot_buttons.values():
                button.flow_hidden=True;button.pack_forget();button.place_forget()
        if self.demo or self.active is None or not hasattr(self,'header_avatar'): return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        widget=self.header_avatar
        avatar_token=widget._avatar_request=object()
        from .desktop_saved import in_saved
        saved = in_saved(self)
        self.header_base_status = ''
        self._presence_revision = None
        timer = getattr(self, '_activity_timer', None)
        if timer is not None:
            self.root.after_cancel(timer)
            self._activity_timer = None
        self.activity.set(''); widget.image=None
        widget.configure(image='', text='★' if saved else '', takefocus=saved,
                         cursor='hand2' if saved else '')
        self.header_status_emoji.configure(image='', text=''); self.header_status_emoji.image=None
        self.header_status_emoji._emoji_request=object()
        def loaded(info):
            if not avatar_current():return
            from .telegram_actions import peer_activity
            status=peer_activity(info['activity_entity'],self.preferences.values.get('show_seconds',False)) if info.get('activity_entity') is not None else info['status']
            if self._presence_revision is None:
                self.header_base_status = status
                if getattr(self, '_activity_timer', None) is None:
                    self.activity.set(status)
            for label,enabled in [('Bot commands',bool(info['commands'])),('Open Mini App',info['mini'])]:
                self.bot_buttons[label].flow_hidden=not enabled
                if enabled:self.bot_buttons[label].pack(side='left',padx=2)
            if info['commands'] or info['mini']:self.bot_row.pack(fill='x',before=self.editor,pady=2)
            self.bot_row.arrange()
            if info['emoji']:
                self.header_status_emoji._status_badge = True
                self.label_emoji(self.header_status_emoji,info['emoji'],account,backend)
        def avatar_current():
            return ((account,peer)==(self.ui_account,self.active) and backend is self.service.backend
                    and bool(widget.winfo_exists()) and widget is self.header_avatar and widget._avatar_request is avatar_token)
        def avatar(path):
            if path and avatar_current():
                def painted(photo):widget.image=photo;widget.configure(image=photo or '')
                self.request_photo(path,(40,40),painted,owner=widget,valid=avatar_current)
        self.worker.submit(backend.chat_header(peer),loaded,lambda _:None)
        # Reuse the dialog's immutable photo id and cache. No get_entity just
        # to rediscover an avatar that the chat list has already requested.
        chat = getattr(self, '_chat_by_id', {}).get(peer)
        entity = getattr(chat, 'entity', None)
        path = self.preview_dir / f'{account}-{peer}-header.jpg'
        self.worker.submit(backend.avatar(peer, path, entity=entity), avatar, lambda _:None)

    def fetch_art(self,key,operation,done,valid=None):
        from .media_retry import failed_recently,remember_failure,clear_failure,retry_visible_art,clear_art_retry
        if valid is not None:
            callback=done
            def done(path):
                try:
                    if valid():callback(path)
                except tk.TclError:pass
            done.media_valid=valid
        if key in self.preview_cache:
            path=self.preview_cache[key]
            self.root.after_idle(lambda:done(path)); return
        if failed_recently(self,key):
            retry_visible_art(self,key,operation,[done]);done(None);return
        if key in self.media_requests: self.media_requests[key].append(done); return
        self.media_requests[key]=[done]
        def loaded(path):
            if path:
                clear_failure(self,key)
                clear_art_retry(self,key)
                self.preview_cache[key]=path
                while len(self.preview_cache)>cache_entries(512):self.preview_cache.pop(next(iter(self.preview_cache)))
            else:
                remember_failure(self,key)
            listeners=self.media_requests.pop(key,[])
            if not path:retry_visible_art(self,key,operation,listeners)
            for callback in listeners:
                try:callback(path)
                except tk.TclError:pass  # Another view may have been closed during delivery.
        def failed(_):
            remember_failure(self,key)
            listeners=self.media_requests.pop(key,[])
            retry_visible_art(self,key,operation,listeners)
            for callback in listeners:
                try:callback(None)
                except tk.TclError:pass
        async def bounded():
            # A silent connection must not hold an art slot forever (1.4.1).
            # Create it only after the worker starts this wrapper. Cancelling
            # before start must not leave an inner coroutine unawaited.
            return await asyncio.wait_for(operation(),ART_TIMEOUT)
        self.worker.submit(bounded(),loaded,failed)

    def emoji_art(self,document,account,backend,callback,valid=None):
        async def fetch():
            standard=getattr(self,'_standard_emoji_documents',{}).get((account,document))
            docs=[standard] if standard else await backend.custom_emoji_documents([document])
            if not docs: return None
            from collections import OrderedDict
            from .telegram_extras import emoji_attribute
            attribute=emoji_attribute(docs[0])
            colors=getattr(self,'_emoji_text_color',None)
            if colors is None:colors=self._emoji_text_color=OrderedDict()
            colors[(account,document)]=(bool(getattr(attribute,'text_color',False)),
                getattr(getattr(attribute, 'stickerset', None), 'id', None) in (773947703670341676, 2964141614563343))
            colors.move_to_end((account,document))
            while len(colors)>512:colors.popitem(last=False)
            from .animation import emoji_file
            if not hasattr(self,'_emoji_slots'):self._emoji_slots=asyncio.Semaphore(__import__('tg_ascii.resources',fromlist=['x']).network_slots(EMOJI_CONCURRENCY))
            async with self._emoji_slots:return await emoji_file(self,docs[0],account,backend)
        key = (account, 'emoji', document, animated_emoji_enabled(self.preferences.values))
        # Image and document metadata use separate bounded caches. If only
        # the file survived, recover its flags before painting the first frame.
        if (account, document) not in getattr(self, '_emoji_text_color', {}):
            getattr(self, 'preview_cache', {}).pop(key, None)
        self.fetch_art(key,fetch,callback,valid=valid)
    def label_emoji(self,widget,document,account,backend,*,open_pack_on_click=True):
        token=widget._emoji_request=object()
        def current():return widget.winfo_exists() and account==self.ui_account and widget._emoji_request is token and (backend is None or backend is self.service.backend)
        def open_pack(_=None):
            if current() and not getattr(self,'busy',False):self.show_document_pack(document)
            return 'break'
        widget.configure(cursor='hand2',takefocus=True)
        status = vars(widget).get('_status_badge')
        if status:
            from .appearance import status_accent
            widget.configure(image='', text='★', foreground=status_accent(self.preferences.values))
        if open_pack_on_click:
            for event in ('<ButtonRelease-1>','<Return>','<space>'):widget.bind(event,open_pack)
        def done(path):
            if path and current():
                def painted(photo):
                    if not current():
                        return
                    widget.image = photo
                    widget.configure(image=photo or '')
                tint = self.status_tint(document, account) if status else self.emoji_tint(document,account)
                self.request_photo(path,(20,20),painted,owner=widget,tint=tint,valid=current)
        self.emoji_art(document,account,backend,done,valid=current)

    def status_tint(self, document, account):
        from .appearance import status_accent
        flags = getattr(self, '_emoji_text_color', {}).get((account, document))
        if (any(flags) if isinstance(flags, tuple) else flags):
            return status_accent(self.preferences.values)

    def emoji_tint(self,document,account,color=None):
        flags = getattr(self, '_emoji_text_color', {}).get((account, document))
        if not (flags[0] if isinstance(flags, tuple) else flags):return None
        from .appearance import app_palette
        color=color or app_palette(self.preferences.values)['text']
        if not color.startswith('#'):
            color='#%02x%02x%02x'%tuple(value//257 for value in self.root.winfo_rgb(color))
        return color
    def canvas_emoji(self,canvas,item,document,epoch,size,keep_text=False):
        if self.demo:return
        account,backend=self.ui_account,self.service.backend
        def current():
            return canvas.winfo_exists() and canvas.generation==epoch and account==self.ui_account and bool(canvas.coords(item))
        def done(path):
            if not path or not current():return
            tint=self.emoji_tint(document,account,canvas.itemcget(item,'fill'))
            def painted(photo):
                coords=canvas.coords(item)
                if hasattr(canvas,'keep_photo'):canvas.keep_photo(item,photo)
                else:canvas.photos.append(photo)
                if keep_text:
                    canvas.move(item,size,0)
                    canvas.itemconfigure(item,text=canvas.itemcget(item,'text').removeprefix('◇'))
                else:canvas.itemconfigure(item,text='')
                canvas.create_image(*coords,image=photo,anchor='nw',tags=canvas.gettags(item))
            self.request_photo(path,(size,size),painted,owner=canvas,tint=tint,valid=current)
        self.emoji_art(document,account,backend,done,valid=current)

    def canvas_media(self,canvas,item,message,epoch,size):
        if self.demo:return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        from .desktop_media_lifetime import private_preview
        if private_preview(self,message,peer):return
        async def fetch():
            if message.media_kind=='sticker':
                from .animation import emoji_file
                # Message stickers are shown up to ~180 px: render the TGS sharper.
                return await emoji_file(self,getattr(message.media,'document',message.media),account,backend,side=256)
            return await backend.download_media(message.media,self.preview_dir/f'{account}-{peer}-{message.id}-thumb.jpg',thumbnail=True)
        def current():
            return canvas.winfo_exists() and canvas.generation==epoch and (account,peer)==(self.ui_account,self.active) and bool(canvas.coords(item))
        def loaded(path):
            if not path or not current():return
            def painted(photo):
                coords=canvas.coords(item)
                if hasattr(canvas,'keep_photo'):canvas.keep_photo(item,photo)
                else:canvas.photos.append(photo)
                canvas.itemconfigure(item,text='')
                canvas.create_image(*coords,image=photo,anchor='nw',tags=canvas.gettags(item))
            if message.media_kind=='sticker':
                self.request_photo(path,size,painted,owner=canvas,valid=current)
            else:
                from .message_media import fitted_thumbnail
                def ready(image):
                    if current():
                        from PIL import ImageTk
                        painted(ImageTk.PhotoImage(image,master=canvas))
                self.worker.submit(asyncio.to_thread(fitted_thumbnail,path,size),ready,
                                   lambda _:self.request_photo(path,size,painted,owner=canvas,valid=current) if current() else None)
        key=(account,peer,message.id,animated_emoji_enabled(self.preferences.values)) if message.media_kind=='sticker' else (account,peer,message.id)
        if getattr(message,'edited_at',None):key=(*key,message.edited_at)
        self.fetch_art(key,fetch,loaded,valid=current)

    def open_image_message(self,message,peer=None):
        if message.media_kind=='image':
            from .custom_menus import handled
            if handled('image_viewer',self,message,self.active if peer is None else peer):return  # 1.5.2 user viewer
        if message.media_kind=='sticker': return self.show_document_pack(getattr(message.media,'document',message.media))
        if message.media_kind not in ('image','sticker'): return self.view_message_media(message,peer)
        if message.size>40*1024*1024: return self.view_message_media(message,peer)
        from .desktop_media_lifetime import export_blocked
        if __import__('tg_ascii.menu_style',fromlist=['x']).uses_system('image_viewer') and message.media_kind=='image' and not export_blocked(message,self,self.active if peer is None else peer):
            return self.open_message_natively(message,peer)
        from .media_gallery import open_chat_gallery
        return open_chat_gallery(self,message,peer)

    def native_open_failed(self,error):
        # Called from the opener thread: hand the error to Tk through the pump.
        self.worker.events.put((self.show_error,error))

    def open_message_natively(self,message,peer=None):
        """Setting 'Always open photos with the system viewer' (off by default)."""
        if self.demo:return
        account,backend=self.ui_account,self.service.backend
        peer=self.active if peer is None else peer
        from .desktop_media_lifetime import export_blocked
        if export_blocked(message,self,peer):
            self.show_error(PermissionError(tr('Protected content')))
            return
        target=self.preview_dir/f'{account}-{peer}-{message.id}-gallery.media'
        def loaded(path):
            from .native_open import open_with_system
            open_with_system(path,message.filename,on_error=self.native_open_failed)
            self.status.set(tr('Opened with the system viewer.'))
        if target.is_file() and target.stat().st_size:
            loaded(target)
            return
        from .desktop_downloads import enqueue
        enqueue(self,message,peer,target,done=loaded,kind='preview')

    def link_inline_preview(self,mark):
        if getattr(self,'selection_kind',None)=='messages':return
        try: ident=int(mark.split('_')[1])
        except (ValueError,IndexError): return
        message=next((m for m in self.messages if m.id==ident),None)
        if not message: return
        tag='lightbox_'+str(ident)
        self.history.tag_add(tag,mark,f'{mark}+1c')
        from .message_media import effect_trigger
        play=effect_trigger(self,self.history,mark,message) if message.media_kind=='sticker' else None
        bind_text_action(self.history,tag,'<Button-1>',play or (lambda e:self.open_image_message(message)))

    def open_comments(self, message):
        if self.demo or self.active is None or message.comments_count is None:
            return
        backend, account, peer = self.service.backend, self.ui_account, self.active
        def loaded(thread):
            if account != self.ui_account or backend is not self.service.backend:
                return
            from .interface_windows import LinkedChatWindow
            window = LinkedChatWindow(self, account, thread['peer'], thread=thread)
            window.window.title(f'💬 #{message.id} · {self.root.title()}')
            if not hasattr(self, '_chat_windows'):
                self._chat_windows = []
            self._chat_windows.append(window)
        self.call(backend.discussion_message(peer, message.id), loaded, tr('Cargando mensajes...'))

    def reply_message(self,message):
        from .chat_capabilities import chat_capabilities
        if not self.demo and not chat_capabilities(self).allows_message('reply',message):return
        if not hasattr(self,'reply_drafts'): self.reply_drafts={}
        self.reply_drafts[(self.ui_account,self.active)]=message.id
        self.remember_replies({(self.ui_account,self.active,message.id):message})
        self.update_reply(); self.editor.focus_set()
    def message_at(self,event):
        index=self.history.index(f'@{event.x},{event.y}')
        for tag in self.history.tag_names(index):
            if tag.startswith('msg_'): return next((m for m in self.messages if m.id==int(tag[4:])),None)
        return None
    def classic_double(self,event):
        message=self.message_at(event)
        if message: self.quick_react(message); return 'break'
    def classic_release(self,event):
        start=getattr(self,'_classic_press',None)
        if start and event.x-start[0]<-65 and abs(start[1]-event.y)<55:
            message=self.message_at(event)
            if message: self.reply_message(message); return 'break'
    def jump_loaded(self,ident):
        if getattr(self,'_canvas_chat_view',self.preferences.values['bubbles']): return self.bubble_view.jump(ident)
        mark=f'message_{ident}'
        if mark in self.history.mark_names(): self.history.see(mark); return True
        return False
    def jump_message(self,ident,peer=None):
        peer=self.active if peer is None else peer
        if getattr(self, '_chat_only', False) and peer != self._pinned_peer:
            from .interface_windows import navigate_from_chat_window
            navigate_from_chat_window(self, peer=peer, message=ident)
            return
        jump = self._jump_request = object()
        origin = self.active
        visit = getattr(self, '_history_request_token', None)
        # 3.5: a forum message opens in its topic, in this window.
        from .desktop_forums import forum_jump
        # From the all-messages view, a poll button refers to the entire forum.
        # Keep that scope visible when offering to mark the remaining votes.
        scoped_jump = peer == self.active and any(getattr(getattr(self, name, None), 'target', None) == ident
                                                  for name in ('poll_nav', 'mention_nav'))
        if not scoped_jump and peer==self.active and forum_jump(self,peer,ident,self.messages): return
        if peer == self.active:
            from .desktop_saved import leave_browser
            leave_browser(self)
        if peer==self.active and self.jump_loaded(ident):
            if hasattr(self, 'poll_nav'):
                self.poll_nav.revealed(ident)
            if hasattr(self, 'mention_nav'):
                self.mention_nav.revealed(ident)
            from .transitions import flash_message
            self.root.after_idle(lambda:flash_message(self,ident))
            return
        if self.busy or self.demo: return
        account,backend=self.ui_account,self.service.backend
        navigator = next((nav for nav in (getattr(self, 'poll_nav', None), getattr(self, 'reaction_nav', None),
                                          getattr(self, 'mention_nav', None))
                          if nav is not None and nav.target == ident), None)
        reaction_jump = navigator is not None
        changes = PendingPage(self, account, peer)
        async def fetch():
            entity=await backend.client.get_entity(peer)
            from telethon.utils import get_display_name
            return await backend.message_context(peer,ident),get_display_name(entity),entity
        def loaded(data):
            # The busy grace may have released the window during a slow lookup.
            if (self.closed or self.closing or self._jump_request is not jump
                    or self.active != origin or getattr(self, '_history_request_token', None) is not visit
                    or account != self.ui_account or backend is not self.service.backend):
                return
            if reaction_jump and (peer != self.active or navigator.target != ident or backend is not self.service.backend): return
            if self.active is not None:
                self.save_custom_draft(); self.drafts[self.active]=(self.editor.get('1.0','end-1c'),self.attachment)
            from .backend import Chat
            if not any(c.id==peer for c in self.chats):
                self.chats.append(Chat(peer,data[1],entity=data[2],forum=bool(getattr(data[2], 'forum', False))))
            self.active=peer; self.messages=changes.reconcile(data[0]); self._jumped=True
            # A chat still opening must not replace this context when it arrives.
            self._history_request_token=object(); self._history_loading=None
            self._history_key,self._history_changes=None,[]
            self.restore_draft()
            from .desktop_saved import sync_browser
            sync_browser(self, reveal=True)
            self.render_messages(False)
            context = self._history_request_token
            def reveal():
                if (not self.closed and not self.closing and self._jump_request is jump
                        and self._history_request_token is context and self.ui_account == account
                        and self.active == peer and self.jump_loaded(ident)):
                    from .transitions import flash_message
                    flash_message(self,ident)
                    if reaction_jump: navigator.revealed(ident)
            self.root.after(120,reveal)
            self.compact_conversation=True; self.adapt_chat_layout()
            from .desktop_forums import forum_jump
            if not scoped_jump:
                forum_jump(self,peer,ident,self.messages)
        self.call(fetch(),loaded,tr('Loading...'))

    def chat_tools_menu(self):
        from .app_dialogs import popup_menu
        from .chat_menus import in_chat_entries, list_entries, select_messages
        child = getattr(self, '_chat_only', False)
        entries=[] if child else [
                 (action_text('new_window'), self.open_chat_in_new_window),
                 # 1.5.2, in-chat exclusive: back to "choose a chat".
                 (action_text('close_chat'), lambda: self.close_active_chat())]
        from .desktop_saved import menu_entries
        entries+=menu_entries(self)
        from .desktop_cloud import entries as telegram_tools
        entries+=telegram_tools(self)
        entries+=in_chat_entries(self,self.active)
        # In-chat exclusive (1.4): start message selection directly.
        entries.append((action_text('select_messages'),lambda:select_messages(self)))
        chat=next((c for c in self.chats if c.id==self.active),None)
        if chat is not None and not self.demo and not getattr(self,'_chat_only',False):
            # 1.4: the chat-list tools are available here too.
            entries+=[None,*list_entries(self,self.active,chat,include_pin=False)]
        entries = arrange(self.preferences.values, 'menu_conversation', entries)
        if child:
            entries.insert(0, (tr('Close'), self.close))
        popup_menu(self.root,entries,anchor=self.pinned_button)

    def go_back(self):
        """3.2 back step: another tab returns to Chats; an open chat closes."""
        if self.busy or getattr(self, 'stage', None) != 'ready':
            return False
        notebook = getattr(self, 'notebook', None)
        if notebook is not None and notebook.winfo_exists() and notebook.select() != str(self.chat_page):
            notebook.select(self.chat_page); return True
        from .desktop_saved import active_browser
        saved = active_browser(self)
        if saved:
            saved.back()
            return True
        if getattr(self, 'selection_kind', None):
            self.clear_selection(); return True
        if self.active is not None and not getattr(self, '_chat_only', False):
            self.close_active_chat(); return True
        return False

    def close_active_chat(self, *, _suspend=False):
        """Close the open chat in this window (1.5.2): its draft is kept and
        the conversation goes back to "choose a chat"."""
        if getattr(self, '_chat_only', False):
            self.close(); return
        peer=self.active
        if not _suspend:
            self._split_return = None
        if peer is None or (self.busy and not _suspend): return
        if hasattr(self, '_typing_stop'):
            self.stop_typing()
        self._history_request_token = self._history_loading = None
        self._read_hold_until = 0
        self.save_custom_draft()
        if hasattr(self,'draft_manager'):
            self.draft_manager.snapshot(); self.draft_manager.persist_async()
        self.drafts[peer]=(self.editor.get('1.0','end-1c'),self.attachment)
        if self.messages:
            cache=self.__dict__.setdefault('_history_cache',{})
            cache[(self.ui_account,peer)]=list(self.messages)[-200:]
        from .desktop_chat_search import close_search
        close_search(self)
        self.active=None;self.messages=[];self._history_key,self._history_changes=None,[]
        if getattr(self, 'selection_kind', None) == 'messages':
            self.clear_selection()
        self.title.set(tr('Elige un chat'))
        self.editor.delete('1.0','end');self.attachment=None;self.update_attachment()
        self.cancel_reply()
        self.render_messages(False)
        widget=getattr(self,'chat_list',None)
        if widget is not None and widget.winfo_exists() and widget.exists(str(peer)):
            widget.selection_remove(str(peer))
        self.compact_conversation=False
        if not _suspend:
            self.adapt_chat_layout()

    def chat_history_action(self,peer,clear=False):
        if self.busy or self.demo: return
        from .app_dialogs import popup_menu
        account,backend=self.ui_account,self.service.backend
        chat=next((c for c in self.chats if c.id==peer),None)
        name=chat.name if chat else str(peer)
        def loaded(info):
            if account!=self.ui_account: return
            def apply(everyone):
                if self.busy or account!=self.ui_account: return
                scope=tr('For everyone') if everyone else tr('Only me')
                title=tr('Clear history') if clear else tr('Delete chat')
                detail=tr('Keep the chat and remove its messages.') if clear else (
                    tr('Delete the entire group or channel for all participants.') if everyone and not info['person'] else
                    tr('Delete this chat from your account? For groups and channels this leaves the conversation.') if not everyone else tr('Delete this chat for both participants.'))
                if not messagebox.askyesno(title,f'{name}\n{scope}\n\n{detail}',parent=self.root): return
                before = {row.id for row in self.messages} if clear and getattr(self,'active',None) == peer else set()
                def done(cutoff):
                    if account!=self.ui_account or backend is not self.service.backend: return
                    cache = getattr(self, '_history_cache', {})
                    if (account, peer) in cache:
                        # Keep only arrivals after the server's frozen boundary.
                        cache[account, peer] = [row for row in cache[account, peer]
                                                if clear and cutoff and row.id > cutoff]
                        from .offline_store import schedule_save
                        schedule_save(self)
                    if self.active == peer:
                        self._history_request_token = self._history_loading = None
                        self._history_key, self._history_changes = None, []
                        self._read_hold_until = 0
                    for key in list(self.reply_cache):
                        if key[:2]==(account,peer): self.reply_cache.pop(key,None)
                    if self.active==peer:
                        if clear:
                            # Zero means the server already had no messages.
                            self.messages = [m for m in self.messages
                                             if (m.id > cutoff if cutoff else m.id not in before)]
                        else:
                            self.active=None;self.messages=[];self.title.set(tr('Elige un chat'))
                            self.editor.delete('1.0','end');self.attachment=None;self.update_attachment()
                            self.cancel_reply()
                        self.render_messages(False)
                        if clear and not self.messages:
                            from .desktop_greeting import sync_greeting
                            sync_greeting(self, confirmed=True)
                    if not clear:
                        self.chats=[c for c in self.chats if c.id!=peer]
                        self.drafts.pop(peer,None)
                        for mapping in (self.rich_drafts,self.format_drafts,getattr(self,'reply_drafts',{})):
                            mapping.pop((account,peer),None)
                    if not clear and getattr(self, '_chat_only', False):
                        self.close()
                        return
                    self.refresh()
                operation=backend.clear_chat(peer,everyone) if clear else backend.delete_chat(peer,everyone)
                self.call(operation,done,tr('Saving...'))
            allowed_self=info['clear_self'] if clear else True
            allowed_all=info['clear_all'] if clear else info['delete_all']
            entries=[]
            if allowed_self:entries.append((tr('Only me'),lambda:apply(False)))
            if allowed_all:entries.append((tr('For everyone'),lambda:apply(True)))
            if entries:popup_menu(self.root,entries)
        self.call(backend.history_permissions(peer),loaded,tr('Loading...'))

    def schedule_message(self):
        if self.busy or self.demo or self.active is None: return
        from .chat_capabilities import chat_capabilities
        caps = chat_capabilities(self)
        if not caps.allows('schedule'): return
        if caps.kind == 'self' and not self.attachment:
            return reminder_dialog(self, draft=True)
        from datetime import datetime,timedelta
        from .messaging_features import parse_schedule
        account,peer=self.ui_account,self.active
        title = 'Create a reminder' if caps.kind == 'self' else 'Schedule message'
        window,frame=self.dialog(title,'480x220')
        ttk.Label(frame,text=tr('Local date and time (YYYY-MM-DD HH:MM)'),wraplength=420).pack(fill='x')
        value=tk.StringVar(value=(datetime.now()+timedelta(hours=1)).strftime('%Y-%m-%d %H:%M'))
        ttk.Entry(frame,textvariable=value).pack(fill='x',pady=8)
        def submit():
            if self.busy or (account,peer)!=(self.ui_account,self.active): return
            try:when=parse_schedule(value.get())
            except ValueError as exc:messagebox.showerror(tr('Schedule message'),str(exc),parent=window);return
            window.destroy();self.send(schedule=when)
        ttk.Button(frame,text=tr(title),command=submit).pack(anchor='e',pady=6)

    def scheduled_messages(self):
        if self.busy or self.demo or self.active is None: return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        from .chat_capabilities import chat_capabilities
        saved = chat_capabilities(self, peer).kind == 'self'
        title = 'Reminders' if saved else 'Scheduled messages'
        window,frame=self.dialog(title,'560x440')
        if saved:
            ttk.Button(frame, text=tr('Create a reminder'),
                command=lambda: current() and reminder_dialog(self, after=refresh)).pack(fill='x', pady=4)
        listing=tk.Listbox(frame,exportselection=False);listing.pack(side='left',fill='both',expand=True)
        bar=ttk.Scrollbar(frame,command=listing.yview);bar.pack(side='right',fill='y');listing.configure(yscrollcommand=bar.set)
        records=[]
        def current():return window.winfo_exists() and account==self.ui_account and peer==self.active and self.service.backend is backend
        def loaded(items):
            if not current():return
            records[:]=items;listing.delete(0,'end')
            if saved and not items: listing.insert('end', tr('No reminders yet.'))
            for item in items:listing.insert('end',item.date.astimezone().strftime('%Y-%m-%d %H:%M')+' · '+(item.raw_text or tr('Archivo adjunto')).replace('\n',' ')[:100])
        def refresh():
            if current():self.call(backend.scheduled_history(peer),loaded,tr('Loading...'))
        def actions(event=None):
            if self.busy or not current():return
            if event:
                index=listing.nearest(event.y);listing.selection_clear(0,'end');listing.selection_set(index)
            selection=listing.curselection()
            if not selection or selection[0]>=len(records):return
            ident=records[selection[0]].id
            from .app_dialogs import popup_menu
            def apply(send_now):
                if self.busy or not current():return
                label=tr('Send now') if send_now else tr('Delete message')
                if not messagebox.askyesno(tr(title),label+'?',parent=window):return
                self.call(backend.change_scheduled(peer,ident,send_now),lambda _:refresh(),tr('Saving...'))
            from .app_dialogs import event_action
            return event_action(listing, lambda:popup_menu(window,[(tr('Send now'),lambda:apply(True)),(tr('Delete message'),lambda:apply(False))],event=event))
        listing.bind('<Double-Button-1>',actions);listing.bind('<Button-3>',actions);listing.bind('<Return>',lambda _:actions())
        refresh()

    def saved_messages(self):
        if self.busy or self.demo: return
        account,backend=self.ui_account,self.service.backend
        self.call(backend.resolve_chat('me'),lambda chat:self.open_resolved(chat) if account==self.ui_account else None,tr('Loading...'))

    def copy_message_text(self,message):
        from .desktop_composition import blocked
        if blocked(self, message):
            self.status.set(tr('Protected content'))
            return
        text=message.raw_text if message.raw_text is not None else message.text
        self.root.clipboard_clear(); self.root.clipboard_append(text)

    def save_message_to_self(self,message,backend,account,peer):
        if self.busy or account!=self.ui_account: return
        from .chat_capabilities import chat_capabilities
        from .desktop_composition import blocked
        if not chat_capabilities(self,peer).allows_message('forward',message) or blocked(self,message,peer):return
        if not messagebox.askyesno(tr('Saved Messages'),tr('Save to Saved Messages')+'?',parent=self.root): return
        if account != self.ui_account or backend is not self.service.backend or blocked(self,message,peer):return
        self.call(backend.forward_message(peer,message.id,'me'),lambda _:self.status.set(tr('Saved Messages')),tr('Saving...'))

    def quick_react(self,message):
        if getattr(self,'selection_kind',None) or getattr(self,'_preview_only',False):return
        if self.active is None or not any(m.id==message.id for m in self.messages):return
        self.send_reaction(message,self.preferences.values['quick_reaction'])
    def send_reaction(self,message,value):
        if self.busy or self.demo: return
        from .chat_capabilities import chat_capabilities
        if not chat_capabilities(self).allows_message('react',message):return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        def done(updated):
            if (account,peer)!=(self.ui_account,self.active): return
            self.messages=[updated if m.id==updated.id else m for m in self.messages]; self.render_messages(False)
        self.call(backend.react(peer,message.id,value),done,tr('Saving...'))
    def reaction_picker(self,message=None,*,choose_tag=None,tag_parent=None):
        if self.busy or self.demo: return
        if message is not None and self.active is None: return
        from .app_dialogs import popover
        from .messaging_features import reaction_allowed
        account,peer,backend=self.ui_account,self.active,self.service.backend
        window,frame=popover(tag_parent or self.root,tr('Choose emoji' if choose_tag else 'Reactions'),
                             anchor=None if choose_tag else self.pinned_button,size=(370,420))
        self.popups.append(window)
        status=tk.StringVar(value=tr('Loading...'))
        ttk.Label(frame,textvariable=status,wraplength=330).pack(fill='x')
        standard=ttk.Frame(frame); standard.pack(fill='x',pady=4)
        packs=Choice(frame,values=[tr('Custom emoji')],width=24); packs.current(0); packs.pack(fill='x')
        grid=scrollable(frame)
        state={'policy':None,'packs':[],'docs':[],'page':0,'epoch':0}
        def current():
            return (window.winfo_exists() and (account,peer)==(self.ui_account,self.active)
                    and backend is self.service.backend)
        def select(value):
            if self.busy or not current(): return
            if choose_tag:
                choose_tag(value)
            elif message is None:
                self.preferences.save({'quick_reaction':value})
                # Also Telegram's default reaction, as in the mobile app.
                self.worker.submit(backend.set_default_reaction(value),lambda _:None,lambda _:None)
            else: self.send_reaction(message,value)
            window.destroy()
        def show_docs(values,page=0):
            if not current(): return
            for child in grid.winfo_children(): child.destroy()
            state['docs'],state['page']=values,page
            for index,value in enumerate(values[page*48:(page+1)*48]):
                button=ttk.Button(grid,text='◇',width=4,command=lambda v=value:select(v))
                button.grid(row=index//6,column=index%6,padx=1,pady=2)
                self.label_emoji(button,value,account,backend,open_pack_on_click=not choose_tag)
            row=ttk.Frame(grid); row.grid(row=9,column=0,columnspan=6,sticky='ew')
            if page: ttk.Button(row,text='‹',width=3,command=lambda:show_docs(values,page-1)).pack(side='left')
            if (page+1)*48<len(values): ttk.Button(row,text='›',width=3,command=lambda:show_docs(values,page+1)).pack(side='right')
        def loaded(data):
            if not current(): return
            policy,values,recent=data; state['policy']=policy
            status.set(tr('Reactions') if policy['premium'] else tr('Custom reactions may require Telegram Premium.'))
            # Keep the standard palette compact; native overflow handles the rest.
            for i,value in enumerate(values[:12]):
                ttk.Button(standard,text=value,width=4,command=lambda v=value:select(v)).grid(row=i//6,column=i%6,pady=1)
            if len(values)>12:
                from .app_dialogs import popup_menu
                more=ttk.Button(standard,text='⋯',width=4)
                more.configure(command=lambda:popup_menu(window,[(v,lambda value=v:select(value)) for v in values[12:]],anchor=more))
                more.grid(row=2,column=0)
            show_docs(recent)
            if policy['premium'] and (policy['allowed'] is None and policy['custom'] or policy['allowed']):
                def packs_loaded(records):
                    if not current(): return
                    state['packs']=records; packs.configure(values=[tr('Custom emoji')]+[r.title for r in records]); packs.current(0)
                self.worker.submit(backend.sticker_packs(True),packs_loaded,lambda _:status.set(tr('Search failed.')) if current() else None)
            state['recent']=recent
        def choose_pack(_=None):
            if not current() or state['policy'] is None: return
            index=packs.current(); state['epoch']+=1; epoch=state['epoch']
            if index==0: show_docs(state.get('recent',[])); return
            if index>len(state['packs']): return
            status.set(tr('Loading...'))
            def docs_loaded(docs):
                if not current() or epoch!=state['epoch']: return
                values=[d.id for d in docs if reaction_allowed(d.id,state['policy'])]
                show_docs(values); status.set(tr('Reactions') if values else tr('This reaction is unavailable for your account or this chat.'))
            self.worker.submit(backend.sticker_documents(state['packs'][index-1]),docs_loaded,
                               lambda _:status.set(tr('Search failed.')) if current() else None)
        packs.bind('<<ComboboxSelected>>',choose_pack)
        from .desktop_saved import identity
        target = identity(self) if choose_tag else peer
        self.worker.submit(backend.reaction_choices(target,message.id if message else None),loaded,
                           lambda exc:(window.destroy(),self.show_error(exc)) if current() else None)

    def pin_message_dialog(self,message):
        if self.demo or self.busy: return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        window,frame=self.dialog('Pinned messages','420x250')
        both=tk.BooleanVar(value=False)
        ttk.Checkbutton(frame,text=tr('For both participants'),variable=both).pack(anchor='w')
        def apply(unpin):
            def done(_):
                if window.winfo_exists(): window.destroy()
                if (account,peer)==(self.ui_account,self.active): self.pinned_dialog()
            self.call(backend.pin_message(peer,message.id,unpin,both.get()),done,tr('Saving...'))
        ttk.Button(frame,text=tr('Pin message'),command=lambda:apply(False)).pack(fill='x',pady=8)
        ttk.Button(frame,text=tr('Unpin message'),command=lambda:apply(True)).pack(fill='x')
    def pinned_dialog(self):
        if self.demo or self.busy or self.active is None: return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        def loaded(items):
            if (account,peer)!=(self.ui_account,self.active): return
            window,outer=self.dialog('Pinned messages','560x460'); frame=scrollable(outer)
            for message in items:
                ttk.Button(frame,text=(message.raw_text or message.text)[:100],command=lambda m=message:(window.destroy(),self.jump_message(m.id,peer))).pack(fill='x',pady=4)
            if not items: ttk.Label(frame,text=tr('No pinned messages')).pack()
        self.call(backend.pinned_messages(peer),loaded,tr('Loading...'))

    def choose_wallpaper(self,global_default=False):
        from .customization_sync import sync_enabled, mark_wallpaper_scope, label
        if self.busy or (not global_default and self.active is None): return
        account,peer=self.ui_account,self.active
        backend=None if self.demo else self.service.backend
        chat=next((c for c in self.chats if c.id==peer),None)
        private=bool(chat and chat.kind=='user')
        window,frame=self.dialog('Chat background','540x530')
        scope=Choice(frame,values=[tr('All chats in this app')] if global_default else ([tr('Only me'),tr('For both participants')] if private and sync_enabled(self.preferences) else [tr('Only me')])); scope.current(0); scope.pack(fill='x',pady=8)
        ttk.Label(frame,text=tr('Preview before applying. Telegram may require Premium for both participants.'),wraplength=460).pack(pady=10)
        if not sync_enabled(self.preferences) or global_default or not private:
            ttk.Label(frame,text=label('This background is local to this app.', 'Este fondo es local a esta app.'),wraplength=460).pack(fill='x')
        from .incoming_controls import switch, choice, notice
        from .incoming_field import save_fill
        if global_default:
            switch(self, frame)
        else:
            ttk.Label(frame, text=tr('Adapt incoming bubbles to wallpaper') + ' · ' +
                      label('On this device', 'En este dispositivo'), wraplength=460).pack(fill='x')
            row = ttk.Frame(frame)
            row.pack(fill='x', pady=4)
            source_row = ttk.Frame(frame)
            source_row.pack(fill='x')
            choice(self, row, 'chat', peer, source_parent=source_row).pack(fill='x')
            notice(frame)
        def persist(path, fill=None):
            key=f'{account}:default' if global_default else f'{account}:{peer}'
            updated=dict(self.wallpapers)
            if path is None: updated[key]=''
            else:
                folder=self.preferences.path.parent/'wallpapers' if not self.demo else self.preview_dir
                folder.mkdir(parents=True,exist_ok=True)
                target=folder/(uuid.uuid4().hex+'.jpg')
                import shutil
                shutil.copyfile(path,target); updated[key]=str(target)
            save_fill(updated, key, fill)
            if not self.demo: write_json(self.wallpapers_file,updated)
            if not global_default:
                mark_wallpaper_scope(self,account,peer,self.demo or not private or not sync_enabled(self.preferences))
            from .interface_windows import share_view_value
            share_view_value(self, 'wallpapers', updated)
            if window.winfo_exists(): window.destroy()
            if account==self.ui_account: self.refresh_wallpaper()
        def apply(path, fill=None):
            if self.busy or account!=self.ui_account: return
            both=scope.current()==1 and not global_default
            if global_default or self.demo or not private or not sync_enabled(self.preferences): persist(path, fill); return
            if not messagebox.askyesno(tr('Chat background'),tr('For both participants') if both else tr('Only me'),parent=window): return
            self.call(backend.apply_wallpaper(peer,path,both),lambda _:persist(path, fill),tr('Saving...'))
        def choose():
            path=filedialog.askopenfilename(parent=window,filetypes=[(tr('Images'),'*.png *.jpg *.jpeg')])
            if not path: return
            from .image_tools import image_editor
            try: image_editor(window,path,self.preview_dir/(uuid.uuid4().hex+'.jpg'),apply,wallpaper=True)
            except (OSError,ValueError,ImportError) as exc: self.show_error(exc)
        ttk.Button(frame,text=tr('Choose file'),command=choose).pack(fill='x',pady=8)
        if self.preferences.values.get('telegram_backgrounds',False):
            from .telegram_wallpapers import open_gallery
            ttk.Button(frame,text=tr('Telegram backgrounds'),command=lambda:open_gallery(self,on_choose=apply,with_fill=True)).pack(fill='x',pady=8)
        ttk.Button(frame,text=tr('Remove background'),command=lambda:apply(None)).pack(fill='x',pady=8)
        if not global_default:
            def use_default():
                if self.busy or account!=self.ui_account: return
                def done(_):
                    key=f'{account}:{peer}'; updated=dict(self.wallpapers); updated.pop(key,None)
                    save_fill(updated, key, None)
                    if not sync_enabled(self.preferences):
                        from .telegram_wallpapers import selected_default
                        updated[key]=selected_default(self,account) or ''
                    mark_wallpaper_scope(self,account,peer,not sync_enabled(self.preferences))
                    if not self.demo: write_json(self.wallpapers_file,updated)
                    from .interface_windows import share_view_value
                    share_view_value(self, 'wallpapers', updated)
                    if window.winfo_exists(): window.destroy()
                    self.refresh_wallpaper()
                if private and not self.demo and sync_enabled(self.preferences): self.call(backend.apply_wallpaper(peer,None,False),done,tr('Saving...'))
                else: done(None)
            ttk.Button(frame,text=tr('Use default background'),command=use_default).pack(fill='x')

    def refresh_wallpaper(self, *, opening=False):
        if not hasattr(self,'history_canvas') or not self.history_canvas.winfo_exists(): return
        account,peer=self.ui_account,self.active
        token = self._wallpaper_fetch = object()
        self.history_canvas.delete('wallpaper')
        explicit=self.wallpapers.get(f'{account}:{peer}',None)
        from .telegram_wallpapers import selected_default
        from .customization_sync import local_theme_wallpaper, server_chat_appearance
        from .themes import resolve_theme
        default=selected_default(self,account)
        def apply(path, redraw=True):
            self.wallpaper_path=Path(path) if path and Path(path).is_file() else None
            if redraw and hasattr(self,'bubble_view') and self.bubble_view.winfo_exists():
                # Switching from an image to plain text may need to rebuild
                # the hidden Text widget before it becomes visible.
                self.render_messages(False)
        if explicit is not None: apply(explicit, not opening); return
        has_theme, theme_path=local_theme_wallpaper(self)
        if has_theme: apply(theme_path or default, not opening); return
        if self.demo or peer is None: apply(default, not opening); return
        backend=self.service.backend
        dark=resolve_theme(self.preferences.values.get('theme','dark'))=='dark'
        # This very small cache only references already downloaded files and
        # palette metadata. Always revalidate against Telegram on each visit.
        if getattr(self, '_theme_backend', None) is not backend or self._theme_account != account:
            self._theme_backend, self._theme_account = backend, account
            self._recent_themes = {}
        cache = self._recent_themes
        key = peer, dark
        if opening:
            local = cache.get(key, {})
            self._active_chat_theme = ((account,peer), local)
            apply(local.get('wallpaper') or default, False)
        async def fetch():
            return await server_chat_appearance(backend,peer,self.preview_dir/f'{account}-themes',dark)
        def current():
            return (token is self._wallpaper_fetch and backend is self.service.backend
                    and (account, peer) == (self.ui_account, self.active)
                    and not getattr(self, 'closing', False) and not getattr(self, 'closed', False))
        def loaded(result):
            if not current(): return
            cache.pop(key, None)
            cache[key] = result
            while len(cache) > 24:
                cache.pop(next(iter(cache)))
            self._active_chat_theme=((account,peer),result)
            apply(result.get('wallpaper') or default)
        def failed(_):
            if current() and not self.wallpaper_path:
                apply(default)
        self.worker.submit(fetch(),loaded,failed)
    def draw_bubble_wallpaper(self,canvas):
        from .interface_background import request_chat_background
        path=getattr(self,'wallpaper_path',None)
        if not path or not Path(path).is_file():
            canvas._wallpaper_requested=None
            painter=getattr(self,'interface_background',None)
            if painter is not None:painter.paint_canvas(canvas)
            return
        try:
            stat=Path(path).stat();key=('chat',str(path),stat.st_mtime_ns,max(1,canvas.winfo_width()),max(1,canvas.winfo_height()))
            request_chat_background(self,canvas,key)
        except (ImportError,OSError,ValueError): pass

    def preview_photo_attachment(self,path,accepted):
        # 1.4: photos → built-in editor (or the system editor); every other
        # file → a preview card before it is attached. See attachment_preview.
        from .attachment_preview import route_attachment
        route_attachment(self,path,accepted)

    def preview_attachment(self,path,accepted):
        """'Preview / edit': photo editor, or the file's preview card."""
        from .attachment_preview import route_attachment
        route_attachment(self,path,accepted,interactive=True)

    def preview_current_attachment(self):
        from .attachments import paths_in
        paths=paths_in(self.attachment)
        if self.busy or not paths:return
        if len(paths)>1:return self.attachment_manager()
        account,peer,before=self.ui_account,self.active,self.attachment
        def accepted(value):
            if (account,peer)==(self.ui_account,self.active) and self.attachment==before and not self.busy:
                self.attachment=value;self.update_attachment()
        self.preview_attachment(paths[0],accepted)

    def paste_clipboard_files(self):
        """Attach a copied picture or copied files. Reading the clipboard
        may start a helper program, so it runs off the window thread."""
        if self.busy or self.active is None or getattr(self,'stage',None)!='ready' or self.demo:return
        if getattr(self,'_clipboard_paste',False):return
        account,peer=self.ui_account,self.active
        folder=Path(self.preview_dir)
        def grab():
            from PIL import Image, ImageGrab
            content=ImageGrab.grabclipboard()
            if isinstance(content,list):
                return [str(item) for item in content if Path(item).is_file()]
            if isinstance(content,Image.Image):
                target=folder/f'clipboard-{uuid.uuid4().hex}.png'
                try:content.save(target,'PNG')
                finally:content.close()
                return [str(target)]
            return []
        def done(paths):
            self._clipboard_paste=False
            if paths and (account,peer)==(self.ui_account,self.active):self.dropped_files(paths)
        def failed(_):
            self._clipboard_paste=False  # Nothing usable to paste: same as before.
        self._clipboard_paste=True
        self.worker.submit(asyncio.to_thread(grab),done,failed)

    def native_emoji(self):
        # The same choice as every other emoji button (Settings › Menus), and
        # the app's own palette where the system has none to open (Linux).
        from .native_emoji import open_for
        open_for(self.editor,self.show_error)

    def privacy_dialog(self):
        if self.busy or self.demo: return
        from .messaging_features import PRIVACY_KEYS,privacy_base
        from .chat_capabilities import account_premium
        account,backend=self.ui_account,self.service.backend
        window,outer=self.dialog('Privacy','610x650'); frame=scrollable(outer)
        from .desktop_cloud import direct_button
        for page in ('privacy', 'ttl', 'friends'):
            direct_button(frame, self, page, valid=lambda: window.winfo_exists() and
                          (self.ui_account, self.service.backend) == (account, backend)).pack(fill='x', pady=4)
        def edit(label):
            if label == 'Voice messages' and not account_premium(self):return
            def loaded(snapshot):
                if not window.winfo_exists() or account!=self.ui_account: return
                dialog,body=self.dialog(label,'550x550')
                base=privacy_base(snapshot.rules)
                choices=['Everyone','Contacts only','Nobody']; picker=Choice(body,values=[tr(s) for s in choices]); picker.current(choices.index(base) if base in choices else -1); picker.pack(fill='x',pady=8)
                ttk.Label(body,text=tr('Other exceptions are preserved.'),wraplength=470).pack()
                exceptions={'allow':None,'deny':None}
                def contacts(kind):
                    def ready(items):
                        if not dialog.winfo_exists(): return
                        pop,inner=self.dialog('Contacts','500x500'); listing=CheckList(inner); listing.pack(fill='both',expand=True)
                        name='PrivacyValueAllowUsers' if kind=='allow' else 'PrivacyValueDisallowUsers'
                        previous={u for r in snapshot.rules if type(r).__name__==name for u in r.users}
                        selected=set(exceptions[kind] if exceptions[kind] is not None else previous)
                        for index,item in enumerate(items):
                            listing.insert('end',(getattr(item,'first_name','') or '')+' '+(getattr(item,'last_name','') or ''))
                            if item.id in selected: listing.toggle(index)
                        known={item.id for item in items}
                        def save():
                            exceptions[kind]=list((selected-known)|{items[i].id for i in listing.curselection()}); pop.destroy()
                        ttk.Button(inner,text=tr('Save'),command=save).pack(fill='x')
                    self.call(backend.contacts(),ready,tr('Loading...'))
                for label2,kind in [('Always allow','allow'),('Never allow','deny')]:
                    ttk.Button(body,text=tr(label2),command=lambda k=kind:contacts(k)).pack(fill='x',pady=5)
                def save():
                    if self.busy or account!=self.ui_account or picker.current()<0: return
                    if label == 'Voice messages' and not account_premium(self):return
                    def done(_): dialog.destroy(); self.status.set(tr('Settings saved.'))
                    self.call(backend.save_privacy(label,choices[picker.current()],snapshot,exceptions['allow'],exceptions['deny']),done,tr('Saving...'))
                ttk.Button(body,text=tr('Save'),command=save).pack(fill='x',pady=10)
            self.call(backend.privacy(label),loaded,tr('Loading...'))
        for label in PRIVACY_KEYS:
            if label == 'Voice messages' and not account_premium(self):continue
            ttk.Button(frame,text=tr(label),command=lambda name=label:edit(name)).pack(fill='x',pady=4)
        def global_settings():
            async def fetch():
                from .advanced_messaging import config_values
                settings, config = await asyncio.gather(backend.global_privacy(), backend.app_config(), return_exceptions=True)
                if isinstance(settings, BaseException):raise settings
                return settings, {} if isinstance(config, BaseException) else config_values(config)
            def loaded(snapshot):
                if not window.winfo_exists() or account!=self.ui_account: return
                settings, config = snapshot
                top,body=self.dialog('Privacy','560x380'); values={}
                labels=privacy_global_fields(account_premium(self),config,settings)
                for key,label in labels.items():
                    values[key]=tk.BooleanVar(value=bool(getattr(settings,key,False)))
                    ttk.Checkbutton(body,text=tr(label),variable=values[key]).pack(anchor='w',pady=9)
                def save():
                    if account!=self.ui_account or self.busy: return
                    allowed=privacy_global_fields(account_premium(self),config,settings)
                    changes={k:v.get() for k,v in values.items() if k in allowed and v.get()!=bool(getattr(settings,k,False))}
                    if not changes:top.destroy();return
                    self.call(backend.save_global_privacy(changes),lambda _:top.destroy(),tr('Saving...'))
                ttk.Button(body,text=tr('Save'),command=save).pack(fill='x')
            self.call(fetch(),loaded,tr('Loading...'))
        ttk.Button(frame,text=tr('Global privacy'),command=global_settings).pack(fill='x',pady=10)

    def presence_tick(self):
        if self.closed or self.closing: return
        if not self.demo:
            from .notifications import foreground_view
            view = foreground_view(self)
            online = view is not None and view.stage == 'ready'
            now=time.monotonic()
            for account,service in list(self.service.services.items()):
                backend=getattr(service,'backend',None)
                if backend is None: continue
                recovery=getattr(service,'recovery',None)
                if recovery is not None and (getattr(recovery,'auth_required',False) or getattr(recovery,'state','online')!='online'):
                    # Offline/reconnecting/revoked sessions cannot update presence;
                    # the request would only fail (hundreds of logged errors on
                    # Windows). Forget the last value so it is sent on recovery.
                    self.presence_last.pop(account,None)
                    continue
                desired=online and account==view.ui_account
                previous=self.presence_last.get(account)
                if previous is None or previous[0]!=desired or now-previous[1]>45:
                    self.presence_last[account]=(desired,now)
                    def presence_failed(exc,visible=account==getattr(view,'ui_account',None)):
                        # Retried after the usual 45 s, not every 5 s tick.
                        # Background accounts failing must not overwrite the
                        # status line of the account the user is looking at.
                        if visible:self.status.set(tr('Presence update failed.'))
                    self.worker.submit(backend.presence(desired),lambda _:None,presence_failed)
        self.root.after(5000,self.presence_tick)
    def typing_changed(self,event=None):
        if self.demo or self.active is None or self.stage!='ready': return
        if getattr(self, '_split', None) and not self._split.visible(): return
        if not self.editor.get('1.0','end-1c').strip(): self.stop_typing(); return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        key=(account,peer); now=time.monotonic()
        if now-self.typing_last.get(key,0)>4:
            self.typing_last[key]=now; self._typing_context=(account,peer,backend)
            async def begin():
                if (self._typing_context == (account, peer, backend) and self.active == peer
                        and self.ui_account == account and not getattr(self, '_app_locked', False)):
                    await backend.typing(peer)
            self.worker.submit(begin(),lambda _:None,lambda _:None)
        if self._typing_stop: self.root.after_cancel(self._typing_stop)
        self._typing_stop=self.root.after(5000,self.stop_typing)
    def stop_typing(self):
        if self._typing_stop: self.root.after_cancel(self._typing_stop); self._typing_stop=None
        context=getattr(self,'_typing_context',None); self._typing_context=None
        if context:
            _,peer,backend=context
            self.worker.submit(backend.typing(peer,False),lambda _:None,lambda _:None)

    def preview_chat(self,peer):
        if self.busy or self.demo: return
        account,backend=self.ui_account,self.service.backend
        token = self._chat_preview_request = object()

        def current():
            from .app_lock import is_locked
            return (token is self._chat_preview_request and account == self.ui_account
                    and backend is self.service.backend and not getattr(self, 'closed', False)
                    and not getattr(self, 'closing', False) and not is_locked(self))

        def loaded(messages):
            if not current(): return
            window, frame = self.dialog('Preview chat — unread', '650x660')
            top = ttk.Frame(frame)
            top.pack(fill='x', pady=(0, 6))
            picture = _avatar_slot(top)
            names = ttk.Frame(top)
            names.pack(side='left', fill='x', expand=True)
            chat = next((c for c in self.chats if c.id == peer), None)
            title = chat.name if chat else str(peer)
            name = ttk.Label(names, text=self.text_display(title, True), style='Title.TLabel')
            name.pack(anchor='w')
            activity = ttk.Label(names, style='Muted.TLabel')
            activity.pack(anchor='w')
            emoji = ttk.Label(top)
            emoji.pack(side='right')
            history = tk.Text(frame, wrap='word', height=20)
            bar = ttk.Scrollbar(frame, command=history.yview)
            bar.pack(side='right', fill='y')
            history.pack(fill='both', expand=True)
            history.configure(yscrollcommand=bar.set)
            history.insert('end', ''.join(
                f'{message.sender} · {message_time(message, self.preferences.values)}\n{message.text}\n\n'
                for message in messages))
            history.configure(state='disabled')
            history.see('end')

            def alive():
                return current() and window.winfo_exists()

            def header(info):
                if not info or not alive(): return
                from .telegram_actions import peer_activity
                name.configure(text=self.text_display(info.get('name') or title, True))
                entity = info.get('activity_entity')
                activity.configure(text=peer_activity(entity, self.preferences.values.get('show_seconds', False))
                                   if entity is not None else info['status'])
                if info.get('emoji'):
                    emoji._status_badge = True
                    self.label_emoji(emoji, info['emoji'], account, backend)

            def avatar(path):
                if not path or not alive(): return
                def painted(photo):
                    if alive():
                        picture.image = photo
                        picture.configure(image=photo or '')
                self.request_photo(path, (40, 40), painted, owner=picture, valid=alive)

            # Optional metadata can arrive late or fail without holding up the
            # messages. Only request it if this preview actually opened.
            self.worker.submit(backend.chat_header(peer), header, lambda _:None)
            path = self.preview_dir / f'{account}-{peer}-preview.jpg'
            self.worker.submit(backend.avatar(peer, path, entity=getattr(chat, 'entity', None)),
                               avatar, lambda _:None)

        # Pure history fetch: never select/open the chat or call mark_read.
        self.call(backend.history(peer), loaded, tr('Loading...'))

    def cancel_global_search(self):
        self._search_token=object()
        timer=getattr(self,'_search_timer',None)
        self._search_timer=None
        if timer:
            try:self.root.after_cancel(timer)
            except tk.TclError:pass
        job=getattr(self,'_search_job',None)
        self._search_job=None
        if job is not None:job.cancel()

    def schedule_global_search(self):
        self.cancel_global_search()
        self.search_offset=None
        if hasattr(self,'search_more'): self.search_more.pack_forget()
        if hasattr(self, 'global_results'):
            self.global_results.pack_forget()
            self.search_records = {}
            from .desktop_cloud import refresh_posts_sidebar
            refresh_posts_sidebar(self)
        self._search_timer=self.root.after(500,self.run_global_search)
    def run_global_search(self,more=False):
        query=self.search.get().strip()
        if not hasattr(self,'global_results'):
            self.cancel_global_search();return
        filters = dict(getattr(self, 'search_filters', {}))
        if (len(query)<2 and filters.get('kind', 'all') == 'all') or self.demo:
            self.cancel_global_search()
            self.global_results.pack_forget(); self.search_more.pack_forget(); self.search_offset=None; return
        account,backend=self.ui_account,self.service.backend
        widget=self.global_results
        if more and self.search_offset is None: return
        # Repeated clicks on More share one page request instead of racing cursors.
        if more and getattr(self,'_search_job',None) is not None:return
        self.cancel_global_search()
        token=self._search_token
        offset=self.search_offset if more else None
        if not more:
            self.search_offset = None
        self.search_more.pack_forget()
        async def fetch():
            async def results():
                if more or filters:
                    return [], await backend.global_messages(query, offset, **filters)
                # Independent RPCs run together. A failed public-chat lookup must
                # not hide successful message matches (and vice versa).
                public,messages=await asyncio.gather(backend.search_public(query),backend.global_messages(query,offset),return_exceptions=True)
                if isinstance(public,BaseException) and isinstance(messages,BaseException):raise messages
                return ([] if isinstance(public,BaseException) else public),(([],None) if isinstance(messages,BaseException) else messages)
            return await asyncio.wait_for(results(),25)
        def current():
            return (token is self._search_token and account==self.ui_account
                    and backend is self.service.backend and widget is self.global_results
                    and not getattr(self,'closed',False) and not getattr(self,'closing',False)
                    and filters == getattr(self, 'search_filters', {})
                    and widget.winfo_exists() and query==self.search.get().strip())
        def loaded(result):
            if not current(): return
            self._search_job=None
            if not more: widget.delete(*widget.get_children()); self.search_records={}
            public,(messages,cursor)=result
            self.search_offset=cursor
            for chat in public:
                key='p'+str(chat.id); self.search_records[key]=('chat',chat)
                widget.insert('','end',iid=key,text=chat.name)
            for index,(peer,name,message) in enumerate(messages):
                key=f'm{peer}:{message.id}'
                if key in self.search_records: continue
                topic = getattr(message, 'topic_id', None)
                self.search_records[key]=('topic',(peer,message.id,topic)) if topic else ('message',(peer,message.id))
                widget.insert('','end',iid=key,text=name+' · '+(message.raw_text or message.text).replace('\n',' ')[:90])
            if not self.search_records and filters and not cursor:
                widget.insert('', 'end', iid='empty', text=tr('No results'))
            widget.pack(fill='both',expand=True,pady=5)
            if self.status.get() == tr('Search failed.'):
                self.status.set('')
            if cursor:
                self.search_more.configure(text=tr('More'))
                self.search_more.pack(fill='x')
            else: self.search_more.pack_forget()
        def failed(exc):
            if current():
                from telethon import errors
                self._search_job=None
                if more and isinstance(exc, (ValueError, errors.NextOffsetInvalidError,
                                             errors.OffsetInvalidError, errors.OffsetPeerIdInvalidError)):
                    # The next explicit retry replaces the old page, preserving filters.
                    self.search_offset = None
                self.status.set(tr('Search failed.'))
                self.search_more.configure(text=tr('Retry'))
                self.search_more.pack(fill='x')
        self._search_job=self.worker.submit(fetch(),loaded,failed)
    def open_search_result(self):
        selected=self.global_results.selection()
        if not selected or self.busy: return
        value=self.search_records.get(selected[0])
        if not value: return
        kind,data=value
        if kind=='topic':
            from .desktop_forums import reveal_in_context
            reveal_in_context(self,*data)
            return
        if kind=='message': self.jump_message(data[1],data[0]); return
        if not any(c.id==data.id for c in self.chats): self.chats.append(data)
        self.search.set(''); self.render_chats(); self.chat_list.selection_set(str(data.id)); self.choose_chat()

    def photos_mosaic(self,peer=None):
        peer=self.active if peer is None else peer
        if self.demo or self.busy or peer is None: return
        account,backend=self.ui_account,self.service.backend
        window,outer=self.dialog('Photos','720x600'); frame=scrollable(outer)
        from .scrolling import FlowFrame
        grid=FlowFrame(frame); grid.pack(fill='x'); records=[]
        def fetch():
            if self.busy: return
            def loaded(items):
                if not window.winfo_exists() or account!=self.ui_account: return
                records.extend(items)
                for item in items:
                    button=ttk.Button(grid,text='…',width=15,command=lambda m=item:self.open_image_message(m,peer) if account==self.ui_account else None); button.pack(side='left',padx=3,pady=3)
                    from .desktop_media_lifetime import private_preview
                    if private_preview(self,item,peer):continue
                    async def download(m=item): return await backend.download_media(m.media,self.preview_dir/f'{account}-{peer}-{m.id}-mosaic.jpg',thumbnail=True)
                    def thumb(path,b=button):
                        if b.winfo_exists() and path:
                            b.image=self.load_photo(path,(150,150)); b.configure(image=b.image or '',text='')
                    self.fetch_art((account,peer,item.id,'mosaic'),download,thumb)
            self.call(backend.search_messages(peer,'','photos',records[-1].id if records else 0),loaded,tr('Loading...'))
        ttk.Button(frame,text=tr('More'),command=fetch).pack(fill='x'); fetch()

    def modern_update(self,account,kind,payload):
        if account!=self.ui_account or self.stage!='ready': return
        if kind=='accents':
            peer=payload; backend=self.service.backend
            def loaded(style):
                if account!=self.ui_account: return
                for message in self.messages:
                    if message.sender_id==peer: message.sender_color,message.reply_icon_id=style[:2]
                for key,message in self.reply_cache.items():
                    if key[0]==account and message and message.sender_id==peer: message.sender_color,message.reply_icon_id=style[:2]
                for chat in self.chats:
                    if chat.id==peer: chat.emoji_status_id=style[2]
                self.render_chats(); self.render_messages(False)
                if peer==self.active: self.refresh_header()
            self.worker.submit(backend.sender_style(peer),loaded,lambda _:None)
        elif kind=='activity':
            peer,status=payload
            from .chat_activity import remember_typing, schedule_refresh, TYPING_SECONDS
            schedule_refresh(self)
            if status is None:
                # The event already carries presence on the backend. A second
                # header/avatar fetch used to blank the entire header and move
                # the controls for every presence change, even while typing.
                presence = getattr(self.service.backend, '_presence', {})
                if peer == self.active and peer in presence:
                    from .telegram_actions import activity_text
                    self._presence_revision = object()
                    self.header_base_status = activity_text(presence[peer], self.preferences.values.get('show_seconds', False))
                    if getattr(self, '_activity_timer', None) is None:
                        self.activity.set(self.header_base_status)
                return
            remember_typing(self, peer, status)
            if status:
                self.root.after(TYPING_SECONDS * 1000 + 100, lambda:schedule_refresh(self))
            if peer == self.active:
                if getattr(self, '_activity_timer', None) is not None:
                    self.root.after_cancel(self._activity_timer)
                    self._activity_timer = None
                self.activity.set(status or getattr(self, 'header_base_status', ''))
                if status:
                    def restore():
                        self._activity_timer = None
                        if (account, peer) == (self.ui_account, self.active):
                            self.activity.set(getattr(self, 'header_base_status', ''))
                    self._activity_timer = self.root.after(TYPING_SECONDS * 1000, restore)
        elif kind=='reaction':
            peer,ident=payload
            if peer!=self.active or not any(m.id==ident for m in self.messages): return
            backend=self.service.backend
            async def fetch(): return backend.message(await backend.checked_message(peer,ident))
            def loaded(message):
                if (account,peer)==(self.ui_account,self.active):
                    self.messages=[message if m.id==ident else m for m in self.messages]; self.render_messages(False)
            self.worker.submit(fetch(),loaded,lambda _:None)
        elif kind=='wallpaper':
            peer=payload; key=f'{account}:{peer}'
            from .customization_sync import sync_enabled, wallpaper_is_local
            if not sync_enabled(self.preferences) or wallpaper_is_local(self,account,peer): return
            if key in self.wallpapers:
                updated=dict(self.wallpapers); updated.pop(key)
                updated.pop(key + ':fill', None)
                try:
                    write_json(self.wallpapers_file,updated)
                    from .interface_windows import share_view_value
                    share_view_value(self, 'wallpapers', updated)
                except OSError: pass
            if peer==self.active: self.refresh_wallpaper()
        elif kind=='chat_theme' and payload==self.active:
            self.refresh_wallpaper()
        elif kind=='pins' and payload==self.active:
            self.pinned_button.configure(text='⋯ •')

    def decorate_chat_status(self,peer,chat=None):
        if self.demo:return
        if chat is None:chat=next((c for c in self.chats if c.id==peer),None)
        if not chat or not chat.emoji_status_id:return
        account,backend=self.ui_account,self.service.backend
        widget=self.chat_list;key=(account,peer,'avatar')
        status=(chat.emoji_status_id,id(self.avatar_images.get(key)))
        cache=getattr(self,'_avatar_status',None)
        if cache is None:cache=self._avatar_status={}
        if cache.get((account,peer))==status and (account,peer,'status-composite') in self.avatar_images:return
        pending=getattr(self,'_avatar_status_pending',None)
        if pending is None:pending=self._avatar_status_pending=set()
        request=(account,peer,status)
        if request in pending:return
        pending.add(request)
        def current():
            if account!=self.ui_account or widget is not self.chat_list or not widget.winfo_exists() or not widget.exists(str(peer)):return False
            chat=getattr(self,'_chat_by_id',{}).get(peer)
            if chat is not None and chat.emoji_status_id!=status[0]:return False
            return cache.get((account,peer))!=(status[0],id(self.avatar_images.get(key))) or (account,peer,'status-composite') not in self.avatar_images
        def loaded(path):
            pending.discard(request)
            if not path or not current():return
            def painted(emoji):
                from PIL import Image,ImageTk
                px=getattr(self,'_avatar_px',30)
                canvas=Image.new('RGBA',(px+26,max(px,20)+2),(0,0,0,0))
                avatar=self.avatar_images.get(key)
                try:
                    if avatar:
                        image=ImageTk.getimage(avatar)
                        try:canvas.alpha_composite(image,(0,0))
                        finally:image.close()
                    image=ImageTk.getimage(emoji)
                    try:canvas.alpha_composite(image,(px+4,max(0,(px-20)//2+1)))
                    finally:image.close()
                    photo=ImageTk.PhotoImage(canvas,master=self.root)
                finally:canvas.close()
                self.remember_avatar((account,peer,'status-composite'),photo)
                cache[(account,peer)]=(status[0],id(avatar))
                self.show_avatar(widget,peer,photo)
            tint = DesktopModern.status_tint(self, status[0], account)
            self.request_photo(path,(20,20),painted,owner=widget,valid=current,enabled=False,tint=tint)
        self.emoji_art(chat.emoji_status_id,account,backend,loaded)

    def message_browser(self,media=False,peer=None):
        peer=self.active if peer is None else peer
        if self.busy or peer is None or self.demo:return
        from .shared_media import SharedMediaBrowser
        SharedMediaBrowser(self,media,peer)

    def ensure_message_accents(self):
        if self.demo or self.active is None: return
        account,peer,backend=self.ui_account,self.active,self.service.backend
        if account not in self.message_palettes and account not in self.palette_pending:
            self.palette_pending.add(account)
            def loaded(palettes):
                self.palette_pending.discard(account); self.message_palettes[account]=palettes
                if account==self.ui_account and getattr(self,'_canvas_chat_view',self.preferences.values['bubbles']): self.bubble_view.render(self.messages,False)
            self.worker.submit(backend.message_palettes(),loaded,lambda _,done=loaded:done({}))
        present={m.id for m in self.messages}
        missing={m.reply_to_id for m in self.messages if m.reply_to_id and getattr(m, 'quote_peer', None) in (None, 0, peer) and m.reply_to_id not in present and (account,peer,m.reply_to_id) not in self.reply_cache and (account,peer,m.reply_to_id) not in self.reply_pending}
        if missing:
            keys={(account,peer,ident) for ident in missing}; self.reply_pending.update(keys)
            def loaded(replies):
                self.reply_pending.difference_update(keys)
                self.remember_replies({(account,peer,ident):replies.get(ident) for ident in missing})
                if (account,peer)==(self.ui_account,self.active):
                    self.render_messages(False); self.update_reply()
            self.worker.submit(backend.reply_contexts(peer,missing),loaded,lambda _:loaded({}))

    def message_accent(self,message):
        from .themes import resolve_theme
        dark=resolve_theme(self.preferences.values['theme'])=='dark'
        defaults=['#e17076','#eda86c','#a695e7','#7bc862','#6ec9cb','#65aadd','#e98abd'] if dark else ['#c5424b','#a46019','#7654b0','#387e28','#208688','#2979ac','#b04488']
        color=message.sender_color
        if color is None: color=abs(message.sender_id or 0)%7
        palette=self.message_palettes.get(self.ui_account,{}).get(color,{})
        colors=palette.get('dark' if dark else 'light',[])
        return [f'#{value:06x}' for value in colors] if colors else [defaults[color%7]]
