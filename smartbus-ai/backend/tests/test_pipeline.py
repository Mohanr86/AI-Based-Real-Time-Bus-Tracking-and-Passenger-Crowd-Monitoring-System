import numpy as np
from ai_engine import learning
from scripts.transport import gtfs, positions
from iot.camera_agent.agent import Gate, detect
from unittest.mock import Mock


def test_gate():
    g = Gate()
    assert [
        g.update([(1, p)], i) for i, p in enumerate([0.2, 0.49, 0.51, 0.8, 0.8, 0.1])
    ] == [(0, 0), (0, 0), (0, 0), (1, 0), (0, 0), (0, 1)]


def test_empty_frame():
    session = Mock()
    session.get_inputs.return_value = [Mock()]
    session.run.return_value = [np.zeros((1, 3549, 85))]
    assert len(detect(session, np.zeros((240, 320, 3), dtype=np.uint8), 416)) == 0


def test_filter_public_positions():
    feed = gtfs.FeedMessage()
    feed.header.gtfs_realtime_version = "2.0"
    v = feed.entity.add(id="a").vehicle
    v.vehicle.id = "V"
    v.trip.route_id = "R"
    v.timestamp = 123
    v.position.latitude = 13
    v.position.longitude = 80
    v.position.speed = 10
    raw = feed.SerializeToString()
    assert not list(positions(raw, "other", "R", 1))
    assert list(positions(raw, "V", "R", 1))[0]["speed"] == 36


def test_training_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(learning, "ROOT", tmp_path)
    rows = [
        (n, 100 * n, 100 * n + 90, [j, n % 3, 30, 8, 1, 3, 9, 1, 2, 0], [j + 2, 1, 0])
        for n in range(30)
        for j in range(10)
    ]
    monkeypatch.setattr(learning, "samples", lambda *_: rows)
    for kind in ["eta", "crowd"]:
        result = learning.fit(Mock(), kind)
        assert result["metrics"]["sizes"] == [210, 40, 50]
        assert len(learning.predict(result["version"], rows[0][3])) == (
            1 if kind == "eta" else 3
        )


def test_unavailable_artifact(monkeypatch, tmp_path):
    monkeypatch.setattr(learning, "ROOT", tmp_path)
    assert learning.predict("missing", [1]) is None


def test_detector_and_tracker():
    """Raw YOLOX test tensor, no live model or video."""
    import supervision as sv

    session = Mock()
    session.get_inputs.return_value = [Mock()]
    head = np.zeros((1, 3549, 85), dtype=np.float32)
    head[0, 0, :6] = [11, 12, 1.4, 2, 0.95, 0.92]
    session.run.return_value = [head]
    tracker = sv.ByteTrack()
    frame = np.zeros((416, 416, 3), dtype=np.uint8)
    first = tracker.update_with_detections(detect(session, frame, 416))
    assert len(first) == 1
    head[0, 0, 1] += 0.25
    second = tracker.update_with_detections(detect(session, frame, 416))
    assert first.tracker_id.tolist() == second.tracker_id.tolist()


def test_model_monitoring():
    from ai_engine.evaluation import capacity_metrics, drift, summarize

    rates = capacity_metrics([20, 21, 22, 19], [20, 21, 20, 23], [20] * 4)
    assert rates["precision"] == rates["recall"] == 0.5
    assert capacity_metrics([0], [0], [10])["recall"] is None
    assert drift([2] * 29, 1)["status"] == "Insufficient data"
    assert drift([2] * 30, 1)["status"] == "Review"
    assert drift([1] * 30, 1)["status"] == "Within threshold"
    assert summarize([-1, 3, 2])["median"] == 2


def test_provider_recovery_and_optional_updates():
    from scripts.transport import fetch_feed, relay
    import httpx, time, json

    delays = []
    feed = gtfs.FeedMessage()
    feed.header.gtfs_realtime_version = "2.0"
    for age in [3, 1000]:
        v = feed.entity.add(id=str(age)).vehicle
        v.vehicle.id = "v"
        v.trip.route_id = "r"
        v.timestamp = int(time.time()) - age
        v.position.latitude = 13
        v.position.longitude = 80
    attempts = []
    received = []

    def handle(request):
        if request.url.host == "feed.test":
            assert "Authorization" not in request.headers
            if request.url.path == "/times":
                return httpx.Response(503)
            attempts.append(True)
            if len(attempts) == 1:
                return httpx.Response(429, headers={"Retry-After": "4"})
            return httpx.Response(200, content=feed.SerializeToString())
        assert request.headers["Authorization"] == "Bearer test"
        received.append(json.loads(request.content))
        return httpx.Response(200)

    env = dict(
        API="https://local.test",
        GTFS_RT="https://feed.test/fixes",
        TRIP_UPDATES="https://feed.test/times",
        VEHICLE="v",
        ROUTE="r",
        BUS=5,
    )
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        fetch_feed(client, env["GTFS_RT"], sleep=delays.append)
        assert delays == [4]
        assert relay(client, env, {"Authorization": "Bearer test"})
        assert (
            len(received) == 1
            and received[0]["bus"] == 5
            and "arrival_times" not in received[0]
        )
