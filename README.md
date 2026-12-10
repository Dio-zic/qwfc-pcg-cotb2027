# WFC clássico, quântico e híbrido para geração procedural de mapas

Código, dados e figuras do artigo *Geração Procedural de Mapas por Wave Function Collapse: Versões Clássica, Quântica e Híbrida, do Simulador a Chips IBM Reais* (submissão ao Computer on the Beach 2027).

Inventário dos experimentos, jobs, regras das peças e detalhes de reprodução: [REPRODUCAO.md](REPRODUCAO.md).

## Pastas

| Pasta | Conteúdo |
|---|---|
| `wfc-bench/` | Experimentos em Python e Qiskit: WFC clássico (sequencial, com reinício e com retrocesso), QWFC, ablação sem portas controladas, QWFC podado e HWFC. Os resultados ficam em `results/`. |
| `unity-wfc-teste/` | Protótipo em Unity 6 (6000.5.3f1). O núcleo do gerador em C# fica em `Assets/WFC/WfcCore.cs`, o desenho do mundo 3D em `WfcWorld.cs`, e a bateria de testes e as capturas em `Assets/WFC/Editor/`. |
| `unity-wfc-teste/Resultados_bateria/` | CSVs e relatórios da bateria (rodadas de 09/12/2026), a ficha do computador e a explicação do protótipo. |
| `unity-wfc-teste/Previews_reais/` | As 18 capturas da tela de jogo do Unity. |
| `relatorio_unity/` | O relatório anterior do simulador em Unity. |
| `artigo/` | O LaTeX do artigo (versão final e versão anônima) e as figuras. |

## Como reproduzir

**Python:**

```bash
pip install qiskit qiskit-aer qiskit-ibm-runtime numpy scipy matplotlib
cd wfc-bench && python exp01.py --rapido
```

Os experimentos em chip real precisam de uma conta IBM Quantum salva localmente. Nenhuma credencial está neste repositório.

**Unity:** abra `unity-wfc-teste/` no Unity 6000.5.3f1 e aperte Play numa cena vazia. A bateria pode rodar fora do editor com Mono: compile `WfcCore.cs` e `Editor/WfcBateria.cs` com `-define:UNITY_EDITOR`, junto com um stub de `UnityEngine.Debug` e de `UnityEngine.Application`.

Todos os sorteios usam sementes fixas, então os resultados são reproduzíveis.
