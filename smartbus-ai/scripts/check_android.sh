#!/bin/sh
# Requires a clean npm ci in mobile. Never overwrite a developer's native project.
set -eu
cd "$(dirname "$0")/../mobile"
export CI=1
npm audit --audit-level=low
npm ls --all >/dev/null
npm test
npx expo install --check
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
node_modules/.bin/fingerprint fingerprint:generate --platform android > "$temp/fingerprint.json"
node -e 'if (!require(process.argv[1]).hash) throw Error("No Expo fingerprint")' "$temp/fingerprint.json"
cp -R app origin.mjs delivery.mjs app.json app.config.js package*.json "$temp/"
ln -s "$PWD/node_modules" "$temp/node_modules"
(
  cd "$temp"
  node_modules/.bin/expo prebuild --platform android --no-install
  manifest=android/app/src/main/AndroidManifest.xml
  for perm in RECORD_AUDIO READ_EXTERNAL_STORAGE WRITE_EXTERNAL_STORAGE SYSTEM_ALERT_WINDOW; do
    grep -q "android.permission.$perm\" tools:node=\"remove\"" "$manifest"
  done
  for perm in CAMERA ACCESS_FINE_LOCATION ACCESS_BACKGROUND_LOCATION FOREGROUND_SERVICE_LOCATION; do
    grep -q "android.permission.$perm\"" "$manifest"
  done
)
npx expo export --platform android --max-workers 2
