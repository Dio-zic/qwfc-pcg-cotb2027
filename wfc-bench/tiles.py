# Tilesets usados nos experimentos.
# H[a, b] = 1 -> peça b pode ficar à direita de a
# V[a, b] = 1 -> peça b pode ficar abaixo de a
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Tileset:
    name: str
    names: tuple
    weights: np.ndarray  # pesos, não precisam somar 1
    H: np.ndarray
    V: np.ndarray

    @property
    def n(self):
        return len(self.names)


def costa():
    # Mar-Costa-Terra-Montanha em cadeia, só vizinhos na cadeia se tocam.
    # Mesma regra na horizontal e na vertical.
    A = np.array([[1, 1, 0, 0],
                  [1, 1, 1, 0],
                  [0, 1, 1, 1],
                  [0, 0, 1, 1]], dtype=np.uint8)
    return Tileset("costa", ("Mar", "Costa", "Terra", "Montanha"),
                   np.array([1.0, 0.5, 1.0, 0.5]), A, A)


def direcional():
    # Regras diferentes em H e V, para a geração linha a linha poder travar
    # (contradição). Escolhido por busca aleatória com semente 7, entre regras
    # com 15 a 35% de contradição em 3x3.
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
