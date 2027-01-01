# SmartBus Live · Android 6.0

[Download the test APK](../releases/SmartBus-Pair.apk) on Android 7 or newer. It updates SmartBus 5.4 in place.

## Chennai MTC

Enter one stop in either stop field or use **Browse Chennai stops** to list services at a stop. Type a working code such as `#115` into Bus number to select that exact route variant. In a live timeline choose **Share** to send the selected vehicle’s public provider link. Route details can share the route number, which includes multiple variants.

1. Enter **21G**, or enter **Island Ground** and **Kilambakkam** under From and To. Select **Search Chennai MTC**. The local catalogue supports exact numbers and partial stop names on a single route, in travel order.
2. Choose the direction using the destination, via stop and stop count. The numbered route preview is static. Tap a stop below it to check live arrivals near that pin.
3. Choose **Live route map** and select a bus under **Live on this route**. Check its destination, service status and last update. The provider can show both directions, estimated positions, parked vehicles or no reports. Use **Browser** if the Android WebView lacks WebGL or the map fails to load.

The APK includes an offline snapshot of 1,121 numbers, 3,930 stop patterns and 5,438 stops. It does not require a cooperating driver, a server address, GPS permission or a trip code for MTC. Search stays on the phone. Preview tiles contact OpenStreetMap. Opening the hosted map sends the route and variant or public stop coordinates to maps.reclaim.city. An internet connection is required for tiles and live information. This community integration is independent of MTC.

### Follow one live vehicle

Select **Choose live bus** on the route details screen. Check the vehicle ID, last reported location and next predicted stop. Select the ID, pick your destination and tap **Follow bus**. Allow notifications. Starting another MTC watch replaces this one.

The map and timeline share one screen and use the same GPS reports. The live timeline lists every stop in order. The marker moves between reported positions projected onto the stop sequence. **Find bus** brings it back into view. ETA times use Chennai time. An ≈ marks an estimate interpolated between two predictions by stop order. A dash means no reliable estimate is available. **Live map** opens the hosted map and sends the vehicle ID to maps.reclaim.city.

Tap the ongoing notification to return to the timeline. The watch checks about every 30 seconds, including when the app is in the background. You get a five-minute alert if the provider supplies a prediction, then an arrival notification when the selected bus reports within 85 metres of your destination or consecutive fixes indicate it crossed the stop. Tracking ends at that point. This measures the bus’s progress, not the rider’s phone.

Selected buses have no 90-minute timer. Missing GPS, a change of route or a skipped stop can prevent arrival detection. Stop manually with **Stop** on the timeline or **Stop alert** in notifications if the feed disappears. Keeping a watch running consumes battery and mobile data. Android can end the service through battery restrictions, foreground service time limits, force stop or reboot. On Android 15 and later the data sync service has a shared six-hour background budget in a 24-hour window. Reopen the app and select the bus again if interrupted.

### Background MTC arrival alert for any bus on the selected variant

On the route details screen, tap **Arrival alert · Choose stop**, select the stop in your direction of travel and tap **Start alert**. Allow notifications. You can leave the app, dismiss it from Recents or lock the phone. The ongoing notification shows the latest estimate or indicates that predictions are unavailable. Use **Stop alert** to cancel. A new MTC watch replaces the previous one.

The watch runs for up to 90 minutes. It checks Reclaim Chennai’s live map data every 30 seconds, using mobile data and battery. Stop matching happens on the phone using the provider’s current stop list. The first fresh prediction within five minutes for this route variant triggers a single notification and ends the watch. The clock is based on provider ETA and GPS time. It does not measure your distance from a vehicle. Some buses lack predictions. Connectivity loss, battery restrictions, muted notifications or an inaccurate phone clock can delay or prevent an alert. Android Force stop, stopping the active app through system controls, process termination and reboot end the watch. Start a new alert afterward.

### Data and code

MTC / CUMTA via Chennai One and [Reclaim Chennai](https://reclaim.city). See [source revisions and licenses](../android-pair/assets/NOTICE.txt). The derived route database uses ODbL. From android-pair, download the pinned archive at SOURCE in import_chennai.py and run `python3 import_chennai.py mtc-bus.zip` to reproduce the two TSV files. To refresh, review the upstream schema, revision, digest and catalogue tests before rebuilding. The APK uses a Java adaptation of OneBusAway Android’s polyline decoder for road shapes and Traccar’s coordinate distance method for road length.

## SmartBus driver trips

Both devices should install this APK. Public sharing requires precise GPS, internet and automatic time. Enable notifications for arrival alerts.

## Campus and company fleets

Update both devices to 6.0 before testing. Earlier clients cannot read the new signed driver updates. The app still accepts legacy driver packets without fleet positions. In **Driver · Start a trip**, tap the route code button and choose a morning or evening shift and fleet type. A blank code defaults to the bus number. Route names and GPS are public. Never publish sensitive school stops, personal addresses or passenger identities. For private operations use an authenticated deployment.

While parked, select a stop and press **Mark passed** or **Skip stop**. The picker advances, so reselect the affected stop before pressing **Undo**. **Report obstruction** pauses passenger ETAs and broadcasts a warning on fresh signed fixes. The default five-minute auto-clear can be disabled. **Reset stop updates** clears manual flags on this trip. **End shift** stops the previous public trip. Review the next shift, optionally reverse the stops, and explicitly restart sharing. That creates a new key and link and clears old statuses. The old listing expires automatically.

Use **Live fleet map** for public driver positions, shift filters and fleet types. The map shows at most 100 active signed listings. It is not an authenticated operator console. The separate administrator web dashboard uses registered fleet telemetry and splits active trips at noon Chennai time. Shift changes filter the live display without erasing historical records.

## Sharing and backup

A driver or follower can select **Share live link** and choose a recipient. The browser may show an external content notice. Choose **Open the page**. The viewer receives the bus number and public key in the URL fragment, verifies the driver’s GPS updates, and hides stale markers after 45 seconds. It requires modern browser Web Crypto and secure WebSockets to broker.emqx.io on port 8084. The static site is distributed by rawcdn.githack.com from the pinned gh-pages revision. Updating the viewer requires publishing its new revision and updating Share.java.

If driver GPS fails, an authorized passenger already following on board can select **On board · GPS backup**. This ends following and presents a second confirmation. Only **Share my GPS publicly** enables transmission. This starts a separate passenger-labelled trip. Share the new link or search again. Stop sharing before getting off. The original driver’s link is never reassigned. The passenger’s initial private boarding point is not transmitted.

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
