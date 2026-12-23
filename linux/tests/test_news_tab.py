import asyncio
from concurrent.futures import Future
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.desktop_news import NewsTab


class DesktopNewsTabTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(self.root.destroy)
        self.book = ttk.Notebook(self.root)
        self.book.pack()
        self.chat = ttk.Frame(self.book)
        self.book.add(self.chat, text='Chats')
        self.book.add(ttk.Frame(self.book), text='Stories')
        self.pending = []
        def submit(coro, success, failure):
            request = Future()
            self.pending.append((coro, success))
            return request
        self.app = SimpleNamespace(notebook=self.book, ui_account='first', service=SimpleNamespace(backend=SimpleNamespace(client=object())),
                                   stage='ready', closing=False, chat_page=self.chat, worker=SimpleNamespace(submit=submit), jump_message=Mock())
        self.tab = NewsTab(self.app)
        self.root.update()
        self.addCleanup(lambda: [entry[0].close() for entry in self.pending])

    def deliver(self):
        coro, success = self.pending.pop(0)
        success(asyncio.run(coro))
        self.root.update()

    def test_on_demand_dedup_open_and_late_account_response(self):
        rows = [{'peer':-1000000000007,'id':31,'channel':'Test','text':'News','media':'','date':100}]
        page={'status':'ok','rows':rows,'cursor':[100,7,31],'more':True,'sponsored':[],'ad_policy':{}}
        source = AsyncMock(return_value=page)
        with patch('tg_ascii.desktop_news.news_page',source):
            self.assertIsNone(self.tab.listing)
            self.assertFalse(self.pending)
            self.book.select(self.tab.page)
            self.root.update()
            self.deliver()
            self.tab.load()
            self.deliver()
            self.assertEqual(self.tab.listing.size(),1)
            self.tab.listing.selection_set(0)
            self.tab.open()
            self.root.update()
            self.app.jump_message.assert_called_once_with(31,-1000000000007)
            self.assertEqual(self.tab.listing.size(),0)
            self.book.select(self.tab.page)
            self.root.update()
            self.app.ui_account='second'
            self.deliver()
            self.assertEqual(self.tab.listing.size(),0)

    def test_sponsored_placement_and_confirmation_across_pages(self):
        self.root.geometry('650x500')
        row = {'peer':-1000000000007, 'id':1, 'channel':'Test', 'text':'Original', 'media':''}
        ad = {'id':'6162', 'title':'Sponsor', 'text':'Synthetic creative', 'url':'https://example.test/',
              'recommended':True, 'button':'Visit'}
        first = {'status':'ok','rows':[row],'cursor':[123,7,1],'more':True,'sponsored':[ad],
                 'ad_policy':{'first_after_posts':2,'posts_between':3}}
        second = dict(first, rows=[row,dict(row,id=2)], sponsored=[], more=False)
        with patch('tg_ascii.desktop_news.news_page', AsyncMock(side_effect=[first, second])), \
                patch('tg_ascii.desktop_news.news_ad_event', AsyncMock(return_value=True)) as event:
            self.book.select(self.tab.page)
            self.root.update()
            self.deliver()
            self.assertEqual(self.tab.rows, [row])
            self.tab.load()
            self.deliver()
            self.assertEqual(self.tab.rows, [row,dict(row,id=2),ad])
            self.assertFalse(self.pending)
            self.tab.listing.selection_set(2)
            self.tab.describe()
            self.root.update()
            self.assertEqual(self.tab.open_button['text'], 'Visit')
            self.deliver()
            event.assert_awaited_once_with(self.app.service.backend.client,'6162')
            with patch('tg_ascii.desktop_news.messagebox.askyesno', return_value=False), \
                    patch('webbrowser.open') as browser:
                self.tab.open()
                browser.assert_not_called()
                self.assertFalse(self.pending)

    def test_short_tab_switch_keeps_rows_and_selection_until_expiry(self):
        row = dict(peer=1, id=1, channel='Test', text='example', media='')
        source = AsyncMock(return_value=dict(status='ok', rows=[row], cursor=None, more=False, sponsored=[], ad_policy={}))
        with patch('tg_ascii.desktop_news.news_page', source):
            self.book.select(self.tab.page)
            self.root.update()
            self.deliver()
            self.tab.listing.selection_set(0)
            for _ in range(3):
                self.book.select(self.chat)
                self.root.update()
                self.book.select(self.tab.page)
                self.root.update()
            self.assertEqual(self.tab.selected_row(), row)
            self.assertEqual(self.pending, [])
            self.book.select(self.chat)
            self.root.update()
            self.tab.loaded_at -= self.tab.REUSE_SECONDS + 1
            self.book.select(self.tab.page)
            self.root.update()
            self.assertEqual(len(self.pending), 1)
            self.deliver()
            self.assertEqual(source.await_count, 2)

    def test_replacing_client_discards_hidden_page(self):
        row = dict(peer=1, id=1, channel='Test', text='example', media='')
        source = AsyncMock(return_value=dict(status='ok', rows=[row], cursor=None, more=False, sponsored=[], ad_policy={}))
        with patch('tg_ascii.desktop_news.news_page', source):
            self.book.select(self.tab.page)
            self.root.update()
            self.deliver()
            self.book.select(self.chat)
            self.root.update()
            self.app.service.backend.client = object()
            self.book.select(self.tab.page)
            self.root.update()
            self.assertEqual(self.tab.listing.size(), 0)
            self.assertEqual(len(self.pending), 1)
