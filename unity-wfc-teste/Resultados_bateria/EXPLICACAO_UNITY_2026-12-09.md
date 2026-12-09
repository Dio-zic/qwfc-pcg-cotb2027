# A parte do Unity: o que é, como funciona e por que foi usada

Este texto descreve o projeto `unity-wfc-teste`, aberto no Unity 6000.5.3f1. Tudo foi conferido no código: `Assets/WFC/WfcCore.cs`, `WfcWorld.cs` e `Editor/WfcBateria.cs`.

## 1. Para que serve o Unity no trabalho

A parte quântica do artigo (Qiskit, simuladores e chips IBM) só consegue rodar mapas muito pequenos, de 2×2 a 4×4. Isso basta para medir o circuito, mas não mostra como seria um mapa de jogo de verdade. O Unity cumpre três papéis:

1. **Escala.** Ele gera mapas de 12×12 a 96×96 com 13 peças. É impossível rodar isso num chip hoje. Com 13 peças, cada casa precisa de ⌈log₂13⌉ = 4 qubits. Um mapa 26×26 precisaria de 26 × 26 × 4 = **2.704 qubits**, e um 96×96 precisaria de **36.864**. Os chips usados têm 156 qubits, e com muito ruído.
2. **Visualização.** Ele mostra, num mundo 3D de jogo, a diferença entre os dois métodos. Os erros da ordem fixa aparecem como cones vermelhos sobre as casas que quebram regras.
3. **Bateria de testes.** Ele mede, com milhares de mundos, a taxa de mundos válidos e o tempo de cada método e de cada ordem de colapso.

**Ponto importante, que precisa estar claro no artigo:** o Unity **não roda circuito quântico**. Ele roda o **gerador clássico de ordem fixa**, que sorteia exatamente a mesma distribuição de mapas que o circuito QWFC ideal. No próprio artigo isso já foi medido no simulador ideal: a diferença entre as duas distribuições (TVD) foi da ordem de 10⁻¹⁵, ou seja, zero na prática. É por isso que, no Unity, "ordem fixa" e "QWFC ideal" são a mesma coisa. Essa versão representa o **melhor caso** do QWFC, sem nenhum ruído de hardware. Em um chip real, o resultado seria pior.

## 2. Por que o Unity (justificativas)

- **É o motor de jogos que a área usa.** A geração procedural de conteúdo, e o WFC em particular, foram criados para jogos. Testar o método num motor de jogos mostra o resultado no ambiente em que ele seria usado de verdade, e não só como uma tabela de números.
- **O núcleo do algoritmo não depende do Unity.** `WfcCore.cs` é C# puro: não usa nenhuma classe do Unity. O Unity só desenha o resultado. Isso traz duas vantagens:
  1. o mesmo código pôde ser rodado fora do editor (no Mono) para medir tempos;
  2. qualquer pessoa pode reaproveitar o gerador em outro motor.
- **Reprodutível.** Todo sorteio usa um gerador pseudoaleatório próprio e determinístico (mulberry32). A mesma paisagem, o mesmo método, o mesmo tamanho e a mesma semente geram sempre o mesmo mundo, em qualquer computador. Foi por isso que deu para conferir, casa por casa, que a bateria gera mundos idênticos aos do projeto.
- **Sem arquivos externos.** O terreno, as árvores, as flores, as pedras e a água são malhas criadas por código. Não há modelos, texturas nem prefabs para baixar. Basta abrir o projeto e apertar Play numa cena vazia que o mundo aparece sozinho (classe `WfcBootstrap`). Isso facilita repetir o experimento.
- **Automação.** O editor do Unity permite rodar scripts sem ninguém clicar. Assim as 18 capturas foram tiradas sempre do mesmo jeito: mesma câmera, mesma resolução e semente 1 (menu *WFC > Capturar previews reais*).
- **Gratuito para uso pessoal e acadêmico, e funciona em Linux e Windows.**

Uma forma curta de dizer isso no artigo:
> "Usamos o Unity, motor de jogos amplamente usado na indústria, como ambiente de demonstração em escala de jogo. O gerador foi escrito em C# independente do motor, com sorteios determinísticos, e o Unity é usado apenas para montar e exibir o mundo 3D e para automatizar as capturas e a bateria de testes."

## 3. Como um mapa é gerado, passo a passo

### 3.1 As peças e as regras de vizinhança
Há **13 peças**. Cada uma tem um tipo, uma altura em blocos, um peso base e uma "altitude preferida" entre 0 (lago) e 1 (pico nevado):

| # | Peça | Tipo | Altitude preferida |
|---|---|---|---|
| 0 | Água | água | 0 |
| 1 | Areia | areia | 0,12 |
| 2–4 | Grama, Grama alta, Colina | grama | 0,30 / 0,40 / 0,55 |
| 5–6 | Árvore, Árvore na colina | árvore | 0,30 / 0,45 |
| 7 | Flores | flor | 0,30 |
| 8–10 | Pedra, Pedra alta, Pico | pedra | 0,60 / 0,72 / 0,80 |
| 11–12 | Neve, Neve alta | neve | 0,90 / 1,0 |

Uma tabela diz que peça pode ficar ao lado de qual. A regra vale nos dois sentidos: se A pode ficar ao lado de B, então B pode ficar ao lado de A. Ela segue a lógica de um relevo: água só encosta em areia, areia só encosta em grama, grama encosta em colina, colina encosta em pedra, pedra encosta em neve. Assim, a água nunca fica ao lado da neve sem uma transição entre elas. Um mundo é **válido** quando nenhum par de casas vizinhas (lado a lado ou uma acima da outra) quebra essa tabela.

### 3.2 A forma da paisagem (vale para todos os métodos)
Antes de qualquer sorteio, cada casa recebe um **peso para cada peça**. Isso é feito em três etapas:
1. **Ruído suave.** São somadas três grades de números aleatórios, em escalas 3, 6 e 12, com pesos 0,6, 0,3 e 0,1, e o resultado é interpolado suavemente. Isso cria morros e vales naturais, e não uma estática de TV.
2. **Forma da paisagem.** É somada uma curva que depende da distância ao centro. Na Ilha, o centro sobe e as bordas descem. Na Montanha há um pico no meio. No Vale há uma depressão no meio, onde fica o lago. Floresta e Campo não têm forma: eles só mudam os pesos das árvores e das flores.
3. **Peso da peça.** O peso é o peso base da peça × o ajuste da paisagem × uma curva em sino. Essa curva é máxima quando a altitude da casa é igual à altitude preferida da peça. Na prática, uma casa "alta" tende a virar pedra ou neve, e uma casa "baixa" tende a virar água ou areia.

Algumas paisagens também têm **casas obrigatórias**. Na Ilha, a borda tem que ser água. Na Montanha, a borda tem que ser grama e o centro tem que ser neve alta.

**Os dois métodos usam exatamente os mesmos pesos, as mesmas regras e as mesmas casas obrigatórias.** A única diferença é a forma de preencher a grade. Isso garante uma comparação justa.

### 3.3 Método 1: WFC clássico (menor entropia + propagação)
1. No começo, cada casa pode ser qualquer peça permitida.
2. **Propagação inicial:** as casas obrigatórias já cortam opções das vizinhas, e esse corte se espalha pelo mapa.
3. A cada passo, escolhe-se a casa com **menor entropia**, isto é, a casa mais "decidida". A entropia é calculada com a fórmula de Shannon sobre os pesos das peças que ainda servem.
4. Sorteia-se uma peça para essa casa, de acordo com os pesos.
5. **Propaga-se:** tiram-se das vizinhas as peças que ficaram proibidas, e se alguma vizinha mudou, as vizinhas dela também são conferidas. É uma onda de consequências.
6. Se alguma casa ficar sem nenhuma opção (contradição), o mundo é recomeçado, até 400 vezes.

Resultado: o mundo sai **sempre válido**, porque cada casa "sabe" o que as outras já exigem, inclusive as que ainda não foram decididas.

### 3.4 Método 2: ordem fixa (equivalente ao QWFC ideal)
1. Percorre a grade linha por linha, da esquerda para a direita.
2. Para cada casa, olha **só** a vizinha da esquerda e a vizinha de cima, que já estão decididas, e sorteia entre as peças compatíveis com as duas.
3. Não há propagação nem recomeço. Se nenhuma peça for compatível com as duas vizinhas, sorteia-se entre as peças permitidas para aquela casa, e a regra é quebrada.

É exatamente isso que o circuito quântico faz. Cada casa é um grupo de qubits, e as portas controladas ligam a casa só às vizinhas já preparadas antes dela. É simples e rápido, mas não enxerga o que está à frente. Quando a casa da direita ou de baixo já é obrigada a ser de um tipo (a água da borda da Ilha, a neve do topo da Montanha), ele pode escolher uma peça que não combina e quebrar a regra.

### 3.5 Conferência de validade
Depois de gerar o mundo, um verificador olha todos os pares de vizinhas e marca as casas que quebram a tabela. No mundo 3D, cada casa marcada ganha um **cone vermelho**.

### 3.6 Como o mundo 3D é montado
- Cada casa vira um pedaço de terreno com a altura da peça. A altura de cada canto é a média das casas em volta, para os morros ficarem suaves.
- Os triângulos têm sombreamento chapado, no estilo *low poly*. A cor depende do tipo de peça, com pequenas variações de tom para não ficar repetitivo.
- As árvores redondas (peça Árvore) e os pinheiros (peça Árvore na colina), as flores e os pedregulhos são formas simples criadas por código, com posição e tamanho levemente variados.
- A água é um plano azul um pouco abaixo da areia. As laterais e a base em terra dão ao mundo cara de peça de maquete (diorama).
- Os triângulos de mesma cor são juntados numa malha só, o que deixa o desenho leve.
- Há uma câmera que gira em volta do mapa e um menu (botão "Opções") para trocar a paisagem, o método, o tamanho (12 a 40) e a semente, e para medir 100 mundos de uma vez.

## 4. Como foram feitos os testes
- **Capturas:** 18 imagens da Game view inteira (1102×584 px), com a mesma câmera e semente 1:
  - as 5 paisagens em 26×26, com os 2 métodos;
  - a Ilha e a Montanha também em 12×12 e 40×40, com os 2 métodos.
- **Bateria:** 8 paisagens × 4 ordens de colapso × 5 tamanhos (12, 26, 40, 64 e 96) = 160 configurações e 20.864 mundos.
  - Foram 200 sementes por configuração até 40×40, 40 sementes em 64×64 e 12 sementes em 96×96.
  - As duas ordens extras, varredura e aleatória, são iguais ao clássico, com propagação e recomeço, e só mudam a escolha da próxima casa. Elas servem para separar o efeito da propagação do efeito da escolha por menor entropia.

**Principal resultado:** as três ordens com propagação deram 100% de mundos válidos, sem nenhum recomeço. A ordem fixa falha nas paisagens que têm casas obrigatórias: Ilha, Montanha, Arquipélago e Cordilheira. Ou seja, **o que garante mapas válidos é a propagação**, e é justamente o que o QWFC não tem.

## 5. Limitações que precisam ser ditas no artigo
1. O Unity simula o QWFC **ideal**, sem ruído. Ele mostra o melhor caso possível do QWFC, não o resultado de um chip.
2. Os tempos foram medidos com o mesmo C#, rodando no Mono fora do editor. Num teste de controle dentro do Unity, os tempos foram praticamente iguais: 137 ms no Unity contra 143 ms no Mono.
3. O WFC clássico ficou lento em mapas grandes (4,6 s em 96×96) **por causa da implementação**. Para achar a casa de menor entropia, o código varre o mapa inteiro a cada passo. Não se deve usar esse tempo para dizer que o WFC clássico é lento por natureza: com uma fila de prioridade, esse tempo cairia muito.
4. Em 12×12, a regra da borda obrigatória da Ilha, do Arquipélago e da Cordilheira não chega a ser aplicada, porque a casa mais externa fica a 0,458 e a regra exige mais de 0,47. Por isso a ordem fixa dá 100% nesse tamanho.
5. Arquipélago, Cordilheira e Litoral existem só na bateria. O menu do Unity tem só as 5 paisagens originais.
