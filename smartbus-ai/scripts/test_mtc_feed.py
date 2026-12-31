"""Check current public map format without recording locations."""
import urllib.request, json, time

def read(path):
    request = urllib.request.Request("https://maps.reclaim.city/mapsv2/"+path,headers={"User-Agent":"SmartBusLive/5.1 (org.smartbus.chennai.lite)"})
    with urllib.request.urlopen(request,timeout=20) as response:
        return json.load(response)

feed=read("live/vehicles.json")
rows=feed["v"]
print("::notice::Format",feed.get("fmt"),"age",round(time.time()-feed["t"]),"vehicles",len(rows),"with predictions",sum(bool(v[7]) for v in rows),"115",sum(str(v[1])=="115" for v in rows))
routes=read("data/route_stops.json")
print("::notice::21G",routes["115"]["d"][0]["s"][:2])
assert feed["fmt"]==2 and rows
