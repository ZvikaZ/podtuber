package io.github.zvikaz.shiurim

import android.content.ComponentName
import android.content.Intent
import android.media.MediaMetadata
import android.media.browse.MediaBrowser
import android.media.session.MediaController
import android.media.session.PlaybackState
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit

/**
 * A lesson on to the next, as the car has it (see [CarPlayerTest]), with Nach Yomi's Joshua 8: a variable bitrate
 * mp3 that doesn't say its length, 10:38 long. The car was shown 3:25, its player stood there for 7 minutes, and
 * Joshua 9 then began at 7:11 of its 7:30.
 */
@RunWith(AndroidJUnit4::class)
class TransitionTest {
    private companion object {
        const val SERIES = "nachyomi-1217a7c5"  // Joshua
        const val LENGTH = 637_700L  // Joshua 8's, as ffmpeg decodes it
    }

    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val thread = HandlerThread("car").apply { start() }
    private val handler = Handler(thread.looper)
    private lateinit var browser: MediaBrowser
    private lateinit var controller: MediaController

    private fun <T> onThread(block: () -> T): T = CompletableFuture<T>().also { future ->
        handler.post { future.complete(block()) }
    }.get(10, TimeUnit.SECONDS)

    private fun position(state: PlaybackState) =
        state.position + ((SystemClock.elapsedRealtime() - state.lastPositionUpdateTime) * state.playbackSpeed).toLong()

    private fun playing() = controller.metadata?.description?.mediaId

    private fun duration() = controller.metadata?.getLong(MediaMetadata.METADATA_KEY_DURATION) ?: 0

    private fun waitFor(what: String, seconds: Int = 60, test: () -> Boolean) {
        val until = SystemClock.elapsedRealtime() + seconds * 1000
        while (SystemClock.elapsedRealtime() < until) {
            if (runCatching(test).getOrDefault(false)) return
            Thread.sleep(200)
        }
        throw AssertionError("no $what: ${playing()} ${controller.playbackState} of ${duration()}")
    }

    @After
    fun disconnect() {
        if (::controller.isInitialized) runCatching { controller.transportControls.pause() }
        onThread { browser.disconnect() }
        thread.quitSafely()
    }

    private fun connect() {
        val connected = CompletableFuture<Unit>()
        browser = onThread {
            MediaBrowser(context, ComponentName(context, PlaybackService::class.java), object : MediaBrowser.ConnectionCallback() {
                override fun onConnected() { connected.complete(Unit) }
            }, null).apply { connect() }
        }
        connected.get(60, TimeUnit.SECONDS)
        controller = onThread { MediaController(context, browser.sessionToken) }
    }

    @Test
    fun ravFrancosBooksAreInTheBiblesOrder() {
        connect()
        val titles = CompletableFuture<List<String>>()
        onThread {
            browser.subscribe("rav/הרב מוטי פרנקו", object : MediaBrowser.SubscriptionCallback() {
                override fun onChildrenLoaded(parentId: String, items: MutableList<MediaBrowser.MediaItem>) {
                    titles.complete(items.map { it.description.title.toString() })
                }
            })
        }
        val books = titles.get(60, TimeUnit.SECONDS)
        assertEquals(listOf("יהושע", "שופטים", "שמואל א", "שמואל ב", "מלכים א"), books.take(5))
        assertEquals("דברי הימים ב", books.last())
    }

    @Test
    fun aLessonTimedWrongByItsFirstFrameGoesOnToTheNextFromItsStart() {
        context.startActivity(Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        connect()

        controller.transportControls.playFromMediaId("lesson/$SERIES/8", null)
        waitFor("Joshua 8 playing") { playing() == "lesson/$SERIES/8" && controller.playbackState!!.state == PlaybackState.STATE_PLAYING }
        // the queue is it and the lessons after it, not the lessons before it as well
        assertEquals(24 - 7, controller.queue!!.size)
        assertEquals(controller.queue!!.first().queueId, controller.playbackState!!.activeQueueItemId)
        // its length, estimated by its first frames, is about its own (it was given as 3:25)
        assertTrue("${duration()}", duration() in LENGTH * 4 / 5..LENGTH * 6 / 5)

        // near its end, which was past what was taken for its length; read through, its length is its own
        controller.transportControls.seekTo(LENGTH - 25_000)
        waitFor("seeked near its end") {
            controller.playbackState!!.state == PlaybackState.STATE_PLAYING && position(controller.playbackState!!) > LENGTH - 30_000
        }
        waitFor("its exact length") { kotlin.math.abs(duration() - LENGTH) < 1_500 }
        waitFor("Joshua 9") { playing() == "lesson/$SERIES/9" && controller.playbackState!!.state == PlaybackState.STATE_PLAYING }
        val state = controller.playbackState!!
        assertTrue("Joshua 9 began at ${position(state)}", position(state) < 10_000)
    }
}
