// configure.mjs on Capacitor's own iPhone template (@capacitor/cli 8.6.0), here on Windows: what the Mac build will
// get.   npm --prefix ios test
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import * as tar from 'tar';
import { configure, FONTS } from './configure.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TEMPLATE = path.join(HERE, 'node_modules/@capacitor/cli/assets/ios-spm-template.tar.gz');

async function template() {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'shiurim-ios-'));
  await tar.x({ file: TEMPLATE, cwd: d });
  return path.join(d, 'App');
}
async function configured() {
  const dir = await template();
  const icon = path.join(dir, 'icon.png');
  fs.copyFileSync(path.join(dir, 'App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png'), icon);
  configure(dir, icon);
  return dir;
}
const read = (f) => fs.readFileSync(f, 'utf8');

test('the Info.plist: name, Hebrew, arm64, audio in the background, the fonts, upright, no encryption question', async () => {
  const p = read(path.join(await configured(), 'App/Info.plist'));
  assert.match(p, /<key>CFBundleDisplayName<\/key>\s*<string>שיעורים לדרך<\/string>/);
  assert.match(p, /<key>CFBundleDevelopmentRegion<\/key>\s*<string>he<\/string>/);
  assert.match(p, /<key>CFBundleLocalizations<\/key>\s*<array>\s*<string>he<\/string>\s*<\/array>/);
  assert.match(p, /<key>UIRequiredDeviceCapabilities<\/key>\s*<array>\s*<string>arm64<\/string>\s*<\/array>/);
  assert.match(p, /<key>UIBackgroundModes<\/key>\s*<array>\s*<string>audio<\/string>\s*<\/array>/);
  for (const font of FONTS) assert.match(p, new RegExp('<string>' + font.replace('.', '\\.') + '</string>'));
  assert.match(p, /<key>UISupportedInterfaceOrientations<\/key>\s*<array>\s*<string>UIInterfaceOrientationPortrait<\/string>\s*<\/array>/);
  assert.match(p, /<key>ITSAppUsesNonExemptEncryption<\/key>\s*<false\/>/);
  assert.doesNotMatch(p, /armv7/);
  // the phone's scene made by SceneDelegate.swift alone, and the car's by CarPlay.swift
  assert.doesNotMatch(p, /UISceneStoryboardFile/);
  assert.match(p, /<key>UIApplicationSupportsMultipleScenes<\/key>\s*<true\/>/);
  assert.match(p, /<key>UIWindowSceneSessionRoleApplication<\/key>[\s\S]*?\$\(PRODUCT_MODULE_NAME\)\.SceneDelegate</);
  assert.match(p, /<key>CPTemplateApplicationSceneSessionRoleApplication<\/key>\s*<array>\s*<dict>[\s\S]*?\$\(PRODUCT_MODULE_NAME\)\.CarPlaySceneDelegate<\/string>\s*<\/dict>\s*<\/array>/);
  assert.equal((p.match(/CPTemplateApplicationSceneSessionRoleApplication/g) || []).length, 1);
  assert.match(p, /<\/dict>\s*<\/plist>\s*$/);
});

test('the project: Hebrew, the bundle id, iPhone only, each of our files in four places', async () => {
  const dir = await configured();
  const x = read(path.join(dir, 'App.xcodeproj/project.pbxproj'));
  assert.match(x, /developmentRegion = he;/);
  assert.match(x, /knownRegions = \(\s*he,\s*Base,\s*\);/);
  assert.doesNotMatch(x, /com\.getcapacitor\.App/);
  assert.equal((x.match(/PRODUCT_BUNDLE_IDENTIFIER = io\.github\.zvikaz\.shiurim;/g) || []).length, 2);
  assert.equal((x.match(/TARGETED_DEVICE_FAMILY = 1;/g) || []).length, 2);
  const group = x.slice(x.indexOf('/* App */ = {'), x.indexOf('/* End PBXGroup section */'));
  const sources = x.slice(x.indexOf('/* Begin PBXSourcesBuildPhase section */'), x.indexOf('/* End PBXSourcesBuildPhase section */'));
  const resources = x.slice(x.indexOf('/* Begin PBXResourcesBuildPhase section */'), x.indexOf('/* End PBXResourcesBuildPhase section */'));
  const files = [['Positions.swift', sources], ['Site.swift', sources], ['Player.swift', sources], ['Bridge.swift', sources],
    ['PlayerViews.swift', sources], ['CarPlay.swift', sources], ['PrivacyInfo.xcprivacy', resources], ...FONTS.map((f) => [f, resources])];
  for (const [name, phase] of files) {
    const lines = x.split('\n').filter((l) => l.includes(name));
    assert.equal(lines.length, 4, name + ':\n' + lines.join('\n'));
    assert.ok(lines.some((l) => new RegExp('isa = PBXFileReference;.*path = ' + name.replace('.', '\\.') + ';').test(l)), name);
    assert.ok(lines.some((l) => /isa = PBXBuildFile;/.test(l)), name);
    assert.ok(group.includes('/* ' + name + ' */,'), name + ' in the App group');
    assert.ok(phase.includes(name + ' in '), name + ' in its phase');
    assert.ok(fs.existsSync(path.join(dir, 'App', name)), name + ' copied');
  }
  // the scene delegate is the template's file, now ours
  assert.equal((x.match(/SceneDelegate\.swift in Sources/g) || []).length, 2);
  assert.equal(read(path.join(dir, 'App/SceneDelegate.swift')), read(path.join(HERE, 'App/SceneDelegate.swift')));
  // every id once as a file reference, once as a build file
  const ids = [...x.matchAll(/(DADA[0-9A-F]{20}) \/\*/g)].map((m) => m[1]);
  assert.equal(new Set(ids).size, files.length * 2);
});

test('our Swift: the simulator test only in a debug build; the fonts as configure.mjs names them', async () => {
  const swift = read(path.join(HERE, 'App/SceneDelegate.swift'));
  const at = swift.indexOf('"-shiurimTest"');
  assert.ok(at > 0);
  const before = swift.slice(0, at);
  assert.ok(before.lastIndexOf('#if DEBUG') > before.lastIndexOf('#endif'), 'inside #if DEBUG');
  const classAt = swift.indexOf('final class SimulatorTest');
  assert.ok(swift.slice(0, classAt).lastIndexOf('#if DEBUG') > swift.slice(0, classAt).lastIndexOf('#endif'));
  const views = read(path.join(HERE, 'App/PlayerViews.swift'));
  assert.match(views, /"ShiurimSans-\\\(weight\)"/);
  for (const font of FONTS) assert.ok(fs.existsSync(path.join(HERE, 'fonts', font)), font);
});

test('the car\'s scene to CarPlay\'s delegate, the phone\'s to SceneDelegate (the template gives every scene to SceneDelegate)', async () => {
  const dir = await configured();
  const s = read(path.join(dir, 'App/AppDelegate.swift'));
  assert.match(s, /config\.delegateClass = connectingSceneSession\.role\.rawValue == "CPTemplateApplicationSceneSessionRoleApplication"\s*\? CarPlaySceneDelegate\.self : SceneDelegate\.self/);
  assert.equal((s.match(/config\.delegateClass/g) || []).length, 1);
  configure(dir, path.join(dir, 'icon.png'));
  assert.equal(read(path.join(dir, 'App/AppDelegate.swift')), s);
});

test('the icon and the launch screen', async () => {
  const dir = await configured();
  assert.deepEqual(fs.readFileSync(path.join(dir, 'App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png')),
    fs.readFileSync(path.join(dir, 'icon.png')));
  const launch = read(path.join(dir, 'App/Base.lproj/LaunchScreen.storyboard'));
  assert.doesNotMatch(launch, / image="Splash"/);
  assert.match(launch, /red="0\.933" green="0\.945" blue="0\.941"/);
});

test('a template that changed stops the build', async () => {
  const dir = await template();
  const f = path.join(dir, 'App/Info.plist');
  fs.writeFileSync(f, read(f).replace('UIRequiredDeviceCapabilities', 'Something'));
  assert.throws(() => configure(dir, path.join(dir, 'App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png')),
    /UIRequiredDeviceCapabilities/);
});

test('configured twice: the same project (build.sh may run on a project made before)', async () => {
  const dir = await configured();
  const once = read(path.join(dir, 'App.xcodeproj/project.pbxproj')) + read(path.join(dir, 'App/Info.plist'));
  configure(dir, path.join(dir, 'icon.png'));
  assert.equal(read(path.join(dir, 'App.xcodeproj/project.pbxproj')) + read(path.join(dir, 'App/Info.plist')), once);
});

test('capacitor.config.json: the id, the site, the offline page', () => {
  const config = JSON.parse(read(path.join(HERE, 'capacitor.config.json')));
  assert.equal(config.appId, 'io.github.zvikaz.shiurim');
  assert.equal(config.server.url, 'https://zvikaz.github.io/podtuber/');
  assert.ok(fs.existsSync(path.join(HERE, 'www', config.server.errorPath)));
  assert.ok(fs.existsSync(path.join(HERE, 'www/index.html')));
});
