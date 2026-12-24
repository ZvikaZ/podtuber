package io.github.zvikaz.shiurim

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class Mp3FramesTest {
    /** an MPEG-1 layer III frame, mono at 44.1kHz, of the bitrate (by its index: 1 is 32kbps, 9 is 128kbps) */
    private fun frame(bitrateIndex: Int, body: String = ""): ByteArray {
        val size = 144 * listOf(0, 32, 40, 48, 56, 64, 80, 96, 112, 128)[bitrateIndex] * 1000 / 44100
        val frame = ByteArray(size)
        byteArrayOf(0xFF.toByte(), 0xFB.toByte(), (bitrateIndex shl 4).toByte(), 0xC0.toByte()).copyInto(frame)
        body.toByteArray().copyInto(frame, 21)
        return frame
    }

    private fun mp3(vararg frames: ByteArray) = frames.reduce { a, b -> a + b }

    @Test
    fun `a variable bitrate mp3 that doesn't say its length is timed by its frames`() {
        // Nach Yomi's Joshua 8: a first frame of 128kbps, and the rest far less; the player took it for 3:25 of 10:38
        val pace = Mp3Frames.secondsPerByteIfUntimed(mp3(frame(9), frame(1), frame(1), frame(1)))!!
        assertEquals(4 * 1152 / 44100.0 / (417 + 3 * 104), pace, 1e-9)
    }

    @Test
    fun `an mp3 that says its length, or of one bitrate, is timed as it is`() {
        assertNull(Mp3Frames.secondsPerByteIfUntimed(mp3(frame(9, "Xing"), frame(1), frame(5))))
        assertNull(Mp3Frames.secondsPerByteIfUntimed(mp3(frame(9, "Info"), frame(1), frame(5))))
        assertNull(Mp3Frames.secondsPerByteIfUntimed(mp3(frame(5), frame(5), frame(5))))
        assertNull(Mp3Frames.secondsPerByteIfUntimed("not an mp3 at all".toByteArray()))
    }
}
