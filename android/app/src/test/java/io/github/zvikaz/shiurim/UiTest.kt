package io.github.zvikaz.shiurim

import org.junit.Assert.assertEquals
import org.junit.Test
import java.util.Locale

class UiTest {
    @Test
    fun aTimeIsInOrdinaryDigitsWhateverTheLanguage() {
        val before = Locale.getDefault()
        try {
            Locale.setDefault(Locale.forLanguageTag("ar-EG-u-nu-arab"))
            assertEquals("2:08", clock(128_000))
            assertEquals("1:02:03", clock(3_723_000))
            assertEquals("0:00", clock(-5))
        } finally {
            Locale.setDefault(before)
        }
    }

    @Test
    fun aSpeedKeepsItsOrderAmongHebrew() {
        // "1×" was shown as "×1"
        assertEquals("\u20661×\u2069", speedText(1f))
        assertEquals("\u20661.2×\u2069", speedText(1.2f))
    }

    @Test
    fun aNewListenerIsNotShownTheLessonLoadedForTheCar() {
        // a fresh install showed the newest lesson in the mini player, as if the listener were in the middle of it
        assertEquals(false, miniPlayerShown(loaded = 1, playing = false, heardAny = false))
        assertEquals(true, miniPlayerShown(loaded = 1, playing = true, heardAny = false))
        assertEquals(true, miniPlayerShown(loaded = 1, playing = false, heardAny = true))
        assertEquals(false, miniPlayerShown(loaded = 0, playing = true, heardAny = true))
    }

    @Test
    fun theFullPlayerFitsAnEighteenByNinePhone() {
        // on 1080x2160 (411x823dp) the buttons under the controls were hidden under the gesture bar
        assertEquals(true, artworkSide(411, 823, wide = false) + 540 <= 823)
        assertEquals(315, artworkSide(411, 914, wide = false))  // a 20:9 phone keeps its cover as it was
        assertEquals(420, artworkSide(800, 1280, wide = false))  // a tablet's is no larger than it was
        assertEquals(160, artworkSide(320, 568, wide = false))  // a small phone scrolls, but keeps a cover
        assertEquals(329, artworkSide(823, 411, wide = true))
    }

    @Test
    fun typewrittenMarksAreHebrewOnes() {
        assertEquals("הלכה · תשפ״ג, פרק ג׳", typeset("הלכה · תשפ\"ג, פרק ג'"))
        assertEquals("ספר \"אורות\"", typeset("ספר \"אורות\""))
        assertEquals("צ'רצ׳יל".replace('׳', '\''), typeset("צ'רצ'יל"))
    }

    @Test
    fun aLessonsNumberAndDateAreToldOnce() {
        assertEquals("אגרת תתמ״ד", lessonTitle("lesson/a/16", "16. אגרת תתמ\"ד"))
        assertEquals("16. אגרת", lessonTitle("lesson/a/3", "16. אגרת"))  // a number of its own
        assertEquals("א׳ חשון", lessonDate("א׳ חשון · 50 דק'"))
        assertEquals("", lessonDate("50 דק'"))
        assertEquals("", lessonDate(null))
    }

    @Test
    fun onlyASeriesOwnCoverSaysItsName() {
        assertEquals(true, coverNames("/art/bneidavid-423.jpg"))
        assertEquals(false, coverNames("/art/rav-1a2b3c4d.png"))
        assertEquals(false, coverNames("/yosef-kalner.jpg"))
        assertEquals(false, coverNames(null))
    }
}
