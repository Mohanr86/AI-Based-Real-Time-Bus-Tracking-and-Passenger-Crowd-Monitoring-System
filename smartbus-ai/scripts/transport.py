"""Opt-in adapters. Only relay positions the provider documents as GPS fixes."""

import json, csv, io, os, time, uuid, zipfile
import httpx
from google.transit import gtfs_realtime_pb2 as gtfs


def line(filename, trip, name):
    with zipfile.ZipFile(filename) as z:

        def read(table):
            return csv.DictReader(
                io.TextIOWrapper(z.open(table + ".txt"), encoding="utf-8-sig")
            )

        stops = {r["stop_id"]: r for r in read("stops")}
        times = sorted(
            (r for r in read("stop_times") if r["trip_id"] == trip),
            key=lambda r: int(r["stop_sequence"]),
        )
        ordered = [stops[r["stop_id"]] for r in times]
        return dict(
            name=name,
            stops=[
                dict(
                    name=r["stop_name"],
                    lat=float(r["stop_lat"]),
                    lon=float(r["stop_lon"]),
                )
                for r in ordered
            ],
        )


def road_distance(host, points):
    path = ";".join(f"{p['lon']},{p['lat']}" for p in points)
    r = httpx.get(host + "/route/v1/driving/" + path, params={"overview": "false"})
    r.raise_for_status()
    return r.json()["routes"][0]["distance"]


def positions(raw, vehicle, route, bus, trip=None):
    feed = gtfs.FeedMessage()
    feed.ParseFromString(raw)
    for e in feed.entity:
        v = e.vehicle
        if (
            e.is_deleted
            or v.vehicle.id != vehicle
            or v.trip.route_id != route
            or (trip and v.trip.trip_id != trip)
            or not v.timestamp
            or not v.HasField("position")
        ):
            continue
        p = v.position
        yield dict(
            bus=bus,
            uid=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{bus}/{vehicle}/{v.timestamp}")),
            ts=v.timestamp,
            lat=p.latitude,
            lon=p.longitude,
            speed=p.speed * 3.6 if p.HasField("speed") else None,
            heading=p.bearing if p.HasField("bearing") else None,
        )


def provider_eta(raw, trip, stop):
    feed = gtfs.FeedMessage()
    feed.ParseFromString(raw)
    for e in feed.entity:
        if e.trip_update.trip.trip_id == trip:
            for u in e.trip_update.stop_time_update:
                if u.stop_id == stop and u.arrival.time >= time.time():
                    return u.arrival.time
    return None


if __name__ == "__main__":
    env = os.environ
    if not env["API"].startswith(("https://", "http://127.0.0.1:")):
        raise ValueError("HTTPS required")
    headers = {"Authorization": "Bearer " + env["DEVICE_KEY"]}
    if os.getenv("SCHEDULE"):
        payload = line(env["SCHEDULE"], env["TRIP"], env["LINE"])
        httpx.post(
            env["API"] + "/api/v1/routes", headers=headers, json=payload
        ).raise_for_status()
    else:
        if env["MEASURED_GPS"] != "confirmed":
            raise ValueError("Verify feed terms and position provenance")
        while True:
            response = httpx.get(env["GTFS_RT"], timeout=15)
            response.raise_for_status()
            for fix in positions(
                response.content,
                env["VEHICLE"],
                env["ROUTE"],
                int(env["BUS"]),
                env.get("TRIP"),
            ):
                if env.get("TRIP_UPDATES"):
                    times = httpx.get(env["TRIP_UPDATES"], timeout=15)
                    times.raise_for_status()
                    fix["arrival_times"] = {
                        local: value
                        for external, local in json.loads(env["STOP_MAP"]).items()
                        if (value := provider_eta(times.content, env["TRIP"], external))
                    }
                r = httpx.post(
                    env["API"] + "/api/v1/telemetry/gps", headers=headers, json=fix
                )
                if r.status_code != 409:
                    r.raise_for_status()
            time.sleep(int(os.getenv("INTERVAL", "30")))
