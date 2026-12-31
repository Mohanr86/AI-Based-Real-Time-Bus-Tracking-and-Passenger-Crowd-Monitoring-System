# SmartBus Live · Android 5.2

[Download the test APK](../releases/SmartBus-Pair.apk) on Android 7 or newer. It updates SmartBus 5.1 in place.

## Chennai MTC

1. Enter **21G**, or enter **Island Ground** and **Kilambakkam** under From and To. Select **Search Chennai MTC**. The local catalogue supports exact numbers and partial stop names on a single route, in travel order.
2. Choose the direction using the destination, via stop and stop count. The numbered route preview is static. Tap a stop below it to check live arrivals near that pin.
3. Choose **Live route map** and select a bus under **Live on this route**. Check its destination, service status and last update. The provider can show both directions, estimated positions, parked vehicles or no reports. Use **Browser** if the Android WebView lacks WebGL or the map fails to load.

The APK includes an offline snapshot of 1,121 numbers, 3,930 stop patterns and 5,438 stops. It does not require a cooperating driver, a server address, GPS permission or a trip code for MTC. Search stays on the phone. Preview tiles contact OpenStreetMap. Opening the hosted map sends the route and variant or public stop coordinates to maps.reclaim.city. An internet connection is required for tiles and live information. This community integration is independent of MTC.

### Follow one live vehicle

On the route details screen choose **Choose live bus**. Check the vehicle ID, last reported location and next predicted stop. Select the ID and press **Follow bus**. To also receive a five-minute alert for that vehicle, choose **Add stop alert** instead and select a stop. Grant notification permission. A new watch replaces the current MTC watch.

Expand the ongoing notification to see the next predicted stop, arrival time in Chennai time, minutes remaining, nearest stop distance, GPS time and coordinates. The distance is straight-line distance from the last fix to a route stop. Tap the notification to open that bus on the provider’s map. This sends its ID to maps.reclaim.city. Use **Stop alert** to finish tracking.

The watch refreshes about every 30 seconds for up to 90 minutes, including while the screen is locked. A stop alert for a specific vehicle fires once and tracking continues. The app only accepts the selected vehicle ID on the selected route variant, with GPS reports up to three minutes old. Missing predictions or stale GPS are marked unavailable. The next predicted stop may skip stops without estimates. Network access, Android background restrictions and notification settings affect delivery. Force stop and reboot end tracking.

### Background MTC arrival alert for any bus on the selected variant

On the route details screen, tap **Arrival alert · Choose stop**, select the stop in your direction of travel and tap **Start alert**. Allow notifications. You can leave the app, dismiss it from Recents or lock the phone. The ongoing notification shows the latest estimate or indicates that predictions are unavailable. Use **Stop alert** to cancel. A new MTC watch replaces the previous one.

The watch runs for up to 90 minutes. It checks Reclaim Chennai’s live map data every 30 seconds, using mobile data and battery. Stop matching happens on the phone using the provider’s current stop list. The first fresh prediction within five minutes for this route variant triggers a single notification and ends the watch. The clock is based on provider ETA and GPS time. It does not measure your distance from a vehicle. Some buses lack predictions. Connectivity loss, battery restrictions, muted notifications or an inaccurate phone clock can delay or prevent an alert. Android Force stop, stopping the active app through system controls, process termination and reboot end the watch. Start a new alert afterward.

### Data and code

MTC / CUMTA via Chennai One and [Reclaim Chennai](https://reclaim.city). See [source revisions and licenses](../android-pair/assets/NOTICE.txt). The derived route database uses ODbL. From android-pair, download the pinned archive at SOURCE in import_chennai.py and run `python3 import_chennai.py mtc-bus.zip` to reproduce the two TSV files. To refresh, review the upstream schema, revision, digest and catalogue tests before rebuilding. The APK uses a Java adaptation of OneBusAway Android’s polyline decoder for road shapes and Traccar’s coordinate distance method for road length.

## SmartBus driver trips

Both devices should install this APK. Public sharing requires precise GPS, internet and automatic time. Enable notifications for arrival alerts.

## Driver

1. Park safely and select Driver. Enter the bus number and the first and last stops. Optionally add intermediate names in travel order, separated by commas. Use 2–16 stops total.
   Select **Review stop pins**. Choose each stop from the list above the map. Tap the map to place its pin, or use **Find selected stop** for an Android geocoder suggestion around Chennai. Check every suggested point and tap again to correct it. Locations can also be entered with the stop name using `Name@latitude:longitude`. Make sure the pins follow the road in travel order. Use distinct adjacent pins, including enough intermediate stops to describe bends.
2. Start only if you are authorized to publish this bus's position. **Anyone can view the route, GPS location and speed during public sharing.** Never start at a private address. No passenger invitation is needed.
3. Choose Share GPS publicly. Grant location while using the app and allow notifications. Wait for GPS sharing active. A fresh sensor fix is required for discovery.
4. Stop sharing when off duty from the app or notification. The service also ends after two hours. Do not interact with the phone while driving.

## Passenger

1. Choose **Find buses · SmartBus drivers** after filling in the search fields. Search by bus number, or enter both From and To. A number plus two stops narrows the results further. The search ignores case, accepts partial names and requires the destination to follow the boarding stop. Use Swap stops for the return trip. Only drivers actively sharing through this version appear.
2. Wait several seconds for advertisements. Check the direction and intermediate stops. Multiple vehicles may have the same number. The short label identifies a trip in the list and on the driver screen. Routes are self-reported, with no operator identity verification.
3. Select Track bus. While at your boarding point, tap Pin my stop & notify me. The first accurate passenger GPS fix defines the alert point locally. Stop and reselect to pin a different location. Search text stays on the phone.
4. Use **Follow bus** for a moving close-up or **Route** to see every pin. Tap a numbered row to center the map on a stop. The marker moves between measured positions and turns gray on signal loss. OpenStreetMap supplies the background tiles and receives tile requests for the area viewed. Streets may be unavailable if the tile service is blocked. The line connects stops in order and is not road navigation.
   Upcoming rows show the approximate arrival clock time in the passenger phone’s timezone and minutes remaining. Times use recent speed and distance along straight segments. They exclude traffic, dwell time and diversions. The estimate pauses without movement, after signal loss or more than 400 metres from the stop line. Very close stops, loops and routes that double back may be ambiguous. Passed stops are inferred from progress, not confirmed visits.
5. Press Home or lock the phone. The ongoing foreground service can alert once within 1 km and once within 150 m. Starting within 150 m triggers only the nearby alert. Adjacent roads can trigger an alert. These are proximity thresholds, not scheduled arrivals or guarantees. Test from more than 1 km apart to see both alerts. Stop following after boarding.

## Limits and privacy

The public EMQX test broker uses TLS on TCP 8883. It sees connection metadata and public messages. A fresh EC signing key for each driver trip ties subsequent fixes to the selected listing. Signatures cannot establish a driver's real-world identity or prevent another user advertising a similar route. No retained messages are requested. Third parties may record public traffic.

The driver publishes roughly every three seconds with fresh GPS. Listings refresh about every five seconds and expire after 25 seconds without an update. The passenger ignores stale, replayed or invalidly signed locations, and GPS fixes older than 45 seconds or less accurate than 80 metres. A new driver session requires selecting the new listing. Poor GPS, a blocked MQTT port, broker outages, battery restrictions, force-stop or reboot can interrupt tracking.

The test app does not connect public volunteers to the separate authenticated fleet database or camera and prediction pipelines. Use a dedicated broker with operator authentication and fleet authorization for public deployment.

## Build and verification

Use JDK 17, Android SDK platform 37.0 and build tools 37.0.0. Run `android-pair/build.sh` from smartbus-ai. Keep signing material private. Local builds generate a development key if none exists. Check `releases/SmartBus-Pair.apk.sha256` for the published build.

The Two-phone relay check workflow exercises route discovery, ordered stop matching, duplicate rejection, message tampering, separate trip identities and proximity thresholds. The Android paired trip workflow uses an isolated test directory and two app IDs so simulated locations never appear in real search results.
