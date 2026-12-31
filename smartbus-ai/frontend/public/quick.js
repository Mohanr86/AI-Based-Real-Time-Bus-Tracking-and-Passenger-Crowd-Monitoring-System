"use strict";
const el = (id) => document.getElementById(id);
const sample =
  location.hostname === "smartbus.invalid" || location.search === "?demo";
const key = sample ? "demo-stars" : "fleet-stars";
const stars = new Set(JSON.parse(localStorage.getItem(key) || "[]"));
let buses = [],
  byNumber = false,
  saved = false,
  limit = 20,
  selected,
  timer;
const clean = (str) => str.trim().toLowerCase();
const minutes = (stop) =>
  stop?.eta == null ? "—" : Math.ceil(stop.eta / 60) + " min";
function node(tag, value, cls) {
  const item = document.createElement(tag);
  item.textContent = value;
  if (cls) item.className = cls;
  return item;
}
function setMode(mode) {
  byNumber = mode;
  el("between").setAttribute("aria-pressed", !mode);
  el("number").setAttribute("aria-pressed", mode);
  el("pair").hidden = mode;
  el("single").hidden = !mode;
  filter();
}
el("between").onclick = () => setMode(false);
el("number").onclick = () => setMode(true);
el("swap").onclick = () => {
  const a = el("start"),
    b = el("end");
  [a.value, b.value] = [b.value, a.value];
  filter();
};
el("saved").onclick = () => {
  saved = !saved;
  el("saved").setAttribute("aria-pressed", saved);
  el("saved").textContent = saved ? "All buses" : "☆ Saved";
  filter();
};
el("more").onclick = () => {
  limit += 20;
  render();
};
function filter() {
  limit = 20;
  selected = null;
  render();
}
el("finder").oninput = filter;
el("finder").onsubmit = (event) => {
  event.preventDefault();
  document.activeElement.blur();
  filter();
  el("title").scrollIntoView({ block: "nearest" });
};
let reminder = null;
const clock = (seconds) =>
  new Date(seconds * 1000).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  }) + " IST";
function serviceState(b) {
  if (b.cached) return "Offline · Route only";
  if (sample && !b.preview) return "Sample service";
  if (!b.trip) {
    if (!b.scheduled_departure) return "No confirmed departure";
    return (
      (b.scheduled_departure < Date.now() / 1000
        ? "Start unconfirmed · Scheduled "
        : "Scheduled ") + clock(b.scheduled_departure)
    );
  }
  if (!b.online) return "Trip started · Waiting for fresh GPS";
  const speed = b.location?.speed;
  if (speed == null) return "GPS active · Speed unknown";
  return speed >= 3
    ? "Moving · " + Math.round(speed) + " km/h"
    : speed === 0
      ? "Stopped"
      : "Moving slowly";
}
function whereabouts(b) {
  const panel = node("div", serviceState(b), "trackInfo");
  const next = b.stops.find((s) => !s.passed);
  if (b.online && next && next.meters != null && b.location?.offset <= 300) {
    panel.append(
      node(
        "small",
        next.meters <= 30
          ? "Near " + next.name
          : "Next · " +
              next.name +
              " · " +
              (next.meters / 1000).toFixed(1) +
              " km away",
      ),
    );
  }
  if (b.location && !sample) {
    panel.append(
      node(
        "small",
        "Last GPS · " +
          clock(b.location.ts) +
          " · " +
          b.location.lat.toFixed(5) +
          ", " +
          b.location.lon.toFixed(5),
      ),
    );
  }
  return panel;
}
function checkReminder() {
  const box = el("alertBox");
  box.hidden = !reminder;
  if (!reminder) return;
  const b = buses.find((bus) => bus.id === reminder.bus);
  const stop = b?.stops[reminder.index];
  let text = "Waiting for fresh GPS";
  let due = false;
  if (b && !b.cached) {
    if (reminder.trip && reminder.trip !== b.trip) text = "This trip has ended";
    else if (!stop || stop.name !== reminder.name)
      text = "Route changed · Select your stop again";
    else if (!b.trip) text = serviceState(b);
    else {
      reminder.trip = b.trip;
      if (b.online && stop.passed) text = "Bus has passed your stop";
      else if (b.online && stop.eta != null) {
        due = stop.eta <= 300;
        text =
          (due ? "Get ready · " : "Estimated arrival · ") +
          (stop.eta < 60 ? "Due now" : minutes(stop));
      } else if (b.online) text = "Arrival time unavailable";
    }
  }
  box.classList.toggle("due", due);
  const message =
    (sample ? "Demo · " : "") +
    reminder.number +
    " at " +
    reminder.name +
    " · " +
    text;
  if (el("message").textContent !== message)
    el("message").textContent = message;
}
el("cancel").onclick = () => {
  reminder = null;
  checkReminder();
};
function watchStop(b, index) {
  reminder = {
    bus: b.id,
    trip: b.trip,
    index,
    name: b.stops[index].name,
    number: b.number,
  };
  checkReminder();
  el("alertBox").scrollIntoView({ block: "nearest" });
}
function demoControls(b, board) {
  const steps = [
    "Preview departure",
    "Start demo bus",
    "Approach my stop",
    "Pass my stop",
    "Reset demo",
  ];
  const button = node("button", steps[b.preview || 0], "notify");
  button.onclick = () => {
    if (b.preview === 4) {
      location.reload();
      return;
    }
    if (!b.preview) {
      b.simBoard = board;
      b.scheduled_departure = Date.now() / 1000 + 600;
    }
    b.preview = (b.preview || 0) + 1;
    b.online = b.preview > 1;
    b.trip = b.online ? "demo" : null;
    b.location = b.online ? { speed: 24, offset: 0 } : null;
    b.stops.forEach((s, i) => {
      s.passed = b.online && i < b.simBoard + Number(b.preview === 4);
      s.eta =
        s.passed || !b.online
          ? null
          : Math.max(
              0,
              (b.preview === 2 ? 480 : b.preview === 3 ? 180 : -60) +
                (i - b.simBoard) * 360,
            );
      s.meters = s.eta == null ? null : Math.round((s.eta * 24) / 3.6);
    });
    if (b.preview === 1) watchStop(b, board);
    render();
  };
  return button;
}

function timeline(b, board, dest) {
  const article = node("article", "");
  const save = node(
    "button",
    stars.has(b.id) ? "★ Remove from saved" : "☆ Save bus",
  );
  save.onclick = () => {
    if (stars.has(b.id)) stars.delete(b.id);
    else stars.add(b.id);
    localStorage.setItem(key, JSON.stringify([...stars]));
    render();
  };
  article.append(save);
  if (sample) article.append(demoControls(b, board));
  else if (!b.cached && board >= 0 && (b.trip || b.scheduled_departure)) {
    const button = node(
      "button",
      "5 min alert · " + b.stops[board].name,
      "notify",
    );
    button.onclick = () => watchStop(b, board);
    article.append(button);
  }
  if (!sample || b.preview) article.append(whereabouts(b));
  b.stops.forEach((stop, i) => {
    const row = node(
      "div",
      stop.name,
      "stop" + (stop.passed ? " passed" : i === board ? " next" : ""),
    );
    if (i === dest && dest !== board) row.style.fontWeight = "bold";
    row.append(node("span", stop.passed ? "Passed" : minutes(stop)));
    article.append(row);
  });
  return article;
}
function render() {
  checkReminder();
  const from = clean(el("start").value),
    to = clean(el("end").value),
    q = clean(el("query").value);
  const matches = [];
  for (const b of buses) {
    if (saved && !stars.has(b.id)) continue;
    if (byNumber && !b.search.includes(q)) continue;
    let board = b.stops.findIndex(
      (s) => !s.passed && (byNumber || s.lookup.includes(from)),
    );
    if (b.preview && (byNumber || b.stops[b.simBoard].lookup.includes(from)))
      board = b.simBoard;
    if (board < 0 && !byNumber && (from || to)) continue;
    const dest =
      !byNumber && to
        ? b.stops.findIndex((s, i) => i > board && s.lookup.includes(to))
        : b.stops.length - 1;
    if (dest < 0) continue;
    matches.push({ b, board, dest, eta: b.stops[board]?.eta ?? Infinity });
  }
  matches.sort((x, y) => x.eta - y.eta);
  el("title").textContent =
    (saved ? "Saved" : "Services") + " · " + matches.length;
  const list = document.createDocumentFragment();
  for (const { b, board, dest } of matches.slice(0, limit)) {
    const card = document.createElement("details");
    const head = document.createElement("summary");
    const info = node("div", "");
    info.className = "info";
    info.append(
      node(
        "strong",
        (b.stops[board]?.name || b.line) + " → " + b.stops[dest].name,
      ),
    );
    info.append(
      node("small", b.line + " · " + (b.crowd || "Unknown") + " crowd"),
    );
    if (!sample || b.preview) info.append(node("small", serviceState(b)));
    const time = node(
      "div",
      b.cached
        ? "Saved route"
        : b.online
          ? minutes(b.stops[board])
          : b.trip
            ? "Offline"
            : b.scheduled_departure
              ? "Planned"
              : "Off duty",
      "eta",
    );
    time.append(node("small", "Stops ⌄"));
    head.append(node("span", b.number, "badge"), info, time);
    card.append(head);
    card.open = selected === b.id;
    if (card.open) card.append(timeline(b, board, dest));
    head.onclick = (e) => {
      e.preventDefault();
      selected = card.open ? null : b.id;
      render();
    };
    list.append(card);
  }
  if (!matches.length)
    list.append(
      node(
        "section",
        saved
          ? "No saved buses match. Open a service to save it."
          : buses.length
            ? "No direct bus found. Check the stop order or try another search."
            : "No services available.",
      ),
    );
  el("results").replaceChildren(list);
  el("more").hidden = matches.length <= limit;
}
function update(rows) {
  const names = new Set();
  buses = rows
    .filter((b) => b.stops.length)
    .map((b) => {
      b.search = clean(b.number + " " + b.line);
      for (const s of b.stops) {
        s.lookup = clean(s.name);
        names.add(s.name);
      }
      return b;
    });
  el("stops").replaceChildren(
    ...[...names].sort().map((n) => new Option(n, n)),
  );
  render();
}
if (sample) {
  el("status").textContent = "Offline demo · Sample routes and times";
  el("foot").textContent = "Sample data only · Tap a bus to see all stops";
  update(
    [
      [
        "21G",
        "City express",
        "Low",
        3,
        ["Central", "Egmore", "Museum", "Marina"],
      ],
      ["12B", "Town service", "Moderate", 7, ["Central", "Market", "Marina"]],
      ["5A", "Coastal line", "High", 9, ["Marina", "Museum", "Central"]],
      ["18K", "Airport link", "Low", 12, ["Market", "Park", "Airport"]],
    ].map(([number, line, crowd, wait, names], id) => ({
      id,
      number,
      line,
      crowd,
      online: true,
      stops: names.map((name, i) => ({ name, eta: 60 * (wait + i * 6) })),
    })),
  );
} else {
  const link = node("a", "Map, sign in & driver tools →");
  link.href = "/";
  el("foot").append(link);
  let catalog = localStorage.getItem("routes") || "[]";
  update(JSON.parse(catalog));
  let socket,
    last,
    delay = 1500;
  function connect() {
    clearTimeout(timer);
    if (document.hidden) return;
    const ws = (socket = new WebSocket(
      (location.protocol === "https:" ? "wss://" : "ws://") +
        location.host +
        "/ws/buses/live",
    ));
    let watchdog;
    function reset() {
      clearTimeout(watchdog);
      watchdog = setTimeout(() => ws.close(), 18000);
    }
    reset();
    ws.onmessage = (event) => {
      if (ws !== socket) return;
      reset();
      delay = 1500;
      el("status").textContent =
        "Connected · " + new Date().toLocaleTimeString();
      if (event.data === last) return;
      const rows = JSON.parse(event.data);
      update(rows);
      // Keep route order only. Live positions, loads and arrival times expire.
      const routes = rows.map(({ id, number, line, stops }) => ({
        id,
        number,
        line,
        stops: stops.map(({ name }) => ({ name })),
        cached: true,
      }));
      const serialized = JSON.stringify(routes);
      if (serialized !== catalog) {
        catalog = serialized;
        try {
          localStorage.setItem("routes", catalog);
        } catch {
          /* storage full */
        }
      }
      last = event.data;
    };
    ws.onclose = () => {
      clearTimeout(watchdog);
      if (socket !== ws) return;
      el("status").textContent = "Offline · Retrying automatically";
      last = null;
      update(JSON.parse(catalog));
      timer = setTimeout(connect, delay);
      delay = Math.min(delay * 2, 15000);
    };
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) socket?.close();
    else connect();
  });
  connect();
}

// Foreground-only GPS. Never associate the rider's position with a fleet vehicle.
const places = JSON.parse(localStorage.getItem("my-stops") || "[]");
let watch = null,
  previous,
  point,
  expiry,
  travelled = 0;
function metres(a, b) {
  const rad = Math.PI / 180;
  const h =
    Math.sin(((a.latitude - b.latitude) * rad) / 2) ** 2 +
    Math.cos(a.latitude * rad) *
      Math.cos(b.latitude * rad) *
      Math.sin(((a.longitude - b.longitude) * rad) / 2) ** 2;
  return 12742000 * Math.asin(Math.sqrt(Math.min(1, h)));
}
function destination() {
  const place = places[el("target").value];
  el("forget").hidden = !place;
  let text = "";
  if (point && place) {
    const d = metres(point, place);
    text =
      (d < 1000 ? Math.round(d) + " m" : (d / 1000).toFixed(1) + " km") +
      " to " +
      place.name;
    if (d <= 300) text = "Stop nearby · " + text;
  }
  el("remaining").textContent = text;
}
function loadPlaces() {
  el("target").replaceChildren(
    new Option("Choose a destination", ""),
    ...places.map((p, i) => new Option(p.name, i)),
  );
  destination();
}
loadPlaces();
el("target").onchange = destination;
el("pin").onsubmit = (e) => {
  e.preventDefault();
  const name = el("place").value.trim();
  if (!point || !name) return;
  const { latitude, longitude } = point;
  places.push({ name, latitude, longitude });
  localStorage.setItem("my-stops", JSON.stringify(places));
  el("place").value = "";
  loadPlaces();
  el("target").value = places.length - 1;
  destination();
};
el("forget").onclick = () => {
  places.splice(Number(el("target").value), 1);
  localStorage.setItem("my-stops", JSON.stringify(places));
  loadPlaces();
};
function loseFix(message) {
  clearTimeout(expiry);
  previous = point = null;
  el("speed").textContent = "—";
  el("savePlace").disabled = true;
  el("fix").textContent = message;
  destination();
}
function endRide(message) {
  if (watch !== null) navigator.geolocation.clearWatch(watch);
  watch = null;
  el("track").textContent = "Start my ride";
  loseFix(message);
}
function position({ coords, timestamp }) {
  if (watch === null) return;
  if (coords.accuracy > 60 || Date.now() - timestamp > 30000) {
    loseFix("Waiting for a more accurate GPS signal…");
    return;
  }
  point = coords;
  if (previous) {
    const delta = metres(point, previous.coords);
    const seconds = (timestamp - previous.timestamp) / 1000;
    if (
      seconds > 0 &&
      delta > Math.max(8, coords.accuracy, previous.coords.accuracy)
    ) {
      if (seconds <= 60 && delta / seconds < 50) travelled += delta;
      previous = null;
    }
  }
  if (!previous) previous = { coords, timestamp };
  el("distance").textContent = (travelled / 1000).toFixed(2);
  el("speed").textContent =
    coords.speed == null || coords.speed < 0
      ? "—"
      : Math.round(coords.speed * 3.6);
  el("savePlace").disabled = false;
  el("fix").textContent =
    "GPS active · Accuracy ±" + Math.ceil(coords.accuracy) + " m";
  destination();
  clearTimeout(expiry);
  expiry = setTimeout(() => loseFix("Waiting for a fresh GPS signal…"), 30000);
}
el("track").onclick = () => {
  if (watch !== null) return endRide("Ride ended. Distance is approximate.");
  if (!navigator.geolocation)
    return loseFix("Location is unavailable on this device.");
  travelled = 0;
  el("distance").textContent = "0.00";
  el("track").textContent = "End ride";
  loseFix("Finding your position…");
  watch = navigator.geolocation.watchPosition(
    position,
    (e) => {
      if (e.code === 1)
        endRide("Allow location in app settings to start a ride.");
      else loseFix("Waiting for GPS. Try moving near a window.");
    },
    { enableHighAccuracy: true, maximumAge: 0, timeout: 15000 },
  );
};
function showPage() {
  const riding = location.hash === "#ride";
  el("ride").hidden = !riding;
  el("search").hidden = riding;
  el("rideLink").textContent = riding ? "Find buses" : "My ride";
  el("rideLink").href = riding ? "#search" : "#ride";
  document.querySelector("h1").textContent = riding
    ? "My ride"
    : "Where are you going?";
  el("status").hidden = riding;
  if (!riding && watch !== null) endRide("Ride ended.");
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", showPage);
document.addEventListener("visibilitychange", () => {
  if (document.hidden && watch !== null)
    endRide("Ride stopped when the app was hidden.");
});
showPage();
