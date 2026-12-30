from alembic import op
import sqlalchemy as sa

revision = "provider"
down_revision = "spatial"


def upgrade():
    op.add_column("gps_locations", sa.Column("arrival_times", sa.JSON()))


def downgrade():
    op.drop_column("gps_locations", "arrival_times")
