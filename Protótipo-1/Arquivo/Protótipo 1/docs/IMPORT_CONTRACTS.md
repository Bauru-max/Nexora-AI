# Contrato de importação financeira

A importação local do Dia 3 cobre faturas a pagar e a receber, pagamentos e recebimentos para a Nexora Demo Company. O cadastro da contraparte deve existir antes da importação. O formulário sugere o mapeamento quando o cabeçalho usa os nomes canônicos. Para títulos personalizados, faça a associação no formulário.

## Formatos de entrada

- CSV em UTF-8, com BOM opcional, delimitado por vírgula ou ponto e vírgula. Use ponto e vírgula quando o arquivo contiver valores em reais com vírgula decimal.
- XLSX com uma única aba ou uma aba chamada `records`. O leitor preserva a aba e a linha original. Arquivos habilitados para macros e vínculos externos são rejeitados. Uma linha com fórmula ou erro na aba importada é rejeitada.
- Até 2 MiB, 1.000 linhas e 40 colunas, com até 500 caracteres por célula. O XLSX expandido é limitado a 16 MiB e 200 entradas.
- A primeira linha deve conter cabeçalhos únicos e preenchidos. Campos inaplicáveis ficam vazios.

## Colunas

- `record_type` é `payable_invoice`, `receivable_invoice`, `payment` ou `receipt`.
- `reference` identifica o registro no sistema de origem. As referências textuais aceitam 1 a 120 caracteres depois de remover espaços nas pontas.
- `amount_cents` é um inteiro positivo de até 64 bits com sinal, em dígitos ASCII no arquivo. O leitor deve converter o texto diretamente em inteiro. Separe previamente o símbolo da moeda e os separadores de casas decimais e de milhares. Valores fracionários são rejeitados, sem arredondamento na ingestão.
- Como alternativa a `amount_cents`, associe uma coluna a `amount_brl`. Use valores como `R$ 1.234,56`, com até duas casas. Valores em reais são convertidos exatamente para centavos com `Decimal`. Prefira texto em planilhas quando houver valores longos para preservar os dígitos originais.
- `currency` aceita `BRL`, `USD` ou `EUR`. Somente `BRL` pode usar `amount_brl`.
- `transaction_date` informa emissão, pagamento ou recebimento em `AAAA-MM-DD` ou `DD/MM/AAAA`. `due_date` é obrigatória para faturas e fica vazia em movimentos.
- `counterparty_reference` aponta para um fornecedor nas faturas a pagar ou cliente nas faturas a receber. `invoice_reference` aponta para uma fatura a pagar no pagamento ou a receber no recebimento. Em cada linha, preencha apenas a referência aplicável.
- A extensão do Dia 5 acrescenta `invoice_status`, `cancelled_on`, `movement_kind` e `reversal_of`. As colunas são opcionais nos arquivos anteriores. Consulte as regras e exemplos de [recebimentos vencidos](RECEIVABLES.md).

## Exemplo fictício

```csv
record_type,reference,amount_cents,currency,transaction_date,due_date,counterparty_reference,invoice_reference
payable_invoice,SYN-FAT-001,129900,BRL,2026-11-01,2026-11-30,SYN-FOR-001,
payment,SYN-PAG-001,49900,BRL,2026-11-20,,,SYN-FAT-001
```

## Proveniência e integridade

- Preserve a empresa, o lote, o formato, o identificador de origem, o número físico da linha e a referência do registro. A contraparte é localizada por `source_reference` e a fatura vinculada pelo número da fatura. Resolva as referências apenas dentro da empresa do lote.
- A prévia valida o lote sem gravação. Na confirmação o servidor repete a validação e grava os aceitos e o relatório na mesma transação. O SHA-256 do arquivo evita o reenvio mesmo após renomear. Referências já importadas também são rejeitadas por tipo de registro. Referências ausentes ou ambíguas exigem correção. Registros financeiros semelhantes com proveniência distinta podem ser legítimos e serão avaliados em etapa posterior.

## Testar a demonstração

Abra **Importações** na prévia em http://127.0.0.1:3001/#importacoes e use os arquivos em `data/synthetic`. Cada exemplo tem duas linhas aceitas e uma rejeitada em uma base de demonstração ainda sem esses registros.

- `importacao-demo.csv` usa cabeçalhos canônicos. A linha 4 tem valor com três casas decimais.
- `importacao-demo.xlsx` usa títulos personalizados. Associe Tipo, Documento, Valor, Moeda, Data, Vencimento, Contraparte e Fatura aos campos equivalentes. Associe Valor a **Valor em reais**. Atualize a prévia. A linha 4 referencia uma fatura inexistente.
- Clique em **Confirmar importação** e abra o lote no histórico. Recarregue a página para atualizar os demais painéis. Envie o mesmo arquivo novamente para verificar o bloqueio de duplicidade.
