/* eslint react/jsx-uses-react: "error" */
import React from "react";
import { useState } from "react";
import { MapContainer, TileLayer, CircleMarker, Popup } from "react-leaflet";
import {
  BarChart,
  Bar,
  Tooltip,
  XAxis,
  YAxis,
  ResponsiveContainer,
} from "recharts";

export const dateLabel = (ts) =>
  new Date(ts * 1000).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
const epoch = (value) => new Date(value + ":00+05:30").getTime() / 1000;

function Insights({ report }) {
  const [view, V] = useState("daily");
  const series = Object.entries(report[view]).map(([label, count]) => ({
    label,
    count,
  }));
  return (
    <>
      <article>
        <h2>Boardings by period or route</h2>
        <select
          aria-label="Demand grouping"
          value={view}
          onChange={(e) => V(e.target.value)}
        >
          <option value="daily">Day</option>
          <option value="weekly">ISO week · IST</option>
          <option value="monthly">Month · IST</option>
          <option value="hours">Hour of day · IST</option>
          <option value="routes">Route</option>
        </select>
        {series.length ? (
          <ResponsiveContainer height={220}>
            <BarChart data={series}>
              <XAxis dataKey="label" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="count" name="Boardings" fill="#108c80" />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <p>No camera activity recorded</p>
        )}
        {report.peak_hours?.length > 0 && (
          <p>
            Peak hour starts at{" "}
            {report.peak_hours.map((hour) => String(hour).padStart(2, "0") + ":00").join(", ")} IST
            {" · "}{report.hours[report.peak_hours[0]]} boardings per peak hour across the selected days.
          </p>
        )}
        {(view === "weekly" || view === "monthly") && (
          <p>Only events in the selected period are counted. First and last bars may cover partial periods.</p>
        )}
        <p>{report.used} buses operated during this period.</p>
      </article>
      <article>
        <h2>Service incidents</h2>
        <p>Route deviations, GPS outages and delays reported in this period</p>
        {Object.entries(report.incidents ?? {}).map(([reason, counts]) => (
          <p key={reason}>
            <strong>{reason}</strong> · {counts.total} reported · {counts.open} open
          </p>
        ))}
        {!Object.keys(report.incidents ?? {}).length && <p>No incidents recorded</p>}
      </article>
      <article>
        <h2>Stop demand</h2>
        {report.stops.length ? (
          <>
            <MapContainer
              key={report.stops[0].id}
              style={{ height: 215 }}
              center={[report.stops[0].lat, report.stops[0].lon]}
              zoom={12}
            >
              <TileLayer
                url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution="© OpenStreetMap contributors"
              />
              {report.stops.map((p) => (
                <CircleMarker
                  key={p.id}
                  center={[p.lat, p.lon]}
                  radius={
                    5 +
                    24 *
                      Math.sqrt(
                        p.boarded / Math.max(1, report.stops[0].boarded),
                      )
                  }
                  pathOptions={{ fillOpacity: 0.55, color: "#e26432" }}
                >
                  <Popup>
                    {p.name} · {p.boarded} on / {p.alighted} off
                  </Popup>
                </CircleMarker>
              ))}
            </MapContainer>
            {report.stops.slice(0, 8).map((p) => (
              <p key={p.id}>
                {p.name} · {p.boarded} on / {p.alighted} off
              </p>
            ))}
          </>
        ) : (
          <p>No counts matched to stops</p>
        )}
        <p>
          Estimated from the closest arrival within 60 seconds.{" "}
          {report.unmatched} boardings unmatched.
        </p>
      </article>
      <article>
        <h2>Prediction errors</h2>
        <p>Observed trips · all prediction sources</p>
        {report.drift.map((row) => (
          <p key={row.version}>
            <strong>
              {row.kind} · {row.version.slice(0, 8)} · {row.status}
            </strong>
            <br />
            {row.samples} outcomes · MAE {row.observed_mae?.toFixed(2) ?? "—"}{" "}
            vs test reference {row.reference_mae?.toFixed(2) ?? "—"}
          </p>
        ))}
        {Object.keys(report.errors).length === 0 && <p>No matched outcomes</p>}
        {Object.entries(report.errors).map(([label, e]) => (
          <div key={label}>
            <strong>{label}</strong>
            <p>
              {e.n} comparisons · MAE {e.mae} · Median {e.median} · RMSE{" "}
              {e.rmse}
            </p>
          </div>
        ))}
      </article>
    </>
  );
}

export function Management({
  api,
  fail,
  Form,
  options,
  reload,
  fleet,
  plans,
  audit,
  users,
  report,
  trips,
}) {
  const [history, H] = useState(null);
  const perform = (p) => p.then(reload).catch(fail);
  return (
    <>
      <Insights report={report} />
      <Form
        title="Schedule trip"
        run={async (a) => {
          await api.post("/admin/schedules", {
            bus: a.bus,
            departure: epoch(a.departure),
            arrival: epoch(a.arrival),
          });
          reload();
        }}
      >
        {options("bus", fleet)}
        <label>
          Departure · IST
          <input type="datetime-local" name="departure" required />
        </label>
        <label>
          Arrival · IST
          <input type="datetime-local" name="arrival" required />
        </label>
      </Form>
      <article>
        <h2>Service schedule</h2>
        {!plans.length && <p>No planned trips</p>}
        {plans.map((p) => (
          <div key={p.id}>
            <p>
              Bus #{p.bus} · {dateLabel(p.departure)} – {dateLabel(p.arrival)}{" "}
              IST
            </p>
            {p.trip ? (
              <strong>Trip #{p.trip}</strong>
            ) : (
              <button
                onClick={() => perform(api.delete("/admin/schedules/" + p.id))}
              >
                Cancel service #{p.id}
              </button>
            )}
          </div>
        ))}
      </article>
      <article>
        <h2>Journey history</h2>
        <select
          aria-label="Journey"
          defaultValue=""
          onChange={(e) =>
            api
              .get("/trips/" + e.target.value + "/history")
              .then((r) => H(r.data))
              .catch(fail)
          }
        >
          <option disabled value="">
            Select trip
          </option>
          {[...trips]
            .sort((a, b) => b.start - a.start)
            .map((t) => (
              <option key={t.id} value={t.id}>
                #{t.id} · Bus {t.bus} · {dateLabel(t.start)}
              </option>
            ))}
        </select>
        {history && (
          <>
            <p>
              {history.gps.length} GPS fixes · {history.counts.length} count
              events
            </p>
            <div className="records">
              {[...history.gps, ...history.counts]
                .sort((a, b) => b.ts - a.ts)
                .map((e) => (
                  <p key={e.uid}>
                    {dateLabel(e.ts)} IST · {e.source} ·{" "}
                    {e.total != null
                      ? e.total + " aboard"
                      : e.lat.toFixed(5) + ", " + e.lon.toFixed(5)}
                  </p>
                ))}
            </div>
          </>
        )}
      </article>
      <article>
        <h2>Accounts</h2>
        <div className="records">
          {users.map((u) => (
            <div key={u.id}>
              <p>
                #{u.id} {u.name} · {u.role}
              </p>
              {u.role !== "admin" && (
                <button
                  onClick={() =>
                    perform(
                      api.put(
                        "/admin/users/" + u.id + "?disabled=" + !u.disabled,
                      ),
                    )
                  }
                >
                  {u.disabled ? "Enable" : "Suspend"} {u.name}
                </button>
              )}
            </div>
          ))}
        </div>
      </article>
      <article>
        <h2>Audit history</h2>
        <div className="records">
          {!audit.length && "No changes recorded"}
          {audit.map((a) => (
            <p key={a.id}>
              {dateLabel(a.ts)} IST · User #{a.actor} · {a.action} {a.resource}{" "}
              #{a.record}
            </p>
          ))}
        </div>
      </article>
    </>
  );
}

export function FleetEditor({ api, reload, fail, managed, routes, drivers }) {
  const [bus, B] = useState(""),
    [line, L] = useState("");
  const b = managed.find((x) => x.id === Number(bus)),
    route = routes.find((x) => x.id === Number(line));
  async function save(e) {
    e.preventDefault();
    const values = Object.fromEntries(new FormData(e.target));
    try {
      if (values.stops) {
        values.stops = values.stops
          .trim()
          .split("\n")
          .map((row) => {
            const [name, lat, lon] = row.split(",");
            return { name, lat, lon };
          });
        await api.put("/routes/" + line, values);
        L("");
      } else {
        await api.put("/buses/" + bus, values);
        B("");
      }
      reload();
    } catch (err) {
      fail(err);
    }
  }
  return (
    <>
      <article>
        <h2>Bus assignments</h2>
        <select
          aria-label="Edit bus"
          value={bus}
          onChange={(e) => B(e.target.value)}
        >
          <option value="">Select bus</option>
          {managed.map((v) => (
            <option key={v.id} value={v.id}>
              {v.number}
            </option>
          ))}
        </select>
        {b && (
          <form key={b.id} onSubmit={save}>
            <label>
              Number
              <input required name="number" defaultValue={b.number} />
            </label>
            <label>
              Capacity
              <input
                required
                name="capacity"
                type="number"
                min="1"
                max="500"
                defaultValue={b.capacity}
              />
            </label>
            <label>
              Driver
              <select required name="driver" defaultValue={b.driver}>
                {drivers.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Route
              <select required name="route" defaultValue={b.route}>
                {routes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <input
                type="checkbox"
                name="accessible"
                value="true"
                defaultChecked={b.accessible}
              />{" "}
              Accessible
            </label>
            <button>Update bus</button>
            <button
              type="button"
              onClick={async () => {
                if (
                  window.confirm(
                    "Retire this bus and revoke all of its device keys?",
                  )
                )
                  try {
                    await api.delete("/buses/" + bus);
                    B("");
                    reload();
                  } catch (e) {
                    fail(e);
                  }
              }}
            >
              Retire bus
            </button>
          </form>
        )}
      </article>
      <article>
        <h2>Route stops</h2>
        <select
          aria-label="Edit route"
          value={line}
          onChange={(e) => L(e.target.value)}
        >
          <option value="">Select route</option>
          {routes.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
        {route && (
          <form key={route.id} onSubmit={save}>
            <label>
              Line
              <input required name="name" defaultValue={route.name} />
            </label>
            <label>
              Stops in travel order
              <textarea
                required
                rows="6"
                name="stops"
                defaultValue={route.stops
                  .map((p) => [p.name, p.lat, p.lon].join(","))
                  .join("\n")}
              />
            </label>
            <p>Create a new route if this one already has trip history.</p>
            <button>Update stops</button>
          </form>
        )}
      </article>
    </>
  );
}
