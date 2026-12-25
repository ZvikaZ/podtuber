// What the site publishes for the apps (podtuber/index_page.py's write_catalog, as android/.../Catalog.kt reads it):
// the catalog (the rabbis, their series, the newest lessons) and each series' lessons, in a file of its own; and the
// covers. Kept in the app's caches: used while current, fetched when not, and as kept when the site can't be reached.
import UIKit

/// the site the app shows (config.toml's base_url)
let siteURL = URL(string: "https://zvikaz.github.io/podtuber/")!

struct Series {
    let id: String
    let name: String
    let rav: String
    let lessons: Int
    let updated: String
    let course: Bool
    let art: String
    let feed: String  // its podcast feed, for adding it to a podcast app
    let origin: String  // the site its lessons are from
}

struct Newest {
    let series: String
    let position: Int
    let title: String
    let url: String
}

struct Lesson {
    let series: String
    let position: Int
    let title: String
    let date: String
    let minutes: Int?
    let url: String

    var key: String { "\(series)/\(position)" }
}

struct Catalog {
    static let version = 1  // the catalog's version this app reads

    let series: [String: Series]
    let ravImages: [String: String]
    let ravFaces: [String: String]  // each rav's face, a small square picture (the mini player's)
    let newest: [Newest]

    /// a series' artwork, a path in the site: its own, if the site has it, or its rav's
    func art(of series: Series) -> String? {
        if !series.art.isEmpty && !series.art.contains("://") { return series.art }
        return ravImages[series.rav]
    }

    /// what a lesson's line says of where it's from: its series, rav, and the site it's from
    func about(_ series: Series) -> String {
        [series.name, series.rav, series.origin].filter { !$0.isEmpty }.joined(separator: " · ")
    }

    static func parse(_ data: Data) throws -> Catalog {
        guard let json = try JSONSerialization.jsonObject(with: data) as? [String: Any] else { throw SiteError.format }
        if let version = json["version"] as? Int, version > Catalog.version { throw SiteError.format }
        var series: [String: Series] = [:]
        for item in json["series"] as? [[String: Any]] ?? [] {
            guard let id = item["id"] as? String, let name = item["name"] as? String, let rav = item["rav"] as? String
            else { continue }
            series[id] = Series(id: id, name: name, rav: rav, lessons: item["lessons"] as? Int ?? 0,
                                updated: item["updated"] as? String ?? "", course: item["course"] as? Bool ?? false,
                                art: item["art"] as? String ?? "", feed: item["feed"] as? String ?? "",
                                origin: item["origin"] as? String ?? "")
        }
        var images: [String: String] = [:]
        var faces: [String: String] = [:]
        for rav in json["ravs"] as? [[String: Any]] ?? [] {
            guard let name = rav["name"] as? String else { continue }
            if let image = rav["image"] as? String, !image.isEmpty { images[name] = image }
            if let face = rav["face"] as? String, !face.isEmpty { faces[name] = face }
        }
        let newest = (json["newest"] as? [[String: Any]] ?? []).compactMap { item -> Newest? in
            guard let s = item["series"] as? String, let p = item["position"] as? Int else { return nil }
            return Newest(series: s, position: p, title: item["title"] as? String ?? "", url: item["url"] as? String ?? "")
        }
        return Catalog(series: series, ravImages: images, ravFaces: faces, newest: newest)
    }

    /// a series' lessons file: [title, date, minutes, audio url, description] each, in order
    static func parseLessons(_ series: String, _ data: Data) throws -> [Lesson] {
        guard let rows = try JSONSerialization.jsonObject(with: data) as? [[Any]] else { throw SiteError.format }
        return rows.enumerated().map { index, row in
            Lesson(series: series, position: index + 1, title: row.count > 0 ? row[0] as? String ?? "" : "",
                   date: row.count > 1 ? row[1] as? String ?? "" : "", minutes: row.count > 2 ? row[2] as? Int : nil,
                   url: row.count > 3 ? row[3] as? String ?? "" : "")
        }
    }
}

enum SiteError: Error { case format, offline }

final class Site {
    static let shared = Site()
    private static let maxAge: TimeInterval = 6 * 60 * 60

    private let directory: URL
    private var catalog: Catalog?
    private var lessons: [String: (updated: String, lessons: [Lesson])] = [:]
    private var covers = NSCache<NSString, UIImage>()
    private let session: URLSession

    init() {
        directory = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("site")
        let configuration = URLSessionConfiguration.default
        configuration.timeoutIntervalForRequest = 8
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        session = URLSession(configuration: configuration)
    }

    /// the catalog; throws if it was never fetched and the site can't be reached
    @MainActor
    func catalog() async throws -> Catalog {
        let file = directory.appendingPathComponent("catalog.json")
        let current = age(of: file).map { $0 < Site.maxAge } ?? false
        if let catalog = catalog, current { return catalog }
        let data = current ? try Data(contentsOf: file) : try await fetchOrKept("catalog.json", file)
        let parsed = try Catalog.parse(data)
        catalog = parsed
        return parsed
    }

    /// a series' lessons, as of its last update in the catalog (a newer one fetches them again)
    @MainActor
    func lessons(_ series: String) async throws -> [Lesson] {
        let updated = try await catalog().series[series]?.updated ?? ""
        if let kept = lessons[series], kept.updated == updated { return kept.lessons }
        let file = directory.appendingPathComponent("lessons/\(series).json")
        let stamp = directory.appendingPathComponent("lessons/\(series).updated")
        let current = (try? String(contentsOf: stamp, encoding: .utf8)) == updated && FileManager.default.fileExists(atPath: file.path)
        let data: Data
        if current {
            data = try Data(contentsOf: file)
        } else {
            data = try await fetchOrKept("lessons/\(series).json", file)
            try? updated.write(to: stamp, atomically: true, encoding: .utf8)
        }
        let parsed = try Catalog.parseLessons(series, data)
        lessons[series] = (updated, parsed)
        return parsed
    }

    /// a cover, by its path in the site, fetched once and kept
    @MainActor
    func cover(_ path: String?) async -> UIImage? {
        guard let path = path, !path.isEmpty, !path.contains(".."), !path.contains("://") else { return nil }
        if let image = covers.object(forKey: path as NSString) { return image }
        let file = directory.appendingPathComponent("covers/" + path)
        var data = try? Data(contentsOf: file)
        if data == nil { data = try? await fetchOrKept(path, file) }
        guard let data = data, let image = UIImage(data: data) else { return nil }
        covers.setObject(image, forKey: path as NSString)
        return image
    }

    private func age(of file: URL) -> TimeInterval? {
        guard let date = (try? FileManager.default.attributesOfItem(atPath: file.path))?[.modificationDate] as? Date
        else { return nil }
        return Date().timeIntervalSince(date)
    }

    /// the file from the site, kept; or as kept before, when the site can't be reached
    private func fetchOrKept(_ path: String, _ file: URL) async throws -> Data {
        do {
            guard let url = URL(string: path, relativeTo: siteURL) else { throw SiteError.format }
            let (data, response) = try await session.data(from: url)
            guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw SiteError.offline }
            try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
            try? data.write(to: file, options: .atomic)
            return data
        } catch {
            if let kept = try? Data(contentsOf: file) { return kept }
            throw error
        }
    }
}
