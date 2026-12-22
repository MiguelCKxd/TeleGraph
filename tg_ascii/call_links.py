"""One Telegram conference link per explicit action. Creating a link does not join the call."""
import asyncio
import re
import secrets


async def create_link(client):
    from telethon import functions, types
    response = await asyncio.wait_for(client(functions.phone.CreateConferenceCallRequest(
        join=False, random_id=secrets.randbelow(2**31 - 1) + 1)), 30)
    for update in response.updates:
        if not isinstance(update, types.UpdateGroupCall) or not isinstance(update.call, types.GroupCall):
            continue
        call = update.call
        link = call.invite_link or ''
        if call.creator and call.conference and re.fullmatch(r'https://t\.me/call/[a-zA-Z0-9_-]{1,512}', link):
            return link, types.InputGroupCall(call.id, call.access_hash)
    raise ValueError('Call link unavailable.')


async def revoke_link(client, call):
    from telethon import functions
    await asyncio.wait_for(client(functions.phone.DiscardGroupCallRequest(call)), 30)
