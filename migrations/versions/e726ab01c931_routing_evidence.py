"""Preserve intake evidence without rescoring historical complaints."""
from alembic import op
import sqlalchemy as sa

revision = "e726ab01c931"
down_revision = "c841cf530ad2"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("predictions", sa.Column("decision_reason", sa.String(40)))
    for name in ("model_score", "score_threshold"):
        op.add_column("predictions", sa.Column(
            name, sa.Float(), sa.CheckConstraint(f"{name} BETWEEN 0 AND 1")
        ))


def downgrade():
    for name in ("score_threshold", "model_score", "decision_reason"):
        op.drop_column("predictions", name)
