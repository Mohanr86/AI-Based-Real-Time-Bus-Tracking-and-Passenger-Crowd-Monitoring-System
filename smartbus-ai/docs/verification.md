# Verification report

Checks executed in the Linux cloud workspace. Only automated tests used synthetic records. No model was activated and no demonstration buses were inserted into operational storage.

| Check | Observed result |
| --- | --- |
| Python dependency check | pip check passed |
| Pytest | 6 passed. Crowd thresholds, trip and role workflow, wrong vehicle and sensor rejection, freshness, duplicate and negative count checks, WebSocket, ranking, provider ETA, gate direction, empty detector output, GTFS filtering and training round trip. One Starlette deprecation warning. |
| React | ESLint and Vite production build passed. Large bundle warning. |
| Android | Expo SDK 54 Android export passed. No APK install or physical GPS validation. |
| Database | SQLite migration upgrade and downgrade exercised. PostgreSQL reached revision provider. PostGIS 3.5 reported. |
| Deployment | Docker Compose built and started via infrastructure/ca.yml after a certificate failure on the default build. Nginx served the empty fleet API and Valkey returned PONG. |
| Playwright | Admin authentication, socket connection, dashboard, navigation and search passed on Vite and Compose. Separate disposable SQLite API and built frontend passed the live marker, occupancy, progress and trip closure test. External tiles blocked by the test. |
| Computer vision | CPU libraries imported. Mock raw output and synthetic crossing tests passed. No camera, approved weights or ground truth. |
| External feeds | Reclaim documentation returned HTTP 403. No feed terms or live endpoint schemas verified. |

## Evaluation status

No genuine historical fleet dataset was available. No field MAE, RMSE, detection mAP, recall, precision, tracking or count accuracy is reported. Synthetic inputs only validate mechanics. Before use, obtain authorized weights and consent, benchmark day and night door crossings against manually audited totals, measure per-door error, review route-level held-out errors and verify model stability after deployment.

## Open scope

This development release does not satisfy full field acceptance. Physical Android background tracking, camera calibration, ESP32 compilation and broker authorization, external data sources and TLS termination require validation. Further work includes resilient offline delivery, device health and audit history, server-side notifications and preferences, transfer routing, expanded analytics, model drift checks and deployment load testing. Drivers are role-based users. Aggregate count rows include event deltas and predictions share one table. This schema consolidates some entities from the original brief. The generated API schema describes available routes. The WebSocket feeds are /ws/buses/live, /ws/buses/{id}, /ws/routes/{id} and /ws/admin/alerts. Send the admin JWT as the first text frame for alerts.
