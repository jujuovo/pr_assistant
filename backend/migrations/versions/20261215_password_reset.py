"""One expiring, single-use password challenge per account."""
from alembic import op
import sqlalchemy as sa

revision = "20261215_password_reset"
down_revision = "20261126_review_stages"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "password_reset",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("approved_by", sa.Integer, nullable=True),
    )


def downgrade():
    op.drop_table("password_reset")
