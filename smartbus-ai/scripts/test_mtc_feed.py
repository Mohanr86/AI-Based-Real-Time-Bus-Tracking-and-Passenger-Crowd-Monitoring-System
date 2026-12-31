"""Check current public map format without recording locations."""
import urllib.request, json, time

def read(path):
    request = urllib.request.Request("https://maps.reclaim.city/mapsv2/"+path,headers={"User-Agent":"SmartBusLive/5.3 (org.smartbus.chennai.lite)"})
    with urllib.request.urlopen(request,timeout=20) as response:
        return json.load(response)

feed=read("live/vehicles.json")
rows=feed["v"]
print("::notice::Format",feed.get("fmt"),"age",round(time.time()-feed["t"]),"vehicles",len(rows),"with predictions",sum(bool(v[7]) for v in rows),"115",sum(str(v[1])=="115" for v in rows))
routes=read("data/route_stops.json")
print("::notice::21G",routes["115"]["d"][0]["s"][:2])
assert feed["fmt"]==2 and rows

# Exercise the app parser using the same response, keeping vehicle data in memory.
import subprocess
import sys
if "--java" in sys.argv:
    codes = [c for c in dict.fromkeys(str(v[1]) for v in rows if v[7]) if routes.get(c,{}).get("d")][:40]
    feed["routes"]={c:routes[c] for c in codes}
    subprocess.run(["java","-ea","-cp","/tmp/mtc:/tmp/json.jar","org.smartbus.chennai.lite.BusTest","live"],
                   input=json.dumps(feed).encode(),check=True)
