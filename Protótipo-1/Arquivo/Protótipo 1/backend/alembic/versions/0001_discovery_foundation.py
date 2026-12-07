"""Discovery foundation

Revision ID: 0001_discovery_foundation
"""

from alembic import op
import sqlalchemy as sa


revision = '0001_discovery_foundation'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'companies',
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_companies_source_type')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_companies_source_reference')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_companies')),
    )
    op.create_table(
        'imports',
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('format', sa.String(length=8), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint("format IN ('csv', 'xlsx')", name=op.f('ck_imports_format')),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_imports_source_type')),
        sa.CheckConstraint("status IN ('registered', 'completed', 'failed')", name=op.f('ck_imports_status')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_imports_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_imports_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_imports')),
        sa.UniqueConstraint('company_id', 'id', name=op.f('uq_imports_company_id_id')),
    )
    op.create_index(op.f('ix_imports_company_id'), 'imports', ['company_id'])

    op.create_table(
        'customers',
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('import_id', sa.Uuid(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name=op.f('ck_customers_source_row'),
        ),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_customers_source_type')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_customers_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id', 'import_id'],
            ['imports.company_id', 'imports.id'],
            name=op.f('fk_customers_company_id_import_id_imports'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_customers_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_customers')),
        sa.UniqueConstraint('company_id', 'id', name=op.f('uq_customers_company_id_id')),
    )
    op.create_index(op.f('ix_customers_company_id'), 'customers', ['company_id'])

    op.create_table(
        'findings',
        sa.Column('title', sa.String(length=160), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('import_id', sa.Uuid(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name=op.f('ck_findings_source_row'),
        ),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_findings_source_type')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_findings_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id', 'import_id'],
            ['imports.company_id', 'imports.id'],
            name=op.f('fk_findings_company_id_import_id_imports'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_findings_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_findings')),
        sa.UniqueConstraint('company_id', 'id', name=op.f('uq_findings_company_id_id')),
    )
    op.create_index(op.f('ix_findings_company_id'), 'findings', ['company_id'])

    op.create_table(
        'suppliers',
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('import_id', sa.Uuid(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name=op.f('ck_suppliers_source_row'),
        ),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_suppliers_source_type')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_suppliers_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id', 'import_id'],
            ['imports.company_id', 'imports.id'],
            name=op.f('fk_suppliers_company_id_import_id_imports'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_suppliers_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_suppliers')),
        sa.UniqueConstraint('company_id', 'id', name=op.f('uq_suppliers_company_id_id')),
    )
    op.create_index(op.f('ix_suppliers_company_id'), 'suppliers', ['company_id'])

    op.create_table(
        'evidence',
        sa.Column('finding_id', sa.Uuid(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('import_id', sa.Uuid(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name=op.f('ck_evidence_source_row'),
        ),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_evidence_source_type')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_evidence_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id', 'finding_id'],
            ['findings.company_id', 'findings.id'],
            name=op.f('fk_evidence_company_id_finding_id_findings'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id', 'import_id'],
            ['imports.company_id', 'imports.id'],
            name=op.f('fk_evidence_company_id_import_id_imports'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_evidence_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_evidence')),
    )
    op.create_index(op.f('ix_evidence_company_id'), 'evidence', ['company_id'])

    op.create_table(
        'invoices',
        sa.Column('direction', sa.String(length=16), nullable=False),
        sa.Column('customer_id', sa.Uuid(), nullable=True),
        sa.Column('supplier_id', sa.Uuid(), nullable=True),
        sa.Column('number', sa.String(length=80), nullable=False),
        sa.Column('issued_on', sa.Date(), nullable=False),
        sa.Column('due_on', sa.Date(), nullable=False),
        sa.Column('amount_cents', sa.BigInteger(), nullable=False),
        sa.Column('currency', sa.String(length=3), server_default='BRL', nullable=False),
        sa.Column('import_id', sa.Uuid(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint(
            "(direction = 'payable' AND supplier_id IS NOT NULL AND customer_id IS NULL) "
            "OR (direction = 'receivable' AND customer_id IS NOT NULL AND supplier_id IS NULL)",
            name=op.f('ck_invoices_direction_party'),
        ),
        sa.CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name=op.f('ck_invoices_source_row'),
        ),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_invoices_source_type')),
        sa.CheckConstraint('amount_cents >= 0 AND amount_cents = CAST(amount_cents AS BIGINT)', name=op.f('ck_invoices_integer_cents')),
        sa.CheckConstraint('length(currency) = 3 AND currency = upper(currency)', name=op.f('ck_invoices_currency')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_invoices_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id', 'customer_id'],
            ['customers.company_id', 'customers.id'],
            name=op.f('fk_invoices_company_id_customer_id_customers'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id', 'import_id'],
            ['imports.company_id', 'imports.id'],
            name=op.f('fk_invoices_company_id_import_id_imports'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id', 'supplier_id'],
            ['suppliers.company_id', 'suppliers.id'],
            name=op.f('fk_invoices_company_id_supplier_id_suppliers'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_invoices_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_invoices')),
        sa.UniqueConstraint('company_id', 'id', 'direction', 'currency', name=op.f('uq_invoices_company_id_id_direction_currency')),
    )
    op.create_index(op.f('ix_invoices_company_id'), 'invoices', ['company_id'])

    op.create_table(
        'payments',
        sa.Column('invoice_id', sa.Uuid(), nullable=False),
        sa.Column('invoice_direction', sa.String(length=16), server_default='payable', nullable=False),
        sa.Column('paid_on', sa.Date(), nullable=False),
        sa.Column('amount_cents', sa.BigInteger(), nullable=False),
        sa.Column('currency', sa.String(length=3), server_default='BRL', nullable=False),
        sa.Column('import_id', sa.Uuid(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name=op.f('ck_payments_source_row'),
        ),
        sa.CheckConstraint("invoice_direction = 'payable'", name=op.f('ck_payments_invoice_direction')),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_payments_source_type')),
        sa.CheckConstraint('amount_cents >= 0 AND amount_cents = CAST(amount_cents AS BIGINT)', name=op.f('ck_payments_integer_cents')),
        sa.CheckConstraint('length(currency) = 3 AND currency = upper(currency)', name=op.f('ck_payments_currency')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_payments_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id', 'import_id'],
            ['imports.company_id', 'imports.id'],
            name=op.f('fk_payments_company_id_import_id_imports'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id', 'invoice_id', 'invoice_direction', 'currency'],
            ['invoices.company_id', 'invoices.id', 'invoices.direction', 'invoices.currency'],
            name=op.f('fk_payments_company_id_invoice_id_invoice_direction_currency_invoices'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_payments_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_payments')),
    )
    op.create_index(op.f('ix_payments_company_id'), 'payments', ['company_id'])

    op.create_table(
        'receipts',
        sa.Column('invoice_id', sa.Uuid(), nullable=False),
        sa.Column('invoice_direction', sa.String(length=16), server_default='receivable', nullable=False),
        sa.Column('received_on', sa.Date(), nullable=False),
        sa.Column('amount_cents', sa.BigInteger(), nullable=False),
        sa.Column('currency', sa.String(length=3), server_default='BRL', nullable=False),
        sa.Column('import_id', sa.Uuid(), nullable=True),
        sa.Column('source_row', sa.Integer(), nullable=True),
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('source_type', sa.String(length=16), nullable=False),
        sa.Column('source_reference', sa.String(length=255), nullable=False),
        sa.CheckConstraint(
            "(import_id IS NULL AND source_row IS NULL AND source_type <> 'import') "
            "OR (import_id IS NOT NULL AND source_row IS NOT NULL AND source_row > 0 "
            "AND source_row = CAST(source_row AS INTEGER))",
            name=op.f('ck_receipts_source_row'),
        ),
        sa.CheckConstraint("invoice_direction = 'receivable'", name=op.f('ck_receipts_invoice_direction')),
        sa.CheckConstraint("source_type IN ('synthetic', 'manual', 'import')", name=op.f('ck_receipts_source_type')),
        sa.CheckConstraint('amount_cents >= 0 AND amount_cents = CAST(amount_cents AS BIGINT)', name=op.f('ck_receipts_integer_cents')),
        sa.CheckConstraint('length(currency) = 3 AND currency = upper(currency)', name=op.f('ck_receipts_currency')),
        sa.CheckConstraint('length(trim(source_reference)) > 0', name=op.f('ck_receipts_source_reference')),
        sa.ForeignKeyConstraint(
            ['company_id', 'import_id'],
            ['imports.company_id', 'imports.id'],
            name=op.f('fk_receipts_company_id_import_id_imports'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id', 'invoice_id', 'invoice_direction', 'currency'],
            ['invoices.company_id', 'invoices.id', 'invoices.direction', 'invoices.currency'],
            name=op.f('fk_receipts_company_id_invoice_id_invoice_direction_currency_invoices'),
        ),
        sa.ForeignKeyConstraint(
            ['company_id'],
            ['companies.id'],
            name=op.f('fk_receipts_company_id_companies'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_receipts')),
    )
    op.create_index(op.f('ix_receipts_company_id'), 'receipts', ['company_id'])



def downgrade() -> None:
    op.drop_table('receipts')
    op.drop_table('payments')
    op.drop_table('invoices')
    op.drop_table('evidence')
    op.drop_table('suppliers')
    op.drop_table('findings')
    op.drop_table('customers')
    op.drop_table('imports')
    op.drop_table('companies')
