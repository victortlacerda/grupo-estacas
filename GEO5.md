# Anotações sobre o módulo Pile Group do GEO5 2024

Tudo aqui saiu de relatórios do próprio GEO5, com a configuração Brasil.

## Método das molas

- Cada estaca tem 10 barras. kh e kv são lidos no meio da barra, com z a partir da cabeça da estaca.
- kh age distribuído na largura d. kv vezes π·d·L da barra vai para o nó inferior.
- Fatores pela posição da estaca: canto 1,00 kh e 0,75 kv; borda 0,50 e 0,50; interna 0,25 e 0,10. A mola da base kp não muda.
- Têm estaca de canto o bloco retangular e a forma geral (vértices da envoltória convexa das estacas). No círculo e no polígono, todas as do contorno são de borda.
- Na forma geral, o bloco é a envoltória das estacas afastada de o + d/2. Canto com menos de 50° sai aparado.
- Na forma geral o sinal de y se inverte: Mx positivo comprime as estacas de y positivo, ao contrário das outras formas. Conferido com o bloco em L.
- Na forma geral, o recalque máximo do relatório (12,6 mm) não é o do canto do bloco (14,6 mm). Ponto de medida desconhecido.
- A rotação máxima é a resultante de φx e φy; φz fica de fora.
- As forças horizontais agem no topo do bloco. O eixo y da planta aponta para baixo, e Mx positivo comprime as estacas de y negativo.
- Recalque, deslocamento e rotação máximos são dos cantos do bloco, só com cargas de serviço.
- Rigidez à torção na cabeça: 0,092 do fator de kh vezes G·Jp/l. É um valor ajustado aos relatórios; a origem não aparece na ajuda.
- Dimensioning: em cada carga, de projeto ou de serviço, o maior momento do grupo vai com a maior e com a menor força normal do grupo. NRd e MRd têm a mesma excentricidade.
- Cortante: bw = 0,88 d e altura útil 0,80 d.

## Solução analítica

- kdc limita a tensão só no atrito lateral. A ponta usa a tensão efetiva total na cota da ponta.
- Vd é a maior de todas as cargas, de projeto ou de serviço, com o peso do bloco.
- Solo não drenado: o atrito do bloco de terra é contado desde o terreno original.
- Ryu = n·Rs / (1 − β). Depois disso a carga cresce com a rigidez da base. O valor de sy no relatório vem cortado na primeira casa.
- Eb/Es de Cb usa o módulo de deformabilidade das camadas (Eoed e ν), e não a coluna Es do quadro Settlement.

## Automação

- As camadas entram pelo Sheeting Check: Import do XML, Copy data, e Paste data no Pile Group. A água é preenchida na tela.
- Menu Input, posição dos quadros. Analítica: Settings 2, Structure 3, Geometry 4, Material 5, Load 6, Soils 8, Water 10. Molas: Water 7, Vertical springs 8, Hor. modulus 9.
- Menu Analysis. Analítica: Vertical cap. 1, Settlement 2. Molas: Analysis 2, Dimensioning 3.
- O botão "Edit No. k" dos solos não tem janela própria: clica-se na barra, em (180; 11).
- A janela do solo tem uma caixa Search no painel de desenho; só a coluna da esquerda é preenchida.
- Os seis apps de GEO5 dividem a tela: `C:\Users\User\geo5_testes\GEO5_EM_USO.lock`.

## Recalque em solo não drenado (conferido com 11 relatórios)

- A sapata equivalente tem o contorno externo das estacas (de face a face), e não o tamanho do bloco.
- Zona de influência h: tensão sob o centro, com κ1, até 10 % de σor. Diferença de até 0,3 %.
- Recalque: tensão no ponto característico (0,37 B; 0,37 L), em subcamadas de 10 cm com a tensão na base de cada uma. Diferença de até 1,4 %. A regra das subcamadas foi deduzida dos relatórios, porque a ajuda do GEO5 não a descreve.

## Recalque em solo drenado (conferido com 14 casos)

- β0 e I0 de `grupo/poulos.py` foram tirados do próprio GEO5, com l/d = 5; 7,5; 10; 12,5; 15; 20; 25; 30; 40 e 50 e rigidez K = 1610. Abaixo de l/d = 5 não houve conferência.
- Ck, Rk, Cb, Cν e Rν continuam lidos das figuras. A resistência no recalque máximo fica até 3 % acima do GEO5.
- O GEO5 corta sy na primeira casa decimal.
- O quadro Settlement às vezes abre com o resultado por cima da tabela Modulus Es, e o que se digita se perde. Sair para o Vertical cap. e voltar arruma. A conferência do relatório compara os Es lidos com os do caso.
