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
    checkFriends()
    checkLists()
    val scope = CoroutineScope(coroutineContext + SupervisorJob())
    val client = TGClient(args[0].toInt(), args[1])
    val store = TGStore(client, scope)
    store.start()
    try {
        val account = requireNotNull(withTimeout(5000) { store.state.first { it.stage == TGStage.READY } }.account)
        withTimeout(5000) { store.chats.state.first { it.archiveSummary.total != null } }
        checkAuthors(client, account)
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
        // Local incoming colours are opt-in. A chat's explicit false wins over its palette's true.
        val appearance = TGSettings(store)
        fun incomingToggle() = appearance.sections(TGSettingsTab.APPEARANCE).flatMap { it.rows }
            .single { it.key == "l:adaptive_incoming" } as TGSettingRow.Toggle
        fun adaptive() = store.wallpapers.state.value.look.incoming
        fun sourceChoice() = appearance.sections(TGSettingsTab.APPEARANCE).flatMap { it.rows }
            .singleOrNull { it.key == "l:incoming_source" } as? TGSettingRow.Choice
        check(!incomingToggle().on && !adaptive().active(true, "-44", "tone"))
        check(sourceChoice() == null && adaptive().source == TGIncomingMode.AUTO)
        check(appearance.matches(incomingToggle().label).any { match ->
            match.section.rows.any { it.key == "l:adaptive_incoming" }
        })
        check(appearance.flip(incomingToggle()) && incomingToggle().on)
        check(adaptive().active(true, null, null) && !adaptive().active(false, null, null))
        val auto = TGIncomingMode.AUTO
        val official = TGIncomingMode.TELEGRAM
        val app = TGIncomingMode.TELEGRAPH
        check(auto.official(false) && !auto.official(true))
        check(official.official(true) && !app.official(false))
        val row = requireNotNull(sourceChoice())
        check(row.value == "auto" && row.options.map { it.value } == listOf("telegraph","auto","telegram"))
        check(appearance.matches(row.label).any { hit -> hit.section.rows.any { it.key == row.key } })
        check(appearance.set(row.key, "telegraph") && adaptive().source == app)
        check(appearance.setIncomingSource(null, "tone", official))
        check(appearance.setIncomingSource("-44", null, auto))
        check(adaptive().sourceFor("-44", "tone") == auto && adaptive().sourceFor("-45", "tone") == official)
        check(adaptive().sourceFor("-45", "other") == app)
        check(appearance.setIncoming(null, "tone", false))
        check(adaptive().sourceFor("-44", "tone") == auto && adaptive().sourceFor(null, "tone") == official)
        check(appearance.setIncomingSource("-44", null, null) && adaptive().sourceFor("-44", "tone") == official)
        check(appearance.setIncomingSource(null, "tone", null) && adaptive().sourceFor("-44", "tone") == app)
        check(!appearance.setIncomingSource(" ", null, auto) && !appearance.setIncomingSource(null, null, null))
        check(appearance.setIncomingSource(null, null, auto))
        check(!adaptive().active(true, "-44", "tone") && adaptive().active(true, "-44", "other"))
        check(appearance.setIncoming("-44", null, true))
        check(adaptive().active(true, "-44", "tone") && !adaptive().active(false, "-44", "tone"))
        check(!adaptive().active(true, "-45", "tone"))
        check(appearance.setIncoming("-44", null, null))
        check(!adaptive().active(true, "-44", "tone") && adaptive().chats.isEmpty())
        check(appearance.setIncoming(null, "tone", true) && appearance.setIncoming("-44", null, false))
        check(!adaptive().active(true, "-44", "tone") && adaptive().active(true, "-45", "tone"))
        check(appearance.setIncoming("-44", null, null) && appearance.setIncoming(null, "tone", null))
        check(appearance.setIncoming(null, null, false) && adaptive() == TGIncomingOptions())
        appearance.reflectIncoming(true, official)
        check(incomingToggle().on && !adaptive().enabled && sourceChoice()?.value == "telegram")
        appearance.reflectIncoming(false)
        check(!incomingToggle().on)
        check(TGIncomingOptions.from(JSONObject("""{"adaptive_incoming":"true","adaptive_incoming_themes":{"a":1,"b":null}}""")) == TGIncomingOptions())
        val malformed = JSONObject("""{"incoming_source":"unknown","incoming_source_themes":{"tone":null,"q":4},"incoming_source_chats":{"-1":"x"}}""")
        check(TGIncomingOptions.from(malformed) == TGIncomingOptions())
        fun palette(value: String) = requireNotNull(TGChatPalette.from(JSONObject(value), "sample"))
        check(!palette("""{"incoming":"#182533"}""").incomingCustom)
        check(!palette("""{"incoming":"#25354A"}""").incomingCustom)
        check(palette("""{"incoming":"#606090"}""").incomingCustom)
        check(palette("""{"incoming_colors":["#f00000"]}""").incomingCustom)
        check(!palette("""{"incoming_custom":false,"incoming":"#606090","incoming_telegram":"bad"}""").incomingCustom)
        check(palette("""{"incoming_telegram":"bad"}""").incomingTelegram == "#1d1d1d")
        check(tgTintedIncoming("#0088FF") == "#213040" && tgTintedIncoming("#007aff") == "#1a2940")
        check(tgTintedIncoming("#000000") == "#0b0b0b" && tgTintedIncoming("#ffffff") == "#404040")
        check(tgTintedIncoming("#ff0010") == "#401a1a" && tgTintedIncoming("#8367F2") == "#2e283d")
        val tinted = TGChatTheme.from(JSONObject("""{"id":"t","name":"test","creator":true,"dark":{"accent":"#0088ff",
            "incoming":"#25354a","incoming_tinted":true,"incoming_telegram":"#213040"}}"""))
        val tintDraft = TGThemeDraft.start(requireNotNull(tinted), true, true)
        check(!tintDraft.customIncomingBase && tintDraft.settings().getJSONArray("incoming_colors").length() == 0)
        check(tintDraft.officialIncoming() == "#213040")
        check(tintDraft.copy(accent="#A92810").officialIncoming() == "#2a1714")
        check(tintDraft.copy(sourceChanged=true, incomingSource=official).settings().toString() == tintDraft.settings().toString())
        val crop = tgIncomingRect(-30f, -70f, 300f, 600f, 100, 100, false, false, 0f, 0f)
        val shifted = tgIncomingRect(-30f, -95f, 300f, 600f, 100, 100, false, false, 0f, 0f)
        check(crop == TGIncomingRect(-180f, -70f, 600f, 600f) && shifted == crop.copy(top = -95f))
        val stretched = tgIncomingRect(-30f, -70f, 600f, 300f, 100, 100, true, false, 0f, 0f)
        check(stretched == TGIncomingRect(-30f, -70f, 600f, 300f))
        val tilt = tgIncomingRect(0f, 0f, 600f, 300f, 100, 100, true, true, 1f, -1f)
        check(tilt == TGIncomingRect(-3f, -43.5f, 690f, 345f))
        // A premium account elsewhere in the switcher must not grant access here.
        val otherKey = account + "-other"
        val ownerInfo = JSONObject().put("key", account)
        val otherInfo = JSONObject().put("key", otherKey).put("premium", true)
        val catalog = JSONArray().put(ownerInfo).put(otherInfo)
        for (invalid in listOf(JSONObject.NULL, false, "true", 1)) {
            store.adoptAccounts(catalog.also { ownerInfo.put("premium", invalid) })
            check(store.state.value.publicPostsOwner == null)
            for (page in listOf("posts", "post_results", "post_paid")) {
                store.openPanel(page)
                check(store.panel.value == null)
            }
        }
        val basic = store.state.value
        val switched = basic.copy(account = otherKey)
        check(switched.publicPostsOwner == otherKey && switched.copy(account = account).publicPostsOwner == null)
        check(switched.copy(locked = true).publicPostsOwner == null)
        check(switched.copy(stage = TGStage.LOADING).publicPostsOwner == null)
        check(switched.copy(verifying = true).publicPostsOwner == null)
        store.adoptAccounts(catalog.also { ownerInfo.put("premium", true) })
        check(store.state.value.publicPostsOwner == account)
        store.openPanel("posts")
        check(store.panel.value?.page == "posts")
        store.panel.value = null
        store.adoptAccounts(catalog.also { ownerInfo.remove("premium") })
        check(store.state.value.publicPostsOwner == null)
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
        check(draft.copy(adaptiveIncoming = true, incomingChanged = true).settings().toString() == setup.toString())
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

private suspend fun checkAuthors(client: TGClient, account: String) = coroutineScope {
    val chat = TGChat(-44L, "Test", kind = "group", canSendAs = true)
    val context = TGConversationState(account = account, peer = chat.id)
    check(context.offersSender(chat) && context.offersSender(chat.copy(kind = "channel")))
    check(!context.offersSender(chat.copy(kind = "user")) && !context.offersSender(chat.copy(canSendAs = false)))
    check(!context.copy(peer = -45).offersSender(chat))
    check(!context.copy(preview = true).offersSender(chat))
    check(!context.copy(canJoin = true).offersSender(chat))
    check(!context.copy(sendBlocked = "read only").offersSender(chat))
    check(!context.copy(topicGone = true).offersSender(chat))
    check(!context.copy(openFailed = true).offersSender(chat))
    var live = true
    val choices = mutableListOf<Long>()
    val errors = mutableListOf<String?>()
    val requests = mutableListOf<JSONObject>()
    var gate: CompletableDeferred<Unit>? = null
    fun picker(fetch: suspend (JSONObject) -> JSONObject) =
        TGSendAsPicker({ live }, fetch, { id, _ -> choices += id }, { errors += it })
    val empty = picker { JSONObject("""{"rows":[{"avatar":1,"title":"QA","selected":true,"action":{"page":"identity","args":{"picker":true,"token":"one"}}}]}""") }
    empty.load()
    check(empty.state.value.author == null)
    val invalid = picker { JSONObject("""{"rows":[{"avatar":1,"title":"QA","selected":true,"action":{"page":"identity","args":{"picker":true,"token":"one"}}},
        {"avatar":-44,"title":"Group","action":{"page":"open","args":{"picker":true,"token":"bad"}}}]}""") }
    invalid.load()
    check(invalid.state.value.author == null)
    val silent = picker { throw TGClientError.Core("silent") }
    silent.load()
    check(silent.state.value.author == null && errors.isEmpty())
    val model = picker { args ->
        requests += args
        gate?.await()
        client.forAccount(account).callOnce("telegram_panel",
            mapOf("page" to "identity", "peer" to -44L, "topic_id" to 19L, "account" to account, "args" to args)) as JSONObject
    }
    model.load()
    repeat(200) { model.load() }
    val start = model.state.value
    check(requests.single().length() == 1 && requests.single().optBoolean("picker"))
    check(start.rows.size == 2 && start.author?.id == 72L && !start.anonymous("group", -44L))
    check(start.rows[1].detail == "Channel 2")
    check(model.choose(start.rows.first()) && requests.size == 1)
    gate = CompletableDeferred<Unit>()
    val first = async(start = CoroutineStart.UNDISPATCHED) { model.choose(start.rows[1]) }
    check(model.state.value.busy && model.state.value.author?.id == 72L)
    check(!model.choose(start.rows[1]) && requests.size == 2)
    gate!!.complete(Unit)
    check(first.await())
    check(model.state.value.anonymous("group", -44L) && !model.state.value.anonymous("channel", -44L))
    check(!model.state.value.anonymous("group", -77L)) // Posting as a separate channel shows its name.
    check(model.state.value.author?.id == -44L && choices == listOf(-44L))
    check(!model.choose(start.rows.first()) && requests.size == 2)
    check(model.choose(model.state.value.rows.first()))
    check(model.state.value.author?.id == 72L)
    model.follow(-44L)
    check(model.state.value.author?.id == -44L)
    model.follow(null)
    check(model.state.value.author?.id == 72L)
    check(!model.choose(model.state.value.rows[1]))
    check(errors == listOf("permission changed") && model.state.value.author?.id == 72L && !model.state.value.busy)
    check(model.state.value.retry && !model.choose(model.state.value.rows[1]) && requests.size == 4)
    model.retry()
    check(!model.state.value.retry && requests.size == 5 && requests.last().length() == 1)
    gate = CompletableDeferred<Unit>()
    val old = async(start = CoroutineStart.UNDISPATCHED) { model.choose(model.state.value.rows[1]) }
    live = false
    gate!!.complete(Unit)
    check(!old.await())
    check(choices == listOf(-44L, 72L) && errors.size == 1)
    check(!model.choose(model.state.value.rows[1]))
}

private suspend fun checkFriends() {
    val steps = mutableListOf<TGPanelQuery>()
    var live = true
    var completed = 0
    var count = 250
    var fail = false
    val token = "local-only"
    val big = "9007199254740993"
    val go = JSONObject().put("page", "friends")
    fun picker(page: String) = TGPanelMachine(TGPanelQuery(page), { live }, { query ->
        steps += query
        when (query.page) {
            "story_editor" -> JSONObject("""{"fields":[{"key":"caption","value":"before"}]}""")
            "friends" -> {
                check(query.args.length() == 0)
                val fields = JSONArray()
                repeat(count) { i ->
                    val name = when (i) {
                        0 -> "José Álvarez"
                        1 -> "Zoe\u0308"
                        2 -> "José Álvarez"
                        else -> "Contact $i"
                    }
                    fields.put(JSONObject().put("label", name).put("key", if (i == 0) big else i.toString())
                        .put("value", i == 0).put("kind", "toggle"))
                }
                JSONObject().put("fields", fields).put("submit", JSONObject().put("page", "friends_set")
                    .put("args", JSONObject().put("token", token).put("untrusted", "drop")))
            }
            "friends_set" -> {
                check(query.args.length() == 2 && query.args.getString("token") == token)
                if (fail) error("offline")
                JSONObject().put("done", true)
            }
            else -> error(query.page)
        }
    }, {}, { completed++ }, { it.message ?: "error" })
    val model = picker("story_editor")
    model.start()
    model.edit(model.state.value.top!!, "caption", "unsaved")
    val story = model.state.value.top!!
    model.press(story, go)
    val canceled = model.state.value.top!!
    val selection = canceled.friends!!
    check(selection.contacts.size == count && selection.matching("   ") === selection.contacts)
    check(selection.matching("  JOSe alva ").map { it.key } == listOf(big, "2"))
    check(selection.matching("ZOÉ").single().key == "1" && selection.matching("nobody").isEmpty())
    model.chooseFriends(canceled, true)
    check(selection.selected().length() == count && model.state.value.top === canceled)
    model.back()
    check(model.state.value.top === story && steps.map { it.page } == listOf("story_editor", "friends"))
    model.press(story, go)
    val form = model.state.value.top!!
    val choices = form.friends!!
    check(choices.selected().get(0) == big && choices.selected().length() == 1)
    model.chooseFriends(canceled, false)
    model.press(canceled, canceled.body.getJSONObject("submit"))
    check(choices.selected().length() == 1 && steps.size == 3)
    model.chooseFriends(form, true, choices.matching("zoe").single().key)
    model.chooseFriends(form, true, "99999999")
    check(choices.selected().length() == 2 && choices.matching("zoe").single().checked.value)
    val save = form.body.getJSONObject("submit")
    model.press(form, JSONObject(save.toString()))
    check(steps.size == 3)
    live = false
    model.chooseFriends(form, false)
    model.press(form, save)
    check(steps.size == 3 && choices.selected().length() == 2)
    live = true
    fail = true
    model.press(form, save)
    check(model.state.value.error == "offline" && model.state.value.top === form)
    check(choices.selected().length() == 2 && steps.size == 4)
    fail = false
    model.press(form, save)
    val selected = steps.last().args.getJSONArray("selected")
    check(selected.length() == 2 && selected.get(0) == big && selected.get(1) == "1")
    check(model.state.value.top === story && story.values["caption"] == "unsaved")
    check(steps.size == 5 && completed == 0)
    val direct = picker("friends")
    direct.start()
    val child = direct.state.value.top!!
    direct.chooseFriends(child, false)
    direct.press(child, child.body.getJSONObject("submit"))
    check(direct.state.value.finished && completed == 1 && steps.last().args.getJSONArray("selected").length() == 0)
    count = 0
    val empty = picker("friends")
    empty.start()
    val blank = empty.state.value.top!!
    check(blank.friends!!.matching("").isEmpty())
    empty.press(blank, blank.body.getJSONObject("submit"))
    check(steps.last().page == "friends")
}

private fun checkLists() {
    val chat = requireNotNull(TGChat.from(JSONObject("""{
        "id":9,"name":"Testing","preview":"A😀B","preview_id":50,"preview_thumb":true,"preview_media":"photo",
        "preview_formats":[[1,3,"spoiler",""],[3,100,"bold",""],[30,50,"link",""]],"emojis":[["123","😀"]]}""")))
    check(chat.previewThumb && chat.previewMedia == "photo" && chat.previewId == 50L)
    check(chat.previewEmoji.size == 1)
    val excerpt = chat.excerpt()
    check(excerpt.text == "A••B" && excerpt.emoji.isEmpty() && excerpt.formats == listOf(TGFormat(3,4,"bold")))
    check(chat.copy(previewFormats = emptyList()).excerpt().text == "A😀B")
    val muted = chat.copy(muted = true, unread = 99)
    val mentioned = chat.copy(id = 10, mentions = 1, muted = true)
    val marked = chat.copy(id = 11, unreadMark = true)
    val archived = chat.copy(id = 12, unread = 1, muted = true)
    val state = TGChatsState(chats = listOf(muted, mentioned, marked), archived = listOf(archived, chat),
        folders = listOf(TGFolder(1, "All", setOf(9,10,11,12,13), emptyList()),
            TGFolder(2, "Silent", setOf(9,12), emptyList()),
            TGFolder(3, "Mentions", setOf(10), emptyList()), TGFolder(4, "Empty", setOf(13), emptyList())))
    check(tgFolderBadges(state) == mapOf(1L to TGFolderBadge(4,true), 2L to TGFolderBadge(2,false),
        3L to TGFolderBadge(1,true), 4L to TGFolderBadge(0,false)))
    check(tgFolderBadges(state.copy(archived = null)).getValue(2) == TGFolderBadge(1,false))
    val tabs = TGFolder.list(JSONArray("""[
        {"id":5,"all_chats":1,"title":"A","chats":[9,10,11,14],"can_share":true,"unread_count":3},
        {"id":6,"all_chats":1,"title":"B","chats":[11],"muted_all":true,"exclude_read":true},
        {"id":7,"all_chats":1,"title":"C","chats":[14]}]"""))
    val root = state.copy(folders = tabs, chats = state.chats + chat.copy(id = 14))
    check(root.folderIds == listOf(5L, null, 6L, 7L))
    check(tabs.first().canShare && tabs[1].mutedAll && tabs.first().unreadCount == 3)
    check(!tabs.first().copy(chats = emptySet()).canMuteAll && tabs.first().canMuteAll)
    check(tabs.first().copy(chats = (1L..200L).toSet()).canMuteAll)
    check(!tabs.first().copy(chats = (1L..201L).toSet()).canMuteAll)
    val filtered = root.selecting(5, true)
    check(filtered.unreadOnly && filtered.rows().map { it.id } == listOf(9L, 10L, 11L))
    check(filtered.selecting(null).unreadOnly && filtered.selecting(null).rows().size == 3)
    check(!filtered.selecting(6).unreadOnly && !filtered.selecting(7).unreadOnly)
    check(filtered.selecting(5, false).rows().size == 4 && filtered.selecting(101) === filtered)
    check(filtered.rows(true) == root.rows(true) && filtered.copy(query = "Testing").rows().size == 4)
    check(root.orderForTelegram(listOf(null,7,6,5), true) == listOf(0L,7L,6L,5L))
    check(root.orderForTelegram(listOf(null,7,6,5), false) == null)
    check(root.orderForTelegram(listOf(6,null,5,7), false) == listOf(6L,5L,7L))
    check(root.orderForTelegram(listOf(7,null,6,7), true) == null && root.orderForTelegram(listOf(7,null,6), true) == null)
    val request = JSONObject("""{"messages":[
        {"id":1,"text":"earlier"},{"id":2,"text":"hidden","protected":true},
        {"id":3,"text":"secret","formats":[[0,6,"spoiler",""]]},
        {"id":4,"caption":"caption","visual":true,"kind":"image","out":true}]}""")
    val preview = chat.peekRows(request)
    check(preview.map { it.previewId } == listOf(3L,4L))
    check(preview.first().excerpt().text == "••••••" && preview.last().preview == "caption")
    check(preview.last().out && preview.last().previewThumb)
    check(chat.copy(protected = true).peekRows(request).isEmpty())
    check(chat.copy(kind = "secret").peekRows(request).isEmpty())
    check(chat.peekRows(JSONObject()).isEmpty())
    val account = requireNotNull(TGAccount.from(JSONObject("""{"key":"qa","name":"Alex","emoji_status":"5","emoji_status_until":1}""")))
    check(account.emojiStatus == null)
}
'''


class AndroidTelegramPanel(unittest.IsolatedAsyncioTestCase):
    def test_native_author_in_the_field_only(self):
        app = Path(__file__).parents[1] / 'native/android/App'
        for name in ('TGModernChatView.kt', 'TGChatView.kt'):
            view = (app / name).read_text()
            self.assertEqual(view.count('rememberTGComposerSender(store, chat, shell, conversation)'), 1)
            self.assertIn('TGSendAsButton(store, sender, modern = ', view)
            self.assertIn('sender?.prompt(store, chat)', view)
        panel = (app / 'TGTelegramPanel.kt').read_text()
        self.assertNotIn('val sender = destination.canSendAs', panel)
        self.assertIn('store.conversation.chatSession == session', panel)
        self.assertIn('!it.locked && it.stage == TGStage.READY && it.revision == revision', panel)
        self.assertIn('LaunchedEffect(picker) { picker.load() }', panel)
        self.assertIn('TGSendAsAvatar(store, row, modern', panel)
        self.assertIn('if (canSendAs) add("identity" to "Send as")', (app / 'TGTelegramPanelModel.kt').read_text())

    def test_public_text_search_reacts_to_the_active_account_in_both_designs(self):
        app = Path(__file__).parents[1] / 'native/android/App'
        for name in ('TGModernChatList.kt', 'TGChatList.kt'):
            self.assertIn('TGGlobalFilterBar(store, chats, modern = ', (app / name).read_text())
        search = (app / 'TGGlobalSearch.kt').read_text()
        self.assertIn('store.rememberShell { it.publicPostsOwner }', search)
        self.assertIn('if (postsOwner == owner)', search)
        self.assertIn('store.state.value.publicPostsOwner == owner', search)
        panel = (app / 'TGTelegramPanel.kt').read_text()
        self.assertIn('tgPublicPostPage(start.page) && postsOwner != start.account', panel)
        self.assertIn('state.history.any { tgPublicPostPage(it.query.page) }', panel)
        self.assertIn('store.state.value.publicPostsOwner == start.account', panel)

    @unittest.skipUnless(existing.native.kotlin_toolchain(), 'Requires Kotlin')
    async def test_real_state_machine_and_preview(self):
        backend = existing.preview.PreviewCore('cloud-nine')
        backend.command('ready')
        original = backend.call
        calls = []

        held, pending, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        incoming = dict(adaptive_incoming=False, adaptive_incoming_chats={}, adaptive_incoming_themes={},
                        incoming_source='auto', incoming_source_chats={}, incoming_source_themes={})

        async def panel(name, params):
            if name == 'appearance' and any(k.startswith(('adaptive_incoming', 'incoming_source')) for k in params.get('values', {})):
                self.assertEqual(params['account'], backend.account)
                for key, choice in params['values'].items():
                    source = key.startswith('incoming_source')
                    setting, field = ('incoming_source', 'source') if source else ('adaptive_incoming', 'enabled')
                    if key == setting:
                        target = None
                        value = choice
                    else:
                        self.assertIn(key, (setting + '_chat', setting + '_theme'))
                        self.assertEqual(set(choice), {'target', field})
                        target, value = choice['target'], choice[field]
                        self.assertIsInstance(target, str)
                        if value is None:
                            incoming[key + 's'].pop(target)
                            continue
                    if source:
                        self.assertIn(value, ('telegraph', 'auto', 'telegram'))
                    else:
                        self.assertIs(type(value), bool)
                    if target is None:
                        incoming[key] = value
                    else:
                        incoming[key + 's'][target] = value
                return {**backend.appearance_record(), **incoming}
            if name == 'archived_unread' and held.is_set():
                pending.set()
                await asyncio.wait_for(release.wait(), 5)
                return dict(total=0, chats=0)
            if name != 'telegram_panel':
                return await original(name, params)
            self.assertEqual((params['peer'], params['topic_id']), (-44, 19))
            page, args = params['page'], params['args']
            calls.append(page)
            if page == 'identity':
                step = calls.count('identity')
                if step in (1, 5):
                    self.assertEqual(args, dict(picker=True))
                else:
                    self.assertEqual(args, dict(picker=True, token=f'qa-{step - 1}-{72 if step == 3 else -44}',
                                               extra=dict(scope='test')))
                if step == 4:
                    return dict(done=False, error='permission changed')
                author = -44 if step in (2, 6) else 72
                rows = [dict(avatar=peer, title=title, detail=detail, selected=author == peer,
                             action=dict(page='identity', args=dict(picker=True, token=f'qa-{step}-{peer}',
                                                                    extra=dict(scope='test'))))
                        for peer, title, detail in ((72, 'Self', 'Personal account'), (-44, 'Test', 'Channel 2'))]
                return dict(rows=rows, done=step not in (1, 5), sender_id=author, sender_name='QA')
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
        self.assertEqual(calls.count('identity'), 6)
        self.assertEqual(calls.count('post_paid'), 1)
        self.assertEqual(calls.count('save'), 1)
