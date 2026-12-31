# Render phone test

1. Sign in to Render and [open the Blueprint](https://render.com/deploy?repo=https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System). If prompted, connect the GitHub repository and use main with the root render.yaml.
2. Check the proposed resources and pricing. The Blueprint requests a free Docker service and a free PostgreSQL 16 database in Singapore. If unavailable, stop before selecting any paid plan. Apply once and wait for the web service to show Live.
3. Copy the HTTPS origin shown on the **smartbus-api** service page. Render assigns the final hostname. Open that address followed by `/healthz` and check for `{"status":"ready"}`. Then open `/api/v1/buses/live`. An empty array is a valid response for a new fleet. The root URL alone may show a 404 because this deployment serves the API only.
4. In either APK enter only the copied origin, including https:// and with no path. If a free service has gone idle, open the health URL and wait before retrying in the app. Register a passenger account for testing.
5. For administration, use the Lite APK with username `admin` and the generated ADMIN_PASSWORD from the web service's Environment page. Keep it private. The first startup stores a hash in PostgreSQL. Changing the variable later does not rotate an existing password. Create a driver, route and bus before testing driver GPS. Use a test fleet and consented data only.

For an independent connection check, run `python scripts/check_https.py "$ORIGIN"` from smartbus-ai with the project environment active and ORIGIN set to the copied address. This checks HTTPS and secure WebSocket data without creating records.

Free databases can expire and free web instances sleep. The service uses one process, in-memory throttling and ephemeral model storage. Keep backups and avoid training large models here. A production deployment needs persistent storage, monitoring and capacity planning. Automatic Git deploys are off. Use Manual Deploy after reviewing updates.
