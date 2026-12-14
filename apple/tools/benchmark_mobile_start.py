"""Reproduce the local startup and hidden-window workload. Run like benchmark_news.py."""
import asyncio
import gc
import statistics
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from tg_ascii import offline_store
from tg_ascii.backend import Chat, Message
from tg_ascii_mobile.core import Core, _safe_mimetypes


def measure(label, function):
    samples = []
    for _ in range(5):
        gc.collect()
        start = time.perf_counter()
        function()
        samples.append((time.perf_counter() - start) * 1000)
    print(label, round(statistics.median(samples), 2))


async def cached_list(root):
    core = Core(root, 'iOS')
    core.loop.close()
    core.loop = asyncio.get_running_loop()
    core.prefs = SimpleNamespace(values={'offline_copy': True})
    core.settings_snapshot = core.appearance = Mock(return_value={})
    core.make_accounts()
    core.accounts.current = 'a'
    core.accounts.identities['a'] = 1
    core.accounts.credentials = (12345, 'a' * 32)
    service = core.accounts.service('a')
    client = Mock(session=SimpleNamespace(auth_key=SimpleNamespace(key=b'x' * 256)),
                  connect=AsyncMock(side_effect=simulated_connect),
                  disconnect=AsyncMock(), is_user_authorized=AsyncMock(return_value=True))
    service.client_factory = lambda *a, **k: client
    service.ready = lambda: 'ready'
    core.accounts.register = AsyncMock(side_effect=simulated_profile)
    core.accounts.restore_saved = AsyncMock()
    core.after_login = core.set_stage
    seen = []

    def capture(event, state):
        if event == 'stage' and (state.get('cached_chats') or state['stage'] == 'ready') and not seen:
            assert len(core.visible_chat_rows()) == 2000
            seen.append((time.perf_counter() - start) * 1000)

    core.emit = capture
    start = time.perf_counter()
    core.load_snapshot()
    await core.connect()
    assert core.stage == 'ready'
    await service.close()
    return seen[0]


async def simulated_connect():
    await asyncio.sleep(.5)


async def simulated_profile(*args):
    await asyncio.sleep(.25)


async def return_online(core):
    from tg_ascii.recovery import Recovery
    client = AsyncMock(is_connected=Mock(return_value=True), _updates_error=None)
    service = core.accounts.services['a']
    service.client = client
    service.on_change = None
    service.recovery = Recovery(service)
    service.recovery.last_check = core.loop.time()
    core.outbox = core.emit = Mock()
    core.server = SimpleNamespace(ensure=AsyncMock(return_value=1234))
    await core.resume()
    await asyncio.gather(*core._resume_tasks.values())
    print('warm_return_resets', client.disconnect.await_count)
    print('warm_return_probes', client.await_count)
    print('warm_return_catchups', client.catch_up.await_count)
    await service.recovery.stop()


async def run(root):
    core = Core(root, 'iOS')
    core.loop.close()
    core.loop = asyncio.get_running_loop()
    backend = SimpleNamespace(client=object())
    core.accounts = SimpleNamespace(current='a', services={'a': SimpleNamespace(backend=backend)})
    core.stage = 'ready'
    chats = [Chat(n, f'Grupo {n}') for n in range(1, 2001)]
    history = [Message(n, 'Ana', f'Hola {n}', '12:00') for n in range(1, 201)]
    start = time.process_time()
    offline_store.write(root, 'a', chats, [], {n: history for n in range(1, 61)})
    print('write_cpu_ms', round((time.process_time() - start) * 1000, 2))
    print('snapshot_bytes', offline_store.path(root, 'a').stat().st_size)
    measure('snapshot_ms', core.load_snapshot)
    assert len(core.chats) == 2000 and sum(map(len, core.histories.values())) == 12000
    folder = core.media_folder()
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(4000):
        (folder / f'-100000000{i:04}-1-full.bin').touch()
    measure('media_sweep_ms', core.purge_secret_previews)
    assert len(list(folder.iterdir())) == 4000
    _safe_mimetypes()
    start = time.process_time()
    for _ in range(20):
        _safe_mimetypes()
    print('20_mime_ms', round((time.process_time() - start) * 1000, 3))
    core.in_background = True
    core.sync_folders_soon = Mock()
    core.refresh_chats = AsyncMock()
    for _ in range(20):
        core.on_change('a', 'dialogs', None)
        await asyncio.sleep(0)
    print('hidden_chat_refreshes', core.refresh_chats.await_count)
    core.native_notify_refresh = None
    core.publish_wear_appearance = core.keep_connected = core.sync_incoming_call_notification = Mock()
    core.siri_vocabulary.sync = Mock()
    await core.api_app_visible()
    await asyncio.sleep(0)
    print('total_chat_refreshes', core.refresh_chats.await_count)
    await return_online(core)
    print('first_list_ms', round(statistics.median([await cached_list(root) for _ in range(5)]), 2))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temporary:
        asyncio.run(run(Path(temporary)))
