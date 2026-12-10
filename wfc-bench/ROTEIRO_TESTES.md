# Roteiro de testes para você rodar

Antes de tudo, sempre:
```bash
cd ~/wfc_bench && source .venv/bin/activate
```

## Teste 1 — Ver um mapa sendo gerado (5 min)
Abra o Python (`python`) e rode:
```python
import numpy as np
from tiles import costa
import cwfc, qwfc
from qiskit import transpile
from qiskit_aer import AerSimulator

ts = costa()
rng = np.random.default_rng()

g, info = cwfc.wfc(ts, 3, 3, rng, backtrack=True)   # clássico
print([[ts.names[t] for t in linha] for linha in g])

qc = qwfc.build_circuit(ts, 3, 3)                    # quântico
print(qc.num_qubits, "qubits")
sim = AerSimulator()
counts = sim.run(transpile(qc, sim), shots=1).result().get_counts()
bits = list(counts)[0]
print([[ts.names[t] for t in linha] for linha in qwfc.bitstring_to_grid(bits, 3, 3)])
```
O `transpile` é obrigatório: ele traduz as rotações controladas para portas que o simulador conhece.
O que observar: os dois geram mapas em que Mar nunca encosta em Terra. Rode várias vezes.

## Teste 2 — Desenhar o circuito (5 min)
```python
qc = qwfc.build_circuit(ts, 2, 2)
print(qc.draw())            # ou qc.draw("mpl") e salvar com .savefig("circuito.png")
```
O que observar: a primeira casa usa Ry simples; as outras usam rotações controladas pelos qubits dos vizinhos.

## Teste 3 — Rodar o experimento rápido (~2 min)
```bash
python exp01.py --rapido --amostras 300 --shots-ruido 50
```
Abra `results/exp01.csv` (LibreOffice) e as figuras em `results/`.
O que observar: coluna `taxa_validos` do QWFC caindo quando o ruído (p2) aumenta.

## Teste 4 — Mexer no ruído (você escolhe os valores)
```bash
python exp01.py --rapido --amostras 300 --shots-ruido 100 --ruido 0.0005 0.002 0.02
```
Pergunta para responder: a partir de qual p2 menos da metade dos mapas 3×3 sai válida?

## Teste 5 — Mudar os pesos das peças
Em `tiles.py`, na função `costa()`, troque `np.array([1.0, 0.5, 1.0, 0.5])` por, por exemplo,
`np.array([3.0, 0.5, 1.0, 0.5])` (mais mar). Rode o Teste 3 de novo.
Pergunta: o histograma de densidade em `fig_era_3x3.png` se desloca para a esquerda?

## Teste 6 — Criar o seu próprio tileset
Copie a função `costa()` em `tiles.py`, mude as matrizes `H` e `V` (1 = pode ficar ao lado/abaixo)
e registre no dicionário `TILESETS`. Para usar no experimento, troque a lista
`for tsname in ["costa", "direcional"]` em `exp01.py`.
Pergunta: o seu tileset gera contradições no QWFC ideal (taxa_validos < 1)?

## Como registrar
Para cada teste, anote: comando, parâmetros, taxa de válidos, tempo e uma observação.
Mande no chat do projeto que eu comparo com os meus números.
