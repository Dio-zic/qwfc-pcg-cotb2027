# Teste WFC no Unity 6: capturas reais e bateria ampliada (09/12/2026)

## O que foi feito
- O projeto `unity-wfc-teste` foi aberto no Unity 6000.5.3f1. O Play foi rodado e 18 capturas foram tiradas da Game view inteira, com o mapa todo visível, em `Previews_reais/`:
  - as 5 paisagens no tamanho 26×26, com o WFC clássico e com a ordem fixa (QWFC ideal);
  - a Ilha e a Montanha também nos tamanhos 12×12 e 40×40, com os dois métodos.
  - Imagens de 1102×584 px (tamanho da Game view), câmera na mesma posição em todas, semente 1.
- Bateria ampliada: 8 paisagens (as 5 originais + Arquipélago, Cordilheira e Litoral, criadas só para o teste), 4 ordens de colapso, tamanhos 12, 26, 40, 64 e 96, mais sementes (200 por configuração até 40×40, 40 em 64×64 e 12 em 96×96). Ao todo 160 configurações e 20.864 mundos.
- Conferência: nos testes feitos, a reimplementação usada na bateria gerou mundos idênticos, casa por casa, aos do `WfcCore` do projeto. Foram comparados o clássico e a ordem fixa, nas 5 paisagens, tamanhos 12 e 26, sementes 1 a 5.
- CSV completo: `Resultados_bateria/bateria_ordens_tamanhos.csv`.

## As 4 ordens de colapso comparadas
| Ordem | Qual casa é decidida a seguir | Propaga as regras? | Reinicia se travar? |
|---|---|---|---|
| Menor entropia (WFC clássico) | a casa com menos incerteza (menos opções, pesando pela probabilidade) | sim | sim (até 400) |
| Varredura | a próxima casa em aberto, linha por linha | sim | sim |
| Aleatória | uma casa em aberto sorteada | sim | sim |
| Ordem fixa sem propagação (QWFC ideal) | linha por linha, olhando só a vizinha da esquerda e a de cima | não | não |

## Resultados (% de mundos válidos, ou seja, sem nenhuma vizinhança proibida)
| Paisagem | Menor entropia / Varredura / Aleatória | Ordem fixa 12 | 26 | 40 | 64 | 96 |
|---|---|---|---|---|---|---|
| Vale | 100% em todos os tamanhos | 100 | 100 | 100 | 100 | 100 |
| Floresta | 100% | 100 | 100 | 100 | 100 | 100 |
| Campo | 100% | 100 | 100 | 100 | 100 | 100 |
| Litoral (nova) | 100% | 100 | 100 | 100 | 100 | 100 |
| **Ilha** | 100% | 100* | **0** (56 casas erradas) | **0** (90) | **0** (141) | **0** (233) |
| **Montanha** | 100% | 10,5 | **2** (18) | **1,5** (29) | **0** (48) | **0** (75) |
| Arquipélago (nova) | 100% | 100* | 0 (45) | 0,5 (72) | 2,5 (114) | 0 (189) |
| Cordilheira (nova) | 100% | 100* | 0 (18) | 0 (33) | 0 (57) | 0 (81) |

Entre parênteses: a média de casas que quebram regras por mundo.

As três ordens com propagação deram 100% de mundos válidos e **0 reinícios** em todas as 120 configurações.

\* Ver cuidado 1 abaixo: em 12×12 a regra da borda dessas paisagens não chega a ser aplicada.

## Tempo médio por mundo (ms), média das 8 paisagens
| Ordem | 12 | 26 | 40 | 64 | 96 |
|---|---|---|---|---|---|
| Menor entropia | 1,1 | 22 | 132 | 886 | 4.570 |
| Varredura | 0,08 | 0,38 | 0,90 | 2,3 | 5,1 |
| Aleatória | 0,09 | 0,41 | 0,95 | 2,5 | 5,5 |
| Ordem fixa | 0,06 | 0,28 | 0,67 | 1,7 | 3,8 |

## O que os números mostram
1. **Com estas 13 peças, qualquer ordem que propague as regras sempre dá mundo válido, sem precisar reiniciar.** Nesta bateria, a ordem de colapso não mudou a validade; ela muda o tempo e o visual. Ou seja, o que garante a validade é a **propagação**, e não a escolha da casa de menor entropia.
2. **A ordem fixa falha exatamente onde a paisagem tem casas obrigatórias** (água na borda da Ilha e do Arquipélago, grama na borda e neve no topo da Montanha, grama na borda da Cordilheira). Como ela só olha para trás (esquerda e cima), escolhe uma peça sem saber que a casa da direita ou de baixo já está "presa" a outro tipo. Prova disso é o Litoral: a água obrigatória fica no lado esquerdo, que a varredura visita primeiro, e por isso ele deu 100%.
3. **Os erros da ordem fixa crescem com o lado do mapa (perímetro), não com a área.** Na Ilha são cerca de 2,2 a 2,4 casas erradas por unidade de lado. A chance de sair um mundo inteiro válido cai para 0 já a partir de 26×26.
4. **O WFC clássico ficou muito mais lento, mas isso vem da implementação, não do método.** Para achar a casa de menor entropia, o código varre o mapa inteiro a cada passo, e o custo cresce com o lado do mapa elevado à 4ª potência. Em 96×96 isso dá 4,6 s, contra 5 ms da varredura. Com uma fila de prioridade (heap), o custo cairia muito. No artigo, não use esse tempo como argumento de que o WFC clássico é lento por natureza.

## Cuidados para o artigo
1. **Ilha, Arquipélago e Cordilheira em 12×12 não têm a borda obrigatória.** A regra usa "distância à borda > 0,47", e em 12×12 a casa mais externa fica a 0,458. Por isso a ordem fixa dá 100% nesse tamanho. Ou o 12×12 sai da comparação dessas paisagens, ou isso precisa ser dito no texto.
2. O tempo da bateria foi medido com o mesmo código C# do projeto, rodando no Mono, fora do editor. Foi necessário porque o editor estava aberto para as capturas, e o Unity não abre o mesmo projeto duas vezes. Os tempos medidos dentro do Unity antes disso foram praticamente os mesmos (Vale, menor entropia, 40×40: 137 ms no Unity contra 143 ms no Mono).
3. Em 64 e 96 foram usadas menos sementes (40 e 12). Os percentuais nesses tamanhos são menos precisos.

## Console do Unity
- Nenhum erro.
- Aviso 1: "Dynamic Batching is deprecated", uma configuração do Player que não afeta o teste.
- Aviso 2: `WfcWorld.cs` linhas 347 e 357 usam `FindFirstObjectByType` e `FindObjectsOfType`, que estão obsoletos no Unity 6.5. Funcionam, mas podem ser trocados por `FindAnyObjectByType` e `FindObjectsByType`.

## Arquivos novos ou alterados
- Novos: `Assets/WFC/Editor/WfcBateria.cs` (bateria), `Assets/WFC/Editor/WfcCapturaReal.cs` (capturas; também no menu WFC > Capturar previews reais), `Previews_reais/`, `Resultados_bateria/`.
- `Assets/WFC/WfcCore.cs`: só passei 5 funções de `static` para `public static` (Noise, CellWeights, Domains, Pick, Propagate), para a bateria poder usá-las. A lógica não mudou. O original está em `PGG WFC TESTE/_backup_scripts_2026-12-09/WfcCore.cs.orig`.
- Logs: `logs_unity/editor_capturas_2026-12-09b.log`, `logs_unity/bateria_2026-12-09.log`.

## Os métodos explicados de forma simples (para o artigo)
**O problema.** O mapa é uma grade de casas. Cada casa recebe uma de 13 peças (água, areia, grama, árvore, pedra, neve…). Existe uma tabela de vizinhança que diz que peça pode ficar ao lado de qual. Por exemplo, água pode ficar ao lado de areia, mas não ao lado de neve. Um mundo é **válido** quando nenhuma dupla de vizinhas quebra essa tabela.

**Como a paisagem é escolhida (vale para todos os métodos).** Cada casa ganha "pesos" para cada peça, calculados com um ruído suave e com a forma da paisagem. Na Ilha, por exemplo, o centro é alto e as bordas são baixas. Assim, perto do centro da Montanha a neve é mais provável, e na borda da Ilha a água é obrigatória. Todos os métodos usam exatamente os mesmos pesos e as mesmas regras. Só muda a forma de preencher a grade.

**WFC clássico (menor entropia).** No começo, toda casa pode ser qualquer peça. A cada passo:
1. escolhe-se a casa com menos incerteza (a que tem menos opções que ainda servem);
2. sorteia-se uma peça para ela, de acordo com os pesos;
3. **propaga-se**, ou seja, tiram-se das vizinhas as peças que agora ficaram proibidas, e isso se espalha pelo mapa;
4. se alguma casa ficar sem nenhuma opção, recomeça-se.

Por causa da propagação, cada casa "sabe" o que as outras já exigem, inclusive as que ainda nem foram decididas. Por isso o resultado é sempre válido.

**Varredura e aleatória.** São iguais ao clássico (com propagação e reinício). Só muda qual casa é decidida a seguir: linha por linha, ou sorteada. Elas servem para testar se o segredo está em "escolher a casa de menor entropia" ou em "propagar". O resultado mostra que é a propagação.

**Ordem fixa / QWFC ideal.** Preenche linha por linha, e cada casa olha só para a vizinha da esquerda e a de cima, que já estão prontas. Não há propagação nem reinício. É a distribuição que o circuito quântico ideal sorteia, pois no circuito cada casa é um qubit, e as regras só ligam a casa às vizinhas já preparadas antes dela. É rápida e simples, mas pode errar quando a casa da direita ou de baixo já é obrigada a ser de um tipo, que é o caso das bordas de água da Ilha e da neve da Montanha. Os erros aparecem como cones vermelhos nas capturas.
