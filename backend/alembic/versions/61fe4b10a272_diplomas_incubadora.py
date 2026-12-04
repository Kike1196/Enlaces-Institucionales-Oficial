"""Store Incubadora event diploma designs and issued PDFs."""
from alembic import op
import sqlalchemy as sa


revision = "61fe4b10a272"
down_revision = "d9f4b7a261ce"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("eventos", sa.Column("diseno_diploma", sa.JSON(), nullable=True))
    op.add_column("inscripciones", sa.Column("fecha_registro", sa.Date(), nullable=True))
    op.add_column("inscripciones", sa.Column("diploma_pdf", sa.LargeBinary(), nullable=True))


def downgrade():
    op.drop_column("inscripciones", "diploma_pdf")
    op.drop_column("inscripciones", "fecha_registro")
    op.drop_column("eventos", "diseno_diploma")
