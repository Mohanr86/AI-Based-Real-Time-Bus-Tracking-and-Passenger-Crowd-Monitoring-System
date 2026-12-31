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
    const time = node(
      "div",
      b.online ? minutes(b.stops[board]) : b.trip ? "Offline" : "Off duty",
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
  el("connect").textContent = "Change server";
  const link = node("a", "Map, sign in & driver tools →");
  link.href = "/";
  el("foot").append(link);
  let socket,
    last,
    delay = 1500;
  function connect() {
    clearTimeout(timer);
    if (document.hidden) return;
    const ws = (socket = new WebSocket(
      "wss://" + location.host + "/ws/buses/live",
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
      update(JSON.parse(event.data));
      last = event.data;
    };
    ws.onclose = () => {
      clearTimeout(watchdog);
      if (socket !== ws) return;
      el("status").textContent = "Reconnecting · Check your server address";
      last = null;
      update([]);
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
