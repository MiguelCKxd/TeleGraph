"""Synthetic files, a fake Telethon client, and a hidden editor. No hardware/network."""
import asyncio
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image
from telethon import functions as f, types as t
from tg_ascii import desktop_story_editor as editor
from tg_ascii import desktop_story_session as session
from tg_ascii import desktop_story_media as media
from tg_ascii.desktop_story_camera import Capture

try:
    import av
except ImportError:
    av = None


class Client:
    def __init__(self):
        self.sent, self.slots = [], 4
        self.get_peer_id = AsyncMock(return_value=22)
        self.add_event_handler = Mock()
        self.remove_event_handler = Mock()
        self.handle = t.InputGroupCall(85, 333)
        self.active = t.GroupCall(85, 333, 3, 0, 1, rtmp_stream=True, messages_enabled=True, send_paid_messages_stars=7)
        self.control_calls = []
        self.upload_file = AsyncMock(return_value=t.InputFile(1, 1, 'photo.jpg', ''))
        self.get_input_entity = AsyncMock(side_effect=lambda i: t.InputPeerUser(i, 2))

    async def __call__(self, request):
        if isinstance(request, f.stories.GetChatsToSendRequest):
            return NS(chats=[])
        if isinstance(request, f.stories.GetAlbumsRequest):
            return NS(albums=[NS(id=3, title='Synthetic')])
        if isinstance(request, f.stories.CanSendStoryRequest):
            return NS(count_remains=self.slots)
        if isinstance(request, f.stories.SendStoryRequest):
            self.sent.append(request)
            return True
        if isinstance(request, f.phone.GetGroupCallStreamRtmpUrlRequest):
            assert request.live_story
            return NS(url='rtmps://example.invalid', key='synthetic-key')
        self.control_calls.append(request)
        if isinstance(request, f.stories.GetPeerStoriesRequest):
            return NS(stories=NS(stories=[NS(media=t.MessageMediaVideoStream(self.handle))]))
        if isinstance(request, f.phone.GetGroupCallRequest):
            return NS(call=self.active)
        if isinstance(request, f.phone.DiscardGroupCallRequest):
            return True
        raise AssertionError(type(request))


def app():
    backend = NS(client=Client(), premium_enabled=AsyncMock(return_value=True), app_config=AsyncMock(return_value={}),
                 contacts=AsyncMock(return_value=[t.User(5, first_name='QA'), t.User(6, bot=True)]))
    return NS(ui_account='qa', service=NS(backend=backend), status=Mock(), load_stories=Mock())


class SessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.owner = app()
        self.session = session.StorySession(self.owner)
        self.client = self.session.backend.client

    async def test_publish_selected_and_real_request_with_no_network(self):
        self.assertEqual(await self.session.contacts(), {5: 'QA'})
        self.assertEqual((await self.session.options(0))['albums'], {3: 'Synthetic'})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'photo.png'
            Image.new('RGB', (32, 54)).save(path)
            source, _ = media.open_media(path)
            progress = session.Progress()
            options = dict(peer=0, include=[5], noforwards=True, albums=[3], period=21600,
                           entities=editor.caption_options('🐈', 'bold'))
            await self.session.publish(source, [media.Part()], '🐈', 'selected', options, progress)
            self.assertEqual(progress, session.Progress(1))
        request, = self.client.sent
        self.assertIsInstance(request.privacy_rules[0], t.InputPrivacyValueAllowUsers)
        self.assertIsInstance(request.privacy_rules[-1], t.InputPrivacyValueDisallowAll)
        self.assertEqual(request.privacy_rules[0].users[0].user_id, 5)
        self.assertEqual(request.entities[0].length, 2)
        self.assertEqual(request.period, 21600)
        self.assertTrue(request.noforwards)
        self.assertEqual(request.albums, [3])

    async def test_changed_account_during_upload_blocks_send(self):
        self.client.upload_file.side_effect = lambda *a, **k: setattr(self.owner, 'ui_account', 'other')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'photo.png'
            Image.new('RGB', (32, 54)).save(path)
            source, _ = media.open_media(path)
            with self.assertRaises(PermissionError):
                await self.session.publish(source, [media.Part()], '', 'contacts', dict(peer=0), session.Progress())
        self.assertEqual(self.client.sent, [])

    async def test_slots_before_export_and_no_replay_after_timeout(self):
        args = (None, media.parts(62, .5, 62, 1), '', 'contacts', dict(peer=0), session.Progress())
        self.client.slots = 1
        with patch.object(session, 'prepare_part') as export:
            with self.assertRaisesRegex(ValueError, 'enough'):
                await self.session.publish(*args)
            export.assert_not_called()
            self.client.slots = 2
            with patch.object(session.posting, 'send', AsyncMock(side_effect=[True, TimeoutError()])) as send:
                with self.assertRaises(TimeoutError):
                    await self.session.publish(*args)
                self.assertEqual(args[-1], session.Progress(1, True))
                with self.assertRaises(ValueError):
                    await self.session.publish(*args)
                self.assertEqual(send.await_count, 2)

    async def test_live_session_is_unique_and_external_can_resume_on_unlock(self):
        live = session.streaming.Broadcast(self.client, t.InputGroupCall(85, 222), False, 0, True, 22)
        live.attach()
        with patch.object(session.streaming, 'launch', AsyncMock(return_value=live)) as launch:
            await self.session.start(dict(rtmp=True))
            with self.assertRaises(ValueError):
                await session.StorySession(self.owner).start(dict(rtmp=True))
            self.owner._app_locked = True
            await asyncio.wait_for(self.session._monitor, 2)
            launch.assert_awaited_once()
            self.assertIsNone(self.session.live)
            self.assertTrue(live.ended)
            self.client.remove_event_handler.assert_called_once()
            self.assertEqual(self.session.backend._external_story, (22, 0, 85))
            self.assertFalse(self.client.control_calls)
            self.owner._app_locked = False
            revived = session.StorySession(self.owner)
            self.assertTrue(await revived.restore())
            self.assertIs(revived.live.call, self.client.handle)
            self.assertEqual(await revived.control('status'), dict(viewers=3, messages_enabled=True, stars=7, comments=[]))
            self.assertIsNone(self.session.backend._external_story)
            launch.assert_awaited_once()
            await revived.stop()
            await revived._monitor
            self.assertIsInstance(self.client.control_calls[-1], f.phone.DiscardGroupCallRequest)

    async def test_external_live_recovers_across_processes_with_only_numeric_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            def restart():
                owner = app()
                owner.service.services = {'qa': NS(backend=owner.service.backend, session_path=Path(tmp)/'account')}
                return session.StorySession(owner)
            first = restart()
            live = session.streaming.Broadcast(first.backend.client, t.InputGroupCall(85, 222), False, 0, True, 22)
            with patch.object(session.streaming, 'launch', AsyncMock(return_value=live)):
                await first.start(dict(rtmp=True))
            self.assertEqual(session.read_json(first.marker, {}), dict(user=22, peer=0, stream=85))
            first.closed = True
            await first._monitor
            second = restart()
            self.assertTrue(second.has_external())
            self.assertTrue(await second.restore())
            self.assertIs(second.live.call, second.backend.client.handle)
            self.assertTrue(second.marker.exists())
            await second.stop()
            await second._monitor
            self.assertFalse(restart().has_external())

    async def test_invalid_or_ineligible_ownership_marker_does_not_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.owner.service.services = {'qa': NS(backend=self.owner.service.backend,
                                                    session_path=Path(tmp)/'account')}
            fresh = session.StorySession(self.owner)
            for record in (dict(user=22, peer=False, stream=85), dict(user=21, peer=0, stream=85),
                           dict(user=22, peer=-1000000000044, stream=85)):
                session.write_json(fresh.marker, record)
                self.assertFalse(await fresh.restore())
                self.assertFalse(fresh.marker.exists())
            self.assertEqual(fresh.backend.client.control_calls, [])
            self.client.add_event_handler.assert_not_called()

    async def test_only_the_same_account_and_exact_rtmp_story_can_resume(self):
        self.assertFalse(await self.session.restore())
        self.client.get_peer_id.assert_not_awaited()
        backend = self.session.backend
        backend._external_story = (33, 0, 85)
        self.assertFalse(await self.session.restore())
        self.assertFalse(self.client.control_calls)
        backend._external_story = (22, 0, 86)
        self.assertFalse(await self.session.restore())
        self.assertEqual(len(self.client.control_calls), 1)
        self.client.active.rtmp_stream = False
        backend._external_story = (22, 0, 85)
        self.assertFalse(await self.session.restore())
        self.assertIsNone(backend._external_story)
        self.client.add_event_handler.assert_not_called()

    async def test_broadcast_ending_between_server_reads_releases_editor(self):
        backend = self.session.backend
        backend._external_story = (22, 0, 85)
        previous = Client.__call__

        async def expire(client, request):
            if isinstance(request, f.phone.GetGroupCallRequest):
                raise session.errors.GroupcallInvalidError(request)
            return await previous(client, request)
        with patch.object(Client, '__call__', expire):
            self.assertFalse(await self.session.restore())
        self.assertFalse(self.session.has_external())
        self.client.add_event_handler.assert_not_called()

    async def test_failed_rtmp_refresh_can_retry_without_creating_any_broadcast(self):
        backend = self.session.backend
        backend._external_story = (22, 0, 85)
        self.client.get_peer_id.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.session.restore()
        self.assertTrue(self.session.has_external())
        self.client.get_peer_id.side_effect = None
        self.assertTrue(await self.session.restore())
        self.session.closed = True
        await self.session._monitor
        self.assertEqual(backend._external_story, (22, 0, 85))
        self.assertEqual([type(r) for r in self.client.control_calls], [f.stories.GetPeerStoriesRequest,
                                                                         f.phone.GetGroupCallRequest])

    async def test_lock_hangs_up_local_camera_even_if_unlock_is_immediate(self):
        backend = self.session.backend
        self.owner.service.services = {'qa': NS(backend=backend)}
        self.owner.worker = Mock()
        self.owner.preferences = dict(advanced_features=dict(calls=True))
        manager = backend.group_call_manager = NS(snapshot={'state': 'active', 'token': 17}, hangup=AsyncMock())
        live = session.streaming.Broadcast(self.client, t.InputGroupCall(85, 222), False, 0, False, 22)
        live.manager, live.group_token = manager, 17
        with patch('tg_ascii.calls.engine_available', return_value=True), \
                patch.object(session.streaming, 'launch', AsyncMock(return_value=live)):
            await self.session.start(dict(rtmp=False))
            self.owner._app_locked = True
            session.suspend_live(self.owner, all_accounts=True)
            self.owner._app_locked = False
            self.assertFalse(self.session.valid())
            await self.owner.worker.submit.call_args.args[0]
            await asyncio.wait_for(self.session._monitor, 2)
            manager.hangup.assert_awaited_once_with(token=17)
            self.assertIsNone(self.session.live)
            self.assertFalse(self.session.has_external())

    async def test_live_camera_uses_existing_manager_and_no_other_call(self):
        backend = self.session.backend
        backend.group_call_manager = NS(snapshot={'state': 'idle'})
        backend.call_manager = NS(snapshot={'state': 'active'})
        self.owner.preferences = dict(advanced_features=dict(calls=True))
        live = NS(stop=AsyncMock(), manager=None, ended=False, rtmp=False)
        with patch('tg_ascii.calls.engine_available', return_value=True), \
                patch.object(session.streaming, 'launch', AsyncMock(return_value=live)) as launch:
            with self.assertRaises(ValueError):
                await self.session.start(dict(rtmp=False))
            launch.assert_not_called()
            backend.call_manager.snapshot = {'state': 'ended'}
            await self.session.start(dict(rtmp=False))
            self.assertIs(launch.await_args.args[2], backend.group_call_manager)
            await self.session.stop()
            await self.session._monitor
            live.stop.assert_awaited_once()


class FileTests(unittest.TestCase):
    def test_edit_non_destructive_and_reject_replaced_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'original.png'
            Image.new('RGB', (32, 54)).save(path)
            original = path.read_bytes()
            source, _ = media.open_media(path)
            out = media.prepare_part(source, media.Part(), {'photo': {'turns': 1}}, Path(tmp), lambda: None)
            with Image.open(out) as rendered:
                self.assertEqual(rendered.size, (54, 32))
            self.assertEqual(path.read_bytes(), original)
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                media.prepare_part(source, media.Part(), {}, Path(tmp), lambda: None)

    @unittest.skipUnless(av and 'libx264' in av.codecs_available, 'PyAV H.264 required')
    def test_real_av_export_cut_cover_audio_and_no_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'test.mp4'
            with av.open(str(path), 'w') as dest:
                writer = media.VideoWriter(dest, av.VideoFrame(80, 120), True)
                for i in range(610):
                    writer.add_video(av.VideoFrame(80, 120), i/10)
                    writer.add_audio(bytes(4*4800), i*4800)
                writer.finish()
            source, preview = media.open_media(path, .5)
            self.assertEqual(preview.size, (80, 120))
            pieces = media.parts(source.duration, .5, source.duration, 60.7)
            self.assertEqual(len(pieces), 2)
            self.assertAlmostEqual(pieces[1].cover, .2)
            for piece, muted, expected in zip(pieces, (False, True), (60, .5)):
                output = media.prepare_part(source, piece, dict(muted=muted), Path(tmp), lambda: None)
                self.assertAlmostEqual(media.mp4_metadata(output)[0], expected, places=2)
                with av.open(str(output)) as clip:
                    self.assertEqual(len(clip.streams.audio), int(not muted))

    @unittest.skipUnless(av, 'PyAV required')
    def test_camera_only_after_shutter_with_synthetic_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            camera = Capture()
            frame = av.VideoFrame.from_image(Image.new('RGB', (50, 90)))
            self.assertIsNone(camera._record([frame], NS(name=tmp), False, False, lambda: None))
            self.assertFalse(list(Path(tmp).iterdir()))
            camera.shutter.set()
            result = camera._record([frame], NS(name=tmp), False, False, lambda: None)
            self.assertTrue(result.exists())


class TkTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.owner = app()

        def dialog(*args, **kwargs):
            win = tk.Toplevel(self.root)
            win.withdraw()
            frame = ttk.Frame(win)
            frame.pack()
            return win, frame

        def submit(operation, done, failed):
            try:
                result = asyncio.run(operation)
            except Exception as exc:
                return failed(exc)
            done(result)

        self.owner.dialog = dialog
        self.owner.worker = NS(submit=submit)
        self.editor = editor.open_editor(self.owner)
        self.root.update_idletasks()

    def test_single_editor_recipients_and_cancelled_confirmation(self):
        box = self.editor
        self.assertIs(editor.open_editor(self.owner), box)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'test.png'
            Image.new('RGB', (64, 108)).save(path)
            box.load(path)
            self.assertFalse(box.send.instate(['disabled']))
            box.audience.current(3)
            with self.assertRaises(ValueError):
                box.settings(False)
            box.people['selected'].add(5)
            box.albums.add(3)
            self.assertEqual(box.settings(False)[2]['include'], [5])
            box.audience.current(0)
            box.people['contacts'].add(9)
            settings = box.settings(False)[2]
            self.assertEqual(settings['exclude'], [9])
            self.assertNotIn('include', settings)
            self.assertEqual(settings['albums'], [3])
            with patch.object(editor.messagebox, 'askyesno', return_value=False):
                box.publish()
            self.assertEqual(self.owner.service.backend.client.sent, [])

    def test_live_secrets_masked_cleared_on_refresh_and_closed_on_switch(self):
        box = self.editor
        box.mode.current(2)
        box.mode_changed()
        self.assertTrue(box.settings(True)[2]['rtmp'])
        box.live.credentials()
        dialog = box.live.key_dialog
        entries = [e for e in dialog.winfo_children()[0].winfo_children() if isinstance(e, ttk.Entry)]
        self.assertEqual(entries[-1].cget('show'), '•')
        box.refresh()
        self.assertFalse(dialog.winfo_exists())
        self.owner.ui_account = 'other'
        box.guard()
        self.assertFalse(box.window.winfo_exists())

    def test_close_rtmp_panel_leaves_external_control_recovery_action(self):
        box = self.editor
        session = box.session
        active = NS(rtmp=True, ended=False, enabled=True, price=7, destination=0)
        session.backend._external_story = (22, 0, 85)
        box.window.destroy()
        async def restore(this):
            this.live = active
            return True
        with patch.object(editor.StorySession, 'restore', restore), \
                patch('tg_ascii.desktop_story_live.LivePanel.poll'), \
                patch('tg_ascii.desktop_story_live.LivePanel.end') as end:
            restored = editor.open_editor(self.owner)
            self.assertTrue(restored.live.external.get())
            self.assertEqual(restored.live.live_price.get(), '7')
            self.assertTrue(restored.live.live_allow.get())
            restored.close()
            end.assert_not_called()
            self.assertFalse(restored.window.winfo_exists())

    def test_late_policy_cannot_overwrite_a_new_destination(self):
        box = self.editor
        pending = []

        def capture(operation, done, failed):
            operation.close()
            pending.append(done)

        self.owner.worker.submit = capture
        first = box.policy
        box.refresh()
        box.refresh()
        pending[1](dict(first, remaining=2))
        pending[0](dict(first, remaining=4))
        self.assertEqual(box.policy['remaining'], 2)

    def test_interactive_elements_follow_the_preview_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'photo.png'
            Image.new('RGB', (160, 280)).save(path)
            box = self.editor
            box.load(path)
            with patch.object(editor.simpledialog, 'askstring', return_value='👍'):
                box.add_area('reaction')
            box.dragging = 0
            x, y, width, height = box.bounds
            box.move(NS(x=x + .25*width, y=y + .75*height))
            area, = box.settings(False)[2]['areas']
            self.assertEqual((area['x'], area['y']), (25, 75))
            box.load(path)
            self.assertFalse(box.areas)
            self.assertEqual(box.elements.size(), 0)
