// The app's own screens, as the Android app's (android/.../MainActivity.kt's mini player, NowPlayingActivity.kt):
// the mini player under the site, always in view while something is loaded, and the full player it opens. In the
// site's colours (android/.../values/colors.xml, values-night) and font (ios/fonts, from tools/make_fonts.py).
import UIKit

enum Theme {
    private static func color(_ light: UInt32, _ dark: UInt32) -> UIColor {
        UIColor { $0.userInterfaceStyle == .dark ? rgb(dark) : rgb(light) }
    }

    private static func rgb(_ value: UInt32) -> UIColor {
        UIColor(red: CGFloat((value >> 16) & 0xFF) / 255, green: CGFloat((value >> 8) & 0xFF) / 255,
                blue: CGFloat(value & 0xFF) / 255, alpha: 1)
    }

    static let background = color(0xEEF1F5, 0x18202A)
    static let surface = color(0xFFFFFF, 0x212B37)
    static let raised = color(0xDFE5EC, 0x2F3B4A)
    static let text = color(0x18222E, 0xEDF1F5)
    static let muted = color(0x51606F, 0xADB9C6)
    static let line = color(0xD0D8E0, 0x364453)
    static let control = color(0x6C7A89, 0x7B8A9B)
    static let accent = color(0x2F4A66, 0xD3DFEB)
    static let onAccent = color(0xFFFFFF, 0x18202A)
    static let progress = color(0x3F73A6, 0x8BB6DE)

    /// IBM Plex Sans Hebrew (as ShiurimSans) of a weight (400, 500, 600, 700); scaled with the phone's text size
    static func font(_ size: CGFloat, _ weight: Int = 400, style: UIFont.TextStyle = .body) -> UIFont {
        let font = UIFont(name: "ShiurimSans-\(weight)", size: size) ?? .systemFont(ofSize: size)
        return UIFontMetrics(forTextStyle: style).scaledFont(for: font)
    }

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

/// a picture of the lesson: its cover, or its rav's face
func pictureView(corner: CGFloat) -> UIImageView {
    let view = UIImageView()
    view.contentMode = .scaleAspectFill
    view.backgroundColor = Theme.raised
    view.layer.cornerRadius = corner
    view.clipsToBounds = true
    view.isAccessibilityElement = false
    return view
}

/// what's playing, always in view: its rav's face and its name, which open the full player, and play or pause
final class MiniPlayerView: UIView {
    var open: (() -> Void)?
    private let progress = UIProgressView(progressViewStyle: .bar)
    private let face = pictureView(corner: 4)
    private let titleLabel = Theme.label(Theme.font(16, 600), Theme.text)
    private let subtitleLabel = Theme.label(Theme.font(14), Theme.muted)
    private let play = UIButton(type: .system)
    private let openArea = UIControl()

    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = Theme.surface
        semanticContentAttribute = .forceRightToLeft
        let border = UIView()
        border.backgroundColor = Theme.line
        progress.progressTintColor = Theme.progress
        progress.trackTintColor = .clear
        progress.semanticContentAttribute = .forceRightToLeft
        progress.isAccessibilityElement = false
        let words = UIStackView(arrangedSubviews: [titleLabel, subtitleLabel])
        words.axis = .vertical
        words.isUserInteractionEnabled = false
        let row = UIStackView(arrangedSubviews: [face, words])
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
        for view in [border, progress, openArea, play, row, face] as [UIView] { view.translatesAutoresizingMaskIntoConstraints = false }
        addSubview(border)
        addSubview(progress)
        addSubview(openArea)
        addSubview(play)
        NSLayoutConstraint.activate([
            border.topAnchor.constraint(equalTo: topAnchor),
            border.leadingAnchor.constraint(equalTo: leadingAnchor),
            border.trailingAnchor.constraint(equalTo: trailingAnchor),
            border.heightAnchor.constraint(equalToConstant: 1),
            progress.topAnchor.constraint(equalTo: topAnchor),
            progress.leadingAnchor.constraint(equalTo: leadingAnchor),
            progress.trailingAnchor.constraint(equalTo: trailingAnchor),
            progress.heightAnchor.constraint(equalToConstant: 2),
            openArea.topAnchor.constraint(equalTo: progress.bottomAnchor),
            openArea.bottomAnchor.constraint(equalTo: bottomAnchor),
            openArea.leadingAnchor.constraint(equalTo: leadingAnchor),
            openArea.trailingAnchor.constraint(equalTo: play.leadingAnchor, constant: -8),
            row.topAnchor.constraint(equalTo: openArea.topAnchor, constant: 10),
            row.bottomAnchor.constraint(equalTo: openArea.bottomAnchor, constant: -10),
            row.leadingAnchor.constraint(equalTo: openArea.leadingAnchor, constant: 16),
            row.trailingAnchor.constraint(equalTo: openArea.trailingAnchor, constant: -4),
            face.widthAnchor.constraint(equalToConstant: 48),
            face.heightAnchor.constraint(equalToConstant: 48),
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
        set(titleLabel, player.current?.title ?? "")
        set(subtitleLabel, player.about)
        if face.image !== player.face { face.image = player.face }
        let playing = player.wantsToPlay
        play.setImage(Theme.symbol(playing ? "pause.fill" : "play.fill", 18, weight: .bold), for: .normal)
        play.transform = playing ? .identity : CGAffineTransform(scaleX: -1, y: 1)  // (play points left, the way Hebrew goes; the circle is the same)
        play.accessibilityLabel = playing ? "השהיה" : "ניגון"
        openArea.accessibilityLabel = "\(player.title), \(player.about)"
        progress.progress = player.duration > 0 ? Float(player.position / player.duration) : 0
    }

    /// (only when it's changed: it's asked twice a second, and a screen reader would say it again)
    private func set(_ label: UILabel, _ text: String) {
        if label.text != text { label.text = text }
    }
}

/// the full player: the cover (which names the series and rav), the lesson, where it is, its controls, and what can be
/// done with it; adding its series to a podcast app in its menu
final class NowPlayingViewController: UIViewController {
    var share: ((String, String) -> Void)?
    var closed: (() -> Void)?
    private let player = Player.shared
    private let scroll = UIScrollView()
    private let cover = pictureView(corner: 6)
    private let lessonLabel = Theme.label(Theme.font(15), Theme.muted, lines: 0)
    private let titleLabel = Theme.label(Theme.font(23, 700, style: .title2), Theme.text, lines: 0)
    private let slider = UISlider()
    private let elapsed = Theme.label(Theme.font(15), Theme.muted)
    private let remaining = Theme.label(Theme.font(15), Theme.muted)
    private let previousButton = UIButton(type: .system)
    private let back = UIButton(type: .system)
    private let play = UIButton(type: .system)
    private let forward = UIButton(type: .system)
    private let nextButton = UIButton(type: .system)
    private let speed = UIButton(type: .system)
    private var shownSpeed: Float = 0
    private var heard: UIButton!
    private var dragging = false
    private var timer: Timer?
    private var coverSide: NSLayoutConstraint!

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Theme.background
        view.semanticContentAttribute = .forceRightToLeft

        // close at the right, the menu at the left
        let close = UIButton(type: .system)
        close.setImage(Theme.symbol("chevron.down", 20, weight: .semibold), for: .normal)
        close.tintColor = Theme.text
        close.accessibilityLabel = "סגירת הנגן"
        close.addTarget(self, action: #selector(closeTapped), for: .touchUpInside)
        let more = UIButton(type: .system)
        more.setImage(Theme.symbol("ellipsis", 20, weight: .semibold), for: .normal)
        more.transform = CGAffineTransform(rotationAngle: .pi / 2)  // (upright, as Android's ⋮)
        more.tintColor = Theme.text
        more.accessibilityLabel = "אפשרויות נוספות"
        more.menu = UIMenu(children: [UIAction(title: "הוספה לאפליקציית פודקאסטים", image: UIImage(systemName: "plus")) {
            [weak self] _ in self?.subscribe()
        }])
        more.showsMenuAsPrimaryAction = true

        slider.minimumTrackTintColor = Theme.progress
        slider.maximumTrackTintColor = Theme.line
        slider.thumbTintColor = Theme.progress
        slider.semanticContentAttribute = .forceRightToLeft
        slider.accessibilityLabel = "מיקום בשיעור"
        slider.addTarget(self, action: #selector(sliding), for: .valueChanged)
        slider.addTarget(self, action: #selector(slid), for: [.touchUpInside, .touchUpOutside, .touchCancel])
        slider.addTarget(self, action: #selector(slideStarted), for: .touchDown)
        elapsed.textAlignment = .right
        remaining.textAlignment = .left
        let times = UIStackView(arrangedSubviews: [elapsed, remaining])
        times.distribution = .equalSpacing
        times.semanticContentAttribute = .forceRightToLeft

        // previous lesson, back 10, play, forward 30, next lesson: from the right, the way Hebrew goes
        control(previousButton, "forward.end", 22, "השיעור הקודם", #selector(previousTapped))
        control(back, "gobackward.10", 28, "10 שניות אחורה", #selector(backTapped))
        control(forward, "goforward.30", 28, "30 שניות קדימה", #selector(forwardTapped))
        control(nextButton, "backward.end", 22, "השיעור הבא", #selector(nextTapped))
        play.tintColor = Theme.onAccent
        play.backgroundColor = Theme.accent
        play.layer.cornerRadius = 38
        play.addTarget(self, action: #selector(playTapped), for: .touchUpInside)
        let controls = UIStackView(arrangedSubviews: [previousButton, back, play, forward, nextButton])
        controls.distribution = .equalSpacing
        controls.alignment = .center
        controls.semanticContentAttribute = .forceRightToLeft

        // the speed, which opens a list of them; heard; share
        var speedLook = UIButton.Configuration.filled()
        speedLook.baseBackgroundColor = Theme.raised
        speedLook.baseForegroundColor = Theme.text
        speedLook.cornerStyle = .medium
        speedLook.contentInsets = NSDirectionalEdgeInsets(top: 12, leading: 14, bottom: 12, trailing: 14)
        speed.configuration = speedLook
        speed.showsMenuAsPrimaryAction = true
        heard = action("checkmark", "סימון כנשמע", #selector(heardTapped))
        let actions = UIStackView(arrangedSubviews: [speed, heard, action("square.and.arrow.up", "שיתוף", #selector(shareTapped))])
        actions.distribution = .equalSpacing
        actions.alignment = .center
        actions.semanticContentAttribute = .forceRightToLeft

        let panel = UIStackView(arrangedSubviews: [lessonLabel, titleLabel, slider, times, controls, actions])
        panel.axis = .vertical
        panel.spacing = 6
        panel.setCustomSpacing(4, after: lessonLabel)
        panel.setCustomSpacing(22, after: titleLabel)
        panel.setCustomSpacing(18, after: times)
        panel.setCustomSpacing(26, after: controls)
        let content = UIStackView(arrangedSubviews: [cover, panel])
        content.axis = .vertical
        content.alignment = .center
        content.spacing = 28

        for v in [close, more, scroll, content, cover, panel, play] as [UIView] { v.translatesAutoresizingMaskIntoConstraints = false }
        view.addSubview(close)
        view.addSubview(more)
        view.addSubview(scroll)
        scroll.addSubview(content)
        coverSide = cover.widthAnchor.constraint(equalToConstant: 300)
        let guide = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            close.topAnchor.constraint(equalTo: guide.topAnchor, constant: 4),
            close.leadingAnchor.constraint(equalTo: guide.leadingAnchor, constant: 12),
            close.widthAnchor.constraint(equalToConstant: 48),
            close.heightAnchor.constraint(equalToConstant: 48),
            more.centerYAnchor.constraint(equalTo: close.centerYAnchor),
            more.trailingAnchor.constraint(equalTo: guide.trailingAnchor, constant: -12),
            more.widthAnchor.constraint(equalToConstant: 48),
            more.heightAnchor.constraint(equalToConstant: 48),
            scroll.topAnchor.constraint(equalTo: close.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: guide.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: guide.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: guide.bottomAnchor),
            content.topAnchor.constraint(equalTo: scroll.contentLayoutGuide.topAnchor, constant: 12),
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

    /// a light action: its icon over its name
    private func action(_ symbol: String, _ title: String, _ selector: Selector) -> UIButton {
        let button = UIButton(type: .system)
        var look = UIButton.Configuration.plain()
        look.baseForegroundColor = Theme.text
        look.image = Theme.symbol(symbol, 18)
        look.imagePlacement = .top
        look.imagePadding = 4
        look.attributedTitle = AttributedString(title, attributes: AttributeContainer([.font: Theme.font(14, 500)]))
        look.titleAlignment = .center
        button.configuration = look
        button.addTarget(self, action: selector, for: .touchUpInside)
        return button
    }

    private static func shown(_ speed: Float) -> String {
        speed == speed.rounded() ? String(format: "%.0f", speed) : String(format: "%.1f", speed)
    }

    @objc private func update() {
        if lessonLabel.text != player.lessonLine { lessonLabel.text = player.lessonLine }
        let title = player.current?.title ?? ""
        if titleLabel.text != title { titleLabel.text = title }
        if cover.image !== player.cover { cover.image = player.cover }
        let duration = player.duration
        if !dragging {
            slider.maximumValue = Float(max(duration, 1))
            slider.value = Float(min(player.position, max(duration, 1)))
        }
        elapsed.text = clock(dragging ? Double(slider.value) : player.position)
        remaining.text = duration > 0 ? clock(duration) : ""
        let playing = player.wantsToPlay
        play.setImage(Theme.symbol(playing ? "pause.fill" : "play.fill", 30, weight: .bold), for: .normal)
        play.transform = playing ? .identity : CGAffineTransform(scaleX: -1, y: 1)  // (play points left, the way Hebrew goes; the circle is the same)
        play.accessibilityLabel = playing ? "השהיה" : "ניגון"
        for (button, enabled) in [(previousButton, player.hasPrevious), (nextButton, player.hasNext)] {
            button.isEnabled = enabled
            button.tintColor = enabled ? Theme.text : Theme.control.withAlphaComponent(0.5)
        }
        if shownSpeed != player.speed {
            shownSpeed = player.speed
            let text = "\(NowPlayingViewController.shown(player.speed))× מהירות"
            speed.configuration?.attributedTitle = AttributedString(text, attributes: AttributeContainer([.font: Theme.font(15, 600)]))
            speed.menu = UIMenu(title: "מהירות", children: Player.speeds.sorted().map { value in
                UIAction(title: "\(NowPlayingViewController.shown(value))×", state: value == player.speed ? .on : .off) {
                    [weak self] _ in self?.player.setSpeed(value)
                }
            })
        }
        let isHeard = player.currentIsHeard
        var look = heard.configuration
        look?.image = Theme.symbol(isHeard ? "arrow.uturn.backward" : "checkmark", 18)
        look?.attributedTitle = AttributedString(isHeard ? "סימון כלא נשמע" : "סימון כנשמע",
                                                 attributes: AttributeContainer([.font: Theme.font(14, 500)]))
        heard.configuration = look
    }

    @objc private func closeTapped() { dismiss(animated: true) }
    @objc private func playTapped() { player.toggle() }
    @objc private func backTapped() { player.skip(-Player.back) }
    @objc private func forwardTapped() { player.skip(Player.forward) }
    @objc private func previousTapped() { player.previousLesson() }
    @objc private func nextTapped() { player.nextLesson() }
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
    private func subscribe() {
        guard let feed = player.series?.feed, let range = feed.range(of: "://"),
              let link = URL(string: "podcast://" + feed[range.upperBound...]) else { return }
        UIApplication.shared.open(link)
    }
}
