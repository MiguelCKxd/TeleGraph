"""One Telegram server-side reminder in the active account's Saved Messages."""
import asyncio
from datetime import datetime, timezone
import time

from telethon import functions, types
from tg_ascii.i18n import tr
from tg_ascii.secret_chats import is_secret_peer

PERIODS = {86400 * days for days in (0, 1, 7, 14, 30, 91, 182, 365)}


def schedule_options(when, repeat_period, silent):
    stamp = int(when)
    if type(repeat_period) is not int or repeat_period not in PERIODS or type(silent) is not bool:
        raise ValueError(tr('Invalid reminder.'))
    # Telegram treats times less than ten seconds away as an immediate send.
    if not time.time() + 15 <= stamp < 2 ** 31 - 2:
        raise ValueError(tr('Choose a future date and time.'))
    return dict(schedule_date=datetime.fromtimestamp(stamp, timezone.utc),
                schedule_repeat_period=repeat_period or None, silent=silent)


class Reminders:
    async def api_date_reminder(self, account, peer, message, when, repeat_period=0, silent=False):
        """Forward exactly the selected message, never to any other destination."""
        backend = self.backend
        self.check_backend_context(account, backend)
        peer, message = int(peer), int(message)
        if not peer or is_secret_peer(peer) or not 0 < message < 2 ** 31:
            raise ValueError(tr('Invalid reminder.'))
        schedule_options(when, repeat_period, silent)
        origin = await asyncio.wait_for(backend.client.get_input_entity(peer), 15)
        self.check_backend_context(account, backend)
        request = functions.messages.ForwardMessagesRequest(
            from_peer=origin, id=[message], to_peer=types.InputPeerSelf(),
            **schedule_options(when, repeat_period, silent))
        return await self._submit_reminder(account, backend, request)

    async def api_note_reminder(self, account, peer, text, when, repeat_period=0, silent=False,
                                spans=(), custom=(), reply_to=None, clear_draft=False):
        """A new note composed in the Reminders screen, independent of the current draft."""
        backend = self.backend
        self.check_backend_context(account, backend)
        if not isinstance(text, str) or not text.strip() or len(text) > 4096:
            raise ValueError(tr('Invalid reminder.'))
        if int(peer) != getattr(backend.client, '_self_id', None):
            raise ValueError(tr('Invalid reminder.'))
        formats, emoji = self.outgoing_format(text, spans, custom)
        from tg_ascii.message_tools import formatted_entities
        request = functions.messages.SendMessageRequest(
            peer=types.InputPeerSelf(), message=text, entities=formatted_entities(text, formats, emoji),
            reply_to=types.InputReplyToMessage(int(reply_to)) if reply_to else None,
            **schedule_options(when, repeat_period, silent))
        result = await self._submit_reminder(account, backend, request)
        if clear_draft:
            self.set_draft(int(peer), '', None)
        return result

    async def _submit_reminder(self, account, backend, request):
        result = await asyncio.wait_for(backend.client(request), 40)
        self.check_backend_context(account, backend)
        for update in getattr(result, 'updates', ()):
            if isinstance(update, types.UpdateNewScheduledMessage):
                return {'ok': True, 'id': update.message.id}
        # Never retry a write with an ambiguous acknowledgement.
        raise ValueError(tr('Check your reminders in Saved Messages.'))
