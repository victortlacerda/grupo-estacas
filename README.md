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
