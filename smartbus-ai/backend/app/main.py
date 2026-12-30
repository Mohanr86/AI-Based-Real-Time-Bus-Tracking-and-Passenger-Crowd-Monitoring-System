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
from sqlalchemy.exc import IntegrityError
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
from .services import stations, snapshot, active, latest, distance, match, rank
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
    yield


app = FastAPI(title="SmartBus AI", lifespan=lifespan)
app.state.limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["240/minute"],
    storage_uri=os.getenv("CACHE_URL", "memory://"),
)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
api = APIRouter(prefix="/api/v1")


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
    try:
        claims = jwt.decode(auth.credentials, secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired session")
    u = s.get(User, int(claims["sub"]))
    require(u and u.version == claims["v"], "Signed out", 401)
    return u


def admin(u=Depends(user)):
    require(u.role == "admin")
    return u


def tokens(u):
    return dict(
        id=u.id,
        name=u.name,
        role=u.role,
        token=jwt.encode(
            dict(sub=str(u.id), v=u.version, exp=int(now() + 3600)),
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
        require(u and ph.verify(u.password, a.password), "Invalid credentials", 401)
    except VerificationError:
        raise HTTPException(401, "Invalid credentials")
    return tokens(u)


@api.post("/auth/refresh")
def refresh(u=Depends(user)):
    return tokens(u)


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
    r = Route(name=a.name)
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
            for p in s.query(Stop)
            if distance(point, p) < 1500
        ],
        key=lambda p: p["meters"],
    )


def save_bus(a, b, s):
    require(get(s, User, a.driver).role == "driver", "Invalid driver", 422)
    get(s, Route, a.route)
    for k, v in a.model_dump().items():
        setattr(b, k, v)
    s.add(b)
    s.commit()
    return b


@api.post("/buses")
def create_bus(a: Vehicle, s=Depends(db), _=Depends(admin)):
    return save_bus(a, Bus(), s)


@api.put("/buses/{key}")
def update(key: int, a: Vehicle, s=Depends(db), _=Depends(admin)):
    require(not active(s, key), "End trip first", 409)
    return save_bus(a, get(s, Bus, key), s)


@api.delete("/buses/{key}")
def retire(key: int, s=Depends(db), _=Depends(admin)):
    require(not active(s, key), "End trip first", 409)
    get(s, Bus, key).retired = True
    s.commit()
    return {"retired": key}


@api.get("/buses")
@api.get("/buses/live")
def fleet(s=Depends(db)):
    return [snapshot(s, b) for b in s.query(Bus).filter_by(retired=False)]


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
    destination: str, point: Point = Depends(), accessible: bool = False, s=Depends(db)
):
    return rank(fleet(s), destination, point, accessible)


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
def start(a: Selection, s=Depends(db), u=Depends(user)):
    b = get(s, Bus, a.bus)
    require(b.driver == u.id and not b.retired)
    t = Trip(bus=b.id, driver=u.id)
    s.add(t)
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
    key = secrets.token_urlsafe(32)
    d = Device(bus=a.bus, kind=a.kind, digest=digest(key))
    s.add(d)
    s.commit()
    return dict(id=d.id, key=key)


@api.get("/admin/devices")
def devices(s=Depends(db), _=Depends(admin)):
    return [dict(id=d.id, bus=d.bus, kind=d.kind) for d in s.query(Device)]


@api.delete("/admin/devices/{key}")
def revoke(key: int, s=Depends(db), _=Depends(admin)):
    s.delete(get(s, Device, key))
    s.commit()
    return {"revoked": key}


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
                s.add(Alert(bus=b.id, reason="Route deviation"))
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
                            version=str(data["models"]),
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
            s.add(Alert(bus=b.id, reason="Over capacity"))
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
    return s.query(Model).all()


@api.post("/admin/models/train")
def train(kind: str, s=Depends(db), _=Depends(admin)):
    require(kind in ("crowd", "eta", "15min", "30min"), "Unknown model", 422)
    return fit(s, kind)


@api.post("/admin/models/{key}/activate")
def activate(key: int, s=Depends(db), _=Depends(admin)):
    m = get(s, Model, key)
    load(m.version)
    s.query(Model).filter_by(kind=m.kind).update({"active": False})
    m.active = True
    s.commit()
    return m


app.include_router(api)


def stream_data(channel, key):
    with Session() as s:
        if channel == "admin":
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
        if channel == "admin":
            token = await asyncio.wait_for(ws.receive_text(), 5)
            with Session() as s:
                from fastapi.security import HTTPAuthorizationCredentials

                admin(
                    user(
                        HTTPAuthorizationCredentials(
                            scheme="Bearer", credentials=token
                        ),
                        s,
                    )
                )
        while True:
            await ws.send_json(await asyncio.to_thread(stream_data, channel, key))
            await asyncio.sleep(3)
    except (HTTPException, TimeoutError):
        await ws.close(1008)
    except WebSocketDisconnect:
        pass
