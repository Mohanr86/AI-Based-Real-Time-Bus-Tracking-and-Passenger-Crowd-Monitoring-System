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
        path = f"trips/{t['id']}"
        request(path + "/issue", dict(message="Inspection needed"))

        def packet(**data):
            return dict(bus=b["id"], ts=time.time(), uid=str(uuid.uuid4()), **data)

        request("telemetry/gps", packet(lat=13, lon=80, speed=10))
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
            len(reasons) == 5
            and reasons.count("GPS offline") == 1
            and "Arrival overdue" in reasons
        )
        assert request("admin/insights")["stops"][0]["boarded"] == 3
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
