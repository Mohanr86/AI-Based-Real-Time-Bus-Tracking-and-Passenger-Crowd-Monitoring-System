from .schemas import DevicePulse, DeviceFault
from contextlib import suppress
from .models import Audit, Notice, Subscription, Preference, Schedule
from .schemas import Journey, Issue, Preferences
from .operations import notify, alert, watch, insights
import json
import asyncio, hashlib, secrets, os, jwt
from contextlib import asynccontextmanager
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import (
    FastAPI,
    APIRouter,
    Depends,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.security import HTTPBearer
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from .models import (
    Base,
    engine,
    Session,
    db,
    User,
    Route,
    Link,
    Bus,
    Device,
    Trip,
    Count,
    GPS,
    Alert,
    Arrival,
    Prediction,
    Model,
    Favorite,
    Stop,
    now,
)
from .schemas import Account, Line, Vehicle, Selection, Provision, Fix, Delta, Point
from .services import (
    count_health,
    stations,
    snapshot,
    active,
    latest,
    distance,
    match,
    rank,
)
from ai_engine.learning import fit, load

secret = os.environ["JWT_SECRET"]
if len(secret) < 32:
    raise RuntimeError("Use at least 32 random characters")
ph = PasswordHasher()


@asynccontextmanager
async def lifespan(app):
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)
    with Session() as s:
        if (
            os.getenv("ADMIN_PASSWORD")
            and not s.query(User).filter_by(role="admin").first()
        ):
            if len(os.environ["ADMIN_PASSWORD"]) < 12:
                raise RuntimeError("Use a longer admin password")
            s.add(
                User(
                    name="admin",
                    role="admin",
                    password=ph.hash(os.environ["ADMIN_PASSWORD"]),
                )
            )
            s.commit()
    task = asyncio.create_task(watch())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="SmartBus AI", lifespan=lifespan)
app.state.limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["240/minute"],
    storage_uri=os.getenv("CACHE_URL", "memory://"),
)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
api = APIRouter(prefix="/api/v1")


@app.get("/healthz", include_in_schema=False)
@app.state.limiter.exempt
def readiness():
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1 FROM buses LIMIT 1").first()
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, 503)
    return {"status": "ready"}


def require(ok, msg="Forbidden", status=403):
    if not ok:
        raise HTTPException(status, msg)


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail": "Duplicate or conflicting record"}, 409)


def get(s, table, key):
    row = s.get(table, key)
    require(row, "Record not found", 404)
    return row


bearer = HTTPBearer()


def user(auth=Depends(bearer), s=Depends(db)):
    return authenticate(auth, s, "access")


def authenticate(auth, s, kind):
    try:
        claims = jwt.decode(auth.credentials, secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired session")
    require(claims.get("kind") == kind, "Incorrect token type", 401)
    u = s.get(User, int(claims["sub"]))
    require(u and not u.disabled and u.version == claims["v"], "Signed out", 401)
    s.info["actor"] = u.id
    return u


def admin(u=Depends(user)):
    require(u.role == "admin")
    return u


def tokens(u, refresh_token=None):
    refresh_token = refresh_token or jwt.encode(
        dict(sub=str(u.id), v=u.version, kind="refresh", exp=int(now() + 7 * 86400)),
        secret,
        algorithm="HS256",
    )
    return dict(
        id=u.id,
        name=u.name,
        role=u.role,
        refresh_token=refresh_token,
        token=jwt.encode(
            dict(sub=str(u.id), v=u.version, kind="access", exp=int(now() + 3600)),
            secret,
            algorithm="HS256",
        ),
    )


def create_account(s, a, role):
    u = User(name=a.name, role=role, password=ph.hash(a.password))
    s.add(u)
    s.commit()
    return dict(id=u.id, name=u.name, role=u.role)


@api.post("/auth/register", status_code=201)
@app.state.limiter.limit("6/minute")
def register(request: Request, a: Account, s=Depends(db)):
    return create_account(s, a, "passenger")


@api.post("/auth/login")
@app.state.limiter.limit("10/minute")
def login(request: Request, a: Account, s=Depends(db)):
    u = s.query(User).filter_by(name=a.name).first()
    try:
        require(
            u and not u.disabled and ph.verify(u.password, a.password),
            "Invalid credentials",
            401,
        )
    except VerificationError:
        raise HTTPException(401, "Invalid credentials")
    return tokens(u)


@api.post("/auth/refresh")
def refresh(auth=Depends(bearer), s=Depends(db)):
    return tokens(authenticate(auth, s, "refresh"), auth.credentials)


@api.get("/auth/me")
def me(u=Depends(user)):
    return dict(id=u.id, name=u.name, role=u.role)


@api.post("/auth/logout")
def logout(u=Depends(user), s=Depends(db)):
    u.version += 1
    s.commit()
    return {"ok": True}


@api.post("/admin/drivers")
def driver(a: Account, s=Depends(db), _=Depends(admin)):
    return create_account(s, a, "driver")


@api.get("/admin/drivers")
def drivers(s=Depends(db), _=Depends(admin)):
    return [dict(id=u.id, name=u.name) for u in s.query(User).filter_by(role="driver")]


@api.post("/routes")
def create_route(a: Line, s=Depends(db), _=Depends(admin)):
    return store_route(s, Route(), a)


@api.put("/routes/{key}")
def change_route(key: int, a: Line, s=Depends(db), _=Depends(admin)):
    r = get(s, Route, key)
    require(
        not s.query(Trip).filter_by(route=key).first(),
        "Create a new route to preserve trip history",
        409,
    )
    require(
        not s.query(Schedule)
        .join(Bus, Bus.id == Schedule.bus)
        .filter(
            Bus.route == key, Schedule.cancelled.is_(False), Schedule.arrival > now()
        )
        .first(),
        "Cancel pending services first",
        409,
    )
    s.query(Link).filter_by(route=key).delete()
    s.flush()
    return store_route(s, r, a)


def store_route(s, r, a):
    require(
        len({(p.lat, p.lon) for p in a.stops}) == len(a.stops),
        "Each stop needs distinct coordinates",
        422,
    )
    r.name = a.name
    s.add(r)
    s.flush()
    for i, p in enumerate(a.stops):
        st = s.query(Stop).filter_by(**p.model_dump()).first()
        if not st:
            st = Stop(**p.model_dump())
            s.add(st)
            s.flush()
        s.add(Link(route=r.id, stop=st.id, seq=i))
    s.commit()
    return r


@api.get("/routes")
def routes(s=Depends(db)):
    return [dict(name=r.name, id=r.id, stops=stations(s, r.id)) for r in s.query(Route)]


@api.get("/routes/{key}/stops")
def stops(key: int, s=Depends(db)):
    return stations(s, get(s, Route, key).id)


@api.get("/stops/nearby")
def nearby(point: Point = Depends(), s=Depends(db)):
    return sorted(
        [
            dict(id=p.id, name=p.name, meters=round(distance(point, p)))
            for p in s.query(Stop).join(Link, Link.stop == Stop.id).distinct()
            if distance(point, p) < 1500
        ],
        key=lambda p: p["meters"],
    )


def save_bus(a, b, s):
    require(
        not get(s, User, a.driver).disabled and get(s, User, a.driver).role == "driver",
        "Invalid driver",
        422,
    )
    get(s, Route, a.route)
    for k, v in a.model_dump().items():
        setattr(b, k, v)
    s.add(b)
    s.commit()
    return b


@api.get("/admin/fleet")
def managed(s=Depends(db), _=Depends(admin)):
    return s.query(Bus).filter_by(retired=False).all()


@api.post("/buses")
def create_bus(a: Vehicle, s=Depends(db), _=Depends(admin)):
    return save_bus(a, Bus(), s)


@api.put("/buses/{key}")
def update(key: int, a: Vehicle, s=Depends(db), _=Depends(admin)):
    s.query(Bus).filter_by(id=key).with_for_update().first()
    require(not active(s, key), "End trip first", 409)
    require(
        not s.query(Schedule)
        .filter_by(bus=key, cancelled=False, trip=None)
        .filter(Schedule.arrival > now())
        .first(),
        "Cancel pending trips first",
        409,
    )
    return save_bus(a, get(s, Bus, key), s)


@api.delete("/buses/{key}")
def retire(key: int, s=Depends(db), _=Depends(admin)):
    s.query(Bus).filter_by(id=key).with_for_update().first()
    require(not active(s, key), "End trip first", 409)
    require(
        not s.query(Schedule)
        .filter_by(bus=key, cancelled=False, trip=None)
        .filter(Schedule.arrival > now())
        .first(),
        "Cancel pending trips first",
        409,
    )
    get(s, Bus, key).retired = True
    for device in s.query(Device).filter_by(bus=key):
        s.delete(device)
    s.commit()
    return {"retired": key}


@api.get("/buses")
@api.get("/buses/live")
def fleet(s=Depends(db)):
    # Fetch all pending departures once per fleet snapshot, including overdue starts.
    departures = {}
    pending = (
        s.query(Schedule.bus, Schedule.departure)
        .filter(
            Schedule.cancelled.is_(False),
            Schedule.trip.is_(None),
            Schedule.arrival > now(),
        )
        .order_by(Schedule.departure)
    )
    for vehicle, departure in pending:
        departures.setdefault(vehicle, departure)
    rows = [snapshot(s, b) for b in s.query(Bus).filter_by(retired=False)]
    for row in rows:
        row["scheduled_departure"] = None if row["trip"] else departures.get(row["id"])
    return rows


@api.get("/buses/{key}")
def bus(key: int, s=Depends(db)):
    return snapshot(s, get(s, Bus, key))


@api.get("/buses/{key}/location")
def location(key: int, s=Depends(db)):
    return bus(key, s)["location"]


@api.get("/buses/{key}/occupancy")
def occupancy(key: int, s=Depends(db)):
    b = bus(key, s)
    return {
        k: b[k]
        for k in [
            "occupancy",
            "percent",
            "crowd",
            "count_time",
            "count_source",
            "count_status",
            "confidence",
        ]
    }


@api.get("/buses/{key}/eta")
def eta(key: int, s=Depends(db)):
    return bus(key, s)["stops"]


@api.get("/buses/{key}/crowd-forecast")
def forecast(key: int, s=Depends(db)):
    b = bus(key, s)
    return dict(
        status="Insufficient data" if "crowd" not in b["models"] else "LightGBM",
        stops=[p for p in b["stops"] if not p["passed"]][:3],
    )


@api.get("/recommendations")
def recommend(
    destination: str,
    point: Point = Depends(),
    accessible: bool = False,
    transfers: bool = True,
    walk: int = 1500,
    s=Depends(db),
):
    require(50 <= walk <= 1500, "Walking distance outside 50–1500 m", 422)
    return rank(fleet(s), destination, point, accessible, transfers, walk)


@api.get("/favorites")
def favorites(u=Depends(user), s=Depends(db)):
    return [x.bus for x in s.query(Favorite).filter_by(user=u.id)]


@api.post("/favorites")
def toggle(a: Selection, u=Depends(user), s=Depends(db)):
    f = s.query(Favorite).filter_by(user=u.id, bus=a.bus).first()
    if f:
        s.delete(f)
    else:
        s.add(Favorite(user=u.id, bus=a.bus))
    s.commit()
    return favorites(u, s)


@api.get("/assigned")
def assigned(u=Depends(user), s=Depends(db)):
    return [snapshot(s, b) for b in s.query(Bus).filter_by(driver=u.id, retired=False)]


@api.get("/trips")
def trips(s=Depends(db), u=Depends(user)):
    require(u.role != "passenger")
    q = s.query(Trip)
    return (q if u.role == "admin" else q.filter_by(driver=u.id)).all()


@api.post("/trips/start")
def start(a: Selection, schedule_id: int | None = None, s=Depends(db), u=Depends(user)):
    b = s.query(Bus).filter_by(id=a.bus).with_for_update().first()
    require(b, "Unknown bus", 404)
    require(b.driver == u.id and not b.retired)
    s.query(User).filter_by(id=u.id).with_for_update().one()
    require(
        not s.query(Trip).filter_by(driver=u.id, end=None).first(),
        "End your other trip first",
        409,
    )
    t = Trip(bus=b.id, driver=u.id, route=b.route)
    s.add(t)
    s.flush()
    if schedule_id is not None:
        plan = (
            s.query(Schedule)
            .filter_by(id=schedule_id, bus=b.id, cancelled=False, trip=None)
            .with_for_update()
            .first()
        )
        require(
            plan and plan.departure - 1800 <= now() < plan.arrival,
            "Schedule unavailable or outside start window",
            409,
        )
        plan.trip = t.id
    notify(s, b, "Service started")
    s.commit()
    return t


def own(t, u):
    require(u.role == "admin" or u.id == t.driver)


@api.post("/trips/{key}/end")
def end(key: int, u=Depends(user), s=Depends(db)):
    t = get(s, Trip, key)
    own(t, u)
    require(not t.end, "Already closed", 409)
    t.end = now()
    notify(s, get(s, Bus, t.bus), "Service ended")
    s.commit()
    return t


@api.get("/trips/{key}/history")
def history(key: int, u=Depends(user), s=Depends(db)):
    own(get(s, Trip, key), u)
    return dict(
        gps=s.query(GPS).filter_by(trip=key).all(),
        counts=s.query(Count).filter_by(trip=key).all(),
    )


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


@api.post("/admin/devices")
def provision(a: Provision, s=Depends(db), _=Depends(admin)):
    require(not get(s, Bus, a.bus).retired, "Bus retired", 409)
    key = secrets.token_urlsafe(32)
    d = Device(bus=a.bus, kind=a.kind, digest=digest(key))
    s.add(d)
    s.commit()
    return dict(id=d.id, key=key)


@api.get("/admin/devices")
def devices(s=Depends(db), _=Depends(admin)):
    return [
        dict(id=d.id, bus=d.bus, kind=d.kind, last_seen=d.last_seen)
        for d in s.query(Device)
    ]


@api.delete("/admin/devices/{key}")
def revoke(key: int, s=Depends(db), _=Depends(admin)):
    s.delete(get(s, Device, key))
    s.commit()
    return {"revoked": key}


def device_status(s, auth, a):
    device = (
        s.query(Device)
        .filter_by(id=a.device, bus=a.bus, digest=digest(auth.credentials))
        .with_for_update()
        .first()
    )
    require(device, "Invalid device", 403)
    require(-5 <= now() - a.ts <= 90, "Stale or future device report", 422)
    if isinstance(a, DeviceFault):
        allowed = {
            "gps": {"gps_no_fix", "poor_accuracy"},
            "camera": {"camera_disconnected", "count_uncertain"},
        }
        require(
            a.code == "power_low" or a.code in allowed[device.kind],
            "Wrong sensor type",
            422,
        )
        alert(
            s,
            get(s, Bus, a.bus),
            f"Device #{device.id} · {a.code.replace('_', ' ')}",
            f"recalibrate:{device.id}:{a.uid}"
            if a.code in ("camera_disconnected", "count_uncertain")
            else f"fault:{device.id}:{a.uid}",
            public=False,
        )
    device.last_seen = max(device.last_seen or 0, min(a.ts, now()))
    s.commit()
    return {"accepted": True}


@api.post("/telemetry/heartbeat")
def heartbeat(a: DevicePulse, auth=Depends(bearer), s=Depends(db)):
    return device_status(s, auth, a)


@api.post("/telemetry/alerts")
def fault(a: DeviceFault, auth=Depends(bearer), s=Depends(db)):
    return device_status(s, auth, a)


def ingest(s, a, auth, cls):
    b = get(s, Bus, a.bus)
    kind = "gps" if cls == GPS else "camera"
    d = (
        s.query(Device)
        .filter_by(bus=b.id, kind=kind, digest=digest(auth.credentials))
        .first()
    )
    source = f"{kind}:{d.id}" if d else "driver"
    if not d:
        u = user(auth, s)
        source = u.role
        require(u.id == b.driver or u.role == "admin")
        if cls == Count:
            require(a.initial is not None, "Only calibration permitted")
    t = s.query(Trip).filter_by(bus=b.id, end=None).with_for_update().first()
    require(t, "Start a trip first", 409)
    require(
        t.start - 2 <= a.ts <= now() + 5 and now() - a.ts <= 120,
        "Stale or future timestamp",
        422,
    )
    if d:
        d.last_seen = now()
    prev = latest(s, cls, t.id)
    require(not prev or prev.ts < a.ts, "Duplicate or older event", 409)
    values = dict(trip=t.id, uid=str(a.uid), source=source, ts=a.ts)
    if cls == GPS:
        stops = stations(s, b.route)
        if a.arrival_times:
            require(
                d
                and set(a.arrival_times).issubset({p.id for p in stops})
                and all(a.ts <= v <= a.ts + 86400 for v in a.arrival_times.values()),
                "Invalid provider estimates",
                422,
            )
        offset, pos = match(a, stops)
        if offset > 300:
            if not prev or prev.offset <= 300:
                alert(s, b, "Route deviation")
        else:
            t.progress = max(t.progress, pos)
            for stop in stops:
                if (
                    distance(a, stop) < 40
                    and not s.query(Arrival).filter_by(trip=t.id, stop=stop.id).first()
                ):
                    s.add(Arrival(trip=t.id, stop=stop.id, ts=a.ts))
        s.add(
            GPS(
                **values,
                lat=a.lat,
                lon=a.lon,
                speed=a.speed,
                heading=a.heading,
                accuracy=a.accuracy,
                arrival_times=a.arrival_times,
                offset=offset,
                progress=t.progress,
            )
        )
        s.flush()
        if (
            not s.query(Prediction)
            .filter_by(trip=t.id)
            .filter(Prediction.ts > a.ts - 30)
            .first()
        ):
            data = snapshot(s, b, True)
            for upcoming in [
                p for p in data["stops"] if not p["passed"] and p["meters"] > 40
            ][:3]:
                if (
                    upcoming["forecast"]
                    and upcoming["forecast"]["occupancy"] > b.capacity
                ):
                    alert(
                        s,
                        b,
                        "Forecast over capacity at " + upcoming["name"],
                        f"forecast:{t.id}:{upcoming['id']}",
                    )
            for item in data["stops"]:
                if item["features"] and item["meters"] > 40:
                    s.add(
                        Prediction(
                            trip=t.id,
                            stop=item["id"],
                            ts=a.ts,
                            features=item["features"],
                            eta=item["eta"],
                            occupancy=(item["forecast"] or {}).get("occupancy"),
                            version=json.dumps(
                                {
                                    "eta": data["models"].get("eta")
                                    if item["source"] == "XGBoost"
                                    else None,
                                    "source": item["source"],
                                    "crowd": data["models"].get("crowd")
                                    if item["forecast"]
                                    else None,
                                }
                            ),
                        )
                    )
    else:
        if a.initial is not None:
            require(
                not d and not a.boarded and not a.alighted,
                "Driver calibration required",
            )
            total = a.initial
        else:
            require(prev, "Calibrate initial count", 409)
            require(
                count_health(s, b, t, prev)
                not in ("Recalibration required", "Count expired"),
                "Recalibrate after sensor fault or gap",
                409,
            )
            total = prev.total + a.boarded - a.alighted
        require(0 <= total <= 1000, "Invalid count", 422)
        s.add(
            Count(
                **values,
                total=total,
                boarded=a.boarded,
                alighted=a.alighted,
                confidence=a.confidence,
            )
        )
        if total > b.capacity and (not prev or prev.total <= b.capacity):
            alert(s, b, "Over capacity")
    s.commit()
    return {"accepted": True}


@api.post("/telemetry/gps")
def gps(a: Fix, auth=Depends(bearer), s=Depends(db)):
    return ingest(s, a, auth, GPS)


@api.post("/telemetry/passenger-count")
def count(a: Delta, auth=Depends(bearer), s=Depends(db)):
    return ingest(s, a, auth, Count)


@api.get("/admin/alerts")
def alerts(s=Depends(db), _=Depends(admin)):
    return s.query(Alert).order_by(Alert.ts.desc()).limit(100).all()


@api.get("/admin/dashboard")
@api.get("/admin/analytics")
@api.get("/admin/reports")
def analytics(days: int = 7, s=Depends(db), _=Depends(admin)):
    require(days in (1, 7, 30), "Choose 1, 7 or 30 days", 422)
    result = {}
    for c, t in (
        s.query(Count, Trip)
        .join(Trip, Count.trip == Trip.id)
        .filter(Count.ts >= now() - days * 86400)
    ):
        row = result.setdefault(
            t.bus, dict(bus=get(s, Bus, t.bus).number, boarded=0, alighted=0, peak=0)
        )
        row["boarded"] += c.boarded
        row["alighted"] += c.alighted
        row["peak"] = max(row["peak"], c.total)
    return list(result.values())


@api.get("/models/status")
def models(s=Depends(db)):
    from ai_engine.learning import ROOT

    return [
        dict(
            id=m.id,
            kind=m.kind,
            ts=m.ts,
            version=m.version,
            metrics=m.metrics,
            active=m.active,
            available=(ROOT / (m.version + ".joblib")).is_file(),
        )
        for m in s.query(Model)
    ]


@api.post("/admin/models/train")
def train(kind: str, s=Depends(db), _=Depends(admin)):
    require(kind in ("crowd", "eta", "15min", "30min"), "Unknown model", 422)
    return fit(s, kind)


@api.post("/admin/models/{key}/activate")
def activate(key: int, s=Depends(db), _=Depends(admin)):
    m = get(s, Model, key)
    try:
        load(m.version)
    except Exception:
        raise HTTPException(
            409, "Model artifact unavailable. Restore a trusted copy or retrain."
        )
    s.query(Model).filter_by(kind=m.kind).update({"active": False})
    m.active = True
    s.commit()
    return m


@api.get("/preferences")
def preferences(s=Depends(db), u=Depends(user)):
    p = s.query(Preference).filter_by(user=u.id).first()
    return Preferences.model_validate(p, from_attributes=True) if p else Preferences()


@api.put("/preferences")
def edit_preferences(a: Preferences, s=Depends(db), u=Depends(user)):
    p = s.query(Preference).filter_by(user=u.id).first() or Preference(user=u.id)
    for k, v in a.model_dump().items():
        setattr(p, k, v)
    s.add(p)
    s.commit()
    return a


@api.get("/favorites/routes")
def saved_routes(s=Depends(db), u=Depends(user)):
    return [x.route for x in s.query(Subscription).filter_by(user=u.id)]


@api.post("/favorites/routes/{key}")
def toggle_route(key: int, s=Depends(db), u=Depends(user)):
    get(s, Route, key)
    row = s.query(Subscription).filter_by(user=u.id, route=key).first()
    if row:
        s.delete(row)
    else:
        s.add(Subscription(user=u.id, route=key))
    s.commit()
    return saved_routes(s, u)


@api.get("/notifications")
def notices(s=Depends(db), u=Depends(user)):
    return (
        s.query(Notice).filter_by(user=u.id).order_by(Notice.id.desc()).limit(50).all()
    )


@api.post("/notifications/{key}/read")
def mark(key: int, s=Depends(db), u=Depends(user)):
    row = get(s, Notice, key)
    require(row.user == u.id)
    row.seen = True
    s.commit()
    return row


@api.get("/admin/audit")
def audit(s=Depends(db), _=Depends(admin)):
    return s.query(Audit).order_by(Audit.id.desc()).limit(100).all()


@api.get("/admin/insights")
def reports(days: int = 7, s=Depends(db), _=Depends(admin)):
    require(1 <= days <= 90, "Choose 1–90 days", 422)
    return insights(s, days)


@api.get("/admin/users")
def accounts(s=Depends(db), _=Depends(admin)):
    return [
        dict(id=x.id, name=x.name, role=x.role, disabled=x.disabled)
        for x in s.query(User)
    ]


@api.put("/admin/users/{key}")
def access(key: int, disabled: bool, s=Depends(db), _=Depends(admin)):
    x = get(s, User, key)
    require(x.role != "admin")
    require(
        not disabled or not s.query(Trip).filter_by(driver=key, end=None).first(),
        "End active trips first",
        409,
    )
    x.disabled = disabled
    x.version += 1
    s.commit()
    return dict(disabled=x.disabled)


@api.post("/trips/{key}/issue")
def issue(key: int, a: Issue, s=Depends(db), u=Depends(user)):
    t = get(s, Trip, key)
    require(t.driver == u.id and not t.end)
    alert(s, get(s, Bus, t.bus), "Driver report: " + a.message, public=False)
    s.commit()
    return {"received": True}


@api.post("/admin/alerts/{key}/resolve")
def resolve(key: int, s=Depends(db), _=Depends(admin)):
    row = get(s, Alert, key)
    row.resolved = row.resolved or now()
    s.commit()
    return row


@api.get("/schedules")
def schedules(s=Depends(db), u=Depends(user)):
    require(u.role in ("driver", "admin"))
    q = (
        s.query(Schedule)
        .join(Bus, Bus.id == Schedule.bus)
        .filter(Schedule.cancelled.is_(False))
    )
    if u.role == "driver":
        q = q.filter(Bus.driver == u.id)
    return q.order_by(Schedule.departure.desc()).limit(200).all()


@api.post("/admin/schedules")
def schedule(a: Journey, s=Depends(db), _=Depends(admin)):
    b = s.query(Bus).filter_by(id=a.bus, retired=False).with_for_update().first()
    require(b, "Unknown bus", 404)
    require(
        now() < a.departure < a.arrival <= a.departure + 86400
        and a.departure < now() + 366 * 86400,
        "Invalid service times",
        422,
    )
    s.query(User).filter_by(id=b.driver).with_for_update().one()
    conflicts = (
        s.query(Schedule)
        .join(Bus, Bus.id == Schedule.bus)
        .filter(
            Bus.driver == b.driver,
            Schedule.cancelled.is_(False),
            Schedule.departure < a.arrival,
            Schedule.arrival > a.departure,
        )
    )
    require(not conflicts.first(), "Driver already scheduled", 409)
    row = s.query(Schedule).filter_by(
        bus=b.id, departure=a.departure, cancelled=True
    ).first() or Schedule(**a.model_dump())
    row.cancelled = False
    row.arrival = a.arrival
    s.add(row)
    s.commit()
    return row


@api.delete("/admin/schedules/{key}")
def cancel(key: int, s=Depends(db), _=Depends(admin)):
    row = get(s, Schedule, key)
    require(row.trip is None, "Trip already started", 409)
    row.cancelled = True
    s.commit()
    return {"cancelled": key}


app.include_router(api)


def stream_data(channel, key, token):
    with Session() as s:
        if channel == "admin":
            from fastapi.security import HTTPAuthorizationCredentials

            admin(
                user(
                    HTTPAuthorizationCredentials(scheme="Bearer", credentials=token), s
                )
            )
            return [dict(bus=a.bus, reason=a.reason, ts=a.ts) for a in alerts(s, None)]
        return [
            b
            for b in fleet(s)
            if key == "live" or str(b["route" if channel == "routes" else "id"]) == key
        ]


@app.websocket("/ws/{channel}/{key}")
async def stream(ws: WebSocket, channel: str, key: str):
    await ws.accept()
    try:
        token = (
            await asyncio.wait_for(ws.receive_text(), 5) if channel == "admin" else None
        )
        while True:
            await ws.send_json(
                await asyncio.to_thread(stream_data, channel, key, token)
            )
            await asyncio.sleep(3)
    except (HTTPException, TimeoutError):
        await ws.close(1008)
    except WebSocketDisconnect:
        pass
