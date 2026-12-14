"""4.3: voice and round video transcriptions, as Telegram shows them: asked for from the message's own «→A»
button, drawn under the player and kept, so the chat shows them again next time.

Telegram may answer «pending» and finish later with UpdateTranscribedAudio; the open chat then gets a
``transcript`` event with the final text. Each account keeps its own small file next to its other data."""
import asyncio
import json
import os

KEPT_TRANSCRIPTS = 600
TRANSCRIBE_TIMEOUT = 90


class MobileTranscripts:
    def _transcripts_path(self, account):
        if not isinstance(account, str) or not account or '/' in account:
            raise ValueError('Invalid account')
        return self.root / 'mobile' / f'transcripts-{account}.json'

    def _transcripts(self, account):
        """{(peer, message): {'text', 'pending', 'id'}} of the account, read once."""
        cache = self.__dict__.setdefault('_transcript_cache', {})
        if account not in cache:
            kept = {}
            try:
                for row in json.loads(self._transcripts_path(account).read_text('utf-8')):
                    kept[(int(row['peer']), int(row['message']))] = {
                        'text': str(row.get('text') or ''), 'pending': False, 'id': row.get('id')}
            except (OSError, ValueError, TypeError, KeyError):
                pass
            cache[account] = kept
        return cache[account]

    def _keep_transcripts(self, account):
        rows = [{'peer': peer, 'message': message, 'text': item['text'], 'id': item.get('id')}
                for (peer, message), item in self._transcripts(account).items() if not item['pending'] and item['text']]
        path = self._transcripts_path(account)
        partial = path.with_name(path.name + '.partial')
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            partial.write_text(json.dumps(rows[-KEPT_TRANSCRIPTS:]), encoding='utf-8')
            os.replace(partial, path)
        except (OSError, TypeError, ValueError):
            partial.unlink(missing_ok=True)

    def forget_transcripts(self, account):
        self.__dict__.setdefault('_transcript_cache', {}).pop(account, None)
        try:
            self._transcripts_path(account).unlink(missing_ok=True)
        except (OSError, ValueError):
            pass

    def attach_transcripts(self, peer, rows):
        """Message rows of a chat get the transcription already made of them."""
        account = self.account
        try:
            kept = self._transcripts(account)
        except ValueError:
            return rows
        for row in rows:
            if row and (row.get('voice') or row.get('round')):
                item = kept.get((int(peer), int(row['id'])))
                if item is not None:
                    row['transcript'] = item['text']
                    row['transcript_pending'] = item['pending']
        return rows

    def _record_transcript(self, account, peer, message, text, pending, ident):
        kept = self._transcripts(account)
        kept[(int(peer), int(message))] = {'text': text, 'pending': bool(pending), 'id': ident}
        while len(kept) > KEPT_TRANSCRIPTS:
            kept.pop(next(iter(kept)))
        if not pending:
            self._keep_transcripts(account)
        if account == self.account:
            self.emit('transcript', {'peer': int(peer), 'id': int(message), 'text': text, 'pending': bool(pending)})

    async def api_transcribe(self, peer, id):
        """Transcribe a voice or round video message; the text also stays for next time."""
        from telethon import errors
        from tg_ascii.i18n import tr
        account, backend = self.account, self.backend
        if backend is None:
            raise ConnectionError('offline')
        kept = self._transcripts(account).get((int(peer), int(id)))
        if kept is not None and not kept['pending'] and kept['text']:
            return {'text': kept['text'], 'pending': False}
        self.watch_transcriptions(getattr(backend, 'client', None))
        try:
            result = await asyncio.wait_for(backend.transcribe_audio(int(peer), int(id)), TRANSCRIBE_TIMEOUT)
        except errors.PremiumAccountRequiredError:
            raise ValueError(tr('Transcribing voice messages requires Telegram Premium.'))
        text = self.text(getattr(result, 'text', '') or '')
        pending = bool(getattr(result, 'pending', False))
        self._record_transcript(account, peer, id, text, pending, getattr(result, 'transcription_id', None))
        return {'text': text, 'pending': pending}

    def watch_transcriptions(self, client):
        """Telegram finishes a pending transcription with UpdateTranscribedAudio: the open chat gets its text."""
        from telethon import TelegramClient, events, types
        if not isinstance(client, TelegramClient) or getattr(client, '_tg_transcript_events', False) is True:
            return

        async def finished(update):
            backend = self.backend
            if getattr(backend, 'client', None) is not client or self.locked:
                return
            from telethon import utils
            peer = utils.get_peer_id(update.peer)
            self._record_transcript(self.account, peer, update.msg_id, self.text(update.text or ''),
                                    bool(update.pending), update.transcription_id)

        client.add_event_handler(finished, events.Raw(types.UpdateTranscribedAudio))
        client._tg_transcript_events = True
