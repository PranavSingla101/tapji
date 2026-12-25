package app.tapji

/**
 * Remembers the buttons that scroll by, so TapJi can say "slide back a little, you'll see Display"
 * when someone flies past it. Kept in memory only, and forgotten a while after the last question.
 */
class ListMemory {
    data class Row(val label: String, val type: String, val top: Int)

    /** Which way to a remembered button, or to a part that flew past unread. */
    enum class Way { ABOVE, BELOW }

    data class Known(val seenTop: Boolean, val seenBottom: Boolean, val missed: Way?, val passed: List<Pair<Row, Way>>)

    private class Page {
        /** Every button seen so far, top to bottom. */
        val order = mutableListOf<Row>()
        /** Buttons with something unread just above them. */
        val gaps = mutableSetOf<String>()
        /** List items on screen now, leaving out things like a search bar that don't move with the list. */
        var here = setOf<String>()
        var last = mapOf<String, Int>()
        val stuck = mutableMapOf<String, Int>()
        var seenTop = false
        var seenBottom = false

        fun place(label: String) = order.indexOfFirst { it.label == label }
    }

    private val pages = object : LinkedHashMap<String, Page>(16, 0.75f, true) {
        override fun removeEldestEntry(eldest: Map.Entry<String, Page>) = size > 20
    }

    fun clear() = pages.clear()

    fun remember(name: String, rows: List<Row>, canGoUp: Boolean, canGoDown: Boolean) {
        if (!canGoUp && !canGoDown) return
        val page = pages.getOrPut(name) { Page() }
        page.seenTop = page.seenTop || !canGoUp
        page.seenBottom = page.seenBottom || !canGoDown

        val unique = rows.distinctBy { it.label }
        val now = unique.associate { it.label to it.top }
        if (now == page.last) return
        val odd = oneOut(page.last, now)
        odd.forEach { page.stuck.merge(it, 1, Int::plus) }
        val fixed = page.stuck.filterValues { it >= 2 }.keys
        if (page.order.removeAll { it.label in fixed }) page.gaps -= fixed
        page.last = now

        val list = unique.filter { it.label !in odd && it.label !in fixed }
        page.here = list.map { it.label }.toSet()
        if (list.isNotEmpty()) merge(page, list, atTop = !canGoUp)
        page.gaps.removeAll { gap ->
            val at = page.place(gap)
            at <= 0 || (gap in page.here && page.order[at - 1].label in page.here)
        }
    }

    /**
     * Real list items all move by the same amount. Anything that was there before and moved
     * differently, or not at all, isn't part of the list.
     */
    private fun oneOut(before: Map<String, Int>, now: Map<String, Int>): Set<String> {
        val both = now.keys intersect before.keys
        val moved = both.groupBy { now.getValue(it) - before.getValue(it) }.filterKeys { it != 0 }
        val list = moved.values.maxByOrNull { it.size }?.takeIf { it.size >= 2 }
        if (list != null) return both - list.toSet()
        // No shared rows moved together. Either the list jumped, leaving only a search bar or the like
        // behind, or nothing moved and the page is just being drawn.
        val jumped = both.size <= 2 && before.size - both.size >= 3 && now.size - both.size >= 3
        return if (jumped) both else emptySet()
    }

    private fun merge(page: Page, now: List<Row>, atTop: Boolean) {
        val order = page.order
        val first = now.indexOfFirst { page.place(it.label) >= 0 }
        if (first < 0) { // nothing familiar, so the list jumped
            val at = when {
                order.isEmpty() || atTop -> 0
                page.gaps.isNotEmpty() -> page.place(page.gaps.first())
                else -> order.size
            }
            if (at < order.size) page.gaps += order[at].label
            if (at > 0) page.gaps += now.first().label
            order.addAll(at, now)
            return
        }
        // Whatever sits above the first familiar button goes just above it, and the rest follows on.
        val known = now[first].label
        order.addAll(page.place(known), now.take(first))
        if (first > 0 && page.gaps.remove(known)) page.gaps += now.first().label
        var at = page.place(known)
        for (row in now.drop(first + 1)) {
            val spot = page.place(row.label)
            if (spot >= 0) at = spot else order.add(++at, row)
        }
    }

    fun recall(name: String, visible: Set<String>): Known? {
        val page = pages[name] ?: return null
        val top = page.order.indexOfFirst { it.label in page.here }
        fun way(at: Int) = if (at <= top) Way.ABOVE else Way.BELOW
        return Known(
            page.seenTop, page.seenBottom,
            missed = page.gaps.firstOrNull()?.let { way(page.place(it)) },
            passed = if (top < 0) emptyList() else page.order.withIndex()
                .filter { it.value.label !in visible }.take(60).map { it.value to way(it.index) },
        )
    }
}
