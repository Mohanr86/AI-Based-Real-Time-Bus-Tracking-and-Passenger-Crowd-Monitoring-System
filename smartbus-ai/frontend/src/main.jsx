/* eslint react/jsx-uses-react: "error" */
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  Routes,
  Route,
  useNavigate,
} from "react-router-dom";
import { create } from "zustand";
import axios from "axios";
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Popup,
  Polyline,
  useMap,
} from "react-leaflet";
import {
  BusFront,
  MapPinned,
  Star,
  Navigation,
  Activity,
  Search,
  Route as Path,
  LocateFixed,
  UserRound,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import "leaflet/dist/leaflet.css";
import "./style.css";
const api = axios.create({ baseURL: "/api/v1" });
const useStore = create((set) => ({
  fleet: [],
  online: false,
  user: null,
  error: "",
  set,
}));
api.interceptors.request.use((c) => {
  const u = useStore.getState().user;
  if (u) c.headers.Authorization = "Bearer " + u.token;
  return c;
});
const fail = (e) =>
  useStore.setState({
    error: String(
      e.response?.data?.detail?.[0]?.msg ||
        e.response?.data?.detail ||
        e.message,
    ),
  });
const when = (t) =>
  t
    ? new Date(t * 1000).toLocaleTimeString("en-IN", {
        timeZone: "Asia/Kolkata",
      })
    : "—";
const mins = (t) => (t == null ? "Unavailable" : Math.ceil(t / 60) + " min");
function Follow({ bus }) {
  const map = useMap();
  const p = bus?.location || bus?.stops[0];
  useEffect(() => {
    if (p) map.setView([p.lat, p.lon], 14);
  }, [map, p?.lat, p?.lon]);
  return null;
}
function Explore({ saved = false }) {
  const { fleet, user, online } = useStore();
  const [query, Q] = useState(""),
    [id, select] = useState(null),
    [favorites, F] = useState([]),
    [position, P] = useState(null),
    [results, R] = useState(null),
    [near, N] = useState([]);
  useEffect(() => {
    if (user)
      api
        .get("/favorites")
        .then((r) => F(r.data))
        .catch(fail);
  }, [user]);
  const rows = fleet.filter(
    (b) =>
      (!saved || favorites.includes(b.id)) &&
      [b.number, b.line, ...b.stops.map((s) => s.name)]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const bus = rows.find((b) => b.id === id);
  function locate() {
    navigator.geolocation.getCurrentPosition(({ coords: c }) => {
      const params = { lat: c.latitude, lon: c.longitude };
      P(params);
      api
        .get("/stops/nearby", { params })
        .then((r) => N(r.data))
        .catch(fail);
    }, fail);
  }
  async function plan(e) {
    e.preventDefault();
    const form = new FormData(e.target);
    try {
      R(
        (
          await api.get("/recommendations", {
            params: { ...position, ...Object.fromEntries(form) },
          })
        ).data,
      );
    } catch (err) {
      fail(err);
    }
  }
  return (
    <main className="explore">
      <aside>
        <div className="flex items-center justify-between">
          <small>CHENNAI / IN</small>
          <span className={online ? "pill" : "mute"}>
            {online ? "● Connected" : "Connecting…"}
          </span>
        </div>
        <h1>{saved ? "Saved buses" : "Find your bus"}</h1>
        <label className="search">
          <Search size={19} />
          <input
            placeholder="Bus number, route or stop"
            value={query}
            onChange={(e) => Q(e.target.value)}
          />
        </label>
        <details>
          <summary>
            <Path /> Plan a trip
          </summary>
          <button onClick={locate}>
            <LocateFixed /> {position ? "Refresh location" : "Use my location"}
          </button>
          {near.map((p) => (
            <p key={p.id}>
              {p.name} · {p.meters} m
            </p>
          ))}
          <form onSubmit={plan}>
            <input
              required
              name="destination"
              list="stops"
              placeholder="Destination stop"
            />
            <datalist id="stops">
              {[
                ...new Set(fleet.flatMap((b) => b.stops.map((p) => p.name))),
              ].map((n) => (
                <option key={n}>{n}</option>
              ))}
            </datalist>
            <label>
              <input type="checkbox" name="accessible" value="true" />{" "}
              Accessible buses only
            </label>
            <button disabled={!position}>Compare direct buses</button>
          </form>
          {results?.length === 0 && (
            <p>No reachable direct service with a current ETA.</p>
          )}
          {results?.map((r, i) => (
            <button
              key={i}
              onClick={() => {
                select(r.bus.id);
                Q("");
              }}
            >
              {i ? "Alternative" : "Best weighted match"} · {r.bus.number} via{" "}
              {r.boarding.name} · Walk {r.walk} m · Wait {mins(r.wait)} · Ride{" "}
              {mins(r.duration)} · {r.bus.crowd} now · Forecast{" "}
              {r.boarding.forecast?.level || "unavailable"}
            </button>
          ))}
        </details>
        <h3>
          Services <span>{rows.length}</span>
        </h3>
        {!rows.length && (
          <div className="empty">
            <BusFront size={36} />
            <strong>
              {query
                ? "No matches"
                : saved
                  ? "No saved buses"
                  : "No buses registered"}
            </strong>
            <p>
              {query
                ? "Try a different route or stop."
                : saved
                  ? "Select a star to save a service."
                  : "Registered services will appear here when the fleet operator adds them."}
            </p>
          </div>
        )}
        {rows.map((b) => (
          <article className={id === b.id ? "selected" : ""} key={b.id}>
            <div className="flex justify-between">
              <button
                className="plain"
                onClick={() => select(b.id === id ? null : b.id)}
              >
                <b>{b.line}</b> {b.number} ·{" "}
                {b.online ? "Live" : b.trip ? "GPS offline" : "Off duty"}
              </button>
              {user && (
                <button
                  className="plain"
                  aria-label="Toggle favorite"
                  onClick={() =>
                    api
                      .post("/favorites", { bus: b.id })
                      .then((r) => F(r.data))
                      .catch(fail)
                  }
                >
                  <Star fill={favorites.includes(b.id) ? "#f7c056" : "none"} />
                </button>
              )}
            </div>
            <strong>
              {b.stops[0].name} → {b.stops.at(-1).name}
            </strong>
            <p>
              Crowd · {b.crowd} {b.percent != null && b.percent + "%"}
            </p>
            {id === b.id && (
              <>
                <p>
                  {b.occupancy ?? "—"} / {b.capacity} passengers ·{" "}
                  {b.count_source || "No count"} · {when(b.count_time)} IST
                </p>
                {b.location && (
                  <p>
                    {b.location.source} · {when(b.location.ts)} IST ·{" "}
                    {b.location.speed ?? "—"} km/h · {b.location.heading ?? "—"}
                    ° · ±{b.location.accuracy ?? "—"} m · {b.progress}% complete
                  </p>
                )}
                {Object.entries(b.horizons || {}).map(([time, h]) => (
                  <p key={time}>
                    {time} forecast · {h.occupancy} aboard
                  </p>
                ))}
                {!b.models.crowd && <p>Forecast · Insufficient data</p>}
                {b.stops.map((p, i) => (
                  <div className="station" key={i}>
                    {p.name} · {p.passed ? "Passed" : mins(p.eta)}
                    <p>
                      {p.meters ?? "—"} m · {p.source}{" "}
                      {p.forecast && " · " + p.forecast.level}
                    </p>
                  </div>
                ))}
              </>
            )}
          </article>
        ))}
      </aside>
      <section className="map">
        <MapContainer center={[13.0827, 80.2707]} zoom={12} zoomControl={true}>
          <TileLayer
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution="© OpenStreetMap contributors"
          />
          <Follow bus={bus} />
          {position && (
            <CircleMarker
              center={[position.lat, position.lon]}
              color="#2671ed"
            />
          )}
          {bus && (
            <>
              <Polyline
                positions={bus.stops.map((s) => [s.lat, s.lon])}
                color="#057769"
              />
              {bus.stops.map((s, i) => (
                <CircleMarker
                  key={i}
                  center={[s.lat, s.lon]}
                  radius={6}
                  pathOptions={{
                    color: "#057769",
                    fillColor: "white",
                    fillOpacity: 1,
                  }}
                >
                  <Popup>{s.name}</Popup>
                </CircleMarker>
              ))}
            </>
          )}
          {rows
            .filter((b) => b.online)
            .map((b) => (
              <CircleMarker
                key={b.id}
                center={[b.location.lat, b.location.lon]}
                radius={12}
                pathOptions={{
                  color: "white",
                  fillColor: "#132f46",
                  fillOpacity: 1,
                }}
                eventHandlers={{ click: () => select(b.id) }}
              >
                <Popup>
                  {b.number} · {b.crowd}
                </Popup>
              </CircleMarker>
            ))}
        </MapContainer>
        <div className="legend">
          <Activity />{" "}
          {online
            ? rows.filter((b) => b.online).length + " live buses"
            : "Reconnecting"}{" "}
          · Chennai
        </div>
      </section>
    </main>
  );
}
function Form({ title, children, run }) {
  const [msg, M] = useState("");
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        const el = e.currentTarget;
        M("Saving…");
        try {
          const v = await run(Object.fromEntries(new FormData(el)));
          M(v || "Saved");
          el.reset();
        } catch (err) {
          M("");
          fail(err);
        }
      }}
    >
      <h2>{title}</h2>
      {children}
      <button>{title}</button>
      <output>{msg}</output>
    </form>
  );
}
const credentials = (
  <>
    <input name="name" required placeholder="Username" />
    <input
      name="password"
      required
      type="password"
      minLength="10"
      placeholder="Password · 10+ characters"
    />
  </>
);
function Account() {
  const { set, user } = useStore(),
    go = useNavigate();
  if (user)
    return (
      <main className="panel">
        <h1>{user.name}</h1>
        <button
          onClick={() =>
            api
              .post("/auth/logout")
              .then(() => {
                set({ user: null });
                go("/");
              })
              .catch(fail)
          }
        >
          Sign out
        </button>
      </main>
    );
  return (
    <main className="panel gridcards">
      <Form
        title="Sign in"
        run={async (a) => {
          const u = (await api.post("/auth/login", a)).data;
          set({ user: u });
          go(u.role === "passenger" ? "/" : "/operations");
        }}
      >
        {credentials}
      </Form>
      <Form
        title="Create passenger account"
        run={async (a) => {
          await api.post("/auth/register", a);
          return "Registered. Sign in to save buses.";
        }}
      >
        {credentials}
      </Form>
    </main>
  );
}
function Driver() {
  const { fleet } = useStore();
  const [ids, I] = useState([]),
    [tracking, T] = useState(null);
  useEffect(() => {
    api
      .get("/assigned")
      .then((r) => I(r.data.map((b) => b.id)))
      .catch(fail);
  }, []);
  useEffect(() => {
    if (!tracking) return;
    const watch = navigator.geolocation.watchPosition(
      ({ coords: c, timestamp }) =>
        api
          .post("/telemetry/gps", {
            bus: tracking,
            lat: c.latitude,
            lon: c.longitude,
            speed: c.speed == null ? null : c.speed * 3.6,
            heading: c.heading,
            accuracy: c.accuracy,
            ts: timestamp / 1000,
            uid: crypto.randomUUID(),
          })
          .catch(fail),
      fail,
      { enableHighAccuracy: true },
    );
    return () => navigator.geolocation.clearWatch(watch);
  }, [tracking]);
  return (
    <main className="panel">
      <h1>Driver console</h1>
      {!ids.length && "No buses assigned."}
      {fleet
        .filter((b) => ids.includes(b.id))
        .map((b) => (
          <article key={b.id}>
            <h2>
              {b.number} · {b.line}
            </h2>
            {b.trip ? (
              <>
                <button onClick={() => T(tracking === b.id ? null : b.id)}>
                  <Navigation />
                  {tracking === b.id ? "Stop sharing" : "Share GPS"}
                </button>
                <Form
                  title="Calibrate count"
                  run={async (a) => {
                    await api.post("/telemetry/passenger-count", {
                      ...a,
                      bus: b.id,
                      ts: Date.now() / 1000,
                      uid: crypto.randomUUID(),
                    });
                  }}
                >
                  <input type="number" min="0" required name="initial" />
                </Form>
                <button
                  onClick={() => {
                    T(null);
                    api.post("/trips/" + b.trip + "/end").catch(fail);
                  }}
                >
                  End trip
                </button>
              </>
            ) : (
              <button
                onClick={() =>
                  api.post("/trips/start", { bus: b.id }).catch(fail)
                }
              >
                Start trip
              </button>
            )}
          </article>
        ))}
    </main>
  );
}
function Admin() {
  const { fleet } = useStore();
  const [data, D] = useState(null),
    [days, Y] = useState(7);
  async function reload() {
    try {
      D(
        await Promise.all(
          [
            "routes",
            "admin/drivers",
            "admin/alerts",
            "models/status",
            "admin/analytics?days=" + days,
            "admin/devices",
          ].map((p) => api.get("/" + p).then((r) => r.data)),
        ),
      );
    } catch (e) {
      fail(e);
    }
  }
  useEffect(() => {
    reload();
    const t = setInterval(reload, 15000);
    return () => clearInterval(t);
  }, [days]);
  if (!data) return <p>Loading fleet…</p>;
  const [routes, drivers, alerts, models, stats, devices] = data;
  const save = (path) => async (body) => {
    const { data } = await api.post("/" + path, body);
    reload();
    return data.key || data.status;
  };
  const options = (name, list) => (
    <select name={name} required defaultValue="">
      <option disabled value="">
        Select {name}
      </option>
      {list.map((r) => (
        <option value={r.id} key={r.id}>
          {r.name || r.number}
        </option>
      ))}
    </select>
  );
  return (
    <main className="panel">
      <small>OPERATIONS</small>
      <h1>Fleet overview</h1>
      <p>
        {fleet.length} buses · {fleet.filter((b) => b.online).length} online ·{" "}
        {drivers.length} drivers · {routes.length} routes
      </p>
      <div className="gridcards">
        <article>
          <h2>Current operations</h2>
          <p>
            {fleet.filter((b) => b.trip).length} active trips ·{" "}
            {fleet.filter((b) => b.trip && !b.online).length} GPS offline
          </p>
          <p>
            {fleet.filter((b) => b.percent > 100).length} over capacity ·{" "}
            {fleet.filter((b) => b.percent == null).length} counts unavailable
          </p>
          {fleet.map((b) => (
            <p key={b.id}>
              #{b.id} {b.number} ·{" "}
              {b.online ? "Live" : b.trip ? "Offline" : "Off duty"} ·{" "}
              {b.occupancy ?? "—"} / {b.capacity}
            </p>
          ))}
        </article>
        <article>
          <h2>Passenger demand</h2>
          {stats.length > 0 && (
            <div className="flex gap-2">
              <button
                onClick={() => {
                  const csv = [
                    "Bus,Boarded,Alighted,Peak",
                    ...stats.map((r) =>
                      [
                        "\"'" + r.bus.replaceAll('"', '""') + '"',
                        r.boarded,
                        r.alighted,
                        r.peak,
                      ].join(","),
                    ),
                  ].join("\n");
                  const link = document.createElement("a");
                  link.download = "demand.csv";
                  link.href = URL.createObjectURL(
                    new Blob([csv], { type: "text/csv" }),
                  );
                  link.click();
                  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
                }}
              >
                CSV
              </button>
              <button onClick={() => window.print()}>Print / PDF</button>
            </div>
          )}
          <select value={days} onChange={(e) => Y(e.target.value)}>
            {[1, 7, 30].map((d) => (
              <option key={d} value={d}>
                {d} days
              </option>
            ))}
          </select>
          {stats.length ? (
            <ResponsiveContainer height={200}>
              <BarChart data={stats}>
                <XAxis dataKey="bus" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="boarded" fill="#08796b" />
                <Bar dataKey="alighted" fill="#f9b655" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p>No count records</p>
          )}
        </article>
        <article>
          <h2>Alerts</h2>
          {!alerts.length && "No alerts"}
          {alerts.map((a) => (
            <p key={a.id}>
              {when(a.ts)} IST · Bus {a.bus} · {a.reason}
            </p>
          ))}
        </article>
        <Form title="Create driver" run={save("admin/drivers")}>
          {credentials}
        </Form>
        <Form
          title="Create route"
          run={(a) =>
            save("routes")({
              ...a,
              stops: a.stops
                .trim()
                .split("\n")
                .map((line) => {
                  const [name, lat, lon] = line.split(",");
                  return { name, lat, lon };
                }),
            })
          }
        >
          <input required name="name" placeholder="Route number" />
          <textarea
            required
            name="stops"
            placeholder="One stop per line: name,latitude,longitude"
            rows="5"
          />
        </Form>
        <Form title="Register bus" run={save("buses")}>
          <input required name="number" placeholder="Bus number" />
          <input
            type="number"
            min="1"
            required
            name="capacity"
            placeholder="Capacity"
          />
          {options("route", routes)}
          {options("driver", drivers)}
          <label>
            <input type="checkbox" value="true" name="accessible" /> Accessible
          </label>
        </Form>
        <Form title="Issue device key" run={save("admin/devices")}>
          {options("bus", fleet)}
          <select name="kind">
            <option>gps</option>
            <option>camera</option>
          </select>
          <p>Copy the key before leaving this page.</p>
        </Form>
        <article>
          <h2>Devices</h2>
          {devices.map((d) => (
            <button
              key={d.id}
              onClick={() =>
                api
                  .delete("/admin/devices/" + d.id)
                  .then(reload)
                  .catch(fail)
              }
            >
              Revoke {d.kind} #{d.id} · bus {d.bus}
            </button>
          ))}
        </article>
        <article>
          <h2>Prediction models</h2>
          {["eta", "crowd", "15min", "30min"].map((k) => (
            <Form
              key={k}
              title={"Train " + k}
              run={save("admin/models/train?kind=" + k)}
            />
          ))}
          {models.map((m) => (
            <div key={m.id}>
              {m.kind} #{m.id} {JSON.stringify(m.metrics)}
              {m.active ? (
                " Active"
              ) : (
                <button
                  onClick={() =>
                    save("admin/models/" + m.id + "/activate")().catch(fail)
                  }
                >
                  Activate
                </button>
              )}
            </div>
          ))}
        </article>
      </div>
    </main>
  );
}
function App() {
  const { user, set, error } = useStore();
  useEffect(() => {
    let socket,
      timer,
      closed = false;
    function connect() {
      socket = new WebSocket(
        (location.protocol === "https:" ? "wss" : "ws") +
          "://" +
          location.host +
          "/ws/buses/live",
      );
      socket.onmessage = (e) =>
        set({ fleet: JSON.parse(e.data), online: true });
      socket.onclose = () => {
        set({ online: false, fleet: [] });
        if (!closed) timer = setTimeout(connect, 3000);
      };
    }
    connect();
    return () => {
      closed = true;
      clearTimeout(timer);
      socket.close();
    };
  }, []);
  return (
    <>
      <header>
        <div className="brand">
          <BusFront /> SmartBus <em>AI</em>
        </div>
        <nav>
          <NavLink to="/">
            <MapPinned />
            Explore
          </NavLink>
          {user && (
            <NavLink to="/saved">
              <Star />
              Saved
            </NavLink>
          )}
          {user && user.role !== "passenger" && (
            <NavLink to="/operations">
              <Activity />
              Operations
            </NavLink>
          )}
          <NavLink to="/account">
            <UserRound />
            {user?.name || "Sign in"}
          </NavLink>
        </nav>
      </header>
      {error && (
        <button className="error" onClick={() => set({ error: "" })}>
          {error} ×
        </button>
      )}
      <Routes>
        <Route path="/" element={<Explore />} />
        <Route
          path="/saved"
          element={user ? <Explore key="saved" saved /> : <Account />}
        />
        <Route path="/account" element={<Account />} />
        <Route
          path="/operations"
          element={
            user?.role === "admin" ? (
              <Admin />
            ) : user?.role === "driver" ? (
              <Driver />
            ) : (
              <Account />
            )
          }
        />
      </Routes>
    </>
  );
}
createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
