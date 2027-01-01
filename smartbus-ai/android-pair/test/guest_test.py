from playwright.sync_api import sync_playwright
from urllib.parse import quote
import subprocess
url="https://rawcdn.githack.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/2cca43e9dd6682fe163d5034c5d2ddccf95272e9/index.html"
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page()
    page.on("pageerror",lambda e:print("::warning::"+str(e)[:120]))
    proc=subprocess.Popen(["java","-cp","/tmp/guest","org.smartbus.chennai.lite.GuestTest"],stdout=subprocess.PIPE,text=True)
    try:
        key=proc.stdout.readline().strip()
        response=page.goto(url+"#bus=TEST&key="+quote(key,safe=""),wait_until="domcontentloaded",timeout=60000)
        print("::notice::Guest link HTTP",response.status)
        print("::notice::Page title",page.title()[:80],"content"," ".join(page.locator("body").inner_text().split())[:250])
        if "External Content Notice" in page.title():
            page.get_by_text("Open the page",exact=True).first.click(timeout=12000)
            page.wait_for_timeout(5000)
            print("::notice::After confirmation",page.title()[:70],"fragment present", "#bus=" in page.url," ".join(page.locator("body").inner_text().split())[:180])
        page.wait_for_function('document.body.innerText.includes("Last GPS")',timeout=55000)
        assert page.locator(".pin").count()==1
        print("::notice::Received and verified live test vehicle on guest map")
    except Exception as error:
        print("::error::"+str(error)[:160]+" "+page.locator("body").inner_text()[:150])
        raise
    finally:
        proc.terminate()
        b.close()
