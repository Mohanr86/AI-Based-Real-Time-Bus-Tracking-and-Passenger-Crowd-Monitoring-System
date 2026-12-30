import { enqueue, deliver } from "../delivery.mjs";
import React, { useEffect, useState } from "react";
import {
  ScrollView,
  View,
  Text,
  TextInput,
  Button,
  StyleSheet,
  Alert,
} from "react-native";
import { SafeAreaView, SafeAreaProvider } from "react-native-safe-area-context";
import MapView, { Marker } from "react-native-maps";
import * as Location from "expo-location";
import * as Task from "expo-task-manager";
import * as Storage from "expo-secure-store";
import * as Notifications from "expo-notifications";
import { CameraView, useCameraPermissions } from "expo-camera";
import { randomUUID } from "expo-crypto";
import Constants from "expo-constants";
import { serverOrigin } from "../origin.mjs";

async function configuredServer() {
  const value = process.env.EXPO_PUBLIC_API_URL || await Storage.getItemAsync("server");
  return value ? serverOrigin(value) : null;
}
const task = "smartbus-driver";
const warn = (e) => Alert.alert("SmartBus", e.message);
async function api(path, body, retried = false) {
  const base = await configuredServer();
  if (!base?.startsWith("https://"))
    throw Error("Configure EXPO_PUBLIC_API_URL with your HTTPS server origin");
  const token = await Storage.getItemAsync("token");
  const r = await fetch(base + "/api/v1/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: body && JSON.stringify(body),
  });
  if (r.status === 401 && !retried && !path.startsWith("auth/login")) {
    const refresh = await Storage.getItemAsync("refresh");
    if (refresh) {
      const response = await fetch(base + "/api/v1/auth/refresh", {
        method: "POST",
        headers: { Authorization: "Bearer " + refresh },
      });
      if (response.ok && (await Storage.getItemAsync("refresh")) === refresh) {
        await Storage.setItemAsync("token", (await response.json()).token);
        return api(path, body, true);
      }
    }
  }
  if (!r.ok)
    throw Object.assign(
      Error(
        "Request failed: " +
          r.status +
          " " +
          JSON.stringify((await r.json()).detail),
      ),
      { status: r.status },
    );
  return r.json();
}
async function stop() {
  if (await Location.hasStartedLocationUpdatesAsync(task))
    await Location.stopLocationUpdatesAsync(task);
  await Storage.deleteItemAsync("active");
  await Storage.deleteItemAsync("pending");
}
let sending = Promise.resolve();
Task.defineTask(task, (event) => {
  sending = sending.catch(() => {}).then(() => sendFix(event));
  return sending;
});
async function sendFix({ data, error }) {
  const bus = await Storage.getItemAsync("active");
  if (error || !bus || !data?.locations?.length) return;
  const { coords: c, timestamp } = data.locations.at(-1);
  try {
    const fix = {
      bus: Number(bus),
      uid: randomUUID(),
      ts: timestamp / 1000,
      lat: c.latitude,
      lon: c.longitude,
      accuracy: c.accuracy,
      heading: c.heading >= 0 ? c.heading : null,
      speed: c.speed != null && c.speed >= 0 ? c.speed * 3.6 : null,
    };
    const save = (q) => Storage.setItemAsync("pending", JSON.stringify(q));
    const queue = enqueue(
      JSON.parse((await Storage.getItemAsync("pending")) || "[]"),
      fix,
      Date.now() / 1000,
    );
    await save(queue);
    await deliver(
      queue,
      async (packet) => {
        if ((await Storage.getItemAsync("active")) !== bus)
          throw Error("Tracking stopped");
        return api("telemetry/gps", packet);
      },
      save,
    );
    await Storage.deleteItemAsync("failure");
  } catch (e) {
    await Storage.setItemAsync("failure", e.message);
    if ([401, 403, 409].includes(e.status)) await stop();
  }
}
async function permission() {
  if (!(await Location.requestForegroundPermissionsAsync()).granted)
    throw Error("Location permission required");
}
async function share(id) {
  await permission();
  if (!(await Location.requestBackgroundPermissionsAsync()).granted)
    throw Error("Allow background location to track trips");
  await stop();
  await Storage.setItemAsync("active", String(id));
  await Location.startLocationUpdatesAsync(task, {
    accuracy: Location.Accuracy.High,
    timeInterval: 5000,
    distanceInterval: 5,
    foregroundService: {
      notificationTitle: "SmartBus",
      notificationBody: "Sharing bus GPS for active trip",
    },
  });
}
const styles = StyleSheet.create({
  title: { fontSize: 25, fontWeight: "700", color: "#103442" },
  card: {
    padding: 16,
    marginVertical: 6,
    backgroundColor: "white",
    borderRadius: 15,
    gap: 10,
  },
  field: {
    borderWidth: 1,
    borderColor: "#abc5ca",
    borderRadius: 8,
    padding: 13,
  },
});
function Action({ title, onPress }) {
  return (
    <Button
      color="#007466"
      title={title}
      onPress={() => Promise.resolve().then(onPress).catch(warn)}
    />
  );
}
export default function Home() {
  const [server, setServer] = useState(null);
  const [address, setAddress] = useState("");
  useEffect(() => {
    configuredServer().then(setServer).catch(warn);
  }, []);
  const [user, U] = useState(null),
    [name, N] = useState(""),
    [password, P] = useState(""),
    [fleet, F] = useState([]),
    [destination, D] = useState(""),
    [options, O] = useState(null),
    [scan, S] = useState(false),
    [camera, ask] = useCameraPermissions(),
    [status, T] = useState(""),
    [initial, I] = useState("");
  const [inbox, Inbox] = useState([]),
    [plans, Plans] = useState([]),
    [issue, Issue] = useState(""),
    [saved, Saved] = useState([]);
  const driver = user?.role === "driver";
  useEffect(() => {
    if (!server) return;
    api("auth/me")
      .then(U)
      .catch(() => {});
  }, [server]);
  useEffect(() => {
    if (!user) {
      Inbox([]);
      Saved([]);
      Plans([]);
      return;
    }
    let alive = true;
    async function sync() {
      try {
        const notes = await api("notifications");
        const rows = await api(driver ? "schedules" : "favorites/routes");
        if (alive) {
          Inbox(notes);
          if (driver) Plans(rows);
          else Saved(rows);
        }
      } catch (e) {
        if (alive && e.status === 401) {
          await stop();
          U(null);
        }
      }
    }
    sync();
    const id = setInterval(sync, 20000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [user]);
  useEffect(() => {
    if (!server) return;
    let alive = true;
    async function refresh() {
      try {
        const rows = await api(driver ? "assigned" : "buses/live");
        if (alive) {
          F(rows);
          T(driver ? (await Storage.getItemAsync("failure")) || "" : "");
        }
      } catch (e) {
        if (alive) {
          T(e.message);
          F([]);
        }
      }
    }
    refresh();
    const timer = setInterval(refresh, 6000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [driver, server]);
  if (!server) return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.card}>
        <Text>Connect to SmartBus AI</Text>
        <Text>Use only the HTTPS address from your transit operator. Clear app data to change servers.</Text>
        <TextInput style={styles.field} autoCapitalize="none" autoCorrect={false}
          keyboardType="url" placeholder="https://bus.example.org" value={address} onChangeText={setAddress} />
        <Action title="Connect" onPress={async () => {
          const origin = serverOrigin(address);
          const response = await fetch(origin + "/api/v1/buses/live");
          if (!response.ok || !Array.isArray(await response.json()))
            throw Error("Cannot verify the SmartBus service.");
          await Storage.setItemAsync("server", origin);
          setServer(origin);
        }} />
      </SafeAreaView>
    </SafeAreaProvider>
  );
  async function login() {
    const u = await api("auth/login", { name, password });
    await Storage.setItemAsync("token", u.token);
    await Storage.setItemAsync("refresh", u.refresh_token);
    U(u);
    P("");
  }
  async function plan() {
    await permission();
    const { coords: c } = await Location.getCurrentPositionAsync();
    const prefs = user
      ? await api("preferences")
      : { accessible: false, transfers: true, walk: 1500 };
    O(
      await api(
        "recommendations?lat=" +
          c.latitude +
          "&lon=" +
          c.longitude +
          "&destination=" +
          encodeURIComponent(destination) +
          "&walk=" +
          prefs.walk +
          "&transfers=" +
          prefs.transfers +
          "&accessible=" +
          prefs.accessible,
      ),
    );
  }
  return (
    <SafeAreaProvider>
      <SafeAreaView style={{ flex: 1, backgroundColor: "#eff6f6" }}>
        <ScrollView contentContainerStyle={{ padding: 18, gap: 10 }}>
          <Text style={styles.title}>
            SmartBus AI · {driver ? "Driver" : "Chennai"}
          </Text>
          <Text>{status}</Text>
          {user &&
            inbox
              .filter((n) => !n.seen)
              .map((n) => (
                <View style={styles.card} key={n.id}>
                  <Text>{n.message}</Text>
                  <Action
                    title="Mark read"
                    onPress={async () => {
                      await api("notifications/" + n.id + "/read", {});
                      Inbox(inbox.filter((x) => x.id !== n.id));
                    }}
                  />
                </View>
              ))}
          {!driver && (
            <>
              {Constants.expoConfig?.extra?.mapsConfigured && <MapView
                style={{ height: 260 }}
                initialRegion={{
                  latitude: 13.08,
                  longitude: 80.27,
                  latitudeDelta: 0.2,
                  longitudeDelta: 0.2,
                }}
              >
                {fleet
                  .filter((b) => b.online)
                  .map((b) => (
                    <Marker
                      key={b.id}
                      title={b.number}
                      description={b.crowd}
                      coordinate={{
                        latitude: b.location.lat,
                        longitude: b.location.lon,
                      }}
                    />
                  ))}
              </MapView>}
              <TextInput
                style={styles.field}
                placeholder="Destination stop"
                value={destination}
                onChangeText={D}
              />
              <Action title="Find buses near me" onPress={plan} />
              <Action
                title="Scan destination QR"
                onPress={async () => {
                  if (camera?.granted || (await ask()).granted) S(true);
                }}
              />
              {scan && (
                <CameraView
                  style={{ height: 180 }}
                  barcodeScannerSettings={{ barcodeTypes: ["qr"] }}
                  onBarcodeScanned={({ data }) => {
                    D(data.slice(0, 80));
                    S(false);
                  }}
                />
              )}
              {options?.length === 0 && <Text>No reachable buses</Text>}
              {options?.map((r) => (
                <Text key={r.bus.id + "-" + r.transfer?.bus}>
                  {r.bus.number} · {r.bus.line} · {r.boarding.name} · {r.walk} m walk ·{" "}
                  {Math.ceil(r.wait / 60)} min wait · {r.bus.crowd}
                  {" · Forecast "}{r.boarding.forecast?.level || "unavailable"}
                  {" · Ride "}{Math.ceil(r.duration / 60)} min
                  {" · "}{r.destination.name} in {Math.ceil(r.destination.eta / 60)} min
                  {r.transfer &&
                    " · Change at " +
                      r.transfer.stop +
                      " to " +
                      r.transfer.number +
                      " in " +
                      Math.ceil(r.transfer.wait / 60) +
                      " min connection"}
                  {"\n"}{r.explanation}
                </Text>
              ))}
            </>
          )}
          {fleet.map((b) => (
            <View key={b.id} style={styles.card}>
              <Text style={styles.title}>
                {b.number} · {b.line}
              </Text>
              <Text>
                {b.online ? "Live" : "Offline"} · Crowd {b.crowd}
              </Text>
              {b.stops
                .filter((s) => !s.passed)
                .slice(0, 3)
                .map((p, i) => (
                  <Text key={i}>
                    {p.name} ·{" "}
                    {p.eta == null
                      ? "ETA unavailable"
                      : Math.ceil(p.eta / 60) + " min " + p.source}{" "}
                    · {p.forecast?.level || "Forecast unavailable"}
                  </Text>
                ))}
              <Text>Count · {b.count_status}</Text>
              {user && !driver && (
                <Action
                  title={
                    saved.includes(b.route) ? "Unsave route" : "Save route"
                  }
                  onPress={async () =>
                    Saved(await api("favorites/routes/" + b.route, {}))
                  }
                />
              )}
              {driver &&
                !b.trip &&
                plans
                  .filter(
                    (p) =>
                      !p.trip &&
                      p.bus === b.id &&
                      p.arrival > Date.now() / 1000,
                  )
                  .map((p) => (
                    <Action
                      key={p.id}
                      title={
                        "Start scheduled service " +
                        new Date(p.departure * 1000).toLocaleString()
                      }
                      onPress={() =>
                        api("trips/start?schedule_id=" + p.id, { bus: b.id })
                      }
                    />
                  ))}
              {driver ? (
                b.trip ? (
                  <>
                    <Action
                      title="Share GPS"
                      onPress={async () => {
                        await Storage.deleteItemAsync("failure");
                        await share(b.id);
                      }}
                    />
                    <Action title="Pause GPS" onPress={stop} />
                    <Text>
                      {b.occupancy ?? "—"} / {b.capacity} aboard
                    </Text>
                    <TextInput
                      style={styles.field}
                      value={issue}
                      onChangeText={Issue}
                      maxLength={300}
                      placeholder="Report only while safely stopped"
                    />
                    <Action
                      title="Send issue to operations"
                      onPress={async () => {
                        await api("trips/" + b.trip + "/issue", {
                          message: issue,
                        });
                        Issue("");
                        Alert.alert("Issue sent");
                      }}
                    />
                    <TextInput
                      style={styles.field}
                      value={initial}
                      onChangeText={I}
                      keyboardType="numeric"
                      placeholder="Initial passenger count"
                    />
                    <Action
                      title="Calibrate"
                      onPress={() =>
                        api("telemetry/passenger-count", {
                          bus: b.id,
                          uid: randomUUID(),
                          ts: Date.now() / 1000,
                          initial,
                        })
                      }
                    />
                    <Action
                      title="End trip"
                      onPress={async () => {
                        await stop();
                        await api("trips/" + b.trip + "/end", {});
                      }}
                    />
                  </>
                ) : (
                  <Action
                    title="Start trip"
                    onPress={() => api("trips/start", { bus: b.id })}
                  />
                )
              ) : (
                <Action
                  title="Remind me in 5 minutes"
                  onPress={async () => {
                    if ((await Notifications.requestPermissionsAsync()).granted)
                      await Notifications.scheduleNotificationAsync({
                        content: {
                          title: "Check bus " + b.number,
                          body: "Refresh the live map before leaving.",
                        },
                        trigger: {
                          type: Notifications.SchedulableTriggerInputTypes
                            .TIME_INTERVAL,
                          seconds: 300,
                        },
                      });
                  }}
                />
              )}
            </View>
          ))}
          {!user ? (
            <View style={styles.card}>
              <TextInput
                style={styles.field}
                placeholder="Username"
                value={name}
                onChangeText={N}
              />
              <TextInput
                style={styles.field}
                secureTextEntry
                placeholder="Password"
                value={password}
                onChangeText={P}
              />
              <Action title="Sign in" onPress={login} />
              <Action
                title="Create passenger account"
                onPress={async () => {
                  await api("auth/register", { name, password });
                  await login();
                }}
              />
            </View>
          ) : (
            <Action
              title="Sign out"
              onPress={async () => {
                await stop();
                try {
                  await api("auth/logout", {});
                } finally {
                  await Storage.deleteItemAsync("refresh");
                  await Storage.deleteItemAsync("token");
                  U(null);
                }
              }}
            />
          )}
        </ScrollView>
      </SafeAreaView>
    </SafeAreaProvider>
  );
}
