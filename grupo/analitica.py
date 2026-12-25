"""Solução analítica (Analytical solution): capacidade vertical do grupo.

Solo drenado: NAVFAC DM 7.2 para a estaca isolada vezes a eficiência do grupo. Solo não drenado: bloco de terra (UFC 3-220-01A).
"""
from __future__ import annotations

import math

import numpy as np

from .caso import GAMMA_W, camada

NQ_PHI = [26, 28, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40]
NQ = {"cravada": [10, 15, 21, 24, 29, 35, 42, 50, 62, 77, 86, 120, 145], "escavada": [5, 8, 10, 12, 14, 17, 21, 25, 30, 38, 43, 60, 72]}
ALFA = [(0, 0.0), (12, 1.0), (24, 0.96), (48, 0.75), (96, 0.48), (192, 0.33)]       # estacas de concreto, NAVFAC DM 7.2


def alfa_navfac(cu):
    return float(np.interp(cu, *zip(*ALFA)))


def sigma_ef(c, z, z0=0.0):
    """Tensão vertical efetiva na profundidade z, com o terreno começando em z0."""
    s, na = 0.0, c["NA"] if c["NA"] is not None else 1e9
    for cm in c["camadas"]:
        a, b = max(cm["z_topo"], z0), min(cm["z_base"], z)
        if b <= a:
            continue
        seco = max(0.0, min(b, na) - a)
        s += cm["gamma"] * seco + (cm["gamma_sat"] - GAMMA_W) * (b - a - seco)
    return s


def eficiencia(c):
    """Eficiência ηg pelo método escolhido (ajuda do GEO5, Efficiency of a Pile Group)."""
    ef, e, p = c["eficiencia"], c["estrutura"], c["planta"]
    t = ef["tipo"]
    if t == "input":
        return {"tipo": t, "eta": ef["valor"]}
    s, d = p["esp"], e["d"]
    if t == "ufc":
        return {"tipo": t, "s": s, "eta": float(np.interp(s / d, [3, 6], [0.7, 1.0]))}
    nx, ny = e["nx"], e["ny"]
    if t == "la_barre":
        psi = math.degrees(math.atan(d / s))
        return {"tipo": t, "s": s, "nx": nx, "ny": ny, "psi": psi, "eta": 1 - psi * ((nx - 1) * ny + (ny - 1) * nx) / (90 * nx * ny)}
    return {"tipo": t, "s": s, "nx": nx, "ny": ny, "eta": (1 - 0.479 * s / (s * s - 0.093) * (nx + ny - 2) / (nx + ny - 1)) + 0.3 / (nx + ny)}


def solo_por_faixa(c, z0, z1):
    """Trechos (z_topo, z_base, camada) entre duas profundidades."""
    return [(max(cm["z_topo"], z0), min(cm["z_base"], z1), cm) for cm in c["camadas"] if min(cm["z_base"], z1) - max(cm["z_topo"], z0) > 1e-9]


def nq(c, cm):
    cap = c["capacidade"]
    return cap["Nq"] or float(np.interp(cm["phi"], NQ_PHI, NQ[cap["execucao"]]))


def isolada(c):
    """Estaca isolada pela NAVFAC DM 7.2, com a profundidade crítica dc = kdc·d a partir do terreno acabado.
    O GEO5 limita a tensão pela profundidade crítica só no atrito lateral; a ponta usa a tensão efetiva total (conferido no relatório)."""
    g, d = c["geometria"], c["estrutura"]["d"]
    hz, zp, cap = g["hz"], g["z_ponta"], c["capacidade"]
    zi, dc = max(g["z_cab"], hz), cap["kdc"] * d
    zc = hz + dc
    cortes = sorted({z for z in (zc, c["NA"] if c["NA"] is not None else zc) if zi < z < zp})
    faixas = []
    for a, b, cm in solo_por_faixa(c, zi, zp):
        p = [a] + [z for z in cortes if a < z < b] + [b]
        faixas += [(u, v, cm) for u, v in zip(p, p[1:])]
    linhas, Rs = [], 0.0
    for a, b, cm in faixas:
        As = math.pi * d * (b - a)
        if cm["tipo"] == "coesivo":
            fs, s = cm["alfa"] * cm["cu"], None
        else:
            s = sigma_ef(c, min((a + b) / 2, zc), hz)
            fs = cm["K"] * s * math.tan(math.radians(cm["delta"]))
        linhas.append({"a": a, "b": b, "nome": cm["nome"], "tipo": cm["tipo"], "sig": s, "fs": fs, "As": As, "R": fs * As})
        Rs += fs * As
    cm = camada(c, zp + 1e-9)
    Ab = math.pi * d * d / 4
    if cm["tipo"] == "coesivo":
        qb = {"tipo": "coesivo", "N": cap["Nc"], "s": cm["cu"]}
    else:
        qb = {"tipo": "nao_coesivo", "N": nq(c, cm), "s": sigma_ef(c, zp, hz), "calc": not cap["Nq"], "phi": cm["phi"]}
    Rb = qb["N"] * qb["s"] * Ab
    return {"linhas": linhas, "Rs": Rs, "Rb": Rb, "Rc": Rs + Rb, "Ab": Ab, "base": qb, "dc": dc, "zc": zc, "camada": cm["nome"]}


def curva_recalque(c, iso):
    """Curva carga-recalque do grupo em solo drenado: Poulos para a estaca isolada vezes gf = raiz(bx/d)."""
    from .poulos import fatores
    g, d, n = c["geometria"], c["estrutura"]["d"], len(c["planta"]["estacas"])
    zi, zp = max(g["z_cab"], g["hz"]), g["z_ponta"]
    fx = solo_por_faixa(c, zi, zp)
    Lz = zp - zi
    Es = sum((b - a) * cm["Es"] for a, b, cm in fx) / Lz * 1000
    nu = sum((b - a) * cm["nu"] for a, b, cm in fx) / Lz
    base = camada(c, zp + 1e-9)
    K = c["material"]["Ecm"] * 1000 / Es                    # seção cheia: Ra = 1
    # Eb/Es vem do módulo de deformabilidade das camadas (Eoed com ν), como no GEO5
    edef = lambda cm: cm["Eoed"] * (1 - 2 * cm["nu"] ** 2 / (1 - cm["nu"]))  # noqa: E731
    fuste = sum((b - a) * edef(cm) for a, b, cm in fx) / Lz
    f = fatores(g["l"] / d, K, nu, edef(base) / fuste)
    Rsy = iso["Rs"] / (1 - f["beta"])
    sy = f["I"] * Rsy / (d * Es)
    X, Y = zip(*c["planta"]["contorno"])
    bx = min(max(X) - min(X), max(Y) - min(Y))
    gf = math.sqrt(bx / d)
    slim = c["capacidade"]["slim"] / 1000
    kb = f["beta"] * Rsy / sy                               # a base segue linear depois que o atrito se esgota
    s_ult = iso["Rb"] / kb
    Q = lambda s1: Rsy * s1 / sy if s1 <= sy else iso["Rs"] + min(kb * s1, iso["Rb"])  # noqa: E731
    pts = sorted({0.0, min(gf * sy, slim), min(max(gf * s_ult, gf * sy), slim), slim})
    serv = [q for q in c["cargas"] if q["tipo"] == "service"]
    V = max((q["N"] for q in serv), default=None)
    V = None if V is None else V + c["Gcap"] + c["Wp"]
    s = None
    if V is not None:
        P = V / n
        s1 = P / Rsy * sy if P <= Rsy else (P - iso["Rs"]) / kb if P <= iso["Rs"] + iso["Rb"] else math.inf
        s = gf * s1
        s = s if s <= slim + 1e-12 else math.inf
    return {"f": f, "Es": Es, "Eb_Es": edef(base) / fuste, "Edef_base": edef(base), "Edef_fuste": fuste, "nu": nu, "K": K, "Rsy1": Rsy, "sy1": sy, "Ryu": n * Rsy, "sy": gf * sy, "gf": gf, "bx": bx, "slim": slim,
            "Rlim": n * Q(slim / gf), "pts": [(p, n * Q(p / gf)) for p in pts], "V": V, "s": s}


def bloco(c):
    """Bloco de terra em solo não drenado (UFC 3-220-01A): lados pelo bloco de coroamento em planta.
    Como no GEO5 (conferido no relatório), o atrito lateral do bloco de terra vai do terreno original à ponta das estacas."""
    g = c["geometria"]
    X, Y = zip(*c["planta"]["contorno"])
    a, b = max(X) - min(X), max(Y) - min(Y)
    bx, by = min(a, b), max(a, b)
    zi, zp = max(g["z_cab"], g["hz"]), g["z_ponta"]
    fx = solo_por_faixa(c, zi, zp)
    fx = solo_por_faixa(c, 0.0, zp)
    cus = sum((v - u) * cm["cu"] for u, v, cm in fx) / zp
    cub, l = camada(c, zp + 1e-9)["cu"], g["l"]
    curto = l / bx <= 2.5
    Nc = 5 * (1 + 0.2 * bx / by) * (1 + 0.2 * l / bx) if curto else 7.5 * (1 + 0.2 * bx / by)
    R1, R2 = 2 * zp * (bx + by) * cus, Nc * cub * bx * by
    return {"bx": bx, "by": by, "cus": cus, "cub": cub, "Ncg": Nc, "curto": curto, "Rlat": R1, "Rbase": R2, "Rg": R1 + R2, "l": l, "zp": zp}


def _canto(p, a, b, z):
    """Boussinesq: tensão sob o canto de um retângulo a x b."""
    if a <= 0 or b <= 0:
        return 0.0
    r = math.sqrt(a * a + b * b + z * z)
    return p / (2 * math.pi) * (math.atan2(a * b, z * r) + a * b * z / r * (1 / (a * a + z * z) + 1 / (b * b + z * z)))


def fundacao_equivalente(c, bl):
    """Recalque em solo não drenado: sapata equivalente a 2/3 do comprimento, com o contorno externo do grupo de estacas.

    A zona de influência (10 % de σor) sai da tensão sob o centro; o recalque, da tensão sob o ponto característico
    (0,37 B e 0,37 L do centro), somada em subcamadas de 10 cm com a tensão na base de cada uma. Conferido com 11 relatórios do GEO5."""
    g = c["geometria"]
    serv = [q["N"] for q in c["cargas"] if q["tipo"] == "service"]
    if not serv:
        return None
    prof = (g["z_ponta"] - max(g["z_cab"], g["hz"])) * 2 / 3
    zf = max(g["z_cab"], g["hz"]) + prof
    N = max(serv) + c["Gcap"] + c["Wp"]
    d = c["estrutura"]["d"]
    X, Y = [e["x"] for e in c["planta"]["estacas"]], [e["y"] for e in c["planta"]["estacas"]]
    B, L = max(X) - min(X) + d, max(Y) - min(Y) + d
    q = N / (B * L)

    def sz(z, u):
        """Tensão no ponto a u.B e u.L de dois lados da sapata, com a profundidade corrigida por κ1."""
        if z <= 0:
            return q
        zr = z * (1 + 0.35 * math.atan(1.55 * prof / z))
        return sum(_canto(q, a * B, b * L, zr) for a in (u, 1 - u) for b in (u, 1 - u))

    lim = lambda z: 0.1 * sigma_ef(c, zf + z)  # noqa: E731
    h = 0.0
    while h < 200 and sz(h + 0.01, 0.5) > lim(h + 0.01):
        h += 0.01
    z, dz, s, linhas = 0.0, 0.1, 0.0, []
    while z < 200 and sz(z + dz, 0.87) > lim(z + dz):
        E_, t = camada(c, zf + z + dz / 2)["Eoed"], sz(z + dz, 0.87)
        ds = t * dz / (E_ * 1000)
        linhas.append((z + dz / 2, dz, t, sigma_ef(c, zf + z + dz / 2), E_, ds))
        s, z = s + ds, z + dz
    return {"zf": zf, "prof": prof, "N": N, "sig": q, "B": B, "L": L, "h": h, "s": s, "linhas": linhas}


def calcular(c):
    from .calculo import atende, br
    n = len(c["planta"]["estacas"])
    q = max(c["cargas"], key=lambda q: q["N"])            # como no GEO5: a maior de todas as cargas, de projeto ou de serviço
    Vd = q["N"] + c["Gcap"] + c["Wp"]
    out = {"metodo": c["analise"], "avisos": [], "N": None, "Vd": Vd, "carga": q["nome"]}
    if any(abs(x[k]) > 0 for x in c["cargas"] for k in ("Mx", "My", "Hx", "Hy", "Mz")):
        out["avisos"].append("A solução analítica usa só a carga vertical N. Momentos e forças horizontais entram apenas no método das molas.")
    if c["analise"] == "nao_coesivo":
        iso, ef = isolada(c), eficiencia(c)
        out.update(iso=iso, ef=ef, Rg=n * iso["Rc"] * ef["eta"], rec=curva_recalque(c, iso))
        lin = [["Atrito lateral de uma estaca Rs", br(iso["Rs"]) + " kN"], ["Ponta de uma estaca Rb", br(iso["Rb"]) + " kN"], ["Capacidade de uma estaca Rc", br(iso["Rc"]) + " kN"],
               ["Eficiência do grupo ηg", br(ef["eta"], 3)]]
        r = out["rec"]
        rec = [["Fator de grupo gf", br(r["gf"])], ["Carga no fim da mobilização do atrito Ryu", br(r["Ryu"]) + " kN"], ["Recalque para Ryu, sy", br(r["sy"] * 1000, 1) + " mm"],
               [f"Resistência para o recalque máximo de {br(r['slim'] * 1000, 1)} mm", br(r["Rlim"]) + " kN"]]
        if r["s"] is not None:
            rec.append([f"Recalque para a carga de serviço V = {br(r['V'])} kN", "acima do recalque máximo" if math.isinf(r["s"]) else br(r["s"] * 1000, 1) + " mm"])
        ok_s = r["s"] is None or not math.isinf(r["s"])
    else:
        b = bloco(c)
        out.update(bloco=b, Rg=b["Rg"], rec=fundacao_equivalente(c, b))
        lin = [["Resistência lateral do bloco de terra", br(b["Rlat"]) + " kN"], ["Resistência da base do bloco de terra", br(b["Rbase"]) + " kN"], ["Fator de capacidade Ncg", br(b["Ncg"])]]
        r, ok_s = out["rec"], True
        rec = [] if r is None else [["Profundidade da fundação equivalente", br(r["prof"]) + " m"], ["Zona de influência", br(r["h"]) + " m"], ["Recalque do grupo", br(r["s"] * 1000, 1) + " mm"]]
    if out["rec"] is None or out["rec"].get("N", out["rec"].get("V")) is None:
        out["avisos"].append("Nenhuma carga de serviço (service): o recalque do grupo não foi calculado.")
    fs = out["Rg"] / Vd if Vd > 0 else math.inf
    ok = fs >= c["SF"]
    out.update(FS=fs, ok=ok and ok_s)
    if not ok_s:
        out["avisos"].append("A carga de serviço passa da resistência no recalque máximo informado.")
    out["blocos"] = [{"titulo": "Capacidade vertical do grupo", "cab": ["Verificação", "Solicitante", "Resistente", "Fator de segurança", "Resultado"],
                      "linhas": [["Capacidade vertical", f"Vd = {br(Vd)} kN", f"Rg = {br(out['Rg'])} kN", f"{br(fs)} (exigido {br(c['SF'])})", atende(ok)]],
                      "nota": "Vd inclui o peso do bloco."},
                     {"titulo": "Parcelas da capacidade", "cab": ["Grandeza", "Valor"], "linhas": lin, "nota": ""}]
    if rec:
        out["blocos"].append({"titulo": "Recalque do grupo", "cab": ["Grandeza", "Valor"], "linhas": rec, "nota": "Cargas de serviço (service), com o peso do bloco."})
    return out
