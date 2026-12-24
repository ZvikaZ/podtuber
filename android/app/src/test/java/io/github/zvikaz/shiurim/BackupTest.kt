package io.github.zvikaz.shiurim

import android.content.SharedPreferences
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The history carried from the site's app to Google Play's (Moving.kt): written, read, and added to what's there. */
class BackupTest {
    @Test
    fun whatIsSavedIsReadBack() {
        val old = Positions(MemoryPreferences())
        old.save("series/1", 12_000, 100_000, "https://x/1.mp3")
        old.finished("other/3")
        val text = Backup.write(Backup.Contents(old.kept(), 1.5f))

        val contents = Backup.read(text)!!
        assertEquals(1.5f, contents.speed)
        val new = Positions(MemoryPreferences())
        new.restore(contents.positions)
        assertEquals(Progress(12_000, 100_000, false, "https://x/1.mp3"), new.progress("series/1"))
        assertTrue(new.progress("other/3")!!.finished)
        assertEquals(listOf("other/3", "series/1"), new.recent())
    }

    @Test
    fun anotherFileIsNotRead() {
        assertNull(Backup.read("not json"))
        assertNull(Backup.read("""{"positions": {}}"""))
        assertNull(Backup.read("""{"kind": "io.github.zvikaz.shiurim/history", "version": 99, "positions": {}}"""))
        assertNull(Backup.read("""{"kind": "io.github.zvikaz.shiurim/history", "version": 1}"""))
        val noSpeed = Backup.read("""{"kind": "io.github.zvikaz.shiurim/history", "version": 1, "positions": {}}""")!!
        assertNull(noSpeed.speed)
    }

    @Test
    fun onlyTheListenersHistoryIsKept() {
        val preferences = MemoryPreferences()
        preferences.edit().putString("p:series/1", "5000|100000|0|").putInt("something", 3).commit()
        assertEquals(setOf("p:series/1"), Positions(preferences).kept().keys)
    }

    @Test
    fun restoringAddsToWhatIsAlreadyHere() {
        val here = Positions(MemoryPreferences())
        here.save("series/1", 30_000, 100_000, "https://x/1.mp3")  // further here: kept
        here.save("series/2", 10_000, 100_000)  // heard there: heard, at its place here
        here.save("series/3", 10_000, 100_000, "https://x/new.mp3")  // another lesson of that number there: theirs
        here.save("mine/1", 1_000, 100_000)

        val there = Positions(MemoryPreferences())
        there.save("series/1", 20_000, 100_000, "https://x/1.mp3")
        there.finished("series/2")
        there.save("series/3", 50_000, 100_000, "https://x/old.mp3")
        there.save("theirs/4", 7_000, 100_000)
        here.restore(there.kept())

        assertEquals(30_000L, here.progress("series/1")!!.position)
        assertEquals(Progress(10_000, 100_000, true, null), here.progress("series/2"))
        assertEquals(Progress(50_000, 100_000, false, "https://x/old.mp3"), here.progress("series/3"))
        assertEquals(7_000L, here.progress("theirs/4")!!.position)
        assertEquals(1_000L, here.progress("mine/1")!!.position)
        assertEquals(listOf("theirs/4", "series/3", "mine/1"), here.recent())
    }

    @Test
    fun aDamagedEntryIsSkipped() {
        val here = Positions(MemoryPreferences())
        here.restore(mapOf("p:series/1" to "nonsense", "p:series/2" to "5000|100000|1|"))
        assertNull(here.progress("series/1"))
        assertTrue(here.progress("series/2")!!.finished)
    }
}

/** SharedPreferences in memory (Android's are only a stub in JVM tests) */
class MemoryPreferences : SharedPreferences {
    private val values = mutableMapOf<String, Any?>()

    override fun getAll(): Map<String, *> = values.toMap()
    override fun getString(key: String, defValue: String?) = values[key] as String? ?: defValue
    override fun getStringSet(key: String, defValues: Set<String>?) = @Suppress("UNCHECKED_CAST") (values[key] as Set<String>?) ?: defValues
    override fun getInt(key: String, defValue: Int) = values[key] as Int? ?: defValue
    override fun getLong(key: String, defValue: Long) = values[key] as Long? ?: defValue
    override fun getFloat(key: String, defValue: Float) = values[key] as Float? ?: defValue
    override fun getBoolean(key: String, defValue: Boolean) = values[key] as Boolean? ?: defValue
    override fun contains(key: String) = key in values
    override fun registerOnSharedPreferenceChangeListener(listener: SharedPreferences.OnSharedPreferenceChangeListener) {}
    override fun unregisterOnSharedPreferenceChangeListener(listener: SharedPreferences.OnSharedPreferenceChangeListener) {}

    override fun edit(): SharedPreferences.Editor = object : SharedPreferences.Editor {
        private val changes = mutableMapOf<String, Any?>()
        private var clear = false
        override fun putString(key: String, value: String?) = apply { changes[key] = value }
        override fun putStringSet(key: String, values: Set<String>?) = apply { changes[key] = values }
        override fun putInt(key: String, value: Int) = apply { changes[key] = value }
        override fun putLong(key: String, value: Long) = apply { changes[key] = value }
        override fun putFloat(key: String, value: Float) = apply { changes[key] = value }
        override fun putBoolean(key: String, value: Boolean) = apply { changes[key] = value }
        override fun remove(key: String) = apply { changes[key] = null }
        override fun clear() = apply { clear = true }
        override fun commit(): Boolean {
            if (clear) values.clear()
            for ((key, value) in changes) if (value == null) values.remove(key) else values[key] = value
            return true
        }
        override fun apply() { commit() }
    }
}
