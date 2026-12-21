"""Race regressions for Android's actual StateFlow models, using only the localhost preview."""
import asyncio
from pathlib import Path
import tempfile
import unittest

from tg_ascii_mobile.server import Server

if __package__:
    from . import test_native_store_40 as store_tests
else:
    import test_native_store_40 as store_tests


KOTLIN = r"""
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.first
import org.json.JSONObject
import org.tgas.nativeui.*

fun main(args: Array<String>) = runBlocking {
    val scope = CoroutineScope(coroutineContext + SupervisorJob())
    val client = TGClient(args[0].toInt(), args[1])
    val store = TGStore(client, scope)
    val failures = mutableListOf<String>()
    fun expect(ok: Boolean, label: String) { if (!ok) failures.add(label) }
    store.start()
    try {
        val owner = requireNotNull(withTimeout(5000) { store.state.first { it.stage == TGStage.READY } }.account)
        fun event(record: JSONObject, topic: Any = 1): TGEvent {
            val payload = JSONObject().put("account", owner).put("peer", -810L)
                .put("thread_root", topic).put("record", record)
            return TGEvent("draft", payload, owner)
        }
        val empty = JSONObject().put("text", "")
        expect((event(empty).data as JSONObject).draftFor(owner, 1L) === empty, "valid clearing event lost")
        expect((event(JSONObject()).data as JSONObject).draftFor(owner, 1L) == null, "absent text clears a draft")
        expect((event(empty, 1.5).data as JSONObject).draftFor(owner, 1L) == null, "fractional topic clears another draft")
        expect((event(empty, 0).data as JSONObject).draftFor(owner, null) == null, "zero topic clears main draft")

        // Hold the opening page while newer events for its rows arrive.
        val opening = launch { store.forums.show(-810L) }
        client.call("test_topics_wait", emptyMap())
        store.forums.receiveDraft(event(JSONObject().put("text", "fresh")))
        store.forums.reactionCount(-810L, 1L, 0, polls = true)
        client.call("test_topics_release", emptyMap())
        opening.join()
        val topic = store.forums.state.value.topics!!.single()
        expect(topic.draft == "fresh" && topic.hasDraft, "stale page dropped a live draft")
        expect(topic.pollVotes == 0, "stale page resurrected read poll votes")
        store.forums.refresh()
        val newer = store.forums.state.value.topics!!.single()
        expect(!newer.hasDraft && newer.pollVotes == 3, "newer page could not replace previous events")

        val notify = store.notifications
        notify.kind("groups", "Groups")
        val previous = notify.state.value.sheet as TGNotifySheet.Form
        notify.sounds()
        expect(!notify.save(previous, emptyMap(), "none", "", "keep"), "dismissed sound form could write")
        notify.reactions()
        val reactions = notify.state.value.sheet as TGNotifySheet.Reactions
        notify.dismiss()
        expect(!notify.saveReactions(reactions, emptyMap(), true, "none", reactions.contacts),
            "dismissed poll sound form could write")
        val loading = launch { notify.chat(201L, "Test") }
        client.call("test_tones_wait", emptyMap())
        notify.sounds()
        client.call("test_tones_release", emptyMap())
        loading.join()
        expect(notify.state.value.sheet === TGNotifySheet.Sounds, "delayed sound list replaced a newer screen")
        check(failures.isEmpty()) { failures.joinToString() }
    } finally {
        store.stop()
        scope.cancel()
    }
}
"""


class AndroidCloudEvents(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(store_tests.native.kotlin_toolchain(), 'Requires Kotlin')
    async def test_stale_forum_and_notifications_events(self):
        core = store_tests.preview.PreviewCore('cloud-events')
        core.command('ready')
        original = core.call
        topics, tones, allow_topics, allow_tones = (asyncio.Event() for _ in range(4))
        writes = []

        async def hold(name, params):
            if name in ('test_topics_wait', 'test_tones_wait'):
                return await asyncio.wait_for((topics if name == 'test_topics_wait' else tones).wait(), 5)
            if name in ('test_topics_release', 'test_tones_release'):
                (allow_topics if name == 'test_topics_release' else allow_tones).set()
                return True
            if name == 'forum_topics' and params['peer'] == -810:
                topics.set()
                await asyncio.wait_for(allow_topics.wait(), 5)
                return dict(topics=[dict(id=1, title='General', poll_votes=3, draft='', has_draft=False)])
            if name == 'notify_preferences' and params.get('peer') == 201:
                tones.set()
                await asyncio.wait_for(allow_tones.wait(), 5)
            if name in ('save_notify_preferences', 'save_notify_reactions', 'save_notify_contacts'):
                writes.append(name)
            return await original(name, params)

        core.call = hold
        with tempfile.TemporaryDirectory() as folder:
            classes = await store_tests.AndroidStore().compile_store(Path(folder), KOTLIN)
            server = Server(core)
            port = await server.start()
            process = None
            try:
                process = await asyncio.create_subprocess_exec(
                    store_tests.native.kotlin_toolchain()[0], '-cp', classes, 'MainKt', str(port), core.token,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                _, errors = await asyncio.wait_for(process.communicate(), 25)
            finally:
                allow_topics.set()
                allow_tones.set()
                if process is not None and process.returncode is None:
                    process.kill()
                    await process.wait()
                server.server.close()
        self.assertEqual(process.returncode, 0, errors.decode())
        self.assertEqual(writes, [])
