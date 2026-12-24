package io.github.zvikaz.shiurim

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

class ArtworkCacheTest {
    private val image = ByteArray(200_000) { (it % 251).toByte() }

    @Test
    fun `a cover asked for twice at once is fetched once, and both get all of it`() {
        val dir = Files.createTempDirectory("covers").toFile()
        val file = File(dir, "art/series-1.jpg")
        val downloads = AtomicInteger()
        val started = CountDownLatch(1)
        val pool = Executors.newFixedThreadPool(2)
        val ask = {
            val kept = cached(file) { out ->
                downloads.incrementAndGet()
                started.countDown()
                image.asList().chunked(10_000).forEach { out.write(it.toByteArray()); out.flush(); Thread.sleep(5) }
            }
            kept.readBytes()
        }
        val first = pool.submit(ask)
        started.await(5, TimeUnit.SECONDS)
        val second = pool.submit(ask)
        assertEquals(image.toList(), first.get(10, TimeUnit.SECONDS).toList())
        assertEquals(image.toList(), second.get(10, TimeUnit.SECONDS).toList())
        assertEquals(1, downloads.get())
        assertEquals(listOf("series-1.jpg"), file.parentFile!!.list()!!.toList())
        pool.shutdown()
        dir.deleteRecursively()
    }

    @Test
    fun `a download that fails leaves nothing behind, and is tried again`() {
        val dir = Files.createTempDirectory("covers").toFile()
        val file = File(dir, "rav.jpg")
        runCatching { cached(file) { out -> out.write(image, 0, 1000); throw IOException("cut") } }
        assertFalse(file.exists())
        assertEquals(emptyList<String>(), dir.list()!!.toList())
        assertEquals(image.toList(), cached(file) { it.write(image) }.readBytes().toList())
        dir.deleteRecursively()
    }
}
