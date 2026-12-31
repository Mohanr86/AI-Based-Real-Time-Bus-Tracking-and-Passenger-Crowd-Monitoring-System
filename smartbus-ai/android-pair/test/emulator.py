"""Two isolated Android apps on one emulator, using only synthetic GPS."""
import time
import subprocess
import xml.etree.ElementTree as ET
import re
import sys
import os


def adb(*args):
    return subprocess.check_output(["adb", *args], text=True, timeout=20)


def shell(*args):
    return adb("shell", *args)


def find(pattern):
    for _ in range(9):
        shell("uiautomator", "dump", "/sdcard/window.xml")
        root = ET.fromstring(shell("cat", "/sdcard/window.xml"))
        for node in root.iter("node"):
            if re.search(pattern, node.get("text", "")):
                return node
        time.sleep(0.5)
    raise AssertionError("Missing UI element " + pattern)


def tap(pattern):
    item = find(pattern)
    x, y, endx, endy = map(int, re.findall(r"\d+", item.get("bounds")))
    shell("input", "tap", str((x+endx)//2), str((y+endy)//2))


def note(expected):
    for _ in range(30):
        lines = shell("dumpsys", "notification", "--noredact")
        if expected in lines:
            print("Verified",expected,flush=True)
            return
        time.sleep(1)
    raise AssertionError("Missing status " + expected)


def launch(package):
    shell("am","start","-n",package+"/"+driver+".MainActivity")
    time.sleep(1)


driver = "org.smartbus.chennai.lite"
rider = "org.smartbus.chennai.passenger"
try:
    adb("install","-g","releases/SmartBus-Pair.apk")
    adb("install","-g","/tmp/passenger.apk")
    shell("cmd","location","set-location-enabled","true")
    launch(driver)
    tap("Driver.*Start")
    tap("Start sharing GPS")
    code = find(r"^[A-Z2-9]{4}( [A-Z2-9]{4}){5}$").get("text").replace(" ","")
    adb("emu","geo","fix","80.0000","13.0000")
    note("GPS sharing active")
    launch(rider)
    tap("Passenger.*Follow")
    tap("Paste private")
    shell("input","text",code)
    shell("input","keyevent","4")
    tap("Pin my stop")
    adb("emu","geo","fix","80.0000","13.0000")
    shell("input","keyevent","3")
    note("Bus nearby")
    assert "org.smartbus.chennai.passenger" in shell("dumpsys","activity","services")
    print("PASS: Android paired trip and background proximity notification")
except Exception as error:
    print("::error::" + str(error).splitlines()[0][:180])
    for line in shell("logcat","-d","-s","AndroidRuntime:E").splitlines()[-6:]:
        print("::notice::"+line[:240])
    sys.exit(1)
