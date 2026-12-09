# wfc_bench — CWFC × QWFC em grids pequenos

Código dos experimentos do artigo "Geração Procedural Clássica vs. Quântica".

## Estrutura

| Arquivo | Conteúdo |
|---|---|
| `tiles.py` | Tilesets de 4 peças (2 qubits por casa): `costa` (Mar/Costa/Terra/Montanha, regras simétricas) e `direcional` (regras diferentes na horizontal e vertical, gera contradições) |
| `core.py` | Validação de mapas, distribuição condicional local, distribuições exatas (alvo e QWFC), TVD, métricas de ERA |
| `cwfc.py` | WFC clássico: `sequential` (gêmeo clássico do QWFC), `wfc(backtrack=False)` (Gumin, reinicia em contradição) e `wfc(backtrack=True)` (Karth & Smith) |
| `qwfc.py` | Circuito QWFC em Qiskit com rotações Ry uniformemente controladas (`UCRYGate`) pelos vizinhos da esquerda e de cima; ablação sem emaranhamento |
| `exp01.py` | Experimento 1 (H1, H2, ablação) |
| `results/` | CSV/JSON e figuras |

## Como rodar

```bash
pip install qiskit qiskit-aer numpy scipy matplotlib
python exp01.py --rapido --amostras 300 --shots-ruido 50   # teste rápido (~2 min)
python exp01.py                                             # completo (~15-20 min)
```

## Decisões de implementação (conferir com Heese, 2024)

- Ordem de colapso fixa, linha a linha; cada casa depende só dos vizinhos já decididos (esquerda e cima).
- Probabilidade de cada peça permitida ∝ peso. Se nenhuma peça é permitida (contradição), a casa recebe
  distribuição uniforme e o mapa sai inválido.
- Ruído: modelo despolarizante genérico (p1 = p2/10, leitura = p2), conectividade total (sem mapa de acoplamento
  heavy-hex). Próximo passo: usar o modelo de ruído e o acoplamento de um backend IBM falso.
- Tempos de simulação NÃO são tempo de QPU; estão separados em construção, transpilação e simulação.
