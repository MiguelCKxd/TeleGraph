"""No device login. Verify that companion previews never expand their grants."""
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
import json

from telethon import types as t
from tg_ascii_mobile.tv import share_chat
from tg_ascii_mobile.siri import perform


def poll(ident, text, pending=True, protected=False, ttl=None, hidden=False):
    entities = [t.MessageEntitySpoiler(0, 2)] if hidden else []
    media = t.MessageMediaPoll(t.Poll(ident, t.TextWithEntities(text, entities), [], 1),
                               t.PollResults(has_unread_votes=pending))
    return NS(id=ident, date=datetime.now(timezone.utc), raw_text='', media=media, sender_id=17,
              out=False, ttl_period=ttl, noforwards=protected, action=None)


class ExternalScreens(IsolatedAsyncioTestCase):
    def setUp(self):
        async def dialogs(limit):
            yield NS(id=17, name='QA', unread_count=1, dialog=NS(read_inbox_max_id=3))
        async def messages(*args, **kwargs):
            for raw in self.history:
                yield raw
        self.history = [poll(9, 'Next'), poll(8, 'Secret', protected=True), poll(7, 'Hidden', hidden=True),
                        poll(6, 'Gone', ttl=10), poll(5, 'Old', pending=False), poll(4, 'First')]
        self.client = AsyncMock()
        self.client.iter_dialogs = dialogs
        self.client.iter_messages = messages
        self.client.get_entity.return_value = t.User(17, first_name='QA')
        self.backend = NS(client=self.client, message=lambda raw: NS(sender='QA'),
                          notification_policy=AsyncMock(return_value={'enabled': True, 'preview': True}))
        self.link = NS(connectionID=lambda: 'test', share_connection_=Mock(return_value=True))
        self.core = NS(stage='ready', account='a', locked=False, in_background=False, tv_link=self.link,
                       chats=[NS(id=17, name='QA')], text=str, backend=self.backend, prefs=NS(values={}),
                       lock_record=lambda: None, accounts=NS(identities={'a': 70}), watch_appearance=lambda: dict(
                           name='QA', bg='#000000', text='#ffffff', strong='#ffffff', font='', scale=1,
                           brand_logo=dict(variant='title-short', theme='dark', color='blue')))

    async def test_tv_only_authorized_polls_in_chronological_order(self):
        await share_chat(self.core, 17, 'a')
        value = json.loads(self.link.share_connection_.call_args.args[0])
        self.assertEqual(value['pending_polls'], [0, 2])
        self.assertEqual([s.split(' · ')[-1] for s in value['messages']], ['First', 'Old', 'Next'])
        self.assertNotIn('contact_card', value)
        self.client.assert_not_awaited()

    async def test_restricted_poll_never_reaches_the_tv_or_voice_route(self):
        self.core.restriction = lambda *items: 'hidden' if any(item is self.history[0] for item in items) else None
        await share_chat(self.core, 17, 'a')
        value = json.loads(self.link.share_connection_.call_args.args[0])
        self.assertEqual(value['pending_polls'], [0])
        self.assertNotIn('Next', str(value['messages']))
        voice = await perform(self.core, dict(op='search', notificationRoutes=[[70,17,9]]), lambda: True)
        self.assertEqual(voice, [])
        self.client.assert_not_awaited()

    async def test_tv_opt_in_card_omits_birth_year_and_coordinates(self):
        hours = t.BusinessWorkHours('Europe/Madrid', [t.BusinessWeeklyOpen(540, 840)])
        self.client.return_value = NS(full_user=NS(id=17, birthday=t.Birthday(1,1,1990), business_work_hours=hours,
                                                   business_location=NS(address='Example', geo_point='coordinates')))
        with patch('tg_ascii.contact_facts.contact_facts', AsyncMock(return_value={})):
            await share_chat(self.core, 17, 'a', include_contact_card=True)
        rows = json.loads(self.link.share_connection_.call_args.args[0])['contact_card']['rows']
        self.assertEqual(len(rows), 3)
        self.assertNotIn('1990', str(rows))
        self.assertNotIn('coordinates', str(rows))
        self.assertIn('Example', str(rows))
        self.assertIn('Europe/Madrid', str(rows))
        self.assertIn('09:00', str(rows))
        self.client.assert_awaited_once()

    async def test_carplay_only_authorized_notification_and_never_acknowledges(self):
        async def query(ids):
            return await perform(self.core, dict(op='search', notificationRoutes=[[70,17,i] for i in ids]), lambda: True)
        rows = await query([9, 8, 7, 6])
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['text'].endswith('Next'))
        self.assertEqual(await query([]), [])
        self.core.prefs.values['notify_preview'] = False
        self.assertEqual(await query([9]), [])
        self.client.assert_not_awaited()
