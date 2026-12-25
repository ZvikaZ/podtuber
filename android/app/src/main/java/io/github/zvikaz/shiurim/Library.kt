package io.github.zvikaz.shiurim

/** where the library's lessons and the listener's progress come from (the site and the phone; fakes in tests) */
interface Source {
    fun catalog(): Catalog
    fun lessons(seriesId: String): List<Lesson>
    fun searchIndex(): List<SearchEntry>
}

interface Listening {
    fun progress(lesson: String): Progress?
    fun recent(): List<String>
}

/** the texts the library shows, from the app's resources */
data class Labels(
    val continueTab: String, val newestTab: String, val ravsTab: String,
    val seriesCount: (Int) -> String, val lessonsCount: (Int) -> String, val minutes: (Int) -> String,
)

/** a node of the browse tree: a folder (browsable), or a lesson (playable) */
data class Node(
    val id: String, val title: String, val subtitle: String = "", val browsable: Boolean = false,
    val art: String? = null,  // an image of the site (a path in it), or one of the app's icons ("icon:<name>")
    val progress: Progress? = null, val grid: Boolean = false,  // grid: its children shown as a grid
    val url: String? = null,  // a lesson's audio
    val series: String? = null,  // a series', or a lesson's: which can be added to a podcast app
    val about: String = "",  // a lesson's series and rav, for the phone's player
    val face: String? = null,  // its rav's small image, for the mini player
    val dismissible: Boolean = false,  // this copy is an entry in Continue, and can be removed from it
)

data class Queue(val lessons: List<Node>, val start: Int, val position: Long)

/**
 * The browse tree, as Android Auto and the phone show it:
 *   root: the rabbis, the newest lessons, continue (the series heard lately, each at its next lesson)
 *   a rav: his series, ordered by courses, holidays, and general lessons
 *   a series: its lessons, numbered, with how much of each was heard
 * Ids: "continue", "newest", "ravs", "rav/<name>", "series/<id>", "lesson/<series id>/<number>"
 */
class Library(private val source: Source, private val listening: Listening, private val labels: Labels) {
    companion object {
        const val ROOT = "root"
        const val CONTINUE = "continue"
        const val NEWEST = "newest"
        const val RAVS = "ravs"
        private val GROUP_ORDER = listOf("course", "holiday", "general")
        private const val SEARCH_LIMIT = 60
        private const val SERIES_FOUND = 20
        private const val RENUMBERED = 20  // lessons a series may have lost since a lesson's progress was kept

        fun lessonId(series: String, position: Int) = "lesson/$series/$position"
        /** a lesson id's "<series id>/<number>" (as Positions keeps it), series id and number */
        fun lessonKey(id: String) = id.removePrefix("lesson/")
        fun lessonParts(id: String) = lessonKey(id).let { it.substringBeforeLast('/') to it.substringAfterLast('/').toInt() }
    }

    fun root() = listOf(
        Node(RAVS, labels.ravsTab, browsable = true, art = "icon:ravs", grid = true),
        Node(NEWEST, labels.newestTab, browsable = true, art = "icon:newest"),
        Node(CONTINUE, labels.continueTab, browsable = true, art = "icon:continue"),
    )

    fun children(id: String): List<Node> = when {
        id == ROOT -> root()
        id == CONTINUE -> continueListening()
        id == NEWEST -> source.catalog().newest.mapNotNull { newest ->
            val series = source.catalog().series(newest.series) ?: return@mapNotNull null
            Node(lessonId(newest.series, newest.position), newest.title, about(series),
                art = art(series), progress = progressOf(series.id, newest.position, newest.url, series.lessons),
                url = newest.url, series = series.id)
        }
        id == RAVS -> source.catalog().ravs.map {
            Node("rav/${it.name}", it.name, labels.seriesCount(it.seriesCount), browsable = true, art = it.image)
        }
        id.startsWith("rav/") -> sorted(source.catalog().seriesOf(id.removePrefix("rav/"))).map(::seriesNode)
        id.startsWith("series/") -> lessonNodes(id.removePrefix("series/"))
        else -> emptyList()
    }

    /** a node by its id (what Android Auto asks for a node it has kept, such as the one playing) */
    fun node(id: String): Node? = when {
        id.startsWith("lesson/") -> {
            val (series, position) = lessonParts(id)
            lessonNodes(series).getOrNull(position - 1)
        }
        id.startsWith("series/") -> source.catalog().series(id.removePrefix("series/"))?.let(::seriesNode)
        else -> (root() + children(RAVS)).find { it.id == id }
    }

    /**
     * playing a lesson plays its series on from it, from where it was stopped: the queue is it and the lessons after
     * it (the car shows the queue from its top, and has no use for the lessons before: its "back" is 10 seconds)
     */
    fun queue(lessonId: String): Queue? {
        val (series, position) = lessonParts(lessonId)
        val lessons = lessonNodes(series).ifEmpty { return null }
        val start = (position - 1).coerceIn(lessons.indices)
        val progress = lessons[start].progress
        return Queue(lessons.drop(start), 0, if (progress != null && !progress.finished) progress.position else 0)
    }

    /**
     * What a search finds, as the site's does: the series with every word of it in their name or rav, then the
     * lessons with every word in their title or description (of all lessons, from the site's search index; of the
     * newest only, if it can't be had). Each names its rav first, as results are of many ravs (and the car shows
     * one line of a result's details, which a long series name would fill)
     */
    fun search(query: String): List<Node> {
        val words = normalize(query).split(' ').filter { it.isNotEmpty() }
        if (words.isEmpty()) return emptyList()
        fun matches(text: String) = normalize(text).let { normalized -> words.all { it in normalized } }
        val catalog = source.catalog()
        val series = sorted(catalog.series.filter { matches("${it.name} ${it.rav}") }).take(SERIES_FOUND)
        val index = runCatching { source.searchIndex() }.getOrNull()
            ?: catalog.newest.map { SearchEntry(it.series, it.position, it.title, "", it.date, it.minutes, it.url) }
        val lessons = index.asSequence().filter { matches("${it.title} ${it.description}") }
            .mapNotNull { entry -> catalog.series(entry.series)?.let { foundLesson(entry, it) } }
            .take(SEARCH_LIMIT - series.size).toList()
        return series.map { seriesNode(it).let { node -> node.copy(subtitle = "${it.rav} · ${node.subtitle}") } } + lessons
    }

    private fun foundLesson(entry: SearchEntry, series: Series) = Node(
        lessonId(series.id, entry.position), entry.title,
        listOf(series.rav, series.name, series.origin).filter { it.isNotEmpty() }.joinToString(" · "), art = art(series),
        progress = progressOf(series.id, entry.position, entry.url, series.lessons), url = entry.url, series = series.id)

    /** the series a node is, or is of (for adding it to a podcast app) */
    fun seriesOf(id: String): Series? = when {
        id.startsWith("series/") -> source.catalog().series(id.removePrefix("series/"))
        id.startsWith("lesson/") -> source.catalog().series(lessonParts(id).first)
        else -> null
    }

    /**
     * What "play <query>" plays: with none, what was heard last (or the newest lesson); a series, on from where it was
     * left; a rav, his newest lesson
     */
    fun play(query: String): Queue? {
        val catalog = source.catalog()
        if (normalize(query).isBlank()) {
            val next = continueListening().firstOrNull()?.id ?: catalog.newest.firstOrNull()?.let { lessonId(it.series, it.position) }
            return next?.let(::queue)
        }
        val words = normalize(query).split(' ').filter { it.isNotEmpty() && it != "הרב" }
        fun score(text: String) = normalize(text).let { normalized -> words.count { it in normalized } }
        val series = catalog.series.maxByOrNull { score(it.name) * 2 + score(it.rav) }
            ?.takeIf { score(it.name) > 0 && score(it.name) * 2 + score(it.rav) >= words.size }
        if (series != null) return queue(nextIn(series))
        val rav = catalog.ravs.maxByOrNull { score(it.name) }?.takeIf { score(it.name) > 0 }
            ?: return search(query).firstOrNull { !it.browsable }?.let { queue(it.id) }  // a lesson, by its title
        val newest = catalog.newest.firstOrNull { catalog.series(it.series)?.rav == rav.name }
            ?: catalog.seriesOf(rav.name).maxByOrNull { it.updated }?.let { Newest(it.id, it.lessons, "", "", null, "") }
        return newest?.let { queue(lessonId(it.series, it.position)) }
    }

    /** the lesson before this one in its series, from where it was left, and those after it; none before the first */
    fun previous(id: String): Queue? {
        val (series, position) = lessonParts(id)
        return if (position > 1) queue(lessonId(series, position - 1)) else null
    }

    /** the series heard lately, each at its lesson to continue: the one left in the middle, or the next */
    private fun continueListening(): List<Node> = listening.recent().mapNotNull { key ->
        val seriesId = lessonParts(key).first
        val lessons = runCatching { lessonNodes(seriesId) }.getOrDefault(emptyList())
        val series = source.catalog().series(seriesId) ?: return@mapNotNull null
        lessons.getOrNull(goOn(key, lessons))?.copy(subtitle = about(series), dismissible = true)
    }

    /**
     * the lesson (its index) a series heard lately goes on from: the one heard last, if it was left in its middle, else
     * the one after it. Found by its audio, if the series was renumbered since (a lesson added before it, or removed)
     */
    private fun goOn(key: String, lessons: List<Node>): Int {
        val kept = listening.progress(key)
        val at = kept?.url?.let { url -> lessons.indexOfFirst { it.url == url }.takeIf { it >= 0 } }
            ?: (lessonParts(key).second - 1)
        return if (kept?.finished == true) at + 1 else at
    }

    /**
     * a lesson's progress. It's kept by the lesson's number in its series, which changes when the series does: what
     * was kept for another lesson (by its audio) isn't this one's, whose own may be kept by another number
     */
    private fun progressOf(series: String, position: Int, url: String?, count: Int) =
        progressIn(series, count)(position, url)

    /** progressOf, for many lessons of a series (what's kept by other numbers is read once) */
    private fun progressIn(series: String, count: Int): (Int, String?) -> Progress? {
        val byAudio by lazy {
            (1..count + RENUMBERED).mapNotNull { listening.progress("$series/$it") }.filter { it.url != null }
                .associateBy { it.url }
        }
        return { position, url ->
            val kept = listening.progress("$series/$position")
            if (kept != null && (kept.url == null || url == null || kept.url == url)) kept
            else url?.let { byAudio[it] }
        }
    }

    /** a series' lesson to go on from: the last one heard, or after it; else its first (a course) or newest */
    private fun nextIn(series: Series): String {
        val heard = listening.recent().firstOrNull { it.substringBeforeLast('/') == series.id }
        if (heard != null) {
            val next = goOn(heard, lessonNodes(series.id)) + 1
            if (next <= series.lessons) return lessonId(series.id, next)
        }
        return lessonId(series.id, if (series.course) 1 else series.lessons)
    }

    private fun lessonNodes(seriesId: String): List<Node> {
        val series = source.catalog().series(seriesId) ?: return emptyList()
        val lessons = source.lessons(seriesId)
        val progressOf = progressIn(seriesId, lessons.size)
        val face = source.catalog().rav(series.rav)?.face
        return lessons.map { lesson ->
            // (a lesson whose date isn't known, such as one of files all uploaded at once, has none)
            val details = listOfNotNull(lesson.date.ifEmpty { null }, lesson.minutes?.let(labels.minutes)).joinToString(" · ")
            Node(lessonId(seriesId, lesson.position), "${lesson.position}. ${lesson.title}", details, art = art(series),
                progress = progressOf(lesson.position, lesson.url), url = lesson.url,
                series = seriesId, about = "${series.name}, ${series.rav}", face = face)
        }
    }

    private fun seriesNode(series: Series) = Node(
        "series/${series.id}", series.name,
        listOf(labels.lessonsCount(series.lessons), series.years, series.origin).filter { it.isNotEmpty() }.joinToString(" · "),
        browsable = true, art = art(series), series = series.id,
        progress = (1..series.lessons).count { listening.progress("${series.id}/$it")?.finished == true }.let { heard ->
            Progress(heard.toLong(), series.lessons.toLong(), heard == series.lessons)
        },
    )

    /** what a lesson's line says of where it's from: its series, rav, and the site it's from */
    private fun about(series: Series) = listOf(series.name, series.rav, series.origin).filter { it.isNotEmpty() }
        .joinToString(" · ")

    /** a series' artwork: its own, if the site has it (a podcast published elsewhere has its own elsewhere), or its rav's */
    private fun art(series: Series) = series.art.takeIf { it.isNotEmpty() && "://" !in it }
        ?: source.catalog().rav(series.rav)?.image

    /** holidays in the order of the year; any other series by name, unless it has a place of its own (a Bible book's) */
    private fun sorted(series: List<Series>) = series.sortedWith(compareBy<Series>({ GROUP_ORDER.indexOf(it.group) },
        { it.order }, { it.name }))

    /** for searching: no niqqud, quotes or gershayim; common spellings as one ('אלוקים', 'אלקים') */
    private fun normalize(text: String) = text.replace(Regex("[֑-ׇ]"), "")
        .replace(Regex("[\"'`״׳’‘”“]"), "").lowercase()
        .replace("אלוק", "אלק").replace("וו", "ו").replace("יי", "י")
        .split(Regex("\\s+")).joinToString(" ").trim()
}
