// The listener's progress, as the Android app keeps it (android/.../Positions.kt): each lesson's, and the series heard
// lately (newest first), which the site's "continue" lists. A lesson is "<series id>/<its number in the series>".
// Kept in UserDefaults, a string per lesson ("p:<lesson>" = "position|duration|finished|audio url") and "recent".
import Foundation

/// where a lesson was stopped (ms), of how long it is (0 if not known yet), whether it was heard to its end; and its
/// audio's address (nil if kept before it was), which tells whether it's still the lesson of that number
struct Progress: Equatable {
    var position: Int64
    var duration: Int64
    var finished: Bool
    var url: String?

    var fraction: Double { finished ? 1 : duration > 0 ? Double(position) / Double(duration) : 0 }
}

final class Positions {
    static let shared = Positions(defaults: .standard)
    static let recentLimit = 30
    static let nearEnd: Int64 = 5_000  // tolerate only player/timing imprecision right at the end
    static let renumbered = 20  // lessons a series may have lost since a lesson's progress was kept

    private let defaults: UserDefaults

    init(defaults: UserDefaults) { self.defaults = defaults }

    static func series(of lesson: String) -> String {
        guard let slash = lesson.lastIndex(of: "/") else { return lesson }
        return String(lesson[..<slash])
    }

    static func number(of lesson: String) -> Int? {
        guard let slash = lesson.lastIndex(of: "/") else { return nil }
        return Int(lesson[lesson.index(after: slash)...])
    }

    /// "<series>/<number>", a positive number, and no line breaks: what the page may pass
    static func isLesson(_ value: String) -> Bool {
        let series = series(of: value)
        return !series.isEmpty && series != value && !series.contains("\n") && (number(of: value) ?? 0) > 0
    }

    func progress(_ lesson: String) -> Progress? {
        guard let text = defaults.string(forKey: "p:" + lesson) else { return nil }
        let parts = text.split(separator: "|", maxSplits: 3, omittingEmptySubsequences: false).map(String.init)
        guard parts.count >= 3, let position = Int64(parts[0]), let duration = Int64(parts[1]) else { return nil }
        let url = parts.count > 3 && !parts[3].isEmpty ? parts[3] : nil
        return Progress(position: position, duration: duration, finished: parts[2] == "1", url: url)
    }

    private func store(_ lesson: String, _ p: Progress) {
        defaults.set("\(p.position)|\(p.duration)|\(p.finished ? 1 : 0)|\(p.url ?? "")", forKey: "p:" + lesson)
    }

    /// what was kept for this lesson, unless it was another's (by its audio)
    private func own(_ lesson: String, _ url: String?) -> Progress? {
        guard let old = progress(lesson) else { return nil }
        return url == nil || old.url == nil || old.url == url ? old : nil
    }

    func save(_ lesson: String, position: Int64, duration: Int64, url: String? = nil) {
        let old = own(lesson, url)
        // "Heard" is durable: replaying the beginning of a finished lesson must not make it unfinished again.
        let finished = old?.finished == true || (duration > 0 && position >= duration - Positions.nearEnd)
        store(lesson, Progress(position: position, duration: duration, finished: finished, url: url ?? old?.url))
        heard(lesson)
    }

    func finished(_ lesson: String, url: String? = nil) {
        var p = own(lesson, url) ?? Progress(position: 0, duration: 0, finished: false)
        p.finished = true
        p.url = url ?? p.url
        store(lesson, p)
        heard(lesson)
    }

    /// Undo an explicit or automatic heard mark, keeping useful partial progress.
    func unfinished(_ lesson: String) {
        guard var p = progress(lesson) else { return }
        if p.duration > 0 && p.position >= p.duration - Positions.nearEnd { p.position = 0 }
        p.finished = false
        store(lesson, p)
        heard(lesson)
    }

    /// Mark every currently known lesson of a series as heard, and continue after its last one.
    func finishedSeries(_ series: String, lessons: Int) {
        guard lessons > 0 else { return }
        for number in 1...lessons {
            var p = progress("\(series)/\(number)") ?? Progress(position: 0, duration: 0, finished: false)
            p.finished = true
            store("\(series)/\(number)", p)
        }
        heard("\(series)/\(lessons)")
    }

    func unfinishedSeries(_ series: String, lessons: Int) {
        guard lessons > 0 else { return }
        for number in 1...lessons {
            guard var p = progress("\(series)/\(number)") else { continue }
            if p.duration > 0 && p.position >= p.duration - Positions.nearEnd { p.position = 0 }
            p.finished = false
            store("\(series)/\(number)", p)
        }
        heard("\(series)/1")
    }

    /// Remove this series' entry from Continue without changing any lesson's progress or heard state.
    func dismiss(_ lesson: String) {
        let series = Positions.series(of: lesson)
        defaults.set(recent().filter { Positions.series(of: $0) != series }.joined(separator: "\n"), forKey: "recent")
    }

    /// the lesson last heard of each series heard lately, newest first
    func recent() -> [String] {
        (defaults.string(forKey: "recent") ?? "").split(separator: "\n").map(String.init).filter { !$0.isEmpty }
    }

    private func heard(_ lesson: String) {
        let series = Positions.series(of: lesson)
        let recent = [lesson] + self.recent().filter { Positions.series(of: $0) != series }
        defaults.set(recent.prefix(Positions.recentLimit).joined(separator: "\n"), forKey: "recent")
    }

    /// a lesson's progress, kept by its number in its series, which changes when the series does: what was kept for
    /// another lesson (by its audio) isn't this one's, whose own may be kept by another number
    func progress(series: String, number: Int, url: String?, count: Int) -> Progress? {
        if let kept = progress("\(series)/\(number)"), kept.url == nil || url == nil || kept.url == url { return kept }
        guard let url = url else { return nil }
        for other in 1...max(1, count + Positions.renumbered) {
            if let kept = progress("\(series)/\(other)"), kept.url == url { return kept }
        }
        return nil
    }

    /// every lesson's progress, for the page: "<lesson>": [position, duration, finished (0 or 1)]
    func all() -> [String: [Int64]] {
        var result: [String: [Int64]] = [:]
        for (key, _) in defaults.dictionaryRepresentation() where key.hasPrefix("p:") {
            let lesson = String(key.dropFirst(2))
            if let p = progress(lesson) { result[lesson] = [p.position, p.duration, p.finished ? 1 : 0] }
        }
        return result
    }
}
