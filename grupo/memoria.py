"""Memória de cálculo do grupo de estacas (ABNT): dados, critérios, passo a passo e conferência no GEO5."""
from __future__ import annotations

import math
import time
from pathlib import Path


from .calculo import atende, br
from .documento import Documento, para_docx, para_html, para_latex, para_pdf
from .molas import N_BARRAS, RED_H, RED_T, RED_V

REFS = {
    "6118": "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6118**: projeto de estruturas de concreto. Rio de Janeiro: ABNT, 2023.",
    "6122": "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6122**: projeto e execução de fundações. Rio de Janeiro: ABNT, 2022.",
    "bowles": "BOWLES, J. E. **Foundation analysis and design**. 5. ed. New York: McGraw-Hill, 1997.",
    "csn": "ČESKÝ NORMALIZAČNÍ INSTITUT. **ČSN 73 1002**: pile foundations. Praha, 1987.",
    "fine": "FINE SPOL. S R. O. **GEO5 2024**: online help. Praha: Fine, 2024. Disponível em: https://www.finesoftware.eu/help/geo5/en/.",
    "matlock": "MATLOCK, H.; REESE, L. C. Generalized solutions for laterally loaded piles. **Journal of the Soil Mechanics and Foundations Division**, v. 86, n. 5, p. 63-91, 1960.",
    "navfac": "NAVAL FACILITIES ENGINEERING COMMAND. **DM 7.2**: foundations and earth structures. Alexandria: U.S. Department of the Navy, 1984.",
    "poulos": "POULOS, H. G.; DAVIS, E. H. **Pile foundation analysis and design**. New York: John Wiley and Sons, 1980.",
    "ufc": "UNITED STATES. Department of Defense. **UFC 3-220-01A**: design of deep foundations. Washington, D.C., 1997.",
    "venka": "VENKATRAMAIAH, C. **Geotechnical engineering**. 2. ed. New Delhi: New Age International, 1995.",
    "vesic": "VESIĆ, A. S. Bending of beams resting on isotropic elastic solid. **Journal of the Engineering Mechanics Division**, v. 87, n. 2, p. 35-53, 1961.",
}
ANALISE = {"molas": "método das molas (spring method)", "nao_coesivo": "solução analítica para solo drenado (analytical solution, cohesionless soil)",
           "coesivo": "solução analítica para solo não drenado (analytical solution, cohesive soil)"}
CONTORNO = {"flutuante": "estacas flutuantes, com molas verticais informadas (floating piles)", "apoiada": "estacas apoiadas em rocha (piles rested on rock subgrade)",
            "engastada": "estacas engastadas em rocha (piles fixed into the rock subgrade)"}
KH = {"input": ("informado por profundidade", None), "linear": ("linear, com o parâmetro k de Bowles", r"k_h=k\left(0{,}308+1{,}584\,\frac{d}{l}\right)\frac{z}{r\,l},\quad r=d+2\,d\,\tan\beta"),
      "constant": ("constante por camada", r"k_h=\frac{3\,E_{def}}{2\,r},\quad r=d+2\,d\,\tan\beta"),
      "csn": ("ČSN 73 1004", r"k_h=\frac{2\,E_{def}}{3\,d}\;\mathrm{(solo\;coesivo)},\quad k_h=n_h\,\frac{z}{d}\;\mathrm{(solo\;granular)}"),
      "matlock": ("Matlock e Reese", r"k_h=n_h\,\frac{z}{d}"), "vesic": ("Vesić", r"k_h=\frac{0{,}65}{d}\,\left(\frac{E_s\,d^4}{E_p\,I_p}\right)^{1/12}\frac{E_s}{1-\nu^2}")}


def tx(v, casas=2):
    return br(v, casas).replace(",", "{,}").replace(".", r"\,")


def dados(d, c, figs):
    g, e, p, m = c["geometria"], c["estrutura"], c["planta"], c["material"]
    d.h(1, "Dados")
    d.h(2, "Bloco e estacas")
    n = len(p["estacas"])
    lin = [["Diâmetro das estacas", "d", br(e["d"]) + " m"], ["Número de estacas", "n", n], ["Menor espaçamento entre eixos", "s", br(p["esp"]) + " m"],
           ["Área do bloco em planta", "Acap", br(p["area"]) + " m²"], ["Espessura do bloco", "t", br(g["t"]) + " m"], ["Comprimento das estacas", "l", br(g["l"]) + " m"],
           ["Terreno acabado abaixo do original", "hz", br(g["hz"]) + " m"], ["Trecho da estaca acima do terreno acabado", "h", br(g["h"]) + " m"]]
    d.tab(["Significado", "Campo", "Valor"], lin, "Nomes dos campos como nos quadros Structure e Geometry do GEO5.", "Geometria do grupo")
    d.img(figs["planta"], "Planta do bloco e das estacas, com a cor conforme a posição no grupo")
    d.img(figs["corte"], "Corte do grupo e das camadas de solo")
    d.img(figs["3d"], "Vista 3D do grupo, com a força N de projeto na cabeça das estacas" if c["analise"] == "molas" else "Vista 3D do grupo")
    d.tab(["Estaca", "x (m)", "y (m)", "Posição"], [[q["n"], br(q["x"]), br(q["y"]), q["posicao"]] for q in p["estacas"]], titulo="Locação das estacas")
    d.h(2, "Materiais")
    d.p(f"Peso específico da estrutura γ = {br(m['gama'])} kN/m³. Concreto com fck = {br(m['fck'], 0)} MPa, Ecm = {br(m['Ecm'], 0)} MPa e G = {br(m['G'], 0)} MPa.")
    d.h(2, "Solo e água")
    cols = [("gamma", "γ (kN/m³)", 2), ("gamma_sat", "γsat (kN/m³)", 2)]
    t = c.get("molas", {}).get("kh_tipo")
    if c["analise"] == "coesivo":
        cols += [("cu", "cu (kPa)", 1), ("Eoed", "Eoed (MPa)", 1)]
    elif c["analise"] == "nao_coesivo":
        cols += [("phi", "φef (°)", 1), ("delta", "δ (°)", 1), ("K", "K", 2), ("cu", "cu (kPa)", 1), ("alfa", "α", 2)]
    else:
        cols += {"constant": [("Edef", "Edef (MPa)", 1)], "vesic": [("Edef", "Es (MPa)", 1), ("nu", "ν", 2)], "linear": [("k", "k (MN/m³)", 1)],
                 "matlock": [("nh", "nh (MN/m³)", 1)], "csn": [("Edef", "Edef (MPa)", 1), ("nh", "nh (MN/m³)", 1)], "input": []}[t]
    def val(cm, k, cs):
        if c["analise"] == "nao_coesivo" and ((k in ("cu", "alfa")) != (cm.get("tipo") == "coesivo")) and k in ("cu", "alfa", "phi", "delta", "K"):
            return "–"
        if t == "csn" and c["analise"] == "molas" and k in ("Edef", "nh") and (k == "Edef") != (cm["tipo"] == "coesivo"):
            return "–"
        return br(cm[k], cs)
    d.tab(["Camada", "z (m)"] + [x[1] for x in cols], [[cm["nome"], br(cm["z_topo"]) + (" a " + br(cm["z_base"]) if cm["z_base"] < 1e8 else " em diante")]
                                                     + [val(cm, k, cs) for k, _, cs in cols] for cm in c["camadas"]],
          "Profundidade z a partir do terreno original.", "Camadas de solo")
    d.p("Sem nível d'água." if c["NA"] is None else f"Nível d'água (GWT) a {br(c['NA'])} m do terreno original.")
    d.h(2, "Cargas")
    d.tab(["Carga", "Tipo", "N (kN)", "Mx (kNm)", "My (kNm)", "Hx (kN)", "Hy (kN)", "Mz (kNm)"],
          [[q["nome"], q["tipo"]] + [br(q[k]) for k in ("N", "Mx", "My", "Hx", "Hy", "Mz")] for q in c["cargas"]],
          "Cargas no topo do bloco, no ponto (0; 0). Design: projeto; service: serviço.", "Cargas aplicadas")
    d.p("O peso do bloco é somado a cada carga:")
    d.eq(rf"G_{{cap}}=A_{{cap}}\,t\,\gamma={tx(p['area'])}\times{tx(g['t'])}\times{tx(m['gama'])}={tx(c['Gcap'])}\;\mathrm{{kN}}")
    if c["peso_estaca"]:
        d.p("Peso das estacas, também considerado:")
        d.eq(rf"W_p=n\,\frac{{\pi d^2}}{{4}}\,l\,\gamma={n}\times\frac{{\pi\times{tx(e['d'])}^2}}{{4}}\times{tx(g['l'])}\times{tx(m['gama'])}={tx(c['Wp'])}\;\mathrm{{kN}}")
    else:
        d.p("O peso próprio das estacas não foi considerado.")


def passo_molas(d, c, r, figs):
    m, g, dd, mat, a = c["molas"], c["geometria"], c["estrutura"]["d"], c["material"], c["armadura"]
    d.h(1, "Modelo de molas")
    d.p(f"O bloco é rígido e tem seis deslocamentos: três translações e três rotações. Cada estaca é dividida em {N_BARRAS} barras com flexão e força normal. "
        f"O solo entra como molas distribuídas ao longo da estaca. Condição de contorno: {CONTORNO[m['contorno']]}. Ligação com o bloco: "
        + ("engastada (fixed)." if m["ligacao"] == "fixed" else "rotulada (hinge)."))
    nome, eq = KH[m["kh_tipo"]]
    d.h(2, "Módulo de reação horizontal")
    d.p(f"Módulo kh {nome}" + (", com z medido a partir do terreno acabado:" if eq else "."))
    if eq:
        d.eq(eq)
        if m["kh_tipo"] in ("linear", "constant"):
            d.p(f"Ângulo de dispersão β = {br(m['beta'], 1)}°, portanto r = {br(dd + 2 * dd * math.tan(math.radians(m['beta'])))} m.")
    d.p("O módulo de cada estaca depende da posição dela no grupo. Estaca de canto é a do vértice de um grupo retangular ou de forma geral; de borda, a que fica no contorno do grupo; interna, a que fica dentro dele. "
        "Os fatores são os do GEO5 (Spring Method); a mola da base não é reduzida.")
    pos = [x for x in ("canto", "borda", "interna") if any(q["posicao"] == x for q in c["planta"]["estacas"])]
    d.tab(["Posição", "Estacas", "Fator de kh", "Fator de kv"], [[x, sum(q["posicao"] == x for q in c["planta"]["estacas"]), br(RED_H[x]), br(RED_V[x])] for x in pos], titulo="Redução dos módulos pela posição da estaca")
    es = r["tipos"][pos[0]]
    L = es.L
    from .molas import interp
    d.tab(["Barra", "z médio (m)", "kh (MN/m³)", "kv (MN/m³)"] + [f"kh {x} (MN/m³)" for x in pos],
          [[i + 1, br((i + 0.5) * L), br(interp(m["kh_tab"], (i + 0.5) * L) / 1000), br(interp(m["kv_tab"], (i + 0.5) * L) / 1000) if m["kv_tab"] else "–"]
           + [br(r["tipos"][x].kh[i] / 1000) for x in pos] for i in range(es.n)], "z a partir da cabeça da estaca.", "Módulos de reação no meio de cada barra")
    d.p("Cada barra recebe a mola horizontal distribuída na largura d. A mola vertical do atrito age no perímetro da barra e é aplicada no nó inferior dela:")
    d.eq(r"k_x=k_h\,d\;\mathrm{(por\;metro)},\qquad K_{v}=k_v\,\pi\,d\,L_{barra}")
    if m["contorno"] == "flutuante":
        d.p(f"Mola da base kp = {br(m['kp'])} MN/m.")
    d.h(2, "Rigidez de uma estaca")
    A, I = math.pi * dd ** 2 / 4, math.pi * dd ** 4 / 64
    d.eq(rf"A=\frac{{\pi d^2}}{{4}}={tx(A, 4)}\;\mathrm{{m^2}},\qquad I=\frac{{\pi d^4}}{{64}}={tx(I, 5)}\;\mathrm{{m^4}}")
    d.p("As rigidezes das barras e das molas são somadas nó a nó, e os nós abaixo da cabeça são eliminados pela condição de equilíbrio. "
        "Sobra a rigidez da estaca vista pelo bloco, em que o índice c é a cabeça e i são os outros nós:")
    d.eq(r"\mathbf{K}_{cab}=\mathbf{K}_{cc}-\mathbf{K}_{ci}\,\mathbf{K}_{ii}^{-1}\,\mathbf{K}_{ic}")
    lin = []
    for pos in sorted({q["posicao"] for q in c["planta"]["estacas"]}):
        kf, ka = r["tipos"][pos].cabeca(m["ligacao"] == "fixed")
        lin.append([pos, br(kf[0, 0] / 1000), br(kf[0, 1] / 1000), br(kf[1, 1] / 1000), br(ka / 1000), br(r["tipos"][pos].kt / 1000)])
    d.tab(["Estaca", "Kuu (MN/m)", "Kuθ (MN)", "Kθθ (MNm)", "Kw (MN/m)", "Kt (MNm)"], lin, f"u: deslocamento horizontal; θ: rotação; w: deslocamento vertical; Kt: torção, {br(RED_T, 3)} do fator de kh vezes G·Jp/l, valor ajustado aos relatórios do GEO5.", "Rigidez na cabeça da estaca")
    d.h(1, "Equilíbrio do bloco")
    d.p("O deslocamento da cabeça de cada estaca sai do movimento de corpo rígido do bloco. Para a estaca no ponto (x; y):")
    d.eq(r"u_{x,i}=u_x-\varphi_z\,y_i,\qquad u_{y,i}=u_y+\varphi_z\,x_i,\qquad w_i=u_z-\varphi_x\,y_i-\varphi_y\,x_i")
    if c["estrutura"]["forma"] == "geral":
        d.p("Na forma geral, o GEO5 lê a coordenada y das estacas no mesmo sentido do eixo y das cargas, e por isso Mx positivo comprime as estacas de y positivo.")
    else:
        d.p("O eixo y da locação aponta para baixo na planta, e por isso Mx positivo comprime as estacas de y negativo.")
    d.p("A soma das rigidezes de todas as estacas, levadas ao ponto (0; 0) da base do bloco, dá o sistema de seis equações. As forças horizontais agem no topo do bloco e "
        f"por isso geram momento com o braço t = {br(g['t'])} m:")
    d.eq(r"\left(\sum_i \mathbf{B}_i^T\,\mathbf{K}_{cab,i}\,\mathbf{B}_i\right)\mathbf{U}=\mathbf{F}")
    d.tab(["Carga", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kNm)", "My (kNm)", "Mz (kNm)"], [[q["nome"], *(br(v) for v in q["F"])] for q in r["cargas"]],
          "Na base do bloco, com o peso próprio.", "Vetor F de cada carga")
    for b in r["blocos"][:2]:
        d.tab(b["cab"], b["linhas"], b["nota"], b["titulo"])
    d.h(1, "Esforços nas estacas")
    b = r["blocos"][2]
    d.tab(b["cab"], b["linhas"], b["nota"], "Esforços máximos por carga")
    for q in r["cargas"]:
        if q["tipo"] != "design":
            continue
        d.tab(["Estaca", "N cabeça (kN)", "N ponta (kN)", "Vx (kN)", "Vy (kN)", "M máx. (kNm)", "V máx. (kN)"],
              [[e["n"], br(s["N"][0]), br(s["N"][-1]), br(s["Vx"][0]), br(s["Vy"][0]), br(s["M"].max()), br(s["V"].max())] for e, s in zip(c["planta"]["estacas"], q["estacas"])],
              "Vx e Vy na cabeça da estaca.", f"Esforços em cada estaca, carga {q['nome']}")
        s = q["estacas"]
        d.p(f"Conferência do equilíbrio na carga {q['nome']}: a soma de N nas cabeças é {br(sum(x['N'][0] for x in s))} kN e a carga vertical com o bloco é {br(q['F'][2])} kN; "
            f"a soma de Vx é {br(sum(x['Vx'][0] for x in s))} kN para Hx = {br(q['F'][0])} kN.")
    d.img(figs["diagramas"], f"Esforços e deslocamento da estaca {r['pior']['estaca']}, a mais solicitada na flexão")
    d.h(1, "Armadura das estacas")
    s, w, v = r["secao"], r["pior"], r["cis"]
    d.p(f"Seção circular com {a['n']} barras de {br(a['fi'], 1)} mm, cobrimento de {br(a['cob'], 0)} mm e estribo de {br(a['fi_t'], 1)} mm a cada {br(a['s_t'], 0)} mm.")
    d.img(figs["secao"], "Seção transversal da estaca")
    d.eq(rf"f_{{cd}}=\frac{{f_{{ck}}}}{{\gamma_c}}=\frac{{{tx(mat['fck'])}}}{{{tx(a['gama_c'])}}}={tx(s.fcd)}\;\mathrm{{MPa}},\qquad f_{{yd}}=\frac{{f_{{yk}}}}{{\gamma_s}}=\frac{{{tx(a['fyk'])}}}{{{tx(a['gama_s'])}}}={tx(s.fyd)}\;\mathrm{{MPa}}")
    d.eq(rf"A_s=n\,\frac{{\pi\,\phi^2}}{{4}}={tx(s.As * 1e4)}\;\mathrm{{cm^2}},\qquad \rho=\frac{{A_s}}{{A_c}}={tx(100 * s.As / s.Ac)}\,\%")
    ar = r["arm"]
    d.p(f"A taxa mínima é o maior valor entre 0,15 Nd / (fyd Ac) e 0,4 %, e a máxima é de 8 % (NBR 6118): {br(100 * ar['min'], 3)} % ≤ ρ ≤ {br(100 * ar['max'], 0)} %. A taxa **{atende(ar['ok'])}**.")
    d.p("Os esforços resistentes vêm do equilíbrio da seção com o bloco retangular do concreto, de altura 0,8x e tensão 0,9 · 0,85 fcd, e com os domínios de deformação da NBR 6118. "
        "NRd e MRd são os da mesma excentricidade dos esforços de projeto, como no GEO5.")
    d.img(figs["interacao"], "Interação entre força normal e momento, com os pontos de cálculo das estacas")
    d.p("Em cada carga, o maior momento do grupo é combinado com a maior e com a menor força normal do grupo, como faz o GEO5. É uma combinação a favor da segurança. "
        f"A crítica é a da carga {w['carga']}:")
    sg = "\\leq" if w["uso"] <= 1 else ">"
    d.eq(rf"N_{{Ed}}={tx(w['Ned'])}\;\mathrm{{kN}}\;{sg}\;N_{{Rd}}={tx(w['NRd'])}\;\mathrm{{kN}},\qquad M_{{Ed}}={tx(w['Med'])}\;\mathrm{{kNm}}\;{sg}\;M_{{Rd}}={tx(w['MRd'])}\;\mathrm{{kNm}}")
    d.p(f"Uso da seção: {br(100 * w['uso'], 1)} %. A flexão composta **{atende(w['uso'] <= 1)}**.")
    d.p(f"Força cortante pelo modelo I da NBR 6118, com a seção circular trocada pela retangular equivalente que o GEO5 usa, bw = 0,88 d = {br(v['bw'])} m e altura útil du = 0,80 d = {br(v['d'])} m:")
    d.eq(rf"V_{{Rd2}}=0{{,}}27\,\left(1-\frac{{f_{{ck}}}}{{250}}\right)f_{{cd}}\,b_w\,d_u={tx(v['VRd2'])}\;\mathrm{{kN}}")
    d.eq(rf"V_{{Rd3}}=0{{,}}6\,f_{{ctd}}\,b_w\,d_u+\frac{{A_{{sw}}}}{{s}}\,0{{,}}9\,d_u\,f_{{ywd}}={tx(v['Vc'])}+{tx(v['Vsw'])}={tx(v['VRd3'])}\;\mathrm{{kN}}")
    d.p(f"A maior força cortante é {br(r['Vd'])} kN: **{atende(v['ok'])}**.")


def documento(c, r, figs, geo=None, comp=None):
    d = Documento("Memória de cálculo de grupo de estacas", c["nome"], {"autor": c["autor"], "obra": c["obra"], "data": time.strftime("%d/%m/%Y"), "natureza": c["nome"]})
    d.h(1, "Objetivo e resultado")
    d.p(f"Esta memória verifica um grupo de {len(c['planta']['estacas'])} estacas ligadas por um bloco rígido, pelo {ANALISE[c['analise']]}." if c["analise"] == "molas" else
        f"Esta memória verifica um grupo de {len(c['planta']['estacas'])} estacas ligadas por um bloco rígido, pela {ANALISE[c['analise']]}.")
    b = r["blocos"][-1] if c["analise"] == "molas" else r["blocos"][0]
    d.tab(b["cab"], b["linhas"], titulo="Resumo das verificações")
    d.p("**O grupo atende a todas as verificações.**" if r["ok"] else "**O grupo não atende a todas as verificações; ver os itens marcados na tabela.**")
    for a in c["avisos"] + r["avisos"]:
        d.p("**Aviso:** " + a)
    dados(d, c, figs)
    refs = ["6118", "6122", "fine"]
    if c["analise"] == "molas":
        passo_molas(d, c, r, figs)
        refs += {"linear": ["bowles"], "vesic": ["vesic"], "matlock": ["matlock"]}.get(c["molas"]["kh_tipo"], [])
    else:
        from .memoria_analitica import passo
        refs += passo(d, c, r)
    if comp:
        d.h(1, "Conferência no GEO5")
        d.p("O mesmo caso foi lançado no GEO5 2024, módulo Pile Group, com a configuração Brasil. A tabela compara o cálculo manual com o relatório do programa.")
        d.tab(["Grandeza", "Manual", "GEO5", "Diferença"], [[x["nome"], br(x["manual"], x["casas"]), br(x["geo5"], x["casas"]), "–" if x["dif"] is None else br(x["dif"], 1) + " %"] for x in comp["linhas"]],
              titulo="Comparação com o GEO5")
        d.p("Os resultados conferem." if comp["confere"] else "Diferença acima da tolerância em: " + "; ".join(comp["fora"]) + ".")
        for n in comp.get("notas", []):
            d.p(n)
        for k, leg in (("estrutura", "Quadro Structure no GEO5"), ("resultado", "Resultado no GEO5")):
            d.img(geo["fotos"].get(k), leg, "GEO5 2024")
    d.referencias(sorted(REFS[k] for k in set(refs)))
    return d


def gerar(c, r, figs, pasta, geo=None, comp=None, formatos=("pdf", "docx"), log=print):
    pasta = Path(pasta)
    d = documento(c, r, figs, geo, comp)
    out = {"html": str(para_html(d, pasta / "memoria.html"))}
    if "pdf" in formatos:
        pdf, _ = para_pdf(para_latex(d, pasta / "latex", "memoria"), pasta / "memoria.html", log)
        if pdf:
            alvo = pasta / "memoria.pdf"
            alvo.write_bytes(Path(pdf).read_bytes())
            out["pdf"] = str(alvo)
    if "docx" in formatos:
        w = para_docx(d, pasta / "memoria.docx", log)
        if w:
            out["docx"] = str(w)
    return out
