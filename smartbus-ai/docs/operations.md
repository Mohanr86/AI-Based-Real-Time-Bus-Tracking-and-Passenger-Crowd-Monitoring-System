# Operator guide

## Security and transport

Keep .env, certificates, device keys and model files outside source control. Set unique high-entropy credentials. Use a TLS terminator in front of Nginx. Restrict API documentation and operator endpoints at the network boundary. Sessions use one-hour HS256 JWTs with Argon2 password hashes. Login also returns a separate seven-day refresh JWT. Send it as the bearer token to POST /api/v1/auth/refresh. Refreshing preserves its original expiry. The web client keeps credentials in memory and the Android client uses SecureStore. Logout invalidates the account's tokens. Device keys are opaque, stored hashed, scoped to bus and sensor type and displayed once. Revoke and reissue after reassignment or compromise. Valkey stores rate-limit state. Check proxy IP forwarding and connection limits before a multi-user rollout. Use separate least-privilege database roles in production.

The API accepts UTC epoch seconds. GPS speed is km/h, heading degrees, accuracy meters. Use a new UUID per event. The backend rejects duplicate, stale and out-of-order telemetry. GPS expires after 90 seconds. An offset above 300 m suppresses predictions and triggers a deviation alert. Android retains up to six recent GPS updates in SecureStore and retries them on the next fix within 110 seconds. Pause or sign-out clears this buffer. The MQTT bridge has an independent 90-second local retry window. Missing packets require operator review. Only a driver assigned to the bus can start its trip. End trips before changing assignments.

### Android

The Android APK workflow on main builds a standalone ARM64 test app for passengers and drivers. Download SmartBus-arm64-test from a successful run, extract the archive and install with `adb install -r app-release.apk`. Expo signs this test build with a development key. Use a private release key and update the version code before distribution. Never use the test key for production.

On first launch enter the trusted HTTPS server origin for your operator. It must serve the API at /api/v1 and return a JSON list from /api/v1/buses/live. End any active trip and sign out before clearing app storage to change servers. An empty fleet is valid. GitHub repository variable SMARTBUS_API_ORIGIN optionally fixes the server at build time. GitHub Actions secret ANDROID_MAPS_KEY enables the native map. Restrict the Maps key to org.smartbus.chennai and the signing certificate because it is included in the APK. Without a key, the list and recommendations remain available.

For local builds run npm ci in mobile. Set EXPO_PUBLIC_API_URL and MAPS_KEY if desired. Use Expo SDK 58 with Node 24.3+ in the 24.x series, Android Studio, Java 21 with a JDK 17 toolchain, SDK platform 37.0, build tools 37.0.0, CMake 3.22.1 and NDK 27.1.12297006. Set ANDROID_HOME to your SDK installation. Run npm run android on a connected development device. Rebuild any old SDK 54 native project from a fresh clone. The maps plugin reads MAPS_KEY during prebuild. The QR reader requires camera access only. The app blocks microphone, legacy storage and system overlay permissions. Use a development build for foreground service and background location. Grant location while in use, then background access for driver mode. The camera reads stop-name QR codes on demand. Reminders use local notifications. Pause sharing or end the trip to stop location updates. Test screen lock, battery optimization and token expiry before operation. One client serves both roles. Expo export produces a JS bundle only.

### Camera

Use an approved local Python environment with requirements.lock. Set API to the HTTPS origin, BUS to the internal numeric bus ID, DEVICE_KEY to that bus's camera credential, CAMERA to a camera index or authorized stream URI, ONNX to a local YOLOX-Nano raw COCO model and MODEL_SHA256 to the verified distributor digest. Verify model, training dataset and distribution licenses independently before installing weights. No third-party model is bundled. The decoder expects unnormalized BGR, square top-left letterboxing, strides 8/16/32 and an undecoded [1,N,85] output. SIZE defaults to 416. Use an appropriate ONNX Runtime GPU installation and GPU=1 for CUDA. CPU is the tested import path.

Mount one camera per disjoint doorway. Start a trip and calibrate before running `python iot/camera_agent/agent.py`. Use LINE between 0 and 1 for the horizontal threshold and REVERSE=1 to invert boarding direction. DIAGNOSTIC=1 draws local boxes and temporary IDs. Restrict diagnostic access. Raw frames are neither saved nor transmitted by the agent. Detection confidence describes visible tracks, not count accuracy. Each door sends aggregate changes and a heartbeat every 20 seconds. A missed update or device failure can invalidate the total. Halt and recalibrate after interruption. Separate camera clocks must be synchronized.

### ESP32 and MQTT

Connect a 3.3 V logic GPS module TX to GPIO16, optional RX to GPIO17, common ground and module-rated power. Use 9600 baud. Install Arduino ESP32 core, TinyGPSPlus and PubSubClient. Create ignored secrets.h next to the sketch with string constants SSID, WIFI_PASSWORD, BROKER, MQTT_USER, MQTT_PASSWORD, CA_CERT (PEM trust anchor) and integers BUS and DEVICE_ID from the matching enrollment. Flash iot/esp32_gps/esp32_gps.ino. Configure a separate TLS broker on port 8883. Disable anonymous access. Give each device write permission for its sensor topic plus heartbeat and alerts under its own bus ID. Give the matching bridge account read access to those topics only. Disable retained telemetry. Use an external broker or the optional Compose profile below.

Run one `python -m iot.bridge` per sensor from smartbus-ai with API, BUS, DEVICE_ID, KIND (gps or occupancy), DEVICE_KEY, CA_FILE, BROKER, MQTT_USER and MQTT_PASSWORD. Use the bridge account here. Match the JSON schema in /docs. The firmware uses QoS 0. Test reconnects and delivery loss. The bridge validates topic and vehicle binding. The bridge persists validated messages to SQLite before acknowledging QoS 1. It retries network errors, rate limits and server failures with bounded exponential backoff. The local queue drops packets over 90 seconds old and cannot recover device-to-broker loss. Set QUEUE_DB to a private writable file on a persistent volume. The bridge requires the server-side device ID in DEVICE_ID. The ESP32 sends a heartbeat every 30 seconds and reports a missing GPS fix every 90 seconds. Only fresh coordinates change a bus marker.

For smartbus/{bus_id}/heartbeat publish bus, device, uid (UUID) and ts (UTC seconds). For smartbus/{bus_id}/alerts include code from gps_no_fix, poor_accuracy, camera_disconnected, count_uncertain or power_low. Fault type must match the enrollment. Run one broker identity per sensor and restrict publishers. A shared status topic cannot independently authenticate device IDs within a bus. Only trusted publishers for that vehicle should share this broker namespace.

The camera agent also sends a direct fault on read failure if DEVICE_ID is configured. After a missing or uncertain camera report, stop and inspect the door, restore the connection and recalibrate before resuming. After calibration the first automated updates require each registered camera to report within the freshness window. Revoke devices removed from service.

### External data

Review provider licensing, provenance, usage limits and consent first. The Reclaim Chennai documentation request was denied by the cloud proxy. No public feed is enabled. After approval, scripts/check_feeds.py probes the seven candidates for HTTP and basic parsing. Inspect fields and timestamps before ingestion. Never treat interpolation as measured GPS or infer occupancy from GPS.

Run scripts/transport.py with API and DEVICE_KEY. For schedule import use a temporary administrator bearer token in DEVICE_KEY, SCHEDULE pointing to an authorized GTFS zip, TRIP with one trip ID and LINE with a unique route name. For live positions provide a GPS device key, GTFS_RT HTTPS vehicle positions URL, VEHICLE, ROUTE, BUS, INTERVAL in seconds and MEASURED_GPS=confirmed only after confirming measured provenance. Start the matching trip first. To relay provider estimates also supply TRIP, TRIP_UPDATES and STOP_MAP as JSON mapping provider stop IDs to local numeric stop IDs. Use one process per mapping. The adapter retries transient feed errors, respects numeric Retry-After delays, selects the freshest matching fix and can relay positions during a trip-update outage. Access denials stop the worker. Check provider terms before restarting. No third-party API key is embedded. The optional road_distance function takes a configured OSRM host and ordered stops. Check OpenStreetMap attribution, ODbL and tile usage policies before scaling. Use an authorized tile service at fleet scale.

### Model review and maintenance

All application timestamps use UTC epoch seconds. Features include local Asia/Kolkata hour and weekday. GPS samples create prediction snapshots at most every 30 seconds on approach. First proximity within 40 m labels stop arrival. Camera counts around arrivals provide crowd labels. Review geofences and remove bad trips before training. Stop forecasts target total at arrival and cumulative boarding and alighting through the arrival window. Time horizons require continuing measurements. Train from Operations or schedule python -m scripts.train in the same database and artifact environment. Require 20 distinct trip start times, 200 examples and 20 examples per chronological split. Trips crossing 70/15/15 boundaries are excluded. Validation selects tree counts, held-out data supplies MAE and RMSE. These minimums alone do not establish field accuracy. Compare across routes and service periods with trusted observations and baseline errors before approving. Activating an earlier reviewed version rolls back the model. Load only operator-controlled artifacts. Never accept untrusted joblib files.

Default THRESHOLDS is 30,60,85,100 percent. WEIGHTS is .35,.35,.2,.1 for wait, crowd, ride and walking. Use positive weights. Scores use capped ratios to 1 h, 125% load, 2 h and 1.5 km. Lower is better. Unknown load receives a ranking penalty equivalent to 75% and remains marked unavailable. Passenger walking speed is assumed to be 1.3 m/s.

### Backup

Use docker compose exec -T db pg_dump -U postgres -Fc postgres redirected into a protected backup outside the repository. Back up the matching models volume and protect both with encryption and access controls. Practice pg_restore into an isolated empty PostGIS database before switching traffic. Apply approved retention and deletion policies for GPS histories. Preview raw GPS and read-notification expiry with python -m scripts.retention --days 30. Use an operator-approved period and add --apply only after reviewing the counts and backup. Schedule externally if required. Only completed trips older than the cutoff are eligible. Counts, predictions, issue reports, audit records and unread messages require separate policies. Never commit database dumps, passenger records or raw video.

## Fleet workflows

Schedules use IST in the web form. Plan trips after assignment. An assigned driver can start a scheduled trip up to 30 minutes early and before its scheduled arrival. The ordinary start action creates an unscheduled trip. Cancel pending schedules and end active trips before reassigning a bus. A previously driven route is protected from edits to preserve the historical stop sequence. Retiring a vehicle revokes its device keys.

Every 20 seconds the supervisor checks for GPS and device silence over 90 seconds and departures or final arrivals overdue by five minutes. This is a timetable comparison. It does not determine the reason for a delay. Operations staff can resolve alerts and suspend non-admin accounts. End a driver's active trips before suspension. Drivers may send a private report while safely stopped. Only the assigned driver and subscribers receive service updates. Private reports and individual device outages stay in the admin channel. The inbox polls for updates while the client is open. Web users can edit preferences in their profile.

The planner considers a change only at a shared stop ID with a 2–30 minute gap. The walk limit applies to the first boarding. Ranking includes both waits and uses the higher load of the two legs. Verify transfer accessibility and pedestrian conditions on site. Metrics include observed boarding totals by route, local hour and date. The stop map attributes boarding and alighting events to the nearest arrival within one minute. Inspect unmatched counts before interpreting demand. Reported errors compare stored predictions with matched outcomes and may mix sources. They do not replace held-out evaluation.

## Optional Compose profiles

Run commands from smartbus-ai. Start the core stack first. Use a private directory named private with mode 0700. Keep credentials, model files and signed certificates out of source control. Require TLS with verified endpoint certificates. Use the CA override in the README if the build machine needs its host trust store.

| Command | Requirements |
| --- | --- |
| `docker compose --profile mqtt up -d broker` | Mount private/broker containing server.pem, server.key, passwords generated by mosquitto_passwd and acl. Allow the container's mosquitto user to traverse the mounted folder and read these files. Keep the private parent restricted. The port binds to loopback. Configure a secure reachable interface for hardware separately. |
| `docker compose --profile bridge up -d bridge` | private/bridge.env supplies the MQTT variables above and HTTPS API origin. Mount private/ca.pem with the broker trust chain. Use BROKER=broker only with a certificate covering that hostname and the broker running. |
| `docker compose --profile vision up -d camera` | private/camera.env supplies the camera variables above. The image loads private/model.onnx. Use an authorized network stream or explicitly map the local USB camera. |
| `docker compose --profile feeds up -d gtfs` | private/gtfs.env supplies the approved GTFS-RT mapping and reachable HTTPS API. |
| `docker compose --profile training run --rm trainer` | One training pass over the shared database and model volume. Schedule after migrations and review all candidates. |

Use separate broker identities. Example ACL for a single bus with ID 12 follows.

```
user bus12
topic write smartbus/12/gps
topic write smartbus/12/heartbeat
topic write smartbus/12/alerts
user bridge12
topic read smartbus/12/gps
topic read smartbus/12/heartbeat
topic read smartbus/12/alerts
```

The MQTT smoke test uses temporary credentials, a local certificate and an isolated broker container. It does not enroll a real device.

## Prediction monitoring

Training now records median absolute ETA error and capacity classification counts. Precision and recall are null when undefined. Operations compares observed mean absolute error against each version's held-out test result for ETA and stop-occupancy estimates. It displays Review after at least 30 outcomes if error exceeds 1.5 times the reference. This heuristic should prompt investigation of source quality, distribution shifts and model performance. It never activates a model automatically. Older prediction rows without structured source metadata contribute to the overall summary only. The next three stops can trigger a labeled forecast warning once per trip and stop if an approved model predicts more passengers than rated capacity.

## SmartBus Lite

[Download the test APK](../releases/SmartBus-Lite.apk). This separate package bundles the web dashboard and passenger and driver screens. Use Android 7 or newer with an up-to-date Android System WebView. The operator can set SMARTBUS_ORIGIN to the trusted HTTPS origin when building the APK. Riders never enter a URL. The server must support /api/v1 and /ws on the same host. Keep the app visible for GPS and use the full native app for background location. Lite has no native QR scanner or native reminders. Android WebView file downloads are unsupported.

To rebuild, install frontend dependencies with npm ci in frontend. Use JDK 17, Android platform 37.0, build tools 37.0.0, zip and unzip. Set ANDROID_HOME and run `android-lite/build.sh` from smartbus-ai. This creates a local development key outside the repository. With Compose running and ADMIN_PASSWORD exported, run `BASE_URL=http://127.0.0.1:8080 LITE_APK=releases/SmartBus-Lite.apk python scripts/browser_test.py` to exercise the packaged HTML, JS and CSS in mobile-width Chromium. This does not exercise Android itself.

## Public HTTPS deployment

Use a Linux server with Docker Compose 2.33.1 or newer. Point a DNS hostname you control at the server and allow inbound TCP 80 and 443. Keep PostgreSQL, Valkey and Uvicorn private. The deployment uses 172.30.98.0/29 for its trusted proxy network. If that subnet conflicts, change both the subnet and the matching proxy and trusted IPs in infrastructure/https.yml.

From smartbus-ai, initialize a private .env following the root README. Add SMARTBUS_HOST set to the bare public DNS name without scheme, path or port. Leave HTTP_BIND and HTTPS_BIND unset for standard ports. Back up existing records before upgrading.

```sh
docker compose -f docker-compose.yml -f infrastructure/https.yml up -d --build
docker compose -f docker-compose.yml -f infrastructure/https.yml logs --tail 30 caddy
```

Caddy obtains and renews the public certificate and redirects HTTP to HTTPS. Keep the tls_data volume. With the project Python environment active, run `python scripts/check_https.py https://YOUR_HOSTNAME` from a separate network. Enter that same origin in the app after both checks pass. Do not enter localhost on a phone. The workspace smoke test used a local CA and loopback bindings, which are only suitable for local verification.

### Lite 1.3 quick search and on-board GPS

The default build opens an offline sample search. Try Central to Marina, swap the stops, or search for 21G. Sample times are static. A build with SMARTBUS_ORIGIN connects automatically and caches route names and stop order on the phone. Cached services have no live counts or ETAs.

Tap My ride and start GPS to measure your own journey. Keep the screen visible. Save a named location at a stop to use as a destination later. The app shows a visual alert within 300 metres in a straight line. Poor GPS accuracy, long gaps and very short movements may reduce measured distance. Saved stop coordinates stay in app storage until removed. The app ends the measurement when hidden. This feature does not publish your location or locate other buses.

Run `python scripts/quick_test.py` from smartbus-ai after building the APK. The test reads the packaged search assets into Chromium and exercises the demo and a test socket with synthetic data. The benchmark measures JavaScript filtering and DOM changes only. It excludes network latency, painting and Android startup.

### Lite 1.4 departure and boarding alerts

The downloadable APK includes an isolated simulation. Search for 21G, expand the bus and tap Preview departure. Use Start demo bus, Approach my stop and Pass my stop to test the sequence. No operator data or GPS is used by this preview.

In a connected build, enter a boarding stop, expand a bus and tap its 5 min alert button. Keep the search screen visible. This is a single in-app alert without push delivery. Schedules show planned departures from the route origin in Indian Standard Time. Movement comes from the latest reported speed. The stop estimate can change or become unavailable. Alerts use the selected boarding stop, switch to Get ready at five minutes or less, and stop following the vehicle when its trip ends. Cached routes have no active reminders or arrival estimates.
