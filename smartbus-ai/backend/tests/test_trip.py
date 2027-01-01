import os, time, uuid
from backend.app.main import app
from backend.app.services import crowd
from fastapi.testclient import TestClient


def test_boundaries():
    assert [crowd(x) for x in [None, 0, 30, 60, 85, 100, 101]] == [
        "Unavailable",
        "Low",
        "Moderate",
        "Crowded",
        "Very crowded",
        "Very crowded",
        "Over capacity",
    ]


def test_trip():
    with TestClient(app) as client:
        url = "/api/v1/"

        def post(path, body={}, status=200):
            r = client.post(url + path, json=body)
            assert r.status_code == status, r.text
            return r.json()

        def auth(token):
            client.headers["Authorization"] = "Bearer " + token

        def login(name):
            return post(
                "auth/login", dict(name=name, password=os.environ["ADMIN_PASSWORD"])
            )["token"]

        admin = login("admin")
        auth(admin)
        d = post(
            "admin/drivers", dict(name="test", password=os.environ["ADMIN_PASSWORD"])
        )
        route = post(
            "routes",
            dict(
                name="test",
                stops=[
                    dict(name=n, lat=13, lon=80 + i * 0.01) for i, n in enumerate("ABC")
                ],
            ),
        )
        b = post(
            "buses", dict(number="1", route=route["id"], driver=d["id"], capacity=10)
        )
        key = post("admin/devices", dict(bus=b["id"], kind="camera"))["key"]
        gps_key = post("admin/devices", dict(bus=b["id"], kind="gps"))["key"]
        post("buses", dict(number="2", route=route["id"], driver=d["id"], capacity=10))
        assert post("admin/models/train?kind=eta")["rows"] == 0
        driver = login("test")
        auth(driver)
        post("admin/devices", dict(bus=1, kind="gps"), 403)
        trip = post("trips/start", dict(bus=1))

        def packet(**kw):
            return dict(bus=1, uid=str(uuid.uuid4()), ts=time.time(), **kw)

        gps = "telemetry/gps"
        count = "telemetry/passenger-count"
        bad = packet(lat=13, lon=80)
        bad["ts"] -= 200
        post(gps, bad, 422)
        post(gps, packet(lat=13, lon=80, speed=22))
        assert client.get(url + "buses/1/occupancy").json()["occupancy"] is None
        post(count, packet(initial=8))
        auth(key)
        post(count, {**packet(boarded=1), "bus": 2}, 401)
        post(gps, packet(lat=13, lon=80), 401)
        p = packet(boarded=4, alighted=1)
        post(count, p)
        post(count, p, 409)
        post(count, packet(alighted=99), 422)
        with client.websocket_connect("/ws/buses/live") as ws:
            data = ws.receive_json()[0]
            assert 0 <= time.time() - data["trip_started"] < 60
            assert data["occupancy"] == 11 and data["crowd"] == "Over capacity"
        q = url + "recommendations?lat=13&lon=80.01&destination="
        assert client.get(q + "C").json()[0]["boarding"]["name"] == "B"
        assert client.get(q + "A").json() == []
        auth(gps_key)
        post(gps, packet(lat=13, lon=80, arrival_times={2: int(time.time() + 180)}))
        assert (
            client.get(url + "buses/1/eta").json()[1]["source"] == "Provider estimate"
        )
        auth(admin)
        assert client.get(url + "admin/alerts").json()[0]["reason"] == "Over capacity"
        auth(driver)
        post(f"trips/{trip['id']}/end")
        post(gps, packet(lat=13, lon=80), 409)
        post("auth/logout")
        assert client.get(url + "assigned").status_code == 401
