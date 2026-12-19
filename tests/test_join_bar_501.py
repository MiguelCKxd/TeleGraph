"""5.0.1: a group or channel opened without being in it offers «Join» on its own screen."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest

from telethon.tl import types as t

from tg_ascii_mobile.core import Core

ROOT = Path(__file__).resolve().parents[1]


def channel(**flags):
    return t.Channel(id=77, title='Canal', photo=t.ChatPhotoEmpty(), date=None, **flags)


class Backend:
    def __init__(self, entity):
        self.entity = entity

    async def chat_header(self, peer):
        return {'status': '3 suscriptores', 'activity_entity': self.entity}


def header_for(entity):
    events = []
    backend = Backend(entity)
    core = SimpleNamespace(account='a', backend=backend, locked=False, prefs=None, text=str,
                           emit=lambda kind, data: events.append((kind, data)))
    core.send_rules = lambda *args: Core.send_rules(core, *args)  # 5.1: the header also says who may write
    asyncio.run(Core.refresh_header(core, 77))
    return events


class JoinBar(unittest.TestCase):
    def test_header_says_whether_the_chat_can_be_joined(self):
        events = header_for(channel(left=True, broadcast=True))
        self.assertEqual([(kind, data['peer'], data['can_join']) for kind, data in events], [('header', 77, True)])
        self.assertFalse(header_for(channel(left=False, broadcast=True))[0][1]['can_join'])
        self.assertTrue(header_for(channel(left=True, megagroup=True))[0][1]['can_join'])
        self.assertFalse(header_for(t.User(id=5, bot=True))[0][1]['can_join'])

    def test_every_design_puts_join_where_the_composer_goes(self):
        ios = (ROOT / 'native/ios/App/TGChatView.swift').read_text('utf-8')
        modern = (ROOT / 'native/ios/App/TGModernChatView.swift').read_text('utf-8')
        self.assertIn('TGJoinBar(store: store, conversation: conversation, modern: false)', ios)
        self.assertIn('TGJoinBar(store: store, conversation: conversation, modern: true)', modern)
        android = (ROOT / 'native/android/App/TGChatView.kt').read_text('utf-8')
        android_modern = (ROOT / 'native/android/App/TGModernChatView.kt').read_text('utf-8')
        self.assertIn('TGJoinBar(store, conversation, modern = false)', android)
        self.assertIn('TGJoinBar(store, conversation, modern = true)', android_modern)
        web = (ROOT / 'src/tg_ascii_mobile/web/app.js').read_text('utf-8')
        self.assertIn("api('join', { peer: open.peer })", web)
        self.assertIn('drawJoinBar()', web)

    def test_texts_reach_the_native_interfaces(self):
        for path in ('native/ios/App/TGStore.swift', 'native/android/App/TGStore.kt'):
            source = (ROOT / path).read_text('utf-8')
            self.assertIn('"Solicitud enviada. Un administrador debe aprobarla."', source)
            self.assertIn('"Unirse al grupo o canal"', source)


if __name__ == '__main__':
    unittest.main()
