import ast
import asyncio
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import threading
from types import ModuleType, SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch


class AndroidOpenerTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.target = self.folder / 'large.mp4'
        self.target.write_bytes(b'video-bytes-' * (1 << 19))
        self.ui_thread = threading.get_ident()
        self.presented, self.content_threads = [], []
        self.rows, self.deleted, self.updated, self.collections = [], [], [], []
        self.fail_write = False
        self.may_install = True
        testcase = self

        class Intent:
            ACTION_VIEW, ACTION_SEND, EXTRA_STREAM = 'view', 'send', 'stream'
            ACTION_CREATE_DOCUMENT, CATEGORY_OPENABLE, EXTRA_TITLE = 'create', 'openable', 'title'
            FLAG_GRANT_READ_URI_PERMISSION, FLAG_ACTIVITY_NEW_TASK = 1, 2

            def __init__(self, *args):
                testcase.assertEqual(threading.get_ident(), testcase.ui_thread)
                self.action, self.extras, self.args = args[0] if args else None, {}, args

            def setType(self, mime):
                self.mime = mime

            def setDataAndType(self, uri, mime):
                self.data, self.mime = uri, mime

            def putExtra(self, key, value):
                self.extras[key] = value

            def __getattr__(self, name):
                return lambda *args: None

            @staticmethod
            def createChooser(intent, title):
                return intent

        class Integer(int):
            pass

        class Values(dict):
            def put(self, key, value):
                if type(value) is int:
                    raise TypeError('ContentValues.put is ambiguous for arguments (str, int)')
                self[key] = value

        class Stream:
            def write(self, value):
                testcase.content_threads.append(threading.get_ident())
                if testcase.fail_write:
                    raise OSError('storage full')

            def close(self):
                pass

        class Resolver:
            def insert(self, target, values):
                testcase.rows.append(values)
                testcase.collections.append(target)
                return 'content://saved'

            def openOutputStream(self, uri):
                return Stream()

            def delete(self, *args):
                testcase.deleted.append(args)

            def update(self, *args):
                testcase.updated.append(args)

        self.activity = SimpleNamespace(
            getCacheDir=lambda: SimpleNamespace(getAbsolutePath=lambda: str(self.folder / 'cache')),
            getPackageName=lambda: 'org.example.app',
            getContentResolver=lambda: Resolver(),
            getPackageManager=lambda: SimpleNamespace(canRequestPackageInstalls=lambda: self.may_install),
            startActivity=lambda intent: self.presented.append((threading.get_ident(), intent)),
        )
        exports = {
            'android.content': dict(Intent=Intent, ContentValues=Values,
                                    ClipData=SimpleNamespace(newRawUri=lambda title, uri: uri)),
            'android.net': dict(Uri=SimpleNamespace(parse=lambda uri: uri)),
            'android.os': dict(Build=SimpleNamespace(VERSION=SimpleNamespace(SDK_INT=35)), Environment=SimpleNamespace()),
            'java.io': dict(File=lambda path: path),
            'java.lang': dict(Integer=Integer),
            'androidx.core.content': dict(FileProvider=SimpleNamespace(getUriForFile=lambda *args: args[-1])),
            'android.provider': dict(Settings=SimpleNamespace(ACTION_MANAGE_UNKNOWN_APP_SOURCES='unknown-sources'),
                                     MediaStore=SimpleNamespace(
                MediaColumns=SimpleNamespace(DISPLAY_NAME='name', MIME_TYPE='mime', RELATIVE_PATH='path', IS_PENDING='pending'),
                Downloads=SimpleNamespace(EXTERNAL_CONTENT_URI='downloads'),
                Video=SimpleNamespace(Media=SimpleNamespace(EXTERNAL_CONTENT_URI='videos')),
                Images=SimpleNamespace(Media=SimpleNamespace(EXTERNAL_CONTENT_URI='images')))),
        }
        modules = {}
        for name, items in exports.items():
            module = modules[name] = ModuleType(name)
            module.__dict__.update(items)
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, modules).start()
        # Execute the production method without creating a Toga app or Java VM.
        source = Path(__file__).parents[1] / 'src/tg_ascii_mobile/app.py'
        cls = next(node for node in ast.parse(source.read_text()).body if isinstance(node, ast.ClassDef))
        method = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                      and node.name == 'install_android_opener')
        self.namespace = {}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), self.namespace)
        self.restart()

    def restart(self):
        """A new process: a new app object installs the opener again."""
        self.app = SimpleNamespace(loop=asyncio.get_running_loop(), core=SimpleNamespace(
            account='first', backend=object(), locked=False))
        self.namespace['install_android_opener'](self.app, self.activity)

    async def copy_gate(self, *, change_account=False):
        entered, release = threading.Event(), threading.Event()
        finished = asyncio.get_running_loop().create_future()
        copy = shutil.copyfile
        copy_threads, done_threads = [], []

        def slow_copy(*args, **kwargs):
            copy_threads.append(threading.get_ident())
            entered.set()
            if not release.wait(2):
                raise TimeoutError('The interface did not release the copy')
            return copy(*args, **kwargs)

        def done(result):
            done_threads.append(threading.get_ident())
            finished.set_result(result)

        with patch('shutil.copyfile', side_effect=slow_copy):
            self.app.core.native_open('share', str(self.target), done)
            try:
                await asyncio.wait_for(asyncio.to_thread(entered.wait, 1), 1.5)
                # This callback must run while the worker is still copying.
                heartbeat = asyncio.get_running_loop().create_future()
                self.app.loop.call_soon(heartbeat.set_result, True)
                self.assertTrue(await asyncio.wait_for(heartbeat, .2))
                if change_account:
                    self.app.core.account = 'second'
            finally:
                release.set()
            result = await asyncio.wait_for(finished, 2)
        self.assertNotIn(self.ui_thread, copy_threads)
        self.assertEqual(done_threads, [self.ui_thread])
        return result

    async def test_large_share_copy_keeps_ui_responsive_and_presents_on_ui(self):
        self.assertTrue(await self.copy_gate())
        self.assertEqual(len(self.presented), 1)
        self.assertEqual(self.presented[0][0], self.ui_thread)
        copies = list((self.folder / 'cache/shared').glob('*/*'))
        self.assertEqual([item.read_bytes() for item in copies], [self.target.read_bytes()])

    async def test_account_change_during_copy_prevents_late_chooser_and_removes_copy(self):
        self.assertFalse(await self.copy_gate(change_account=True))
        self.assertFalse(self.presented)
        self.assertEqual(list((self.folder / 'cache/shared').glob('*')), [])

    async def test_gallery_save_runs_off_ui_and_only_publishes_complete_media(self):
        done = asyncio.get_running_loop().create_future()
        self.app.core.native_open('save_gallery', str(self.target), done.set_result)
        self.assertTrue(await asyncio.wait_for(done, 2))
        self.assertNotIn(self.ui_thread, self.content_threads)
        self.assertEqual(self.collections, ['videos'])
        self.assertEqual((self.rows[0]['path'], self.rows[0]['mime']), ('Movies/TG-ASCII', 'video/mp4'))
        self.assertEqual(self.rows[0]['pending'], 1)
        self.assertEqual(self.updated[0][1], {'pending': 0})
        self.assertFalse(self.deleted)

    async def test_failed_gallery_save_removes_partial_mediastore_entry(self):
        self.fail_write = True
        done = asyncio.get_running_loop().create_future()
        self.app.core.native_open('save_gallery', str(self.target), done.set_result)
        self.assertFalse(await asyncio.wait_for(done, 2))
        self.assertEqual(self.deleted, [('content://saved', None, None)])
        self.assertFalse(self.updated)

    async def test_save_lets_the_user_pick_a_place_and_copies_off_ui(self):
        # 3.5.1: «Guardar» opens the system file picker with the file's own type.
        intents = []

        def start_activity(intent, on_complete):
            intents.append(intent)
            on_complete(-1, SimpleNamespace(getData=lambda: 'content://picked'))

        self.app._impl = SimpleNamespace(start_activity=start_activity)
        done = asyncio.get_running_loop().create_future()
        self.app.core.native_open('save', str(self.target), lambda result: self.app.loop.call_soon_threadsafe(done.set_result, result))
        self.assertTrue(await asyncio.wait_for(done, 2))
        self.assertEqual((intents[0].action, intents[0].mime), ('create', 'video/mp4'))
        self.assertEqual(intents[0].extras['title'], 'large.mp4')
        self.assertTrue(self.content_threads)
        self.assertNotIn(self.ui_thread, self.content_threads)

    async def test_cancelled_save_picker_reports_none(self):
        self.app._impl = SimpleNamespace(start_activity=lambda intent, on_complete: on_complete(0, None))
        results = []
        self.app.core.native_open('save', str(self.target), results.append)
        for _ in range(50):
            if results:
                break
            await asyncio.sleep(0.01)
        self.assertEqual(results, [None])

    async def open_apk(self):
        apk = self.folder / 'telegraph.apk'
        apk.write_bytes(b'PK-apk')
        result = asyncio.get_running_loop().create_future()
        loop = self.app.loop
        self.app.core.native_open('file', str(apk), lambda value: loop.call_soon_threadsafe(result.set_result, value))
        return await asyncio.wait_for(result, 2)

    async def test_apk_opens_the_package_installer_directly(self):
        self.assertTrue(await self.open_apk())
        intent = self.presented[-1][1]
        self.assertEqual((intent.action, intent.mime), ('view', 'application/vnd.android.package-archive'))
        self.assertEqual(self.presented[-1][0], self.ui_thread)  # Not wrapped in a chooser, on the UI thread.
        self.assertEqual([item.read_bytes() for item in (self.folder / 'cache/shared').glob('*/*.apk')], [b'PK-apk'])

    async def test_apk_asks_for_unknown_sources_once_then_installs(self):
        self.may_install = False
        asked = []

        def start_activity(intent, on_complete):
            asked.append((intent.action, intent.args[1] if len(intent.args) > 1 else None))
            self.may_install = True  # The user allows TeleGraph and comes back.
            on_complete(0, None)

        self.app._impl = SimpleNamespace(start_activity=start_activity)
        self.assertTrue(await self.open_apk())
        self.assertEqual(asked, [('unknown-sources', 'package:org.example.app')])
        self.assertEqual(self.presented[-1][1].mime, 'application/vnd.android.package-archive')

    async def test_apk_not_allowed_is_reported_as_cancelled_and_cleaned_up(self):
        self.may_install = False
        self.app._impl = SimpleNamespace(start_activity=lambda intent, on_complete: on_complete(0, None))
        self.assertIsNone(await self.open_apk())
        self.assertFalse(self.presented)
        self.assertEqual(list((self.folder / 'cache/shared').glob('*/*.apk')), [])

    async def start_apk_without_answer(self):
        """Open an APK and stay in «Install unknown apps» (no activity result yet)."""
        self.may_install = False
        waiting = []
        self.app._impl = SimpleNamespace(start_activity=lambda intent, on_complete: waiting.append(on_complete))
        apk = self.folder / 'telegraph.apk'
        apk.write_bytes(b'PK-apk')
        results = []
        self.app.core.native_open('file', str(apk), results.append)
        for _ in range(100):
            if waiting:
                break
            await asyncio.sleep(0.01)
        self.assertEqual(len(waiting), 1)
        return waiting[0], results

    async def test_apk_install_continues_after_android_closed_the_app(self):
        await self.start_apk_without_answer()
        stale = self.folder / 'cache/shared/old-share'
        stale.mkdir()
        # Android closes TeleGraph while the user allows it; TeleGraph starts again.
        self.may_install = True
        self.restart()
        self.assertFalse(stale.exists())  # Other copies from the last session go.
        self.app.continue_pending_apk()
        self.assertEqual(len(self.presented), 1)
        self.assertEqual(self.presented[-1][1].mime, 'application/vnd.android.package-archive')
        self.app.continue_pending_apk()  # A later return to the foreground does not install again.
        self.assertEqual(len(self.presented), 1)

    async def test_activity_result_and_foreground_return_start_one_installer(self):
        returned, results = await self.start_apk_without_answer()
        self.may_install = True
        self.app.continue_pending_apk()  # Back in the foreground first...
        returned(0, None)               # ...then the activity result.
        await asyncio.sleep(0.01)
        self.assertEqual(len(self.presented), 1)
        self.assertEqual(results, [True])

    async def test_still_not_allowed_on_return_keeps_waiting_without_installing(self):
        await self.start_apk_without_answer()
        self.restart()
        self.app.continue_pending_apk()
        self.assertFalse(self.presented)
        self.assertTrue((self.folder / 'cache/pending-apk.json').exists())
        self.assertEqual(len(list((self.folder / 'cache/shared').glob('*/*.apk'))), 1)

