# Nexora AI

Nexora Discovery V0.1, da Baldo Technologies.

**Intelligence that drives profit.**

## Requisitos

Python 3.12 e Node.js 24.23.0 LTS com npm. Execute os comandos a partir da pasta `Arquivo/Protótipo 1`, que contém `backend/`, `frontend/` e `scripts/`.

O ambiente Python fica na `.venv` da raiz operacional. Neste workspace, o Node portátil de macOS Apple Silicon fica na raiz indicada pelo Git. Configure cada terminal a partir da pasta do projeto.

```sh
NEXORA_WORKSPACE="$(git rev-parse --show-toplevel)"
NEXORA_PYTHON="$PWD/.venv/bin/python"
export PATH="$NEXORA_WORKSPACE/.tools/node-v24.23.0-darwin-arm64/bin:$PATH"
```

Em uma instalação nova, disponibilize a versão indicada do Node.js no PATH e prepare o Python na raiz operacional.

```sh
python3.12 -m venv .venv
NEXORA_PYTHON="$PWD/.venv/bin/python"
"$NEXORA_PYTHON" -m pip install -r backend/requirements.txt
```

## Backend

Inicialize o banco e carregue a Nexora Demo Company antes de iniciar o servidor. É possível repetir o comando de carga no SQLite local.

```sh
"$NEXORA_PYTHON" -m alembic -c backend/alembic.ini upgrade head
(cd backend && "$NEXORA_PYTHON" -m app.seed)
"$NEXORA_PYTHON" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

O SQLite padrão é `data/nexora.sqlite3`, ignorado pelo Git. Para usar outro arquivo, exporte `NEXORA_DATABASE_URL` com um caminho absoluto no terminal antes de executar a migração, o seed e o backend. Os serviços internos destinam-se à demonstração em loopback. A confirmação de importações e o registro de análises e decisões gravam no banco local.

Se mudar a porta da API local, configure `NEXORA_BACKEND_PORT` no terminal do backend e `NEXORA_API_URL` no frontend. Se mudar a porta do frontend, configure `NEXORA_FRONTEND_PORT` nos dois serviços para as verificações de origem.

- Saúde em [127.0.0.1:8000/health](http://127.0.0.1:8000/health).
- Status em [127.0.0.1:8000/api/v1/status](http://127.0.0.1:8000/api/v1/status).
- OpenAPI em [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
- Empresa fictícia e contagens em [127.0.0.1:8000/api/v1/internal/companies/demo](http://127.0.0.1:8000/api/v1/internal/companies/demo).

## Prévia do frontend

Em outro terminal, com o Node.js no PATH, instale as dependências quando necessário e inicie a prévia com Webpack e Hot Reload.

```sh
npm --prefix frontend ci --no-audit --no-fund
NEXT_TELEMETRY_DISABLED=1 npm --prefix frontend run dev -- --port 3001
```

Neste workspace, também é possível reinstalar pelo cache local com `npm --prefix frontend ci --offline --cache "$NEXORA_WORKSPACE/.tools/npm-cache" --no-audit --no-fund`.

Abra [127.0.0.1:3001](http://127.0.0.1:3001/). O build do checkpoint do Dia 1 ocupa a porta `3000` nesta sessão. Antes de executar `npm start` em outro terminal, confira a porta ou selecione uma que esteja livre. Se o backend mudar de endereço, copie `.env.example` para `frontend/.env.local` e ajuste `NEXORA_API_URL`.

## Verificação

Execute as verificações na raiz operacional. Se um build anterior estiver atendendo na porta `3000`, execute o build de verificação em uma cópia temporária para preservar o artefato servido.

```sh
"$NEXORA_PYTHON" -m pip check
"$NEXORA_PYTHON" -m alembic -c backend/alembic.ini check
(cd backend && "$NEXORA_PYTHON" -m pytest -W error)
NEXT_TELEMETRY_DISABLED=1 npm --prefix frontend run build
npm --prefix frontend run typecheck
"$NEXORA_PYTHON" scripts/smoke_test.py
```

O teste integrado cria e carrega um SQLite temporário, inicia servidores em portas livres e valida o painel com a API operante, desligada e devolvendo uma resposta incompleta. A prévia apresenta registros fictícios e identifica funções pendentes.

Consulte os limites da demonstração e as informações de persistência na [arquitetura](docs/ARCHITECTURE.md), no [contrato CSV/XLSX](docs/IMPORT_CONTRACTS.md) e no [status do projeto](docs/PROJECT_STATUS.md).

## Importações do Dia 3

Na prévia, abra **Importações** e selecione uma das duas planilhas de `data/synthetic`. Os passos de mapeamento, confirmação e conferência do histórico estão no [contrato CSV/XLSX](docs/IMPORT_CONTRACTS.md).

## Qualidade de Dados do Dia 4

A central mostra as validações dos lotes confirmados. O [guia de qualidade](docs/DATA_QUALITY.md) explica o índice e o teste com os novos exemplos CSV e XLSX.

## Recebimentos Vencidos do Dia 5

Abra a [Central de Recebimentos Vencidos](http://127.0.0.1:3001/#recebimentos-vencidos) após migrar a base e confirmar uma importação sintética. O [guia de recebimentos](docs/RECEIVABLES.md) documenta os indicadores por moeda, as regras, os dados de teste e o fluxo de registro e auditoria.
