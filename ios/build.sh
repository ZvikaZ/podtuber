#!/usr/bin/env bash
# The iPhone app: the site in Capacitor's web view, with a native player (App/), built by Xcode. As Milon HaReaya's
# ios/build.sh, which this follows. Needs macOS with Xcode 26+ and Node 22+: it runs on GitHub
# (.github/workflows/ios-check.yml, ios-upload.yml).
#
#   bash ios/build.sh
#
# Without a key: a build for the simulator -> ios/build/App.app (Debug).
# With a key: a signed app, uploaded to App Store Connect (TestFlight). Nothing is sent to Apple's review.
#   ASC_KEY_FILE   the AuthKey_XXXX.p8 of an App Store Connect API key
#   ASC_KEY_ID, ASC_ISSUER_ID, APPLE_TEAM_ID
# VERSION_NAME (1.0.0) and BUILD_NUMBER (the number of commits: it must grow with every upload).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
BUILD_NUMBER="${BUILD_NUMBER:-$(git -C "$ROOT" rev-list --count HEAD)}"
VERSION_NAME="${VERSION_NAME:-1.0.0}"
SITE="$(python3 -c "import tomllib; print(tomllib.load(open('$ROOT/config.toml', 'rb'))['general']['base_url'])")"
echo "version $VERSION_NAME build $BUILD_NUMBER, the site $SITE"

W="$HERE/build"
rm -rf "$W/www" "$W/native" "$W/dd" "$W/spm" "$W/App.app" "$W/App.xcarchive" "$W/export" "$W/export-upload" "$W/ipa"
mkdir -p "$W"

# 1. the app's own pages (the site itself is opened from the web: capacitor.config.json's server.url), and its icon:
# the site's, as the site draws it (podtuber/presentation.py's make_site_images), 1024x1024 without transparency
cp -R "$HERE/www" "$W/www"
curl -fsS "${SITE}icon-1024.png" -o "$W/icon-1024.png"

# 2. Capacitor's iPhone project (capacitor.config.json: into build/native), and our changes to it
npm ci --prefix "$HERE" --no-audit --no-fund
cd "$HERE"
npx cap add ios --packagemanager SPM
npx cap sync ios
node "$HERE/configure.mjs" "$W/native/App" "$W/icon-1024.png"

# 3. Xcode
cd "$W/native/App"
VERSIONS=(MARKETING_VERSION="$VERSION_NAME" CURRENT_PROJECT_VERSION="$BUILD_NUMBER")
# Swift packages in a folder of our own, resolved first with retries: GitHub's runners' shared SwiftPM cache failed
# twice in ma-roim ("cannot change to .../org.swift.swiftpm/repositories/...")
PKGS=(-disablePackageRepositoryCache -clonedSourcePackagesDirPath "$W/spm")
for try in 1 2 3; do
  xcodebuild -project App.xcodeproj -scheme App "${PKGS[@]}" -resolvePackageDependencies && break
  [ "$try" = 3 ] && exit 1
  rm -rf "$W/spm"; sleep 20
done
if [ -z "${ASC_KEY_FILE:-}" ]; then
  # signed ad hoc, with CarPlay's entitlement (which Apple must grant before a signed build may have it): the
  # simulator shows CarPlay only to an app that has it
  xcodebuild -project App.xcodeproj -scheme App -configuration Debug -sdk iphonesimulator \
    -destination 'generic/platform=iOS Simulator' -derivedDataPath "$W/dd" "${PKGS[@]}" "${VERSIONS[@]}" \
    CODE_SIGN_STYLE=Manual CODE_SIGN_IDENTITY=- DEVELOPMENT_TEAM= PROVISIONING_PROFILE_SPECIFIER= \
    CODE_SIGN_ENTITLEMENTS=App/CarPlay.entitlements build
  cp -R "$W/dd/Build/Products/Debug-iphonesimulator/App.app" "$W/"
  echo "built $W/App.app"
  exit 0
fi

# The archive unsigned: automatic signing there wants a Development profile, which needs a registered device ("Your
# team has no devices", ma-roim run 49094459607). The export signs it for the App Store, making the distribution
# certificate and profile itself (ma-roim run 49100655761, to TestFlight).
AUTH=(-allowProvisioningUpdates -authenticationKeyPath "$ASC_KEY_FILE" -authenticationKeyID "$ASC_KEY_ID" -authenticationKeyIssuerID "$ASC_ISSUER_ID")
xcodebuild -project App.xcodeproj -scheme App -configuration Release -destination 'generic/platform=iOS' "${PKGS[@]}" \
  -archivePath "$W/App.xcarchive" DEVELOPMENT_TEAM="$APPLE_TEAM_ID" CODE_SIGNING_ALLOWED=NO "${VERSIONS[@]}" archive
cat > "$W/export.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>method</key><string>app-store-connect</string>
  <key>destination</key><string>upload</string>
  <key>teamID</key><string>$APPLE_TEAM_ID</string>
  <key>manageAppVersionAndBuildNumber</key><false/>
</dict></plist>
PLIST
# An unsigned archive has no entitlements, and the export keeps only those the archived app is signed with: CarPlay's
# given here, signed ad hoc (the export signs it again for the App Store, with a profile of the App ID, which has
# CarPlay Audio App since Apple granted it)
APP="$W/App.xcarchive/Products/Applications/App.app"
for f in "$APP"/Frameworks/*; do [ -e "$f" ] && codesign --force --sign - "$f"; done
codesign --force --sign - --entitlements "$W/native/App/App/CarPlay.entitlements" "$APP"
# exported first and checked: the build sent to Apple must have CarPlay
sed 's|<string>upload</string>|<string>export</string>|' "$W/export.plist" > "$W/export-local.plist"
xcodebuild -exportArchive -archivePath "$W/App.xcarchive" -exportOptionsPlist "$W/export-local.plist" -exportPath "$W/export" "${AUTH[@]}"
rm -rf "$W/ipa" && mkdir -p "$W/ipa" && (cd "$W/ipa" && unzip -q "$W"/export/*.ipa)
codesign -d --entitlements - --xml "$W"/ipa/Payload/*.app > "$W/entitlements.plist" 2>/dev/null
plutil -p "$W/entitlements.plist"
grep -q "com.apple.developer.carplay-audio" "$W/entitlements.plist" || { echo "the signed app has no CarPlay entitlement"; exit 1; }
xcodebuild -exportArchive -archivePath "$W/App.xcarchive" -exportOptionsPlist "$W/export.plist" -exportPath "$W/export-upload" "${AUTH[@]}"
echo "uploaded build $BUILD_NUMBER to App Store Connect"
