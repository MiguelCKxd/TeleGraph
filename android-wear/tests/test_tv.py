import json
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii_mobile.tv import share_chat


class AppleTVSharingTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.entity = NS(noforwards=False)
        self.look = {'name': 'Nombre QA', 'bg': '#ffffff', 'text': '#001100', 'strong': '#002200',
                     'font': 'sf', 'scale': 1.1, 'brand_logo': {'variant': 'title-short', 'theme': 'dark', 'color': 'blue'}}
        self.client = NS(get_entity=AsyncMock(return_value=self.entity), iter_messages=self.history)
        self.link = NS(connectionID=Mock(return_value='paired'), share_connection_=Mock(return_value=True))
        self.core = NS(watch_appearance=lambda: self.look, backend=NS(client=self.client), account='a', tv_link=self.link, stage='ready',
                       chats=[NS(id=12, name='QA')], text=str, locked=False, in_background=False)

    async def history(self, entity, limit):
        self.assertIs(entity, self.entity)
        self.assertEqual(limit, 50)
        for text, protected, ttl in [('latest', False, None), ('private', True, None),
                                     ('temporary', False, 10), ('first', False, None)]:
            yield NS(raw_text=text, noforwards=protected, media=None, ttl_period=ttl)

    async def test_sender_and_profile_protection_are_checked_per_shared_row(self):
        async def history(entity, limit):
            for flag in (dict(protected=True), dict(sender=NS(noforwards=True)),
                         dict(chat=NS(protected=True)), dict(expires_at=13)):
                yield NS(raw_text='blocked', media=None, **flag)
            yield NS(raw_text='blocked', media=NS(ttl_seconds=3))
            yield NS(raw_text='ok', media=None)
        self.client.iter_messages = history
        self.assertTrue(await share_chat(self.core, 12, 'a'))
        self.assertEqual(json.loads(self.link.share_connection_.call_args.args[0])['messages'], ['ok'])
        self.core.chats[0].protected = True
        with self.assertRaises(ValueError):
            await share_chat(self.core, 12, 'a')
        self.link.share_connection_.assert_called_once()

    async def test_only_selected_chat_and_nonexpiring_shareable_text(self):
        self.assertTrue(await share_chat(self.core, 12, 'a'))
        payload, connection = self.link.share_connection_.call_args.args
        self.link.connectionID.assert_called_once_with()
        self.assertEqual(connection, 'paired')
        packet = json.loads(payload)
        from uuid import UUID
        self.assertEqual(UUID(packet.pop('export_token')).version, 4)
        appearance = packet.pop('appearance')
        self.assertEqual(packet, {'id': 12, 'title': 'QA', 'messages': ['first', 'latest']})
        self.assertEqual(appearance['name'], 'Nombre QA')
        self.assertEqual(appearance['font'], 'sf')
        self.assertIs(appearance['large_emoji'], True)
        self.assertTrue(appearance['logo'].startswith('iVBOR'))

    async def test_tv_honours_the_same_emoji_preference_as_the_phone(self):
        from tg_ascii_mobile.core import Core
        presentation = {}
        self.core.prefs = NS(values={})
        self.core.appearance = lambda: dict(self.look, effects={}, icon='default', presentation=presentation)
        self.core.watch_appearance = lambda: Core.watch_appearance(self.core)
        for enabled in (False, True):
            presentation['large_emoji'] = enabled
            self.assertTrue(await share_chat(self.core, 12, 'a'))
            payload, _ = self.link.share_connection_.call_args.args
            self.assertIs(json.loads(payload)['appearance']['large_emoji'], enabled)

    async def test_disconnected_phone_does_not_fetch_chat(self):
        self.link.connectionID.return_value = None
        with self.assertRaisesRegex(ValueError, 'Conecta primero'):
            await share_chat(self.core, 12, 'a')
        self.client.get_entity.assert_not_awaited()
        self.link.share_connection_.assert_not_called()

    async def test_account_or_chat_protection_denies_transfer(self):
        with self.assertRaises(ValueError):
            await share_chat(self.core, 12, 'other')
        self.client.get_entity.assert_not_awaited()
        self.entity.noforwards = True
        with self.assertRaises(ValueError):
            await share_chat(self.core, 12, 'a')
        self.link.share_connection_.assert_not_called()

    async def test_phone_locked_while_loading_denies_transfer(self):
        async def interrupted(entity, limit):
            self.core.locked = True
            async for row in self.history(entity, limit):
                yield row
        self.client.iter_messages = interrupted
        with self.assertRaises(ValueError):
            await share_chat(self.core, 12, 'a')
        self.link.share_connection_.assert_not_called()

    async def test_single_article_and_protection_at_point_of_share(self):
        from datetime import datetime, timezone
        from telethon import types, utils
        from tg_ascii_mobile.tv import share_news
        entity = types.Channel(id=7, title='Synthetic channel', photo=types.ChatPhotoEmpty(),
                               date=datetime.now(timezone.utc), broadcast=True)
        peer = utils.get_peer_id(entity)
        message = types.Message(id=13, peer_id=types.PeerChannel(7),
                                date=entity.date, message='Selected publication')
        self.client.get_entity.return_value = entity
        self.client.get_messages = AsyncMock(return_value=message)
        await share_news(self.core, 'a', peer, 13)
        payload = json.loads(self.link.share_connection_.call_args.args[0])
        self.assertEqual((payload['id'],payload['news_id'],payload['messages']),
                         (peer,13,['Selected publication']))
        for changed in ('noforwards','ttl_period','id'):
            original = getattr(message,changed)
            setattr(message,changed, 8)
            with self.assertRaises(ValueError):
                await share_news(self.core, 'a', peer, 13)
            setattr(message,changed,original)
        self.link.share_connection_.assert_called_once()
