package app.tapji

import app.tapji.ListMemory.Row
import app.tapji.ListMemory.Way
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Uses the real Settings list, with a search bar that stays put while everything else moves. */
class ListMemoryTest {
    private val settings = listOf(
        "Network", "Devices", "Apps", "Notifications", "Battery", "Storage", "Sound", "Display", "Wallpaper", "Accessibility",
        "Security", "Location", "Safety", "Passwords", "Wellbeing", "Google", "System", "About", "Tips",
    )
    private val memory = ListMemory()

    /** The screen shows seven rows, starting from [first]. */
    private fun show(first: Int): ListMemory.Known {
        val rows = settings.withIndex().filter { it.index in first until first + 7 }
            .map { Row(it.value, "button", 400 + (it.index - first) * 200) }
        val search = Row("Search", "button", if (first == 0) 300 else 100)
        memory.remember("Settings", listOf(search) + rows, canGoUp = first > 0, canGoDown = first + 7 < settings.size)
        return memory.recall("Settings", rows.map { it.label }.toSet() + "Search")!!
    }

    private fun ListMemory.Known.way(label: String) = passed.firstOrNull { it.first.label == label }?.second

    @Test fun `remembers what went past and which way it is`() {
        show(0); show(4); show(8)
        val end = show(12)
        assertEquals(Way.ABOVE, end.way("Display"))
        assertEquals(true, end.seenTop && end.seenBottom)
        assertNull(end.missed)
        assertEquals(Way.BELOW, show(0).way("Display"))
    }

    @Test fun `notices when a hard flick skips part of the list`() {
        show(0)
        val end = show(12)
        assertEquals(Way.ABOVE, end.missed)
        assertNull(end.way("Display"))
    }

    @Test fun `fills the gap in on the way back up`() {
        show(0); show(12)
        assertEquals(Way.ABOVE, show(8).missed)
        val middle = show(5)
        assertNull(middle.missed)
        assertEquals(Way.ABOVE, middle.way("Network"))
        assertEquals(Way.BELOW, middle.way("System"))
    }

    @Test fun `flicking down and back up still leaves the gap known`() {
        show(0); show(12)
        assertEquals(Way.BELOW, show(0).missed)
    }

    @Test fun `landing in the middle of a gap keeps both sides unread`() {
        show(0); show(12)
        val rows = listOf("Wallpaper", "Accessibility").mapIndexed { i, l -> Row(l, "button", 400 + i * 200) }
        memory.remember("Settings", rows, canGoUp = true, canGoDown = true)
        val known = memory.recall("Settings", setOf("Wallpaper", "Accessibility"))!!
        assertEquals(Way.ABOVE, known.way("Network"))
        assertEquals(Way.BELOW, known.way("System"))
        assert(known.missed != null)
    }

    @Test fun `a page being drawn does not make it forget`() {
        show(0); show(4); show(8); show(12)
        for (count in listOf(2, 3, 5, 7, 2, 4)) { // rows appear a few at a time, without moving
            val rows = settings.subList(12, 12 + count).mapIndexed { i, l -> Row(l, "button", 400 + i * 200) }
            memory.remember("Settings", rows, canGoUp = true, canGoDown = false)
        }
        assertEquals(Way.ABOVE, show(12).way("Display"))
        assertEquals(settings.drop(7), show(0).passed.map { it.first.label })
    }

    @Test fun `keeps the order right after many flicks`() {
        for (first in listOf(0, 12, 6, 0, 9, 3, 12, 5, 0)) show(first)
        val all = show(0).passed.map { it.first.label }
        assertEquals(settings.drop(7), all)
    }
}
