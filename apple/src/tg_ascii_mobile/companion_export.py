"""Offer a complete chat export on the unlocked phone. Companions never receive the archive."""
import asyncio
import json
from uuid import UUID


def require_phone(core, account, backend):
    if (not account or core.account != account or backend is None or core.backend is not backend
            or core.locked or core.in_background or core.stage != 'ready'):
        raise ValueError('Abre TeleGraph en el iPhone, desbloquéalo y selecciona la misma cuenta.')


async def offer(core, account, peer, source, request_id, still_authorized):
    from tg_ascii.secret_chats import is_secret_peer
    if type(peer) is not int or peer == 0 or is_secret_peer(peer):
        raise ValueError('Este chat no admite exportación.')
    if not isinstance(request_id, str):
        raise ValueError('Solicitud de exportación no válida.')
    request_id = str(UUID(request_id))
    backend = core.backend
    require_phone(core, account, backend)
    if not still_authorized():
        raise ValueError('La conexión con el compañero ha cambiado.')
    if getattr(core, '_companion_export_busy', False):
        raise ValueError('Hay otra solicitud en curso. Vuelve a intentarlo.')
    core._companion_export_busy = True
    try:
        # Ask the same account-bound policy used by the phone's export panel.
        await asyncio.wait_for(core.api_export_info(peer=peer, account=account), 10)
        require_phone(core, account, backend)
        if not still_authorized():
            raise ValueError('La conexión con el compañero ha cambiado.')
        last = getattr(core, '_companion_export_last', {})
        identity = (account, peer, request_id)
        if last.get(source) == identity:
            return {'accepted': True}
        event = json.dumps({'type': 'companion_export_request', 'account': account, 'data': {
            'source': source, 'request_id': request_id, 'account': account, 'peer': peer}})
        # Only the main phone page implements the companion confirmation dialog.
        for window in core.subscribers:
            if getattr(window, 'window_account', None) is not None:
                continue
            overflow = getattr(window, 'would_overflow', None)
            if window.full() or (overflow and overflow(event)):
                continue
            window.put_nowait(event)
            last[source] = identity
            core._companion_export_last = last
            return {'accepted': True}
        raise ValueError('Abre TeleGraph en el iPhone para confirmar la exportación.')
    finally:
        core._companion_export_busy = False


async def watch_offer(core, request, reachable):
    account, backend = core.account, core.backend
    require_phone(core, account, backend)
    mode, owner = request.get('mode'), request.get('account')
    if mode == 'own':
        identity = getattr(backend.client, '_self_id', None)
        if not identity:
            me = await asyncio.wait_for(backend.client.get_me(), 5)
            identity = getattr(me, 'id', None)
        if not identity or owner != f'watch:{identity}':
            raise ValueError('Selecciona en el iPhone la misma cuenta que en el Apple Watch.')
    elif mode != 'phone' or owner != account:
        raise ValueError('La cuenta del Apple Watch ha cambiado.')
    return await offer(core, account, request.get('peer'), 'apple_watch', request.get('request_id'),
                       lambda: core.backend is backend and reachable())
