"""Exercise the Android editor's projection, tonal mapping and selective focus on the JVM."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class PhotoEditorAndroid(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_android_photo_projection_filters_and_blur(self):
        program = '''
package org.tgas.nativeui
import kotlin.math.*

fun main() {
    val upright = floatArrayOf(0f,0f, 600f,0f, 600f,400f, 0f,400f)
    check(PhotoFrame().corners(600,400).contentEquals(upright))
    check(PhotoFrame(turns=1).corners(600,400).contentEquals(floatArrayOf(0f,400f, 0f,0f, 600f,0f, 600f,400f)))
    check(PhotoFrame(mirror=true).corners(600,400).contentEquals(floatArrayOf(600f,0f, 0f,0f, 0f,400f, 600f,400f)))
    for (q in 0..3) for (mirror in listOf(false, true)) for (angle in listOf(-45f,0f,35f)) {
        for (x in -1..1) for (y in -1..1) {
            val p = PhotoFrame(q,mirror,angle,x.toFloat(),y.toFloat()).corners(600,400)
            for (i in p.indices step 2) {
                check(p[i] in -0.001f..600.001f && p[i+1] in -0.001f..400.001f)
                val j = (i+2)%8
                val k = (i+4)%8
                val area = (p[j]-p[i])*(p[k+1]-p[i+1]) - (p[j+1]-p[i+1])*(p[k]-p[i])
                check(if (mirror) area < 0 else area > 0)
            }
        }
    }
    val fit = PhotoBox.fit(0.75f)
    check(fit.width == 0.75f && fit.height == 1f && fit.move(1f, 1f).right == 1f)
    val constrained = PhotoBox.drag(0.9f,0.8f,0.3f,0.5f,1.5f)
    check(abs(constrained.width/constrained.height - 1.5f) < 1e-5f)
    check(PhotoBox.drag(.25f,.75f,.5f,.5f,null) == PhotoBox(.25f,.5f,.5f,.75f))
    for (i in 0..255) check(abs(PhotoTuning.curve(PhotoTuning.neutral, i/255f) - i/255f) < 1e-5f)
    val row = intArrayOf(0x00308040, 0xffc15e77.toInt(), 0x7f556677, 0xff333333.toInt())
    fun filtered(settings: PhotoTuning): IntArray = IntArray(4).also {
        PhotoFilter(settings,4,3).adjust(1,row,row,row,it)
    }
    check(filtered(PhotoTuning()).contentEquals(row))
    val blurOnly = PhotoTuning(blur=PhotoBlur.RADIAL)
    check(blurOnly.blurs && !blurOnly.hasColourEdits)
    check(!blurOnly.copy(intensity = 0f).blurs)
    val independent = setOf(PhotoAdjustment.BRIGHTNESS, PhotoAdjustment.CONTRAST,
        PhotoAdjustment.EXPOSURE, PhotoAdjustment.WARMTH, PhotoAdjustment.FADE)
    for (key in PhotoAdjustment.entries) {
        val change = PhotoTuning(values=mapOf(key to 0.8f))
        check(change.hasColourEdits && !change.blurs)
        check(PhotoFilter(change, 4, 3).independent == (key in independent))
        val next = filtered(change)
        check(!next.contentEquals(row)) { key.toString() }
        check(next.contentEquals(filtered(change)))
        check(row.indices.all { (next[it] ushr 24) == (row[it] ushr 24) })
    }
    val flat = filtered(PhotoTuning(values=mapOf(PhotoAdjustment.SATURATION to -1f)))
    check(flat.all { it and 255 == (it shr 8) and 255 && it and 255 == (it shr 16) and 255 })
    val red = filtered(PhotoTuning(channels=listOf(PhotoTuning.neutral,List(5){1f},PhotoTuning.neutral,PhotoTuning.neutral)))
    check(row.indices.all { (red[it] and 0x00ff0000) == 0x00ff0000 && (red[it] and 0xffff) == (row[it] and 0xffff) })
    check(!filtered(PhotoTuning(shadows=PhotoTint(0xffff0000.toInt(),1f))).contentEquals(row))
    check(!filtered(PhotoTuning(lights=PhotoTint(0xff00ff00.toInt(),1f))).contentEquals(row))
    // The bitmap fast path modifies whole strips in place. The final partial strip
    // must not write its unused rows. Exercise all byte values, including alpha.
    val tuning = PhotoTuning(values=mapOf(PhotoAdjustment.BRIGHTNESS to 0.3f,
        PhotoAdjustment.WARMTH to -0.2f))
    val table = PhotoFilter(tuning, 64, 4)
    val tile = IntArray(320) { it * 0x01010101 }
    val original = tile.copyOf()
    table.mapChannels(tile, tile, 256)
    for (i in 0..255) {
        fun channel(shift: Int) = tile[i] ushr shift and 255
        check(channel(24) == i)
        check(channel(16) == min(i + 19, 255))
        check(channel(8) == min(i + 30, 255))
        check(channel(0) == min(i + 41, 255))
    }
    check((256..319).all { original[it] == tile[it] })
    val point = IntArray(121) { if (it == 60) -1 else 0xff000000.toInt() }
    softenPhoto(point,11,11,1)
    check((point[0] and 255)==0 && (point[60] and 255) in 1..254 && point[61]==point[59] && point[59]==point[49])
    val radial = PhotoFilter(PhotoTuning(blur=PhotoBlur.RADIAL),101,101)
    val linear = PhotoFilter(PhotoTuning(blur=PhotoBlur.LINEAR),101,101)
    check(radial.blurWeight(50,50)==0f && radial.blurWeight(0,50)==1f)
    check(linear.blurWeight(0,50)==0f && linear.blurWeight(50,0)==1f)
    val pixels = IntArray(101) { 0x7f000000 }
    radial.blend(50,pixels,IntArray(101){-1})
    check(pixels.first() == 0x7fffffff && pixels[50] == 0x7f000000 && pixels[15] in 0x7f000001..0x7ffffffe)
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            file = Path(work) / 'Photo.kt'
            file.write_text(program)
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, APP / 'TGPhotoFilters.kt', file], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.PhotoKt'], check=True)
