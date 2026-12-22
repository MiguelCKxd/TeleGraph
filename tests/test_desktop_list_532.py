"""Desktop chat-list integration, all data and service replies are synthetic."""
import asyncio
from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import tempfile
import time
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image, ImageTk
from telethon import functions as f, types as t

import test_desktop_cloud_531 as fixture
from tg_ascii import desktop_story_shelf as stories
from tg_ascii.app_dialogs import popup_menu
from tg_ascii.backend import Chat, Message
from tg_ascii.desktop_account_picker import AccountPicker
from tg_ascii.desktop_features import DesktopFeatures
from tg_ascii.desktop_list_preview import ChatPeek, fragment, store
from tg_ascii.desktop_stories import StoriesTab
from tg_ascii.i18n import tr
from tg_ascii.preferences import Preferences
from tg_ascii.row_emoji import RowEmoji


def sample():
    binary = io.BytesIO()
    with Image.new('RGB', (12, 12), 'red') as image:
        image.save(binary, format='JPEG')
    size = t.PhotoCachedSize('s', 12, 12, binary.getvalue())
    return NS(message='🌈  Hola\nsecreto', out=True,
              entities=[t.MessageEntityBold(4, 4), t.MessageEntitySpoiler(9, 7)],
              media=t.MessageMediaPhoto(photo=NS(sizes=[size])))


def user_stories():
    return [dict(name='One', peer=7, stories=[dict(id=4), dict(id=5)], read_max=4, own=False),
            dict(name='Two', peer=14, stories=[dict(id=2)], read_max=2, own=False),
            dict(name='Me', peer=24, stories=[dict(id=1)], read_max=0, own=True)]


class Sources(unittest.TestCase):
    def test_fragment_preserves_utf16_after_prefix_hides_spoilers_and_bounds_cache(self):
        message = sample()
        text, detail = fragment(message, True, raw=True)
        self.assertIn('🌈 Hola •••••••', text)
        self.assertNotIn('secreto', text)
        start, stop, style = detail.spans[0]
        self.assertEqual((text[start:stop], style), ('Hola', 'bold'))
        self.assertTrue(detail.thumbnail)
        self.assertIsNone(fragment(message, True, raw=True, protected=True)[1])
        message.media.spoiler = True
        self.assertFalse(fragment(message, False, raw=True)[1].thumbnail)
        message.media.ttl_seconds = 42
        self.assertEqual(fragment(message, False, raw=True), ('', None))
        cache = {}
        for peer in range(701):
            store(cache, peer, detail)
        self.assertEqual(len(cache), 512)
        self.assertIn(700, cache)
        self.assertNotIn(0, cache)

    def test_modal_preview_reuses_only_current_account_and_never_opens_chat(self):
        backend = NS(chat_previews={7:'Latest'}, mark_read=Mock(), history=Mock())
        app = NS(ui_account='a', active=9, service=NS(backend=backend),
                 _history_cache={('a', 7):[Message(1,'Ana','Last local','')],
                                 ('b', 7):[Message(1,'Bob','Not ours','')]})
        chat = Chat(7, 'Synthetic')
        preview = ChatPeek(app, chat)
        self.assertEqual(preview.lines, ['Last local', 'Latest'])
        self.assertNotIn('Not ours', preview.native_menu_label())
        self.assertEqual(app.active, 9)
        backend.mark_read.assert_not_called()
        backend.history.assert_not_called()
        chat.protected = True
        self.assertFalse(ChatPeek(app, chat).lines)

    def test_story_index_keeps_skipped_ids_only_no_view_calls_or_duplicate_pages(self):
        now = datetime.now(timezone.utc)
        batch = t.PeerStories(t.PeerUser(7), [t.StoryItemSkipped(4, now, now - timedelta(seconds=3)),
                                             t.StoryItemSkipped(5, now, now + timedelta(hours=1))], 4)
        client = AsyncMock(return_value=t.stories.AllStories(1, 'state', [batch], [],
                                                               [t.User(7, first_name='Synthetic')], None))
        client.get_peer_id = AsyncMock(return_value=12)
        index = stories.active_groups(asyncio.run(stories.story_index(client)))
        self.assertTrue(index[7]['unread'])
        self.assertEqual([s['id'] for s in index[7]['stories']], [5])
        self.assertEqual(client.await_count, 1)
        self.assertIsInstance(client.await_args.args[0], f.stories.GetAllStoriesRequest)

    def test_option_off_by_default_and_independent_from_pinned_background(self):
        with tempfile.TemporaryDirectory() as path:
            prefs = Preferences(path)
            self.assertFalse(prefs.values['header_stories'])
            self.assertFalse(prefs.values['story_open_profile'])
            prefs.save(dict(story_open_profile=True))
            self.assertTrue(Preferences(path).values['story_open_profile'])
            self.assertFalse(Preferences(path).values['header_stories'])
            self.assertEqual(prefs.values['account_menu_status'], 'badge')
            prefs.save(dict(header_stories=True, pinned_background=False, account_menu_status='unicode'))
            self.assertTrue(Preferences(path).values['header_stories'])
            self.assertFalse(Preferences(path).values['pinned_background'])
            self.assertEqual(Preferences(path).values['account_menu_status'], 'unicode')
            prefs.save(dict(account_menu_status='bad'))
            self.assertEqual(Preferences(path).values['account_menu_status'], 'badge')


class LiveWidgets(unittest.TestCase):
    setUp = fixture.NativeTools.setUp
    dialog = fixture.NativeTools.dialog
    close = fixture.NativeTools.close

    def tree(self):
        tree = ttk.Treeview(self.root, show='tree')
        tree.pack(fill='both', expand=True)
        tree._avatar_px = 46
        ttk.Style(tree).configure('Live.Treeview', rowheight=70)
        tree.configure(style='Live.Treeview')
        tree.insert('', 'end', iid='7', text='One\nHello\n')
        self.root.update()
        self.app.chat_list = tree
        return tree

    def test_visible_formatting_embedded_thumbnail_and_overlay_teardown(self):
        tree = self.tree()
        _, detail = fragment(sample(), True, raw=True)
        self.backend.chat_fragments = {7: detail}
        overlay = RowEmoji(self.app, tree)
        overlay.place()
        self.root.update()
        row = overlay.previews['7']
        self.assertEqual(len(row.images), 1)
        self.assertTrue(row.winfo_ismapped())
        self.assertEqual(row.get(*row.tag_ranges('bold')), 'Hola')
        self.assertNotIn('secreto', row.get('1.0','end'))
        self.backend.chat_fragments = {}
        overlay.place()
        self.assertFalse(row.winfo_exists())

    def test_picker_preserves_aliases_order_account_switch_guards_and_badges(self):
        app = self.app
        with tempfile.TemporaryDirectory() as tmp:
            app.service.root = app.preview_dir = Path(tmp)
            app.service.entries = {'a':dict(user_id=7, premium=True), 'b':dict(user_id=9)}
            app.service.labels = {'a':'First','b':'Second'}
            self.backend.client = object()
            self.backend.account_profile.user = NS(id=7, emoji_status=NS(document_id=1))
            app.service.services = {'a':NS(backend=self.backend), 'b':NS(backend=NS())}
            app.service.failures = {}
            app.account_unread = {'b':2}
            app.preferences.values = dict(account_aliases={'b':'My alias'})
            app.account_label = lambda key: DesktopFeatures.account_label(app,key)
            app.update_account_picker = lambda: DesktopFeatures.update_account_picker(app)
            app.account_selected = Mock()
            app.emoji_art = Mock(side_effect=lambda doc, account, backend, done, **kw: done('fixture'))
            app.status_tint = Mock(return_value=None)
            icon = ImageTk.PhotoImage(Image.new('RGBA',(18,18),'red'), master=self.root)
            app.request_photo = Mock(side_effect=lambda path, size, callback, **kw: callback(icon))
            picker = app.account_picker = AccountPicker(self.root, app)
            picker.pack()
            with patch('tg_ascii.desktop_account_picker.popup_menu') as popup:
                picker.post()
            items = popup.call_args.args[1]
            self.assertEqual([row[0].label for row in items], ['First ★','My alias [2]'])
            self.assertEqual([row[0].native_menu_image.width() for row in items], [48,26])
            menu = popup_menu(picker, items, anchor=picker)
            self.assertEqual(menu.entrycget(0,'compound'),'left')
            menu._dismiss()
            app.preferences.values['account_menu_status'] = 'unicode'
            app.preferences.values['account_aliases']['a'] = 'New alias'
            self.backend.custom_emoji_documents = AsyncMock(return_value=[
                NS(id=1, attributes=[t.DocumentAttributeCustomEmoji('🥰', t.InputStickerSetEmpty())])])
            with patch('tg_ascii.desktop_account_picker.popup_menu') as popup:
                picker.post()
            standard = popup.call_args.args[1][0][0]
            self.assertEqual(standard.label,'New alias 🥰 ★')
            self.assertEqual(standard.native_menu_image.width(),26)
            app.preferences.values['account_menu_status'] = 'photo'
            with patch('tg_ascii.desktop_account_picker.popup_menu') as popup:
                picker.post()
            plain = popup.call_args.args[1][0][0]
            self.assertEqual(plain.label,'New alias ★')
            self.assertEqual(plain.native_menu_image.width(),26)
            self.backend.custom_emoji_documents.assert_awaited_once()
            app.emoji_art.assert_called_once()
            items[1][1]()
            app.account_selected.assert_called_once()
            self.assertEqual(picker.current(), 1)
            app.ui_account = 'changed'
            items[0][1]()
            app.account_selected.assert_called_once()
            self.assertEqual(picker.current(), 1)
            self.root.update()

    def test_story_alignment_positions_the_group_without_changing_order(self):
        from tg_ascii.preferences import Preferences
        self.assertEqual(Preferences.validated({})['story_alignment'], 'center')
        self.assertEqual(Preferences.validated({'story_alignment': 'invalid'})['story_alignment'], 'center')
        app = self.app
        tree = self.tree()
        self.root.geometry('650x500')
        app.list_heading = NS(row=ttk.Frame(self.root))
        app.list_heading.row.pack(before=tree, fill='x')
        app.preferences.values = dict(advanced_features=dict(stories=True), header_stories=True, reduce_animations=True)
        app.avatar_images = {}
        app.request_avatars = Mock()
        app.text_display = lambda text, _: text
        shelf = stories.StoryShelf(app, self.root)
        shelf.show(user_stories())
        shelf.toggle()
        self.root.update()
        origins = []
        for alignment in ('left', 'center', 'right'):
            app.preferences.values['story_alignment'] = alignment
            shelf.paint()
            self.root.update()
            row = shelf.strip.winfo_children()[0]
            self.assertEqual([b.cget('text') for b in row.winfo_children()], ['Me', 'One', 'Two'])
            origins.append(row.winfo_x())
        self.assertLess(origins[0], origins[1])
        self.assertLess(origins[1], origins[2])
        shelf.columns = 2
        shelf.paint()
        shelf.strip.winfo_children()[1].invoke()
        self.assertEqual(shelf.start, 1)

    def test_ring_opens_first_unseen_only_and_respects_account_scope(self):
        app = self.app
        tree = self.tree()
        app.list_heading = NS(row=ttk.Frame(self.root))
        app.list_heading.row.pack(before=tree,fill='x')
        app.preferences.values = dict(advanced_features=dict(stories=True),header_stories=True,reduce_animations=True)
        app.avatar_images = {}
        app.request_avatars = Mock()
        app.stories_tab = NS(view_item=Mock())
        app.text_display = lambda text, _:text
        shelf = stories.StoryShelf(app, self.root)
        shelf.show(user_stories())
        shelf.toggle()
        self.root.update()
        self.assertTrue(shelf.strip.winfo_ismapped())
        self.assertEqual(shelf.strip.winfo_height(),72)
        app.stories_tab.view_item.assert_not_called()
        photo = ImageTk.PhotoImage(Image.new('RGBA',(46,46),'white'), master=tree)
        ring = shelf.ring(7,photo,46)
        tree.item('7', image=ring)
        self.root.update()
        _, y, width, height = tree.bbox('7','#0')
        y += height//2
        x = next(i for i in range(width) if tree.identify_element(i,y).endswith('image'))
        self.assertTrue(shelf.hit(7,x+2,y))
        self.assertFalse(shelf.hit(7,x+22,y))
        shelf.open(7)
        self.assertEqual(app.stories_tab.view_item.call_args.args[1]['id'],5)
        self.assertTrue(shelf.groups[7]['unread'])
        shelf.read(7,5)
        self.assertFalse(shelf.groups[7]['unread'])
        self.assertIsNot(shelf.ring(7,photo,46),ring)
        shelf.toggle()
        self.root.update()
        self.assertFalse(shelf.strip.winfo_ismapped())
        app.ui_account = 'other'
        shelf.open(7)
        app.stories_tab.view_item.assert_called_once()

    def test_story_author_avatar_and_title_follow_the_current_choice(self):
        from tg_ascii.desktop_stories import story_author_button
        from tg_ascii.contact_profile import ProfileRequests
        app = self.app
        app.show_contact_profile = Mock()
        app.open_resolved = Mock()
        self.backend.resolve_chat = AsyncMock()
        photo = ImageTk.PhotoImage(Image.new('RGBA', (46, 46), 'red'), master=self.root)
        app.avatar_images = {(app.ui_account, self.chat.id, 'avatar'):photo}
        for profile in (False, True):
            top, body = app.dialog('Test', '300x400')
            requests = ProfileRequests(app, top, app.ui_account, self.backend)
            button = story_author_button(body, requests, self.chat.id, 'Sender')
            self.root.update()
            self.assertEqual(button.cget('text'), 'Sender')
            self.assertEqual(button.photo.width(), 34)
            with ImageTk.getimage(button.photo) as avatar:
                self.assertEqual(avatar.getpixel((17,17)), (255,0,0,255))
            if profile:
                app.preferences.values['story_open_profile'] = True
            button.invoke()
            self.assertFalse(top.winfo_exists())
        app.show_contact_profile.assert_called_once_with(self.chat.id)
        app.open_resolved.assert_called_once_with(self.chat)
        self.backend.resolve_chat.assert_not_called()

    def test_story_author_lookup_ignored_if_locked_or_after_account_change(self):
        from tg_ascii.desktop_stories import story_author_button
        from tg_ascii.contact_profile import ProfileRequests
        app = self.app
        app.open_resolved, app.show_contact_profile, app.show_error = Mock(), Mock(), Mock()
        top, body = app.dialog('Test', '300x400')
        requests = ProfileRequests(app, top, app.ui_account, self.backend)
        self.backend.resolve_chat = Mock()
        requests.submit = Mock()
        button = story_author_button(body, requests, 45, 'Unknown')
        app._app_locked = True
        button.invoke()
        self.backend.resolve_chat.assert_not_called()
        app._app_locked = False
        button.invoke()
        self.backend.resolve_chat.assert_called_once_with(45)
        callback = requests.submit.call_args.args[2]
        callback(Chat(46, 'Other'))
        app.ui_account = 'other'
        callback(Chat(45, 'Unknown'))
        app.open_resolved.assert_not_called()
        app.show_contact_profile.assert_not_called()
        self.assertTrue(top.winfo_exists())

    def test_story_opens_only_on_explicit_action_and_reads_after_display(self):
        app = self.app
        app.new_story = Mock()
        app.call = lambda request, done, status: done(asyncio.run(request))
        self.backend.client = object()
        page = ttk.Frame(self.root)
        page.pack()
        tab = StoriesTab(app,page)
        self.backend.view_story = AsyncMock()
        group = user_stories()[0]
        item = NS(id=5,media=t.MessageMediaPhoto(photo=NS()),caption='Synthetic',noforwards=False)
        with tempfile.TemporaryDirectory() as tmp:
            app.preview_dir = Path(tmp)
            path = str(Path(tmp) / 'story.jpg')
            with Image.new('RGB',(140,200),'red') as picture:
                picture.save(path)
            self.backend.download_media = AsyncMock(return_value=path)
            app.media_dialog = lambda *a, **kw: DesktopFeatures.media_dialog(app,*a,**kw)
            app.popups = []
            app.show_error = Mock()
            app.story_shelf = NS(read=Mock())
            with patch('tg_ascii.story_actions.story_item',AsyncMock(return_value=item)):
                tab.view_item(group, group['stories'][-1])
            self.backend.view_story.assert_not_awaited()
            until = time.monotonic() + 3
            while not self.backend.view_story.await_count and time.monotonic() < until:
                self.root.update()
                time.sleep(.015)
            self.backend.view_story.assert_awaited_once()
            app.story_shelf.read.assert_called_once_with(7,5)
            self.assertEqual(self.backend.view_story.await_args.args[0].id,5)
            app.show_error.assert_not_called()
            self.backend.resolve_chat = AsyncMock(return_value=Chat(7, 'One'))
            app.open_resolved = Mock()
            viewer = app.popups[-1]
            header = viewer.pack_slaves()[0]
            self.assertEqual(header.cget('text'), 'One')
            self.assertEqual(str(header.cget('compound')), 'left')
            header.invoke()
            self.assertFalse(viewer.winfo_exists())
            self.backend.resolve_chat.assert_awaited_once_with(7)
            self.assertEqual(app.open_resolved.call_args.args[0].id, 7)
            self.backend.view_story.assert_awaited_once()
