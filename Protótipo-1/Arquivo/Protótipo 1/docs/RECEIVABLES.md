# Recebimentos vencidos · Dia 5

A central **Recebimentos Vencidos** analisa faturas a receber e movimentos importados da empresa de demonstração. As faturas e os movimentos da carga inicial do painel geral ficam fora da análise. Os cadastros dos clientes da demonstração são usados para validar e identificar a contraparte. A análise usa as regras determinísticas `receivables-v1`.

## Arquivos e vínculos

O [contrato original de importação](IMPORT_CONTRACTS.md) descreve os cabeçalhos, o mapeamento e os limites de CSV e XLSX. O Dia 5 mantém os arquivos anteriores compatíveis e amplia o contrato com BRL, USD e EUR. Use `amount_cents` com a unidade monetária mínima da moeda. O campo `amount_brl` continua reservado a valores em reais. Trate valores longos no XLSX como texto para preservar todos os dígitos.

| Coluna adicional | Preenchimento |
| --- | --- |
| `invoice_status` | Para `receivable_invoice`, use `open` se a origem declara a fatura em aberto ou `cancelled` se documenta o cancelamento. Em branco, a situação é desconhecida. |
| `cancelled_on` | Obrigatória para `cancelled`. Deve ser igual ou posterior à emissão. |
| `movement_kind` | Usada em linhas `receipt`. Aceita `receipt`, `reversal`, `credit_adjustment` e `debit_adjustment`. A ausência indica um recebimento comum. |
| `reversal_of` | Obrigatória em um `reversal`. Informe a referência do recebimento original, da mesma empresa, fatura e moeda, com data igual ou anterior à do estorno. A soma dos estornos vinculados fica limitada ao recebimento original. |

Os movimentos usam valores positivos. A natureza do movimento determina o sinal do cálculo. A ordem física das linhas pode colocar um estorno antes do recebimento ao qual ele se refere. A importação resolve os vínculos durante o processamento e preserva o arquivo, a aba, o número da linha e a referência originais.

## Cálculo e evidências

1. Selecione uma data de referência. O padrão é o dia corrente no fuso de São Paulo. A análise considera as importações atualmente disponíveis e usa as datas efetivas de emissão, movimento e cancelamento para o corte. Um movimento importado depois, com data anterior ao corte, pode alterar o resultado de uma consulta histórica.
2. Calcule o principal ajustado somando os débitos e subtraindo os créditos do valor da fatura. Calcule o caixa líquido com os recebimentos vinculados menos estornos válidos. O saldo é o principal ajustado menos o caixa líquido. Use centavos inteiros da origem à API. A interface apresenta duas casas decimais e os indicadores são independentes por moeda.
3. Encaminhe a fatura para revisão se faltar evidência de saldo, o principal ficar negativo, o recebimento líquido exceder o principal ou houver divergência de datas, valores, moedas, vínculos ou proveniência. Um saldo positivo com situação desconhecida exige evidência de recebimento vinculado, mesmo quando integralmente estornado. Uma declaração de fatura em aberto permite apontar um saldo sem recebimento vinculado como **Nova**, sujeito a verificação. Um crédito documentado que zera o principal também permite avaliar a fatura.
4. Aplique o cancelamento a partir de sua data. A fatura cancelada sai dos indicadores. Movimentos posteriores ao cancelamento, caixa líquido remanescente ou outras divergências geram revisão.
5. Use as ocorrências de qualidade da importação para qualificar a evidência. Uma ocorrência aceita de nível alto ou crítico associada à fatura bloqueia a oportunidade. Uma ocorrência média reduz a confiabilidade em um nível. Uma linha rejeitada aparece em revisão. Quando afeta o saldo ou o vínculo de uma fatura identificada, também bloqueia a oportunidade dessa fatura. Uma cópia idêntica rejeitada permanece no relatório de qualidade e não bloqueia a linha original.

O detalhe mostra as referências consultadas, o arquivo, a linha, as datas e os valores de fatura, recebimentos, ajustes, estornos e cancelamento, quando aplicáveis. O registro da oportunidade inclui a versão das regras, a quantidade de faturas vencidas do cliente e os valores usados para calcular a concentração na moeda. A recomendação orienta a verificar a situação do pagamento, conferir evidências de recebimentos parciais e ajustes e, quando aplicável, priorizar saldos antigos ou avaliar uma negociação após confirmação humana.

### Faixas de atraso

Calcule os dias corridos pela diferença entre a data de referência e o vencimento. As faixas incluem os extremos indicados.

| Faixa | Dias |
| --- | --- |
| A vencer | Menor que zero |
| Vence hoje | Zero |
| 1 a 7 dias | 1–7 |
| 8 a 15 dias | 8–15 |
| 16 a 30 dias | 16–30 |
| 31 a 60 dias | 31–60 |
| 61 a 90 dias | 61–90 |
| Mais de 90 dias | 91 ou mais |

### Prioridade financeira e confiabilidade

Some os seguintes pontos apenas para faturas vencidas com saldo positivo e evidência suficiente.

- **Atraso** aumenta a pontuação em 1 para 16–30 dias, 2 para 31–60 dias, 3 para 61–90 dias e 4 a partir de 91 dias.
- **Saldo na própria moeda** soma 1 ponto a partir de 500,00, 2 a partir de 2.500,00 e 3 a partir de 10.000,00. As faixas são nominais em cada moeda.
- **Cliente** soma 1 ponto quando há duas ou mais faturas vencidas. Se o cliente também concentrar pelo menos 25% do saldo pendente elegível daquela moeda, some 2 pontos nessa dimensão.
- **Recebimento parcial** soma 1 ponto quando há caixa líquido positivo e ainda existe saldo.

A prioridade é **Crítica** a partir de 8, **Alta** de 5 a 7, **Média** de 3 a 4 e **Baixa** até 2 pontos.

A confiabilidade parte de **Alta** para origem explicitamente em aberto com recebimento vinculado verificável e de **Média** para a declaração de saldo em aberto sem recebimento vinculado, ou para a evidência de recebimento quando a situação da origem é desconhecida. Uma ocorrência de qualidade média reduz a avaliação em um nível, até **Baixa**. Bloqueios vão para revisão. O sistema apresenta esses critérios como evidência e prioridade de trabalho, sem estimar probabilidade de recuperação.

### Indicadores

- **Valor analisado** soma o valor original positivo das faturas ativas incluídas na análise, inclusive faturas em revisão com valor individual conhecido. Cancelamentos efetivos e documentos duplicados ambíguos ficam de fora.
- **Valor recebido** soma o caixa líquido com vínculos e valores válidos. Um recebimento acima do principal pode aparecer aqui quando a evidência de caixa é válida. A divergência impede que a fatura entre nos saldos elegíveis. Bloqueios que deixam o caixa incerto excluem o valor recebido da fatura.
- **Pendente** soma os saldos elegíveis em todas as faixas. **Vencido**, **A vencer** e **Vence hoje** são as parcelas com atraso positivo, vencimento futuro e vencimento na referência, respectivamente. Os clientes com pendências são distintos dentro de cada moeda.
- **Índice de inadimplência** é o saldo vencido elegível dividido pelo principal ajustado das faturas ativas avaliáveis, incluindo as quitadas. O denominador exclui canceladas, duplicadas ambíguas e faturas em revisão. O índice fica indisponível quando o denominador é zero.
- **Tempo médio de atraso** é a média aritmética dos dias de atraso das faturas com saldo vencido elegível. Índice, concentração e média arredondam para duas casas, com empate arredondado para cima.
- **Ranking** ordena clientes pelo saldo pendente elegível. A concentração divide o saldo do cliente pelo saldo pendente total da própria moeda. O número de faturas vencidas ajuda a identificar reincidência.

## Registro e auditoria

**Consultar** calcula a análise sem gravá-la. Use **Registrar análise** para persistir as oportunidades com um identificador estável por empresa e fatura. Repetir a data ou analisar uma data posterior reaproveita o identificador e preserva as decisões. Uma data anterior mantém a fotografia mais recente já registrada e apresenta os dados calculados para aquela data com o fluxo atual de status. Uma oportunidade que deixa de atender às regras pode ser consultada no histórico, com data da última fotografia registrada.

Os status disponíveis são **Nova**, **Em análise**, **Confirmada**, **Descartada**, **Em acompanhamento** e **Resolvida**. Informe uma justificativa ao salvar uma alteração. A auditoria registra os status anterior e novo, a versão, a data de referência, a versão das regras, a evidência da análise e o horário da alteração. Se a versão estiver desatualizada, consulte novamente antes de salvar.

O status representa uma decisão de acompanhamento. Os indicadores financeiros usam movimentos comprovados mesmo depois de uma resolução. A funcionalidade opera localmente com dados fictícios e recomendações para ação humana. O uso com clientes reais depende de autenticação e autorização apropriadas.

## API local e persistência

- `GET /api/v1/internal/receivables?reference_date=AAAA-MM-DD` retorna indicadores, oportunidades e revisões.
- `POST /api/v1/internal/receivables/run?reference_date=AAAA-MM-DD` registra ou reprocessa a análise.
- `POST /api/v1/internal/receivables/{id}/status` recebe JSON com `status`, `note` e `expected_version` e registra a mudança de status. Os valores de status são `new`, `in_analysis`, `confirmed`, `discarded`, `tracking` e `resolved`.

O encaminhamento do navegador está em `/api/receivables`. O frontend valida Host e origem local conforme as regras de segurança do Dia 4 para as mutações. O backend valida entradas, aplica o escopo da empresa interna e grava a alteração com a auditoria na mesma transação. A revisão `0004_receivables` acrescenta os campos de situação, cancelamento e natureza do movimento e cria `receivable_opportunities` e `receivable_decisions`. Os vínculos compostos preservam a empresa e, quando pertinente, a moeda e a fatura de origem. O downgrade em uma base que já registra dados financeiros ou histórico específicos do Dia 5 exige restaurar uma cópia anterior à migração, para preservar a interpretação dos estornos e o histórico.

## Amostras sintéticas e resultados esperados

- [`data/synthetic/receivables-day5.csv`](../data/synthetic/receivables-day5.csv)
- [`data/synthetic/receivables-day5.xlsx`](../data/synthetic/receivables-day5.xlsx)

Use **07/12/2026** como data de referência. Cada arquivo tem documentos próprios e o mesmo conjunto de cenários. Em uma base com os cadastros fictícios e sem outras faturas importadas, cada arquivo tem **19 linhas aceitas** e **3 rejeitadas**.

| Linha da fatura ou movimento | Cenário e resultado esperado em cada arquivo |
| --- | --- |
| 2, 13 | `PAID` de R$ 1.000,00 integralmente recebido. Saldo zero. |
| 3, 14 | `PARTIAL` de R$ 3.000,00 com R$ 1.000,00 recebidos. Saldo de R$ 2.000,00 com 15 dias de atraso. |
| 4 | `OLD` com R$ 5.000,00 em aberto e 98 dias de atraso. Prioridade crítica. O cliente também tem `PARTIAL` em BRL e `USD` em USD. |
| 5 | `FUTURE` com R$ 1.400,00 a vencer. |
| 6 | `TODAY` com R$ 600,00 vencendo na data de referência. |
| 7 | `CANCEL` de R$ 2.000,00 cancelada em 03/11/2026. |
| 8, 15–16 | `REVERSE` de R$ 1.800,00. Um estorno de R$ 500,00 reduz o recebido para R$ 1.300,00. Saldo de R$ 500,00 e 36 dias de atraso. |
| 9, 17–19 | `ADJUST` de R$ 1.200,00 com R$ 200,00 recebidos, crédito de R$ 100,00 e débito de R$ 50,00. Saldo de R$ 950,00 e 67 dias de atraso. |
| 10 | `UNKNOWN` de R$ 1.100,00 com situação desconhecida e sem comprovante vinculado. Revisão por evidência insuficiente. |
| 11, 20, 23 | `OVER` de R$ 1.000,00 com recebimento de R$ 1.200,00 e uma linha adicional rejeitada por moeda incompatível. Revisão por divergência e vínculo. |
| 12 | `USD` com USD 2.500,00 em aberto e 17 dias de atraso. |
| 21 | Segunda ocorrência idêntica do recebimento de `PAID`. Rejeitada por duplicidade. |
| 22 | Recebimento sem fatura existente. Rejeitado e encaminhado para revisão. |

| Indicador | BRL com um arquivo | USD com um arquivo | BRL com ambos | USD com ambos |
| --- | ---: | ---: | ---: | ---: |
| Analisado | 16.100,00 | 2.500,00 | 32.200,00 | 5.000,00 |
| Recebido | 3.500,00 | 0,00 | 7.000,00 | 0,00 |
| Principal elegível | 13.950,00 | 2.500,00 | 27.900,00 | 5.000,00 |
| Pendente | 10.450,00 | 2.500,00 | 20.900,00 | 5.000,00 |
| Vencido | 8.450,00 | 2.500,00 | 16.900,00 | 5.000,00 |
| A vencer | 1.400,00 | 0,00 | 2.800,00 | 0,00 |
| Vence hoje | 600,00 | 0,00 | 1.200,00 | 0,00 |
| Faturas vencidas | 4 | 1 | 8 | 2 |
| Clientes com pendências | 5 | 1 | 5 | 1 |
| Índice de inadimplência | 60,57% | 100% | 60,57% | 100% |
| Atraso médio | 54 dias | 17 dias | 54 dias | 17 dias |

Cada arquivo gera 5 oportunidades e 5 itens para revisão. `OVER` tem dois itens, um da fatura e outro da linha rejeitada. Em BRL, **Cliente Demo 22** lidera o ranking com R$ 7.000,00 e 66,99% do pendente com um arquivo, ou R$ 14.000,00 e a mesma concentração com os dois arquivos.

## Validação manual no navegador

1. Inicie o backend na porta 8000 e o frontend na porta 3001 conforme o [README](../README.md). Para reproduzir apenas os valores da tabela, use um SQLite sintético separado. No terminal do backend, exporte a variável abaixo **antes** de executar a migração, o seed e a inicialização.

   ```sh
   NEXORA_DAY5_DEMO_DIR="$(mktemp -d)"
   export NEXORA_DATABASE_URL="sqlite:///$NEXORA_DAY5_DEMO_DIR/receivables.sqlite3"
   ```

2. Abra [Importações](http://127.0.0.1:3001/#importacoes). Selecione o CSV, confira as sugestões de mapeamento e o resultado de 19 linhas aceitas e 3 rejeitadas. Clique em **Confirmar importação** e confira o lote no histórico.
3. Abra [Recebimentos Vencidos](http://127.0.0.1:3001/#recebimentos-vencidos), informe a data **07/12/2026** e clique em **Consultar**. Alterne BRL e USD e confira a coluna de um arquivo. Selecione a faixa **Mais de 90 dias** e busque `CSV5-OLD`. Em seguida, clique em **Limpar filtros** e confira o ranking e as revisões.
4. Clique em **Registrar análise**. Abra a oportunidade `CSV5-REVERSE` e confira as linhas 15 e 16 do CSV, o valor recebido de R$ 1.300,00 e o saldo de R$ 500,00. Registre **Em análise** com uma justificativa sintética. Recarregue a página e confira o status e o evento de auditoria. Prossiga para **Resolvida** e confirme que o saldo continua no indicador enquanto não houver evidência de novo recebimento.
5. Volte a **Importações** e confirme também o XLSX. Na mesma data de referência, confira as colunas de ambos os arquivos. Registre a análise novamente e verifique que a oportunidade do CSV preservou seu identificador e histórico. Procure `XLSX5-REVERSE` e confira que a evidência identifica o nome do XLSX, a aba `records` e a linha.
6. Tente reenviar um arquivo já confirmado. O bloqueio deve impedir uma segunda importação. Altere a data de referência para **06/12/2026** para conferir que a fatura `TODAY` passa para **A vencer**. Retorne a 07/12/2026 e confira o resultado anterior.

Os testes manuais do proprietário para o XLSX, a revisão humana e a auditoria do Dia 4 seguem registrados no [status do projeto](PROJECT_STATUS.md).
