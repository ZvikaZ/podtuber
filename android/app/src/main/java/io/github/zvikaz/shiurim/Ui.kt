package io.github.zvikaz.shiurim

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.BitmapFactory
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.text.TextUtils
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.TextView
import androidx.media3.common.MediaMetadata
import java.util.Locale
import kotlin.math.roundToInt

/** what the mini player and the full one are made of: the site's type, colors and shapes (podtuber/page/style.css) */

fun Context.dp(value: Int) = (value * resources.displayMetrics.density).roundToInt()

fun Context.label(size: Float, color: Int, font: Int, lines: Int = Int.MAX_VALUE) = TextView(this).apply {
    textSize = size
    setTextColor(getColor(color))
    typeface = resources.getFont(font)
    maxLines = lines
    ellipsize = TextUtils.TruncateAt.END
    gravity = Gravity.START
    textAlignment = View.TEXT_ALIGNMENT_VIEW_START
}

fun Context.rounded(color: Int, radius: Int) = GradientDrawable().apply {
    setColor(getColor(color))
    cornerRadius = dp(radius).toFloat()
}

/** the touch feedback of a button with no shape of its own */
fun Context.ripple(borderless: Boolean = true): android.graphics.drawable.Drawable? = TypedValue().let {
    theme.resolveAttribute(if (borderless) android.R.attr.selectableItemBackgroundBorderless
        else android.R.attr.selectableItemBackground, it, true)
    getDrawable(it.resourceId)
}

/** the round "play", of the accent color */
fun Context.playButton(size: Int, click: () -> Unit) = ImageButton(this).apply {
    setImageResource(R.drawable.ic_play_rtl)
    imageTintList = ColorStateList.valueOf(getColor(R.color.on_accent))
    scaleType = ImageView.ScaleType.FIT_CENTER
    dp(size * 3 / 10).let { setPadding(it, it, it, it) }
    background = rounded(R.color.accent, size / 2)
    foreground = ripple()
    setOnClickListener { click() }
}

/** a series' cover: a volume, of nearly square corners */
fun Context.cover() = ImageView(this).apply {
    scaleType = ImageView.ScaleType.CENTER_CROP
    background = rounded(R.color.raised, 4)
    clipToOutline = true
    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
}

/** shows a lesson's cover, once it's loaded, unless another lesson's was asked for meanwhile */
fun ImageView.load(uri: Uri?) {
    if (tag == uri) return
    tag = uri
    setImageDrawable(null)
    if (uri == null) return
    Thread {
        val bitmap = runCatching { context.contentResolver.openInputStream(uri)?.use(BitmapFactory::decodeStream) }.getOrNull()
        post { if (tag == uri) { if (bitmap != null) setImageBitmap(bitmap) else tag = null } }
    }.start()
}

/** for screen readers: a view that's a button, though made of others */
fun View.asButton(click: () -> Unit) {
    isClickable = true
    isFocusable = true
    setOnClickListener { click() }
    accessibilityDelegate = object : View.AccessibilityDelegate() {
        override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
            super.onInitializeAccessibilityNodeInfo(host, info)
            info.className = Button::class.java.name
        }
    }
}

/** the series and rav a lesson is of, or whatever else is said of it */
fun about(metadata: MediaMetadata) =
    typeset(metadata.extras?.getString(ABOUT) ?: metadata.artist ?: metadata.subtitle ?: "")

const val ABOUT = "about"  // in a lesson's extras

/** with Hebrew's own marks, for typewritten ones: תשס״ה for תשס"ה, and פרק ג׳ for פרק ג' */
fun typeset(text: CharSequence) = text.replace(Regex("(?<=[א-ת])\"(?=[א-ת])"), "״").replace(Regex("(?<=[א-ת])'(?![א-ת])"), "׳")

/** a time, in digits as a clock shows them, whatever the phone's language */
fun clock(milliseconds: Long): String {
    val seconds = milliseconds.coerceAtLeast(0) / 1000
    return if (seconds >= 3600) String.format(Locale.ROOT, "%d:%02d:%02d", seconds / 3600, seconds / 60 % 60, seconds % 60)
    else String.format(Locale.ROOT, "%d:%02d", seconds / 60, seconds % 60)
}

/** "1.2×", kept in its order among Hebrew */
fun speedText(speed: Float): String {
    val tenths = (speed * 10).roundToInt()
    return "\u2066" + (if (tenths % 10 == 0) "${tenths / 10}" else "${tenths / 10}.${tenths % 10}") + "×\u2069"
}
