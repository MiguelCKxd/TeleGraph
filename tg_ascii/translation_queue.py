"""One bounded, cancellable translation job; no global UI/network lock."""
import asyncio
import time
from .i18n import LANGUAGES

REQUEST_TIMEOUT=25
BATCH_SIZE=20
FAILURE_CACHE_LIMIT=3000
SUPPORTED_LANGUAGES=frozenset(code.split('-')[0] for code in LANGUAGES)


def remember_failures(app, keys):
    app.translation_failed.update(keys)
    while len(app.translation_failed)>FAILURE_CACHE_LIMIT:
        app.translation_failed.pop()


async def request(backend,peer,ids,language):
    return await asyncio.wait_for(backend.translate_messages(peer,ids,language,premium=True),REQUEST_TIMEOUT)


def direction(app):
    prefs = getattr(app, 'preferences', None)
    values = prefs if isinstance(prefs, dict) else getattr(prefs, 'values', {})
    value = values.get('translation_scope') if isinstance(values, dict) else None
    return value if value in ('sent', 'received') else 'all'


def eligible(value, message):
    return value == 'all' or getattr(message, 'outgoing', None) is (value == 'sent')


def invalidate(app):
    job = getattr(app, '_translation_job', None)
    app._translation_token = object()
    app._translation_job = app._translation_scope = None
    if job is not None:
        job.cancel()
    getattr(app, 'translation_pending', set()).clear()
    app._translation_attempted = set()
    app._translation_after = app._translation_retry_count = 0


def trim_cache(app, value):
    if value == 'all':
        return
    directions = getattr(app, '_translation_directions', {})
    for message in getattr(app, 'messages', ()):
        if hasattr(message, 'outgoing'):
            directions[app.ui_account, app.active, message.id] = message.outgoing
    sent = value == 'sent'
    cache = getattr(app, 'translated', {})
    for key in tuple(cache):
        if directions.get(key[:3]) is not sent:
            cache.pop(key, None)
    getattr(app, '_translation_originals', set()).intersection_update(cache)
    failed = getattr(app, 'translation_failed', set())
    failed.difference_update(key for key in tuple(failed) if directions.get(key[:3]) is not sent)


def watch_scope(owner):
    """Invalidate before widget rebuilds, including independent topics and windows."""
    previous = direction(owner)

    def changed():
        nonlocal previous
        value = direction(owner)
        if previous == value or owner.closed or owner.closing:
            return
        previous = value
        views = []
        for app in (owner, *tuple(getattr(owner, '_app_windows', ()))):
            for view in (app, *tuple(getattr(app, '_chat_windows', ()))):
                if not getattr(view, 'closed', False) and not any(view is existing for existing in views):
                    views.append(view)
                    invalidate(view)
                    trim_cache(view, value)
        for view in views:
            if (getattr(view, 'stage', 'ready') != 'ready' or getattr(view, 'active', None) is None
                    or not getattr(view, 'chat_translations', None)):
                continue
            # Detached chat windows render independently and don't necessarily
            # schedule automatic translation in their drawing path.
            if hasattr(view, 'request_render'):
                view.request_render()
            elif hasattr(view, 'render_messages'):
                view.render_messages(False)
            if hasattr(view, 'schedule_translations'):
                view.schedule_translations()

    owner.preferences.listeners.append(changed)


def schedule(app):
    from .advanced_features import feature_enabled
    from .chat_capabilities import chat_capabilities
    allowed = feature_enabled(app, 'chat_translation') and (getattr(app, 'thread', None) is not None or chat_capabilities(app).allows('translate'))
    language=app.chat_translations.get(f'{app.ui_account}:{app.active}') if allowed else None
    value = direction(app)
    scope=(app.ui_account,app.active,language,value)
    previous=getattr(app,'_translation_scope',None)
    if previous!=scope:
        invalidate(app)
        if previous and previous[-1] != value:
            trim_cache(app, value)
        app._translation_scope=scope
    if app.demo or app.active is None or language not in SUPPORTED_LANGUAGES:return
    if getattr(app,'_translation_job',None) is not None:return
    if getattr(app, '_translation_retry_count', 0) > 3:return
    if time.monotonic()<getattr(app,'_translation_after',0):return
    account,peer,_,_=scope
    attempted=app._translation_attempted
    visible=[(account,peer,m.id,language,m.text) for m in reversed(app.messages)
             if eligible(value, m) and (m.raw_text if getattr(m,'raw_text',None) is not None else m.text).strip()]
    # History is replaced as the user navigates. Do not retain entire old text
    # strings forever merely to prevent retries within the current view.
    attempted.intersection_update(visible)
    keys=[]
    for key in visible:
        if key not in app.translated and key not in app.translation_failed and key not in attempted:
            keys.append(key)
            if len(keys)==BATCH_SIZE:break
    if not keys:return
    ids = {key[2] for key in keys}
    sent = {(account, peer, m.id): getattr(m, 'outgoing', None) for m in app.messages if m.id in ids}
    token=app._translation_token;app.translation_pending.update(keys)
    def finish():
        if token is not app._translation_token:return False
        app._translation_job=None;app.translation_pending.difference_update(keys)
        # A reply for a still-signed-in account may warm only its own
        # cache. The rendering guard below prevents crossing into a new chat.
        if (scope != getattr(app, '_translation_scope', None) or value != direction(app)
                or language != app.chat_translations.get(f'{account}:{peer}')
                or not feature_enabled(app, 'chat_translation') or getattr(app, 'closed', False)):
            return False
        directions = getattr(app, '_translation_directions', None)
        if directions is None:
            directions = app._translation_directions = {}
        directions.update(sent)
        if len(directions) > FAILURE_CACHE_LIMIT * 2:
            retained = {k[:3] for k in app.translated} | {k[:3] for k in app.translation_failed} | set(sent)
            for identity in directions.keys() - retained:
                del directions[identity]
        attempted.update(keys);return True
    def done(result):
        if not finish():return
        if account not in app.service.entries:return
        for key in keys:
            if key[2] in result:app.translated[key]=result[key[2]]
            else:remember_failures(app,(key,))
        app._translation_retry_count = 0
        # Eviction never causes a render/request loop for long histories.
        while len(app.translated)>3000:app.translated.pop(next(iter(app.translated)))
        app._translation_after=time.monotonic()+.7
        if (account,peer)==(app.ui_account,app.active):
            app.render_messages(False)
            root=getattr(app,'root',None)
            if root is not None:root.after(750,lambda:app.schedule_translations() if scope==getattr(app,'_translation_scope',None) else None)
    def failed(exc):
        if not finish():return
        # A transient outage must not permanently blacklist this chat's text.
        # Retry at most three times automatically; re-entering the chat resets
        # the bounded retry budget. Telegram flood waits are always respected.
        from telethon import errors
        transient = isinstance(exc, (OSError, TimeoutError, errors.FloodWaitError, errors.ServerError)) or getattr(exc, 'message', '') in (
            'TRANSLATE_REQ_QUOTA_EXCEEDED', 'TRANSLATE_REQ_FAILED', 'TRANSLATION_TIMEOUT')
        count = getattr(app, '_translation_retry_count', 0) + 1
        app._translation_retry_count = count
        delay = max(min(300, 30 * (2 ** min(count - 1, 4))), getattr(exc, 'seconds', 0))
        app._translation_after = time.monotonic() + delay
        if transient:
            attempted.difference_update(keys)
            if count <= 3 and getattr(app, 'root', None) is not None:
                app.root.after(int(delay * 1000) + 10,
                    lambda: app.schedule_translations() if scope == getattr(app, '_translation_scope', None) and not getattr(app, 'closed', False) else None)
        else:
            remember_failures(app, keys)
        if (account,peer)==(app.ui_account,app.active):
            from .auth import error_message
            from .i18n import tr
            app.status.set(tr('Translation')+': '+error_message(exc))
    app._translation_job=app.worker.submit(request(app.service.backend,peer,[key[2] for key in keys],language),done,failed)
