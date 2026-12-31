"""Open one published route as a passenger. Report only aggregate coverage."""
from playwright.sync_api import sync_playwright
from urllib.parse import urlparse

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width":390,"height":800})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)[:100]))
    try:
        response=page.goto("https://maps.reclaim.city/mapsv2/?route=21G",wait_until="domcontentloaded",timeout=50000)
        print("::notice::Map host %s HTTP %s"%(urlparse(page.url).hostname,response.status))
        page.wait_for_timeout(24000)
        body=page.locator("body").inner_text()
        print("::notice::Route present %s. Page text %s. Errors %s"%("21G" in body," ".join(body.split())[:350],errors[:2]))
        assert response.ok and "21G" in body
    except Exception as e:
        print("::error::"+repr(e)[:300])
        raise
    finally:
        browser.close()
