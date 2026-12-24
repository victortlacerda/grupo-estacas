"""Compara o cálculo próprio com o relatório do GEO5 Pile Group."""
from __future__ import annotations

import math

TOL = 1.0            # %
TOL_ABACO = 5.0      # % nas grandezas que dependem da leitura dos ábacos de Poulos


def comparar(c, r, geo):
    linhas, fora, notas = [], [], []

    def par(nome, a, b, casas=2, abs_=0.03, tol=TOL):
        """abs_: folga pelo arredondamento do relatório."""
        if a is None or b is None:
            fora.append(f"{nome} (não lido no relatório)")
            return
        dif = 0.0 if abs(a - b) < 1e-12 else 100 * (a - b) / abs(b) if b else None
        ok = abs(a - b) <= abs_ or (dif is not None and abs(dif) <= tol)
        linhas.append({"nome": nome, "manual": a, "geo5": b, "dif": dif, "casas": casas, "ok": ok})
        if not ok:
            fora.append(nome)

    if c["analise"] == "molas":
        molas(c, r, geo, par, notas)
    elif c["analise"] == "nao_coesivo":
        drenado(c, r, geo, par, notas)
    else:
        b, s = r["bloco"], r["rec"]
        par("cus: resistência não drenada média (kPa)", b["cus"], geo["cus"])
        par("Ncg: fator de capacidade do bloco de terra", b["Ncg"], geo["Ncg"], abs_=0.0051)
        par("Rg: capacidade vertical do grupo (kN)", r["Rg"], geo["Rg"])
        par("Vd: força vertical máxima (kN)", r["Vd"], geo["Vd"])
        par("Fator de segurança", r["FS"], geo["FS"], abs_=0.011)
        if s:
            par("Profundidade da fundação equivalente (m)", s["prof"], geo["prof"], abs_=0.011)
            par("h: zona de influência (m)", s["h"], geo["h"], abs_=0.05, tol=3.0)
            par("s: recalque do grupo (mm)", s["s"] * 1000, geo["s"], 1, abs_=0.11, tol=3.0)
    return {"confere": not fora, "fora": fora, "linhas": linhas, "notas": notas}


def molas(c, r, geo, par, notas):
    env = []
    for i, e in enumerate(c["planta"]["estacas"]):
        es = [q["estacas"][i] for q in r["cargas"]]
        g = min(geo["estacas"], key=lambda g: abs(g[0] - e["x"]) + abs(g[1] - e["y"]))
        env.append((e["n"], max(x["N"].max() for x in es), min(x["N"].min() for x in es), max(x["M"].max() for x in es), max(x["V"].max() for x in es), g))
    if c["Wp"]:
        notas.append("O peso próprio das estacas entra na força normal das duas colunas.")
    for n, a, b, m, v, g in env:               # no GEO5 a compressão é negativa
        par(f"Estaca {n}: N máx. (kN)", a, -g[2], abs_=0.5)
        if b >= 0:                             # estaca que chega a tracionar: ver a tração máxima do grupo
            par(f"Estaca {n}: N mín. (kN)", b, -g[3], abs_=0.5)
        par(f"Estaca {n}: M máx. (kNm)", m, g[4], abs_=0.3)
        par(f"Estaca {n}: V máx. (kN)", v, g[5], abs_=0.1)
    tr = -min(x[2] for x in env)
    if tr > 0:
        par("Tração máxima no grupo (kN)", tr, geo["tracao"], abs_=0.5)
    serv = [q for q in r["cargas"] if q["tipo"] == "service"]
    if serv:
        rec, hor = max(q["recalque"] for q in serv), max(q["horizontal"] for q in serv)
        if c["estrutura"]["forma"] == "geral":
            notas.append(f"Na forma geral, o recalque e o deslocamento horizontal máximos não entram na comparação: o GEO5 dá {geo['recalque']} mm e {geo['horizontal']} mm, e o app, "
                         f"nos cantos do bloco, {rec:.1f} mm e {hor:.1f} mm. O ponto em que o GEO5 mede esses valores não aparece no relatório dele.")
        else:
            par("Recalque máximo do bloco (mm)", rec, geo["recalque"], 1, abs_=0.11)
            par("Deslocamento horizontal máximo (mm)", hor, geo["horizontal"], 1, abs_=0.11)
        par("Rotação máxima (°)", max(q["rotacao"] for q in serv), geo["rotacao"], 4, abs_=0.0006)
    w = r["pior"]
    par("ρ: taxa de armadura (%)", 100 * r["arm"]["rho"], geo["rho"], 3, abs_=0.002)
    par("NRd (kN)", abs(w["NRd"]), abs(geo["NRd"]), tol=2.0)
    par("MRd (kNm)", abs(w["MRd"]), abs(geo["MRd"]), tol=2.0)
    par("VRd (kN)", min(r["cis"]["VRd2"], r["cis"]["VRd3"]), geo["VRd"], tol=2.0)


def drenado(c, r, geo, par, notas):
    i, s = r["iso"], r["rec"]
    par("Rs: atrito lateral de uma estaca (kN)", i["Rs"], geo["Rs"])
    par("Rb: ponta de uma estaca (kN)", i["Rb"], geo["Rb"])
    par("Rc: capacidade de uma estaca (kN)", i["Rc"], geo["Rc1"])
    if c["eficiencia"]["tipo"] == "la_barre":
        par("Rg: capacidade vertical do grupo (kN)", r["Rg"], geo["Rg"])
        par("Fator de segurança", r["FS"], geo["FS"], abs_=0.011)
    else:
        notas.append("A configuração Brasil do GEO5 usa a eficiência de La Barré. Com outra eficiência, a capacidade do grupo (Rg) não entra na comparação.")
    par("Vd: força vertical máxima (kN)", r["Vd"], geo["Vd"])
    par("gf: fator de grupo do recalque", s["gf"], geo["gf"], abs_=0.0051)
    par("Ryu: carga no fim da mobilização do atrito (kN)", min(s["Ryu"], s["Rlim"]), geo["Ryu"], tol=TOL_ABACO)
    # o GEO5 corta o recalque sy na primeira casa decimal
    par("sy: recalque para Ryu (mm)", math.floor(min(s["sy"], s["slim"]) * 1e4 + 1e-6) / 10, geo["sy"], 1, abs_=0.21, tol=TOL_ABACO)
    par("Resistência no recalque máximo (kN)", s["Rlim"], geo["Rlim"], tol=TOL_ABACO)
    notas.append("Ryu, sy e a resistência no recalque máximo dependem da leitura dos ábacos de Poulos e Davis; por isso a tolerância deles é de 5 %.")
