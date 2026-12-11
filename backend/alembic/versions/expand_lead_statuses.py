"""Allow contacted and lost lead states while retaining legacy closed rows."""

from alembic import op
from sqlalchemy import text

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_NAME = "ck_leads_status_allowed"


def upgrade():
    op.drop_constraint(op.f(_NAME), "leads", type_="check")
    op.create_check_constraint(
        op.f(_NAME), "leads", "status IN ('new', 'contacted', 'qualified', 'converted', 'lost', 'closed')"
    )


def downgrade():
    connection = op.get_bind()
    if not op.get_context().as_sql and connection.scalar(
        text("SELECT EXISTS (SELECT 1 FROM leads WHERE status IN ('contacted', 'lost'))")
    ):
        raise RuntimeError("Resolve contacted and lost lead statuses before downgrading to 0002")
    op.drop_constraint(op.f(_NAME), "leads", type_="check")
    op.create_check_constraint(op.f(_NAME), "leads", "status IN ('new', 'qualified', 'converted', 'closed')")
