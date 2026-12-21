"""Cloud drafts belong to one account, forum and topic, never to the parent chat."""
import asyncio
from pathlib import Path
import weakref


def topic_scope(owner):
    """Only the main slot is shared. Duplicated windows keep independent text."""
    if not owner.startswith('topic:'):
        return None
    parts = owner.split(':')
    if len(parts) != 3 or not parts[1] or not valid_id(parts[2]):
        return None
    return parts[1], int(parts[2])


def valid_id(value):
    return value.isascii() and value.isdecimal() and len(value) <= 10 and 0 < int(value) < 2**31


def slot_account(owner):
    parts = owner.split(':')
    if parts[0] in ('topic', 'thread') and len(parts) in (3, 4) and all(valid_id(x) for x in parts[2:]):
        return parts[1]
    return owner


def edited_record(previous, record):
    """An old local draft must never be published simply by opening the topic."""
    from .drafts import draft_content, valid_record
    checked = valid_record(record)
    if previous:
        checked['unsupported'] = previous['unsupported']
    before = previous or valid_record({})
    changed = draft_content(before) != draft_content(checked)
    if not before.get('topic_sync') and not checked['text'] and not checked['reply']:
        # Clearing an old device-only edit must not erase a separate Telegram draft.
        checked['pending'] = False
        return checked
    if changed or before.get('topic_sync'):
        checked['topic_sync'] = True
    checked['pending'] = changed or before['pending']
    return checked


def persist(window, previous, record, capture_only):
    record = edited_record(previous, record)
    if record['files'] and not window.app.demo:
        # Clipboard images and recordings live in application-owned temporary folders.
        # Let the normal background flush copy them before those folders go away.
        roots = [Path(folder.name).resolve() for folder in getattr(window.app, 'media_temps', ())]
        for index, name in enumerate(record['files']):
            path = Path(name).resolve()
            if any(path.is_relative_to(root) for root in roots):
                record['files'][index] = window.draft_store.register_asset(path)
    deferred = getattr(window, '_incoming_while_sending', None)
    if deferred:
        # A failed or interrupted send stays on this device. Do not upload it over
        # another client's new draft, including while closing this window.
        record['unsupported'] = deferred['unsupported']
        record['pending'] = False
        record.pop('topic_sync', None)
    window._draft_edited = record['pending']
    window.draft_store.put(window.draft_account, window.peer, record, pending=record['pending'])
    preview(window.app, window.account, window.peer, window.topic_id, record)
    if not capture_only:
        save(window, record)


def finish_send(window, sent):
    """Consume only updates that arrived while this topic's editor was locked."""
    incoming = getattr(window, '_incoming_while_sending', None)
    if not incoming:
        return False
    if not sent:
        window.persist_draft()
        window._incoming_while_sending = None
        return True
    window._incoming_while_sending = None
    window.draft_job.cancel()
    window.editor.edit_modified(False)
    window._draft_edited = False
    incoming['topic_sync'] = True
    window.remote_draft(incoming)
    preview(window.app, window.account, window.peer, window.topic_id, incoming)
    save(window, incoming)
    return True


def save(window, record):
    """Use the app queue even if the embedded topic is about to disappear."""
    manager, account = window.app.draft_manager, window.account
    owner = weakref.ref(window)

    async def write():
        await asyncio.to_thread(manager.store.flush)
        if record and record['pending'] and record.get('topic_sync') and not record['unsupported']:
            await manager.sync_pending(account)

    def done(_):
        view = owner()
        if view is not None and not view.closed:
            latest = view.draft_store.get(view.draft_account, view.peer)
            view._draft_edited = bool(latest and latest['pending'])
    window.app.worker.submit(write(), done, manager.failed)


def set_preview(row, record):
    """Keep local attachments and private reply details out of the list."""
    text = record.get('text', '')
    present = bool(text or record.get('files') or record.get('reply') or record.get('unsupported'))
    if row.get('draft', '') == text and row.get('has_draft', False) == present:
        return False
    row.update(draft=text, has_draft=present)
    return True


def preview(app, account, peer, topic, record):
    for browser in tuple(getattr(app, '_topic_browsers', ())):
        if (browser.account, browser.peer) != (account, peer) or not browser.valid():
            continue
        row = browser.row(topic)
        if row is not None and set_preview(row, record):
            from .desktop_forums import topic_label
            if browser.tree.exists(str(topic)):
                browser.tree.item(str(topic), text=topic_label(row)[0])


def apply_remote(manager, account, peer, topic, record, *, from_snapshot=False):
    from .drafts import draft_content, valid_record
    app = manager.app
    if account not in app.service.entries or account in getattr(app, '_logging_out_accounts', ()):
        return
    if type(topic) is not int or not 0 < topic < 2**31:
        return
    owner = f'topic:{account}:{topic}'
    if not from_snapshot:
        key = (account, (peer, topic))
        manager._remote_versions[key] = manager._remote_versions.get(key, 0) + 1
    incoming = valid_record(record)
    if incoming is None:
        return
    windows = [window for window in tuple(getattr(app, '_chat_windows', ()))
               if not window.closed and window.peer == peer and getattr(window, 'draft_account', '') == owner]
    captured = False
    for window in windows:
        window.show_draft_warning(incoming['unsupported'])
        if window.busy:
            # Empty updates and echoes of the outgoing text are not a new draft.
            sending = dict(text=window.editor.get('1.0', 'end-1c'), formats=window.snapshot_formats(),
                           custom=window.editor.snapshot_custom(), reply=window.reply_to)
            newer = incoming['unsupported'] or (
                (incoming['text'] or incoming['reply']) and draft_content(incoming) != draft_content(sending))
            window._incoming_while_sending = incoming if newer else None
            return
        if window.draft_job.job is not None or window.editor.edit_modified():
            captured = incoming['unsupported']
            window.persist_draft(capture_only=captured)
    previous = manager.store.get(owner, peer)
    if previous:
        local_only = not previous.get('topic_sync') and (previous['text'] or previous['reply'])
        if (previous['pending'] or local_only) and draft_content(previous) != draft_content(incoming):
            # Keep the local edit, but never sync it over a richer remote draft.
            if captured or incoming['unsupported'] != previous['unsupported']:
                previous['unsupported'] = incoming['unsupported']
                manager.store.put(owner, peer, previous, pending=previous['pending'])
                preview(app, account, peer, topic, previous)
                if not from_snapshot:
                    app.worker.submit(asyncio.to_thread(manager.store.flush), lambda _: None, manager.failed)
            return
        incoming['files'] = previous['files']
        if 'photo_quality' in previous:
            incoming['photo_quality'] = previous['photo_quality']
    incoming['topic_sync'] = True
    manager.store.put(owner, peer, incoming, pending=False)
    for window in windows:
        window._draft_edited = False
        if not previous or draft_content(previous) != draft_content(incoming):
            window.remote_draft(incoming)
    preview(app, account, peer, topic, incoming)
    if not from_snapshot:
        app.worker.submit(asyncio.to_thread(manager.store.flush), lambda _: None, manager.failed)


def previous_topics(store, account):
    with store._lock:
        return {(int(peer), scope[1]) for owner, chats in store.records.items()
                if (scope := topic_scope(owner)) and scope[0] == account
                for peer, record in chats.items() if record.get('topic_sync')}
