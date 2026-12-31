import os
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    ForeignKey,
    JSON,
    UniqueConstraint,
    create_engine,
    event,
    Index,
)
from sqlalchemy.orm import declarative_base, sessionmaker


def now():
    return datetime.now(timezone.utc).timestamp()


def database_url(value):
    # Render supplies a generic PostgreSQL URL. This project ships psycopg 3.
    scheme, sep, rest = value.partition("://")
    if sep and scheme in ("postgres", "postgresql"):
        return "postgresql+psycopg://" + rest
    return value


engine = create_engine(
    database_url(os.getenv("DATABASE_URL", "sqlite:///smartbus.db")), pool_pre_ping=True
)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")


Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def db():
    with Session() as s:
        yield s


class Entity(Base):
    __abstract__ = True
    id = Column(Integer, primary_key=True)


class User(Entity):
    disabled = Column(Boolean, nullable=False, server_default="0")
    __tablename__ = "users"
    name = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    role = Column(String, nullable=False)
    version = Column(Integer, default=0)


class Route(Entity):
    __tablename__ = "routes"
    name = Column(String, unique=True)


class Stop(Entity):
    __tablename__ = "stops"
    name = Column(String)
    lat = Column(Float)
    lon = Column(Float)


class Link(Entity):
    __tablename__ = "route_stops"
    route = Column(ForeignKey("routes.id"), index=True)
    stop = Column(ForeignKey("stops.id"))
    seq = Column(Integer)
    __table_args__ = (UniqueConstraint("route", "seq"),)


class Bus(Entity):
    __tablename__ = "buses"
    number = Column(String, unique=True)
    capacity = Column(Integer)
    route = Column(ForeignKey("routes.id"))
    driver = Column(ForeignKey("users.id"))
    accessible = Column(Boolean)
    retired = Column(Boolean, default=False)


class Trip(Entity):
    route = Column(ForeignKey("routes.id"))
    __tablename__ = "trips"
    bus = Column(ForeignKey("buses.id"), index=True)
    driver = Column(ForeignKey("users.id"))
    start = Column(Float, default=now)
    end = Column(Float)
    progress = Column(Float, default=0)


Index(
    "one_active",
    Trip.bus,
    unique=True,
    sqlite_where=Trip.end.is_(None),
    postgresql_where=Trip.end.is_(None),
)


class Device(Entity):
    last_seen = Column(Float)
    __tablename__ = "devices"
    bus = Column(ForeignKey("buses.id"))
    kind = Column(String)
    digest = Column(String, unique=True)


class Observation(Entity):
    __abstract__ = True
    trip = Column(ForeignKey("trips.id"), index=True)
    source = Column(String)
    uid = Column(String, unique=True)
    ts = Column(Float, index=True)
    received = Column(Float, default=now)


class GPS(Observation):
    arrival_times = Column(JSON)
    __tablename__ = "gps_locations"
    lat = Column(Float)
    lon = Column(Float)
    speed = Column(Float)
    heading = Column(Float)
    accuracy = Column(Float)
    offset = Column(Float)
    progress = Column(Float)


class Count(Observation):
    __tablename__ = "passenger_counts"
    total = Column(Integer)
    boarded = Column(Integer)
    alighted = Column(Integer)
    confidence = Column(Float)


class Arrival(Entity):
    __tablename__ = "stop_events"
    trip = Column(ForeignKey("trips.id"))
    stop = Column(ForeignKey("stops.id"))
    ts = Column(Float)
    __table_args__ = (UniqueConstraint("trip", "stop"),)


class Prediction(Entity):
    __tablename__ = "predictions"
    trip = Column(ForeignKey("trips.id"))
    stop = Column(ForeignKey("stops.id"))
    ts = Column(Float, index=True)
    features = Column(JSON)
    eta = Column(Float)
    occupancy = Column(Float)
    version = Column(String)


class Alert(Entity):
    resolved = Column(Float)
    incident = Column(String, unique=True)
    __tablename__ = "alerts"
    bus = Column(ForeignKey("buses.id"))
    ts = Column(Float, default=now)
    reason = Column(String)


class Model(Entity):
    __tablename__ = "model_registry"
    ts = Column(Float, default=now)
    kind = Column(String)
    version = Column(String, unique=True)
    metrics = Column(JSON)
    active = Column(Boolean)


class Favorite(Entity):
    __tablename__ = "favorites"
    user = Column(ForeignKey("users.id"))
    bus = Column(ForeignKey("buses.id"))
    __table_args__ = (UniqueConstraint("user", "bus"),)


class Preference(Entity):
    __tablename__ = "user_preferences"
    user = Column(ForeignKey("users.id"), unique=True, nullable=False)
    accessible = Column(Boolean, nullable=False, default=False)
    transfers = Column(Boolean, nullable=False, default=True)
    alerts = Column(Boolean, nullable=False, default=True)
    walk = Column(Integer, nullable=False, default=1500)
    theme = Column(String, nullable=False, default="light")


class Subscription(Entity):
    __tablename__ = "route_favorites"
    user = Column(ForeignKey("users.id"), nullable=False)
    route = Column(ForeignKey("routes.id"), nullable=False)
    __table_args__ = (UniqueConstraint("user", "route"),)


class Notice(Entity):
    __tablename__ = "notifications"
    user = Column(ForeignKey("users.id"), nullable=False, index=True)
    ts = Column(Float, default=now, nullable=False)
    message = Column(String, nullable=False)
    seen = Column(Boolean, default=False, nullable=False)


class Schedule(Entity):
    __tablename__ = "schedules"
    bus = Column(ForeignKey("buses.id"), nullable=False)
    departure = Column(Float, nullable=False)
    arrival = Column(Float, nullable=False)
    trip = Column(ForeignKey("trips.id"), unique=True)
    cancelled = Column(Boolean, default=False, nullable=False)
    __table_args__ = (UniqueConstraint("bus", "departure"),)


class Audit(Entity):
    __tablename__ = "audit_logs"
    actor = Column(ForeignKey("users.id"), nullable=False)
    ts = Column(Float, default=now, nullable=False)
    action = Column(String, nullable=False)
    resource = Column(String, nullable=False)
    record = Column(Integer, nullable=False)


@event.listens_for(Session, "after_flush")
def record_mutations(s, context):
    actor = s.info.get("actor")
    if not actor:
        return
    for group, action in [
        (s.new, "create"),
        (s.dirty, "update"),
        (s.deleted, "delete"),
    ]:
        for row in group:
            if isinstance(
                row, (Bus, Route, Stop, Device, User, Trip, Schedule, Model, Alert)
            ):
                if action == "update" and (
                    not s.is_modified(row) or isinstance(row, Trip) and not row.end
                ):
                    continue
                s.add(
                    Audit(
                        actor=actor,
                        action=action,
                        resource=row.__tablename__,
                        record=row.id,
                    )
                )
