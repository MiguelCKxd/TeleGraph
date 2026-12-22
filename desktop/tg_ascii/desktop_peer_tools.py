"""Explicit membership actions, timed mute and lazy call history."""
from tkinter import ttk
from .app_dialogs import Choice, messagebox
from .i18n import tr
from .advanced_features import feature_enabled
from .peer_tools import MUTE_PRESETS


class DesktopPeerTools:
    def complex_settings(self):
        if getattr(self, '_chat_only', False):
            self._linked_owner.complex_settings()
            return
        from .desktop_settings import SETTINGS_CATEGORIES
        self._settings_category = SETTINGS_CATEGORIES.index('Funciones complejas')
        self.open_fixed_settings()
        picker = getattr(self, '_settings_picker', None)
        if picker is not None and picker.winfo_exists():
            picker.current(self._settings_category)
            self._settings_choose()
        if hasattr(self, 'settings_page'):
            self.notebook.select(self.settings_page)
        picker=getattr(self,'_settings_picker',None)
        if picker is not None and picker.winfo_exists():
            picker.current(7)
            self._settings_choose()

    def show_my_profile(self):
        if self.busy or self.demo:
            return
        backend, account = self.service.backend, self.ui_account
        ident = backend.account_profile.user_id
        if ident is not None:
            return self.show_contact_profile(ident)
        def loaded(profile):
            if account == self.ui_account and backend is self.service.backend:
                self.show_contact_profile(profile['id'])
        self.call(backend.profile(), loaded, tr('Cargando...'))

    def membership_action(self, peer, leave=False, profile=None):
        if self.busy or self.demo:
            return
        backend, account = self.service.backend, self.ui_account
        def valid():
            return not self.busy and account == self.ui_account and backend is self.service.backend
        def ready(current):
            if not valid():
                return
            if current.get('kind') not in ('group', 'channel'):
                return
            if not leave and current.get('member'):
                self.status.set(tr('Ya perteneces a este grupo o canal.'));return
            label = 'Salir del grupo o canal' if leave else ('Solicitar unirse' if current.get('join_request') else 'Unirse')
            if not messagebox.askyesno(tr(label), tr(label) + '?\n' + current['name'], parent=self.root) or not valid():
                return
            def done(result):
                if account != self.ui_account or backend is not self.service.backend:
                    return
                if isinstance(result, dict) and result.get('requested'):
                    self.status.set(tr('Solicitud enviada. Un administrador debe aprobarla.'))
                    return
                if leave and self.active == peer:
                    if getattr(self, '_chat_only', False):
                        self.close()
                        return
                    self.stash_account()
                    self.active = None
                    self.messages = []
                    self.render_messages(False)
                self.refresh()
            self.call(backend.leave_chat(peer) if leave else backend.join_chat(peer), done, tr('Guardando...'))
        if profile is None:
            self.call(backend.profile(peer), ready, tr('Cargando...'))
        else:
            ready(profile)

    def invite_dialog(self, token):
        if self.demo or self.busy:
            return
        backend, account = self.service.backend, self.ui_account
        def valid():
            return account == self.ui_account and backend is self.service.backend and not self.busy
        def loaded(invite):
            if not valid():
                return
            from telethon import types, utils
            if isinstance(invite, types.ChatInviteAlready):
                self.call(backend.resolve_chat(utils.get_peer_id(invite.chat)), self.open_resolved, tr('Cargando...'))
                return
            title = getattr(invite, 'title', tr('Grupo o canal'))
            label = tr('Solicitar unirse') if getattr(invite, 'request_needed', False) else tr('Unirse')
            if not messagebox.askyesno(label, label + '?\n' + title, parent=self.root) or not valid():
                return
            def joined(result):
                if not valid():
                    return
                if result.get('requested'):
                    self.status.set(tr('Solicitud enviada. Un administrador debe aprobarla.'))
                elif result.get('peer') is not None:
                    self.call(backend.resolve_chat(result['peer']), self.open_resolved, tr('Cargando...'))
                else:
                    self.refresh()
            self.call(backend.join_invite(token), joined, tr('Guardando...'))
        self.call(backend.inspect_invite(token), loaded, tr('Cargando...'))

    def mute_menu(self, peer):
        if self.busy or self.demo:
            return
        from .app_dialogs import popup_menu
        backend, account = self.service.backend, self.ui_account
        def valid():
            return not self.busy and account == self.ui_account and backend is self.service.backend
        def save(seconds):
            if not valid():
                return
            self.call(backend.mute_chat(peer, seconds != 0, duration=seconds),
                      lambda _: self.refresh() if account == self.ui_account and backend is self.service.backend else None,
                      tr('Guardando...'))
        def custom():
            if not valid():
                return
            window, body = self.dialog('Duración del silenciado', '420x260')
            value = self.field(body, 'Duración', '1')
            unit = Choice(body, values=[tr('Minutos'), tr('Horas'), tr('Días')]); unit.current(1); unit.pack(fill='x', pady=8)
            def apply():
                if not valid() or not window.winfo_exists():
                    return
                try:
                    count = int(value.get())
                    if not 1 <= count <= 36500 or unit.current() not in (0, 1, 2):
                        raise ValueError(tr('Duración no válida.'))
                    seconds = count * (60, 3600, 86400)[unit.current()]
                except ValueError as exc:
                    self.show_error(exc); return
                window.destroy(); save(seconds)
            ttk.Button(body, text=tr('Silenciar'), command=apply).pack(fill='x', pady=12)
        popup_menu(self.root, [(tr('Activar sonido'), lambda: save(0)), None,
            *[(tr(label), lambda seconds=seconds: save(seconds)) for seconds, label in MUTE_PRESETS],
            (tr('Duración personalizada…'), custom)])

    def build_call_history_tab(self):
        page = self.call_page = ttk.Frame(self.notebook, padding=12)
        self.notebook.insert(1, page, text=tr('Llamadas'))
        if not feature_enabled(self, 'call_history'):
            text = tr('El registro de llamadas está desactivado. Puedes activarlo en Funciones complejas.')
            ttk.Label(page, text=text, wraplength=520).pack(fill='x', pady=20)
            ttk.Button(page, text=tr('Funciones complejas'), command=self.complex_settings).pack(anchor='w')
            return
        from .desktop_call_history import CallHistory
        self.call_history_tab = CallHistory(self, page)
