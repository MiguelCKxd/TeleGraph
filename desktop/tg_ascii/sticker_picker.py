"""Responsive, image-only Telegram sticker and custom-emoji mosaics."""
from .desktop_gestures import option
from . import APP_NAME
import tkinter as tk
from collections import OrderedDict
from tkinter import ttk

from .app_dialogs import Choice, messagebox, popup_menu
from .i18n import tr
from .preferences import animated_emoji_enabled


class StickerGrid(ttk.Frame):
    def __init__(self,parent,app,account,backend,activate,small=False):
        super().__init__(parent)
        self.app,self.account,self.backend,self.activate=app,account,backend,activate
        self.cell=64 if small else 104
        self.documents=[];self.photos=OrderedDict();self.pending=set();self.failed=set();self.version=0;self.selected=None;self._cells={};self._wanted=set()
        self._loads={}
        from .animation import AnimationPlayer
        if not hasattr(app,'animation_player'):app.animation_player=AnimationPlayer(app.root)
        from .ui_work import FrameJob
        self.repaint=FrameJob(self,self.paint)
        self.canvas=tk.Canvas(self,highlightthickness=0,bg='#101b14',height=300)
        self._scroll_target=self.canvas
        parent._scroll_target=self.canvas
        bar=ttk.Scrollbar(self,command=self.canvas.yview)
        bar.pack(side='right',fill='y');self.canvas.pack(fill='both',expand=True)
        self.canvas.configure(yscrollcommand=lambda a,b:(bar.set(a,b),self.repaint.request()))
        self.canvas.bind('<Configure>',lambda _:self.layout())
        self.canvas.bind('<ButtonPress-1>',self.press)
        self.canvas.bind('<ButtonRelease-1>',self.release)
        self.canvas.bind('<B1-Motion>',self.move)
        self.canvas.bind('<Leave>',lambda _:self.cancel_press())
        self._pressed=None;self._preview=None;self._press_job=None
        self.canvas.bind('<Return>',lambda _:self.activate(self.selected) if self.selected else None)
        self.canvas.bind('<space>',lambda _:self.activate(self.selected) if self.selected else None)
        for sequence,delta in (('<Left>',-1),('<Right>',1),('<Up>','up'),('<Down>','down'),('<Home>','home'),('<End>','end')):
            self.canvas.bind(sequence,lambda _,delta=delta:self.navigate(delta))
        self.bind('<Destroy>',self.closed)
        self.bind('<Map>',lambda _:self.repaint.request(),add='+')
        self.bind('<Unmap>',lambda _:self._wanted.clear(),add='+')
    def cancel_loads(self):
        for future in self._loads.values():future.cancel()
        self._loads.clear();self.pending.clear()
        retry=getattr(self,'_retry_job',None)
        if retry is not None:
            try:self.after_cancel(retry)
            except tk.TclError:pass
        self._retry_job=None
    def closed(self,event):
        if event.widget is self:
            self.version+=1;self._wanted=set();self.repaint.cancel();self.cancel_loads();self.photos.clear();self._cells.clear()
    def set_documents(self,documents):
        self.cancel_press()
        self.cancel_loads()
        self.version+=1;self.documents=list(documents);self.failed=set();self.selected=None;self._wanted=set()
        self._failed_times=OrderedDict()
        self.canvas.delete('tile');self._cells.clear()
        self.canvas.yview_moveto(0);self.layout()
    def layout(self):
        if not self.winfo_exists():return
        columns=max(1,self.canvas.winfo_width()//self.cell)
        if columns!=getattr(self,'columns',None):self.canvas.delete('tile');self._cells.clear()
        self.columns=columns
        rows=(len(self.documents)+self.columns-1)//self.columns
        region=(0,0,self.canvas.winfo_width(),max(1,rows*self.cell))
        if region!=getattr(self,'_region',None):self.canvas.configure(scrollregion=region);self._region=region
        self.repaint.request()
    def paint(self):
        if not self.winfo_exists() or not self.winfo_viewable() or not hasattr(self,'columns'):return
        first=max(0,int(self.canvas.canvasy(0)//self.cell)*self.columns)
        last=min(len(self.documents),(int(self.canvas.canvasy(self.canvas.winfo_height())//self.cell)+2)*self.columns)
        self._wanted={d.id for d in self.documents[first:last]}
        for i in list(self._cells):
            if not first<=i<last:self.canvas.delete(f'tile:{i}');del self._cells[i]
        for i in range(first,last):
            doc=self.documents[i];photo=self.photos.get(doc.id);selected=self.selected is doc
            if photo is None:self.load(doc)
            state=(doc.id,photo,selected)
            if self._cells.get(i)==state:continue
            x=(i%self.columns)*self.cell;y=(i//self.columns)*self.cell
            tag=f'tile:{i}';self.canvas.delete(tag)
            self.canvas.create_rectangle(x+2,y+2,x+self.cell-2,y+self.cell-2,outline='#65d88c' if selected else '#203729',tags=('tile',tag))
            if photo:self.canvas.create_image(x+self.cell/2,y+self.cell/2,image=photo,tags=('tile',tag))
            else:
                self.canvas.create_text(x+self.cell/2,y+self.cell/2,text='◇',fill='#65d88c',tags=('tile',tag))
            self._cells[i]=state
        visible={d.id for d in self.documents[first:last]}
        for ident in list(self.photos):
            if ident not in visible:self.photos.pop(ident,None)
        self.canvas.tag_raise('_tgas_corners')
    def load(self,doc):
        from .media_retry import grid_failed_recently, remember_grid_failure
        epoch=self.version;request=(epoch,doc.id)
        if self.account!=self.app.ui_account or request in self.pending or grid_failed_recently(self,doc.id) or len(self.pending)>=16:return
        self.pending.add(request)
        async def fetch():
            import asyncio
            if self.app.preview_slots is None:self.app.preview_slots=asyncio.Semaphore(3)
            async with self.app.preview_slots:
                if epoch!=self.version or doc.id not in self._wanted:return None
                from .animation import decode_frames, emoji_file
                path=await emoji_file(self.app,doc,self.account,self.backend)
                if epoch!=self.version or doc.id not in self._wanted:return None
                player=getattr(self.app,'animation_player',None)
                frames=None
                if path:
                    size=(self.cell-14,self.cell-14)
                    enabled=animated_emoji_enabled(self.app.preferences.values)
                    if player:frames=await asyncio.to_thread(player.prepare,path,size,enabled)
                    else:frames=await asyncio.to_thread(decode_frames,path,size,animated=enabled)
                return path,frames
        def ready(result):
            self.pending.discard(request)
            getattr(self,'_loads',{}).pop(request,None)
            if not self.winfo_exists():return
            if epoch!=self.version or self.account!=self.app.ui_account or doc.id not in self._wanted:
                self.repaint.request();return
            if result is None:
                self.repaint.request();return
            path,frames=result if result else (None,None)
            from .animation import AnimationPlayer
            if not hasattr(self.app,'animation_player'):self.app.animation_player=AnimationPlayer(self.app.root)
            try:
                from .appearance import app_palette
                from .telegram_extras import emoji_attribute
                attr=emoji_attribute(doc)
                tint=app_palette(self.app.preferences.values)['text'] if getattr(attr,'text_color',False) else None
                photo=self.app.animation_player.photo(path,(self.cell-14,self.cell-14),animated_emoji_enabled(self.app.preferences.values),prepared=frames,tint=tint,owner=self) if path else None
            except (OSError,ValueError,tk.TclError):photo=None
            if photo:self.photos[doc.id]=photo
            else:remember_grid_failure(self,doc.id)
            self.repaint.request()
        # Failed thumbnails remain neutral placeholders, never equivalent Unicode emoji.
        future=self.app.worker.submit(fetch(),ready,lambda _:ready((None,None)))
        if future is not None and hasattr(self,'_loads'):self._loads[request]=future
    def cancel_press(self):
        if self._press_job is not None:
            self.after_cancel(self._press_job)
        self._press_job=None
        self._pressed=None
        if self._preview is not None:
            self._preview.destroy()
            self._preview=None

    def press(self,event):
        self.cancel_press()
        column=int(event.x//self.cell)
        index=int(self.canvas.canvasy(event.y)//self.cell)*self.columns+column
        if not 0<=column<self.columns or not 0<=index<len(self.documents):return 'break'
        return self.press_document(event, self.documents[index])

    def press_document(self, event, doc):
        self._pressed=(event.x,event.y)
        self._pressed_doc = doc.id
        self._drag_distance = option(self, 'drag_threshold')
        def preview():
            self._press_job=None
            if (self._pressed is None or self.account!=self.app.ui_account
                    or self.backend is not self.app.service.backend or not self.winfo_viewable()):return
            from .telegram_extras import sticker_alt
            label=sticker_alt(doc)
            self._preview=window=tk.Toplevel(self)
            window.overrideredirect(True)
            window.transient(self.winfo_toplevel())
            x=max(0,min(self.winfo_screenwidth()-224,event.x_root-112))
            y=max(0,event.y_root-266)
            window.geometry(f'224x248+{x}+{y}')
            art=ttk.Label(window,anchor='center',image=self.photos.get(doc.id) or '')
            art.pack(fill='both',expand=True)
            ttk.Label(window,text=label if label!='◈' else 'GIF',anchor='center',font=('TkDefaultFont',20)).pack(fill='x')
            async def fetch():
                from .animation import emoji_file
                return await emoji_file(self.app,doc,self.account,self.backend,side=256)
            def current():
                return (self._preview is window and window.winfo_exists() and self.account==self.app.ui_account
                        and self.backend is self.app.service.backend)
            def painted(photo):
                if current() and photo:art.image=photo;art.configure(image=photo)
            def loaded(path):
                if current() and path:self.app.request_photo(path,(204,204),painted,owner=art,valid=current)
            self.app.worker.submit(fetch(),loaded,lambda _:None)
        self._press_job=self.after(option(self, 'long_press_ms', 450),preview)
        return 'break'

    def move(self,event):
        if self._pressed and abs(event.x-self._pressed[0])+abs(event.y-self._pressed[1]) >= (self._drag_distance or 10):self.cancel_press()

    def release(self,event):
        if self._pressed and self._drag_distance:
            self.move(event)
        activate=self._pressed is not None and self._preview is None
        self.cancel_press()
        if activate:return self.click(event)
        return 'break'

    def click(self,event):
        self.canvas.focus_set()
        column=int(event.x//self.cell)
        if not 0<=column<self.columns:return 'break'
        index=int(self.canvas.canvasy(event.y)//self.cell)*self.columns+column
        if 0<=index<len(self.documents):
            if getattr(self, '_drag_distance', 0) and self._pressed_doc != self.documents[index].id:
                return 'break'
            self.selected=self.documents[index];self.repaint.request();self.activate(self.selected)
        return 'break'

    def navigate(self,direction):
        if not self.documents:return 'break'
        index=next((i for i,doc in enumerate(self.documents) if doc is self.selected),-1)
        if direction=='home':index=0
        elif direction=='end':index=len(self.documents)-1
        else:
            delta=-self.columns if direction=='up' else self.columns if direction=='down' else direction
            index=0 if index<0 else max(0,min(len(self.documents)-1,index+delta))
        self.selected=self.documents[index]
        y=(index//self.columns)*self.cell;top=self.canvas.canvasy(0);height=self.canvas.winfo_height()
        rows=(len(self.documents)+self.columns-1)//self.columns
        if y<top:self.canvas.yview_moveto(y/max(1,rows*self.cell))
        elif y+self.cell>top+height:self.canvas.yview_moveto((y+self.cell-height)/max(1,rows*self.cell))
        self.repaint.request()
        return 'break'


def document_send_allowed(app, peer, document, custom=False):
    """Cached send policy only; browsing/saving packs and chooser callbacks bypass it."""
    from .chat_capabilities import chat_capabilities
    capabilities = chat_capabilities(app, peer)
    if not custom:
        from telethon import types
        is_gif=any(isinstance(a,types.DocumentAttributeAnimated) for a in getattr(document,'attributes',()))
        return capabilities.allows('send_gifs' if is_gif else 'send_stickers')
    if not capabilities.allows('send_text'):return False
    from .telegram_extras import emoji_attribute
    attribute = emoji_attribute(document)
    if attribute is None or not attribute.alt:return False
    if attribute.free is True or capabilities.premium or capabilities.kind == 'self':return True
    # Telegram's own client also permits a megagroup's assigned emoji pack.
    assigned = getattr(getattr(capabilities.full, 'emojiset', None), 'id', None)
    return (capabilities.kind == 'group' and type(assigned) is int and assigned > 0
            and assigned == getattr(attribute.stickerset, 'id', None))


def insert_selected_emoji(app,window,account,peer,document,*,backend=None):
    """Pickers retain the conversation they were opened for, including pack views."""
    if app.busy or peer is None or (account,peer)!=(app.ui_account,app.active) or not window.winfo_exists():return
    if backend is not None and backend is not app.service.backend:return
    if not document_send_allowed(app,peer,document,True):return
    from .telegram_extras import emoji_attribute
    attr=emoji_attribute(document)
    if attr is None:return
    selection=app.editor.tag_ranges('sel')
    if len(selection)==2:app.editor.delete(*selection)
    app.editor.insert_custom(document.id,attr.alt)
    window.destroy();app.editor.focus_set();app.editor.see('insert')


def send_selected_sticker(app, window, backend, account, peer, document, *, completed=None):
    if app.busy or peer is None or (account,peer)!=(app.ui_account,app.active) or not window.winfo_exists(): return
    if backend is not getattr(getattr(app,'service',None),'backend',None) or not document_send_allowed(app,peer,document):return
    # No reply state exists until the user replies for the first time.
    reply=getattr(app,'reply_drafts',{}).get((account,peer))
    def sent(msg):
        app.clear_sent_reply(account,peer,reply)
        if account==app.ui_account:app.incoming((peer,msg))
        if completed:completed()
        elif window.winfo_exists():window.destroy()
    options = {}
    if getattr(getattr(app, 'preferences', None), 'values', {}).get('dynamic_pack_order'):
        options['update_order'] = True
    app.call(backend.send_sticker(peer,document,reply_to=reply,**options),sent,tr('Enviando...'))


def _pack_key(pack):
    """Small, account-local cache keys. A changed Telegram hash invalidates the artwork."""
    if pack is None or isinstance(pack, str):
        return pack
    return (pack.id, getattr(pack, 'hash', 0))


class _FeedLayout:
    """One header and the actual number of rows per set, without a widget per sticker."""
    header = 30

    def __init__(self, counts, width, cell):
        self.columns = max(1, width // cell)
        self.left = max(0, (width - self.columns * cell) // 2)
        self.starts = []
        self.cell = cell
        y = 0
        for count in counts:
            self.starts.append(y)
            y += self.header + (count + self.columns - 1) // self.columns * cell
        self.height = max(1, y)

    def at(self, y):
        from bisect import bisect_right
        return max(0, bisect_right(self.starts, y) - 1)

    def hit(self, x, y):
        if not self.starts:
            return None
        section = self.at(y)
        column = int((x - self.left) // self.cell)
        row = int((y - self.starts[section] - self.header) // self.cell)
        if row >= 0 and 0 <= column < self.columns:
            return section, row * self.columns + column
        return None

    def coordinates(self, section, offset):
        row, column = divmod(offset, self.columns)
        return self.left + column * self.cell, self.starts[section] + self.header + row * self.cell


class _PackFeed(StickerGrid):
    def __init__(self, *args, current, highlight, **kwargs):
        from .appearance import app_palette
        self.current, self.highlight = current, highlight
        self.cache, self.jobs, self.counts = OrderedDict(), {}, []
        self.packs, self.labels, self.errors, self._headers = [], [], set(), {}
        self.pending_selection = self.cursor = self.active = None
        super().__init__(*args, **kwargs)
        self.cell = 56 if kwargs.get('small') else 92
        self.colors = app_palette(self.app.preferences.values)
        self.canvas.configure(bg=self.colors['panel'])
        self.layout()

    def cancel_sections(self):
        for job in self.jobs.values():
            job.cancel()
        self.jobs.clear()

    def closed(self, event):
        if event.widget is self:
            self.cancel_sections()
            self.cache.clear()
            self.cancel_press()
        super().closed(event)

    def set_packs(self, packs, labels, results=None):
        # The catalogue may finish after the recents request. Keep matching
        # operations in flight instead of cancelling and sending them again.
        for index in list(self.jobs):
            if index >= len(packs) or _pack_key(self.packs[index]) != _pack_key(packs[index]):
                self.jobs.pop(index).cancel()
        self.cancel_loads()
        self.cancel_press()
        self.version += 1
        self.packs, self.labels = packs, labels
        self.pending_selection = self.cursor = self.active = self.selected = None
        self.errors.clear()
        if results is not None:
            self.cache['results'] = results
        else:
            self.cache.pop('results', None)
        self.counts = []
        for pack in packs:
            docs = self.cache.get(_pack_key(pack))
            size = max(1, pack.count) if isinstance(_pack_key(pack), tuple) else 1
            self.counts.append(len(docs) if docs is not None else size)
        self.canvas.delete('tile')
        self._cells.clear()
        self._headers.clear()
        self._wanted.clear()
        if not packs:
            self.photos.clear()
        self.layout()
        self.canvas.yview_moveto(0)

    def layout(self):
        if not self.winfo_exists():
            return
        width = self.canvas.winfo_width()
        self.geometry_map = geom = _FeedLayout(self.counts, width, self.cell)
        self.columns = geom.columns
        region = (0, 0, width, geom.height)
        if region != getattr(self, '_region', None):
            self._region = region
            self.canvas.configure(scrollregion=region)
        self.repaint.request()

    def jump(self, index):
        if 0 <= index < len(self.packs):
            self.active = None
            self.canvas.yview_moveto(self.geometry_map.starts[index] / self.geometry_map.height)
            self.repaint.request()

    def request(self, index):
        from .sticker_search import PickerRequests
        pack = self.packs[index]
        key = _pack_key(pack)
        if key in self.cache or index in self.errors or index in self.jobs or len(self.jobs) >= 3:
            return
        job = self.jobs[index] = PickerRequests(self.app, self, self.current)

        def ready(documents):
            self.jobs.pop(index, None)
            if documents is None:
                self.errors.add(index)
                self.counts[index] = 0
            else:
                self.cache[key] = documents
                self.counts[index] = len(documents)
            # If a late recent/favourites count changes, keep the same set under the pointer.
            y = self.canvas.canvasy(0)
            top = self.geometry_map.at(y)
            offset = y - self.geometry_map.starts[top]
            self.layout()
            if top > index:
                self.canvas.yview_moveto((self.geometry_map.starts[top] + offset) / self.geometry_map.height)
            if self.pending_selection and self.pending_selection[0] == index:
                _, position = self.pending_selection
                self.pending_selection = None
                if documents:
                    self.select(index, min(position, len(documents) - 1))

        job.load(lambda: self.backend.sticker_documents(pack), ready, lambda _: ready(None),
                 delay=45 if isinstance(key, tuple) else 0)

    def paint(self):
        if not self.winfo_exists() or not self.winfo_viewable() or not self.current() or not self.packs:
            return
        geom = self.geometry_map
        top = self.canvas.canvasy(0)
        bottom = top + self.canvas.winfo_height()
        active = geom.at(top + 3)
        if active != self.active:
            self.active = active
            self.highlight(active)
        visible = range(geom.at(top - self.cell), geom.at(bottom + self.cell) + 1)
        for index in list(self.jobs):
            if index not in visible:
                self.jobs.pop(index).cancel()
        retained = {_pack_key(self.packs[i]) for i in visible}
        for key in list(self.cache):
            if len(self.cache) <= len(retained) + 8:
                break
            if isinstance(key, tuple) and key not in retained:
                del self.cache[key]
        for index in list(self._headers):
            if index not in visible:
                self.canvas.delete(f'heading:{index}')
                del self._headers[index]
        width = self.canvas.winfo_width()
        cells = {}
        for index in visible:
            key = _pack_key(self.packs[index])
            docs = self.cache.get(key)
            if docs is None:
                self.request(index)
            else:
                self.cache.move_to_end(key)
            label = self.labels[index].upper()
            if index in self.errors:
                label += '   ·   ' + tr('Reintentar')
            elif docs is not None and not docs:
                label += '   ·   ' + tr('No results.')
            origin = geom.starts[index]
            marker = (origin, width, label)
            if self._headers.get(index) != marker:
                tag = f'heading:{index}'
                self.canvas.delete(tag)
                self.canvas.create_text(width / 2, origin + geom.header / 2, text=label[:max(8, width // 10)],
                                        fill=self.colors['muted'], tags=('tile', tag))
                self._headers[index] = marker
            first = max(0, int((top - origin - geom.header) // self.cell) * geom.columns)
            last = min(self.counts[index], (int((bottom - origin - geom.header) // self.cell) + 2) * geom.columns)
            for offset in range(first, last):
                cells[index, offset] = docs[offset] if docs is not None else None
        self._wanted = {doc.id for doc in cells.values() if doc}
        for pos in list(self._cells):
            if pos not in cells:
                self.canvas.delete('tile:%d:%d' % pos)
                del self._cells[pos]
        for pos, doc in cells.items():
            ident = doc.id if doc else None
            photo = self.photos.get(ident)
            if doc and photo is None:
                self.load(doc)
            x, y = geom.coordinates(*pos)
            selected = self.cursor == pos
            cell = (ident, photo, selected, x, y)
            if self._cells.get(pos) == cell:
                continue
            self._cells[pos] = cell
            tag = 'tile:%d:%d' % pos
            self.canvas.delete(tag)
            if selected:
                self.canvas.create_rectangle(x + 2, y + 2, x + self.cell - 2, y + self.cell - 2,
                                             outline=self.colors['strong'], tags=('tile', tag))
            center = x + self.cell / 2, y + self.cell / 2
            if photo:
                self.canvas.create_image(*center, image=photo, tags=('tile', tag))
            else:
                self.canvas.create_text(*center, text='◇', fill=self.colors['muted'], tags=('tile', tag))
        for ident in list(self.photos):
            if ident not in self._wanted:
                del self.photos[ident]
        self.canvas.tag_raise('_tgas_corners')

    def hit(self, event):
        pos = self.geometry_map.hit(event.x, self.canvas.canvasy(event.y))
        if pos and pos[1] < self.counts[pos[0]]:
            docs = self.cache.get(_pack_key(self.packs[pos[0]]))
            if docs:
                return pos, docs[pos[1]]
        return None

    def press(self, event):
        self.cancel_press()
        if not self.current():
            return 'break'
        hit = self.hit(event)
        if hit:
            return self.press_document(event, hit[1])
        index = self.geometry_map.at(self.canvas.canvasy(event.y))
        if index in self.errors:
            self.errors.remove(index)
            self.request(index)
        return 'break'

    def click(self, event):
        hit = self.hit(event)
        if hit and hit[1].id == self._pressed_doc:
            self.canvas.focus_set()
            self.cursor, self.selected = hit
            self.repaint.request()
            self.activate(self.selected)
        return 'break'

    def select(self, index, offset):
        docs = self.cache.get(_pack_key(self.packs[index]))
        if not docs:
            self.pending_selection = (index, offset)
            self.jump(index)
            return
        self.pending_selection = None
        self.cursor = index, offset
        self.selected = docs[offset]
        geom = self.geometry_map
        y = geom.coordinates(index, offset)[1]
        top, height = self.canvas.canvasy(0), self.canvas.winfo_height()
        if y < top:
            self.canvas.yview_moveto(y / geom.height)
        elif y + self.cell > top + height:
            self.canvas.yview_moveto((y + self.cell - height) / geom.height)
        self.repaint.request()

    def navigate(self, direction):
        if not self.packs:
            return 'break'
        index, offset = self.cursor or (self.active or 0, -1)
        if direction == 'home':
            index, offset = 0, 0
        elif direction == 'end':
            index, offset = len(self.packs) - 1, self.counts[-1] - 1
        elif offset < 0:
            offset = 0
        else:
            delta = -self.columns if direction == 'up' else self.columns if direction == 'down' else direction
            offset += delta
        while index > 0 and offset < 0:
            index -= 1
            offset = self.counts[index] - 1
        while index + 1 < len(self.counts) and offset >= self.counts[index]:
            index += 1
            offset = 0
        if self.counts[index]:
            self.select(index, max(0, min(self.counts[index] - 1, offset)))
        return 'break'


async def _pack_thumbnail(app, account, backend, pack):
    import asyncio
    from io import BytesIO
    from PIL import Image
    from telethon import types, errors

    def decode(data):
        with Image.open(BytesIO(data)) as image:
            if image.width * image.height > 4_000_000:
                return None
            image.thumbnail((34, 34))
            return image.convert('RGBA')

    async def fetch():
        if getattr(pack, 'thumb_version', None) is not None and getattr(pack, 'thumb_dc_id', None):
            location = types.InputStickerSetThumb(types.InputStickerSetID(pack.id, pack.access_hash), pack.thumb_version)
            try:
                data = await backend.client.download_file(location, file=bytes, dc_id=pack.thumb_dc_id)
                if data and len(data) <= 2 * 1024 * 1024:
                    picture = await asyncio.to_thread(decode, data)
                    if picture:
                        return picture
            except (OSError, ValueError, errors.BadRequestError):
                pass
        # Some custom sets carry an emoji reference or only a TGS/WebM cover.
        from .animation import decode_frames, emoji_file
        ident = getattr(pack, 'thumb_document_id', None)
        docs = await backend.custom_emoji_documents([ident]) if ident else None
        if not docs:
            docs = await backend.sticker_documents(pack)
        if docs:
            path = await emoji_file(app, docs[0], account, backend, side=64)
            if path:
                frames, _ = await asyncio.to_thread(decode_frames, path, (34, 34), False)
                return frames[0] if frames else None
        return None

    # Return bytes so a discarded linked window cannot close an image still
    # needed by another window. Keep this tiny cache separate from documents.
    key = _pack_key(pack)
    cache = backend.__dict__.setdefault('_picker_covers', OrderedDict())
    if key in cache:
        cache.move_to_end(key)
        return cache[key]
    picture = await asyncio.wait_for(fetch(), timeout=12)
    if not picture:
        return None
    with picture:
        frame = picture.convert('RGBA')
        value = frame.size, frame.tobytes()
    cache[key] = value
    while len(cache) > 96:
        cache.popitem(last=False)
    return value


class _PackRail(ttk.Frame):
    """Only request the thumbnails in the current strip, with three simultaneous reads."""
    def __init__(self, parent, app, backend, account, current, jump):
        super().__init__(parent)
        from .appearance import app_palette
        from .ui_work import FrameJob
        self.app, self.backend, self.account = app, backend, account
        self.current, self.jump = current, jump
        self.packs, self.labels, self.photos, self.jobs = [], [], OrderedDict(), {}
        self.colors = colors = app_palette(app.preferences.values)
        self.cell, self.active, self.left = 44, 0, 0
        self.canvas = tk.Canvas(self, height=self.cell, width=120, bg=colors['panel'], highlightthickness=0)
        self.repaint = FrameJob(self, self.draw)
        ttk.Button(self, text='‹', width=3, command=lambda: self.shift(-4)).pack(side='left')
        ttk.Button(self, text='›', width=3, command=lambda: self.shift(4)).pack(side='right')
        self.canvas.pack(fill='x', expand=True)
        self.canvas.bind('<Button-1>', lambda e: self.jump(self.left + e.x // self.cell))
        self.canvas.bind('<Configure>', self.repaint.request)
        self.canvas.bind('<Map>', self.repaint.request)
        self.canvas.bind('<Shift-MouseWheel>', lambda e: self.shift(-1 if e.delta > 0 else 1))
        self.bind('<Destroy>', self.close)

    def cancel(self):
        for request in self.jobs.values():
            request.cancel()
        self.jobs.clear()

    def close(self, event):
        if event.widget is self:
            self.cancel()
            self.repaint.cancel()
            self.photos.clear()

    def update_packs(self, packs, labels):
        self.cancel()
        self.packs, self.labels = packs, labels
        self.left = self.active = 0
        self.repaint.request()

    def shift(self, amount):
        self.left += amount
        self.repaint.request()
        return 'break'

    def highlight(self, index):
        self.active = index
        width = max(1, self.canvas.winfo_width() // self.cell)
        if not self.left <= index < self.left + width:
            self.left = max(0, index - 2)
        self.repaint.request()

    def request(self, pack):
        from .sticker_search import PickerRequests
        key = _pack_key(pack)
        if key in self.photos:
            self.photos.move_to_end(key)
            return
        if key in self.jobs or len(self.jobs) >= 3:
            return
        job = self.jobs[key] = PickerRequests(self.app, self, self.current)

        def render(image):
            from PIL import Image, ImageTk
            self.jobs.pop(key, None)
            self.photos[key] = ImageTk.PhotoImage(Image.frombytes('RGBA', *image), master=self) if image else None
            while len(self.photos) > max(48, self.canvas.winfo_width() // self.cell + 2):
                self.photos.popitem(last=False)
            self.repaint.request()

        job.load(lambda: _pack_thumbnail(self.app, self.account, self.backend, pack), render, lambda _: render(None), delay=40)

    def draw(self):
        if not self.winfo_viewable() or not self.current():
            return
        count = max(1, self.canvas.winfo_width() // self.cell)
        self.left = max(0, min(self.left, len(self.packs) - count))
        shown = self.packs[self.left:self.left + count]
        keys = {_pack_key(pack) for pack in shown}
        for key in list(self.jobs):
            if key not in keys:
                self.jobs.pop(key).cancel()
        self.canvas.delete('cover')
        for index, pack in enumerate(shown):
            x = index * self.cell
            if self.left + index == self.active:
                self.canvas.create_oval(x + 2, 2, x + 42, 42, fill=self.colors['selected'], outline='', tags='cover')
            key = _pack_key(pack)
            if isinstance(key, tuple):
                self.request(pack)
            photo = self.photos.get(key)
            if photo:
                self.canvas.create_image(x + 22, 22, image=photo, tags='cover')
            else:
                label = {'recent_emoji': '◷', None: '◷', 'favourites': '☆', 'results': '⌕'}.get(key)
                self.canvas.create_text(x + 22, 22, text=label or self.labels[self.left + index][:2],
                                        fill=self.colors['text'], tags='cover')


async def _library_page(backend, section, custom, query='', offset=None):
    from telethon import functions
    from .sticker_search import cached
    if section == 'installed':
        return list(await backend.sticker_packs(custom)), None

    messages = functions.messages
    if section == 'archived':
        request = messages.GetArchivedStickersRequest(offset or 0, 40, emojis=custom)
    elif query:
        method = messages.SearchEmojiStickerSetsRequest if custom else messages.SearchStickerSetsRequest
        request = method(q=query[:100], hash=0)
    elif custom:
        request = messages.GetFeaturedEmojiStickersRequest(hash=0)
    elif offset is not None:
        request = messages.GetOldFeaturedStickersRequest(offset, 40, hash=0)
    else:
        request = messages.GetFeaturedStickersRequest(hash=0)
    result = await cached(backend, ('picker-library', section, custom, query, offset),
                          lambda: backend.client(request), ttl=45)
    packs = [item.set for item in result.sets]
    count = getattr(result, 'count', len(packs))
    next_page = None
    if section == 'archived' and len(packs) >= 40 and count > len(packs):
        next_page = packs[-1].id
    elif section == 'featured' and packs and not custom and not query:
        if offset is None and count > len(packs):
            next_page = 0
        elif offset is not None and len(packs) >= 40 and offset + len(packs) < count:
            next_page = offset + len(packs)
    return packs, next_page


async def _change_packs(backend, action, packs, custom):
    from telethon import functions, types
    from .sticker_search import invalidate
    if not packs or any(bool(getattr(pack, 'emojis', False)) != custom for pack in packs):
        raise ValueError(tr('Pack unavailable.'))
    ids = [pack.id for pack in packs]
    if len(set(ids)) != len(ids):
        raise ValueError(tr('Pack unavailable.'))
    if action == 'install' and len(packs) == 1:
        return await backend.install_pack(packs[0])
    if action == 'reorder':
        invalidate(backend)
        if set(ids) != {pack.id for pack in await backend.sticker_packs(custom)}:
            raise ValueError(tr('Sticker packs changed. Refresh and try again.'))
        request = functions.messages.ReorderStickerSetsRequest(order=ids, emojis=custom)
    elif action in ('archive', 'uninstall', 'unarchive'):
        refs = [types.InputStickerSetID(pack.id, pack.access_hash) for pack in packs]
        request = functions.messages.ToggleStickerSetsRequest(refs, **{action: True})
    else:
        raise ValueError('action')
    result = await backend.client(request)
    invalidate(backend)
    if result is False:
        raise ValueError(tr('Sticker pack update failed.'))
    return result


def _pack_link(pack):
    import re
    name = getattr(pack, 'short_name', '') or ''
    if re.fullmatch('[a-zA-Z0-9_]+', name):
        return 'https://t.me/' + ('addemoji/' if pack.emojis else 'addstickers/') + name


def _pack_library(app, backend, current, changed, custom, featured=False):
    from .sticker_search import PickerRequests, matching_packs
    from .native_emoji import search_entry
    window, frame = app.dialog('Stickers and emojis', '620x690')
    owner = app.ui_account
    view = {'rows': [], 'next': None, 'busy': False}
    live = lambda: window.winfo_exists() and owner == app.ui_account and app.service.backend is backend and current()
    pages = PickerRequests(app, window, live)
    preview = PickerRequests(app, window, live)
    prefs = app.preferences
    options = ttk.Frame(frame)
    options.pack(fill='x')
    for key, name, default in [('large_emoji', 'Large emojis', True), ('dynamic_pack_order', 'Dynamic pack order', False),
                               ('suggest_animated_emoji', 'Suggest animated emojis', True)]:
        value = tk.BooleanVar(window, prefs.values.get(key, default))

        def update(key=key, value=value):
            if live():
                prefs.save({key: value.get()})
                if key == 'large_emoji' and hasattr(app, 'render_messages'):
                    app.render_messages(False)

        ttk.Checkbutton(options, text=tr(name), variable=value, command=update).pack(anchor='w')
    row = ttk.Frame(frame)
    row.pack(fill='x', pady=(0, 5))
    ttk.Label(row, text=tr('Suggest stickers by emoji')).pack(side='left')
    mode = Choice(row, values=[tr('All'), tr('Installed packs'), tr('None')], width=16)
    modes = ('all', 'installed', 'none')
    mode.current(modes.index(prefs.values.get('sticker_suggestions', 'all')))
    mode.bind('<<ComboboxSelected>>', lambda _: live() and prefs.save({'sticker_suggestions': modes[mode.current()]}))
    mode.pack(side='left', padx=4)
    if hasattr(app, 'reaction_picker'):
        ttk.Button(row, text=tr('Quick reaction'), command=lambda: live() and app.reaction_picker()).pack(side='right')
    navigation = ttk.Frame(frame)
    navigation.pack(fill='x')
    kind = Choice(navigation, values=[tr('Stickers'), tr('Emojis')], width=12)
    kind.current(int(custom))
    kind.pack(side='left')
    source = Choice(navigation, values=[tr('Installed packs'), tr('Featured stickers'), tr('Archived stickers')])
    source.current(int(featured))
    source.pack(side='left', fill='x', expand=True)
    query = tk.StringVar(window)
    search_entry(frame, app, query)
    status = ttk.Label(frame, anchor='center')
    status.pack(fill='x')
    pane = ttk.Frame(frame)
    pane.pack(fill='both', expand=True)
    tree = ttk.Treeview(pane, columns=('count',), show='tree headings', selectmode='extended', height=7)
    tree.heading('#0', text=tr('View pack'))
    tree.column('#0', width=260, minwidth=80)
    tree.column('count', width=75, minwidth=30, stretch=False, anchor='e')
    bar = ttk.Scrollbar(pane, command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    tree.pack(fill='both', expand=True)
    details = StickerGrid(frame, app, owner, backend, lambda doc: live() and app.show_document_pack(doc), small=True)
    details.canvas.configure(height=94)
    details.pack(fill='x', pady=4)
    commands = ttk.Frame(frame)
    commands.pack(fill='x')
    order = ttk.Frame(frame)
    order.pack(fill='x')
    def selected():
        ids = set(tree.selection())
        return [pack for pack in view['rows'] if str(pack.id) in ids]

    section = lambda: ('installed', 'featured', 'archived')[source.current()]

    def show_selection(_=None):
        if not live() or view['busy']:
            return
        preview.cancel()
        details.set_documents([])
        items = selected()
        if len(items) == 1:
            preview.load(lambda: backend.sticker_documents(items[0]), details.set_documents,
                         lambda _: status.configure(text=tr('Pack unavailable.')), delay=170)
        for child in commands.winfo_children():
            child.destroy()
        for child in order.winfo_children():
            child.destroy()

        def action(parent, label, work, enabled=True):
            ttk.Button(parent, text=tr(label), command=work,
                       state='normal' if enabled and not view['busy'] else 'disabled').pack(side='left', fill='x', expand=True)

        def copy_links():
            if live() and items:
                window.clipboard_clear()
                window.clipboard_append('\n'.join(_pack_link(pack) for pack in items))
                status.configure(text=tr('Copied.'))

        if section() != 'installed':
            installed = items and all(getattr(pack, 'installed_date', None) and not pack.archived for pack in items)
            method = 'install' if section() == 'featured' else 'unarchive'
            action(commands, 'Added' if installed else 'Add', lambda: change(method, items),
                   bool(items) and not installed and (method == 'unarchive' or len(items) == 1))
        if section() == 'installed':
            action(commands, 'Archive', lambda: change('archive', items), bool(items))
            for delta, label in ((-1, 'Move up'), (1, 'Move down')):
                index = view['rows'].index(items[0]) if len(items) == 1 else -1
                valid = not query.get().strip() and index >= 0 and 0 <= index + delta < len(view['rows'])
                action(order, label, lambda i=index, d=delta: reorder(i, d), valid)
        if section() != 'featured':
            action(commands, 'Delete', lambda: change('uninstall', items), bool(items))
        action(commands, 'Copy link', copy_links, bool(items) and all(_pack_link(pack) for pack in items))
        if view['next'] is not None:
            action(order, 'More', lambda: load(True))

    def reorder(index, delta):
        rows = list(view['rows'])
        if 0 <= index < len(rows) and 0 <= index + delta < len(rows):
            rows.insert(index + delta, rows.pop(index))
            change('reorder', rows)

    def change(action, packs):
        if not live() or view['busy'] or not packs:
            return
        if action in ('uninstall', 'archive'):
            prompt = tr('Archive' if action == 'archive' else 'Delete') + ' · ' + str(len(packs))
            if not messagebox.askyesno(APP_NAME, prompt, parent=window) or not live():
                return
        pages.cancel()
        view['busy'] = True
        status.configure(text=tr('Guardando...'))
        for widget in (kind, source, query.entry):
            widget.state(['disabled'])
        for widget in [*commands.winfo_children(), *order.winfo_children()]:
            widget.state(['disabled'])
        emoji = bool(kind.current())

        def finish(result=None, error=None):
            if current():
                changed(emoji)
            if not live():
                return
            view['busy'] = False
            for widget in (kind, source, query.entry):
                widget.state(['!disabled'])
            load()
            if error:
                messagebox.showerror(APP_NAME, str(error), parent=window)
            elif getattr(result, 'sets', None):
                messagebox.showinfo(APP_NAME, tr('Telegram archived older packs to make room for this pack.'), parent=window)

        app.worker.submit(_change_packs(backend, action, packs, emoji), finish, lambda exc: finish(error=exc))

    def load(append=False):
        if not live() or view['busy']:
            return
        value = query.get().strip()
        section_name, emoji = section(), bool(kind.current())
        status.configure(text=tr('Loading...'))
        preview.cancel()
        previous = tree.selection()
        tree.delete(*tree.get_children())
        details.set_documents([])
        for widget in [*commands.winfo_children(), *order.winfo_children()]:
            widget.destroy()
        cursor = view['next'] if append else None
        if not append:
            view.update(rows=[], next=None)

        def display(page):
            packs, cursor = page
            if value and section_name != 'featured':
                packs = matching_packs(packs, value)
            known = {pack.id for pack in view['rows']}
            view['rows'].extend(pack for pack in packs if pack.id not in known)
            view['next'] = cursor
            for pack in view['rows']:
                tree.insert('', 'end', iid=str(pack.id), text=pack.title, values=(pack.count,))
            status.configure(text='' if view['rows'] else tr('No results.'))
            keep = [ident for ident in previous if tree.exists(ident)]
            if keep:
                tree.selection_set(keep)
                tree.see(keep[0])
            else:
                show_selection()

        def failed(_):
            status.configure(text=tr('Search failed.'))
            ttk.Button(commands, text=tr('Reintentar'), command=lambda: load(append)).pack(fill='x')

        pages.load(lambda: _library_page(backend, section_name, emoji, value if section_name == 'featured' else '', cursor),
                   display, failed, delay=240 if value and not append else 0)

    def refresh(_=None):
        source.configure(values=[tr('Installed packs'), tr('Featured stickers'),
                                 tr('Archived emojis' if kind.current() else 'Archived stickers')])
        if source.current() == -1:
            source.current(2)
        query.set('')

    source.bind('<<ComboboxSelected>>', refresh)
    kind.bind('<<ComboboxSelected>>', refresh)
    query.trace_add('write', lambda *_: load())
    tree.bind('<<TreeviewSelect>>', show_selection)
    window.bind('<Destroy>', lambda e: (pages.cancel(), preview.cancel()) if e.widget is window else None, add='+')
    refresh()


def _emoji_suffix(text):
    from .text_layout import cluster_ends
    from .sticker_search import emoji_query
    ends = cluster_ends(text)
    suffix = text[ends[-2] if len(ends) >= 2 else 0:]
    return suffix if len(suffix) <= 32 and emoji_query(suffix) else ''


async def _suggested_art(backend, emoji, custom, installed=False):
    from telethon import functions
    from .sticker_search import cached

    async def fetch():
        if custom:
            found = await backend.client(functions.messages.SearchCustomEmojiRequest(emoji, hash=0))
            return await backend.custom_emoji_documents(found.document_id[:16])
        found = await backend.client(functions.messages.GetStickersRequest(emoji, hash=0))
        return list(found.stickers)

    docs = await cached(backend, ('draft-suggestions', emoji, custom), fetch, ttl=90)
    if installed:
        allowed = {pack.id for pack in await backend.sticker_packs(custom)}
        docs = [doc for doc in docs if any(getattr(getattr(attr, 'stickerset', None), 'id', None)
                                            in allowed for attr in doc.attributes)]
    return docs[:5]


def bind_sticker_suggestions(app):
    """Offer art for the grapheme at the caret. Never send surrounding draft text."""
    from .app_lock import is_locked
    from .sticker_search import PickerRequests
    editor = app.editor
    if not isinstance(editor, tk.Text) or getattr(editor, '_suggestions_bound', False):
        return
    editor._suggestions_bound = True
    art = getattr(app, 'app', app)
    strip = ttk.Frame(editor.master)
    pending = []
    timer = None

    def reset():
        nonlocal timer
        if timer is not None:
            editor.after_cancel(timer)
            timer = None
        for request in pending:
            request.cancel()
        pending.clear()
        if strip.winfo_exists():
            strip.pack_forget()
            for item in strip.winfo_children():
                item.destroy()

    def query():
        nonlocal timer
        timer = None
        if (not editor.winfo_exists() or editor.focus_displayof() is not editor or is_locked(art) or
                app.busy or app.demo or not app.ui_account or app.active is None or editor.tag_ranges('sel')):
            return
        backend, account, peer = app.service.backend, app.ui_account, app.active
        cursor = editor.index('insert')
        # A custom emoji is a Tk image. Never replace one with a second image.
        suffix = _emoji_suffix(tk.Text.get(editor, 'insert - 64 indices', 'insert'))
        if not suffix:
            return
        length = editor.tk.call('string', 'length', suffix)
        start = editor.index(f'insert - {length} indices')
        if editor.get(start, cursor) != suffix or editor.dump(start, cursor, image=True):
            return
        prefs = app.preferences.values
        mode = prefs.get('sticker_suggestions', 'all')
        standard = (art is app and editor.compare(start, '==', '1.0') and editor.compare(cursor, '==', 'end-1c')
                    and not getattr(app, 'editing', None) and not getattr(app, 'attachments', None))
        groups = [custom for custom, enabled in ((True, prefs.get('suggest_animated_emoji', True)),
                                                  (False, standard and mode != 'none')) if enabled]

        def current():
            return (editor.winfo_exists() and not is_locked(art) and not app.busy and backend is app.service.backend
                    and (account, peer) == (app.ui_account, app.active) and editor.index('insert') == cursor
                    and editor.get(start, cursor) == suffix and not editor.tag_ranges('sel'))

        def use(doc, custom):
            if not current() or not document_send_allowed(app, peer, doc, custom):
                return
            if custom:
                reset()
                editor.delete(start, cursor)
                editor.insert_custom(doc.id, suffix, start)
                editor.focus_set()
                editor.see('insert')
            elif standard and editor.get('1.0', 'end-1c') == suffix:
                def sent():
                    if (editor.winfo_exists() and backend is app.service.backend and (account, peer) == (app.ui_account, app.active)
                            and editor.get('1.0', 'end-1c') == suffix):
                        editor.delete('1.0', 'end')
                    reset()

                send_selected_sticker(app, strip, backend, account, peer, doc, completed=sent)

        def display(docs, custom):
            if not current():
                return
            for doc in docs:
                if not document_send_allowed(app, peer, doc, custom):
                    continue
                holder = ttk.Button(strip, width=3, takefocus=False, command=lambda item=doc: use(item, custom))

                def painted(photo, button=holder):
                    if photo and current() and button.winfo_exists():
                        button.image = photo
                        button.configure(image=photo)
                        button.pack(side='left', padx=2)
                        if not strip.winfo_manager():
                            strip.pack(fill='x', before=editor)

                def draw(path, button=holder, callback=painted):
                    if path and current() and button.winfo_exists():
                        art.request_photo(path, (36, 36) if custom else (48, 48), callback,
                                          owner=button, valid=lambda: current() and button.winfo_exists(), enabled=False)

                from .animation import emoji_file
                job = PickerRequests(app, editor, current)
                pending.append(job)
                job.load(lambda item=doc: emoji_file(art, item, account, backend, side=64), draw, lambda _: None)

        for custom in groups:
            request = PickerRequests(app, editor, current)
            pending.append(request)
            request.load(lambda custom=custom: _suggested_art(backend, suffix, custom, not custom and mode == 'installed'),
                         lambda docs, custom=custom: display(docs, custom), lambda _: None)

    def schedule(_):
        nonlocal timer
        reset()
        if editor.winfo_exists() and not app.demo:
            timer = editor.after(280, query)

    def leave(_):
        def check():
            if editor.winfo_exists() and strip.winfo_exists() and editor.focus_displayof() not in strip.winfo_children():
                reset()
        editor.after_idle(check)

    editor.bind('<<Modified>>', schedule, add='+')
    editor.bind('<ButtonPress-1>', lambda _: reset(), add='+')
    editor.bind('<FocusOut>', leave, add='+')
    editor.bind('<Destroy>', lambda _: reset(), add='+')


def open_picker(app, custom=False, on_choose=None, *, gifs=False, expanded=False):
    if app.busy or (app.active is None and on_choose is None):
        return
    backend, account, peer = app.service.backend, app.ui_account, app.active
    if app.demo:
        messagebox.showinfo(APP_NAME, tr('Connect an account to load Telegram packs.'), parent=app.root)
        return
    from .app_lock import is_locked
    from .i18n import get_language
    from .sticker_search import PickerRequests, matching_documents, matching_packs, search_gifs, search, unique

    window, frame = app.dialog('GIF' if gifs else 'Custom emoji' if custom else 'Stickers', '640x650')
    query = tk.StringVar(master=window)
    status = ttk.Label(frame, text=tr('Loading...'))
    selected = None
    state = {'packs': [], 'results': [], 'next': None, 'expanded': False, 'geometry': '640x650'}

    def current():
        return (window.winfo_exists() and not is_locked(app) and account == app.ui_account and
                backend is app.service.backend and (on_choose is not None or peer == app.active))

    requests = PickerRequests(app, window, current)
    catalogue = PickerRequests(app, window, current)

    def toggle_size():
        if not current():
            return
        if state['expanded']:
            window.geometry(state['geometry'])
        else:
            if window.winfo_width() > 1:
                state['geometry'] = window.geometry()
            width = max(320, min(1060, window.winfo_screenwidth() - 64))
            height = max(260, window.winfo_screenheight() - 110)
            window.geometry(f'{width}x{height}+{max(0, (window.winfo_screenwidth() - width) // 2)}+45')
        state['expanded'] = not state['expanded']
        resize.configure(text=tr('Collapse picker' if state['expanded'] else 'Expand picker'))

    def switch(emoji, gif):
        if current():
            window.destroy()
            open_picker(app, emoji, gifs=gif, expanded=state['expanded'])

    if on_choose is None:
        tabs = ttk.Frame(frame)
        tabs.pack(side='bottom', fill='x', pady=4)
        for label, emoji, gif in [('GIF', False, True), ('Stickers', False, False), ('Emojis', True, False)]:
            ttk.Button(tabs, text=tr(label), command=lambda emoji=emoji, gif=gif: switch(emoji, gif),
                       state='disabled' if (custom, gifs) == (emoji, gif) else 'normal').pack(side='left', expand=True, fill='x')

    def choose(document):
        if not current() or app.busy or document is None:
            return
        if on_choose:
            window.destroy()
            on_choose(document)
        elif custom:
            insert_selected_emoji(app, window, account, peer, document, backend=backend)
        else:
            send_selected_sticker(app, window, backend, account, peer, document)

    def usable(document):
        return document is not None and current() and (on_choose is not None or document_send_allowed(app, peer, document, custom))

    def show_use(document):
        if usable(document):
            use_button.pack(side='right')
        else:
            use_button.pack_forget()

    def activate(document):
        nonlocal selected
        selected = document
        show_use(document)
        if not current():
            return
        entries = []
        if usable(document):
            entries.append((use_button.cget('text'), lambda: choose(document)))
        if not gifs:
            entries.append((tr('View pack'), lambda: app.show_document_pack(document) if current() else None))
        elif on_choose is None:
            from .desktop_cloud import title
            from .desktop_composition import manage_picker_gif
            entries.append((title('gif'), lambda: manage_picker_gif(app, window, document, current, refresh_saved)))
        if entries:
            popup_menu(window, entries)

    def failed(_):
        status.configure(text=tr('Search failed.'))
        retry.pack(side='right')

    def changed(emoji):
        if not current() or gifs or emoji != custom:
            return
        retry.pack_forget()
        catalogue.load(lambda: backend.sticker_packs(custom), packs_loaded, failed)

    def clear_recent():
        if not current() or not messagebox.askyesno(APP_NAME, tr('Clear recent emoji' if custom else 'Clear recent stickers'),
                                                   parent=window) or not current():
            return

        async def clear():
            from .sticker_search import invalidate
            if custom:
                from .emoji_usage import clear as clear_emoji
                clear_emoji(backend)
            else:
                from telethon import functions
                await backend.client(functions.messages.ClearRecentStickersRequest())
            invalidate(backend)

        def done(_):
            if current():
                grid.cache.pop('recent_emoji' if custom else None, None)
                if not query.get().strip():
                    options(state['packs'])

        app.call(clear(), done, tr('Guardando...'))

    def settings(featured=False):
        if current():
            _pack_library(app, backend, current, changed, custom, featured)

    def highlight(index):
        if index < len(grid.packs):
            chooser.current(index)
            rail.highlight(index)

    controls = ttk.Frame(frame)
    controls.pack(fill='x', pady=3)
    resize = ttk.Button(controls, text=tr('Expand picker'), command=toggle_size)
    resize.pack(side='right')
    if not gifs:
        ttk.Button(controls, text='＋ ' + tr('Add stickers') if not custom else '＋ ' + tr('Emojis'),
                   command=lambda: settings(True)).pack(side='left')
        ttk.Button(controls, text='⚙ ' + tr('Stickers and emojis'), command=settings).pack(side='left', padx=4)
        rail = _PackRail(frame, app, backend, account, current, lambda index: grid.jump(index))
        rail.pack(fill='x')
        chooser = Choice(frame, values=[])
        chooser.pack(fill='x', pady=2)
        chooser.bind('<<ComboboxSelected>>', lambda _: grid.jump(chooser.current()))
    from .native_emoji import search_entry
    ttk.Label(frame, text=tr('Search packs, keywords or an emoji')).pack(anchor='w')
    entry = search_entry(frame, app, query)
    status.pack(anchor='w')
    if gifs:
        grid = StickerGrid(frame, app, account, backend, activate)
    else:
        grid = _PackFeed(frame, app, account, backend, activate, small=custom, current=current, highlight=highlight)
    grid.pack(fill='both', expand=True, pady=4)

    def display(docs):
        nonlocal selected
        selected = None
        show_use(None)
        grid.set_documents(docs)
        status.configure(text=str(len(docs)) + ' · GIF')

    def options(packs, searching=False, preserve=False):
        nonlocal selected
        previous = None
        if preserve and grid.active is not None:
            previous = _pack_key(grid.packs[grid.active])
        selected = None
        show_use(None)
        if searching:
            first, names = ['results'], [tr('Search results')]
        elif custom:
            first, names = ['recent_emoji'], [tr('Recent')]
        else:
            first, names = [None, 'favourites'], [tr('Recent'), tr('Favorites')]
        choices = first + list(packs)
        labels = names + [p.title for p in packs]
        chooser.configure(values=labels)
        chooser.current(0)
        grid.set_packs(choices, labels, state['results'] if searching else None)
        rail.update_packs(choices, labels)
        if previous is not None:
            grid.jump(next((i for i, pack in enumerate(choices) if _pack_key(pack) == previous), 0))
        status.configure(text=tr('No results.') if searching and not state['results'] and not packs else '')

    def search_changed(*_):
        value = query.get().strip()
        requests.cancel()
        retry.pack_forget()
        state['next'] = None
        more.configure(state='disabled')
        if gifs:
            status.configure(text=tr('Loading...'))

            def page(result):
                state['results'], state['next'] = result['documents'], result['next']
                display(state['results'])
                more.configure(state='normal' if state['next'] is not None else 'disabled')

            requests.load(lambda: search_gifs(backend, value or None), page, failed, delay=300 if value else 0)
            return
        if not value:
            state['results'] = []
            options(state['packs'])
            return
        local_packs = matching_packs(state['packs'], value)
        local_docs = unique(matching_documents([doc for docs in grid.cache.values() for doc in docs], value))
        state['results'] = local_docs
        options(local_packs, True)
        status.configure(text=tr('Loading...'))

        def found(result):
            state['results'] = unique(local_docs + result['documents'])
            state['next'] = result['next']
            options(unique(local_packs + result['packs']), True)
            more.configure(state='normal' if state['next'] is not None else 'disabled')

        requests.load(lambda: search(backend, value, custom, get_language()), found, failed, delay=300)

    def next_page():
        offset, value = state['next'], query.get().strip()
        if offset is None or not value and not gifs:
            return
        more.configure(state='disabled')
        status.configure(text=tr('Loading...'))

        def found(result):
            previous = len(state['results'])
            state['results'] = unique(state['results'] + result['documents'])
            state['next'] = result['next'] if len(state['results']) > previous else None
            position = grid.canvas.canvasy(0)
            if gifs:
                display(state['results'])
                height = max(1, ((len(grid.documents) + grid.columns - 1) // grid.columns) * grid.cell)
            else:
                options(grid.packs[1:], True)
                height = grid.geometry_map.height
            grid.canvas.yview_moveto(position / height)
            more.configure(state='normal' if state['next'] is not None else 'disabled')

        requests.load(lambda: search_gifs(backend, value, offset) if gifs else search(backend, value, custom, get_language(), offset),
                      found, failed)

    def packs_loaded(packs):
        state['packs'] = packs
        if not query.get().strip():
            options(packs, preserve=True)

    footer = ttk.Frame(frame)
    footer.pack(fill='x')
    more = ttk.Button(footer, text=tr('More'), command=next_page, state='disabled')
    more.pack(side='left')
    retry = ttk.Button(footer, text=tr('Reintentar'), command=lambda: search_changed() if gifs or query.get().strip() else changed(custom))
    if not gifs:
        ttk.Button(footer, text=tr('View pack'), command=lambda: app.show_document_pack(selected) if selected and current() else None).pack(side='left')
        ttk.Button(footer, text=tr('Clear recent emoji' if custom else 'Clear recent stickers'), command=clear_recent).pack(side='left')
    if custom:
        ttk.Label(frame, text=tr('Some emoji require Telegram Premium.')).pack(anchor='w')
    use_button = ttk.Button(footer, text=tr('Insert emoji') if custom else tr('Enviar') + ' GIF' if gifs else tr('Send sticker'),
                            command=lambda: choose(selected))
    query.trace_add('write', search_changed)
    if gifs:
        def refresh_saved():
            if current() and not query.get().strip():
                search_changed()
        app._refresh_gifs = refresh_saved
        def close_gifs(event):
            if event.widget is window and getattr(app, '_refresh_gifs', None) is refresh_saved:
                del app._refresh_gifs
        window.bind('<Destroy>', close_gifs, add='+')
        def menu(event):
            grid.cancel_press()
            column = int(event.x // grid.cell)
            index = int(grid.canvas.canvasy(event.y) // grid.cell) * grid.columns + column
            if 0 <= column < grid.columns and 0 <= index < len(grid.documents):
                activate(grid.documents[index])
            return 'break'
        for event in ('<Button-3>', '<Button-2>', '<Control-Button-1>'):
            grid.canvas.bind(event, menu)
        grid.canvas.bind('<Shift-F10>', lambda _: activate(grid.selected) if grid.selected else 'break')
        search_changed()
    else:
        options([])
        changed(custom)
    if expanded:
        window.after_idle(toggle_size)
    window.bind('<Destroy>', lambda e: (requests.cancel(), catalogue.cancel()) if e.widget is window else None, add='+')
    entry.focus_set()


def show_pack(app,document):
    if app.busy or app.demo:return
    backend,account,peer=app.service.backend,app.ui_account,app.active
    from .sticker_search import PickerRequests
    window,frame=app.dialog(tr('View pack'),'620x570')
    loading=ttk.Label(frame,text=tr('Loading...'));loading.pack(fill='x')
    requests=PickerRequests(app,window,lambda:account==app.ui_account and backend is app.service.backend)
    window.bind('<Destroy>',lambda e:requests.cancel() if e.widget is window else None,add='+')
    def loaded(result):
        if account!=app.ui_account or backend is not app.service.backend or not window.winfo_exists():return
        loading.destroy();pack=result.set;window.title(pack.title)
        ttk.Label(frame,text=pack.title,style='Title.TLabel').pack(fill='x')
        ttk.Label(frame,text=str(len(result.documents))+' · '+tr('Custom emoji' if pack.emojis else 'Stickers')).pack(fill='x')
        selected=[None]
        def use(document):
            if document is None:return
            if pack.emojis:insert_selected_emoji(app,window,account,peer,document,backend=backend)
            else:send_selected_sticker(app,window,backend,account,peer,document)
        def activate(document):
            selected[0]=document
            if backend is app.service.backend and peer is not None and (account,peer)==(app.ui_account,app.active) and document_send_allowed(app,peer,document,bool(pack.emojis)):
                use_button.pack(fill='x',pady=4,before=button)
                popup_menu(window,[(tr('Insert emoji') if pack.emojis else tr('Send sticker'),lambda:use(document))])
            else:use_button.pack_forget()
        grid=StickerGrid(frame,app,account,backend,activate,small=bool(pack.emojis))
        grid.pack(fill='both',expand=True,pady=8);grid.set_documents(result.documents)
        use_button=ttk.Button(frame,text=tr('Insert emoji') if pack.emojis else tr('Send sticker'),command=lambda:use(selected[0]))
        installed=bool(pack.installed_date) and not pack.archived
        def install():
            if app.busy or account!=app.ui_account or backend is not app.service.backend:return
            def done(result):
                if not window.winfo_exists():return
                button.configure(text=tr('Pack saved'),state='disabled')
                if getattr(result,'sets',None):
                    messagebox.showinfo(APP_NAME,tr('Telegram archived older packs to make room for this pack.'),parent=window)
            app.call(backend.install_pack(pack),done,tr('Guardando...'))
        button=ttk.Button(frame,text=tr('Pack saved' if installed else 'Save pack'),command=install,state='disabled' if installed else 'normal')
        button.pack(fill='x',pady=6)
    requests.load(lambda:backend.document_pack(document),loaded,lambda _:loading.configure(text=tr('Search failed.')))

async def message_sets(backend, sticker, ids):
    """Resolve custom emoji in a batch and share sticker-set cache entries with the picker."""
    from telethon import types
    import asyncio
    documents=[sticker] if sticker else await backend.custom_emoji_documents(ids)
    by_id={doc.id:doc for doc in documents}
    unique={}
    for ident in ids:
        doc=by_id.get(ident)
        for attr in getattr(doc,'attributes',()):
            if isinstance(attr,(types.DocumentAttributeCustomEmoji,types.DocumentAttributeSticker)):
                pack=attr.stickerset
                if isinstance(pack,(types.InputStickerSetID,types.InputStickerSetShortName)):
                    unique.setdefault((getattr(pack,'id',None),getattr(pack,'short_name',None)),doc)
                break
    result=[]
    docs=list(unique.values())
    for start in range(0,len(docs),4):
        page=await asyncio.gather(*(backend.document_pack(doc) for doc in docs[start:start+4]),return_exceptions=True)
        for pack,doc in zip(page,docs[start:start+4]):
            if not isinstance(pack,BaseException):result.append((pack.set.title,doc))
    return result


def message_pack_menu(app,message,backend,account,peer,present):
    from telethon import types
    sticker=getattr(getattr(message,'media',None),'document',None) if getattr(message,'media_kind','')=='sticker' else None
    ids=[sticker.id] if sticker else list(dict.fromkeys(entity.document_id for entity in getattr(message,'entities',())
                                                        if isinstance(entity,types.MessageEntityCustomEmoji)))[:200]
    if not ids:return present()
    settled=False
    def current():
        return (account,peer)==(app.ui_account,app.active) and backend is app.service.backend
    def finish(packs):
        nonlocal settled
        if settled or not current():return
        settled=True
        def select(item):
            if current():app.show_document_pack(item)
        if not packs:
            if len(ids)==1:present([(tr('View pack'),lambda:select(sticker or ids[0]))])
            else:present([(tr('View pack'),lambda:app.call(message_sets(backend,sticker,ids),choose,tr('Cargando...')) if current() else None)])
        elif len(packs)==1:
            title,doc=packs[0]
            present([(tr('View pack')+' · '+title,lambda:select(doc))])
        else:
            present([(tr('View {count} packs').format(count=len(packs)),lambda:choose(packs))])
    def choose(packs):
        if not current():return
        if not packs:return app.status.set(tr('Pack unavailable.'))
        popup_menu(app.root,[(title,lambda doc=doc:app.show_document_pack(doc) if current() else None) for title,doc in packs])
    app.worker.submit(message_sets(backend,sticker,ids),finish,lambda _:finish([]))
    app.root.after(450,lambda:finish([]))
