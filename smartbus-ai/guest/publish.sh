#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out="$1"
mkdir -p "$out"
cp index.html guest.js "$out/"
cp ../frontend/node_modules/leaflet/dist/{leaflet.js,leaflet.css} "$out/"
cp ../frontend/node_modules/leaflet/LICENSE "$out/leaflet-license.txt"
curl -fsSL https://registry.npmjs.org/mqtt/-/mqtt-5.14.1.tgz -o "$out/mqtt.tgz"
echo "c64e8ddc139f632d1b48824db509fa6fd7b2742a2c0fe1754ce401b34b4b2a4d  $out/mqtt.tgz" | sha256sum -c -
tar -xOf "$out/mqtt.tgz" package/dist/mqtt.min.js > "$out/mqtt.min.js"
tar -xOf "$out/mqtt.tgz" package/LICENSE.md > "$out/mqtt-license.txt"
rm "$out/mqtt.tgz"
touch "$out/.nojekyll"
