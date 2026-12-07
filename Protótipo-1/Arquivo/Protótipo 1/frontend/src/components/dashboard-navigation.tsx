"use client";

import { useSyncExternalStore } from "react";
import styles from "./dashboard.module.css";

const overview = "#visao-geral";
const navigation = [
  { name: "Visão geral", icon: "▦", href: overview },
  { name: "Discovery", icon: "◇", href: "#discovery" },
  { name: "Importações", icon: "⇧", href: "#importacoes" },
  { name: "Qualidade de Dados", icon: "◈", href: "#qualidade" },
  { name: "Recebimentos Vencidos", icon: "◷", href: "#recebimentos-vencidos" },
  { name: "Descobertas", icon: "◎", href: null },
  { name: "Financeiro", icon: "↗", href: "#financeiro" },
  { name: "Relatórios", icon: "▤", href: null },
  { name: "Assistente IA", icon: "✧", href: null },
  { name: "Configurações", icon: "⚙", href: null },
];

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

export function DashboardNavigation() {
  const current = useSyncExternalStore(subscribe, () => window.location.hash || overview, () => overview);

  return (
    <nav className={styles.navigation} aria-label="Navegação principal">
      <ul>
        {navigation.map(({ name, icon, href }) => (
          <li key={name}>
            {href ? (
              <a href={href} className={styles.navItem} aria-current={href === current ? "location" : undefined}>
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
  );
}
