// The app in a car, by CarPlay: what Android Auto shows (android/.../Library.kt), in CarPlay's templates. Three tabs:
// the ravs (their series, then a series' lessons), the newest lessons, and continue listening; a lesson chosen plays
// its series on from it, from where it was left (Player.swift), and opens the system's now playing screen, whose
// buttons are the player's lock-screen ones (back 10, forward 30, and its speed).
// It needs Apple's CarPlay audio entitlement (com.apple.developer.carplay-audio): until Apple grants it, only the
// simulator's builds have it (ios/build.sh), and an iPhone shows no CarPlay app.
import CarPlay
import UIKit

final class CarPlaySceneDelegate: UIResponder, CPTemplateApplicationSceneDelegate {
    private var car: CarPlayScreens?

    func templateApplicationScene(_ templateApplicationScene: CPTemplateApplicationScene,
                                  didConnect interfaceController: CPInterfaceController) {
        car = CarPlayScreens(interfaceController)
        car?.start()
        print("SHIURIM car: connected")  // (for the simulator test)
        fflush(stdout)
    }

    func templateApplicationScene(_ templateApplicationScene: CPTemplateApplicationScene,
                                  didDisconnectInterfaceController interfaceController: CPInterfaceController) {
        car = nil
    }
}

final class CarPlayScreens: NSObject {
    private let interface: CPInterfaceController
    private let ravs = CPListTemplate(title: "רבנים", sections: [])
    private let newest = CPListTemplate(title: "חדשים", sections: [])
    private let listening = CPListTemplate(title: "המשך", sections: [])

    init(_ interface: CPInterfaceController) {
        self.interface = interface
        super.init()
    }

    /// what fits in a list: the car's own limit, and no more than a list is quick to draw
    private var limit: Int { min(CPListTemplate.maximumItemCount, 200) }

    func start() {
        ravs.tabImage = UIImage(systemName: "person.2")
        newest.tabImage = UIImage(systemName: "sparkles")
        listening.tabImage = UIImage(systemName: "play.circle")
        for list in [ravs, newest, listening] { list.emptyViewTitleVariants = ["טוען…"] }
        interface.setRootTemplate(CPTabBarTemplate(templates: [ravs, newest, listening]), animated: false, completion: nil)
        let nowPlaying = CPNowPlayingTemplate.shared
        nowPlaying.isUpNextButtonEnabled = false
        nowPlaying.isAlbumArtistButtonEnabled = false
        nowPlaying.updateNowPlayingButtons([CPNowPlayingPlaybackRateButton { _ in Player.shared.nextSpeed() }])
        NotificationCenter.default.addObserver(self, selector: #selector(heard), name: .positionsChanged, object: nil)
        Task { @MainActor in await fill() }
    }

    @objc private func heard() {
        Task { @MainActor in
            guard let catalog = try? await Site.shared.catalog() else { return }
            await fillListening(catalog)
        }
    }

    @MainActor
    private func fill() async {
        guard let catalog = try? await Site.shared.catalog() else {
            for list in [ravs, newest, listening] { list.emptyViewTitleVariants = ["אין חיבור לאתר"] }
            return
        }
        let ravList = ravItems(catalog)
        ravs.updateSections([CPListSection(items: ravList)])
        print("SHIURIM car: \(ravList.count) ravs, \(catalog.newest.count) newest")
        fflush(stdout)
        newest.updateSections([CPListSection(items: catalog.newest.prefix(limit).compactMap { item -> CPListItem? in
            guard let series = catalog.series[item.series] else { return nil }
            return lessonItem(key: "\(item.series)/\(item.position)", title: item.title, detail: series.rav + " · " + series.name,
                              series: series, catalog: catalog, url: item.url)
        })])
        await fillListening(catalog)
    }

    /// the series heard lately, each at its lesson to go on from: the one left in its middle, or the next
    @MainActor
    private func fillListening(_ catalog: Catalog) async {
        var items: [CPListItem] = []
        for key in Positions.shared.recent().prefix(limit) {
            let seriesId = Positions.series(of: key)
            guard let series = catalog.series[seriesId], let lessons = try? await Site.shared.lessons(seriesId) else { continue }
            let kept = Positions.shared.progress(key)
            var at = kept?.url.flatMap { url in lessons.firstIndex { $0.url == url } } ?? ((Positions.number(of: key) ?? 1) - 1)
            if kept?.finished == true { at += 1 }
            guard lessons.indices.contains(at) else { continue }
            let lesson = lessons[at]
            items.append(lessonItem(key: lesson.key, title: "\(lesson.position). \(lesson.title)",
                                    detail: series.rav + " · " + series.name, series: series, catalog: catalog, url: lesson.url))
        }
        listening.emptyViewTitleVariants = ["כאן יופיעו הסדרות ששמעת"]
        listening.updateSections([CPListSection(items: items)])
    }

    private func ravItems(_ catalog: Catalog) -> [CPListItem] {
        let byRav = Dictionary(grouping: catalog.series.values, by: \.rav)
        let names = byRav.keys.sorted { byRav[$0]!.count != byRav[$1]!.count ? byRav[$0]!.count > byRav[$1]!.count
                                        : $0.compare($1, locale: Locale(identifier: "he")) == .orderedAscending }
        return names.prefix(limit).map { rav in
            let series = byRav[rav]!.sorted { $0.updated > $1.updated }
            let item = CPListItem(text: rav, detailText: series.count == 1 ? "סדרה אחת" : "\(series.count) סדרות")
            item.accessoryType = .disclosureIndicator
            image(catalog.ravImages[rav], for: item)
            item.handler = { [weak self] _, done in
                self?.push(CPListTemplate(title: rav, sections: [CPListSection(items: series.prefix(self?.limit ?? 100).map {
                    self?.seriesItem($0, catalog) ?? CPListItem(text: $0.name, detailText: nil)
                })]))
                done()
            }
            return item
        }
    }

    private func seriesItem(_ series: Series, _ catalog: Catalog) -> CPListItem {
        let item = CPListItem(text: series.name, detailText: series.lessons == 1 ? "שיעור אחד" : "\(series.lessons) שיעורים")
        item.accessoryType = .disclosureIndicator
        image(catalog.art(of: series), for: item)
        item.handler = { [weak self] _, done in
            Task { @MainActor in
                defer { done() }
                guard let self = self, let lessons = try? await Site.shared.lessons(series.id) else { return }
                self.push(CPListTemplate(title: series.name, sections: [CPListSection(items: self.window(lessons, series).map { lesson in
                    let details = [lesson.date, lesson.minutes.map { "\($0) דק׳" } ?? ""].filter { !$0.isEmpty }.joined(separator: " · ")
                    return self.lessonItem(key: lesson.key, title: "\(lesson.position). \(lesson.title)", detail: details,
                                           series: series, catalog: catalog, url: lesson.url, withImage: false)
                })]))
            }
        }
        return item
    }

    /// a series' lessons that fit in a list: of a long series, those around the first not yet heard
    private func window(_ lessons: [Lesson], _ series: Series) -> ArraySlice<Lesson> {
        guard lessons.count > limit else { return lessons[...] }
        let unheard = lessons.firstIndex { Positions.shared.progress($0.key)?.finished != true } ?? 0
        let start = max(0, min(unheard - 3, lessons.count - limit))
        return lessons[start..<(start + limit)]
    }

    private func lessonItem(key: String, title: String, detail: String, series: Series, catalog: Catalog,
                            url: String? = nil, withImage: Bool = true) -> CPListItem {
        let item = CPListItem(text: title, detailText: detail)
        let progress = Positions.shared.progress(series: series.id, number: Positions.number(of: key) ?? 1, url: url, count: series.lessons)
        if let progress = progress {
            item.playbackProgress = CGFloat(progress.fraction)
            if progress.finished { item.setAccessoryImage(UIImage(systemName: "checkmark")) }
        }
        item.isPlaying = Player.shared.current?.key == key
        if withImage { image(catalog.art(of: series), for: item) }
        item.handler = { [weak self] _, done in
            Player.shared.play(key)
            self?.push(CPNowPlayingTemplate.shared)
            done()
        }
        return item
    }

    private func image(_ path: String?, for item: CPListItem) {
        guard let path = path else { return }
        Task { @MainActor in
            if let image = await Site.shared.cover(path) { item.setImage(image) }
        }
    }

    private func push(_ template: CPTemplate) {
        if interface.topTemplate === template { return }
        interface.pushTemplate(template, animated: true, completion: nil)
    }
}
