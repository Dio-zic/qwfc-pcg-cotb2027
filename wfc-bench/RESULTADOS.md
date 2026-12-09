# Experimento 1 — CWFC × QWFC (grids 2×2 a 4×4)

Configuração: 2 tilesets de 4 peças (2 qubits por casa), 5000 amostras por método no ideal, 1000 shots com ruído,
semente 2026. Ruído despolarizante genérico (p1 = p2/10, leitura = p2), sem mapa de acoplamento. Dados completos em
`results/exp01.csv`.

## 1. O circuito QWFC está correto
A distribuição exata do circuito (statevector) coincide com a do gerador clássico sequencial equivalente
(TVD ≈ 1e-15 em todos os grids até 3×3).

## 2. H1 precisa ser reformulada
O QWFC no estilo Heese colapsa as casas em ordem fixa olhando só os vizinhos já decididos. Por isso ele reproduz
exatamente o seu **gêmeo clássico sequencial**, mas não a distribuição-alvo (mapas válidos com probabilidade ∝ pesos)
nem o WFC clássico com propagação.

TVD exata entre os mapas válidos do QWFC e o alvo:

| grid | costa | direcional |
|---|---|---|
| 2×2 | 0,190 | 0,176 |
| 2×3 | 0,245 | 0,230 |
| 3×3 | 0,311 | 0,249 |

Na ERA (densidade × heterogeneidade, TVD do histograma contra o alvo, 3×3): referência amostrada do alvo 0,02;
CWFC backtracking 0,19 / 0,08; QWFC ideal 0,16 / 0,10; QWFC p2=1% 0,24 / 0,15 (costa / direcional).

Sugestão: H1' = "em simulador ideal, o QWFC é estatisticamente indistinguível do gerador clássico sequencial com a
mesma ordem e as mesmas regras"; a diferença para o WFC com propagação é parte do resultado.

## 3. Confiabilidade: contradições
- Tileset `costa` (regras simétricas): nenhuma contradição em nenhum método no ideal.
- Tileset `direcional`: o QWFC ideal gera mapas válidos em 93% (2×2), 84% (3×3), 73% (3×4) e 66% (4×4).
  O CWFC com propagação (restart ou backtracking) chegou a 100% sem nenhuma contradição nesses tamanhos: a
  propagação de restrições, que o QWFC não tem, é o que evita os becos sem saída.

## 4. H2 confirmada: ruído × tamanho
Taxa de mapas válidos (ideal → p2=0,1% → 0,5% → 1%):

| grid | costa | direcional |
|---|---|---|
| 2×2 | 1,00 → 0,97 → 0,85 → 0,73 | 0,93 → 0,89 → 0,71 → 0,59 |
| 2×3 | 1,00 → 0,94 → 0,76 → 0,58 | 0,86 → 0,78 → 0,53 → 0,36 |
| 3×3 | 1,00 → 0,90 → 0,57 → 0,35 | 0,84 → 0,70 → 0,32 → 0,16 |

O ruído também reduz a diversidade: em 3×3 `costa`, a cobertura de mapas válidos únicos cai de 0,52 (ideal) para
0,09 (p2=1%). Figura: `results/fig_h2_validos_ruido.png`.

## 5. Ablação sem emaranhamento
Sem as portas controladas, cada casa é sorteada de forma independente e a taxa de válidos despenca
(3×3: 1,4% em `costa`, 0,2% em `direcional`; 4×4: 0%). As correlações carregam as regras, mas essas correlações
também são obtidas classicamente; a ablação não indica vantagem quântica.

## 6. Custo (H3)
| grid | qubits | CX | profundidade | QWFC ideal (ms/mapa, simulado) | CWFC backtracking (ms/mapa) |
|---|---|---|---|---|---|
| 2×2 | 8 | 76 | ~330 | 0,01 | 0,36 |
| 3×3 | 18 | 244 | ~980 | 0,04 | 1,3 |
| 3×4 | 24 | 352 | ~1200 | 1,4 | 1,9 |
| 4×4 | 32 (MPS) | 508 | ~1630 | 16–52 | 2,8 |

O tempo do QWFC ideal por mapa é baixo nos grids pequenos porque o simulador calcula o estado uma vez e sorteia
milhares de shots; não é tempo de QPU. Com ruído, cada shot é simulado separadamente (≈ 85 ms/mapa em 3×3).
Com ~250 CX já em 3×3, o circuito passa do orçamento de erro do hardware atual, o que reforça H2.

## Limitações e próximos passos
1. Usar ruído e acoplamento de um backend IBM falso (heavy-hex), que acrescentam SWAPs e CX.
2. Implementar o HWFC (blocos 2×2 no circuito, unidos classicamente) para testar a segunda parte de H3.
3. Adicionar um tileset maior (8 peças, 3 qubits/casa) e intervalos de confiança por bootstrap.
4. Conferir com o artigo de Heese o tratamento de contradições e a ordem de colapso.
