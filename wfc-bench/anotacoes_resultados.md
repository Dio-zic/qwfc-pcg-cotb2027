# Anotações de resultados

Registro dos testes, em ordem. Cada entrada: comando, configuração, números e o que concluir.
Dados brutos em `codigo/wfc_bench/results/`.

---

## Exp. 1 — CWFC × QWFC, ruído genérico (já feito antes)
Resumo completo em `codigo/wfc_bench/RESULTADOS.md`. Pontos principais:
- Circuito QWFC correto: distribuição exata = gêmeo clássico sequencial (TVD ≈ 1e-15).
- H1 precisa ser reformulada (QWFC ≠ distribuição-alvo; TVD exata 0,19 a 0,31).
- Ruído genérico (p2 = 1%, sem acoplamento), 3×3: válidos 0,35 (costa) e 0,16 (direcional).
- 3×3 já tem 244 CX com conectividade total.

---

## Exp. 2 — Backends IBM falsos (ruído calibrado + heavy-hex) — 09/11/2026

**Comando:** `python exp02.py --shots 2000` (Qiskit 2.6.2, Aer 0.18.2, qiskit-ibm-runtime 0.51.0, semente 2026,
`optimization_level=3`).
**Backends:** FakeTorino (Heron, porta nativa CZ) e FakeSherbrooke (Eagle, porta nativa ECR), ambos com o
modelo de ruído calibrado que vem no Qiskit e o mapa de acoplamento real (heavy-hex).
**O que mudou em relação ao Exp. 1:** o circuito agora é roteado no chip (SWAPs viram portas de 2 qubits) e o
ruído é o do backend (erro por porta, T1/T2, leitura), não um despolarizante genérico.

### Custo depois do roteamento (portas de 2 qubits)
| grid | qubits | Exp. 1 (CX, sem acoplamento) | Torino (CZ) | Sherbrooke (ECR) |
|---|---|---|---|---|
| 2×2 | 8 | 76 | 144–150 | 151–157 |
| 2×3 | 12 | 136 | 294–307 | 257–290 |
| 3×3 | 18 | 244 | 591–644 | 539–603 |

O roteamento no heavy-hex multiplica as portas de 2 qubits por ~2 (2×2) a ~2,5 (3×3).
Profundidade total em 3×3: ~1100–1170 (Torino) e ~1700–1790 (Sherbrooke).

### Checagem: o roteamento não altera a distribuição
Sem ruído, o circuito roteado dá as mesmas taxas de válidos do Exp. 1 (costa 1,00; direcional 0,94 / 0,85–0,86 /
0,82–0,83 em 2×2 / 2×3 / 3×3, contra 0,93 / 0,86 / 0,84 antes). Ou seja, as diferenças abaixo vêm do ruído.

### Taxa de mapas válidos com ruído do backend (IC 95% de Wilson, 2000 shots)
| grid | tileset | ideal | Torino | Sherbrooke | Exp. 1, p2 = 1% |
|---|---|---|---|---|---|
| 2×2 | costa | 1,00 | 0,72 [0,70–0,74] | 0,58 [0,55–0,60] | 0,73 |
| 2×3 | costa | 1,00 | 0,50 [0,48–0,52] | 0,30 [0,28–0,32] | 0,58 |
| 3×3 | costa | 1,00 | 0,21 [0,19–0,23] | 0,10 [0,09–0,11] | 0,35 |
| 2×2 | direcional | 0,94 | 0,56 [0,54–0,59] | 0,49 [0,46–0,51] | 0,59 |
| 2×3 | direcional | 0,85 | 0,32 [0,30–0,35] | 0,24 [0,23–0,26] | 0,36 |
| 3×3 | direcional | 0,83 | 0,08 [0,07–0,09] | 0,03 [0,02–0,03] | 0,16 |

### Diversidade (3×3, mapas válidos únicos em 2000 shots)
| tileset | ideal roteado | Torino | Sherbrooke |
|---|---|---|---|
| costa | 1129 | 366 | 193 |
| direcional | 487 | 127 | 49 |

### O que concluir
1. **H2 se confirma e piora no hardware realista:** em 3×3 a taxa de válidos fica entre 3% e 21%, abaixo do
   cenário mais pessimista do Exp. 1 (p2 = 1%). O ruído genérico sem acoplamento subestimava o problema.
2. **Heron (Torino) > Eagle (Sherbrooke)** em todos os casos, com intervalos que não se sobrepõem. Coerente com
   porta CZ de menor erro e circuito mais raso, mas é o modelo de ruído calibrado do Qiskit, não o chip de hoje.
3. **Grid viável para hardware real:** 2×2 (≈150 portas de 2 qubits) ainda dá 50–72% de válidos. 3×3 já é
   dominado por ruído. Isso dá o argumento para testar o HWFC (blocos 2×2 unidos classicamente).
4. Mesmo ruidoso, o QWFC 3×3 continua acima da ablação sem emaranhamento do Exp. 1 (costa 0,014; direcional
   0,002), então as correlações das regras ainda passam parcialmente pelo circuito.

---

## Lacunas e próximos testes
- [ ] **Hardware IBM real** (precisa de conta e token do IBM Quantum): rodar 2×2 e 2×3 em um Heron e comparar com
      a linha "Torino" acima. É o único teste que deixa de ser simulação.
- [ ] **HWFC**: blocos 2×2 no circuito, costurados classicamente, comparar com QWFC 3×3/4×4 (segunda parte de H3).
- [ ] Mitigação de erro de leitura (M3 ou matriz de confusão) para separar erro de leitura de erro de porta.
- [ ] Tileset de 8 peças (3 qubits por casa).
- [ ] Bootstrap para TVD e métricas de ERA (hoje só a taxa de válidos tem intervalo de confiança).
- [ ] Conferir no artigo de Heese a ordem de colapso e o tratamento de contradições.
- [ ] Roteiro de testes pessoal (`ROTEIRO_TESTES.md`, testes 1 a 6) para você rodar e entender o código.
