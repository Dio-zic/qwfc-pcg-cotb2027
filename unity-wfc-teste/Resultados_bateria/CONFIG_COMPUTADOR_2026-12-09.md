# Computador onde foram medidos o Unity e a bateria (09/12/2026)

Esta lista tem só dados de hardware e software. Nenhum dado pessoal foi incluído.

## Hardware
- **CPU:** Intel Core i5-13450HX (13ª geração), 10 núcleos (6 de desempenho + 4 de eficiência), 16 threads, até 4,6 GHz
- **RAM:** 32 GB (o sistema mostra 31 GiB utilizáveis)
- **GPU:** NVIDIA GeForce RTX 3050 6 GB Laptop GPU, driver 595.104.02. A GPU só desenha a cena do Unity e não entra na geração dos mapas.

## Software
- **Sistema operacional:** Pop!_OS 24.04 LTS, kernel Linux 7.1.5-76070105-generic
- **Unity:** 6000.5.3f1 (Unity 6), usado no protótipo e nas 18 capturas
- **Bateria de tempos:** o mesmo código C# do projeto (`WfcBateria.cs` + `WfcCore.cs`), compilado com o `mcs` e executado no Mono 6.8.0.105 (amd64, sem LLVM), fora do editor
- **Threads:** a bateria usou **1 thread**: os mundos são gerados um após o outro, e o código não tem paralelismo (nenhum `Parallel`, `Task` ou `Thread`)

## Observações
- Enquanto a bateria rodava, o editor do Unity estava aberto, por causa das capturas. Num teste de controle, o tempo dentro do Unity foi praticamente igual ao do Mono: 137 ms contra 143 ms (vale, menor entropia, 40×40).
- A parte clássica dos experimentos em Python, citada no artigo, rodou em outra máquina: um servidor em nuvem com Intel Xeon a 2,3 GHz, 4 vCPUs e 15 GB de RAM.

## Frase para o artigo
"Os tempos do protótipo em Unity foram medidos em um notebook com Intel Core i5-13450HX (10 núcleos, 16 threads, até 4,6 GHz), 32 GB de RAM e GPU NVIDIA RTX 3050 de 6 GB, com Pop!_OS 24.04 (Linux 7.1). O Unity usado foi o 6000.5.3f1. A bateria rodou no Mono 6.8, com uma única thread."
