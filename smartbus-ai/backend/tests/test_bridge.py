import time, uuid, json
import httpx
import pytest
from iot.bridge import Queue


def test_disk_retry_and_device_binding(tmp_path):
    path = tmp_path / "events.db"
    q = Queue(path, 17, "gps", 4)
    base = dict(ts=time.time(), bus=17, uid=str(uuid.uuid4()))
    packet = json.dumps(dict(**base, lat=13, lon=80)).encode()
    assert not q.accept("smartbus/17/gps", packet, True)
    assert not q.accept("smartbus/17/gps", b"not json")
    assert not q.accept("smartbus/18/gps", packet)
    assert not q.accept("smartbus/17/heartbeat", json.dumps(dict(**base, device=2)))
    assert not q.accept("smartbus/17/occupancy", packet)
    assert q.accept("smartbus/17/gps", packet)
    assert q.accept("smartbus/17/gps", packet)
    assert q.accept(
        "smartbus/17/heartbeat",
        json.dumps(dict(bus=17, uid=str(uuid.uuid4()), device=4, ts=base["ts"] + 0.1)),
    )
    paths = []

    def responder(r):
        paths.append(r.url.path)
        return httpx.Response(503 if len(paths) == 1 else 200)

    with httpx.Client(
        base_url="https://example.invalid/api/v1/",
        transport=httpx.MockTransport(responder),
    ) as client:
        with pytest.raises(httpx.HTTPStatusError):
            q.flush_one(client)
        assert not Queue(path, 18, "gps", 4).flush_one(client)
        recovered = Queue(path, 17, "gps", 4)
        assert recovered.flush_one(client)
        assert recovered.flush_one(client)
        assert not recovered.flush_one(client)
    assert paths == ["/api/v1/telemetry/gps"] * 2 + ["/api/v1/telemetry/heartbeat"]
