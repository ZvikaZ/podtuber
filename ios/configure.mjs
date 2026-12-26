// Our changes to the Xcode project that `cap add ios --packagemanager SPM` generates (as Milon HaReaya's ios/,
// which this follows): the app's name and id, Hebrew, iPhone only, audio in the background, our Swift files (App/),
// fonts and privacy manifest, the icon and the launch screen's colour.
//   node configure.mjs <the folder holding App.xcodeproj> <the icon, 1024x1024 without transparency>
// Every change finds its place in Capacitor's template or stops the build (a new Capacitor may move things), and
// running it twice gives the same project. Tested on Windows on the template itself: configure.test.mjs.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const BUNDLE_ID = 'io.github.zvikaz.shiurim';
export const NAME = 'שיעורים לדרך';
// the site's background, #EEF1F0 (android/.../colors.xml): the launch screen shows it before the page
const PAPER = 'red="0.933" green="0.945" blue="0.941"';

// our files, copied into the project's App folder: [name, Xcode's file type, build phase]
const SWIFT = ['SceneDelegate.swift', 'Positions.swift', 'Site.swift', 'Player.swift', 'Bridge.swift', 'PlayerViews.swift',
  'CarPlay.swift'];
export const FONTS = ['ShiurimSans-400.ttf', 'ShiurimSans-500.ttf', 'ShiurimSans-600.ttf', 'ShiurimSans-700.ttf'];
const ADDED = [
  ...SWIFT.filter((f) => f !== 'SceneDelegate.swift').map((f) => [f, 'sourcecode.swift', 'Sources']),
  ['PrivacyInfo.xcprivacy', 'text.xml', 'Resources'],
  ...FONTS.map((f) => [f, 'file', 'Resources']),
];
// ids of our own, 24 hex digits as Xcode's: a file reference and a build file for each
const ref = (i) => 'DADA0000000000000000' + (2 * i).toString(16).toUpperCase().padStart(4, '0');
const build = (i) => 'DADA0000000000000000' + (2 * i + 1).toString(16).toUpperCase().padStart(4, '0');

// replace `re` (which must match) by `to`
function sub(s, re, to, what) {
  if (!re.test(s)) throw new Error('configure.mjs: ' + what + ' not found (did Capacitor\'s template change?)');
  return s.replace(re, to);
}

// set a plist key at the top level: replace its value, or add it before the closing </dict>
function plistKey(s, key, value) {
  const re = new RegExp('<key>' + key + '</key>\\s*(<string>[^<]*</string>|<array>[\\s\\S]*?</array>|<true/>|<false/>)');
  if (re.test(s)) return s.replace(re, '<key>' + key + '</key>\n\t' + value);
  return sub(s, /<\/dict>\s*<\/plist>\s*$/, '\t<key>' + key + '</key>\n\t' + value + '\n</dict>\n</plist>\n', 'the plist\'s end');
}

const array = (items) => '<array>\n' + items.map((i) => '\t\t<string>' + i + '</string>\n').join('') + '\t</array>';

function infoPlist(file) {
  let s = fs.readFileSync(file, 'utf8');
  s = sub(s, /<key>UIRequiredDeviceCapabilities<\/key>\s*<array>[\s\S]*?<\/array>/,
    '<key>UIRequiredDeviceCapabilities</key>\n\t' + array(['arm64']), 'UIRequiredDeviceCapabilities');
  s = sub(s, /<key>CFBundleDisplayName<\/key>\s*<string>[^<]*<\/string>/,
    '<key>CFBundleDisplayName</key>\n\t<string>' + NAME + '</string>', 'CFBundleDisplayName');
  s = sub(s, /<key>CFBundleDevelopmentRegion<\/key>\s*<string>[^<]*<\/string>/,
    '<key>CFBundleDevelopmentRegion</key>\n\t<string>he</string>', 'CFBundleDevelopmentRegion');
  // the system's own words (the share sheet, the copy menu) in Hebrew
  s = plistKey(s, 'CFBundleLocalizations', array(['he']));
  // lessons go on playing with the screen locked or another app open
  s = plistKey(s, 'UIBackgroundModes', array(['audio']));
  s = plistKey(s, 'UIAppFonts', array(FONTS));
  // a phone held upright, as the player is laid out
  s = sub(s, /<key>UISupportedInterfaceOrientations<\/key>\s*<array>[\s\S]*?<\/array>/,
    '<key>UISupportedInterfaceOrientations</key>\n\t' + array(['UIInterfaceOrientationPortrait']), 'UISupportedInterfaceOrientations');
  // only https of the system's own: no export-compliance question at each upload
  s = plistKey(s, 'ITSAppUsesNonExemptEncryption', '<false/>');
  // the scenes: the phone's window, made by SceneDelegate.swift itself (not by the template's storyboard, whose own
  // Capacitor view would be a second one), and the car's (CarPlay.swift)
  s = s.replace(/\s*<key>UISceneStoryboardFile<\/key>\s*<string>Main<\/string>/, '');
  s = sub(s, /(<key>UIApplicationSupportsMultipleScenes<\/key>\s*)<(true|false)\/>/, '$1<true/>', 'UIApplicationSupportsMultipleScenes');
  if (!s.includes('CPTemplateApplicationSceneSessionRoleApplication')) {
    s = sub(s, /(<key>UIWindowSceneSessionRoleApplication<\/key>\s*<array>[\s\S]*?<\/array>)/, '$1\n'
      + '      <key>CPTemplateApplicationSceneSessionRoleApplication</key>\n      <array>\n        <dict>\n'
      + '          <key>UISceneConfigurationName</key>\n          <string>CarPlay</string>\n'
      + '          <key>UISceneDelegateClassName</key>\n          <string>$(PRODUCT_MODULE_NAME).CarPlaySceneDelegate</string>\n'
      + '        </dict>\n      </array>', 'the phone\'s scene');
  }
  fs.writeFileSync(file, s);
}

function project(file) {
  let s = fs.readFileSync(file, 'utf8');
  s = sub(s, /developmentRegion = \w+;/, 'developmentRegion = he;', 'developmentRegion');
  s = sub(s, /knownRegions = \([^)]*\);/, 'knownRegions = (\n\t\t\t\the,\n\t\t\t\tBase,\n\t\t\t);', 'knownRegions');
  s = sub(s, /PRODUCT_BUNDLE_IDENTIFIER = [^;]+;/g, 'PRODUCT_BUNDLE_IDENTIFIER = ' + BUNDLE_ID + ';', 'PRODUCT_BUNDLE_IDENTIFIER');
  // an iPhone app (an iPad runs it too, as an iPhone's): the App Store asks no iPad screenshots
  s = sub(s, /TARGETED_DEVICE_FAMILY = (?:"1,2"|1);/g, 'TARGETED_DEVICE_FAMILY = 1;', 'TARGETED_DEVICE_FAMILY');
  ADDED.forEach(([name, type, phase], i) => {
    if (s.includes(ref(i))) return;
    s = sub(s, /\/\* Begin PBXBuildFile section \*\/\n/, (m) => m
      + `\t\t${build(i)} /* ${name} in ${phase} */ = {isa = PBXBuildFile; fileRef = ${ref(i)} /* ${name} */; };\n`,
    'the PBXBuildFile section');
    s = sub(s, /\/\* Begin PBXFileReference section \*\/\n/, (m) => m
      + `\t\t${ref(i)} /* ${name} */ = {isa = PBXFileReference; lastKnownFileType = ${type}; path = ${name}; sourceTree = "<group>"; };\n`,
    'the PBXFileReference section');
    // the App group's children: next to Info.plist (the only "/* Info.plist */," line is the group's child)
    s = sub(s, /(\n(\s*)[0-9A-F]{24} \/\* Info\.plist \*\/,\n)/, (m, line, ind) => line + ind + ref(i) + ` /* ${name} */,\n`,
      'Info.plist in the App group');
    const after = phase === 'Sources' ? /(\n(\s*)[0-9A-F]{24} \/\* SceneDelegate\.swift in Sources \*\/,\n)/
      : /(\n(\s*)[0-9A-F]{24} \/\* LaunchScreen\.storyboard in Resources \*\/,\n)/;
    s = sub(s, after, (m, line, ind) => line + ind + build(i) + ` /* ${name} in ${phase} */,\n`, 'the ' + phase + ' phase');
  });
  fs.writeFileSync(file, s);
}

function launchScreen(file) {
  let s = fs.readFileSync(file, 'utf8');
  s = s.replace(/ image="Splash"/, '');
  s = sub(s, /<color key="backgroundColor" (systemColor="systemBackgroundColor"|red="[^"]*" green="[^"]*" blue="[^"]*"[^/]*)\/>/,
    '<color key="backgroundColor" ' + PAPER + ' alpha="1" colorSpace="custom" customColorSpace="sRGB"/>', 'the launch screen\'s colour');
  fs.writeFileSync(file, s);
}

// The template's AppDelegate gives every scene to SceneDelegate, the car's too, which CarPlay then finds no delegate of
// its own in ("App does not support any CarPlay template connection"): the car's scene to CarPlaySceneDelegate
function appDelegate(file) {
  let s = fs.readFileSync(file, 'utf8');
  if (s.includes('CarPlaySceneDelegate')) return;
  s = sub(s, /config\.delegateClass = SceneDelegate\.self/,
    'config.delegateClass = connectingSceneSession.role.rawValue == "CPTemplateApplicationSceneSessionRoleApplication"\n'
    + '            ? CarPlaySceneDelegate.self : SceneDelegate.self', 'AppDelegate\'s scene delegate');
  fs.writeFileSync(file, s);
}

export function configure(dir, icon) {
  const app = path.join(dir, 'App');
  const need = (f) => { if (!fs.existsSync(f)) throw new Error('configure.mjs: ' + f + ' not found'); return f; };
  need(path.join(app, 'SceneDelegate.swift'));
  for (const f of SWIFT) fs.copyFileSync(need(path.join(HERE, 'App', f)), path.join(app, f));
  fs.copyFileSync(need(path.join(HERE, 'PrivacyInfo.xcprivacy')), path.join(app, 'PrivacyInfo.xcprivacy'));
  // CarPlay's entitlement (Apple granted CarPlay Audio): build.sh signs both the simulator's build and the App Store's with it
  fs.copyFileSync(need(path.join(HERE, 'CarPlay.entitlements')), path.join(app, 'CarPlay.entitlements'));
  for (const f of FONTS) fs.copyFileSync(need(path.join(HERE, 'fonts', f)), path.join(app, f));
  fs.copyFileSync(need(icon), need(path.join(app, 'Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png')));
  infoPlist(need(path.join(app, 'Info.plist')));
  appDelegate(need(path.join(app, 'AppDelegate.swift')));
  project(need(path.join(dir, 'App.xcodeproj/project.pbxproj')));
  launchScreen(need(path.join(app, 'Base.lproj/LaunchScreen.storyboard')));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.argv.length < 4) { console.error('usage: node configure.mjs <folder holding App.xcodeproj> <icon.png>'); process.exit(2); }
  configure(path.resolve(process.argv[2]), path.resolve(process.argv[3]));
  console.log('configured', process.argv[2]);
}
