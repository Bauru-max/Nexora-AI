# Status do projeto

## 07/12/2026 · Aceite do proprietário para o Dia 5

- O proprietário aprovou a importação CSV e XLSX, os indicadores em BRL e USD com separação por moeda, o registro da análise, as evidências financeiras e os cálculos de recebimentos parciais e estornos.
- O proprietário confirmou a transição de **Nova** para **Confirmada**, a presença da justificativa no histórico de auditoria e a persistência do **status** após recarregar a página.
- [ ] A persistência do **histórico de auditoria** após recarregar a página não foi confirmada explicitamente pelo proprietário. As pendências manuais anteriores do Dia 4 para XLSX, revisão humana e histórico de auditoria permanecem registradas abaixo.
- Na preparação para publicar, a revisão `13a54d4` passou pela verificação de integridade do Git e pelos 96 testes, com 79 no backend e 17 no frontend. A revisão de segurança cobriu origem e Host, validação de entradas, isolamento da empresa de demonstração e atomicidade da auditoria. A varredura do histórico versionado não encontrou credenciais ou chaves de API nos padrões examinados. A migração `0004_receivables` foi confirmada no head, sem divergências e com integridade e chaves estrangeiras verificadas no SQLite. A suíte cobriu o ciclo de migração em SQLite e a geração de SQL para PostgreSQL.
- O proprietário autorizou publicar este checkpoint no repositório privado oficial, em `main` e na tag `nexora-dia-5`. O Dia 6 aguarda autorização.

## 07/12/2026 · Dia 5 · Recebimentos Vencidos

- O proprietário confirmou no GitHub a `main` em `87de435`, os commits `5326f87` e `f7da827`, a tag `nexora-dia-4` no mesmo ponto e o repositório privado. Os 49 testes anteriores passaram antes da implementação.
- A central analisa faturas a receber importadas por data de referência e moeda. Inclui oito faixas de atraso, saldos elegíveis, ranking e concentração, prioridades, confiabilidade, evidências e registros para revisão. As regras e o denominador do índice estão no [guia de Recebimentos Vencidos](RECEIVABLES.md).
- A migração `0004_receivables` acrescentou a situação das faturas, cancelamentos datados, a natureza dos recebimentos e o vínculo com o recebimento estornado. As tabelas `receivable_opportunities` e `receivable_decisions` guardam o fluxo humano, a evidência e a versão das regras. Reprocessar preserva identificador e histórico. O encerramento do fluxo não altera os indicadores financeiros sem movimento de origem.
- O SQLite local foi migrado com cópia prévia. Foram preservados 3 lotes, 103 faturas, 50 recebimentos, 1 validação de qualidade e o histórico existente. `alembic check` e `PRAGMA foreign_key_check` passaram. A verificação também cobriu ida e volta em SQLite vazio e geração de DDL para PostgreSQL.
- A suíte completa passou com 79 testes de backend e 17 de frontend. Build Webpack, TypeScript e integração com servidores reais passaram em Python normal e otimizado. O aviso preexistente do Node sobre o tipo de módulo aparece também no novo teste JavaScript.
- No Chrome, CSV e XLSX foram selecionados, validados e confirmados pela interface em SQLite sintético separado. Cada lote teve 19 linhas aceitas e 3 rejeitadas. Os dois lotes produziram 10 oportunidades e 10 registros para revisão. Com data de referência em 07/12/2026, os saldos vencidos foram R$ 16.900,00 e USD 5.000,00. Foram conferidos o estorno, os filtros, a auditoria após reprocessamento e a permanência do saldo após encerrar uma oportunidade. O painel foi inspecionado em 1440 px e 390 px, com Hot Reload conectado.
- Frontend com Hot Reload em [127.0.0.1:3001/#recebimentos-vencidos](http://127.0.0.1:3001/#recebimentos-vencidos) e API em [127.0.0.1:8000/health](http://127.0.0.1:8000/health). As validações de origem do Dia 4 foram preservadas.
- As pendências do proprietário para XLSX, revisão humana e trilha de auditoria do Dia 4 continuam abertas. O commit do Dia 5 é local e o push depende de autorização.

### Inventário do Dia 5

**17 arquivos criados**

- Banco e backend `backend/alembic/versions/0004_receivables.py`, `backend/app/api/receivables.py`, `backend/app/receivables.py`, `backend/app/receivables_rules.py`.
- Interface `frontend/src/app/api/receivables/[[...parts]]/route.ts`, `frontend/src/components/dashboard-navigation.tsx`, `frontend/src/components/receivables-detail.tsx`, `frontend/src/components/receivables-workspace.module.css`, `frontend/src/components/receivables-workspace.tsx` e `frontend/src/services/receivables.ts`.
- Testes `backend/tests/test_receivables_api.py`, `backend/tests/test_receivables_import.py`, `backend/tests/test_receivables_rules.py` e `frontend/tests/receivables.test.mjs`.
- Amostras e guia `data/synthetic/receivables-day5.csv`, `data/synthetic/receivables-day5.xlsx` e `docs/RECEIVABLES.md`.

**18 arquivos modificados**

- Backend `backend/app/api/records.py`, `backend/app/db/models.py`, `backend/app/db/session.py`, `backend/app/import_contracts.py`, `backend/app/import_files.py`, `backend/app/main.py` e `backend/app/quality_rules.py`.
- Frontend `frontend/src/app/page.tsx`, `frontend/src/components/dashboard-content.tsx`, `frontend/src/components/dashboard.module.css`, `frontend/src/components/financial-records.tsx`, `frontend/src/components/import-workspace.tsx` e `frontend/src/services/demo.ts`.
- Teste integrado `scripts/smoke_test.py`.
- Documentação `CHANGELOG.md`, `README.md`, `docs/IMPORT_CONTRACTS.md` e `docs/PROJECT_STATUS.md`.

## 07/12/2026 · Correção da origem de envio do Dia 4

Os logs do Next.js registravam HTTP 403 sem POST correspondente no FastAPI. No Chrome, o cabeçalho Origin e o Host indicavam `127.0.0.1:3001`, enquanto a URL interna do Next.js usava `localhost:3001`. A comparação anterior usava essa URL interna.

Os dois proxies de mutação validam a origem contra o Host público, limitado a `127.0.0.1` e `localhost` na porta configurada, 3001 por padrão. Cada origem deve corresponder ao host que recebeu a requisição. Referer local é aceito apenas na ausência de Origin, e Fetch Metadata não pode indicar outra origem. A API continua atrás do proxy e mantém sua proteção de origem.

Os 38 testes anteriores e os 11 testes de regressão passaram. No Chrome, as prévias do CSV e do XLSX passaram na porta 3001. Em SQLite sintético isolado, o Chrome confirmou ambos os lotes. O CSV teve 3 aceitos e 5 rejeitados. O XLSX seguinte teve 2 aceitos e 6 rejeitados, incluindo a referência compartilhada. Uma origem externa, uma origem opaca e um alias diferente do Host retornaram 403. A validação manual do fundador está registrada abaixo.

### Validação manual informada pelo fundador

- [x] Importação CSV aprovada.
- [x] Correção do erro de origem aprovada.
- [x] Central de Qualidade aprovada.
- [ ] Importação XLSX pendente de teste manual.
- [ ] Fluxo de revisão humana pendente de teste manual.
- [ ] Histórico de auditoria pendente de teste manual.

Os 38 testes do backend e os 11 testes do frontend passaram na revalidação anterior ao push. A migração `0003_quality` está no head, sem divergências com os modelos. A revisão de segurança inspecionou os controles locais e o conteúdo versionado, incluindo as amostras sintéticas. O Dia 5 aguarda autorização.

## 07/12/2026 · Dia 4 · Qualidade de Dados

- [x] Dia 3 sincronizado no commit `72a335a` e tag `nexora-dia-3` antes de alterar a árvore. Os 28 testes iniciais passaram.
- [x] Normalização de datas, valores, moedas, textos, referências e categorias. Ocorrências classificadas em quatro níveis, preservação do arquivo original e vínculos por empresa.
- [x] Central de qualidade com indicadores, índice por lote, gráficos filtráveis, pesquisa, comparação e revisão humana auditada.
- [x] Migração `0003_quality` aplicada ao SQLite local e verificada pelo Alembic.
- [x] 38 testes aprovados. Build Webpack, TypeScript, integração normal e otimizada e verificação da rota local passaram. Chrome verificou a central preenchida e a abertura da revisão em desktop, além da largura de 390 px sem transbordamento da página.

O CSV manual do Dia 3 permanece aprovado com persistência e bloqueio de duplicidade. O XLSX manual do Dia 3 continua pendente. O Dia 4 tem amostras sintéticas novas, testadas automaticamente. O frontend continua na porta 3001 e o backend na 8000. A revisão altera o estado da proposta e registra uma trilha de auditoria. Lançamentos financeiros só são gravados na importação confirmada. Push e Dia 5 aguardam autorização.

Consulte as regras, limites e os passos de validação em [Qualidade de Dados](DATA_QUALITY.md).

## 07/12/2026 · Dia 3 · Importação CSV/XLSX

- [x] Upload local com arrastar e soltar, mapeamento, prévia, indicador por etapa e histórico com relatório por linha.
- [x] Persistência transacional dos registros aceitos com centavos inteiros, identificação da aba e da linha, SHA-256 único por empresa e referências financeiras verificadas.
- [x] Amostras sintéticas CSV e XLSX. Cada uma tem duas linhas aceitas e uma rejeitada em uma base sem esses registros.
- [x] 28 testes com avisos tratados como erros, incluindo os 24 anteriores. Alembic sem divergências, build Webpack, TypeScript e smoke integrado aprovados. Os dois arquivos também retornaram a prévia esperada por meio do frontend na porta 3001, sem gravação na demonstração.

O backend está ativo na porta 8000 e a prévia em desenvolvimento continua na porta 3001. A interface opera sobre a empresa fictícia e o histórico lista até 100 lotes. O progresso indica a etapa em andamento. A autorização para publicar o commit e iniciar o Dia 4 segue pendente.

### Validação manual informada pelo fundador

- [x] Importação do CSV fictício aprovada.
- [x] Bloqueio de importação duplicada aprovado.
- [ ] Teste manual do XLSX pendente. A suíte automatizada de XLSX foi aprovada.

## 07/12/2026 · Preparação do repositório GitHub

O `origin` local aponta para o repositório oficial `Bauru-max/Nexora-AI`. A branch `main` contém o checkpoint do Dia 1 e a entrega do Dia 2. A árvore preparada tem 50 arquivos da raiz operacional, sob `Protótipo-1/Arquivo/Protótipo 1/` na raiz Git.

O `.gitignore` da aplicação exclui as configurações locais, bancos, credenciais em arquivos e dependências. O ZIP e as cópias externas à raiz operacional foram excluídos localmente. A auditoria do histórico e da árvore preparada não identificou credenciais ou artefatos locais. `.env.example` contém apenas valores ilustrativos.

O teste de leitura por HTTPS ficou pendente de autenticação do Git local. O primeiro push aguarda autorização do fundador.

## 07/12/2026 · Dia 2 · Fundação de dados e persistência

A raiz oficial é `Arquivo/Protótipo 1`. O checkpoint local `nexora-dia-1` aponta para `ff58ed9` e contém apenas os 32 arquivos revisados do Dia 1. As cópias arquivadas foram preservadas.

**Conclusão técnica estimada em 100% do escopo do Dia 2.** As seis missões foram verificadas no ambiente local. O Dia 3 aguarda autorização.

### Checklist de desenvolvimento

- [x] Confirmar a raiz oficial, revisar o `AGENTS.md` e registrar o checkpoint local do Dia 1.
- [x] Recriar o ambiente virtual na raiz operacional e abrir a prévia Webpack em `http://127.0.0.1:3001/`. O build do Dia 1 continua em `http://127.0.0.1:3000/`.
- [x] Configurar SQLAlchemy, SQLite e Alembic com preparação para PostgreSQL e validar o DDL offline.
- [x] Implementar as entidades, a separação por empresa, a proveniência e a precisão monetária.
- [x] Preparar e testar o contrato de importação CSV/XLSX.
- [x] Carregar os registros fictícios da Nexora Demo Company e validar as consultas internas no backend local.
- [x] Evoluir a página para o dashboard e preservar a indicação de status.
- [x] Executar os testes, verificar o dashboard no navegador e registrar o resultado.

### Diretrizes técnicas revisadas

- Interface em português brasileiro, código em inglês, dependências fixadas e decisões registradas.
- Dados exclusivamente sintéticos e execução local. Instalações globais, publicação e envio de dados do projeto a serviços externos exigem autorização.
- Valores monetários em centavos inteiros ou `Decimal`, com origem preservada e regras explícitas de arredondamento. Evitar dupla contagem e separar valores identificados, potencialmente recuperáveis, confirmados, recuperados e economizados. Evidência registrada é necessária para confirmar recuperação.
- Tratar futuras entradas de importação como dados não confiáveis e manter o cálculo independente de modelos de linguagem.
- Testar, registrar os resultados observados e consultar o roadmap antes de iniciar outra etapa. O `AGENTS.md`, o roadmap e a autorização desta etapa oferecem o escopo necessário. O prompt mestre literal segue indisponível.

### Serviços e demonstração

- Dashboard do Dia 2 em modo de desenvolvimento Webpack com Hot Reload. [http://127.0.0.1:3001/](http://127.0.0.1:3001/)
- FastAPI com o SQLite migrado e preenchido com a Nexora Demo Company. [Saúde](http://127.0.0.1:8000/health) · [Consulta da empresa fictícia](http://127.0.0.1:8000/api/v1/internal/companies/demo)
- Build anterior do frontend, servido separadamente para preservar o acesso durante as alterações. [http://127.0.0.1:3000/](http://127.0.0.1:3000/)
- O dashboard exibe 30 clientes, 20 fornecedores, 100 faturas, 50 pagamentos, 50 recebimentos e um lote de origem. Os dados foram gerados com cenários reproduzíveis de vencimento, pagamentos parciais, possíveis duplicidades e divergências. Os registros aparecem como dados fictícios. Descobertas e evidências ficaram vazias na carga.

### Resultados e correções

- O ambiente Python foi recriado na `.venv` da raiz oficial. Os comandos do README usam o caminho novo. `pip check` passou e as 26 dependências aplicáveis ao Mac coincidem com as versões fixadas.
- `pytest -W error` aprovou 24 testes, incluindo os dois contratos do Dia 1. A cobertura exercitou persistência após reabertura, carga repetível, proveniência, integridade das relações, consultas por empresa e validação dos contratos de importação. Um valor de `9007199254740993` centavos foi preservado do SQLite ao JSON.
- O Alembic confirmou `0001_discovery_foundation` como revisão ativa, sem divergência entre esquema e modelos. Upgrade, downgrade e novo upgrade passaram em SQLite temporário. O DDL para PostgreSQL foi gerado offline.
- A instalação npm offline, o build Webpack e a checagem TypeScript passaram em uma cópia temporária. O smoke test passou em Python normal e com `-O`, incluindo base fictícia, API desligada e resposta incompleta do status.
- No Chrome, o dashboard abriu em 1440 px e 390 px. Foram verificados os oito itens de navegação, os registros, os filtros, a paginação, a origem e o status. O WebSocket de Hot Reload respondeu com HTTP 101. O build de produção e a prévia usam portas separadas.

### Inventário da entrega

**18 arquivos criados**

- Migrações `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako` e `backend/alembic/versions/0001_discovery_foundation.py`.
- Aplicação `backend/app/api/records.py`, `backend/app/db/__init__.py`, `backend/app/db/models.py`, `backend/app/db/session.py`, `backend/app/import_contracts.py` e `backend/app/seed.py`.
- Testes e documentação `backend/tests/test_import_contracts.py`, `backend/tests/test_persistence.py` e `docs/IMPORT_CONTRACTS.md`.
- Dashboard `frontend/src/components/dashboard-content.tsx`, `frontend/src/components/dashboard.module.css`, `frontend/src/components/financial-records.tsx`, `frontend/src/services/api.ts` e `frontend/src/services/demo.ts`.

**18 arquivos modificados**

- Configuração e guias `.env.example`, `.gitignore`, `AGENTS.md`, `CHANGELOG.md`, `README.md`, `ROADMAP.md` e `SECURITY.md`.
- Backend `backend/app/main.py`, `backend/requirements.in` e `backend/requirements.txt`.
- Documentação `docs/ARCHITECTURE.md`, `docs/DATA_DICTIONARY.md` e `docs/PROJECT_STATUS.md`.
- Interface e teste integrado `frontend/src/app/globals.css`, `frontend/src/app/page.tsx`, `frontend/src/components/system-status.tsx`, `frontend/src/services/status.ts` e `scripts/smoke_test.py`.

### Limites e próxima etapa

O contrato CSV/XLSX está documentado e tem uma validação de linha normalizada. O upload, os leitores de arquivos e a ingestão de lotes permanecem pendentes. PostgreSQL foi validado apenas por geração de SQL. O acesso por usuários reais exige autenticação, autorização e validação de isolamento, além de uma avaliação para uso real multiempresa. Os detectores e relatórios permanecem fora desta etapa.

A próxima etapa recomendada é o aceite do dashboard pelo fundador. Com autorização para o Dia 3, o primeiro fluxo proposto é validar e importar um lote fictício pelo contrato v1, preservando a proveniência linha a linha. O trabalho do Dia 2 foi mantido localmente, com dados fictícios e sem contratação de serviços.

## 07/12/2026 · Revalidação do Dia 1

**O Dia 1 está tecnicamente 100% concluído**, conforme a estimativa baseada no roadmap. A revalidação local confirmou o FastAPI, o Next.js e os contratos de saúde e status. O teste pessoal e o aceite do fundador estão pendentes. O Dia 2 aguarda autorização.

### Acesso para teste pessoal

- Abra a [Nexora AI no navegador](http://127.0.0.1:3000/) neste Mac. O cartão **Status do sistema** deve apresentar **Operacional**.
- O FastAPI responde em loopback nas rotas de [saúde](http://127.0.0.1:8000/health), [status](http://127.0.0.1:8000/api/v1/status) e [esquema OpenAPI](http://127.0.0.1:8000/openapi.json). A página [Swagger UI](http://127.0.0.1:8000/docs) respondeu por HTTP. Seu modo interativo carrega os recursos padrão do FastAPI de uma CDN.
- O backend e o frontend foram reiniciados a partir de `Arquivo/Protótipo 1` e ficaram em execução. O frontend usa o build de produção verificado.

### Escopo e funcionalidades

- A revisão cobriu os 83 arquivos próprios das três árvores extraídas e conferiu por SHA-256 os 81 arquivos próprios do ZIP. As duas árvores arquivadas coincidem com o snapshot. `Arquivo/Protótipo 1` é a raiz operacional e concentra as alterações posteriores. A raiz `Arquivo/` tem apenas parte do frontend. As configurações `.env.example` e `.gitignore` da raiz Git coincidem com as da aplicação operacional.
- O Git permanece sem commits e o texto literal do prompt mestre está indisponível. O inventário usou o ZIP, as árvores extraídas e o roadmap como referências. Pacotes de terceiros e arquivos gerados foram verificados pelas ferramentas de dependências, compilação e execução.
- A página do Nexora Discovery V0.1 consulta a API no servidor Next.js a cada carregamento e mostra os estados **Verificando conexão…**, **Operacional** e **Backend indisponível**. O backend publica os contratos HTTP de saúde e status e o esquema OpenAPI.
- Permanecem pendentes as importações CSV/XLSX, os cenários sintéticos de importação, a proveniência, a modelagem monetária, a persistência, os cinco detectores, a priorização, as recomendações, o histórico, os relatórios, a auditoria, a autenticação e o isolamento por empresa.

### Problemas encontrados e correções

- O painel aceitava como operacional uma resposta que continha apenas `status` e `environment`. A validação passou a exigir os cinco campos do contrato, incluindo produto, módulo e versão textual não vazia. O novo cenário sintético do teste integrado falhou no build anterior e passou no build corrigido.
- A instalação reaproveitada do frontend tinha dois pacotes excedentes. A instalação limpa de 49 pacotes pelo cache offline eliminou as divergências. Todas as dependências obrigatórias estão instaladas.
- Os atalhos executáveis do ambiente virtual reaproveitado ainda apontam para o caminho anterior à reorganização. Os comandos documentados com `python -m` foram verificados e usados na inicialização.

### Resultados da revalidação

- `pip check` passou e as 22 versões instaladas coincidem com `backend/requirements.txt`. `npm ci --offline` e `npm ls --all` passaram na árvore operacional.
- `pytest -W error` aprovou os 2 testes de contrato em cada uma das três árvores, com 6 execuções aprovadas ao todo.
- O build Webpack e `npm run typecheck` passaram na árvore operacional e na cópia arquivada preparada em pasta temporária.
- O teste integrado operacional passou em Python normal e com `-O`. Verificou a API saudável, o painel operacional com resposta completa e a indicação de indisponibilidade com a API desligada ou com resposta incompleta. O teste integrado original da cópia arquivada também passou no escopo que ele cobre.
- O Google Chrome headless renderizou a página em português com o título, o CSS local e o painel **Operacional**. `/health`, `/api/v1/status`, `/docs` e `/openapi.json` responderam HTTP 200.

O teste usou metadados do protótipo e respostas fictícias, com dependências disponíveis localmente e sem contratação de serviços. A próxima etapa é abrir a plataforma no navegador deste Mac e validar o painel. Após o aceite e a autorização do fundador, o roadmap prevê os contratos de importação CSV/XLSX, a proveniência e a modelagem monetária em centavos com cenários sintéticos.

## 07/12/2026 · Registro anterior da auditoria do Dia 1

**Conclusão técnica estimada em 100% do Dia 1**, conforme o escopo do roadmap. Backend, frontend e contratos de saúde e status foram verificados. O teste pessoal e o aceite do fundador estão pendentes. O Dia 2 aguarda autorização.

### Acesso para teste

| Serviço | Endereço |
| --- | --- |
| Nexora AI | [http://127.0.0.1:3000/](http://127.0.0.1:3000/) |
| Saúde do backend | [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) |
| Status da API | [http://127.0.0.1:8000/api/v1/status](http://127.0.0.1:8000/api/v1/status) |
| OpenAPI | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |

Os serviços foram deixados em execução no Mac, em loopback. O frontend usa o build de produção validado. Ao abrir a página, o cartão **Status do sistema** deve exibir **Operacional**.

### Escopo e funcionalidades

- A raiz operacional é `Arquivo/Protótipo 1`, escolhida por conter a aplicação completa e constar como a última pasta de execução. A auditoria revisou código, testes, configurações e documentação das três árvores em `Arquivo/` e comparou por SHA-256 as 81 entradas próprias do projeto no ZIP com as cópias descompactadas. Todas coincidiam antes das correções. Os pacotes de terceiros e os artefatos gerados foram avaliados pelas verificações de dependências, compilação e execução.
- O Git na pasta pai continua sem commits. O prompt mestre literal está indisponível no workspace. A documentação registra o marcador vazio `Protótipo_1` como ponto inicial e o roadmap fornece os critérios do Dia 1.
- FastAPI oferece saúde, status versionado e esquema OpenAPI. A página do Nexora Discovery V0.1 consulta a API no servidor Next.js a cada carregamento e apresenta os estados **Verificando conexão…**, **Operacional** e **Backend indisponível**.
- Discovery ainda aguarda importações CSV/XLSX, proveniência, modelagem monetária, persistência, cinco detectores, priorização, recomendações, histórico, relatórios, auditoria, autenticação e isolamento por empresa.

### Problemas encontrados e correções

- A reorganização das pastas deixou o README com caminhos desatualizados e removeu da raiz operacional o exemplo de configuração. O README agora localiza os runtimes na raiz Git, chama o Uvicorn pelo Python do ambiente virtual e orienta a instalação limpa. Foram restaurados `.env.example` e `.gitignore` a partir das cópias existentes. Os executáveis auxiliares do ambiente virtual reaproveitado ainda contêm o caminho antigo. A inicialização verificada usa `python -m`.
- O teste integrado podia omitir verificações em Python otimizado e aceitar uma resposta parcial do status. O script agora valida o contrato completo e os estados do painel em ambos os modos, fixa o host do teste em loopback e encerra seus subprocessos inclusive se a parada normal exceder o prazo.
- Todas as dependências obrigatórias de Python e JavaScript estão instaladas. A instalação de frontend reaproveitada contém dois pacotes excedentes. Uma instalação limpa em pasta temporária confirmou que o lockfile resolve as dependências com o cache local.

### Resultados verificados em 07/12/2026

| Verificação | Resultado |
| --- | --- |
| Python 3.12.10, Node.js 24.23.0 e npm 11.21.3 | Runtimes locais verificados |
| `pip check` e comparação com `requirements.txt` | Sem conflitos. As 22 versões instaladas coincidem com as versões fixadas |
| `npm ls --all` e `npm ci --offline` | Sem dependências obrigatórias ausentes. Instalação limpa de 49 pacotes em pasta temporária |
| `pytest -W error` | 2 de 2 testes na raiz operacional. Os mesmos dois testes passaram em cada uma das outras duas cópias |
| `npm run build` e `npm run typecheck` | Build Webpack e checagem TypeScript aprovados |
| `scripts/smoke_test.py`, execução normal e com `python -O` | Saúde e status HTTP válidos. O frontend exibiu “Operacional” com a API ativa e “Backend indisponível” após a parada da API |
| Google Chrome headless | A página abriu e renderizou o título, os estilos e o painel com “Operacional” |
| Servidores nas portas 3000 e 8000 | Frontend e API responderam em loopback. As rotas `/docs` e `/openapi.json` retornaram HTTP 200 |

A verificação usou apenas metadados do protótipo, cenários locais e dependências já disponíveis. Nenhum dado real foi usado e nenhum serviço pago foi contratado.

A próxima etapa é o teste pessoal do fundador no endereço acima. Após autorização, o trabalho previsto é definir os contratos de importação CSV/XLSX, os registros de proveniência e o tratamento monetário em centavos, com casos sintéticos.

## 06/12/2026 · Registro anterior

Dia 1 concluído. O workspace começou com o arquivo vazio Protótipo_1, preservado durante a implementação. Git local inicializado na branch main. O projeto roda em macOS 26.6.2 arm64 com Python 3.12.10, pip 25.0.1, Node.js 24.23.0 e npm 11.21.3. Git 2.50.1.

### Verificações

| Comando | Resultado |
| --- | --- |
| git init -b main | Repositório local criado |
| python3.12 -m venv .venv | Ambiente virtual criado |
| .venv/bin/python -m pip install --no-cache-dir -r backend/requirements.in | Dependências instaladas e versões transitivas registradas em backend/requirements.txt |
| .venv/bin/python -m pip check | Nenhum conflito de dependências |
| npm --prefix frontend install --no-fund --no-audit | 51 pacotes instalados e package-lock.json gerado |
| cd backend && ../.venv/bin/python -m pytest -W error | 2 testes aprovados sem avisos |
| npm run build e npm run typecheck, em frontend | Compilação Webpack e verificação de tipos aprovadas |
| .venv/bin/python scripts/smoke_test.py | HTTP 200 nas rotas da API. Página integrada exibiu “Operacional” e, após desligar a API, “Backend indisponível” |

A sandbox padrão bloqueou as consultas aos registries e a criação de .git. Essas operações foram executadas com as permissões de ferramenta necessárias. O build com Turbopack encontrou um bloqueio ao abrir uma porta interna. O projeto usa Webpack para desenvolvimento e build.

### Limites atuais

A verificação visual em navegador ficou pendente. A integração foi validada por HTTP com servidores reais. O status mede a disponibilidade da API local. Discovery ainda carece de importações, persistência, detectores, autenticação e isolamento multiempresa. Nenhum dado de cliente foi usado.

A próxima etapa proposta é definir os contratos financeiros e de importação e os cenários sintéticos. Iniciar somente após autorização do fundador.

### Teste local · 06/12/2026

As dependências instaladas foram conferidas. Pytest aprovou os dois contratos HTTP com avisos tratados como erros. O build Webpack, a checagem TypeScript e o teste integrado com API disponível e indisponível foram aprovados.

A pasta do projeto mudou de lugar com servidores ativos. O FastAPI respondeu HTTP 500 a partir do caminho antigo e o Next.js em modo de desenvolvimento encerrou após perder acesso aos arquivos. Os serviços foram reiniciados a partir de Protótipo 1, com o frontend usando o build já validado. GET /health e GET /api/v1/status responderam HTTP 200 na porta 8000. A página na porta 3000 exibiu “Operacional”. Ambos foram deixados em execução no loopback para teste manual, sem uso de dados reais.
