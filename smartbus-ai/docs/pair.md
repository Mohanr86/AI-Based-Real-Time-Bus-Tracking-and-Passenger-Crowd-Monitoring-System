# SmartBus Live · Android 4.0

[Download the test APK](../releases/SmartBus-Pair.apk) on both phones. It updates SmartBus 3.0, Pair 2.0 and the old Lite package. Version 4 uses a new route format with signed coordinates. Both devices must use the new version. Android 7 or later, internet, precise GPS, automatic time and notification permission are required. This is a stand-alone field test of buses using SmartBus. The app has no official transit feed.

## Driver

1. Park safely and select Driver. Enter the bus number and the first and last stops. Optionally add intermediate names in travel order, separated by commas. Use 2–16 stops total.
   Select **Review stop pins**. Choose each stop from the list above the map. Tap the map to place its pin, or use **Find selected stop** for an Android geocoder suggestion around Chennai. Check every suggested point and tap again to correct it. Locations can also be entered with the stop name using `Name@latitude:longitude`. Make sure the pins follow the road in travel order. Use distinct adjacent pins, including enough intermediate stops to describe bends.
2. Start only if you are authorized to publish this bus's position. **Anyone can view the route, GPS location and speed during public sharing.** Never start at a private address. No passenger invitation is needed.
3. Choose Share GPS publicly. Grant location while using the app and allow notifications. Wait for GPS sharing active. A fresh sensor fix is required for discovery.
4. Stop sharing when off duty from the app or notification. The service also ends after two hours. Do not interact with the phone while driving.

## Passenger

1. Search by bus number, or enter both From and To. A number plus two stops narrows the results further. The search ignores case, accepts partial names and requires the destination to follow the boarding stop. Use Swap stops for the return trip. Only drivers actively sharing through this version appear.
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
