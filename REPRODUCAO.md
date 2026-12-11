# Material de reprodução

Complementa o artigo. Aqui estão o inventário dos experimentos, as regras das peças, as sementes e os pontos que o artigo resume.

## 1. Inventário dos experimentos

| Bloco | O que foi executado | Onde está |
|---|---|---|
| Simulador ideal e com ruído | `exp01.py` a `exp03.py`; vetor de estado exato até 3×4 (24 qubits) e 2000 a 5000 mapas por método; FakeTorino e FakeSherbrooke (`AerSimulator.from_backend`) com 5 rodadas (1000 medições em 2×2 e 2×3; 300 em 3×3) | `results/exp01*`, `exp02*`, `exp03*` |
| Casos pequenos em chip | 2×2 e 2×3, costa e direcional, 3 chips, 8 jobs por chip (24 jobs de 11/11/2026, com os 4 circuitos juntos por job, 1000 medições por circuito = 96 observações); média por caso na Tabela 1 do artigo | `results/exp07*` |
| 3×3 e 4×4 em chip | 1 job no ibm_kingston, 10/11/2026, 1000 medições por circuito: 3×3 costa 240/1000 (24,0%), 3×3 dir. 92/1000 (9,2%), 4×4 costa 64/1000 (6,4%), 4×4 dir. 1/1000 (0,1%) | `results/exp05_job.json`, `exp05_counts.json` |
| Layouts | 6 sementes de transpilação (1 a 6) por caso, nos 3 chips; Kingston ainda com a semente 2026 no mesmo job de 26/11 | `results/exp07b*`, `exp16_chip.json` |
| Modelo exponencial | 92 pontos (46 por família, agrupando costa8 em costa e direcional8 em direcional): 12 médias da Tabela 1, 72 compilações (4 casos × 6 layouts × 3 chips), 4 pontos 3×3 e 4×4 no Kingston, 4 pontos de 8 peças; reajuste fora da amostra com os 44 pontos 2×2 e 2×3 de cada família; ajuste de ln(v_ideal/v) contra G, pela origem, sem pesos, sem exclusões | `exp12_modelo_ruido.py`, `results/exp12_modelo_ruido.json` (lista os 92 pontos, com chip, fonte e G) |
| Mapas maiores (gerador equivalente) | 3×3 a 10×10; o QWFC ideal é representado pelo gerador sequencial equivalente (o circuito exigiria 200 qubits com 4 peças e 300 com 8); CWFC com 300 mapas até 6×6 e 100 acima | `exp13_grids_maiores.py`, `results/exp13*` |
| HWFC por costura | variantes A, B e C com 2000 montagens cada; A só aceita blocos 2×2 válidos e confere as bordas, com até 400 candidatos por bloco (média de 8–9 blocos válidos testados para os 4 lugares na costa e 33–36 no direcional); tentativa descartada se nenhum serve | `exp09_hwfc2.py`, `results/exp09_hwfc2.json` |
| HWFC condicionado | $289 = (1+4^2)^2$ circuitos de bloco (bordas esquerda e superior vazias ou com $4^2$ pares), 100 medições por circuito, 28 900 por conjunto, ibm_kingston, 1000 montagens sem descarte; IC95 por percentis (2,5% e 97,5%) de bootstrap com 100 réplicas | `exp11_hwfc_cond_chip.py`, `exp15_revisao.py`, `results/exp11*` |
| Revisão (layout, bootstrap, jogabilidade) | contagens do job do HWFC condicionado baixadas de novo, sem QPU; conectividade de 300 mapas dungeon8 10×10 por busca em profundidade na vizinhança de 4 | `exp15_revisao.py`, `results/exp15_revisao.json` |
| Dose-resposta com CZ | 25, 50 e 100 pares de CZ (50, 100 e 200 portas) inseridos depois da transpilação, entre barreiras e sem retranspilar; contagem final conferida no circuito enviado (na costa 2×2 com +200 portas: 148 + 200 = 348 portas físicas) | `exp16_novos_testes_chip.py`, `results/exp16_chip.json` |
| Poda de estados impossíveis | original e podado no mesmo job, 3 sementes, 2×2, 2×3 e 3×3, 1000 medições; programação linear contínua em L1 (`scipy.optimize.linprog`, solver HiGHS, < 50 ms por circuito; medido em 11/12/2026 num Core i5-13450HX: 5 a 17 ms de programação linear por circuito) | `exp18_poda_estados_impossiveis.py`, `exp16_lib.py`, `results/exp18*` |
| Verificação da poda | TVD entre os vetores de estado do circuito original e do podado, menor que 4e-15 nos 6 casos: no máximo 3,1e-15 com Qiskit 2.6.3 (10/12/2026) e 3,7e-15 com Qiskit 2.6.2 (11/12/2026), erro numérico | `verifica_poda_tvd.py` |
| Baselines | rejeição: p exato por matriz de transferência, tentativas = 1/p; 8 peças: comparação com saída uniformemente aleatória | `exp10_baselines.py`, `exp08_tiles8.py`, `results/exp10*`, `exp08*` |
| Unity | 36 512 mundos = 8 paisagens × 7 variantes (5 modos, com 3 implementações de menor entropia: original, incremental e heap) × 652 sementes nos tamanhos 12, 26, 40, 64 e 96 (200 até 40×40, 40 em 64×64 e 12 em 96×96) | `unity-wfc-teste/Resultados_bateria/` |

## 2. Jobs no chip (IBM Quantum, plano gratuito)

| Experimento | Chip | Job | Enviado em |
|---|---|---|---|
| 2×2 e 2×3 (primeiro envio) | ibm_kingston | dbpe87s4148s739ufnbg | 2026-11-10 |
| 2×2 e 2×3 (primeiro envio) | ibm_marrakesh | dbpeep0ou4as73cthks0 | 2026-11-10 |
| 3×3 e 4×4, mitigação de leitura | ibm_kingston | dbpehett7fqc7389a5rg | 2026-11-10 |
| 8 jobs por caso, nos 3 chips | ver `results/exp07_jobs.json` | vários | 2026-11-11 |
| 6 layouts | ibm_kingston, ibm_marrakesh, ibm_fez | dbq85m0ou4as73cuog4g, dbq9mlnv5hds73dflti0, dbq9mn6jjaos73agt750 | 2026-11-11 |
| 8 peças | ibm_kingston | dbq827k4148s739vmpu0 | 2026-11-11 |
| HWFC condicionado | ibm_kingston | dbq9dc6jjaos73agsnbg, dbq9ddgk09pc73asrjmg | 2026-11-11 |
| Dose-resposta, códigos de bits | ibm_kingston | dc45taeq4uuc73a86o80 | 2026-11-26 |
| Poda | ibm_kingston | dc465seq4uuc73a87c8g | 2026-11-26 |

Tempo de QPU registrado pela IBM no conjunto dos experimentos: cerca de 174 s. As taxas das tabelas são brutas, sem correção de leitura; a correção (inversa tensorial por qubit, calibrada com circuitos $|0\rangle^{\otimes n}$ e $|1\rangle^{\otimes n}$ nos mesmos qubits físicos e no mesmo job, com valores negativos zerados, renormalização e arredondamento inteiro) foi testada à parte em `exp05.py`.

Segredos: as credenciais da IBM nunca ficam no código. `exp04_ibm_real.py` lê as variáveis de ambiente `IBM_QUANTUM_TOKEN` e `IBM_QUANTUM_CRN`.

## 3. Versões e ambiente

- Simuladores com ruído (Exp. 2, 09/11/2026): Qiskit 2.6.2, Qiskit Aer 0.18.2 e qiskit-ibm-runtime 0.51.0, anotados no dia em `wfc-bench/anotacoes_resultados.md`.
- Experimentos em chip de 10 e 11/11/2026: Python 3.13, Qiskit 2.6.2, Qiskit Aer 0.18.2 e qiskit-ibm-runtime 0.51 a 0.52, segundo o rascunho do artigo de 11/11. Para os experimentos de 26/11, a versão não foi gravada.
- Retratos do FakeTorino e do FakeSherbrooke no qiskit-ibm-runtime 0.51.0: calibração de 26/02/2025 (`last_update_date` de `props_torino.json`, versão 1.0.54, e de `props_sherbrooke.json`, versão 1.6.58). Eles não representam os chips nos dias dos experimentos.
- Verificação do TVD da poda (10/12/2026): Qiskit 2.6.3, Qiskit Aer 0.18.4, SciPy 1.18.1, NumPy 2.5.3.
- Os retratos do FakeTorino e do FakeSherbrooke são os que acompanham a versão do Qiskit instalada, e podem ser mais antigos que os chips reais.
- Unity 6000.5.3f1; a bateria roda fora do editor com Mono 6.8.0.105, uma thread.

## 4. Regras das peças e pesos

Todos os conjuntos estão em `wfc-bench/tiles.py`. Para as matrizes de adjacência, a linha é a peça de origem e as colunas são as peças permitidas. Um mapa é válido quando toda vizinhança horizontal (H, esquerda→direita) e vertical (V, cima→baixo) é permitida.

- `costa` e `costa8`: cadeia, só peças vizinhas na cadeia se tocam.
- `direcional`: regras diferentes por direção, achadas por busca aleatória (semente 7) entre regras com 15 a 35% de contradição em 3×3.
- `direcional8`: matrizes 8×8 aleatórias, densidade 0,3, semente 11, com validade ideal de 82% em 2×2 e 74% em 2×3.
- `dungeon8`: regras escritas à mão (lava só ao lado de rocha ou lava, minério só em rocha ou parede, baú no chão ou junto à parede, ponte só entre chão e água).

### costa (4 peças)

Peças e pesos: 0=Mar (1), 1=Costa (0.5), 2=Terra (1), 3=Montanha (0.5)

H (peça à esquerda → peça à direita); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 1
1 : 0 1 2
2 : 1 2 3
3 : 2 3
```

V (peça acima → peça abaixo); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 1
1 : 0 1 2
2 : 1 2 3
3 : 2 3
```

### direcional (4 peças)

Peças e pesos: 0=A (1), 1=B (1), 2=C (1), 3=D (1)

H (peça à esquerda → peça à direita); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 1 2
1 : 0 1 2
2 : 2 3
3 : 1 3
```

V (peça acima → peça abaixo); linha = peça de origem, colunas = peças permitidas:

```
0 : 1 2 3
1 : 0 3
2 : 1 2
3 : 0 1
```

### costa8 (8 peças)

Peças e pesos: 0=Abismo (1), 1=Mar (1), 2=Costa (0.5), 3=Planície (1), 4=Floresta (1), 5=Colina (0.5), 6=Montanha (1), 7=Neve (0.5)

H (peça à esquerda → peça à direita); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 1
1 : 0 1 2
2 : 1 2 3
3 : 2 3 4
4 : 3 4 5
5 : 4 5 6
6 : 5 6 7
7 : 6 7
```

V (peça acima → peça abaixo); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 1
1 : 0 1 2
2 : 1 2 3
3 : 2 3 4
4 : 3 4 5
5 : 4 5 6
6 : 5 6 7
7 : 6 7
```

### direcional8 (8 peças)

Peças e pesos: 0=A (1), 1=B (1), 2=C (1), 3=D (1), 4=E (1), 5=F (1), 6=G (1), 7=H (1)

H (peça à esquerda → peça à direita); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 3 4 6 7
1 : 5 6
2 : 5
3 : 2 5 7
4 : 0 3 5 7
5 : 0 1 7
6 : 0 4 5
7 : 2 3 4 7
```

V (peça acima → peça abaixo); linha = peça de origem, colunas = peças permitidas:

```
0 : 1 2 5 7
1 : 0 1 2 6
2 : 0 7
3 : 0 2
4 : 2 4
5 : 1 3 5 6
6 : 0 3 5 7
7 : 0 1 7
```

### dungeon8 (8 peças)

Peças e pesos: 0=Rocha (1), 1=Parede (1), 2=Chão (2), 3=Baú (0.3), 4=Água (0.7), 5=Lava (0.4), 6=Minério (0.3), 7=Ponte (0.3)

H (peça à esquerda → peça à direita); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 1 5 6
1 : 0 1 2 3 6
2 : 1 2 3 4 7
3 : 1 2
4 : 2 4 7
5 : 0 5
6 : 0 1
7 : 2 4 7
```

V (peça acima → peça abaixo); linha = peça de origem, colunas = peças permitidas:

```
0 : 0 1 5
1 : 0 1 2 6
2 : 1 2 3
3 : 2
4 : 4 7
5 : 0 5
6 : 1
7 : 4 7
```


## 5. Gerador clássico, rejeição e fallbacks

- **CWFC com propagação** (`cwfc.py`): casa de menor entropia, sorteio pelos pesos, propagação AC-3. Em contradição, reinicia (variante com reinício) ou volta atrás (variante com retrocesso).
- **CWFC sequencial** (`core.exact_sequential`): preenche a ordem fixa, linha a linha, sorteando cada casa pela distribuição condicional às vizinhas já preenchidas; é o equivalente exato do circuito.
- **Rejeição** (`exp10_baselines.py`): cada casa é sorteada de forma independente pelos pesos, e o mapa é descartado se inválido. Tentativas esperadas = 1/p, com p calculado de forma exata por matriz de transferência sobre as linhas. 4,5 mil na costa 4×4 e 190 mil no direcional 4×4 são esse 1/p, e não contagens empíricas.
- **Unity** (`unity-wfc-teste/Assets/WFC/WfcCore.cs`): na ordem fixa, quando nenhuma peça é compatível com a vizinha da esquerda e a de cima, a casa sorteia entre as peças permitidas pelo seu próprio domínio (casas obrigatórias), ignorando os vizinhos. Uma "casa errada" é a que forma, com uma vizinha, um par que viola a adjacência. O CWFC reinicia até 400 vezes, sem retrocesso.

## 6. Detalhes pedidos na revisão

- **Filtro completo do HWFC (A):** só blocos 2×2 válidos entram; a cada bloco, até 400 candidatos são sorteados e só vale o que combina com as bordas já colocadas; se nenhum serve, a tentativa é descartada. A taxa de 95,7% e 94,7% no direcional é a fração das 2000 tentativas que terminam em mapa aceito. Todo mapa aceito é válido.
- **Poda:** variáveis = ângulos livres (combinações de vizinhas que nunca ocorrem em mapas de probabilidade positiva do gerador ideal); função objetivo = soma dos módulos dos coeficientes da decomposição de Möttönen (L1); restrições = os ângulos das combinações possíveis ficam fixos; solver HiGHS pelo `scipy.optimize.linprog`; coeficientes abaixo de 1e-7 viram zero. É uma relaxação contínua, sem componente inteiro.
- **624 e 603 portas:** 624 é o layout isolado (semente 2026) de 3×3 costa; 603 é a média dos 3 layouts (624, 577 e 609) do experimento de poda. O podado tem 449, 456 e 463 portas, média 456.
- **Teste com CZ:** `K_PARES = [25, 50, 100]`, cada par com 2 portas, ou seja 50, 100 e 200 portas extras. Os pares entram depois da transpilação, entre barreiras, antes das medições.

## Poda por layout

Diferença de validade entre o circuito podado e o original no mesmo job do ibm_kingston (26/11/2026), 1000 medições por circuito. IC95 da diferença de duas proporções, aproximação normal. No artigo, os percentuais são as médias dos 3 layouts.

| Conjunto | Grade | Semente | Portas orig. → podado | Válidos orig. → podado | Diferença (p.p.) | IC95 (p.p.) |
|---|---|---|---|---|---|---|
| costa | 2×2 | 1 | 150 → 122 | 0.769 → 0.749 | -2.0 | ±3.7 |
| costa | 2×2 | 2 | 150 → 119 | 0.797 → 0.751 | -4.6 | ±3.7 |
| costa | 2×2 | 2026 | 148 → 111 | 0.721 → 0.750 | +2.9 | ±3.9 |
| costa | 2×3 | 1 | 330 → 240 | 0.556 → 0.607 | +5.1 | ±4.3 |
| costa | 2×3 | 2 | 265 → 235 | 0.558 → 0.626 | +6.8 | ±4.3 |
| costa | 2×3 | 2026 | 301 → 239 | 0.540 → 0.600 | +6.0 | ±4.3 |
| costa | 3×3 | 1 | 577 → 456 | 0.273 → 0.365 | +9.2 | ±4.1 |
| costa | 3×3 | 2 | 609 → 463 | 0.228 → 0.361 | +13.3 | ±4.0 |
| costa | 3×3 | 2026 | 624 → 449 | 0.248 → 0.379 | +13.1 | ±4.0 |
| direcional | 2×2 | 1 | 142 → 118 | 0.630 → 0.712 | +8.2 | ±4.1 |
| direcional | 2×2 | 2 | 148 → 117 | 0.688 → 0.701 | +1.3 | ±4.0 |
| direcional | 2×2 | 2026 | 144 → 114 | 0.607 → 0.710 | +10.3 | ±4.1 |
| direcional | 2×3 | 1 | 282 → 237 | 0.443 → 0.405 | -3.8 | ±4.3 |
| direcional | 2×3 | 2 | 291 → 247 | 0.416 → 0.465 | +4.9 | ±4.3 |
| direcional | 2×3 | 2026 | 277 → 244 | 0.436 → 0.463 | +2.7 | ±4.4 |
| direcional | 3×3 | 1 | 588 → 495 | 0.094 → 0.171 | +7.7 | ±3.0 |
| direcional | 3×3 | 2 | 577 → 495 | 0.089 → 0.194 | +10.5 | ±3.0 |
| direcional | 3×3 | 2026 | 608 → 474 | 0.147 → 0.198 | +5.1 | ±3.3 |
