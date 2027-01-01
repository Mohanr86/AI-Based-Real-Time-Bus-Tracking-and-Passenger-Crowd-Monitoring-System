# SmartBus AI

## SmartBus Live 6.0

[Install the Android APK](smartbus-ai/releases/SmartBus-Pair.apk) on both phones. See [setup, sharing and privacy](smartbus-ai/docs/pair.md) before broadcasting GPS.

- Chennai MTC supports a bus number, a route variant such as `#115`, a single stop or two stops in travel order. Choose **Browse Chennai stops** to select from the catalogue.
- SmartBus drivers choose a route code, shift and fleet type. The cockpit has passed and skipped stops, obstruction reporting, auto-clear and a new shift with optional reverse direction. Passengers can opt into a separately identified public GPS backup.
- **Live fleet map** displays self-reported SmartBus vehicles. The separate authenticated web dashboard filters registered live vehicles by trip start time. Ending a trip clears its live state and retains operator history.
- **Share live link** opens a browser map. The guest viewer can show an external content notice first. Select **Open the page** to continue.

[Watch route 51 with real MTC GPS](smartbus-ai/docs/SmartBus-live.mp4) · Android 15 recording of J0922 approaching Mahalakshmi Nagar. The clip cuts between two reported fixes and shows both notifications. Live bus data from MTC via [reclaim.city](https://reclaim.city).

[Watch the 43-second Android demo](smartbus-ai/docs/SmartBus-21G.mp4) of the 21G timeline with accelerated simulated GPS.

Choose **Search Chennai MTC**. Enter a bus number such as 21G or two stops in travel order. Select a direction and open **Live route map** to see reports from [Reclaim Chennai](https://reclaim.city). Route search works offline. Live coverage depends on the provider and the bus.

Select **Choose live bus**, pick a vehicle ID and destination, then tap **Follow bus**. The live timeline tracks the bus through the stop sequence and shows available ETAs. Tap the notification to return to the timeline. Tracking ends on detected arrival or manual stop, subject to Android background limits.

Choose **Arrival alert · Choose stop** for a one-time notification when a reporting MTC bus is predicted within five minutes. Android keeps the watch active in the background for up to 90 minutes.

The separate **SmartBus drivers** option supports volunteer GPS sharing, stop ETAs and background proximity alerts. [Search, tracking and privacy](smartbus-ai/docs/pair.md).

## Deploy the separate fleet API

[Deploy to Render](https://render.com/deploy?repo=https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System) using the [Blueprint](render.yaml). Review the two free plans before applying. See [phone setup](smartbus-ai/docs/render.md) for verification, credentials and limits.

## Earlier Android test builds

[Download SmartBus Lite 1.4](smartbus-ai/releases/SmartBus-Lite.apk) for [on-board GPS](smartbus-ai/docs/screenshots/ride.png) and [boarding alerts](smartbus-ai/docs/screenshots/boarding.png) with an offline trip preview. [Search screen](smartbus-ai/docs/screenshots/quick.png) · [Stop timeline](smartbus-ai/docs/screenshots/stops.png)

[View SmartBus Lite screenshots](smartbus-ai/docs/screenshots/overview.png) · [HTTPS setup](smartbus-ai/docs/operations.md#public-https-deployment)

[Download the native ARM64 APK archive](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52782008736/artifacts/18255191833) while signed in to GitHub. Extract app-release.apk and install on an ARM64 Android phone. This test-signed build works without Metro. Enter your operator’s trusted HTTPS server origin on first launch. The native map requires a Maps key at build time. The [operator guide](smartbus-ai/docs/operations.md) covers configuration, signing and rebuilding after the artifact expires.

[SmartBus Lite APK](smartbus-ai/releases/SmartBus-Lite.apk) bundles the web interface and supports foreground location only. Neither package includes a backend.


Chennai bus tracking and passenger crowd monitoring. This is a runnable development release. It starts with an empty fleet. The project has no official MTC affiliation and ships no live feed, passenger records, credentials or model weights.

## Start locally

Run these commands from the repository root on Linux with Docker Compose v2 and OpenSSL. Use a fresh clone. Preserve any existing .env file.

```sh
cd smartbus-ai
umask 077
if [ ! -e .env ]; then
  printf 'JWT_SECRET=%s\nADMIN_PASSWORD=%s\nPOSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" > .env
fi
docker compose up -d --build
docker compose ps
curl -f http://127.0.0.1:8080/api/v1/buses/live
```

Open port 8080 locally once the API is ready. Use **Sign in** with username **admin** and the first-run ADMIN_PASSWORD from your private .env. Changing the environment variable after initialization does not rotate an existing password. Keep this file private. On a managed Linux network with a trusted host CA, use `docker compose -f docker-compose.yml -f infrastructure/ca.yml up -d --build` to mount that trust bundle during the build. Stop with `docker compose down`. Keep the named volumes.

The web client, [OpenAPI schema](smartbus-ai/docs/openapi.json) and interactive /docs share one origin. Nginx serves the React build and forwards /api and /ws. The local port binds to loopback. Configure a trusted HTTPS reverse proxy with WebSocket upgrades before connecting other devices. This stack is for development and requires hardening before public deployment.

## Demonstrate a real trip

1. In Operations create a driver with a unique username and a password of at least ten characters. Create a route with at least two verified stops in travel order, one per line in the form `name,latitude,longitude`. Use separate routes for each direction. Register a bus with its actual capacity, driver and route.
2. Sign in as that driver in another browser. Start a trip and share GPS while stationary or have an assistant operate the device. Browser tracking requires a secure context and the tab to remain open. Allow location access. The web client sends km/h and UTC epoch seconds. The Android client also supports background tracking.
3. Calibrate the observed onboard count. For automated updates follow the [device guide](smartbus-ai/docs/operations.md). With no count for 90 seconds the displayed count becomes unavailable. Stop and recalibrate if the camera disconnects or misses crossings.
4. In Explore search by route, vehicle or stop. Open a service to follow the marker. Plan a trip using location permission and an exact destination stop name. Results require a reachable boarding point within 1.5 km, current GPS and usable arrival estimates. If no suitable bus exists the list is empty. Sign in to save buses or whole routes. Your profile controls maximum walking distance, transfers, accessibility, theme and service notifications.
5. Review alerts and demand in Operations. End the trip from the driver screen. For an automated demonstration without hardware use the isolated map test below.

## Continuing from the first release

Back up the database before upgrading. Rebuild Compose or run `alembic upgrade head` for a local install. Existing sessions require a new login. The new operations migration preserves prior trips. Historical trips without a recorded route inherit the current bus route during this upgrade.

See the [operator guide](smartbus-ai/docs/operations.md) for the optional Mosquitto, camera, bridge, training and GTFS profiles. Review the [security findings](smartbus-ai/docs/verification.md) before deploying Android.

## Development and tests

From smartbus-ai use Python 3.12 on Linux x86-64, Node 22.13+ or 24.3+, npm, OpenSSL and Chromium. The lock includes CPU ML packages and camera dependencies. Install libgomp and OpenCV system dependencies such as libGL where needed.

```sh
./scripts/setup.sh
. .venv/bin/activate
set -a
. ./.env
set +a
alembic upgrade head
uvicorn backend.app.main:app
```

In a second shell run `cd smartbus-ai/frontend && npm run dev`. The Vite proxy uses port 8000. The local SQLite database is independent of Docker PostgreSQL. Use Alembic before first startup and on updates. The test suite selects a temporary database.

```sh
# From smartbus-ai with the virtual environment activated
python -m pytest -q backend/tests
(cd frontend && npm run lint && npm run build)
python -m pip install playwright==1.62.0
# Set CHROMIUM if your browser is outside /usr/bin/chromium
python scripts/map_test.py
./scripts/check_android.sh
python scripts/mqtt_test.py
# With ADMIN_PASSWORD exported and Compose running
BASE_URL=http://127.0.0.1:8080 python scripts/browser_test.py
```

## Implementation checklist

| Module | Implemented | Field requirements and limits |
| --- | --- | --- |
| GPS | Web and Android telemetry, TLS MQTT bridge, configurable GTFS-RT, trip history, map and 3-second socket snapshots, stale GPS and deviation detection | Verify actual vehicles, clocks, route geometry and feeds. Progress projects onto consecutive stop segments and assumes one-way routes without loops. |
| Passenger counts | Local YOLOX ONNX decoder, ByteTrack, per-door line crossing, authenticated aggregate events, calibration and capacity alerts | Supply approved weights and authorized cameras. Validate occlusion, direction, missed crossings and duplicate tracks. |
| Arrival estimates | XGBoost training, provider fallback, then labeled stop-distance and recent-speed estimate | No local trained model. Baseline uses straight segments between stops. OSRM helper is separate. |
| Crowd forecasting | LightGBM stop and 15/30 minute training, model registry and review, forecast fields | Requires completed measured trips and independent validation. No accuracy claims. |
| Recommendations and fleet | Direct and one-transfer ranking, accessibility, favorites, inbox, assignments, schedules, device health, audit logs and demand charts | Field validation, multi-transfer planning and larger-scale historical reporting remain open. |

See [operations and hardware](smartbus-ai/docs/operations.md), [architecture diagrams](smartbus-ai/docs/architecture.md) and [verification report](smartbus-ai/docs/verification.md). The Expo SDK 58 mobile project passed a clean lockfile install and npm audit with zero reported vulnerabilities. Run the Android checks above when dependencies change. The single Expo app switches between passenger and driver experiences. Administration is web-based.
