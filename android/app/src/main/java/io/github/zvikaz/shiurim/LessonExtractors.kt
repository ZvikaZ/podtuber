package io.github.zvikaz.shiurim

import android.net.Uri
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.extractor.DefaultExtractorsFactory
import androidx.media3.extractor.Extractor
import androidx.media3.extractor.ExtractorInput
import androidx.media3.extractor.ExtractorOutput
import androidx.media3.extractor.ExtractorsFactory
import androidx.media3.extractor.Id3Peeker
import androidx.media3.extractor.MpegAudioUtil
import androidx.media3.extractor.PositionHolder
import androidx.media3.extractor.SeekMap
import androidx.media3.extractor.metadata.id3.Id3Decoder
import androidx.media3.extractor.mp3.Mp3Extractor
import java.io.EOFException

/** the player's extractors, with mp3s of a variable bitrate that don't say their length timed by their frames */
@UnstableApi
class LessonExtractors : ExtractorsFactory {
    private val defaults = DefaultExtractorsFactory()

    override fun createExtractors(): Array<Extractor> = timed(defaults.createExtractors())

    override fun createExtractors(uri: Uri, responseHeaders: Map<String, List<String>>): Array<Extractor> =
        timed(defaults.createExtractors(uri, responseHeaders))

    private fun timed(extractors: Array<Extractor>) =
        Array(extractors.size) { if (extractors[it] is Mp3Extractor) TimedMp3Extractor() else extractors[it] }
}

/**
 * An mp3's extractor. One of a variable bitrate that doesn't say its length (no Xing, Info or VBRI frame) is timed by
 * the player by its first frame's bitrate, as if all were of it: Joshua 8 of Nach Yomi, 10:38 long, was taken for
 * 3:25, stood at its end for 7 minutes, and the next lesson began near its own end. Such an mp3 is read with an index
 * of its frames' times instead, and its length is estimated by its first frames' average until it's read through.
 */
@UnstableApi
class TimedMp3Extractor : Extractor {
    private companion object {
        const val PEEK = 64 * 1024
    }

    private lateinit var output: ExtractorOutput
    private var extractor: Extractor? = null

    override fun sniff(input: ExtractorInput) = Mp3Extractor().sniff(input)

    override fun init(output: ExtractorOutput) {
        this.output = output
    }

    override fun read(input: ExtractorInput, seekPosition: PositionHolder): Int {
        val extractor = extractor ?: chosen(input).also { extractor = it }
        return extractor.read(input, seekPosition)
    }

    override fun seek(position: Long, timeUs: Long) {
        extractor?.seek(position, timeUs)
    }

    override fun release() {
        extractor?.release()
    }

    /** Mp3Extractor, as fits the mp3: by its first frames (it's read from its start, before any seek) */
    private fun chosen(input: ExtractorInput): Extractor {
        val pace = if (input.position == 0L) runCatching { pace(input) }.getOrNull() else null
        input.resetPeekPosition()
        if (pace == null) return Mp3Extractor().also { it.init(output) }
        val (start, secondsPerByte) = pace
        val estimateUs = if (input.length == C.LENGTH_UNSET.toLong()) C.TIME_UNSET
            else ((input.length - start) * secondsPerByte * 1_000_000).toLong()
        return Mp3Extractor(Mp3Extractor.FLAG_ENABLE_INDEX_SEEKING).also { it.init(Estimated(output, estimateUs)) }
    }

    /** where the frames start, and the seconds per byte of them, if it's a variable bitrate mp3 that doesn't say its length */
    private fun pace(input: ExtractorInput): Pair<Long, Double>? {
        try {
            Id3Peeker().peekId3Data(input, Id3Decoder.NO_FRAMES_PREDICATE)  // (past its tags)
        } catch (_: EOFException) {
            return null
        }
        val start = input.peekPosition
        val head = ByteArray(PEEK)
        var read = 0
        while (read < head.size) {
            val n = input.peek(head, read, head.size - read)
            if (n == C.RESULT_END_OF_INPUT) break
            read += n
        }
        return Mp3Frames.secondsPerByteIfUntimed(head.copyOf(read))?.let { start to it }
    }

    /** the output, given the estimated length while the frames' index doesn't have it */
    private class Estimated(private val output: ExtractorOutput, private val estimateUs: Long) : ExtractorOutput by output {
        override fun seekMap(seekMap: SeekMap) = output.seekMap(
            if (seekMap.durationUs != C.TIME_UNSET || estimateUs == C.TIME_UNSET) seekMap
            else object : SeekMap by seekMap {
                override fun getDurationUs(): Long = estimateUs
            })
    }
}

@UnstableApi
object Mp3Frames {
    private val LENGTH_FRAMES = listOf("Xing", "Info", "VBRI").map { it.toByteArray() }

    /**
     * Of an mp3's first bytes (from its first frame): the seconds per byte of its frames, if they're of varying
     * bitrates and the first isn't a frame that says the mp3's length; else (it's timed right as it is) null
     */
    fun secondsPerByteIfUntimed(head: ByteArray): Double? {
        val header = MpegAudioUtil.Header()
        val bitrates = mutableSetOf<Int>()
        var at = 0
        var bytes = 0L
        var seconds = 0.0
        while (at + 4 <= head.size) {
            val word = (0 until 4).fold(0) { word, i -> (word shl 8) or (head[at + i].toInt() and 0xFF) }
            if (!header.setForHeaderData(word)) break
            if (at == 0 && LENGTH_FRAMES.any { contains(head, it, minOf(header.frameSize, head.size)) }) return null
            if (at + header.frameSize > head.size) break
            bitrates += header.bitrate
            bytes += header.frameSize
            seconds += header.samplesPerFrame.toDouble() / header.sampleRate
            at += header.frameSize
        }
        return if (bitrates.size > 1) seconds / bytes else null
    }

    private fun contains(data: ByteArray, tag: ByteArray, end: Int) =
        (0..end - tag.size).any { at -> tag.indices.all { data[at + it] == tag[it] } }
}
