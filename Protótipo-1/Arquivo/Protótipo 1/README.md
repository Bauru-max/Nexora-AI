# Nexora AI

Nexora Discovery V0.1, da Baldo Technologies.

**Intelligence that drives profit.**

## Requisitos

Python 3.12 e Node.js 24.23.0 LTS com npm. Execute os comandos a partir da pasta `Arquivo/Protótipo 1`, que contém `backend/`, `frontend/` e `scripts/`.

Neste workspace, o Python virtual e o Node portátil de macOS Apple Silicon já estão instalados na raiz indicada pelo Git. A partir da pasta do projeto, configure cada terminal com:

```sh
NEXORA_WORKSPACE="$(git rev-parse --show-toplevel)"
NEXORA_PYTHON="$NEXORA_WORKSPACE/.venv/bin/python"
export PATH="$NEXORA_WORKSPACE/.tools/node-v24.23.0-darwin-arm64/bin:$PATH"
```

Para uma instalação nova, disponibilize a versão indicada do Node.js no PATH e prepare o Python na raiz do projeto:

```sh
python3.12 -m venv .venv
NEXORA_PYTHON="$PWD/.venv/bin/python"
"$NEXORA_PYTHON" -m pip install -r backend/requirements.txt
```

## Backend

```sh
"$NEXORA_PYTHON" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

- Saúde em [127.0.0.1:8000/health](http://127.0.0.1:8000/health).
- Status em [127.0.0.1:8000/api/v1/status](http://127.0.0.1:8000/api/v1/status).
- OpenAPI em [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Frontend

Em outro terminal, com o Node.js no PATH, instale as dependências se necessário e inicie o frontend:

```sh
npm --prefix frontend ci --no-audit --no-fund
NEXT_TELEMETRY_DISABLED=1 npm --prefix frontend run dev
```

Neste workspace, também é possível reinstalar pelo cache local com `npm --prefix frontend ci --offline --cache "$NEXORA_WORKSPACE/.tools/npm-cache" --no-audit --no-fund`.

Abra [127.0.0.1:3000](http://127.0.0.1:3000). Se o backend usar outro endereço, copie `.env.example` para `frontend/.env.local` e ajuste `NEXORA_API_URL`.

## Verificação

Na raiz:

```sh
"$NEXORA_PYTHON" -m pip check
(cd backend && "$NEXORA_PYTHON" -m pytest -W error)
NEXT_TELEMETRY_DISABLED=1 npm --prefix frontend run build
npm --prefix frontend run typecheck
"$NEXORA_PYTHON" scripts/smoke_test.py
```

O painel consulta o backend a cada carregamento da página. Recarregue com o backend ativo para verificar “Operacional” e com o backend desligado para verificar “Backend indisponível”.
