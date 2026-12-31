from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from backend.app.main import app
from backend.app.models import database_url, engine


def test_provider_urls():
    suffix = "user:p%40ss@db:5432/bus?sslmode=require"
    for scheme in ("postgres", "postgresql", "postgresql+psycopg"):
        assert database_url(scheme + "://" + suffix) == "postgresql+psycopg://" + suffix
    assert database_url("sqlite:///local.db") == "sqlite:///local.db"


def test_readiness(monkeypatch):
    def offline():
        raise OperationalError("private database", {}, RuntimeError())

    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ready"}
        with monkeypatch.context() as patch:
            patch.setattr(engine, "connect", offline)
            response = client.get("/healthz")
            assert response.status_code == 503
            assert response.json() == {"status": "unavailable"}
