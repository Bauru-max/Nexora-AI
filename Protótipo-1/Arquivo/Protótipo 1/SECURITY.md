# Segurança e privacidade

O ambiente de demonstração roda em loopback. Além do status da API, as rotas internas de leitura expõem os registros fictícios das empresas cadastradas. O servidor Next.js consulta a API localmente. A configuração e o SQLite ficam fora do Git. Use somente dados sintéticos nesta fase.

Antes de aceitar dados reais, implemente autenticação, autorização e isolamento por empresa. Limite tamanho e estrutura dos uploads, rejeite macros e trate fórmulas, arquivos e textos importados como dados não confiáveis. Redija mensagens de erro e logs sem credenciais ou registros sensíveis.

Antes de um piloto com dados pessoais, avalie finalidade, base legal, minimização, retenção, exclusão, atendimento a titulares e resposta a incidentes. Registre responsáveis e decisões. A avaliação de conformidade com a LGPD está pendente.
