# Arquitetura

O FastAPI mantém os contratos `GET /health` e `GET /api/v1/status` do Dia 1. O servidor Next.js consulta o status e os registros internos com timeout de 2,5 segundos por chamada e cache desativado. O navegador recebe o dashboard, onde o status da API e a disponibilidade da base de demonstração são informados separadamente.

O layout fica em `frontend/src/app`, os componentes em `frontend/src/components` e o cliente HTTP em `frontend/src/services`. A API versionada está em `backend/app/api`. A página lê a empresa de demonstração em `/api/v1/internal/companies/demo` e busca os recursos paginados dessa empresa.

## Persistência e migrações

A sessão SQLAlchemy é aberta por consulta em `backend/app/db/session.py`. O SQLite usa um arquivo local e ativa chaves estrangeiras em cada conexão. A migração inicial do Alembic cria nove tabelas e explicita sua ordem de criação e remoção. A inicialização do backend utiliza o esquema migrado. O seed roda por comando explícito em transação e usa UUIDs, datas e valores determinísticos.

As entidades operacionais guardam `company_id`. As chaves estrangeiras compostas carregam o mesmo identificador da empresa ao vincular faturas a contrapartes, lotes de origem, pagamentos, recebimentos e evidências a descobertas. Pagamentos referenciam faturas a pagar e recebimentos, faturas a receber, na moeda da fatura. As consultas internas filtram todos os recursos pela empresa da rota e validam a paginação.

`NEXORA_DATABASE_URL` permite selecionar o dialeto. Tipos UUID, `BIGINT`, datas UTC e restrições foram preparados para o PostgreSQL. A geração do SQL da migração foi verificada offline. Um ambiente PostgreSQL real ainda requer driver apropriado, execução das migrações e testes de integração no servidor.

## Limites da demonstração

O frontend e o backend usam loopback. A seleção de empresa por UUID e as chaves estrangeiras protegem a integridade dos vínculos. O acesso aos dados por usuários reais depende de autenticação, autorização e validação do isolamento por empresa. Importação de arquivos, detectores, inferências financeiras e relatório seguem fora da demonstração.
