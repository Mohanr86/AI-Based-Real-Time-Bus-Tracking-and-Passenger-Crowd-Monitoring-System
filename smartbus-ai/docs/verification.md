# Verification report

Checks executed in the Linux cloud workspace. Only automated tests used synthetic records. No model was activated and no demonstration buses were inserted into operational storage.

| Check | Observed result |
| --- | --- |
| Python dependency check | pip check passed |
| Pytest | 13 passed. Updated cases cover route and fleet revisions, one-transfer timing, schedule conflicts, outages, alert privacy, JWT separation, retention, missing weights and raw synthetic detections with ByteTrack. Crowd thresholds, trip and role workflow, wrong vehicle and sensor rejection, freshness, duplicate and negative count checks, WebSocket, ranking, provider ETA, gate direction, empty detector output, GTFS filtering and training round trip. One Starlette deprecation warning. |
| React | ESLint and Vite production build passed. Large bundle warning. |
| Android | Expo SDK 54 Android export passed. No APK install or physical GPS validation. |
| Database | SQLite migration upgrade and downgrade exercised. PostgreSQL reached revision 31aac9ff8a8d. A disposable PostGIS instance passed downgrade, re-upgrade and the fleet supervision scenario. PostGIS 3.5 reported. |
| Deployment | Docker Compose built and started via infrastructure/ca.yml after a certificate failure on the default build. Nginx served the empty fleet API and Valkey returned PONG. |
| Playwright | Admin authentication, socket connection, dashboard, navigation and search passed on Vite and Compose. Separate disposable SQLite API and built frontend passed the live marker, occupancy, progress and trip closure test. Also verified admin audit and report rendering, CSV download, browser print action, PDF generation, dark theme, private driver issue submission, route favorites and the map layout at 390 px. External tiles blocked by the test. |
| Computer vision | CPU libraries imported. The CPU camera container built and imported its dependencies. Mock raw output and synthetic tracking and crossing tests passed. No camera, approved weights or ground truth. |
| External feeds | Reclaim documentation returned HTTP 403. No feed terms or live endpoint schemas verified. |

## Additional checks

- Both Node tests passed for Android GPS queue isolation, expiry, network failure and recovery. Android export was repeated after a clean dependency install.
- A temporary Mosquitto broker accepted a TLS publish on an allowed topic and rejected a different bus. The password utility warned about temporary file ownership. Use deployment-specific permissions for the production broker.
- All four training targets returned insufficient data with zero operational rows. The retention dry run reported zero eligible records. No operational history was purged.
- Web npm audit reported zero findings. The mobile audit reported 10 findings, five high and five moderate, after compatible updates. These include Expo tooling, route decoding, image handling, glob matching and archive packages. Treat mobile release as blocked pending SDK-compatible remediation and native regression tests. No forced SDK downgrade or incompatible module override was applied. Python pip check verified dependency consistency only.

## Evaluation status

No genuine historical fleet dataset was available. No field MAE, RMSE, detection mAP, recall, precision, tracking or count accuracy is reported. Synthetic inputs only validate mechanics. Before use, obtain authorized weights and consent, benchmark day and night door crossings against manually audited totals, measure per-door error, review route-level held-out errors and verify model stability after deployment.

## Open scope

This development release does not satisfy full field acceptance. Physical Android background tracking, camera calibration, ESP32 compilation and real device authorization, external data sources and TLS termination require validation. Further work includes durable sensor replay, dedicated MQTT heartbeat and alert topics, multi-transfer routing, push delivery, expanded historical analysis, drift monitoring and deployment load testing. Drivers are role-based users. Aggregate count rows include event deltas and predictions share one table. This schema consolidates some entities from the original brief. The generated API schema describes available routes. The WebSocket feeds are /ws/buses/live, /ws/buses/{id}, /ws/routes/{id} and /ws/admin/alerts. Send the admin JWT as the first text frame for alerts.
