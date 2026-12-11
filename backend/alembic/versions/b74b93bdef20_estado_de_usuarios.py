"""Track account status and allow deleted authors on shared records."""

from alembic import op
import sqlalchemy as sa

revision = "b74b93bdef20"
down_revision = "df057ebf278a"

AUTHOR_COLUMNS = (
    ("atenciones_incubadora", "registrado_por"),
    ("calculos_economicos", "creado_por"),
    ("tareas_ruta_emprendedora", "creado_por"),
    ("canalizaciones_ruta_emprendedora", "creado_por"),
    ("plantillas_certificado", "creado_por"),
)


def upgrade():
    op.add_column("usuarios", sa.Column("activo", sa.Boolean(), server_default=sa.true(), nullable=False))
    for table, column in AUTHOR_COLUMNS:
        op.alter_column(table, column, nullable=True)


def downgrade():
    for table, column in AUTHOR_COLUMNS:
        op.alter_column(table, column, nullable=False)
    op.drop_column("usuarios", "activo")
