"""Regressions for late account results, interrupted I/O and protected message menus."""
import unittest
from concurrent.futures import Future
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.backend import Chat, Message
from tg_ascii.desktop import Desktop
from tg_ascii.desktop_stories import StoriesTab
from tg_ascii.interface_windows import LinkedChatWindow
from telethon import types

class Worker:
    def __init__(self):
        self.queue = []
    def submit(self, op, done, failed):
        f = Future()
        self.queue.append((op,done,failed,f))
        return f
    async def finish(self, index=0):
        op,done,failed,f = self.queue.pop(index)
        value = await op
        f.set_result(value)
        done(value)

class Service:
    def __init__(self):
        self.current='a'
        self.entries={'a':{},'b':{}}
        self.services = {key:NS(backend=NS(resolve_chat=AsyncMock(return_value=Chat(88,'Nombre visible solo en '+key)),
                                      mark_read=AsyncMock(),forum_mark_read=AsyncMock(),read_discussion=AsyncMock()))
                         for key in self.entries}
    @property
    def backend(self): return self.services[self.current].backend
    async def prepare_switch(self,key): return key,'ready'
    def persist(self): pass

def desktop():
    a = object.__new__(Desktop)
    a.worker, a.service, a.ui_account, a.stage = Worker(), Service(), 'a', 'ready'
    a.busy = a.demo = a.closed = a.closing = False
    a._linked_owner = None
    a.root = Mock(_context_menu=None)
    a.chats, a.popups, a.messages = [], [], []
    a.drafts, a.account_states, a.account_unread = {}, {}, {}
    a.active = a.attachment = None
    for name in ('status','login_stage','cancel_qr','save_custom_draft','update_controls','notebook',
                 'chat_page','search','folder_picker','render_chats','chat_list','choose_chat'):
        setattr(a,name,Mock())
    return a

async def navigation(route, change):
    a=desktop()
    if route=='nuevo':
        with patch('tg_ascii.desktop_features.simpledialog.askstring',return_value='@ficticio'):
            a.new_chat()
    elif route=='historias':
        tab=object.__new__(StoriesTab)
        tab.app, tab.selected = a, lambda:({'peer':88},{'id':5})
        tab.open_chat()
    else:
        a.service.backend.inspect_invite=AsyncMock(return_value=types.ChatInviteAlready(types.ChatEmpty(id=88)))
        a.invite_dialog('prueba')
        await a.worker.finish()
    assert a.busy
    delay,grace=a.root.after.call_args.args
    grace()
    assert not a.busy
    if change:
        a.switch_account('b')
        await a.worker.finish(1)
        assert a.ui_account==a.service.current=='b'
    await a.worker.finish()
    while a.worker.queue: await a.worker.finish()
    return dict(ruta=route,gracia_ms=delay,actual=a.ui_account,chats=[c.name for c in a.chats],aperturas=a.choose_chat.call_count)

def visibility(a):
    a.messages=[Message(11,'fixture','visible',''),Message(12,'fixture','abajo','')]
    a.preferences=NS(values={'bubbles':True})
    a._canvas_chat_view=True
    a.bubble_view=NS(winfo_ismapped=lambda:True, winfo_height=lambda:400,winfo_width=lambda:400,canvasy=lambda y:y,
                        find_overlapping=lambda *args:[3], gettags=lambda item:('message:11',),yview=lambda:(0,.5))

async def reading(surface,lock):
    a=desktop()
    backend=a.service.backend
    if surface in ('principal','secundaria'):
        visibility(a)
        a.active, a.chats=8,[Chat(8,'Ficción')]
        a._chat_only=True
        a.root.focus_displayof.return_value=a.root
        a.root.winfo_toplevel.return_value=a.root
        owner = a if surface=='principal' else desktop()
        if surface=='secundaria': a._linked_owner=owner
        a.acknowledge_visible()
        if lock:
            owner._app_locked=True
            a.root.winfo_viewable.return_value=False
    else:
        owner = a
        w=object.__new__(LinkedChatWindow)
        w.app,w.backend,w.account,w.peer=a,backend,'a',8
        w.pending,w.closed,w.read_pending,w.read_max=set(),False,False,0
        w.window=Mock()
        w.window.focus_displayof.return_value=w.window
        visibility(w)
        if surface=='foro': w.topic_id=9
        if surface=='comentarios': w.thread_id=10
        w.acknowledge()
        if lock:
            owner._app_locked=True
            w.window.winfo_viewable.return_value=False
    assert len(a.worker.queue)==1
    await a.worker.finish()
    return dict(vista=surface,bloqueada=lock,lecturas={method:[list(c.args) for c in getattr(backend,method).await_args_list]
                for method in ('mark_read','forum_mark_read','read_discussion') if getattr(backend,method).await_count})

from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from tg_ascii.messaging_features import MessagingFeatures
from tg_ascii.media_gallery import MediaGallery, GalleryItem
from tg_ascii.desktop_downloads import DownloadCenter
from tg_ascii.drafts import DraftStore, DraftManager
from tg_ascii.outbox import Outbox, transient

async def pages(services):
    a=desktop()
    backend=a.service.backend
    backend.older_messages=MessagingFeatures.older_messages.__get__(backend)
    backend.resolve_missing_senders=AsyncMock()
    backend.message=lambda m:Message(m.id,'fixture','visible','')
    a.active=8
    a.messages=[Message(101,'fixture','top','')]
    a.render_messages=Mock()
    data=[types.MessageService(id=i,peer_id=types.PeerUser(8),action=types.MessageActionPinMessage()) if i>100-services
          else types.Message(id=i,peer_id=types.PeerUser(8),message='mensaje') for i in range(100,0,-1)]
    async def get_messages(peer,limit,offset_id):
        return [r for r in data if r.id<offset_id][:limit]
    backend.client=NS(get_messages=AsyncMock(side_effect=get_messages))
    for _ in range(3):
        a.load_older()
        if a.worker.queue: await a.worker.finish()
    return dict(servicios=services,pedidos=[c.kwargs['offset_id'] for c in backend.client.get_messages.await_args_list],
                visibles=len(a.messages),menor=min(m.id for m in a.messages),fin=getattr(a,'_oldest_loaded',None))

async def saving(surface):
    with TemporaryDirectory() as temp:
        a=desktop()
        a.show_error=Mock()
        original=Path(temp,'fuente.jpg')
        original.write_bytes(b'nuevo')
        target=Path(temp,'destino.jpg')
        target.write_bytes(b'anterior')
        calling=threading.get_ident()
        observations=[]
        def full(source,destination):
            observations.append(dict(mismo_hilo=calling==threading.get_ident(),es_destino=Path(destination)==target))
            Path(destination).write_bytes(Path(source).read_bytes()[:1])
            raise OSError(28,'Disco lleno')
        with patch('tg_ascii.app_dialogs.filedialog.asksaveasfilename',return_value=str(target)),patch('shutil.copyfile',side_effect=full):
            if surface=='galeria':
                g=object.__new__(MediaGallery)
                g.path,g.window,g.original,g.profile=original,Mock(),True,False
                g.item=GalleryItem(31,None,filename='fuente.jpg')
                g.valid=lambda:True
                g.requests=NS(submit=lambda key,op,done,fail,**kw:a.worker.submit(op,done,fail))
                g.failed=a.show_error
                g.save()
            elif surface=='perfil':
                with patch('tg_ascii.media_viewer.show_image',return_value=Mock()),patch('tg_ascii.menu_style.uses_system',return_value=False),patch('tg_ascii.desktop_actions.ttk.Button') as button:
                    a.full_profile_photo(original,'perfil')
                    button.call_args.kwargs['command']()
            elif surface=='audio':
                a.audio_jobs=[]
                a.dialog=Mock(return_value=(Mock(),Mock()))
                with patch('tg_ascii.desktop_tools.tk.StringVar'),patch('tg_ascii.desktop_tools.ttk.Label'),patch('tg_ascii.desktop_tools.ttk.Button') as button:
                    a.audio_dialog(original,sending=False,filename='test.ogg')
                    button.call_args.kwargs['command']()
            else:
                center=object.__new__(DownloadCenter)
                center.window,center.app=Mock(),a
                center.save_as(NS(valid=lambda:True,path=original,name='fuente.jpg'))
            while a.worker.queue:
                op,done,fail,f=a.worker.queue.pop(0)
                try: result=await op
                except OSError as exc: fail(exc)
                else: done(result)
        assert observations and a.show_error.call_count==1
        return dict(ruta=surface,destino=target.read_text(encoding='utf-8'),**observations[0])

async def attachment(kind):
    from PIL import Image
    folder=TemporaryDirectory()
    with TemporaryDirectory() as temp, folder as clipboard:
        a=desktop()
        a.service.root=Path(temp)
        a.active=8
        a.outbox=Outbox(a)
        a.draft_manager=DraftManager(a,DraftStore(Path(temp)))
        a.editor=Mock()
        a.editor.get.return_value=''
        a.update_reply=a.update_attachment=a.stop_typing=Mock()
        a.snapshot_custom=a.snapshot_formats=lambda:[]
        a.worker.stop=Mock()
        a.preview_dir=Path(clipboard)
        a.media_temps=[folder]
        a.dropped_files=Mock()
        with patch('PIL.ImageGrab.grabclipboard',return_value=Image.new('RGB',(3,3),'red')):
            a.paste_clipboard_files()
            await a.worker.finish()
        path=Path(a.dropped_files.call_args.args[0][0])
        if kind=='externo':
            path=path.rename(Path(temp,'elegido.png'))
        a.attachment=path
        a.draft_manager.snapshot()
        a.draft_manager.store.flush()
        saved=Path(a.draft_manager.store.get('a',8)['files'][0])
        if kind=='restaurado':
            a.attachment=path=saved
        assert path.is_file() and saved.is_file()
        payload=path.read_bytes()
        # Simula ausencia de backend durante la aceptación. Ningún envío real.
        a.service.services['a'].backend=None
        a.queue_send('a',8,'',[path],[],[])
        assert a.outbox.items[0].paths and a.attachment is None
        a.closing=True
        a.draft_manager.capture_close()
        await a.draft_manager.flush_close()
        before=path.is_file()
        a.finish_close(None)
        restored=Outbox(a)
        reloaded=restored.items[0]
        assert Path(reloaded.paths[0]).is_file()
        restored.remove(reloaded)
        assert Path(reloaded.paths[0]).is_file() == (kind == 'externo')
        if Path(reloaded.paths[0]).is_file(): assert Path(reloaded.paths[0]).read_bytes()==payload
        return dict(tipo=kind,antes_de_limpiar=before,
                    respaldo_disponible=saved.is_file(),estado=reloaded.state,ids_estables=reloaded.random_ids==a.outbox.items[0].random_ids,
                    ausencia_transitoria=transient(FileNotFoundError()))

def history_setup():
    a=desktop()
    a.active=8
    a._history_request_token=object()
    a.chats=[Chat(8,'chat')]
    a.editor=Mock()
    a.editor.get.return_value=''
    a.render_messages=a.request_message_render=a.advanced_media_changed=Mock()
    a.restore_draft=a.adapt_chat_layout=Mock()
    a._jumped=True
    a.messages=[Message(104,'testigo','conservar','')]
    a.history=Mock()
    a.history.yview.return_value=(0.8,1)
    return a

async def late(route):
    a=history_setup()
    original=[Message(102,'fixture','borrar',''),Message(103,'fixture','anterior','')]
    backend=a.service.backend
    backend.history=backend.older_messages=AsyncMock(return_value=original)
    if route=='anterior':
        a.load_older()
    elif route=='ultimo':
        a.messages=[Message(1,'fixture','zona antigua','')]
        a.latest_messages()
    else:
        a.messages=original+a.messages
        a.refresh_open_history('a',8)
    a.account_change(('a','edit',(8,Message(103,'fixture','nuevo',''))))
    a.account_change(('a','delete',(8,[102])))
    before=[m.text for m in a.messages]
    await a.worker.finish()
    return dict(ruta=route,antes=before,tras_respuesta=[m.text for m in a.messages])

async def stale_jump():
    a=history_setup()
    backend=a.service.backend
    backend.history=AsyncMock(return_value=[Message(900,'fixture','ultimo','')])
    backend.client=NS(get_entity=AsyncMock(return_value=types.User(id=8,first_name='sintetico')))
    backend.message_context=AsyncMock(return_value=[Message(45,'fixture','nueva busqueda','')])
    a.latest_messages()
    a.root.after.call_args.args[1]()
    a.jump_loaded=Mock(return_value=False)
    with patch('tg_ascii.desktop_forums.forum_jump',return_value=False),patch('tg_ascii.desktop_saved.leave_browser'),patch('tg_ascii.desktop_saved.sync_browser'):
        a.jump_message(45,8)
        await a.worker.finish(1)
    before=[m.id for m in a.messages]
    await a.worker.finish()
    return dict(antes=before,tras_respuesta=[m.id for m in a.messages],modo_salto=a._jumped)

async def pending_edit(conflict):
    from tg_ascii.outbox import Pending
    with TemporaryDirectory() as root:
        a=desktop()
        a.service.root=Path(root)
        a.service.services['a'].backend=None
        a.outbox=Outbox(a)
        a.active=8
        a.update_attachment=a.update_reply=Mock()
        a.media_temps=[]
        a.snapshot_formats=a.snapshot_custom=lambda:[]
        a.draft_manager=DraftManager(a,DraftStore(Path(root)))
        a.editor=Mock()
        a.editor.get.return_value='nuevo' if conflict else ''
        def insert(pos,text):
            a.editor.get.return_value+=text
        a.editor.insert.side_effect=insert
        p1,p2=(Path(root,name) for name in ('anterior.jpg','nuevo.jpg'))
        p1.write_bytes(b'1')
        p2.write_bytes(b'2')
        a.attachment=p2 if conflict else None
        item=Pending(account='a',peer=8,text='anterior',paths=[str(p1)],reply_to=77,state='failed')
        a.outbox.add(item)
        try:
            a.edit_pending(item)
        except NameError as exc:
            return dict(otro_adjunto=conflict,excepcion=str(exc),cola_recargada=len(Outbox(a).items))
        while a.worker.queue: await a.worker.finish()
        return dict(otro_adjunto=conflict,cola_recargada=len(Outbox(a).items),
                    editor=a.editor.insert.call_args.args[1] if a.editor.insert.called else None,archivo=a.attachment.name if a.attachment else None,
                    respuesta=getattr(a,'reply_drafts',{}).get(('a',8)))

async def stale_export(same_path):
    import queue
    from tg_ascii.desktop_downloads import enqueue, DownloadQueue
    a=desktop()
    a.worker.events=queue.SimpleQueue()
    center=object.__new__(DownloadCenter)
    center.window,center.app,center.queue=Mock(),a,DownloadQueue(a.worker)
    center.has_indicator=lambda: True
    center.update_indicator=Mock()
    a._download_center=center
    async def download(data, path, **kwargs):
        path.write_text(data, encoding='utf-8')
        return path
    a.service.backend.download_media=download
    with TemporaryDirectory() as root:
        jobs=[]
        for i in ('antes','despues'):
            path=Path(root,'misma.bin' if same_path else (i+'.bin'))
            m=Message(44+len(jobs),'fixture','','',filename=i+'.bin',media=i)
            a.service.backend.media_message=AsyncMock(return_value=m)
            job=enqueue(a,m,8,path)
            await a.worker.finish()
            callback,data=a.worker.events.get_nowait()
            callback(data)
            assert job.state=='done' and path.read_text(encoding='utf-8')==i
            jobs.append(job)
        with patch('tg_ascii.app_dialogs.messagebox.askyesno',return_value=True) as question:
            center.confirm_delete(jobs[0])
        return dict(misma_ruta=same_path,pregunta=question.call_args.args[1] if question.called else None,
                    segundo=jobs[1].state,existe_segundo=path.exists())

def stale_copy(view,change):
    from tg_ascii.i18n import tr
    from tg_ascii.action_menus import action_text
    a=history_setup()
    m=Message(33,'autor','primero','')
    a.messages=[m]
    if view=='principal':
        a.show_message_menu=Mock()
        a.message_tool_kinds=a.advanced_message_actions=Mock(return_value=[])
        with patch('tg_ascii.chat_capabilities.chat_capabilities',return_value=NS(kind='user',allows_message=lambda *args:False)),patch('tg_ascii.desktop_composition.message_entries',return_value=[]):
            a.message_actions(m)
        entries=a.show_message_menu.call_args.args[1]
        host,widget=a,a.root
    else:
        host=object.__new__(LinkedChatWindow)
        host.app,host.backend,host.account,host.peer=a,a.service.backend,'a',8
        host.closed=False
        host.window=widget=Mock()
        host.messages=[m]
        with patch('tg_ascii.app_dialogs.popup_menu') as menu,patch('tg_ascii.desktop_composition.message_entries',return_value=[]),patch('tg_ascii.desktop_cloud.capabilities'),patch('tg_ascii.advanced_features.feature_enabled',return_value=False):
            host.message_actions(m)
        entries=menu.call_args.args[1]
    copy=next(entry[1] for entry in entries if entry[0] in (tr('Copy text'),action_text('copy')))
    if change=='chat': a.chats[0].protected=True
    if change=='fila': host.messages=[Message(33,'autor','actual','',protected=True)]
    if change=='borrado': host.messages=[]
    copy()
    return dict(vista=view,cambio=change,texto=widget.clipboard_append.call_args.args[0] if widget.clipboard_append.called else None)

async def cold(fail):
    from tg_ascii.desktop_story_shelf import StoryShelf
    a=desktop()
    s=object.__new__(StoryShelf)
    s.app,s.backend,s.header,s.pending,s.loaded=a,a.service.backend,True,None,0
    s.valid=lambda:True
    s.backend.client=NS()
    s.show=Mock()
    counts=[]
    with patch('tg_ascii.desktop_stories.can_watch_live',return_value=False),patch('tg_ascii.desktop_story_shelf.story_index',new=AsyncMock(side_effect=[ConnectionError('corte') if fail else [],[]])) as index:
        for clock in (1000,1015,1179,1180):
            with patch('tg_ascii.desktop_story_shelf.time',new=NS(monotonic=lambda:clock)):
                s.sync()
                if a.worker.queue:
                    op,done,failed,f=a.worker.queue.pop()
                    try: data=await op
                    except ConnectionError as exc: failed(exc)
                    else: done(data)
            counts.append(index.await_count)
    return dict(corte_al_inicio=fail,consultas_0_15_179_180=counts,respuestas_validas=s.show.call_count)


class DesktopCrossTests(unittest.IsolatedAsyncioTestCase):
    async def test_resolve_after_account_switch(self):
        for route in ('nuevo', 'historias', 'invitacion'):
            for changed in (False, True):
                with self.subTest(route=route, changed=changed):
                    result = await navigation(route, changed)
                    self.assertEqual(len(result['chats']), int(not changed))
                    self.assertEqual(result['aperturas'], int(not changed))

    async def test_locked_owner_blocks_delayed_reads(self):
        for surface in ('principal', 'secundaria', 'chat', 'foro', 'comentarios'):
            for lock in (False, True):
                with self.subTest(surface=surface, lock=lock):
                    result = await reading(surface, lock)
                    self.assertEqual(bool(result['lecturas']), not lock)

    async def test_service_messages_do_not_stop_pagination(self):
        for count in (1, 60):
            result = await pages(count)
            self.assertEqual(result['pedidos'], [101, 41, 1])
            self.assertEqual(result['visibles'], 101)

    async def test_save_failure_never_clobbers_destination(self):
        for surface in ('descargas', 'galeria', 'perfil', 'audio'):
            with self.subTest(surface=surface):
                result = await saving(surface)
                self.assertEqual(result['destino'], 'anterior')
                self.assertFalse(result['mismo_hilo'] or result['es_destino'])

    async def test_attachment_survives_preview_and_draft_deletion(self):
        for kind in ('externo', 'portapapeles', 'restaurado'):
            with self.subTest(kind=kind):
                result = await attachment(kind)
                self.assertTrue(result['ids_estables'])
                self.assertFalse(result['ausencia_transitoria'])

    async def test_late_page_cannot_undo_live_edit_or_deletion(self):
        for route in ('anterior', 'ultimo', 'refresco'):
            with self.subTest(route=route):
                result = await late(route)
                expected = ['nuevo'] if route == 'ultimo' else ['nuevo', 'conservar']
                self.assertEqual(result['tras_respuesta'], expected)

    async def test_late_latest_page_preserves_search_jump(self):
        result = await stale_jump()
        self.assertEqual(result['tras_respuesta'], [45])
        self.assertTrue(result['modo_salto'])

    async def test_pending_edit_recovers_reply_and_preserves_conflicting_draft(self):
        accepted = await pending_edit(False)
        self.assertEqual((accepted['respuesta'], accepted['archivo'], accepted['editor']), (77, 'anterior.jpg', 'anterior'))
        self.assertEqual(accepted['cola_recargada'], 0)
        kept = await pending_edit(True)
        self.assertIsNone(kept['editor'])
        self.assertEqual(kept['cola_recargada'], 1)
        self.assertEqual(kept['archivo'], 'nuevo.jpg')

    async def test_old_download_cannot_delete_replacement(self):
        for duplicate in (True, False):
            result = await stale_export(duplicate)
            self.assertTrue(result['existe_segundo'])
            self.assertEqual(bool(result['pregunta']), not duplicate)

    def test_copy_never_uses_an_obsolete_or_protected_row(self):
        for view in ('principal', 'vinculada'):
            for change in ('ninguno','chat','fila','borrado'):
                with self.subTest(view=view, change=change):
                    result = stale_copy(view, change)
                    self.assertEqual(result['texto'], 'primero' if change == 'ninguno' else None)

    async def test_failed_story_fetch_does_not_cache_empty_result(self):
        self.assertEqual((await cold(True))['consultas_0_15_179_180'], [1, 2, 2, 2])
        self.assertEqual((await cold(False))['consultas_0_15_179_180'], [1, 1, 1, 2])

    async def test_failed_outbox_persistence_rolls_back_only_owned_copy(self):
        from tg_ascii.outbox import Pending
        with TemporaryDirectory() as root, TemporaryDirectory() as clipboard:
            a = desktop()
            a.service.root = Path(root)
            a.service.services['a'].backend = None
            a.media_temps = [NS(name=clipboard)]
            box = Outbox(a)
            source = Path(clipboard) / 'picture.png'
            source.write_bytes(b'picture')
            item = Pending(account='a', peer=8, paths=[str(source)])
            with patch.object(box, 'save', side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    box.add(item)
            self.assertEqual(source.read_bytes(), b'picture')
            self.assertEqual(item.paths, [str(source)])
            self.assertEqual(box.items, [])
            self.assertFalse(list(Path(root).rglob('*.png')))

    async def test_edited_queued_attachment_retained_until_draft_commit(self):
        from tg_ascii.outbox import Pending
        with TemporaryDirectory() as root, TemporaryDirectory() as clipboard:
            a = desktop()
            a.active = 8
            a.service.root = Path(root)
            a.service.services['a'].backend = None
            a.media_temps = [NS(name=clipboard)]
            a.outbox = Outbox(a)
            a.draft_manager = DraftManager(a, DraftStore(Path(root)))
            source = Path(clipboard) / 'picture.png'
            source.write_bytes(b'picture')
            item = Pending(account='a', peer=8, paths=[str(source)], reply_to=77, state='failed')
            a.outbox.add(item)
            source.unlink()
            a.editor = Mock()
            a.editor.get.return_value = ''
            a.update_attachment = Mock()
            a.snapshot_custom = a.snapshot_formats = lambda: []
            a.edit_pending(item)
            self.assertEqual(len(Outbox(a).items), 1)
            await a.worker.finish()
            self.assertFalse(Outbox(a).items)
            self.assertFalse(Path(item.paths[0]).exists())
            draft = DraftStore(Path(root)).get('a', 8)
            self.assertEqual(draft['reply'], 77)
            self.assertEqual(Path(draft['files'][0]).read_bytes(), b'picture')

    def test_file_replaced_during_delete_prompt_is_not_removed(self):
        from tg_ascii.desktop_downloads import Download, DownloadQueue, file_identity
        with TemporaryDirectory() as root:
            target = Path(root) / 'target.bin'
            target.write_bytes(b'first')
            job = Download(('a',), 'first.bin', None, lambda: True, path=target, state='done')
            job.saved_identity = file_identity(target)
            center = object.__new__(DownloadCenter)
            center.window, center.queue = Mock(), DownloadQueue(Worker())
            center.queue.jobs.append(job)
            def replace(*args, **kwargs):
                target.write_bytes(b'replacement')
                return True
            with patch('tg_ascii.app_dialogs.messagebox.askyesno', side_effect=replace):
                center.confirm_delete(job)
            self.assertEqual(target.read_bytes(), b'replacement')
