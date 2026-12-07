# Dicionário de dados

| Campo | Tipo | Significado |
| --- | --- | --- |
| /health · status | string | ok quando o processo responde |
| /api/v1/status · status | string | operational quando o endpoint de status responde |
| product | string | Nexora AI |
| module | string | Nexora Discovery |
| version | string | Versão pública do módulo |
| environment | string | development no ambiente inicial |

## Persistência do Discovery

- `id` é um UUID por registro. `company_id` identifica a empresa dos registros subordinados. `created_at` e `updated_at` são timestamps UTC. Atualizações pelo ORM avançam `updated_at`.
- `source_type` classifica a origem como `synthetic`, `manual` ou `import`. `source_reference` preserva a referência da origem. Registros vinculados a um lote guardam o par `import_id` e `source_row`, com número de linha inteiro positivo.
- `companies` guarda o nome da empresa. `customers` e `suppliers` guardam os nomes e as respectivas origens dentro da empresa.
- `invoices` guarda número, emissão, vencimento, direção, moeda, valor e cliente ou fornecedor. `payments` e `receipts` guardam o vínculo à fatura, a data e o valor do movimento. O esquema permite valores parciais e valores divergentes para reproduzir cenários de teste.
- `imports` registra arquivo ou referência lógica, formato `csv` ou `xlsx` e estado `registered`, `completed` ou `failed`. `findings` guarda título, descrição e estado. `evidence` guarda evidência vinculada à descoberta da mesma empresa. A carga de demonstração deixa as duas últimas tabelas vazias.
- `amount_cents` é um inteiro não negativo de 64 bits no banco. A API o serializa como texto decimal e o frontend usa `BigInt`. A moeda inicial da demonstração é BRL. O contrato CSV/XLSX recebe centavos inteiros e rejeita frações em vez de arredondar.

## Carga fictícia V1

A Nexora Demo Company tem 30 clientes, 20 fornecedores, 100 faturas, 50 pagamentos, 50 recebimentos e um lote registrado de referência. As chaves e datas da carga são fixas. O lote `nexora-demo-v1.csv` identifica o manifesto lógico do gerador. A carga é criada pelo comando de seed local, sem depender de um arquivo importado.

Os casos fictícios usam os prefixos `DEMO-P` e `DEMO-R`. O sufixo `001` tem dois lançamentos semelhantes com identificadores e origens distintos. `002` tem movimento parcial, `003` tem excesso de 157 centavos e `004` tem valor 201 centavos abaixo da fatura. As faturas `005` e `006` compartilham dados econômicos e têm referências distintas. As faturas `017`, `029`, `038` e `047` estão vencidas na data de referência de 07/12/2026 e sem movimento correspondente.

Esses registros são entradas de teste. Valores identificados, potencialmente recuperáveis, confirmados, recuperados e economizados exigirão classificações próprias e rastreáveis em etapas posteriores.
