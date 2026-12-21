package org.tgas.nativeui

import org.json.JSONArray
import org.json.JSONObject

/** Minute zero is Monday 00:00 in the business time zone. End times are exclusive. */
internal data class TGBusinessShift(val day: Int, val start: Int, val end: Int) {
    val valid get() = day in 0..6 && start in 0..1439 && end in 1..1440 && start != end
    val closesTomorrow get() = end < start
    val from get() = 1440 * day + start
    val until get() = 1440 * day + end + if (closesTomorrow) 1440 else 0
}

internal fun tgBusinessWeek(intervals: JSONArray): List<TGBusinessShift> = buildList {
    for (index in 0 until intervals.length()) {
        val pair = intervals.getJSONArray(index)
        var start = pair.getInt(0)
        val end = pair.getInt(1)
        require(start in 0..10080 && end in start + 1..11520)
        // The server can return a single merged range for a whole week or across Sunday night.
        while (start < end) {
            val midnight = start / 1440 * 1440
            val stop = minOf(end, midnight + 1440)
            add(TGBusinessShift(midnight / 1440 % 7, start - midnight, stop - midnight))
            start = stop
        }
    }
}.sortedBy { it.from }

internal fun tgBusinessRanges(shifts: List<TGBusinessShift>): JSONArray {
    val ranges = JSONArray()
    for (shift in shifts.sortedBy { it.from }) {
        require(shift.valid)
        ranges.put(JSONArray().put(shift.from).put(shift.until))
    }
    return ranges
}

internal data class TGBusinessPlace(val address: String, val latitude: String, val longitude: String) {
    val lat get() = latitude.trim().replace(',', '.').toDoubleOrNull()
    val lon get() = longitude.trim().replace(',', '.').toDoubleOrNull()
    val addressLength get() = address.trim().let { it.codePointCount(0, it.length) }
    val valid get() = addressLength <= MAX_LENGTH &&
        ((latitude.isBlank() && longitude.isBlank()) ||
            (address.isNotBlank() && lat?.let { it in -90.0..90.0 } == true && lon?.let { it in -180.0..180.0 } == true))
    companion object { const val MAX_LENGTH = 96 }
}
