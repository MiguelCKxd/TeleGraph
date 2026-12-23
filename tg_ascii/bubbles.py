from .appearance import app_palette
from .timestamps import message_time
"""Canvas message view: aligned bubbles, reply navigation and direct gestures."""
import tkinter as tk
import time
from datetime import datetime, timezone
from functools import lru_cache
from heapq import heappush, heappop
from tkinter import font
from .i18n import tr
from .links import message_links
from .text_layout import cluster_ends
from .visual_effects import canvas_text


def _clusters(text):
    start=0
    for end in cluster_ends(text):
        yield text[start:end]
        start=end


def format_date_label(argument, original, *, full=False):
    from .day_separators import day_label
    stamp, _, mask = argument.partition(':')
    flags = int(mask or 0)
    if not flags and not full: return original
    date = datetime.fromtimestamp(int(stamp), timezone.utc).astimezone()
    if full: return day_label(date.date(), absolute=True) + ' ' + date.strftime('%H:%M')
    if flags == 1:
        delta = date.timestamp() - time.time()
        if abs(delta) < 3600:
            return tr('in {count} min' if delta > 0 else '{count} min ago').format(count=round(abs(delta)/60))
        if abs(delta) < 86400:
            return tr('in {count} h' if delta > 0 else '{count} h ago').format(count=round(abs(delta)/3600))
        return day_label(date.date())
    pieces = []
    if flags & 32:
        pieces.append(tr(('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')[date.weekday()]))
    if flags & 6: pieces.append(date.strftime('%H:%M' if flags & 2 else '%H:%M:%S'))
    if flags & 24: pieces.append(date.strftime('%d/%m/%Y') if flags & 8 else day_label(date.date(), absolute=True))
    return ' '.join(pieces) or original


def watch_relative_date(app, argument):
    if not argument.endswith(':1'): return
    scope = app.ui_account, app.active
    if getattr(app, '_date_refresh', None) is not None:
        if app._date_scope == scope: return
        app.root.after_cancel(app._date_refresh)
    app._date_scope = scope
    def tick():
        app._date_refresh = None
        if scope != (app.ui_account, app.active) or getattr(app, 'closed', False): return
        if not any(getattr(entity, 'relative', False) for row in app.messages for entity in row.entities): return
        if not app.root.winfo_viewable():
            watch_relative_date(app, argument)
            return
        if hasattr(app, 'request_render'): app.request_render()
        else: app.render_messages(False)
    app._date_refresh = app.root.after(60000, tick)


def code_copy(app, message, text):
    latest = next((row for row in app.messages if row.id == message.id), None)
    from .desktop_composition import blocked
    if not latest or blocked(app, latest) or latest.edited_at != message.edited_at: return
    app.root.clipboard_clear()
    app.root.clipboard_append(text)
    app.status.set(tr('Copied.'))


def insert_entity(app, tag, message, text, action, base=None):
    from .desktop_modern import date_actions
    from .ui_work import bind_text_action
    widget = app.history
    kind, argument = action
    tags = (base, tag) if base else (tag,)
    if kind == 'date':
        watch_relative_date(app, argument)
        widget.tag_configure(tag, underline=True)
        widget.insert('end', format_date_label(argument, text), tags)
        callback = lambda: date_actions(app, message, argument)
    else:
        if kind == 'pre':
            widget.insert('end', '\n' + (argument or tr('Code')) + ' ')
            if not message.protected:
                widget.tag_configure(tag, underline=True)
                widget.insert('end', '[' + tr('Copy') + ']', tags)
            widget.insert('end', '\n')
        widget.tag_configure('code_body', font='TkFixedFont')
        widget.insert('end', text + ('\n' if kind == 'pre' else ''), ((base,) if base else ()) + ('code_body',))
        if message.protected or kind != 'pre': return
        callback = lambda: code_copy(app, message, text)
    def activate(event):
        gesture = getattr(app, 'classic_gesture', None)
        if gesture and gesture.held or getattr(app, 'selection_kind', None) or widget.tag_ranges('sel'): return
        callback()
    bind_text_action(widget, tag, '<ButtonRelease-1>', activate)


def rich_runs(message,links_enabled=True):
    from .message_tools import entity_spans
    text=message.raw_text if message.raw_text is not None else message.text
    formats,emojis=entity_spans(text,getattr(message,'entities',()))
    links=list(message_links(text,getattr(message,'entities',()))) if links_enabled else []
    extra = [(a,b,(style,arg)) for a,b,style,arg in formats if style in ('date','code','pre')]
    if extra:
        # Never turn literal URLs in a code block into active links.
        links = extra + [(a,b,url) for a,b,url in links if not any(a < right and left < b for left,right,_ in extra)]
    if not links and not emojis:
        if text:yield text,None,None
        return
    starts={start:(end,document) for start,end,document,*_ in emojis if end>start}
    events={}
    boundaries={0,len(text),*starts}
    for priority,(start,end,url) in enumerate(links):
        boundaries.update((start,end))
        events.setdefault(start,[]).append((priority,end,url))
    boundaries.update(end for end,_ in starts.values())
    points=sorted(boundaries);active=[];cursor=0;pending=None
    for start,end in zip(points,points[1:]):
        for entry in events.get(start,()):heappush(active,entry)
        while active and active[0][1]<=start:heappop(active)
        if start<cursor:continue
        if start in starts:
            if pending is not None:
                a,b,url=pending;yield text[a:b],url,None;pending=None
            cursor,document=starts[start]
            yield '◇',None,document
            continue
        url=active[0][2] if active else None
        if pending is not None and pending[2]==url and pending[1]==start:
            pending=(pending[0],end,url)
        else:
            if pending is not None:
                a,b,previous=pending;yield text[a:b],previous,None
            pending=(start,end,url)
    if pending is not None:
        a,b,url=pending;yield text[a:b],url,None


def cached_measure(face):
    cached=lru_cache(maxsize=1024)(face.measure)
    return lambda text:cached(text) if len(text)<=4096 else face.measure(text)


def message_signature(message, app=None):
    if message is None:return None
    time_str = message_time(message, getattr(app, 'preferences', None) and app.preferences.values) if app else message.time
    return (message.id,message.sender,message.text,message.raw_text,time_str,message.outgoing,
            message.media_kind,message.filename,message.size,id(message.media),message.custom_emojis,
            tuple(bytes(entity) for entity in message.entities),message.reply_to_id,message.read,
            tuple(message.reactions),message.sender_id,message.sender_color,message.reply_icon_id,
            bytes(message.reply_markup) if message.reply_markup is not None else None,
            message.keyboard_applicable, getattr(message, 'comments_count', None),
            getattr(message, 'edited_at', None),getattr(message,'protected',False),
            getattr(message,'ttl_period',0),getattr(message.media,'ttl_seconds',0),
            getattr(message,'forward_from',''), getattr(message,'effect_id',''), getattr(message,'effect_emoji',''),
            getattr(message,'via_username',''), getattr(message,'member_tag',''), getattr(message,'quote_text',''),
            id(getattr(message,'webpage',None)), getattr(message,'preview_size','auto'),
            getattr(message,'caption_above',False), getattr(message,'quote_peer',None), getattr(message,'quote_offset',0),
            int(time.time()//60) if any(getattr(entity, 'relative', False) for entity in message.entities) else None)


def layout_text_run(text,x,y,left,right,line,measure):
    """Measure whole spans, then bisect overflowing lines instead of one Tcl call per character."""
    chunks=[]
    for index,paragraph in enumerate(text.split('\n')):
        if index:x=left;y+=line
        ends=cluster_ends(paragraph); start=0; cluster=0
        while start<len(paragraph):
            available=max(0,right-x);remaining=len(ends)-cluster
            if measure(paragraph[start:])<=available:count=remaining
            else:
                low,high=0,remaining
                while low<high:
                    mid=(low+high+1)//2
                    if measure(paragraph[start:ends[cluster+mid-1]])<=available:low=mid
                    else:high=mid-1
                count=low
            if not count and x>left:x=left;y+=line;continue
            count=max(1,count)
            stop=ends[cluster+count-1];chunk=paragraph[start:stop]
            chunks.append((x,y,chunk));x+=measure(chunk);start=stop;cluster+=count
            if start<len(paragraph):x=left;y+=line
    return chunks,x,y


def tail_positions(messages, headers):
    """Return (first, last, side) per message. A sticker joins but has no tail."""
    def breaks(row):
        if getattr(row, 'service', False) or row.media_kind in ('video_note', 'expired'):
            return True
        document = getattr(row.media, 'document', None)
        return any(getattr(a, 'round_message', False) for a in (getattr(document, 'attributes', None) or ()))

    def joins(previous, current):
        if (previous.outgoing != current.outgoing or previous.sender_id != current.sender_id
                or (current.sender_id is None and previous.sender != current.sender)
                or previous.forward_from != current.forward_from
                or type(previous.reply_markup).__name__ == 'ReplyInlineMarkup'):
            return False
        if previous.date is None or current.date is None:
            return False
        try:
            return abs((current.date - previous.date).total_seconds()) < 600
        except (TypeError, AttributeError):
            return False

    separate = [breaks(row) for row in messages]
    joined = [bool(i and not headers[i] and not separate[i] and not separate[i-1]
                   and joins(messages[i-1], row)) for i, row in enumerate(messages)]
    result = []
    for i, row in enumerate(messages):
        last = i + 1 == len(messages) or not joined[i+1]
        tail = (last and not separate[i] and row.media_kind != 'sticker'
                and type(row.reply_markup).__name__ != 'ReplyInlineMarkup')
        result.append((not joined[i], last, (1 if row.outgoing else -1) if tail else 0))
    return result


def bubble_left(width,bubble_width,outgoing):
    return max(12,width-bubble_width-16) if outgoing else 16


AUTHOR_AVATAR=34
AUTHOR_PATH_LIMIT=256


def time_and_status(clock,message):
    """Time first, then the delivery mark, as in Telegram's bubbles."""
    if getattr(message,'edited_at',None) is not None and not getattr(message,'service',False):
        clock=tr('Edited').lower()+' '+clock
    if not message.outgoing:return clock
    if getattr(message,'pending',False):return clock+' 🕓'
    return clock+(' ✓✓' if message.read else ' ✓')


def _draw_preview(self, preview, x, y, bw, small, c, tag):
    text, url = preview
    item = canvas_text(self, x+14, y, text=text, anchor='nw', width=max(40,bw-28),
                       font=small, fill=c['muted'], tags=tag)
    self.interactive(item, lambda: self.app.open_link(url))
    return self.bbox(item)[3] + 8


def _draw_media(self, m, x, y, bw, epoch, body, c, tag):
    from .message_media import media_bounds, effect_trigger
    from .preferences import shows_preview
    if m.media_kind in ('image','sticker','video') and shows_preview(self.app.preferences.values,m.media_kind):
        bounds=media_bounds(m,bw-4,True)
        item=self.create_text(x+2,y+2,text=tr('Loading...'),anchor='nw',font=body,fill=c['text'],tags=tag)
        play=effect_trigger(self.app,self,item,m,canvas=True) if m.media_kind=='sticker' else None
        self.interactive(item,play or (lambda msg=m:self.app.open_image_message(msg)))
        self.app.canvas_media(self,item,m,epoch,bounds)
        y+=bounds[1]+4
    else:
        label = (tr('Join') + ' · ' if not getattr(m.media, 'missed', False) else '') + tr('Conference call') if m.media_kind == 'conference' else m.filename or tr('Attachment')
        item=canvas_text(self,x+14,y,text=label,anchor='nw',font=body,fill=c['text'],tags=tag)
        self.interactive(item,lambda msg=m:self.app.view_message_media(msg)); y+=26
    return y


class BubbleView(tk.Canvas):
    def __init__(self,parent,app,**kwargs):
        super().__init__(parent,highlightthickness=0,**kwargs)
        self.app=app; self.messages=[]; self.locations={}; self.photos=[]; self.generation=0
        self._incoming = None
        self._nodes={}; self._bindings=[]; self._job=None; self._click=None; self._hold=None; self._press=None
        self.bind('<Configure>',self.resize)
        from .interactions import ContextGesture
        from .motion import motion_event
        self.gesture=ContextGesture(self,self.target,self.app.message_actions,
            single=lambda m:self.app.toggle_message_selection(m) if getattr(self.app,'selection_kind',None)=='messages' else None,
            reply=self.app.reply_message,animate=self.swipe_feedback,
            scope=lambda:(self.app.ui_account,self.app.active),double=self.app.quick_react,click=self.profile_click,
            motion_options=lambda:motion_event(self.app))
        self.bind('<Escape>',lambda _:self.app.clear_selection() if getattr(self.app,'selection_kind',None) else None)
        self._swipe_offset=0
    def destroy(self):
        if getattr(self,'_swipe_motion',None):self._swipe_motion.cancel()
        if getattr(self,'_tg_slide',None):self._tg_slide.cancel()
        for job in (self._job,self._click,self._hold):
            if job:
                try: self.after_cancel(job)
                except tk.TclError: pass
        # Do not leave Tk images/fonts in callback cycles for a worker's GC.
        self._nodes.clear();self.photos=[];self._bindings=[]
        self.wallpaper=None;self._swipe_photo=None;self._incoming=None
        self._measures=();self._text_fonts=()
        super().destroy()

    def resize(self,event=None):
        size=(self.winfo_width(),self.winfo_height())
        if size==getattr(self,'_last_size',None):return
        self._last_size=size
        if self._job: self.after_cancel(self._job)
        self._job=self.after(80,lambda:self.render(self.messages,False))
    def target(self,event):
        tags=self.gettags('current')
        for tag in tags:
            if tag.startswith('message:'): return next((m for m in self.messages if m.id==int(tag.split(':')[1])),None)
        return None
    def profile_click(self,event):
        if getattr(self.app,'selection_kind',None):return None
        message=self.target(event)
        if message and 'sender_profile' in self.gettags('current'):
            scope=(self.app.ui_account,self.app.active)
            return lambda:self.app.open_sender_profile(message,scope)

    def swipe_feedback(self,message,offset,release):
        from .motion import motion_event, ReturnMotion, indicator_photo
        event=motion_event(self.app)
        previous=getattr(self,'_swipe_motion',None)
        if previous:previous.cancel()
        tag=f'message:{message.id}'
        old_tag = getattr(self, '_swipe_tag', None)
        if old_tag and old_tag != tag and self._swipe_offset:
            # A second swipe can begin while the first row is springing back.
            self.move(old_tag, -self._swipe_offset, 0)
            self._swipe_offset = 0
        self._swipe_tag = tag
        if not event['enabled']:
            self.move(tag,-getattr(self,'_swipe_offset',0),0);self._swipe_offset=0
            self.delete('swipe_hint');self._swipe_photo=None;return
        if not release:
            previous=getattr(self,'_swipe_offset',0)
            if not previous:self._swipe_photo=indicator_photo(self.app,event)
            self.move(tag,offset-previous,0);self._swipe_offset=offset
            self.delete('swipe_hint')
            bounds=self.bbox(tag)
            if bounds:
                x,y=min(self.winfo_width()-12,bounds[2]+25),bounds[1]+20
                if self._swipe_photo:self.create_image(x,y,image=self._swipe_photo,tags='swipe_hint')
                else:canvas_text(self,x,y,text='↩',fill='#8cf5a6',font=self._text_fonts[0],tags='swipe_hint')
            return
        start=getattr(self,'_swipe_offset',0);epoch=self.generation
        def update(target):
            self.move(tag,target-self._swipe_offset,0);self._swipe_offset=target
        def finish():
            self.delete('swipe_hint')
            self._swipe_photo = self._swipe_tag = None
        if start:
            self._swipe_motion = ReturnMotion(self, start, update, finish, event, lambda:self.generation==epoch)
        else:
            finish()

    def rounded(self,x,y,w,h,color,tag,tail=0):
        from .appearance import rounded_points, tail_outline
        radius=self.app.preferences.values.get('bubble_radius',0)
        if tail:
            return self.create_polygon(tail_outline(x,y,w,h,radius,tail),fill=color,outline='',tags=tag)
        if not radius:return self.create_rectangle(x,y,x+w,y+h,fill=color,outline='',tags=tag)
        return self.create_polygon(rounded_points(x,y,w,h,radius),fill=color,outline='',tags=tag)
    def interactive(self,item,callback):
        tag=f'interactive:{item}'; self.addtag_withtag(tag,item)
        self.addtag_withtag(tag,f'_effect_text:{item}')
        def activate(event):
            state=getattr(self.gesture,'press_state',None)
            if getattr(self.app,'selection_kind',None)=='messages' or self.gesture.held:return
            if state and abs(event.x-state[0])+abs(event.y-state[1])<8:callback()
        ident=self.tag_bind(tag,'<ButtonRelease-1>',activate)
        self._bindings=getattr(self,'_bindings',[])
        self._bindings.append((tag,ident))
    def keep_photo(self,item,photo):
        for tag in self.gettags(item):
            if tag.startswith('message:'):
                node=self._nodes.get(int(tag.split(':')[1]))
                if node is not None:node['photos'].append(photo);return
        self.photos.append(photo)

    def sender_avatar(self,item,message,epoch):
        """Author picture beside a group message; Telegram's placeholder if none."""
        app=self.app
        if not hasattr(app,'request_photo'):return
        account,sender=app.ui_account,message.sender_id
        key=(account,sender)
        paths=self.__dict__.setdefault('_author_paths',{})
        waiting=self.__dict__.setdefault('_author_waiting',{})
        def show(path):
            def valid():
                try:return self.generation==epoch and bool(self.winfo_exists()) and bool(self.type(item))
                except tk.TclError:return False
            def apply(photo):
                if not valid():return
                self.itemconfigure(item,image=photo);self.keep_photo(item,photo)
            app.request_photo(path,(AUTHOR_AVATAR,AUTHOR_AVATAR),apply,owner=self,valid=valid)
        if key in paths:
            path=paths.pop(key);paths[key]=path;show(path);return
        if key in waiting:waiting[key].append(show);return
        waiting[key]=[show]
        name=(message.sender or '').split(' · ')[0]
        color=message.sender_color
        folder=app.preview_dir
        backend=getattr(getattr(app,'service',None),'backend',None)
        async def fetch():
            import asyncio
            from . import default_avatar
            path=folder/f'{account}-{sender}-avatar.jpg'
            if not path.is_file() and backend is not None:
                try:path=await backend.avatar(sender,path)
                except Exception:path=None
            if not path:return await asyncio.to_thread(default_avatar.path,folder,sender,name,AUTHOR_AVATAR*2,color)
            return str(path)
        def loaded(path):
            paths[key]=path
            while len(paths)>AUTHOR_PATH_LIMIT:paths.pop(next(iter(paths)))
            for callback in waiting.pop(key,()):callback(path)
        def failed(_):waiting.pop(key,None)
        app.worker.submit(fetch(),loaded,failed)

    def discard_node(self,ident):
        node=self._nodes.pop(ident)
        for tag,binding in node['bindings']:
            if binding:self.tag_unbind(tag,'<ButtonRelease-1>',binding)
        self.delete(f'message:{ident}')

    def render(self,messages,follow=True):
        from .translated_view import presentation, toggle_original
        from .animated_emojis import animated_content
        from .message_media import large_emoji, media_bounds, effect_trigger
        if self._job is not None:self.after_cancel(self._job)
        self._job=None;previous=self.yview()[0]
        anchor=None if follow else self.reading_anchor()
        if not isinstance(anchor,tuple):anchor=None
        self.messages=list(messages)
        self.locations={}
        from .customization_sync import palette_for_chat
        c=palette_for_chat(self.app,app_palette(self.app.preferences.values))
        if self.cget('bg')!=c['bg']:self.configure(bg=c['bg'])
        family=self.app.font_family
        key=(family,self.app.preferences.values['font_size'])
        if key!=getattr(self,'_font_key',None):
            self._text_fonts=(font.Font(root=self,family=family,size=key[1]),font.Font(root=self,family=family,size=10));self._font_key=key
            self._measures=tuple(cached_measure(face) for face in self._text_fonts)
        body,small=self._text_fonts
        code_font = None
        measure_body,measure_small=self._measures
        self._text_fonts=(body,small)  # Keep named fonts alive for the canvas items.
        use_bubbles=self.app.preferences.values.get('bubbles',True)
        from .incoming_controls import enabled, incoming_style
        adaptive = use_bubbles and enabled(self.app)
        incoming_color, use_original = incoming_style(self.app, c['panel']) if adaptive else (None, False)
        layer = adaptive and bool(getattr(self.app, 'wallpaper_path', None) or
                                  self.app.preferences.values.get('interface_background'))
        from .line_breaking import mode as line_mode, layout as break_layout
        break_mode=line_mode(self.app.preferences.values);break_language=self.app.preferences.values.get('language','en')
        values = self.app.preferences.values
        from .desktop_alignment import Lines, explicit
        alignment = explicit(values, 'align_message')
        line=body.metrics('linespace')+3+values.get('message_line_spacing',0)
        width=max(120,self.winfo_width())
        max_width=min(width-32,values.get('bubble_width_limit',570),max(80,int(width*values.get('bubble_width_percent',76)/100))) if use_bubbles else max(80,width-32)
        y=18
        context=(self.app.ui_account,self.app.active,width,tuple(sorted(self.app.preferences.values.items())),
                 tuple(sorted(c.items())),family,getattr(self.app,'selection_kind',None),
                 adaptive,layer,incoming_color,use_original)
        previous_context = getattr(self, '_render_context', None)
        context_changed = context != previous_context
        swipe_tag = vars(self).get('_swipe_tag')
        if swipe_tag and (context_changed or not any(f'message:{m.id}' == swipe_tag for m in messages)):
            if getattr(self, '_swipe_motion', None):
                self._swipe_motion.cancel()
            self._swipe_tag = self._swipe_photo = None
            self._swipe_offset = 0
            self.delete('swipe_hint')
        if context_changed:
            slide = vars(self).get('_tg_slide')
            # The first layout often settles while the chat is entering.
            # Continue the same transition across a relayout, never across peers.
            if slide is not None and (previous_context is None or previous_context[:2] != context[:2]):
                slide.cancel()
                slide.finish()
            for ident in list(self._nodes):self.discard_node(ident)
            from .gradient_motion import reset_canvas
            reset_canvas(self)
            self.delete('all');self.photos=[];self.generation+=1
            self._render_context=context
            self._incoming = None
            if layer:
                from .incoming_layer import IncomingLayer
                self._incoming = IncomingLayer()
        by_id={message.id:message for message in messages}
        for ident in set(self._nodes)-set(by_id):self.discard_node(ident)
        epoch=self.generation
        from .day_separators import day_headers
        from .sender_runs import positions, shows_authors
        headers=day_headers(messages)
        chat=getattr(self.app,'_chat_by_id',{}).get(getattr(self.app,'active',None))
        authors=bool(use_bubbles and shows_authors(getattr(chat,'kind','')))
        tails = use_bubbles and values.get('bubble_tails', False)
        if tails:
            runs = tail_positions(messages, headers)
        elif authors:
            runs = [(first, last, 0) for first, last in positions(messages, headers)]
        else:
            runs = [(True, True, 0)] * len(messages)
        gutter=AUTHOR_AVATAR+8 if authors else 0
        base_palette = c
        from .appearance import local_gradients, gradient_surface
        from .color_gradients import moving, paint_colors
        paints = local_gradients(values) if use_bubbles else {}
        if adaptive:
            from .appearance import blend
            if use_original:
                # Ignore the manual gradient only for this paint, preserving preferences.
                paints.pop('bubble_in', None)
            if not layer:
                # Solid backdrops have no positional change. Keep Tk's original
                # shapes and avoid allocating any per-row images.
                incoming_color = blend(incoming_color, c['bg'], .1)
                if gradient := paints.get('bubble_in'):
                    tinted = tuple(blend(stop, c['bg'], .1) for stop in paint_colors(gradient))
                    paints['bubble_in'] = dict(gradient, start=tinted[0], end=tinted[-1], stops=tinted)
        bubble_palettes = {}
        for outgoing, key in ((True, 'bubble_out_color'), (False, 'bubble_in_color')):
            color = self.app.preferences.values.get(key) if use_bubbles else None
            if adaptive and not outgoing:
                # Preserve TeleGraph's palette where readable. A custom panel can
                # otherwise leave dark text on a dark, tinted wallpaper.
                from .color_gradients import _light, _rgb
                lo, hi = sorted((_light(_rgb(incoming_color)), _light(_rgb(c['text']))))
                if use_original or color or (hi + .05) / (lo + .05) < 4.5:
                    color = incoming_color
            if paint := paints.get('bubble_out' if outgoing else 'bubble_in'):
                ink = paint['ink']
                bubble_palettes[outgoing] = dict(c, text=ink, muted=ink, strong=ink,
                                                  selected=paint['start'], panel=paint['start'])
            elif color:
                rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
                linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
                ink = '#000000' if sum(a*b for a, b in zip(linear, (.2126,.7152,.0722))) > .179 else '#ffffff'
                bubble_palettes[outgoing] = dict(c, text=ink, muted=ink, strong=ink, selected=color, panel=color)
        from .desktop_saved import tag_titles
        for m,day_header,(first,last,tail) in zip(messages,headers,runs):
            author_gutter=0 if m.outgoing else gutter
            c = base_palette
            content,translation_key,translation_label=presentation(self.app,m)
            content=animated_content(self.app,content)
            from .expandable_text import presentation as quote_presentation, toggle, control_label
            content,quote_controls=quote_presentation(self.app,content)
            from .desktop_composition import author, open_quote, original as reply_source
            original=reply_source(self.app, m, by_id)
            accent=self.app.message_accent(m)
            quote_accent=self.app.message_accent(original) if original else accent
            selected=getattr(self.app,'message_selected',lambda _:False)(m.id)
            labels = tag_titles(self.app, m)
            source_signature = message_signature(m, self.app)
            rendered_signature = source_signature if content is m else message_signature(content, self.app)
            signature=(source_signature,rendered_signature,translation_key,translation_label,
                       message_signature(original, self.app),tuple(accent),tuple(quote_accent),selected,quote_controls,day_header,
                       authors,first,last,labels,tail,alignment)
            node=self._nodes.get(m.id)
            if node is not None and node['signature']==signature:
                delta=y-node['start']
                if delta:
                    self.move(f'message:{m.id}', 0, delta)
                    if swipe_tag == f'message:{m.id}':
                        self.move('swipe_hint', 0, delta)
                node['start']=y;self.locations[m.id]=y;y+=node['height']
                continue
            if node is not None:
                if swipe_tag == f'message:{m.id}' and y != node['start']:
                    self.move('swipe_hint', 0, y - node['start'])
                self.discard_node(m.id)
            self._bindings=[]
            plain=content.raw_text if content.raw_text is not None else content.text
            large=large_emoji(content) if values.get('large_emoji', True) and not values.get('ascii_text') else None
            bare=bool(large or m.media_kind=='sticker' and not plain)
            if bare:
                tail = 0
            m_time = message_time(m, getattr(self.app, 'preferences', None) and self.app.preferences.values)
            measured=max([measure_body(part) for part in plain.splitlines()]+[measure_small(author(m)),measure_small(m_time+' ✓✓'),90])+28
            if use_bubbles and plain.strip():
                # Room for the time and ticks after the last line, as in Telegram.
                measured=max(measured,measure_body(plain.splitlines()[-1])+measure_small(time_and_status(m_time,m))+46)
            if translation_key: measured=max(measured,measure_small(tr(translation_label))+28)
            if large:measured=max(measured,large[0]*large[1]+28)
            if m.media:
                proposed=media_bounds(m,max_width-author_gutter-4,False)[0]+4 if m.media_kind in ('image','video','sticker') else 280
                measured=max(measured,proposed)
            if labels:
                measured=max(measured,max(measure_small(label) for label in labels.values())+56)
            from .desktop_composition import web_preview
            from .advanced_features import feature_enabled
            preview = web_preview(m) if getattr(m,'webpage',None) and feature_enabled(self.app,'links') else None
            if preview: measured=max(measured,320)
            if m.reply_to_id: measured=max(measured,260)
            if getattr(m,'forward_from',''):
                measured=max(measured,measure_small(tr('Forwarded from {name}').format(name=self.app.text_display(m.forward_from,True)))+28)
            if type(getattr(m,'reply_markup',None)).__name__=='ReplyInlineMarkup': measured=max(measured,300)
            bw=min(max_width-author_gutter,measured) if use_bubbles else max_width
            tag=f'message:{m.id}'; x=(bubble_left(width,bw,m.outgoing)+author_gutter) if use_bubbles else 16; start=y; self.locations[m.id]=y
            if day_header:
                # Centred date pill before the first message of each day.
                label_item=self.create_text(width/2,y+5,text=day_header,anchor='n',font=small,fill=c['muted'],tags=(tag,'day_divider'))
                left_edge,top_edge,right_edge,bottom_edge=self.bbox(label_item)
                pill=self.rounded(left_edge-10,top_edge-3,right_edge-left_edge+20,bottom_edge-top_edge+6,c['panel'],(tag,'day_divider'))
                self.tag_raise(label_item,pill)
                y=bottom_edge+14
            bubble_top=y
            if m.outgoing in bubble_palettes and not bare:
                c = bubble_palettes[m.outgoing]
                accent = quote_accent = [c['text']]
            marker=('☑ ' if selected else '☐ ') if getattr(self.app,'selection_kind',None)=='messages' else ''
            name=self.app.text_display(author(m),True)
            if not authors or first or m.outgoing or marker or getattr(m,'via_username','') or getattr(m,'effect_id',''):
                sender_item=canvas_text(self,x+14,y+10,text=marker+name,anchor='nw',font=small,width=max(30,bw-28),fill=accent[0],tags=(tag,'sender_profile'))
                y=max(y+31,self.bbox(sender_item)[3]+10)
            else:
                y+=12  # Later messages of a run: Telegram shows the name only once.
            if getattr(m,'forward_from',''):
                # 5.1.1 (2): «Forwarded from X» under the name; a click opens the original (forward_origin.py).
                from . import forward_origin
                label=tr('Forwarded from {name}').format(name=self.app.text_display(m.forward_from,True))
                forward_item=canvas_text(self,x+14,y,text=label,anchor='nw',font=small,width=max(30,bw-28),fill=accent[0],tags=tag)
                self.interactive(forward_item,lambda item=m:forward_origin.open_origin(self.app,item))
                y=self.bbox(forward_item)[3]+6
            if m.reply_to_id:
                quote_y=y
                from .rich_preview import draw_line
                quote=(original.raw_text if original.raw_text is not None else original.text) if original else tr('Reply to message')+f' #{m.reply_to_id}'
                fragment = getattr(m, 'quote_text', '')
                draw_line(self,self.app,fragment or quote,() if fragment else getattr(original,'entities',()),x+14,y,bw-60,small,quote_accent[0],tags=tag,
                          prefix='↪ '+original.sender+' · ' if original else '↪ ',callback=lambda row=m:open_quote(self.app,row))
                y+=small.metrics('linespace')+12
                for index,color in enumerate(quote_accent[:3]): self.create_rectangle(x+5+index*2,quote_y,x+7+index*2,y-4,fill=color,outline='',tags=tag)
                if original and original.reply_icon_id:
                    icon=self.create_text(x+bw-35,quote_y,text='◇',anchor='nw',font=small,fill=quote_accent[0],tags=tag)
                    self.app.canvas_emoji(self,icon,original.reply_icon_id,epoch,22)
            from .desktop_composition import media_first
            if preview and m.caption_above:
                y = _draw_preview(self, preview, x, y, bw, small, c, tag)
            first_media = media_first(m)
            if first_media:
                y = _draw_media(self, m, x, y, bw, epoch, body, c, tag)
            px=x+14; left=px; right=x+bw-14
            aligned = Lines(tag, right, alignment) if alignment in ('center', 'right') else None
            body_size=large[0] if large else line
            message_font=(family,-body_size) if large else body
            measure_large=(lambda part:sum(body_size if not glyph.isspace() else body_size//3
                         for glyph in _clusters(part))) if large else measure_body
            from .advanced_features import feature_enabled
            for text,url,doc in rich_runs(content,feature_enabled(self.app,'links')):
                if doc:
                    if px+body_size>right and px>left: px=left; y+=body_size
                    item_tags = aligned.tags(y, px + body_size) if aligned else tag
                    item=self.create_text(px,y,text='◇',anchor='nw',fill=c['text'],font=body,tags=item_tags)
                    play=effect_trigger(self.app,self,item,m,large[2],canvas=True) if large and large[2] else None
                    self.interactive(item,play or (lambda d=doc:self.app.show_document_pack(d)))
                    self.app.canvas_emoji(self,item,doc,epoch,body_size); px+=body_size; continue
                action = url if isinstance(url, tuple) else None
                if action and action[0] == 'date':
                    watch_relative_date(self.app, action[1])
                    text = format_date_label(action[1], text)
                block = action and action[0] == 'pre'
                mono = action and action[0] in ('pre', 'code')
                if block:
                    if px > left: y += line
                    title = action[1] or tr('Code')
                    if not m.protected: title += ' [' + tr('Copy') + ']'
                    header,px,y=layout_text_run(title,left,y,left,right,line,measure_small)
                    for tx,ty,part in header:
                        item_tags = aligned.tags(ty, tx + measure_small(part)) if aligned else tag
                        item=canvas_text(self,tx,ty,text=part,anchor='nw',fill=c['muted'],font=small,tags=item_tags)
                        if not m.protected: self.interactive(item,lambda row=m,part=text:code_copy(self.app,row,part))
                    px=left; y+=line
                if mono:
                    if code_font is None:
                        code_font = font.nametofont('TkFixedFont', root=self)
                        measure_code = cached_measure(code_font)
                    chunks,px,y=layout_text_run(text,px,y,left,right,line,measure_code)
                elif large or break_mode=='auto':chunks,px,y=layout_text_run(text,px,y,left,right,body_size,measure_large)
                else:chunks,px,y=break_layout(text,px,y,left,right,line,measure_body,break_mode,break_language)
                for tx,ty,chunk in chunks:
                    item_tags = aligned.tags(ty, tx + (measure_code if mono else measure_large)(chunk)) if aligned else tag
                    item=canvas_text(self,tx,ty,text=chunk,anchor='nw',fill=c['text'],font=code_font if mono else message_font,tags=item_tags)
                    if large and large[2]:
                        play=effect_trigger(self.app,self,item,m,large[2],canvas=True)
                        if play:self.interactive(item,play)
                    if url and not mono:
                        self.itemconfigure(item,font=(family,body.cget('size'),'underline'))
                        if action:
                            from .desktop_modern import date_actions
                            self.interactive(item,lambda row=m,value=action[1]:date_actions(self.app,row,value))
                        else: self.interactive(item,lambda u=url:self.app.open_link(u))
                if block: px=left; y+=line
            text_line_y,text_end_x=y,aligned.place(self, y, px) if aligned else px
            if plain or not m.media:y+=body_size+5
            after_text_y=y
            for offset,expanded in quote_controls:
                item=canvas_text(self,x+14,y,text=control_label(expanded),anchor='nw',font=(family,10,'underline'),fill=c['text'],tags=tag)
                self.interactive(item,lambda ident=m.id,value=offset,scope=(self.app.ui_account,self.app.active):toggle(self.app,ident,value,scope))
                y+=small.metrics('linespace')+8
            if preview and not m.caption_above:
                y = _draw_preview(self, preview, x, y, bw, small, c, tag)
            if m.media and not first_media:
                y = _draw_media(self, m, x, y, bw, epoch, body, c, tag)
            if translation_key:
                item=canvas_text(self,x+14,y,text=tr(translation_label),anchor='nw',font=(family,10,'underline'),width=max(30,bw-28),fill=c['text'],tags=tag)
                self.interactive(item,lambda key=translation_key:toggle_original(self.app,key))
                y=self.bbox(item)[3]+8
            if getattr(m, 'comments_count', None) is not None:
                item=canvas_text(self,x+14,y,text=f'💬 {m.comments_count}',anchor='nw',font=small,fill=c['text'],tags=tag)
                self.interactive(item,lambda msg=m:self.app.open_comments(msg))
                y+=26
            for value,count,chosen in getattr(m,'reactions',()):
                custom=isinstance(value,int)
                suffix = labels.get(str(value))
                caption = '' if custom else value
                caption += ' ' + suffix if suffix is not None else f' {count}'+(' ✓' if chosen else '')
                item=canvas_text(self,x+14+(18 if custom else 0),y,text=caption,anchor='nw',
                                 width=max(32,bw-50) if suffix is not None else 0,fill=c['text'],font=small,tags=tag)
                self.addtag_withtag(f'reaction:{m.id}', item)
                action=lambda msg=m,v=value:self.app.send_reaction(msg,v)
                self.interactive(item,action)
                if custom:
                    icon=self.create_text(x+14,y,text='◇',anchor='nw',fill=c['text'],font=small,tags=tag)
                    self.interactive(icon,action)
                    self.app.canvas_emoji(self,icon,value,epoch,18)
                bounds = self.bbox(item) if suffix is not None else None
                y = max(y+24, bounds[3]+4) if bounds else y+24
            stamp=time_and_status(m_time,m)
            if use_bubbles and not bare and y==after_text_y and plain.strip() and text_end_x+measure_small(stamp)+18<=x+bw-12:
                # Telegram: time and ticks share the last text line when they fit.
                canvas_text(self,x+bw-12,text_line_y+max(0,line-3-small.metrics('linespace')),text=stamp,anchor='ne',font=small,fill=c['muted'],tags=tag)
                y+=6
            else:
                canvas_text(self,x+bw-12,y,text=stamp,anchor='ne',font=small,fill=c['muted'],tags=tag)
                y+=27
            incoming = None
            if use_bubbles and not bare or selected:
                paint = None if bare else paints.get('bubble_out' if m.outgoing else 'bubble_in')
                if layer and not m.outgoing and not bare:
                    # Beneath the content and above the normal fill, so a missing
                    # or still loading wallpaper leaves the regular bubble intact.
                    item = self.create_image(x, bubble_top, anchor='nw', tags=tag)
                    self.tag_lower(item)
                    colors = paint_colors(paint) if paint else (incoming_color, None)
                    incoming = item, bubble_top-start, x, bw, y-bubble_top, colors, selected
                if selected or not paint:
                    fill = '' if paint else c['selected'] if m.outgoing else c['panel']
                    if adaptive and not layer and not paint and not m.outgoing and not bare:
                        fill = incoming_color
                    bg=self.rounded(x,bubble_top,bw,y-bubble_top,fill,tag,tail); self.tag_lower(bg)
                    if selected:self.itemconfigure(bg,outline=c['text'],width=2)
                if paint:
                    gradient_surface(self,x,bubble_top,bw,y-bubble_top,paint,values.get('bubble_radius',0),tag,tail,
                                     animate=moving(values, 'bubble_out' if m.outgoing else 'bubble_in'))
            if authors and last and not m.outgoing and m.sender_id is not None:
                picture=self.create_image(x-author_gutter+4,y-AUTHOR_AVATAR,anchor='nw',tags=(tag,'sender_profile'))
                self.sender_avatar(picture,m,epoch)
            if type(getattr(m,'reply_markup',None)).__name__=='ReplyInlineMarkup':
                from .desktop_bot_buttons import paint_buttons
                y=paint_buttons(self,self.app,m,x,y+4,bw,tag,self.interactive)
            y+=self.app.preferences.values.get('bubble_gap',14)
            slide = vars(self).get('_tg_slide')
            if slide is not None:
                slide.join(f'message:{m.id}')
            if vars(self).get('_swipe_tag') == f'message:{m.id}' and self._swipe_offset:
                self.move(self._swipe_tag, self._swipe_offset, 0)
            self._nodes[m.id]={'signature':signature,'start':start,'height':y-start,
                              'bindings':self._bindings,'photos':[]}
            if tail:
                self._nodes[m.id]['tail'] = tail
            if incoming:
                self._nodes[m.id]['incoming'] = incoming
        self._bindings=[binding for node in self._nodes.values() for binding in node['bindings']]
        self.configure(scrollregion=(0,0,width,max(y,self.winfo_height())))
        if layer:
            self._incoming.layout(self)
        self.app.draw_bubble_wallpaper(self)
        if follow or (anchor is not None and anchor[0] is None):self.yview_moveto(1)
        elif anchor is not None and anchor[0] in self.locations:
            # The message being read stays where it was, whatever was added,
            # removed or re-measured above or below it.
            total=max(1,max(y,self.winfo_height()))
            self.yview_moveto(max(0,self.locations[anchor[0]]+anchor[1])/total)
        else:self.yview_moveto(previous)
        if layer:
            self._incoming.update(self)
    def reading_anchor(self):
        """(id, offset) of the message at the top; (None, 0) at the very end."""
        try:
            if not self.locations:return None
            first, last = self.yview()
            if float(last) >= 1.0 and float(first) > 0:return (None,0)
            top=self.canvasy(0)
            ident=max((ident for ident,start in self.locations.items() if start<=top+1),
                      key=lambda ident:self.locations[ident],default=None)
            if ident is None:return None
            return (ident,top-self.locations[ident])
        except (tk.TclError,ValueError):
            return None
    def jump(self,ident):
        if ident not in self.locations: return False
        total=float(self.cget('scrollregion').split()[-1]); self.yview_moveto(max(0,self.locations[ident]-20)/max(1,total)); return True
