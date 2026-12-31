#!/usr/bin/env bash
# Assemble a separate foreground-only test client from the production web bundle.
set -euo pipefail
cd "$(dirname "$0")"
tools="${ANDROID_HOME:?Set ANDROID_HOME}/build-tools/37.0.0"
platform="$ANDROID_HOME/platforms/android-37.0/android.jar"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
(cd ../frontend && npm run build)
"$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml -A ../frontend/dist \
    --min-sdk-version 24 --target-sdk-version 36 -o "$work/base.apk"
origin=${SMARTBUS_ORIGIN:-https://smartbus.invalid}
if [[ ! $origin =~ ^https://[a-z0-9.-]+(:[0-9]{1,5})?$ ]]; then
    echo "Invalid operator origin" >&2
    exit 1
fi
printf 'package org.smartbus.chennai.lite; final class Operator { static final String ORIGIN = "%s"; }\n' "$origin" > "$work/Operator.java"
javac -source 8 -target 8 -bootclasspath "$platform:$tools/core-lambda-stubs.jar" -d "$work" MainActivity.java "$work/Operator.java"
"$tools/d8" --lib "$platform" --min-api 24 --output "$work" "$work"/org/smartbus/chennai/lite/*.class
zip -jq "$work/base.apk" "$work/classes.dex"
"$tools/zipalign" -f 4 "$work/base.apk" "$work/aligned.apk"
mkdir -p "$HOME/.android" ../releases
key="$HOME/.android/smartbus-lite-test.jks"
if [[ ! -e "$key" ]]; then
    keytool -genkeypair -alias lite -keystore "$key" -storepass android -keypass android \
        -keyalg RSA -keysize 3072 -validity 3650 -dname "CN=SmartBus Lite Test"
fi
apk=../releases/SmartBus-Lite.apk
"$tools/apksigner" sign --ks "$key" --ks-pass pass:android --v4-signing-enabled false --out "$apk" "$work/aligned.apk"
"$tools/apksigner" verify --verbose "$apk"
"$tools/aapt" dump badging "$apk" | grep -E 'package:|uses-permission|launchable-activity'
unzip -tq "$apk"
sha256sum "$apk"
