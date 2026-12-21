"""Saved Messages 2.0 models and pin safety in the production Android code."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from tools import native_clients as native


class AndroidSavedMessagesTests(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_private_origins_tags_and_pin_order(self):
        java, compiler, libs = native.kotlin_toolchain()
        source = Path(__file__).parents[1] / 'native/android/App/TGSavedModels.kt'
        code = '''
package org.tgas.nativeui
import org.json.JSONObject
import org.json.JSONArray

fun main() {
    fun origin(id: Long, pinned: Boolean = true, self: Boolean = false, hidden: Boolean = false) =
        TGSavedOrigin.from(JSONObject().put("id", id).put("name", "Contact name")
            .put("self", self).put("anonymous", hidden).put("pinned", pinned).put("date", 1234567890L))

    val channel = origin(-1001234567890)
    val author = origin(2666000L, self = true)
    val notes = origin(900L, pinned = false, self = true)
    check(channel.name == "Contact name" && channel.date == 1234567890L)
    check(author.anonymous && !author.notes && author.name.isEmpty())
    check(origin(123L, hidden = true).name.isEmpty())
    check(notes.notes && !notes.anonymous && notes.name.isEmpty())
    check(runCatching { origin(0L) }.isFailure)
    val rows = listOf(channel, author, notes)
    val moved = listOf(author.id, channel.id)
    check(tgSavedOrder(rows, true, author.id, -1) == moved)
    check(tgSavedOrder(rows, true, channel.id, 1) == moved)
    check(tgSavedOrder(rows, true, notes.id, -1) == null)
    check(tgSavedOrder(rows, false, channel.id, -1) == null)
    check(tgSavedOrder(rows, false, author.id, 1) == null)
    check(tgSavedOrder(rows, true, author.id, 0) == null)
    check(tgSavedOrder(rows.take(2), true, author.id, -1) == null)
    check(tgSavedOrder(rows.take(2), false, author.id, -1) == moved)
    check(rows.first() == channel)

    val emoji = "5399223372036854771"
    val custom = JSONObject().put("value", emoji).put("title", "Personal").put("count", 2)
    val entries = JSONArray().put(custom).put(JSONObject().put("value", "⭐"))
    val defaults = JSONArray().put("⭐").put("⭐").put("").put("🔥")
    val data = JSONObject().put("tags", entries).put("defaults", defaults)
    check(!TGSavedTags.from(data).premium)
    val all = TGSavedTags.from(data.put("premium", true))
    check(all.premium && all.tags[emoji] == TGSavedTag(emoji, "Personal", 2))
    check(all.tags["⭐"] == TGSavedTag("⭐"))
    check(all.defaults == listOf("⭐", "🔥"))
    check(tgSavedValues(null).isEmpty())
    check(tgSavedValues(JSONArray().put(emoji).put("🔥").put(emoji)) == listOf(emoji, "🔥"))
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'SavedAndroid.kt'
            runner.write_text(code, encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, str(source), str(runner)], check=True)
            subprocess.run([java, '-cp', work + os.pathsep + libs, 'org.tgas.nativeui.SavedAndroidKt'], check=True)
