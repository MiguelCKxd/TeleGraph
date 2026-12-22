"""4.0: the Android interface's state store (native/android/App/TGStore.kt) on a desktop JVM, against
the real local server (server.py) and the synthetic core of tools/native_preview.py.

No account, no network beyond 127.0.0.1, no Android: the store is plain Kotlin (StateFlow). It signs
in step by step (phone, a wrong code, the right code, the two-step password), opens and leaves the
QR step, then loads the chat list (phase 2a), acts on it and reports what it saw as JSON. It asks the
test for the core's own events (a new message, someone typing, the lock) with ``ASK <word>`` lines. Skipped where the Kotlin compiler is missing."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock

from tg_ascii_mobile.server import Server

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


native = load('native_clients', ROOT / 'tools' / 'native_clients.py')
preview = load('native_preview', ROOT / 'tools' / 'native_preview.py')

STORE = ROOT / 'native' / 'android' / 'App' / 'TGStore.kt'
CHATS = ROOT / 'native' / 'android' / 'App' / 'TGChats.kt'
CONVERSATION = ROOT / 'native' / 'android' / 'App' / 'TGConversation.kt'
DOWNLOADS = ROOT / 'native' / 'android' / 'App' / 'TGDownloads.kt'
CONTACTS = ROOT / 'native' / 'android' / 'App' / 'TGContacts.kt'
SHARE = ROOT / 'native' / 'android' / 'App' / 'TGShare.kt'
ATTACH = ROOT / 'native' / 'android' / 'App' / 'TGAttach.kt'
FORUM = ROOT / 'native' / 'android' / 'App' / 'TGForum.kt'
STICKERS = ROOT / 'native' / 'android' / 'App' / 'TGStickers.kt'
RICH_TEXT = ROOT / 'native' / 'android' / 'App' / 'TGRichText.kt'
SECRET = ROOT / 'native' / 'android' / 'App' / 'TGSecretExport.kt'
WALLPAPERS = ROOT / 'native' / 'android' / 'App' / 'TGWallpapers.kt'
COMMUNITY = ROOT / 'native' / 'android' / 'App' / 'TGCommunity.kt'
SETTINGS = ROOT / 'native' / 'android' / 'App' / 'TGSettings.kt'
SETTINGS_ACCOUNT = ROOT / 'native' / 'android' / 'App' / 'TGSettingsAccount.kt'
SETTINGS_AUTO_SAVE = SETTINGS.with_name('TGSettingsAutoSave.kt')
SETTINGS_EXCEPTIONS = SETTINGS.with_name('TGSettingsExceptions.kt')
DEVICES = ROOT / 'native' / 'android' / 'App' / 'TGDevices.kt'
STORIES = ROOT / 'native' / 'android' / 'App' / 'TGStories.kt'
WINDOWS = ROOT / 'native' / 'android' / 'App' / 'TGWindows.kt'
NEWS = ROOT / 'native' / 'android' / 'App' / 'TGNews.kt'
CALLS = ROOT / 'native' / 'android' / 'App' / 'TGCalls.kt'
NOTICES = ROOT / 'native' / 'android' / 'App' / 'TGNotices.kt'
SETTINGS_LOOK = ROOT / 'native' / 'android' / 'App' / 'TGSettingsLook.kt'
KOTLIN_MAIN = r'''
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.json.JSONArray
import org.json.JSONObject
import org.tgas.nativeui.TGChatsState
import org.tgas.nativeui.TGContactForm
import org.tgas.nativeui.TGContactsState
import org.tgas.nativeui.TGMessage
import org.tgas.nativeui.TGMessageTool
import org.tgas.nativeui.TGPollDraft
import org.tgas.nativeui.TGShareRequest
import org.tgas.nativeui.TGVoicePhase
import org.tgas.nativeui.TGVoiceRecorder
import org.tgas.nativeui.forwards
import org.tgas.nativeui.link
import org.tgas.nativeui.chatTools
import org.tgas.nativeui.TGConversationState
import org.tgas.nativeui.TGDraftEmoji
import org.tgas.nativeui.TGDraftFormat
import org.tgas.nativeui.TGRichText
import org.tgas.nativeui.TGTextBlock
import org.tgas.nativeui.TGTextLink
import org.tgas.nativeui.TGStickerChoice
import org.tgas.nativeui.TGStickerPicker
import org.tgas.nativeui.TGStickerPickerState
import org.tgas.nativeui.tgCustomReaction
import org.tgas.nativeui.TGDownloadsState
import org.tgas.nativeui.TGClient
import org.tgas.nativeui.TGStage
import org.tgas.nativeui.TGState
import org.tgas.nativeui.TGStore
import org.tgas.nativeui.TGNotifySheet
import org.tgas.nativeui.TGSettingRow
import org.tgas.nativeui.TGSettings
import org.tgas.nativeui.TGTranslationTarget
import org.tgas.nativeui.TGActionMenu
import org.tgas.nativeui.TGMenuOrder
import org.tgas.nativeui.TGSettingsSheet
import org.tgas.nativeui.TGSettingsTab
import org.tgas.nativeui.TGGalleryWallpaper
import org.tgas.nativeui.TGReopen
import org.tgas.nativeui.TGWallpaperEditor
import org.tgas.nativeui.isAll
import org.tgas.nativeui.tgAllChats
import org.tgas.nativeui.TGDevices
import org.tgas.nativeui.TGStories
import org.tgas.nativeui.TGStorySheet
import org.tgas.nativeui.tgStoryParts
import org.tgas.nativeui.TGStoryPolicy
import org.tgas.nativeui.TGStoryMarker
import org.tgas.nativeui.TGStoryPlan
import org.tgas.nativeui.TG_DELETE_ACCOUNT_URL
import org.tgas.nativeui.loadTab
import org.tgas.nativeui.pin
import org.tgas.nativeui.saveSiri
import org.tgas.nativeui.setColor
import org.tgas.nativeui.statusChosen

/** 4.1: parse Telegram styles without losing document precision, then update an already visible reply. */
fun checkPeerStyles(store: TGStore, sent: TGMessage, target: Long) {
    val icon = "9100000000000000013"
    val profileIcon = "9100000000000000014"
    val fields = JSONObject().put("color", 0).put("icon", icon).put("profile_color", 8).put("profile_icon", profileIcon)
    val raw = JSONObject().put("id", 201).put("name", "Ana").put("peer_style", fields)
    val contact = org.tgas.nativeui.TGContact.from(raw)!!
    val chat = org.tgas.nativeui.TGChat.from(raw)!!
    val style = chat.peerStyle
    check(contact.chat.peerStyle == style && style.color == 0 && style.profileColor == 8)
    check(style.icon == icon && style.profileIcon == profileIcon)
    val palette = org.tgas.nativeui.TGPeerPalette(JSONObject()
        .put("styles", JSONArray().put(JSONObject().put("color", 0)
            .put("light", JSONArray().put("#112233").put("#445566").put("#778899"))
            .put("dark", JSONArray().put("#FFFFFF"))))
        .put("profiles", JSONArray().put(JSONObject().put("profile_color", 8)
            .put("profile_light", JSONArray().put("#ABCDEF")).put("profile_dark", JSONArray().put("#123456")))))
    val projected = palette.apply(style)
    check(projected.light == listOf("#112233", "#445566", "#778899") && projected.dark == listOf("#FFFFFF"))
    check(projected.profileLight == listOf("#ABCDEF") && projected.profileDark == listOf("#123456"))
    check(projected.icon == icon && projected.profileIcon == profileIcon && palette.apply(contact.chat).peerStyle == projected)
    val collectible = JSONObject().put("dark", JSONArray().put("#765432")).put("profile_light", JSONArray().put("#456789"))
    val page = JSONObject().put("url", "https://example.test/a").put("title", "An article").put("photo", true)
    val message = TGMessage.from(raw.put("reply_to", 50).put("reply_style", collectible)
        .put("reply_sender", "Luis").put("webpage", page))!!
    check(message.peerStyle == style && message.replySender == "Luis" && !message.replyStyle.isEmpty)
    check(message.replyStyle.color == null && palette.apply(message.replyStyle).dark == listOf("#765432"))
    check(message.replyStyle.profileLight == listOf("#456789"))
    check(message.webpage?.site == "example.test" && message.webpage?.photo == true)
    page.put("url", "javascript:alert(1)")
    check(TGMessage.from(raw)?.webpage == null)
    val direct = TGMessage(id = 1)
    check(direct.authorStyle(chat) == style && direct.authorStyle(chat.copy(kind = "group")).isEmpty)
    check(direct.copy(out = true).authorStyle(chat).isEmpty)
    val conversation = store.conversation
    val current = conversation.state.value
    val before = current.message(sent.id)!!
    val entry = JSONObject().put("id", target).put("reply_style", fields).put("reply_sender", "Ana")
    fun update(peer: Long, account: String?) {
        val batch = JSONObject().put("peer", peer).put("replies", JSONArray().put(entry))
        conversation.receive(org.tgas.nativeui.TGEvent("reply_styles", batch, account))
    }
    update(201L, "other-account")
    update(202L, current.account)
    check(conversation.state.value.message(sent.id)?.replyStyle == before.replyStyle)
    update(201L, current.account)
    conversation.applyPeerPalette(palette)
    val refreshed = conversation.state.value.message(sent.id)!!
    check(refreshed.replyStyle == projected && refreshed.replySender == "Ana" && refreshed.text == before.text)
    check(conversation.state.value.messages.map { it.id } == current.messages.map { it.id })
}

fun main(args: Array<String>): Unit = runBlocking {
    val haptics = JSONArray()
    // Like TGNativeRoot's MainScope, deliver events on the UI caller's thread.
    // A draft echo must not run halfway through the synchronous close of a chat.
    val scope = CoroutineScope(coroutineContext + SupervisorJob())
    val store = TGStore(TGClient(args[0].toInt(), args[1]), scope, locale = { "es" }, haptic = { haptics.put(it.name) })
    suspend fun until(what: (TGState) -> Boolean): TGState = withTimeout(10_000) { store.state.first(what) }
    val report = JSONObject()
    store.start()
    report.put("start", until { it.started }.stage.wire)
    report.put("translated", store.t("Iniciar sesion") != "Iniciar sesion")
    report.put("accounts", JSONArray(store.state.value.accounts.map { it.title }))
    report.put("ask", store.state.value.askAccountAtStartup)
    report.put("look", store.state.value.look["strong"])

    store.startQR()
    val qr = until { it.qr != null }
    report.put("qr", JSONObject().put("stage", qr.stage.wire).put("size", qr.qr!!.size).put("square", qr.qr!!.all { it.size == qr.qr!!.size }))
    store.cancelQR()
    report.put("after_qr", store.state.value.stage.wire)

    store.submitPhone("+34 600 000 003")
    report.put("phone", until { it.stage == TGStage.CODE && !it.busy }.stage.wire)
    store.submitCode("000")
    report.put("wrong_code", JSONObject().put("failure", store.state.value.failure != null).put("stage", store.state.value.stage.wire))
    store.submitCode("12345")
    report.put("code", until { it.stage == TGStage.PASSWORD }.stage.wire)
    store.submitPassword("secret")
    val ready = until { it.stage == TGStage.READY }
    report.put("ready", JSONObject().put("account", ready.account).put("current", ready.accounts.firstOrNull { it.current }?.title))

    // phase 2a: the chat list
    suspend fun chats(what: (TGChatsState) -> Boolean): TGChatsState = withTimeout(10_000) { store.chats.state.first(what) }
    fun ids(rows: List<org.tgas.nativeui.TGChat>) = JSONArray(rows.map { it.id })
    fun ask(word: String) { println("ASK $word"); System.out.flush() }
    val list = chats { it.loaded && it.folders.isNotEmpty() }
    report.put("list", JSONObject().put("count", list.chats.size).put("pinned", ids(list.chats.filter { it.pinned }))
        .put("folders", JSONArray(list.folders.map { it.title })).put("initials", list.chats[1].initials)
        .put("palette", JSONArray(list.chats.map { it.palette }.take(4))))
    store.chats.selectFolder(2)
    report.put("folder", ids(store.chats.state.value.rows()))
    store.chats.selectFolder(null)
    store.chats.search("ana")
    report.put("filter", ids(store.chats.state.value.rows()))
    val global = chats { it.global != null }
    report.put("global", JSONObject().put("chats", global.global!!.chats.size).put("messages", global.global!!.messages.size))
    store.chats.search("de")
    store.chats.filterSearch(org.tgas.nativeui.TGGlobalFilters(scope = "users"))
    val firstPageSearch = chats { it.global?.filters?.scope == "users" }.global!!
    check(firstPageSearch.next.isNotEmpty() && firstPageSearch.messages.size == 10)
    store.chats.nextSearchPage()
    store.chats.nextSearchPage()
    val secondPageSearch = chats { !it.searching && it.global?.next != firstPageSearch.next }.global!!
    check(secondPageSearch.messages.size == 20 && secondPageSearch.messages.take(10) == firstPageSearch.messages)
    check(secondPageSearch.messages.distinctBy { it.peer to it.id }.size == 20)
    check(secondPageSearch.next == "expired")
    store.chats.nextSearchPage()
    val restarted = chats { !it.searching }
    check(restarted.searchError == null && restarted.global == firstPageSearch)
    store.chats.filterSearch(org.tgas.nativeui.TGGlobalFilters(kind = "gifs", archived = true))
    store.chats.search("")
    val onlyArchived = chats { !it.searching && it.global?.filters?.archived == true }.global!!
    check(onlyArchived.messages.isEmpty() && onlyArchived.filters.kind == "gifs")
    store.chats.clearSearch()
    check(store.chats.state.value.global == null && !store.chats.state.value.filters.active)
    store.chats.markRead(list.chats[1])
    report.put("read", chats { s -> s.chats.first { it.id == 201L }.unread == 0 }.chats.first { it.id == 201L }.hasUnread)
    store.chats.archive(list.chats.first { it.id == 205L }, true)
    store.chats.loadArchived()
    val archived = chats { s -> s.archived?.any { it.id == 205L } == true && s.chats.none { it.id == 205L } }
    report.put("archived", ids(archived.archived!!))
    store.chats.movePin(list.chats.first { it.id == -1001000000301L }, -2)
    report.put("moved", ids(chats { it.chats.first().id == -1001000000301L }.chats.filter { it.pinned }))
    ask("message")
    report.put("message", chats { it.chats[3].preview == "Un mensaje nuevo" }.chats[3].id)
    ask("typing")
    report.put("typing", chats { it.typing.isNotEmpty() }.typing(201L))
    splitSections(store)
    // phase 2b: the open chat
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    store.conversation.open(201L)
    val opened = talk { !it.loading && it.messages.isNotEmpty() }
    report.put("opened", JSONObject().put("count", opened.messages.size).put("last", opened.messages.last().text)
        .put("status", talk { it.status.isNotEmpty() }.status)
        .put("photo", opened.messages.first { it.kind == "image" && it.album == null }.body))
    store.conversation.older()
    report.put("older", JSONObject().put("count", store.conversation.state.value.messages.size)
        .put("sorted", store.conversation.state.value.messages.zipWithNext().all { (a, b) -> a.id < b.id }))
    val target = opened.messages.last().id
    store.conversation.reply(target)
    store.conversation.edited("Hola desde Kotlin")
    store.conversation.submit()
    report.put("pending", talk { it.pending.isNotEmpty() }.pending.first().text)
    val sent = talk { s -> s.messages.any { it.text == "Hola desde Kotlin" } && s.pending.isEmpty() }
    val mine = sent.messages.last()
    report.put("sent", JSONObject().put("reply", mine.replyTo).put("composer", sent.composerText).put("out", mine.out))
    report.put("seen", talk { s -> s.message(mine.id)?.read == true }.message(mine.id)!!.read)
    checkPeerStyles(store, mine, target)
    store.conversation.react(target, "🔥")
    report.put("reacted", JSONArray(talk { s -> s.message(target)!!.reactions.any { it.value == "🔥" } }
        .message(target)!!.reactions.filter { it.chosen }.map { it.value }))
    store.conversation.edited("Borrador pendiente")
    store.conversation.startEditing(mine.id)
    store.conversation.insertEmoji("😀", "8502")
    check(store.conversation.state.value.composerEmoji.single().alt == "😀")
    store.conversation.cancelEditing()
    check(store.conversation.state.value.composerText == "Borrador pendiente")
    store.conversation.startEditing(mine.id)
    report.put("editing", store.conversation.state.value.composerText)
    store.conversation.edited("Hola, editado")
    check(store.conversation.format("bold", 0, 4))
    check(store.conversation.submit())
    check(store.conversation.state.value.composerText == "Borrador pendiente")
    store.conversation.edited("")
    report.put("edited", talk { s -> s.message(mine.id)?.edited == true }.message(mine.id)!!.text)
    store.conversation.delete(mine.id, everyone = true)
    report.put("deleted", talk { s -> s.message(mine.id) == null }.messages.size)
    store.conversation.edited("Un borrador")
    report.put("draft", talk { it.draft == "Un borrador" }.draft)
    report.put("draft_in_list", chats { s -> s.chat(201L)?.draft == "Un borrador" }.chat(201L)!!.draft)
    // A draft still on its way to the core when the message goes: the sent text does not come back.
    store.conversation.edited("Sale enseguida")
    delay(950)  // saved 800 ms after the last change; the core takes 300 ms over it
    store.conversation.submit()
    talk { s -> s.messages.any { it.text == "Sale enseguida" } && s.pending.isEmpty() }
    delay(800)  // the draft's own event is back by now
    report.put("raced", JSONObject().put("composer", store.conversation.state.value.composerText)
        .put("draft", store.conversation.state.value.draft).put("listed", store.chats.state.value.chat(201L)?.draft))
    // phase 3a: a file fetched once and opened when it is ready; the panel follows it.
    suspend fun fetched(what: (TGDownloadsState) -> Boolean): TGDownloadsState =
        withTimeout(10_000) { store.downloads.state.first(what) }
    val file = store.conversation.state.value.messages.first { it.kind == "file" }
    store.downloads.start(201L, file)
    val coming = fetched { s -> s.latest?.messageId == file.id }
    val finished = fetched { s -> s.item(201L, file.id)?.let { it.state == "ready" && it.action == "file" } == true }
    val job = finished.item(201L, file.id)!!
    report.put("download", JSONObject().put("name", job.name).put("showing", coming.showing).put("amount", job.amount)
        .put("label", job.stateKey).put("latest", finished.latest == null))
    store.downloads.control(job, "dismiss")
    report.put("dismissed", fetched { it.items.isEmpty() }.items.size)
    store.downloads.hide()
    store.downloads.start(201L, file, panel = false)  // the viewer's way: no panel; still coming when the app locks
    report.put("quiet", fetched { s -> s.items.isNotEmpty() }.showing)
    // phase 3b: the contacts, a new group with some of them, a person by username, a new contact, a deletion
    suspend fun people(what: (TGContactsState) -> Boolean): TGContactsState =
        withTimeout(10_000) { store.contacts.state.first(what) }
    store.contacts.load()
    val book = people { it.items != null }
    store.contacts.search("@carm")
    report.put("contacts", JSONObject().put("count", book.items!!.size).put("first", book.items!!.first().name)
        .put("detail", book.items!!.first().detail).put("search", JSONArray(store.contacts.state.value.visible.map { it.id })))
    store.contacts.search("")
    store.contacts.newGroup()  // nobody chosen yet: choose them in the list first
    report.put("choose", JSONObject().put("selection", store.contacts.state.value.selection?.size)
        .put("told", store.state.value.toast == store.t("Selecciona participantes en la lista.")))
    store.contacts.toggle(208L)
    store.contacts.toggle(202L)
    store.contacts.newGroup()
    val group = store.contacts.state.value.form as TGContactForm.Group
    val created = store.contacts.createGroup("Viaje", group.people)
    report.put("group", JSONObject().put("people", JSONArray(group.people)).put("created", created)
        .put("opening", store.contacts.takeOpening()?.chat?.name).put("selection", store.contacts.state.value.selection == null)
        .put("missing", store.state.value.toast == store.t("Grupo creado; algunos usuarios no pudieron ser invitados.")))
    report.put("channel_refused", JSONObject().put("ok", store.contacts.addByUsername("@noticiastec"))
        .put("told", store.state.value.toast == store.t("Choose a person, not a channel or group.")))
    val person = store.contacts.addByUsername("@gloria")
    report.put("person", JSONObject().put("ok", person).put("profile", store.contacts.takeOpening()?.profile))
    val saved = store.contacts.save(null, "Nuevo", "Contacto", "+34 600 000 999")
    report.put("saved", JSONObject().put("ok", saved).put("opening", store.contacts.takeOpening()?.chat?.name)
        .put("listed", people { s -> s.items?.any { it.name == "Nuevo Contacto" } == true }.revision))
    store.contacts.delete(203L)
    report.put("uncontacted", people { s -> s.items?.none { it.id == 203L } == true }.items!!.size)
    // phase 3c: pinned messages, going to an old message and back, several messages at once, forwarding
    // (with a channel that refuses and a forum that asks for the topic) and contact cards
    report.put("pinned", JSONArray(talk { it.pinned.isNotEmpty() }.pinned.map { it.id }))
    val newest = store.conversation.state.value.messages.last { !it.service }.id
    store.conversation.pin(newest)
    report.put("pin", talk { it.pinned.size == 2 }.pinned.first().id == newest)
    store.conversation.pin(newest, unpin = true)
    report.put("unpin", JSONArray(talk { it.pinned.size == 1 }.pinned.map { it.id }))
    store.conversation.jump(1012L)  // not among the pages loaded: the messages around it replace them
    val around = talk { it.focus == 1012L }
    report.put("jump", JSONObject().put("detached", around.detached).put("first", around.messages.first().id)
        .put("last", around.messages.last().id).put("start", around.reachedStart))
    store.conversation.jump(1015L)  // one of those: only brought into view
    report.put("near", JSONObject().put("focus", store.conversation.state.value.focus).put("detached", store.conversation.state.value.detached)
        .put("count", store.conversation.state.value.messages.size))
    store.conversation.latest()
    val back = talk { !it.detached && it.messages.first().id > 1022L }
    report.put("latest", JSONObject().put("count", back.messages.size).put("focus", back.focus == null)
        .put("newest", back.messages.last().id == newest))
    val ana = store.chats.state.value.chat(201L)!!
    val pair = back.messages.filter { !it.service }.takeLast(2).map { it.id }
    pair.forEach { store.conversation.toggleSelected(it) }
    val picked = store.conversation.state.value.selected
    report.put("selected", JSONObject().put("ids", picked.map { it.id } == pair).put("forwards", ana.forwards(picked))
        .put("protected", ana.forwards(picked + picked[0].copy(protected = true)))
        .put("transcript", store.conversation.transcript(picked, ana).split("\n\n").size))
    report.put("link", JSONArray(listOf("Mira www.ejemplo.com/a, y esto", "en https://t.me/tgas.", "sin enlace")
        .map { TGMessage(1, text = it).link ?: "" }))
    store.sharing.show(TGShareRequest.Messages(201L, pair))
    store.conversation.clearSelection()
    val everyone = store.sharing.state.value.candidates(store.chats.state.value, "Saved Messages").size
    store.sharing.search("bruno")
    val bruno = store.sharing.state.value.candidates(store.chats.state.value, "Saved Messages")
    store.sharing.search("saved")
    report.put("candidates", JSONObject().put("many", everyone > 5).put("found", JSONArray(bruno.map { it.id }))
        .put("self", JSONArray(store.sharing.state.value.candidates(store.chats.state.value, "Saved Messages").map { it.id })))
    val refused = store.sharing.choose(store.chats.state.value.chat(-1001000000302L)!!)
    report.put("refused", JSONObject().put("sent", refused).put("problem", store.sharing.state.value.problem != null)
        .put("open", store.sharing.state.value.request != null))
    val forwarded = store.sharing.choose(bruno.first())
    report.put("forwarded", JSONObject().put("sent", forwarded).put("closed", store.sharing.state.value.request == null)
        .put("told", store.state.value.toast == store.t("Enviado."))
        .put("arrived", chats { s -> s.chat(202L)?.status == "sent" }.chat(202L)!!.preview == picked.last().body))
    store.contacts.createCommunity("Foro", "", false, true)
    val forum = store.contacts.takeOpening()!!.chat
    store.sharing.show(TGShareRequest.Contacts(listOf(202L, 204L)))
    val asked = store.sharing.choose(forum)  // a forum: its topics first
    report.put("topics", JSONObject().put("forum", forum.forum).put("sent", asked)
        .put("titles", JSONArray(store.sharing.state.value.topics!!.map { it.title })).put("more", store.sharing.state.value.moreTopics))
    store.sharing.loadTopics()
    report.put("more_topics", JSONObject().put("count", store.sharing.state.value.topics!!.size).put("more", store.sharing.state.value.moreTopics))
    store.sharing.search("via")
    store.sharing.loadTopics(reset = true)
    report.put("topic_search", JSONArray(store.sharing.state.value.topics!!.map { it.title }))
    val cards = store.sharing.choose(store.sharing.state.value.topics!!.first())
    report.put("cards", JSONObject().put("sent", cards).put("told", store.state.value.toast == store.t("Contact shared."))
        .put("closed", store.sharing.state.value.request == null))
    report.put("save_to_saved", JSONObject().put("ok", store.conversation.saveToSaved(listOf(pair[1])))
        .put("told", store.state.value.toast == store.t("Saved.")))
    store.conversation.selectAll()
    val all = store.conversation.state.value.selection!!.size
    store.conversation.clearSelection()
    store.conversation.toggleSelected(pair[0])
    val erased = store.conversation.deleteSelected(false)
    report.put("delete_many", JSONObject().put("ok", erased).put("selection", store.conversation.state.value.selection == null)
        .put("gone", talk { s -> s.message(pair[0]) == null }.messages.size == back.messages.size - 1)
        .put("all", all == back.messages.count { !it.service }))
    attachments(store, report)
    forums(store, report, forum)
    compose(store, report)
    menu(store, report)
    stickers(store, report)
    richText(store, report)
    threads(store, report)
    privacy(store, report)
    backgrounds(store, report) { ask(it) }
    communities(store, report)
    settingsScreen(store, report)
    accountScreen(store, report)
    customizationScreen(store, report)
    stories(store, report)
    news(store, report)
    listActions(store, report)
    calls(store, report) { ask(it) }
    floatingWindows(store, forum, report)
    composeAndCompanions(store, report) { ask(it) }
    lockAndRestore(store, report) { ask(it) }
    cachedStartup(store) { ask(it) }
    cachedHistoryRecovery(store)
    report.put("haptics", haptics)
    println(report)
    Runtime.getRuntime().halt(0)
}

// Dropped first SSE page: recover on a same-server reconnect, or from the timeout.
suspend fun cachedHistoryRecovery(store: TGStore) {
    val model = store.conversation
    suspend fun wait(peer: Long, confirmed: Boolean) = withTimeout(8_000) {
        model.state.first { it.peer == peer && !it.loading && it.historyConfirmed == confirmed }
    }
    model.previewNext = 700011L
    model.open(700011L)
    check(wait(700011, false).messages.isEmpty())
    model.reconnected()
    model.reconnected()
    val preview = wait(700011, true)
    check(preview.preview && preview.messages.single().text == "A\u0085B\u2028C\u2029🥝")
    check(preview.composerText == "borrador" && !preview.openFailed)
    model.jump(5L)
    check(model.state.value.detached)
    model.latest()
    check(!model.state.value.detached && model.state.value.preview)
    // The fixture rejects the first manual read. The second must still be offered and sent.
    model.endPreview()
    model.endPreview()
    withTimeout(3_000) { model.state.first { !it.preview } }
    model.open(700012L)
    check(wait(700012, false).messages.isEmpty())
    val ordinary = wait(700012, true)
    check(!ordinary.preview && !ordinary.openFailed && ordinary.messages.single().id == 91L)
    // An actual SSE page owns its chat even when a local cache read is already in flight.
    model.open(700013L)
    wait(700013, false)
    model.reconnected()
    store.client.call("test_cache_started", emptyMap())
    model.receive(org.tgas.nativeui.TGEvent("history", JSONObject().put("peer",700013L)
        .put("messages",JSONArray().put(JSONObject().put("id",92L).put("text","new"))), "account"))
    store.client.call("test_cache_release", emptyMap())
    check(wait(700013, true).messages.single().id == 92L)
    model.open(700014L)
    wait(700014, false)
    model.reconnected()
    val empty = wait(700014, true)
    check(!empty.openFailed && empty.messages.isEmpty())
    model.open(700015L)
    val retry = withTimeout(9_000) { model.state.first { it.peer == 700015L && it.openFailed } }
    check(!retry.historyConfirmed && retry.messages.isEmpty() && !retry.loading)
    model.close()
}

/** A cached row can only queue a selection for the matching live account. */
suspend fun cachedStartup(store: TGStore, ask: (String) -> Unit) {
    suspend fun until(test: (TGState) -> Boolean) = withTimeout(8000) { store.state.first(test) }
    suspend fun select(): Int {
        ask("test_cache_account")
        val list = until { it.cachedChats && it.account == "account" && it.startupRows.any { chat -> chat.id == 201L } }
        check(list.startupRows.all { it.photo == null && !it.online && it.emojiStatus == null })
        store.selectStartupChat(list.revision, 201L)
        check(store.state.value.startupPeer == 201L && store.takeStartupChat() == null)
        return list.revision
    }
    fun cleared(now: TGState) = check(!now.cachedChats && now.startupRows.isEmpty() && now.startupPeer == null)

    val old = select()
    ask("lock")
    cleared(until { it.locked })
    select()
    ask("test_cache_work")
    check(until { it.account == "work" && it.startupRows.isNotEmpty() }.startupPeer == null)
    store.selectStartupChat(old, 201L)
    check(store.state.value.startupPeer == null)
    select()
    ask("test_cache_error")
    cleared(until { it.stage == TGStage.ERROR })
    select()
    ask("test_cache_revoked")
    cleared(until { !it.cachedChats })
    select()
    ask("ready")
    check(until { it.stage == TGStage.READY }.startupRows.isEmpty())
    withTimeout(8000) { store.chats.state.first { it.loaded && it.account == "account" } }
    check(store.takeStartupChat()?.id == 201L)
    check(store.takeStartupChat() == null)
}

/** A section switch closes the actual peer. The next open, even a different destination, must
 * wait for this receipt. A preview is restored as a preview and a prior account is never reused. */
suspend fun splitSections(store: TGStore) {
    val chats = store.chats.state.value
    val current = store.state.value
    val target = org.tgas.nativeui.TGSplitTarget(checkNotNull(chats.chat(202)))
    val hold = org.tgas.nativeui.TGSplitMemory()
    val model = store.conversation
    suspend fun ready(peer: Long) = withTimeout(6000) { model.state.first { it.peer == peer && !it.loading } }
    model.previewNext = 202L
    model.open(202L)
    check(ready(202).preview)
    hold.park(target, chats, store)
    check(model.state.value.peer == null && model.previewNext == null)
    val next = checkNotNull(hold.take(chats, store))
    check(next.chat.id == 202L && hold.take(chats, store) == null)
    model.open(next.chat.id)
    check(ready(202).preview)
    hold.park(target, chats, store)
    hold.discard()
    check(hold.take(chats, store) == null && model.previewNext == null)
    for (invalid in listOf(current.copy(account = "other"), current.copy(locked = true), current.copy(revision = current.revision + 1))) {
        hold.park(target, chats, store)
        hold.validate(chats, invalid)
        check(hold.take(chats, store) == null)
    }
    hold.park(target, chats, store)
    hold.validate(chats.copy(chats = emptyList()), current)
    check(hold.take(chats, store) == null)
    val custom = org.tgas.nativeui.TGSplitSections("settings")
    check(custom.allows("chats") && custom.allows("settings") && !custom.allows("contacts"))
    check(custom.custom("chats", false) == "chats,settings")
    check(org.tgas.nativeui.TGSplitSections("").allows("contacts"))
}

/** Phase 3e: a forum's topics (pages, search, creating, pinning, deleting) and the conversation of each
 *  (apart from main, whose method the JVM would find too large). */
suspend fun forums(store: TGStore, report: JSONObject, forum: org.tgas.nativeui.TGChat) {
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    suspend fun topics(what: (org.tgas.nativeui.TGForumsState) -> Boolean): org.tgas.nativeui.TGForumsState =
        withTimeout(10_000) { store.forums.state.first(what) }
    store.forums.show(forum.id)
    val firstPage = topics { it.topics != null && !it.busy }
    report.put("forum_list", JSONObject().put("titles", JSONArray(firstPage.topics!!.map { it.title }))
        .put("more", firstPage.more).put("create", firstPage.canCreate).put("is_forum", firstPage.isForum(forum))
        .put("closed", JSONArray(firstPage.topics!!.first { it.title == "Solo lectura" }.statusKeys)))
    store.forums.loadMore()
    report.put("forum_more", JSONObject().put("count", store.forums.state.value.topics!!.size).put("more", store.forums.state.value.more))
    // Deleted elsewhere (another device), from the second page: the event's topic is asked about again.
    val elsewhere = store.forums.state.value.topics!!.last()
    store.client.api.forumManage(peer = forum.id, action = "delete", topicId = elsewhere.id)
    report.put("forum_elsewhere", JSONObject().put("title", elsewhere.title)
        .put("count", topics { s -> s.topics!!.none { it.id == elsewhere.id } }.topics!!.size))
    store.forums.load("fot")
    report.put("forum_search", JSONArray(store.forums.state.value.topics!!.map { it.title }))
    store.forums.load("")
    val made = store.forums.create("Recetas")!!
    report.put("topic_created", JSONArray(topics { s -> s.topics!!.any { it.id == made.id } }.topics!!.map { it.title }))
    val avisos = store.forums.state.value.topics!!.first { it.title == "Avisos" }
    store.forums.manage(avisos, "pin", pinned = true)
    report.put("topic_pinned", JSONArray(topics { s -> s.topics!!.take(2).all { it.pinned } }.topics!!.map { it.title }))
    val general = store.forums.state.value.topics!!.first { it.title == "General" }
    store.conversation.open(forum.id, general)
    val inGeneral = talk { !it.loading && it.topic?.id == general.id && it.messages.isNotEmpty() }
    store.conversation.older()
    val olderTopic = talk { it.reachedStart && !it.loadingOlder }
    report.put("topic_open", JSONObject().put("first", inGeneral.messages.size).put("start", inGeneral.reachedStart)
        .put("all", olderTopic.messages.size).put("only", olderTopic.messages.all { it.topicId == general.id })
        .put("write", inGeneral.canWrite))
    val topicOwner = requireNotNull(inGeneral.account)
    fun pollCount(owner: String, topic: Long, count: Int) =
        store.conversation.applyReactionRead(forum.id, owner, topic, count, count == 0, emptyList(), polls = true)
    pollCount(topicOwner, general.id, 3)
    pollCount("wrong-owner", general.id, 0)
    pollCount(topicOwner, avisos.id, 0)
    check(store.conversation.state.value.topic?.pollVotes == 3)
    check(store.conversation.state.value.topic?.reactions == inGeneral.topic?.reactions)
    pollCount(topicOwner, general.id, 0)
    check(store.conversation.state.value.topic?.pollVotes == 0)
    store.conversation.edited("Hola tema")
    val topicSent = store.conversation.submit()
    val arrived = talk { s -> s.messages.any { it.body == "Hola tema" } && s.pending.isEmpty() }.messages.last { it.body == "Hola tema" }
    report.put("topic_sent", JSONObject().put("ok", topicSent).put("topic", arrived.topicId == general.id).put("out", arrived.out))
    store.conversation.edited("Borrador del tema")
    val parked = org.tgas.nativeui.TGSplitMemory()
    parked.park(org.tgas.nativeui.TGSplitTarget(forum, topic = general), store.chats.state.value, store)
    check(parked.take(store.chats.state.value, store)?.topic?.id == general.id)
    store.conversation.open(forum.id, avisos)
    val inAvisos = talk { !it.loading && it.topic?.id == avisos.id && it.pinned.isNotEmpty() }
    report.put("topic_other", JSONObject().put("composer", inAvisos.composerText)
        .put("pinned", inAvisos.pinned.first().body.startsWith("Avisos:")).put("only", inAvisos.messages.all { it.topicId == avisos.id }))
    store.conversation.open(forum.id, general)
    report.put("topic_draft", talk { !it.loading && it.topic?.id == general.id && it.composerText.isNotEmpty() }.composerText)
    // A second client saves, clears and edits a forum draft. A delayed update must never cross topics,
    // windows or accounts, or replace local keystrokes that have yet to be committed to state.
    fun remoteTopicDraft(topic: Long, text: String, owner: String? = store.state.value.account, unsupported: Boolean = false) {
        val data = JSONObject().put("peer", forum.id).put("thread_root", topic).put("account", owner)
            .put("record", JSONObject().put("text", text).put("unsupported", unsupported))
        val event = org.tgas.nativeui.TGEvent("draft", data, store.state.value.account)
        store.conversation.receive(event)
        store.forums.receiveDraft(event)
    }
    remoteTopicDraft(avisos.id, "Otro tema")
    remoteTopicDraft(general.id, "Otra cuenta", "wrong-owner")
    check(store.conversation.state.value.composerText == "Borrador del tema")
    remoteTopicDraft(general.id, "Desde otro dispositivo")
    check(store.conversation.state.value.composerText == "Desde otro dispositivo")
    remoteTopicDraft(general.id, "")
    check(store.conversation.state.value.composerText.isEmpty())
    store.conversation.edited("Escritura local")
    remoteTopicDraft(general.id, "", unsupported = true)
    check(store.conversation.state.value.draftUnsupported)
    check(store.forums.state.value.topics!!.first { it.id == general.id }.hasDraft)
    check(store.conversation.state.value.composerText == "Escritura local")
    remoteTopicDraft(general.id, "")
    check(!store.conversation.state.value.draftUnsupported)
    check(!store.forums.state.value.topics!!.first { it.id == general.id }.hasDraft)
    check(org.tgas.nativeui.TGForumTopic.from(JSONObject().put("id", 1).put("has_draft", true))!!.hasDraft)
    check(general.withDraft(JSONObject().put("reply", 13)).hasDraft)
    check(general.withDraft(JSONObject().put("files", JSONArray().put("file"))).hasDraft)
    remoteTopicDraft(general.id, "Cambios tardíos")
    check(store.conversation.state.value.composerText == "Escritura local")
    store.conversation.edited("")
    store.conversation.open(forum.id, firstPage.topics!!.first { it.title == "Solo lectura" })
    report.put("topic_closed", talk { !it.loading && it.topic?.title == "Solo lectura" }.canWrite)
    store.conversation.open(forum.id, made)
    talk { !it.loading && it.topic?.id == made.id }
    val erasedTopic = store.forums.manage(made, "delete")
    val gone = talk { it.topicGone }
    report.put("topic_gone", JSONObject().put("ok", erasedTopic).put("write", gone.canWrite)
        .put("listed", JSONArray(topics { s -> s.topics!!.size == 3 && s.topics!!.none { it.id == made.id } }.topics!!.map { it.title })))
    store.conversation.close()
    val plain = org.tgas.nativeui.TGChat(id = forum.id, name = forum.name, kind = forum.kind)
    store.conversation.open(plain.id)  // a forum its row did not announce: its topics instead
    report.put("forum_found", JSONObject().put("known", topics { forum.id in it.known }.isForum(plain))
        .put("closed", talk { it.peer == null }.peer == null))
}

/** Phase 3f: polls, checklists, articles, contact cards, and sending without sound or later (apart from main too). */
suspend fun compose(store: TGStore, report: JSONObject) {
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    fun later(days: Int) = java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm", java.util.Locale.US)
        .format(java.util.Calendar.getInstance().apply { add(java.util.Calendar.DAY_OF_YEAR, days) }.time)
    val group = -1001000000301L
    store.conversation.open(group)
    val opened = talk { s -> !s.loading && s.messages.count { it.poll != null } == 2 }
    val design = opened.messages.first { it.poll?.quiz == false }
    val quiz = opened.messages.first { it.poll?.quiz == true }
    report.put("polls", JSONObject().put("question", design.poll!!.question).put("results", design.poll!!.showsResults)
        .put("creator", quiz.poll!!.creator).put("hidden", quiz.poll!!.answers.none { it.correct }))
    // A vote shows the shares; taking it back hides them again.
    val voted = store.conversation.vote(design.id, listOf(design.poll!!.answers.first { it.text == "Moderno" }.option))
    val counted = talk { s -> s.message(design.id)?.poll?.voted == true }.message(design.id)!!.poll!!
    report.put("voted", JSONObject().put("ok", voted).put("total", counted.total).put("results", counted.showsResults)
        .put("share", counted.share(counted.answers.first { it.chosen })))
    store.conversation.vote(design.id, emptyList())
    val retracted = talk { s -> s.message(design.id)?.poll?.voted == false }.message(design.id)!!.poll!!
    report.put("retracted", JSONObject().put("total", retracted.total).put("results", retracted.showsResults))
    // A quiz tells its right answer and explanation once voted; closed, it settles.
    store.conversation.vote(quiz.id, listOf(quiz.poll!!.answers[1].option))
    val solved = talk { s -> s.message(quiz.id)?.poll?.voted == true }.message(quiz.id)!!.poll!!
    report.put("quiz", JSONObject().put("correct", JSONArray(solved.answers.filter { it.correct }.map { it.text }))
        .put("solution", solved.solution))
    val shut = store.conversation.closePoll(quiz.id)
    report.put("poll_closed", JSONObject().put("ok", shut)
        .put("settled", talk { s -> s.message(quiz.id)?.poll?.closed == true }.message(quiz.id)!!.poll!!.settled))
    // A poll of mine, answering a message: two answers at least, and more from the others.
    val draft = TGPollDraft(question = "¿Cena?", answers = listOf("Pizza", " "))
    val ready = draft.copy(answers = listOf("Pizza", "Pasta"))
    report.put("poll_ready", JSONArray().put(draft.ready).put(ready.ready).put(ready.copy(quiz = true).ready)
        .put(ready.copy(quiz = true, correct = setOf(1)).ready))
    store.conversation.reply(design.id)
    val sentPoll = store.conversation.sendPoll(ready.copy(multiple = true, openAnswers = true))
    val mine = talk { s -> s.messages.any { it.poll?.question == "¿Cena?" } }.messages.last { it.poll?.question == "¿Cena?" }
    val answered = store.conversation.addPollAnswer(mine.id, "Tacos")
    report.put("own_poll", JSONObject().put("ok", sentPoll).put("out", mine.out).put("multiple", mine.poll!!.multiple)
        .put("reply", mine.replyTo == design.id).put("used", store.conversation.state.value.replyTo == null).put("added", answered)
        .put("answers", JSONArray(talk { s -> s.message(mine.id)?.poll?.answers?.size == 3 }.message(mine.id)!!.poll!!.answers.map { it.text })))
    val refused = store.conversation.sendPoll(ready.copy(quiz = true))  // a quiz without its right answer
    report.put("poll_refused", JSONObject().put("ok", refused).put("told", store.state.value.toast == store.t("Choose the correct answer")))
    // A checklist, an article and a contact card arrive in the chat.
    val listed = store.conversation.sendChecklist("Compra", "pan\n\n leche ")
    val wrote = store.conversation.sendArticle("# Notas\n\nTexto de prueba", html = false, rtl = true, noLinks = false)
    val carded = store.conversation.sendContact("Marta", "", "+34 600 000 999")
    val arrived = talk { s -> listOf("checklist", "article", "contact").all { kind -> s.messages.any { it.kind == kind && it.out } } }
    val article = arrived.messages.last { it.kind == "article" }
    report.put("composed", JSONObject().put("ok", JSONArray().put(listed).put(wrote).put(carded))
        .put("checklist", arrived.messages.last { it.kind == "checklist" }.body)
        .put("contact", arrived.messages.last { it.kind == "contact" }.body)
        .put("article", JSONArray(store.conversation.article(article.id)!!.toList())))
    report.put("compose_empty", JSONArray().put(store.conversation.sendChecklist("Vacía", " \n ")).put(store.conversation.sendArticle(" ", false, false, false)))
    // Without sound, and for later: listed soonest first, sent now or deleted.
    store.conversation.edited("Sin sonido")
    val quiet = store.conversation.submit(silent = true)
    talk { s -> s.messages.any { it.body == "Sin sonido" } && s.pending.isEmpty() }
    store.conversation.edited("Pasado")
    val past = store.conversation.submit(schedule = "2020-01-01T10:00")
    report.put("past", JSONObject().put("ok", past).put("composer", store.conversation.state.value.composerText))
    store.conversation.edited("Pasado mañana")
    val farther = store.conversation.submit(schedule = later(2))
    val toldLater = store.state.value.toast == store.t("Schedule message") + " ✓"
    store.conversation.edited("Mañana")
    store.conversation.submit(schedule = later(1))
    val waiting = store.conversation.scheduledMessages()!!
    report.put("scheduled", JSONObject().put("ok", JSONArray().put(quiet).put(farther)).put("told", toldLater)
        .put("composer", store.conversation.state.value.composerText).put("bodies", JSONArray(waiting.map { it.body }))
        .put("when", waiting.all { (it.scheduled ?: 0) > System.currentTimeMillis() / 1000 }))
    val left = store.conversation.scheduledAction(waiting.first().id, sendNow = true)!!
    val sentNow = store.state.value.toast == store.t("Enviado.")
    talk { s -> s.messages.any { it.body == "Mañana" && it.out } }
    val none = store.conversation.scheduledAction(left.single().id, sendNow = false)!!
    report.put("scheduled_action", JSONObject().put("left", JSONArray(left.map { it.body })).put("sent", sentNow)
        .put("none", none.size).put("deleted", store.state.value.toast == store.t("Saved.")))
    store.conversation.close()
}

// Phase 3g: the outbox (changed, taken back, sent again) and the message's tools.
private suspend fun directionChecks(store: TGStore, model: TGSettings, incoming: Long, sent: Long) {
    val conversation = store.conversation
    val current = conversation.state.value
    fun row() = model.sections(TGSettingsTab.CHATS).flatMap { it.rows }
        .first { it.key == "p:translation_scope" } as TGSettingRow.Choice
    suspend fun choose(value: String) {
        model.choose(row(), row().options.first { it.value == value })
        check(row().value == value && store.translationScope == value)
    }
    fun event(data: JSONObject) {
        conversation.receive(org.tgas.nativeui.TGEvent("chat_translation", data.put("peer", 208), current.account))
    }
    suspend fun awaitText(id: Long) = withTimeout(10_000) {
        conversation.state.first { it.translated[id]?.text == "translated" }
    }
    check(TGTranslationTarget(JSONObject().put("translation_scope", "invalid")).direction == "all")
    check(row().value == "all" && row().options.map { it.value } == listOf("all", "sent", "received"))
    choose("sent")
    check(conversation.state.value.translate == null)
    event(JSONObject().put("translate", "fr"))
    val first = store.client.call("test_chat_batch", emptyMap()) as JSONArray
    val sentIds = current.messages.filter { it.out && !it.service && it.body.isNotBlank() }.takeLast(60).map { it.id }
    check((0 until first.length()).map(first::optLong) == sentIds)
    choose("received")
    val received = awaitText(incoming)
    check(received.translated.keys.all { id -> current.messages.any { it.id == id && !it.out } })
    conversation.toggleOriginal(incoming)
    check(incoming in conversation.state.value.originals)
    choose("sent")
    check(incoming !in conversation.state.value.originals && incoming !in conversation.state.value.translated)
    check(incoming !in awaitText(sent).translated)
    val cached = JSONObject().put("translate", "fr").put("translated", JSONObject()
        .put(incoming.toString(), JSONObject().put("text", "hidden"))
        .put(sent.toString(), JSONObject().put("text", "translated")))
    event(cached)
    check(conversation.state.value.translated.keys == setOf(sent))
    val window = org.tgas.nativeui.TGWindow(store.chats.state.value.chat(208L)!!, current.account!!, 1L,
        org.tgas.nativeui.TGWindowRect(), messages = current.messages)
    check(window.withTranslation(cached, "received").translations.keys == setOf(incoming))
    check(window.withTranslation(cached, "sent").translations.keys == setOf(sent))
    choose("all")
    check(sent in awaitText(incoming).translated)
    event(JSONObject().put("translate", JSONObject.NULL))
    check(conversation.state.value.translated.isEmpty())
    choose("sent") // the individual translation of a received message must still work
}

suspend fun menu(store: TGStore, report: JSONObject) {
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    fun result(): JSONObject? = (store.conversation.state.value.tool as? TGMessageTool.Result)
        ?.let { JSONObject().put("title", it.title).put("text", it.text) }
    // Hugo's chat: a message that failed and one waiting.
    store.conversation.open(208L)
    val box = talk { s -> !s.loading && s.pending.size == 2 }
    val failed = box.pending.first { it.failed }
    val waiting = box.pending.first { !it.failed }
    report.put("outbox", JSONObject().put("settled", box.pending.all { it.settled }).put("error", failed.error)
        .put("full", failed.full).put("written", (failed.created ?: Long.MAX_VALUE) < System.currentTimeMillis() / 1000))
    val blank = store.conversation.editPending(waiting.key, "  ")
    val changed = store.conversation.editPending(waiting.key, " Te llamo a las 6 ")
    val edited = talk { s -> s.pending.any { it.text == "Te llamo a las 6" } }
    val removed = store.conversation.removePending(waiting.key)
    val one = talk { s -> s.pending.size == 1 }
    val retried = store.conversation.retryPending(failed.key)
    val delivered = talk { s -> s.pending.isEmpty() && s.messages.any { it.out && it.body == failed.full } }
    report.put("outbox_done", JSONObject().put("blank", blank).put("edited", changed)
        .put("text", edited.pending.first { it.key == waiting.key }.full).put("removed", removed)
        .put("left", one.pending.single().key == failed.key).put("retried", retried)
        .put("arrived", delivered.messages.last { it.out }.body))
    // Translation in the app's language first, Telegram AI's summary, a report and every reaction.
    val chat = store.chats.state.value.chat(208L)!!
    val target = delivered.messages.last { !it.out && !it.service && it.body.isNotEmpty() && it.poll == null }
    val languages = store.conversation.translationLanguages
    check(store.conversation.translationTarget == null)
    store.conversation.requestTranslation(target, delivered)
    check(store.conversation.state.value.tool is TGMessageTool.Languages)
    store.conversation.showTool(null)
    val translationPrefs = TGSettings(store)
    directionChecks(store, translationPrefs, target.id, delivered.messages.last { it.out && it.body == failed.full }.id)
    suspend fun translateMode(mode: String) {
        val options = JSONObject().put("translation_mode", mode).put("translation_language", "fr")
        check(translationPrefs.saveLook(JSONObject().put("presentation_changes", options)))
    }
    translateMode("fixed")
    store.conversation.requestTranslation(target, delivered)
    val translated = result()
    check(translationPrefs.set("p:translation_scope", "all"))
    translateMode("ask")
    store.conversation.showTool(null)
    store.conversation.summarize(target)
    val summary = result()
    store.conversation.showTool(null)
    store.conversation.report(target.id)
    val reasons = store.conversation.state.value.tool as? TGMessageTool.ReportReasons
    store.conversation.report(target.id, option = "03")
    val comment = store.conversation.state.value.tool as? TGMessageTool.ReportComment
    val reported = store.conversation.report(target.id, option = "03", comment = "Es spam")
    val told = store.state.value.toast == store.t("Denuncia enviada a Telegram.")
    report.put("tools", JSONObject().put("language", store.conversation.interfaceLanguage)
        .put("first", languages.first().first).put("languages", languages.size)
        .put("translated", translated).put("summary", summary)
        .put("reasons", JSONArray(reasons?.reasons?.map { it.text + "=" + it.option })).put("title", reasons?.title)
        .put("comment", JSONObject().put("option", comment?.option).put("optional", comment?.optional))
        .put("reported", reported).put("told", told).put("closed", store.conversation.state.value.tool == null)
        .put("old", store.conversation.knowsReadTime(target, chat)))
    store.conversation.showReactions(target)
    val reactions = store.conversation.state.value.tool as? TGMessageTool.Reactions
    store.conversation.showTool(null)
    report.put("all_reactions", JSONObject().put("count", reactions?.values?.size).put("first", reactions?.values?.firstOrNull())
        .put("id", reactions?.id == target.id))
    // When a message was read: in a private chat and in a group; an edited message's date.
    store.conversation.open(202L)
    val bruno = talk { s -> !s.loading && s.messages.isNotEmpty() }
    val seen = bruno.messages.last { it.out && it.read && !it.service }
    check(store.conversation.quickReactions(seen) == listOf("😭", "💘", "🫡", "🥲", "❤️", "😈", "🔥"))
    check(bruno.doubleTapReaction == "👍")
    check(store.conversation.editedLine(seen.copy(editedAt = System.currentTimeMillis() / 1000))!!
        .startsWith(store.t("Edited today at")))
    val brunoRead = store.conversation.readLine(seen, store.chats.state.value.chat(202L)!!)
    val brunoChat = store.chats.state.value.chat(202L)!!
    store.conversation.open(-1001000000301L)
    val team = talk { s -> !s.loading && s.messages.any { it.out } }
    val groupRead = store.conversation.readLine(team.messages.last { it.out && !it.service },
        store.chats.state.value.chat(-1001000000301L)!!)
    val editedMessage = team.messages.firstOrNull { it.editedAt != null }
    report.put("read_time", JSONObject().put("user", brunoRead).put("group", groupRead)
        .put("unread", store.conversation.knowsReadTime(seen.copy(read = false), brunoChat))
        .put("long_ago", store.conversation.knowsReadTime(seen.copy(date = seen.date!! - 8 * 86_400), brunoChat))
        .put("edited", editedMessage?.let { msg ->
            val line = store.conversation.editedLine(msg)
            listOf("Edited at", "Edited today at").any { line?.startsWith(store.t(it) + " ") == true }
        }))
    // 4.3: Telegram fills in the open transcription under the voice note without a second request.
    store.conversation.open(201L)
    val voice = talk { s -> !s.loading && s.messages.any { it.voice } }.messages.last { it.voice }
    store.conversation.transcribe(voice)
    val first = store.conversation.state.value.message(voice.id)!!
    check(first.transcriptOpen && first.transcriptPending)
    val whole = talk { s -> s.message(voice.id)?.let { it.transcriptOpen && !it.transcriptPending } == true }
        .message(voice.id)!!
    store.conversation.transcribe(whole)
    check(!store.conversation.state.value.message(voice.id)!!.transcriptOpen)
    report.put("transcribed", JSONObject().put("first", first.transcript).put("then", whole.transcript))
    store.conversation.close()
}

suspend fun attachments(store: TGStore, report: JSONObject) = kotlinx.coroutines.coroutineScope {
    suspend fun talk(what: (TGConversationState) -> Boolean) = withTimeout(10_000) { store.conversation.state.first(what) }
    // phase 3d: files attached to a message (the core's picker, kept in the draft, sent with a caption)
    // and a voice message recorded by the core
    val attached = store.conversation.pick("gallery")
    val one = talk { it.attachments.size == 1 && it.uploading == 0 }
    report.put("attached", JSONObject().put("ok", attached).put("name", one.attachments.first().name)
        .put("photo", one.attachments.first().isPhoto).put("quality", one.photoQuality).put("can", one.canSubmit))
    store.conversation.pick("any")  // «Archivo»: photos go untouched
    val two = talk { it.attachments.size == 2 && it.uploading == 0 }
    report.put("as_file", JSONObject().put("names", JSONArray(two.attachments.map { it.name })).put("quality", two.photoQuality)
        .put("room", two.attachmentRoom))
    // A replacement survives close/reopen and does not displace the other attachment.
    val replacement = java.io.File.createTempFile("photo", ".png")
    try {
        replacement.writeBytes(byteArrayOf(1, 2, 3))
        val before = two.attachments.first()
        check(store.conversation.replacePhoto(before, replacement))
        val after = store.conversation.state.value
        check(after.attachments.first().key != before.key && after.attachments.first().size == 3L)
        check(after.attachments.last() == two.attachments.last() && after.photoQuality == two.photoQuality)
        check(!store.conversation.replacePhoto(before, replacement))
    } finally { replacement.delete() }
    store.conversation.setPhotoQuality("hd")
    store.conversation.close()  // left at once: what was attached still becomes the draft
    store.conversation.open(201L)
    val restored = talk { !it.loading && it.attachments.size == 2 }
    report.put("draft_files", JSONObject().put("names", JSONArray(restored.attachments.map { it.name })).put("quality", restored.photoQuality))
    store.conversation.removeAttachment(restored.attachments.last().key)
    report.put("removed", JSONArray(store.conversation.state.value.attachments.map { it.name }))
    store.conversation.edited("Con pie")
    val went = store.conversation.submit()
    val carrying = talk { s -> s.pending.any { it.files } }
    report.put("sending_files", JSONObject().put("ok", went).put("text", carrying.pending.first { it.files }.text)
        .put("left", carrying.attachments.size).put("composer", carrying.composerText))
    val photo = talk { s -> s.messages.lastOrNull()?.kind == "image" && s.pending.isEmpty() }.messages.last()
    report.put("sent_files", JSONObject().put("caption", photo.caption).put("out", photo.out).put("visual", photo.visual))
    val recorder = TGVoiceRecorder(store, this, 201L, store.state.value.account, null)
    recorder.start()
    val heard = withTimeout(10_000) { recorder.state.first { it.seconds > 0 } }
    report.put("voice", JSONObject().put("phase", heard.phase.name).put("level", heard.level > 0))
    val early = recorder.stop(send = false)
    report.put("voice_stopped", JSONObject().put("sent", early).put("phase", recorder.state.value.phase.name)
        .put("clock", recorder.state.value.clock.startsWith("0:")))
    repeat(2) {
        val previous = recorder.state.value
        check(!previous.preview.isNullOrEmpty())
        recorder.resume()
        withTimeout(10_000) { recorder.state.first { it.seconds > previous.seconds } }
        check(!recorder.stop(send = false))
        val joined = recorder.state.value
        check(joined.phase == TGVoicePhase.RECORDED && joined.seconds > previous.seconds && joined.preview != previous.preview)
    }
    val spokenSent = recorder.send()
    val spoken = talk { s -> s.messages.lastOrNull()?.voice == true }.messages.last()
    report.put("voice_sent", JSONObject().put("ok", spokenSent).put("kind", spoken.kind).put("duration", (spoken.duration ?: 0) >= 1))
    val dropped = TGVoiceRecorder(store, this, 201L, store.state.value.account, null)
    dropped.start()
    dropped.cancel()  // closing the sheet: the core lets the microphone go
    delay(500)
    val next = TGVoiceRecorder(store, this, 201L, store.state.value.account, null)
    next.start()
    report.put("voice_again", next.state.value.phase.name)
    next.cancel()
    delay(300)
}

/** Phase 3h: the sticker and custom emoji picker (its tabs, packs and search with «More»), a sticker sent,
 *  custom emoji in the composer, its draft and the message, «View pack» and «Save pack», and the custom
 *  emoji reactions. */
suspend fun stickers(store: TGStore, report: JSONObject) = kotlinx.coroutines.coroutineScope {
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    suspend fun picked(picker: TGStickerPicker, what: (TGStickerPickerState) -> Boolean): TGStickerPickerState =
        withTimeout(10_000) { picker.state.first(what) }
    fun name(choice: TGStickerChoice) = (choice as? TGStickerChoice.Pack)?.pack?.title ?: choice::class.simpleName
    // The pure parts: the emoji follow the text, in UTF-16 here and in code points for the core.
    // Core.message_json uses empty media_kind and a boolean forwarded for ordinary messages.
    val plain = JSONObject().put("id", 401).put("out", true).put("text", "😀a😀").put("kind", "").put("forwarded", false)
    val pair = JSONArray().put(JSONArray().put("8502").put("😀"))
    val info = JSONObject().put("id", 402).put("name", "Nombre 😀").put("emoji_status", "5886281284634848597")
        .put("name_emojis", pair).put("preview", "Hola 😀").put("emojis", pair)
        .put("draft", "Hoy 😀").put("draft_emojis", pair)
    val row = org.tgas.nativeui.TGChat.from(info)!!
    check(row.emojiStatus?.id == "5886281284634848597" && row.nameEmoji.single().at == 7)
    check(row.previewEmoji.single().at == 5 && row.draftEmoji.single().at == 4)
    check(org.tgas.nativeui.TGContact.from(info)?.emojiStatus == row.emojiStatus)
    check(org.tgas.nativeui.TGChat.from(info.put("emoji_status_until", 1))?.emojiStatus == null)
    val folder = org.tgas.nativeui.TGFolder.list(JSONArray().put(info.put("title", "Test 😀"))).single()
    check(folder.emoji.single().id == "8502")
    val notice = info.put("account", "test").put("peer", 402).put("body", "Aviso 😀")
    check(org.tgas.nativeui.TGNotice.from(notice, 1)?.emoji?.single()?.at == 6)
    val exact = JSONArray().put(JSONArray().put(2).put(3).put("8502").put("😀"))
    val own = TGMessage.from(plain.put("edit_text", "😀a😀").put("custom_emojis", pair).put("custom_spans", exact))!!
    check(own.editable && own.kind == null && own.emoji.single().at == 3)
    check(!own.copy(out = false, editText = null).editable && !own.copy(service = true).editable)
    check(!own.copy(editUntil = 1).editable && own.copy(editText = "", editMedia = "visual").canReplacePhoto)
    val file = TGMessage.from(JSONObject().put("id", 72).put("text", "[Archivo]").put("kind", "file")
        .put("edit_text", "😀a😀").put("edit_media", "file").put("edit_custom", exact)
        .put("edit_formats", JSONArray().put(JSONArray().put(2).put(3).put("bold"))))!!
    check(file.editEmoji.single().at == 3 && file.draftFormats(file.editText!!).single().text == "a")
    check(file.editable && !file.canReplacePhoto && !file.copy(editText = null).editable)
    check(!TGMessage.from(plain.put("forwarded", true))!!.editable)
    val caption = TGMessage.from(plain.put("visual", true).put("kind", "image").put("caption", "😀😀")
        .put("forwarded", false).put("custom_spans", JSONArray()).put("custom_emojis", pair.put(pair.get(0))))!!
    check(caption.editable && caption.emoji.map { it.at } == listOf(0, 2))
    val smile = TGDraftEmoji("8501", "😀", 1)
    report.put("draft_emoji", JSONObject()
        .put("typed_before", TGDraftEmoji.follow(listOf(smile), "a😀b", "xa😀b").single().at)
        .put("typed_after", TGDraftEmoji.follow(listOf(smile), "a😀b", "a😀bc").single().at)
        .put("cut", TGDraftEmoji.follow(listOf(smile), "a😀b", "ab").size)
        .put("spans", TGDraftEmoji.spans(listOf(TGDraftEmoji("8502", "😎", 3)), "😀a😎!"))
        .put("placed", TGDraftEmoji.list(JSONArray().put(JSONArray().put(2).put(3).put("8502").put("😎")), "😀a😎!").single().at)
        .put("gone", TGDraftEmoji.spans(listOf(smile), "abc").length())
        .put("custom", JSONArray().put(tgCustomReaction("8508")).put(tgCustomReaction("👍")).put(tgCustomReaction(""))))
    store.conversation.open(201L)
    talk { s -> !s.loading && s.messages.isNotEmpty() }
    // «Stickers»: the recent ones, the favourites and each saved pack.
    val picker = TGStickerPicker(store, false, this)
    picker.start()
    val recent = picker.state.value
    picker.choose(1)
    val favourites = picker.state.value
    picker.choose(2)
    val pack = picker.state.value
    report.put("sticker_picker", JSONObject().put("choices", JSONArray(recent.choices.map(::name)))
        .put("recent", JSONArray(recent.documents.map { it.docId })).put("favourites", JSONArray(favourites.documents.map { it.docId }))
        .put("pack", JSONArray(pack.documents.map { it.emoji })).put("status", pack.status == "6 · " + store.t("Stickers")))
    // A search after typing stops: a page, its packs, then «More»; emptied, the recent ones again.
    picker.search("gat")
    picker.search("gatos")
    val first = picked(picker) { it.choice == TGStickerChoice.Results && it.documents.size == 4 }
    picker.runSearch(page = true)
    val second = picker.state.value
    picker.search("")
    val cleared = picked(picker) { it.choice == TGStickerChoice.Recent && it.documents.size == 3 }
    report.put("sticker_search", JSONObject().put("choices", JSONArray(first.choices.map(::name))).put("more", first.more)
        .put("next", JSONArray(second.documents.map { it.docId })).put("more_after", second.more)
        .put("cleared", cleared.query.isEmpty()))
    // 5.2: GIFs use opaque next tokens, not sticker offsets. Repeated emoji from one set resolve once.
    picker.show(custom = false, gifs = true)
    check(picker.state.value.gifs && picker.state.value.documents.size == 3)
    picker.search("telegram")
    picked(picker) { it.gifs && it.choice == TGStickerChoice.Results && it.more }
    picker.runSearch(page = true)
    check(!picker.state.value.more && picker.state.value.documents.size == 3)
    val packs = store.conversation.messagePacks(listOf("8501", "8502", "8601"))
    check(packs.size == 2 && packs.all { it.documents.isNotEmpty() })
    // «Custom emoji»: recent ones (standard emoji among them) and the emoji packs.
    picker.show(custom = true)
    val emoji = picker.state.value
    report.put("emoji_picker", JSONObject().put("custom", emoji.custom).put("choices", JSONArray(emoji.choices.map(::name)))
        .put("standard", JSONArray(emoji.documents.filter { it.standard }.map { it.emoji }))
        .put("documents", JSONArray(emoji.documents.mapNotNull { it.docId })))
    picker.stop()
    // A sticker sent, answering a message.
    val answered = store.conversation.state.value.messages.last { !it.out && !it.service }.id
    store.conversation.reply(answered)
    val sent = store.conversation.sendSticker("8003")
    val sticker = talk { s -> s.messages.lastOrNull()?.stickerId == "8003" }
    report.put("sticker_sent", JSONObject().put("ok", sent).put("kind", sticker.messages.last().kind)
        .put("reply", sticker.messages.last().replyTo == answered).put("used", sticker.replyTo == null))
    // A custom emoji where the cursor was, a standard one before it, and more text: the draft keeps them.
    store.conversation.edited("Hola ")
    store.conversation.insertEmoji("😀", "8501", at = 5)
    val inserted = store.conversation.state.value
    store.conversation.insertEmoji("👍", at = 0)
    store.conversation.edited("👍Hola 😀!")
    val typed = store.conversation.state.value
    report.put("inserted", JSONObject().put("text", inserted.composerText).put("caret", inserted.composerCaret?.second)
        .put("revision", inserted.composerCaret?.first == inserted.composerRevision).put("focus", typed.composerFocus)
        .put("emoji", JSONArray(typed.composerEmoji.map { it.id + "@" + it.at })))
    talk { s -> s.draft == "👍Hola 😀!" && s.draftEmoji.size == 1 }
    store.conversation.close()
    store.conversation.open(201L)
    val back = talk { s -> !s.loading && s.composerText == "👍Hola 😀!" }
    report.put("emoji_draft", JSONArray(back.composerEmoji.map { it.id + "@" + it.at }))
    val written = store.conversation.submit()
    talk { s -> s.messages.lastOrNull()?.let { it.out && it.body == "👍Hola 😀!" } == true }
    check(store.conversation.state.value.messages.last().emoji.single() == TGDraftEmoji("8501", "😀", 7))
    report.put("emoji_sent", JSONObject().put("ok", written).put("left", store.conversation.state.value.composerEmoji.size))
    // «View pack» of Ana's sticker: not saved; saving it archives an older pack. A document without a pack fails.
    val ana = store.conversation.state.value.messages.first { it.kind == "sticker" && it.stickerId == "8201" }
    val unsaved = store.conversation.packOf(ana.stickerId!!)
    val archived = store.conversation.installPack(unsaved.pack.id)
    val saved = store.conversation.packOf(ana.stickerId!!)
    val missing = runCatching { store.conversation.packOf("9999") }.exceptionOrNull()
    report.put("pack", JSONObject().put("title", unsaved.pack.title).put("installed", unsaved.installed)
        .put("documents", unsaved.documents.size).put("archived", archived).put("saved", saved.installed)
        .put("missing", missing != null))
    // The custom emoji reactions used lately, and one chosen.
    val target = store.conversation.state.value.messages.last { !it.service && it.reactions.any { r -> r.value == "8508" } }
    store.conversation.showReactions(target)
    val reactions = store.conversation.state.value.tool as? TGMessageTool.Reactions
    store.conversation.showTool(null)
    store.conversation.react(target.id, "8602")
    val reacted = talk { s -> s.message(target.id)?.reactions?.any { it.value == "8602" && it.chosen } == true }
    report.put("custom_reactions", JSONObject().put("custom", JSONArray(reactions?.custom))
        .put("reacted", reacted.message(target.id)!!.reactions.map { it.value }.contains("8508")))
    store.conversation.close()
}

/** Phase 3i: a message's formatting, links and quotes; formatting while writing (its draft and the message
 *  sent, in UTF-16 here and code points for the core); a @username's chat and «Buscar en el chat». */
suspend fun richText(store: TGStore, report: JSONObject) {
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    fun runs(block: TGTextBlock, text: String) = JSONArray(block.runs.map { run ->
        text.substring(run.start, run.end) + "|" + run.styles.sorted().joinToString(",") + "|" + (run.link?.target ?: "")
    })
    // The pure parts: links in plain text, and the composer's formatting following its words.
    report.put("links", JSONObject()
        .put("found", JSONArray(TGTextLink.find("Mira https://telegram.org/blog, a@b.es, @noticiastec, #TeleGraph y www.x.org.")
            .map { (range, link) -> link.kind.name + ":" + link.target + "@" + range.first }))
        .put("short", TGTextLink.find("@abc y a#b").size)
        .put("browser", JSONArray(listOf("www.x.org", "javascript:alert(1)", "https://u@x.org", "http://[::1]:80/a", "https://")
            .map { TGTextLink.browserUrl(it) ?: "-" })))
    val text = "😀 Hola mundo"
    val bold = TGDraftFormat.applied(emptyList(), text, 8, 13, "bold")
    report.put("draft_formats", JSONObject()
        .put("spans", TGDraftFormat.spans(bold, text))
        .put("again", TGDraftFormat.applied(bold, text, 8, 13, "bold").size)
        .put("typed", TGDraftFormat.follow(bold, "¡$text!").single().start)
        .put("moved", TGDraftFormat.follow(bold, "mundo y $text").single().start)
        .put("cut", TGDraftFormat.follow(bold, "😀 Hola mund").size)
        .put("cleared", JSONArray(listOf(TGDraftFormat.cleared(bold, 0, 3).size, TGDraftFormat.cleared(bold, 9, 10).size,
            TGDraftFormat.cleared(bold, 4, 4).size)))
        .put("listed", TGDraftFormat.list(JSONArray().put(JSONArray().put(7).put(12).put("italic").put(JSONObject.NULL)), text)
            .single().let { it.start.toString() + "-" + it.end + ":" + it.text + ":" + it.argument }))
    store.conversation.open(201L)
    val opened = talk { s -> !s.loading && s.messages.isNotEmpty() }
    // Ana's messages with formatting, links and quotes.
    val noted = opened.messages.first { it.body.startsWith("Recuerda:") }
    val shown = TGRichText.blocks(noted.body, noted.formats, links = true)
    val quoted = opened.messages.first { it.body.startsWith("Te copio") }
    val quotes = TGRichText.blocks(quoted.body, quoted.formats, links = true)
    val linked = opened.messages.first { it.body.startsWith("Mira https") }
    report.put("message_formats", JSONObject()
        .put("styles", JSONArray(noted.formats.map { it.style }))
        .put("runs", runs(shown.single(), noted.body))
        .put("ascii", TGRichText.blocks(noted.body, emptyList(), links = true).single().plain)
        .put("quotes", JSONArray(quotes.map { (if (it.collapsed) "collapsed" else if (it.quote) "quote" else "text") + ":" +
            quoted.body.substring(it.start, it.end).take(12) }))
        .put("links", runs(TGRichText.blocks(linked.body, linked.formats, links = true).single(), linked.body))
        .put("links_off", TGRichText.blocks(linked.body, linked.formats, links = false).single().plain))
    // Formatting while writing: on, off again, a link refused and one taken; the draft keeps it.
    store.conversation.edited(text)
    val on = store.conversation.format("bold", 8, 13)
    val off = store.conversation.format("bold", 8, 13)
    store.conversation.format("bold", 8, 13, caret = false)
    val refused = store.conversation.formatLink(3, 7, "ftp://x")
    val refusedTold = store.state.value.toast == store.t("Use an https://, http:// or tg:// link.")
    val taken = store.conversation.formatLink(3, 7, " https://telegram.org ")
    val written = store.conversation.state.value
    report.put("formatting", JSONObject().put("on", on).put("off", off).put("refused", refused).put("told", refusedTold)
        .put("taken", taken).put("nothing", store.conversation.format("italic", 4, 4))
        .put("formats", JSONArray(written.composerFormats.map { it.style + ":" + it.text + ":" + it.argument })))
    talk { s -> s.draft == text && s.draftFormats.size == 2 }
    store.conversation.close()
    store.conversation.open(201L)
    val back = talk { s -> !s.loading && s.composerText == text }
    report.put("format_draft", JSONArray(back.composerFormats.map { it.style + "@" + it.start }))
    val sent = store.conversation.submit()
    val delivered = talk { s -> s.messages.lastOrNull()?.let { it.out && it.body == text } == true }.messages.last()
    report.put("format_sent", JSONObject().put("ok", sent).put("left", store.conversation.state.value.composerFormats.size)
        .put("formats", JSONArray(delivered.formats.map { it.style + "@" + it.start + "-" + it.end })))
    // A @username's chat; one that is not there says why.
    val channel = store.conversation.chatNamed("noticiastec")
    val nobody = store.conversation.chatNamed("ab")
    report.put("named", JSONObject().put("channel", channel?.id).put("nobody", nobody == null)
        .put("told", store.state.value.toast))
    // «Buscar en el chat»: words, a hashtag, nothing found, and a day alone (its first message).
    val yesterday = java.util.Calendar.getInstance().apply { add(java.util.Calendar.DAY_OF_YEAR, -1) }
    val first = store.conversation.search("", yesterday)
    val midnight = (yesterday.clone() as java.util.Calendar).apply {
        set(java.util.Calendar.HOUR_OF_DAY, 0); set(java.util.Calendar.MINUTE, 0); set(java.util.Calendar.SECOND, 0)
        set(java.util.Calendar.MILLISECOND, 0)
    }.timeInMillis / 1000
    report.put("search", JSONObject()
        .put("words", JSONArray(store.conversation.search(" TERRAZA ").map { it.caption }))
        .put("tag", store.conversation.search("#TeleGraph").size)
        .put("none", store.conversation.search("zzzz").size)
        .put("day", first.size)
        .put("in_day", first.all { (it.date ?: 0) in midnight until midnight + 86_400 }))
    store.conversation.close()
}

/** Phase 3j: a bot's buttons (an answer that edits its question, one in a window, words to copy, an address, a
 *  profile, a notice, one the core refuses); a channel post's comments (the post first, the newest page, the one
 *  before, a comment written there and counted under the post, each thread's own draft); «Debate vinculado»;
 *  clearing, deleting and leaving a chat. */
suspend fun threads(store: TGStore, report: JSONObject) {
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    suspend fun chats(what: (TGChatsState) -> Boolean): TGChatsState = withTimeout(10_000) { store.chats.state.first(what) }
    store.conversation.open(-1001000000301L)
    val team = talk { s -> !s.loading && s.messages.any { it.keyboard.isNotEmpty() } }
    val bot = team.messages.first { it.keyboard.isNotEmpty() }
    val keys = bot.keyboard.flatten()
    suspend fun press(text: String) = store.conversation.pressButton(bot, keys.first { it.text == text })
    val madrid = press("Madrid")
    val edited = talk { s -> s.message(bot.id)?.body?.startsWith("El tiempo en Madrid") == true }.message(bot.id)!!
    val barcelona = press("Barcelona")
    val copied = press("Copiar el código")
    val web = press("Abrir la web")
    val profile = press("Ver a Ana")
    val phone = press("Compartir mi teléfono")
    val refused = press("Pagar con contraseña")
    report.put("bot", JSONObject()
        .put("rows", JSONArray(bot.keyboard.map { row -> row.joinToString(",") { it.kind } }))
        .put("unsupported", JSONArray(keys.filter { !it.supported }.map { it.text }))
        .put("madrid", "${madrid?.notice}|${madrid?.alert}").put("edited", edited.edited)
        .put("barcelona", "${barcelona?.notice}|${barcelona?.alert}")
        .put("copy", copied?.copy).put("url", web?.url).put("profile", profile?.profile).put("phone", phone?.notice)
        .put("refused", refused == null).put("told", store.state.value.toast))
    store.conversation.close()
    // A channel post's comments: the post's copy first, the newest page, the one before, then one written there.
    store.conversation.open(-1001000000302L)
    val channel = talk { s -> !s.loading && s.messages.any { it.comments == 12 } }
    val post = channel.messages.first { it.comments == 12 }
    store.conversation.openComments(-1001000000302L, post.id, "Noticias de tecnología")
    val waiting = store.conversation.state.value
    val thread = talk { s -> s.discussion?.root != null && !s.loading }
    val root = thread.discussion!!.root!!
    store.conversation.older()
    val whole = talk { s -> s.reachedStart && !s.loadingOlder }
    store.conversation.edited("Un comentario")
    val sent = store.conversation.submit()
    val arrived = talk { s -> s.messages.lastOrNull()?.let { it.out && it.body == "Un comentario" } == true }.messages.last()
    store.conversation.edited("Borrador del hilo")
    talk { s -> s.draft == "Borrador del hilo" }
    store.conversation.close()
    store.conversation.open(-1001000000302L)
    val back = talk { s -> !s.loading && s.discussion == null && s.messages.any { it.id == post.id } }
    report.put("comments", JSONObject()
        .put("counts", JSONArray(channel.messages.mapNotNull { it.comments }.distinct().sorted()))
        .put("waiting", waiting.peer == -1001000000302L && waiting.discussion?.root == null && waiting.loading)
        .put("peer", thread.peer).put("first", thread.messages.first().id == root)
        .put("forwarded", thread.messages.first().forwarded != null)
        .put("page", thread.messages.size - 1).put("start", thread.reachedStart)
        .put("all", whole.messages.size - 1).put("threaded", whole.messages.drop(1).all { it.threadRoot == root })
        .put("sent", sent).put("arrived", arrived.threadRoot == root)
        .put("post", back.messages.first { it.id == post.id }.comments).put("channel_draft", back.composerText))
    store.conversation.openComments(-1001000000302L, post.id, "Noticias de tecnología")
    report.put("comment_draft", talk { s -> s.discussion?.root != null && !s.loading }.composerText)
    store.conversation.edited("")
    talk { s -> s.draft.isEmpty() }
    store.conversation.close()
    // «Debate vinculado»: the channel's group; a private chat has none.
    val news = store.chats.state.value.chat(-1001000000302L)!!
    val linked = store.chats.linkedDiscussion(news)
    report.put("linked", JSONObject().put("has_link", news.hasLink).put("peer", linked?.id).put("name", linked?.name)
        .put("none", store.chats.linkedDiscussion(store.chats.state.value.chat(201L)!!) == null))
    // Clearing (the open chat empties at once), deleting a private chat and leaving a group.
    val gloria = store.chats.state.value.chat(207L)!!
    val family = store.chats.state.value.chat(-1001000000303L)!!
    store.conversation.open(207L)
    talk { s -> !s.loading && s.messages.isNotEmpty() }
    val cleared = store.chats.clearHistory(gloria)
    val emptied = store.conversation.state.value.messages.isEmpty()
    store.conversation.close()
    val deleted = store.chats.leave(gloria)
    val left = store.chats.leave(family)
    val rows = chats { s -> s.chats.none { it.id == 207L || it.id == -1001000000303L } }
    report.put("endings", JSONObject()
        .put("labels", JSONArray(listOf(store.chats.leaveLabel(gloria), store.chats.leaveLabel(family), store.chats.leaveLabel(news),
            store.chats.leaveLabel(org.tgas.nativeui.TGChat(id = 1L, name = "", kind = "secret")))))
        .put("cleared", cleared).put("emptied", emptied).put("deleted", deleted).put("left", left).put("rows", rows.chats.size))
}

suspend fun privacy(store: TGStore, report: JSONObject) {
    suspend fun chats(what: (TGChatsState) -> Boolean): TGChatsState = withTimeout(10_000) { store.chats.state.first(what) }
    suspend fun exported(what: (org.tgas.nativeui.TGExportState) -> Boolean) = withTimeout(20_000) { store.exports.state.first(what) }
    fun tools(chat: org.tgas.nativeui.TGChat) = JSONArray(store.chatTools(chat) {}.map { it.title(modern = false) })
    val ana = store.chats.state.value.chat(201L)!!
    val bruno = store.chats.state.value.chat(202L)!!
    val news = store.chats.state.value.chat(-1001000000302L)!!
    val saved = store.chats.state.value.chat(900L)!!
    // A secret chat: refused with a channel, started with Ana, its key, its timer, a new key, the notice, closed.
    val refused = store.secrets.start(news)
    val refusal = store.state.value.toast
    val secret = store.secrets.start(ana)!!
    val listed = chats { s -> s.chats.any { it.id == secret.id && it.kind == "secret" } }
    store.secrets.show(secret)
    val shown = store.secrets.state.value
    val timer = store.secrets.timer(3600)
    val ttl = store.secrets.state.value.info?.ttl
    val rekeyed = store.secrets.rekey()
    val rekeyNotice = store.state.value.toast
    val shot = store.secrets.screenshot()
    val shotNotice = store.state.value.toast
    val noExport = store.exports.open(secret).let { store.exports.state.value.peer == null }
    val closed = store.chats.leave(secret)
    store.secrets.ended(secret.id)
    val gone = chats { s -> s.chats.none { it.id == secret.id } }
    report.put("secret", JSONObject()
        .put("tools", JSONArray(listOf(tools(ana), tools(news), tools(secret), tools(saved))))
        .put("refused", refused == null).put("refusal", refusal)
        .put("name", secret.name).put("kind", secret.kind).put("listed", listed.chats.count { it.id == secret.id })
        .put("emojis", shown.info?.emojis?.split(" ")?.size).put("grid", shown.info?.grid?.size)
        .put("cells", shown.info?.grid?.all { row -> row.length == 12 && row.all { it in org.tgas.nativeui.TGSecretInfo.SHADES } })
        .put("hex", shown.info?.hex?.isNotEmpty()).put("user", shown.info?.userName).put("layer", (shown.info?.layer ?: 0) > 0)
        .put("timers", JSONArray(shown.info?.timers)).put("timer", timer).put("ttl", ttl)
        .put("units", JSONArray(listOf(0, 5, 60, 90, 3600, 86400, 172800, 604800).map {
            org.tgas.nativeui.TGSecretInfo.unit(it)?.let { (count, unit) -> "$count $unit" } ?: "-" }))
        .put("rekeyed", rekeyed).put("rekey_notice", rekeyNotice).put("shot", shot).put("shot_notice", shotNotice)
        .put("no_export", noExport).put("closed", closed).put("ended", store.secrets.state.value.let { it.ended == secret.id && it.chat == null })
        .put("gone", gone.chats.size))
    // Exporting Bruno's chat: refused sizes, one cancelled and discarded, one shared, kept and discarded.
    store.exports.open(bruno)
    val options = store.exports.state.value
    val tooSmall = store.exports.start("html", media = true, maxMiB = 0)
    val unknown = store.exports.start("pdf", media = false, maxMiB = null)
    val started = store.exports.start("json", media = true, maxMiB = 5)
    val working = store.exports.state.value.job
    val cancelled = store.exports.cancel()
    val stopped = exported { it.job?.state == "cancelled" }.job!!
    val dropped = store.exports.discard()
    store.exports.close()
    store.exports.open(bruno)
    val fresh = store.exports.state.value.let { it.peer == bruno.id && it.job == null }
    store.exports.start("both", media = false, maxMiB = null)
    val ready = exported { it.job?.ready == true }.job!!
    val shared = store.exports.share()
    val chose = store.exports.share(choose = true)
    store.exports.close()
    store.exports.open(bruno)
    val kept = store.exports.state.value.job
    val discarded = store.exports.discard()
    store.exports.close()
    // A channel: only the account's own messages.
    store.exports.open(news)
    val channel = store.exports.state.value.name
    store.exports.start("html", media = false, maxMiB = null)
    val own = exported { it.job != null }.job!!
    store.exports.cancel()
    store.exports.discard()
    store.exports.close()
    report.put("export", JSONObject()
        .put("options", "${options.peer}|${options.name}|${options.job == null}")
        .put("too_small", tooSmall).put("unknown", unknown).put("started", started)
        .put("working", working?.working).put("cancelled", cancelled).put("stopped", stopped.status(store::t))
        .put("dropped", dropped).put("fresh", fresh)
        .put("ready", "${ready.messages}|${ready.files}|${ready.skipped}|${ready.bytes > 0}")
        .put("status", ready.status(store::t).substringBefore(" · ")).put("shared", shared).put("chose", chose)
        .put("kept", kept?.id == ready.id && kept?.ready == true).put("discarded", discarded)
        .put("channel", channel).put("scope", own.scope).put("own", own.status(store::t).endsWith(" · " + store.t("En los chats públicos solo se exportan tus mensajes.")))
        .put("closed", store.exports.state.value.peer == null))
}

suspend fun backgrounds(store: TGStore, report: JSONObject, ask: (String) -> Unit) {
    val walls = store.wallpapers
    suspend fun look(what: (org.tgas.nativeui.TGWallpaperState) -> Boolean) = withTimeout(10_000) { walls.state.first(what) }
    suspend fun talk(what: (TGConversationState) -> Boolean): TGConversationState =
        withTimeout(10_000) { store.conversation.state.first(what) }
    fun backdrop(peer: Long) = when (val shown = walls.backdrop(peer)) {
        is org.tgas.nativeui.TGChatBackdrop.Interface -> "interface"
        is org.tgas.nativeui.TGChatBackdrop.Picture -> "picture:" + shown.name
        is org.tgas.nativeui.TGChatBackdrop.Wallpaper -> (if (shown.vector) "svg" else "jpg") + if (shown.motion) "+motion" else ""
    }
    fun file(peer: Long) = (walls.backdrop(peer) as? org.tgas.nativeui.TGChatBackdrop.Wallpaper)?.file
    fun actions(chat: org.tgas.nativeui.TGChat) = JSONArray(walls.actions(chat).map { it.key })
    fun hex(colors: List<Long>) = JSONArray(colors.map { "#%06x".format(it) })
    fun matrix(values: List<Float>?): Any = values?.let { JSONArray(it.map { value -> Math.round(value * 1000) / 1000.0 }) } ?: JSONObject.NULL
    fun keys(options: JSONObject) = JSONArray(options.keys().asSequence().sorted().toList())
    val ana = store.chats.state.value.chat(201L)!!
    val bruno = store.chats.state.value.chat(202L)!!
    val saved = store.chats.state.value.chat(900L)!!
    val group = store.chats.state.value.chats.first { it.kind == "group" }
    val secret = org.tgas.nativeui.TGChat(id = 1L, name = "", kind = "secret")
    // 4.2: parse account and shared variants, resolving the bubbles independently from wallpaper overrides.
    run {
        fun image(n: Int) = n.toString().repeat(32) + ".svg"
        fun palette(id: String, n: Int) = JSONObject().put("id", id).put("file", image(n)).put("accent", "#abcdef")
            .put("outgoing", JSONArray(listOf("#112233", "bad", "#445566"))).put("animated", true)
            .put("pattern", "7003").put("incoming", "#182533").put("intensity", -25)
        val global = JSONObject().put("light", palette("day", 1)).put("dark", palette("night", 2))
        val shared = JSONObject().put("id", "emoji").put("light", palette("emoji", 3))
        val themeLook = org.tgas.nativeui.TGWallpaperLook.from(JSONObject()
            .put("chat_themes", JSONObject().put("all", global).put("201", shared))
            .put("chat_wallpapers", JSONObject().put("all", JSONObject().put("file", image(4)))))
        fun layer(look: org.tgas.nativeui.TGWallpaperLook, dark: Boolean) =
            (walls.backdrop(201L, org.tgas.nativeui.TGWallpaperState(look), dark)
                as org.tgas.nativeui.TGChatBackdrop.Wallpaper).file.first().toString()
        val direct = themeLook.copy(choices = mapOf("201" to org.tgas.nativeui.TGWallpaperChoice(file = image(5))))
        val justThemes = themeLook.copy(choices = emptyMap())
        val fallback = themeLook.copy(choices = mapOf("fallback" to org.tgas.nativeui.TGWallpaperChoice(file = image(6))),
            themes = mapOf("all" to themeLook.themes.getValue("all").copy(dark = null)))
        val own = org.tgas.nativeui.TGChatTheme.from(JSONObject().put("id", "night").put("name", "Polar")
            .put("creator", true).put("link", "https://t.me/addtheme/Polar_1").put("dark", palette("night", 2)))!!
        val draft = org.tgas.nativeui.TGThemeDraft.start(own, dark = false, edit = true)
        val copy = org.tgas.nativeui.TGThemeDraft.start(own.copy(creator = false), dark = true, edit = true)
        val invalid = org.tgas.nativeui.TGChatTheme.from(JSONObject().put("id", "unsafe").put("link", "http://example.test")
            .put("light", palette("unsafe", 1).put("file", "../image.svg").put("accent", "red")))!!
        report.put("themes42", JSONObject()
            .put("wallpapers", layer(direct, false) + layer(themeLook, false) + layer(themeLook, true) + layer(justThemes, true))
            .put("fallback", layer(fallback, false) + layer(fallback, true))
            .put("offered", JSONArray(listOf(ana, secret, saved, org.tgas.nativeui.tgAllChats("All")).map {
                org.tgas.nativeui.TGWallpaperAction.THEMES in walls.actions(it) }))
            .put("palettes", JSONArray(listOf(direct.palette(201L, false)?.id, themeLook.palette(201L, true)?.id, themeLook.palette(202L, false)?.id)))
            .put("edit", "${draft.id}|${draft.name}|${draft.incoming}|${draft.intensity}|${draft.settings().optBoolean("animated")}")
            .put("gradient", draft.settings().getJSONArray("outgoing"))
            .put("pattern", draft.matchingPattern(listOf(org.tgas.nativeui.TGGalleryWallpaper("7003-d2", "night", pattern = true)))?.id)
            .put("ownLink", own.link).put("newId", copy.id)
            .put("filtered", invalid.link.isEmpty() && invalid.light?.file == null && invalid.light?.accent == null))
    }
    // What the core keeps, read as it comes: a chat's choice (a number as the catalogue's id, a colour that is
    // not one) and a file name that is not the core's.
    val choice = org.tgas.nativeui.TGWallpaperChoice.from(JSONObject()
        .put("file", "0123456789abcdef0123456789abcdef.svg").put("motion", true).put("sync", "devices").put("source", "gallery")
        .put("catalog_id", 7003).put("options", JSONObject().put("colors", JSONArray(listOf("#112233", "red", "#AABBCC"))).put("rotation", 90)))!!
    val stray = org.tgas.nativeui.TGWallpaperChoice.from(JSONObject().put("file", "../../etc/hosts.svg").put("interface", true))!!
    val record = org.tgas.nativeui.TGGalleryWallpaper.list(JSONArray().put(JSONObject().put("id", "7003").put("name", "garabatos")
        .put("colors", JSONArray(listOf("#d6e2d1", "#9cc3a0"))).put("has_file", true).put("pattern", true).put("intensity", 45)
        .put("rotation", 50)).put(JSONObject().put("name", "sin id"))).single()
    val editor = org.tgas.nativeui.TGWallpaperEditor.start(ana, "gallery", record = record, current = choice)
    val fill = org.tgas.nativeui.TGWallpaperEditor.start(saved, "fill", current = choice)
    val image = org.tgas.nativeui.TGWallpaperEditor.start(group, "image", key = "k")
    report.put("wallpaper_model", JSONObject()
        .put("choice", "${choice.file}|${choice.sync}|${choice.source}|${choice.catalogId}|${choice.options.colors}|${choice.options.rotation}")
        .put("stray", "${stray.file}|${stray.usesInterface}")
        .put("editor", "${editor.colors}|${editor.rotation}|${editor.intensity}|${editor.motion}|${editor.sync}")
        .put("kinds", JSONArray(listOf(editor, fill, image).map { "${it.editableColors}|${it.pattern}|${it.blurs}" }))
        .put("options", JSONArray(listOf(editor, fill, image).map { keys(it.options()) }))
        .put("sync", JSONArray(listOf(ana, group, saved, secret).map {
            JSONArray(org.tgas.nativeui.TGWallpaperEditor.start(it, "fill").syncChoices) }))
        .put("fill_sync", fill.sync)
        .put("settings", JSONArray(listOf(editor.copy(sync = ""), editor.copy(preview = "x", busy = true, problem = "p"),
            editor.copy(blur = true), editor.copy(intensity = -80)).map { it.settings == editor.settings })))
    // SVG transforms as Telegram's patterns use them, and a pattern read (a DOCTYPE, or no SVG, is not one).
    report.put("transforms", JSONArray(listOf(null, "translate(10 20) scale(2)", "rotate(90 60 60)", "skewX(45)",
        "matrix(1 0 0 1 5)", "translate(5) wobble(1)").map { matrix(org.tgas.nativeui.TGPattern.transform(it)) }))
    val svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 100 200\"><defs><linearGradient id=\"g\" " +
        "gradientTransform=\"rotate(45 .5 .5)\"><stop stop-color=\"#112233\"/><stop stop-color=\"#445566\"/></linearGradient></defs>" +
        "<rect width=\"100\" height=\"200\" fill=\"url(#g)\"/><g fill=\"white\" opacity=\"0.3\"><path d=\"M0 0 L10 10 Z\" " +
        "transform=\"translate(5 5)\" fill-rule=\"evenodd\"/><g transform=\"scale(2)\"><path d=\"M1 1 h2\" fill=\"none\" stroke=\"black\" " +
        "stroke-width=\"3\" stroke-linecap=\"round\"/></g></g></svg>"
    val parsed = org.tgas.nativeui.TGPattern.parse(svg.toByteArray())!!
    report.put("pattern", JSONObject().put("box", JSONArray(parsed.viewBox.map { it.toDouble() })).put("colors", hex(parsed.colors))
        .put("rotation", parsed.rotation.toDouble()).put("white", parsed.white).put("opacity", Math.round(parsed.opacity * 100))
        .put("shapes", JSONArray(parsed.shapes.map { "${it.fill}|${it.stroke}|${it.strokeWidth}|${it.cap}|${it.evenOdd}" }))
        .put("matrices", JSONArray(parsed.shapes.map { matrix(it.matrix) }))
        .put("doctype", org.tgas.nativeui.TGPattern.parse(("<!DOCTYPE svg [<!ENTITY x \"y\">]>" + svg).toByteArray()) == null)
        .put("html", org.tgas.nativeui.TGPattern.parse("<html><g/></html>".toByteArray()) == null))

    // «Fondo del chat» of Ana's chat against the core: the menu, «Fondos de Telegram», the pattern's editor and
    // its previews («Aplicar a» draws nothing new), applied to the account's devices.
    val before = JSONObject().put("backdrop", backdrop(201L)).put("actions", actions(ana)).put("follow", walls.state.value.look.follow)
    ask("background")
    look { it.look.background.isNotEmpty() }
    val withPicture = actions(ana)
    walls.open(ana)
    val menu = walls.state.value.menu?.id
    walls.choose(ana, org.tgas.nativeui.TGWallpaperAction.GALLERY)
    val gallery = walls.state.value.gallery!!
    walls.pick(ana, gallery.second.first { it.pattern })
    val drawn = look { it.editor?.preview != null }.editor!!
    walls.change { it.copy(intensity = -80) }
    val redrawn = look { it.editor?.preview.let { file -> file != null && file != drawn.preview } }.editor!!
    walls.change { it.copy(sync = "devices") }
    delay(1500)  // more than a preview takes: none was asked, and the last one stays
    val kept = walls.state.value.editor!!
    val applied = walls.applyEditor()
    val mine = walls.state.value.look.choices["201"]!!
    val local = backdrop(201L)
    val localFile = file(201L)!!
    val bytes = java.net.URL(store.client.resource("/chat-wallpaper", mapOf("account" to store.state.value.account!!,
        "name" to localFile, "preview" to "0"))).readBytes()
    val real = org.tgas.nativeui.TGPattern.parse(bytes)
    walls.refresh(201L)
    val remote = walls.state.value.remote.containsKey("201")
    val remoteFile = file(201L)
    val after = actions(ana)
    report.put("wallpapers", JSONObject().put("before", before).put("with_picture", withPicture).put("menu", menu)
        .put("gallery", JSONArray(gallery.second.map { it.name })).put("source", drawn.source).put("pattern", drawn.pattern)
        .put("first", drawn.preview != null).put("redrawn", redrawn.intensity).put("kept", kept.preview == redrawn.preview && kept.sync == "devices")
        .put("applied", applied).put("closed", walls.state.value.editor == null)
        .put("mine", "${mine.source}|${mine.sync}|${mine.catalogId}|${mine.options.intensity}").put("local", local)
        .put("real", real?.let { JSONObject().put("colors", hex(it.colors)).put("white", it.white).put("opacity", Math.round(it.opacity * 100))
            .put("box", JSONArray(it.viewBox.map { value -> value.toDouble() })).put("shapes", it.shapes.size) } ?: JSONObject.NULL)
        .put("remote", remote).put("telegram", remoteFile != null && remoteFile != localFile).put("after", after))
    // «Vista previa y edición» again: the chat's options; closed without applying.
    walls.choose(ana, org.tgas.nativeui.TGWallpaperAction.EDIT)
    val again = walls.state.value.editor!!
    walls.closeEditor()
    // «Restaurar predeterminado» of a background also in Telegram asks where; only here.
    walls.open(ana)
    walls.choose(ana, org.tgas.nativeui.TGWallpaperAction.RESTORE)
    val asked = walls.state.value.restoring?.id
    walls.apply(ana, "reset", "")
    val reset = walls.state.value.look.choices["201"] == null
    val restored = backdrop(201L)
    // «Usar los fondos de chat de Telegram cuando estén disponibles» (Settings): Telegram's copy shows.
    ask("follow")
    look { it.look.follow }
    walls.refresh(201L)
    val followed = backdrop(201L)
    val followedFile = file(201L)
    ask("follow")
    look { !it.look.follow }
    // «Usar el fondo de la interfaz», then restored.
    walls.choose(ana, org.tgas.nativeui.TGWallpaperAction.INTERFACE)
    val usesInterface = walls.state.value.look.choices["201"]?.usesInterface
    val interfaceShown = backdrop(201L)
    walls.apply(ana, "reset", "")
    // «Color / degradado»: its editor and preview, closed.
    walls.choose(ana, org.tgas.nativeui.TGWallpaperAction.FILL)
    val filled = look { it.editor?.preview != null }.editor!!
    walls.change { it.copy(colors = it.colors + "#79a9ba", rotation = 45) }
    val refilled = look { it.editor?.preview.let { file -> file != null && file != filled.preview } }.editor!!
    walls.closeEditor()
    ask("background")
    look { it.look.background.isEmpty() }
    report.put("wallpapers_more", JSONObject()
        .put("again", "${again.source}|${again.record?.id}|${again.intensity}|${again.sync}|${again.preview == null}")
        .put("restore_asks", asked).put("reset", reset).put("restored", restored)
        .put("followed", followed).put("followed_telegram", followedFile != null && followedFile != localFile)
        .put("interface", "$usesInterface|$interfaceShown").put("fill", "${filled.colors}|${filled.blurs}|${filled.editableColors}")
        .put("refilled", "${refilled.colors}|${refilled.rotation}").put("closed", walls.state.value.editor == null)
        .put("end", "${backdrop(201L)}|${walls.state.value.look.choices.isEmpty()}"))

    // «Traducción automática (Premium)» in Ana's chat: offered in the chat's menu, the messages in English
    // under «Traducción · Ver original», one shown as it was, and back.
    fun tools(chat: org.tgas.nativeui.TGChat) = JSONArray(store.chatTools(chat, inChat = true) {}.map { it.title(modern = false) })
    store.conversation.open(201L)
    talk { it.peer == 201L && !it.loading && it.messages.isNotEmpty() }
    val offered = store.conversation.offersTranslation
    val toolsBefore = tools(ana)
    val idle = store.conversation.state.value
    store.conversation.toggleTranslation(idle)
    check(store.conversation.state.value.tool == TGMessageTool.ChatLanguages)
    store.conversation.showTool(null)
    val pref = TGSettings(store)
    val fixedEn = JSONObject().put("translation_mode", "fixed").put("translation_language", "en")
    check(pref.saveLook(JSONObject().put("presentation_changes", fixedEn)))
    check(store.conversation.state.value.translate == null)
    store.conversation.toggleTranslation(idle)
    val on = talk { it.translate == "en" && it.translated.isNotEmpty() }
    val wanted = on.messages.filter { !it.service && it.body.isNotBlank() }.takeLast(60)
    val message = wanted.last()
    val text = on.translation(message)?.text
    val toolsOn = tools(ana)
    val elsewhere = tools(bruno)
    store.conversation.toggleOriginal(message.id)
    val original = message.id in store.conversation.state.value.originals
    store.conversation.toggleOriginal(message.id)
    val translatedAgain = message.id !in store.conversation.state.value.originals
    store.conversation.toggleTranslation(on)
    check(pref.saveLook(JSONObject().put("presentation_changes", JSONObject().put("translation_mode", "ask"))))
    val off = talk { it.translate == null }
    report.put("translation", JSONObject().put("offered", offered).put("before", toolsBefore).put("on", toolsOn)
        .put("elsewhere", elsewhere).put("all", wanted.all { on.translation(it) != null })
        .put("text", text == "[EN] " + message.body).put("original", original).put("again", translatedAgain)
        .put("off", "${off.translated.size}|${off.translation(message) == null}|${tools(ana).getString(tools(ana).length() - 1)}"))
}

suspend fun gestureSettings(model: TGSettings) {
    fun sheet() = model.state.value.sheet
    // Accessibility edits only the chosen gesture and preserves unrelated appearance preferences.
    fun gestureRows() = model.sections(TGSettingsTab.ACCESSIBILITY).flatMap { it.rows }
    fun gesture(name: String) = gestureRows().first { it.key == "gesture:$name" } as TGSettingRow.Choice
    check(gestureRows().none { it.key.contains("edge_width") })
    check(gesture("long_press_ms").options.any { it.value == "system" })
    check(gesture("drag_threshold").options.none { it.value == "system" })
    val gestures = mapOf("double_tap_ms" to 700, "long_press_ms" to 1500, "drag_threshold" to 48, "swipe_threshold" to 180)
    for ((name, upper) in gestures) {
        val choice = gesture(name)
        check(choice.value == "app")
        model.choose(choice, choice.options.first { it.value == "custom" })
        val prompt = sheet() as TGSettingsSheet.Prompt
        check(prompt.max == upper && prompt.min > 0)
        model.dismiss()
        check(gesture(name).value == "app")
        check(model.submit(prompt, (upper + 1).toString()))
        val slider = gestureRows().first { it.key == "p:$name" } as TGSettingRow.Number
        check(slider.value == upper && gesture(name).value == "custom")
        check(model.number(slider, prompt.min))
    }
    val hold = gesture("long_press_ms")
    model.choose(hold, hold.options.first { it.value == "system" })
    check(gesture("long_press_ms").value == "system")
    model.act("a:reset_gestures")
    check(gestures.keys.all { gesture(it).value == "app" })
}

suspend fun accessibilityAndTranslation(model: TGSettings, store: TGStore) {
    fun sheet() = model.state.value.sheet
    fun row(tab: TGSettingsTab, key: String) = model.sections(tab).flatMap { it.rows }.first { it.key == key }
    val automatic = TGTranslationTarget(mapOf("translation_mode" to "auto"))
    check(automatic.resolve("oc_FR") == "ca" && automatic.resolve("an-ES") == "es")
    check(automatic.resolve("sq") == "sq" && automatic.resolve("ZH-Hant") == "zh")
    check(TGTranslationTarget(mapOf("translation_mode" to "fixed", "translation_language" to "de")).resolve("en") == null)
    fun destination() = row(TGSettingsTab.CHATS, "p:translation_mode") as TGSettingRow.Choice
    suspend fun pick(value: String) = model.choose(destination(), destination().options.first { it.value == value })
    check(destination().value == "ask" && store.conversation.translationTarget == null)
    pick("auto")
    check(store.conversation.translationTarget == store.conversation.interfaceLanguage)
    pick("fixed")
    val targets = (sheet() as TGSettingsSheet.Choose).row
    check(targets.key == "p:translation_language")
    check(targets.options.map { it.value }.distinct().size == targets.options.size)
    check(targets.options.none { it.value in setOf("de", "oc", "an") })
    model.dismiss()
    check(destination().value == "auto")
    model.choose(targets, targets.options.first { it.value == "sq" })
    check(destination().value == "fixed" && store.conversation.translationTarget == "sq")
    check(row(TGSettingsTab.CHATS, "p:translation_language").shown.contains("Shqip"))
    gestureSettings(model)
    check(store.conversation.translationTarget == "sq")
    pick("ask")
    check(store.conversation.translationTarget == null)
}

/** Phase 3n: «Ajustes» (TGSettings) and Telegram's notification settings (TGNotifications). */
private suspend fun checkSwipeAndAlignment(model: TGSettings) {
    fun row(tab: TGSettingsTab, key: String) = model.sections(tab).flatMap { it.rows }.first { it.key == key }
    fun swipeMode() = row(TGSettingsTab.CHATS, "p:chat_swipe_mode") as TGSettingRow.Choice
    check(swipeMode().value == "actions" && model.matches(swipeMode().label).any { swipeMode() in it.section.rows })
    val priorLeft = row(TGSettingsTab.CHATS, "l:swipe_left")
    val priorRight = row(TGSettingsTab.CHATS, "l:swipe_right")
    for (mode in listOf("folders", "mixed", "telegram_android", "actions")) {
        model.choose(swipeMode(), swipeMode().options.first { it.value == mode })
        check(swipeMode().value == mode)
        check(row(TGSettingsTab.CHATS, "l:swipe_left") == priorLeft && row(TGSettingsTab.CHATS, "l:swipe_right") == priorRight)
    }
    fun alignment(key: String) = row(TGSettingsTab.APPEARANCE, "p:$key") as TGSettingRow.Choice
    check(alignment("story_alignment").value == "center")
    for (key in listOf("story_alignment", "align_list_name", "align_list_preview", "align_message", "align_composer",
            "align_chat_header", "align_news", "align_menu", "align_sheet")) {
        val pick = alignment(key)
        check(model.matches(pick.label).any { pick in it.section.rows })
        if (key != "story_alignment") check(pick.value == "auto")
        model.choose(pick, pick.options.last())
        check(alignment(key).value == "right")
        model.choose(alignment(key), pick.options.first { it.value == pick.value })
        check(alignment(key).value == pick.value)
    }
}

suspend fun checkColorEditor(model: TGSettings) {
    fun colour(key: String) = model.sections(TGSettingsTab.APPEARANCE).flatMap { it.rows }
        .first { it.key == key } as TGSettingRow.Colour
    // Native colour editors write all stops in one appearance call. Legacy endpoints remain editable.
    val ramp = listOf("#112233", "#334455", "#778899", "#fedcba")
    val endpoint = colour("s:accent_end_color")
    check(endpoint.end && endpoint.paletteKey == "s:accent_color")
    check(!model.colours(endpoint, ramp + "#ddeeff"))
    check(!model.colours(endpoint, listOf("#ffffff", "red")))
    check(!model.colorMotion().global)
    check(model.colours(endpoint, ramp, true))
    check(model.colorMotion().on("s:accent_color") && !model.colorMotion().on("p:title_color"))
    check(model.colours(colour("p:title_color"), ramp, true))
    check(model.colorMotion().csv == "p:title_color,s:accent_color")
    check(model.set("p:animate_color_stops", true))
    check(model.colorMotion().global && model.colorMotion().csv.isBlank())
    check(model.colours(endpoint, ramp, false))
    check(!model.colorMotion().on("s:accent_color") && model.colorMotion().on("p:title_color"))
    check(model.set("p:animate_color_stops", false))
    check(!model.colorMotion().global && model.colorMotion().csv.isBlank())
    check(model.colours(endpoint, ramp, true))
    check(model.colourStops(colour("s:accent_color")) == ramp)
    check(colour("s:accent_color").value.lowercase() == ramp.first())
    check(colour("s:accent_end_color").value.lowercase() == ramp.last())
    check(model.colour(colour("s:accent_end_color"), "#445566"))
    check(model.colourStops(endpoint) == ramp.dropLast(1) + "#445566")
    check(model.colours(endpoint, listOf("#223344")))
    check(!model.colorMotion().on("s:accent_color"))
    check(colour("s:accent_end_color").value.isEmpty() && model.colourStops(endpoint) == listOf("#223344"))
    check(model.colours(endpoint, emptyList()))
    check(colour("s:accent_color").value.isEmpty() && model.colourStops(endpoint).isEmpty())
    check(model.colours(colour("p:title_color"), ramp))
    check(model.colourStops(colour("p:title_color")) == ramp)
    check(model.colours(colour("p:title_color"), emptyList()))
    check(model.colourStops(colour("p:title_color")).isEmpty())
    fun shape() = model.sections(TGSettingsTab.APPEARANCE).flatMap { it.rows }
        .first { it.key == "p:tab_badge_shape" } as TGSettingRow.Choice
    check(shape().value == "auto")
    check(shape().options.map { it.value } == listOf("auto", "capsule", "rounded", "square", "number"))
    val counter = colour("p:tab_badge_color")
    val ink = colour("p:tab_badge_text_color")
    val nearby = colour("p:badge_color").value to colour("p:tab_color").value
    check(model.colours(counter, ramp, true) && model.colours(ink, ramp.reversed(), false))
    for (option in shape().options.reversed()) {
        model.choose(shape(), option)
        check(shape().value == option.value)
        check(model.colourStops(counter) == ramp && model.colourStops(ink) == ramp.reversed())
        check(model.colorMotion().on(counter.key) && !model.colorMotion().on(ink.key))
    }
    check(nearby == (colour("p:badge_color").value to colour("p:tab_color").value))
    check(model.colours(counter, emptyList()) && model.colourStops(ink) == ramp.reversed())
    check(model.colours(ink, emptyList()) && !model.colorMotion().on(counter.key))
}

// Calls reuse the same row and details after the seconds preference changes.
fun callTimestampChecks(history: org.tgas.nativeui.TGCallHistory, enabled: Boolean) {
    val now = java.util.Calendar.getInstance().apply {
        set(java.util.Calendar.HOUR_OF_DAY, 12)
        set(java.util.Calendar.MINUTE, 10)
        set(java.util.Calendar.SECOND, 0)
    }.timeInMillis / 1000
    val record = org.tgas.nativeui.TGCallRecord(99, 22, date = now.toDouble(), duration = 83)
    val later = record.copy(date = record.date + 42)
    fun short(t: Long) = org.tgas.nativeui.TGChatTime.short(t, enabled)
    check((short(now) != short(now + 42)) == enabled)
    check((history.date(record) != history.date(later)) == enabled)
    check(history.date(later) == history.date(later, enabled))
    check(history.detail(record).endsWith(org.tgas.nativeui.tgClockTime(83)))
    check(history.date(record.copy(date = 0.0)).isEmpty())
    check(short(now - 9 * 86400) == org.tgas.nativeui.TGChatTime.short(now - 9 * 86400))
}

suspend fun settingsScreen(store: TGStore, report: JSONObject) {
    val model = TGSettings(store)
    val ios = TGSettings(store, "iOS")
    model.load(TGSettingsTab.NOTIFICATIONS)
    ios.load()
    val toast = { store.state.value.toast }
    fun keys(m: TGSettings, tab: TGSettingsTab) = JSONArray(m.sections(tab).flatMap { it.rows }.map { it.key })
    fun row(tab: TGSettingsTab, key: String) = model.sections(tab).flatMap { it.rows }.first { it.key == key }
    fun number(key: String) = row(TGSettingsTab.APPEARANCE, key) as TGSettingRow.Number
    fun colour(key: String) = row(TGSettingsTab.APPEARANCE, key) as TGSettingRow.Colour
    fun sheet() = model.state.value.sheet
    val loaded = model.state.value
    // Changing language must refresh the still-open selector, including on the way back.
    val previousLanguage = loaded.values.optString("language", "en")
    check(model.save(JSONObject().put("language", "es")))
    val spanish = model.state.value.languages
    check(spanish.first { it.value == "sq" }.label == "Albanés · Shqip")
    check(spanish.none { it.value == "de" })
    check(model.save(JSONObject().put("language", "en")))
    val english = model.state.value.languages
    check(english.first { it.value == "sq" }.label == "Albanian · Shqip")
    check(english.map { it.value } != spanish.map { it.value })
    check(model.save(JSONObject().put("language", previousLanguage)))
    check(model.state.value.languages == loaded.languages)
    accessibilityAndTranslation(model, store)
    // 4.2: changing the preference changes the same message's menu at once. Two timestamps in one minute.
    val edit = TGMessage(id = 1, editedAt = 1_704_067_200L)
    fun sameMinute() = store.conversation.editedLine(edit) == store.conversation.editedLine(edit.copy(editedAt = 1_704_067_242L))
    check(!store.state.value.showSeconds && sameMinute() && store.conversation.editedLine(edit) != null)
    val callHistory = org.tgas.nativeui.TGCallHistory(store)
    callTimestampChecks(callHistory, false)
    for (enabled in listOf(true, false)) {
        model.tap(row(TGSettingsTab.CHATS, "s:show_seconds"))
        withTimeout(10_000) { store.state.first { it.showSeconds == enabled } }
        check(sameMinute() == !enabled)
        callTimestampChecks(callHistory, enabled)
    }
    val retention = row(TGSettingsTab.NOTIFICATIONS, "s:history_retention_days") as TGSettingRow.Choice
    report.put("settings", JSONObject()
        .put("loaded", "${loaded.loaded}|${loaded.tab.key}|${loaded.languages.size > 5}|${loaded.cache.isNotEmpty()}")
        .put("tabs", JSONArray(TGSettingsTab.entries.map { it.key }))
        .put("notifications", keys(model, TGSettingsTab.NOTIFICATIONS))
        .put("data", keys(model, TGSettingsTab.DATA))
        .put("ios_data", keys(ios, TGSettingsTab.DATA))
        .put("version", (row(TGSettingsTab.DATA, "a:version") as TGSettingRow.Info).value == store.state.value.version + " · Android")
        .put("found", JSONArray(model.matches(retention.label).map { m -> m.tab.key + ":" + m.section.rows.joinToString(",") { it.key } }))
        .put("look_found", JSONArray(model.matches(store.t("Brightness")).map { it.tab.key }.distinct())))
    // A switch, a list, a number, a colour, a text and the composition: each saved, then put back
    val sound = row(TGSettingsTab.NOTIFICATIONS, "s:notify_sound") as TGSettingRow.Toggle
    model.tap(sound)
    val silent = (row(TGSettingsTab.NOTIFICATIONS, "s:notify_sound") as TGSettingRow.Toggle).on
    model.tap(row(TGSettingsTab.NOTIFICATIONS, "s:notify_sound"))
    model.choose(retention, retention.options.first { it.value == "30" })
    val kept = (row(TGSettingsTab.NOTIFICATIONS, "s:history_retention_days") as TGSettingRow.Choice).value
    model.choose(row(TGSettingsTab.NOTIFICATIONS, "s:history_retention_days") as TGSettingRow.Choice, retention.options.first { it.value == retention.value })
    val size = number("s:font_size")
    model.step(size, 1)
    val bigger = number("s:font_size").value
    model.number(number("s:font_size"), 99)
    val largest = number("s:font_size").value
    model.number(number("s:font_size"), size.value)
    val text = colour("s:text_color")
    val wrong = model.colour(text, "#12345")
    model.colour(text, "#ABCDEF")
    val chosen = colour("s:text_color").value
    model.colour(colour("s:text_color"), text.value)
    checkColorEditor(model)
    model.tap(row(TGSettingsTab.APPEARANCE, "s:app_display_name"))
    val prompt = sheet() as TGSettingsSheet.Prompt
    model.submit(prompt, "  Mi Tele  ")
    val named = model.state.value.values.optString("app_display_name")
    model.dismiss()
    model.act("a:reset_name")
    model.set("p:preview_lines", 2)
    val lines = number("p:preview_lines").value
    model.step(number("p:message_font_size"), 1)  // zero (the usual size) jumps to its least
    val least = number("p:message_font_size").value
    checkSwipeAndAlignment(model)
    val profileKey = "p:story_open_profile"
    fun storyProfile() = (row(TGSettingsTab.APPEARANCE, profileKey) as TGSettingRow.Toggle).on
    check(!storyProfile())
    for (q in listOf("perfil historias", "story author", "ficha contacto")) {
        check(model.matches(q).any { match -> match.section.rows.any { it.key == profileKey } })
    }
    model.tap(row(TGSettingsTab.APPEARANCE, profileKey))
    check(storyProfile())
    fun tails() = row(TGSettingsTab.APPEARANCE, "p:bubble_tails") as TGSettingRow.Toggle
    check(!tails().on && model.matches(store.t("Bubble tails")).any { tails() in it.section.rows })
    model.tap(tails())
    check(tails().on && storyProfile())
    fun split() = row(TGSettingsTab.APPEARANCE, "p:split_sections") as TGSettingRow.Choice
    check(split().value.isEmpty() && model.matches(store.t("Double view by section")).any { split() in it.section.rows })
    model.choose(split(), split().options.last())
    check(split().value == "chats")
    model.tap(row(TGSettingsTab.APPEARANCE, "split:settings"))
    check(split().value == "chats,settings")
    model.tap(row(TGSettingsTab.APPEARANCE, "split:contacts"))
    check(split().value == "chats,contacts,settings")
    check(!model.set("split:chats", false))
    val missedKey = "p:missed_call_color"
    check(colour(missedKey).value.isBlank())
    check(model.colour(colour(missedKey), "#ff8745"))
    check(colour(missedKey).value.lowercase() == "#ff8745")
    check(model.colour(colour(missedKey), ""))
    model.choose(split(), split().options.first())
    check(split().value.isEmpty())
    // Each manual ink travels from its own setting to the native presentation, then back to automatic.
    val inks = mapOf("incoming_text_color" to "#00ffee", "outgoing_text_color" to "#ffffff",
        "incoming_metadata_color" to "#fabc10", "outgoing_metadata_color" to "#00ff88")
    fun ink(key: String): String = when (val look = store.state.value.look["presentation"]) {
        is JSONObject -> look.getString(key)
        is Map<*, *> -> look[key] as String
        else -> error("Missing native presentation")
    }.lowercase()
    for ((key, value) in inks) check(model.colour(colour("p:$key"), value))
    for ((key, value) in inks) check(ink(key) == value)
    check(model.colour(colour("p:outgoing_metadata_color"), ""))
    check(ink("outgoing_metadata_color").isEmpty() && ink("outgoing_text_color") == "#ffffff")
    model.act("a:reset_presentation")
    check(inks.keys.all { ink(it).isEmpty() && colour("p:$it").value.isEmpty() })
    check(!storyProfile() && !tails().on)
    report.put("setting_edits", JSONObject()
        .put("sound", "${sound.on}|$silent|${(row(TGSettingsTab.NOTIFICATIONS, "s:notify_sound") as TGSettingRow.Toggle).on}")
        .put("kept", "$kept|${(row(TGSettingsTab.NOTIFICATIONS, "s:history_retention_days") as TGSettingRow.Choice).value}")
        .put("font", "${size.value}|$bigger|$largest|${number("s:font_size").value}")
        .put("colour", "$wrong|$chosen|${colour("s:text_color").value}")
        .put("name", "${prompt.limit}|$named|${model.state.value.values.optString("app_display_name")}")
        .put("composition", "$lines|$least|${number("p:preview_lines").value}|${number("p:message_font_size").value}"))
    // The questions before resetting and wiping, the default reaction and «Comprobar notificaciones»
    model.act("a:reset:all")
    val reset = sheet() as? TGSettingsSheet.Confirm
    model.dismiss()
    model.act("a:delete_all")
    val wipe = sheet() as? TGSettingsSheet.Confirm
    model.dismiss()
    model.act("a:default_reaction")
    val reactions = sheet() as TGSettingsSheet.Reaction
    model.react("🔥")
    val reacted = "${model.state.value.values.optString("quick_reaction")}|${toast() == store.t("Saved.")}|${sheet() == null}"
    model.react(reactions.current)
    model.act("a:check_notifications")
    val status = (sheet() as TGSettingsSheet.Status).lines!!
    model.set("s:notifications", false)
    model.checkNotifications()
    val off = (sheet() as TGSettingsSheet.Status).lines!!
    model.set("s:notifications", true)
    model.dismiss()
    report.put("setting_questions", JSONObject()
        .put("reset", "${reset?.danger}|${reset?.text?.isNotEmpty()}")
        .put("wipe", "${wipe?.danger}|${wipe?.text == store.t("¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo.")}")
        .put("reaction", "${reactions.standard.size}|$reacted|${model.state.value.values.optString("quick_reaction") == reactions.current}")
        .put("check", "${status.size > 1}|${status.count { it.kind == "error" }}|${off.first().text == store.t("Las notificaciones están desactivadas en esta app.")}"))
    // Both histories: the notifications cleared; the downloads' choices, one chosen and deleted, the rest by period
    model.act("a:notification_history")
    val notes = sheet() as TGSettingsSheet.History
    model.askClear("notifications")
    (sheet() as TGSettingsSheet.Confirm).action()
    val cleared = (sheet() as TGSettingsSheet.History).rows.size
    model.act("a:download_history")
    val files = sheet() as TGSettingsSheet.History
    val choices = files.rows.map { file -> model.downloadChoices(file).joinToString(",") { it.first } }
    // 4.1: Ana's photo (saved to Photos) comes first; then the PDF (missing), the archive (in Files), the failure.
    val located = model.locate(files.rows[2])
    val missing = model.locate(files.rows[1])
    val missingTold = toast() == store.t("La copia guardada ya no está disponible.")
    val message = model.download(files.rows[1], "message")?.id
    model.act("a:download_history")
    model.selecting(true)
    listOf(31L, 30L, 30L).forEach { model.choose(it) }
    val picked = (sheet() as TGSettingsSheet.History).chosen
    model.delete("downloads", picked)
    val left = (sheet() as TGSettingsSheet.History).rows.map { it.id }
    val badRange = model.askDeletePeriod("downloads", "range", "2026-12-01", "diciembre")
    val badTold = sheet() is TGSettingsSheet.History  // no question: the sheet says «Invalid date»
    val range = model.askDeletePeriod("downloads", "range", "2000-01-01", "2000-01-02")
    (sheet() as TGSettingsSheet.Confirm).action()
    val ranged = (sheet() as TGSettingsSheet.History).rows.size
    model.askDeletePeriod("downloads", "all")
    (sheet() as TGSettingsSheet.Confirm).action()
    val emptied = (sheet() as? TGSettingsSheet.History)?.rows?.size
    model.dismiss()
    report.put("histories", JSONObject()
        .put("notifications", "${notes.rows.size}|${notes.rows.any { (it.title + it.line).contains(store.t("Shown in app")) }}|$cleared")
        .put("downloads", JSONArray(files.rows.map { it.title }))
        .put("choices", JSONArray(choices))
        .put("locate", "$located|$missing|$missingTold|$message")
        .put("picked", JSONArray(picked.toList()))
        .put("left", JSONArray(left))
        .put("period", "$badRange|$badTold|$range|$ranged|$emptied"))
    // Telegram's: groups muted for an hour, a date in the past refused, a chat with its own sound, the
    // exceptions, the reactions and, last, everything reset
    val notify = store.notifications
    suspend fun form() = notify.state.value.sheet as TGNotifySheet.Form
    notify.telegram()
    val menu = notify.state.value.sheet == TGNotifySheet.Menu
    notify.kind("groups", store.t("Groups"))
    val groups = form()
    val mutes = notify.muteChoices(groups.current, now = 1000).map { it.value }
    val sounds = notify.soundChoices(groups.current.sound, groups.ringtones).map { it.value }
    val muted = notify.save(groups, mapOf("silent" to true, "show_previews" to true), "", "", "3600", now = 1_000_000)
    val past = notify.save(groups, emptyMap(), "", "", "date", date = 10, now = 1_000_000)
    val pastTold = toast() == store.t("Invalid date")
    notify.kind("groups", store.t("Groups"))
    val after = form().current
    notify.kind("channels", store.t("Channels"))
    val forever = notify.muteChoices(form().current).first().label == store.t("Forever")
    notify.chat(201L, "Ana García")
    val ana = form()
    val own = notify.save(ana, mapOf("show_previews" to false), "ringtone:5001", "", "forever")
    val listed = withTimeout(10_000) { store.chats.state.first { it.chat(201L)?.muted == true } }.chat(201L)!!.muted
    notify.chat(201L, "Ana García")
    val anaAfter = form()
    val anaSound = notify.soundChoices(anaAfter.current.sound, anaAfter.ringtones).first().label
    notify.exceptions()
    val exceptions = (notify.state.value.sheet as TGNotifySheet.Exceptions).chats.map { it.id }
    notify.chat(201L, "Ana García")
    notify.save(form(), emptyMap(), "", "", "0")
    val unmuted = withTimeout(10_000) { store.chats.state.first { it.chat(201L)?.muted == false } }.chat(201L)!!.muted
    notify.reactions()
    val reactionForm = notify.state.value.sheet as TGNotifySheet.Reactions
    val savedReactions = notify.saveReactions(reactionForm, mapOf("messages" to "contacts", "stories" to "contacts"), false, "none",
        !reactionForm.contacts)
    notify.askReset()
    (notify.state.value.sheet as TGNotifySheet.Confirm).action()
    val resetTold = toast() == store.t("Saved.")
    notify.dismiss()
    report.put("telegram_notifications", JSONObject()
        .put("menu", menu).put("mutes", JSONArray(mutes)).put("sounds", JSONArray(sounds))
        .put("groups", "$muted|$past|$pastTold|${after.silent}|${after.muteUntil}|$forever")
        .put("chat", "${ana.target}|$own|$listed|${anaAfter.current.showPreviews}|${anaAfter.current.muteUntil}|$anaSound|$unmuted")
        .put("exceptions", JSONArray(exceptions))
        .put("reactions", "${reactionForm.current.messages}|${reactionForm.contacts}|$savedReactions|$resetTold"))
}

suspend fun verifyMenuPreferences(model: TGSettings, store: TGStore) {
    val tab = TGSettingsTab.CUSTOMIZATION
    val menuRows = model.sections(tab).single { it.title == store.t("Action menus") }.rows
    check(menuRows.size == TGActionMenu.entries.size)
    check(model.matches(store.t("Action menus")).any { it.tab == tab && it.section.rows.containsAll(menuRows) })
    for (menu in TGActionMenu.entries) {
        val button = menuRows.first { it.key == "a:" + menu.field }
        model.tap(button)
        val sheet = model.state.value.sheet as TGSettingsSheet.Menu
        check(sheet.field == menu.field && sheet.initial.isEmpty())
        model.dismiss()
        for (modern in listOf(false, true)) {
            val catalog = menu.catalog(modern)
            check(catalog.isNotEmpty() && catalog.distinctBy { it.id } == catalog)
            check(catalog.all { it.label.isNotBlank() })
            val pairs = catalog.map { it.id to it.label }
            check(TGMenuOrder.default.arrange(pairs) == catalog.map { it.label })
            val custom = catalog.reversed().mapIndexed { i, row -> row.copy(hidden = !row.required && i % 2 == 0) }
            val encoded = TGMenuOrder.default.save(custom, reset = false)
            check(TGMenuOrder(encoded).draft(catalog) == custom)
            check(TGMenuOrder(encoded).arrange(pairs) == custom.filterNot { it.hidden }.map { it.label })
            check(TGMenuOrder(encoded).save(catalog, reset = true) == "")
            if (modern) {
                check(model.set("p:" + menu.field, encoded))
                model.tap(button)
                check((model.state.value.sheet as TGSettingsSheet.Menu).initial == encoded)
                model.dismiss()
                check(model.set("p:" + menu.field, ""))
            }
        }
    }
    val local = TGActionMenu.Message.catalog(true)
    val cross = TGMenuOrder("forward,-new_option,-copy,forward,-settings,unknown,reply,Invalid!")
    check(cross.arrange(listOf("copy" to 3, "reply" to 1, "other" to 5, "forward" to 4, "settings" to 2)) == listOf(4,2,1,5))
    val restored = cross.save(local, reset = true)
    check(restored == "-new_option,-settings,unknown")
    check(!TGMenuOrder(restored).hidden("settings"))
    val edited = cross.save(cross.draft(local).reversed(), reset = false)
    check("-new_option" in edited.split(',') && "unknown" in edited.split(','))
    check(TGMenuOrder(edited).draft(local) == cross.draft(local).reversed())
    // Unknown or protected commands are not injected by an order saved elsewhere.
    check(TGMenuOrder("reply,copy,forward").arrange(listOf("reply" to 1)) == listOf(1))
}

/** Phase 3p: «Personalización» and «Logos de la app» (TGSettingsLook.kt): their rows, what each one saves. */
suspend fun customizationScreen(store: TGStore, report: JSONObject) {
    val model = TGSettings(store)
    model.load(TGSettingsTab.CUSTOMIZATION)
    fun keys(tab: TGSettingsTab) = model.sections(tab).flatMap { it.rows }.map { it.key }
    fun row(tab: TGSettingsTab, key: String) = model.sections(tab).flatMap { it.rows }.first { it.key == key }
    fun look(key: String) = row(TGSettingsTab.CUSTOMIZATION, key)
    fun sheet() = model.state.value.sheet
    fun text(key: String) = (model.look(key) as? String).orEmpty()
    val rows = keys(TGSettingsTab.CUSTOMIZATION)
    verifyMenuPreferences(model, store)
    // 4.2: searchable under Chats; inverse label but still the same close_picker stored by 4.1.
    fun keepOpen() = row(TGSettingsTab.CHATS, "n:keep_picker") as TGSettingRow.Toggle
    check(!keepOpen().on && keepOpen().label == store.t("Keep the emoji and sticker picker open"))
    for (query in listOf(keepOpen().label, store.t("Close picker after choosing an emoji or sticker"))) {
        check(model.matches(query).any { it.tab == TGSettingsTab.CHATS && keepOpen() in it.section.rows })
    }
    for (open in listOf(true, false)) {
        model.tap(keepOpen())
        check(keepOpen().on == open)
        val native = model.state.value.look.getJSONObject("native")
        check(native.getBoolean("close_picker") == !open && !native.has("keep_picker"))
    }
    // The designs' options, a corner, an effect and its colour; the design in use asks nothing
    val material = look("n:material") as TGSettingRow.Choice
    model.choose(material, material.options.first { it.value == "translucent" })
    model.tap(look("n:floating_button"))
    val floating = (look("n:floating_button") as TGSettingRow.Toggle).on
    model.step(look("e:button_border") as TGSettingRow.Number, 1)
    val border = (look("e:button_border") as TGSettingRow.Number).value
    model.number(look("e:button_border") as TGSettingRow.Number, 99)
    val most = (look("e:button_border") as TGSettingRow.Number).value
    val wrong = model.colour(look("e:button_border_color") as TGSettingRow.Colour, "red")
    model.colour(look("e:button_border_color") as TGSettingRow.Colour, "#FF0000")
    model.tap(look("e:text_bold"))
    model.step(look("s:bubble_radius") as TGSettingRow.Number, 1)
    val design = store.state.value.look["design"] as? String ?: "classic"
    model.set("d:design", design)
    val stayed = store.reopen == null
    // «Todos los chats de esta app» opens the background sheets for every chat
    model.act("a:wallpaper_all")
    val every = store.wallpapers.state.value.menu
    store.wallpapers.dismissMenu()
    // The interface's picture (this device; then all of them), its brightness, following Telegram's, removed
    model.act("a:background_image")
    val choices = sheet() as TGSettingsSheet.Actions
    choices.items[0].work()
    val pictured = "${text("background").isNotEmpty()}|${keys(TGSettingsTab.CUSTOMIZATION).containsAll(listOf("a:background_remove", "b:brightness"))}"
    model.number(look("b:brightness") as TGSettingRow.Number, 80)
    val dim = model.state.value.look.optInt("dim")
    model.act("a:background_image")
    (sheet() as TGSettingsSheet.Actions).items[1].work()
    model.tap(look("b:follow"))
    val follows = (look("b:follow") as TGSettingRow.Toggle).on
    model.tap(look("b:follow"))
    model.act("a:background_remove")
    val removed = "${text("background").isEmpty()}|${"b:brightness" !in keys(TGSettingsTab.CUSTOMIZATION)}"
    report.put("customization", JSONObject()
        .put("rows", JSONArray(rows))
        .put("native", "${(look("n:material") as TGSettingRow.Choice).value}|$floating")
        .put("effects", "$border|$most|$wrong|${(look("e:button_border_color") as TGSettingRow.Colour).value}|${(look("e:text_bold") as TGSettingRow.Toggle).on}")
        .put("corner", (look("s:bubble_radius") as TGSettingRow.Number).value)
        .put("design", "$design|$stayed")
        .put("every", "${every?.isAll}|${every?.name == store.t("All chats in this app")}")
        .put("background", "${choices.items.joinToString(",") { it.text }}|$pictured|$dim|$follows|$removed"))
    // «Restablecer ajustes de personalización» asks first, then puts them back
    model.act("a:reset:customization")
    val reset = sheet() as TGSettingsSheet.Confirm
    reset.action()
    report.put("customization_reset", "${reset.danger}|${(look("n:material") as TGSettingRow.Choice).value}|" +
        "${(look("e:button_border") as TGSettingRow.Number).value}|${(look("s:bubble_radius") as TGSettingRow.Number).value}")
    // App logos: the catalogue, a colour drafted (the preview follows it), applied, a picture, removed
    model.act("a:logos")
    model.load(TGSettingsTab.LOGOS)
    val logoRows = keys(TGSettingsTab.LOGOS)
    for (q in listOf("widget", "acceso directo", store.t("Custom app icon"))) {
        check(model.matches(q).any { it.tab == TGSettingsTab.LOGOS && it.section.rows.any { r -> r.key == "a:home_icons" } })
    }
    val colour = row(TGSettingsTab.LOGOS, "o:color") as TGSettingRow.Choice
    model.choose(colour, colour.options.first { it.value == "blue" })
    val preview = row(TGSettingsTab.LOGOS, "o:preview") as TGSettingRow.Picture
    val drafted = "${model.state.value.logoDraft?.get("color")}|${preview.path}|${preview.query["color"]}|${preview.query["face"]}"
    model.act("a:logo_apply")
    val applied = "${model.state.value.logoDraft == null}|${model.state.value.look.optJSONObject("brand_logo")?.optString("color")}"
    model.act("a:logo_image")
    val photo = "${text("brand_photo").isNotEmpty()}|${(row(TGSettingsTab.LOGOS, "o:selected") as TGSettingRow.Info).value == store.t("Image")}|" +
        "${"a:logo_remove" in keys(TGSettingsTab.LOGOS)}"
    model.act("a:logo_remove")
    report.put("logos", JSONObject()
        .put("tab", model.state.value.tab.key)
        .put("rows", JSONArray(logoRows))
        .put("variants", colour.options.size > 3 && (row(TGSettingsTab.LOGOS, "o:variant") as TGSettingRow.Choice).options.isNotEmpty())
        .put("drafted", drafted)
        .put("applied", applied)
        .put("photo", photo)
        .put("removed", "${text("brand_photo").isEmpty()}|${"a:logo_remove" !in keys(TGSettingsTab.LOGOS)}"))
    // The other design opens Settings there again: once, soon, and only in that design
    store.reopen = TGReopen("modern", TGSettingsTab.CUSTOMIZATION)
    val other = store.reopened("classic")
    store.reopen = TGReopen("modern", TGSettingsTab.CUSTOMIZATION)
    val first = store.reopened("modern")
    val again = store.reopened("modern")
    store.reopen = TGReopen("modern", TGSettingsTab.CUSTOMIZATION, until = 0)
    val late = store.reopened("modern")
    // «Restablecer» of the background editor: the Telegram background's colours, or the app's green
    val fill = TGWallpaperEditor(chat = tgAllChats("x"), source = "fill", colors = listOf("#112233", "#445566"))
    val telegram = fill.copy(source = "gallery", record = TGGalleryWallpaper("1", "x", colors = listOf("#AABBCC", "#ddeeff")),
        colors = listOf("#aabbcc", "#DDEEFF"))
    report.put("reopen", "$other|$first|$again|$late")
    report.put("editor_reset", "${fill.ownColors}|${fill.ownColorsShown}|${telegram.ownColors}|${telegram.ownColorsShown}")
}

/** Phase 3o: «Cuenta» and «Telegram Premium» of «Ajustes» (TGSettingsAccount) and «Dispositivos» (TGDevices). */
suspend fun accountScreen(store: TGStore, report: JSONObject) {
    val model = TGSettings(store)
    val ios = TGSettings(store, "iOS")
    model.load(TGSettingsTab.ACCOUNT)
    model.loadTab(TGSettingsTab.PREMIUM)
    ios.load(TGSettingsTab.ACCOUNT)
    val toast = { store.state.value.toast }
    fun rows(m: TGSettings, tab: TGSettingsTab) = m.sections(tab).flatMap { it.rows }
    // Each saved account is «c:» and its key: only how many and where
    fun keys(m: TGSettings, tab: TGSettingsTab) = JSONArray(rows(m, tab).map { if (it.key.startsWith("c:")) "c:" else it.key })
    fun row(tab: TGSettingsTab, key: String) = rows(model, tab).first { it.key == key }
    fun sheet() = model.state.value.sheet
    fun actions() = sheet() as TGSettingsSheet.Actions
    report.put("account_tabs", JSONObject()
        .put("account", keys(model, TGSettingsTab.ACCOUNT)).put("ios_account", keys(ios, TGSettingsTab.ACCOUNT))
        .put("premium", keys(model, TGSettingsTab.PREMIUM))
        .put("found", JSONArray(model.matches(store.t("Lock after")).map { it.tab.key }.distinct())))
    // The profile: a name saved and put back; the alias of an account
    val first = row(TGSettingsTab.ACCOUNT, "m:first") as TGSettingRow.Field
    model.tap(first)
    val prompt = sheet() as TGSettingsSheet.Prompt
    val saved = model.submit(prompt, "  Alexa ")
    val named = "${(row(TGSettingsTab.ACCOUNT, "m:first") as TGSettingRow.Field).value}|${toast() == store.t("Saved.")}"
    model.dismiss()
    model.set("m:first", first.value)
    val mine = store.state.value.accounts.first { it.current }
    model.act("c:" + mine.key)
    val menu = actions().items.map { it.text }
    actions().items.first { it.text == store.t("Alias") }.work()
    val alias = sheet() as TGSettingsSheet.Prompt
    model.submit(alias, "Trabajo")
    val aliased = store.state.value.accounts.first { it.key == mine.key }.alias
    model.set("alias:" + mine.key, mine.alias)
    model.dismiss()
    // The app lock: «Lock after» chosen and put back; a password changed and put back, two wrong tries kept open
    val delay = row(TGSettingsTab.ACCOUNT, "k:delay") as TGSettingRow.Choice
    model.choose(delay, delay.options.first { it.value == "60" })
    val minute = "${store.state.value.lock.delay}|${(row(TGSettingsTab.ACCOUNT, "k:delay") as TGSettingRow.Choice).shown}"
    model.choose(row(TGSettingsTab.ACCOUNT, "k:delay") as TGSettingRow.Choice, delay.options.first { it.value == delay.value })
    model.act("a:lock_change")
    val change = (sheet() as TGSettingsSheet.Pin).form
    val differ = "${model.pin(change, listOf("1234", "5678", "8765"))}|${toast() == store.t("The passwords do not match.")}"
    val wrong = "${model.pin(change, listOf("0000", "5678", "5678"))}|${toast() == store.t("Incorrect app password.")}"
    val changed = model.pin(change, listOf("1234", "5678", "5678"))
    val back = model.pin(change, listOf("5678", "1234", "1234"))
    model.dismiss()
    report.put("account_edits", JSONObject()
        .put("profile", "${prompt.limit}|$saved|$named|${(row(TGSettingsTab.ACCOUNT, "m:first") as TGSettingRow.Field).value}")
        .put("menu", JSONArray(menu)).put("alias", "$aliased|${store.state.value.accounts.first { it.key == mine.key }.alias}")
        .put("delay", "$minute|${store.state.value.lock.delay}")
        .put("pin", "${change.kind}|${change.fields.size}|$differ|$wrong|$changed|$back"))
    // Telegram Premium: an emoji status for an hour, then taken away; a name colour; a privacy switch
    model.act("a:emoji_status")
    val picker = sheet()
    model.statusChosen("5368324170671202286")
    val lasting = actions()
    lasting.items[1].work()
    val status = (row(TGSettingsTab.PREMIUM, "a:emoji_status") as TGSettingRow.Button).value
    model.act("a:emoji_status")
    val change2 = actions().items.map { it.text }
    actions().items.last().work()
    val removed = (row(TGSettingsTab.PREMIUM, "a:emoji_status") as TGSettingRow.Button).value
    // 4.1 (point 16): «Name color» opens Telegram's «Profile / Name» screen on its tab.
    val before = model.state.value.premium?.optInt("name_color")
    model.act("a:name_color")
    val style = (sheet() as TGSettingsSheet.ProfileStyle).field
    model.dismiss()
    model.setColor("name_color", 8)
    val three = (row(TGSettingsTab.PREMIUM, "a:name_color") as TGSettingRow.Swatch).colors
    model.setColor("name_color", null)
    val none = (row(TGSettingsTab.PREMIUM, "a:name_color") as TGSettingRow.Swatch).colors
    model.setColor("name_color", before)
    model.tap(row(TGSettingsTab.PREMIUM, "g:hide_read_marks"))
    val hidden = (row(TGSettingsTab.PREMIUM, "g:hide_read_marks") as TGSettingRow.Toggle).on
    model.tap(row(TGSettingsTab.PREMIUM, "g:hide_read_marks"))
    report.put("premium_edits", JSONObject()
        .put("status", "${picker == TGSettingsSheet.EmojiStatus}|${lasting.items.size}|$status|${JSONArray(change2)}|$removed")
        .put("palette", "$style|$before|${JSONArray(three)}|${none.size}|${(row(TGSettingsTab.PREMIUM, "a:name_color") as TGSettingRow.Swatch).colors}")
        .put("privacy", "$hidden|${(row(TGSettingsTab.PREMIUM, "g:hide_read_marks") as TGSettingRow.Toggle).on}"))
    // Where the buttons lead: «Dispositivos», Telegram's page to delete the account, a QR code read
    model.act("a:devices")
    val devicesRoute = model.state.value.route
    model.routed()
    model.act("a:delete_account")
    actions().items.single().work()
    val deleteRoute = model.state.value.route == TG_DELETE_ACCOUNT_URL
    model.routed()
    model.act("a:scan_qr")
    val approve = sheet() as TGSettingsSheet.Confirm
    approve.action()
    val approved = toast() == store.t("Device signed in.")
    model.dismiss()
    ios.act("a:siri")
    val siri = (ios.state.value.sheet as TGSettingsSheet.Siri).chats
    val siriSaved = ios.saveSiri(siri.filter { !it.selected }.map { it.id }.toSet())
    report.put("account_routes", JSONObject()
        .put("devices", devicesRoute).put("delete", deleteRoute).put("scan", "${approve.danger}|$approved")
        .put("siri", "${siri.count { it.selected }}|${siri.size > 2}|$siriSaved"))
    // «Dispositivos»: the sessions, a switch, one ended after its question, the days kept, a code read
    val devices = TGDevices(store)
    devices.load()
    val listed = devices.state.value
    val other = listed.others.first()
    devices.flag(other, calls = !other.calls)
    val flagged = devices.state.value.others.first().calls != other.calls
    devices.end(other)
    val question = devices.state.value.question!!
    question.action()
    devices.answered()
    val ended = "${question.danger}|${question.text.startsWith(other.name + " — ")}|${devices.state.value.others.size}|${toast() == store.t("Session ended.")}"
    devices.setTtl(30)
    devices.scan()
    val scanned = devices.state.value.question!!
    scanned.action()
    devices.answered()
    report.put("devices", JSONObject()
        .put("listed", "${listed.mine.size}|${listed.others.size}|${listed.ttl}|${listed.mine.first().details}")
        .put("flag", flagged).put("ended", ended).put("ttl", "${devices.state.value.ttl}|${devices.daysLabel(30)}|${devices.dayChoices}")
        .put("scan", "${scanned.danger}|${toast() == store.t("Device signed in.")}"))
}

/** Phase 3q: the stories list and viewer, against the same in-process preview as the chat list. */
suspend fun stories(store: TGStore, report: JSONObject) {
    val model = TGStories(store)
    // All three Android entry points use the same local studio, before staging an attachment.
    model.create()
    check(model.state.value.sheet == TGStorySheet.Creator)
    model.show(null)
    for (duration in listOf(100L, 60000L, 60001L, 60999L, 61000L, 120000L, 120321L, 301241L)) {
        val clips = tgStoryParts(duration)
        check(clips.size.toLong() == (duration + 59999) / 60000)
        check(clips.first().first == 0L && clips.last().last == duration - 1)
        check(clips.all { it.last - it.first + 1 in minOf(1000L, duration)..60000L })
        check(clips.zipWithNext().all { (a,b) -> a.last + 1 == b.first })
    }
    val policy = TGStoryPolicy(0L, JSONObject().put("allowed", true).put("remaining", 2)
        .put("targets", JSONArray().put(JSONObject().put("peer", -55L))))
    check(policy.targets.single().id == -55L && policy.periods == listOf(86400))
    check(policy.activeRelay == null && policy.relayPeer == null)
    val exhausted = TGStoryPolicy(0L, JSONObject().put("allowed", false).put("remaining", 0)
        .put("active_rtmp", "sample").put("active_rtmp_peer", -55L))
    check(!exhausted.accepts(1) && exhausted.activeRelay == "sample" && exhausted.relayPeer == -55L)
    check(TGStoryPolicy(0L, JSONObject().put("active_rtmp", JSONObject.NULL)).activeRelay == null)
    check(TGStoryPolicy(0L, JSONObject().put("active_rtmp", " ")).activeRelay == null)
    check(!policy.accepts(0) && !policy.accepts(3) && policy.accepts(2))
    check(TGStoryPolicy(0L, JSONObject().put("allowed", true)).accepts(3))
    check(!TGStoryPolicy(0L, JSONObject().put("allowed", false)).accepts(1))
    val area = TGStoryMarker("reaction", "😀", JSONObject().put("emoji", "😀")).moved(500f, -300f)
    check(area.x == 93f && area.y == 4f && area.json().getString("type") == "reaction")
    val review = TGStoryPlan(audience = "selected", include = setOf(42L), exclude = setOf(36L),
        caption = "😀AB", entities = listOf(TGDraftFormat(2, 4, "bold", text = "AB")), screenshots = false,
        areas = listOf(area), albums = setOf(5L), muted = true, cover = 61200L, comments = false, stars = 15)
    check(!review.copy(include=emptySet()).validAudience)
    val part = review.media(60000L..61999L, true)
    check(part.getLong("peer") == 0L && part.getBoolean("noforwards") && part.getBoolean("muted"))
    check(part.getJSONArray("entities").getJSONObject(0).getInt("offset") == 2)
    check(part.getJSONArray("include").getLong(0) == 42L && !part.has("exclude"))
    check(part.getDouble("cover") == 1.2 && !review.media(0L..59999L, true).has("cover"))
    check(review.copy(audience="contacts").privacy().getJSONArray("exclude").getLong(0) == 36L)
    val channelReview = review.target(-55)
    check(channelReview.audienceKey == "everyone" && !channelReview.privacy().has("include") &&
        channelReview.albums.isEmpty() && channelReview.areas.isEmpty() && channelReview.entities.isEmpty())
    check(!review.stream(true).getBoolean("video") && review.stream(false).getInt("stars") == 0)
    val own = 101L
    val ana = 201L
    val channel = -1001000000302L
    fun state() = model.state.value
    fun sections() = state().sections.map { section ->
        section.key to section.items.map { state().groups!![it].peer }
    }
    fun at(peer: Long, id: Long) = state().viewing && state().currentGroup?.peer == peer && state().currentStory?.id == id
    fun readState() = state().group(ana)!!.let { Triple(it.readMax, it.unread, it.unseen) }

    model.refresh()
    check(sections() == listOf("own" to listOf(own), "new" to listOf(ana), "seen" to listOf(channel, 202L)))
    check(model.heading("own") == null && model.heading("new") == store.t("New"))
    check(model.heading("seen") == store.t("Seen") && model.heading("hidden") == store.t("Hidden stories"))
    val group = state().group(ana)!!
    val subtitle = listOf("{count} new" to 2, "{count} stories" to 3, "{count} min ago" to 5)
        .joinToString(" · ") { (key, n) -> store.t(key).replace("{count}", n.toString()) }
    check(model.subtitle(group, now = group.newest + 300) == subtitle)
    model.refresh(true)
    check(state().hidden && sections() == listOf("hidden" to listOf(205L)))
    model.refresh(false)

    model.open(own)
    check(model.author(own, 31) == null)
    model.moveGroup(1)
    check(at(ana, 12) && state().currentStory!!.video)
    check(model.author(ana, 12) == null)
    val firstTurn = state().leaving!!
    check(firstTurn.peer == own && firstTurn.story == 0 && firstTurn.forward)
    model.moveGroup(-1)
    check(at(own, 31))
    val back = state().leaving!!
    check(back.peer == ana && back.story == 1 && !back.forward && back.serial != firstTurn.serial)
    model.turned(firstTurn.serial)
    check(state().leaving == back)
    model.turned(back.serial)
    check(state().leaving == null)

    model.open(ana)
    val beforeAuthor = store.conversation.state.value
    check(model.author(ana, 12)?.id == ana && model.author(ana, 11) == null && model.author(channel, 12) == null)
    check(store.conversation.state.value == beforeAuthor)
    check(at(ana, 12) && readState() == Triple(11L, true, 2))
    repeat(2) { model.read(ana, 12) }
    check(readState() == Triple(12L, true, 1))
    model.react("🔥")
    check(state().currentStory!!.reaction == "🔥")
    model.react("🔥")
    check(state().currentStory!!.reaction == null)
    check(!model.reply("   ") && model.reply("  Qué vistas  "))
    check(!model.canCopyLink(group))
    model.share()
    // 5.1: the viewer fades out before it goes (it calls dismissed()).
    check(state().closing && store.sharing.state.value.request == TGShareRequest.Story(ana, 12))
    check(model.author(ana, 12) == null)
    model.dismissed()
    check(!state().viewing)
    store.sharing.cancel()

    model.open(ana)
    check(at(ana, 13))
    repeat(2) { model.read(ana, 13) }
    check(readState() == Triple(13L, false, 0))
    model.move(-1)
    check(at(ana, 12) && state().leaving == null)
    model.read(ana, 12)
    check(readState() == Triple(13L, false, 0))
    model.move(1)
    model.move(1)
    val next = state().leaving!!
    check(at(channel, 71) && next.peer == ana && next.story == 2 && next.forward)
    model.turned(next.serial)
    check(model.author(channel, 71)?.id == channel)
    check(model.canCopyLink(state().currentGroup!!) && model.link() == "https://t.me/noticiastec/s/71")
    model.moveGroup(1)
    check(at(202L, 21))
    model.share()
    check(at(202L, 21) && store.sharing.state.value.request == null)
    model.move(1)
    check(state().viewing && state().closing)
    model.dismissed()
    check(!state().viewing && state().leaving == null)

    model.open(ana)
    val id = state().currentStory!!.id
    check(!model.report(ana, id))
    val reasons = state().sheet as TGStorySheet.ReportReasons
    check(reasons.peer == ana && reasons.id == id && reasons.title == "Denunciar historia")
    val other = reasons.reasons.single { it.text == "Otro motivo" }.option
    check(other == "b3RoZXI" && !model.report(reasons.peer, reasons.id, other))
    val comment = state().sheet as TGStorySheet.ReportComment
    check(!comment.optional && comment.peer == ana && comment.id == id && comment.option == other)
    check(model.report(comment.peer, comment.id, comment.option, "Motivo de prueba"))
    model.show(null)
    model.close()

    model.toggleHidden(ana)
    val hide = state().question!!
    check(!hide.danger && hide.text == store.t("Hide stories from {name}? You can see them again under Hidden stories.")
        .replace("{name}", group.name))
    check(state().group(ana)?.hidden == false)
    model.answered()
    hide.action()
    check(state().group(ana) == null)
    model.refresh(true)
    check(state().group(ana)?.hidden == true)
    model.toggleHidden(ana)
    check(state().question == null)
    withTimeout(10_000) { model.state.first { it.group(ana) == null } }
    model.refresh(false)
    check(state().group(ana)?.hidden == false && readState() == Triple(13L, false, 0))

    model.open(own)
    check(at(own, 31) && model.canCopyLink(state().currentGroup!!))
    model.showSeers()
    val seers = state().sheet as TGStorySheet.Seers
    check(Triple(seers.views, seers.reactions, seers.forwards) == Triple(12, 3, 1))
    check(seers.rows.map { it.name to it.reaction } ==
        listOf("Ana García" to "❤️", "Bruno Díaz" to null, "Elena Martín" to "🔥"))
    check(model.seersLine(seers) == store.t("{views} views · {reactions} reactions · {forwards} shares")
        .replace("{views}", "12").replace("{reactions}", "3").replace("{forwards}", "1"))
    model.show(null)
    model.togglePinned()
    check(state().currentStory!!.pinned)
    model.refresh()
    check(state().currentStory!!.pinned)
    model.togglePinned()
    check(!state().currentStory!!.pinned)
    model.askDelete()
    val delete = state().question!!
    check(at(own, 31) && delete.danger && delete.text == store.t("Delete this story for everyone?"))
    model.answered()
    delete.action()
    check(state().closing && state().group(own) == null)
    model.dismissed()
    check(!state().viewing)

    model.pick()
    val discarded = state().sheet as TGStorySheet.Publish
    model.show(null)
    model.discard(discarded.key)
    model.pick()
    val picked = state().sheet as TGStorySheet.Publish
    check(picked.name == "foto.png" && picked.key != discarded.key)
    check(model.publish(picked.key, "Historia de prueba", "close"))
    model.show(null)
    withTimeout(10_000) { model.state.first { it.group(own)?.stories?.singleOrNull()?.caption == "Historia de prueba" } }
    report.put("story_files", JSONObject().put("discarded", discarded.key).put("published", picked.key))
}

suspend fun composeAndCompanions(store: TGStore, report: JSONObject, ask: (String) -> Unit) {
    val model = store.conversation
    val ana = store.chats.state.value.chat(201L)!!
    model.open(ana.id)
    withTimeout(10_000) { model.state.first { it.peer == ana.id && !it.loading } }
    model.edited("hola ")
    model.insertEmoji("🚀", "9007199254740993")
    model.insertEmoji("🚀", "9007199254740995")
    val original = model.composeInput(ana)!!
    check(model.composeInput(ana.copy(kind = "secret")) == null)
    val proofread = model.composeAI(original, "proofread")!!
    val emojified = model.composeAI(original, "emojify")!!
    val translated = model.composeAI(original, "translate", "ca")!!
    check(proofread.text == "Hola 🚀🚀." && emojified.text == "hola 🚀🚀 ✨")
    check(model.state.value.composerText == original.text)
    model.applyComposeAI(original, translated)
    check(model.state.value.composerText == "[CA] hola 🚀🚀")
    check(model.state.value.composerEmoji.map { it.at to it.id } ==
        listOf(10 to "9007199254740993", 12 to "9007199254740995"))
    val applied = model.state.value.composerText
    withTimeout(8000) { model.state.first { it.draft == applied && it.draftEmoji == translated.emoji } }
    model.edited("nuevo borrador")
    model.applyComposeAI(original, proofread)
    check(model.state.value.composerText == "nuevo borrador")
    check(store.state.value.toast == store.t("Draft changed. The result was not applied."))
    model.edited("")
    withTimeout(8000) { model.state.first { it.draft.isEmpty() && it.draftEmoji.isEmpty() } }
    model.close()
    check(!model.composeCurrent(original))
    val owner = store.state.value.account!!
    val revision = store.state.value.revision
    fun event(account: String, source: String, id: String, peer: Any) = org.tgas.nativeui.TGEvent(
        "companion_export_request", JSONObject().put("source", source).put("account", account)
            .put("request_id", id).put("peer", peer), account)
    val request = event(owner, "apple_watch", "request", 201)
    for (invalid in listOf(event("other", "apple_watch", "request", 201), event(owner, "ipad", "request", 201),
        event(owner, "apple_tv", "", 201), event(owner, "apple_tv", "request", 201.5), request.copy(account = "other"))) {
        store.exports.companion(invalid, revision)
        check(store.exports.state.value.peer == null)
    }
    store.exports.companion(request, revision - 1)
    check(store.exports.state.value.peer == null)
    for ((command, peer, label) in listOf(Triple("export_watch", 201L, "Apple Watch"), Triple("export_tv", 202L, "Apple TV"))) {
        ask(command)
        val sheet = withTimeout(8000) { store.exports.state.first { it.peer == peer } }
        // The companion goes apart from the chat's name: «Moderno» heads the sheet with the name alone.
        check(sheet.source == label && sheet.name == store.chats.state.value.chat(peer)!!.name)
        store.exports.close()
    }
    report.put("compose_ai_draft", applied)
}

suspend fun lockAndRestore(store: TGStore, report: JSONObject, ask: (String) -> Unit) {
    store.sharing.show(TGShareRequest.Contacts(listOf(202L)))  // the lock closes it
    store.conversation.close()
    report.put("closed", store.conversation.state.value.peer == null)
    ask("lock")
    report.put("downloads_locked", withTimeout(10_000) { store.downloads.state.first { it.items.isEmpty() } }.items.size)
    report.put("locked", withTimeout(10_000) { store.chats.state.first { it.account == null } }.chats.size)
    report.put("windows_locked", withTimeout(5000) { store.windows.state.first { it.items.isEmpty() } }.items.size)
    report.put("sharing_locked", store.sharing.state.value.request == null)
    report.put("forums_locked", withTimeout(10_000) { store.forums.state.first { it.peer == null && it.known.isEmpty() } }.topics == null)
    ask("unlock")
    val restoredWindow = withTimeout(8000) { store.windows.state.first { state ->
        state.items.singleOrNull()?.let { it.peer == 202L && it.opened && it.minimized } == true
    } }.items.single()
    report.put("restored_window_draft", restoredWindow.draft.text)
}

/** Two floating chats share the server with the main chat and keep their own draft, reply and layout. */
suspend fun floatingWindows(store: TGStore, forum: org.tgas.nativeui.TGChat, report: JSONObject) {
    val windows = store.windows
    val ana = store.chats.state.value.chat(201L)!!
    val bruno = store.chats.state.value.chat(202L)!!
    store.conversation.open(ana.id)
    val mainPeer = withTimeout(5000) { store.conversation.state.first { it.peer == ana.id && !it.loading } }.peer
    windows.open(ana)
    windows.open(bruno)
    val loaded = withTimeout(5000) {
        windows.state.first { state -> state.items.count { it.messages.isNotEmpty() } == 2 }
    }
    val original = loaded.items.first { it.peer == ana.id }.messages.last().id
    windows.edit(bruno.id, "borrador de Bruno")
    windows.reply(ana.id, original)
    // Only the reply changes. Both editors still have the same text.
    withTimeout(5000) { store.conversation.state.first { it.replyTo == original } }
    windows.edit(ana.id, "respuesta desde otra ventana")
    windows.send(ana.id)
    val delivered = withTimeout(8000) {
        windows.state.first { state -> state.items.any { it.peer == ana.id &&
            it.messages.any { message -> message.body == "respuesta desde otra ventana" && message.replyTo == original } } }
    }
    check(delivered.items.first { it.peer == bruno.id }.draft.text == "borrador de Bruno")
    withTimeout(5000) { store.conversation.state.first { it.composerText.isEmpty() && it.replyTo == null } }
    windows.minimize(bruno.id)
    windows.dock(ana.id)
    val owner = store.state.value.account!!
    withTimeout(8000) {
        while (true) {
            val layout = (store.client.api.appearance(account = owner) as JSONObject).getJSONArray("windows")
            val rows = (0 until layout.length()).map { layout.getJSONObject(it) }
            if (rows.any { it.getLong("peer") == bruno.id && it.getBoolean("minimized") } &&
                rows.any { it.getLong("peer") == ana.id && it.getBoolean("docked") }) break
            delay(75)
        }
    }
    windows.close(ana.id)
    check(windows.state.value.items.single().peer == bruno.id)
    windows.open(forum)
    val topics = withTimeout(5000) { windows.state.first { state ->
        state.items.any { it.peer == forum.id && it.topics.isNotEmpty() && !it.busy }
    } }.items.first { it.peer == forum.id }.topics
    windows.edit(forum.id, "no enviar a la raíz")
    check(windows.state.value.items.first { it.peer == forum.id }.draft.text.isEmpty())
    val topic = topics.first { it.canSend }
    windows.topic(forum.id, topic)
    windows.edit(forum.id, "mensaje en un tema")
    fun windowProtection(value: Boolean) {
        val data = JSONObject().put("peer", forum.id).put("thread_root", topic.id).put("account", owner)
            .put("record", JSONObject().put("text", "").put("unsupported", value))
        windows.receive(org.tgas.nativeui.TGEvent("draft", data, owner))
        val after = windows.state.value.items.first { it.peer == forum.id }
        check(after.draftUnsupported == value && after.draft.text == "mensaje en un tema")
    }
    windowProtection(true)
    windowProtection(false)
    windows.send(forum.id)
    withTimeout(8000) { windows.state.first { state -> state.items.any { it.peer == forum.id &&
        it.messages.any { message -> message.body == "mensaje en un tema" && message.topicId == topic.id } } } }
    windows.close(forum.id)
    withTimeout(5000) {
        while ((store.client.api.appearance(account = owner) as JSONObject).getJSONArray("windows").length() != 1) delay(100)
    }
    report.put("windows_main_unchanged", store.conversation.state.value.peer == mainPeer)
}

/** Membership, multiple selection, recent searches and account isolation through the real native client. */
suspend fun listActions(store: TGStore, report: JSONObject) {
    val chats = store.chats
    val owner = chats.state.value.account!!
    val folder = chats.folderChoices(owner)!!.first()
    val wasInside = 201L in folder.chats
    check(chats.changeFolder(owner, listOf(201L), folder))
    val updated = chats.state.value.folders.first { it.id == folder.id }
    check((201L in updated.chats) != wasInside)
    check(chats.changeFolder(owner, listOf(201L), updated))
    check(chats.changeFolder(owner, listOf(201L, 202L), folder))
    check(chats.state.value.folders.first { it.id == folder.id }.chats.containsAll(listOf(201L, 202L)))
    check(!chats.batch("another-account", listOf(201L), "delete", true))
    chats.rememberSearch("prueba 3u")
    withTimeout(5000) { while ("prueba 3u" !in chats.recent(owner, "chats")) delay(50) }
    check("prueba 3u" !in chats.recent(owner, "archived"))
    check(chats.recent(owner, "chats", clear = true).isEmpty())
    report.put("frequent_chats", JSONArray(chats.frequent(owner).map { it.id }))
}

/** Phase 3r: «Noticias», against the same in-process preview: the pages, the sponsored posts placed between the
 *  posts, each reported seen once, and its link asked about before it opens. */
suspend fun news(store: TGStore, report: JSONObject) {
    val model = org.tgas.nativeui.TGNews(store)
    fun page() = model.state.value.page
    fun shape() = page().items.joinToString("") { if (it is org.tgas.nativeui.TGNewsItem.Ad) "a" else "p" }
    model.appear()
    val first = shape() + "|" + page().action
    while (page().action != null) model.load("added")
    val posts = page().items.filterIsInstance<org.tgas.nativeui.TGNewsItem.Post>().map { it.post }
    check(posts.map { it.key }.toSet().size == posts.size && posts.zipWithNext().all { (a, b) -> a.date >= b.date })
    val added = "${posts.size}|${shape()}|${page().status}"
    val ad = page().items.filterIsInstance<org.tgas.nativeui.TGNewsItem.Ad>().single().ad
    model.adShown(ad)
    model.adShown(ad)
    val picture = posts.first { it.photo }
    val thumb = model.thumbnail(picture)!!
    check("/media" in thumb && "thumb=1" in thumb && model.thumbnail(posts.first { it.media.isEmpty() }) == null)
    check(model.date(picture).isNotEmpty())
    val chat = model.chat(picture)
    var opened: String? = null
    model.openAd(ad) { opened = it }
    val question = model.state.value.question!!
    check(opened == null && question.text == store.t("Abrir enlace externo") + "\nhttps://telegram.org/")
    // Simulate confirmation after the preview has observed the impression.
    check(store.client.call("test_ad_seen", emptyMap()) == true)
    question.action()
    model.answered()
    model.choose("for_you")
    val forYou = shape() + "|" + page().action + "|" + page().items.filterIsInstance<org.tgas.nativeui.TGNewsItem.Ad>().single().ad.let {
        "${it.recommended}|${model.buttonTitle(it) == store.t("Open link")}"
    }
    model.refresh()
    val links = listOf("https://telegram.org/", "http://telegram.org/", "https://user:secreto@telegram.org/", "https:///x", "javascript:alert(1)")
        .map { org.tgas.nativeui.TGNewsAd.safeLink(it) != null }
    report.put("news", JSONObject().put("first", first).put("added", added)
        .put("ad", "${ad.title}|${ad.info.size}|${model.buttonTitle(ad)}").put("chat", "${chat.id}|${chat.name}")
        .put("question", question.danger).put("opened", opened).put("for_you", forYou)
        .put("refreshed", model.state.value.section + "|" + shape()).put("links", JSONArray(links)))
}

/** Phase 3s: «Llamadas» against the same in-process preview: who can be called, Bruno calling (answered, muted, hung
 *  up), a video call made, a group's voice chat (its sheet, joined, a hand raised, minimised, left), a conference
 *  invitation from the history, and the history's pages and missed calls. */
/** Opening or navigating the viewer alone never joins a stream. Only a current, explicit tap may. */
suspend fun checkStoryViewer(store: TGStore) {
    val stories = TGStories(store)
    val ana = store.chats.state.value.chat(201L)!!
    val group = org.tgas.nativeui.TGStoryGroup.from(JSONObject().put("peer", ana.id)
        .put("stories", JSONArray().put(JSONObject().put("kind", "live").put("id", 89))))!!
    val live = group.stories.single()
    check(group.live && live.live && !live.video)
    stories.openStory(ana, live, false)
    check(stories.url(group, live, "watch").isEmpty())
    check(!stories.reply("blocked"))
    check(!stories.watchLive(202L, live.id) && !stories.watchLive(ana.id, 12L))
    stories.dismissed()
    check(!stories.watchLive(ana.id, live.id) && store.calls.state.value.group == null)
    stories.openStory(ana, live, false)
    check(stories.watchLive(ana.id, live.id))
    val now = store.calls.state.value.group!!
    check(now.viewOnly && now.muted && !now.video && !now.screen)
    check(stories.state.value.closing && !stories.state.value.joiningLive)
    check(!stories.watchLive(ana.id, live.id))
    store.calls.leave()
    check(store.calls.state.value.group == null)
}

suspend fun calls(store: TGStore, report: JSONObject, ask: (String) -> Unit) {
    val calls = store.calls
    suspend fun until(what: (org.tgas.nativeui.TGCalls.State) -> Boolean) = withTimeout(10_000) { calls.state.first(what) }
    calls.refresh()
    until { it.available && it.groupAvailable }
    checkStoryViewer(store)

    val bruno = store.chats.state.value.chat(202L)!!
    val team = store.chats.state.value.chat(-1001000000301L)!!
    val dial = "${calls.dials(bruno)}|${calls.dials(team)}|${calls.gathers(team)}|${calls.gathers(bruno)}"
    // Bruno calls: answered, muted, hung up
    ask("incoming")
    val ringing = until { it.call?.state == "incoming" }.call!!
    calls.act("accept")
    val answered = until { it.call?.active == true }.call!!
    calls.act("mute", value = true)
    val muted = until { it.call?.muted == true }.call!!.muted
    calls.act("end")
    until { it.call == null }
    calls.start(202L, video = true)
    val made = until { it.call != null }.call!!
    calls.act("end")
    until { it.call == null }
    // The group's voice chat: its sheet, joined, a hand raised, minimised and left
    calls.openGroup(team)
    val sheet = calls.state.value.sheet as org.tgas.nativeui.TGCallSheet.Group
    val choices = calls.groupChoices(sheet.chat, sheet.info).map { it.text }
    val note = calls.groupNote(sheet.info)
    calls.dismiss()
    check(calls.groupAct("join", peer = team.id))
    val joined = until { it.group?.active == true }.group!!
    withTimeout(10_000) { while (calls.state.value.details?.people.isNullOrEmpty()) { calls.refreshDetails(); delay(100) } }
    val people = calls.state.value.details!!.people
    calls.raiseHand(true)
    val hand = calls.state.value.details!!.people.first { it.isSelf }.raisedHand
    calls.minimise(true)
    val minimised = calls.state.value.minimised
    calls.leave()
    until { it.group == null }
    // The history: its first page, the next, the missed calls; a conference opens its invitation
    val history = org.tgas.nativeui.TGCallHistory(store)
    history.appear()
    val first = history.state.value.items.size.toString() + "|" + history.state.value.more
    history.load(page = true)
    val second = history.state.value.items.size
    val record = history.state.value.items.first { it.conference }
    val detail = history.detail(record)
    calls.openConference(record.peer, record.message)
    val invitation = calls.state.value.sheet as org.tgas.nativeui.TGCallSheet.Conference
    val joining = calls.conferenceChoices(invitation.peer, invitation.message, invitation.info)
    val conference = "${calls.conferenceTitle(invitation.info)}|${calls.conferenceNote(invitation.info)}|${joining.map { it.text }}"
    calls.dismiss()
    joining.first().work()
    val inConference = until { it.group?.active == true }.group!!
    calls.leave()
    until { it.group == null }
    history.choose(missed = true)
    val missed = history.state.value.items.map { "${it.peer}:${it.missed}" }
    callLogChecks(history, calls)
    report.put("calls", JSONObject().put("dial", dial).put("ringing", "${ringing.peer}|${calls.name(ringing)}|${calls.status(ringing, false)}")
        .put("answered", "${answered.state}|${answered.emojis.isNotEmpty()}|$muted").put("made", "${made.peer}|${made.video}")
        .put("group", JSONObject().put("choices", JSONArray(choices)).put("note", note)
            .put("joined", "${joined.peer}|${joined.conference}|${joined.canManage}")
            .put("people", JSONArray(people.map { it.name })).put("hand", hand).put("minimised", minimised))
        .put("history", JSONObject().put("first", first).put("second", second).put("detail", detail)
            .put("conference", conference).put("joined", "${inConference.conference}").put("missed", JSONArray(missed))))
}

suspend fun callLogChecks(history: org.tgas.nativeui.TGCallHistory, calls: org.tgas.nativeui.TGCalls) {
    val first = history.state.value.items.first()
    val one = first.copy(date = 79199.0, missed = false)
    val rows = listOf(one, one.copy(outgoing = !one.outgoing), one.copy(date = 79200.0), one,
        one.copy(missed = true), one.copy(missed = true), one.copy(conference = true),
        one.copy(conference = true), one.copy(peer = 89), one.copy(peer = 90))
    val grouped = org.tgas.nativeui.TGCallGroup.from(rows, java.util.TimeZone.getTimeZone("GMT+02:00"))
    check(grouped.map { it.rows.size } == listOf(2, 1, 1, 2, 1, 1, 1, 1))
    check(history.summary(grouped.first()).contains(", "))
    check(!history.delete(listOf(first.copy(message = -10)), everyone = true))
    check(!history.delete(listOf(first), everyone = true, clear = true))
    check(!history.delete(emptyList(), everyone = false))
    check(history.changeLink())
    val link = checkNotNull(history.link)
    check(link.url == "https://t.me/call/synthetic-call" && link.token == "synthetic-token")
    check(org.tgas.nativeui.TGCreatedCallLink.from(JSONObject().put("link", "https://t.me.example/call/test").put("token", "t")) == null)
    check(history.joinLink(link))
    check(!history.joinLink(link))
    val opened = withTimeout(12_000) { calls.state.first { it.group?.active == true }.group!! }
    check(!opened.video && opened.conference)
    calls.leave()
    withTimeout(10_000) { calls.state.first { it.group == null } }
    check(history.changeLink(link) && history.link == null && !history.changeLink(link) && !history.joinLink(link))
    val peers = listOf(203L, 204L, 204L).map { org.tgas.nativeui.TGChat(id = it, name = "Synthetic", kind = "user") }
    history.dial(peers, true)
    check(calls.state.value.group?.video == true && calls.state.value.group?.conference == true)
    calls.leave()
    withTimeout(10_000) { calls.state.first { it.group == null } }
    check(history.delete(listOf(first), everyone = false))
    check(history.state.value.items.none { it.id == first.id })
    check(history.delete(emptyList(), everyone = true, clear = true))
    check(history.state.value.items.isEmpty() && !history.state.value.more)
}

/** Phase 3m: a group's and a channel's «Ajustes» and members (TGCommunity, TGMembers). */
suspend fun communities(store: TGStore, report: JSONObject) {
    val teamId = -1001000000301L
    val newsId = -1001000000302L
    suspend fun info(peer: Long) = org.tgas.nativeui.TGCommunityInfo.from(store.client.api.profile(peer = peer))!!
    suspend fun page(members: org.tgas.nativeui.TGMembers, what: (org.tgas.nativeui.TGMembers.State) -> Boolean = { true }) =
        withTimeout(10_000) { members.state.first { !it.loading && it.items != null && what(it) } }
    var changed = 0
    val group = org.tgas.nativeui.TGCommunity(store, teamId) { changed++ }
    val channel = org.tgas.nativeui.TGCommunity(store, newsId) { changed++ }
    fun sheet(model: org.tgas.nativeui.TGCommunity) = model.state.value.sheet
    suspend fun confirm(model: org.tgas.nativeui.TGCommunity): String {
        val question = sheet(model) as org.tgas.nativeui.TGCommunitySheet.Confirm
        question.action()
        return question.text + "|" + question.danger
    }
    val team = info(teamId)
    val news = info(newsId)
    val family = info(-1001000000303L)
    val person = org.tgas.nativeui.TGCommunityInfo.from(store.client.api.profile(peer = 201L))
    group.manage(team)
    val manage = (sheet(group) as org.tgas.nativeui.TGCommunitySheet.Manage).actions.map { it.name }
    // Slow mode: its choices, the one set now among them, then a minute
    group.choose(org.tgas.nativeui.TGCommunityAction.SLOWMODE)
    val slow = sheet(group) as org.tgas.nativeui.TGCommunitySheet.Choose
    group.set("slowmode", 60)
    // The title, and an empty one refused
    val titled = group.save("title", "Equipo 4.0")
    val renamed = info(teamId).name
    val empty = group.save("title", " ")
    val emptyToast = store.state.value.toast
    group.save("title", team.name)
    // What members may do: nothing changed just closes it, then polls off
    group.choose(org.tgas.nativeui.TGCommunityAction.PERMISSIONS)
    val rows = (sheet(group) as org.tgas.nativeui.TGCommunitySheet.Permissions).rights
    val before = changed
    val nothing = group.savePermissions(rows, rows.associate { it.key to it.on })
    val untouched = changed == before
    val polls = group.savePermissions(rows, mapOf("send_polls" to false))
    group.choose(org.tgas.nativeui.TGCommunityAction.PERMISSIONS)
    val off = (sheet(group) as org.tgas.nativeui.TGCommunitySheet.Permissions).rights.filter { !it.on }.map { it.key }
    // Add members: nobody is refused here; Irene comes in, Laura's privacy keeps her out
    group.choose(org.tgas.nativeui.TGCommunityAction.ADD)
    val invite = sheet(group) as org.tgas.nativeui.TGCommunitySheet.Invite
    val none = group.addMembers(emptyList())
    val noneToast = store.state.value.toast
    val added = group.addMembers(listOf(211L, 213L))
    val addedToast = store.state.value.toast
    group.choose(org.tgas.nativeui.TGCommunityAction.INVITE)
    val link = (sheet(group) as org.tgas.nativeui.TGCommunitySheet.Link).link
    // Topics on (the group opens), then off again
    group.choose(org.tgas.nativeui.TGCommunityAction.FORUM_ON)
    val forumOn = confirm(group)
    val forum = (group.state.value.open as? org.tgas.nativeui.TGCommunityOpen.Chat)?.chat?.forum
    group.opened()
    val forumFirst = group.actions(info(teamId)).first().name
    group.manage(info(teamId))
    group.choose(org.tgas.nativeui.TGCommunityAction.FORUM_OFF)
    confirm(group)
    group.opened()
    report.put("community", JSONObject()
        .put("manage", JSONArray(manage)).put("channel", JSONArray(channel.actions(news).map { it.name }))
        .put("family", JSONArray(group.actions(family).map { it.name })).put("person", person == null)
        .put("tabs", JSONArray(listOf(team, news, family).map { item -> item.memberTabs.joinToString(",") { it.first } }))
        .put("manages", JSONArray(listOf(team, news, family).map { "${it.manages}|${it.managesMembers}" }))
        .put("slow", JSONArray(slow.choices.map { "${it.value}|${it.label}|${it.chosen}" }))
        .put("slowmode", info(teamId).slowmode)
        .put("title", "$titled|$renamed|$empty|$emptyToast|${info(teamId).name}")
        .put("permissions", "${rows.size}|$nothing|$untouched|$polls").put("off", JSONArray(off))
        .put("invite", "${invite.limit}|${invite.contacts.size}|$none|$noneToast|$added|$addedToast")
        .put("link", link.startsWith("https://t.me/+") && link != "https://t.me/+EquipoTeleGraph")
        .put("forum", "$forumOn|$forum|$forumFirst|${info(teamId).forum}"))

    // The members: two pages, a search, the administrators, the restricted and the removed
    val members = org.tgas.nativeui.TGMembers(store, teamId, team.memberTabs)
    members.reload(0)
    val first = page(members)
    val firstCount = first.items!!.size
    members.more()
    val all = page(members) { (it.items?.size ?: 0) > firstCount }
    members.search("romero")
    val romero = page(members) { it.query == "romero" }
    members.select("admins")
    val admins = page(members) { it.mode == "admins" }
    members.search("")
    members.select("restricted")
    val restricted = page(members) { it.mode == "restricted" }
    members.select("removed")
    val removed = page(members) { it.mode == "removed" }
    val people = all.items!!
    fun member(id: Long) = people.first { it.id == id }
    suspend fun open(who: org.tgas.nativeui.TGMember): org.tgas.nativeui.TGCommunitySheet.Member {
        group.member(who, team.managesMembers)
        return sheet(group) as org.tgas.nativeui.TGCommunitySheet.Member
    }
    val luis = member(701L)
    val bruno = member(202L)
    val carmen = member(203L)
    val sheets = listOf(101L, 701L, 208L, 202L).map { id -> open(member(id)).actions.joinToString(",") { it.name } }
    report.put("members", JSONObject()
        .put("pages", "$firstCount|${first.more}|${people.size}|${all.more}")
        .put("line", luis.line(store::t)).put("romero", JSONArray(romero.items!!.map { it.name }))
        .put("admins", JSONArray(admins.items!!.map { it.name })).put("searches", "${romero.searches}|${admins.searches}")
        .put("restricted", JSONArray(restricted.items!!.map { it.name })).put("removed", JSONArray(removed.items!!.map { it.name }))
        .put("sheets", JSONArray(sheets)))

    // Carmen: restricted for an hour without polls, again keeping when it ends, then free
    val carmenSheet = open(carmen)
    group.act(carmen, carmenSheet.details, org.tgas.nativeui.TGMemberAction.RESTRICT)
    val restrict = sheet(group) as org.tgas.nativeui.TGCommunitySheet.Restrict
    val durations = restrict.durations.map { "${it.value}|${it.chosen}" }
    val hour = group.saveRestriction(carmen, restrict, mapOf("send_polls" to false), 3600)
    val again = open(carmen)
    group.act(carmen, again.details, org.tgas.nativeui.TGMemberAction.RESTRICT)
    val current = sheet(group) as org.tgas.nativeui.TGCommunitySheet.Restrict
    val kept = group.saveRestriction(carmen, current, emptyMap(), "current")
    val after = open(carmen)
    val drift = kotlin.math.abs((after.details.until ?: 0L) - (again.details.until ?: 0L))
    group.act(carmen, after.details, org.tgas.nativeui.TGMemberAction.UNRESTRICT)
    val freed = confirm(group)
    val free = open(carmen).details
    // Bruno: banned for a day, then unbanned (out of the group)
    group.act(bruno, open(bruno).details, org.tgas.nativeui.TGMemberAction.BAN)
    val ban = sheet(group) as org.tgas.nativeui.TGCommunitySheet.Restrict
    val banned = group.saveRestriction(bruno, ban, emptyMap(), 86400)
    val out = open(bruno)
    group.act(bruno, out.details, org.tgas.nativeui.TGMemberAction.UNBAN)
    val unbanned = confirm(group)
    // Luis: nothing changed, then a right off and a new title
    val luisSheet = open(luis)
    group.act(luis, luisSheet.details, org.tgas.nativeui.TGMemberAction.ADMIN)
    val admin = sheet(group) as org.tgas.nativeui.TGCommunitySheet.Admin
    val rights = admin.details.adminRows(store::t)
    val same = group.saveAdmin(luis, admin.details, emptyMap(), luis.rank)
    val titledAdmin = group.saveAdmin(luis, admin.details, mapOf("pin_messages" to false), "Diseño")
    val luisAfter = open(luis).details
    // Where the account manages nothing, a member opens their profile
    group.member(carmen, manages = false)
    val profile = (group.state.value.open as? org.tgas.nativeui.TGCommunityOpen.Profile)?.chat?.id
    group.opened()
    report.put("member_actions", JSONObject()
        .put("durations", JSONArray(durations)).put("hour", hour)
        .put("current", "${current.durations.first().value}|${current.durations.first().chosen}|${current.durations.size}")
        .put("kept", "$kept|${drift <= 2}|${after.details.role}|${after.details.permissions.filter { !it.on }.map { it.key }}")
        .put("freed", freed).put("free", "${free.role}|${free.until}")
        .put("ban", "${ban.action}|${ban.durations.size}|$banned|${out.details.role}|${out.actions.joinToString(",") { it.name }}")
        .put("unbanned", unbanned)
        .put("admin", "${rights.size}|${rights.all { it.grantable }}|$same|$titledAdmin|${luisAfter.rank}|" +
            luisAfter.adminRights.filter { !it.on }.map { it.key })
        .put("profile", profile).put("changed", changed))

    // The channel: its members' sheet, and its linked discussion group unlinked, a basic group asked, linked back
    val newsMembers = org.tgas.nativeui.TGMembers(store, newsId, news.memberTabs)
    newsMembers.reload(0)
    val subscribers = page(newsMembers)
    channel.member(subscribers.items!!.first { it.id == 730L }, news.managesMembers)
    val subscriber = (sheet(channel) as org.tgas.nativeui.TGCommunitySheet.Member).actions.joinToString(",") { it.name }
    channel.manage(news)
    channel.choose(org.tgas.nativeui.TGCommunityAction.LINKED)
    val linked = (sheet(channel) as org.tgas.nativeui.TGCommunitySheet.Discussion).data
    channel.askLink(linked, null)
    val unlink = confirm(channel)
    channel.choose(org.tgas.nativeui.TGCommunityAction.LINKED)
    val unlinked = (sheet(channel) as org.tgas.nativeui.TGCommunitySheet.Discussion).data
    channel.askLink(unlinked, unlinked.groups.first { it.basic })
    val basic = (sheet(channel) as org.tgas.nativeui.TGCommunitySheet.Confirm).let { "${it.text}|${it.danger}" }
    channel.dismiss()
    channel.askLink(unlinked, unlinked.groups.first { it.id == linked.existing })
    val relink = confirm(channel)
    channel.choose(org.tgas.nativeui.TGCommunityAction.LINKED)
    val relinked = (sheet(channel) as org.tgas.nativeui.TGCommunitySheet.Discussion).data
    channel.openLinked(relinked)
    val opened = (channel.state.value.open as? org.tgas.nativeui.TGCommunityOpen.Chat)?.chat
    channel.opened()
    report.put("linked_chats", JSONObject()
        .put("subscriber", subscriber).put("before", "${linked.linked}|${linked.existing}|${linked.others.map { it.name }}")
        .put("unlink", unlink).put("unlinked", "${unlinked.existing}|${unlinked.others.size}").put("basic", basic)
        .put("relink", relink).put("relinked", relinked.existing).put("opened", "${opened?.id}|${opened?.name}|${opened?.kind}"))
}
'''


class WindowPreview(unittest.IsolatedAsyncioTestCase):
    async def test_companion_export_reaches_only_the_unlocked_main_window(self):
        core = preview.PreviewCore('companion-test')
        core.command('ready')
        main, window = asyncio.Queue(), asyncio.Queue()
        window.window_account = core.account
        core.subscribers.update((main, window))
        core.command('export_watch')
        event = json.loads(main.get_nowait())
        self.assertEqual((event['type'], event['data']['peer'], event['data']['source']),
                         ('companion_export_request', 201, 'apple_watch'))
        self.assertTrue(window.empty())
        core.command('lock')
        for queue in (main, window):
            self.assertEqual(json.loads(queue.get_nowait())['type'], 'lock')
        core.command('export_tv')
        self.assertTrue(main.empty() and window.empty())

    async def test_switching_accounts_separates_windows_and_their_drafts(self):
        core = preview.PreviewCore('window-test')
        core.command('ready')
        owner = {'account': 'account', 'peer': 203}
        self.assertEqual(await core.call('system_window', owner), {'opened': False})
        initial = await core.call('window_open', owner)
        self.assertEqual(initial['draft']['text'], initial['chat']['draft'])
        self.assertTrue(initial['draft']['text'])
        await core.call('draft', {**owner, 'text': 'Para Carmen', 'reply': 32})
        await core.call('appearance', {'account': 'account', 'values': {'windows': [
            {'peer': 203, 'x': 25, 'minimized': True}]}})
        await core.call('account_select', {'key': 'work'})
        self.assertEqual(core.appearance_record()['windows'], [])
        self.assertEqual((await core.call('window_open', {**owner, 'account': 'work'}))['draft']['text'], '')
        self.assertIsNone((await core.call('state', {'window_account': 'account'}))['account'])
        with self.assertRaisesRegex(ValueError, 'account changed'):
            await core.call('window_send', {**owner, 'text': 'Viejo'})
        await core.call('account_select', {'key': 'account'})
        self.assertTrue(core.appearance_record()['windows'][0]['minimized'])
        draft = (await core.call('window_open', owner))['draft']
        self.assertEqual((draft['text'], draft['reply']), ('Para Carmen', 32))


KOTLIN_RECONNECT = r'''
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.first
import org.json.JSONObject
import org.tgas.nativeui.*

fun main(args: Array<String>) = runBlocking {
    val scope = CoroutineScope(coroutineContext + SupervisorJob())
    val client = TGClient(args[0].toInt(), "first")
    val scoped = client.forAccount("account")
    val store = TGStore(client, scope)
    val next = args[1].toInt()
    suspend fun signal(name: String) = client.call(name, emptyMap())
    try {
        withTimeout(10_000) {
            store.start()
            val original = store.state.first { it.started && it.account == "account" }
            store.chats.state.first { it.loaded && it.folders.isNotEmpty() }
            store.chats.selectFolder(2)
            store.conversation.open(201)
            val chat = store.conversation.state.first { !it.loading && it.messages.isNotEmpty() }
            store.conversation.edited("texto 🚀")
            store.folderLink.value = "test"

            // Even a reply already in flight must not be adopted after the port changes.
            // 5.1: a reply from the previous server ends as ServerChanged, an ordinary failure, not a cancellation.
            val late = async { runCatching { signal("hold") }.exceptionOrNull() }
            val window = launch { store.windows.open(store.chats.state.value.chat(203)!!) }
            signal("started")
            val pending = store.windows.state.value.items.single()
            check(pending.busy)
            store.reconnect(next, "second")
            store.state.first { it.version == "second" }
            store.chats.state.first { it.chat(201)?.name == "actualizado" }
            check(store.chats.state.value.folder == 2L)
            check(store.state.value.revision == original.revision)
            check(store.state.value.resourceKey !== original.resourceKey)
            val kept = store.conversation.state.value
            check(kept.peer == 201L && kept.messages == chat.messages && kept.composerText == "texto 🚀")
            check(store.folderLink.value == "test")
            check(scoped.forAccount("work") === scoped)
            check(scoped.resource("/media", emptyMap()) ==
                "http://127.0.0.1:$next/media?t=second&window_account=account")
            check((scoped.api.state() as JSONObject).getString("version") == "second")
            signal("release")
            late.join()
            window.join()
            val recovered = store.windows.state.first { it.items.singleOrNull()?.opened == true }.items.single()
            check(!recovered.busy && recovered.token == pending.token && recovered.peer == 203L)
            check(late.await() is TGClientError.ServerChanged && !store.state.value.locked)
            store.state.first { it.connection == "new-events" }

            // Only an unfinished open may be repeated, with its preview flag and input intact.
            store.conversation.previewNext = 202L
            store.conversation.open(202)
            signal("opening")
            store.conversation.edited("a medio abrir")
            store.reconnect(next, "resumed")
            val resumed = store.conversation.state.first { it.peer == 202L && !it.loading }
            check(resumed.preview && resumed.messages.isNotEmpty() && resumed.composerText == "a medio abrir")

            // The core accepted the message but its delivery event fell between listeners.
            store.conversation.endPreview()
            store.conversation.state.first { !it.preview }
            val sending = launch { store.conversation.submit() }
            store.windows.edit(203, "desde la ventana")
            val sendingWindow = launch { store.windows.send(203) }
            store.conversation.state.first { it.pending.isNotEmpty() }
            signal("accepted")
            val replacement = args[2].toInt()
            store.reconnect(replacement, "sent")
            store.state.first { it.version == "sent" }
            // A window skips the refresh while it still awaits its callOnce response.
            store.synchronize(reconnecting = true)
            signal("finish_send")
            sending.join()
            sendingWindow.join()
            val delivered = store.conversation.state.first { it.pending.isEmpty() }
            check(delivered.messages.count { it.text == "a medio abrir" } == 1 && delivered.composerText.isEmpty())
            val confirmed = store.windows.state.first { state ->
                state.items.singleOrNull()?.let { !it.sending && it.draft.text.isEmpty() &&
                    it.messages.count { m -> m.text == "desde la ventana" } == 1 } == true
            }
            check(confirmed.items.single().token == pending.token)

            // The very first outbox event may also be lost. There is no local bubble to rely on.
            store.conversation.edited("sin eco")
            val silent = launch { store.conversation.submit() }
            // An unresponsive state endpoint must not leave the previous account on screen
            // until the transport's read timeout. Release it only after the store hides the UI.
            signal("stall")
            store.reconnect(replacement, "checking")
            signal("checking_started")
            // 5.1: the screens stay composed under the opaque cover (`verifying`) instead of being thrown away.
            withTimeout(3_000) { store.state.first { !it.started || it.verifying } }
            signal("checked")
            silent.join()
            store.state.first { it.started && !it.verifying && it.version == "checking" }
            val restored = store.conversation.state.first { state -> state.messages.count { it.text == "sin eco" } == 1 }
            check(restored.peer == 202L && restored.pending.isEmpty() && restored.composerText.isEmpty())

            // Same port, new token, different owner. A scoped client cannot follow that owner.
            signal("rotate")
            store.reconnect(replacement, "third")
            val blocked = runCatching { signal("wrong_owner") }.exceptionOrNull()
            check(blocked is TGClientError.Refused && blocked.status == 403)
            store.state.first { it.account == "work" }
            check(store.conversation.state.value.peer == null && store.folderLink.value == null)
            check(store.windows.state.value.items.isEmpty())
            check(store.chats.state.value.account == "work")
            check((scoped.api.state() as JSONObject).isNull("account"))
            signal("lock")
            store.state.first { it.locked }
            check(store.chats.state.value.account == null && store.chats.state.value.chats.isEmpty())

            // A stalled event subscription and failed first snapshots cannot expose the old owner.
            store.reconnect(args[0].toInt(), "last")
            store.state.first { !it.started || it.verifying }
            val locked = store.state.first { it.started && !it.verifying && it.version == "last" }
            check(locked.locked && locked.account == null && store.chats.state.value.chats.isEmpty())
        }
    } finally {
        store.stop()
        scope.cancel()
    }
}
'''


class AndroidStore(unittest.IsolatedAsyncioTestCase):
    async def compile_store(self, folder, program):
        main = Path(folder) / 'Main.kt'
        main.write_text(program, 'utf-8')
        # The store holds this value, but its source file also hosts the Compose
        # screen. Compile the actual declaration for the headless JVM test.
        qr = Path(folder) / 'QRRequest.kt'
        request = next(line for line in (STORE.parent / 'TGQRCode.kt').read_text('utf-8').splitlines()
                       if line.startswith('data class TGQRRequest('))
        qr.write_text('package org.tgas.nativeui\nimport java.util.UUID\n' + request + '\n', 'utf-8')
        # The reaction list's data class is also in a Compose file (4.3).
        reactor = Path(folder) / 'TGReactor.kt'
        screen = (STORE.parent / 'TGReactors.kt').read_text('utf-8')
        model = screen[screen.index('data class TGReactor('):screen.index('/** When someone reacted')]
        reactor.write_text('package org.tgas.nativeui\nimport org.json.JSONObject\n' + model, 'utf-8')
        # Compile the actual chat search model with Kotlin delegates in place of Compose invalidation.
        finder = Path(folder) / 'TGChatFinder.kt'
        screen = (STORE.parent / 'TGChatSearch.kt').read_text('utf-8')
        model = screen[screen.index('import kotlinx.coroutines.CancellationException'):screen.index('/** 5.1.1: whether this chat')]
        finder.write_text('package org.tgas.nativeui\n' + model + '''
private fun <T> mutableStateOf(value: T) = kotlin.properties.Delegates.observable(value) { _, _, _ -> }
private fun mutableIntStateOf(value: Int) = mutableStateOf(value)
''', 'utf-8')
        # Both call history layouts use the chat list clock, which lives beside Compose views.
        clock = Path(folder) / 'TGChatTime.kt'
        screen = (STORE.parent / 'TGChatList.kt').read_text('utf-8')
        start = screen.index('object TGChatTime {')
        model = screen[start:screen.index('\n}', start) + 2]
        clock.write_text('package org.tgas.nativeui\nimport java.util.*\nimport java.text.SimpleDateFormat\n' + model, 'utf-8')
        sources = (STORE, CHATS, CONVERSATION, finder, clock, DOWNLOADS, CONTACTS, SHARE, ATTACH, FORUM, STICKERS,
                   RICH_TEXT, SECRET, WALLPAPERS, COMMUNITY, SETTINGS, SETTINGS_ACCOUNT,
                   SETTINGS_AUTO_SAVE, SETTINGS_EXCEPTIONS, DEVICES,
                   SETTINGS_LOOK, SETTINGS.with_name('TGMenuCatalog.kt'), SETTINGS.with_name('TGSplitSections.kt'), STORIES, NEWS, CALLS, NOTICES, WINDOWS, qr, reactor, main)
        return await asyncio.to_thread(native.build_kotlin, Path(folder) / 'classes', sources)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Kotlin compiler not in the Gradle cache')
    async def test_store_reconnects_without_reopening_the_conversation(self):
        old, new = preview.PreviewCore('first'), preview.PreviewCore('second')
        old.command('ready')
        new.command('ready')
        started, loading_window, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        closed, opening, finish = asyncio.Event(), asyncio.Event(), asyncio.Event()
        stalled = asyncio.Event()
        delivered, window_delivered, finish_send = asyncio.Event(), asyncio.Event(), asyncio.Event()
        checking, checked = asyncio.Event(), asyncio.Event()
        no_echo = asyncio.Event()
        failures = 0
        previous, current = old.call, new.call
        requests = []
        emit = new.emit

        def drop_delivery(kind, data):
            if kind == 'outbox' and new.token == 'sent':
                return
            if kind == 'message' and data['message']['text'] == 'sin eco':
                no_echo.set()
                return
            if kind == 'outbox' and new.token == 'resumed' and not new.outbox.get(202):
                return
            if kind == 'message' and data['message']['text'] == 'a medio abrir':
                delivered.set()
                return
            if kind == 'message' and data['message']['text'] == 'desde la ventana':
                window_delivered.set()
                return
            emit(kind, data)

        new.emit = drop_delivery

        async def first(name, params):
            nonlocal failures
            if name == 'state' and old.token == 'last':
                if failures < 3:
                    failures += 1
                    raise ValueError('restarting')
                return dict(await previous(name, params), version='last')
            if name in ('hold', 'window_open'):
                (started if name == 'hold' else loading_window).set()
                await release.wait()
                return 'late'
            if name == 'started':
                await started.wait()
                await loading_window.wait()
                return True
            return await previous(name, params)

        async def second(name, params):
            if name == 'stall':
                await no_echo.wait()
                new.token = 'checking'
                return True
            if name == 'state' and new.token == 'checking':
                checking.set()
                await checked.wait()
            if name == 'checking_started':
                await checking.wait()
                return True
            if name == 'checked':
                checked.set()
                return True
            if name == 'release':
                old.command('lock')
                release.set()
                new.emit('connection', 'new-events')
                return True
            if name == 'opening':
                await closed.wait()
                await opening.wait()
                new.token = 'resumed'
                return True
            if name == 'rotate':
                new.account, new.token = 'work', 'third'
                return True
            if name in ('send', 'window_send'):
                requests.append((name, params['peer'], params['text']))
                sent = await current(name, params)
                await (checked if params['text'] == 'sin eco' else finish_send).wait()
                return sent
            if name == 'accepted':
                await delivered.wait()
                await window_delivered.wait()
                new.token = 'sent'
                return True
            if name == 'finish_send':
                finish_send.set()
                return True
            if name == 'lock':
                old.token = 'last'
                new.command('lock')
                return True
            if name in ('open', 'close', 'hold', 'wrong_owner'):
                requests.append((name, params.get('peer'), params.get('read')))
            if name == 'close':
                closed.set()
            if name == 'draft' and params['account'] != new.account:
                requests.append(('wrong_owner', params.get('peer'), None))
            if name == 'open' and params['peer'] == 202:
                if new.token == 'second':
                    opening.set()
                    await finish.wait()
                    return {'messages': []}
                finish.set()
            answer = await current(name, params)
            if name == 'state':
                return dict(answer, version=new.token)
            if name == 'chats':
                return [dict(row, name='actualizado') if row['id'] == 201 else row for row in answer]
            return answer

        old.call, new.call = first, second
        servers = Server(old), Server(new), Server(new)
        events = servers[0].events

        async def hold_events(writer, headers, query):
            if old.token == 'last':
                await stalled.wait()
                return
            await events(writer, headers, query)

        servers[0].events = hold_events
        with tempfile.TemporaryDirectory() as folder:
            classpath = await self.compile_store(folder, KOTLIN_RECONNECT)
            try:
                ports = [str(await server.start()) for server in servers]
                process = await asyncio.create_subprocess_exec(
                    native.kotlin_toolchain()[0], '-cp', classpath, 'MainKt', *ports,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                _, err = await asyncio.wait_for(process.communicate(), 25)
            finally:
                release.set()
                finish.set()
                finish_send.set()
                checked.set()
                stalled.set()
                for server in servers:
                    server.server.close()
        self.assertEqual(process.returncode, 0, err.decode())
        self.assertCountEqual(requests, [('close', 201, None), ('open', 202, False), ('open', 202, False),
                                         ('send', 202, 'a medio abrir'), ('open', 202, True),
                                         ('window_send', 203, 'desde la ventana'),
                                         ('send', 202, 'sin eco'), ('open', 202, True)])

    @unittest.skipUnless(native.kotlin_toolchain(), 'Kotlin compiler not in the Gradle cache')
    async def test_store_signs_in_against_the_server(self):
        with tempfile.TemporaryDirectory() as folder:
            classpath = await self.compile_store(folder, KOTLIN_MAIN)
            core = preview.PreviewCore('store-test')
            # A slow close must finish before the same peer can be reopened.
            # Otherwise the real core can clear the newly opened chat, even
            # when the two photos eventually return through a draft event.
            call = core.call
            ordering = []
            ad_seen = asyncio.Event()
            chat_batch = asyncio.Event()
            first_batch = []
            recovered, openings, reads = [], [], []
            started, release = asyncio.Event(), asyncio.Event()

            async def delay_close(name, params):
                if name == 'test_cache_started':
                    await asyncio.wait_for(started.wait(), 4)
                    return True
                if name == 'test_cache_release':
                    release.set()
                    return True
                peer = params.get('peer')
                if peer in range(700011, 700016) and name in ('open', 'read', 'history_cached', 'pinned', 'context'):
                    if name == 'pinned':
                        return []
                    if name == 'read':
                        reads.append(peer)
                        return len(reads) == 2
                    self.assertEqual(params['account'], 'account')
                    if name == 'context':
                        return [{'id': 5, 'text': 'older'}]
                    if name == 'open':
                        openings.append((name, peer, params.get('read', True)))
                        return {'peer': peer, 'messages': [], 'draft': {'text': 'borrador'}}
                    recovered.append(peer)
                    if peer == 700013:
                        started.set()
                        await asyncio.wait_for(release.wait(), 4)
                    if peer == 700015:
                        return None
                    rows = [] if peer == 700014 else [{'id': 91, 'text': 'A\u0085B\u2028C\u2029🥝'}]
                    return {'peer': peer, 'messages': rows}

                if name == 'translate' and params.get('chat') and params.get('peer') == 208:
                    first = not chat_batch.is_set()
                    if first:
                        first_batch.extend(params['ids'])
                        chat_batch.set()
                        await asyncio.sleep(.6)  # finish after scope changes
                    return {str(i): {'text': 'stale' if first else 'translated'} for i in params['ids']}
                if name == 'test_chat_batch':
                    await asyncio.wait_for(chat_batch.wait(), 10)
                    return first_batch
                if name == 'global_page' and params.get('query') == 'de' and params.get('scope') == 'users':
                    if params.get('offset') == 'expired':
                        raise ValueError('Invalid search cursor.')
                    if params.get('offset') == '10':
                        return {**await call(name, params), 'next': 'expired'}
                if name == 'test_ad_seen':
                    return await asyncio.wait_for(ad_seen.wait(), 10)
                if name == 'chats' and core.stage == 'loading':
                    return core.chats
                if name == 'story_live':
                    self.assertEqual(params.get('account'), core.account)
                    self.assertEqual(params.get('action'), 'watch')
                    self.assertEqual(params.get('options'), {'peer': 201, 'id': 89})
                    core.group_call_action(dict(action='join', peer=201))
                    core.group_call.update(view_only=True, muted=True, video=False, can_share_screen=False)
                    return {'group': dict(core.group_call)}
                if name in ('calls', 'call_link', 'call_history_delete'):
                    self.assertEqual(params.get('account'), core.account)
                    if name == 'call_link':
                        if params['action'] == 'create':
                            return {'link': 'https://t.me/call/synthetic-call', 'token': 'synthetic-token', 'matrix': []}
                        self.assertEqual(params.get('token'), 'synthetic-token')
                        if params['action'] == 'join':
                            return core.group_call_action(dict(action='conference', peer=201))
                        self.assertEqual(params['action'], 'revoke')
                        return True
                    if name == 'call_history_delete':
                        if params.get('clear'):
                            self.assertNotIn('peer', params)
                            self.assertNotIn('ids', params)
                            self.assertIs(params.get('everyone'), True)
                            core.call_history.clear()
                        else:
                            self.assertIs(params.get('everyone'), False)
                            self.assertEqual(params.get('peer'), 202)
                            self.assertEqual(params.get('ids'), [5001])
                            core.call_history[:] = [row for row in core.call_history if row['id'] not in params['ids']]
                        return True
                if name == 'close' and 'peer' not in params:
                    self.assertEqual(params.get('account'), core.account)
                    ordering.append('release')
                    await asyncio.sleep(.075)
                    ordering.append('released')
                if name == 'open' and params.get('peer') == 202 and params.get('read') is False:
                    ordering.append('peek')
                if str(params.get('peer')) == '201' and name in ('close', 'open'):
                    if name == 'close':
                        ordering.append('closing')
                        await asyncio.sleep(.05)
                    ordering.append(name)
                result = await call(name, params)
                if name == 'news_ad_event' and params.get('clicked') is False:
                    ad_seen.set()
                return result

            core.call = delay_close
            core.story_call = AsyncMock(wraps=core.story_call)
            core.news_call = AsyncMock(wraps=core.news_call)
            server = Server(core)
            port = await server.start()
            try:
                process = await asyncio.create_subprocess_exec(
                    native.kotlin_toolchain()[0], '-cp', classpath, 'MainKt', str(port), core.token,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                lines = []

                async def talk():
                    while line := await process.stdout.readline():
                        text = line.decode().strip()
                        if text.startswith('ASK test_cache_'):
                            command = text.split('test_cache_', 1)[1]
                            core.account = 'work' if command == 'work' else 'account'
                            core.locked = False
                            core.error = ''
                            core.stage = 'error' if command == 'error' else 'loading'
                            core.emit('stage', dict(core.snapshot(), cached_chats=command != 'revoked'))
                        elif text.startswith('ASK '):
                            core.command(text[4:])
                        else:
                            lines.append(text)
                    return await process.stderr.read()

                err = await asyncio.wait_for(talk(), 180)
                await process.wait()
            finally:
                server.server.close()
        self.assertEqual(process.returncode, 0, err.decode())
        self.assertEqual(openings, [('open', 700011, False)] * 2 +
                         [('open', peer, True) for peer in range(700012, 700016)])
        self.assertEqual(reads, [700011, 700011])
        self.assertEqual(recovered, list(range(700011, 700016)))
        self.assertIn('closing close open', ' '.join(ordering))
        self.assertIn('peek release released peek release released open', ' '.join(ordering))
        self.assertNotIn('closing open', ' '.join(ordering))
        report = json.loads(lines[-1])
        self.assertEqual(report['restored_window_draft'], 'borrador de Bruno')
        self.assertEqual(report['compose_ai_draft'], '[CA] hola 🚀🚀')
        self.assertTrue(report['windows_main_unchanged'])
        self.assertEqual(report['windows_locked'], 0)
        self.assertEqual(report['start'], 'phone')
        self.assertTrue(report['translated'])
        self.assertEqual(report['accounts'], ['Personal', '+34 600 000 002'])
        self.assertTrue(report['ask'])
        self.assertEqual(report['look'], '#bdffcd')
        self.assertEqual(report['qr']['stage'], 'qr')
        self.assertTrue(report['qr']['square'])
        self.assertGreater(report['qr']['size'], 20)
        self.assertEqual(report['after_qr'], 'phone')
        self.assertEqual(report['phone'], 'code')
        self.assertEqual(report['wrong_code'], {'failure': True, 'stage': 'code'})
        self.assertEqual(report['code'], 'password')
        self.assertEqual(report['ready'], {'account': 'account', 'current': 'Personal'})
        # the wrong code; sent, edited, sent; a channel by username; a contact saved; pinned, unpinned; a channel
        # that refuses, forwarded, contact cards, saved to Saved Messages; files sent, a voice message sent;
        # a topic created, pinned, written to and deleted
        # a topic created, pinned, written to and deleted; a poll sent, a quiz refused, a checklist, an article
        # and a card; sent without sound, for the past (refused), for later twice, sent now and deleted; a
        # message reported; (phase 3i) a formatted message sent; (phase 3j) a bot's button refused, a comment sent;
        # (phase 3k) a secret chat refused with a channel, then started, its timer, a new key and the notice;
        # (phase 3l) a chat background applied
        self.assertEqual(report['haptics'][:42], ['ERROR', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'ERROR', 'SUCCESS',
                                             'SUCCESS', 'SUCCESS', 'ERROR', 'SUCCESS', 'SUCCESS', 'SUCCESS',
                                             'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS',
                                             'SUCCESS', 'ERROR', 'SUCCESS', 'SUCCESS', 'SUCCESS',
                                             'SUCCESS', 'ERROR', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS',
                                             'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'ERROR', 'SUCCESS',
                                             'ERROR', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS', 'SUCCESS'])
        # phase 2a: the chat list
        self.assertEqual(report['list']['count'], 12)
        self.assertEqual(report['list']['pinned'], [900, 201, -1001000000301])
        self.assertEqual(report['list']['folders'], ['Personal', 'Trabajo'])
        self.assertEqual(report['list']['initials'], 'AG')
        self.assertEqual(report['list']['palette'], [900 % 7, 201 % 7, 1000000301 % 7, 202 % 7])
        self.assertEqual(report['folder'], [201, 900, 202, 203, 205, 206])  # the folder's own pin first
        self.assertEqual(report['filter'], [201])
        self.assertEqual(report['global'], {'chats': 1, 'messages': 7})  # every matching «mañana»
        self.assertFalse(report['read'])
        self.assertEqual(report['archived'][0], 205)
        self.assertEqual(report['moved'], [-1001000000301, 900, 201])
        self.assertEqual(report['message'], 202)
        self.assertTrue(report['typing'])
        # phase 2b: the open chat
        self.assertEqual(report['opened']['count'], 30)
        self.assertEqual(report['opened']['last'], '¿Quedamos mañana a las 10?')
        self.assertEqual(report['opened']['status'], 'en línea')
        self.assertEqual(report['opened']['photo'], 'La terraza')  # the first picture of the page
        self.assertEqual(report['older'], {'count': 60, 'sorted': True})
        self.assertEqual(report['pending'], 'Hola desde Kotlin')
        self.assertEqual(report['sent'], {'reply': 1079, 'composer': '', 'out': True})
        self.assertTrue(report['seen'])
        self.assertEqual(report['reacted'], ['🔥'])
        self.assertEqual(report['editing'], 'Hola desde Kotlin')
        self.assertEqual(report['edited'], 'Hola, editado')
        self.assertEqual(report['deleted'], 60)
        self.assertEqual(report['draft'], 'Un borrador')
        self.assertEqual(report['draft_in_list'], 'Un borrador')
        self.assertEqual(report['raced'], {'composer': '', 'draft': '', 'listed': ''})
        self.assertEqual(core.draft_record(201)['text'], '')  # not kept as a draft after it went
        self.assertTrue(report['closed'])
        self.assertEqual(report['download'], {'name': 'presupuesto.pdf', 'showing': True, 'amount': '48 KB / 48 KB · 100%',
                                              'label': 'Descarga completada', 'latest': True})
        self.assertEqual(report['dismissed'], 0)
        self.assertFalse(report['quiet'])
        # phase 3b: contacts
        self.assertEqual(report['contacts'], {'count': 11, 'first': 'Ana García', 'detail': '@ana · en línea', 'search': [203]})
        self.assertEqual(report['choose'], {'selection': 0, 'told': True})
        self.assertEqual(report['group'], {'people': [202, 208], 'created': True, 'opening': 'Viaje', 'selection': True,
                                           'missing': True})  # in the list's order; Hugo (208) could not be invited
        self.assertEqual(report['channel_refused'], {'ok': False, 'told': True})
        self.assertEqual(report['person'], {'ok': True, 'profile': True})
        self.assertEqual(report['saved'], {'ok': True, 'opening': 'Nuevo Contacto', 'listed': 1})
        self.assertEqual(report["uncontacted"], 11)  # one added, Carmen gone
        # phase 3c: pinned messages, going to a message, several at once, forwarding and contact cards
        self.assertEqual(report['pinned'], [1012])
        self.assertTrue(report['pin'])
        self.assertEqual(report['unpin'], [1012])
        self.assertEqual(report['jump'], {'detached': True, 'first': 1002, 'last': 1022, 'start': False})
        self.assertEqual(report['near'], {'focus': 1015, 'detached': True, 'count': 21})
        self.assertEqual(report['latest'], {'count': 30, 'focus': True, 'newest': True})
        self.assertEqual(report['selected'], {'ids': True, 'forwards': True, 'protected': False, 'transcript': 2})
        self.assertEqual(report['link'], ['https://www.ejemplo.com/a', 'https://t.me/tgas', ''])
        self.assertEqual(report['candidates'], {'many': True, 'found': [202], 'self': [900]})
        self.assertEqual(report['refused'], {'sent': False, 'problem': True, 'open': True})
        self.assertEqual(report['forwarded'], {'sent': True, 'closed': True, 'told': True, 'arrived': True})
        self.assertEqual(report['topics'], {'forum': True, 'sent': False, 'titles': ['General', 'Avisos'], 'more': True})
        self.assertEqual(report['more_topics'], {'count': 5, 'more': False})
        self.assertEqual(report['topic_search'], ['Viajes'])
        self.assertEqual(report['cards'], {'sent': True, 'told': True, 'closed': True})
        self.assertEqual(report['save_to_saved'], {'ok': True, 'told': True})
        self.assertEqual(report['delete_many'], {'ok': True, 'selection': True, 'gone': True, 'all': True})
        self.assertTrue(report['sharing_locked'])
        # phase 3d: attachments and voice messages
        self.assertEqual(report['attached'], {'ok': True, 'name': 'foto.png', 'photo': True, 'quality': 'sd', 'can': True})
        self.assertEqual(report['as_file'], {'names': ['foto.png', 'documento.pdf'], 'quality': 'original', 'room': 98})
        self.assertEqual(report['draft_files'], {'names': ['foto.png', 'documento.pdf'], 'quality': 'hd'})
        self.assertEqual(report['removed'], ['foto.png'])
        self.assertEqual(report['sending_files'], {'ok': True, 'text': 'Con pie', 'left': 0, 'composer': ''})
        self.assertEqual(report['sent_files'], {'caption': 'Con pie', 'out': True, 'visual': True})
        self.assertEqual(report['voice'], {'phase': 'RECORDING', 'level': True})
        self.assertEqual(report['voice_stopped'], {'sent': False, 'phase': 'RECORDED', 'clock': True})
        self.assertEqual(report['voice_sent'], {'ok': True, 'kind': 'audio', 'duration': True})
        self.assertEqual(report['voice_again'], 'RECORDING')
        # phase 3e: forums and topics
        self.assertEqual(report['forum_list'], {'titles': ['General', 'Avisos', 'Solo lectura'], 'more': True, 'create': True,
                                                'is_forum': True, 'closed': ['Tema cerrado']})
        self.assertEqual(report['forum_more'], {'count': 6, 'more': False})
        self.assertEqual(report['forum_elsewhere'], {'title': 'Compras', 'count': 5})
        self.assertEqual(report['forum_search'], ['Fotos'])
        self.assertEqual(report['topic_created'], ['General', 'Recetas', 'Avisos'])
        self.assertEqual(report['topic_pinned'], ['General', 'Avisos', 'Recetas'])
        self.assertEqual(report['topic_open'], {'first': 30, 'start': False, 'all': 40, 'only': True, 'write': True})
        self.assertEqual(report['topic_sent'], {'ok': True, 'topic': True, 'out': True})
        self.assertEqual(report['topic_other'], {'composer': '', 'pinned': True, 'only': True})
        self.assertEqual(report['topic_draft'], 'Borrador del tema')
        self.assertFalse(report['topic_closed'])
        self.assertEqual(report['topic_gone'], {'ok': True, 'write': False, 'listed': ['General', 'Avisos', 'Solo lectura']})
        self.assertEqual(report['forum_found'], {'known': True, 'closed': True})
        # phase 3f: polls, checklists, articles, contact cards, and sending without sound or later
        self.assertEqual(report['polls'], {'question': '¿Qué diseño usas más?', 'results': False, 'creator': True, 'hidden': True})
        self.assertEqual(report['voted'], {'ok': True, 'total': 6, 'results': True, 'share': 50})
        self.assertEqual(report['retracted'], {'total': 5, 'results': False})
        self.assertEqual(report['quiz'], {'correct': ['2013'], 'solution': 'Telegram salió en agosto de 2013.'})
        self.assertEqual(report['poll_closed'], {'ok': True, 'settled': True})
        self.assertEqual(report['poll_ready'], [False, True, False, True])
        self.assertEqual(report['own_poll'], {'ok': True, 'out': True, 'multiple': True, 'reply': True, 'used': True,
                                              'added': True, 'answers': ['Pizza', 'Pasta', 'Tacos']})
        self.assertEqual(report['poll_refused'], {'ok': False, 'told': True})
        self.assertEqual(report['composed'], {'ok': [True, True, True], 'checklist': 'Compra\n☐ pan\n☐ leche',
                                              'contact': 'Contact\nMarta\n+34600000999',
                                              'article': ['# Notas\n\nTexto de prueba', 0]})
        self.assertEqual(report['compose_empty'], [False, False])
        sent = [item for item in core.history(-1001000000301) if item.get('kind') in ('poll', 'article') and item.get('out')
                and item.get('id', 0) > 5000]
        self.assertEqual(sent[0]['poll']['_sent'], {'anonymous': True, 'subscribers_only': False, 'countries': [],
                                                    'close_period': None})
        self.assertEqual(sent[1]['_options'], {'format': 'markdown', 'rtl': True, 'noautolink': False})
        self.assertEqual(core.silent, ['Sin sonido'])
        self.assertEqual(report['past'], {'ok': False, 'composer': 'Pasado'})
        self.assertEqual(report['scheduled'], {'ok': [True, True], 'told': True, 'composer': '',
                                               'bodies': ['Mañana', 'Pasado mañana'], 'when': True})
        self.assertEqual(report['scheduled_action'], {'left': ['Pasado mañana'], 'sent': True, 'none': 0, 'deleted': True})
        self.assertEqual(core.scheduled.get(-1001000000301), [])
        # phase 3g: the outbox and the message's tools
        self.assertEqual(report['outbox'], {'settled': True, 'error': 'Sin conexión', 'full': '¿Te llegó el presupuesto?',
                                            'written': True})
        self.assertEqual(report['outbox_done'], {'blank': False, 'edited': True, 'text': 'Te llamo a las 6', 'removed': True,
                                                 'left': True, 'retried': True, 'arrived': '¿Te llegó el presupuesto?'})
        self.assertEqual(core.outbox.get(208), [])
        tools = report['tools']
        self.assertEqual(tools['first'], tools['language'])
        self.assertEqual(tools['languages'], 24)
        self.assertEqual(tools['translated']['title'], 'Translation')
        self.assertTrue(tools['translated']['text'].startswith('[FR] '))
        self.assertEqual(tools['summary']['title'], 'Summarize with Telegram AI')
        self.assertTrue(tools['summary']['text'].endswith('(' + tools['language'] + ')'))
        self.assertEqual(tools['reasons'], ['Spam=01', 'Violencia=02', 'Otro motivo=03'])
        self.assertEqual(tools['title'], 'Denunciar')
        self.assertEqual(tools['comment'], {'option': '03', 'optional': False})
        self.assertEqual([tools['reported'], tools['told'], tools['closed'], tools['old']], [True, True, True, False])
        self.assertEqual(report['all_reactions'], {'count': len(preview.REACTIONS), 'first': '👍', 'id': True})
        read = report['read_time']
        self.assertRegex(read['user'], r'^✓✓ Read(?: today)? at \d\d:\d\d$')
        self.assertRegex(read['group'], r'^✓✓ Read(?: today)? at .+ \(3\)$')
        self.assertIs(read['unread'], False)
        self.assertIs(read['long_ago'], False)
        self.assertIs(read.get('edited'), True)
        self.assertEqual(report['transcribed'], {
            'first': 'Hola, te llamo en cinco minutos',
            'then': 'Hola, te llamo en cinco minutos y lo hablamos con calma.'})
        # phase 3h: stickers and custom emoji
        self.assertEqual(report['draft_emoji'], {'typed_before': 2, 'typed_after': 1, 'cut': 0,
                                                 'spans': [[2, 3, '8502', '😎']], 'placed': 3, 'gone': 0,
                                                 'custom': [True, False, False]})
        self.assertEqual(report['sticker_picker'], {'choices': ['Recent', 'Favourites', 'Gatos de oficina', 'Café y lunes'],
                                                    'recent': ['8003', '8101', '8001'], 'favourites': ['8104', '8002'],
                                                    'pack': ['😺', '😹', '😻', '🙀', '😿', '😾'], 'status': True})
        self.assertEqual(report['sticker_search'], {'choices': ['Results', 'Gatos de oficina'], 'more': True,
                                                    'next': ['8001', '8002', '8003', '8004', '8005', '8006'],
                                                    'more_after': False, 'cleared': True})
        self.assertEqual(report['emoji_picker'], {'custom': True, 'choices': ['RecentEmoji', 'Caritas', 'Corazones'],
                                                  'standard': ['😂', '❤️', '👍'], 'documents': ['8503', '8601']})
        self.assertEqual(report['sticker_sent'], {'ok': True, 'kind': 'sticker', 'reply': True, 'used': True})
        self.assertEqual(report['inserted'], {'text': 'Hola 😀', 'caret': 7, 'revision': True, 'focus': 2,
                                              'emoji': ['8501@7']})
        self.assertEqual(report['emoji_draft'], ['8501@7'])
        self.assertEqual(report['emoji_sent'], {'ok': True, 'left': 0})
        written = [item for item in core.history(201) if item.get('out') and item.get('text') == '👍Hola 😀!']
        self.assertEqual(written[-1]['custom_emojis'], [['8501', '😀']])
        self.assertEqual(core.recent_stickers[0], '8003')
        self.assertEqual(report['pack'], {'title': 'Perros felices', 'installed': False, 'documents': 3, 'archived': True,
                                          'saved': True, 'missing': True})
        self.assertEqual(report['custom_reactions'], {'custom': ['8508', '8602'], 'reacted': True})
        # phase 3i: formatting, links and «Buscar en el chat»
        self.assertEqual(report['links'], {
            'found': ['WEB:https://telegram.org/blog@5', 'MAIL:mailto:a@b.es@32', 'MENTION:noticiastec@40',
                      'HASHTAG:#TeleGraph@54', 'WEB:https://www.x.org@67'],
            'short': 0, 'browser': ['https://www.x.org', '-', '-', 'http://[::1]:80/a', '-']})
        self.assertEqual(report['draft_formats'], {'spans': [[7, 12, 'bold', '']], 'again': 0, 'typed': 9, 'moved': 0,
                                                   'cut': 0, 'cleared': [1, 0, 0], 'listed': '8-13:mundo:'})
        formats = report['message_formats']
        self.assertEqual(formats['styles'], ['bold', 'italic', 'code', 'strike', 'underline', 'spoiler', 'link'])
        self.assertEqual(formats['runs'], [
            'Recuerda: ||', 'mañana a las 10|bold|', ' en la ||', 'sala nueva|italic|', '. Código: ||', 'ABC-123|code|',
            '. ||', 'Ya no vale el de ayer.|strike|', ' ||', 'Sorpresa|underline|', ': ||', 'es su cumpleaños 🎂|spoiler|',
            '. Más en ||', 'la web||https://telegram.org', '.||'])
        self.assertIs(formats['ascii'], True)
        self.assertEqual(formats['quotes'], ['text:Te copio lo ', 'quote:La versión n', 'text:Vale, pues e',
                                             'collapsed:Notas de la '])
        self.assertEqual(formats['links'], ['Mira ||', 'https://telegram.org/blog||https://telegram.org/blog',
                                            ', escribe a ||', '@noticiastec||noticiastec', ' o busca ||',
                                            '#TeleGraph||#TeleGraph'])
        self.assertIs(formats['links_off'], True)
        self.assertEqual(report['formatting'], {'on': True, 'off': True, 'refused': False, 'told': True, 'taken': True,
                                                'nothing': False,
                                                'formats': ['bold:mundo:', 'link:Hola:https://telegram.org']})
        self.assertEqual(report['format_draft'], ['bold@8', 'link@3'])
        self.assertEqual(report['format_sent'], {'ok': True, 'left': 0, 'formats': ['bold@8-13', 'link@3-7']})
        written = [item for item in core.history(201) if item.get('out') and item.get('text') == '😀 Hola mundo']
        self.assertEqual(written[-1]['formats'], [[8, 13, 'bold', ''], [3, 7, 'link', 'https://telegram.org']])
        self.assertEqual(report['named'], {'channel': -1001000000302, 'nobody': True, 'told': 'No results.'})
        self.assertEqual(report['search'], {'words': ['La terraza'], 'tag': 1, 'none': 0, 'day': 1, 'in_day': True})
        # phase 3j: a bot's buttons, a channel post's comments, «Debate vinculado», clearing, deleting and leaving
        self.assertEqual(report['bot'], {
            'rows': ['callback,callback', 'url,copy', 'profile,phone', 'callback'], 'unsupported': ['Pagar con contraseña'],
            'madrid': 'Madrid: 18 °C y sol|false', 'edited': True, 'barcelona': 'Barcelona: 21 °C, nubes y claros|true',
            'copy': 'TG-4000', 'url': 'https://telegram.org', 'profile': 201, 'phone': 'This button needs the desktop app.',
            'refused': True, 'told': 'This button is no longer available.'})
        self.assertEqual(report['comments'], {
            'counts': [0, 1, 2, 3, 5, 12], 'waiting': True, 'peer': preview.DISCUSSION, 'first': True, 'forwarded': True,
            'page': 8, 'start': False, 'all': 12, 'threaded': True, 'sent': True, 'arrived': True, 'post': 13,
            'channel_draft': ''})
        self.assertEqual(report['comment_draft'], 'Borrador del hilo')
        comment = [item for item in core.history(preview.DISCUSSION) if item.get('text') == 'Un comentario']
        self.assertEqual(len(comment), 1)
        self.assertEqual(comment[0]['thread_root'], next(root for root, post in core.posts.items()
                                                         if post[0] == preview.CHANNEL))
        self.assertEqual(report['linked'], {'has_link': True, 'peer': preview.DISCUSSION,
                                            'name': 'Noticias de tecnología · Debate', 'none': True})
        self.assertEqual(report['endings'], {'labels': ['Delete chat', 'Leave', 'Leave', 'Cerrar chat secreto'], 'cleared': True,
                                             'emptied': True, 'deleted': True, 'left': True, 'rows': len(core.chats)})
        self.assertEqual(core.history(207), [])
        # phase 3k: secret chats and exporting a chat
        self.maxDiff = None
        self.assertEqual(report['secret'], {
            # phase 3s: a person's calls and a channel's voice chat lead the menu; phase 3t: a new window
            'tools': [['Call', 'Video call', 'Conference call', 'Notifications', '🔒 Start secret chat', 'Export chat',
                       'Open chat in new window', 'Chat background'],
                      ['Group call', 'Notifications', 'Export chat', 'Open chat in new window', 'Chat background'],
                      ['Notifications', '🔒 Encryption key and self-destruct', 'Open chat in new window', 'Chat background'],
                      ['Notifications', 'Export chat', 'Open chat in new window', 'Chat background']],
            'refused': True, 'refusal': report['secret']['refusal'] or 'nothing said',
            'name': '🔒 Ana García', 'kind': 'secret', 'listed': 1, 'emojis': 5, 'grid': 12, 'cells': True, 'hex': True,
            'user': 'Ana García', 'layer': True, 'timers': list(preview.SECRET_TTLS), 'timer': 3600, 'ttl': 3600,
            'units': ['-', '5 second', '1 minute', '90 second', '1 hour', '1 day', '2 day', '1 week'],
            'rekeyed': True, 'rekey_notice': 'Key rotation requested (PFS).', 'shot': True, 'shot_notice': 'Sent.',
            'no_export': True, 'closed': True, 'ended': True, 'gone': len(core.chats)})
        self.assertNotEqual(report['secret']['refusal'], 'Error')
        self.assertEqual(core.secrets, {})
        self.assertEqual(report['export'], {
            'options': '202|Bruno Díaz|true', 'too_small': False, 'unknown': False, 'started': True, 'working': True,
            'cancelled': True, 'stopped': 'Cancelled', 'dropped': True, 'fresh': True,
            'ready': '%d|0|0|true' % len(core.history(202)), 'status': 'Messages %d' % len(core.history(202)),
            'shared': True, 'chose': True, 'kept': True, 'discarded': True,
            'channel': 'Noticias de tecnología', 'scope': 'own', 'own': True, 'closed': True})
        self.assertEqual(core.exports, {})
        self.assertFalse({207, -1001000000303} & {chat['id'] for chat in core.chats})
        # phase 3l: chat backgrounds and automatic translation
        self.assertEqual(report['wallpaper_model'], {
            'choice': '0123456789abcdef0123456789abcdef.svg|devices|gallery|7003|[#112233, #AABBCC]|90',
            'stray': 'null|true', 'editor': '[#112233, #AABBCC]|90|45|false|devices',
            'kinds': ['true|true|false', 'true|false|false', 'false|false|true'],
            'options': [['blur', 'colors', 'intensity', 'motion', 'rotation'], ['blur', 'colors', 'motion', 'rotation'],
                        ['blur', 'motion']],
            'sync': [['', 'devices', 'both'], ['', 'devices'], [''], ['']], 'fill_sync': '',
            'settings': [True, True, False, False]})
        self.assertEqual(report['transforms'], [[1, 0, 0, 1, 0, 0], [2, 0, 0, 2, 10, 20], [0, 1, -1, 0, 120, 0],
                                                [1, 0, 1, 1, 0, 0], None, None])
        self.assertEqual(report['pattern'], {
            'box': [0, 0, 100, 200], 'colors': ['#112233', '#445566'], 'rotation': 45, 'white': True, 'opacity': 30,
            'shapes': ['true|false|1.0|butt|true', 'false|true|3.0|round|false'],
            'matrices': [[1, 0, 0, 1, 5, 5], [2, 0, 0, 2, 0, 0]], 'doctype': True, 'html': True})
        self.assertEqual(report['themes42'], {
            'wallpapers': '5342', 'palettes': ['emoji', 'night', 'day'], 'edit': 'night|Polar|#ffffff|-25|true',
            'fallback': '16', 'offered': [True, False, False, True],
            'gradient': ['#112233', '#445566'], 'pattern': '7003-d2', 'ownLink': 'https://t.me/addtheme/Polar_1',
            'newId': '', 'filtered': True,
        })
        self.assertEqual(report['wallpapers'], {
            'before': {'backdrop': 'interface', 'actions': ['Image', 'Color / gradient', 'Telegram backgrounds', 'Telegram chat themes'],
                       'follow': False},
            'with_picture': ['Image', 'Color / gradient', 'Telegram backgrounds', 'Telegram chat themes', 'Use the interface background'],
            'menu': 201, 'gallery': [item['name'] for item in preview.WALLPAPER_GALLERY], 'source': 'gallery',
            'pattern': True, 'first': True, 'redrawn': -80, 'kept': True, 'applied': True, 'closed': True,
            'mine': 'gallery|devices|7003|-80', 'local': 'svg',
            'real': {'colors': ['#d6e2d1', '#9cc3a0'], 'white': True, 'opacity': 80, 'box': [0, 0, 480, 960],
                     'shapes': 192},
            'remote': True, 'telegram': True,
            'after': ['Preview and edit', 'Image', 'Color / gradient', 'Telegram backgrounds', 'Telegram chat themes',
                      'Use the interface background', 'Restore default']})
        self.assertEqual(report['wallpapers_more'], {
            'again': 'gallery|7003|-80|devices|true', 'restore_asks': 201, 'reset': True, 'restored': 'interface',
            'followed': 'svg', 'followed_telegram': True, 'interface': 'true|interface', 'fill': '[#d6e2d1]|false|true',
            'refilled': '[#d6e2d1, #79a9ba]|45', 'closed': True, 'end': 'interface|true'})
        self.assertEqual({key: value for key, value in core.walls.items() if not key.startswith('_')}, {})
        self.assertFalse(core.walls.get('_follow'))
        self.assertIsNone(core.interface_picture)
        calling = ['Call', 'Video call', 'Conference call']  # phase 3s
        self.assertEqual(report['translation'], {
            'offered': True,
            'before': calling + ['Notifications', '🔒 Start secret chat', 'Export chat', 'Open chat in new window',
                                 'Chat background', 'Automatic translation (Premium)'],
            'on': calling + ['Notifications', '🔒 Start secret chat', 'Export chat', 'Open chat in new window',
                             'Chat background', '✓ Automatic translation (Premium)'],
            'elsewhere': calling + ['Notifications', '🔒 Start secret chat', 'Export chat', 'Open chat in new window',
                                    'Chat background'],
            'all': True, 'text': True, 'original': True, 'again': True,
            'off': '0|true|Automatic translation (Premium)'})
        self.assertEqual(core.chat_translations, {})
        # Phase 3m: «Ajustes» of a group the account owns, of a channel it edits and of a group it only joined
        community = report['community']
        self.assertEqual(community['manage'], ['FORUM_ON', 'TITLE', 'ABOUT', 'PHOTO', 'USERNAME', 'TTL', 'PERMISSIONS',
                                               'SLOWMODE', 'REACTIONS', 'ADD', 'INVITE'])
        self.assertEqual(community['channel'], ['TITLE', 'ABOUT', 'PHOTO', 'REMOVE_PHOTO', 'TTL', 'REACTIONS', 'ADD',
                                                'INVITE', 'LINKED'])
        self.assertEqual(community['family'], ['ADD'])
        self.assertTrue(community['person'])
        self.assertEqual(community['tabs'], ['members,admins,restricted,removed', 'members,admins,restricted,removed',
                                             'members,admins'])
        self.assertEqual(community['manages'], ['true|true', 'true|true', 'true|false'])
        self.assertEqual(community['slow'], ['0|Off|true', '10|10 s|false', '30|30 s|false', '60|60 s|false',
                                             '300|300 s|false', '900|900 s|false', '3600|3,600 s|false'])
        self.assertEqual(community['slowmode'], 60)
        self.assertEqual(community['title'], 'true|Equipo 4.0|false|Invalid chat title.|Equipo TeleGraph')
        self.assertEqual(community['permissions'], '15|true|true|true')
        self.assertEqual(community['off'], ['send_polls', 'pin_messages', 'change_info'])
        self.assertEqual(community['invite'], '50|11|false|Select participants from the list.|true|Add members · 1/2')
        self.assertTrue(community['link'])
        self.assertEqual(community['forum'], 'Organize this group into topics. A basic group will be upgraded to a '
                                             'supergroup.|false|true|FORUM_OFF|false')
        # Its members: 50 at a time, searched, its administrators, restricted and removed ones, each one's sheet
        members = report['members']
        self.assertEqual(members['pages'], '50|true|61|false')
        self.assertEqual(members['line'], 'Administrator · Android · en línea')
        self.assertEqual(members['romero'][0], 'Luis Romero')
        self.assertTrue(all(name.endswith('Romero') for name in members['romero']))
        self.assertEqual(members['admins'], ['Tú', 'Luis Romero', 'Ana García'])
        self.assertEqual(members['searches'], 'true|false')
        self.assertEqual(members['restricted'], ['Hugo Navarro'])
        self.assertEqual(members['removed'], ['Ofertas 24h'])
        self.assertEqual(members['sheets'], ['PROFILE', 'PROFILE,ADMIN', 'PROFILE,ADMIN,RESTRICT,UNRESTRICT,REMOVE,BAN',
                                             'PROFILE,ADMIN,RESTRICT,REMOVE,BAN'])
        # Restricted for an hour, again until then, freed; banned and unbanned; an administrator's title
        acts = report['member_actions']
        self.assertEqual(acts['durations'], ['|true', '3600|false', '86400|false', '604800|false'])
        self.assertTrue(acts['hour'])
        self.assertEqual(acts['current'], 'current|true|5')
        self.assertEqual(acts['kept'], 'true|true|Restricted|[send_polls]')
        self.assertEqual(acts['freed'], 'Remove restrictions: Carmen Ruiz?|false')
        self.assertEqual(acts['free'], 'Member|null')
        self.assertEqual(acts['ban'], 'ban|4|true|Removed|PROFILE,UNBAN')
        self.assertEqual(acts['unbanned'], 'Unban member: Bruno Díaz?|false')
        self.assertTrue(acts['admin'].startswith('15|true|true|true|Diseño|[pin_messages, '), acts['admin'])
        self.assertNotIn('change_info', acts['admin'])
        self.assertEqual(acts['profile'], 203)
        self.assertEqual(acts['changed'], 14)
        # The channel: a subscriber's sheet, its discussion group unlinked, a basic group asked, linked back
        linked = report['linked_chats']
        self.assertEqual(linked['subscriber'], 'PROFILE,REMOVE,BAN')
        self.assertEqual(linked['before'], '1000000304|%d|[Equipo TeleGraph, Antiguo grupo]' % preview.DISCUSSION)
        self.assertEqual(linked['unlink'], 'Unlink discussion group?|true')
        self.assertEqual(linked['unlinked'], 'null|3')
        self.assertEqual(linked['basic'], 'Antiguo grupo · Linking makes the discussion history visible to new members. '
                                          'A basic group must be upgraded first.|false')
        self.assertEqual(linked['relink'], 'Noticias de tecnología · Debate · Link this discussion group and make its '
                                           'history visible?|false')
        self.assertEqual(linked['relinked'], preview.DISCUSSION)
        self.assertEqual(linked['opened'], '%d|Noticias de tecnología · Debate|group' % preview.DISCUSSION)
        # Phase 3n: «Ajustes»: its tabs (every one native since phase 3p) and their rows (no «Quit» on iOS), the search
        settings = report['settings']
        self.assertEqual(settings['loaded'], 'true|notifications|true|true')
        self.assertEqual(settings['tabs'], ['appearance', 'customization', 'chats', 'notifications', 'account', 'premium',
                                            'logos', 'accessibility', 'advanced', 'data'])
        switches = ['notifications', 'notify_preview', 'notify_sound', 'notify_active']
        general = ['s:' + name for name in switches] + [
            'a:check_notifications', 'a:notification_history', 's:history_retention_days',
            'a:telegram_notifications', 'l:keep_connected']
        accounts = [f'an:{key}|{name}' for key in ('account', 'work') for name in switches]
        self.assertEqual(settings['notifications'], general + accounts)
        # 5.1: before «Datos» has asked for them, its automatic saving and download rows are already in their place
        # (greyed), so the tab does not grow and jump when they arrive.
        waiting = [f'as:{kind}|{field}' for kind in ('users', 'chats', 'broadcasts') for field in ('photos', 'videos')]
        waiting += ['a:auto_save_add', 'ad:enabled', 'a:auto_download_reset']
        for media in ('photos', 'videos', 'files'):
            waiting += [f'ad:{media}|{peer}' for peer in ('contacts', 'private', 'groups', 'channels')]
            if media != 'photos':
                waiting.append(f'ad:{media}|max_size')
        data = waiting + ['a:cache', 'a:clear_cache', 'a:download_history', 'a:reconnect', 'a:restart', 'a:quit', 'a:reset:all',
                          'a:delete_all', 'a:version', 'a:privacy']
        self.assertEqual(settings['data'], data)
        self.assertEqual(settings['ios_data'], [key for key in data if key != 'a:quit'])
        self.assertTrue(settings['version'])
        self.assertIn('notifications:s:history_retention_days', settings['found'])
        self.assertEqual(settings['look_found'], [])  # «Brillo» shows once there is an interface picture

        # Each kind of row saved and put back; a wrong colour refused; a size clamped; zero jumps to the least
        edits = report['setting_edits']
        self.assertEqual(edits['sound'], 'true|false|true')
        self.assertEqual(edits['kept'], '30|90')
        self.assertEqual(edits['font'], '10|11|40|10')
        self.assertEqual(edits['colour'], 'false|#abcdef|')
        self.assertEqual(edits['name'], '64|Mi Tele|')
        self.assertEqual(edits['composition'], '2|8|2|0')  # 5.1.1 defaults to two preview lines.
        self.assertEqual(core.prefs['app_display_name'], '')
        questions = report['setting_questions']
        self.assertEqual(questions['reset'], 'true|true')
        self.assertEqual(questions['wipe'], 'true|true')
        self.assertEqual(questions['reaction'], '10|🔥|true|true|true')
        self.assertEqual(questions['check'], 'true|0|true')
        # The histories: «Ir a la descarga»'s choices, the copy that is gone, «Ir al mensaje», deleting
        histories = report['histories']
        self.assertEqual(histories['notifications'], '5|true|0')
        self.assertEqual(histories['downloads'], ['IMG_2041.jpg', 'presupuesto.pdf', 'fotos-viaje.zip', 'informe.mp4'])
        self.assertEqual(histories['choices'], ['locate,message,again', 'message,again', 'locate,message,again', 'message,again'])
        self.assertEqual(histories['locate'], 'true|false|true|201')
        self.assertEqual(histories['picked'], [31])
        self.assertEqual(histories['left'], [32, 30, 29])
        self.assertEqual(histories['period'], 'false|true|true|3|0')
        self.assertEqual((core.download_rows, core.notification_rows), ([], []))
        # Telegram's notification settings: a kind, a chat (muted in the list, then not), reactions, reset
        telegram = report['telegram_notifications']
        self.assertTrue(telegram['menu'])
        self.assertEqual(telegram['mutes'], ['keep', '0', '3600', '86400', '604800', 'forever', 'date'])
        self.assertEqual(telegram['sounds'], ['', 'none', 'ringtone:5001', 'ringtone:5002'])
        self.assertEqual(telegram['groups'], 'true|false|true|true|1003600|true')
        self.assertEqual(telegram['chat'], '201|true|true|false|2147483647|♪ Campanita|false')
        self.assertIn(201, telegram['exceptions'])
        self.assertEqual(telegram['reactions'], 'all|true|true|true')
        self.assertEqual(core.notify, {'private': preview._notify(), 'groups': preview._notify(), 'channels': preview._notify()})
        self.assertEqual((core.reaction_notify['messages'], core.reaction_notify['stories'], core.reaction_notify['show_previews'],
                          core.reaction_notify['sound'], core.contacts_joining), ('contacts', 'contacts', False, 'none', False))
        # (phase 3m) a slow mode, a title, an empty one refused, the title back, polls off, two members added,
        # an invite link, topics on and off, a restriction twice, freed, banned, unbanned, an administrator's
        # title, the discussion group unlinked and linked back
        self.assertEqual(report['haptics'][42:59], ['SUCCESS', 'SUCCESS', 'ERROR'] + ['SUCCESS'] * 14)
        # (phase 3n) the default reaction and back, groups muted, a past date refused, Ana's own and unmuted,
        # the reactions, everything reset
        self.assertEqual(report['haptics'][59:67], ['SUCCESS'] * 3 + ['ERROR'] + ['SUCCESS'] * 4)
        # (phase 3o) the first name and back, two passwords refused, changed and back, an emoji status and none,
        # three name colours, a device signed in from «Cuenta» and from «Dispositivos»
        self.assertEqual(report['haptics'][67:80], ['SUCCESS'] * 2 + ['ERROR'] * 2 + ['SUCCESS'] * 9)
        # (phase 3p) the interface's picture twice, «Restablecer ajustes de personalización», a logo applied, its picture
        self.assertEqual(report['haptics'][80:85], ['SUCCESS'] * 5)
        # (phase 3q) reaction set and removed, reply sent, report sent, hidden, shown, published
        self.assertEqual(report['haptics'][85:], ['SUCCESS'] * 7)
        # Phase 3p: «Personalización»: the designs and their options, logos, corners, backgrounds, effects, reset
        look = report['customization']
        self.assertEqual(look['rows'], [
            'd:design', 'd:note', 'n:material', 'n:motion', 'n:haptics', 'n:floating_button',
            'n:folder_tags', 'n:transparent', 'n:note', 'a:logos',
            'l:native_dialogs', 's:reduce_animations', 'a:menu_chat', 'a:menu_message', 'a:menu_chats', 'a:menu_conversation',
            'a:menu_chat_selection', 'a:menu_message_selection', 'a:menu_contact_selection', 'a:menu_news',
            's:bubble_radius', 's:button_radius', 's:menu_radius',
            'a:chat_themes', 'a:wallpaper_all', 'b:follow', 'a:background_image', 'l:background_sync', 'b:note',
            'e:text_bold', 'e:text_italic', 'e:text_strike', 'e:text_uppercase', 'e:text_underline', 'e:text_underline_color',
            'e:text_shadow', 'e:text_shadow_color', 'e:text_border', 'e:text_border_color', 'e:button_border',
            'e:button_border_color', 'e:button_shadow', 'e:button_shadow_color', 'e:menu_border', 'e:menu_border_color',
            'e:menu_shadow', 'e:menu_shadow_color', 'e:note', 'a:reset:customization'])
        self.assertEqual(look['native'], 'translucent|false')
        self.assertEqual(look['effects'], '1|48|false|#ff0000|true')  # a size clamped, a wrong colour refused
        self.assertEqual(look['corner'], 1)
        self.assertEqual(look['design'], 'classic|true')  # the design in use opens nothing again
        self.assertEqual(look['every'], 'true|true')
        # This device, then all of them; «Brillo» 80 keeps 20 of dimming; following Telegram's; removed
        self.assertEqual(look['background'], 'Only on this device,On all my TeleGraph devices|true|true|20|true|true|true')
        # The reset puts the effects, the corners and the designs' own options back (phase 5a, also on the web)
        self.assertEqual(report['customization_reset'], 'true|solid|0|0')
        self.assertEqual((core.interface_picture, core.walls.get('_follow'), core.look_values.get('effects')), (None, False, None))
        # (4.1: a later save stores the native options again, as Core.save_appearance does, at their defaults)
        from tg_ascii_mobile.native_ui import native_options
        self.assertEqual(core.look_values.get('native', {}), native_options(None) if 'native' in core.look_values else {})
        # «Logos de la app»: the catalogue; blue drafted (the preview asks /logo for it); applied with the app's
        # icon; a picture of its own, then removed
        logos = report['logos']
        self.assertEqual(logos['tab'], 'logos')
        self.assertEqual(logos['rows'], ['a:home_icons', 'o:variant', 'o:color', 'o:theme', 'o:preview', 'a:logo_apply', 'o:selected',
                                         'a:logo_image'])
        self.assertTrue(logos['variants'])
        self.assertEqual(logos['drafted'], 'blue|/logo|blue|3')
        self.assertEqual(logos['applied'], 'true|blue')
        self.assertEqual(logos['photo'], 'true|true|true')
        self.assertEqual(logos['removed'], 'true|true')
        self.assertEqual((core.look_values['brand_logo']['color'], core.logo_photo), ('blue', None))
        # The other design opens «Personalización» again: only there, once, and only soon
        self.assertEqual(report['reopen'], 'null|CUSTOMIZATION|null|null')
        # The background editor's «Restablecer»: the app's green for a fill, a Telegram background's own colours
        self.assertEqual(report['editor_reset'], '[#d6e2d1]|false|[#AABBCC, #ddeeff]|true')
        # Phase 3o: «Cuenta» (Siri only on iOS), «Telegram Premium» and the search, which finds their options
        tabs = report['account_tabs']
        account = ['a:edit_account', 'm:first', 'm:last', 'm:username', 'm:about', 'c:', 'c:', 'a:account_add', 'a:delete_account',
                   'a:devices', 'a:privacy_panel', 'a:ttl', 'a:business_panel', 'a:telegram_tools',
                   'a:qr_code', 'a:scan_qr', 's:ask_account_startup', 'k:biometric', 'k:delay', 'a:lock_now',
                   'a:lock_change', 'a:lock_disable']
        account += ['pv:' + key for key in ('Phone number', 'Last seen and online', 'Profile photo', 'Bio', 'Birthday',
                                              'Forwarded messages', 'Calls', 'Peer-to-peer calls', 'Groups and channels',
                                              'Voice messages', 'Find me by phone')]
        self.assertEqual(tabs['account'], account)
        self.assertEqual(tabs['ios_account'], account + ['a:siri'])
        self.assertEqual(tabs['premium'], ['premium:status', 'premium:note', 'a:emoji_status', 'a:name_color',
                                           'a:profile_color', 'g:hide_read_marks', 'g:new_noncontact_peers_require_premium',
                                           'g:archive_and_mute_new_noncontact_peers', 'premium:included'])
        self.assertEqual(tabs['found'], ['account'])
        # The profile saved trimmed and put back; the active account's menu and alias; «Lock after»; the password
        edits = report['account_edits']
        self.assertEqual(edits['profile'], '64|true|Alexa|true|Alex')
        self.assertEqual(edits['menu'], ['Alias', 'Sign out'])
        self.assertEqual(edits['alias'], 'Trabajo|Personal')
        self.assertEqual(edits['delay'], '60|1 minute|0')
        self.assertEqual(edits['pin'], 'CHANGE|3|false|true|false|true|true|true')
        self.assertEqual(core.pin, '1234')
        self.assertEqual(core.me['first'], 'Alex')
        # An emoji status for an hour, then removed; the name colours (three of them, none, back); a privacy switch
        premium = report['premium_edits']
        self.assertEqual(premium['status'], 'true|5|5368324170671202286|["Choose","Remove"]|—')
        self.assertEqual(premium['palette'], 'name_color|3|["#a695e7","#6ec9cb","#ee7aae"]|0|[#7bc862]')
        self.assertEqual(premium['privacy'], 'true|false')
        self.assertIsNone(core.premium['emoji_status'])
        self.assertEqual(core.premium['name_color'], 3)
        # Where «Dispositivos», deleting the account, a QR code and Siri's chats lead
        routes = report['account_routes']
        self.assertEqual(routes['devices'], 'devices')
        self.assertTrue(routes['delete'])
        self.assertEqual(routes['scan'], 'false|true')
        self.assertEqual(routes['siri'], '2|true|true')
        # «Dispositivos»: this one and two others, a switch, one ended after its question, 30 days, a code read
        devices = report['devices']
        self.assertEqual(devices['listed'], '1|2|183|TeleGraph 4.0 · iOS 26.2 · Madrid, ES · 192.0.2.10')
        self.assertTrue(devices['flag'])
        self.assertEqual(devices['ended'], 'true|true|1|true')
        self.assertEqual(devices['ttl'], '30|30 days|[7, 30, 90, 183, 365]')
        self.assertEqual(devices['scan'], 'false|true')
        self.assertEqual((len(core.sessions), core.ttl_days), (2, 30))
        # Read receipts are asynchronous. Inspect actual requests so idempotent preview state
        # cannot hide a duplicate read, or a rejected empty reply masquerade as a local no-op.
        calls = [call.args for call in core.story_call.await_args_list]
        self.assertCountEqual([(params['peer'], params['id']) for name, params in calls if name == 'story_read'],
                              [(201, 12), (201, 13)])
        self.assertEqual([(params['peer'], params['id'], params['text']) for name, params in calls
                          if name == 'story_reply'], [(201, 12, 'Qué vistas')])
        files = report['story_files']
        self.assertFalse((core.staging / files['discarded']).exists())
        self.assertFalse((core.staging / files['published']).exists())
        own = next(group for group in core.story_groups if group['own'])
        self.assertEqual([(story['caption'], story['close_friends']) for story in own['stories']],
                         [('Historia de prueba', True)])
        # «Noticias»: «Añadidos» in pages of five with its sponsored post after the second, every post once and
        # «Cargar más» gone at the end; the sponsored post reported seen once and clicked only once confirmed.
        # phase 3s: «Llamadas»
        calls = report['calls']
        self.assertEqual(calls['dial'], 'true|false|true|false')
        self.assertEqual(calls['ringing'], '202|Bruno Díaz|Incoming call')
        self.assertEqual(calls['answered'], 'active|true|true')
        self.assertEqual(calls['made'], '202|true')
        group = calls['group']
        self.assertEqual(group['choices'], ['Join call', 'Video call', 'End call for everyone'])  # the account manages it
        self.assertEqual(group['note'], 'Participants: 3')
        self.assertEqual(group['joined'], '-1001000000301|false|true')
        self.assertEqual(group['people'], ['Alex Ríos', 'Bruno Díaz', 'Elena Martín', 'Fernando Gil'])  # Fernando invited
        self.assertTrue(group['hand'])
        self.assertTrue(group['minimised'])
        history = calls['history']
        self.assertEqual(history['first'], '5|true')
        self.assertEqual(history['second'], 10)
        self.assertEqual(history['detail'], 'Outgoing call · Conference call · Line busy')
        self.assertEqual(history['conference'], 'Conference call|Participants: 2 (Bruno Díaz, Elena Martín)|[Join call, Video call]')
        self.assertEqual(history['joined'], 'true')
        self.assertEqual(history['missed'], ['202:true', '201:true', '208:true'])
        news = report['news']
        self.assertEqual(news['first'], 'ppappp|Cargar más')
        count, shape, status = news['added'].split('|')
        posts = [post for post in core.history(preview.CHANNEL) if not post['service']]
        self.assertEqual(int(count), len(posts))
        self.assertEqual(shape, 'ppa' + 'p' * (len(posts) - 2))
        self.assertEqual(status, '')
        self.assertEqual(news['ad'], 'TeleGraph para equipos|2|Saber más')
        self.assertEqual(news['chat'], '-1001000000302|Noticias de tecnología')
        self.assertFalse(news['question'])
        self.assertEqual(news['opened'], 'https://telegram.org/')
        self.assertEqual(news['for_you'], 'pa' + 'p' * (len(posts[1::3]) - 1) + '|null|true|true')
        self.assertEqual(news['refreshed'], 'for_you|' + 'pa' + 'p' * (len(posts[1::3]) - 1))
        self.assertEqual(news['links'], [True, False, False, False, False])
        news_calls = [call.args for call in core.news_call.await_args_list]
        self.assertEqual([(params['section'], params['clicked']) for name, params in news_calls if name == 'news_ad_event'],
                         [('added', False), ('added', True)])
        pages = [(params['section'], bool(params.get('cursor')), params.get('first')) for name, params in news_calls if name == 'news_page']
        self.assertEqual(pages[0], ('added', False, True))
        self.assertTrue(all(cursor and not first for section, cursor, first in pages[1:-2]))
        self.assertEqual(pages[-2:], [('for_you', False, True), ('for_you', False, True)])
        self.assertEqual(report['frequent_chats'], [201, preview.TEAM, 202])
        self.assertTrue(report['forums_locked'])
        self.assertEqual(report['downloads_locked'], 0)
        self.assertEqual(report['locked'], 0)


if __name__ == '__main__':
    sys.exit(unittest.main())
