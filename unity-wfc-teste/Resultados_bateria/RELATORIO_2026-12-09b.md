# Bateria do Unity refeita com as correções do parecer (09/12/2026, rodada b)

CSV: `bateria_ordens_tamanhos_2026-12-09b.csv`
Log: `logs_unity/bateria_2026-12-09b.log`

O CSV e o relatório anteriores continuam salvos. Também guardei cópias dos scripts como estavam antes desta rodada em `PGG WFC TESTE/_backup_scripts_2026-12-09b/`.

## O que mudou no código
1. **Modo novo `FixaPrePropagada`.** Antes do sorteio, as casas impostas são propagadas uma vez sobre os domínios (o mesmo `Propagate` do WFC). Em seguida vem a ordem fixa, linha por linha, usando os domínios podados, sem propagação nem reinício durante o sorteio. Os pesos e a regra para quando a casa trava são os mesmos da ordem fixa original.
2. **Borda imposta.** A casa mais externa agora sempre conta como borda (±0,5), em qualquer tamanho. Antes, em 12×12 ela ficava a 0,458 e a regra "> 0,47" não valia.
   - Em 26, 40, 64 e 96 nada mudou. Conferi linha por linha contra o CSV antigo, e a validade, as casas erradas e os reinícios são idênticos nas 4 ordens antigas.
   - A mudança foi feita no `WfcCore.cs` e no `WfcBateria.cs`.
3. **Menor entropia mais rápida, em duas versões:**
   - `MenorEntropiaRapida` guarda a entropia de cada casa e só a recalcula quando o domínio da casa muda. Gera **exatamente os mesmos mundos** do original: conferi as 5 paisagens originais nos tamanhos 12 e 26, sementes 1 a 5, e todas as 8 paisagens com a semente 1 nos tamanhos 12, 26 e 96.
   - `MenorEntropiaHeap` usa uma fila de prioridade. A regra é a mesma (entropia de Shannon mais um desempate aleatório), mas o desempate é sorteado uma única vez por casa. Por isso os mundos são outros, também válidos.
4. A rodada usou as mesmas 8 paisagens, os mesmos tamanhos e as mesmas sementes de antes: 280 configurações e 36.512 mundos. Rodou com 1 thread, no Mono 6.8, e nenhuma configuração foi interrompida.

## Resultado principal: com pré-propagação, a ordem fixa não erra mais
| Paisagem | Ordem fixa original: % válidos (casas erradas) em 12 / 26 / 40 / 64 / 96 | Ordem fixa pré-propagada |
|---|---|---|
| Vale, Floresta, Campo, Litoral | 100 em todos | 100 em todos |
| Ilha | 0 (24,5) / 0 (56,5) / 0 (89,8) / 0 (140,5) / 0 (233,3) | **100 em todos (0 casas)** |
| Montanha | 1,5 (17,1) / 2 (17,8) / 1,5 (28,6) / 0 (47,8) / 0 (74,7) | **100 em todos** |
| Arquipélago | 0 (19,9) / 0 (44,8) / 0,5 (72,4) / 2,5 (114) / 0 (189) | **100 em todos** |
| Cordilheira | 43,5 (2,9) / 0 (18,1) / 0 (32,5) / 0 (57,2) / 0 (80,6) | **100 em todos** |

- Antes da correção da borda, a coluna de 12×12 dava 100% na Ilha, no Arquipélago e na Cordilheira, e 10,5% na Montanha. Os valores certos são os da tabela acima.
- **A Ilha e a Montanha deixam de falhar com os domínios pré-propagados: 100% de mundos válidos e 0 reinícios em todos os tamanhos.**
- As ordens com propagação continuam com 100% em tudo: menor entropia (original, rápida e heap), varredura e aleatória.

**O que isso muda na conclusão.** Com este conjunto de 13 peças, nenhuma contradição nasce só das regras de vizinhança: a falha da ordem fixa vinha **só** das casas impostas, que ela não "vê" de antemão. Basta uma única propagação clássica antes do sorteio, que também poderia ser usada para podar os domínios do circuito, para a ordem fixa (o modelo do QWFC ideal) acertar 100%. A frase "o que garante a validade é a propagação" continua certa, mas precisa ser precisada: basta que as restrições das casas impostas cheguem a cada casa antes do sorteio, seja durante o sorteio (WFC), seja antes dele (pré-propagação). Nos conjuntos com contradições nas próprias regras (o direcional, no Python), a ordem fixa já falha sem nenhuma casa imposta, e a pré-propagação não resolve isso.

## Tempos médios por mundo (ms, média das 8 paisagens)
| Modo | 12 | 26 | 40 | 64 | 96 |
|---|---|---|---|---|---|
| Menor entropia, original (rodada antiga) | 1,08 | 22,1 | 131,5 | 885,8 | 4.570 |
| Menor entropia, original (esta rodada) | 0,82 | 20,9 | 124,4 | 823,6 | 4.209 |
| Menor entropia rápida (mesmos mundos) | 0,21 | 2,62 | 12,5 | 73,3 | 353,6 |
| Menor entropia com heap | 0,17 | 1,06 | 2,73 | 7,38 | 17,2 |
| Varredura | 0,08 | 0,38 | 0,89 | 2,28 | 5,11 |
| Aleatória | 0,08 | 0,40 | 0,95 | 2,43 | 5,48 |
| Ordem fixa | 0,06 | 0,28 | 0,66 | 1,70 | 3,83 |
| Ordem fixa pré-propagada | 0,07 | 0,31 | 0,71 | 1,83 | 4,08 |

Em 96×96, o heap deixa o WFC clássico cerca de 245× mais rápido: 17 ms contra 4,2 s. Isso confirma que a lentidão anterior vinha da implementação.

## Como as 3 paisagens novas foram criadas (conferido no código)
- **Arquipélago:** quatro ilhas pequenas, cada uma com forma de sino em posições fixas, com água imposta na borda do mapa. Ele testa a água imposta em vários litorais ao mesmo tempo.
- **Cordilheira:** uma serra em forma de onda (seno) que atravessa o mapa, com grama imposta na borda. Ela testa uma casa imposta que não é água, com relevo alto cruzando a grade.
- **Litoral:** o terreno sobe da esquerda (mar) para a direita (terra), e a água é imposta só na coluna da esquerda. É um controle: a casa imposta fica justamente do lado que a ordem fixa visita primeiro.

## Observação
O processo do Unity parece ter fechado com erro (o UnityBugReporter estava aberto). A bateria não depende do editor. As 18 capturas antigas de 12×12 da Ilha e da Montanha foram feitas com a regra de borda antiga. As de 26×26, que estão no artigo, não mudam.
