# Decisões técnicas

## Dia 1 · 06/12/2026

- Python 3.12 em ambiente virtual e Node.js 24 LTS instalado de forma portátil no workspace. O shell global permanece fora da configuração do projeto.
- Consulta de status no servidor Next.js. O navegador acessa apenas o frontend, dispensando uma política CORS nesta etapa.
- Dependências de banco, planilhas, gráficos e IA entram quando houver funcionalidades que as usem. Os contratos HTTP iniciais são independentes delas.
- O status operacional confirma uma resposta válida da API. A saúde de futuras integrações terá critérios próprios.
- O Next.js usa Webpack no desenvolvimento e no build. A compilação inicial com Turbopack tentou abrir uma porta interna que o ambiente gerenciado bloqueou.
