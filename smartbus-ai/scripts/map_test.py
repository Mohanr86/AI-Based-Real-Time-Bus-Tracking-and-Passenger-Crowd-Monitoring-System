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
            errors = []
            page.on(
                "pageerror",
                lambda exc: (print(str(exc), flush=True), errors.append(str(exc))),
            )

            def capture(name):
                directory = os.getenv("SMARTBUS_SCREENSHOTS")
                if directory:
                    page.set_viewport_size({"width": 412, "height": 900})
                    page.evaluate("window.scrollTo(0,0)")
                    page.wait_for_timeout(400)
                    if name == "passenger":
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.screenshot(
                        path=f"{directory}/{name}.png", animations="disabled"
                    )
                    page.set_viewport_size({"width": 1280, "height": 720})

            page.goto(root)

            def signin(name):
                page.get_by_role("link", name="Sign in").click()
                if name == "admin":
                    capture("account")
                page.get_by_placeholder("Username").first.fill(name)
                page.locator("input[type=password]").first.fill(password)
                page.get_by_role("button", name="Sign in").click()

            signin("admin")
            page.get_by_text("Audit history").wait_for()
            page.get_by_text("Prediction errors").wait_for()
            capture("operations")
            with page.expect_download() as download:
                page.get_by_role("button", name="CSV").click()
            assert "TestBus" in download.value.path().read_text()
            page.evaluate("window.print=()=>window.printRequested=true")
            page.get_by_role("button", name="Print / PDF").click()
            assert page.evaluate("window.printRequested")
            assert page.pdf().startswith(b"%PDF")
            page.get_by_role("link", name="admin").click()
            page.get_by_label("Theme").select_option("dark")
            page.get_by_role("button", name="Save preferences").click()
            page.wait_for_selector("html[data-theme=dark]")
            page.get_by_role("button", name="Sign out").click()
            signin("test")
            page.get_by_placeholder("Report only when safely stopped").wait_for()
            capture("driver")
            page.get_by_placeholder("Report only when safely stopped").fill(
                "Check tyres"
            )
            page.get_by_role("button", name="Report issue").click()
            page.get_by_text("Sent to operations").wait_for()
            page.get_by_role("link", name="Explore").click()
            page.get_by_text("1 live buses", exact=False).wait_for()
            page.locator("button").filter(has_text="TestBus").click()
            page.get_by_text("10 / 40 passengers", exact=False).wait_for()
            page.locator(
                ".leaflet-overlay-pane circle, .leaflet-overlay-pane path"
            ).first.wait_for()
            page.get_by_role("button", name="Save route TestRoute").click()
            page.get_by_role("button", name="Unsave route TestRoute").wait_for()
            quick = browser.new_page(viewport={"width": 390, "height": 844})
            quick.set_default_timeout(12000)
            quick.goto(root + "/quick.html")
            quick.fill("#start", "B")
            quick.click("summary")
            quick.get_by_text("Moving · 20 km/h", exact=False).first.wait_for()
            quick.click(".notify")
            quick.get_by_text("Get ready", exact=False).wait_for()
            send("gps", lat=13, lon=80.01, speed=22)
            quick.get_by_text("Near B", exact=False).wait_for()
            page.get_by_text("50% complete", exact=False).wait_for()
            capture("passenger")
            post("trips/" + str(trip["id"]) + "/end")
            quick.get_by_text("This trip has ended", exact=False).wait_for()
            quick.close()
            page.get_by_role("button", name="TestRoute TestBus · Off duty").wait_for()
            page.get_by_text("— / 40 passengers · Off duty").wait_for()
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_function(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            assert not errors, errors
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
