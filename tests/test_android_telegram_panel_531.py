"""Exercise the actual Android navigation model and TGClient against a local synthetic server."""
import asyncio
from pathlib import Path
import tempfile
import unittest

from tg_ascii_mobile.server import Server

if __package__:
    from . import test_native_store_40 as existing
else:
    import test_native_store_40 as existing


PROGRAM = r'''
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.first
import org.tgas.nativeui.*

fun main(args: Array<String>) = runBlocking {
    val scope = CoroutineScope(coroutineContext + SupervisorJob())
    val client = TGClient(args[0].toInt(), args[1])
    val store = TGStore(client, scope)
    store.start()
    try {
        val account = requireNotNull(withTimeout(5000) { store.state.first { it.stage == TGStage.READY } }.account)
        withTimeout(5000) { store.chats.state.first { it.archiveSummary.total != null } }
        // Hold the response to a refresh until the local client has applied a newer archive push.
        suspend fun archiveStep(page: String) {
            client.forAccount(account).callOnce("telegram_panel",
                mapOf("account" to account, "page" to page, "peer" to -44L, "topic_id" to 19L, "args" to JSONObject()))
        }
        archiveStep("hold_archive")
        val refresh = launch { store.chats.refresh() }
        archiveStep("archive_waiting")
        store.chats.receive(TGEvent("archived_unread", JSONObject().put("total", 7).put("chats", 4), account))
        archiveStep("release_archive")
        refresh.join()
        check(store.chats.state.value.archiveSummary.total == 7)
        store.openPanel("calendar", -44L, 19L)
        val route = store.panel.value!!
        check(route.account == account && route.topic == 19L && route.peer == -44L)
        store.openPanel("posts")
        check(store.panel.value === route)
        val topic = TGForumTopic.from(JSONObject("""{"id":19,"title":"Test","mentions":4}"""))!!
        val chat = TGChat.from(JSONObject("""{"id":-44,"name":"Chat","can_admin":true,"can_send_as":true,"sender_id":88,"sender_name":"Team","mentions":9}"""))!!
        check(topic.mentions == 4 && chat.mentions == 9 && chat.senderId == 88L && chat.senderName == "Team")
        check(chat.canSendAs && chat.canAdmin)
        check(chat.panelItems().none { it.first == "stats" })
        val statsChat = TGChat.from(JSONObject("""{"id":-44,"name":"Chat","kind":"group","can_view_stats":true}"""))!!
        check(statsChat.panelItems().any { it.first == "stats" })
        check(statsChat.copy(kind = "channel").panelItems().any { it.first == "stats" })
        check(statsChat.copy(kind = "user").panelItems().none { it.first == "stats" })
        check(statsChat.copy(kind = "secret").panelItems().isEmpty())
        val invalidStats = TGChat.from(JSONObject("""{"id":-44,"name":"Chat","kind":"group","can_view_stats":"true"}"""))!!
        check(invalidStats.panelItems().none { it.first == "stats" })
        check(tgCalendarCellWidth(0.8f) == 48f && tgCalendarCellWidth(1.5f) == 72f)
        check(tgCalendarCellWidth(Float.NaN) == 48f && tgCalendarCellWidth(2f) == 96f)
        val day = JSONObject("""{"day":2,"title":"2026-03-02","detail":"3","action":{"page":"day"}}""")
        val days = tgCalendarDays(listOf(day, JSONObject("""{"day":2,"detail":"10"}"""), JSONObject().put("day", 99)))
        check(days.size == 1 && days[2]!!.getString("detail") == "13" && day.getString("detail") == "3")
        check(days[2]!!.getJSONObject("action").getString("page") == "day")
        val community = JSONObject("""{"id":-44,"kind":"channel","creator":true}""")
        check(!TGCommunityInfo.from(community)!!.canViewStats)
        val rights = JSONObject().put("can_view_stats", false)
        community.put("rights", rights)
        check(!TGCommunityInfo.from(community)!!.canViewStats)
        rights.put("can_view_stats", true)
        check(TGCommunityInfo.from(community)!!.canViewStats)
        community.put("kind", "user")
        check(TGCommunityInfo.from(community) == null)
        val item = TGPending.list(JSONArray("""[{"key":"1","sender_id":88,"sender_name":"Team"}]""")).single()
        check(item.senderId == 88L && item.senderName == "Team")
        val later = JSONObject("""{"id":42,"scheduled":1800000000,"sender_name":"Channel","sender":"Me"}""")
        check(TGMessage.from(later)!!.sender == "Channel")
        later.remove("sender_name")
        check(TGMessage.from(later)!!.sender == "Me")
        val audio = TGMessage.from(JSONObject("""{"id":16,"voice":true,"media_unread":true,"unseen_mention":true}"""))!!
        check(audio.unseenMention && !audio.mentionCanBeSeen && !audio.copy(voice = false, round = true).mentionCanBeSeen)
        check(audio.copy(mediaUnread = false).mentionCanBeSeen && !audio.copy(mediaUnread = false, out = true).mentionCanBeSeen)
        check(tgInlineQuery("@gif hello") && tgInlineQuery("@gif ") && !tgInlineQuery("@gif") && !tgInlineQuery("not @bot "))
        check(tgQuoteRange("A😊 B", 1, 3) == "😊")
        check(tgQuoteRange("A😊 B", 1, 2) == null && tgQuoteRange("A😊 B", 2, 4) == null)
        check(tgQuoteRange(" ", 0, 1) == null && tgQuoteRange("short", -1, 33) == null)
        val decorated = TGMessage.from(JSONObject("""{"id":300,"member_tag":"guide","gif":true,"effect_id":"8811269555239877640",
          "effect_emoji":"💗","via_username":"@name","preview_size":"small","caption_above":true,"quote_text":"A",
          "quote_peer":211,"quote_offset":2,"expires_at":1900000000}"""))!!
        check(decorated.gif && decorated.memberTag == "guide" && decorated.attribution.contains("@name"))
        check(decorated.effectId == "8811269555239877640" && decorated.effectEmoji == "💗")
        check(decorated.replyQuote == "A" && decorated.quotePeer == 211L && decorated.quoteOffset == 2)
        check(decorated.captionAbove && decorated.previewSize == "small" && decorated.expiresAt == 1900000000L)
        val customBody = decorated.copy(text = "A😊 😁", emoji = listOf(TGDraftEmoji("2", "😊", 1), TGDraftEmoji("3", "😁", 4)))
        check(tgQuotedEmoji(customBody, "😁", 4) == listOf(TGDraftEmoji("3", "😁", 0)))
        check(tgQuotedEmoji(customBody, "😊", 4).isEmpty() && tgQuotedEmoji(customBody, "😁", Int.MAX_VALUE).isEmpty())
        val forum = TGChat.from(JSONObject("""{"id":-103,"kind":"group","protected":true,"forum":true,
            "can_admin":true,"forum_as_messages":true}"""))!!
        check(forum.protected && forum.forumAsMessages && !forum.forwards(listOf(decorated)))
        check(!chat.forwards(listOf(decorated.copy(protected = true))))
        check(forum.managementItems().map { it.first }.containsAll(listOf("forum_view","invites","tags","moderation","protect")))
        check(forum.copy(kind="secret").managementItems().isEmpty())
        val matrix = JSONArray(List(21) { row -> JSONArray(List(21) { it == row }) })
        val code = JSONObject().put("matrix", matrix)
        check(tgPanelMatrix(code)[14][14])
        matrix.getJSONArray(0).put(2, 1)
        check(tgPanelMatrix(code).isEmpty())
        val turns = mutableListOf<TGPanelQuery>()
        val pins = TGPanelMachine(TGPanelQuery("forum_view"), { true }, { query ->
            turns += query
            JSONObject("""{"reorder_token":"test","rows":[{"topic_id":100},{"topic_id":31}]}""")
        }, {}, {}, { "error" })
        pins.start()
        val snapshot = pins.state.value.top!!
        for (invalid in listOf(listOf(31L), listOf(100L, 400L), listOf(100L, 100L), listOf(100L,31L)))
            pins.moveTopics(snapshot, invalid)
        check(turns.size == 1)
        pins.moveTopics(snapshot, listOf(31L, 100L))
        pins.moveTopics(snapshot, listOf(31L, 100L))
        check(turns.size == 2 && turns.last().page == "forum_order" && turns.last().args.getString("token") == "test")
        check(turns.last().args.getJSONArray("order").getLong(0) == 31L && pins.state.value.top!!.query.page == "forum_view")
        val photo = TGGalleryWallpaper.list(JSONArray("""[{"id":"photo-d2","has_file":true,"dark":true,"dimming":43}]""")).single()
        val editor = TGWallpaperEditor.start(chat, "gallery", record=photo)
        check(editor.blurs && !editor.pattern && editor.options().getInt("dimming") == 43)
        check(editor.copy(dimming=0, blur=true).options().getInt("dimming") == 0)
        val options = TGWallpaperOptions.from(JSONObject("""{"dimming":133,"pattern_colors":["#f0ab23","bad","#123456"]}"""))
        check(options.dimming == 100 && options.patternColors == listOf("#f0ab23","#123456"))
        val tint = TGWallpaperEditor.start(chat,"gallery",record=photo.copy(pattern=true),
            current=TGWallpaperChoice(options=options, sync="devices"))
        check(tint.sync == "devices" && !tint.blurs && !tint.options().has("dimming"))
        check(tint.options().getJSONArray("pattern_colors").length() == 2)
        val drawing = TGPattern.parse("""<svg viewBox="0 0 1 1" data-pattern-colors="#aa4422,#ffffff">
            <defs><mask id="silhouette"><g fill="white" opacity=".8"><path d="M0 0H1V1Z"/></g></mask></defs>
            <g mask="url(#silhouette)"><rect fill="url(#pigment)"/></g></svg>""".toByteArray())!!
        check(drawing.patternColors == listOf(0xaa4422L, 0xffffffL) && drawing.opacity == .8f)
        val source = TGChatTheme.from(JSONObject("""{"id":"t","name":"Night","creator":true,"dark":{
            "id":"tone","photo":"photo-d2","intensity":29,"motion":true,"blur":true,
            "incoming_colors":["#ffaa00","#22bb33"],"accent_colors":["#aaeebb","#221100"]}}"""))!!
        val draft = TGThemeDraft.start(source, true, true)
        check(draft.keepsBackground(source) && !draft.copy(blur=false).keepsBackground(source))
        check(draft.matchingPattern(listOf(photo)) == photo)
        val setup = draft.settings()
        check(setup.getString("photo") == "photo-d2" && setup.getBoolean("motion") && setup.getBoolean("blur"))
        check(setup.getJSONArray("incoming_colors").length() == 2 && setup.getString("accent") == "#aaeebb")
        val notices = mutableListOf<String>()
        val sent = mutableListOf<TGPanelQuery>()
        var destination: JSONObject? = null
        var live = true
        var wait = CompletableDeferred<Unit>()
        fun machine() = TGPanelMachine(TGPanelQuery("posts"), { live }, { q ->
            sent.add(q)
            if (q.page == "post_paid" || q.page == "late") wait.await()
            client.forAccount(account).callOnce("telegram_panel",
                mapOf("account" to account, "page" to q.page, "peer" to -44L, "topic_id" to 19L, "args" to q.args)) as JSONObject
        }, { if (it.has("notice")) notices.add(it.getString("notice")) }, { destination = it }, { "error" })
        val model = machine()
        fun top() = model.state.value.top!!
        model.start()
        check(sent.map { it.page } == listOf("posts"))
        model.edit(top(), "query", "part")
        model.edit(top(), "paid", true)
        model.edit(top(), "filter", "bad")
        check(top().values["filter"] == "free")
        model.press(top(), top().body.getJSONObject("submit"))
        check(sent.last().args.getString("query") == "part" && !sent.last().args.has("paid"))
        val page = top()
        check(page.rows.size == 1)
        model.press(page, JSONObject().put("page", "post_paid"))
        check(sent.none { it.page == "post_paid" })
        model.press(page, page.more!!)
        check(top().rows.size == 2 && top().position == page.position && top().more == null)
        check(top().body.panelText("info") == "Updated quota")
        check(sent.last().args.length() == 1 && sent.last().args.getString("cursor") == "next")
        model.press(top(), top().rows.first().getJSONObject("action"))
        check(model.state.value.prompt != null && sent.none { it.page == "post_paid" })
        val canceled = model.state.value.prompt!!
        model.back()
        model.confirm(canceled)
        check(sent.none { it.page == "post_paid" })
        model.press(top(), top().rows.first().getJSONObject("action"))
        val accepted = model.state.value.prompt!!
        val running = launch(start = CoroutineStart.UNDISPATCHED) { model.confirm(accepted) }
        model.confirm(accepted)
        check(sent.count { it.page == "post_paid" } == 1)
        wait.complete(Unit)
        running.join()
        check(top().query.page == "post_paid" && model.state.value.history.size == 2)
        model.press(top(), top().rows.first().getJSONObject("action"))
        check(model.state.value.finished && destination?.getLong("peer") == -44L && destination?.getLong("id") == 11L)
        check(notices.isEmpty())
        val stale = machine()
        stale.start()
        val latePage = stale.state.value.top!!
        wait = CompletableDeferred()
        val late = launch(start = CoroutineStart.UNDISPATCHED) {
            stale.press(latePage, latePage.body.getJSONArray("buttons").getJSONObject(0))
        }
        live = false
        wait.complete(Unit)
        late.join()
        check(notices.isEmpty() && stale.state.value.top === latePage)
        live = true
        val forms = machine()
        forms.start()
        fun form() = forms.state.value.top!!
        forms.press(form(), form().body.getJSONArray("buttons").getJSONObject(1))
        forms.edit(form(), "date", "2026-03-16")
        forms.edit(form(), "toggle", true)
        forms.press(form(), form().body.getJSONObject("submit"))
        check(form().query.page == "posts" && notices == listOf("ok"))
        check(sent.count { it.page == "save" } == 1 && sent.last().page == "posts")
    } finally { store.stop(); scope.cancel() }
}
'''


class AndroidTelegramPanel(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(existing.native.kotlin_toolchain(), 'Requires Kotlin')
    async def test_real_state_machine_and_preview(self):
        backend = existing.preview.PreviewCore('cloud-nine')
        backend.command('ready')
        original = backend.call
        calls = []

        held, pending, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def panel(name, params):
            if name == 'archived_unread' and held.is_set():
                pending.set()
                await asyncio.wait_for(release.wait(), 5)
                return dict(total=0, chats=0)
            if name != 'telegram_panel':
                return await original(name, params)
            self.assertEqual((params['peer'], params['topic_id']), (-44, 19))
            page, args = params['page'], params['args']
            calls.append(page)
            if page == 'hold_archive':
                held.set()
                return {}
            if page == 'archive_waiting':
                await asyncio.wait_for(pending.wait(), 5)
                return {}
            if page == 'release_archive':
                release.set()
                return {}
            if page == 'posts':
                return dict(title='Posts', fields=[dict(key='query', kind='text'), dict(key='filter', kind='choice',
                            value='free', options=[dict(title='Free', value='free')])], submit=dict(page='post_results'),
                            buttons=[dict(page='late'), dict(page='form')])
            if page == 'post_results':
                if args.get('cursor'):
                    return dict(rows=[dict(title='more')], info='Updated quota')
                return dict(rows=[dict(title='paid', action=dict(page='post_paid', confirm='Cost 5?', replace=True))],
                            more=dict(page='post_results', args=dict(cursor='next')))
            if page == 'post_paid':
                return dict(rows=[dict(title='post', action=dict(page='open'))])
            if page == 'open':
                return dict(open=dict(peer=-44, id=11, topic_id=19))
            if page == 'late':
                return dict(notice='old')
            if page == 'form':
                return dict(fields=[dict(key='date', kind='date'), dict(key='toggle', kind='toggle')],
                            submit=dict(page='save'))
            if page == 'save':
                self.assertEqual(args, dict(date='2026-03-16', toggle=True))
                return dict(done=True, notice='ok')
            raise AssertionError(page)

        backend.call = panel
        source = Path(__file__).parents[1] / 'native/android/App/TGTelegramPanelModel.kt'
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            program = source.read_text(encoding='utf-8').replace('package org.tgas.nativeui', '')
            code = PROGRAM.replace('fun main(args:', program + '\nfun main(args:')
            classes = await existing.AndroidStore().compile_store(folder, code)
            server = Server(backend)
            port = await server.start()
            process = None
            try:
                process = await asyncio.create_subprocess_exec(
                    existing.native.kotlin_toolchain()[0], '-cp', classes, 'MainKt', str(port), backend.token,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                _, errors = await asyncio.wait_for(process.communicate(), 25)
            finally:
                if process is not None and process.returncode is None:
                    process.kill()
                    await process.wait()
                server.server.close()
        self.assertEqual(process.returncode, 0, errors.decode())
        self.assertEqual(calls.count('post_paid'), 1)
        self.assertEqual(calls.count('save'), 1)
