"""Leave historical assignments unscoped until explicitly routed."""
import sqlalchemy as sa
from alembic import op

revision = "c841cf530ad2"
down_revision = "d93c2ea67f10"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "assignment_scope",
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), primary_key=True),
        sa.Column("department_id", sa.Integer, sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("staff_id", sa.Integer, sa.ForeignKey("staff_access.user_id")),
    )
    for key in ("department_id", "staff_id"):
        op.create_index("ix_assignment_scope_" + key, "assignment_scope", [key])


def downgrade():
    op.drop_table("assignment_scope")
