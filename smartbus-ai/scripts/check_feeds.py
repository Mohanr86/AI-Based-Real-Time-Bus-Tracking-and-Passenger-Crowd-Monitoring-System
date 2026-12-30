"""Probe only once a feed operator has authorized access."""

import httpx
from google.transit import gtfs_realtime_pb2 as gtfs


def probe(root):
    for path in [
        "live/vehicles.json",
        "live/now.json",
        "rt/vehicle_positions.pb",
        "rt/trip_updates.pb",
        "rt/status.json",
        "data/route_stops.json",
        "data/mtc_routes.geojson",
    ]:
        try:
            r = httpx.get(root + path, timeout=15)
            r.raise_for_status()
            if path.endswith(".pb"):
                feed = gtfs.FeedMessage()
                feed.ParseFromString(r.content)
                print(path, feed.IsInitialized(), len(feed.entity))
            else:
                print(path, type(r.json()).__name__)
        except Exception as error:
            print(path, type(error).__name__)


if __name__ == "__main__":
    probe("https://maps.reclaim.city/mapsv2/")
