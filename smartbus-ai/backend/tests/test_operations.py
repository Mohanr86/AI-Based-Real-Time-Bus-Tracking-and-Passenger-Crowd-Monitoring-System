import os, time, uuid
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.models import Session
from backend.app.operations import supervise
from backend.app.schemas import Point
from backend.app.services import rank


def test_one_transfer():
    def station(name, eta, lon):
        return dict(
            id=name, name=name, eta=eta, lat=13, lon=lon, passed=False, forecast=None
        )

    def vehicle(key, *stops):
        return dict(
            id=key,
            number=str(key),
            line=str(key),
            accessible=True,
            online=True,
            stops=stops,
            percent=None,
            crowd="Unavailable",
        )

    first = vehicle(1, station("Here", 120, 80.001), station("Interchange", 500, 80.03))
    second = vehicle(
        2, station("Interchange", 700, 80.03), station("There", 1200, 80.05)
    )

    def results(**kw):
        return rank([first, second], "there", Point(lat=13, lon=80), True, **kw)

    assert results()[0]["transfer"]["wait"] == 200
    assert results()[0]["duration"] == 880
    assert "75%" in results()[0]["explanation"]
    direct = vehicle(3, station("Here", 120, 80.001), station("There", 1000, 80.05))
    direct["percent"] = 10
    other = dict(direct, id=4, percent=90)
    rows = rank([other, direct], "there", Point(lat=13, lon=80), True)
    assert rows[0]["bus"]["id"] == 3
    for row in rows:
        assert "crowding" in row["explanation"] and "75%" not in row["explanation"]
        assert round(sum(row["costs"].values()), 5) == row["score"]
    assert not results(walk_limit=50)
    assert not results(transfers=False)
    second["accessible"] = False
    assert not results()
    second["accessible"] = True
    second["stops"][0]["eta"] = 619
    assert not results()
    second["stops"][0]["eta"] = 800
    second["stops"][0]["id"] = "different"
    assert not results()


def test_supervision_and_privacy():
    with TestClient(app, base_url="http://operations.test/api/v1") as c:

        def request(path, body=None, method=None, status=200):
            r = c.request(
                method or ("GET" if body is None else "POST"), path, json=body
            )
            assert r.status_code == status, (path, r.text)
            return r.json()

        def use(token):
            c.headers["Authorization"] = "Bearer " + token

        def account(name):
            return dict(name=name, password=os.environ["ADMIN_PASSWORD"])

        def login(name):
            return request("auth/login", account(name))["token"]

        admin = login("admin")
        use(admin)
        d = request("admin/drivers", account("driver"))
        request("auth/register", account("rider"), status=201)
        route = request(
            "routes",
            dict(
                name="Line",
                stops=[dict(lat=13, lon=80 + i * 0.01, name=str(i)) for i in range(3)],
            ),
        )
        b = request(
            "buses", dict(number="X", capacity=20, route=route["id"], driver=d["id"])
        )
        device = request("admin/devices", dict(bus=b["id"], kind="camera"))
        ts = time.time()
        plan = dict(bus=b["id"], departure=ts + 60, arrival=ts + 500)
        schedule = request("admin/schedules", plan)
        request("admin/schedules", plan, status=409)
        assert request("buses/live")[0]["scheduled_departure"] == plan["departure"]
        rider = login("rider")
        driver = login("driver")
        use(rider)
        request("admin/audit", status=403)
        assert request("preferences")["theme"] == "light"
        request("preferences", dict(theme="dark", walk=250), "PUT")
        assert request("preferences")["walk"] == 250
        request("favorites/routes/" + str(route["id"]), {})
        use(driver)
        assert len(request("schedules")) == 1
        t = request("trips/start?schedule_id=" + str(schedule["id"]), dict(bus=b["id"]))
        active_bus = request("buses/live")[0]
        assert active_bus["scheduled_departure"] is None
        assert active_bus["trip"] == t["id"] and not active_bus["online"]
        path = f"trips/{t['id']}"
        request(path + "/issue", dict(message="Inspection needed"))

        def packet(**data):
            return dict(bus=b["id"], ts=time.time(), uid=str(uuid.uuid4()), **data)

        request("telemetry/gps", packet(lat=13, lon=80, speed=10))
        request("telemetry/passenger-count", packet(initial=19))
        use(device["key"])
        pulse = packet(device=device["id"])
        request("telemetry/heartbeat", pulse)
        request(
            "telemetry/heartbeat", {**pulse, "device": device["id"] + 1}, status=403
        )
        request("telemetry/heartbeat", {**pulse, "ts": ts - 200}, status=422)
        request("telemetry/alerts", {**pulse, "code": "gps_no_fix"}, status=422)
        for _ in range(2):
            request("telemetry/alerts", {**pulse, "code": "count_uncertain"})
        assert request("buses/1/occupancy")["occupancy"] is None
        request("telemetry/passenger-count", packet(boarded=3), status=409)
        use(driver)
        request("telemetry/passenger-count", packet(initial=19))
        use(device["key"])
        request("telemetry/passenger-count", packet(boarded=3))
        with Session() as s:
            supervise(s, ts + 850)
            supervise(s, ts + 855)
        use(rider)
        notes = request("notifications")
        assert len(notes) == 4 and all("Inspection" not in n["message"] for n in notes)
        mark = f"notifications/{notes[0]['id']}/read"
        assert request(mark, {})["seen"]
        use(driver)
        request(mark, {}, status=403)
        use(admin)
        reasons = [a["reason"] for a in request("admin/alerts")]
        assert (
            len(reasons) == 6
            and sum("count uncertain" in r for r in reasons) == 1
            and reasons.count("GPS offline") == 1
            and "Arrival overdue" in reasons
        )
        report = request("admin/insights")
        assert report["incidents"]["GPS offline"] == {"total": 1, "open": 1}
        assert "Inspection" not in str(report["incidents"])
        assert report["stops"][0]["boarded"] == 3
        assert sum(report["weekly"].values()) == sum(report["monthly"].values()) == 3
        assert len(report["peak_hours"]) == 1
        assert report["hours"][str(report["peak_hours"][0])] == 3
        assert request("admin/devices")[0]["last_seen"]
        assert request("admin/alerts/1/resolve", {})["resolved"]
        assert any(row["resource"] == "devices" for row in request("admin/audit"))
        url = f"admin/users/{d['id']}?disabled=true"
        request(url, method="PUT", status=409)
        request(path + "/end", {})
        request(url, method="PUT")
        use(driver)
        request("assigned", status=401)


def test_token_separation_and_revocation():
    with TestClient(app) as c:
        base = "/api/v1/auth/"
        result = c.post(
            base + "login",
            json={"name": "admin", "password": os.environ["ADMIN_PASSWORD"]},
        ).json()
        access = {"Authorization": "Bearer " + result["token"]}
        refresh = {"Authorization": "Bearer " + result["refresh_token"]}
        assert c.get(base + "me", headers=refresh).status_code == 401
        assert c.post(base + "refresh", headers=access).status_code == 401
        assert c.post(base + "refresh", headers=refresh).status_code == 200
        assert c.post(base + "logout", headers=access).status_code == 200
        assert c.post(base + "refresh", headers=refresh).status_code == 401


def test_fleet_revision_and_retirement():
    with TestClient(app, base_url="http://fleet.test/api/v1") as c:
        pwd = os.environ["ADMIN_PASSWORD"]
        token = c.post("auth/login", json=dict(name="admin", password=pwd)).json()[
            "token"
        ]
        c.headers["Authorization"] = "Bearer " + token
        d = c.post("admin/drivers", json=dict(name="fleet-driver", password=pwd)).json()
        line = dict(
            name="S1",
            stops=[dict(name=str(i), lat=13, lon=80 + 0.01 * i) for i in range(2)],
        )
        assert c.post("routes", json=line).status_code == 200
        line["stops"][1]["name"] = "Updated"
        assert c.put("routes/1", json=line).status_code == 200
        assert c.get("routes/1/stops").json()[1]["name"] == "Updated"
        b = dict(number="AB", capacity=25, route=1, driver=d["id"])
        c.post("buses", json=b).raise_for_status()
        c.put("buses/1", json={**b, "capacity": 30}).raise_for_status()
        assert c.get("admin/fleet").json()[0]["capacity"] == 30
        c.post("admin/devices", json=dict(kind="gps", bus=1)).raise_for_status()
        assert (
            c.post(
                "telemetry/gps",
                json=dict(bus=1, ts=time.time(), uid=str(uuid.uuid4()), lat=95, lon=80),
            ).status_code
            == 422
        )
        c.delete("buses/1").raise_for_status()
        assert c.get("admin/devices").json() == []
        assert c.get("buses/live").json() == []


def test_retention_dry_run_and_active_trip_safety():
    from scripts.retention import prune
    from backend.app.models import Bus, Trip, GPS, Route, User, Notice

    old = time.time() - 86400 * 4
    with Session() as s:
        s.add_all(
            [
                User(id=1, name="u", password="unused", role="driver"),
                Route(id=1, name="r"),
            ]
        )
        s.flush()
        s.add(Bus(id=1, route=1, driver=1))
        s.flush()
        s.add_all(
            [Trip(id=1, bus=1, start=old, end=old + 1), Trip(id=2, bus=1, start=old)]
        )
        s.flush()
        for i in (1, 2):
            s.add(GPS(trip=i, ts=old, uid=str(i)))
            s.add(Notice(user=1, message="x", ts=old, seen=i == 1))
        s.commit()
        assert prune(s, 2) == dict(gps=1, read_notifications=1)
        assert s.query(GPS).count() == 2
        prune(s, 2, True)
        assert s.query(GPS).one().trip == 2
        assert not s.query(Notice).one().seen


def test_two_doors_and_forecast_warning(monkeypatch):
    """No physical device or trained artifact is required for this isolated integration test."""
    from backend.app.models import (
        User,
        Route,
        Link,
        Stop,
        Bus,
        Model,
        Trip,
        Count,
        Device,
        Alert,
        Prediction,
    )
    from backend.app.main import digest
    from backend.app.services import snapshot
    from backend.app.operations import insights
    import json

    with TestClient(app) as client, Session() as s:
        operator = s.query(User).filter_by(role="admin").one()
        s.add_all(
            [
                Route(id=1, name="fixture"),
                Stop(id=1, name="A", lat=13, lon=80),
                Stop(id=2, name="B", lat=13, lon=80.01),
            ]
        )
        s.flush()
        s.add_all(
            [
                Link(route=1, stop=1, seq=0),
                Link(route=1, stop=2, seq=1),
                Bus(id=1, number="X", route=1, capacity=20, driver=operator.id),
            ]
        )
        s.flush()
        s.add(Trip(id=1, bus=1, driver=operator.id, route=1))
        s.flush()
        s.add(
            Count(
                trip=1,
                uid=str(uuid.uuid4()),
                ts=time.time(),
                source="driver",
                total=10,
                boarded=0,
                alighted=0,
            )
        )
        for i in (1, 2):
            s.add(Device(id=i, kind="camera", bus=1, digest=digest(str(i))))
        s.add(Device(id=3, kind="gps", bus=1, digest=digest("3")))
        s.add(
            Model(
                kind="crowd",
                version="fixture",
                active=True,
                metrics={"occupancy": {"mae": 1.5}},
            )
        )
        s.commit()
        monkeypatch.setattr(
            "backend.app.services.predict",
            lambda version, x: [22, 10, 0] if version == "fixture" else None,
        )

        def send(sensor_key, path, **kw):
            r = client.post(
                "/api/v1/telemetry/" + path,
                headers={"Authorization": f"Bearer {sensor_key}"},
                json=dict(bus=1, ts=time.time(), uid=str(uuid.uuid4()), **kw),
            )
            assert r.status_code == 200, r.text

        def current():
            s.expire_all()
            return snapshot(s, s.get(Bus, 1))

        send(1, "passenger-count", boarded=1)
        assert current()["occupancy"] is None
        send(2, "passenger-count", boarded=1)
        assert current()["occupancy"] == 12
        send(3, "gps", lat=13, lon=80, speed=30)
        assert current()["stops"][1]["forecast"]["level"] == "Over capacity"
        assert s.query(Alert).one().reason == "Forecast over capacity at B"
        assert json.loads(s.query(Prediction).one().version)["crowd"] == "fixture"
        send(3, "gps", lat=13, lon=80.01, speed=30)
        send(2, "passenger-count", boarded=1)
        assert insights(s, 7)["drift"][0]["observed_mae"] == 9
        send(1, "alerts", code="camera_disconnected", device=1)
        assert current()["count_status"] == "Recalibration required"
