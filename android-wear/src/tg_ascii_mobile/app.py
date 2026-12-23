"""Toga shell: one full-screen WebView showing the TG-ASCII interface.

The interface is served by the core's local server (see server.py); this
module only creates the window, starts the core and adapts the native
chrome (status bar colour, hidden title bar, back button on Android).
"""
import platform
import sys
from functools import partial

import toga
from toga.style import Pack


def system_name():
    if sys.platform == 'ios' or platform.system() == 'iOS':
        return 'iOS'
    if hasattr(sys, 'getandroidapilevel'):
        return 'Android'
    return {'darwin': 'macOS', 'win32': 'Windows'}.get(sys.platform, 'Linux')


def device_locale():
    system = system_name()
    try:
        if system == 'iOS':
            from rubicon.objc import ObjCClass
            return str(ObjCClass('NSLocale').preferredLanguages.firstObject or '')
        if system == 'Android':
            from java.util import Locale
            return str(Locale.getDefault().toLanguageTag())
    except Exception:
        pass
    import locale
    return (locale.getlocale()[0] or '').replace('_', '-')


def data_folder(default, system):
    """Sessions and settings. On iOS, Toga's data folder is Documents (shown
    in the Files app when sharing is on); Application Support is private."""
    if system == 'iOS':
        from pathlib import Path
        return Path.home() / 'Library' / 'Application Support' / 'tg-ascii'
    return default / 'tg-ascii'


class TgAsciiMobile(toga.App):
    def startup(self):
        from .runtime import get_core
        from .launch_appearance import launch_appearance, set_android_typeface, set_apple_typeface, set_launch_wallpaper
        system = system_name()
        self._system = system
        companions = None
        if system == 'iOS':
            from .ios_companions import prepare_companions
            companions = prepare_companions()
        # Core.start launches its worker and boot task. Resolve shared ObjC
        # superclass caches before that thread can touch any native bridge.
        # 4.3: never block the launch on the local server; the page opens when it is ready (see `ready` below).
        from .video_export import install_video_encoder
        install_video_encoder(system, self)
        self.core = get_core(data_folder(self.paths.data, system), system, device_locale(), wait=False)
        if system == 'iOS':
            # Toga calls startup synchronously inside didFinishLaunchingWithOptions.
            # A background text response may arrive as soon as that method returns.
            try:
                from . import notify_native
                notify_native.install_ios(self)
            except Exception as exc:
                print('notifications:', type(exc).__name__)
        if companions is not None:
            from .ios_companions import observe_tv_actions
            self._tv_action_observer = observe_tv_actions(self.core)
        self.main_window = toga.MainWindow(title=self.formal_name)
        look = launch_appearance(self.core, self.system_dark(system))
        self.launch_background = look['background']
        self.main_window.title = look['title']
        if system == 'iOS':
            from .ios_webview import InlineWebView
            view_type = InlineWebView
        else:
            view_type = toga.WebView
        self.webview = view_type(style=Pack(height=1, background_color=self.launch_background))
        splash = toga.Box(style=Pack(direction='column', flex=1, align_items='center',
                                     justify_content='center', background_color=self.launch_background))
        if look['logo'].is_file():
            try:
                splash.add(toga.ImageView(look['logo'], style=Pack(width=112, height=112)))
            except (OSError, ValueError):
                pass  # A missing or damaged user image must still allow sign-in.
        title_style = Pack(
            color=look['foreground'], margin_top=12, text_align='center',
            font_size=max(14, look['size']),
            font_weight='bold' if look['bold'] else 'normal',
            font_style='italic' if look['italic'] else 'normal',
        )
        title_label = toga.Label(look['title'], style=title_style)
        splash.add(title_label)
        set_launch_wallpaper(splash, look, system, self._impl.native)
        content = toga.Box(children=[splash, self.webview], style=Pack(direction='column'))

        def show_page():
            if splash in content.children:
                content.remove(splash)
                del self.webview.style.height
                self.webview.style.flex = 1

        # Navigation completion doesn't imply that the async first render ran.
        self.core.native_page_ready = lambda: self.on_ui_thread(show_page)
        def update_title(name):
            title = name or 'TeleGraph'
            def apply():
                self.main_window.title = title
                if system == 'Android':
                    from java import jclass
                    self._impl.native.setTitle(title)
                    self._impl.native.setTaskDescription(jclass('android.app.ActivityManager$TaskDescription')(title))
                elif system == 'iOS':
                    scene = self.main_window._impl.native.windowScene
                    if scene is not None:
                        scene.title = title
            if system == 'iOS':
                self.on_main_thread(apply)
            else:
                self.loop.call_soon_threadsafe(apply)
        self.core.native_display_name = update_title
        if system == 'Android':
            self.core.native_home_name = lambda name: self.loop.call_soon_threadsafe(
                self.update_android_home, name or 'TeleGraph', bool(name))
        if self.core.prefs:
            update_title(self.core.prefs.values.get('app_display_name'))
        self.main_window.content = content
        self.main_window.show()
        if system == 'iOS':
            try:
                set_apple_typeface(title_label, look['font'])
            except (AttributeError, NameError, TypeError, ValueError):
                pass  # Keep the system font if the device cannot resolve a typeface.
        elif system == 'Android':
            set_android_typeface(title_label, look['font'])
        def ready(job):
            try:
                port = job.result()
            except Exception as exc:  # The worker could not open its server: say so on the launch screen.
                print('startup:', type(exc).__name__, exc)
                from tg_ascii.i18n import tr
                self.on_ui_thread(lambda: setattr(title_label, 'text', tr('TeleGraph could not start. Close and open it again.')))
                return
            if companions is not None:
                self.core.loop.call_soon_threadsafe(companions.attach, self.core)
            self.on_ui_thread(lambda: self.start_web_interface(system, port, show_page))

        self.core.started.add_done_callback(ready)

    def start_web_interface(self, system, port, show_page):
        from .native_ui import WindowVisibility
        core = self.core
        visibility = WindowVisibility(core, self.resumed)
        self.chat_window_visibility = visibility.changed
        if system in ('Android', 'iOS'):
            try:
                from .home_icons import HomeIcons
                HomeIcons(self).install()
            except Exception as exc:
                print('home icons:', type(exc).__name__)
        self.adapt_chrome(system)
        self.main_window.on_hide = lambda widget, **kw: visibility.changed('main', False)
        self.main_window.on_show = lambda widget, **kw: visibility.changed('main', True)
        top, bottom = self.safe_area(system)
        core.ios_on_mac = self.on_mac(system)
        mac = '&mac=1' if core.ios_on_mac else ''
        self._port, self._system = port, system
        self._page_query = f'?t={self.core.token}&platform={system}&top={top}&bottom={bottom}{mac}'
        if system == 'iOS':
            # The first scene can already be active by the time the local server is ready.
            # Queue its visibility before SwiftUI can request chats or News.
            self.install_ios_foreground_observer()
        # 4.0: «Diseños» (a native design: «Clásico» or «Moderno») shows the native interface instead of the page.
        core.native_interface_changed = lambda enabled: self.on_ui_thread(lambda: self.switch_interface(enabled))
        if not (core.native_interface_enabled() and self.attach_native_interface()):
            self.webview.url = f'http://127.0.0.1:{port}/{self._page_query}'
        # Let WebKit/Chromium display its normal error screen if navigation fails.
        self.core.loop.call_soon_threadsafe(self.core.loop.call_later, 5, self.on_ui_thread, show_page)
        if system == 'iOS' and not mac:
            self.install_safe_area_timer(system)

    def native_root(self):
        """4.0: the host of the native interface: TGNativeRoot.swift (rubicon) on iOS, TGNativeRoot.kt
        (Chaquopy) on Android. None elsewhere or when the build does not carry it."""
        from .native_ui import AndroidRoot, AppleRoot
        try:
            if self._system == 'iOS':
                from rubicon.objc import ObjCClass
                return AppleRoot(ObjCClass('TGNativeRoot'), self.main_window._impl.native)
            if self._system == 'Android':
                from java import jclass
                return AndroidRoot(jclass('org.tgas.nativeui.TGNativeRoot'), self._impl.native)
        except Exception as exc:
            print('native interface:', type(exc).__name__)
        return None

    def attach_native_interface(self):
        """4.0: the native interface (SwiftUI on iOS 17+, Compose on Android) in the window. False
        where it cannot be shown: the page stays."""
        root = self.native_root()
        try:
            return bool(root and root.supported and root.attach(self._port, self.core.token))
        except Exception as exc:
            print('native interface:', type(exc).__name__)
            return False

    def switch_interface(self, enabled):
        """The switch changed (from either interface): show the other one at once."""
        self.refresh_chat_windows()
        if enabled and self.attach_native_interface():
            return
        root = self.native_root()
        if root is None:
            return
        try:
            root.detach()
        except Exception as exc:
            print('native interface:', type(exc).__name__)
        page = f'http://127.0.0.1:{self._port}/{self._page_query}'
        if self.webview.url != page:
            self.webview.url = page

    def refresh_chat_windows(self, port_changed=False):
        refresh = getattr(self, 'reload_ios_chat_windows', None) or getattr(self, 'reload_android_chat_windows', None)
        if refresh is not None:
            refresh(port_changed)

    def native_interface_attached(self):
        root = self.native_root()
        try:
            return bool(root and root.attached)
        except Exception:
            return False

    def system_dark(self, system):
        if system == 'iOS':
            return self.main_window._impl.native.traitCollection.userInterfaceStyle == 2
        if system == 'Android':
            configuration = self._impl.native.getResources().getConfiguration()
            return configuration.uiMode & 0x30 == 0x20
        return True

    def update_android_home(self, title, request_pin=False):
        from java import jclass
        launcher = jclass('org.tgas.launcher.LauncherActivity')
        launcher.updateHomeShortcut(self._impl.native, title, request_pin)

    def resumed(self):
        """Back in the foreground: repair the local server if the system closed
        it (iOS does that to suspended apps) and reconnect to Telegram. If the
        server needed another port, the page is reloaded at the new address."""
        import asyncio
        core = self.core
        if self._system == 'iOS':
            # on_show can precede activation. A slow server repair must never
            # mark the app visible after a subsequent switch to the background.
            self._ios_resume_pending = True
            self.ios_became_active()

        def after(future):
            try:
                port = future.result()
            except Exception as exc:
                print('resume:', exc)
                return
            if port != self._port:
                self._port = port
                url = f'http://127.0.0.1:{port}/{self._page_query}'
                def reload_pages():
                    if self.native_interface_attached():
                        self.native_root().set_port(port, core.token)
                    else:
                        self.webview.url = url
                    self.refresh_chat_windows(port_changed=True)
                self.on_ui_thread(reload_pages)
            if self._system != 'iOS':
                asyncio.run_coroutine_threadsafe(core.api_app_visible(), core.loop)
        asyncio.run_coroutine_threadsafe(core.resume(), core.loop).add_done_callback(after)
        pending_apk = getattr(self, 'continue_pending_apk', None)
        if pending_apk is not None:
            # Give an activity result from the setting the first chance to continue.
            self.loop.call_soon_threadsafe(self.loop.call_later, .5, pending_apk)

    def on_ui_thread(self, work):
        if self._system == 'iOS':
            self.on_main_thread(work)
        else:
            self.loop.call_soon_threadsafe(work)

    def ios_became_active(self):
        """Read UIKit on the main queue and reconcile visibility on the core's queue."""
        import asyncio
        from rubicon.objc import ObjCClass
        if ObjCClass('UIApplication').sharedApplication.applicationState != 0:
            return  # Inactive or launched in the background for a notification.
        core = self.core
        resumed = getattr(self, '_ios_resume_pending', False)
        self._ios_resume_pending = False

        async def reconcile():
            # Check here, after any queued background write from the push delegate.
            # Control Center and permission prompts also cause activation events.
            if (resumed or core.in_background) and getattr(core, 'host_windows_visible', None) is not False:
                await core.api_app_visible()

        asyncio.run_coroutine_threadsafe(reconcile(), core.loop)

    def install_ios_foreground_observer(self):
        """Cover both orders of scene activation and local server startup."""
        from rubicon.objc import Block, ObjCClass, objc_id
        if not hasattr(self, '_active_observer'):
            center = ObjCClass('NSNotificationCenter').defaultCenter
            queue = ObjCClass('NSOperationQueue').mainQueue
            self._foreground_block = Block(lambda note: self.resumed(), None, objc_id)
            self._active_block = Block(lambda note: self.ios_became_active(), None, objc_id)
            self._foreground_observer = center.addObserverForName_object_queue_usingBlock_(
                'UIApplicationWillEnterForegroundNotification', None, queue, self._foreground_block)
            self._active_observer = center.addObserverForName_object_queue_usingBlock_(
                'UIApplicationDidBecomeActiveNotification', None, queue, self._active_block)
        self.ios_became_active()

    @staticmethod
    def on_mac(system):
        """The iOS app running on an Apple silicon Mac (TestFlight / App Store)."""
        if system != 'iOS':
            return False
        try:
            from rubicon.objc import ObjCClass
            info = ObjCClass('NSProcessInfo').processInfo

            def flag(name):
                # rubicon may hand back the getter itself (always truthy).
                value = getattr(info, name)
                return bool(value() if callable(value) else value)
            result = flag('isiOSAppOnMac') or flag('isMacCatalystApp')
            print('on Mac:', result)
            return result
        except Exception:
            return False

    def install_safe_area_timer(self, system):
        """Track window layout immediately; retain polling for old source builds."""
        from rubicon.objc import Block, ObjCClass, objc_id
        previous = getattr(self, '_native_viewport', None)
        if previous:
            previous.detach()
        timer = getattr(self, '_safe_area_timer', None)
        if timer:
            timer.invalidate()
            self._safe_area_timer = None
        try:
            self._native_viewport = ObjCClass('TGNativeViewport').attachToWebView_(self.webview._impl.native)
            if self._native_viewport:
                return
        except Exception:
            pass  # Older builds without this native class keep the safe fallback.
        last = {}

        def tick(timer):
            top, bottom = self.safe_area(system)
            if last.get('value') == (top, bottom) and last.get('applied'):
                return
            last['value'] = (top, bottom)
            script = ("(function(){if(!window.tgBack)return 'wait';var r=document.documentElement.style;"
                      f"r.setProperty('--top','{top}px');r.setProperty('--bottom','{bottom}px');return 'ok';}})()")

            def done(result, error):
                last['applied'] = str(result) == 'ok'
            try:
                self.webview._impl.native.evaluateJavaScript_completionHandler_(script, Block(done, None, objc_id, objc_id))
            except Exception as exc:
                print('safe area script:', type(exc).__name__, exc)

        self._safe_area_block = Block(tick, None, objc_id)
        self._safe_area_timer = ObjCClass('NSTimer').scheduledTimerWithTimeInterval_repeats_block_(
            1.0, True, self._safe_area_block)

    def safe_area(self, system):
        """Space to leave at the top (status bar / notch) and bottom (home bar)
        of the page, in points (= CSS px). Measured against where the WebView
        really is: with the navigation bar hidden, Toga leaves it taller than
        the screen and shifted up."""
        if system != 'iOS':
            return 0, 0
        try:
            web = self.webview._impl.native
            window = self.main_window._impl.native  # the UIWindow
            insets = window.safeAreaInsets
            frame = web.convertRect_toView_(web.bounds, None)
            screen = window.bounds
            top = insets.top - frame.origin.y
            bottom = (frame.origin.y + frame.size.height) - (screen.size.height - insets.bottom)
            return max(0, round(top)), max(0, round(bottom))
        except Exception as exc:
            print('safe area:', exc)
            return 0, 0

    def adapt_chrome(self, system):
        try:
            if system == 'iOS':
                from rubicon.objc import ObjCClass
                controller = self.main_window._impl.native.rootViewController
                if hasattr(controller, 'setNavigationBarHidden_animated_'):
                    controller.setNavigationBarHidden_animated_(True, False)
                rgb = bytes.fromhex(self.launch_background[1:])
                color = ObjCClass('UIColor').colorWithRed_green_blue_alpha_(*(channel / 255 for channel in rgb), 1.0)
                self.main_window._impl.native.backgroundColor = color
                controller.view.backgroundColor = color
                # Let the page handle the notch and home bar with CSS
                # env(safe-area-inset-*) instead of WebKit shifting the content.
                web = self.webview._impl.native
                web.scrollView.contentInsetAdjustmentBehavior = 2  # Never
                web.scrollView.bounces = False
                pinch = web.scrollView.pinchGestureRecognizer
                if pinch is not None:
                    pinch.enabled = False
                web.setOpaque_(False)
                web.backgroundColor = color
                from . import ios_liquid_glass
                ios_liquid_glass.install(self)
                try:
                    from . import native_dialogs
                    native_dialogs.install_ios(self)
                except Exception as exc:
                    print('native dialogs:', type(exc).__name__)
                self.install_ios_opener()
                self.install_ios_icon_switcher()
                self.install_ios_biometric()
                self.install_watch_bridge()
                from . import qr_native
                qr_native.install_ios(self)
                from . import voice_native
                voice_native.install_ios(self)
                from . import ios_calls
                ios_calls.install(self)
                try:
                    from . import ios_windows
                    ios_windows.install(self)
                except Exception as exc:
                    print('windows:', type(exc).__name__, exc)
            elif system == 'Android':
                activity = self._impl.native
                bar = activity.getSupportActionBar()
                if bar is not None:
                    bar.hide()
                from android.graphics import Color
                window = activity.getWindow()
                # Android 15+ draws apps edge to edge: the bars are transparent
                # and show the window background, so paint that too.
                color = Color.parseColor(self.launch_background)
                window.getDecorView().setBackgroundColor(color)
                window.setStatusBarColor(color)
                window.setNavigationBarColor(color)
                self.install_back_button(activity)
                self.install_file_picker(activity)
                self.install_android_opener(activity)
                self.install_icon_switcher(activity)
                self.install_quit(activity)
                self.install_android_biometric(activity)
                try:
                    from . import native_dialogs
                    native_dialogs.install_android(self, activity)
                except Exception as exc:
                    print('native dialogs:', type(exc).__name__)
                from . import qr_native
                qr_native.install_android(self, activity)
                from . import notify_native
                notify_native.install_android(self, activity)
                from . import voice_native
                voice_native.install_android(self, activity)
                from . import android_calls, android_screen_share
                android_screen_share.install(self, activity)
                android_calls.install(self, activity)
                try:
                    # Group voice/video chats and conferences: the desktop's
                    # manager on the same native library (android_group_calls).
                    from . import android_group_calls
                    android_group_calls.install(self.core.native_call_permission)
                    self.core.native_group_call_manager = partial(
                        android_group_calls.AndroidGroupCallManager, core=self.core)
                except Exception as exc:
                    print('group calls:', type(exc).__name__)
                from . import wear_sync
                wear_sync.install_phone(self.core, activity)
                self.install_android_windows(activity)
        except Exception as exc:  # Cosmetic only: never block start-up.
            print('chrome:', exc)


    def install_android_windows(self, activity):
        """A chat in its own system window: a separate task showing the page in
        its window mode (ChatWindowActivity), as split screen or free-form."""
        from java import dynamic_proxy, jclass
        from urllib.parse import quote
        window_class = jclass('org.tgas.windows.ChatWindowActivity')
        core = self.core

        class Result(dynamic_proxy(jclass('java.lang.Runnable'))):
            def __init__(self, callback, value):
                super().__init__()
                self.callback = callback
                self.value = value

            def run(self):
                self.callback(self.value)

        class Visibility(dynamic_proxy(jclass('org.tgas.windows.ChatWindowActivity$Visibility'))):
            def changed(listener, identifier, visible):
                self.chat_window_visibility(str(identifier), bool(visible))

        window_class.setVisibilityListener(Visibility())

        def configure(port_changed=False):
            window_class.configure(int(core.port), core.token, core.native_interface_enabled())

        configure()
        self.reload_android_chat_windows = configure

        def open_window(peer, name, account, done):
            def run():
                try:
                    if core.account != account or core.locked:
                        done(False)
                    elif core.native_interface_enabled():
                        window_class.openNative(activity, int(peer), str(name), account, Result(done, True), Result(done, False))
                    else:
                        url = (f'http://127.0.0.1:{core.port}/?t={core.token}&platform=Android&chat={int(peer)}'
                               f'&window=1&account={quote(account, safe="")}&top=0&bottom=0')
                        window_class.open(activity, int(peer), str(name), account, url)
                        done(True)
                except Exception as exc:
                    print('window:', type(exc).__name__)
                    done(False)
            self.loop.call_soon_threadsafe(run)
        core.native_window = open_window

    def install_back_button(self, activity):
        """Android back: one step back in the interface; from the chat list,
        send the app to the background (like Telegram) instead of closing it."""
        try:
            from java import dynamic_proxy
            from android.window import OnBackInvokedCallback, OnBackInvokedDispatcher
        except ImportError:
            return  # Android < 13: the system default applies.

        app = self

        class Back(dynamic_proxy(OnBackInvokedCallback)):
            def onBackInvoked(self):
                async def ask():
                    try:
                        result = await app.webview.evaluate_javascript('window.tgBack ? tgBack() : false')
                    except Exception:
                        result = False
                    if str(result).strip('"').lower() != 'true':
                        activity.moveTaskToBack(True)
                app.loop.create_task(ask())

        self._back = Back()
        activity.getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
            OnBackInvokedDispatcher.PRIORITY_DEFAULT, self._back)


    def install_file_picker(self, activity):
        """Android: attachments come from the system picker (ACTION_OPEN_DOCUMENT);
        each chosen file is copied to the core's private staging folder."""
        from android.content import Intent
        from android.provider import OpenableColumns
        from java import jarray, jclass
        import threading
        app, core = self, self.core

        def copy(uris, done):
            files = []
            resolver = activity.getContentResolver()
            for uri in uris:
                try:
                    name = 'file'
                    cursor = resolver.query(uri, None, None, None, None)
                    if cursor is not None:
                        try:
                            column = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                            if column >= 0 and cursor.moveToFirst():
                                name = cursor.getString(column) or name
                        finally:
                            cursor.close()
                    target = core.staging_path(name)
                    stream = resolver.openInputStream(uri)
                    buffer = jarray('B')(1 << 16)  # JNI signature of byte
                    size = 0
                    try:
                        with target.open('wb') as output:
                            while True:
                                count = stream.read(buffer)
                                if count < 0:
                                    break
                                output.write(bytes(buffer)[:count])
                                size += count
                    finally:
                        stream.close()
                    target.chmod(0o600)
                    files.append({'key': target.name, 'name': name, 'size': size})
                except Exception as exc:
                    print('picker copy:', exc)
            done(files)

        def document_intent(kind):
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType('audio/*' if kind == 'audio' else '*/*')
            if kind in ('media', 'gallery'):
                types = jarray(jclass('java.lang.String'))(['image/*', 'video/*'])
                intent.putExtra(Intent.EXTRA_MIME_TYPES, types)
            intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, True)
            return intent

        def gallery_intent():
            """The system photo picker (Android 13+, or its backport through
            Google Play services); the document picker otherwise."""
            from android.provider import MediaStore
            try:
                limit = int(MediaStore.getPickImagesMaxLimit())
            except Exception:
                limit = 0
            if limit <= 1:
                return document_intent('gallery')
            intent = Intent(MediaStore.ACTION_PICK_IMAGES)
            from java import jint
            # A Python int would pick the long overload, which the picker reads as 0.
            # 4.3: up to 100 (the core sends them as albums of 10), within what the picker allows.
            intent.putExtra(MediaStore.EXTRA_PICK_IMAGES_MAX, jint(min(100, limit)))
            return intent

        def camera(kind, done):
            """Photo or video from the camera app, saved straight into our cache."""
            from android.provider import MediaStore
            from androidx.core.content import FileProvider
            from java.io import File
            from pathlib import Path
            import time
            shared = Path(str(activity.getCacheDir().getAbsolutePath())) / 'shared'
            shared.mkdir(parents=True, exist_ok=True)
            video = kind == 'video_camera'
            name = time.strftime('%Y%m%d-%H%M%S') + ('.mp4' if video else '.jpg')
            output = shared / name
            uri = FileProvider.getUriForFile(activity, activity.getPackageName() + '.fileprovider', File(str(output)))
            intent = Intent(MediaStore.ACTION_VIDEO_CAPTURE if video else MediaStore.ACTION_IMAGE_CAPTURE)
            intent.putExtra(MediaStore.EXTRA_OUTPUT, uri)
            intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION)

            def complete(code, data):
                def move():
                    files = []
                    try:
                        if code == -1 and output.exists() and output.stat().st_size:
                            target = core.staging_path(name)
                            import shutil
                            shutil.move(str(output), target)
                            target.chmod(0o600)
                            files.append({'key': target.name, 'name': name, 'size': target.stat().st_size})
                    except Exception as exc:
                        print('camera:', exc)
                    finally:
                        output.unlink(missing_ok=True)
                    done(files)
                threading.Thread(target=move, daemon=True).start()
            app._impl.start_activity(intent, on_complete=complete)

        def pick(kind, done):
            def start():
                if kind in ('camera', 'video_camera'):
                    # The round recorder declares CAMERA. Android then requires
                    # the grant even when we launch the external camera app.
                    from .voice_native import ask_android_permission

                    def open_camera():
                        try:
                            if core.locked:
                                done([])
                            else:
                                camera(kind, done)
                        except Exception as exc:
                            print('camera:', exc)
                            done([])

                    def allowed(ok):
                        if ok:
                            app.loop.call_soon_threadsafe(open_camera)
                        else:
                            done([])

                    ask_android_permission(app, activity, 'android.permission.CAMERA', 7303, allowed)
                    return
                intent = gallery_intent() if kind == 'gallery' else document_intent(kind)

                def complete(code, data):
                    uris = []
                    if code == -1 and data is not None:  # RESULT_OK
                        clip = data.getClipData()
                        if clip is not None:
                            uris = [clip.getItemAt(index).getUri() for index in range(min(clip.getItemCount(), 10))]
                        elif data.getData() is not None:
                            uris = [data.getData()]
                    if not uris:
                        done([])
                        return
                    threading.Thread(target=copy, args=(uris, done), daemon=True).start()
                try:
                    app._impl.start_activity(intent, on_complete=complete)
                except Exception as exc:
                    print('picker:', exc)
                    done([])
            app.loop.call_soon_threadsafe(start)

        core.native_picker = pick


    def install_android_opener(self, activity):
        """Copy files away from the UI thread; launch Android activities on it."""
        from android.content import ClipData, ContentValues, Intent
        from android.net import Uri
        from android.os import Build
        from java.io import File
        from androidx.core.content import FileProvider
        import mimetypes
        import shutil
        import threading
        from pathlib import Path
        import json
        import time
        shared = Path(str(activity.getCacheDir().getAbsolutePath())) / 'shared'
        # 3.5.1: an APK waiting for «Install unknown apps». Android may close the
        # app while the user is in that setting; the installation then continues
        # when TeleGraph comes back, from this note and the copy it names.
        pending_note = shared.parent / 'pending-apk.json'
        installing = threading.Lock()

        def pending_copy(take=False):
            with installing:
                try:
                    data = json.loads(pending_note.read_text())
                    copy = Path(data['copy'])
                    fresh = 0 <= time.time() - float(data['stamp']) <= 900
                    valid = (fresh and copy.suffix.lower() == '.apk' and copy.is_file()
                             and copy.resolve().parent.parent == shared.resolve())
                except (OSError, ValueError, KeyError, TypeError):
                    return None
                if take or not valid:
                    pending_note.unlink(missing_ok=True)
                return copy if valid else None

        def mark_pending(copy):
            with installing:
                pending_note.write_text(json.dumps({'copy': str(copy), 'stamp': time.time()}))

        # Copies from the last session go, except an APK still waiting to install.
        kept = pending_copy()
        if shared.is_dir():
            for entry in shared.iterdir():
                if kept is None or entry.resolve() != kept.resolve().parent:
                    shutil.rmtree(entry, ignore_errors=True)
        app = self

        def may_install():
            return Build.VERSION.SDK_INT < 26 or activity.getPackageManager().canRequestPackageInstalls()

        def installer_intent(uri):
            intent = Intent(Intent.ACTION_VIEW)
            intent.setDataAndType(uri, 'application/vnd.android.package-archive')
            intent.setClipData(ClipData.newRawUri('', uri))
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
            return intent

        def continue_pending_apk():
            """Back from the setting after Android closed the app: start the installer."""
            try:
                if pending_copy() is None or not may_install():
                    return  # Nothing waiting, or still not allowed: the note expires by itself.
                copy = pending_copy(take=True)
                if copy is not None:
                    uri = FileProvider.getUriForFile(activity, activity.getPackageName() + '.fileprovider', File(str(copy)))
                    activity.startActivity(installer_intent(uri))
            except Exception as exc:
                print('install (resumed):', exc)
        self.continue_pending_apk = continue_pending_apk
        self.loop.call_later(1.5, continue_pending_apk)

        def provided(target):
            from tempfile import mkdtemp

            shared.mkdir(parents=True, exist_ok=True)
            directory = Path(mkdtemp(dir=shared))
            copy = directory / Path(target).name
            try:
                shutil.copyfile(target, copy)
                uri = FileProvider.getUriForFile(activity, activity.getPackageName() + '.fileprovider', File(str(copy)))
                return uri, mimetypes.guess_type(copy.name)[0] or 'application/octet-stream', directory
            except Exception:
                shutil.rmtree(directory, ignore_errors=True)
                raise

        def save(target, active):
            """MediaStore publishes only a complete copy; failures remove its row."""
            from android.provider import MediaStore
            from java.lang import Integer
            name, mime = Path(target).name, mimetypes.guess_type(target)[0] or 'application/octet-stream'
            values = ContentValues()
            values.put(MediaStore.MediaColumns.DISPLAY_NAME, name)
            values.put(MediaStore.MediaColumns.MIME_TYPE, mime)
            values.put(MediaStore.MediaColumns.RELATIVE_PATH, 'Download/TG-ASCII')
            # Chaquopy cannot select between ContentValues' numeric overloads
            # for a Python int. MediaStore expects the java.lang.Integer one.
            values.put(MediaStore.MediaColumns.IS_PENDING, Integer(1))
            resolver = activity.getContentResolver()
            uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
            if uri is None:
                raise OSError('Could not create the downloaded file')
            try:
                stream = resolver.openOutputStream(uri)
                if stream is None:
                    raise OSError('Could not open the downloaded file')
                try:
                    with open(target, 'rb') as source:
                        while True:
                            if not active():
                                raise PermissionError('The active account changed.')
                            chunk = source.read(1 << 16)
                            if not chunk:
                                break
                            stream.write(chunk)
                finally:
                    stream.close()
                if not active():
                    raise PermissionError('The active account changed.')
                values = ContentValues()
                values.put(MediaStore.MediaColumns.IS_PENDING, Integer(0))
                resolver.update(uri, values, None, None)
            except Exception:
                resolver.delete(uri, None, None)
                raise

        def save_gallery(target, active):
            """Save a photo or video directly into the Android device gallery."""
            from android.os import Environment
            from android.provider import MediaStore
            from java.lang import Integer
            name = Path(target).name
            suffix = Path(target).suffix.lower()
            mime = mimetypes.guess_type(name)[0] or 'application/octet-stream'
            is_video = mime.startswith('video/') or suffix in ('.mp4', '.mov', '.m4v', '.webm', '.mkv')
            if Build.VERSION.SDK_INT >= 29:
                values = ContentValues()
                values.put(MediaStore.MediaColumns.DISPLAY_NAME, name)
                values.put(MediaStore.MediaColumns.MIME_TYPE, mime if (mime.startswith('image/') or mime.startswith('video/')) else ('video/mp4' if is_video else 'image/jpeg'))
                values.put(MediaStore.MediaColumns.RELATIVE_PATH, 'Movies/TG-ASCII' if is_video else 'Pictures/TG-ASCII')
                values.put(MediaStore.MediaColumns.IS_PENDING, Integer(1))
                resolver = activity.getContentResolver()
                collection = MediaStore.Video.Media.EXTERNAL_CONTENT_URI if is_video else MediaStore.Images.Media.EXTERNAL_CONTENT_URI
                uri = resolver.insert(collection, values)
                if uri is None:
                    raise OSError('Could not create gallery entry')
                try:
                    stream = resolver.openOutputStream(uri)
                    if stream is None:
                        raise OSError('Could not open gallery entry')
                    try:
                        with open(target, 'rb') as source:
                            while True:
                                if not active():
                                    raise PermissionError('The active account changed.')
                                chunk = source.read(1 << 16)
                                if not chunk:
                                    break
                                stream.write(chunk)
                    finally:
                        stream.close()
                    if not active():
                        raise PermissionError('The active account changed.')
                    values = ContentValues()
                    values.put(MediaStore.MediaColumns.IS_PENDING, Integer(0))
                    resolver.update(uri, values, None, None)
                except Exception:
                    resolver.delete(uri, None, None)
                    raise
                return str(uri)  # Where it is, for the download history.
            else:
                folder = Path(str(Environment.getExternalStoragePublicDirectory(
                    Environment.DIRECTORY_MOVIES if is_video else Environment.DIRECTORY_PICTURES
                ).getAbsolutePath())) / 'TG-ASCII'
                folder.mkdir(parents=True, exist_ok=True)
                dest = folder / name
                shutil.copyfile(target, dest)
                scan = Intent(Intent.ACTION_MEDIA_SCANNER_SCAN_FILE, Uri.fromFile(File(str(dest))))
                activity.sendBroadcast(scan)

        def opener(kind, target, done):
            owner, backend = app.core.account, app.core.backend

            def active():
                return (not app.core.locked and app.core.account == owner
                        and app.core.backend is backend)

            def choose_destination():
                mime = mimetypes.guess_type(Path(target).name)[0] or 'application/octet-stream'
                if Path(target).suffix.lower() == '.apk':
                    mime = 'application/vnd.android.package-archive'
                intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
                intent.addCategory(Intent.CATEGORY_OPENABLE)
                intent.setType(mime)
                intent.putExtra(Intent.EXTRA_TITLE, Path(target).name)

                def complete(code, data):
                    uri = data.getData() if code == -1 and data is not None else None
                    if uri is None:
                        done(None)
                        return
                    def copy_zip():
                        resolver = activity.getContentResolver()
                        try:
                            stream = resolver.openOutputStream(uri)
                            if stream is None:
                                raise OSError('document unavailable')
                            try:
                                with open(target, 'rb') as source:
                                    while active():
                                        piece = source.read(64 * 1024)
                                        if not piece:
                                            break
                                        stream.write(piece)
                                    else:
                                        raise PermissionError('account')
                            finally:
                                stream.close()
                            try:
                                # The download history can open it again later.
                                resolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                            except Exception:
                                pass
                            done(str(uri))
                        except Exception:
                            try:
                                from android.provider import DocumentsContract
                                DocumentsContract.deleteDocument(resolver, uri)
                            finally:
                                done(False)
                    threading.Thread(target=copy_zip, name='tg-zip-destination', daemon=True).start()
                try:
                    if not active():
                        raise PermissionError('account')
                    app._impl.start_activity(intent, on_complete=complete)
                except Exception:
                    done(False)

            def install_apk(uri, directory):
                """«Abrir» on an APK starts Android's package installer (3.5.1, point 9)."""
                copy = Path(directory) / Path(target).name

                def launch():
                    try:
                        if not active():
                            raise PermissionError('The active account changed.')
                        activity.startActivity(installer_intent(uri))
                    except Exception as exc:
                        shutil.rmtree(directory, ignore_errors=True)
                        print('install:', exc)
                        done(False)
                    else:
                        done(True)  # The copy stays until the next start: the installer reads it later.

                # Android 8+: the user allows TeleGraph once under «Install unknown apps»
                # (REQUEST_INSTALL_PACKAGES). Ask there first and continue on return.
                if may_install():
                    launch()
                    return
                from android.provider import Settings

                def returned(code, data):
                    if not may_install():
                        pending_copy(take=True)
                        shutil.rmtree(directory, ignore_errors=True)
                        done(None)  # Not allowed: the user cancelled, not an error.
                    elif pending_copy(take=True) is not None:
                        launch()
                    else:
                        done(True)  # The return to the foreground already started the installer.
                try:
                    mark_pending(copy)
                    settings = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                      Uri.parse('package:' + activity.getPackageName()))
                    app._impl.start_activity(settings, on_complete=returned)
                except Exception as exc:
                    print('install settings:', exc)
                    pending_copy(take=True)
                    launch()  # The installer then offers the same setting itself.

            def present(prepared=None, error=None):
                directory = prepared[2] if isinstance(prepared, tuple) else None
                try:
                    if error is not None:
                        raise error
                    if not active():
                        raise PermissionError('The active account changed.')
                    if kind == 'url':
                        intent = Intent(Intent.ACTION_VIEW, Uri.parse(target))
                    elif kind == 'save_gallery':
                        done(prepared if isinstance(prepared, str) else True)
                        return
                    else:
                        uri, mime, directory = prepared
                        if kind == 'file' and Path(target).suffix.lower() == '.apk':
                            install_apk(uri, directory)
                            return
                        if kind == 'file':
                            intent = Intent(Intent.ACTION_VIEW)
                            intent.setDataAndType(uri, mime)
                            intent.setClipData(ClipData.newRawUri('', uri))
                            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
                            try:
                                activity.startActivity(intent)
                                done(True)
                                return
                            except Exception:
                                pass
                            intent = Intent.createChooser(intent, None)
                            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
                        else:
                            intent = Intent(Intent.ACTION_SEND)
                            intent.setType(mime)
                            intent.putExtra(Intent.EXTRA_STREAM, uri)
                            intent.setClipData(ClipData.newRawUri('', uri))
                            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                            intent = Intent.createChooser(intent, None)
                            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    activity.startActivity(intent)
                except Exception as exc:
                    if directory is not None:
                        shutil.rmtree(directory, ignore_errors=True)
                    print('open:', exc)
                    done(False)
                else:
                    done(True)

            def prepare():
                prepared, error = None, None
                try:
                    if not active():
                        raise PermissionError('The active account changed.')
                    if kind == 'save_gallery':
                        prepared = save_gallery(target, active)
                    else:
                        prepared = provided(target)
                except Exception as exc:
                    error = exc
                app.loop.call_soon_threadsafe(present, prepared, error)

            def present_location():
                """3.5.1: open a copy the user saved before (gallery or a chosen folder)."""
                try:
                    if not active():
                        raise PermissionError('The active account changed.')
                    uri = Uri.parse(target)
                    if str(uri.getScheme()) != 'content':
                        raise ValueError('Not a saved document')
                    resolver = activity.getContentResolver()
                    resolver.openFileDescriptor(uri, 'r').close()  # Still there and still readable.
                    mime = resolver.getType(uri) or 'application/octet-stream'
                    intent = Intent(Intent.ACTION_VIEW)
                    intent.setDataAndType(uri, str(mime))
                    intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
                    try:
                        activity.startActivity(intent)
                    except Exception:
                        chooser = Intent.createChooser(intent, None)
                        chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
                        activity.startActivity(chooser)
                except Exception as exc:
                    print('open saved copy:', exc)
                    done(False)
                else:
                    done(True)

            if kind in ('choose', 'save'):
                app.loop.call_soon_threadsafe(choose_destination)
            elif kind == 'location':
                app.loop.call_soon_threadsafe(present_location)
            elif kind == 'url':
                app.loop.call_soon_threadsafe(present)
            else:
                threading.Thread(target=prepare, name='tg-file-export', daemon=True).start()
        self.core.native_open = opener

    def install_ios_opener(self):
        """Links with openURL; files: open (Quick Look preview, with its own share
        button), save / share (share sheet: Save to Files, other apps)."""
        import ctypes
        from rubicon.objc import Block, NSObject, ObjCClass, objc_id, objc_method
        app = self
        open_completions = set()

        def top_controller():
            # 4.0: a native sheet or the photo viewer may already be on screen;
            # present over it (the window's root cannot present twice).
            root = app.main_window._impl.native.rootViewController
            while True:
                presented = root.presentedViewController
                if presented is None:
                    return root
                leaving = presented.isBeingDismissed
                if callable(leaving):
                    leaving = leaving()
                if leaving:
                    return root
                root = presented

        class Preview(NSObject):
            @objc_method
            def documentInteractionControllerViewControllerForPreview_(self, controller):
                return top_controller()

            @objc_method
            def documentInteractionControllerDidEndPreview_(self, controller) -> None:
                release = self.release_file
                self.release_file = None
                if release is not None:
                    release()

        class ShareDismissal(NSObject):
            @objc_method
            def presentationControllerDidDismiss_(self, presentation) -> None:
                if self.finished is not None:
                    self.finished()

        def opener(kind, target, done, *, release=None):
            owner, backend = app.core.account, app.core.backend
            def run():
                completion = None
                delegate = None
                try:
                    if app.core.locked or app.core.account != owner or app.core.backend is not backend:
                        done(False)
                        return
                    NSURL = ObjCClass('NSURL')
                    root = top_controller()
                    if kind == 'url':
                        url = NSURL.URLWithString(target)
                        if url is None:
                            done(False)
                            return
                        def opened(success):
                            open_completions.discard(completion)
                            done(bool(success))

                        completion = Block(opened, None, ctypes.c_bool)
                        open_completions.add(completion)
                        ObjCClass('UIApplication').sharedApplication.openURL_options_completionHandler_(
                            url, ObjCClass('NSDictionary').dictionary(), completion)
                        return
                    url = NSURL.fileURLWithPath(target)
                    if kind == 'save_gallery':
                        import mimetypes
                        from rubicon.objc.runtime import load_library
                        load_library('Photos')  # Not linked by default: without it the class lookup fails.
                        PHPhotoLibrary = ObjCClass('PHPhotoLibrary')
                        PHAssetChangeRequest = ObjCClass('PHAssetChangeRequest')
                        suffix = Path(target).suffix.lower()
                        mime = mimetypes.guess_type(target)[0] or ''
                        is_video = mime.startswith('video/') or suffix in ('.mp4', '.mov', '.m4v', '.webm')

                        def changes():
                            if is_video:
                                PHAssetChangeRequest.creationRequestForAssetFromVideoAtFileURL_(url)
                            else:
                                PHAssetChangeRequest.creationRequestForAssetFromImageAtFileURL_(url)

                        def saved_cb(success, _error):
                            open_completions.discard(completion)
                            open_completions.discard(change_block)
                            if release is not None:
                                release()
                            done(bool(success))

                        change_block = Block(changes, None)
                        completion = Block(saved_cb, None, ctypes.c_bool, objc_id)
                        open_completions.add(change_block)
                        open_completions.add(completion)
                        PHPhotoLibrary.sharedPhotoLibrary().performChanges_completionHandler_(change_block, completion)
                        return
                    if kind == 'save':
                        try:
                            UIDocumentPickerViewController = ObjCClass('UIDocumentPickerViewController')
                            picker = UIDocumentPickerViewController.alloc().initForExportingURLs_asCopy_([url], True)
                            if picker is not None:
                                delegate = ShareDismissal.alloc().init()
                                def finish_picker():
                                    open_completions.discard(delegate)
                                    if release is not None:
                                        release()
                                delegate.finished = finish_picker
                                open_completions.add(delegate)
                                picker.valueForKey_('presentationController').delegate = delegate
                                root.presentViewController_animated_completion_(picker, True, None)
                                done(True)
                                return
                        except Exception:
                            pass
                    if kind == 'file':
                        controller = ObjCClass('UIDocumentInteractionController').interactionControllerWithURL_(url)
                        app._document_delegate = Preview.alloc().init()
                        app._document_delegate.release_file = release
                        app._document_controller = controller
                        controller.delegate = app._document_delegate
                        if controller.presentPreviewAnimated_(True):
                            done(True)
                            return
                        bounds = root.view.bounds
                        if controller.presentOpenInMenuFromRect_inView_animated_(bounds, root.view, True):
                            done(True)
                            return
                    controller = ObjCClass('UIActivityViewController').alloc().initWithActivityItems_applicationActivities_(
                        [url], None)
                    horizontal_size = root.traitCollection.horizontalSizeClass
                    if callable(horizontal_size):
                        horizontal_size = horizontal_size()
                    compact = horizontal_size == 1
                    presented = controller
                    if compact:
                        # UIKit can force a narrow popover when this WebView is
                        # presenting. Give the system activity its own phone sheet.
                        presented = ObjCClass('UINavigationController').alloc().initWithRootViewController_(controller)
                        presented.setNavigationBarHidden_animated_(True, False)
                        presented.setModalPresentationStyle_(1)  # UIModalPresentationPageSheet
                    else:
                        popover = controller.valueForKey_('popoverPresentationController')
                        if popover is not None:  # iPad and Mac: anchor at the centre
                            popover.sourceView = root.view
                            bounds = root.view.bounds
                            from rubicon.objc import CGRect
                            popover.sourceRect = CGRect((bounds.size.width / 2, bounds.size.height / 2), (1, 1))

                    def cleanup():
                        if completion in open_completions:
                            open_completions.discard(completion)
                            open_completions.discard(delegate)
                            if delegate is not None:
                                delegate.finished = None
                            controller.completionWithItemsHandler = None
                            if release is not None:
                                release()

                    def finished(_activity, _completed, _items, _error):
                        if compact and presented.valueForKey_('presentingViewController') is not None:
                            presented.dismissViewControllerAnimated_completion_(True, None)
                        cleanup()

                    completion = Block(finished, None, objc_id, ctypes.c_bool, objc_id, objc_id)
                    open_completions.add(completion)
                    controller.completionWithItemsHandler = completion
                    root.presentViewController_animated_completion_(presented, True, None)
                    if compact:
                        delegate = ShareDismissal.alloc().init()
                        delegate.finished = cleanup
                        open_completions.add(delegate)
                        presented.valueForKey_('presentationController').delegate = delegate
                    done(True)
                except Exception as exc:
                    open_completions.discard(completion)
                    open_completions.discard(delegate)
                    print('open:', exc)
                    done(False)
            self.on_main_thread(run)
        self.core.native_open = opener

    def on_main_thread(self, work):
        """iOS: run UIKit work on the main thread. Callbacks queued on the
        app's asyncio loop do not run there (see install_safe_area_timer)."""
        from rubicon.objc import Block, ObjCClass
        pending = getattr(self, '_main_blocks', None)
        if pending is None:
            pending = self._main_blocks = set()

        def run():
            try:
                work()
            finally:
                pending.discard(block)
        block = Block(run, None)
        pending.add(block)
        ObjCClass('NSOperationQueue').mainQueue.addOperationWithBlock_(block)

    def install_ios_icon_switcher(self):
        """Alternative icons shipped in the asset catalog (tools/patch_ids.py)."""
        from rubicon.objc import Block, ObjCClass, objc_id
        pending = set()

        def switch(name, done):
            target = None if name == 'default' else f'AppIcon-{name}'

            def run():
                try:
                    application = ObjCClass('UIApplication').sharedApplication
                    supports = application.supportsAlternateIcons
                    if not (supports() if callable(supports) else supports):
                        done(False)
                        return

                    def selected():
                        try:
                            value = application.alternateIconName
                            value = value() if callable(value) else value
                            return (str(value) if value is not None else None) == target
                        except Exception:
                            # A failed UIKit query must still complete the appearance request.
                            return False

                    if selected():
                        done(True)
                        return

                    def finished(error):
                        pending.discard(block)
                        # Verify what UIKit actually selected before recording the launcher choice.
                        self.on_main_thread(lambda: done(selected()))

                    block = Block(finished, None, objc_id)
                    pending.add(block)
                    try:
                        application.setAlternateIconName_completionHandler_(target, block)
                    except Exception:
                        pending.discard(block)
                        raise
                except Exception as exc:
                    print('icon:', exc)
                    done(False)
            self.on_main_thread(run)
        self.core.native_icon = switch

    def install_icon_switcher(self, activity):
        """Android: one launcher <activity-alias> per icon (tools/patch_ids.py);
        enable the chosen one, disable the rest."""
        from android.content import ComponentName, Intent
        from android.content.pm import PackageManager
        from .native_logos import NATIVE_LOGOS

        package = str(activity.getPackageName())
        aliases = {name: f'{package}.Icon{name.capitalize()}' for name in NATIVE_LOGOS}
        known = set(aliases.values())
        launcher = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setPackage(package)
        app = self

        def switch(name, done):
            def run():
                try:
                    manager = activity.getPackageManager()
                    matches = manager.queryIntentActivities(launcher, 0)
                    active = {str(matches.get(i).activityInfo.name) for i in range(matches.size())} & known
                    target = aliases[name]
                    if target not in active:
                        manager.setComponentEnabledSetting(ComponentName(package, target),
                                                           PackageManager.COMPONENT_ENABLED_STATE_ENABLED,
                                                           PackageManager.DONT_KILL_APP)
                    for previous in active - {target}:
                        manager.setComponentEnabledSetting(ComponentName(package, previous),
                                                           PackageManager.COMPONENT_ENABLED_STATE_DISABLED,
                                                           PackageManager.DONT_KILL_APP)
                    if app.core.prefs:
                        app.update_android_home(app.core.prefs.values.get('app_display_name') or 'TeleGraph')
                    icons = getattr(app.core, 'home_icons', None)
                    if icons:
                        try:
                            icons.host.rebind(activity)
                        except Exception as exc:
                            print('home icon alias:', type(exc).__name__)
                    done(True)
                except Exception as exc:
                    print('icon:', exc)
                    done(False)
            app.loop.call_soon_threadsafe(run)
        self.core.native_icon = switch

    def install_ios_biometric(self):
        """Face ID / Touch ID, or the device passcode, through LocalAuthentication."""
        import ctypes
        from rubicon.objc import Block, ObjCClass, objc_id
        from rubicon.objc.runtime import load_library
        load_library('LocalAuthentication')
        POLICY = 2  # LAPolicyDeviceOwnerAuthentication: biometrics, then the passcode
        app = self

        def available():
            try:
                return bool(ObjCClass('LAContext').alloc().init().canEvaluatePolicy_error_(POLICY, None))
            except Exception as exc:
                print('biometric:', exc)
                return False

        def authenticate(reason, done):
            def run():
                try:
                    context = ObjCClass('LAContext').alloc().init()
                    app._la_context = context

                    def reply(success, error):
                        app._la_block = None
                        done(bool(success))
                    app._la_block = Block(reply, None, ctypes.c_bool, objc_id)
                    context.evaluatePolicy_localizedReason_reply_(POLICY, reason, app._la_block)
                except Exception as exc:
                    print('biometric:', exc)
                    done(False)
            app.on_main_thread(run)
        self.core.native_biometric_available = available
        self.core.native_biometric = authenticate

    def install_watch_bridge(self):
        """Apple Watch companion: answers its WatchConnectivity requests with the
        core ({"json": request} -> {"json": answer}); Telegram stays on the phone."""
        import asyncio
        import json
        import os
        from pathlib import Path
        from rubicon.objc import NSObject, ObjCBlock, ObjCClass, objc_id, objc_method
        from rubicon.objc.runtime import load_library
        try:
            load_library('WatchConnectivity')
            WCSession = ObjCClass('WCSession')
            supported = WCSession.isSupported
            if not (supported() if callable(supported) else supported):
                return
        except Exception as exc:
            print('watch:', exc)
            return
        core = self.core

        def history_json(rows):
            # Leave room for the WCSession envelope. The watch can ask for
            # preceding rows with before=first.id. Never split a message.
            page, size = [], 2
            for row in reversed(rows):
                item = json.dumps(row, ensure_ascii=False, default=str, separators=(',', ':'))
                cost = max(len(item.encode()), len(item.encode('utf-16-le'))) + 1
                if page and size + cost > 48 * 1024:
                    break
                page.append(item)
                size += cost
            return '[' + ','.join(reversed(page)) + ']'

        def answer(session, message):
            request = {}
            owner = getattr(core, 'account', None)
            backend = getattr(core, 'backend', None)
            try:
                body = json.loads(str(message.objectForKey_('json')))
                if not isinstance(body, dict):
                    raise ValueError('Invalid request')
                request = body
                if request.get('op') in ('send', 'voice_check', 'story_reply', 'story_react') and not request.get('account'):
                    raise ValueError('The active account changed.')
                future = asyncio.run_coroutine_threadsafe(core.watch_request(request), core.loop)
                try:
                    result = future.result(timeout=28)
                except TimeoutError:
                    # Do not let a timed-out lookup enqueue a reply after the caller retries.
                    future.cancel()
                    raise
            except Exception as exc:
                from tg_ascii.auth import error_message
                result = {'error': error_message(exc)}
            if getattr(core, 'locked', False) and request.get('op') not in ('config', 'appearance'):
                # The lock can land between the coroutine returning and this delegate replying.
                if not isinstance(result, dict) or 'error' not in result:
                    from tg_ascii.i18n import tr
                    result = {'error': tr('Unlock your messages')}
                result['code'] = 'locked'
            elif request.get('op') not in ('config', 'appearance') and (
                    owner != getattr(core, 'account', None) or backend is not getattr(core, 'backend', None)):
                result = {'error': 'The active account changed.'}
            elif (request.get('op') == 'messages' and isinstance(result, list)
                  and type(request.get('peer')) is int and request['peer'] >= -2_000_000_000_000):
                return history_json(result)
            return json.dumps(result, ensure_ascii=False, default=str)

        def receive_file(file):
            # 3.6: a voice message from the watch. The file is deleted when this returns: copy it.
            import shutil
            try:
                request = json.loads(str(file.metadata.objectForKey_('json')))
                if request.get('op') != 'voice':
                    return
                source = Path(str(file.fileURL.path))
                suffix = source.suffix.lower()
                if suffix not in ('.caf', '.m4a'):
                    return
                target = Path(str(core.staging_path('watch-voice')) + suffix)
                shutil.copyfile(source, target)
                os.chmod(target, 0o600)
            except Exception as exc:
                print('watch voice:', type(exc).__name__)
                return
            future = asyncio.run_coroutine_threadsafe(core.watch_voice(target, request), core.loop)

            def finished(done):
                if not done.cancelled() and done.exception() is not None:
                    print('watch voice:', type(done.exception()).__name__)
            future.add_done_callback(finished)

        class WatchBridge(NSObject):
            @objc_method
            def session_activationDidCompleteWithState_error_(self, session, state: int, error) -> None:
                print('watch session state:', state)

            @objc_method
            def sessionDidBecomeInactive_(self, session) -> None:
                pass

            @objc_method
            def sessionDidDeactivate_(self, session) -> None:
                session.activateSession()  # Another watch was paired.

            @objc_method
            def session_didReceiveFile_(self, session, file) -> None:
                receive_file(file)

            @objc_method
            def session_didReceiveMessage_replyHandler_(self, session, message, reply) -> None:
                text = answer(session, message)
                answer_dict = ObjCClass('NSDictionary').dictionaryWithObject_forKey_(text, 'json')
                ObjCBlock(reply, None, objc_id)(answer_dict.ptr)

        self._watch_bridge = WatchBridge.alloc().init()
        session = WCSession.defaultSession
        session.delegate = self._watch_bridge
        session.activateSession()

        last_reset = None

        def invalidate_news(*, reset=True):
            nonlocal last_reset
            import uuid
            try:
                # Application context replaces earlier updates. A News-only refresh
                # must retain any pending reset without invalidating the cache again.
                context = {'newsRevision': uuid.uuid4().hex}
                if reset:
                    last_reset = context['newsRevision']
                if last_reset:
                    context['watchReset'] = last_reset
                session.updateApplicationContext_error_(context, None)
            except Exception:
                pass  # The watch also revalidates the account on every foreground request.
        self.core.native_invalidate_watch_news = invalidate_news

    def install_android_biometric(self, activity):
        """The system's confirm-credential screen: fingerprint, face, PIN or pattern,
        whichever the device uses (KeyguardManager)."""
        from android.content import Context
        app = self

        def keyguard():
            return activity.getSystemService(Context.KEYGUARD_SERVICE)

        def available():
            try:
                return bool(keyguard().isDeviceSecure())
            except Exception as exc:
                print('biometric:', exc)
                return False

        def authenticate(reason, done):
            def run():
                try:
                    intent = keyguard().createConfirmDeviceCredentialIntent('TeleGraph', reason)
                    if intent is None:
                        done(False)
                        return
                    app._impl.start_activity(intent, on_complete=lambda code, data: done(code == -1))
                except Exception as exc:
                    print('biometric:', exc)
                    done(False)
            app.loop.call_soon_threadsafe(run)
        self.core.native_biometric_available = available
        self.core.native_biometric = authenticate

    def install_quit(self, activity):
        """Android: close the task and end the process (the core has already
        saved its local copy and closed the sessions)."""
        app = self

        def quit_now():
            def run():
                try:
                    activity.finishAndRemoveTask()
                finally:
                    from java.lang import System
                    app.loop.call_later(0.4, lambda: System.exit(0))
            app.loop.call_soon_threadsafe(run)
        self.core.native_quit = quit_now


def main():
    app = TgAsciiMobile('TeleGraph', 'org.tgas.tg_ascii_mobile')
    if system_name() == 'iOS':
        from .notify_native import install_apns_delegate
        install_apns_delegate(app)
        from . import siri
        siri.install(app)
    return app
