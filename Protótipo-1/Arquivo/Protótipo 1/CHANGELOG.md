# Changelog

## Dia 5 · 07/12/2026

- Central de Recebimentos Vencidos com indicadores por moeda, envelhecimento do saldo, ranking de clientes, evidências e filtros de oportunidades.
- Regras determinísticas para saldos a receber, pagamentos parciais, estornos, cancelamentos e ajustes explícitos. Registros inconsistentes seguem para revisão.
- Oportunidades persistidas por empresa e fatura, com seis status, justificativa e auditoria transacional.
- Importação compatível com os arquivos anteriores e novas amostras sintéticas em CSV e XLSX.

## Dia 2 · 07/12/2026

- Fundação de dados com SQLAlchemy, SQLite e migração Alembic. Esquema preparado para PostgreSQL.
- Modelos com UUID, timestamps UTC, contexto da empresa, proveniência e valores em centavos inteiros.
- Carga reproduzível da Nexora Demo Company, contratos CSV/XLSX e consultas internas paginadas.
- Dashboard em português com registros fictícios, indicação das funções pendentes e prévia Webpack com Hot Reload.

## 0.1.0 · 06/12/2026

- Fundação local com FastAPI, endpoints de saúde e status e testes de contrato.
- Página inicial do Nexora Discovery com consulta de status ao backend e estados de carregamento e indisponibilidade.
- Documentação de arquitetura, decisões e segurança.
