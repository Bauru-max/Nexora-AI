"""Add receivables evidence and opportunity workflow.

Revision ID: 0004_receivables
Revises: 0003_quality
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_receivables"
down_revision = "0003_quality"
branch_labels = None
depends_on = None

STATES = "('new', 'in_analysis', 'confirmed', 'discarded', 'tracking', 'resolved')"
RECEIVABLE_STATUS = (
    "receivable_status IN ('unknown', 'open', 'cancelled') "
    "AND (direction = 'receivable' OR receivable_status = 'unknown')"
)
CANCELLATION = (
    "(receivable_status = 'cancelled' AND cancelled_on IS NOT NULL AND cancelled_on >= issued_on) "
    "OR (receivable_status <> 'cancelled' AND cancelled_on IS NULL)"
)


def record_columns():
    return (
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("source_type", sa.String(16), nullable=False),
        sa.Column("source_reference", sa.String(255), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name="source_type"),
        sa.CheckConstraint("length(trim(source_reference)) > 0", name="source_reference"),
    )


def upgrade():
    # Column-level constraints avoid recreating the invoice table referenced by payments and receipts.
    op.add_column("invoices", sa.Column(
        "receivable_status", sa.String(12),
        sa.CheckConstraint(RECEIVABLE_STATUS, name=op.f("ck_invoices_receivable_status")),
        nullable=False, server_default="unknown",
    ))
    op.add_column("invoices", sa.Column(
        "cancelled_on", sa.Date(),
        sa.CheckConstraint(CANCELLATION, name=op.f("ck_invoices_receivable_cancellation")),
    ))

    # Install the target key before SQLite copies rows into the replacement table.
    op.create_index("uq_receipts_reversal_target", "receipts", ["company_id", "id", "invoice_id", "currency"], unique=True)
    with op.batch_alter_table("receipts") as batch:
        batch.add_column(sa.Column("movement_kind", sa.String(20), nullable=False, server_default="receipt"))
        batch.add_column(sa.Column("reversal_of_id", sa.Uuid()))
        batch.create_foreign_key(
            "fk_receipts_reversal_original", "receipts",
            ["company_id", "reversal_of_id", "invoice_id", "currency"],
            ["company_id", "id", "invoice_id", "currency"],
        )
        batch.create_check_constraint(
            "financial_movement",
            "(movement_kind = 'reversal' AND reversal_of_id IS NOT NULL AND reversal_of_id <> id) "
            "OR (movement_kind IN ('receipt', 'credit_adjustment', 'debit_adjustment') AND reversal_of_id IS NULL)",
        )

    op.create_table(
        "receivable_opportunities",
        *record_columns(),
        sa.Column("invoice_id", sa.Uuid(), nullable=False),
        sa.Column("invoice_direction", sa.String(16), nullable=False, server_default="receivable"),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="new"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("evaluated_on", sa.Date(), nullable=False),
        sa.Column("snapshot_on", sa.Date(), nullable=False),
        sa.Column("rules_version", sa.String(40), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.UniqueConstraint("company_id", "id"),
        sa.UniqueConstraint("company_id", "invoice_id"),
        sa.ForeignKeyConstraint(
            ["company_id", "invoice_id", "invoice_direction", "currency"],
            ["invoices.company_id", "invoices.id", "invoices.direction", "invoices.currency"],
        ),
        sa.CheckConstraint("invoice_direction = 'receivable'", name="invoice_direction"),
        sa.CheckConstraint(f"status IN {STATES}", name="status"),
        sa.CheckConstraint("version >= 0", name="version"),
    )
    op.create_index("ix_receivable_opportunities_company_id", "receivable_opportunities", ["company_id"])
    op.create_table(
        "receivable_decisions",
        *record_columns(),
        sa.Column("opportunity_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("prior_status", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("note", sa.String(500), nullable=False),
        sa.Column("reference_date", sa.Date(), nullable=False),
        sa.Column("rules_version", sa.String(40), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["company_id", "opportunity_id"], ["receivable_opportunities.company_id", "receivable_opportunities.id"],
        ),
        sa.UniqueConstraint("company_id", "opportunity_id", "version"),
        sa.CheckConstraint(f"status IN {STATES}", name="status"),
        sa.CheckConstraint(f"prior_status IN {STATES}", name="prior_status"),
        sa.CheckConstraint("version > 0 AND status <> prior_status", name="transition"),
    )
    op.create_index("ix_receivable_decisions_company_id", "receivable_decisions", ["company_id"])


def downgrade():
    connection = op.get_bind()
    if not op.get_context().as_sql:
        for query in (
            "SELECT 1 FROM invoices WHERE receivable_status <> 'unknown' LIMIT 1",
            "SELECT 1 FROM receipts WHERE movement_kind <> 'receipt' LIMIT 1",
            "SELECT 1 FROM receivable_opportunities LIMIT 1",
        ):
            if connection.scalar(sa.text(query)) is not None:
                raise RuntimeError("Downgrade requires a database without Day 5 financial records or history.")

    op.drop_table("receivable_decisions")
    op.drop_table("receivable_opportunities")
    with op.batch_alter_table("receipts") as batch:
        batch.drop_constraint(op.f("ck_receipts_financial_movement"), type_="check")
        batch.drop_constraint("fk_receipts_reversal_original", type_="foreignkey")
        batch.drop_column("reversal_of_id")
        batch.drop_column("movement_kind")
    op.drop_index("uq_receipts_reversal_target", table_name="receipts")
    op.drop_column("invoices", "cancelled_on")
    op.drop_column("invoices", "receivable_status")
