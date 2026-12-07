# Arquitetura

O FastAPI serve GET /health e GET /api/v1/status. Pydantic define a resposta pública de cada rota. O Next.js faz a consulta de status no servidor, com timeout de 2,5 segundos e cache desativado, e renderiza o resultado na página inicial.

O layout surge em frontend/src/app, o painel de status em frontend/src/components e o cliente HTTP em frontend/src/services. A API versionada fica em backend/app/api.

O Nexora Core será introduzido quando houver importação e análise financeira. SQLite, SQLAlchemy e Alembic serão introduzidos com a persistência. O caminho para PostgreSQL deverá preservar os contratos e a proveniência dos registros.
