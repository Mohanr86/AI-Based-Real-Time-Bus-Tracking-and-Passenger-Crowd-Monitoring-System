import os, tempfile, secrets

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    JWT_SECRET=secrets.token_hex(32),
    ADMIN_PASSWORD=secrets.token_hex(12),
    DATABASE_URL="sqlite:///" + tmp.name + "/test.db",
    CACHE_URL="memory://",
)
