"""Entrada do grupo de estacas: padrões, conferência dos dados e grandezas derivadas. Nomes dos campos como no GEO5."""
from __future__ import annotations

import copy
import math
import re

from . import concreto, estrutura as E

GAMMA_W = 10.0          # peso específico da água usado pelo GEO5 (kN/m³)
MODULO = {"input", "linear", "constant", "csn", "vesic", "matlock"}


class ErroCaso(ValueError):
    pass


CARGA = {"nome": "Carga 1", "N": 0.0, "Mx": 0.0, "My": 0.0, "Hx": 0.0, "Hy": 0.0, "Mz": 0.0, "tipo": "design"}


def _n(d, k, nome, minimo=None, estrito=False, maximo=None):
    v = d.get(k)
    try:
        v = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        raise ErroCaso(f"Preencha o campo {nome}") from None
    if not math.isfinite(v) or (minimo is not None and (v <= minimo if estrito else v < minimo)) or (maximo is not None and v > maximo):
        lim = (f"maior que {minimo:g}" if estrito else f"de {minimo:g} para cima") if maximo is None else f"entre {minimo:g} e {maximo:g}"
        raise ErroCaso(f"{nome}: o valor tem de ser {lim}")
    d[k] = v
    return v


def _pares(txt, nome):
    if isinstance(txt, str):
        try:
            txt = [[float(v.replace(",", ".")) for v in p.split()] for p in txt.replace("\n", ";").split(";") if p.strip()]
        except ValueError:
            raise ErroCaso(f"{nome}: escreva os pares separados por ponto e vírgula, como 0 0; 5 10") from None
    if any(len(p) != 2 for p in txt):
        raise ErroCaso(f"{nome}: cada ponto tem dois números")
    return [tuple(map(float, p)) for p in txt]


def _estrutura(c):
    e = c["estrutura"]
    _n(e, "d", "d: diâmetro da estaca", 0, True)
    f = next((x for x in E.FORMAS if x["id"] == e.get("forma")), None)
    if f is None:
        raise ErroCaso("Escolha a forma do bloco")
    for k in f["campos"]:
        nome = re.sub("<[^>]+>", "", k["rotulo"])
        if k.get("sim_nao"):
            e[k["id"]] = bool(e.get(k["id"], False))
        elif k["inteiro"]:
            if _n(e, k["id"], nome, k["minimo"]) != int(e[k["id"]]):
                raise ErroCaso(f"{nome}: o valor tem de ser inteiro")
            e[k["id"]] = int(e[k["id"]])
        else:
            _n(e, k["id"], nome, 0, k["id"] != "o")
    if e["forma"] == "geral":
        e["estacas"] = _pares(e["estacas"], "Centros das estacas")
        if len(e["estacas"]) < 2:
            raise ErroCaso("O grupo precisa de pelo menos 2 estacas")
    if e["forma"] in ("circular", "eliptica") and min(e.get("r", 1e9) if e["forma"] == "circular" else 1e9, *((e["a"], e["b"]) if e["forma"] == "eliptica" else (1e9,))) <= e["o"] + e["d"] / 2:
        raise ErroCaso("O bloco é pequeno demais para o diâmetro e a folga das estacas")
    pol, est = E.gerar(e)
    if len(est) < 2:
        raise ErroCaso("O grupo precisa de pelo menos 2 estacas")
    esp = min(math.dist(p, q) for i, p in enumerate(est) for q in est[:i])
    if esp <= e["d"]:
        raise ErroCaso(f"As estacas se sobrepõem: espaçamento de {esp:.2f} m para diâmetro de {e['d']:.2f} m")
    fora = [i + 1 for i, p in enumerate(est) if not E.dentro(p, pol) or min(E.dist_seg(p, a, b) for a, b in zip(pol, pol[1:] + pol[:1])) < e["d"] / 2 - 1e-6]
    if fora:
        raise ErroCaso("Estacas fora do bloco: " + ", ".join(map(str, fora)))
    area, cx, cy = E.area_centro(pol)
    area = E.area_exata(e) or area
    pos = E.posicoes(est, e["forma"] in ("circular", "eliptica", "poligonal"))
    xs, ys = [p[0] for p in pol], [p[1] for p in pol]
    c["planta"] = {"contorno": pol, "area": area, "cx": cx, "cy": cy, "esp": esp, "Bx": max(xs) - min(xs), "By": max(ys) - min(ys),
                   "estacas": [{"n": i + 1, "x": x, "y": y, "posicao": p} for i, ((x, y), p) in enumerate(zip(est, pos))]}
    viz = [min(math.dist(p, q) for j, q in enumerate(est) if j != i) for i, p in enumerate(est)]
    c["recusa_geo5"] = None
    if esp < 1.5 * e["d"] - 1e-9 or max(viz) > 6 * e["d"] + 1e-9:
        i = viz.index(max(viz)) + 1
        c["recusa_geo5"] = (f"A estaca {i} fica a {max(viz):.2f} m da vizinha mais próxima, mais que 6d" if max(viz) > 6 * e["d"] else f"O espaçamento de {esp:.2f} m é menor que 1,5d").replace(".", ",")
        c["avisos"].append(c["recusa_geo5"] + ". O GEO5 não aceita essa distância; o cálculo manual segue sem a conferência.")


def _modulos(c):
    """Curvas kh (z a partir da cabeça da estaca) e kv, em kN/m³, e mola da base em kN/m."""
    m, g, d = c["molas"], c["geometria"], c["estrutura"]["d"]
    l, h = g["l"], g["h"]
    if m["contorno"] not in ("flutuante", "apoiada", "engastada"):
        raise ErroCaso("Escolha a condição de contorno das estacas")
    if m["contorno"] == "flutuante":
        _n(m, "kp", "kp: mola da base", 0)
        m["kv"] = sorted(_pares(m["kv"], "kv: módulo vertical"))
    else:
        m["kv"], m["kp"] = [], 0.0
    t = m["kh_tipo"]
    if t not in MODULO:
        raise ErroCaso("Escolha o módulo de reação horizontal")
    if t == "input":
        kh = sorted(_pares(m["kh"], "kh: módulo horizontal"))
    else:
        kh = []
        beta = 1 + 2 * math.tan(math.radians(_n(m, "beta", "β: ângulo de dispersão", 0, False, 60))) if t in ("linear", "constant") else None
        nz = [i * l / 20 for i in range(21)]
        cortes = sorted({*nz, *(z for cm in c["camadas"] for z in (cm["z_base"] - g["z_cab"] - 1e-6, cm["z_base"] - g["z_cab"]) if 0 < z < l),
                         *((h - 1e-6, h) if h > 1e-6 else ())})
        Ip = math.pi * d ** 4 / 64
        for z in cortes:
            zs = max(z - h, 0.0)              # profundidade abaixo do terreno acabado
            if z < h - 1e-9:
                kh.append((z, 0.0))
                continue
            cm = camada(c, z + g["z_cab"])
            f = lambda k, nome: _n(cm, k, f"{nome} da camada {cm['nome']}", 0, True)  # noqa: E731
            if t == "constant":
                v = 3 * f("Edef", "Edef") / (2 * d * beta)
            elif t == "linear":
                v = f("k", "k (Bowles)") * (0.308 + 1.584 * d / l) * zs / (d * beta * l)
            elif t == "csn":
                v = 2 * f("Edef", "Edef") / (3 * d) if cm["tipo"] == "coesivo" else f("nh", "nh") * zs / d
            elif t == "matlock":
                v = f("nh", "nh") * zs / d
            else:
                Es, nu = f("Edef", "E do solo"), cm["nu"]
                v = 0.65 / d * (Es / c["material"]["Ecm"] * d ** 4 / Ip) ** (1 / 12) * Es / (1 - nu * nu)
            kh.append((z, v))
        kh = [(z, v) for z, v in kh]
    for nome, tab in (("kh", kh), ("kv", m["kv"] or [(0, 0)])):
        if not tab or any(z < -1e-9 or z > l + 1e-6 or v < 0 for z, v in tab):
            raise ErroCaso(f"{nome}: profundidades entre 0 e l = {l:g} m e valores a partir de zero")
    m["kh_tab"], m["kv_tab"] = [(z, v * 1000) for z, v in kh], [(z, v * 1000) for z, v in m["kv"]]
    if m["contorno"] == "flutuante" and not m["kp"] and not any(v for _, v in m["kv"]):
        raise ErroCaso("Estaca flutuante sem rigidez vertical: informe kp ou kv")
    if not any(v for _, v in kh):
        raise ErroCaso("kh: sem rigidez horizontal, a estaca não se apoia no solo")


def camada(c, z):
    return next((cm for cm in c["camadas"] if z <= cm["z_base"] + 1e-9), c["camadas"][-1])


def normalizar(entrada):
    c = copy.deepcopy(entrada)
    c["avisos"] = []
    for k, v in {"nome": "Grupo de estacas", "obra": "", "autor": ""}.items():
        c.setdefault(k, v)
    if c.get("analise") not in ("molas", "coesivo", "nao_coesivo"):
        raise ErroCaso("Escolha o tipo de análise")
    _estrutura(c)
    g, d = c["geometria"], c["estrutura"]["d"]
    _n(g, "hz", "hz: profundidade abaixo do terreno original", 0)
    _n(g, "h", "h: trecho da estaca acima do terreno acabado", 0)
    _n(g, "t", "t: espessura do bloco", 0, True)
    _n(g, "l", "l: comprimento das estacas", 0, True)
    if g["h"] >= g["l"]:
        raise ErroCaso("h tem de ser menor que o comprimento l das estacas")
    g["z_cab"] = g["hz"] - g["h"]
    g["z_ponta"] = g["z_cab"] + g["l"]
    mat = c["material"]
    _n(mat, "gama", "γ: peso específico da estrutura", 0, True)
    _n(mat, "fck", "fck", 20, False, 90)
    _n(mat, "Ecm", "Ecm: módulo do concreto", 0, True)
    _n(mat, "G", "G: módulo de cisalhamento", 0, True)
    z = 0.0
    if not c.get("camadas"):
        raise ErroCaso("Informe pelo menos uma camada de solo")
    nomes = set()
    for i, cm in enumerate(c["camadas"]):
        cm["nome"] = str(cm.get("nome") or "").strip() or f"Solo {i + 1}"
        if cm["nome"] in nomes:
            raise ErroCaso(f"Há duas camadas com o nome {cm['nome']}; dê nomes diferentes")
        nomes.add(cm["nome"])
        ult = i == len(c["camadas"]) - 1
        cm["z_topo"] = z
        if not ult:
            z += _n(cm, "espessura", f"espessura da camada {cm['nome']}", 0, True)
        cm["z_base"] = 1e9 if ult else z
        for k, n in (("gamma", "γ"), ("gamma_sat", "γsat")):
            _n(cm, k, f"{n} da camada {cm['nome']}", 0, True)
        if cm["gamma_sat"] <= GAMMA_W:
            raise ErroCaso(f"γsat da camada {cm['nome']} tem de ser maior que o da água")
        _n(cm, "nu", f"ν da camada {cm['nome']}", 0, False, 0.5)
        _n(cm, "Eoed", f"Eoed da camada {cm['nome']}", 0, True)
        if c["analise"] == "nao_coesivo":
            if cm.get("tipo") == "coesivo":
                _n(cm, "cu", f"cu da camada {cm['nome']}", 0, True)
                _n(cm, "alfa", f"α da camada {cm['nome']}", 0)
            else:
                _n(cm, "phi", f"φef da camada {cm['nome']}", 0, True, 50)
                _n(cm, "delta", f"δ da camada {cm['nome']}", 0, False, 50)
                _n(cm, "K", f"K da camada {cm['nome']}", 0, True)
        elif c["analise"] == "coesivo":
            _n(cm, "cu", f"cu da camada {cm['nome']}", 0, True)
    na = c.get("NA")
    c["NA"] = None if na in (None, "") else _n(c, "NA", "NA: nível d'água", 0)
    if not c.get("cargas"):
        raise ErroCaso("Informe pelo menos uma carga")
    vistos = set()
    for i, q in enumerate(c["cargas"]):
        for k, v in CARGA.items():
            q.setdefault(k, v)
        q["nome"] = str(q["nome"]).strip() or f"Carga {i + 1}"
        if q["nome"] in vistos:
            raise ErroCaso(f"Há duas cargas com o nome {q['nome']}; dê nomes diferentes")
        vistos.add(q["nome"])
        for k in ("N", "Mx", "My", "Hx", "Hy", "Mz"):
            _n(q, k, f"{k} da carga {q['nome']}")
    if not any(q["tipo"] == "design" for q in c["cargas"]):
        raise ErroCaso("Informe pelo menos uma carga do tipo design (de projeto)")
    c["peso_estaca"] = bool(c.get("peso_estaca"))
    c["Gcap"] = c["planta"]["area"] * g["t"] * mat["gama"]
    c["Wp"] = len(c["planta"]["estacas"]) * math.pi * d * d / 4 * g["l"] * mat["gama"] if c["peso_estaca"] else 0.0
    if c["analise"] == "molas":
        _modulos(c)
        a = c["armadura"]
        for k, n in (("fyk", "fyk"), ("fywk", "fyk da armadura transversal"), ("gama_c", "γc"), ("gama_s", "γs"), ("fi", "diâmetro das barras"),
                     ("cob", "cobrimento"), ("fi_t", "diâmetro do estribo"), ("s_t", "espaçamento do estribo")):
            _n(a, k, n, 0, True)
        if _n(a, "n", "número de barras", 6) != int(a["n"]):
            raise ErroCaso("O número de barras tem de ser inteiro")
        a["n"] = int(a["n"])
    else:
        _n(c, "SF", "SFcp: fator de segurança do grupo", 0, True)
        if c["analise"] == "nao_coesivo":
            cap = c.setdefault("capacidade", {})
            cap["Nq"] = None if cap.get("Nq") in (None, "") else _n(cap, "Nq", "Nq: coeficiente de capacidade da ponta", 0, True)
            if cap.get("execucao") not in ("cravada", "escavada"):
                raise ErroCaso("Escolha a execução da estaca (cravada ou escavada)")
            _n(cap, "kdc", "kdc: coeficiente da profundidade crítica", 0, True)
            _n(cap, "Nc", "Nc: coeficiente de capacidade da ponta em solo coesivo", 0, True)
            _n(cap, "slim", "slim: recalque máximo", 0, True)
            for cm in c["camadas"]:
                cm["tipo"] = "coesivo" if cm.get("tipo") == "coesivo" else "nao_coesivo"
                _n(cm, "Es", f"Es da camada {cm['nome']}", 0, True)
            ef = c.get("eficiencia") or {}
            if ef.get("tipo") not in ("la_barre", "seiler", "ufc", "input"):
                raise ErroCaso("Escolha o método da eficiência do grupo")
            if ef["tipo"] == "input":
                _n(ef, "valor", "ηg: eficiência do grupo", 0.5, False, 1)
            elif ef["tipo"] != "ufc" and c["estrutura"]["forma"] != "retangular":
                raise ErroCaso("La Barré e Seiler-Keeney pedem estacas em linhas e colunas. Nesta forma use a UFC 3-220-01A ou informe ηg")
    return c
