// The player, as the Android app's (android/.../PlaybackService.kt): playing a lesson plays its series on from it,
// from where it was left; where each lesson was left is saved as it plays; back 10 seconds and forward 30, the next
// and previous lessons, and the speed, kept for next time. On the lock screen, in Control Center and by headphones'
// buttons too (the now-playing info and the remote commands).
import AVFoundation
import MediaPlayer
import UIKit

extension Notification.Name {
    /// what's playing, or whether it plays, changed
    static let playerChanged = Notification.Name("shiurim.playerChanged")
    /// a lesson's progress changed (saved, heard, unheard): the page shows it
    static let positionsChanged = Notification.Name("shiurim.positionsChanged")
}

/// whether the mini player shows what's loaded: not a lesson only loaded for "continue" on a first start (the newest
/// would be, when nothing was heard yet: a new listener would think they were in the middle of it), until it's played
func miniPlayerShown(loaded: Bool, playing: Bool, heardAny: Bool) -> Bool { loaded && (heardAny || playing) }

final class Player: NSObject {
    static let shared = Player()
    // with the speed each shows
    static let speeds: [Float] = [1.0, 1.2, 1.5, 1.8, 2.0, 0.8]
    static let back: Double = 10
    static let forward: Double = 30
    private static let saveEvery: TimeInterval = 10

    private let av = AVPlayer()
    /// the lesson playing and those after it in its series
    private(set) var queue: [Lesson] = []
    private(set) var index = 0
    private(set) var series: Series?
    private(set) var cover: UIImage?
    /// its rav's face (the mini player's picture), or its cover
    private(set) var face: UIImage?
    /// whether it's to play (it may still be loading, or waiting for the network)
    private(set) var wantsToPlay = false
    private(set) var speed: Float
    /// where to start (ms), once the lesson's audio is ready to seek in; until then, nothing is saved
    private var pendingSeek: Int64?
    private var statusObservation: NSKeyValueObservation?
    private var timeObserver: Any?
    private var saveTimer: Timer?
    private var request = 0  // the latest lesson asked for: an older one, still loading, is dropped
    private var interrupted = false

    var current: Lesson? { queue.indices.contains(index) ? queue[index] : nil }
    var title: String { current.map { "\($0.position). \($0.title)" } ?? "" }
    var about: String { series.map { "\($0.name) · \($0.rav)" } ?? "" }
    var details: String {
        guard let lesson = current else { return "" }
        return [lesson.date, lesson.minutes.map { "\($0) דק׳" } ?? ""].filter { !$0.isEmpty }.joined(separator: " · ")
    }
    /// the full player's line above the title: "lesson N · its date"
    var lessonLine: String {
        guard let lesson = current else { return "" }
        return ["שיעור \(lesson.position)", lesson.date].filter { !$0.isEmpty }.joined(separator: " · ")
    }
    var hasNext: Bool { index + 1 < queue.count }
    var hasPrevious: Bool { (current?.position ?? 1) > 1 }

    /// where it is, in seconds
    var position: Double {
        if let pending = pendingSeek { return Double(pending) / 1000 }
        let seconds = av.currentTime().seconds
        return seconds.isFinite ? max(0, seconds) : 0
    }

    /// the lesson's length in seconds; 0 while it isn't known
    var duration: Double {
        let seconds = av.currentItem?.duration.seconds ?? .nan
        return seconds.isFinite && seconds > 0 ? seconds : 0
    }

    var currentIsHeard: Bool { current.map { Positions.shared.progress($0.key)?.finished == true } ?? false }

    override init() {
        let kept = UserDefaults.standard.float(forKey: "speed")
        speed = Player.speeds.contains(kept) ? kept : 1
        super.init()
        let center = NotificationCenter.default
        center.addObserver(self, selector: #selector(ended(_:)), name: .AVPlayerItemDidPlayToEndTime, object: nil)
        center.addObserver(self, selector: #selector(interruption(_:)), name: AVAudioSession.interruptionNotification, object: nil)
        center.addObserver(self, selector: #selector(routeChanged(_:)), name: AVAudioSession.routeChangeNotification, object: nil)
        center.addObserver(self, selector: #selector(leaving), name: UIApplication.willResignActiveNotification, object: nil)
        timeObserver = av.addPeriodicTimeObserver(forInterval: CMTime(seconds: 1, preferredTimescale: 10), queue: .main) {
            [weak self] _ in self?.updateNowPlaying()
        }
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio)
        remoteCommands()
    }

    /// a lesson ("<series id>/<its number>") played, its series on from it, from where it was left
    func play(_ key: String, autoplay: Bool = true) {
        guard Positions.isLesson(key), let number = Positions.number(of: key) else { return }
        let seriesId = Positions.series(of: key)
        request += 1
        let mine = request
        save()
        Task { @MainActor in
            guard let catalog = try? await Site.shared.catalog(), let series = catalog.series[seriesId],
                  let lessons = try? await Site.shared.lessons(seriesId), !lessons.isEmpty, mine == self.request
            else { return }
            let start = min(max(number, 1), lessons.count) - 1
            let lesson = lessons[start]
            let kept = Positions.shared.progress(series: seriesId, number: lesson.position, url: lesson.url,
                                                 count: lessons.count)
            if self.series?.id != series.id { self.cover = nil; self.face = nil }
            self.series = series
            self.queue = Array(lessons[start...])
            self.index = 0
            self.load(at: kept.map { $0.finished ? 0 : $0.position } ?? 0, play: autoplay)
            let cover = await Site.shared.cover(catalog.art(of: series))
            let face = await Site.shared.cover(catalog.ravFaces[series.rav])
            if self.series?.id == series.id {
                self.cover = cover
                self.face = face ?? cover
                self.changed()
            }
        }
    }

    /// what "continue" would play, loaded (paused) as the app starts: the mini player offers it
    func loadContinue() {
        guard current == nil, let key = Positions.shared.recent().first else { return }
        Task { @MainActor in
            guard let lessons = try? await Site.shared.lessons(Positions.series(of: key)), self.current == nil else { return }
            // the one heard last, if it was left in its middle, else the one after it; found by its audio, if the
            // series was renumbered since
            let kept = Positions.shared.progress(key)
            var at = kept?.url.flatMap { url in lessons.firstIndex { $0.url == url } } ?? ((Positions.number(of: key) ?? 1) - 1)
            if kept?.finished == true { at += 1 }
            guard lessons.indices.contains(at) else { return }
            self.play(lessons[at].key, autoplay: false)
        }
    }

    private func load(at position: Int64, play: Bool) {
        guard let lesson = current, let url = URL(string: lesson.url) else { return }
        let item = AVPlayerItem(url: url)
        item.audioTimePitchAlgorithm = .timeDomain
        pendingSeek = position > 0 ? position : nil
        statusObservation = item.observe(\.status) { [weak self] item, _ in
            DispatchQueue.main.async { self?.ready(item) }
        }
        av.replaceCurrentItem(with: item)
        if play { start() } else { wantsToPlay = false; av.pause() }
        changed()
    }

    /// the audio can be sought in: to where the lesson was left, and on playing if it's to
    private func ready(_ item: AVPlayerItem) {
        guard item === av.currentItem, item.status == .readyToPlay else { return }
        guard let ms = pendingSeek else { return }
        let tolerance = CMTime(seconds: 1, preferredTimescale: 10)
        av.seek(to: CMTime(value: ms, timescale: 1000), toleranceBefore: tolerance, toleranceAfter: tolerance) {
            [weak self] _ in
            DispatchQueue.main.async {
                guard let self = self, item === self.av.currentItem else { return }
                self.pendingSeek = nil
                if self.wantsToPlay { self.av.playImmediately(atRate: self.speed) }
                self.changed()
            }
        }
    }

    private func start() {
        wantsToPlay = true
        try? AVAudioSession.sharedInstance().setActive(true)
        if pendingSeek == nil { av.playImmediately(atRate: speed) }
        saveTimer?.invalidate()
        saveTimer = Timer.scheduledTimer(withTimeInterval: Player.saveEvery, repeats: true) { [weak self] _ in self?.save() }
        changed()
    }

    func resume() {
        guard current != nil else { return }
        if av.currentItem == nil || av.currentItem?.status == .failed {
            load(at: Int64(position * 1000), play: true)
            return
        }
        // at the end of the last lesson: from its start again
        if duration > 0 && position >= duration - 0.5 { av.seek(to: .zero) }
        start()
    }

    func pause() {
        wantsToPlay = false
        av.pause()
        saveTimer?.invalidate()
        saveTimer = nil
        save()
        changed()
    }

    func toggle() { wantsToPlay ? pause() : resume() }

    func skip(_ seconds: Double) { seek(to: position + seconds) }

    func seek(to seconds: Double) {
        guard current != nil else { return }
        var target = max(0, seconds)
        if duration > 0 { target = min(target, duration - 0.5) }
        if pendingSeek != nil {
            pendingSeek = Int64(target * 1000)
        } else {
            av.seek(to: CMTime(seconds: target, preferredTimescale: 1000)) { [weak self] _ in
                DispatchQueue.main.async { self?.save(); self?.updateNowPlaying() }
            }
        }
        changed()
    }

    func nextLesson() {
        guard hasNext else { return }
        save()
        index += 1
        load(at: 0, play: wantsToPlay)
    }

    /// the lesson before, from where it was left (playing, if this one is)
    func previousLesson() {
        guard let lesson = current, lesson.position > 1 else { return }
        play("\(lesson.series)/\(lesson.position - 1)", autoplay: wantsToPlay)
    }

    /// the next speed (of speeds), kept for next time
    func nextSpeed() {
        let at = Player.speeds.firstIndex(of: speed) ?? 0
        setSpeed(Player.speeds[(at + 1) % Player.speeds.count])
    }

    /// a speed (of speeds) chosen, kept for next time
    func setSpeed(_ chosen: Float) {
        guard Player.speeds.contains(chosen) else { return }
        speed = chosen
        UserDefaults.standard.set(speed, forKey: "speed")
        if wantsToPlay && pendingSeek == nil { av.rate = speed }
        changed()
    }

    /// the playing lesson marked heard, or not
    func markCurrent(heard: Bool) {
        guard let lesson = current else { return }
        if heard { Positions.shared.finished(lesson.key, url: lesson.url) } else { Positions.shared.unfinished(lesson.key) }
        NotificationCenter.default.post(name: .positionsChanged, object: nil)
        changed()
    }

    /// where the playing lesson is, saved
    func save() {
        guard let lesson = current, pendingSeek == nil, av.currentItem != nil else { return }
        let ms = Int64(position * 1000)
        guard ms > 0 else { return }
        Positions.shared.save(lesson.key, position: ms, duration: Int64(duration * 1000), url: lesson.url)
        NotificationCenter.default.post(name: .positionsChanged, object: nil)
    }

    @objc private func leaving() { save() }

    /// played to its end: it was heard, and on to the next lesson
    @objc private func ended(_ note: Notification) {
        DispatchQueue.main.async { [self] in
            guard (note.object as? AVPlayerItem) === av.currentItem, let lesson = current else { return }
            Positions.shared.finished(lesson.key, url: lesson.url)
            NotificationCenter.default.post(name: .positionsChanged, object: nil)
            if hasNext {
                index += 1
                load(at: 0, play: true)
            } else {
                wantsToPlay = false
                saveTimer?.invalidate()
                changed()
            }
        }
    }

    /// a call or another app's audio: paused, and on again after it if the system says to
    @objc private func interruption(_ note: Notification) {
        guard let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
              let type = AVAudioSession.InterruptionType(rawValue: raw) else { return }
        DispatchQueue.main.async { [self] in
            if type == .began {
                if wantsToPlay { interrupted = true; pause() }
            } else {
                let options = (note.userInfo?[AVAudioSessionInterruptionOptionKey] as? UInt).map {
                    AVAudioSession.InterruptionOptions(rawValue: $0)
                }
                if interrupted && options?.contains(.shouldResume) == true { resume() }
                interrupted = false
            }
        }
    }

    /// headphones unplugged (or a car's audio gone): paused, as the system's players do
    @objc private func routeChanged(_ note: Notification) {
        guard let raw = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt,
              AVAudioSession.RouteChangeReason(rawValue: raw) == .oldDeviceUnavailable else { return }
        DispatchQueue.main.async { if self.wantsToPlay { self.pause() } }
    }

    private func remoteCommands() {
        let commands = MPRemoteCommandCenter.shared()
        commands.playCommand.addTarget { [weak self] _ in self?.resume(); return .success }
        commands.pauseCommand.addTarget { [weak self] _ in self?.pause(); return .success }
        commands.togglePlayPauseCommand.addTarget { [weak self] _ in self?.toggle(); return .success }
        // back a little, to hear again what was missed (rather than to the lesson's start), and forward
        commands.skipBackwardCommand.preferredIntervals = [NSNumber(value: Player.back)]
        commands.skipBackwardCommand.addTarget { [weak self] _ in self?.skip(-Player.back); return .success }
        commands.skipForwardCommand.preferredIntervals = [NSNumber(value: Player.forward)]
        commands.skipForwardCommand.addTarget { [weak self] _ in self?.skip(Player.forward); return .success }
        commands.changePlaybackPositionCommand.addTarget { [weak self] event in
            guard let event = event as? MPChangePlaybackPositionCommandEvent else { return .commandFailed }
            self?.seek(to: event.positionTime)
            return .success
        }
        commands.nextTrackCommand.isEnabled = false
        commands.previousTrackCommand.isEnabled = false
    }

    private func changed() {
        updateNowPlaying()
        NotificationCenter.default.post(name: .playerChanged, object: nil)
    }

    private func updateNowPlaying() {
        guard current != nil else {
            MPNowPlayingInfoCenter.default().nowPlayingInfo = nil
            return
        }
        var info: [String: Any] = [
            MPMediaItemPropertyTitle: title,
            MPMediaItemPropertyArtist: about,
            MPMediaItemPropertyAlbumTitle: series?.name ?? "",
            MPNowPlayingInfoPropertyElapsedPlaybackTime: position,
            MPNowPlayingInfoPropertyPlaybackRate: wantsToPlay ? Double(speed) : 0.0,
            MPNowPlayingInfoPropertyDefaultPlaybackRate: Double(speed),
            MPNowPlayingInfoPropertyMediaType: MPNowPlayingInfoMediaType.audio.rawValue,
        ]
        if duration > 0 { info[MPMediaItemPropertyPlaybackDuration] = duration }
        if let cover = cover {
            info[MPMediaItemPropertyArtwork] = MPMediaItemArtwork(boundsSize: cover.size) { _ in cover }
        }
        MPNowPlayingInfoCenter.default().nowPlayingInfo = info
    }
}
