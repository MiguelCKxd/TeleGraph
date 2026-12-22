"""Desktop story composer. Every route uses this account-pinned editor."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import asyncio
import tkinter as tk
from tkinter import ttk

from . import story_publishing as posting
from .app_dialogs import Choice, filedialog, messagebox, simpledialog
from .desktop_cloud import direct_button
from .desktop_story_camera import Capture, available
from .desktop_story_media import edited, open_media, parts
from .desktop_story_session import Progress, StorySession
from .i18n import tr


AUDIENCES = {'contacts': 'Contacts only', 'everyone': 'Everyone', 'close': 'Close friends',
             'selected': 'Selected contacts'}
FORMATS = {'': 'None', 'bold': 'Bold', 'italic': 'Italic', 'underline': 'Underline',
           'strike': 'Strikethrough', 'spoiler': 'Spoiler', 'code': 'Monospace', 'quote': 'Quote'}


def row(parent):
    box = ttk.Frame(parent)
    box.pack(fill='x', pady=3)
    return box


def button(parent, title, action):
    widget = ttk.Button(parent, text=tr(title), command=action)
    widget.pack(side='left', padx=2, fill='x', expand=True)
    return widget


def choice(parent, labels, selected=0, callback=None):
    widget = Choice(parent, values=[tr(label) for label in labels])
    widget.current(selected)
    widget.pack(fill='x', pady=4)
    if callback:
        widget.bind('<<ComboboxSelected>>', lambda _: callback())
    return widget


def flag(parent, label, initial=False, command=None):
    var = tk.BooleanVar(parent, initial)
    ttk.Checkbutton(parent, text=tr(label), variable=var, command=command).pack(anchor='w', pady=3)
    return var


def entry(parent, title, value=''):
    box = row(parent)
    ttk.Label(box, text=tr(title)).pack(side='left')
    var = tk.StringVar(box, value)
    ttk.Entry(box, textvariable=var, width=14).pack(side='right', padx=4)
    return var


def label(parent, title='', **kwargs):
    widget = ttk.Label(parent, text=tr(title), **kwargs)
    widget.pack(anchor='w', pady=4)
    return widget


def report(error):
    return tr(str(error)) if isinstance(error, (ValueError, PermissionError)) else tr('Story unavailable.')


def caption_options(caption, style):
    if not style or not caption:
        return []
    return [dict(type=style, offset=0, length=len(caption.encode('utf-16-le')) // 2)]


class StoryEditor:
    def __init__(self, app):
        self.app, self.session = app, StorySession(app)
        self.window, self.frame = app.dialog('Publish story', '800x690', unique=False)
        self.window._replaceable_dialog = None
        self.window.bind('<Destroy>', self._destroyed, add='+')
        self.window.bind('<Escape>', self.close)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.policy, self.targets, self.request = None, [0], 0
        self.media = self.image = self.capture = self.local = None
        self.contacts, self.albums, self.areas = {}, set(), []
        self.people = {a: set() for a in AUDIENCES}
        self.music = self.dragging = None
        self.turns, self.loading, self.busy = 0, False, False
        self.panel = ttk.Frame(self.frame)
        self.panel.pack(fill='both', expand=True)
        head = row(self.panel)
        label_box = ttk.Label(head, text=tr('Post as'))
        label_box.pack(side='left', padx=4)
        self.target = Choice(head, values=[tr('Personal account')])
        self.target.current(0)
        self.target.pack(side='left', fill='x', expand=True, padx=4)
        self.target.bind('<<ComboboxSelected>>', lambda _: self.refresh())
        button(head, 'Refresh', self.refresh)
        self.limits = label(self.panel, wraplength=680)
        body = ttk.Frame(self.panel)
        body.pack(fill='both', expand=True)
        self.left = ttk.Frame(body)
        self.left.pack(side='left', anchor='n', padx=(0, 10))
        self.mode = choice(self.left, ('Photo', 'Video', 'Live'), callback=self.mode_changed)
        self.sources = row(self.left)
        self.file_button = button(self.sources, 'Choose file', self.choose)
        self.camera_button = button(self.sources, 'Camera', self.camera)
        if not available():
            self.camera_button.state(['disabled'])
        self.canvas = tk.Canvas(self.left, width=266, height=350, bg='#14171a', highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind('<Button-1>', self.grab)
        self.canvas.bind('<B1-Motion>', self.move)
        self.canvas.bind('<ButtonRelease-1>', lambda _: setattr(self, 'dragging', None))
        self.camera_controls = ttk.Frame(self.left)
        self.shutter = button(self.camera_controls, 'Photo', self.shoot)
        button(self.camera_controls, 'Close', self.stop_capture)
        self.filename = label(self.left, 'Choose a JPEG, PNG or MP4 file.', wraplength=264)
        self.tools = ttk.Notebook(body)
        self.tools.pack(fill='both', expand=True)
        self.caption_page, self.privacy_page, self.effects_page = (
            self.page(title) for title in ('Caption', 'Privacy', 'Story elements'))
        self.photo_box, self.video_box = ttk.Frame(self.caption_page), ttk.Frame(self.caption_page)
        button(row(self.photo_box), 'Rotate', self.rotate)
        self.flip = flag(self.photo_box, 'Flip', command=self.draw)
        label(self.photo_box, 'Contrast')
        self.contrast = ttk.Scale(self.photo_box, from_=25, to=175, value=100, command=lambda _: self.draw())
        self.contrast.pack(fill='x')
        label(self.video_box, 'Trim video')
        self.start = entry(self.video_box, 'Start time', '0')
        self.finish = entry(self.video_box, 'End time')
        self.cover = entry(self.video_box, 'Video cover', '0')
        button(row(self.video_box), 'Preview', self.preview_frame)
        self.mute = flag(self.video_box, 'Mute video')
        self.microphone = flag(self.video_box, 'Microphone', True)
        label(self.caption_page, 'Caption')
        self.caption = tk.Text(self.caption_page, height=4, width=36, wrap='word', undo=True)
        self.caption.pack(fill='x', pady=3)
        self.caption.bind('<KeyRelease>', lambda _: self.counter())
        self.count = label(self.caption_page)
        label(self.caption_page, 'Caption formatting')
        self.style = choice(self.caption_page, FORMATS.values())
        self.build_privacy()
        self.build_elements()
        from .desktop_story_live import LivePanel
        self.live = LivePanel(self)
        self.notice = label(self.frame, wraplength=680)
        self.send = button(row(self.panel), 'Publish story', self.publish)
        self.mode_changed()
        if self.session.has_external():
            self.busy = True
            self.panel.pack_forget()
            self.notice.configure(text=tr('Cargando...'))
            self.run(asyncio.wait_for(self.session.restore(), 35), self.restored, self.restore_failed)
        else:
            self.refresh()
        self.window.after(250, self.guard)

    def restored(self, active):
        session = self.session.live
        if active and session and not session.ended:
            self.policy = dict(peer=session.destination, allowed=True)
            self.live.external.set(True)
            self.live.allow.set(session.enabled)
            self.live.price.set(str(session.price))
            self.live.started(None)
        else:
            self.busy = False
            self.notice.configure(text='')
            self.panel.pack(fill='both', expand=True, before=self.notice)
            self.refresh()

    def restore_failed(self, error):
        self.notice.configure(text=report(error))
        controls = row(self.frame)

        def retry():
            controls.destroy()
            self.notice.configure(text=tr('Cargando...'))
            self.run(asyncio.wait_for(self.session.restore(), 35), self.restored, self.restore_failed)
        button(controls, 'Retry', retry)
        button(controls, 'Close', self.window.destroy)

    def page(self, name):
        page = ttk.Frame(self.tools, padding=10)
        self.tools.add(page, text=tr(name))
        return page

    def close(self, event=None):
        if self.session.live:
            if self.session.live.rtmp:
                self.window.destroy()
            else:
                self.live.end()
        elif not self.busy or messagebox.askyesno(tr('Publish story'), tr('Discard this story?'), parent=self.window):
            self.window.destroy()
        return 'break'

    def _destroyed(self, event):
        if event.widget is self.window:
            self.session.closed = True
            if self.capture:
                self.capture.stop.set()
            if getattr(self.app, '_story_editor', None) is self:
                self.app._story_editor = None
            self.local = None

    def guard(self):
        if not self.session.valid():
            self.window.destroy()
            return
        self.window.after(250, self.guard)

    def run(self, operation, done, failed=None):
        def receive(value):
            if self.session.valid():
                done(value)

        def error(exc):
            if self.session.valid():
                if failed:
                    failed(exc)
                else:
                    self.notice.configure(text=report(exc))
        return self.app.worker.submit(operation, receive, error)

    def mode_changed(self):
        if self.capture:
            self.stop_capture()
        mode = self.mode.current()
        self.photo_box.pack_forget()
        self.video_box.pack_forget()
        if mode != 2:
            (self.video_box if mode else self.photo_box).pack(fill='x', pady=4)
        self.live.show(mode == 2)
        self.tools.tab(self.effects_page, state='disabled' if mode == 2 else 'normal')
        self.file_button.state(['disabled' if mode == 2 else '!disabled'])
        self.camera_button.state(['disabled' if mode == 2 or not available() else '!disabled'])
        self.send.configure(text=tr('Start live stream' if mode == 2 else 'Publish story'))
        self.draw()
        self.update_send()

    def update_send(self):
        policy = self.policy
        valid = policy and policy['allowed'] and self.target.current() >= 0
        valid = valid and policy['peer'] == self.targets[self.target.current()]
        mode = self.mode.current()
        ready = mode == 2 or (self.media and bool(self.media.duration) == bool(mode))
        self.send.state(['!disabled' if valid and ready and not (self.capture or self.loading or self.busy)
                         else 'disabled'])

    def refresh(self):
        if self.busy or self.target.current() < 0:
            return
        self.request += 1
        number = self.request
        peer = self.targets[self.target.current()]
        self.policy = None
        self.albums.clear()
        self.album_button.state(['disabled'])
        self.period.state(['disabled'])
        self.style.state(['disabled'])
        self.live.clear_key()
        self.limits.configure(text=tr('Loading...'))
        self.update_send()

        def apply(policy):
            if number != self.request:
                return
            self.policy = policy
            self.targets = list(policy['targets'])
            self.target.configure(values=list(policy['targets'].values()))
            self.target.current(self.targets.index(peer))
            self.period.configure(values=[f'{p//3600} h' for p in policy['periods']])
            self.period.current(policy['periods'].index(86400))
            self.period.state(['!disabled'])
            if policy['albums']:
                self.album_button.state(['!disabled'])
            self.album_button.configure(text=tr('Story albums'))
            if policy['entities']:
                self.style.state(['!disabled'])
            else:
                self.style.current(0)
            details = [('Available stories', 'remaining'), ('Active story limit', 'active_limit'),
                       ('Weekly limit', 'weekly'), ('Monthly limit', 'monthly')]
            self.limits.configure(text=tr(policy['error']) if policy['error'] else '   ·   '.join(
                f'{tr(k)} {policy[v]}' for k, v in details if policy[v] >= 0))
            self.counter()
            self.update_send()

        def failed(exc):
            if number == self.request:
                self.limits.configure(text=report(exc))
        self.run(self.session.options(peer), apply, failed)

    def counter(self):
        size = len(self.caption.get('1.0', 'end-1c'))
        if self.policy:
            self.count.configure(text=f"{size} / {self.policy['caption_limit']}")

    def build_privacy(self):
        page = self.privacy_page
        label(page, 'Who can see your story?')
        self.audience = choice(page, AUDIENCES.values(), callback=self.audience_changed)
        self.people_button = button(row(page), 'Exclude people', self.select_people)
        direct_button(page, self.app, 'friends', valid=self.session.valid).pack(fill='x', pady=5)
        self.pin = flag(page, 'Post to my profile')
        self.allow = flag(page, 'Allow screenshots', True)
        self.post_options = ttk.Frame(page)
        self.post_options.pack(fill='x')
        label(self.post_options, 'Story duration')
        self.period = choice(self.post_options, ('24 h',))
        self.album_button = button(row(self.post_options), 'Story albums', self.select_albums)

    def audience_key(self):
        return list(AUDIENCES)[self.audience.current()]

    def audience_changed(self):
        audience = self.audience_key()
        title = 'Selected contacts' if audience == 'selected' else 'Exclude people'
        self.people_button.configure(text=f'{tr(title)} ({len(self.people[audience])})')

    def select_people(self):
        if not self.contacts:
            def loaded(data):
                self.contacts = data
                if data:
                    self.select_people()
                else:
                    self.notice.configure(text=tr('No results'))
            self.run(self.session.contacts(), loaded)
            return
        key = self.audience_key()
        self.pick('Selected contacts' if key == 'selected' else 'Exclude people', self.contacts,
                  self.people[key], self.audience_changed)

    def select_albums(self):
        policy = self.policy
        if policy:
            def saved():
                self.album_button.configure(text=f"{tr('Story albums')} ({len(self.albums)})")
            self.pick('Story albums', policy['albums'], self.albums, saved)

    def pick(self, title, items, chosen, done):
        dialog = tk.Toplevel(self.window)
        dialog.transient(self.window)
        dialog.title(tr(title))
        panel = ttk.Frame(dialog, padding=12)
        panel.pack(fill='both', expand=True)
        search = ttk.Entry(panel)
        search.pack(fill='x')
        listing = tk.Listbox(panel, height=15, width=40, exportselection=False)
        listing.pack(fill='both', expand=True)
        visible, selected = [], set(chosen)

        def draw(*_):
            query = search.get().strip().casefold()
            listing.delete(0, 'end')
            visible[:] = [i for i in items if query in items[i].casefold()]
            for ident in visible:
                listing.insert('end', ('☑ ' if ident in selected else '☐ ') + items[ident])

        def toggle(index):
            if 0 <= index < len(visible):
                pos = listing.yview()[0]
                selected.symmetric_difference_update([visible[index]])
                draw()
                listing.yview_moveto(pos)
                listing.activate(index)
            return 'break'

        def save():
            if len(selected) > (100 if title == 'Story albums' else 200):
                messagebox.showerror(tr(title), tr(posting.BAD), parent=dialog)
                return
            chosen.clear()
            chosen.update(selected)
            done()
            dialog.destroy()

        listing.bind('<Button-1>', lambda e: toggle(listing.nearest(e.y)))
        listing.bind('<space>', lambda _: toggle(listing.index('active')))
        search.bind('<KeyRelease>', draw)
        draw()
        button(row(panel), 'Done', save)
        dialog.grab_set()
        search.focus_set()

    def choose(self):
        path = filedialog.askopenfilename(parent=self.window, title=tr('Choose a JPEG, PNG or MP4 file.'),
            filetypes=[(tr('Photo') + ' / ' + tr('Video'), '*.jpg *.jpeg *.png *.mp4')])
        if path and self.session.valid():
            self.load(Path(path))

    def load(self, path, local=None):
        if self.loading or self.capture:
            return
        self.loading = True
        self.update_send()
        self.notice.configure(text=tr('Loading...'))

        def loaded(result):
            self.media, self.image = result
            self.local = local  # Keep a private capture directory alive until the media is replaced.
            self.turns = 0
            self.flip.set(False)
            self.contrast.set(100)
            self.start.set('0')
            self.finish.set(str(self.media.duration))
            self.cover.set('0')
            self.mute.set(False)
            self.areas.clear()
            self.elements.delete(0, 'end')
            self.loading = False
            self.mode.current(int(bool(self.media.duration)))
            self.notice.configure(text='')
            self.mode_changed()

        def failed(exc):
            self.loading = False
            self.notice.configure(text=report(exc))
            self.update_send()
        self.run(asyncio.to_thread(open_media, path), loaded, failed)

    def preview_frame(self):
        media = self.media
        if not media or not media.duration:
            return
        try:
            stamp = posting.number(float(self.cover.get()), 0, media.duration)
        except ValueError:
            self.notice.configure(text=tr(posting.BAD))
            return

        def loaded(result):
            if result[0] == self.media and stamp == self.cover_number():
                self.image = result[1]
                self.draw()
        self.run(asyncio.to_thread(open_media, media.path, stamp), loaded)

    def cover_number(self):
        try:
            return float(self.cover.get())
        except ValueError:
            return -1

    def rotate(self):
        self.turns = (self.turns + 1) % 4
        self.draw()

    def photo_options(self):
        return dict(turns=self.turns, mirror=self.flip.get(), contrast=self.contrast.get())

    def draw(self):
        from PIL import ImageTk
        self.canvas.delete('all')
        self.bounds = None
        mode = self.mode.current()
        show = mode != 2 and self.media and bool(mode) == bool(self.media.duration)
        self.filename.configure(text=self.media.path.name if show else tr('Live' if mode == 2 else
                                'Choose a JPEG, PNG or MP4 file.'))
        image = self.capture.preview if self.capture else (self.image if show else None)
        if image is None:
            self.canvas.create_text(133, 175, text=self.mode.get(), fill='white')
            return
        image = image.copy()
        if not mode and not self.capture:
            image = edited(image, **self.photo_options())
        image.thumbnail((266, 350))
        self.preview = ImageTk.PhotoImage(image, master=self.canvas)
        self.canvas.create_image(133, 175, image=self.preview)
        if self.capture:
            return
        x, y = 133 - image.width / 2, 175 - image.height / 2
        self.bounds = (x, y, image.width, image.height)
        for i, area in enumerate(self.areas):
            cx, cy = x + image.width * area['x']/100, y + image.height * area['y']/100
            text = self.area_text(area)
            mark = self.canvas.create_text(cx, cy, text=text, fill='white', tags=(str(i),))
            bg = self.canvas.create_rectangle(*self.canvas.bbox(mark), fill='#24272a', outline='', tags=(str(i),))
            self.canvas.tag_lower(bg, mark)

    def grab(self, event):
        tags = self.canvas.gettags('current')
        if tags and tags[0].isdigit():
            self.dragging = int(tags[0])

    def move(self, event):
        if not self.bounds or self.dragging is None or self.dragging >= len(self.areas):
            return
        x, y, w, h = self.bounds
        self.areas[self.dragging].update(x=max(0, min(100, 100*(event.x-x)/w)),
                                         y=max(0, min(100, 100*(event.y-y)/h)))
        self.draw()

    def camera(self):
        if self.capture or self.loading or self.mode.current() == 2:
            return
        capture = self.capture = Capture()
        local = TemporaryDirectory(prefix='telegraph-capture-')
        video = self.mode.current() == 1
        self.update_send()
        self.file_button.state(['disabled'])
        self.camera_button.state(['disabled'])
        self.shutter.configure(text=tr('Start recording' if video else 'Photo'))
        self.shutter.state(['disabled'])
        self.camera_controls.pack(fill='x')
        self.notice.configure(text=tr('Loading...'))

        def render():
            if not self.session.valid() or self.capture is not capture:
                return
            if capture.preview is not None:
                self.shutter.state(['!disabled'])
                self.notice.configure(text=f'{capture.seconds} s' if capture.shutter.is_set() else '')
                self.draw()
            self.window.after(100, render)

        def finished(path=None):
            self.capture = None
            self.camera_controls.pack_forget()
            self.notice.configure(text='')
            self.mode_changed()
            if path:
                self.load(path, local)

        def failed(exc):
            finished()
            self.notice.configure(text=report(exc))
        render()
        self.run(capture.open(local, video, self.microphone.get(), self.session.check), finished, failed)

    def shoot(self):
        if not self.capture:
            return
        if self.capture.shutter.is_set():
            self.stop_capture()
        else:
            self.capture.shutter.set()
            self.shutter.configure(text=tr('Stop recording'))

    def stop_capture(self):
        if self.capture:
            self.capture.stop.set()
            self.shutter.state(['disabled'])

    def build_elements(self):
        page = self.effects_page
        label(page, 'Move on the preview')
        for key, title in [('reaction', 'Add reaction'), ('link', 'Add link'),
                           ('location', 'Add location'), ('weather', 'Add weather')]:
            button(row(page), title, lambda k=key: self.add_area(k))
        self.elements = tk.Listbox(page, height=4, exportselection=False)
        self.elements.pack(fill='x')
        button(row(page), 'Remove', self.remove_area)
        self.song = label(page, 'Add music', wraplength=320)
        actions = row(page)
        button(actions, 'Search', self.find_music)
        button(actions, 'Remove', lambda: self.set_music(None))

    @staticmethod
    def area_text(area):
        if area['type'] == 'reaction':
            return area['emoji']
        if area['type'] == 'weather':
            return f"{area['emoji']} {area['temperature']:g} °C"
        if area['type'] == 'location':
            return f"{area['lat']:g}, {area['lon']:g}"
        return area['url'][:24]

    def add_area(self, kind):
        if not self.policy:
            return
        area = dict(type=kind, x=50, y=15 + 10*(len(self.areas) % 8), w=20 if kind == 'reaction' else 40, h=10)

        def ask(title, initial=''):
            result = simpledialog.askstring(tr('Story elements'), tr(title), initialvalue=initial, parent=self.window)
            if result is None:
                raise InterruptedError()
            return result.strip()

        try:
            if kind == 'reaction':
                area.update(emoji=ask('Emoji', '❤️'))
            elif kind == 'link':
                if not self.policy['links']:
                    self.notice.configure(text=tr('Telegram Premium'))
                    return
                area.update(url=ask('Story link', 'https://'))
            elif kind == 'location':
                area.update(lat=float(ask('Latitude')), lon=float(ask('Longitude')))
            else:
                area.update(emoji=ask('Emoji', '☀️'), temperature=float(ask('Temperature (°C)')))
            posting.areas(dict(areas=self.areas + [area]), self.policy)
        except InterruptedError:
            return
        except ValueError:
            self.notice.configure(text=tr(posting.BAD))
            return
        self.areas.append(area)
        self.elements.insert('end', self.area_text(area))
        self.notice.configure(text='')
        self.draw()

    def remove_area(self):
        if self.elements.curselection():
            index = self.elements.curselection()[0]
            self.areas.pop(index)
            self.elements.delete(index)
            self.draw()

    def find_music(self):
        from .peer_tools import profile_music_search
        query = simpledialog.askstring(tr('Add music'), tr('Search'), parent=self.window)
        if query is None or not self.session.valid():
            return

        def results(items):
            if not items:
                self.notice.configure(text=tr('No results'))
                return
            dialog = tk.Toplevel(self.window)
            dialog.title(tr('Add music'))
            dialog.transient(self.window)
            listing = tk.Listbox(dialog, width=48)
            listing.pack(fill='both', expand=True)
            for item in items:
                listing.insert('end', ' · '.join(filter(None, (item['title'], item['performer']))))

            def add():
                if listing.curselection():
                    self.set_music(items[listing.curselection()[0]])
                    dialog.destroy()
            button(row(dialog), 'Add', add)
            dialog.grab_set()
        self.run(profile_music_search(self.session.backend.client, query), results)

    def set_music(self, item):
        self.music = dict(peer=item['peer'], id=item['message'], expected=item['id']) if item else None
        self.song.configure(text=item['title'] if item else tr('Add music'))

    def settings(self, live):
        policy = self.policy
        if not policy or not policy['allowed'] or self.targets[self.target.current()] != policy['peer']:
            raise ValueError(posting.BAD)
        audience = self.audience_key()
        selected = sorted(self.people[audience])
        if audience == 'selected' and not selected:
            raise ValueError(posting.BAD)
        caption = self.caption.get('1.0', 'end-1c')
        style = list(FORMATS)[self.style.current()]
        options = dict(peer=policy['peer'], pinned=self.pin.get(), noforwards=not self.allow.get(),
                       entities=caption_options(caption, style))
        options['include' if audience == 'selected' else 'exclude'] = selected
        posting.entities(caption, options, policy)
        if live:
            options.update(self.live.settings(), caption=caption, audience=audience)
            return caption, audience, options, []
        media = self.media
        if not media or bool(media.duration) != bool(self.mode.current()):
            raise ValueError(posting.BAD)
        options.update(period=policy['periods'][self.period.current()], albums=sorted(self.albums),
                       areas=deepcopy(self.areas), music=self.music, muted=self.mute.get(),
                       photo=self.photo_options())
        posting.areas(options, policy)
        start = float(self.start.get())
        cover = self.cover_number()
        split = parts(media.duration, start, float(self.finish.get()), start if cover == 0 else cover)
        if 0 <= policy['remaining'] < len(split):
            raise ValueError('There are not enough available stories for this video.')
        return caption, audience, options, split

    def publish(self):
        if self.busy or self.loading or self.capture or not self.session.valid():
            return
        live = self.mode.current() == 2
        try:
            caption, audience, settings, split = self.settings(live)
        except (ValueError, IndexError) as exc:
            self.notice.configure(text=tr(str(exc) if str(exc).startswith('There are not enough') else posting.BAD))
            self.tools.select(self.privacy_page)
            return
        summary = [f"{tr('Post as')} · {self.target.get()}", self.audience.get()]
        if self.people[audience]:
            key = 'Selected contacts' if audience == 'selected' else 'Exclude people'
            summary.append(f'{tr(key)} · {len(self.people[audience])}')
        if live:
            summary.extend([tr('Stream with another app' if settings['rtmp'] else
                               'Camera' if settings['video'] else 'Microphone'),
                            tr('Start streaming now?')])
        else:
            summary.append(tr('Publish {file} to {audience}?').format(file=self.media.path.name,
                                                                     audience=self.audience.get()))
            if len(split) > 1:
                summary.append(tr('Split into {count} stories and publish?').format(count=len(split)))
        if not messagebox.askyesno(self.send.cget('text'), '\n'.join(summary), parent=self.window):
            return
        if not self.session.valid() or self.busy:
            return
        self.busy = True
        self.live.clear_key()
        self.panel.pack_forget()
        self.notice.configure(text=tr('Loading...' if live else 'Enviando...'))
        if live:
            self.run(self.session.start(settings), self.live.started, self.failed)
            return
        progress = Progress()
        local = self.local  # A closing editor must not invalidate an upload's path.

        def sent(_, keep=local):
            self.window.destroy()
            self.app.status.set(tr('Story published.'))
            self.app.load_stories()

        def failed(exc, keep=local):
            if not progress.done and not progress.pending:
                self.failed(exc)
                return
            # A network failure after Telegram receives the request is ambiguous.
            # Returning to the original Publish button could duplicate that story.
            self.busy = False
            self.notice.configure(text='\n'.join([report(exc), f"{tr('Published parts')} {progress.done}/{len(split)}",
                                                 tr('Review the published parts before trying again.')]))
            button(row(self.frame), 'Close', self.window.destroy)
            self.app.load_stories()
        self.run(self.session.publish(self.media, split, caption, audience, settings, progress), sent, failed)

    def failed(self, exc):
        self.busy = False
        self.panel.pack(fill='both', expand=True, before=self.notice)
        self.notice.configure(text=report(exc))
        self.update_send()


def open_editor(app):
    existing = getattr(app, '_story_editor', None)
    if existing and existing.session.valid() and existing.window.winfo_exists():
        existing.window.deiconify()
        existing.window.lift()
        return existing
    app._story_editor = StoryEditor(app)
    return app._story_editor
