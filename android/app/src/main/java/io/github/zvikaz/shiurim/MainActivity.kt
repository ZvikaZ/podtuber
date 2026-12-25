package io.github.zvikaz.shiurim

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Intent
import android.content.res.ColorStateList
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.JavascriptInterface
import android.window.OnBackInvokedCallback
import android.window.OnBackInvokedDispatcher
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import com.google.common.util.concurrent.ListenableFuture
import com.google.common.util.concurrent.MoreExecutors
import org.json.JSONArray
import org.json.JSONObject
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.accessibility.AccessibilityNodeInfoCompat.AccessibilityActionCompat

/**
 * The app on the phone is the site itself. Its pages open here; any other link (a podcast app's, to add a series
 * to it, or another site's) opens in the app the phone has for it. A lesson the site's "listen" plays is played by
 * the app's player, as in Android Auto: so where it was left is kept, and it can be continued in the car.
 */
@UnstableApi
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var miniPlayer: LinearLayout
    private lateinit var miniCover: ImageView
    private lateinit var underBars: View  // behind the phone's navigation bar
    private lateinit var miniTitle: TextView
    private lateinit var miniSubtitle: TextView
    private lateinit var miniPlay: ImageButton
    private lateinit var miniProgress: ProgressBar
    private lateinit var controllerFuture: ListenableFuture<MediaController>
    private val controller get() = if (controllerFuture.isDone) controllerFuture.get() else null
    private val site = Uri.parse(BuildConfig.SITE_URL)
    private val positions by lazy { Positions(getSharedPreferences("positions", MODE_PRIVATE)) }
    private val handler = Handler(Looper.getMainLooper())
    private val tick = object : Runnable {
        override fun run() {
            updateMiniPlayer(controller)
            handler.postDelayed(this, 500)
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            // the site's own pages only can call it (any other is opened outside the app)
            addJavascriptInterface(Bridge(), "ShiurimApp")
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                    if (ours(request.url)) return false
                    open(request.url)
                    return true
                }

                override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) = updateBack()
            }
        }
        web.setBackgroundColor(getColor(R.color.background))  // (until the page is drawn)
        miniPlayer = makeMiniPlayer()
        underBars = View(this)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(getColor(R.color.background))
            addView(web, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
            addView(miniPlayer, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
            addView(underBars, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0))
        }
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()
                or WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, 0)
            underBars.layoutParams = underBars.layoutParams.apply { height = bars.bottom }
            WindowInsetsCompat.CONSUMED  // the page is within them already
        }
        setContentView(root)
        if (savedInstanceState == null || web.restoreState(savedInstanceState) == null) web.loadUrl(BuildConfig.SITE_URL)
        updateBack()
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 0)
    }

    override fun onStart() {
        super.onStart()
        controllerFuture = MediaController.Builder(this, SessionToken(this, ComponentName(this, PlaybackService::class.java)))
            .buildAsync()
        controllerFuture.addListener({
            val controller = controller ?: return@addListener
            updateMiniPlayer(controller)
            controller.addListener(object : Player.Listener {
                override fun onEvents(player: Player, events: Player.Events) = updateMiniPlayer(player)
            })
            handler.removeCallbacks(tick)
            handler.post(tick)
        }, MoreExecutors.directExecutor())
    }

    override fun onStop() {
        handler.removeCallbacks(tick)
        MediaController.releaseFuture(controllerFuture)
        super.onStop()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        web.saveState(outState)
    }

    /**
     * "Back" goes back in the site while it can, and leaves the app after. From Android 13 back is the callback's,
     * registered only while there's somewhere to go back to (so leaving the app can show its predictive animation);
     * onBackPressed isn't called at all from Android 16 (the app targets it)
     */
    private val backInSite: Any? by lazy {
        if (Build.VERSION.SDK_INT >= 33) OnBackInvokedCallback { web.goBack() } else null
    }
    private var backRegistered = false

    private fun updateBack() {
        if (Build.VERSION.SDK_INT < 33) return
        val callback = backInSite as OnBackInvokedCallback
        val wanted = web.canGoBack()
        if (wanted == backRegistered) return
        if (wanted) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, callback)
        else onBackInvokedDispatcher.unregisterOnBackInvokedCallback(callback)
        backRegistered = wanted
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack()
        else @Suppress("DEPRECATION") super.onBackPressed()
    }

    /** what's playing, always in view: its rav and name, which open the full player, and play or pause */
    private fun makeMiniPlayer(): LinearLayout {
        miniCover = cover().apply { background = rounded(R.color.raised, 0) }  // his portrait, with his cloth as its spine
        miniTitle = label(16f, R.color.text, R.font.sans_600, 1)
        miniSubtitle = label(14f, R.color.muted, R.font.sans_400, 1)
        val words = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            addView(miniTitle)
            addView(miniSubtitle)
        }
        miniPlay = playButton(48) { controller?.let { if (it.isPlaying) it.pause() else it.play() } }
        miniProgress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 1000
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            progressTintList = ColorStateList.valueOf(getColor(R.color.progress))
            progressBackgroundTintList = ColorStateList.valueOf(getColor(R.color.control))
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        val open = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            background = ripple(borderless = false)
            setPaddingRelative(dp(16), dp(10), dp(4), dp(10))
            addView(miniCover, LinearLayout.LayoutParams(dp(48), dp(48)))
            addView(words, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = dp(12) })
            asButton { startActivity(Intent(this@MainActivity, NowPlayingActivity::class.java)) }
        }
        ViewCompat.replaceAccessibilityAction(open, AccessibilityActionCompat.ACTION_CLICK, getString(R.string.open_player), null)
        val row = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            addView(open, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            addView(miniPlay, LinearLayout.LayoutParams(dp(48), dp(48)).apply { marginStart = dp(8); marginEnd = dp(16) })
        }
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(getColor(R.color.surface))
            visibility = View.GONE
            addView(miniProgress, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(3)))
            addView(row, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        }
    }

    private fun updateMiniPlayer(player: Player?) {
        val shown = player != null &&
            miniPlayerShown(player.mediaItemCount, player.playWhenReady, positions.recent().isNotEmpty())
        miniPlayer.visibility = if (shown) View.VISIBLE else View.GONE
        underBars.setBackgroundColor(getColor(if (shown) R.color.surface else R.color.background))
        tellPage(player?.takeIf { shown })
        if (player == null || !shown) return
        val metadata = player.mediaMetadata
        set(miniTitle, metadata.title?.let { lessonTitle(player.currentMediaItem?.mediaId.orEmpty(), it) } ?: getString(R.string.app_name))
        set(miniSubtitle, about(metadata))
        miniCover.load(metadata.extras?.getString(FACE)?.let(Uri::parse) ?: metadata.artworkUri)
        miniPlay.setImageResource(if (player.isPlaying) R.drawable.ic_pause else R.drawable.ic_play_rtl)
        miniPlay.contentDescription = getString(if (player.isPlaying) R.string.pause else R.string.play)
        miniProgress.progress = if (player.duration > 0) (player.currentPosition * 1000 / player.duration).toInt() else 0
    }

    /** what's in the mini player, for the page to mark it in its lists: {"lesson": "<series id>/<number>", "playing": true} */
    @Volatile private var current = "{}"

    private fun tellPage(player: Player?) {
        val id = player?.currentMediaItem?.mediaId.orEmpty()
        val now = if (player == null || !id.startsWith("lesson/")) "{}" else JSONObject()
            .put("lesson", Library.lessonKey(id))
            .put("playing", player.playWhenReady && player.playbackState != Player.STATE_ENDED).toString()
        if (now == current) return
        current = now
        web.evaluateJavascript("window.playerChanged && playerChanged()", null)
    }

    /** (only when it's changed: it's asked twice a second, and a screen reader would say it again) */
    private fun set(view: TextView, text: CharSequence) {
        if (view.text.toString() != text.toString()) view.text = text
    }

    private fun installer(): String? = runCatching {
        if (Build.VERSION.SDK_INT >= 30) packageManager.getInstallSourceInfo(packageName).installingPackageName
        else @Suppress("DEPRECATION") packageManager.getInstallerPackageName(packageName)
    }.getOrNull()

    private fun ours(url: Uri) = url.scheme == site.scheme && url.host == site.host && url.path.orEmpty().startsWith(site.path.orEmpty())

    private fun open(url: Uri) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, url))
        } catch (error: ActivityNotFoundException) {
            Toast.makeText(this, R.string.no_app, Toast.LENGTH_LONG).show()
        }
    }

    /** what the site calls when it's in the app (window.ShiurimApp) */
    private inner class Bridge {
        /** a lesson ("<series id>/<its number>") played by the app's player, its series on from it */
        @JavascriptInterface
        fun play(lesson: String) = runOnUiThread {
            controller?.run {
                setMediaItem(MediaItem.Builder().setMediaId(Library.lessonId(
                    lesson.substringBeforeLast('/'), lesson.substringAfterLast('/').toInt())).build())
                prepare()
                play()
            }
        }

        /** "heard", "started", or "" for a lesson shown by the site. */
        @JavascriptInterface
        fun state(lesson: String): String = lessonKey(lesson)?.let { key ->
            positions.progress(key)?.let { if (it.finished) "heard" else if (it.position > 0) "started" else "" }
        }.orEmpty()

        /** how much of a lesson was heard, in percents */
        @JavascriptInterface
        fun progress(lesson: String): Int =
            lessonKey(lesson)?.let { positions.progress(it) }?.let { (it.fraction * 100).toInt().coerceIn(0, 100) } ?: 0

        @JavascriptInterface
        fun markHeard(lesson: String) = lessonKey(lesson)?.let(positions::finished) ?: Unit

        @JavascriptInterface
        fun markUnheard(lesson: String) = lessonKey(lesson)?.let(positions::unfinished) ?: Unit

        @JavascriptInterface
        fun markSeriesHeard(series: String, lessonCount: Int) {
            if (series.isNotBlank() && '/' !in series && lessonCount in 1..10_000)
                positions.finishedSeries(series, lessonCount)
        }

        @JavascriptInterface
        fun markSeriesUnheard(series: String, lessonCount: Int) {
            if (series.isNotBlank() && '/' !in series && lessonCount in 1..10_000)
                positions.unfinishedSeries(series, lessonCount)
        }

        @JavascriptInterface
        fun removeFromContinue(lesson: String) = lessonKey(lesson)?.let(positions::dismiss) ?: Unit

        /** the page's "share": by the phone's share sheet (the WebView has no navigator.share); only the site's pages */
        @JavascriptInterface
        fun share(title: String, url: String) {
            if (url.startsWith(BuildConfig.SITE_URL)) runOnUiThread { share(this@MainActivity, title, url) }
        }

        /** the lesson in the mini player, and whether it's playing; the page's playerChanged() is called when it changes */
        @JavascriptInterface
        fun current(): String = this@MainActivity.current

        @JavascriptInterface
        fun recent(): String = JSONArray(positions.recent()).toString()

        /** whether the app was installed from Google Play (so Android Auto shows it without its developer settings) */
        @JavascriptInterface
        fun fromPlay(): Boolean = installer() == "com.android.vending"

        private fun lessonKey(value: String): String? {
            val series = value.substringBeforeLast('/', "")
            val position = value.substringAfterLast('/', "").toIntOrNull()
            return value.takeIf { series.isNotBlank() && '\n' !in series && position != null && position > 0 }
        }
    }
}
