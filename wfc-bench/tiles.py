"""Conjuntos de peças (tilesets) e regras de adjacência para os experimentos.

Convenção: H[a, b] = 1 se a peça b pode ficar à DIREITA da peça a;
           V[a, b] = 1 se a peça b pode ficar ABAIXO da peça a.
"""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Tileset:
    name: str
    names: tuple
    weights: np.ndarray  # pesos (não normalizados) de cada peça
    H: np.ndarray        # compatibilidade horizontal (esquerda -> direita)
    V: np.ndarray        # compatibilidade vertical (cima -> baixo)

    @property
    def n(self):
        return len(self.names)


def costa():
    """Mar, Costa, Terra, Montanha. Regras simétricas e iguais nas duas direções:
    Mar-Costa-Terra-Montanha formam uma cadeia; só vizinhos na cadeia se tocam."""
    A = np.array([[1, 1, 0, 0],
                  [1, 1, 1, 0],
                  [0, 1, 1, 1],
                  [0, 0, 1, 1]], dtype=np.uint8)
    return Tileset("costa", ("Mar", "Costa", "Terra", "Montanha"),
                   np.array([1.0, 0.5, 1.0, 0.5]), A, A)


def direcional():
    """Tileset com regras diferentes na horizontal e na vertical.
    Encontrado por busca aleatória (semente 7) entre regras com 15 a 35%
    de contradição em 3x3. Escolhido de propósito para que a geração em ordem fixa (linha a linha)
    possa chegar a contradições, como no WFC real."""
    H = np.array([[1, 1, 1, 0],
                  [1, 1, 1, 0],
                  [0, 0, 1, 1],
                  [0, 1, 0, 1]], dtype=np.uint8)
    V = np.array([[0, 1, 1, 1],
                  [1, 0, 0, 1],
                  [0, 1, 1, 0],
                  [1, 1, 0, 0]], dtype=np.uint8)
    return Tileset("direcional", ("A", "B", "C", "D"),
                   np.array([1.0, 1.0, 1.0, 1.0]), H, V)


TILESETS = {"costa": costa, "direcional": direcional}


def costa8():
    """Cadeia de 8 peças (Abismo, Mar, Costa, Planície, Floresta, Colina, Montanha, Neve): só vizinhos na cadeia se tocam."""
    n = 8
    A = np.array([[1 if abs(i - j) <= 1 else 0 for j in range(n)] for i in range(n)], dtype=np.uint8)
    return Tileset("costa8", ("Abismo", "Mar", "Costa", "Planície", "Floresta", "Colina", "Montanha", "Neve"),
                   np.array([1.0, 1.0, 0.5, 1.0, 1.0, 0.5, 1.0, 0.5]), A, A)


def direcional8():
    """8 peças com regras diferentes na horizontal e na vertical: matrizes aleatórias com densidade 0,3
    (semente 11), escolhidas para dar contradições em ordem fixa (ideal: 82% válidos em 2x2, 74% em 2x3)."""
    rng = np.random.default_rng(11)
    H = (rng.random((8, 8)) < 0.3).astype(np.uint8); V = (rng.random((8, 8)) < 0.3).astype(np.uint8)
    return Tileset("direcional8", tuple("ABCDEFGH"), np.ones(8), H, V)


TILESETS["costa8"] = costa8
TILESETS["direcional8"] = direcional8


def dungeon8():
    """Dungeon estilo Minecraft, 8 peças: Rocha, Parede, Chão, Baú, Água, Lava, Minério, Ponte.
    Regras de vizinhança: lava só ao lado de rocha ou lava; minério só em rocha ou parede; baú fica no chão ou junto à parede;
    ponte só liga chão e água. Verticalmente é mais restrito (baú só em cima/baixo de chão; ponte só com água ou ponte;
    chão não encosta em água), como regras diferentes por direção no WFC real."""
    nm = ("Rocha", "Parede", "Chão", "Baú", "Água", "Lava", "Minério", "Ponte")
    ix = {n: i for i, n in enumerate(nm)}
    S = {"Rocha": ["Rocha", "Parede", "Minério", "Lava"], "Parede": ["Rocha", "Parede", "Chão", "Baú", "Minério"],
         "Chão": ["Parede", "Chão", "Baú", "Água", "Ponte"], "Baú": ["Parede", "Chão"], "Água": ["Chão", "Água", "Ponte"],
         "Lava": ["Rocha", "Lava"], "Minério": ["Rocha", "Parede"], "Ponte": ["Chão", "Água", "Ponte"]}
    H = np.zeros((8, 8), dtype=np.uint8)
    for a, l in S.items():
        for b in l: H[ix[a], ix[b]] = 1
    V = H.copy()
    for a, b in (("Baú", "Parede"), ("Ponte", "Chão"), ("Chão", "Água"), ("Minério", "Rocha")):
        V[ix[a], ix[b]] = 0; V[ix[b], ix[a]] = 0
    return Tileset("dungeon8", nm, np.array([1.0, 1.0, 2.0, 0.3, 0.7, 0.4, 0.3, 0.3]), H, V)


TILESETS["dungeon8"] = dungeon8
