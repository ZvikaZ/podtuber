package io.github.zvikaz.shiurim

import android.app.Activity
import android.app.AlertDialog
import android.content.ComponentName
import android.content.Context
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.TextView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.media3.common.C
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.MediaController
import androidx.media3.session.SessionCommand
import androidx.media3.session.SessionToken
import com.google.common.util.concurrent.ListenableFuture
import com.google.common.util.concurrent.MoreExecutors
import java.util.Locale

/** The phone's full spoken-word player. Browsing stays in the WebView; listening has a native, stable home. */
@UnstableApi
class NowPlayingActivity : Activity() {
    private lateinit var controllerFuture: ListenableFuture<MediaController>
    private val controller get() = if (controllerFuture.isDone) controllerFuture.get() else null
    private val handler = Handler(Looper.getMainLooper())
    private lateinit var artwork: ImageView
    private lateinit var title: TextView
    private lateinit var subtitle: TextView
    private lateinit var elapsed: TextView
    private lateinit var duration: TextView
    private lateinit var seek: SeekBar
    private lateinit var play: ImageButton
    private lateinit var speed: TextView
    private lateinit var previous: ImageButton
    private lateinit var next: ImageButton
    private lateinit var heard: TextView
    private lateinit var details: TextView
    private lateinit var heardIcon: ImageView
    private val positions by lazy { Positions(getSharedPreferences("positions", MODE_PRIVATE)) }
    private var seeking = false
    private val wide get() = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
    private val tick = object : Runnable {
        override fun run() {
            updateProgress(controller)
            handler.postDelayed(this, 500)
        }
    }

    /** in Hebrew whatever the phone's language, as its texts are: so its menu and list of speeds are from right to left too */
    override fun attachBaseContext(base: Context) = super.attachBaseContext(
        base.createConfigurationContext(Configuration().apply { setLocale(Locale.forLanguageTag("he")) }))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(makePlayer())
    }

    override fun onStart() {
        super.onStart()
        controllerFuture = MediaController.Builder(this,
            SessionToken(this, ComponentName(this, PlaybackService::class.java))).buildAsync()
        controllerFuture.addListener({
            val player = controller ?: return@addListener
            update(player)
            player.addListener(object : Player.Listener {
                override fun onEvents(player: Player, events: Player.Events) = update(player)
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

    private fun makePlayer(): View {
        val width = resources.configuration.screenWidthDp
        val height = resources.configuration.screenHeightDp
        // all of the player in one screen; a small one, or of large letters, scrolls
        val side = artworkSide(width, height, wide)

        val close = ImageButton(this).apply {
            setImageResource(R.drawable.ic_down)
            background = ripple()
            contentDescription = getString(R.string.close_player)
            setOnClickListener { finish() }
        }
        val more = ImageButton(this).apply {
            setImageResource(R.drawable.ic_more)
            background = ripple()
            contentDescription = getString(R.string.more)
            setOnClickListener {
                PopupMenu(this@NowPlayingActivity, this).apply {
                    menu.add(R.string.subscribe)
                    setOnMenuItemClickListener { command("subscribe"); true }
                }.show()
            }
        }
        artwork = cover().apply { importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES }
        title = label(if (wide) 22f else 26f, R.color.text, R.font.sans_600, if (wide) 2 else 4).apply {
            ViewCompat.setAccessibilityHeading(this, true)
        }
        subtitle = label(17f, R.color.text, R.font.sans_400, 2).apply { visibility = View.GONE }  // (the cover says it)
        details = label(15f, R.color.muted, R.font.sans_400, 1)
        elapsed = label(15f, R.color.muted, R.font.sans_400, 1)
        duration = label(15f, R.color.muted, R.font.sans_400, 1)
        for (time in listOf(elapsed, duration)) time.fontFeatureSettings = "tnum"
        duration.gravity = Gravity.END
        duration.textAlignment = View.TEXT_ALIGNMENT_VIEW_END
        seek = SeekBar(this).apply {
            max = 1000
            keyProgressIncrement = 10
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            progressDrawable = getDrawable(R.drawable.seek_track)
            thumbTintList = ColorStateList.valueOf(getColor(R.color.progress))
            contentDescription = getString(R.string.position)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onStartTrackingTouch(seekBar: SeekBar) { seeking = true }
                override fun onProgressChanged(seekBar: SeekBar, progress: Int, fromUser: Boolean) {
                    val total = controller?.duration?.takeIf { it > 0 } ?: return
                    if (!fromUser) return
                    elapsed.text = clock(total * progress / 1000)
                    // by a screen reader or a keyboard, which don't touch it, and so never let go of it
                    if (!seeking) controller?.seekTo(total * progress / 1000)
                }
                override fun onStopTrackingTouch(seekBar: SeekBar) {
                    controller?.duration?.takeIf { it > 0 }?.let { controller?.seekTo(it * seekBar.progress / 1000) }
                    seeking = false
                }
            })
        }
        play = playButton(76) { controller?.let { if (it.isPlaying) it.pause() else it.play() } }
        speed = label(16f, R.color.text, R.font.sans_600, 1).apply {
            gravity = Gravity.CENTER
            textAlignment = View.TEXT_ALIGNMENT_CENTER
            background = rounded(R.color.raised, 8)
            foreground = ripple(borderless = false)
            clipToOutline = true
            minHeight = dp(48)
            setPadding(dp(12), 0, dp(12), 0)
            asButton { chooseSpeed() }
        }
        previous = toLesson(R.drawable.ic_previous, R.string.previous_lesson) { command("previous") }
        next = toLesson(R.drawable.ic_next, R.string.next_lesson) { controller?.seekToNextMediaItem() }
        val controls = row(Gravity.CENTER_VERTICAL).apply {
            clipChildren = false
            addView(previous, weighted())
            addView(skip(R.drawable.ic_skip_back, "10", R.string.back_10) { controller?.seekBack() }, weighted())
            addView(play, LinearLayout.LayoutParams(dp(76), dp(76)).apply { marginStart = dp(6); marginEnd = dp(6) })
            addView(skip(R.drawable.ic_skip_forward, "30", R.string.forward_30) { controller?.seekForward() }, weighted())
            addView(next, weighted())
        }
        heard = label(14f, R.color.text, R.font.sans_500, 2)
        heardIcon = ImageView(this)
        val actions = row(Gravity.CENTER_VERTICAL).apply {
            addView(speed, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT)
                .apply { marginEnd = dp(8) })
            addView(action(heardIcon, R.drawable.ic_check, heard, R.string.mark_heard) { toggleHeard() }, columns())
            addView(action(ImageView(context), R.drawable.ic_share, label(14f, R.color.text, R.font.sans_500, 2), R.string.share) {
                val lesson = controller?.currentMediaItem?.mediaId.orEmpty()
                if (lesson.startsWith("lesson/")) share(this@NowPlayingActivity, title.text.toString(), lessonPage(lesson))
            }, columns())
        }

        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            clipChildren = false  // (the bar's dot, at its ends, is past the words' edge)
            addView(details, fullWidth())
            addView(title, fullWidth(2))
            addView(subtitle, fullWidth(4))
            // (the bar's own padding, taken back: it's as wide as the words)
            addView(seek, fullWidth(if (wide) 8 else 18).apply { marginStart = -dp(12); marginEnd = -dp(12) })
            addView(row(Gravity.CENTER_VERTICAL).apply {
                addView(elapsed, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
                addView(duration, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            }, fullWidth())
            addView(controls, fullWidth(if (wide) 0 else 6))
            addView(actions, fullWidth(if (wide) 8 else 20))
        }
        val content = LinearLayout(this).apply {
            clipChildren = false
            clipToPadding = false
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            setPaddingRelative(dp(if (wide) 8 else 24), dp(if (wide) 12 else 0), dp(24), dp(if (wide) 12 else 20))
            if (wide) {
                gravity = Gravity.CENTER_VERTICAL
                addView(artwork, LinearLayout.LayoutParams(dp(side), dp(side)).apply { marginEnd = dp(32) })
                addView(panel, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            } else {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                addView(artwork, LinearLayout.LayoutParams(dp(side), dp(side)).apply { topMargin = dp(4); bottomMargin = dp(26) })
                addView(panel, LinearLayout.LayoutParams(if (width > 600) dp(520) else ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT))
            }
        }
        return LinearLayout(this).apply {
            orientation = if (wide) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            setBackgroundColor(getColor(R.color.background))
            if (!wide) addView(bar(close, more))
            else addView(close, LinearLayout.LayoutParams(dp(48), dp(48)).apply { marginStart = dp(12); topMargin = dp(4) })
            addView(ScrollView(context).apply {
                isFillViewport = true
                addView(content)
            }, if (wide) LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f)
                else LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
            if (wide) addView(more, LinearLayout.LayoutParams(dp(48), dp(48)).apply { marginEnd = dp(12); topMargin = dp(4) })
            ViewCompat.setOnApplyWindowInsetsListener(this) { view, insets ->
                val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
                WindowInsetsCompat.CONSUMED
            }
        }
    }

    /** the player's top: closing it, and at the other end what's seldom done */
    private fun bar(close: View, more: View) = row(Gravity.CENTER_VERTICAL).apply {
        setPadding(dp(12), dp(4), dp(12), 0)
        addView(close, LinearLayout.LayoutParams(dp(48), dp(48)))
        addView(View(context), LinearLayout.LayoutParams(0, 1, 1f))
        addView(more, LinearLayout.LayoutParams(dp(48), dp(48)))
    }

    private fun chooseSpeed() {
        val speeds = PlaybackService.SPEEDS.map { it.first }.sorted()
        val now = controller?.playbackParameters?.speed ?: return
        AlertDialog.Builder(this).setTitle(R.string.speed_choice)
            .setSingleChoiceItems(speeds.map(::speedText).toTypedArray(),
                speeds.indices.minBy { kotlin.math.abs(speeds[it] - now) }) { dialog, chosen ->
                controller?.sendCustomCommand(SessionCommand(PlaybackService.SPEED, Bundle.EMPTY),
                    Bundle().apply { putFloat(PlaybackService.SPEED, speeds[chosen]) })
                dialog.dismiss()
            }.show()
    }

    private fun row(gravity: Int) = LinearLayout(this).apply {
        this.gravity = gravity
        layoutDirection = View.LAYOUT_DIRECTION_RTL
    }

    /** to the lesson before or after */
    private fun toLesson(icon: Int, description: Int, click: () -> Unit) = ImageButton(this).apply {
        setImageResource(icon)
        background = ripple()
        contentDescription = getString(description)
        setOnClickListener { click() }
    }

    private fun enable(button: View, enabled: Boolean) {
        button.isEnabled = enabled
        button.alpha = if (enabled) 1f else 0.35f
    }

    /** a jump back or forward: its arrow, with the seconds in it */
    private fun skip(icon: Int, seconds: String, description: Int, click: () -> Unit) = FrameLayout(this).apply {
        addView(ImageView(context).apply { setImageResource(icon) },
            FrameLayout.LayoutParams(dp(50), dp(50), Gravity.CENTER))
        addView(label(14f, R.color.text, R.font.sans_600, 1).apply {
            text = seconds
            setTextSize(TypedValue.COMPLEX_UNIT_DIP, 14f)  // (it's a part of the icon)
            translationY = dp(1).toFloat()
            includeFontPadding = false
        }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER))
        contentDescription = getString(description)
        background = ripple()
        asButton(click)
    }

    /** an action on the lesson: its icon, and its name below (beside it, where there's little height) */
    private fun action(image: ImageView, icon: Int, name: TextView, text: Int, click: () -> Unit) = LinearLayout(this).apply {
        orientation = if (wide) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
        layoutDirection = View.LAYOUT_DIRECTION_RTL
        gravity = if (wide) Gravity.CENTER else Gravity.CENTER_HORIZONTAL
        minimumHeight = dp(if (wide) 48 else 56)
        dp(4).let { setPadding(it, it, it, it) }
        background = ripple(borderless = false)
        image.setImageResource(icon)
        name.setText(text)
        name.gravity = Gravity.CENTER
        name.textAlignment = View.TEXT_ALIGNMENT_CENTER
        addView(image, LinearLayout.LayoutParams(dp(24), dp(24)))
        addView(name, if (wide) LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            .apply { marginStart = dp(8) } else fullWidth(3))
        asButton(click)
    }

    private fun update(player: Player) {
        val metadata = player.mediaMetadata
        val id = player.currentMediaItem?.mediaId.orEmpty()
        title.text = metadata.title?.let { lessonTitle(id, it) } ?: getString(R.string.no_lesson)
        subtitle.text = about(metadata)
        artwork.contentDescription = subtitle.text
        details.text = if (!id.startsWith("lesson/")) "" else listOf(
            getString(R.string.lesson_number, Library.lessonParts(id).second), lessonDate(metadata.subtitle))
            .filter { it.isNotEmpty() }.joinToString(" · ")
        play.setImageResource(if (player.isPlaying) R.drawable.ic_pause else R.drawable.ic_play_rtl)
        play.contentDescription = getString(if (player.isPlaying) R.string.pause else R.string.play)
        speed.text = getString(R.string.speed_button, speedText(player.playbackParameters.speed))
        speed.contentDescription = getString(R.string.speed, player.playbackParameters.speed)
        enable(previous, id.startsWith("lesson/") && Library.lessonParts(id).second > 1)
        enable(next, player.hasNextMediaItem())
        val isHeard = id.startsWith("lesson/") && positions.progress(Library.lessonKey(id))?.finished == true
        heard.text = getString(if (isHeard) R.string.mark_unheard else R.string.mark_heard)
        heardIcon.setImageResource(if (isHeard) R.drawable.ic_checked else R.drawable.ic_check)
        updateProgress(player)
        // the series and rav, unless the cover says them
        artwork.load(metadata.artworkUri) { loaded ->
            subtitle.visibility = if (loaded && coverNames(metadata.artworkUri?.path)) View.GONE else View.VISIBLE
        }
    }

    private fun updateProgress(player: Player?) {
        if (player == null) return
        val total = player.duration.takeIf { it != C.TIME_UNSET && it > 0 } ?: 0
        if (!seeking) {
            seek.progress = if (total > 0) (player.currentPosition * 1000 / total).toInt() else 0
            elapsed.text = clock(player.currentPosition)
        }
        duration.text = if (total > 0) clock(total) else "—:—"
        ViewCompat.setStateDescription(seek, getString(R.string.position_of, elapsed.text, duration.text))
    }

    private fun command(action: String) {
        controller?.sendCustomCommand(SessionCommand(action, Bundle.EMPTY), Bundle.EMPTY)
    }

    private fun toggleHeard() {
        val player = controller ?: return
        val id = player.currentMediaItem?.mediaId.orEmpty()
        val isHeard = id.startsWith("lesson/") && positions.progress(Library.lessonKey(id))?.finished == true
        player.sendCustomCommand(SessionCommand(if (isHeard) "unheard" else "heard", Bundle.EMPTY), Bundle.EMPTY)
            .addListener({ runOnUiThread { controller?.let(::update) } }, MoreExecutors.directExecutor())
    }

    private fun weighted() = LinearLayout.LayoutParams(0, dp(60), 1f)
    private fun columns() = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
        marginStart = dp(4)
        marginEnd = dp(4)
    }
    private fun fullWidth(top: Int = 0) = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
        ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(top) }
}
