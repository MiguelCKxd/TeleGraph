package org.tgas.windows;

import android.app.Activity;
import android.content.Context;
import android.content.res.Configuration;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import androidx.activity.ComponentActivity;
import org.tgas.nativeui.TGWindowsHost;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.Set;
import java.util.WeakHashMap;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.ViewGroup;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * One chat in its own system window: a separate Android task (split screen,
 * free-form windows, the recents list), using the selected design and a client bound to its account.
 */
public final class ChatWindowActivity extends ComponentActivity {
    private static final String EXTRA_URL = "org.tgas.windows.URL";
    private static final String EXTRA_TITLE = "org.tgas.windows.TITLE";
    private static final String EXTRA_NATIVE = "org.tgas.windows.NATIVE";
    private static final Handler main = new Handler(Looper.getMainLooper());
    private static final Set<ChatWindowActivity> windows = Collections.newSetFromMap(new WeakHashMap<>());
    private static final HashMap<Uri, Launch> pending = new HashMap<>();
    private static int serverPort;
    private static String serverToken;
    private static boolean nativeDesign;
    private WebView web;
    private View nativeView;
    private int renderVersion;
    private boolean waitingForSplit;
    private final String visibilityID = java.util.UUID.randomUUID().toString();
    private boolean visible;

    public interface Visibility { void changed(String id, boolean visible); }
    private static Visibility visibilityListener;

    public static void setVisibilityListener(Visibility listener) {
        visibilityListener = listener;
        for (ChatWindowActivity window : new ArrayList<>(windows)) {
            if (window.visible) listener.changed(window.visibilityID, true);
        }
    }

    @Override protected void onStart() {
        super.onStart();
        visible = true;
        if (visibilityListener != null) visibilityListener.changed(visibilityID, true);
    }

    @Override protected void onStop() {
        visible = false;
        if (visibilityListener != null) visibilityListener.changed(visibilityID, false);
        super.onStop();
    }


    private static final class Launch {
        final ArrayList<Runnable> opened = new ArrayList<>();
        final ArrayList<Runnable> fallback = new ArrayList<>();
    }

    /** Called on the UI thread after a server restart or a change between web and native designs. */
    public static void configure(int port, String token, boolean useNative) {
        if (serverPort == port && token.equals(serverToken) && useNative == nativeDesign) return;
        serverPort = port;
        serverToken = token;
        nativeDesign = useNative;
        for (ChatWindowActivity window : new ArrayList<>(windows)) {
            if (!window.isFinishing()) window.showDesign(null);
        }
    }

    private static Intent document(Context context, long peer, String title, String account) {
        Intent intent = new Intent(context, ChatWindowActivity.class);
        intent.setData(new Uri.Builder().scheme("tgas-window").authority("chat")
                .appendPath(account).appendPath(Long.toString(peer)).build());
        intent.putExtra(EXTRA_TITLE, title);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_NEW_DOCUMENT
                | Intent.FLAG_ACTIVITY_LAUNCH_ADJACENT);
        return intent;
    }

    /** From API 32 the OS can enter split screen on this launch. Earlier releases need an existing
     * multi-window session or a freeform desktop. Verify the resulting mode before acknowledging. */
    public static void openNative(Activity caller, long peer, String title, String account,
                                  Runnable opened, Runnable fallback) {
        if (Build.VERSION.SDK_INT < 24 || (!caller.isInMultiWindowMode() && Build.VERSION.SDK_INT < 32
                && !caller.getPackageManager().hasSystemFeature("android.software.freeform_window_management"))) {
            fallback.run();
            return;
        }
        Intent intent = document(caller, peer, title, account);
        Uri key = intent.getData();
        Launch underway = pending.get(key);
        if (underway != null) {
            underway.opened.add(opened);
            underway.fallback.add(fallback);
            return;
        }
        Launch launch = new Launch();
        launch.opened.add(opened);
        launch.fallback.add(fallback);
        pending.put(key, launch);
        intent.putExtra(EXTRA_NATIVE, true);
        try {
            caller.startActivity(intent);
            main.postDelayed(() -> { if (pending.get(key) == launch) complete(key, false); }, 7500);
        } catch (RuntimeException error) {
            complete(key, false);
        }
    }

    private static void complete(Uri key, boolean ok) {
        Launch callbacks = pending.remove(key);
        if (callbacks != null) {
            for (Runnable action : ok ? callbacks.opened : callbacks.fallback) action.run();
        }
    }

    /** Opens (or brings back) the window of one chat. */
    public static void open(Context context, long peer, String title, String account, String url) {
        Intent intent = document(context, peer, title, account);
        intent.putExtra(EXTRA_URL, url);
        context.startActivity(intent);
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        windows.add(this);
        waitingForSplit = state == null && getIntent().getBooleanExtra(EXTRA_NATIVE, false);
        if (waitingForSplit && serverPort > 0 && !pending.containsKey(getIntent().getData())) {
            finishAndRemoveTask();  // A deferred launch for which the in-app fallback already opened.
            return;
        }
        if (getIntent().getBooleanExtra(EXTRA_NATIVE, false) && serverPort == 0) {
            waitingForSplit = false;
            // Android can restore a document before BeeWare starts the core. Wait for its fresh
            // endpoint rather than trusting a port or token saved with the previous process.
            Intent startCore = getPackageManager().getLaunchIntentForPackage(getPackageName());
            if (startCore != null) startActivity(startCore);
            else finishAndRemoveTask();
            return;
        }
        showDesign(state);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        waitingForSplit = intent.getBooleanExtra(EXTRA_NATIVE, false);
        if ((nativeView != null) != nativeDesign || (web == null && nativeView == null)) showDesign(null);
        confirmSplit();
    }

    private void showDesign(Bundle state) {
        int version = ++renderVersion;
        if (nativeView != null) {
            View previous = nativeView;
            setContentView(new View(this));
            TGWindowsHost.release(previous, () -> {
                if (version == renderVersion && !isFinishing() && !isDestroyed()) {
                    nativeView = null;
                    render(state);
                }
            });
        } else {
            render(state);
        }
    }

    private void render(Bundle state) {
        Uri key = getIntent().getData();
        if (key == null || key.getPathSegments().size() != 2) {
            finishAndRemoveTask();
            return;
        }
        String account = key.getPathSegments().get(0);
        long peer = Long.parseLong(key.getLastPathSegment());
        String title = getIntent().getStringExtra(EXTRA_TITLE);
        if (title != null) {
            setTitle(title);
            setTaskDescription(new android.app.ActivityManager.TaskDescription(title));
        }
        clearWeb();
        if (nativeDesign && serverPort > 0) {
            try {
                nativeView = TGWindowsHost.create(this, serverPort, serverToken, peer, account);
                WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
                setContentView(nativeView);
                reserveInsets(nativeView);
                ViewCompat.requestApplyInsets(nativeView);
                confirmSplit();
            } catch (RuntimeException | LinkageError error) {
                complete(key, false);
                finishAndRemoveTask();
            }
            return;
        }
        String url = getIntent().getStringExtra(EXTRA_URL);
        if (serverPort > 0) {
            url = new Uri.Builder().scheme("http").encodedAuthority("127.0.0.1:" + serverPort).path("/")
                    .appendQueryParameter("t", serverToken).appendQueryParameter("platform", "Android")
                    .appendQueryParameter("chat", Long.toString(peer)).appendQueryParameter("window", "1")
                    .appendQueryParameter("account", account).appendQueryParameter("top", "0").appendQueryParameter("bottom", "0")
                    .build().toString();
        }
        if (url == null || !url.startsWith("http://127.0.0.1:")) {
            finishAndRemoveTask();
            return;
        }
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#08100c"));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                // Only the app's own local page; anything else opens outside.
                Uri target = request.getUrl();
                if ("127.0.0.1".equals(target.getHost())) {
                    return false;
                }
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, target));
                } catch (RuntimeException ignored) {
                }
                return true;
            }
        });
        // Match the main window: one native inset reservation, also on API 35+.
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        setContentView(web);
        reserveInsets(web);
        ViewCompat.requestApplyInsets(web);
        if (state != null && state.containsKey("web") && url.equals(state.getString("url"))) {
            web.restoreState(state.getBundle("web"));
        } else {
            web.loadUrl(url);
        }
    }

    private static void reserveInsets(View content) {
        ViewCompat.setOnApplyWindowInsetsListener(content, (view, insets) -> {
            Insets occupied = insets.getInsets(WindowInsetsCompat.Type.systemBars()
                    | WindowInsetsCompat.Type.displayCutout() | WindowInsetsCompat.Type.ime());
            ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) view.getLayoutParams();
            if (lp.leftMargin != occupied.left || lp.topMargin != occupied.top
                    || lp.rightMargin != occupied.right || lp.bottomMargin != occupied.bottom) {
                lp.setMargins(occupied.left, occupied.top, occupied.right, occupied.bottom);
                view.setLayoutParams(lp);
            }
            return insets;
        });
    }

    @Override
    protected void onPostResume() {
        super.onPostResume();
        if (waitingForSplit) {
            confirmSplit();
            main.postDelayed(() -> {
                if (!waitingForSplit || isFinishing()) return;
                if (!confirmSplit()) {
                    complete(getIntent().getData(), false);
                    finishAndRemoveTask();
                }
            }, 1200);
        }
    }

    private boolean confirmSplit() {
        if (!waitingForSplit || nativeView == null || !isInMultiWindowMode() || isInPictureInPictureMode()) return false;
        waitingForSplit = false;
        complete(getIntent().getData(), true);
        return true;
    }

    @Override
    public void onMultiWindowModeChanged(boolean multi, Configuration config) {
        super.onMultiWindowModeChanged(multi, config);
        if (multi) confirmSplit();
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        if (web != null) {
            Bundle page = new Bundle();
            web.saveState(page);
            state.putBundle("web", page);
            state.putString("url", web.getUrl());
        }
    }

    private void clearWeb() {
        if (web != null) {
            web.loadUrl("about:blank");  // pagehide closes the web window's conversation.
            if (web.getParent() instanceof ViewGroup) ((ViewGroup) web.getParent()).removeView(web);
            web.destroy();
            web = null;
        }
    }

    @Override
    protected void onDestroy() {
        windows.remove(this);
        if (waitingForSplit && isFinishing()) complete(getIntent().getData(), false);
        clearWeb();
        super.onDestroy();
    }
}
