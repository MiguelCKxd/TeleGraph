"""Text-only rendering on a TV or a voice route, without a new history request."""
from telethon import types as t
from tg_ascii.i18n import tr


def shared_poll(raw, *, show_pending=False):
    media = getattr(raw, 'media', None)
    if (not isinstance(media, t.MessageMediaPoll) or getattr(raw, 'noforwards', False)
            or getattr(getattr(raw, 'chat', None), 'noforwards', False)
            or getattr(raw, 'ttl_period', None) or getattr(media, 'ttl_seconds', None)
            or getattr(media, 'spoiler', False)):
        return ''
    question = media.poll.question
    if not question.text or any(isinstance(v, t.MessageEntitySpoiler) for v in question.entities or ()):
        return ''
    label = tr('Unread poll votes' if show_pending and getattr(media.results, 'has_unread_votes', False) else 'Poll')
    return f'{label} · {question.text[:900]}'
