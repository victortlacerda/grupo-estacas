"""Cálculo manual do grupo: escolhe o método e monta os quadros de resultado mostrados na tela e na memória."""
from __future__ import annotations

import math

import numpy as np

from . import concreto, molas


def br(v, casas=2):
    if v is None:
        return "–"
    s = f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[1:] if s.startswith("-") and not any(ch in "123456789" for ch in s) else s


def atende(b):
    return "atende" if b else "não atende"


def esforcos_molas(c):
    """Deslocamentos do bloco e esforços nas estacas pelo método das molas, sem depender da armadura."""
    g, d, m, mat, p = c["geometria"], c["estrutura"]["d"], c["molas"], c["material"], c["planta"]
    # na forma geral o GEO5 usa o y digitado com o sinal trocado em relação às outras formas; as cargas agem no mesmo sentido
    sy = -1 if c["estrutura"]["forma"] == "geral" else 1
    r = molas.resolver([{**e, "y": sy * e["y"]} for e in p["estacas"]], c["cargas"], d, g["l"], mat["Ecm"] * 1000, mat["G"] * 1000, m["kh_tab"], m["kv_tab"], m["kp"] * 1000,
                       m["contorno"], m["ligacao"] == "fixed", True, c["Gcap"], (p["cx"], sy * p["cy"]), t_bloco=g["t"])
    # peso próprio da estaca: compressão que cresce com a profundidade
    w = c["Wp"] / len(p["estacas"]) / g["l"]
    cargas = []
    for q, s in zip(c["cargas"], r["cargas"]):
        for e in s["estacas"]:
            if w:
                e["N"] = e["N"] + np.array(e["z"]) * w
        U = s["U"]
        rec, hor, rot = molas.deslocamentos_maximos(U, [(x, sy * y) for x, y in p["contorno"]])
        cargas.append({"nome": q["nome"], "tipo": q["tipo"], "F": s["F"], "recalque": rec * 1000, "horizontal": hor * 1000, "rotacao": math.degrees(rot), "u": U[:3] * 1000, "rot": np.degrees(U[3:]), "estacas": s["estacas"],
                       "Nmax": max(e["N"].max() for e in s["estacas"]), "Nmin": min(e["N"].min() for e in s["estacas"]),
                       "Mmax": max(e["M"].max() for e in s["estacas"]), "Vmax": max(e["V"].max() for e in s["estacas"])})
    return r, cargas, w


def secao(c, n=None):
    a, mat = c["armadura"], c["material"]
    return concreto.Secao(c["estrutura"]["d"], n or a["n"], a["fi"], a["cob"], a["fi_t"], mat["fck"], a["fyk"], a["gama_c"], a["gama_s"], a["fywk"])


def armar(c, cargas, sec):
    """Verificação da seção armada com os esforços do grupo: flexão composta mais desfavorável, força cortante e taxa de armadura."""
    a, p = c["armadura"], c["planta"]
    # como no GEO5: em cada carga, o maior momento do grupo com a maior e com a menor força normal do grupo
    pior = None
    for q in cargas:
        for N in (q["Nmax"], q["Nmin"]):
            u, Nr, Mr = sec.uso(N, q["Mmax"])
            if pior is None or u > pior["uso"]:
                est = max(range(len(q["estacas"])), key=lambda i: q["estacas"][i]["M"].max())
                pior = {"uso": u, "Med": q["Mmax"], "Ned": N, "MRd": Mr, "NRd": Nr, "estaca": p["estacas"][est]["n"], "carga": q["nome"]}
    Vd = max(q["Vmax"] for q in cargas)
    cis = sec.cortante(Vd, a["s_t"])
    return pior, Vd, cis, sec.armadura(max(q["Nmax"] for q in cargas))


def por_molas(c):
    r, cargas, w = esforcos_molas(c)
    p, sec = c["planta"], secao(c)
    proj = [q for q in cargas if q["tipo"] == "design"]
    serv = [q for q in cargas if q["tipo"] == "service"]
    pior, Vd, cis, arm = armar(c, cargas, sec)
    ok_f, ok_v = pior["uso"] <= 1, cis["ok"]
    blocos = [{"titulo": "Deslocamentos do bloco", "cab": ["Carga", "Tipo", "ux (mm)", "uy (mm)", "uz (mm)", "φx (°)", "φy (°)", "φz (°)"],
               "linhas": [[q["nome"], q["tipo"], *(br(v, 1) for v in q["u"]), *(br(v, 4) for v in q["rot"])] for q in cargas],
               "nota": "No centro (0; 0) do bloco. uz positivo para baixo (recalque)."},
              {"titulo": "Deslocamentos máximos do bloco", "cab": ["Carga", "Tipo", "Recalque máx. (mm)", "Desl. horizontal máx. (mm)", "Rotação máx. (°)"],
               "linhas": [[q["nome"], q["tipo"], br(q["recalque"], 1), br(q["horizontal"], 1), br(q["rotacao"], 4)] for q in cargas], "nota": "Nos cantos do bloco."},
              {"titulo": "Esforços máximos nas estacas", "cab": ["Carga", "Tipo", "N máx. (kN)", "N mín. (kN)", "M máx. (kNm)", "V máx. (kN)"],
               "linhas": [[q["nome"], q["tipo"], br(q["Nmax"]), br(q["Nmin"]), br(q["Mmax"]), br(q["Vmax"])] for q in cargas],
               "nota": "N positivo é compressão. M e V são as resultantes das duas direções."},
              {"titulo": "Armadura das estacas (NBR 6118)", "cab": ["Verificação", "Solicitante", "Resistente", "Resultado"],
               "linhas": [["Flexão composta", f"M = {br(pior['Med'])} kNm com N = {br(pior['Ned'])} kN (carga {pior['carga']})",
                           f"M = {br(pior['MRd'])} kNm com N = {br(pior['NRd'])} kN", atende(ok_f)],
                          ["Taxa de armadura", f"ρ = {br(100 * arm['rho'], 3)} %", f"{br(100 * arm['min'], 3)} % a {br(100 * arm['max'], 0)} %", atende(arm["ok"])],
                          ["Força cortante", f"V = {br(Vd)} kN", f"V = {br(min(cis['VRd2'], cis['VRd3']))} kN", atende(ok_v)]]}]
    av = []
    if not serv:
        av.append("Nenhuma carga de serviço (service): os deslocamentos mostrados são os das cargas de projeto.")
    if min(q["Nmin"] for q in proj) < 0:
        av.append("Há estaca tracionada em alguma carga de projeto. A mola da base trabalha também à tração neste método; confira a resistência ao arrancamento.")
    return {"ok": ok_f and ok_v and arm["ok"], "arm": arm, "avisos": av, "blocos": blocos, "N": [float(e["N"][0]) for e in proj[0]["estacas"]], "metodo": "molas",
            "cargas": cargas, "secao": sec, "pior": pior, "Vd": Vd, "cis": cis, "K": r["K"], "tipos": r["tipos"], "w": w}


def calcular(c):
    if c["analise"] == "molas":
        return por_molas(c)
    from . import analitica
    return analitica.calcular(c)
