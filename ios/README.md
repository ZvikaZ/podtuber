# The iPhone app

The same app as the Android one (android/): the site in a web view, with a native player. Built the way Milon
HaReaya's iPhone app is (its ios/ and docs/ios-testflight-steps.md), on GitHub's Macs: there's no Mac here.

- **The screen** is the live site (config.toml's base_url) in Capacitor's web view (capacitor.config.json's
  server.url). Links to other sites, and podcast apps' links, open outside the app.
- **window.ShiurimApp** (App/Bridge.swift) is what the Android app gives the site (android/.../MainActivity.kt's
  Bridge): playing a lesson by the app's player, and what was heard. iOS can't answer the page synchronously, so the
  page gets a copy of the progress as it loads, and a fresh one whenever it changes.
- **The player** (App/Player.swift, App/PlayerViews.swift) is the Android app's: a lesson plays its series on from
  it, from where it was left; back 10 seconds, forward 30, the speed; on the lock screen and by headphones' buttons
  too. The mini player under the site, the full player it opens. Progress is kept as Android keeps it
  (App/Positions.swift), the catalog as Android reads it (App/Site.swift).
- Not here yet: CarPlay (it needs Apple's CarPlay audio entitlement, asked for separately).

## Building

- `npm --prefix ios test`: configure.mjs on Capacitor's own template (here, on Windows).
- Actions → **iPhone build check** → Run workflow: a simulator build, run in Hebrew by sim_test.sh (it plays a lesson
  from the live site, and takes screenshots: the run's artifact). Needs no secrets.
- Actions → **iPhone upload to TestFlight** → Run workflow: a signed build, to App Store Connect. Needs the secrets.

The icon is the site's (podtuber/presentation.py's make_site_images, icon-1024.png on the site); the fonts are
ios/fonts (tools/make_fonts.py).

## Once, by the owner

1. developer.apple.com → Identifiers → **+** → App IDs → App: description `Shiurim LaDerech`, Bundle ID (explicit)
   `io.github.zvikaz.shiurim`, no capabilities.
2. appstoreconnect.apple.com → Apps → **+** → New App: iOS, name `שיעורים לדרך`, primary language Hebrew, that bundle
   ID, SKU `shiurim`, full access.
3. GitHub → this repo's Settings → Secrets and variables → Actions: `ASC_KEY_P8` (all of the .p8 file in
   C:\Zvika\keys\apple\), `ASC_KEY_ID` (from its name, AuthKey_<id>.p8), `ASC_ISSUER_ID` (App Store Connect → Users
   and Access → Integrations → App Store Connect API), `APPLE_TEAM_ID` (developer.apple.com → Membership details). The
   same values as Milon HaReaya's. Never in a chat.
4. Run **iPhone upload to TestFlight** (version 1.0.0). The build shows in App Store Connect → TestFlight after Apple
   processes it (15–30 minutes).
