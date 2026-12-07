import { getDemoDashboard, type DemoDashboard, type Invoice } from "../services/demo";
import { InvoiceTable, MovementsList, type MovementRow } from "./financial-records";
import styles from "./dashboard.module.css";

const numberFormat = new Intl.NumberFormat("pt-BR");
const metrics = [
  { resource: "invoices", label: "Faturas", icon: "▤" },
  { resource: "payments", label: "Pagamentos", icon: "↗" },
  { resource: "receipts", label: "Recebimentos", icon: "↙" },
  { resource: "imports", label: "Lotes de origem", icon: "⇧" },
] as const;

const importLabels: Record<string, string> = {
  registered: "Registrada",
  completed: "Concluída",
  failed: "Com falha",
};

export function DashboardLoading() {
  return <p className={`${styles.panel} ${styles.empty}`} role="status">Consultando a base de demonstração…</p>;
}

export async function DashboardContent() {
  const data = await getDemoDashboard();
  if (!data) return (
    <section className={`${styles.panel} ${styles.dataError}`} aria-labelledby="data-unavailable-heading">
      <h2 id="data-unavailable-heading">Base de demonstração indisponível</h2>
      <p>Atualize a página para consultar os registros novamente.</p>
      <div id="financeiro" />
      <div id="discovery" />
    </section>
  );

  return <LoadedDashboard data={data} />;
}

function LoadedDashboard({ data }: { data: DemoDashboard }) {
  const { company, customers, suppliers, invoices, payments, receipts, imports } = data;
  const counterparties = new Map([...customers, ...suppliers].map((entry) => [entry.id, entry.name]));
  const invoiceNumbers = new Map(invoices.map((invoice) => [invoice.id, invoice.number]));

  function getCounterparty(invoice: Invoice) {
    const id = invoice.direction === "payable" ? invoice.supplier_id : invoice.customer_id;
    return (id && counterparties.get(id)) || "Contraparte indisponível";
  }

  const invoiceRows = invoices.map((invoice) => ({
    id: invoice.id,
    number: invoice.number,
    counterparty: getCounterparty(invoice),
    direction: invoice.direction,
    dueOn: invoice.due_on,
    amountCents: invoice.amount_cents,
    currency: invoice.currency,
    sourceReference: invoice.source_reference,
  }));

  const movements: MovementRow[] = [
    ...payments.map((payment) => ({
      id: payment.id,
      kind: "payment" as const,
      invoiceNumber: invoiceNumbers.get(payment.invoice_id) ?? "Fatura vinculada",
      bookedOn: payment.paid_on,
      amountCents: payment.amount_cents,
      currency: payment.currency,
      sourceReference: payment.source_reference,
    })),
    ...receipts.map((receipt) => ({
      id: receipt.id,
      kind: receipt.movement_kind ?? "receipt",
      invoiceNumber: invoiceNumbers.get(receipt.invoice_id) ?? "Fatura vinculada",
      bookedOn: receipt.received_on,
      amountCents: receipt.amount_cents,
      currency: receipt.currency,
      sourceReference: receipt.source_reference,
    })),
  ];
  movements.sort((first, second) => second.bookedOn.localeCompare(first.bookedOn) || first.id.localeCompare(second.id));

  return (
    <>
      <section className={styles.section} aria-labelledby="company-heading">
        <header className={styles.sectionHeader}>
          <div>
            <p className={styles.sectionLabel}>Empresa de demonstração</p>
            <h2 id="company-heading">{company.name}</h2>
          </div>
          <span className={styles.scopeLabel}>Dados fictícios</span>
        </header>
        <dl className={styles.metrics}>
          {metrics.map((metric) => (
            <div key={metric.resource} className={styles.metric}>
              <span className={styles.metricIcon} aria-hidden="true">{metric.icon}</span>
              <dt>{metric.label}</dt>
              <dd>{numberFormat.format(company.counts[metric.resource])}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className={styles.section} id="financeiro" aria-labelledby="financial-heading">
        <header className={styles.sectionHeader}>
          <h2 id="financial-heading">Registros financeiros</h2>
          <span className={styles.scopeLabel}>Somente consulta</span>
        </header>
        <div className={styles.financialGrid}>
          <InvoiceTable invoices={invoiceRows} />
          <MovementsList movements={movements} />
        </div>
      </section>

      <section className={styles.section} id="discovery" aria-labelledby="discovery-heading">
        <header className={styles.sectionHeader}>
          <h2 id="discovery-heading">Discovery</h2>
          <a className={styles.scopeLabel} href="#recebimentos-vencidos">Recebimentos Vencidos</a>
        </header>
        <div className={styles.catalogGrid}>
          <details className={styles.catalogPanel}>
            <summary>Clientes <strong>{numberFormat.format(company.counts.customers)}</strong></summary>
            {customers.length ? (
              <ul className={styles.catalogList}>
                {customers.map((customer) => <li key={customer.id}>{customer.name}</li>)}
              </ul>
            ) : <p className={styles.empty}>Nenhum cliente cadastrado.</p>}
          </details>
          <details className={styles.catalogPanel}>
            <summary>Fornecedores <strong>{numberFormat.format(company.counts.suppliers)}</strong></summary>
            {suppliers.length ? (
              <ul className={styles.catalogList}>
                {suppliers.map((supplier) => <li key={supplier.id}>{supplier.name}</li>)}
              </ul>
            ) : <p className={styles.empty}>Nenhum fornecedor cadastrado.</p>}
          </details>
          <details className={styles.catalogPanel}>
            <summary>Origem dos dados <strong>{numberFormat.format(company.counts.imports)}</strong></summary>
            {imports.length ? (
              <ul className={styles.catalogList}>
                {imports.map((entry) => (
                  <li key={entry.id}>
                    {entry.filename}
                    <small>{entry.format.toUpperCase()} · {importLabels[entry.status] ?? entry.status} · {entry.source_reference}</small>
                  </li>
                ))}
              </ul>
            ) : <p className={styles.empty}>Nenhuma origem cadastrada.</p>}
          </details>
        </div>
      </section>
    </>
  );
}
