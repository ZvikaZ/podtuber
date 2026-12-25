package io.github.zvikaz.shiurim

import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.ParcelFileDescriptor
import java.io.File
import java.io.FileNotFoundException
import java.net.HttpURLConnection
import java.net.URL

/**
 * The site's images (a series' artwork, a rav's portrait), as content: URIs, which is what Android Auto shows:
 * content://<package>.artwork/<path in the site>, fetched once and kept in the app's cache. Only the site's own
 * paths are served.
 */
class ArtworkProvider : ContentProvider() {
    companion object {
        private const val COVERS = "volumes"  // in the cache; another name, whenever the covers are redrawn
        private val PATH = Regex("[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")

        fun uri(context: Context, path: String): Uri =
            Uri.parse("content://${context.packageName}.artwork/$path")
    }

    override fun onCreate(): Boolean {
        // the covers as they were before they were redrawn (twice)
        val old = listOf("artwork", "covers").map { File(context!!.cacheDir, it) }.filter { it.exists() }
        if (old.isNotEmpty()) Thread { old.forEach { it.deleteRecursively() } }.start()
        return true
    }

    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        val path = uri.path.orEmpty().removePrefix("/")
        if (!PATH.matches(path) || ".." in path) throw FileNotFoundException(path)
        val file = cached(File(context!!.cacheDir, "$COVERS/$path")) { out ->
            val connection = URL(BuildConfig.SITE_URL + path).openConnection() as HttpURLConnection
            connection.connectTimeout = 8000
            connection.readTimeout = 8000
            try {
                if (connection.responseCode != 200) throw FileNotFoundException("${connection.responseCode} for $path")
                connection.inputStream.use { it.copyTo(out) }
            } catch (error: java.io.IOException) {
                throw FileNotFoundException("$path: $error")
            } finally {
                connection.disconnect()
            }
        }
        return ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY)
    }

    override fun getType(uri: Uri) = if (uri.path.orEmpty().endsWith(".png")) "image/png" else "image/jpeg"

    override fun query(uri: Uri, projection: Array<out String>?, selection: String?, selectionArgs: Array<out String>?,
                       sortOrder: String?) = null
    override fun insert(uri: Uri, values: ContentValues?) = null
    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?) = 0
    override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<out String>?) = 0
}

private val downloading = java.util.concurrent.ConcurrentHashMap<String, Any>()

/**
 * [file], fetched by [download] the first time it's asked for. When it's asked for again before it's there (the mini
 * player and the media session ask for a lesson's cover at once), the second waits for the first, and doesn't get a
 * file the first is still writing: that showed as a cover cut off at the top.
 */
fun cached(file: File, download: (java.io.OutputStream) -> Unit): File {
    if (file.exists()) return file
    synchronized(downloading.getOrPut(file.path) { Any() }) {
        if (!file.exists()) {
            file.parentFile?.mkdirs()
            val partial = File.createTempFile(file.name, ".part", file.parentFile)
            try {
                partial.outputStream().use(download)
                if (!partial.renameTo(file)) throw FileNotFoundException("couldn't keep ${file.name}")
            } finally {
                partial.delete()
            }
        }
    }
    return file
}
