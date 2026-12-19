"""A live notification handler and a relaunched process may receive the same reply."""
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tg_ascii import notifications
from tg_ascii.notification_targets import ReplyTargets


class NotificationClaimTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "targets.sqlite"
        self.live = ReplyTargets(self.database)
        self.target = ("account", 42, 7)
        self.live.put("card", *self.target)
        self.reply = Mock()
        self.reply.target = self.target
        self.adapter = SimpleNamespace(lock=threading.Lock(), targets=self.live,
                                       actions={"card": {"reply": self.reply}})

    def test_live_callback_does_not_repeat_a_claim_by_another_connection(self):
        other = ReplyTargets(self.database)
        self.assertEqual(other.take("card"), self.target)
        with patch.object(notifications, "orphaned_reply"):
            notifications.route_reply(self.adapter, "card", "QA")
        self.reply.assert_not_called()

    def test_database_lock_does_not_revive_a_claimed_target_from_memory(self):
        other = ReplyTargets(self.database)
        self.assertEqual(other.take("card"), self.target)
        conn = sqlite3.connect(self.database)
        self.addCleanup(conn.close)
        conn.execute("BEGIN EXCLUSIVE")
        with patch.object(notifications, "orphaned_reply"):
            notifications.route_reply(self.adapter, "card", "QA")
        self.reply.assert_not_called()
        conn.rollback()
        self.assertTrue(self.live.persistent)

    def test_in_process_only_callback_still_works(self):
        received = []
        self.adapter.actions["local"] = {"reply": received.append}
        notifications.route_reply(self.adapter, "local", "QA")
        self.assertEqual(received, ["QA"])
