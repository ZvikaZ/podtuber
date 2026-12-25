#!/usr/bin/env bash
# The simulator build (bash ios/build.sh) on an iPhone simulator, in Hebrew: the app started with -shiurimTest (Debug
# only: App/SceneDelegate.swift's SimulatorTest) plays a lesson from the live site as the page's "listen" does, and
# logs each step as "SHIURIM <step>: <value>"; at each "SHIURIM shot: <name>" a screenshot is taken. Logs and
# screenshots -> ios/build/test/.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/build/test" ID=io.github.zvikaz.shiurim
rm -rf "$OUT" && mkdir -p "$OUT"
SIM=$(xcrun simctl list devices available -j | python3 -c '
import json, sys
d = json.load(sys.stdin)["devices"]
ph = [(rt, x["name"], x["udid"]) for rt, l in d.items() if "iOS" in rt for x in l if x["name"].startswith("iPhone")]
print(sorted(ph)[-1][2])')
xcrun simctl boot "$SIM" || true
xcrun simctl bootstatus "$SIM" -b
# the screenshots as a store's: a set time, full bars
xcrun simctl status_bar "$SIM" override --time 9:41 --dataNetwork wifi --wifiBars 3 --cellularBars 4 --batteryState charged --batteryLevel 100 || true
xcrun simctl install "$SIM" "$HERE/build/App.app"

LOG="$OUT/run.log"
xcrun simctl launch --console-pty "$SIM" $ID -AppleLanguages "(he)" -AppleLocale he_IL -shiurimTest > "$LOG" 2>&1 &
shots=0
# up to 10 minutes: a slow GitHub machine takes long for a first start
for _ in $(seq 600); do
  while [ "$(grep -c 'SHIURIM shot:' "$LOG" || true)" -gt "$shots" ]; do
    shots=$((shots + 1))
    name=$(grep 'SHIURIM shot:' "$LOG" | sed -n "${shots}p" | sed 's/.*SHIURIM shot: *//' | tr -dc 'a-z0-9-')
    sleep 3
    xcrun simctl io "$SIM" screenshot "$OUT/$shots-$name.png" || true
  done
  grep -q "SHIURIM done" "$LOG" && break
  sleep 1
done
# CarPlay, as far as GitHub's Mac lets it be seen: the Simulator app's car window (I/O > External Displays > CarPlay,
# by its menu), and its screen (best effort: it needs the runner's accessibility permission)
open -a Simulator --args -CurrentDeviceUDID "$SIM" || true
sleep 10
osascript -e 'tell application "Simulator" to activate' -e 'tell application "System Events" to tell process "Simulator" to click menu item "CarPlay" of menu 1 of menu item "External Displays" of menu 1 of menu bar item "I/O" of menu bar 1' \
  > "$OUT/carplay.log" 2>&1 || echo "no CarPlay window: $(cat "$OUT/carplay.log")"
sleep 40
xcrun simctl io "$SIM" screenshot --display=external "$OUT/carplay-home.png" >> "$OUT/carplay.log" 2>&1 || echo "no CarPlay screenshot: $(tail -2 "$OUT/carplay.log")"
# (simctl's picture of the car's screen may be black: the Mac's screen too, with the car's window on it)
screencapture -x "$OUT/carplay-desktop.png" >> "$OUT/carplay.log" 2>&1 || echo "no screen capture"
osascript -e 'tell application "System Events" to tell process "Simulator" to get {name, position, size} of every window' >> "$OUT/carplay.log" 2>&1 || true
# into the app on the car's screen, by clicks on the car's window (where its icon and rows are, on the screen of GitHub's
# Mac: the window is at the top middle of a 1920x1080 screen): the app, its first row (a rav), his first series, its
# first lesson, which plays and shows the now playing screen
CAR=$(osascript -e 'tell application "System Events" to tell process "Simulator" to get {position, size} of (first window whose name contains "CarPlay")' 2>/dev/null | tr -d ' ')
if [ -n "$CAR" ]; then
  IFS=, read -r CX CY CW CH <<< "$CAR"
  # a click as the mouse's (System Events' "click at" is refused there, -25204)
  cat > "$OUT/click.swift" <<'SWIFT'
import CoreGraphics
import Foundation
let at = CGPoint(x: Double(CommandLine.arguments[1])!, y: Double(CommandLine.arguments[2])!)
for type in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
    CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap)
    usleep(120_000)
}
SWIFT
  swiftc -O "$OUT/click.swift" -o "$OUT/click" >> "$OUT/carplay.log" 2>&1 || true
  click() { "$OUT/click" "$1" "$2" >> "$OUT/carplay.log" 2>&1 || true; }
  shot() { sleep "$2"; screencapture -x -R"$CX,$((CY + 28)),$CW,$((CH - 28))" "$OUT/car-$1.png" >> "$OUT/carplay.log" 2>&1 || true; }
  # the car's window forward (else the first clicks only bring the app, then the window, forward)
  osascript -e 'tell application "Simulator" to activate' -e 'tell application "System Events" to tell process "Simulator" to perform action "AXRaise" of (first window whose name contains "CarPlay")' >> "$OUT/carplay.log" 2>&1 || true
  sleep 2
  click $((CX + CW * 85 / 100)) $((CY + CH * 85 / 100)); sleep 2
  click $((CX + CW * 85 / 100)) $((CY + CH * 85 / 100)); sleep 2
  # the app's icon: the first in the second row of the car's home screen
  # (CarPlay starts a process of the app of its own for its scene: slow on GitHub's Mac)
  click $((CX + CW * 28 / 100)) $((CY + CH * 64 / 100)); shot 1-ravs 20
  # what the system said of it (the app's car scene, CarPlay's launching it)
  xcrun simctl spawn "$SIM" log show --last 3m --style compact \
    --predicate 'process == "App" OR eventMessage CONTAINS[c] "shiurim" OR (process == "CarPlay" AND messageType >= 16)' \
    > "$OUT/carplay-system.log" 2>&1 || true
  click $((CX + CW * 60 / 100)) $((CY + CH * 40 / 100)); shot 2-rav 8
  click $((CX + CW * 60 / 100)) $((CY + CH * 40 / 100)); shot 3-series 10
  click $((CX + CW * 60 / 100)) $((CY + CH * 40 / 100)); shot 4-playing 15
fi
# the app's own screenshots, taken at their steps
cp -R "$(xcrun simctl get_app_container "$SIM" $ID data)/Documents/shots" "$OUT/app" || echo "no app screenshots"
xcrun simctl terminate "$SIM" $ID || true

grep -h "SHIURIM" "$LOG" || true
fail=0
check() { if grep -qE -- "$1" "$LOG"; then echo "ok   $2"; else echo "FAIL $2"; fail=1; fi; }
check 'SHIURIM page: .*"app":true' 'the site has window.ShiurimApp'
check 'SHIURIM page: .*"inApp":true' 'the site knows it is in the app'
check 'SHIURIM mini before playing: false' 'no mini player on a first start'
check 'SHIURIM playing: true' 'the lesson plays'
check 'SHIURIM saved: [1-9][0-9]*ms' 'where it was left is saved'
check 'SHIURIM page state: started [0-9]+% \[' 'the page sees it begun, and in "continue"'
check 'SHIURIM page heard: heard' 'the page sees it heard'
check 'SHIURIM done: 1' 'the test ended'
if grep -h "SHIURIM ERROR\|SHIURIM js error" "$LOG"; then fail=1; fi
ls "$OUT"/*.png 2>/dev/null || { echo "FAIL no screenshots"; fail=1; }
exit $fail
