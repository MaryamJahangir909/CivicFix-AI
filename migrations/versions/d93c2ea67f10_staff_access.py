"""Add opt-in staff access without modifying existing accounts or complaint data."""
from alembic import op
import sqlalchemy as sa

revision = "d93c2ea67f10"
down_revision = "eff26a105203"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "departments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "staff_access",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("department_id", sa.Integer, sa.ForeignKey("departments.id")),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_staff_access_department_id", "staff_access", ["department_id"])


def downgrade():
    op.drop_table("staff_access")
    op.drop_table("departments")
