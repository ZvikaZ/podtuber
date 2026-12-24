package io.github.zvikaz.shiurim

import android.app.Activity
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.widget.Toast
import com.android.installreferrer.api.InstallReferrerClient
import com.android.installreferrer.api.InstallReferrerStateListener

/**
 * The move from the app installed from the site (debug-signed, BuildConfig.SITE_APP) to Google Play's, keeping what
 * the listener heard. Android won't let one update the other, so:
 *  - the site's app says it's moving, saves the history to a file the listener chooses, and opens the app's page in
 *    Google Play, from which the listener removes it and installs Play's (the page offers both);
 *  - Play's app, installed by that link (its install referrer says so), offers to read the file back. Anyone else who
 *    installs it from Google Play is never asked.
 */
class Moving(private val activity: Activity, private val positions: Positions, private val restored: () -> Unit) {
    companion object {
        const val SAVE = 41  // request codes of the file pickers
        const val OPEN = 42
        private const val REFERRER = "from_site_app"
        private const val PLAY_PAGE = "details?id=io.github.zvikaz.shiurim&referrer=$REFERRER"
        private const val SPEED = "speed"  // the player's speed, in "settings" (as PlaybackService keeps it)
        private const val LATER_DAYS = 3
        private const val MOVE_LATER_UNTIL = "move-later-until"  // in "moving", when the site's app asks again
        private const val FROM_SITE = "from-site"  // Play's app: installed by the site's app's link
        private const val RESTORE_DONE = "restore-done"  // Play's app: read the file, or was told not to ask
        private const val RESTORE_LATER_UNTIL = "restore-later-until"
    }

    private val state = activity.getSharedPreferences("moving", Activity.MODE_PRIVATE)
    private val now get() = System.currentTimeMillis()
    private fun laterUntil() = now + LATER_DAYS * 24 * 3600_000L

    /** on the app's start: asks to move, or to read the history back, if it's the time to */
    fun start() {
        if (testing()) return
        if (BuildConfig.SITE_APP) {
            if (BuildConfig.MOVED_TO_PLAY && now >= state.getLong(MOVE_LATER_UNTIL, 0)) askToMove()
        } else if (!state.getBoolean(RESTORE_DONE, false) && now >= state.getLong(RESTORE_LATER_UNTIL, 0)) {
            if (state.getBoolean(FROM_SITE, false) || BuildConfig.FROM_SITE_FOR_TESTS) askToRestore() else checkReferrer()
        }
    }

    fun onResult(requestCode: Int, resultCode: Int, data: Intent?): Boolean {
        if (requestCode != SAVE && requestCode != OPEN) return false
        val uri = data?.data
        if (resultCode != Activity.RESULT_OK || uri == null) return true
        if (requestCode == SAVE) saved(uri) else open(uri)
        return true
    }

    private fun askToMove() {
        AlertDialog.Builder(activity)
            .setTitle(R.string.moving_title)
            .setMessage(R.string.moving_message)
            .setPositiveButton(R.string.moving_save) { _, _ -> save() }
            .setNegativeButton(R.string.later) { _, _ -> state.edit().putLong(MOVE_LATER_UNTIL, laterUntil()).apply() }
            .setCancelable(false)
            .showAsWritten()
    }

    private fun save() {
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("application/json")
            .putExtra(Intent.EXTRA_TITLE, Backup.FILE_NAME)
        try {
            activity.startActivityForResult(intent, SAVE)
        } catch (error: ActivityNotFoundException) {
            Toast.makeText(activity, R.string.moving_failed, Toast.LENGTH_LONG).show()
        }
    }

    private fun saved(uri: Uri) {
        val speed = activity.getSharedPreferences("settings", Activity.MODE_PRIVATE)
            .let { if (it.contains(SPEED)) it.getFloat(SPEED, 1f) else null }
        val written = runCatching {
            activity.contentResolver.openOutputStream(uri, "wt")!!.use {
                it.write(Backup.write(Backup.Contents(positions.kept(), speed)).toByteArray())
            }
        }.isSuccess
        if (!written) {
            Toast.makeText(activity, R.string.moving_failed, Toast.LENGTH_LONG).show()
            return
        }
        AlertDialog.Builder(activity)
            .setTitle(R.string.moving_saved_title)
            .setMessage(R.string.moving_saved_message)
            .setPositiveButton(R.string.moving_to_play) { _, _ -> openPlay() }
            .setCancelable(false)
            .showAsWritten()
    }

    private fun openPlay() {
        try {
            activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("market://$PLAY_PAGE")))
        } catch (error: ActivityNotFoundException) {
            activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/$PLAY_PAGE")))
        }
    }

    /** asks Google Play whether the app was installed by the site's app's link (once: then it's remembered) */
    private fun checkReferrer() {
        val client = InstallReferrerClient.newBuilder(activity).build()
        runCatching {
            client.startConnection(object : InstallReferrerStateListener {
                override fun onInstallReferrerSetupFinished(code: Int) {
                    val referrer = if (code == InstallReferrerClient.InstallReferrerResponse.OK)
                        runCatching { client.installReferrer.installReferrer }.getOrNull() else null
                    runCatching { client.endConnection() }
                    if (referrer == null) return
                    if (REFERRER !in referrer) {
                        state.edit().putBoolean(RESTORE_DONE, true).apply()  // a new listener: never ask
                        return
                    }
                    state.edit().putBoolean(FROM_SITE, true).apply()
                    activity.runOnUiThread { if (!activity.isFinishing) askToRestore() }
                }

                override fun onInstallReferrerServiceDisconnected() {}
            })
        }
    }

    private fun askToRestore() {
        AlertDialog.Builder(activity)
            .setTitle(R.string.restore_title)
            .setMessage(R.string.restore_message)
            .setPositiveButton(R.string.restore_choose) { _, _ -> choose() }
            .setNeutralButton(R.string.later) { _, _ -> state.edit().putLong(RESTORE_LATER_UNTIL, laterUntil()).apply() }
            .setNegativeButton(R.string.restore_never) { _, _ -> state.edit().putBoolean(RESTORE_DONE, true).apply() }
            .setCancelable(false)
            .showAsWritten()
    }

    private fun choose() {
        // some file managers don't call a .json file JSON
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("*/*")
            .putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("application/json", "text/plain", "application/octet-stream"))
        try {
            activity.startActivityForResult(intent, OPEN)
        } catch (error: ActivityNotFoundException) {
            Toast.makeText(activity, R.string.restore_failed, Toast.LENGTH_LONG).show()
        }
    }

    private fun open(uri: Uri) {
        val contents = runCatching {
            activity.contentResolver.openInputStream(uri)!!.use { it.readBytes().toString(Charsets.UTF_8) }
        }.getOrNull()?.let(Backup::read)
        if (contents == null) {
            Toast.makeText(activity, R.string.restore_failed, Toast.LENGTH_LONG).show()
            return
        }
        positions.restore(contents.positions)
        contents.speed?.let {
            activity.getSharedPreferences("settings", Activity.MODE_PRIVATE).edit().putFloat(SPEED, it).apply()
        }
        state.edit().putBoolean(RESTORE_DONE, true).apply()
        Toast.makeText(activity, R.string.restore_done, Toast.LENGTH_LONG).show()
        restored()
    }

    /** in the app's instrumented tests, which a dialog over the app would stop */
    private fun testing() = runCatching { Class.forName("androidx.test.platform.app.InstrumentationRegistry") }.isSuccess

    /** (the theme writes a dialog's buttons in capitals: "GOOGLE PLAY") */
    private fun AlertDialog.Builder.showAsWritten() = show().apply {
        listOf(AlertDialog.BUTTON_POSITIVE, AlertDialog.BUTTON_NEGATIVE, AlertDialog.BUTTON_NEUTRAL)
            .forEach { getButton(it)?.isAllCaps = false }
    }
}
