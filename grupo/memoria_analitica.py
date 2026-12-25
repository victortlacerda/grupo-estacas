"""Passo a passo da memória para a solução analítica (solo drenado e não drenado)."""
from __future__ import annotations

import math

from .calculo import atende, br


def passo(d, c, r):
    if c["analise"] == "nao_coesivo":
        refs = drenado(d, c, r)
    else:
        refs = nao_drenado(d, c, r)
    return refs


def _carga(d, c, r):
    from .memoria import tx
    q = next(q for q in c["cargas"] if q["nome"] == r["carga"])
    pe = rf"+W_p" if c["Wp"] else ""
    pn = f"+{tx(c['Wp'])}" if c["Wp"] else ""
    d.p(f"A maior força vertical é a da carga {r['carga']}, somada ao peso do bloco:")
    d.eq(rf"V_d=N+G_{{cap}}{pe}={tx(q['N'])}+{tx(c['Gcap'])}{pn}={tx(r['Vd'])}\;\mathrm{{kN}}")
    d.eq(rf"FS=\frac{{R_g}}{{V_d}}=\frac{{{tx(r['Rg'])}}}{{{tx(r['Vd'])}}}={tx(r['FS'])}\;{'>' if r['FS'] > c['SF'] else '<' if r['FS'] < c['SF'] else '='}\;SF_{{cp}}={tx(c['SF'])}")
    d.p(f"A capacidade vertical do grupo **{atende(r['FS'] >= c['SF'])}**.")


def drenado(d, c, r):
    from .memoria import tx
    i, ef, cap, n = r["iso"], r["ef"], c["capacidade"], len(c["planta"]["estacas"])
    dd, b = c["estrutura"]["d"], i["base"]
    refs = ["navfac"]
    d.h(1, "Capacidade de uma estaca")
    d.p("Método da NAVFAC DM 7.2, com tensões efetivas a partir do terreno acabado. No atrito lateral, a tensão deixa de crescer na profundidade crítica:")
    d.eq(rf"d_c=k_{{dc}}\,d={tx(cap['kdc'])}\times{tx(dd)}={tx(i['dc'])}\;\mathrm{{m}}")
    d.h(2, "Atrito lateral")
    d.p("Em cada trecho o atrito vem da tensão efetiva no meio do trecho. Nas camadas coesivas ele vem da adesão:")
    d.eq(r"R_s=\sum_j K_j\,\sigma'_j\,\tan\delta_j\,A_{s,j}\;\mathrm{(solo\;granular)},\qquad R_s=\sum_j \alpha_j\,c_{u,j}\,A_{s,j}\;\mathrm{(solo\;coesivo)}")
    d.tab(["Camada", "Trecho z (m)", "σ' (kPa)", "Atrito unitário (kPa)", "As (m²)", "Rs (kN)"],
          [[x["nome"], f"{br(x['a'])} a {br(x['b'])}", "–" if x["sig"] is None else br(x["sig"]), br(x["fs"]), br(x["As"]), br(x["R"])] for x in i["linhas"]],
          "z a partir do terreno original.", "Atrito lateral por trecho")
    d.eq(rf"R_s={tx(i['Rs'])}\;\mathrm{{kN}}")
    d.h(2, "Ponta")
    if b["tipo"] == "coesivo":
        d.p(f"A ponta fica na camada {i['camada']}, coesiva, com Nc = {br(b['N'])}:")
        d.eq(rf"R_b=N_c\,c_u\,A_b={tx(b['N'])}\times{tx(b['s'])}\times{tx(i['Ab'], 4)}={tx(i['Rb'])}\;\mathrm{{kN}}")
    else:
        d.p(f"A ponta fica na camada {i['camada']}, e usa a tensão efetiva na cota da ponta, sem o limite da profundidade crítica. " + (f"Nq = {br(b['N'])} vem da tabela da NAVFAC para φef = {br(b['phi'], 1)}° e estaca {cap['execucao']}:" if b["calc"] else f"Nq = {br(b['N'])} foi informado:"))
        d.eq(rf"R_b=N_q\,\sigma'_b\,A_b={tx(b['N'])}\times{tx(b['s'])}\times{tx(i['Ab'], 4)}={tx(i['Rb'])}\;\mathrm{{kN}}")
    d.eq(rf"R_c=R_s+R_b={tx(i['Rs'])}+{tx(i['Rb'])}={tx(i['Rc'])}\;\mathrm{{kN}}")
    d.h(1, "Capacidade do grupo")
    if ef["tipo"] == "input":
        d.p(f"A eficiência do grupo foi informada: ηg = {br(ef['eta'], 3)}.")
    elif ef["tipo"] == "la_barre":
        refs.append("csn")
        d.p("Eficiência do grupo por La Barré (ČSN 73 1002), com ψ em graus:")
        d.eq(rf"\psi=\arctan\frac{{d}}{{s}}=\arctan\frac{{{tx(dd)}}}{{{tx(ef['s'])}}}={tx(ef['psi'])}")
        d.eq(rf"\eta_g=1-\psi\,\frac{{(n_x-1)\,n_y+(n_y-1)\,n_x}}{{90\,n_x\,n_y}}")
        d.eq(rf"\eta_g=1-{tx(ef['psi'])}\times\frac{{({ef['nx']}-1)\times{ef['ny']}+({ef['ny']}-1)\times{ef['nx']}}}{{90\times{ef['nx']}\times{ef['ny']}}}={tx(ef['eta'], 3)}")
    elif ef["tipo"] == "ufc":
        refs.append("ufc")
        d.p(f"Eficiência pela UFC 3-220-01A: 0,7 para s = 3d e 1,0 para s = 6d ou mais, com interpolação. Para s/d = {br(ef['s'] / dd)}, ηg = {br(ef['eta'], 3)}.")
    else:
        refs.append("venka")
        d.p("Eficiência do grupo por Seiler e Keeney, com s em metros:")
        d.eq(rf"\eta_g=1-0{{,}}479\,\frac{{s}}{{s^2-0{{,}}093}}\,\frac{{n_x+n_y-2}}{{n_x+n_y-1}}+\frac{{0{{,}}3}}{{n_x+n_y}}={tx(ef['eta'], 3)}")
    d.eq(rf"R_g=n\,R_c\,\eta_g={n}\times{tx(i['Rc'])}\times{tx(ef['eta'], 3)}={tx(r['Rg'])}\;\mathrm{{kN}}")
    _carga(d, c, r)
    s, f = r["rec"], r["rec"]["f"]
    refs.append("poulos")
    d.h(1, "Recalque do grupo")
    d.p("Teoria linear de Poulos e Davis para a estaca isolada, com os fatores dos ábacos dos autores. Os de β0 e I0 foram ajustados aos resultados do GEO5. O módulo Es é a média ao longo do fuste:")
    d.eq(rf"E_s={tx(s['Es'] / 1000)}\;\mathrm{{MPa}},\qquad K=\frac{{E_p\,R_a}}{{E_s}}={tx(s['K'], 0)}")
    d.p("A relação entre a rigidez do solo da ponta e a do fuste usa o módulo de deformabilidade de cada camada, tirado de Eoed e ν:")
    d.eq(rf"E_{{def}}=E_{{oed}}\left(1-\frac{{2\nu^2}}{{1-\nu}}\right),\qquad \frac{{E_b}}{{E_s}}=\frac{{{tx(s['Edef_base'])}}}{{{tx(s['Edef_fuste'])}}}={tx(s['Eb_Es'])}")
    d.tab(["Fator", "β0", "Ck", "Cb", "Cν", "I0", "Rk", "Rh", "Rν"], [["Valor"] + [br(f[k], 3) for k in ("b0", "Ck", "Cb", "Cv", "I0", "Rk", "Rh", "Rv")]], titulo="Fatores dos ábacos de Poulos e Davis")
    d.eq(rf"\beta=\beta_0\,C_k\,C_b\,C_\nu={tx(f['beta'], 3)},\qquad I=I_0\,R_k\,R_h\,R_\nu={tx(f['I'], 4)}")
    d.p("Carga e recalque de uma estaca quando o atrito lateral se esgota:")
    d.eq(rf"R_{{sy}}=\frac{{R_s}}{{1-\beta}}={tx(s['Rsy1'])}\;\mathrm{{kN}},\qquad s_y=\frac{{I\,R_{{sy}}}}{{d\,E_s}}={tx(s['sy1'] * 1000)}\;\mathrm{{mm}}")
    d.p("No grupo, o recalque cresce pelo fator gf, com bx igual à menor largura do bloco:")
    d.eq(rf"g_f=\sqrt{{\frac{{b_x}}{{d}}}}=\sqrt{{\frac{{{tx(s['bx'])}}}{{{tx(dd)}}}}}={tx(s['gf'])},\qquad s_g=g_f\,s_0")
    d.tab(["Recalque do grupo (mm)", "Carga no grupo (kN)"], [[br(a * 1000, 1), br(q)] for a, q in s["pts"]], titulo="Curva carga-recalque do grupo")
    if s["s"] is not None:
        d.p(f"Para a carga de serviço V = {br(s['V'])} kN, com o peso do bloco, o recalque " + (f"passa do máximo informado de {br(s['slim'] * 1000, 1)} mm: **não atende**." if math.isinf(s["s"]) else f"é de {br(s['s'] * 1000, 1)} mm."))
    return refs


def nao_drenado(d, c, r):
    from .memoria import tx
    b, s = r["bloco"], r["rec"]
    d.h(1, "Capacidade do grupo")
    d.p("O grupo e o solo entre as estacas trabalham como um bloco de terra (UFC 3-220-01A). A base do bloco tem bx, o menor lado, e by:")
    d.eq(rf"b_x={tx(b['bx'])}\;\mathrm{{m}},\qquad b_y={tx(b['by'])}\;\mathrm{{m}},\qquad \frac{{l}}{{b_x}}={tx(b['l'] / b['bx'])}")
    d.p(f"O atrito lateral do bloco de terra é contado do terreno original à ponta das estacas, na altura H = {br(b['zp'])} m, como faz o GEO5. Resistência não drenada: média nessa altura cus = {br(b['cus'])} kPa e na base cub = {br(b['cub'])} kPa.")
    if b["curto"]:
        d.eq(rf"N_{{cg}}=5\left(1+0{{,}}2\frac{{b_x}}{{b_y}}\right)\left(1+0{{,}}2\frac{{l}}{{b_x}}\right)={tx(b['Ncg'])}\quad\left(\frac{{l}}{{b_x}}\leq 2{{,}}5\right)")
    else:
        d.eq(rf"N_{{cg}}=7{{,}}5\left(1+0{{,}}2\frac{{b_x}}{{b_y}}\right)={tx(b['Ncg'])}\quad\left(\frac{{l}}{{b_x}}>2{{,}}5\right)")
    d.eq(rf"R_g=2\,H\,(b_x+b_y)\,c_{{us}}+N_{{cg}}\,c_{{ub}}\,b_x\,b_y={tx(b['Rlat'])}+{tx(b['Rbase'])}={tx(b['Rg'])}\;\mathrm{{kN}}")
    _carga(d, c, r)
    if s:
        d.h(1, "Recalque do grupo")
        d.p(f"O recalque é o de uma sapata equivalente com o contorno externo do grupo de estacas, B = {br(s['B'])} m por L = {br(s['L'])} m, a 2/3 do comprimento da estaca no solo. A base dela fica {br(s['prof'])} m abaixo do topo desse trecho, "
            f"em z = {br(s['zf'])} m do terreno original:")
        d.eq(rf"\sigma=\frac{{V}}{{B\,L}}=\frac{{{tx(s['N'])}}}{{{tx(s['B'])}\times{tx(s['L'])}}}={tx(s['sig'])}\;\mathrm{{kPa}}")
        d.p("A tensão em profundidade segue Boussinesq. A profundidade é corrigida pelo embutimento da sapata (coeficiente κ1), com d igual à profundidade da sapata equivalente:")
        d.eq(rf"z_r=\kappa_1\,z,\qquad \kappa_1=1+0{{,}}35\arctan\frac{{1{{,}}55\,d}}{{z}},\qquad d={tx(s['prof'])}\;\mathrm{{m}}")
        d.p("A zona de influência vai até onde a tensão sob o centro cai a 10 % da geostática original. O recalque usa a tensão sob o ponto característico, a 0,37·B e 0,37·L do centro, onde a sapata rígida e a flexível recalcam o mesmo. A soma para quando essa tensão cai a 10 % da geostática:")
        d.eq(r"s=\sum_i \frac{\sigma_{z,i}\,h_i}{E_{oed,i}}")
        ls = s["linhas"]
        k = max(1, math.ceil(len(ls) / 12))
        lin = []
        for i in range(0, len(ls), k):
            g = ls[i:i + k]
            H = sum(x[1] for x in g)
            lin.append([br(g[0][0] - g[0][1] / 2), br(H), br(sum(x[2] * x[1] for x in g) / H), br(sum(x[3] * x[1] for x in g) / H), br(H / sum(x[1] / x[4] for x in g), 1), br(1000 * sum(x[5] for x in g))])
        if lin:
            d.tab(["z sob a sapata (m)", "h (m)", "σz no ponto característico (kPa)", "σ geostática (kPa)", "Eoed (MPa)", "s (mm)"], lin, "Subcamadas de 10 cm, com a tensão na base de cada uma, agrupadas.", "Recalque por faixa de profundidade")
        d.p(f"A zona de influência sob o centro tem {br(s['h'])} m, e o recalque do grupo é de {br(s['s'] * 1000, 1)} mm.")
    return ["ufc"]
