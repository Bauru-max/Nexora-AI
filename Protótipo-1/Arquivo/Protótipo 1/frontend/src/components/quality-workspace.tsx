"use client";

import { useEffect, useState } from "react";
import styles from "./quality-workspace.module.css";

type Run = { id: string; filename: string; sheet: string; created_at: string; score: number | null; total: number;
  valid: number; inconsistent: number; duplicates: number; severity: Record<string, number> };
type Issue = { id: string; line: number; record: string | null; field: string; original: string | null;
  normalized: string | null; category: string; severity: string; reason: string; suggestion: string;
  status: string; revision: number };
type Report = Run & { pending: number; problems: Issue[]; categories: Record<string, number>; header: string[];
  rows: { line: number; original: (string | null)[]; normalized: Record<string, string | null> }[];
  audit: { issue_id: string; status: string; prior_status: string; revision: number; note: string; created_at: string }[] };
const levels: Record<string, string> = { critical: "Crítico", high: "Alto", medium: "Médio", low: "Baixo" };
const statuses: Record<string, string> = { pending: "Pendente", approved: "Aprovado", rejected: "Rejeitado", deferred: "Revisão posterior" };

async function request<T>(suffix = "", options?: RequestInit): Promise<T> {
  const response = await fetch("/api/quality" + suffix, { cache: "no-store", ...options });
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Não foi possível concluir a operação.");
  return body as T;
}

export function QualityWorkspace() {
  const [history, setHistory] = useState<Run[]>([]);
  const [report, setReport] = useState<Report>();
  const [query, setQuery] = useState("");
  const [severity, setSeverity] = useState("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selected, setSelected] = useState("");
  const [note, setNote] = useState("");

  async function load(id?: string) {
    setBusy(true);
    setError("");
    try {
      if (id) {
        setReport(await request<Report>("/" + id));
      } else {
        const runs = await request<Run[]>();
        setHistory(runs);
        setReport(runs.length ? await request<Report>("/" + runs[0].id) : undefined);
      }
      setSelected("");
      setSeverity("");
      setCategory("");
      setStatus("");
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Erro ao consultar a qualidade.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    function refresh() { void load(); }
    refresh();
    window.addEventListener("nexora-quality-updated", refresh);
    return () => window.removeEventListener("nexora-quality-updated", refresh);
  }, []);

  async function decide(issue: Issue, decision: string) {
    if (!report || !note.trim()) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await request("/" + report.id + "/" + issue.id, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: decision, revision: issue.revision, note }),
      });
      setNote("");
      setReport(await request<Report>("/" + report.id));
      setNotice("Decisão registrada no histórico de auditoria.");
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Erro ao gravar a revisão.");
    } finally {
      setBusy(false);
    }
  }

  const filtered = report?.problems.filter((issue) =>
    (!severity || issue.severity === severity) && (!category || issue.category === category) &&
    (!status || issue.status === status) && [issue.record, issue.reason, issue.field, String(issue.line)]
      .some((value) => value?.toLocaleLowerCase("pt-BR").includes(query.toLocaleLowerCase("pt-BR").trim()))) ?? [];
  const issue = report?.problems.find((problem) => problem.id === selected);
  const row = report?.rows.find((item) => item.line === issue?.line);

  return <section id="qualidade" className={styles.zone} aria-busy={busy}>
    <header><h2>Qualidade de Dados</h2><button disabled={busy} onClick={() => void load()}>Atualizar validações</button></header>
    {busy && <p role="status">Carregando a central de qualidade…</p>}
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!report && !busy && !error && <p>Nenhuma validação registrada. Confirme um arquivo em Importações para analisar seus registros.</p>}
    {report && <>
      <label>Histórico de validações <select disabled={busy} value={report.id} onChange={(event) => void load(event.target.value)}>
        {history.map((run) => <option key={run.id} value={run.id}>{run.filename} · {new Date(run.created_at).toLocaleString("pt-BR")}</option>)}
      </select></label>
      <p>Aba {report.sheet}. Indicadores da validação selecionada.</p>
      <div className={styles.grid}>{[
        ["Analisados", report.total], ["Válidos", report.valid], ["Inconsistentes", report.inconsistent],
        ["Possíveis duplicidades", report.duplicates], ["Aguardando revisão", report.pending], ["Problemas críticos", report.severity.critical],
      ].map(([label, value]) => <div key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
      <p>Índice geral de qualidade <strong>{report.score ?? "—"}%</strong></p>
      {report.score !== null && <progress max={100} value={report.score} aria-label="Índice geral de qualidade" />}
      <div className={styles.charts}>
        <div><h3>Gravidade</h3>{Object.entries(report.severity).map(([name, count]) =>
          <button key={name} aria-pressed={severity === name} onClick={() => setSeverity(severity === name ? "" : name)}>
            <span>{levels[name]}</span><meter min={0} max={Math.max(1, report.problems.length)} value={count} aria-label={levels[name]} />{count}
          </button>)}</div>
        <div><h3>Categoria</h3>{Object.entries(report.categories).map(([name, count]) =>
          <button key={name} aria-pressed={category === name} onClick={() => setCategory(category === name ? "" : name)}>
            <span>{name}</span><meter min={0} max={Math.max(1, report.problems.length)} value={count} aria-label={name} />{count}
          </button>)}</div>
      </div>
      <div className={styles.filters}>
        <label>Pesquisar <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        <label>Revisão <select value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">Todas</option>{Object.entries(statuses).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select></label>
      </div>
      {filtered.length ? <div className={styles.scroll} tabIndex={0} role="region" aria-label="Problemas de qualidade">
        <table><thead><tr><th>Linha</th><th>Campo</th><th>Gravidade</th><th>Ocorrência</th><th>Revisão</th></tr></thead>
          <tbody>{filtered.map((item) => <tr key={item.id}><td>{item.line}</td><td>{item.field}</td>
            <td><span data-level={item.severity}>{levels[item.severity]}</span></td><td>{item.reason}</td>
            <td><button onClick={() => { setSelected(item.id); setNote(""); }}>{statuses[item.status]} · Abrir</button></td></tr>)}</tbody>
        </table>
      </div> : <p>Nenhum problema corresponde à consulta.</p>}
      {issue && row && <div className={styles.detail}>
        <h3>Revisão da linha {issue.line}</h3>
        <p>{report.filename} · {report.sheet} · {issue.id}</p>
        <p>Original <strong>{issue.original ?? "—"}</strong> · Normalizado <strong>{issue.normalized ?? "—"}</strong></p>
        <p>{issue.suggestion}</p>
        <details><summary>Comparar a linha completa</summary>
          <p>Original</p><pre>{JSON.stringify(report.header.map((name, index) => [name, row.original[index] ?? null]), null, 2)}</pre>
          <p>Normalizado</p><pre>{JSON.stringify(row.normalized, null, 2)}</pre>
        </details>
        <label>Justificativa <input value={note} maxLength={500} onChange={(event) => setNote(event.target.value)} /></label>
        <p>A decisão registra a revisão da proposta. Alterações em lançamentos exigem uma operação própria.</p>
        <div className={styles.filters}>{[["approved", "Aprovar proposta"], ["rejected", "Rejeitar"], ["deferred", "Revisar depois"]].map(([value, label]) =>
          <button key={value} disabled={busy || !note.trim()} onClick={() => void decide(issue, value)}>{label}</button>)}</div>
      </div>}
      <details><summary>Histórico de auditoria ({report.audit.length})</summary>
        {report.audit.map((event) => <p key={event.issue_id + event.revision}>{new Date(event.created_at).toLocaleString("pt-BR")} · {event.issue_id} · {statuses[event.prior_status]} → {statuses[event.status]} · {event.note}</p>)}
      </details>
    </>}
  </section>;
}
