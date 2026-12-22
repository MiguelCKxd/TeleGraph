// Share the existing bottom bar's route selection. Do not mount an adjacent screen (which
// may load a feed or request permissions) until its gesture has actually been committed.
package org.tgas.nativeui

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.pager.PagerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.util.VelocityTracker
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.LayoutDirection
import kotlin.math.abs

internal fun tgSectionMode(mode: String): Boolean = mode == "mixed" || mode == "folders"

/** Logical step within the already filtered list. A folder always has first refusal.
 * A drag that starts on an interior page cannot also switch sections on the same release. */
internal fun tgSectionStep(dx: Float, rtl: Boolean, page: Int, pages: Int): Int {
    if (dx == 0f || page !in 0 until pages) return 0
    val step = if ((dx < 0f) != rtl) 1 else -1
    return if (page + step in 0 until pages) 0 else step
}

internal fun tgSectionRelease(dx: Float, dy: Float, width: Float, density: Float, distance: Float,
                              vx: Float, vy: Float, idle: Long): Boolean {
    if (width <= 0f || density <= 0f || abs(dx) <= abs(dy) * 1.3f) return false
    val required = minOf(width * 0.26f, 104f * density) * distance
    val fling = idle in 0L..75L && vx * dx > 0f && abs(vx) >= 850f * density && abs(vx) > abs(vy) * 1.3f
    return abs(dx) >= required || (fling && abs(dx) >= required * 0.35f)
}

internal class TGSectionSwipe(val mode: String, val tabs: List<TGTab>, val from: Int,
                              val allowed: () -> Boolean, val choose: (TGTab) -> Unit)

internal val LocalTGSectionSwipe = compositionLocalOf<TGSectionSwipe?> { null }

@Composable
internal fun rememberTGSectionSwipe(store: TGStore, state: TGState, tabs: List<TGTab>, shown: TGTab,
                                    enabled: Boolean, choose: (TGTab) -> Unit): TGSectionSwipe? {
    val mode = LocalTGTheme.current.presentation.chatSwipeMode
    val from = tabs.indexOf(shown)
    if (!enabled || !tgSectionMode(mode) || tabs.size < 2 || from < 0) return null
    val select by rememberUpdatedState(choose)
    val account = state.account ?: return null
    val revision = state.revision
    return remember(store, mode, tabs, from, account, revision) {
        TGSectionSwipe(mode, tabs, from, allowed = {
            // Check again on UP. Switching accounts, a lock, or a panel opening between
            // frames must not turn a cancelled drag into a navigation action.
            val shell = store.state.value
            val calls = store.calls.state.value
            val contacts = store.contacts.state.value
            shell.account == account && shell.revision == revision && !shell.locked &&
                shell.stage == TGStage.READY && !shell.busy && store.panel.value == null &&
                !store.downloads.state.value.showing && store.sharing.state.value.request == null &&
                calls.sheet == null && calls.question == null && contacts.form == null &&
                (shown != TGTab.Contacts || contacts.selection == null)
        }, choose = { select(it) })
    }
}

/** On Chats this lives INSIDE HorizontalPager, outside its rows. In Main, row actions and
 * horizontal children get the event first. The pager then gets every drag with a folder
 * to move to. The other roots use the same path outside their own scrollable content. */
@Composable
internal fun Modifier.tgSectionSwipe(swipe: TGSectionSwipe?, pager: PagerState? = null,
                                     ids: List<Long?> = emptyList(), page: Int = 0): Modifier {
    if (swipe == null) return this
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    val view = LocalView.current
    val distance = LocalTGTheme.current.presentation.swipeScale
    return pointerInput(swipe, pager, ids, page, rtl, distance) {
        val pages = if (pager == null) 1 else ids.size
        fun ready() = view.hasWindowFocus() && swipe.allowed() && (pager == null ||
            (!pager.isScrollInProgress && pager.settledPage == page && pager.currentPage == page &&
                pager.currentPageOffsetFraction == 0f && pager.pageCount == pages))
        awaitEachGesture {
            val down = awaitFirstDown(requireUnconsumed = false)
            val width = size.width.toFloat()
            if (!ready() || width <= 0f || currentEvent.changes.size != 1) return@awaitEachGesture
            if (pager != null && swipe.mode == "mixed" &&
                !swipeFoldersHere(true, down.position.x, width, density)) return@awaitEachGesture
            var target: TGTab? = null
            var step = 0
            var lastMove = down.uptimeMillis
            val speed = VelocityTracker()
            speed.addPosition(lastMove, down.position)
            while (true) {
                val point = awaitPointerEvent().changes.singleOrNull() ?: break
                if (point.id != down.id || point.isConsumed || size.width.toFloat() != width) break
                val delta = point.position - down.position
                if (target == null) {
                    if (!point.pressed || point.uptimeMillis - down.uptimeMillis >= viewConfiguration.longPressTimeoutMillis) break
                    if (delta.getDistance() <= viewConfiguration.touchSlop) continue
                    if (abs(delta.x) <= abs(delta.y) * 1.3f) break
                    step = tgSectionStep(delta.x, rtl, page, pages)
                    if (step == 0) break
                    target = swipe.tabs.getOrNull(swipe.from + step) ?: break
                }
                point.consume()
                if (!point.pressed) {
                    if (tgSectionStep(delta.x, rtl, page, pages) != step || !ready()) break
                    val velocity = speed.calculateVelocity()
                    if (tgSectionRelease(delta.x, delta.y, width, density, distance,
                            velocity.x, velocity.y, point.uptimeMillis - lastMove)) swipe.choose(target)
                    break
                }
                lastMove = point.uptimeMillis
                speed.addPosition(lastMove, point.position)
            }
        }
    }
}
