"""Otimizador do grupo de estacas: módulo opcional, usado só pela aba Otimizador. O resto do programa não depende dele.

Varre as faixas que o usuário informou, verifica cada grupo pelo cálculo manual e devolve opções para comparar. Nada é escolhido
pelo usuário: a lista mostra medidas, consumo e a utilização de cada verificação (solicitação dividida pelo limite; 1,00 é o limite).

Critérios:
- consumo: volume de concreto (estacas mais bloco) e aço das estacas; com preços unitários informados, o custo no lugar dos dois;
- utilização de comparação: a maior entre as verificações de resistência, capacidade e deslocamento;
- econômica: menor consumo; conservadora: menor utilização de comparação; equilibrada: a mais próxima do ponto ideal
  (menor consumo e menor utilização ao mesmo tempo) entre as opções da fronteira, com cada eixo levado à escala de 0 a 1;
- fronteira: opções em que não dá para melhorar um critério sem piorar outro.
"""
from __future__ import annotations

import copy
import itertools
import math
import threading
import time

from . import analitica, calculo
from .caso import ErroCaso, normalizar

MAX_COMB = 20000            # só protege o computador de uma busca sem fim
ACO = 7850.0                # kg/m³
VARIAVEIS = {
    "retangular": ["nx", "ny", "ex", "ey", "d", "l", "t"],
    "circular": ["n", "e", "d", "l", "t"],
}
ROTULOS = {"nx": "nx: número de estacas em x", "ny": "ny: número de estacas em y", "n": "n: número de estacas no círculo", "ex": "sx/d: espaçamento em x, em diâmetros",
           "ey": "sy/d: espaçamento em y, em diâmetros", "e": "s/d: espaçamento no círculo, em diâmetros", "d": "d: diâmetro (m)", "l": "l: comprimento (m)", "t": "t: espessura do bloco (m)"}
INTEIROS = {"nx": 1, "ny": 1, "n": 2}


def _num(v, nome, minimo=0.0, estrito=True):
    """Número opcional: vazio vira None."""
    if v in (None, ""):
        return None
    try:
        v = float(str(v).replace(",", "."))
    except ValueError:
        raise ErroCaso(f"Otimizador, {nome}: escreva um número") from None
    if not math.isfinite(v) or v < minimo or (estrito and v <= minimo):
        raise ErroCaso(f"Otimizador, {nome}: o valor tem de ser {'maior que' if estrito else 'de'} {minimo:g}{'' if estrito else ' para cima'}")
    return v


def variaveis(forma):
    return VARIAVEIS.get(forma, ["d", "l", "t"])


def atuais(c):
    """Valores do caso aberto nas variáveis do otimizador."""
    e, g = c["estrutura"], c["geometria"]
    v = {"d": e["d"], "l": g["l"], "t": g["t"]}
    if e["forma"] == "retangular":
        v.update(nx=e["nx"], ny=e["ny"], ex=e["sx"] / e["d"], ey=e["sy"] / e["d"])
    elif e["forma"] == "circular":
        v.update(n=e["n"], e=2 * (e["r"] - e["o"] - e["d"] / 2) * math.sin(math.pi / e["n"]) / e["d"])
    return {k: v[k] for k in variaveis(e["forma"])}


def faixa(o, k):
    """Valores da variável: a lista, se houver; senão mínimo, máximo e passo. None se nada foi informado."""
    o, nome = (o.get("faixas") or {}).get(k) or {}, ROTULOS[k].split(":")[0]
    if str(o.get("lista") or "").strip():
        vals = [_num(x.strip(), nome) for x in str(o["lista"]).split(";") if x.strip()]
    else:
        a, b, p = (_num(o.get(x), f"{nome}, {r}") for x, r in (("min", "mínimo"), ("max", "máximo"), ("passo", "passo")))
        if a is None and b is None:
            return None
        if a is None or b is None or b < a or (b > a and p is None):
            raise ErroCaso(f"Otimizador, {nome}: informe mínimo, máximo e passo, com o mínimo menor que o máximo")
        n = 0 if b == a else int((b - a) / p + 1e-6)
        if n > MAX_COMB:
            raise ErroCaso(f"Otimizador, {nome}: o passo é pequeno demais para a faixa")
        vals = [round(a + i * p, 4) for i in range(n + 1)]
    if k in INTEIROS and any(v != int(v) or v < INTEIROS[k] for v in vals):
        raise ErroCaso(f"Otimizador, {nome}: use números inteiros a partir de {INTEIROS[k]}")
    return sorted({int(v) if k in INTEIROS else v for v in vals})


def opcoes(c):
    """Lê e confere as opções do otimizador."""
    o = c.get("otimizador") or {}
    lim, pil, pre = o.get("limites") or {}, o.get("pilar") or {}, o.get("precos") or {}
    cap = {"molas": o.get("capacidade")}.get(c["analise"], c["analise"])
    if cap not in ("nao_coesivo", "coesivo", "nenhuma"):
        raise ErroCaso("Otimizador: escolha como verificar a capacidade do solo. O método das molas sozinho não verifica se o solo suporta a carga")
    ax, ay = _num(pil.get("ax"), "pilar em x"), _num(pil.get("ay"), "pilar em y")
    if (ax is None) != (ay is None):
        raise ErroCaso("Otimizador: informe as duas medidas do pilar ou deixe as duas em branco")
    return {"capacidade": cap, "pilar": None if ax is None else (ax, ay), "folga": _num(o.get("folga"), "folga do bloco", 0, False),
            "limites": {k: _num(lim.get(k), n) for k, n in (("recalque", "recalque máximo"), ("horizontal", "deslocamento horizontal máximo"), ("rotacao", "rotação máxima"), ("sigma", "tensão máxima no concreto"))},
            "tracao": bool(o.get("tracao")), "dimensiona": o.get("dimensiona") is not False, "dmax": _num(o.get("dmax"), "diâmetro do agregado") or 0.0,
            "precos": {k: _num(pre.get(k), n, 0, False) for k, n in (("estaca", "preço do concreto da estaca"), ("bloco", "preço do concreto do bloco"), ("aco", "preço do aço"), ("perfuracao", "preço da perfuração"))}}


def _cortar(tab, l):
    """Tabela profundidade x módulo levada ao comprimento l: corta o que passa da ponta e repete o último valor até ela."""
    from .caso import _pares
    from .molas import interp
    pts = sorted(_pares(tab, "módulo de reação"))
    return [list(p) for p in pts if p[0] < l - 1e-9] + [[l, interp(pts, l)]]


def montar(c0, v, op):
    """Caso novo com as medidas v; o bloco acompanha as estacas, mantendo a folga além da face delas."""
    c = copy.deepcopy(c0)
    e, g = c["estrutura"], c["geometria"]
    d = v["d"]
    cima = lambda x: math.ceil(x * 100 - 1e-6) / 100  # noqa: E731  (medidas com 2 casas, como no GEO5)
    if e["forma"] == "retangular":
        ox, oy = (op["folga"],) * 2 if op["folga"] is not None else [(e[b] - (e[n] - 1) * e[s] - e["d"]) / 2 for b, n, s in (("bx", "nx", "sx"), ("by", "ny", "sy"))]
        e.update(nx=v["nx"], ny=v["ny"], sx=cima(v["ex"] * d), sy=cima(v["ey"] * d))
        e.update(bx=cima((e["nx"] - 1) * e["sx"] + d + 2 * ox), by=cima((e["ny"] - 1) * e["sy"] + d + 2 * oy))
    else:
        if op["folga"] is not None and "o" in e:
            e["o"] = op["folga"]
        if e["forma"] == "circular":
            e.update(n=v["n"], r=cima(v["e"] * d / 2 / math.sin(math.pi / v["n"]) + d / 2 + e["o"]))
    e["d"] = d
    if c["analise"] == "molas" and v["l"] != g["l"]:
        m = c["molas"]
        for k, usa in (("kh", m["kh_tipo"] == "input"), ("kv", m["contorno"] == "flutuante")):
            if usa:
                m[k] = _cortar(m[k], v["l"])
    g.update(l=v["l"], t=v["t"])
    return c


def _capacidade(c, op, N_estaca=None):
    """Verificações do solo; o limite é a resistência dividida pelo fator de segurança SFcp. N_estaca: carga da estaca mais carregada (método das molas)."""
    if op["capacidade"] == "nenhuma":
        return []
    k = {**copy.deepcopy(c), "analise": op["capacidade"]}
    n, SF, Vd = len(c["planta"]["estacas"]), c["SF"], max(q["N"] for q in c["cargas"]) + c["Gcap"] + c["Wp"]
    out, eta = [], 1.0
    if op["capacidade"] == "nao_coesivo":
        R1 = analitica.isolada(k)["Rc"]
        eta = analitica.eficiencia(k)["eta"]
        out.append(("Capacidade do grupo", Vd, n * R1 * eta / SF, "kN"))
    else:
        for cm in k["camadas"]:
            cm.update(tipo="coesivo", alfa=analitica.alfa_navfac(cm["cu"]))
        R1 = analitica.isolada(k)["Rc"]
        out += [("Capacidade do bloco de terra", Vd, analitica.bloco(k)["Rg"] / SF, "kN"), ("Soma das estacas isoladas", Vd, n * R1 / SF, "kN")]
    if N_estaca is not None:
        out.append(("Estaca mais carregada", N_estaca, R1 * eta / SF, "kN"))
    return out


def _barras(c, cargas, alvo, op, cache):
    """Números de barras que atendem: o menor, e o menor que não deixa a flexão ser a verificação mais apertada (até onde cabe na seção)."""
    a, d = c["armadura"], c["estrutura"]["d"]

    def ver(n):
        k = (d, n)
        sec = cache.get(k) or cache.setdefault(k, calculo.secao(c, n))
        pior, Vd, cis, arm = calculo.armar(c, cargas, sec)
        return n, sec, pior["uso"], Vd / min(cis["VRd2"], cis["VRd3"]), arm

    if not op["dimensiona"]:
        return [ver(a["n"])]
    rs = d / 2 - (a["cob"] + a["fi_t"] + a["fi"] / 2) / 1000
    livre = max(20.0, a["fi"], 1.2 * op["dmax"]) / 1000               # NBR 6118, 18.4.2.2
    if rs <= 0:
        return []
    nmax = int(math.pi / math.asin(min(1.0, (a["fi"] / 1000 + livre) / (2 * rs))) + 1e-9)
    if nmax < 6:
        return []

    def menor(serve):
        lo, hi = 6, nmax
        if not serve(ver(hi)):
            return None
        while lo < hi:
            m = (lo + hi) // 2
            lo, hi = (lo, m) if serve(ver(m)) else (m + 1, hi)
        return ver(lo)

    minimo = lambda x: x[4]["rho"] >= x[4]["min"] - 1e-12  # noqa: E731
    base = menor(lambda x: minimo(x) and x[2] <= 1)
    if base is None:
        return [ver(nmax)]
    if alvo <= 0:                           # sem outra verificação para comparar, não há por que pôr mais aço
        return [base]
    folgada = menor(lambda x: minimo(x) and x[2] <= max(alvo, base[3]))
    if folgada is None:
        folgada = ver(nmax)
    return [base] if folgada[0] == base[0] or not folgada[4]["ok"] else [base, folgada]


def avaliar(entrada, op, cache, atual=False):
    """Opções que saem de um grupo (uma por armadura); atual: o caso aberto, com a armadura dele. Cada verificação: nome, solicitação, limite, unidade e utilização."""
    op = {**op, "dimensiona": op["dimensiona"] and not atual}
    c = normalizar(entrada)
    if c["recusa_geo5"]:
        raise ErroCaso("espaçamento fora do que o GEO5 aceita (1,5d a 6d)")
    p, g, e, lim = c["planta"], c["geometria"], c["estrutura"], op["limites"]
    n, d = len(p["estacas"]), e["d"]
    Ac = math.pi * d * d / 4
    ver, extra = [], {}

    def add(nome, sol, limite, un, conta=True):
        ver.append({"nome": nome, "sol": float(sol), "lim": float(limite), "un": un, "uso": float(sol / limite) if limite > 0 else math.inf, "conta": conta})

    if op["pilar"]:                         # NBR 6118, 22.7.1 e 22.6.1: exigência de forma, não é folga de segurança
        add("Bloco rígido: altura mínima", max(p["Bx"] - op["pilar"][0], p["By"] - op["pilar"][1], 0) / 3, g["t"], "m", False)
    molas = c["analise"] == "molas"
    for x in _capacidade(c, op):
        add(*x)
    if molas and not atual and any(x["uso"] > 1 for x in ver):              # já reprovou no que é rápido de calcular
        return [_opcao(entrada, c, ver, extra, Ac, None)]
    serv = [q for q in c["cargas"] if q["tipo"] == "service"]
    if not molas:
        Nmed = (max(q["N"] for q in c["cargas"]) + c["Gcap"] + c["Wp"]) / n
        if c["analise"] == "nao_coesivo":
            s = analitica.curva_recalque(c, analitica.isolada(c))
            if serv:
                extra["recalque"] = s["s"] * 1000
                add("Recalque máximo (slim)", s["s"] * 1000, s["slim"] * 1000, "mm")
        elif serv:
            extra["recalque"] = analitica.fundacao_equivalente(c, analitica.bloco(c))["s"] * 1000
        if lim["recalque"] and "recalque" in extra:
            add("Recalque do grupo", extra["recalque"], lim["recalque"], "mm")
        if lim["sigma"]:
            add("Tensão média no concreto", Nmed / Ac / 1000, lim["sigma"], "MPa")
        return [_opcao(entrada, c, ver, extra, Ac, None)]
    _, cargas, _ = calculo.esforcos_molas(c)
    Nmax, Nmin = max(q["Nmax"] for q in cargas), min(q["Nmin"] for q in cargas)
    extra.update(Nmax=Nmax, Nmin=Nmin)
    for x in _capacidade(c, op, Nmax)[-1:]:
        add(*x)
    if not op["tracao"] and Nmin < -1e-6:
        ver.append({"nome": "Estaca tracionada", "sol": -float(Nmin), "lim": 0.0, "un": "kN", "uso": math.inf, "conta": True})
    if lim["sigma"]:
        add("Tensão média no concreto", Nmax / Ac / 1000, lim["sigma"], "MPa")
    for k, nome, un in (("recalque", "Recalque do bloco", "mm"), ("horizontal", "Deslocamento horizontal", "mm"), ("rotacao", "Rotação", "°")):
        vs = [q[k] for q in cargas if q["tipo"] == "service"]
        if vs:
            extra[k] = float(max(vs))
            if lim[k]:
                add(nome, extra[k], lim[k], un)
    alvo = max((x["uso"] for x in ver if x["conta"]), default=0.0)
    if alvo > 1 and not atual:
        return [_opcao(entrada, c, ver, extra, Ac, None)]
    saida, fixas = [], ver
    armas = _barras(c, cargas, alvo, op, cache)
    if not armas:
        raise ErroCaso("as barras não cabem na seção da estaca")
    for nb, sec, uf, uv, arm in armas:
        ver = list(fixas)
        add("Flexão composta", uf, 1.0, "")
        add("Força cortante", uv, 1.0, "")
        add("Armadura mínima", arm["min"] * 100, arm["rho"] * 100, "%", False)
        add("Armadura máxima", arm["rho"] * 100, arm["max"] * 100, "%", False)
        saida.append(_opcao(entrada, c, ver, extra, Ac, (nb, sec)))
    return saida


def _opcao(entrada, c, ver, extra, Ac, arma):
    e, g, a = c["estrutura"], c["geometria"], c.get("armadura") or {}
    n = len(c["planta"]["estacas"])
    aco = 0.0
    novo = entrada
    if arma:
        nb, sec = arma
        fe = e["d"] - 2 * a["cob"] / 1000 - a["fi_t"] / 1000          # eixo do estribo
        aco = n * g["l"] * ACO * (sec.As + math.pi * fe * math.pi * a["fi_t"] ** 2 / 4e6 / (a["s_t"] / 1000))
        novo = {**entrada, "armadura": {**entrada["armadura"], "n": nb}}
        extra = {**extra, "barras": nb, "rho": 100 * sec.As / sec.Ac}
    conta = [x for x in ver if x["conta"]]
    gov = max(conta, key=lambda x: x["uso"], default=None)
    P = c["planta"]
    return {"caso": novo, "ver": ver, "ok": all(x["uso"] <= 1 + 1e-9 for x in ver), "uso": gov["uso"] if gov else None, "governa": gov["nome"] if gov else None, "estacas": n, "d": e["d"], "l": g["l"], "t": g["t"],
            "bx": P["Bx"], "by": P["By"], "arranjo": f"{e['nx']} x {e['ny']}" if e["forma"] == "retangular" else str(n), "esp": P["esp"], **extra,
            "vol_estacas": n * Ac * g["l"], "vol_bloco": P["area"] * g["t"], "volume": n * Ac * g["l"] + P["area"] * g["t"], "aco": aco, "perfuracao": n * g["l"]}


def _custo(o, pre):
    if all(v is None for v in pre.values()):
        return None
    return sum((pre[k] or 0) * o[q] for k, q in (("estaca", "vol_estacas"), ("bloco", "vol_bloco"), ("aco", "aco"), ("perfuracao", "perfuracao")))


def fronteira(ops, eixos):
    """Opções não dominadas: nenhuma outra é igual ou melhor em todos os eixos e melhor em algum."""
    ordem = sorted(ops, key=lambda o: [o[k] for k in eixos])
    out = []
    for o in ordem:                         # quem domina vem antes na ordem; iguais em tudo ficam com o primeiro
        if not any(all(q[k] <= o[k] + 1e-9 for k in eixos) for q in out):
            out.append(o)
    return out


def escolher(ops, eixos):
    """Marca econômica, conservadora e equilibrada, e ordena a fronteira pela distância ao ponto ideal."""
    fr = fronteira(ops, eixos)
    if not fr:
        return []
    faixas = {k: (min(o[k] for o in fr), max(o[k] for o in fr)) for k in eixos}
    # os eixos de consumo pesam juntos o mesmo que a utilização
    peso = {k: 1.0 if k == "uso" else 1.0 / (len(eixos) - 1) for k in eixos}
    for o in fr:
        o["dist"] = math.sqrt(sum(peso[k] * ((o[k] - a) / (b - a) if b - a > 1e-12 else 0.0) ** 2 for k, (a, b) in faixas.items()))
        o["marcas"] = []
    econ = min(fr, key=lambda o: [o[k] for k in eixos])
    cons = min(fr, key=lambda o: (o["uso"], *(o[k] for k in eixos[:-1])))
    resto = [o for o in fr if o is not econ and o is not cons]
    econ["marcas"].append("econômica")
    cons["marcas"].append("conservadora")
    if resto:
        min(resto, key=lambda o: o["dist"])["marcas"].append("equilibrada")
    return sorted(fr, key=lambda o: o["dist"])


def avisos(c, op, fx):
    av, m = [], c.get("molas") or {}
    if op["capacidade"] == "nenhuma":
        av.append("A capacidade do solo não foi verificada. O comprimento e o número de estacas que aparecem aqui atendem só às verificações listadas.")
    if op["capacidade"] == "coesivo":
        av.append("Em solo não drenado a busca exige também a soma das estacas isoladas, com α da NAVFAC DM 7.2 a partir do cu. Só o bloco de terra levaria a poucas estacas muito afastadas.")
    if c["analise"] == "molas":
        if "d" in fx and m.get("kh_tipo") == "input":
            av.append("O kh foi informado por profundidade e fica igual para todos os diâmetros. Para ele acompanhar o diâmetro, escolha Matlock e Reese, Vesić ou outro método na aba Molas.")
        if ("d" in fx or "l" in fx) and m.get("contorno") == "flutuante":
            av.append("A mola da base kp e a tabela kv são as informadas e não mudam com o diâmetro. Quando o comprimento passa da tabela, vale o último valor dela.")
    else:
        av.append("Nesta análise só a carga vertical é verificada. A armadura e os esforços horizontais pedem o método das molas.")
    if not op["pilar"]:
        av.append("Sem as medidas do pilar, a altura mínima para o bloco ser rígido não foi verificada.")
    falta = [n for k, n in (("recalque", "recalque"), ("horizontal", "deslocamento horizontal"), ("rotacao", "rotação")) if not op["limites"][k] and (c["analise"] == "molas" or k == "recalque" and c["analise"] == "coesivo")]
    if falta:
        av.append("Sem limite informado, estes valores aparecem na tabela mas não reprovam nenhuma opção: " + ", ".join(falta) + ".")
    pre = op["precos"]
    if any(v is not None for v in pre.values()):
        zero = [n for k, n in (("estaca", "concreto das estacas"), ("bloco", "concreto do bloco"), ("aco", "aço"), ("perfuracao", "perfuração")) if pre[k] is None]
        if zero:
            av.append("Itens sem preço, fora do custo: " + ", ".join(zero) + ".")
    av.append("A armadura do bloco não é calculada pelo programa e não entra no consumo.")
    return av


def preparar(entrada):
    """Confere tudo antes de começar: caso, opções e faixas."""
    c = normalizar(entrada)
    op, at = opcoes(c), atuais(c)
    if op["capacidade"] != c["analise"] and op["capacidade"] != "nenhuma":
        k = copy.deepcopy(entrada)
        k["analise"] = op["capacidade"]
        for cm in k["camadas"]:
            if cm.get("Es") in (None, ""):
                cm["Es"] = 1.0              # só entra na curva de recalque, que esta verificação não usa
        k = normalizar(k)
        entrada = {**copy.deepcopy(entrada), "SF": k["SF"], "camadas": [{**a, "tipo": b["tipo"]} if "tipo" in b else a for a, b in zip(entrada["camadas"], k["camadas"])]}
        for q in ("capacidade", "eficiencia"):
            if q in k:
                entrada[q] = k[q]
    fx = {k: v for k in at if (v := faixa(c.get("otimizador") or {}, k)) is not None}
    if not fx:
        raise ErroCaso("Otimizador: informe a faixa de pelo menos uma medida")
    n = math.prod(len(v) for v in fx.values())
    if n > MAX_COMB:
        raise ErroCaso(f"Otimizador: são {n} combinações, acima do limite de {MAX_COMB}. Aumente os passos ou reduza as faixas")
    return entrada, c, op, at, fx, n


def buscar(entrada, avanco=lambda k, n, passam: True):
    """avanco(k, n, passam) devolve False para interromper."""
    entrada, c, op, at, fx, total = preparar(entrada)
    entrada = {k: v for k, v in entrada.items() if k != "otimizador"}
    cache, bons, motivos, reprovadas, feitas = {}, [], {}, 0, 0
    completo = True
    for vals in itertools.product(*fx.values()):
        if avanco(feitas, total, len(bons)) is False:
            completo = False
            break
        feitas += 1
        v = {**at, **dict(zip(fx, vals))}
        try:
            ops = avaliar(montar(entrada, v, op), op, cache)
        except (ErroCaso, ArithmeticError, ValueError) as ex:
            m = str(ex) if isinstance(ex, ErroCaso) else "o cálculo não fecha"
            m = "medidas impossíveis: " + m.split(":")[0] if "sobrep" in m or "fora do bloco" in m or "pequeno demais" in m else m
            motivos[m] = motivos.get(m, 0) + 1
            reprovadas += 1
            continue
        ok = [o for o in ops if o["ok"]]
        bons += ok
        if not ok:
            reprovadas += 1
            for x in ops[0]["ver"]:
                if x["uso"] > 1 + 1e-9:
                    motivos[x["nome"]] = motivos.get(x["nome"], 0) + 1
    com_preco = any(v is not None for v in op["precos"].values())
    try:                                    # o caso aberto, do jeito que está, para comparar
        atual = avaliar(entrada, op, {}, atual=True)[0]
    except (ErroCaso, ArithmeticError, ValueError):
        atual = None
    for o in bons + ([atual] if atual else []):
        o["custo"] = _custo(o, op["precos"])
        o["uso"] = 0.0 if o["uso"] is None else o["uso"]
    eixos = ("custo", "uso") if com_preco else ("volume", "aco", "uso") if c["analise"] == "molas" else ("volume", "uso")
    fr = escolher(bons, eixos)
    return {"total": total, "feitas": feitas, "completo": completo, "reprovadas": reprovadas, "opcoes": len(bons), "motivos": sorted(motivos.items(), key=lambda x: -x[1]), "eixos": eixos,
            "fronteira": fr, "nuvem": [[o[eixos[0]], o["uso"]] for o in bons[:: max(1, len(bons) // 1500)]], "atual": atual, "avisos": avisos(c, op, fx),
            "variadas": list(fx)}


# ------------------------------------------------------------------ servidor
ESTADO = {"rodando": False, "k": 0, "n": 0, "passam": 0, "t0": 0.0, "resultado": None, "erro": None, "parar": False}
TRAVA = threading.Lock()


def _rodar(caso):
    def avanco(k, n, passam):
        ESTADO.update(k=k, n=n, passam=passam)
        return not ESTADO["parar"]
    try:
        ESTADO["resultado"] = buscar(caso, avanco)
    except Exception as e:  # noqa: BLE001
        ESTADO["erro"] = str(e)
    finally:
        ESTADO["rodando"] = False


def atender(acao, d):
    """Pedidos da aba Otimizador: dados, iniciar, estado e parar."""
    if acao == "dados":
        c = normalizar(d["caso"])
        at = atuais(c)
        try:
            n = math.prod(len(faixa(c.get("otimizador") or {}, k) or [0]) for k in at)
        except ErroCaso:
            n = None
        return {"variaveis": [{"id": k, "nome": ROTULOS[k], "atual": v} for k, v in at.items()], "combinacoes": n}
    if acao == "iniciar":
        preparar(d["caso"])
        with TRAVA:
            if ESTADO["rodando"]:
                raise ErroCaso("Já há uma busca rodando")
            ESTADO.update(rodando=True, k=0, n=0, passam=0, t0=time.time(), resultado=None, erro=None, parar=False)
        threading.Thread(target=_rodar, args=(d["caso"],), daemon=True).start()
        return {"ok": True}
    if acao == "parar":
        ESTADO["parar"] = True
        return {"ok": True}
    if acao == "estado":
        return {**{k: ESTADO[k] for k in ("rodando", "k", "n", "passam", "resultado")}, "falha": ESTADO["erro"], "segundos": time.time() - ESTADO["t0"]}
    raise ErroCaso("Pedido desconhecido")
