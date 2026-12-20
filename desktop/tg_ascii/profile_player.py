"""Private, cancelable profile playlist. Playback never creates a chat message."""
import random
import tkinter as tk
from tkinter import ttk

from .advanced_features import profile_feature_enabled
from .audio_engine import AudioJob
from .desktop_media_lifetime import ViewerMedia
from .i18n import tr


def next_track(count, index, step, shuffle=False, repeat=False, automatic=False):
    if count <= 0:
        return None
    if automatic and repeat:
        return index
    if shuffle and count > 1:
        return (index + random.randrange(1, count)) % count
    if automatic and index + step >= count:
        return None
    return (index + step) % count


def elapsed(seconds):
    m, s = divmod(int(seconds), 60)
    return f'{m}:{s:02}'


class ProfilePlayer:
    def __init__(self, pane, parent):
        self.pane, self.view = pane, pane.view
        self.job = self.lease = self.timer = None
        self.index = 0
        self.bar = ttk.Frame(parent)
        self.bar.pack(fill='x', pady=4)
        self.bar.bind('<Destroy>', self.destroy, add='+')
        self.scale = ttk.Scale(self.bar, from_=0, to=1, command=self.seek)
        self.scale.pack(fill='x')
        self.repeat, self.shuffle = tk.BooleanVar(self.bar), tk.BooleanVar(self.bar)
        for label, action in [(tr('Previous'), lambda: self.step(-1)), (tr('Play'), self.toggle),
                              (tr('Next'), lambda: self.step(1)), (tr('Stop'), self.stop)]:
            control = ttk.Button(self.bar, text=label, width=9, command=action)
            control.pack(side='left')
            if action == self.toggle:
                self.button = control
        ttk.Checkbutton(self.bar, text='🔀', variable=self.shuffle).pack(side='right')
        ttk.Checkbutton(self.bar, text='🔂', variable=self.repeat).pack(side='right')
        self.clock = ttk.Label(self.bar)
        self.clock.pack(side='right')

    def destroy(self, event):
        if event.widget is self.bar:
            self.stop(destroy=True)

    def stop(self, destroy=False):
        if self.timer is not None:
            self.bar.after_cancel(self.timer)
            self.timer = None
        if self.job:
            self.job.stop()
            self.job = None
        if self.lease:
            self.lease.close()
            self.lease = None
        if not destroy and self.bar.winfo_exists():
            self.button.configure(text=tr('Play'))
            self.clock.configure(text='')
            self.scale.configure(value=0)

    def seek(self, value):
        if self.job:
            self.job.seek(value)

    def toggle(self):
        selected = self.pane.listing.curselection()
        if not self.job or (selected and selected[0] != self.index):
            self.play(selected[0] if selected else self.index)
        elif self.job.paused.is_set():
            self.job.paused.clear()
            self.button.configure(text=tr('Pause'))
        else:
            self.job.paused.set()
            self.button.configure(text=tr('Play'))

    def step(self, delta, automatic=False):
        index = next_track(len(self.pane.rows), self.index, delta, self.shuffle.get(), self.repeat.get(), automatic)
        if index is None:
            self.stop()
        else:
            self.play(index)

    def play(self, index):
        self.stop()
        view, pane = self.view, self.pane
        if (not view.valid() or not profile_feature_enabled(view.app, pane.kind)
                or not 0 <= index < len(pane.rows)):
            return
        self.index = index
        track = pane.rows[index]
        pane.listing.selection_clear(0, 'end')
        pane.listing.selection_set(index)
        pane.listing.see(index)
        pane.status.configure(text=tr('Descargando...'))
        lease = self.lease = ViewerMedia(view.app, self.bar, view.account, view.backend,
                                         view.peer, track.id, track, self.stop)

        def loaded(path):
            if self.lease is not lease or not lease.active():
                return
            self.job = AudioJob().play(path)
            jobs = view.app.audio_jobs
            jobs[:] = [job for job in jobs if not job.done.is_set()]
            jobs.append(self.job)
            self.button.configure(text=tr('Pause'))
            pane.status.configure(text=pane.listing.get(index))
            self.tick()

        def failed(error):
            if self.lease is lease:
                self.stop()
                pane.status.configure(text=str(error))

        view.requests.submit('profile-play', lease.download(track), loaded, failed, timeout=180)

    def tick(self):
        self.timer = None
        job = self.job
        if (not job or not self.lease.active() or not self.view.valid()
                or not profile_feature_enabled(self.view.app, self.pane.kind)):
            self.stop()
        elif job.done.is_set():
            if job.error:
                self.stop()
                self.pane.status.configure(text=str(job.error))
            elif job.stop_event.is_set():
                self.stop()
            else:
                self.step(1, automatic=True)
        else:
            self.clock.configure(text=f'{elapsed(job.seconds)} / {elapsed(job.duration)}')
            self.scale.configure(to=max(job.duration, 1), value=job.seconds)
            self.timer = self.bar.after(200, self.tick)
