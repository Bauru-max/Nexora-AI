import { Suspense } from "react";
import { QualityWorkspace } from "../components/quality-workspace";
import { ImportWorkspace } from "../components/import-workspace";

import { DashboardContent, DashboardLoading } from "../components/dashboard-content";
import styles from "../components/dashboard.module.css";
import { StatusPanel, SystemStatus } from "../components/system-status";

const navigation = [
  { name: "Visão geral", icon: "▦", href: "#visao-geral" },
  { name: "Discovery", icon: "◇", href: "#discovery" },
  { name: "Importações", icon: "⇧", href: "#importacoes" },
  { name: "Qualidade de Dados", icon: "◈", href: "#qualidade" },
  { name: "Descobertas", icon: "◎", href: null },
  { name: "Financeiro", icon: "↗", href: "#financeiro" },
  { name: "Relatórios", icon: "▤", href: null },
  { name: "Assistente IA", icon: "✧", href: null },
  { name: "Configurações", icon: "⚙", href: null },
];

export default function Home() {
  return (
    <div className={styles.shell}>
      <a className={styles.skipLink} href="#visao-geral">Pular para o conteúdo</a>
      <aside className={styles.sidebar}>
        <a className={styles.brand} href="#visao-geral" aria-label="Nexora AI, visão geral">
          <span className={styles.brandIcon} aria-hidden="true"><span /></span>
          <span>
            <strong>NEXORA <b>AI</b></strong>
            <small>BALDO TECHNOLOGIES</small>
          </span>
        </a>
        <nav className={styles.navigation} aria-label="Navegação principal">
          <ul>
            {navigation.map(({ name, icon, href }) => (
              <li key={name}>
                {href ? (
                  <a href={href} className={styles.navItem} aria-current={href === "#visao-geral" ? "page" : undefined}>
                    <span className={styles.navIcon} aria-hidden="true">{icon}</span>{name}
                  </a>
                ) : (
                  <span className={styles.navItem} aria-disabled="true">
                    <span className={styles.navIcon} aria-hidden="true">{icon}</span>{name}
                    <small>Indisponível</small>
                  </span>
                )}
              </li>
            ))}
          </ul>
        </nav>
        <p className={styles.sidebarFooter} lang="en">Intelligence that drives profit.</p>
      </aside>
      <main className={styles.main} id="visao-geral" tabIndex={-1}>
        <div className={styles.topbar}>
          <span>Nexora Discovery V0.1</span>
          <span className={styles.demoPill}>Ambiente de demonstração</span>
        </div>
        <div className={styles.content}>
          <header className={styles.hero}>
            <div>
              <h1>Visão geral</h1>
              <p>Consulte os registros financeiros da empresa de demonstração.</p>
            </div>
            <Suspense fallback={<StatusPanel state="loading" />}>
              <SystemStatus />
            </Suspense>
          </header>
          <Suspense fallback={<DashboardLoading />}>
            <DashboardContent />
          </Suspense>
          <ImportWorkspace />
          <QualityWorkspace />
        </div>
      </main>
    </div>
  );
}
