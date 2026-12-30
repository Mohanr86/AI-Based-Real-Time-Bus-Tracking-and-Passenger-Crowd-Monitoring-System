import os, tempfile, secrets

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    JWT_SECRET=secrets.token_hex(32),
    ADMIN_PASSWORD=secrets.token_hex(12),
    DATABASE_URL="sqlite:///" + tmp.name + "/test.db",
    CACHE_URL="memory://",
)

import pytest


@pytest.fixture(autouse=True)
def isolate():
    from backend.app.models import Base, engine

    assert engine.url.database == tmp.name + "/test.db"
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
