"""Select an active vehicle using successive live reports. No replay or generated fixes."""
import json, math, re, shlex, subprocess, time, urllib.request
from pathlib import Path

pkg="org.smartbus.chennai.lite"
def adb(*args):
    return subprocess.check_output(["adb",*args],timeout=35)
def shell(*args):
    return adb("shell",shlex.join(args)).decode()
def get(path):
    r=urllib.request.Request("https://maps.reclaim.city/mapsv2/"+path,headers={"User-Agent":"SmartBusLive/5.3 (org.smartbus.chennai.lite)"})
    with urllib.request.urlopen(r,timeout=25) as resp:
        return json.load(resp)
def fleet():
    data=get("live/vehicles.json?t="+str(int(time.time()/10)))
    assert data["fmt"]==2 and abs(time.time()-data["t"])<120
    return {v[0]:v for v in data["v"] if len(v)>7 and v[7] and not set(v[6])&set("npu")}
def dist(a,b):
    return math.hypot((a[2]-b[2])*111000,(a[3]-b[3])*108000)

numbers={r[2][4:]:r[1] for r in (l.split("\t") for l in Path("assets/chennai.tsv").read_text().splitlines()) if r[0]=="R"}
routes=get("data/route_stops.json")
def choose():
    old=fleet()
    for _ in range(4):
        time.sleep(30)
        current=fleet()
        choices=[]
        for key,v in current.items():
            a=old.get(key)
            code=str(v[1])
            if not a or a[1]!=v[1] or code not in routes or code not in numbers:continue
            if not 0<=time.time()-v[5]<40 or v[5]<=a[5]:continue
            if not 4<dist(v,a)/(v[5]-a[5])<11:continue
            stops=routes[code]["d"][0]["s"]
            for idx,delta in zip(v[7][::2],v[7][1::2]):
                eta=v[5]+delta-time.time()
                if not 100<eta<170 or not 2<=idx<len(stops)-1:continue
                stop=stops[idx]
                if not 480<dist(v,stop)<1000 or dist(a,stop)-dist(v,stop)<70:continue
                if len(stop[1])>25 or not re.fullmatch("[A-Za-z0-9 .()-]+",stop[1]):continue
                if dist(stop,stops[idx+1])<400 or dist(stop,stops[idx-1])<350:continue
                score=abs(eta-135)+abs(dist(v,stop)-900)/25+len(stop[1])
                choices.append((score,code,key,idx,stop))
        if choices:return min(choices)
        old=current
    raise RuntimeError("No suitable fresh approaching bus")

adb("install","-g","../releases/SmartBus-Pair.apk")
shell("input","keyevent","KEYCODE_WAKEUP")
shell("wm","dismiss-keyguard")
shell("settings","put","system","screen_off_timeout","900000")
shell("wm","density","350")
shell("settings","put","system","font_scale","1.0")
out=Path("/tmp/live")
out.mkdir(exist_ok=True)
def clear_launcher_warning():
    import xml.etree.ElementTree as ET
    if "Quickstep" not in shell("dumpsys","window","windows"):return
    shell("uiautomator","dump","/sdcard/check.xml")
    xml=shell("cat","/sdcard/check.xml")
    if "Quickstep isn't responding" in xml:
        wait=ET.fromstring(xml).find(".//node[@text='Wait']")
        if wait is not None:
            x,y,u,v=map(int,re.findall(r"\d+",wait.get("bounds")))
            shell("input","tap",str((x+u)//2),str((y+v)//2))
            time.sleep(1)
def capture(tag):
    clear_launcher_warning()
    (out/(tag+".png")).write_bytes(adb("exec-out","screencap","-p"))
for attempt in range(4):
    for path in out.glob("*.png"):path.unlink()
    _,code,bus,idx,stop=choose()
    print("::notice::Selected route",numbers[code],"to",stop[1],"using two GPS reports",flush=True)
    time.sleep(15)
    shell("am","force-stop",pkg)
    shell("am","start","-n",pkg+"/.MainActivity","--es","bus",str(bus),"--es","code",code,
          "--es","number",numbers[code],"--es","lat",str(stop[2]),"--es","lon",str(stop[3]),
          "--es","stop",stop[1],"--ei","index",str(idx))
    time.sleep(2)
    clear_launcher_warning()
    start=time.monotonic()
    seen=set()
    nearby=False
    arrived=False
    while time.monotonic()-start<230:
        time.sleep(2)
        notes=shell("dumpsys","notification","--noredact")
        if "Destination reached" in notes and len(seen)>=1:
            time.sleep(2)
            capture("z-arrival")
            time.sleep(5)
            capture("z-final")
            shell("cmd","statusbar","expand-notifications")
            time.sleep(1)
            capture("z-notification")
            shell("cmd","statusbar","collapse")
            arrived=True
            break
        if not nearby and "MTC bus nearby" in notes:
            nearby=True
            time.sleep(1)
            shell("cmd","statusbar","expand-notifications")
            time.sleep(1.2)
            capture("001-nearby")
            shell("cmd","statusbar","collapse")
            time.sleep(1.5)
        matches=re.findall(r'GPS (\d\d:\d\d:\d\d)',notes)
        shell("uiautomator","dump","/sdcard/ui.xml")
        xml=shell("cat","/sdcard/ui.xml")
        matches=re.findall(r'GPS (\d\d:\d\d:\d\d)',xml) or matches
        if "Destination reached" in xml:
            capture("z-final")
            shell("cmd","statusbar","expand-notifications")
            time.sleep(1)
            capture("z-notification")
            shell("cmd","statusbar","collapse")
            arrived=True
            break
        if matches and matches[-1] not in seen:
            stamp=matches[-1]
            seen.add(stamp)
            time.sleep(6 if len(seen)==1 else 2)
            capture("%03d-gps"%len(seen))
        if len(seen)>=2 and time.monotonic()-start>170 and "ETA unavailable" in notes:break
        if not seen and time.monotonic()-start>70:break
        if not matches and len(seen)>1 and "No fresh GPS" in notes:break
    print("::notice::Distinct GPS timestamps",len(seen),"nearby",nearby,"arrival",arrived,flush=True)
    shell("am","force-stop",pkg)
    if nearby and (len(seen)>=2 or arrived):
        import shutil
        best=Path("/tmp/best")
        if not best.exists() or (arrived and len(seen)>=2) or (not (best/"z-notification.png").exists() and (arrived or len(seen)>len(list(best.glob("*gps.png"))))):
            if best.exists():shutil.rmtree(best)
            shutil.copytree(out,best)
        if arrived and len(seen)>=2:break
    time.sleep(30)
if not Path("/tmp/best").exists():raise RuntimeError("No confirmed GPS updates")
print("::notice::Reviewed capture includes final arrival",Path("/tmp/best/z-notification.png").exists())
