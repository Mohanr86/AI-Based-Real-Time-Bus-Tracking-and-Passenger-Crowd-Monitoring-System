"""Use a running local Vite and an isolated test API."""

import os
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
    page.goto(os.getenv("BASE_URL", "http://localhost:5173"))
    page.get_by_text("Connected", exact=False).first.wait_for()
    page.get_by_text("Sign in").first.click()
    page.get_by_placeholder("Username").first.fill("admin")
    page.locator("input[type=password]").first.fill(os.environ["ADMIN_PASSWORD"])
    page.get_by_role("button", name="Sign in").click()
    page.get_by_text("Fleet overview").wait_for()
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
