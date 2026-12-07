"""3.5.1: «Keep histories» setting, deleting one entry and clearing the notification history."""
import tempfile
import unittest
from pathlib import Path

from datetime import date, timezone

from tg_ascii.history_retention import DAY, day_range, period_range, retention_days, retention_seconds
from tg_ascii.notification_history import NotificationHistory


class RetentionSettingTests(unittest.TestCase):
    def test_choices_and_default(self):
        self.assertEqual(retention_days({}), 90)
        self.assertEqual(retention_seconds({'history_retention_days': 7}), 7 * DAY)
        self.assertIsNone(retention_seconds({'history_retention_days': 0}))
        for bad in (5, '7', True, None, -1):
            self.assertEqual(retention_days({'history_retention_days': bad}), 90)


class NotificationHistory351Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.now, self.keep = [1_000_000], {'history_retention_days': 1}
        self.journal = NotificationHistory(Path(folder.name) / 'history.sqlite', clock=lambda: self.now[0],
                                           retention=lambda: retention_seconds(self.keep))
        self.addCleanup(self.journal.close)

    def test_retention_follows_the_setting_and_unlimited_keeps_everything(self):
        self.journal.record('received', 'live', 'old')
        self.now[0] += 2 * DAY
        self.assertEqual(self.journal.rows(), [])
        self.keep['history_retention_days'] = 0  # Unlimited: the old entry is shown again, never removed.
        self.assertEqual(len(self.journal.rows()), 1)
        self.now[0] += 1000 * DAY
        self.journal.record('received', 'live', 'new')
        self.assertEqual(len(self.journal.rows()), 2)
        self.keep['history_retention_days'] = 7
        self.journal.prune()
        self.keep['history_retention_days'] = 0
        self.assertEqual(len(self.journal.rows()), 1)

    def test_delete_one_and_clear_all(self):
        for event in ('a', 'b', 'c'):
            self.journal.record('submitted', 'push', event, event.upper())
        rows = self.journal.rows()
        self.journal.delete([rows[1][5]])
        self.assertEqual([row[4] for row in self.journal.rows()], ['C', 'A'])
        self.journal.clear()
        self.assertEqual(self.journal.rows(), [])

    def test_delete_several_and_by_period(self):
        self.keep['history_retention_days'] = 0
        for event in ('old', 'middle', 'new'):
            self.journal.record('submitted', 'push', event, event)
            self.now[0] += DAY
        rows = self.journal.rows()
        self.journal.delete([row[5] for row in rows[:2]])  # Several selected at once.
        self.assertEqual([row[4] for row in self.journal.rows()], ['old'])
        for event in ('a', 'b'):
            self.journal.record('submitted', 'push', event, event)
        self.journal.delete_range(*period_range('hour', self.now[0]))
        self.assertEqual([row[4] for row in self.journal.rows()], ['old'])
        self.journal.delete_range(*period_range('all', self.now[0]))
        self.assertEqual(self.journal.rows(), [])


class PeriodTests(unittest.TestCase):
    def test_presets_and_whole_days(self):
        self.assertEqual(period_range('day', 10 * DAY), (9 * DAY, 10 * DAY))
        self.assertEqual(period_range('all', 5), (None, 5))
        with self.assertRaises(ValueError):
            period_range('year', 0)
        start, end = day_range(date(2026, 12, 7), date(2026, 12, 5), timezone.utc)
        self.assertEqual(end - start, 3 * DAY)


if __name__ == '__main__':
    unittest.main()
