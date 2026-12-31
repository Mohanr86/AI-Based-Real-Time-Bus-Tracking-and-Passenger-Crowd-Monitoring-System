# SmartBus two-phone field test

[Install the signed test APK](../releases/SmartBus-Pair.apk) on both Android phones (Android 7+). It updates the older Lite package and replaces the sample interface. This build is for a single shared trip. It operates independently of the fleet dashboard and does not use a demonstration feed.

## Pair safely

1. Enable automatic date and time, location and internet on both phones. Stand outdoors for a good GPS fix. Grant precise location while using the app and allow notifications. No always-on location permission is required.
2. While parked, the driver selects Driver and Start sharing GPS. Wait for GPS sharing active. Share the new 24-character code privately with the passenger using a trusted channel. Anyone with the code can see and impersonate that trip. Do not post it publicly.
3. At the boarding point, the passenger chooses Passenger, pastes the code and taps Pin my stop & notify me. Wait for Stop pinned and a fresh distance reading. The first accurate GPS fix stays fixed even if the passenger walks away. Stop and rejoin to choose a new point.
4. Press Home or lock the screen. Leave the ongoing trip notification active. For a full test start more than 1 km away. The rider receives one alert within 1 km and another within 150 m. Starting within 150 m triggers only the nearby alert. This measures straight-line proximity, including adjacent roads, without predicting a time or direction of travel. Account for GPS uncertainty.
5. Stop on both phones from the app or ongoing notification. Trips expire after two hours. A driver who restarts needs to send a fresh code. Never operate the phone while driving.

## Reliability and privacy

The driver sends fresh GPS fixes through the EMQX public test broker on TCP 8883 with TLS. The topic is derived from the random trip secret. GPS, speed, timestamp and accuracy are encrypted with AES-GCM on the sending device. No retained locations are requested. The broker sees connection metadata and ciphertext. The passenger's boarding point stays in memory on that phone. Opening a map shares the displayed bus location with the chosen maps app.

Use consenting testers only. This free public broker has no availability guarantee. Do not rely on it for safety or scheduled transit. Corporate Wi-Fi or carrier firewalls may block MQTT. Try mobile data if the status stays offline. Check the code, GPS reception, clock sync and Android notification or battery restrictions if updates stop. Force-stop, reboot, aggressive battery management or a lost internet connection may interrupt alerts. Rejecting fixes older than 45 seconds or with reported accuracy worse than 80 metres avoids displaying stale GPS as current.

## Build and tests

Use Android SDK platform 37.0 and build tools 37.0.0 with JDK 17. Run `android-pair/build.sh` from smartbus-ai. The script uses a local test signing key. The SHA-256 file beside the APK identifies this build. The manual Two-phone relay check workflow tests two Java clients using synthetic data. The Android paired trip workflow uses an emulator and a second package ID to isolate the passenger process.

[Online relay test](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52915094090) and [Android 15 emulator test](https://github.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/actions/runs/52915531171) passed. The emulator test granted permissions at install, used simulated GPS, launched both roles, sent the app to the background and checked Android's notification list for the nearby alert. Physical devices, real-world movement and lock-screen battery restrictions still need a field test.
