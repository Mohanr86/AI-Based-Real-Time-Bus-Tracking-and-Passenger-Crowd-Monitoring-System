"""Service alerts, trip supervision and retrospective fleet reports."""

import asyncio, json
from ai_engine.evaluation import drift, summarize
import logging
from collections import defaultdict
from datetime import datetime
from sqlalchemy.exc import IntegrityError
from .models import (
    Session,
    Model,
    Bus,
    Preference,
    Favorite,
    Subscription,
    Notice,
    Alert,
    User,
    Schedule,
    Trip,
    Device,
    GPS,
    Count,
    Arrival,
    Prediction,
    Stop,
    Route,
    now,
)
from .services import latest, TZ


def notify(s, b, message):
    recipients = {b.driver}
    recipients.update(x.user for x in s.query(Favorite).filter_by(bus=b.id))
    recipients.update(x.user for x in s.query(Subscription).filter_by(route=b.route))
    disabled = {x.user for x in s.query(Preference).filter_by(alerts=False)}
    for (uid,) in s.query(User.id).filter(
        User.id.in_(recipients - disabled), User.disabled.is_(False)
    ):
        s.add(Notice(user=uid, message=f"{b.number} · {message}"))


def alert(s, b, reason, incident=None, public=True):
    if incident and s.query(Alert).filter_by(incident=incident).first():
        return
    s.add(Alert(bus=b.id, reason=reason, incident=incident))
    if public:
        notify(s, b, reason)


def supervise(s, ts):
    for plan in (
        s.query(Schedule)
        .filter_by(cancelled=False, trip=None)
        .filter(Schedule.departure < ts - 300, Schedule.arrival >= ts)
    ):
        alert(s, s.get(Bus, plan.bus), "Departure overdue", f"departure:{plan.id}")
    for t in s.query(Trip).filter_by(end=None):
        b = s.get(Bus, t.bus)
        gps = latest(s, GPS, t.id)
        last = gps.ts if gps else t.start
        if ts - last > 90:
            alert(s, b, "GPS offline", f"gps:{t.id}:{gps.id if gps else 0}")
        for device in s.query(Device).filter_by(bus=t.bus):
            seen = max(t.start, device.last_seen or 0)
            if ts - seen > 90:
                alert(
                    s,
                    b,
                    f"{device.kind} device #{device.id} offline",
                    f"recalibrate:{t.id}:{device.id}:{seen}"
                    if device.kind == "camera"
                    else f"device:{t.id}:{device.id}:{seen}",
                    False,
                )
        plan = s.query(Schedule).filter_by(trip=t.id).first()
        if plan and ts > plan.arrival + 300:
            final = s.query(Arrival).filter_by(trip=t.id).all()
            from .services import stations

            if stations(s, t.route or b.route)[-1].id not in {a.stop for a in final}:
                alert(s, b, "Arrival overdue", f"arrival:{plan.id}")
    s.commit()


def poll():
    with Session() as s:
        try:
            supervise(s, now())
        except IntegrityError:
            s.rollback()  # Another worker may have logged the incident.


async def watch():
    while True:
        await asyncio.sleep(20)
        try:
            await asyncio.to_thread(poll)
        except Exception:
            logging.exception("Trip supervision failed")


def insights(s, days):
    cutoff = now() - days * 86400
    routes = defaultdict(int)
    stops = defaultdict(lambda: [0, 0])
    hours = defaultdict(int)
    daily = defaultdict(int)
    weekly = defaultdict(int)
    monthly = defaultdict(int)
    errors = defaultdict(list)
    versions = defaultdict(list)
    registry = {
        m.version: m for m in s.query(Model).filter(Model.kind.in_(["eta", "crowd"]))
    }
    unmatched = 0
    used = set()
    for t in s.query(Trip).filter((Trip.end == None) | (Trip.end >= cutoff)):
        used.add(t.bus)
        arrivals = {a.stop: a.ts for a in s.query(Arrival).filter_by(trip=t.id)}
        route = s.get(Route, t.route or s.get(Bus, t.bus).route)
        counts = (
            s.query(Count)
            .filter_by(trip=t.id)
            .filter(Count.ts >= cutoff)
            .order_by(Count.ts)
            .all()
        )
        for c in counts:
            if not c.source.startswith("camera:"):
                continue
            stamp = datetime.fromtimestamp(c.ts, TZ)
            hours[stamp.hour] += c.boarded
            daily[stamp.date().isoformat()] += c.boarded
            weekly[stamp.strftime("%G-W%V")] += c.boarded
            monthly[stamp.strftime("%Y-%m")] += c.boarded
            routes[route.name] += c.boarded
            nearest = min(arrivals, key=lambda k: abs(arrivals[k] - c.ts), default=None)
            if nearest is None or abs(arrivals[nearest] - c.ts) > 60:
                unmatched += c.boarded
            elif c.boarded or c.alighted:
                stops[nearest][0] += c.boarded
                stops[nearest][1] += c.alighted
        for p in (
            s.query(Prediction).filter_by(trip=t.id).filter(Prediction.ts >= cutoff)
        ):
            at = arrivals.get(p.stop)
            if not at or at <= p.ts:
                continue
            try:
                tags = json.loads(p.version or "{}")
            except ValueError:
                tags = {}  # Historical records lack structured source metadata.
            if p.eta is not None:
                if tags.get("eta") in registry:
                    versions[tags["eta"]].append(p.eta - (at - p.ts))
                errors["ETA (seconds)"].append(p.eta - (at - p.ts))
            if p.occupancy is not None:
                observed = next(
                    (c for c in reversed(counts) if p.ts < c.ts <= at + 30), None
                )
                if (
                    observed
                    and observed.ts >= at - 30
                    and observed.source.startswith("camera:")
                ):
                    if tags.get("crowd") in registry:
                        versions[tags["crowd"]].append(p.occupancy - observed.total)
                    errors["Occupancy (people)"].append(p.occupancy - observed.total)
    demand = []
    for key, (on, off) in stops.items():
        stop = s.get(Stop, key)
        demand.append(
            dict(
                id=key,
                name=stop.name,
                lat=stop.lat,
                lon=stop.lon,
                boarded=on,
                alighted=off,
            )
        )
    incidents = defaultdict(lambda: {"total": 0, "open": 0})
    tracked = ("Route deviation", "GPS offline", "Arrival overdue", "Departure overdue")
    for reason, resolved in (
        s.query(Alert.reason, Alert.resolved)
        .filter(Alert.ts >= cutoff, Alert.reason.in_(tracked))
    ):
        incidents[reason]["total"] += 1
        if resolved is None:
            incidents[reason]["open"] += 1
    peak = max(hours.values(), default=0)
    return dict(
        incidents=incidents,
        weekly=dict(sorted(weekly.items())),
        monthly=dict(sorted(monthly.items())),
        peak_hours=sorted(h for h, count in hours.items() if peak and count == peak),
        used=len(used),
        routes=routes,
        hours=dict(sorted(hours.items())),
        daily=dict(sorted(daily.items())),
        stops=sorted(demand, key=lambda d: -d["boarded"]),
        unmatched=unmatched,
        errors={label: summarize(v) for label, v in errors.items()},
        drift=[
            dict(
                version=m.version,
                kind=m.kind,
                **drift(
                    versions[m.version],
                    m.metrics.get("eta" if m.kind == "eta" else "occupancy", {}).get(
                        "mae"
                    ),
                ),
            )
            for m in registry.values()
            if m.active or versions[m.version]
        ],
    )
