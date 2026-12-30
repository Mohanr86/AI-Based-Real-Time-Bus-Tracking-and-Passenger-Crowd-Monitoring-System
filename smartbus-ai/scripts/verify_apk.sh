#!/usr/bin/env bash
# Check the packaged app, including permissions after manifest merging.
set -euo pipefail
apk=${1:?Provide the SmartBus release APK path}
signer=$(find "${ANDROID_HOME:?Set ANDROID_HOME}/build-tools" -name apksigner -type f | sort -V | tail -1)
tools=$(dirname "${signer:?Android build tools are missing}")
"$tools/apksigner" verify --verbose --print-certs "$apk"
"$tools/zipalign" -c -P 16 4 "$apk"
manifest=$("$tools/aapt" dump badging "$apk")
grep -F "package: name='org.smartbus.chennai'" <<<"$manifest"
grep -F "native-code: 'arm64-v8a'" <<<"$manifest"
grep -F 'launchable-activity:' <<<"$manifest"
if grep -Eq 'application-debuggable|android.permission.(RECORD_AUDIO|READ_EXTERNAL_STORAGE|WRITE_EXTERNAL_STORAGE|SYSTEM_ALERT_WINDOW)' <<<"$manifest"; then
  echo 'Unexpected debug flag or permission' >&2
  exit 1
fi
for perm in CAMERA ACCESS_FINE_LOCATION ACCESS_BACKGROUND_LOCATION FOREGROUND_SERVICE_LOCATION INTERNET; do
  grep -F "android.permission.$perm'" <<<"$manifest"
done
unzip -tq "$apk"
unzip -Z1 "$apk" | grep -Fx assets/index.android.bundle
sha256sum "$apk"
