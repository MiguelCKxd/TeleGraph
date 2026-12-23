"""Desktop chat-list stories. The index never fetches media or marks a story read."""
import asyncio
import time
import tkinter as tk
from tkinter import ttk

from .advanced_features import feature_enabled
from .app_lock import is_locked
from .appearance import app_palette
from .desktop_discovery import account_current
from .i18n import tr
from .transitions import Tween, motion_allowed


async def story_index(client, *, live=False):
    """Keep skipped stories as IDs. Only a deliberate tap requests a StoryItem."""
    from telethon import functions, types, utils
    me = await client.get_peer_id('me')
    state, groups = None, {}
    for page in range(10):
        result = await client(functions.stories.GetAllStoriesRequest(next=True if page else None, state=state))
        by_peer = {utils.get_peer_id(user): user for user in [*result.users, *result.chats]}
        for batch in result.peer_stories:
            peer = utils.get_peer_id(batch.peer)
            person = by_peer.get(peer)
            if not person or getattr(person, 'stories_hidden', False):
                continue
            stories = []
            for story in batch.stories:
                if not isinstance(story, (types.StoryItem, types.StoryItemSkipped)):
                    continue
                entry = dict(id=story.id, expires=story.expire_date.timestamp() if story.expire_date else None)
                if isinstance(getattr(story, 'media', None), types.MessageMediaVideoStream):
                    if not live or not isinstance(story.media.call, types.InputGroupCall):
                        continue
                    entry['kind'] = 'live'
                stories.append(entry)
            if stories:
                portrait = getattr(getattr(person, 'photo', None), 'stripped_thumb', None)
                groups[peer] = dict(peer=peer, name=utils.get_display_name(person) or str(peer), stories=stories,
                                    read_max=batch.max_read_id or 0, own=peer == me,
                                    portrait=utils.stripped_photo_to_jpg(portrait) if portrait and 3<len(portrait)<2048 else None)
        if not result.has_more or not result.state or result.state == state:
            break
        state = result.state
    return list(groups.values())


def active_groups(groups):
    now = time.time()
    active = {}
    for group in groups:
        stories = sorted((s for s in group['stories'] if not s.get('expires') or s['expires'] > now),
                         key=lambda story: story['id'])
        if stories and not group.get('hidden'):
            active[group['peer']] = dict(group, stories=stories,
                                         unread=not group['own'] and stories[-1]['id'] > group['read_max'])
    return active


def story_photo(source, size, color, name='', peer=0, compact=False):
    from PIL import Image, ImageOps, ImageDraw, ImageTk
    from .default_avatar import render
    inset = max(3, size//13)
    stroke = max(2, inset-1)
    with (ImageTk.getimage(source) if source else render(peer, name, size)) as image:
        # Avatar composites can include a separate status badge on the right.
        dimensions = (size, size) if compact else (max(size, image.width), max(size, image.height))
        with Image.new('RGBA', dimensions) as result:
            if not compact and image.width > size:
                result.alpha_composite(image, (size, 0), (size, 0))
            with image.crop((0, 0, min(image.width, image.height), min(image.width, image.height))) as crop:
                with ImageOps.fit(crop, (size-2*inset,)*2) as face, Image.new('L', face.size) as mask:
                    ImageDraw.Draw(mask).ellipse((0, 0, face.width-1, face.height-1), fill=255)
                    result.paste(face, (inset, inset), mask)
            ImageDraw.Draw(result).ellipse((0, 0, size-1, size-1), outline=color, width=stroke)
            return result.copy()


class StoryShelf:
    def __init__(self, app, sidebar):
        self.app, self.tree = app, app.chat_list
        self.account, self.backend = app.ui_account, app.service.backend
        self.groups, self.icons = {}, {}
        self.loaded, self.pending, self.expiry, self.tween = 0., None, None, None
        self.expanded, self.start, self.header = False, 0, None
        self.tree.bind('<Destroy>', self.close, add='+')
        if app.preferences.values.get('header_stories'):
            self.header = ttk.Frame(sidebar)
            self.header.pack(fill='x', after=app.list_heading.row)
            self.button = ttk.Button(self.header, text=tr('Stories')+' ▾', command=self.toggle, compound='left')
            self.button.pack(fill='x')
            self.strip = ttk.Frame(self.header, height=1)
            self.strip.pack_propagate(False)
            self.strip.bind('<Configure>', self.resize)
            self.columns = 0

    def close(self, _=None):
        if self.tween:
            self.tween.cancel()
        if self.expiry:
            self.tree.after_cancel(self.expiry)
        if self.pending:
            self.pending.cancel()

    def valid(self):
        return (account_current(self.app, self.account, self.backend) and not is_locked(self.app)
                and self.tree.winfo_exists() and self.tree is self.app.chat_list
                and feature_enabled(self.app, 'stories'))

    def sync(self):
        if not self.valid() or self.app.demo or self.pending or not getattr(self.backend, 'client', None):
            return
        now = time.monotonic()
        if now < getattr(self, '_retry_at', 0) or (self.loaded and now - self.loaded < 180):
            return
        if not self.header and not any(getattr(chat.entity, 'stories_max_id', None) for chat in self.app.chats):
            return
        def ready(groups):
            self.pending = None
            if groups is None:
                self._retry_at = time.monotonic() + 10
            elif self.valid():
                self.loaded = time.monotonic()
                self._retry_at = 0
                self.show(groups)
        from .desktop_stories import can_watch_live
        live = can_watch_live(self.app)
        async def fetch():
            return await asyncio.wait_for(story_index(self.backend.client, live=live), 25)
        self.pending = self.app.worker.submit(fetch(), ready, lambda _: ready(None))

    def show(self, groups):
        if not self.valid():
            return
        from .desktop_stories import supported_stories
        self.groups = active_groups(supported_stories(self.app, groups))
        self.icons.clear()
        if self.expiry:
            self.tree.after_cancel(self.expiry)
            self.expiry = None
        deadlines = [s['expires'] for g in self.groups.values() for s in g['stories'] if s.get('expires')]
        if deadlines:
            def expire():
                self.expiry = None
                self.show(self.groups.values())
            self.expiry = self.tree.after(max(1, min(2147483647, int((min(deadlines)-time.time())*1000)+5)), expire)
        self.app.request_avatars()
        if self.header:
            self.paint()

    def read(self, peer, ident):
        group = self.groups.get(peer)
        if self.valid() and group and group['read_max'] < ident:
            group['read_max'] = ident
            self.show(self.groups.values())

    def open(self, peer):
        if self.app.busy or not self.valid() or peer not in self.groups:
            return
        group = self.groups[peer]
        live = active_groups([group]).get(peer)
        if not live:
            self.show(self.groups.values())
            return
        story = next((s for s in live['stories'] if s.get('kind') == 'live'), None)
        if story is None:
            story = next((s for s in live['stories'] if s['id'] > live['read_max']), live['stories'][0])
        self.app.stories_tab.view_item(live, story)

    def ring(self, peer, photo, size, *, compact=False):
        from PIL import ImageTk
        group = self.groups.get(peer)
        if not group:
            return photo
        key = peer, str(photo), size, compact
        if key not in self.icons:
            colors = app_palette(self.app.preferences.values)
            color = colors['strong' if group['unread'] else 'muted']
            if compact and not photo and group.get('portrait'):
                from .desktop_list_preview import picture
                photo = picture(group['portrait'], size, self.tree)
            with story_photo(photo, size, color, group['name'], peer, compact) as image:
                self.icons[key] = ImageTk.PhotoImage(image, master=self.tree)
            if len(self.icons) > 256:
                self.icons.pop(next(iter(self.icons)))
        return self.icons[key]

    def hit(self, peer, x, y):
        """Keep the original menu in the middle of the picture. Only hit its rim."""
        if peer not in self.groups:
            return False
        box = self.tree.bbox(str(peer), '#0')
        if not box:
            return False
        size = self.tree._avatar_px
        middle = box[1] + box[3]//2
        left = next((pos for pos in range(box[0], min(box[0]+box[2], box[0]+70))
                     if self.tree.identify_element(pos, middle).endswith('image')), None)
        if left is None:
            return False
        distance = ((x-left-size/2)**2 + (y-middle)**2)**.5
        return size/2 - max(5, size/8) <= distance <= size/2 + 2

    def toggle(self):
        if not self.valid():
            return
        self.sync()
        self.expanded = not self.expanded
        if self.tween:
            self.tween.cancel()
        if self.expanded:
            self.strip.pack(fill='x')
        begin, end = self.strip.winfo_height(), 72 if self.expanded else 1
        self.paint()
        def step(fraction):
            self.strip.configure(height=round(begin + (end-begin)*fraction))
        def finish():
            if not self.expanded:
                self.strip.pack_forget()
        self.tween = Tween(self.strip, 145, step, finish, enabled=motion_allowed(self.app))

    def resize(self, event):
        columns = max(1, (event.width-58)//68)
        if self.columns != columns:
            self.columns = columns
            self.paint()

    def paint(self):
        peers = sorted(self.groups, key=lambda uid: (not self.groups[uid]['own'], not self.groups[uid]['unread']))
        total = sum(g['unread'] for g in self.groups.values())
        text = tr('Stories') + (f' ({total})' if total else '') + (' ▴' if self.expanded else ' ▾')
        self.button.configure(text=text)
        def icon(peer, side):
            source = self.app.avatar_images.get((self.account, peer, 'avatar'))
            return self.ring(peer, source, side, compact=True)
        self.button.picture = icon(peers[0], 24) if peers else None
        self.button.configure(image=self.button.picture or '')
        for child in self.strip.winfo_children():
            child.destroy()
        if not self.expanded:
            return
        if not peers:
            ttk.Label(self.strip, text=tr('No active stories.'), anchor='center').pack(fill='both', expand=True)
            return
        count = self.columns or max(1, (self.tree.winfo_width()-58)//68)
        self.start = max(0, min(self.start, len(peers)-count))
        def shift(delta):
            self.start += delta
            self.paint()
        if len(peers) > count:
            for label, direction, enabled in [('‹', -1, self.start>0), ('›', 1, self.start+count<len(peers))]:
                btn = ttk.Button(self.strip, width=1, text=label, command=lambda d=direction: shift(d*count))
                btn.pack(side='left' if direction<0 else 'right', fill='y')
                if not enabled:
                    btn.state(['disabled'])
        # Give spare width to the margins, without moving or reversing the
        # paging buttons. Keep the existing layout for overflowing pages.
        row = self.strip
        if len(peers) <= count:
            alignment = self.app.preferences.values.get('story_alignment')
            row = ttk.Frame(self.strip)
            row.pack(anchor={'left': 'w', 'right': 'e'}.get(alignment, 'center'), fill='y', expand=True)
        for peer in peers[self.start:self.start+count]:
            label = self.app.text_display(self.groups[peer]['name'], True)
            if any(item.get('kind') == 'live' for item in self.groups[peer]['stories']):
                label = tr('Live')
            button = ttk.Button(row, text=label, width=6, image=icon(peer, 38), compound='top',
                                command=lambda peer=peer: self.open(peer))
            button.pack(side='left', fill='both', expand=True)
