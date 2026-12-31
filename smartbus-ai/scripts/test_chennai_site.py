"""Open one published route as a passenger. Report only aggregate coverage."""
from playwright.sync_api import sync_playwright
from urllib.parse import urlparse

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width":390,"height":800})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)[:100]))
    try:
        response=page.goto("https://maps.reclaim.city/mapsv2/?route=21G&w=115",wait_until="domcontentloaded",timeout=50000)
        print("::notice::Map host %s HTTP %s"%(urlparse(page.url).hostname,response.status))
        assert response.ok
        page.get_by_text("Island Ground", exact=False).first.wait_for(state="attached",timeout=50000)
        count=page.locator("#lv-onroute .seclbl b").inner_text(timeout=40000)
        print("::notice::21G live reports "+str(int(count)))
        if int(count):
            page.locator("#lv-onroute [data-bus]").first.evaluate("(el)=>el.click()")
            page.locator("#lv-onroute").wait_for(state="detached",timeout=15000)
            print("::notice::Opened a reporting bus")
        page.goto("https://maps.reclaim.city/mapsv2/?stop=13.0848,80.2833",wait_until="domcontentloaded")
        page.get_by_text("Live arrivals",exact=False).first.wait_for(state="attached",timeout=50000)
        print("::notice::Opened stop arrivals")
    except Exception as e:
        print("::error::"+repr(e)[:300])
        raise
    finally:
        browser.close()
