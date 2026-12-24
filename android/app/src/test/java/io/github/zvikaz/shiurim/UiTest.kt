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
    fun typewrittenMarksAreHebrewOnes() {
        assertEquals("הלכה · תשפ״ג, פרק ג׳", typeset("הלכה · תשפ\"ג, פרק ג'"))
        assertEquals("ספר \"אורות\"", typeset("ספר \"אורות\""))
        assertEquals("צ'רצ׳יל".replace('׳', '\''), typeset("צ'רצ'יל"))
    }
}
