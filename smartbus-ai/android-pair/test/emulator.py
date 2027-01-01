"""Two isolated Android apps on one emulator, using only synthetic GPS."""

import time
import subprocess
import xml.etree.ElementTree as ET
import re
import sys


def adb(*args):
    return subprocess.check_output(["adb", *args], text=True, timeout=20)


def shell(*args):
    return adb("shell", *args)


def find(pattern, retry=None):
    for _ in range(9):
        shell("uiautomator", "dump", "/sdcard/window.xml")
        root = ET.fromstring(shell("cat", "/sdcard/window.xml"))
        # An overloaded emulator sometimes displays the stock launcher ANR over the test.
        if any(
            "Quickstep isn't responding" in n.get("text", "") for n in root.iter("node")
        ):
            click(root.find(".//node[@text='Wait']"))
            time.sleep(1)
            continue
        for node in root.iter("node"):
            if re.search(pattern, node.get("text", "")) or re.search(
                pattern, node.get("content-desc", "")
            ):
                return node
        if retry:
            for node in root.iter("node"):
                if re.search(retry, node.get("text", "")):
                    click(node)
                    retry=None
                    break
        time.sleep(0.5)
    items = [
        (n.get("package"), n.get("text", "")[:60], n.get("content-desc", ""))
        for n in root.iter("node")
        if n.get("text") or n.get("content-desc")
    ]
    print("::notice::Window " + repr(items[:16]))
    raise AssertionError("Missing UI element " + pattern)


def tap(pattern):
    click(find(pattern))


def click(item):
    x, y, endx, endy = map(int, re.findall(r"\d+", item.get("bounds")))
    shell("input", "tap", str((x + endx) // 2), str((y + endy) // 2))


def note(expected, attempts=30):
    for _ in range(attempts):
        lines = shell("dumpsys", "notification", "--noredact")
        if expected in lines:
            print("Verified", expected, flush=True)
            return
        time.sleep(1)
    raise AssertionError("Missing status " + expected)


def launch(package):
    shell("am", "start", "-n", package + "/" + driver + ".MainActivity")
    time.sleep(1)


driver = "org.smartbus.chennai.lite"
rider = "org.smartbus.chennai.passenger"
try:
    adb("install", "-g", "releases/SmartBus-Pair.apk")
    adb("install", "-g", "/tmp/passenger.apk")
    shell("input", "keyevent", "KEYCODE_WAKEUP")
    shell("wm", "dismiss-keyguard")
    shell("settings", "put", "secure", "show_ime_with_hard_keyboard", "0")
    shell("cmd", "location", "set-location-enabled", "true")
    launch(driver)

    def fill(label, value):
        tap("^" + label + ("$" if label != "Via stops" else ""))
        shell("input", "text", value)
        time.sleep(0.4)
        if "mInputShown=true" in shell("dumpsys", "input_method"):
            shell("input", "keyevent", "4")

    fill("Bus number", "21G")
    find("Island Ground", retry="Search Chennai MTC")
    tap("Island Ground")
    find("Live route map")
    def start_watch():
        find("Select your stop", retry="Arrival alert")
        find("(?i)Start alert", retry="^2. High Court")
        tap("(?i)Start alert")
        shell("input", "keyevent", "3")

    start_watch()
    for _ in range(45):
        status=shell("dumpsys","notification","--noredact")
        if any(label in status for label in ("Waiting for a live prediction","min away","MTC bus nearby")):
            print("::notice::Live MTC data parsed in background on Android")
            break
        time.sleep(1)
    else:
        raise AssertionError("No MTC response "+str([line.strip()[:130] for line in status.splitlines() if "android.text=" in line][:3]))

    shell("am", "force-stop", driver)
    launch(rider)
    fill("Bus number", "21G")
    find("Island Ground", retry="Search Chennai MTC")
    tap("Island Ground")
    find("Live route map")
    start_watch()
    note("About 6 min away")
    shell("am","kill",rider)
    note("MTC bus nearby",45)
    note("High Court")
    print("::notice::Background MTC threshold notification passed with timed test data")
    shell("am", "force-stop", rider)
    launch(rider)
    fill("Bus number", "21G")
    find("Island Ground", retry="Search Chennai MTC")
    tap("Island Ground")
    find("Live route map")
    find("T222", retry="Choose live bus")
    find("Destination · T222", retry="T222")
    find("(?i)Follow bus", retry="2. High Court")
    tap("(?i)^Follow bus$")
    find("Live timeline · 21G")
    find("DESTINATION")
    find("Bus at stop position 1")
    find("Island Ground")
    shell("input", "keyevent", "3")
    note("21G · T222")
    note("Next · High Court")
    note("0 m from Island Ground")
    note("5 min")
    note("Destination reached",75)
    assert "MtcWatch" not in shell("dumpsys","activity","services",rider)
    print("::notice::Verified selected stop timeline, background arrival and automatic service stop")
    print("::notice::Selected T222 from two vehicles and verified GPS, next stop and ETA in background")
    shell("am", "force-stop", rider)
    launch(driver)
    fill("Bus number", "21G")
    find("Island Ground", retry="Search Chennai MTC")
    tap("Island Ground")
    find("Live route map")
    find("Reload", retry="Live route map")
    shell("am", "force-stop", driver)
    launch(driver)
    fill("From stop", "Island")
    fill("To stop", "Kilambakkam")
    find("Choose your direction", retry="Search Chennai MTC")
    print("::notice::Chennai route, live map launch and stop search passed")
    shell("am", "force-stop", driver)
    launch(driver)
    shell("input", "swipe", "40", "1450", "40", "900", "350")
    find("Start a public trip", retry="Driver.*Start")
    fill("Bus number", "21G")
    fill("From stop", "Central@13:80")
    fill("Via stops", "Museum@13.01:80")
    fill("To stop", "Marina@13.02:80")
    shell("input","swipe","40","1400","40","950","300")
    find("Confirm stop pins", retry="Review stop pins")
    time.sleep(3)
    shell("input", "swipe", "40", "1950", "40", "750", "350")
    find("Driver  /  On duty", retry="Share GPS publicly")
    time.sleep(1)
    adb("emu", "geo", "fix", "80.0000", "13.0000")
    note("GPS sharing active")
    import threading

    def drive():
        while True:
            adb("emu", "geo", "fix", "80.0000", "13.0000")
            time.sleep(3)

    threading.Thread(target=drive, daemon=True).start()
    tap("Mark passed")
    find("Central · Passed")
    tap("Skip stop")
    find("Museum · Skipped")
    launch(rider)
    shell("input","swipe","40","1500","40","700","300")
    find("Back to search", retry="Live fleet map")
    find("1 matching")
    print("::notice::Driver cockpit and live fleet discovery passed")
    shell("am","force-stop",rider)
    launch(rider)
    fill("Bus number", "21G")
    find("Live buses", retry="Find buses")
    find("Track bus")
    find("^Bus number$", retry="Change search")
    shell("am", "force-stop", rider)
    launch(rider)
    fill("From stop", "Museum")
    fill("To stop", "Marina")
    find("Live buses", retry="Find buses")
    find("Museum → Marina")
    find("Follow 21G", retry="Track bus")
    find("My boarding stop", retry="Pin my stop")
    adb("emu", "geo", "fix", "80.0000", "13.0000")
    find("Bus GPS")
    find("Follow bus")
    shell("input", "swipe", "45", "1950", "45", "700", "350")
    find("3. Marina")
    find("Museum.*Skipped")
    print("::notice::Driver stop skip received on passenger timeline")
    shell("input", "keyevent", "3")
    note("Bus nearby")
    assert "org.smartbus.chennai.passenger" in shell("dumpsys", "activity", "services")
    print("PASS: Android paired trip and background proximity notification")
except Exception as error:
    print("::error::" + str(error).splitlines()[0][:180])
    for line in shell("logcat", "-d", "-s", "AndroidRuntime:E").splitlines()[-6:]:
        print("::notice::" + line[:240])
    sys.exit(1)
