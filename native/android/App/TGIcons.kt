// 4.0: the line icons of the web interface's «Iconos» control style (web/presentation.js), drawn
// from the same 24-unit paths, so a person who chose icons sees the same ones here.
package org.tgas.nativeui

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.unit.dp

object TGIcons {
    // presentation.js `paths`, circles written as arcs.
    private val PATHS = mapOf(
        "<" to "m15 5-7 7 7 7",
        "≡" to "M5 6h14M5 12h14M5 18h14",
        "⋯" to "M4 12a1 1 0 1 0 2 0a1 1 0 1 0 -2 0M11 12a1 1 0 1 0 2 0a1 1 0 1 0 -2 0M18 12a1 1 0 1 0 2 0a1 1 0 1 0 -2 0",
        "+" to "m9 17 8-8a3 3 0 0 0-4-4L5 13a5 5 0 0 0 7 7l8-8",
        "✎" to "M13 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-8M16 3l5 5M9 15l1-5 8-8 4 4-8 8Z",
        "×" to "M6 6l12 12M18 6 6 18",
        "chats" to "M21 11a9 9 0 0 1-9 9H4l-3 2 1-7A9 9 0 1 1 21 11Z",
        // 5.1.1: the bar of the search in the chat: the calendar, the list of results and the arrows.
        "▦" to "M6 4h12a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM4 10h16M8 2v4M16 2v4",
        "≣" to "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
        "▲" to "m6 15 6-6 6 6",
        "▼" to "m6 9 6 6 6-6",
    )
    private val cache = HashMap<String, ImageVector>()

    /** The line icon for a control's symbol, or null when the web has none (the control shows its text). */
    fun of(symbol: String): ImageVector? {
        val path = PATHS[symbol] ?: return null
        return cache.getOrPut(symbol) {
            // 5.1: «<» (back) points the other way in Arabic, Hebrew or Persian, as the system's own back arrow.
            ImageVector.Builder(symbol, 24.dp, 24.dp, 24f, 24f, autoMirror = symbol == "<")
                .addPath(addPathNodes(path), stroke = SolidColor(Color.Black), strokeLineWidth = 1.8f,
                    strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round)
                .build()
        }
    }
}
