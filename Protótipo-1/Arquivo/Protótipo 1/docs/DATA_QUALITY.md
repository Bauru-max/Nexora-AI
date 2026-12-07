# Qualidade de Dados

A central registra uma validação quando o usuário confirma a importação, inclusive se todas as linhas forem rejeitadas. A prévia continua sem gravação. Cada relatório mantém o arquivo original completo, os valores por linha, o resultado da normalização e os problemas. Lotes do Dia 3 anteriores à migração não têm o arquivo original preservado e não são reanalisados retroativamente.

## Critérios e revisão

- Datas ISO são aceitas. Datas com barras usam a convenção brasileira, com mês/dia quando o segundo componente só pode ser dia. Quando ambos os componentes podem ser mês, a central registra a ambiguidade. Datas futuras não são penalizadas por si sós.
- Valores em reais aceitam formatos brasileiros e internacionais inequívocos. Separadores isolados com três dígitos finais exigem revisão. A conversão usa Decimal e centavos inteiros. Valores não positivos têm tratamento contextual de possível ajuste ou estorno. O contrato do livro atual mantém esses lançamentos em revisão, sem gravá-los como movimentos regulares.
- Textos passam por composição NFC e redução de espaços. Documentos passam por verificação de sintaxe e vínculo com a origem. A categoria opcional é normalizada para operacional, serviços, produtos, tributos, financeiro ou outros. O lote permanece em BRL.
- Possíveis duplicidades indicam conflito de referência financeira na empresa. A validação diferencia isso de um reenvio idêntico, bloqueado pelo hash. O fluxo verifica direção, moeda e vínculo com a fatura. O detector financeiro de pagamentos semelhantes e a conciliação ficam para etapas futuras.
- O índice do lote começa em 100 por linha. Deduz-se somente a maior penalidade da linha, com 100 para crítico, 40 para alto, 20 para médio e 5 para baixo. O painel mostra a média inteira arredondada para baixo. Registro válido no painel é aquele sem apontamentos. A aprovação, rejeição ou postergação muda o estado da revisão e preserva o índice original.
- Cada decisão exige justificativa e gera um evento com transição de estado, revisão incremental, horário e autoria local de demonstração. A aprovação registra a decisão sobre a proposta. Lançamentos financeiros não são reescritos por esse botão.

## Persistência e segurança

A migração `0003_quality` cria `quality_runs` e `quality_decisions`. O relatório e a importação são gravados na mesma transação. A unicidade por empresa e hash evita duplicação de relatórios. A chave estrangeira composta protege os vínculos das decisões entre empresas. A revisão usa controle otimista e retorna conflito para uma versão desatualizada.

A API é restrita à empresa fictícia. O arquivo binário fica no SQLite local e não é transferido pelas consultas de qualidade. Os valores da planilha são exibidos como texto comum. A aplicação permanece em loopback, sem identidade individual de revisor, política automática de retenção ou autorização para dados reais.

## Teste manual

1. Abra [Importações](http://127.0.0.1:3001/#importacoes) e confirme `data/synthetic/qualidade-demo.csv`. Os dois exemplos usam cabeçalhos canônicos, inclusive a coluna opcional de categoria.
2. Abra [Qualidade de Dados](http://127.0.0.1:3001/#qualidade). Confira oito linhas analisadas, selecione barras de gravidade e categoria e use pesquisa e filtro de revisão.
3. Abra uma ocorrência e compare o valor original com o normalizado. Informe uma justificativa fictícia e registre aprovação, rejeição ou revisão posterior. Confira o evento no histórico.
4. Importe `data/synthetic/qualidade-demo.xlsx` depois do CSV. Use o seletor de histórico para comparar os dois relatórios. A referência `D4-REF-COMUM` deverá aparecer como possível duplicidade no segundo lote.
5. Reenvie o mesmo arquivo. O bloqueio de duplicidade deve manter a quantidade de validações inalterada.
