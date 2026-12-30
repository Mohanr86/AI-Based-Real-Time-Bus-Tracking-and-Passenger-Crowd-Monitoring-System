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

- Both Node tests passed for Android GPS queue isolation, expiry, network failure and recovery. Android export was repeated after a clean dependency install.
- A temporary Mosquitto broker accepted TLS publishes for GPS, heartbeat and alert topics and rejected both the wrong sensor and a different bus. The password utility warned about temporary file ownership. Use deployment-specific permissions for the production broker.
- All four training targets returned insufficient data with zero operational rows. The retention dry run reported zero eligible records. No operational history was purged.
- The web and mobile npm audits both returned zero vulnerabilities. Python pip check verified dependency consistency only.

## Android security verification

A fresh mobile audit reproduced 10 affected dependency entries (5 high and 5 moderate). Expo SDK 58.1.5, React Native 0.88.2, React 19.3 and aligned Expo modules removed the old dependency chains. The last three findings shared a minimatch dependency under @expo/fingerprint. A scoped override pins that dependency to 11.0.31. Reassess the override on future Expo upgrades.

After npm ci, the full npm audit reported zero vulnerabilities. npm ls, both mobile queue tests, Android fingerprint generation, Expo native prebuild and Hermes export passed. The generated manifest contains removal directives for audio recording, external storage read/write and overlay permissions. The network proxy blocked the online Expo version endpoint, so the dependency check used Expo's bundled SDK compatibility data. The audit itself ran online. These checks cover the npm dependency tree and selected build behavior. They do not certify native dependencies or replace testing on a device.

### Native build boundary

With SDK platform 37.0, the NDK and CMake installed, Gradle compiled the Expo and React Native build plugins. Debug APK assembly for arm64-v8a stopped during dependency resolution. Maven Central redirects react-android-0.88.2-debug.aar to repo.reactnative.dev, which returned HTTP 403 through the cloud proxy. Allow that domain for the native build and run npm run android on a connected development machine. No installable APK or device runtime is claimed.

## Evaluation status

No genuine historical fleet dataset was available. No field MAE, RMSE, detection mAP, recall, precision, tracking or count accuracy is reported. Synthetic inputs only validate mechanics. Before use, obtain authorized weights and consent, benchmark day and night door crossings against manually audited totals, measure per-door error, review route-level held-out errors and verify model stability after deployment.

## Open scope

This development release does not satisfy full field acceptance. Physical Android background tracking, camera calibration, ESP32 compilation and real device authorization, external data sources and TLS termination require validation. Further work includes device-side buffering before broker delivery, multi-transfer routing, push delivery, expanded historical analysis, field validation of drift thresholds and deployment load testing. Drivers are role-based users. Aggregate count rows include event deltas and predictions share one table. This schema consolidates some entities from the original brief. The generated API schema describes available routes. The WebSocket feeds are /ws/buses/live, /ws/buses/{id}, /ws/routes/{id} and /ws/admin/alerts. Send the admin JWT as the first text frame for alerts.
