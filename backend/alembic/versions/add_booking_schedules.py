"""Add dedicated practitioner schedules, assignments and booking metadata."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _identity():
    return (
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def upgrade():
    op.add_column("clinics", sa.Column("booking_rules", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False))
    op.create_table(
        "practitioners", *_identity(),
        sa.Column("clinic_id", sa.Uuid(), sa.ForeignKey("clinics.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("profile", sa.Text()),
        sa.Column("working_hours", JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("time_off", JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "practitioner_services", *_identity(),
        sa.Column("practitioner_id", sa.Uuid(), sa.ForeignKey("practitioners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("service_id", sa.Uuid(), sa.ForeignKey("services.id", ondelete="RESTRICT"), nullable=False),
        sa.UniqueConstraint("practitioner_id", "service_id"),
    )
    op.add_column("appointments", sa.Column("practitioner_id", sa.Uuid()))
    op.add_column("appointments", sa.Column("request_id", sa.Uuid()))
    op.add_column("appointments", sa.Column("reserved_until", sa.DateTime(timezone=True)))
    op.create_foreign_key(
        op.f("fk_appointments_practitioner_id_practitioners"), "appointments", "practitioners",
        ["practitioner_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_unique_constraint(op.f("uq_appointments_request_id"), "appointments", ["request_id"])
    op.create_index("ix_appointments_practitioner_id", "appointments", ["practitioner_id"])


def downgrade():
    op.drop_index("ix_appointments_practitioner_id", table_name="appointments")
    op.drop_constraint(op.f("uq_appointments_request_id"), "appointments", type_="unique")
    op.drop_constraint(op.f("fk_appointments_practitioner_id_practitioners"), "appointments", type_="foreignkey")
    op.drop_column("appointments", "reserved_until")
    op.drop_column("appointments", "request_id")
    op.drop_column("appointments", "practitioner_id")
    op.drop_table("practitioner_services")
    op.drop_table("practitioners")
    op.drop_column("clinics", "booking_rules")
