#!/usr/bin/env bash
# Signs the app's last APK outside Google Play, the one that lets it move to Play keeping the listener's data:
# it updates the apps installed from the site (signed with android/debug.keystore) and, from Android 9, changes
# their key to the one Play signs with, so Play's app installs over it as any update.
# (Android 8 has no key rotation: there it's signed with the old key, and stays so.)
#
#   SIGNING_PROPERTIES=path/to/app-signing.properties tools/sign_sideload.sh app-release.apk shiurim.apk
set -euo pipefail

in=$1 out=$2
root=$(cd "$(dirname "$0")/.." && pwd)
keys=$(dirname "$SIGNING_PROPERTIES")
property() { grep "^$1=" "$SIGNING_PROPERTIES" | cut -d= -f2- | tr -d '\r'; }
apksigner() { java -jar "$ANDROID_HOME/build-tools/36.0.0/lib/apksigner.jar" "$@"; }

new_store=$keys/$(property storeFile) new_alias=$(property keyAlias)
NEW_PASS=$(property storePassword) OLD_PASS=android
export NEW_PASS OLD_PASS
old=(--ks "$root/android/debug.keystore" --ks-key-alias androiddebugkey --ks-pass env:OLD_PASS)
new=(--ks "$new_store" --ks-key-alias "$new_alias" --ks-pass env:NEW_PASS)

# the old key isn't a secret, so what's left to it is only what the update needs: that what it signed can be updated,
# and its permissions redeclared (androidx's DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION; without it Android refuses
# the update, INSTALL_FAILED_DUPLICATE_PERMISSION)
lineage=$out.lineage
trap 'rm -f "$lineage"' EXIT
apksigner rotate --out "$lineage" \
  --old-signer "${old[@]}" --set-installed-data true --set-shared-uid false --set-permission true \
  --set-rollback false --set-auth false \
  --new-signer "${new[@]}"
# 28: rotated from Android 9 on (by default, only from 13)
apksigner sign --in "$in" --out "$out" --lineage "$lineage" --rotation-min-sdk-version 28 \
  --v4-signing-enabled false "${old[@]}" --next-signer "${new[@]}"
apksigner verify --print-certs "$out"
apksigner lineage --in "$out" --print-certs -v
