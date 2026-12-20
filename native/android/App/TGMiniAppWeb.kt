package org.tgas.nativeui

import android.annotation.SuppressLint
import android.graphics.Bitmap
import android.os.Build
import android.view.MotionEvent
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import androidx.webkit.WebMessageCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import java.io.ByteArrayInputStream
import java.util.UUID

internal fun tgMiniWebSupported(): Boolean = runCatching {
    WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT) &&
        WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)
}.getOrDefault(false)

private class TGMiniNavigation(private val page: TGMiniPage) : WebViewClient() {
    var gone = false
    /** 5.1: this load failed (Chromium's error page is showing): its «finished» is not the app being ready. */
    private var failedLoad = false
    /** Reset once a page loads. */
    private var attempts = 0

    override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
        val raw = request.url.toString()
        val destination = TGMiniAppPolicy.origin(raw) ?: return true
        if (!request.isForMainFrame || destination == page.origin) return false
        // 5.1: a redirect while the app first loads is where it lands. Before, it was blocked: blank page.
        if (request.isRedirect && page.firstLoad && view === page.view && page.apps.active(page)) {
            page.land(destination)
            page.listen(view)
            return false
        }
        if (request.hasGesture()) page.offerLink(raw, gesture = true)
        return true
    }

    override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
        // Also runs on subresources, before any connection to the HTTP server on loopback.
        // 5.1: blob: and data: never reach the network (workers, media and images the page made itself); they
        // were answered 403 and some apps stayed blank.
        if (!request.isForMainFrame && request.url.scheme?.lowercase().let { it == "blob" || it == "data" }) return null
        val destination = TGMiniAppPolicy.origin(request.url.toString())
        if (destination != null && (!request.isForMainFrame || destination == page.origin)) return null
        return WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", emptyMap(), ByteArrayInputStream(ByteArray(0)))
    }

    override fun onPageStarted(view: WebView, url: String, favicon: Bitmap?) {
        if (view !== page.view || !page.apps.active(page)) return
        if (TGMiniAppPolicy.origin(url) != page.origin) {
            view.stopLoading()
            page.apps.fail()
        } else {
            failedLoad = false
            page.resetControls()
        }
    }

    override fun onPageFinished(view: WebView, url: String) {
        if (failedLoad) return
        if (view === page.view && page.apps.active(page) && TGMiniAppPolicy.origin(url) == page.origin) {
            attempts = 0
            page.ready()
        }
    }

    override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
        if (!request.isForMainFrame || view !== page.view || !page.apps.active(page)) return
        retryLaunch(view, request, error.errorCode in setOf(ERROR_CONNECT, ERROR_HOST_LOOKUP, ERROR_TIMEOUT, ERROR_IO))
    }

    override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, error: WebResourceResponse) {
        if (!request.isForMainFrame || !page.firstLoad || view !== page.view || !page.apps.active(page)) return
        retryLaunch(view, request, error.statusCode in setOf(408, 502, 503, 504))
    }

    // Only the idempotent first GET may be repeated. Never replay a form, payment, TLS failure or 429.
    private fun retryLaunch(view: WebView, request: WebResourceRequest, temporary: Boolean) {
        if (failedLoad) return
        failedLoad = true
        if (!temporary || request.method != "GET" || !page.firstLoad || attempts >= 2) {
            page.apps.fail()
            return
        }
        page.resetControls()
        val attempt = ++attempts
        view.postDelayed({
            if (!gone && failedLoad && attempt == attempts && view === page.view && page.apps.active(page)) view.reload()
        }, if (attempt == 1) 900L else 2_500L)
    }

    override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
        gone = true
        if (view === page.view && page.apps.active(page)) page.apps.fail()
        return true
    }
}

@SuppressLint("SetJavaScriptEnabled", "ClickableViewAccessibility")
private fun TGMiniPage.configure(web: WebView, navigation: TGMiniNavigation) {
    // Set the profile first, before accessing cookies, settings or the page itself.
    if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
        WebViewCompat.setProfile(web, "mini-" + UUID.nameUUIDFromBytes(requireNotNull(apps.account).toByteArray()))
    }
    web.isSaveEnabled = false
    if (Build.VERSION.SDK_INT >= 26) web.importantForAutofill = android.view.View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
    web.settings.apply {
        allowFileAccess = false
        allowContentAccess = false
        mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
        setGeolocationEnabled(false)
        javaScriptCanOpenWindowsAutomatically = false
        setSupportMultipleWindows(false)
        mediaPlaybackRequiresUserGesture = true
        domStorageEnabled = true
        javaScriptEnabled = true
    }
    CookieManager.getInstance().setAcceptThirdPartyCookies(web, false)
    web.webViewClient = navigation
    web.setOnTouchListener { _, event ->
        if (event.actionMasked == MotionEvent.ACTION_UP) touched()
        false // The WebView still receives every gesture and handles accessibility clicks.
    }
    web.webChromeClient = object : WebChromeClient() {
        override fun onPermissionRequest(request: PermissionRequest) = request.deny()
    }
    // Never hand downloads (possibly including credentials) to another app.
    web.setDownloadListener { _, _, _, _, _ -> }
    listen(web)
    web.addOnLayoutChangeListener { _, _, top, right, bottom, _, oldTop, oldRight, oldBottom ->
        if (bottom - top != oldBottom - oldTop || right != oldRight) viewport()
    }
    // Only the HTTPS URL returned by Telegram. Never pass the local core's URL, token or headers.
    web.loadUrl(url)
}

/** The bridge and its listener, for the origin the app is on now (again after a redirect at launch). */
internal fun TGMiniPage.listen(web: WebView) {
    runCatching { WebViewCompat.removeWebMessageListener(web, "TeleGraph") }
    script?.remove()
    val origins = setOf(origin)
    WebViewCompat.addWebMessageListener(web, "TeleGraph", origins) { sender, message, sourceOrigin, main, proxy ->
        if (main && sender === view && TGMiniAppPolicy.origin(sourceOrigin.toString()) == origin &&
            message.type == WebMessageCompat.TYPE_STRING && apps.active(this)) {
            message.data?.let { document.accept(proxy, it) }?.let(::receive)
        }
    }
    script = WebViewCompat.addDocumentStartJavaScript(web, TGMiniDocument.bootstrap + "\n" + bridge, origins)
}

@Composable
internal fun TGMiniBrowser(page: TGMiniPage, modifier: Modifier) {
    val context = LocalContext.current
    val owner = LocalView.current.findViewTreeLifecycleOwner()
    var browser by remember(page, context, owner) { mutableStateOf<WebView?>(null) }
    DisposableEffect(page, context, owner) {
        val navigation = TGMiniNavigation(page)
        val web = runCatching { WebView(context) }.getOrNull()
        val observer = LifecycleEventObserver { _, event ->
            if (web != null && !navigation.gone && page.apps.active(page)) when (event) {
                Lifecycle.Event.ON_PAUSE -> { page.emit("deactivated"); web.onPause() }
                Lifecycle.Event.ON_RESUME -> { web.onResume(); page.emit("activated") }
                else -> Unit
            }
        }
        page.view = web
        if (web == null || runCatching { page.configure(web, navigation) }.isFailure) {
            if (page.apps.active(page)) page.apps.fail()
        } else {
            browser = web
            owner?.lifecycle?.addObserver(observer)
        }
        onDispose {
            owner?.lifecycle?.removeObserver(observer)
            if (page.view === web) {
                page.resetControls()
                page.script = null
                page.view = null
            }
            if (web != null) {
                if (!navigation.gone) web.stopLoading()
                web.destroy()
            }
        }
    }
    val background = page.background ?: LocalTGTheme.current.background
    browser?.let { web ->
        AndroidView(factory = { web }, modifier = modifier, update = { it.setBackgroundColor(background.toArgb()) })
    }
}
