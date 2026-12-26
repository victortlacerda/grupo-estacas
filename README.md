# Grupo de estacas (GEO5 Pile Group)

Programa que calcula um grupo de estacas ligadas por bloco rígido, lança o mesmo caso no GEO5 2024 (módulo Pile Group), compara os dois resultados e escreve a memória de cálculo em PDF e Word.

## Como usar

1. Abra `PROGRAMA_GEO5.bat`. A tela abre no navegador (porta 8830). Deixe a janela preta aberta.
2. Escolha um exemplo ou preencha as abas: Análise, Bloco e estacas, Solo e água, Cargas, Molas, Armadura.
3. As medidas em verde podem ser digitadas direto no desenho.
4. Na aba Calcular, rode o cálculo com ou sem o GEO5. Com o GEO5, não use o teclado nem o mouse até o fim.

Pela linha de comando:

```
python programa_geo5.py --caso exemplos/1_molas.json
python programa_geo5.py --caso exemplos/1_molas.json --sem-geo5
```

Os resultados ficam em `resultados/`, uma pasta por rodada, com a memória, as figuras, o relatório e o projeto do GEO5.

Instalação: Python 3.12 e `pip install -r requirements.txt`. O GEO5 2024 fica, por padrão, em `Desktop\GEO5 2024 EN`; outra pasta vai em `--geo5`.

## O que o programa calcula

| Análise | Resultado |
| --- | --- |
| Método das molas (spring method) | deslocamentos do bloco, N, M e V em cada estaca, armadura pela NBR 6118 |
| Solução analítica, solo drenado | capacidade pela NAVFAC DM 7.2 com eficiência do grupo, curva carga-recalque de Poulos |
| Solução analítica, solo não drenado | capacidade do bloco de terra pela UFC 3-220-01A, recalque da sapata equivalente |

Formas do bloco: retangular, circular, elíptica, polígono regular e geral, por pontos.

## Otimizador

A aba Otimizador é opcional e fica em arquivos separados (`grupo/otimizador.py` e `interface/otimizador.js`). O resto do programa não depende dela.

1. Informe a faixa das medidas a variar: mínimo, máximo e passo, ou uma lista como `0,6; 0,8; 1`. Medida em branco fica como está. No bloco retangular variam nx, ny, os espaçamentos, d, l e t. No circular, n, o espaçamento, d, l e t. Nas outras formas, só d, l e t.
2. No método das molas, escolha como verificar a capacidade do solo: drenado, não drenado ou não verificar. O método das molas sozinho não faz essa verificação.
3. Informe, se quiser, limites de recalque, deslocamento, rotação e tensão no concreto, as medidas do pilar (bloco rígido) e preços unitários.

A busca usa o cálculo manual em todas as combinações, até 20.000, e não abre o GEO5. O resultado compara três opções com o caso atual:

| Opção | Critério |
| --- | --- |
| Econômica | menor custo, ou menor volume de concreto quando não há preços |
| Conservadora | menor utilização, considerando a verificação mais apertada |
| Equilibrada | a mais próxima do ponto que teria o menor consumo e a menor utilização juntos, com os dois eixos levados à escala de 0 a 1 |

A utilização é a solicitação dividida pelo limite, e a folga é o que falta para 1,00. As três saem das opções que nenhuma outra supera ao mesmo tempo em consumo e em utilização, e dependem das faixas informadas. A tabela traz todas elas, com a folga de cada verificação. O caso só muda em Aplicar ao caso, e Voltar ao caso anterior desfaz.

Em solo não drenado, a busca exige também a soma das estacas isoladas. A fórmula do bloco de terra sozinha levaria a poucas estacas muito afastadas. A armadura do bloco não é calculada e não entra no consumo, e o arrancamento de estaca tracionada não é verificado.

## Limites

- O bloco é rígido e as estacas são verticais, circulares e iguais.
- O GEO5 recusa estaca a menos de 1,5d ou a mais de 6d da vizinha. O programa avisa e segue só com o cálculo manual.
- A solução analítica usa só a carga vertical.
- A configuração Brasil do GEO5 traz a eficiência de La Barré e fator de segurança 2,00. Com outra eficiência, a capacidade do grupo não entra na comparação.
- No bloco de forma geral, o recalque e o deslocamento horizontal máximos do GEO5 são medidos em um ponto que o relatório dele não informa. Por isso eles aparecem como nota, fora da comparação. Os esforços nas estacas são comparados normalmente.
- O recalque em solo drenado foi conferido para estacas com comprimento de 5 a 50 diâmetros.
- A opção de microestacas (spring method, micropiles) não foi incluída.

## Testes

`python -m pytest -q` compara o cálculo com os relatórios do GEO5 guardados em `testes/relatorios`.
O que se aprendeu sobre o módulo está em `GEO5.md`.
