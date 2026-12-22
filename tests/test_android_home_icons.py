"""Protect the Kotlin/Chaquopy bridge and the two independent home icon methods."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from xml.etree import ElementTree as ET

from tools import native_clients
from tools.android.home_icons import install_home_icons


ROOT = Path(__file__).parents[1]
NATIVE = ROOT / 'native/android'
ANDROID = '{http://schemas.android.com/apk/res/android}'
SDK = next((p for p in (os.getenv('ANDROID_HOME'), os.getenv('ANDROID_SDK_ROOT'),
                         Path.home() / 'Library/Android/sdk', ROOT.parent / 'android-sdk')
            if p and (Path(p) / 'platforms/android-36/android.jar').is_file()), None)


class HomeIconTests(unittest.TestCase):
    def test_components_private_and_idempotent(self):
        old = '''<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application>
        <activity-alias android:name=".IconDefault" android:exported="true"/>
        </application></manifest>'''
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp)
            out = install_home_icons(old, res)
            self.assertEqual(out, install_home_icons(out, res))
            root = ET.fromstring(out)
            app = root.find('application')
            components = app.findall('activity') + app.findall('receiver')
            self.assertEqual(len(components), 3)
            for item in components:
                self.assertEqual(item.get(ANDROID + 'exported'), 'false')
            self.assertEqual(app.find('activity-alias').get(ANDROID + 'name'), '.IconDefault')
            self.assertFalse(root.findall('uses-permission'))
            self.assertEqual(app.find('receiver/meta-data').get(ANDROID + 'resource'), '@xml/tg_home_widget')
            widget = ET.parse(res / 'xml/tg_home_widget.xml').getroot()
            self.assertEqual(widget.get(ANDROID + 'updatePeriodMillis'), '0')
            self.assertEqual(widget.get(ANDROID + 'widgetCategory'), 'home_screen')
            for k in ('targetCellHeight', 'targetCellWidth'):
                self.assertEqual(widget.get(ANDROID + k), '1')
            layout = ET.parse(res / 'layout/tg_home_icon.xml').getroot()
            self.assertEqual(layout.find('ImageView').get(ANDROID + 'id'), '@android:id/icon')
            self.assertEqual(layout.find('TextView').get(ANDROID + 'id'), '@android:id/text1')

    def test_widgets_only_in_phone_builds(self):
        patch = (ROOT / 'tools/patch_ids.py').read_text()
        phone = patch.split('from fold_config import keep_running_on_fold')[1].split('from android.keyboard_insets')[0]
        wear, phone = phone.split('\n    else:', 1)
        self.assertNotIn('install_home_icons', wear)
        self.assertIn('install_home_icons(text, manifest.parent', phone)
        production = (ROOT / 'tools/android/home/components.xml').read_text()
        self.assertIn(production, (NATIVE / 'Preview/AndroidManifest.xml').read_text())

    @unittest.skipUnless(SDK and native_clients.kotlin_toolchain(), 'Needs Kotlin and Android API 36')
    def test_kotlin_bridge_auto_and_routes(self):
        java, compiler, libs = native_clients.kotlin_toolchain()
        libs += os.pathsep + str(Path(SDK) / 'platforms/android-36/android.jar')
        with tempfile.TemporaryDirectory() as tmp:
            runner = Path(tmp) / 'HomeTest.kt'
            runner.write_text('''
package org.tgas.nativeui
import android.content.Context
import org.tgas.nativeui.TGHomeIcons.Entry

// Just the type here. The Android emulator separately exercises the real Activity.
class TGIconEditorActivity : android.app.Activity()

fun main() {
    val first = TGHomeIcons.Account("first", "One", 0, true)
    val second = TGHomeIcons.Account("second", "Two", 3, false)
    val accounts = listOf(first, second)
    val item = Entry()
    check(item.useShortcut(false, true))
    check(!item.useShortcut(true, true))
    check(!item.useShortcut(false, false))
    check(!item.copy(name = " ").useShortcut(false, true))
    check(!item.copy(badge = true).useShortcut(false, true))
    check(!item.copy(method = "widget").useShortcut(false, true))
    check(!item.copy(method = "export").useShortcut(false, true))
    check(item.copy(method = "shortcut").useShortcut(false, true))
    check(item.target(accounts, 0) == "__last__")
    check(item.copy(account = "second").target(accounts, 40) == "second")
    check(item.copy(account = "second").target(listOf(first), 40) == null)
    check(item.copy(account = "first").target(accounts, 600001) == null)
    check(item.target(accounts, -1) == null)
    check(TGHomeIcons.locked())
    val bridge = TGHomeIcons::class.java
    val ctx = Context::class.java
    val str = String::class.java
    val task = Runnable::class.java
    for (fn in listOf(
        bridge.getMethod("openEditor", ctx),
        bridge.getMethod("setListener", task),
        bridge.getMethod("setVisibilityListener", task, task),
        bridge.getMethod("sync", ctx, str, Boolean::class.java, str, Boolean::class.java, Int::class.java),
        bridge.getMethod("forget", ctx, str),
        bridge.getMethod("takePending", ctx),
        bridge.getMethod("rebind", ctx)
    )) check(java.lang.reflect.Modifier.isStatic(fn.modifiers))
}
''')
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', tmp, NATIVE / 'App/TGHomeIcons.kt', runner], check=True)
            subprocess.run([java, '-cp', tmp + os.pathsep + libs, 'org.tgas.nativeui.HomeTestKt'], check=True)
