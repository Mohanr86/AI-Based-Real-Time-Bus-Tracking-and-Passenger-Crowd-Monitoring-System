"""Use a running local Vite and an isolated test API."""

import os
import zipfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium")
    )
    page = browser.new_page()
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda e: errors.append(e))
    page.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
    base = os.getenv("BASE_URL", "http://localhost:5173")
    if os.getenv("LITE_APK"):
        page.context.grant_permissions(["local-network-access"], origin=base)
        page.set_viewport_size({"width": 390, "height": 850})
        with zipfile.ZipFile(os.environ["LITE_APK"]) as apk:
            files = {
                "/" + path.removeprefix("assets/"): apk.read(path)
                for path in apk.namelist()
                if path.startswith("assets/")
            }

        def bundled(route):
            path = urlsplit(route.request.url).path
            if path.startswith(("/api/", "/ws/")):
                return route.continue_()
            mime = "text/html"
            if path.endswith(".js"):
                mime = "application/javascript"
            if path.endswith(".css"):
                mime = "text/css"
            route.fulfill(body=files.get(path, files["/index.html"]), content_type=mime)

        page.route(base + "/**", bundled)
    page.goto(base)
    page.get_by_text("Connected", exact=False).first.wait_for()
    page.get_by_text("Sign in").first.click()
    page.get_by_placeholder("Username").first.fill("admin")
    page.locator("input[type=password]").first.fill(os.environ["ADMIN_PASSWORD"])
    page.get_by_role("button", name="Sign in").click()
    page.get_by_text("Fleet overview").wait_for()
    for name in ("Morning shift","Evening shift","All shifts"):
        button=page.get_by_role("button",name=name,exact=True)
        button.click()
        assert button.get_attribute("aria-pressed")=="true"
    grouping = page.get_by_label("Demand grouping")
    for period in ("weekly", "monthly"):
        grouping.select_option(period)
        page.get_by_text("Only events in the selected period", exact=False).wait_for()
    grouping.select_option("hours")
    page.get_by_role("link", name="Explore").click()
    page.get_by_placeholder("Bus number, route or stop").fill("no-match")
    page.get_by_text("No matches").wait_for()
    assert not errors, errors
    browser.close()
    print("PASS: socket, admin login, dashboard, navigation and search")
