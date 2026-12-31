"""Build the open Chennai route index from a pinned GTFS download. No live fixes."""
import csv
import hashlib
import io
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

SOURCE = "https://raw.githubusercontent.com/reclaimchennai/India_GTFS/ff01d731f8fdcc2777bfa81de968d01ff5ed146e/tamil-nadu/chennai/mtc-bus.zip"
SHA = "80892e8023dd76cb9f91d7c642bdb241f387113e0437ca52eb4db20381fa07e7"


def encode(points):
    result = []
    previous = [0, 0]
    for point in points:
        for i, value in enumerate(point):
            v = round(value * 100000)
            delta = v - previous[i]
            previous[i] = v
            n = (delta << 1) if delta >= 0 else ~(delta << 1)
            while n >= 32:
                result.append(chr((n & 31) + 95))
                n >>= 5
            result.append(chr(n + 63))
    return "".join(result)


def build(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected archive, recheck source and schema first")
    archive = zipfile.ZipFile(path)
    def rows(name):
        return csv.DictReader(io.TextIOWrapper(archive.open(name+".txt"), encoding="utf-8-sig"))
    numbers = {r["route_id"]: r["route_short_name"] for r in rows("routes")}
    stops = {r["stop_id"]: (" ".join(r["stop_name"].split()), float(r["stop_lat"]),float(r["stop_lon"])) for r in rows("stops")}
    trips = {r["trip_id"]:(numbers[r["route_id"]],r["shape_id"]) for r in rows("trips")}
    patterns = defaultdict(list)
    for r in rows("stop_times"):
        patterns[r["trip_id"]].append((int(r["stop_sequence"]),r["stop_id"]))
    routes = set()
    for trip,seq in patterns.items():
        if len(seq)>=2:
            routes.add((*trips[trip],tuple(s for _,s in sorted(seq))))
    shapes = defaultdict(list)
    for r in rows("shapes"):
        shapes[r["shape_id"]].append((int(r["shape_pt_sequence"]),float(r["shape_pt_lat"]),float(r["shape_pt_lon"])))
    base = Path(__file__).parent/"assets"
    with (base/"chennai.tsv").open("w",encoding="utf8") as out:
        for sid,(name,lat,lon) in sorted(stops.items()):
            if not (12 < lat < 14 and 79 < lon < 81): raise ValueError(sid)
            print("S",sid,name,lat,lon,sep="\t",file=out)
        for number,shape,ids in sorted(routes):
            assert all(s in stops for s in ids)
            print("R",number,shape,",".join(ids),sep="\t",file=out)
    with (base/"paths.tsv").open("w",encoding="utf8") as out:
        for shape,pts in sorted(shapes.items()):
            print(shape,encode((x,y) for _,x,y in sorted(pts)),sep="\t",file=out)
    print(len(set(r[0] for r in routes)),len(routes),len(stops),len(shapes))


if __name__=="__main__":
    build(Path(sys.argv[1]))
