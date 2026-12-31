"""Use packaged Lite assets in Chromium. All routes and socket data are isolated."""

import os
import zipfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

with zipfile.ZipFile("releases/SmartBus-Lite.apk") as apk:
    html = apk.read("assets/quick.html")
    js = apk.read("assets/quick.js")


def bundled(route):
    path = urlsplit(route.request.url).path
    if path == "/quick.html":
        route.fulfill(body=html, content_type="text/html")
    elif path == "/quick.js":
        route.fulfill(body=js, content_type="application/javascript")
    else:
        route.abort()


with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium")
    )
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", bundled)
    page.set_default_timeout(4000)
    page.goto("https://smartbus.invalid/quick.html")
    assert page.locator("details").count() == 4
    page.screenshot(path="docs/screenshots/quick.png")
    page.fill("#start", "central")
    page.fill("#end", "marina")
    assert page.locator("details").count() == 2
    page.click("#swap")
    assert page.locator("details").count() == 1
    page.click("summary")
    page.click("article button")
    page.reload()
    page.click("#saved")
    assert "5A" in page.locator("summary").inner_text()
    page.click("#saved")
    page.click("#number")
    page.fill("#query", "21g")
    page.click("summary")
    assert page.locator(".stop").count() == 4
    page.screenshot(path="docs/screenshots/stops.png")
    page.click(".notify")
    assert "Scheduled" in page.inner_text("#message")
    page.click(".notify")
    assert "Moving" in page.inner_text(".trackInfo")
    assert "8 min" in page.inner_text("#message")
    page.click(".notify")
    assert "Get ready" in page.inner_text("#message")
    page.screenshot(path="docs/screenshots/boarding.png", full_page=True)
    page.click(".notify")
    assert "passed" in page.inner_text("#message")
    page.click("#cancel")
    for w in [320, 360, 412]:
        page.set_viewport_size({"width": w, "height": 780})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not page.locator('input[type=url], a[href="/connect"]').count()
    page.context.grant_permissions(["geolocation"])
    page.context.set_geolocation({"latitude": 13, "longitude": 80, "accuracy": 5})
    page.click("#rideLink")
    page.click("#track")
    page.wait_for_selector("#savePlace:enabled")
    page.fill("#place", "My stop")
    page.click("#savePlace")
    assert "Stop nearby" in page.inner_text("#remaining")
    # Feed timed fixes directly so browser location overrides cannot reset a watch.
    page.evaluate("""() => {
      const timestamp = Date.now();
      previous = null;
      for (const [offset, latitude] of [[-10000,13],[0,13.001]]) {
        position({timestamp:timestamp+offset, coords:{latitude,longitude:80,accuracy:5,speed:11}});
      }
    }""")
    assert page.inner_text("#distance") == "0.11"
    assert page.inner_text("#speed") == "40"
    assert "111 m" in page.inner_text("#remaining")
    page.set_viewport_size({"width": 390, "height": 920})
    page.screenshot(path="docs/screenshots/ride.png", full_page=True)
    page.click("#track")
    assert page.locator("#savePlace").is_disabled()
    page.reload()
    page.select_option("#target", label="My stop")
    page.click("#forget")
    assert page.locator("#target option").count() == 1
    page.click("#rideLink")
    page.wait_for_selector("#finder")
    page.route_web_socket(
        "**/ws/buses/live",
        lambda ws: ws.send(
            '[{"id":1,"line":"Town","number":"42","trip":7,"location":{"lat":13,"lon":80,"ts":1700000000,"speed":16,"offset":0},"online":true,"crowd":"Low","stops":[{"name":"A","eta":60},{"name":"B","eta":120}]}]'
        ),
    )
    page.goto("https://live.invalid/quick.html")
    page.get_by_text("42", exact=True).wait_for()
    assert "Connected" in page.inner_text("#status")
    assert page.evaluate("JSON.parse(localStorage.routes)[0].stops[0]") == {"name": "A"}
    page.click("summary")
    page.click(".notify")
    assert "Get ready" in page.inner_text("#message")
    page.evaluate("buses[0].online=false;render()")
    assert "Waiting" in page.inner_text("#message")
    page.evaluate("buses[0].trip=8;render()")
    assert "ended" in page.inner_text("#message")
    page.click("#cancel")
    times = page.evaluate("""() => {
      update(Array.from({length:1000}, (_, id) => ({id,number:String(id),line:'Bus',online:true,
        stops:Array.from({length:20},(_,i)=>({name:'Stop '+i,eta:i*120}))})));
      const durations=[];
      for(let i=0;i<50;i++) {
        const start=performance.now();
        document.querySelector('#end').value = 'stop '+(1+i%19);
        filter();
        durations.push(performance.now()-start);
      }
      return durations.sort((a,b)=>a-b);
    }""")
    assert page.locator("details").count() == 20
    page.click("#more")
    assert page.locator("details").count() == 40
    assert not errors, errors
    print("PASS. Median and p95 filter + DOM update (ms)", times[24], times[47])
    browser.close()
