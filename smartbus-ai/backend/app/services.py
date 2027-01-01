from types import SimpleNamespace
import math, os
from datetime import datetime
from zoneinfo import ZoneInfo
from .models import Device, Alert, Stop, Link, GPS, Count, Model, Route, Trip, now
from ai_engine.learning import predict

TZ = ZoneInfo("Asia/Kolkata")
LIMITS = list(map(float, os.getenv("THRESHOLDS", "30,60,85,100").split(",")))
WEIGHTS = list(map(float, os.getenv("WEIGHTS", ".35,.35,.2,.1").split(",")))


if (
    len(WEIGHTS) != 4
    or not all(math.isfinite(w) and w >= 0 for w in WEIGHTS)
    or not 0 < sum(WEIGHTS) < math.inf
):
    raise ValueError(
        "WEIGHTS requires four finite nonnegative values with a positive finite total"
    )


def crowd(p):
    if p is None:
        return "Unavailable"
    return next(
        (label for label, t in zip(["Low", "Moderate", "Crowded"], LIMITS) if p < t),
        "Very crowded" if p <= LIMITS[3] else "Over capacity",
    )


def xy(a, b):
    return (b.lon - a.lon) * 111195 * math.cos(math.radians(a.lat)), (
        b.lat - a.lat
    ) * 111195


def distance(a, b):
    return math.hypot(*xy(a, b))


def stations(s, route):
    return (
        s.query(Stop)
        .join(Link, Link.stop == Stop.id)
        .filter(Link.route == route)
        .order_by(Link.seq)
        .all()
    )


def shape(stops):
    lengths = [0]
    for a, b in zip(stops, stops[1:]):
        lengths.append(lengths[-1] + distance(a, b))
    return lengths


def match(fix, stops):
    options = []
    progress = 0
    for a, b in zip(stops, stops[1:]):
        x, y = xy(a, b)
        u, v = xy(a, fix)
        fraction = max(0, min(1, (x * u + y * v) / max(1, x * x + y * y)))
        size = math.hypot(x, y)
        options.append(
            (math.hypot(u - fraction * x, v - fraction * y), progress + fraction * size)
        )
        progress += size
    return min(options)


def latest(s, cls, trip):
    return s.query(cls).filter_by(trip=trip).order_by(cls.ts.desc()).first()


def active(s, bus):
    return s.query(Trip).filter_by(bus=bus, end=None).first()


def count_health(s, bus, trip, count):
    if not trip:
        return "Off duty"
    if not count:
        return "Awaiting calibration"
    if now() - count.ts >= 90:
        return "Count expired"
    calibration = (
        s.query(Count)
        .filter(Count.trip == trip.id, Count.source.in_(["driver", "admin"]))
        .order_by(Count.ts.desc())
        .first()
    )
    if not calibration:
        return "Awaiting calibration"
    if (
        s.query(Alert)
        .filter(
            Alert.bus == bus.id,
            Alert.ts >= calibration.received,
            Alert.incident.like("recalibrate:%"),
        )
        .first()
    ):
        return "Recalibration required"
    if count.id == calibration.id:
        return "Calibrated"
    devices = {
        f"camera:{d.id}" for d in s.query(Device).filter_by(bus=bus.id, kind="camera")
    }
    reporting = {
        source
        for (source,) in s.query(Count.source)
        .filter(Count.trip == trip.id, Count.ts > max(now() - 90, calibration.ts))
        .distinct()
    }
    if not devices or not devices.issubset(reporting):
        return "Waiting for all doors"
    return "Measured"


def snapshot(s, bus, private=False):
    trip = active(s, bus.id)
    stops = stations(s, bus.route)
    lengths = shape(stops)
    fix = latest(s, GPS, trip.id) if trip else None
    count = latest(s, Count, trip.id) if trip else None
    online = bool(fix and now() - fix.ts < 90)
    status = count_health(s, bus, trip, count)
    fresh = status in ("Measured", "Calibrated")
    total = count.total if fresh else None
    pct = round(100 * total / bus.capacity, 2) if fresh else None
    speed = None
    if online:
        speeds = [
            f.speed
            for f in s.query(GPS).filter_by(trip=trip.id).filter(GPS.ts >= fix.ts - 120)
            if f.speed is not None
        ]
        if speeds:
            speed = sum(speeds) / len(speeds)
    models = {m.kind: m.version for m in s.query(Model).filter_by(active=True)}
    items = []
    for stop, pos in zip(stops, lengths):
        remaining = pos - trip.progress if fix else None
        eta = None
        source = "Unavailable"
        forecast = None
        features = None
        if online and remaining >= -30 and fix.offset <= 300:
            dt = datetime.fromtimestamp(fix.ts, TZ)
            features = [
                max(0, remaining),
                speed if speed is not None else -1,
                bus.capacity,
                total if fresh else -1,
                bus.route,
                stop.id,
                dt.hour,
                dt.weekday(),
                count.boarded if fresh else -1,
                count.alighted if fresh else -1,
            ]
            prediction = predict(models.get("eta"), features)
            if prediction:
                eta = round(prediction[0])
                source = "XGBoost"
            elif (fix.arrival_times or {}).get(str(stop.id), 0) > now():
                eta = round(fix.arrival_times[str(stop.id)] - now())
                source = "Provider estimate"
            elif speed and speed >= 1:
                eta = round(max(0, remaining) * 3.6 / speed)
                source = "Stop distance / recent speed"
            values = predict(models.get("crowd"), features) if fresh else None
            if values:
                forecast = dict(
                    zip(["occupancy", "boarded", "alighted"], map(round, values))
                )
                forecast["level"] = crowd(100 * forecast["occupancy"] / bus.capacity)
        item = dict(
            id=stop.id,
            name=stop.name,
            lat=stop.lat,
            lon=stop.lon,
            passed=remaining is not None and remaining < -30,
            meters=round(max(0, remaining)) if fix else None,
            eta=eta,
            source=source,
            forecast=forecast,
        )
        if private:
            item["features"] = features
        items.append(item)
    horizons = {}
    if online and fresh:
        dt = datetime.fromtimestamp(fix.ts, TZ)
        for kind in ("15min", "30min"):
            forecast = predict(
                models.get(kind),
                [
                    speed if speed is not None else -1,
                    bus.capacity,
                    total,
                    bus.route,
                    dt.hour,
                    dt.weekday(),
                    count.boarded,
                    count.alighted,
                ],
            )
            if forecast:
                horizons[kind] = dict(
                    zip(["occupancy", "boarded", "alighted"], map(round, forecast))
                )
    return dict(
        horizons=horizons,
        id=bus.id,
        number=bus.number,
        route=bus.route,
        line=s.get(Route, bus.route).name,
        accessible=bus.accessible,
        capacity=bus.capacity,
        trip=trip.id if trip else None,
        trip_started=trip.start if trip else None,
        online=online,
        location={
            k: getattr(fix, k)
            for k in [
                "lat",
                "lon",
                "speed",
                "heading",
                "accuracy",
                "ts",
                "source",
                "offset",
            ]
        }
        if fix
        else None,
        progress=round(100 * trip.progress / max(1, lengths[-1])) if fix else None,
        occupancy=total,
        percent=pct,
        crowd=crowd(pct),
        count_status=status,
        count_time=count.ts if count else None,
        count_source=count.source if count else None,
        confidence=count.confidence if fresh else None,
        stops=items,
        models=models,
    )


def load_factor(bus, stop):
    if stop["forecast"]:
        return stop["forecast"]["occupancy"] / bus["capacity"]
    return bus["percent"] / 100 if bus["percent"] is not None else 0.75


def rank(fleet, destination, point, accessible, transfers=True, walk_limit=1500):
    """Index onward services by shared stop ID. Require two minutes to change vehicles."""
    from collections import defaultdict

    eligible = [b for b in fleet if b["online"] and (not accessible or b["accessible"])]
    onward = defaultdict(list)
    target = destination.strip().casefold()

    def usable(stop):
        return stop["eta"] is not None and not stop["passed"]

    if transfers:
        for b in eligible:
            for i, end in enumerate(b["stops"]):
                if not usable(end) or end["name"].casefold() != target:
                    continue
                for start in b["stops"][:i]:
                    if usable(start) and start["eta"] < end["eta"]:
                        onward[start["id"]].append((b, start, end))
    best = {}
    for b in eligible:
        for i, start in enumerate(b["stops"]):
            if not usable(start):
                continue
            walk = distance(point, SimpleNamespace(**start))
            wait = start["eta"]
            if walk > walk_limit or walk / 1.3 > wait:
                continue
            for stop in b["stops"][i + 1 :]:
                if not usable(stop) or stop["eta"] <= wait:
                    continue
                direct = stop["name"].casefold() == target
                legs = [(None, None, stop)] if direct else onward.get(stop["id"], [])
                for second, change, end in legs:
                    gap = 0
                    load = load_factor(b, start)
                    connection = None
                    if second:
                        gap = change["eta"] - stop["eta"]
                        if second["id"] == b["id"] or not 120 <= gap <= 1800:
                            continue
                        load = max(load, load_factor(second, change))
                        connection = dict(
                            bus=second["id"],
                            number=second["number"],
                            line=second["line"],
                            stop=stop["name"],
                            wait=gap,
                            crowd=second["crowd"],
                            percent=second["percent"],
                            forecast=change["forecast"],
                        )
                    ride = end["eta"] - wait - gap
                    factors = [
                        (wait + gap) / 3600,
                        load / 1.25,
                        ride / 7200,
                        walk / 1500,
                    ]
                    costs = {
                        label: weight * min(1, value) / sum(WEIGHTS)
                        for label, weight, value in zip(
                            ("waiting", "crowding", "ride time", "walking"),
                            WEIGHTS,
                            factors,
                        )
                    }
                    score = sum(costs.values())
                    key = (b["id"], second["id"] if second else None)
                    if key not in best or score < best[key]["score"]:
                        best[key] = dict(
                            bus=b,
                            boarding=start,
                            destination=end,
                            walk=round(walk),
                            wait=wait,
                            duration=ride,
                            transfer=connection,
                            score=round(score, 5),
                            costs=costs,
                        )
    rows = sorted(best.values(), key=lambda r: (r["score"], bool(r["transfer"])))[:20]
    for i, row in enumerate(rows):
        explanation = "One reachable option matches your search."
        if len(rows) > 1:
            other = rows[0 if i else 1]
            if row["score"] == other["score"]:
                explanation = "Same weighted score as the other top option."
            else:
                winner, loser = (other, row) if i else (row, other)
                factor = max(
                    row["costs"], key=lambda k: loser["costs"][k] - winner["costs"][k]
                )
                explanation = (
                    f"The largest advantage over the next option is lower weighted {factor}."
                    if not i
                    else f"The top option scores better mainly on {factor}."
                )
        legs = [(row["bus"], row["boarding"])]
        if row["transfer"]:
            legs.append((row["transfer"], row["transfer"]))
        if any(
            not stop["forecast"] and bus.get("percent") is None for bus, stop in legs
        ):
            explanation += " Missing crowd data is scored at 75% capacity."
        row["explanation"] = explanation
    return rows
