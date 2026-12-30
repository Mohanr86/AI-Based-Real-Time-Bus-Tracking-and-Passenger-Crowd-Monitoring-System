from pydantic import BaseModel, Field, ConfigDict
from typing import Literal, Annotated
from uuid import UUID

Name = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")]


class Data(BaseModel):
    model_config = ConfigDict(
        allow_inf_nan=False, str_strip_whitespace=True, extra="forbid"
    )


class Account(Data):
    name: Name
    password: str = Field(min_length=10, max_length=128)


class Point(Data):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Station(Point):
    name: Name


class Line(Data):
    name: Name
    stops: list[Station] = Field(min_length=2, max_length=200)


class Vehicle(Data):
    number: Name
    capacity: int = Field(gt=0, le=500)
    route: int
    driver: int
    accessible: bool = False


class Selection(Data):
    bus: int


class Provision(Selection):
    kind: Literal["gps", "camera"]


class Packet(Selection):
    uid: UUID
    ts: float


class Fix(Packet, Point):
    arrival_times: dict[int, int] = Field(default_factory=dict, max_length=200)
    speed: float | None = Field(None, ge=0, le=180)
    heading: float | None = Field(None, ge=0, le=360)
    accuracy: float | None = Field(None, ge=0, le=500)


class Delta(Packet):
    boarded: int = Field(0, ge=0, le=500)
    alighted: int = Field(0, ge=0, le=500)
    initial: int | None = Field(None, ge=0, le=1000)
    confidence: float | None = Field(None, ge=0, le=1)


class Preferences(Data):
    accessible: bool = False
    transfers: bool = True
    alerts: bool = True
    walk: int = Field(default=1500, ge=50, le=1500)
    theme: Literal["light", "dark"] = "light"


class Journey(Selection):
    departure: float
    arrival: float


class Issue(Data):
    message: str = Field(min_length=4, max_length=300)


class DevicePulse(Packet):
    device: int = Field(gt=0)


class DeviceFault(DevicePulse):
    code: Literal[
        "gps_no_fix",
        "poor_accuracy",
        "camera_disconnected",
        "count_uncertain",
        "power_low",
    ]
