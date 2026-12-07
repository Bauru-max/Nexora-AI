"""Persist import reports and prevent duplicate file fingerprints."""

from alembic import op
import sqlalchemy as sa

revision = "0002_import_reports"
down_revision = "0001_discovery_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("imports", sa.Column("report", sa.JSON(), nullable=True))
    op.create_index("uq_imports_company_source", "imports", ["company_id", "source_reference"], unique=True)


def downgrade():
    op.drop_index("uq_imports_company_source", table_name="imports")
    op.drop_column("imports", "report")
