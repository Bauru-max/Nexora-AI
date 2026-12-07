# Contrato de importação financeira v1

O Dia 2 define o formato e valida a linha normalizada em `backend/app/import_contracts.py`. O leitor de arquivos e a ingestão persistente ficam para uma etapa futura. A versão 1 cobre faturas a pagar, faturas a receber, pagamentos e recebimentos, com cadastro de contrapartes previamente disponível.

## Formatos de entrada

- **CSV** em UTF-8, com BOM opcional, delimitado por vírgula, com os nomes de coluna abaixo na primeira linha. Campos contendo vírgulas ou aspas devem ser delimitados por aspas duplas, com aspas internas duplicadas.
- **XLSX** com a planilha `records` e os mesmos cabeçalhos na primeira linha. Preencha datas, valores em centavos e referências como texto para preservar o conteúdo literal, incluindo zeros à esquerda. O futuro leitor deve rejeitar fórmulas, macros e recursos externos.
- O contexto confiável da importação fornece a versão e a empresa. Rejeite colunas ausentes, extras ou duplicadas. Campos inaplicáveis ficam vazios e são normalizados para `None`.

## Colunas

- `record_type` é `payable_invoice`, `receivable_invoice`, `payment` ou `receipt`.
- `reference` identifica o registro no sistema de origem. As referências textuais aceitam 1 a 120 caracteres depois de remover espaços nas pontas.
- `amount_cents` é um inteiro positivo de até 64 bits com sinal, em dígitos ASCII no arquivo. O leitor deve converter o texto diretamente em inteiro. Separe previamente o símbolo da moeda e os separadores de casas decimais e de milhares. Valores fracionários são rejeitados, sem arredondamento na ingestão.
- `currency` é `BRL` nesta versão.
- `transaction_date` informa emissão, pagamento ou recebimento em `AAAA-MM-DD`. `due_date` é obrigatória para faturas e fica vazia em movimentos.
- `counterparty_reference` aponta para um fornecedor nas faturas a pagar ou cliente nas faturas a receber. `invoice_reference` aponta para uma fatura a pagar no pagamento ou a receber no recebimento. Em cada linha, preencha apenas a referência aplicável.

## Exemplo fictício

```csv
record_type,reference,amount_cents,currency,transaction_date,due_date,counterparty_reference,invoice_reference
payable_invoice,SYN-FAT-001,129900,BRL,2026-11-01,2026-11-30,SYN-FOR-001,
payment,SYN-PAG-001,49900,BRL,2026-11-20,,,SYN-FAT-001
```

## Proveniência e integridade

- Preserve a empresa, o lote, o formato, o identificador de origem, o número físico da linha e a referência do registro. Resolva as referências apenas dentro da empresa do lote.
- Planeje validação de todo o lote antes da gravação, com erros que indiquem linha e campo. Referências ausentes ou ambíguas exigem correção. Registros financeiros semelhantes com proveniência distinta podem ser legítimos e serão avaliados em etapa posterior.
