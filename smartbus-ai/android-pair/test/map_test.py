"""Test the actual APK map without relying on an external tile service."""

from pathlib import Path
from zipfile import ZipFile
from playwright.sync_api import sync_playwright

apk = Path(__file__).resolve().parents[2] / "releases/SmartBus-Pair.apk"
with ZipFile(apk) as archive:
    assets = {
        n: archive.read("assets/" + n)
        for n in ("map.html", "leaflet.js", "leaflet.css")
    }


def serve(route):
    path = route.request.url.split("/")[-1]
    if path not in assets:
        return route.abort()
    route.fulfill(
        body=assets[path],
        content_type={
            "map.html": "text/html",
            "leaflet.js": "application/javascript",
            "leaflet.css": "text/css",
        }[path],
    )


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium")
    page = browser.new_page(viewport={"width": 350, "height": 310})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", serve)
    page.goto("https://map.smartbus.invalid/map.html")
    page.evaluate("init(['First','Via','Last'],[[13,80],[13.01,80],[13.02,80]],false)")
    assert page.locator(".pin").count() == 3
    page.evaluate("move(1000,13,80,false)")
    assert page.locator(".bus").count() == 1
    def wait_for(expr):
        for _ in range(80):
            if page.evaluate(expr):
                return
            page.wait_for_timeout(50)
        raise AssertionError(expr)

    page.click("#follow")
    page.evaluate("move(3000,13.01,80,false)")
    wait_for(
        "vehicle.getLatLng().lat>13 && vehicle.getLatLng().lat<13.01"
    )
    wait_for("vehicle.getLatLng().lat===13.01")
    page.evaluate("move(2000,13,80,false)")
    assert page.evaluate("vehicle.getLatLng().lat===13.01")
    page.evaluate("move(0,0,0,true)")
    assert page.locator(".bus.old").count() == 1
    page.evaluate("focusStop(1)")
    assert page.locator(".leaflet-popup-content").inner_text() == "2. Via"
    page.goto("https://map.smartbus.invalid/map.html")
    page.evaluate("init(['First','Last'],[null,null],true)")
    page.mouse.click(170, 150)
    page.evaluate("choose(1)")
    page.mouse.click(190, 180)
    assert page.evaluate("coords.every(Boolean) && coords[0][0]!==coords[1][0]")
    page.goto("https://map.smartbus.invalid/map.html")
    page.evaluate("init(['A','B'],[[13,80],[13.02,80]],false);showRoad([[13,80],[13.01,80.01],[13.02,80]])")
    assert page.evaluate("line.getLatLngs().length===3 && document.querySelector('#follow').hidden")
    page.evaluate("trackMtc(60000,13,80,1)")
    assert page.locator(".pin.current").count()==1
    assert page.locator("#hint").inner_text().endswith("IST")
    page.evaluate("trackMtc(90000,13.01,80.01,1)")
    wait_for("vehicle.getLatLng().lat===13.01")
    page.goto("https://map.smartbus.invalid/map.html")
    page.evaluate("init([],[],false);fleet([['id',13,80,'42','College',false],['other',13.1,80,'51','School',true]])")
    assert page.locator(".bus").count()==2
    page.evaluate("fleet([['id',13.05,80,'42','College',false]])")
    assert page.locator(".bus").count()==1
    assert page.evaluate("fleetPins.get('id').getLatLng().lat===13.05")
    assert not errors, errors
    print(
        "PASS: pin editor, three stop markers, interpolation, follow, stale state, stop focus"
    )
    browser.close()
