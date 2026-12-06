"""A native Wear OS export form backed by the mobile account's export job."""


class ExportScreen:
    def __init__(self, app, tr):
        self.app, self.tr = app, tr
        self.peer, self.account = app.open_peer, app.active_account
        self.format, self.media, self.limit = 'html', False, '20'
        self.job = self.label = None
        self.starting = False
        self.name = app.open_name

    def visible(self):
        app = self.app
        return (app.screen == 'export' and app.active_account == self.account and app.open_peer == self.peer
                and app.export_screen is self)

    def open(self):
        app, tr = self.app, self.tr
        app.screen = 'export'
        app.page(app.label(tr('Cargando...')), app.button(tr('Volver'), self.back))

        def ready(info):
            if self.visible():
                self.name = info['name']
                if info['job']:
                    self.update(info['job'])
                else:
                    self.form()

        app.run('export_info', peer=self.peer, account=self.account, done=ready)

    def back(self):
        self.app.show_chat(scroll_to_latest=False)

    def change_format(self):
        self.format = 'json' if self.format == 'html' else 'html'
        self.form()

    def toggle_media(self):
        self.media = not self.media
        self.form()

    def change_limit(self, field):
        self.limit = field.value or ''

    def form(self):
        app, tr = self.app, self.tr
        rows = [app.button('< ' + tr('Volver'), self.back), app.label(self.name),
                app.label(tr('En los chats públicos solo se exportan tus mensajes.')),
                app.button(tr('Formato') + ' · ' + self.format.upper(), self.change_format),
                app.button(('✓ ' if self.media else '○ ') + tr('Incluir archivos multimedia'), self.toggle_media)]
        if self.media:
            rows.extend([app.label(tr('Tamaño máximo por archivo (MiB)')),
                         app.text_input(value=self.limit, on_change=self.change_limit, size=11)])
        rows.append(app.button(tr('Exportar chat'), self.start))
        app.page(*rows)

    def start(self):
        if not self.visible() or self.starting:
            return
        try:
            limit = int(self.limit) if self.media else 20
            if not 1 <= limit <= 4096:
                raise ValueError()
        except (ValueError, TypeError):
            self.app.toast(self.tr('Tamaño máximo por archivo (MiB)') + ' · 1–4096')
            return
        self.starting = True
        self.app.loop.create_task(self.submit(limit))

    async def submit(self, limit):
        app = self.app
        try:
            job = await app.call('export_start', peer=self.peer, account=self.account, format=self.format,
                                 include_media=self.media, max_file_bytes=limit * 1048576)
            self.update(job)
            if self.visible():
                self.update(await app.call('export_status', account=self.account, peer=self.peer, id=job['id']))
        except Exception:
            if self.visible():
                app.toast(self.tr('No disponible'))
        finally:
            self.starting = False

    def update(self, job):
        if not self.visible() or (job.get('account'), job.get('peer')) != (self.account, self.peer):
            return
        if self.job and (self.job['id'] != job['id'] or self.job['revision'] > job['revision']):
            return
        app, tr = self.app, self.tr
        state = job['state']
        message = ' · '.join(tr(label) + ' ' + str(job[key]) for label, key in
                             [('Mensajes', 'messages'), ('Archivos', 'files'), ('Omitidos', 'skipped')])
        if job.get('scope') == 'own':
            message += '\n' + tr('En los chats públicos solo se exportan tus mensajes.')
        if state == 'error':
            message = tr(job.get('error_label') or 'No disponible') + ' (' + str(job['error']) + ')'
            if job.get('retry_after'):
                message += ' · ' + str(job['retry_after']) + ' s'
        elif state == 'cancelled':
            message = tr('Cancelado')
        unchanged = self.job and self.job['state'] == state
        self.job = job
        if unchanged and self.label is not None:
            from .app import round_wrap
            self.label.text = round_wrap(message, 11 * app.look.get('scale', 1))
            return
        self.label = app.label(message)
        rows = [app.button('< ' + tr('Volver'), self.back), app.label(self.name), self.label]
        args = dict(account=self.account, peer=self.peer, id=job['id'])
        if state == 'working':
            rows.append(app.button(tr('Cancelar'), lambda: app.run('export_cancel', **args, done=self.update)))
        else:
            if state == 'ready':
                def delivered(result):
                    if self.visible():
                        label = 'Listo' if result['opened'] else 'Cancelado' if result.get('cancelled') else 'No disponible'
                        app.toast(tr(label))
                def deliver(action):
                    app.run('export_open', **args, action=action, done=delivered)
                rows.extend([app.button(tr('Guardar como…'), lambda: deliver('choose')),
                             app.button(tr('Descargas'), lambda: deliver('save')),
                             app.button(tr('Compartir'), lambda: deliver('share'))])
            def discarded(_):
                if self.visible():
                    self.back()
            rows.append(app.button(tr('Descartar'), lambda: app.run('export_discard', **args, done=discarded)))
        app.page(*rows)
