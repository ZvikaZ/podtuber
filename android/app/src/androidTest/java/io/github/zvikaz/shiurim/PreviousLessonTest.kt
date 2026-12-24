package io.github.zvikaz.shiurim

import android.content.ComponentName
import android.os.Bundle
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.MediaController
import androidx.media3.session.SessionCommand
import androidx.media3.session.SessionToken
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.TimeUnit

/** The player's "previous": the lesson before, which isn't in the queue of a lesson chosen in the middle of a series. */
@UnstableApi
@RunWith(AndroidJUnit4::class)
class PreviousLessonTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()

    private fun <T> onMain(block: () -> T): T {
        var result: Result<T>? = null
        instrumentation.runOnMainSync { result = runCatching(block) }
        return result!!.getOrThrow()
    }

    private fun waitFor(what: String, value: () -> String?) {
        repeat(300) {
            if (onMain(value) == what) return
            Thread.sleep(100)
        }
        assertEquals(what, onMain(value))
    }

    @Test
    fun previousGoesToTheLessonBeforeWhereItWasLeftAndStopsAtTheFirst() {
        val context = instrumentation.targetContext
        val series = "nachyomi-1217a7c5"  // Joshua
        val positions = Positions(context.getSharedPreferences("positions", 0))
        positions.save("$series/2", 60_000, 0, null)
        positions.unfinished("$series/1")
        val controller = onMain {
            MediaController.Builder(context, SessionToken(context, ComponentName(context, PlaybackService::class.java))).buildAsync()
        }.get(60, TimeUnit.SECONDS)
        fun previous() = onMain { controller.sendCustomCommand(SessionCommand("previous", Bundle.EMPTY), Bundle.EMPTY) }
        try {
            onMain {
                controller.pause()
                controller.setMediaItem(androidx.media3.common.MediaItem.Builder().setMediaId("lesson/$series/3").build())
                controller.prepare()
            }
            // (its id alone is the controller's own guess, given before the player has the lesson; its title is the player's)
            waitFor("3") { controller.mediaMetadata.title?.toString()?.substringBefore('.') }
            previous()
            waitFor("lesson/$series/2") { controller.currentMediaItem?.mediaId }
            assertEquals(60_000L, onMain { controller.currentPosition })
            assertTrue("the lesson it came from is next", onMain { controller.hasNextMediaItem() })
            previous()
            waitFor("lesson/$series/1") { controller.currentMediaItem?.mediaId }
            previous()
            Thread.sleep(1000)
            assertEquals("lesson/$series/1", onMain { controller.currentMediaItem?.mediaId })
        } finally {
            onMain { controller.release() }
        }
    }
}
