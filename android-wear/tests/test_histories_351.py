"""3.5.1: «Keep histories», and deleting one, several, a period or every history entry."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest

from tg_ascii.history_retention import DAY
from tg_ascii.notification_history import NotificationHistory
from tg_ascii_mobile.core import Core, history_range
from tg_ascii_mobile.download_manager import DownloadHistory, MobileDownloads

SRC = Path(__file__).resolve().parents[1] / 'src' / 'tg_ascii_mobile'


def job(index, account='a'):
    return NS(account=account, peer=1, ident=index, name=f'{index}.bin', total=1000 + index, current=0,
              state='ready', error=None, id=f'job{index}')


class MobileDownloadHistory351Tests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.now, self.keep = [1_000_000.0], [None]
        self.history = DownloadHistory(Path(folder.name) / 'h.sqlite3', clock=lambda: self.now[0],
                                       retention=lambda: self.keep[0])
        self.addCleanup(self.history.close)

    def add(self, index, account='a'):
        self.history.record(job(index, account))
        self.now[0] += DAY

    def test_unlimited_keeps_more_than_the_old_cap_and_a_limit_drops_old_entries(self):
        for index in range(260):  # The old history stopped at 200 entries and 30 days.
            self.add(index)
        self.assertEqual(len(self.history.rows('a')), 260)
        self.keep[0] = 30 * DAY
        self.history.prune()
        rows = self.history.rows('a')
        self.assertEqual(len(rows), 30)
        self.assertEqual(rows[0]['total'], 1259)  # Size and date travel with every entry.
        self.assertEqual(rows[0]['stamp'], self.now[0] - DAY)

    def test_delete_one_several_and_a_period_only_in_this_account(self):
        for index in range(5):
            self.add(index)
        self.add(9, account='b')
        ids = [row['id'] for row in self.history.rows('a')]
        foreign = self.history.rows('b')[0]['id']
        self.history.delete('a', [ids[0], foreign])
        self.history.delete('a', ids[1:3])
        self.assertEqual([row['name'] for row in self.history.rows('a')], ['1.bin', '0.bin'])
        self.assertEqual(len(self.history.rows('b')), 1)
        self.history.delete_range('a', *history_range('all', now=self.now[0]))
        self.assertEqual(self.history.rows('a'), [])
        self.assertEqual(len(self.history.rows('b')), 1)
        self.history.clear('b')
        self.assertEqual(self.history.rows('b'), [])


class HistoryRange351Tests(unittest.TestCase):
    def test_presets_and_two_dates(self):
        self.assertEqual(history_range('day', now=10 * DAY), (9 * DAY, 10 * DAY))
        self.assertEqual(history_range('all', now=5), (None, 5))
        self.assertEqual(history_range(None, 200.0, 100), (100.0, 200.0))
        for bad in (('decade', None, None), (None, None, None), (None, 'x', 3), (None, 1, float('nan'))):
            with self.assertRaises(ValueError):
                history_range(*bad)


class MobileHistoryApi351Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.core = core = Core.__new__(Core)
        core.root, core.locked, core.system = root, False, 'Android'
        core.accounts = NS(current='a')
        core.prefs = NS(values={'history_retention_days': 0})
        core.notification_history = NotificationHistory(root / 'n.sqlite3', retention=core.history_retention)
        self.addCleanup(core.notification_history.close)
        manager = core.downloads()
        self.addAsyncCleanup(manager.close)
        for index in range(3):
            manager.history.record(job(index))
            core.notification_history.record('submitted', 'live', f'a:1:{index}', f'n{index}')

    async def test_download_history_delete_range_and_clear(self):
        rows = await self.core.api_download_history('a')
        self.assertEqual(len(rows), 3)
        await self.core.api_download_history_delete([rows[0]['id']], 'a')
        self.assertEqual(len(await self.core.api_download_history('a')), 2)
        await self.core.api_download_history_delete_range('a', period='hour')
        self.assertEqual(await self.core.api_download_history('a'), [])
        with self.assertRaises(PermissionError):
            await self.core.api_download_history_delete([1], 'b')
        with self.assertRaises(ValueError):
            await self.core.api_download_history_delete('1', 'a')

    async def test_notification_history_returns_ids_and_deletes_them(self):
        rows = await self.core.api_notification_history('a')
        self.assertTrue(all(type(row['id']) is int for row in rows))
        await self.core.api_notification_history_delete([rows[0]['id'], rows[1]['id']], 'a')
        self.assertEqual([row['content'] for row in await self.core.api_notification_history('a')], ['n0'])
        await self.core.api_notification_history_delete_range('a', start=0, end=10 ** 12)
        self.assertEqual(await self.core.api_notification_history('a'), [])
        with self.assertRaises(PermissionError):
            await self.core.api_notification_history_delete([1], 'b')

    async def test_retention_setting_prunes_both_histories(self):
        manager = self.core.downloads()
        stamp = manager.history.clock() - 40 * DAY
        db = manager.history._conn()
        with db:
            db.execute('UPDATE download_history SET stamp=? WHERE message_id=0', (stamp,))
        self.core.prefs.values['history_retention_days'] = 30
        self.core.prune_histories()
        self.assertEqual(len(manager.history.rows('a')), 2)
        self.assertEqual(self.core.history_retention(), 30 * DAY)


class HistoryInterface351Tests(unittest.TestCase):
    def test_both_sheets_share_the_tools_and_settings_offer_the_retention(self):
        app_js = (SRC / 'web' / 'app.js').read_text('utf-8')
        for text in ("function historySheet(", "t('Delete selected')", "t('Delete by period…')",
                     "t('Delete the whole history?')", "api('download_history_delete'",
                     "api('notification_history_delete_range'", "history_retention_days",
                     "t('Delete the entries of this period? Saved files are kept.')"):
            self.assertIn(text, app_js)
        self.assertEqual(app_js.count('    historySheet({'), 2)
        snapshot_keys = (SRC / 'core.py').read_text('utf-8')
        self.assertIn("'history_retention_days'", snapshot_keys)


if __name__ == '__main__':
    unittest.main()
