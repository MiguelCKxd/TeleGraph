import copy
import datetime
from dataclasses import replace
import json
import tracemalloc
import unittest
import weakref

from tg_ascii.backend import Message
from tg_ascii.tl_codec import decode_record, encode_record


class MessageStorageTests(unittest.TestCase):
    def test_existing_offline_record_round_trips_with_missing_optional_fields(self):
        stored = {"id": 9, "sender": "QA", "text": "Café", "time": "13:20",
                  "outgoing": True, "reply_to_id": 7, "unknown_future_field": 1}
        message = decode_record(Message, stored)
        self.assertEqual((message.text, message.reply_to_id, message.ttl_period), ("Café", 7, 0))
        message.read = True
        restored = decode_record(Message, json.loads(json.dumps(encode_record(message))))
        self.assertEqual(restored, message)
        self.assertEqual(replace(restored, id=10).id, 10)

    def test_transient_metadata_survives_copy_without_entering_the_offline_record(self):
        message = Message(8, "QA", "texto", "13:21")
        self.assertIs(weakref.ref(message)(), message)
        self.assertFalse(hasattr(message, "expires_at"))
        message.expires_at = 120
        for clone in (copy.copy(message), copy.deepcopy(message)):
            self.assertEqual(clone, message)
            self.assertEqual(clone.expires_at, 120)
        self.assertNotIn("expires_at", encode_record(message))

    def test_a_message_keeps_its_fields_in_slots_not_in_a_dictionary(self):
        # 4.0 (review of the message model): 2.100 realistic messages took 3,7 MiB with
        # the plain dataclass and 1,1 MiB with slots. Each one must stay well under 1 KiB.
        now = datetime.datetime.now(datetime.timezone.utc)
        tracemalloc.start()
        start = tracemalloc.get_traced_memory()[0]
        messages = [Message(index, "Ana", "nos vemos mañana a las diez", "12:00", index % 2 == 0,
                            raw_text="nos vemos mañana a las diez", sender_id=7, date=now)
                    for index in range(1000)]
        used = tracemalloc.get_traced_memory()[0] - start
        tracemalloc.stop()
        self.assertLess(used / len(messages), 1024)
        self.assertEqual(messages[3].text, "nos vemos mañana a las diez")
