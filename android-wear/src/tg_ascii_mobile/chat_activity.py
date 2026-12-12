"""4.0.1: what someone is doing in a chat («escribiendo…», «grabando un audio…»), for the native chat list.

The shared core says only «Typing…» or «Sending media…» (telegram_extras.state_event). The mobile core
creates the Telegram client itself (Core.client_factory), so it puts this handler on it first: Telethon
runs the handlers in the order they were added, and the action is noted before the core's own handler
reports the activity. The `typing` event then carries it as `action`. No I/O at import."""

# Telegram's SendMessage…Action → the native lists' code. Anything else is «media».
ACTIONS = {
    'SendMessageTypingAction': 'typing',
    'SendMessageRecordAudioAction': 'voice',
    'SendMessageUploadAudioAction': 'voice',
    'SendMessageRecordRoundAction': 'round',
    'SendMessageUploadRoundAction': 'round',
    'SendMessageRecordVideoAction': 'video',
    'SendMessageUploadVideoAction': 'video',
    'SendMessageUploadPhotoAction': 'photo',
    'SendMessageUploadDocumentAction': 'file',
    'SendMessageChooseStickerAction': 'sticker',
    'SendMessageGamePlayAction': 'game',
    'SendMessageGeoLocationAction': 'location',
    'SendMessageChooseContactAction': 'contact',
}
# Peers whose action is remembered at most (a busy account sees many; the oldest go first).
LIMIT = 512


def action_code(action):
    """The code of a Telegram send action, or None when it ends the activity."""
    name = type(action).__name__
    if name == 'SendMessageCancelAction':
        return None
    return ACTIONS.get(name, 'media')


def typing_peer(update):
    """The chat a typing update is about, as the core numbers chats, or None when it is not one."""
    from telethon import types
    from telethon.utils import get_peer_id
    if isinstance(update, types.UpdateUserTyping):
        return update.user_id
    if isinstance(update, types.UpdateChatUserTyping):
        return -update.chat_id
    if isinstance(update, types.UpdateChannelUserTyping):
        return get_peer_id(types.PeerChannel(update.channel_id))
    return None


def install(client):
    """Notes each chat's latest action on `client` (before the core's handlers are added)."""
    from telethon import events
    actions = client.tg_activity_actions = {}

    async def note(update):
        peer = typing_peer(update)
        if peer is None:
            return
        code = action_code(getattr(update, 'action', None))
        actions.pop(peer, None)
        if code is not None:
            actions[peer] = code
            while len(actions) > LIMIT:
                actions.pop(next(iter(actions)))

    client.add_event_handler(note, events.Raw())
    return client


def action_of(client, peer):
    """The action noted for `peer` on `client`, or «typing» when none was (secret chats, an older core)."""
    return (getattr(client, 'tg_activity_actions', None) or {}).get(peer, 'typing')
