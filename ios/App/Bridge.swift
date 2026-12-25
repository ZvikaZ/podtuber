// window.ShiurimApp, what the site calls when it's in an app (podtuber/page/script.js), as the Android app's
// (android/.../MainActivity.kt, Bridge). Android's answers synchronously; an iPhone's web view can't. So the page is
// given a copy of the listener's progress as it loads (a script at the document's start), answers the page's questions
// from it, and changes it as the page marks lessons (as Positions does) while telling the app; the app, which keeps the
// progress, sends the page a fresh copy whenever it changes.
import UIKit
import WebKit

final class Bridge: NSObject, WKScriptMessageHandler {
    static let name = "shiurim"
    private static let marker = "/* shiurim bridge */"

    private var contents: WKUserContentController
    weak var webView: WKWebView?
    weak var presenter: UIViewController?

    init(configuration: WKWebViewConfiguration) {
        contents = configuration.userContentController
        super.init()
        listen()
        install()
        NotificationCenter.default.addObserver(self, selector: #selector(positionsChanged), name: .positionsChanged,
                                               object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(playerChanged), name: .playerChanged, object: nil)
    }

    /// the web view Capacitor made, before it loads the site: its own content controller (which Capacitor may have set
    /// after the configuration was made, dropping what was added to the one before)
    func attach(_ webView: WKWebView) {
        self.webView = webView
        contents = webView.configuration.userContentController
        listen()
        install()
        if webView.url != nil { webView.reload() }  // (a page that began loading before has no window.ShiurimApp)
    }

    private func listen() {
        contents.removeScriptMessageHandler(forName: Bridge.name)  // (adding a name twice raises)
        contents.add(WeakHandler(self), name: Bridge.name)
    }

    /// (for the simulator test)
    var installed: Bool { webView?.configuration.userContentController.userScripts.contains { $0.source.hasPrefix(Bridge.marker) } ?? false }

    /// what's in the player, for the page's current(): {lesson, playing}, or nothing
    private func playing() -> [String: Any] {
        guard let lesson = Player.shared.current else { return [:] }
        return ["lesson": lesson.key, "playing": Player.shared.wantsToPlay]
    }
    private var told: NSDictionary = [:]

    /// the page shows which lesson is in the player (when another plays, or it stops)
    @objc private func playerChanged() {
        let now = playing() as NSDictionary
        guard now != told else { return }
        told = now
        guard let data = try? JSONSerialization.data(withJSONObject: now), let json = String(data: data, encoding: .utf8) else { return }
        install()
        webView?.evaluateJavaScript("window.__shiurimPlayer && window.__shiurimPlayer(\(json))", completionHandler: nil)
    }

    private func state() -> String {
        let state: [String: Any] = ["p": Positions.shared.all(), "recent": Positions.shared.recent(), "current": playing()]
        guard let data = try? JSONSerialization.data(withJSONObject: state),
              let text = String(data: data, encoding: .utf8) else { return "{\"p\":{},\"recent\":[]}" }
        return text
    }

    /// the script for pages loaded from now on, with the progress as it is now (Capacitor's own scripts kept)
    private func install() {
        let others = contents.userScripts.filter { !$0.source.hasPrefix(Bridge.marker) }
        contents.removeAllUserScripts()
        others.forEach(contents.addUserScript)
        let source = Bridge.marker + Bridge.shim.replacingOccurrences(of: "__STATE__", with: state())
        contents.addUserScript(WKUserScript(source: source, injectionTime: .atDocumentStart, forMainFrameOnly: true))
    }

    @objc private func positionsChanged() {
        install()
        webView?.evaluateJavaScript("window.__shiurimSet && window.__shiurimSet(\(state()))", completionHandler: nil)
    }

    /// the page shows what was heard meanwhile (in the player), as it does when it's back in view
    func refreshPage() {
        webView?.evaluateJavaScript("document.dispatchEvent(new Event('visibilitychange'))", completionHandler: nil)
    }

    private func isSite(_ url: URL?) -> Bool {
        guard let url = url else { return false }
        return url.scheme == siteURL.scheme && url.host == siteURL.host && url.path.hasPrefix(siteURL.path)
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        // the site's own pages only (any other opens outside the app)
        guard message.frameInfo.isMainFrame, isSite(message.frameInfo.request.url),
              let body = message.body as? [String: Any], let op = body["op"] as? String else { return }
        let lesson = body["lesson"] as? String ?? ""
        let series = body["series"] as? String ?? ""
        let count = (body["count"] as? NSNumber)?.intValue ?? 0
        let seriesOk = !series.isEmpty && !series.contains("/") && !series.contains("\n") && (1...10_000).contains(count)
        switch op {
        case "play" where Positions.isLesson(lesson):
            Player.shared.play(lesson)
            return
        case "share":
            if let url = body["url"] as? String, url.hasPrefix(siteURL.absoluteString) {
                share(text: body["title"] as? String ?? "", url: url)
            }
            return
        case "markHeard" where Positions.isLesson(lesson): Positions.shared.finished(lesson)
        case "markUnheard" where Positions.isLesson(lesson): Positions.shared.unfinished(lesson)
        case "markSeriesHeard" where seriesOk: Positions.shared.finishedSeries(series, lessons: count)
        case "markSeriesUnheard" where seriesOk: Positions.shared.unfinishedSeries(series, lessons: count)
        case "removeFromContinue" where Positions.isLesson(lesson): Positions.shared.dismiss(lesson)
        default: return
        }
        NotificationCenter.default.post(name: .positionsChanged, object: nil)
        NotificationCenter.default.post(name: .playerChanged, object: nil)  // (the player's "heard" button)
    }

    func share(text: String, url: String) {
        guard let presenter = presenter, let link = URL(string: url) else { return }
        let sheet = UIActivityViewController(activityItems: [text, link], applicationActivities: nil)
        sheet.popoverPresentationController?.sourceView = presenter.view
        (presenter.presentedViewController ?? presenter).present(sheet, animated: true)
    }

    /// (the content controller keeps its handlers: a weak one, so the bridge can go)
    private final class WeakHandler: NSObject, WKScriptMessageHandler {
        weak var target: WKScriptMessageHandler?
        init(_ target: WKScriptMessageHandler) { self.target = target }
        func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
            target?.userContentController(controller, didReceive: message)
        }
    }

    /// the page's window.ShiurimApp; __STATE__ is the progress: {p: {lesson: [position, duration, finished]}, recent}
    private static let shim = """
    (function () {
      if (window.ShiurimApp) return;
      var s = __STATE__;
      var NEAR_END = 5000, LIMIT = 30;
      var post = function (message) { window.webkit.messageHandlers.shiurim.postMessage(message); };
      var seriesOf = function (lesson) { return lesson.slice(0, lesson.lastIndexOf('/')); };
      var isLesson = function (value) {
        if (typeof value !== 'string') return false;
        var slash = value.lastIndexOf('/'), number = Number(value.slice(slash + 1));
        return slash > 0 && value.indexOf('\\n') < 0 && Number.isInteger(number) && number > 0;
      };
      var heard = function (lesson) {
        var series = seriesOf(lesson);
        s.recent = [lesson].concat(s.recent.filter(function (key) { return seriesOf(key) !== series; })).slice(0, LIMIT);
      };
      var unfinished = function (p) { return [p[1] > 0 && p[0] >= p[1] - NEAR_END ? 0 : p[0], p[1], 0]; };
      window.__shiurimSet = function (state) { s = state; };
      window.__shiurimPlayer = function (current) {
        s.current = current;
        if (typeof window.playerChanged === 'function') window.playerChanged();
      };
      window.ShiurimApp = {
        platform: 'ios',
        play: function (lesson) { if (isLesson(lesson)) post({op: 'play', lesson: lesson}); },
        state: function (lesson) {
          var p = s.p[lesson];
          return !p ? '' : p[2] ? 'heard' : p[0] > 0 ? 'started' : '';
        },
        progress: function (lesson) {
          var p = s.p[lesson];
          if (!p) return 0;
          var fraction = p[2] ? 1 : p[1] > 0 ? p[0] / p[1] : 0;
          return Math.max(0, Math.min(100, Math.floor(fraction * 100)));
        },
        markHeard: function (lesson) {
          if (!isLesson(lesson)) return;
          var p = s.p[lesson] || [0, 0, 0];
          s.p[lesson] = [p[0], p[1], 1];
          heard(lesson);
          post({op: 'markHeard', lesson: lesson});
        },
        markUnheard: function (lesson) {
          if (!isLesson(lesson) || !s.p[lesson]) return;
          s.p[lesson] = unfinished(s.p[lesson]);
          heard(lesson);
          post({op: 'markUnheard', lesson: lesson});
        },
        markSeriesHeard: function (series, count) {
          for (var n = 1; n <= count; n++) {
            var p = s.p[series + '/' + n] || [0, 0, 0];
            s.p[series + '/' + n] = [p[0], p[1], 1];
          }
          if (count > 0) heard(series + '/' + count);
          post({op: 'markSeriesHeard', series: series, count: count});
        },
        markSeriesUnheard: function (series, count) {
          for (var n = 1; n <= count; n++) if (s.p[series + '/' + n]) s.p[series + '/' + n] = unfinished(s.p[series + '/' + n]);
          if (count > 0) heard(series + '/1');
          post({op: 'markSeriesUnheard', series: series, count: count});
        },
        removeFromContinue: function (lesson) {
          if (!isLesson(lesson)) return;
          var series = seriesOf(lesson);
          s.recent = s.recent.filter(function (key) { return seriesOf(key) !== series; });
          post({op: 'removeFromContinue', lesson: lesson});
        },
        share: function (title, url) { post({op: 'share', title: String(title), url: String(url)}); },
        recent: function () { return JSON.stringify(s.recent); },
        current: function () { return JSON.stringify(s.current || {}); },
        // (the page leaves out its steps for Android Auto's developer settings for an app from Google Play)
        fromPlay: function () { return true; }
      };
    })();
    """
}
