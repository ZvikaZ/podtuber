// The app's own screens, as the Android app's (android/.../MainActivity.kt's mini player, NowPlayingActivity.kt):
// the mini player under the site, always in view while something is loaded, and the full player it opens. In the
// site's colours (android/.../values/colors.xml, values-night) and fonts (ios/fonts, from tools/make_fonts.py).
import UIKit

enum Theme {
    private static func color(_ light: UInt32, _ dark: UInt32) -> UIColor {
        UIColor { $0.userInterfaceStyle == .dark ? rgb(dark) : rgb(light) }
    }

    private static func rgb(_ value: UInt32) -> UIColor {
        UIColor(red: CGFloat((value >> 16) & 0xFF) / 255, green: CGFloat((value >> 8) & 0xFF) / 255,
                blue: CGFloat(value & 0xFF) / 255, alpha: 1)
    }

    static let accent = color(0x0F5450, 0x8CCBC2)
    static let onAccent = color(0xFFFFFF, 0x0C2422)
    static let background = color(0xEEF1F0, 0x14201F)
    static let surface = color(0xFFFFFF, 0x1C2B29)
    static let raised = color(0xE1E7E5, 0x273836)
    static let text = color(0x16211F, 0xE9EFED)
    static let muted = color(0x51605C, 0xA6B5B1)
    static let control = color(0x6F7E7A, 0x718581)

    /// Heebo of a weight (400, 500, 600), or Frank Ruhl Libre (600) for titles; scaled with the phone's text size
    static func font(_ name: String, _ size: CGFloat, style: UIFont.TextStyle = .body) -> UIFont {
        let font = UIFont(name: name, size: size) ?? .systemFont(ofSize: size)
        return UIFontMetrics(forTextStyle: style).scaledFont(for: font)
    }

    static func body(_ size: CGFloat, _ weight: Int = 400) -> UIFont { font("Heebo-\(weight)", size) }
    static func title(_ size: CGFloat) -> UIFont { font("FrankRuhlLibre-600", size, style: .title1) }

    static func label(_ font: UIFont, _ color: UIColor, lines: Int = 1) -> UILabel {
        let label = UILabel()
        label.font = font
        label.textColor = color
        label.numberOfLines = lines
        label.textAlignment = .natural
        label.adjustsFontForContentSizeCategory = true
        return label
    }

    /// an SF Symbol, flipped for a right-to-left player when it points (play: to the left, the way Hebrew goes)
    static func symbol(_ name: String, _ size: CGFloat, weight: UIImage.SymbolWeight = .regular, flipped: Bool = false) -> UIImage? {
        let image = UIImage(systemName: name, withConfiguration: UIImage.SymbolConfiguration(pointSize: size, weight: weight))
        return flipped ? image?.withHorizontallyFlippedOrientation() : image
    }
}

/// the full player's cover, in points, on a screen of width by height (the system's bars included): what's left above
/// the rest of the player, which takes about 540 points, so that a small phone needn't scroll to the buttons under it
/// (as android/.../Ui.kt's artworkSide)
func artworkSide(width: CGFloat, height: CGFloat) -> CGFloat {
    max(160, min(width - 96, height - 540, 420))
}

func clock(_ seconds: Double) -> String {
    let total = Int(max(0, seconds.isFinite ? seconds : 0))
    let (h, m, s) = (total / 3600, total / 60 % 60, total % 60)
    return h > 0 ? String(format: "%d:%02d:%02d", h, m, s) : String(format: "%d:%02d", m, s)
}

/// a cover: a volume, of nearly square corners
func coverView() -> UIImageView {
    let view = UIImageView()
    view.contentMode = .scaleAspectFill
    view.backgroundColor = Theme.raised
    view.layer.cornerRadius = 4
    view.clipsToBounds = true
    view.isAccessibilityElement = false
    return view
}

/// what's playing, always in view: its cover and name, which open the full player, and play or pause
final class MiniPlayerView: UIView {
    var open: (() -> Void)?
    private let progress = UIProgressView(progressViewStyle: .bar)
    private let cover = coverView()
    private let titleLabel = Theme.label(Theme.body(16, 600), Theme.text)
    private let subtitleLabel = Theme.label(Theme.body(14), Theme.muted)
    private let play = UIButton(type: .system)
    private let openArea = UIControl()

    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = Theme.surface
        semanticContentAttribute = .forceRightToLeft
        progress.progressTintColor = Theme.accent
        progress.trackTintColor = Theme.raised
        progress.semanticContentAttribute = .forceRightToLeft
        progress.isAccessibilityElement = false
        let words = UIStackView(arrangedSubviews: [titleLabel, subtitleLabel])
        words.axis = .vertical
        words.isUserInteractionEnabled = false
        let row = UIStackView(arrangedSubviews: [cover, words])
        row.spacing = 12
        row.alignment = .center
        row.semanticContentAttribute = .forceRightToLeft
        row.isUserInteractionEnabled = false
        openArea.addSubview(row)
        openArea.addTarget(self, action: #selector(tapped), for: .touchUpInside)
        openArea.isAccessibilityElement = true
        openArea.accessibilityTraits = .button
        openArea.accessibilityHint = "פתיחת הנגן"
        play.tintColor = Theme.onAccent
        play.backgroundColor = Theme.accent
        play.layer.cornerRadius = 24
        play.addTarget(self, action: #selector(playTapped), for: .touchUpInside)
        for view in [progress, openArea, play, row, cover] as [UIView] { view.translatesAutoresizingMaskIntoConstraints = false }
        addSubview(progress)
        addSubview(openArea)
        addSubview(play)
        NSLayoutConstraint.activate([
            progress.topAnchor.constraint(equalTo: topAnchor),
            progress.leadingAnchor.constraint(equalTo: leadingAnchor),
            progress.trailingAnchor.constraint(equalTo: trailingAnchor),
            progress.heightAnchor.constraint(equalToConstant: 3),
            openArea.topAnchor.constraint(equalTo: progress.bottomAnchor),
            openArea.bottomAnchor.constraint(equalTo: bottomAnchor),
            openArea.leadingAnchor.constraint(equalTo: leadingAnchor),
            openArea.trailingAnchor.constraint(equalTo: play.leadingAnchor, constant: -8),
            row.topAnchor.constraint(equalTo: openArea.topAnchor, constant: 10),
            row.bottomAnchor.constraint(equalTo: openArea.bottomAnchor, constant: -10),
            row.leadingAnchor.constraint(equalTo: openArea.leadingAnchor, constant: 16),
            row.trailingAnchor.constraint(equalTo: openArea.trailingAnchor, constant: -4),
            cover.widthAnchor.constraint(equalToConstant: 48),
            cover.heightAnchor.constraint(equalToConstant: 48),
            play.widthAnchor.constraint(equalToConstant: 48),
            play.heightAnchor.constraint(equalToConstant: 48),
            play.centerYAnchor.constraint(equalTo: openArea.centerYAnchor),
            play.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -16),
        ])
    }

    required init?(coder: NSCoder) { fatalError("not from a storyboard") }

    @objc private func tapped() { open?() }
    @objc private func playTapped() { Player.shared.toggle() }

    func update() {
        let player = Player.shared
        set(titleLabel, player.title)
        set(subtitleLabel, player.about)
        if cover.image !== player.cover { cover.image = player.cover }
        let playing = player.wantsToPlay
        play.setImage(Theme.symbol(playing ? "pause.fill" : "play.fill", 18, weight: .bold, flipped: !playing), for: .normal)
        play.accessibilityLabel = playing ? "השהיה" : "ניגון"
        openArea.accessibilityLabel = "\(player.title), \(player.about)"
        progress.progress = player.duration > 0 ? Float(player.position / player.duration) : 0
    }

    /// (only when it's changed: it's asked twice a second, and a screen reader would say it again)
    private func set(_ label: UILabel, _ text: String) {
        if label.text != text { label.text = text }
    }
}

/// the full player: the cover, the lesson, where it is, and its controls; with what can be done with it
final class NowPlayingViewController: UIViewController {
    var share: ((String, String) -> Void)?
    var closed: (() -> Void)?
    private let player = Player.shared
    private let scroll = UIScrollView()
    private let cover = coverView()
    private let titleLabel = Theme.label(Theme.title(26), Theme.text, lines: 0)
    private let aboutLabel = Theme.label(Theme.body(18), Theme.text, lines: 0)
    private let detailsLabel = Theme.label(Theme.body(15), Theme.muted, lines: 0)
    private let slider = UISlider()
    private let elapsed = Theme.label(Theme.body(15), Theme.muted)
    private let remaining = Theme.label(Theme.body(15), Theme.muted)
    private let speed = UIButton(type: .system)
    private let previousButton = UIButton(type: .system)
    private let back = UIButton(type: .system)
    private let play = UIButton(type: .system)
    private let forward = UIButton(type: .system)
    private let nextButton = UIButton(type: .system)
    private var heard: UIButton!
    private var dragging = false
    private var timer: Timer?
    private var coverSide: NSLayoutConstraint!

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Theme.background
        view.semanticContentAttribute = .forceRightToLeft

        let close = UIButton(type: .system)
        close.setImage(Theme.symbol("chevron.down", 20, weight: .semibold), for: .normal)
        close.tintColor = Theme.text
        close.accessibilityLabel = "סגירת הנגן"
        close.addTarget(self, action: #selector(closeTapped), for: .touchUpInside)

        slider.minimumTrackTintColor = Theme.accent
        slider.maximumTrackTintColor = Theme.raised
        slider.thumbTintColor = Theme.accent
        slider.semanticContentAttribute = .forceRightToLeft
        slider.accessibilityLabel = "מיקום בשיעור"
        slider.addTarget(self, action: #selector(sliding), for: .valueChanged)
        slider.addTarget(self, action: #selector(slid), for: [.touchUpInside, .touchUpOutside, .touchCancel])
        slider.addTarget(self, action: #selector(slideStarted), for: .touchDown)

        speed.titleLabel?.font = Theme.body(17, 600)
        speed.setTitleColor(Theme.text, for: .normal)
        speed.addTarget(self, action: #selector(speedTapped), for: .touchUpInside)
        elapsed.textAlignment = .right
        remaining.textAlignment = .left
        let times = UIStackView(arrangedSubviews: [elapsed, speed, remaining])
        times.distribution = .equalCentering
        times.alignment = .center
        times.semanticContentAttribute = .forceRightToLeft

        // previous lesson, back 10, play, forward 30, next lesson: from the right, the way Hebrew goes
        control(previousButton, "forward.end.fill", 22, "השיעור הקודם", #selector(previousTapped))
        control(back, "gobackward.10", 28, "10 שניות אחורה", #selector(backTapped))
        control(forward, "goforward.30", 28, "30 שניות קדימה", #selector(forwardTapped))
        control(nextButton, "backward.end.fill", 22, "השיעור הבא", #selector(nextTapped))
        play.tintColor = Theme.onAccent
        play.backgroundColor = Theme.accent
        play.layer.cornerRadius = 38
        play.addTarget(self, action: #selector(playTapped), for: .touchUpInside)
        let controls = UIStackView(arrangedSubviews: [previousButton, back, play, forward, nextButton])
        controls.distribution = .equalSpacing
        controls.alignment = .center
        controls.semanticContentAttribute = .forceRightToLeft

        heard = action("checkmark", "סימון כנשמע", #selector(heardTapped))
        let actions = UIStackView(arrangedSubviews: [
            heard, action("square.and.arrow.up", "שיתוף", #selector(shareTapped)),
            action("plus", "הוספה לפודקאסטים", #selector(subscribeTapped)),
        ])
        actions.distribution = .fillEqually
        actions.spacing = 8
        actions.semanticContentAttribute = .forceRightToLeft

        let panel = UIStackView(arrangedSubviews: [titleLabel, aboutLabel, detailsLabel, slider, times, controls, actions])
        panel.axis = .vertical
        panel.spacing = 8
        panel.setCustomSpacing(4, after: titleLabel)
        panel.setCustomSpacing(24, after: detailsLabel)
        panel.setCustomSpacing(18, after: times)
        panel.setCustomSpacing(22, after: controls)
        let content = UIStackView(arrangedSubviews: [cover, panel])
        content.axis = .vertical
        content.alignment = .center
        content.spacing = 26

        for v in [close, scroll, content, cover, panel, play] as [UIView] { v.translatesAutoresizingMaskIntoConstraints = false }
        view.addSubview(close)
        view.addSubview(scroll)
        scroll.addSubview(content)
        coverSide = cover.widthAnchor.constraint(equalToConstant: 300)
        let guide = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            close.topAnchor.constraint(equalTo: guide.topAnchor, constant: 4),
            close.trailingAnchor.constraint(equalTo: guide.trailingAnchor, constant: -12),
            close.widthAnchor.constraint(equalToConstant: 48),
            close.heightAnchor.constraint(equalToConstant: 48),
            scroll.topAnchor.constraint(equalTo: close.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: guide.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: guide.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: guide.bottomAnchor),
            content.topAnchor.constraint(equalTo: scroll.contentLayoutGuide.topAnchor, constant: 4),
            content.bottomAnchor.constraint(equalTo: scroll.contentLayoutGuide.bottomAnchor, constant: -20),
            content.leadingAnchor.constraint(equalTo: scroll.frameLayoutGuide.leadingAnchor, constant: 24),
            content.trailingAnchor.constraint(equalTo: scroll.frameLayoutGuide.trailingAnchor, constant: -24),
            coverSide,
            cover.heightAnchor.constraint(equalTo: cover.widthAnchor),
            panel.widthAnchor.constraint(equalTo: content.widthAnchor),
            play.widthAnchor.constraint(equalToConstant: 76),
            play.heightAnchor.constraint(equalToConstant: 76),
        ])
        NotificationCenter.default.addObserver(self, selector: #selector(update), name: .playerChanged, object: nil)
        update()
    }

    override func viewWillLayoutSubviews() {
        super.viewWillLayoutSubviews()
        let screen = view.window?.windowScene?.screen.bounds.size ?? view.bounds.size
        coverSide.constant = artworkSide(width: screen.width, height: screen.height)
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in self?.update() }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        timer?.invalidate()
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        if isBeingDismissed { closed?() }
    }

    private func control(_ button: UIButton, _ symbol: String, _ size: CGFloat, _ label: String, _ selector: Selector) {
        button.setImage(Theme.symbol(symbol, size), for: .normal)
        button.tintColor = Theme.text
        button.accessibilityLabel = label
        button.addTarget(self, action: selector, for: .touchUpInside)
        button.translatesAutoresizingMaskIntoConstraints = false
        button.widthAnchor.constraint(equalToConstant: 56).isActive = true
        button.heightAnchor.constraint(equalToConstant: 60).isActive = true
    }

    private func action(_ symbol: String, _ title: String, _ selector: Selector) -> UIButton {
        let button = UIButton(type: .system)
        var configuration = UIButton.Configuration.filled()
        configuration.baseBackgroundColor = Theme.raised
        configuration.baseForegroundColor = Theme.text
        configuration.image = Theme.symbol(symbol, 20)
        configuration.imagePlacement = .top
        configuration.imagePadding = 6
        configuration.contentInsets = NSDirectionalEdgeInsets(top: 14, leading: 6, bottom: 14, trailing: 6)
        configuration.attributedTitle = AttributedString(title, attributes: AttributeContainer([.font: Theme.body(15, 500)]))
        configuration.titleAlignment = .center
        button.configuration = configuration
        button.addTarget(self, action: selector, for: .touchUpInside)
        return button
    }

    @objc private func update() {
        if titleLabel.text != player.title { titleLabel.text = player.title }
        if aboutLabel.text != player.about { aboutLabel.text = player.about }
        if detailsLabel.text != player.details { detailsLabel.text = player.details }
        if cover.image !== player.cover { cover.image = player.cover }
        let duration = player.duration
        if !dragging {
            slider.maximumValue = Float(max(duration, 1))
            slider.value = Float(min(player.position, max(duration, 1)))
        }
        let at = dragging ? Double(slider.value) : player.position
        elapsed.text = clock(at)
        remaining.text = duration > 0 ? clock(duration) : ""
        let shownSpeed = player.speed == player.speed.rounded() ? String(format: "%.0f", player.speed) : String(format: "%.1f", player.speed)
        speed.setTitle("\(shownSpeed)×", for: .normal)
        speed.accessibilityLabel = "מהירות \(shownSpeed)"
        let playing = player.wantsToPlay
        play.setImage(Theme.symbol(playing ? "pause.fill" : "play.fill", 30, weight: .bold, flipped: !playing), for: .normal)
        play.accessibilityLabel = playing ? "השהיה" : "ניגון"
        previousButton.isEnabled = player.hasPrevious
        nextButton.isEnabled = player.hasNext
        previousButton.tintColor = player.hasPrevious ? Theme.text : Theme.control.withAlphaComponent(0.5)
        nextButton.tintColor = player.hasNext ? Theme.text : Theme.control.withAlphaComponent(0.5)
        let isHeard = player.currentIsHeard
        var configuration = heard.configuration
        configuration?.image = Theme.symbol(isHeard ? "arrow.uturn.backward" : "checkmark", 20)
        configuration?.attributedTitle = AttributedString(isHeard ? "סימון כלא נשמע" : "סימון כנשמע",
                                                          attributes: AttributeContainer([.font: Theme.body(15, 500)]))
        heard.configuration = configuration
    }

    @objc private func closeTapped() { dismiss(animated: true) }
    @objc private func playTapped() { player.toggle() }
    @objc private func backTapped() { player.skip(-Player.back) }
    @objc private func forwardTapped() { player.skip(Player.forward) }
    @objc private func previousTapped() { player.previousLesson() }
    @objc private func nextTapped() { player.nextLesson() }
    @objc private func speedTapped() { player.nextSpeed() }
    @objc private func heardTapped() { player.markCurrent(heard: !player.currentIsHeard) }
    @objc private func slideStarted() { dragging = true }
    @objc private func sliding() { elapsed.text = clock(Double(slider.value)) }

    @objc private func slid() {
        dragging = false
        player.seek(to: Double(slider.value))
    }

    @objc private func shareTapped() {
        guard let lesson = player.current else { return }
        share?(player.title, siteURL.absoluteString + "#" + lesson.key)
    }

    /// the series to a podcast app: Apple's Podcasts by podcast://, as the site's "add to app" does on an iPhone
    @objc private func subscribeTapped() {
        guard let feed = player.series?.feed, let range = feed.range(of: "://"),
              let link = URL(string: "podcast://" + feed[range.upperBound...]) else { return }
        UIApplication.shared.open(link)
    }
}
