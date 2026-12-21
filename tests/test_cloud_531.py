"""Cloud features across account switches and forum composers, no active session."""
import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
import unittest

if __package__:
    from . import test_drafts
else:
    import test_drafts


class MobileCloud(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_drafts.MobileDraftTests.asyncSetUp
    asyncTearDown = test_drafts.MobileDraftTests.asyncTearDown

    async def test_topic_snapshot_edit_offline_clear_and_remote_update(self):
        peer = -1000000000882
        core, backend = self.core, self.backend
        core.forum_peers = {('account', peer): True}
        backend.records = {(peer, 1): {'text': 'general'}, (peer, 7): {'text': 'old'}, peer: {'text': 'main'}}
        await core.sync_drafts('account', backend, pull=True)
        self.assertEqual(core.draft_record(peer, 1)['text'], 'general')
        self.assertEqual(core.draft_record(peer)['text'], 'main')
        backend.save_draft = AsyncMock(side_effect=OSError('offline'))
        await core.api_draft(peer, 'account', '', thread_root=7)
        await core.sync_drafts('account', backend)
        backend.save_draft.assert_awaited_once_with(peer, '', [], [], None, topic_id=7)
        backend.save_draft.side_effect = None
        await core.sync_drafts('account', backend, pull=True)
        self.assertEqual(core.draft_record(peer,7)['text'],'')
        self.assertFalse(core.draft_store.pending_records())
        core.emit = Mock()
        core.on_change('account','topic_draft',(peer,7,{'text':'new','reply':24}))
        self.assertEqual(core.draft_record(peer,7)['reply'],24)
        self.assertEqual(core.emit.call_args.args[1]['thread_root'],7)
        self.assertEqual(core.draft_record(peer,1)['text'],'general')
        self.assertEqual(core.draft_record(peer)['text'],'main')
        core.accounts.current='other'
        self.assertEqual(core.draft_record(peer,7)['text'],'')

    async def test_old_local_draft_not_lost_or_published_by_opening(self):
        peer=-1000000000883
        core=self.core
        core.set_draft(peer, 'private', thread_root=4)
        core.forum_peers={('account',peer):True}
        core.receive_draft(peer,{'text':'other'},4)
        self.assertEqual(core.draft_record(peer,4)['text'],'private')
        await core.api_draft(peer,'account','private',thread_root=4)
        self.assertFalse(core.draft_store.pending_records())
        await core.api_draft(peer,'account','code',formats=[[0,4,'pre','python']],thread_root=4)
        self.assertEqual(core.draft_record(peer,4)['formats'],[(0,4,'pre','python')])
        self.assertTrue(core.draft_store.pending_records())

    async def test_late_search_does_not_cross_accounts(self):
        async def change(*args):
            self.core.accounts.current='other'
            return [], None
        self.backend.global_messages=change
        with self.assertRaises(ValueError):
            await self.core.api_global_page('account','',kind='photos')
        with self.assertRaises(ValueError):
            await self.core.api_birthdays('account')

    async def test_incomplete_search_entity_keeps_apple_store_restrictions(self):
        from tg_ascii.backend import Message
        from tg_ascii_mobile import store_restrictions
        from unittest.mock import patch
        peer = -1000000000883
        restricted = NS(platform='ios', reason='test', text='Not available')
        self.core.chats = [NS(id=peer, entity=NS(restriction_reason=[restricted]))]
        item = Message(8, 'QA', 'source', '')
        self.backend.global_messages = AsyncMock(return_value=([(peer, 'QA', item)], None))
        self.core.message_json = lambda row: row.text
        with patch.object(store_restrictions, 'STORE', 'appstore'):
            page = await self.core.api_global_page('account', '', kind='polls')
            self.assertEqual(page['messages'][0]['message'], 'Not available')
        self.assertEqual(item.text, 'source')

    async def test_topic_badges_and_poll_gate(self):
        peer=-1000000000883
        core=self.core
        self.backend.forum_topics=AsyncMock(return_value={'topics':[dict(id=4,unread_reactions=2,unread_poll_votes=8)]})
        core.receive_draft(peer,{'text':'draft'},4)
        row=(await core.api_forum_topics(peer, account='account'))['topics'][0]
        self.assertEqual((row['draft'],row['poll_votes'],row['reactions']),('draft',8,2))
        with self.assertRaises(ValueError):
            await core.api_poll_votes(peer,'all',topic_id=4,account='account')

    async def test_protected_topic_notifies_on_change_and_retains_local_edits(self):
        peer = -1000000000882
        core, backend = self.core, self.backend
        core.forum_peers = {('account', peer): True}
        await core.api_draft(peer, 'account', 'local', thread_root=9)
        core.emit = Mock()
        backend._protected_drafts = {(peer, 9)}
        for _ in range(2):
            core.receive_draft(peer, {'text': 'remote', 'unsupported': True}, 9)
        core.emit.assert_called_once()
        record = core.emit.call_args.args[1]['record']
        self.assertEqual((record['text'], record['unsupported']), ('local', True))
        backend._protected_drafts.clear()
        core.receive_draft(peer, {}, 9)
        self.assertEqual(core.emit.call_count, 2)
        record = core.emit.call_args.args[1]['record']
        self.assertNotIn('unsupported', record)
        self.assertEqual(record['text'], 'local')

    async def test_quick_reply_keeps_precious_topic_draft(self):
        peer = -1000000000882
        core = self.core
        core.forum_peers = {('account', peer): True}
        core.receive_draft(peer, {'text':'draft', 'formats':[(0,5,'bold','')]}, 7)
        core.outbox = NS(add=Mock())
        await core.api_send(peer, 'Quick reply', thread_root=7, topic_id=7, account='account', preserve_draft=True)
        self.assertEqual(core.draft_record(peer, 7)['text'], 'draft')
        core.outbox.add.assert_called_once()

    async def test_apple_opus_conversion_and_bridge(self):
        import base64
        from tg_ascii_mobile import notification_tones as tones
        from tg_ascii_mobile.opus_mux import write_ogg
        from unittest.mock import patch
        raw = write_ogg([bytes.fromhex('f8fffe')]*30)
        tone = 'ringtone:777'
        preview = dict(mime='audio/ogg', filename='777.ogg', base64=base64.b64encode(raw).decode())
        self.assertTrue(base64.b64decode(tones.playable(preview)['base64']).startswith(b'caff'))
        self.assertNotEqual(tones.key_for('a',tone), tones.key_for('b',tone))
        with patch('tg_ascii.account_tools.tone_preview',AsyncMock(return_value=preview)) as fetch, \
                patch.object(tones,'_bridge',side_effect=[None,'clip.caf','clip.caf',None]) as bridge:
            for _ in range(2):
                self.assertEqual(await tones.prepare(self.backend,'a',tone),'clip.caf')
            fetch.assert_awaited_once()
            await tones.remove(self.backend,'a',tone)
            self.assertEqual([call.args[1] for call in bridge.call_args_list],['filename','install','filename','remove'])

    async def test_ios_notice_uses_selected_sound_and_honors_silence(self):
        from unittest.mock import patch
        core=self.core
        core.system='iOS'
        core.accounts.entries={'account':{}}
        core.prefs=NS(values={'notifications':True,'notify_preview':True,'notify_sound':True})
        core.native_notify=Mock()
        core.in_background=True
        msg=NS(outgoing=False,service=False,read=False,sender='Test',text='Hello')
        self.backend.notification_policy=AsyncMock(return_value=dict(enabled=True,preview=False,sound=True,tone='ringtone:3'))
        with patch('tg_ascii_mobile.notification_tones.prepare',AsyncMock(return_value='clip.caf')) as prepare:
            await core.notify('account',42,msg)
            self.assertEqual(core.native_notify.call_args.kwargs['tone_file'],'clip.caf')
            self.backend.notification_policy.return_value['sound']=False
            await core.notify('account',42,msg)
            self.assertNotIn('tone_file',core.native_notify.call_args.kwargs)
            prepare.assert_awaited_once()
