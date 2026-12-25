// The app's window (ios/configure.mjs puts this file in place of the SceneDelegate.swift of Capacitor's template):
// the site, in Capacitor's web view, with the mini player under it; and the full player it opens.
//  - SceneDelegate: the template's, forwarding every call to Capacitor's proxy as it does.
//  - RootViewController: the site above, the mini player below while something is loaded.
//  - SiteViewController: Capacitor's web view, with window.ShiurimApp (Bridge.swift) and the back swipe.
import Capacitor
import UIKit
import WebKit

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }
        window = UIWindow(windowScene: windowScene)
        window?.rootViewController = RootViewController()
        window?.makeKeyAndVisible()
        SceneDelegateProxy.shared.scene(scene, willConnectTo: session, options: connectionOptions)
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        SceneDelegateProxy.shared.scene(scene, openURLContexts: URLContexts)
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        SceneDelegateProxy.shared.scene(scene, continue: userActivity)
    }
}

final class RootViewController: UIViewController {
    let site = SiteViewController()
    private let mini = MiniPlayerView()
    private let underBars = UIView()  // behind the home indicator
    private var miniShown: NSLayoutConstraint!
    private var miniHidden: NSLayoutConstraint!
    private var timer: Timer?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Theme.background
        addChild(site)
        let page = site.view!
        for v in [page, mini, underBars] { v.translatesAutoresizingMaskIntoConstraints = false; view.addSubview(v) }
        site.didMove(toParent: self)
        site.shiurim?.presenter = self  // (its share sheet, over the player too)
        mini.open = { [weak self] in self?.openPlayer() }
        mini.isHidden = true
        underBars.backgroundColor = Theme.background
        let guide = view.safeAreaLayoutGuide
        miniShown = page.bottomAnchor.constraint(equalTo: mini.topAnchor)
        miniHidden = page.bottomAnchor.constraint(equalTo: guide.bottomAnchor)
        NSLayoutConstraint.activate([
            page.topAnchor.constraint(equalTo: guide.topAnchor),
            page.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            page.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            miniHidden,
            mini.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            mini.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            mini.bottomAnchor.constraint(equalTo: guide.bottomAnchor),
            underBars.topAnchor.constraint(equalTo: guide.bottomAnchor),
            underBars.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            underBars.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            underBars.trailingAnchor.constraint(equalTo: view.trailingAnchor),
        ])
        NotificationCenter.default.addObserver(self, selector: #selector(updateMini), name: .playerChanged, object: nil)
        timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in self?.updateMini() }
        Player.shared.loadContinue()
        #if DEBUG
        if ProcessInfo.processInfo.arguments.contains("-shiurimTest") { SimulatorTest(root: self).run() }
        #endif
    }

    @objc private func updateMini() {
        let player = Player.shared
        let shown = miniPlayerShown(loaded: player.current != nil, playing: player.wantsToPlay,
                                    heardAny: !Positions.shared.recent().isEmpty)
        if shown != !mini.isHidden {
            mini.isHidden = !shown
            miniHidden.isActive = !shown
            miniShown.isActive = shown
            underBars.backgroundColor = shown ? Theme.surface : Theme.background
        }
        if shown { mini.update() }
    }

    func openPlayer() {
        let player = NowPlayingViewController()
        player.modalPresentationStyle = .fullScreen
        player.share = { [weak self] title, url in self?.site.shiurim?.share(text: title, url: url) }
        player.closed = { [weak self] in self?.site.shiurim?.refreshPage() }  // what was heard in the player
        present(player, animated: true)
    }
}

final class SiteViewController: CAPBridgeViewController {
    private(set) var shiurim: Bridge?

    override func webViewConfiguration(for instanceConfiguration: InstanceConfiguration) -> WKWebViewConfiguration {
        let configuration = super.webViewConfiguration(for: instanceConfiguration)
        shiurim = Bridge(configuration: configuration)
        return configuration
    }

    override func capacitorDidLoad() {
        if let webView = webView { shiurim?.attach(webView) }
        shiurim?.presenter = self
        webView?.allowsBackForwardNavigationGestures = true  // a swipe from the screen's edge goes back in the site
        webView?.isOpaque = false
        webView?.backgroundColor = Theme.background  // (until the page is drawn)
        webView?.scrollView.backgroundColor = Theme.background
    }
}

#if DEBUG
/// The simulator test (ios/sim_test.sh), started by `-shiurimTest`: steps logged as "SHIURIM <step>: <value>", for the
/// script to check and to take screenshots at ("SHIURIM shot: <name>", then a pause).
final class SimulatorTest {
    private weak var root: RootViewController?
    init(root: RootViewController) { self.root = root }

    private func log(_ key: String, _ value: Any) {
        print("SHIURIM \(key): \(value)")
        fflush(stdout)  // (at once: the script takes its screenshots by these lines)
    }

    private func wait(_ seconds: Double) async { try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000)) }

    @MainActor
    private func js(_ script: String) async -> Any? {
        await withCheckedContinuation { done in
            root?.site.webView?.evaluateJavaScript(script) { value, error in
                if let error = error { print("SHIURIM js error: \(error.localizedDescription)") }
                done.resume(returning: value)
            }
        }
    }

    private var shots = 0

    /// a screenshot: the app's own picture of its window, taken now (Documents/shots/<n>-<name>.png, which the script
    /// copies out); and the simulator's, which the script takes when it sees the line (its console comes late)
    @MainActor
    private func shot(_ name: String) async {
        await wait(3)  // (what was just opened, drawn)
        shots += 1
        if let window = root?.view.window {
            let picture = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
                window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
            }
            let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("shots")
            try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            try? picture.pngData()?.write(to: folder.appendingPathComponent("\(shots)-\(name).png"))
        }
        log("shot", name)
        await wait(10)
    }

    func run() {
        Task { @MainActor in
            // the page: up to 2 minutes (a GitHub machine's simulator is slow to its first network)
            // (and once more, if it timed out to the offline page: GitHub's network is sometimes slower still)
            for attempt in 0..<2 {
                if attempt > 0 {
                    log("loading again", root?.site.webView?.url?.absoluteString ?? "no url")
                    root?.site.webView?.load(URLRequest(url: siteURL))
                }
                for second in 0..<120 {
                    await wait(1)
                    let web = root?.site.webView
                    if second % 10 == 0 { log("loading", "\(second)s \(web?.url?.absoluteString ?? "no url") loading=\(web?.isLoading ?? false)") }
                    if web?.url?.scheme == "https", web?.isLoading == false { break }
                }
                if root?.site.webView?.url?.scheme == "https" { break }
            }
            do {
                let (_, response) = try await URLSession.shared.data(from: siteURL)
                log("network", (response as? HTTPURLResponse)?.statusCode ?? -1)
            } catch {
                log("network error", error)
            }
            await wait(20)  // (drawn a while after it has loaded)
            log("bridge installed", root?.site.shiurim?.installed ?? false)
            log("page", await js("JSON.stringify({title: document.title, app: !!window.ShiurimApp, inApp: document.documentElement.classList.contains('in-app'), url: location.href})") ?? "none")
            log("mini before playing", root?.view.subviews.contains { $0 is MiniPlayerView && !$0.isHidden } ?? false)
            await shot("home")
            // a lesson, as the page's "listen" plays it: the newest one
            var fetched: Catalog?
            for attempt in 0..<3 where fetched == nil {
                do {
                    fetched = try await Site.shared.catalog()
                } catch {
                    log(attempt < 2 ? "catalog again" : "ERROR", "no catalog: \(error)")
                }
            }
            guard let catalog = fetched else {
                log("done", 0)
                return
            }
            guard let newest = catalog.newest.first else {
                log("ERROR", "no newest lesson")
                log("done", 0)
                return
            }
            let lesson = "\(newest.series)/\(newest.position)"
            log("lesson", lesson)
            let player = Player.shared
            for attempt in 0..<3 where player.current?.key != lesson {
                if attempt > 0 { log("playing again", lesson) }
                _ = await js("window.ShiurimApp.play('\(lesson)')")
                await wait(20)
            }
            log("playing", "\(player.wantsToPlay) at \(Int(player.position))s of \(Int(player.duration))s")
            player.skip(Player.forward * 4)
            await wait(5)
            player.pause()
            log("saved", Positions.shared.progress(lesson).map { "\($0.position)ms" } ?? "none")
            log("page state", await js("window.ShiurimApp.state('\(lesson)') + ' ' + window.ShiurimApp.progress('\(lesson)') + '% ' + window.ShiurimApp.recent()") ?? "none")
            root?.site.shiurim?.refreshPage()
            _ = await js("window.scrollTo(0, 0)")
            await wait(3)
            await shot("continue")
            // the lesson's series page
            _ = await js("location.hash = '\(newest.series)'")
            await wait(6)
            await shot("series")
            root?.openPlayer()
            await wait(4)
            await shot("player")
            player.markCurrent(heard: true)
            log("page heard", await js("window.ShiurimApp.state('\(lesson)')") ?? "none")
            root?.presentedViewController?.dismiss(animated: false)
            log("done", 1)
        }
    }
}
#endif
