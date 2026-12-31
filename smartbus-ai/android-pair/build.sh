#!/usr/bin/env bash
# Build the two-phone GPS test APK with the same Lite signing identity.
set -euo pipefail
cd "$(dirname "$0")"
tools="${ANDROID_HOME:?Set ANDROID_HOME}/build-tools/37.0.0"
platform="$ANDROID_HOME/platforms/android-37.0/android.jar"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/map"
leaf=../frontend/node_modules/leaflet
if [[ ! -f "$leaf/dist/leaflet.js" ]]; then
    curl -fsSL https://registry.npmjs.org/leaflet/-/leaflet-1.9.4.tgz -o "$work/leaflet.tgz"
    [[ $(openssl dgst -sha512 -binary "$work/leaflet.tgz" | openssl base64 -A) == 'nxS1ynzJOmOlHp+iL3FyWqK89GtNL8U8rvlMOsQdTTssxZwCXh8N2NB3GDQOL+YR3XnWyZAxwQixURb+FA74PA==' ]]
    tar -xzf "$work/leaflet.tgz" -C "$work"
    leaf="$work/package"
fi
cp "$leaf/dist/leaflet.js" "$leaf/dist/leaflet.css" "$leaf/LICENSE" map.html "$work/map/"
cp assets/* "$work/map/"
"$tools/aapt2" link -A "$work/map" -I "$platform" --manifest AndroidManifest.xml \
    --min-sdk-version 24 --target-sdk-version 36 -o "$work/base.apk"
javac -source 8 -target 8 -bootclasspath "$platform:$tools/core-lambda-stubs.jar" -d "$work" ./*.java
"$tools/d8" --lib "$platform" --min-api 24 --output "$work" "$work"/org/smartbus/chennai/lite/*.class
zip -jq "$work/base.apk" "$work/classes.dex"
"$tools/zipalign" -f 4 "$work/base.apk" "$work/aligned.apk"
mkdir -p "$HOME/.android" ../releases
key="$HOME/.android/smartbus-lite-test.jks"
if [[ ! -e "$key" ]]; then
    keytool -genkeypair -alias lite -keystore "$key" -storepass android -keypass android \
        -keyalg RSA -keysize 3072 -validity 3650 -dname "CN=SmartBus Lite Test"
fi
apk=../releases/SmartBus-Pair.apk
"$tools/apksigner" sign --ks "$key" --ks-pass pass:android --v4-signing-enabled false --out "$apk" "$work/aligned.apk"
"$tools/apksigner" verify --verbose "$apk"
"$tools/aapt" dump badging "$apk" | grep -E 'package:|uses-permission|launchable-activity'
unzip -tq "$apk"
sha256sum "$apk"
