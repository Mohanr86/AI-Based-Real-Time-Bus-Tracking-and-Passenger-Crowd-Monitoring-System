"""Start a disposable API on a free test port and redirect browser traffic to it."""

import os, secrets, tempfile, subprocess, time, uuid, socket
import httpx
from playwright.sync_api import sync_playwright


def exercise(root, password):
    with httpx.Client(base_url=root + "/api/v1/") as c:
        for _ in range(100):
            try:
                c.get("buses").raise_for_status()
                break
            except httpx.ConnectError:
                time.sleep(0.1)

        def post(path, **data):
            r = c.post(path, json=data)
            r.raise_for_status()
            return r.json()

        def login(name):
            token = post("auth/login", name=name, password=password)["token"]
            c.headers["Authorization"] = "Bearer " + token

        login("admin")
        d = post("admin/drivers", name="test", password=password)
        r = post(
            "routes",
            name="TestRoute",
            stops=[
                {"lat": 13, "lon": 80 + i * 0.01, "name": n}
                for i, n in enumerate("ABC")
            ],
        )
        bus = post(
            "buses", number="TestBus", driver=d["id"], route=r["id"], capacity=40
        )["id"]
        login("test")
        trip = post("trips/start", bus=bus)

        def send(path, **kw):
            post(
                "telemetry/" + path,
                ts=time.time(),
                uid=str(uuid.uuid4()),
                bus=bus,
                **kw,
            )

        send("gps", lat=13, lon=80, speed=20)
        send("passenger-count", initial=10)
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium")
            )
            page = browser.new_page()
            page.set_default_timeout(12000)
            page.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
            page.goto(root)
            page.get_by_text("1 live buses", exact=False).wait_for()
            page.locator("button").filter(has_text="TestBus").click()
            page.get_by_text("10 / 40 passengers", exact=False).wait_for()
            page.locator(
                ".leaflet-overlay-pane circle, .leaflet-overlay-pane path"
            ).first.wait_for()
            send("gps", lat=13, lon=80.01, speed=22)
            page.get_by_text("50% complete", exact=False).wait_for()
            post("trips/" + str(trip["id"]) + "/end")
            page.get_by_text("Off duty", exact=False).wait_for()
            browser.close()
            print("PASS: isolated telemetry, count, live map, progress and end trip")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        password = secrets.token_hex(16)
        env = dict(
            os.environ,
            ADMIN_PASSWORD=password,
            JWT_SECRET=secrets.token_hex(32),
            DATABASE_URL="sqlite:///" + tmp + "/test.db",
            CACHE_URL="memory://",
        )
        command = (
            'from backend.app.main import app;from fastapi.staticfiles import StaticFiles;app.mount("/",StaticFiles(directory="frontend/dist",html=True));import uvicorn;uvicorn.run(app,port='
            + str(port)
            + ")"
        )
        server = subprocess.Popen([".venv/bin/python", "-c", command], env=env)
        try:
            exercise(f"http://127.0.0.1:{port}", password)
        finally:
            server.terminate()
            server.wait()
