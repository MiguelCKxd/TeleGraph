package org.tgas.nativeui

import android.opengl.GLES11Ext.GL_TEXTURE_EXTERNAL_OES
import android.opengl.GLES20.*
import android.opengl.Matrix
import java.nio.ByteBuffer
import java.nio.ByteOrder

internal data class TGStoryFrame(val texture: Int, val width: Int, val height: Int, val rotation: Int,
                                 val mirror: Boolean, val matrix: FloatArray)

/** Both outputs sample the same camera textures. No per-frame CPU image copies or second
 * encoder. Call only with this renderer’s EGL context current on its owning thread. */
internal class TGStoryDualGL {
    companion object {
        private const val VERTEX = """
            attribute vec2 position;
            uniform mat4 transform;
            varying vec2 uv;
            varying vec2 local;
            void main() {
                gl_Position = vec4(position, 0., 1.);
                local = position;
                uv = (transform * vec4(position * .5 + .5, 0., 1.)).xy;
            }
        """
        private const val FRAGMENT = """
            #extension GL_OES_EGL_image_external : require
            precision mediump float;
            uniform samplerExternalOES image;
            uniform vec2 extent;
            uniform float radius;
            varying vec2 uv;
            varying vec2 local;
            void main() {
                float alpha = 1.;
                if (radius > 0.) {
                    vec2 d = abs(local) * extent - (extent - vec2(radius));
                    float distanceToEdge = length(max(d, vec2(0.))) + min(max(d.x, d.y), 0.) - radius;
                    alpha = clamp(.5 - distanceToEdge, 0., 1.);
                }
                gl_FragColor = vec4(texture2D(image, uv).rgb, alpha);
            }
        """

        fun texture(): Int {
            val names = IntArray(1)
            glGenTextures(1, names, 0)
            glBindTexture(GL_TEXTURE_EXTERNAL_OES, names[0])
            glTexParameteri(GL_TEXTURE_EXTERNAL_OES, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_EXTERNAL_OES, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_EXTERNAL_OES, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
            glTexParameteri(GL_TEXTURE_EXTERNAL_OES, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
            check(names[0] != 0 && glGetError() == GL_NO_ERROR)
            return names[0]
        }
    }

    private val program = glCreateProgram()
    private val transform: Int
    private val extent: Int
    private val radius: Int
    private val coords = ByteBuffer.allocateDirect(8 * 4).order(ByteOrder.nativeOrder()).asFloatBuffer().apply {
        put(floatArrayOf(-1f, -1f, 1f, -1f, -1f, 1f, 1f, 1f))
        position(0)
    }
    private val matrix = FloatArray(16)

    init {
        val status = IntArray(1)
        fun attach(type: Int, source: String) {
            val stage = glCreateShader(type)
            try {
                glShaderSource(stage, source)
                glCompileShader(stage)
                glGetShaderiv(stage, GL_COMPILE_STATUS, status, 0)
                check(status[0] != 0) { glGetShaderInfoLog(stage) }
                glAttachShader(program, stage)
            } finally { glDeleteShader(stage) }
        }
        attach(GL_VERTEX_SHADER, VERTEX)
        attach(GL_FRAGMENT_SHADER, FRAGMENT)
        glLinkProgram(program)
        glGetProgramiv(program, GL_LINK_STATUS, status, 0)
        check(status[0] != 0) { glGetProgramInfoLog(program) }
        glUseProgram(program)
        val position = glGetAttribLocation(program, "position")
        glVertexAttribPointer(position, 2, GL_FLOAT, false, 0, coords)
        glEnableVertexAttribArray(position)
        transform = glGetUniformLocation(program, "transform")
        extent = glGetUniformLocation(program, "extent")
        radius = glGetUniformLocation(program, "radius")
        glActiveTexture(GL_TEXTURE0)
        glUniform1i(glGetUniformLocation(program, "image"), 0)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        check(glGetError() == GL_NO_ERROR)
    }

    fun draw(width: Int, height: Int, main: TGStoryFrame, second: TGStoryFrame, inset: TGStoryInset) {
        glDisable(GL_BLEND)
        glViewport(0, 0, width, height)
        paint(main, width, height, 0f)
        val region = inset.rect(width, height)
        if (region.radius > 0) glEnable(GL_BLEND)
        glViewport(region.left, height - region.top - region.height, region.width, region.height)
        paint(second, region.width, region.height, region.radius)
        check(glGetError() == GL_NO_ERROR)
    }

    private fun paint(frame: TGStoryFrame, w: Int, h: Int, corner: Float) {
        // Apply the inverse centre crop before the producer's own texture transform.
        val aspect = if (frame.rotation % 180 == 0) frame.width.toFloat() / frame.height
            else frame.height.toFloat() / frame.width
        val ratio = (w.toFloat() / h) / aspect
        frame.matrix.copyInto(matrix)
        Matrix.translateM(matrix, 0, .5f, .5f, 0f)
        Matrix.rotateM(matrix, 0, frame.rotation.toFloat(), 0f, 0f, 1f)
        Matrix.scaleM(matrix, 0, minOf(1f, ratio) * (if (frame.mirror) -1 else 1), minOf(1f, 1f / ratio), 1f)
        Matrix.translateM(matrix, 0, -.5f, -.5f, 0f)
        glUniformMatrix4fv(transform, 1, false, matrix, 0)
        glUniform2f(extent, w * .5f, h * .5f)
        glUniform1f(radius, corner)
        glBindTexture(GL_TEXTURE_EXTERNAL_OES, frame.texture)
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4)
    }

    fun close() { glDeleteProgram(program) }
}
