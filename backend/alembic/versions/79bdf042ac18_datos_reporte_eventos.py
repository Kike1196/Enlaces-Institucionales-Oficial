"""Record optional reporting fields for Incubadora event registrations."""
from alembic import op
import sqlalchemy as sa


revision = "79bdf042ac18"
down_revision = "61fe4b10a272"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("inscripciones", "pagos"):
        op.add_column(table, sa.Column("datos_reporte", sa.JSON(), nullable=True))


def downgrade():
    for table in ("pagos", "inscripciones"):
        op.drop_column(table, "datos_reporte")
