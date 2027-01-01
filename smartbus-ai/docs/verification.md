# Verification report

Checks executed in the Linux cloud workspace. Only automated tests used synthetic records. No model was activated and no demonstration buses were inserted into operational storage.

| Check | Observed result |
| --- | --- |
| Python dependency check | pip check passed |
| Pytest | 17 passed. Additional coverage includes queue persistence across restarts, replay rejection, model error thresholds, camera faults, scoped device health reports, rate-limited feeds and trip-update fallback. A separate two-door scenario checked incomplete counts, predicted capacity warnings, measured outcomes and loss of one camera. Other cases cover route and fleet revisions, one-transfer timing, schedule conflicts, outages, alert privacy, JWT separation, retention, missing weights and raw synthetic detections with ByteTrack. Crowd thresholds, trip and role workflow, wrong vehicle and sensor rejection, freshness, duplicate and negative count checks, WebSocket, ranking, provider ETA, gate direction, empty detector output, GTFS filtering and training round trip. One Starlette deprecation warning. |
| React | ESLint and Vite production build passed. Large bundle warning. |
| Android | Expo SDK 58 prebuild and Android export passed. No APK install or physical GPS validation. |
| Database | SQLite migration upgrade and downgrade exercised. PostgreSQL reached revision 31aac9ff8a8d. A disposable PostGIS instance passed downgrade, re-upgrade and the fleet supervision scenario. PostGIS 3.5 reported. |
| Deployment | Docker Compose built and started via infrastructure/ca.yml after a certificate failure on the default build. Nginx served the empty fleet API and Valkey returned PONG. |
| Playwright | Admin authentication, socket connection, dashboard, navigation and search passed on Vite and Compose. Separate disposable SQLite API and built frontend passed the live marker, occupancy, progress and trip closure test. Also verified admin audit and report rendering, CSV download, browser print action, PDF generation, dark theme, private driver issue submission, route favorites and the map layout at 390 px. External tiles blocked by the test. |
| Computer vision | CPU libraries imported. The CPU camera container built and imported its dependencies. Mock raw output and synthetic tracking and crossing tests passed. No camera, approved weights or ground truth. |
| External feeds | Reclaim documentation returned HTTP 403. No feed terms or live endpoint schemas verified. |

## Additional checks

- Both queue tests passed for Android GPS queue isolation, expiry, network failure and recovery. Android export was repeated after a clean dependency install.
- A temporary Mosquitto broker accepted TLS publishes for GPS, heartbeat and alert topics and rejected both the wrong sensor and a different bus. The password utility warned about temporary file ownership. Use deployment-specific permissions for the production broker.
- All four training targets returned insufficient data with zero operational rows. The retention dry run reported zero eligible records. No operational history was purged.
- The web and mobile npm audits both returned zero vulnerabilities. Python pip check verified dependency consistency only.

## Android security verification

A fresh mobile audit reproduced 10 affected dependency entries (5 high and 5 moderate). Expo SDK 58.1.5, React Native 0.88.2, React 19.3 and aligned Expo modules removed the old dependency chains. The last three findings shared a minimatch dependency under @expo/fingerprint. A scoped override pins that dependency to 11.0.31. Reassess the override on future Expo upgrades.

After npm ci, the full npm audit reported zero vulnerabilities. npm ls, both mobile queue tests, HTTPS origin validation, Android fingerprint generation, Expo native prebuild and Hermes export passed. The generated manifest contains removal directives for audio recording, external storage read/write and overlay permissions. The network proxy blocked the online Expo version endpoint, so the dependency check used Expo's bundled SDK compatibility data. The audit itself ran online. These checks cover the npm dependency tree and selected build behavior. They do not certify native dependencies or replace testing on a device.

### Native build verification

The cloud proxy blocks repo.reactnative.dev. [GitHub Actions run 52782008736](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52782008736) built and verified the [native ARM64 APK archive](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52782008736/artifacts/18255191833) from 7e820f8. The Expo SDK 58 integration requires compatible Worklets and Reanimated versions, pinned to 0.13.3 and 4.7.1. The workflow checked the APK signature, alignment, launcher, package, ABI, permissions, release flag, ZIP integrity and bundled JS before upload.

GitHub reports archive SHA-256 `90129dfc081b8b70c70808ea903b0f4deebc7e2fa87113875927eed8af136d0b`. The workspace could not download the artifact from blob storage for a second verification. The separate Lite APK passed local signing and archive checks. Browser tests exercised its bundled assets at 390 × 850 against Compose. Neither build was installed on hardware or an emulator.

## Evaluation status

No genuine historical fleet dataset was available. No field MAE, RMSE, detection mAP, recall, precision, tracking or count accuracy is reported. Synthetic inputs only validate mechanics. Before use, obtain authorized weights and consent, benchmark day and night door crossings against manually audited totals, measure per-door error, review route-level held-out errors and verify model stability after deployment.

## Open scope

This development release does not satisfy full field acceptance. Physical Android background tracking, camera calibration, ESP32 compilation and real device authorization, external data sources and TLS termination require validation. Further work includes device-side buffering before broker delivery, multi-transfer routing, push delivery, expanded historical analysis, field validation of drift thresholds and deployment load testing. Drivers are role-based users. Aggregate count rows include event deltas and predictions share one table. This schema consolidates some entities from the original brief. The generated API schema describes available routes. The WebSocket feeds are /ws/buses/live, /ws/buses/{id}, /ws/routes/{id} and /ws/admin/alerts. Send the admin JWT as the first text frame for alerts.

## Lite 1.1 and HTTPS

The [phone-sized screenshots](screenshots/overview.png) use an isolated SQLite test trip and Chromium at 412 × 900. The passenger capture shows the service details below the map. The APK assets matched the tested web build byte for byte. The dashboard now groups route deviations, GPS outages and overdue arrivals and departures by total and open alerts. The HTTPS overlay passed a local Caddy certificate check with an explicit test CA, a live fleet request and a secure WebSocket snapshot. External reachability and Android device installation remain unverified.

## SmartBus Live 3.0 field-test release

- [Android 15 workflow](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52920919561) passed with an isolated directory and two package IDs on one emulator. The driver entered an ordered route. The passenger found it by number and, after restarting, by intermediate and destination stop. The test pinned the passenger position, returned to Home and checked Android's notification list for the nearby alert. Permissions were pre-granted. No physical phones were connected.
- [Online relay workflow](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52919037034) passed synthetic discovery, signature, freshness, route direction, separate vehicle identity and distance threshold tests. Production advertisements were excluded from these tests.
- Separate fleet stack checks passed 19 backend tests, PostGIS migrations and operations scenario, TLS MQTT authorization, local HTTPS and secure live socket, frontend lint, production build, browser GPS/map and trip lifecycle, Lite search tests, three Expo tests, prebuild and Android bundle export. Both npm audits reported zero vulnerabilities.
- The public phone directory does not provision authorized fleet records or provide camera occupancy, trained estimates or historical predictions. Fleet deployment, physical driver devices, consented camera hardware and representative measured trips remain necessary for full project acceptance. The README tracks the five modules and their field dependencies.

## SmartBus Live 4.0 map release

The [Android 15 test](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52941173080) used two isolated app IDs on one emulator, a synthetic three-stop route with exact coordinates and a simulated GPS fix. It verified the route review, searches, GPS display, embedded Follow bus control, final stop row and notification after pressing Home. The [relay test](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52941176734) checked signed stop coordinates, ETA arithmetic, passed stops, stopped and off-route handling and network delivery.

Run `python android-pair/test/map_test.py` from smartbus-ai to exercise the APK's packaged Leaflet interface in Chromium. The test runs without external tiles and checks tap-to-place, the stop markers, animation between fixes, stale marker state and stop focus. Road tiles, geocoder quality, real vehicle movement, ETA accuracy and notifications on physical phones remain field checks.

## SmartBus Live 5.0 Chennai integration

The [mobile-sized Chromium test](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53002272028) loaded 21G working 115, counted 19 provider reports, opened a bus and opened High Court stop arrivals. This is a point-in-time coverage check. It does not independently validate GPS positions. No physical bus ride was tested.

From android-pair, run the catalogue test and the APK map test with JDK 17, Python Playwright and Chromium installed.

```sh
classes=$(mktemp -d)
javac -d "$classes" Chennai.java DistanceCalculator.java PolylineDecoder.java test/CatalogTest.java
java -ea -cp "$classes" org.smartbus.chennai.lite.CatalogTest
python3 test/map_test.py
```

All 3,930 patterns resolved to geometry. Tests covered 3,724 shapes, directional intermediate stop queries, 21G distance, preview road display, the pin editor, tracking and stale markers.

The [Android 15 emulator run](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53002447564) passed number and stop searches, opened the hosted map activity and checked the existing SmartBus paired trip with synthetic GPS and background notification on two isolated app installations. Hosted page contents were tested separately in Chromium.

## SmartBus Live 5.1 MTC alerts

The [Android 15 emulator test](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53004126986) selected High Court on 21G, left the app and checked background processing of the live map feed. A disposable second app received a timed forecast changing from 330 to 290 seconds and posted the nearby notification in the background. The test fixture is excluded from the distributed APK. The [live provider check](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53003331722) confirmed format 2 and the first two stops on working 115.

ArrivalTest passed with org.json 20250517 and Java assertions enabled. Catalogue, paired-trip logic and APK map regression checks passed. No physical phone, real-world boarding, swipe-away or extended idle-mode test was performed.

## SmartBus Live 5.2 vehicle tracking

The [Android 15 emulator run](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53009554854) selected T222 from two simulated buses in a disposable app, pressed Home and checked the notification for that ID, Island Ground position, High Court next stop and five-minute estimate. The live background feed, timed stop alert and paired trip also passed. The [live integration check](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53009663616) exercised the Java formatter with 58 real vehicle reports with upcoming predictions in the selected route sample. No physical phone, extended idle or swipe-away test was performed.

## SmartBus 5.3 destination tracking

The [Android 15 run](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53103701028) verified stop selection, the timeline, GPS and ETA notifications, background arrival and automatic service shutdown using a controlled vehicle. It also parsed live MTC data. The [provider test](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53012111702) processed 77 sampled vehicles with upcoming predictions. TimelineTest advanced 100 simulated minutes. No physical phone ride or 100-minute wall-clock endurance test was performed.

The [walkthrough](SmartBus-21G.mp4) uses Android 15 emulator captures from the disposable recording build with synthetic vehicle IDs and accelerated positions on an actual 21G stop sequence. The released APK uses the provider feed.

## Live route 51 demonstration

[Watch the real GPS demo](SmartBus-live.mp4). The [Android 15 recording job](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53109282946) used a disposable build with automatic vehicle selection and a combined map and timeline. The application fetched the live MTC feed via [reclaim.city](https://reclaim.city). Vehicle J0922 reported near Selaiyur at 13:36:53 IST and at Mahalakshmi Nagar at 13:40:03 IST. The edited clip uses two time-separated map positions and the Android notification panel. There are no generated intermediate GPS positions. Arrival is inferred by the app from GPS. The recording was made on an emulator, without an on-board observer. The previously published 5.3 APK has separate timeline and map views.

## SmartBus 6.0

- [Android 15 paired run](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53140744015) passed. A driver marked Central passed and Museum skipped. The second installation discovered one fleet vehicle and displayed Museum as skipped. Also checked live MTC parsing, background alerts, automatic arrival stop and route discovery. Controlled GPS and prediction fixtures were limited to the test environment.
- [Browser guest link](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53140508404) opened the public versioned viewer through its external content notice. Chromium verified a signed test update from a Java publisher using secure WebSockets and showed one marker. [Relay integration](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/53140390224) passed.
- Local tests passed for fleet marker updates and removal, #115 and single-stop search, shift metadata, manual status and reset, ETA and timeline. Backend pytest passed 19 tests with a Starlette deprecation warning. Mobile queue and origin tests passed 3 tests. Frontend lint, production build and Playwright administrator login, shift buttons and search passed. Vite reported a large bundle warning.
- Physical devices, passenger backup handoff, shift reversal and the obstruction notification were not field-tested. Active campus GPS is public, distinct from the operator backend. An authorized camera and historical observations are still required to validate live counting and prediction accuracy.
