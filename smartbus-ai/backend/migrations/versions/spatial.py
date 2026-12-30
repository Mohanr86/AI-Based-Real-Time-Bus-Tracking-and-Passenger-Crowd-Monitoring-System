from alembic import op

revision = "spatial"
down_revision = "2a53e96bae83"


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        for table in ("gps_locations", "stops"):
            op.execute(
                f"CREATE INDEX {table}_geo ON {table} USING gist ((ST_SetSRID(ST_MakePoint(lon,lat),4326)::geography))"
            )


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        for table in ("gps_locations", "stops"):
            op.execute(f"DROP INDEX {table}_geo")
