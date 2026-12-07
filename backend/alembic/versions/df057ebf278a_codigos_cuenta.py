"""Persist single-use email challenges for account access."""

from alembic import op
import sqlalchemy as sa

revision = "df057ebf278a"
down_revision = "79bdf042ac18"


def upgrade():
    op.create_table(
        "codigos_cuenta",
        sa.Column("usuario_id", sa.Uuid(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("purpose", sa.String(12), primary_key=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts_left", sa.Integer(), nullable=False),
        sa.Column("auth_version", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("codigos_cuenta")
