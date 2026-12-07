"use client";

import { useEffect, useState } from "react";
import styles from "./import-workspace.module.css";

const fields = {
  category: "Categoria financeira (opcional)",
  record_type: "Tipo", reference: "Referência", currency: "Moeda", transaction_date: "Data do registro",
  due_date: "Vencimento", counterparty_reference: "Referência da contraparte",
  invoice_reference: "Referência da fatura", amount_cents: "Valor em centavos", amount_brl: "Valor em reais",
  invoice_status: "Situação da fatura a receber", cancelled_on: "Data do cancelamento",
  movement_kind: "Natureza do recebimento", reversal_of: "Referência do recebimento estornado",
};
const types: Record<string, string> = {
  payable_invoice: "Fatura a pagar", receivable_invoice: "Fatura a receber", payment: "Pagamento", receipt: "Recebimento",
};
type Row = { line: number; reference?: string; date?: string; type?: string; amount_cents?: string; currency?: string; error?: string };
type Report = { sheet: string; rows: Row[]; accepted: number; rejected: number };
type Preview = Report & { columns: string[]; mapping: Record<string, number>; ready: boolean; fingerprint?: string; id?: string };
type Batch = { id: string; filename: string; created_at: string; status: string; report: Report | null };

const locale = "pt-BR";

function cents(value: string, currency = "BRL") {
  const digits = value.padStart(3, "0");
  const amount = BigInt(digits.slice(0, -2));
  const format = new Intl.NumberFormat(locale, { style: "currency", currency });
  return format.formatToParts(amount).map((part) => part.type === "fraction" ? digits.slice(-2) : part.value).join("");
}

function Results({ report }: { report: Report }) {
  return <>
    <p>{report.sheet} · {report.accepted} aceitos · {report.rejected} rejeitados</p>
    <div className={styles.scroll} tabIndex={0} role="region" aria-label="Relatório de registros">
      <table><thead><tr><th>Linha</th><th>Referência</th><th>Data</th><th>Valor</th><th>Resultado</th></tr></thead>
        <tbody>{report.rows.map((row) => <tr key={row.line}>
          <td>{row.line}</td><td>{row.reference ?? "—"}</td><td>{row.date?.split("-").reverse().join("/") ?? "—"}</td>
          <td>{row.amount_cents ? cents(row.amount_cents, row.currency) : "—"}</td>
          <td>{row.error ?? types[row.type ?? ""]}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </>;
}

export function ImportWorkspace() {
  const [file, setFile] = useState<File>();
  const [preview, setPreview] = useState<Preview>();
  const [mapping, setMapping] = useState<Record<string, number>>({});
  const [history, setHistory] = useState<Batch[]>([]);
  const [historyError, setHistoryError] = useState(false);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");

  async function refreshHistory() {
    try {
      const response = await fetch("/api/import-files/history", { cache: "no-store" });
      if (!response.ok) throw new Error();
      setHistory(await response.json());
      setHistoryError(false);
    } catch {
      setHistoryError(true);
    }
  }
  useEffect(() => { void refreshHistory(); }, []);

  async function run(action: "preview" | "confirm", selected: File, columns?: Record<string, number>) {
    setMessage("");
    setBusy(action === "preview" ? "Validando e preparando a prévia…" : "Gravando registros aceitos…");
    const query = new URLSearchParams({ filename: selected.name });
    if (columns) query.set("mapping", JSON.stringify(columns));
    if (action === "confirm" && preview?.fingerprint) query.set("fingerprint", preview.fingerprint);
    try {
      const response = await fetch("/api/import-files/" + action + "?" + query, { method: "POST", body: selected });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Não foi possível processar o arquivo.");
      setPreview(result);
      setMapping(result.mapping);
      if (result.id) {
        setMessage("Importação concluída. Consulte os registros aceitos e a análise em Qualidade de Dados.");
        await refreshHistory();
        window.dispatchEvent(new Event("nexora-quality-updated"));
      } else if (!result.ready) {
        setMessage("Associe tipo, referência, moeda, data e uma coluna de valor. Mapeie os vínculos aplicáveis.");
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Falha ao importar o arquivo.");
    } finally {
      setBusy("");
    }
  }

  function selectFile(selected?: File) {
    if (!selected || busy) return;
    setPreview(undefined);
    setMapping({});
    setFile(undefined);
    if (!/\.(csv|xlsx)$/i.test(selected.name) || selected.size > 2 * 1024 * 1024 || selected.size === 0) {
      setMessage("Selecione um CSV ou XLSX não vazio, de até 2 MiB.");
      return;
    }
    setFile(selected);
    void run("preview", selected);
  }

  return <section id="importacoes" className={styles.panel} aria-labelledby="import-title" aria-busy={Boolean(busy)}>
    <h2 id="import-title">Importações</h2>
    <p>Carregue uma planilha fictícia, revise o mapeamento e confirme os registros aceitos.</p>
    <label className={styles.drop} onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
      event.preventDefault();
      selectFile(event.dataTransfer.files[0]);
    }}>
      <strong>Arraste uma planilha ou selecione um arquivo</strong>
      <span>CSV ou XLSX · até 2 MiB · até 1.000 linhas</span>
      <input type="file" accept=".csv,.xlsx" disabled={Boolean(busy)} onChange={(event) => {
        selectFile(event.currentTarget.files?.[0]);
        event.currentTarget.value = "";
      }} />
    </label>
    {file && <p>{file.name}</p>}
    {busy && <div role="status"><progress aria-label={busy} /> {busy}</div>}
    {message && <p role="status">{message}</p>}
    {preview && !preview.id && file && <>
      <fieldset disabled={Boolean(busy)}>
        <legend>Mapeamento de colunas</legend>
        <div className={styles.mapping}>{Object.entries(fields).map(([field, label]) =>
          <label key={field}>{label}<select value={mapping[field] ?? ""} onChange={(event) => {
            const next = { ...mapping };
            if (event.target.value === "") delete next[field];
            else {
              if (field === "amount_cents") delete next.amount_brl;
              if (field === "amount_brl") delete next.amount_cents;
              next[field] = Number(event.target.value);
            }
            setMapping(next);
          }}>
            <option value="">Não mapear</option>
            {preview.columns.map((column, index) => <option key={column} value={index}>{column}</option>)}
          </select></label>
        )}</div>
        <div className={styles.actions}>
          <button onClick={() => void run("preview", file, mapping)}>Atualizar prévia</button>
          <button disabled={!preview.ready || JSON.stringify(mapping) !== JSON.stringify(preview.mapping)}
            onClick={() => void run("confirm", file, mapping)}>Confirmar importação</button>
        </div>
      </fieldset>
    </>}
    {preview?.ready && <><h3>{preview.id ? "Relatório da importação" : "Pré-visualização"}</h3><Results report={preview} /></>}
    <h3>Histórico de importações</h3>
    {historyError && <p role="status">Histórico indisponível. <button onClick={() => void refreshHistory()}>Tentar novamente</button></p>}
    {!history.length && !historyError && <p>Nenhuma importação registrada.</p>}
    {history.map((entry) => <details key={entry.id}><summary>{entry.filename} · {new Date(entry.created_at).toLocaleString("pt-BR")}</summary>
      {entry.report ? <Results report={entry.report} /> : <p>Lote de referência, sem relatório de upload.</p>}
    </details>)}
  </section>;
}
