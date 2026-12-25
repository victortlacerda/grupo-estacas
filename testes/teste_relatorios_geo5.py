"""Cálculo próprio contra os relatórios guardados em testes/relatorios (GEO5 2024 Pile Group, configuração Brasil)."""
import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from grupo import calculo, caso, conferir  # noqa: E402
from grupo.geo5.driver import ler_relatorio as abrir  # noqa: E402
from grupo.geo5.pilegroup import ler_relatorio  # noqa: E402

CARGA = ("N", "Mx", "My", "Hx", "Hy", "Mz")
ARM = dict(n=6, fi=30, cob=40, fi_t=1e-6)
CIRC = dict(forma="circular", r=5, n=6, o=1, centro=True)
POLI = dict(forma="poligonal", n1=5, h=10, n=3, o=1, centro=True)
CASOS = [("molas", "1_molas", {}, {}, {}), ("molas2", "1_molas", {}, {}, {}), ("circ", "1_molas", CIRC, {}, {}), ("poli", "1_molas", POLI, {}, {}),
         ("nc", "2_drenado", {}, {}, dict(kdc=1)), ("e40", "2_drenado", {}, dict(nu=[.3, .3], Eoed=[40, 40]), dict(kdc=1, slim=100)),
         ("e80", "2_drenado", {}, dict(nu=[.3, .3], Eoed=[40, 80]), dict(kdc=1, slim=100)),
         ("co", "3_nao_drenado", {}, dict(Eoed=[8, 40]), {}), ("u1", "3_nao_drenado", {}, dict(Eoed=[.4, .4]), {}), ("u2", "3_nao_drenado", {}, dict(Eoed=[.4, .4]), {}),
         ("u3", "3_nao_drenado", {}, dict(Eoed=[.4, .4]), {}), ("u4", "3_nao_drenado", {}, dict(Eoed=[.4, .4]), {})]


def montar(arq, exemplo, est, solo, cap):
    g = ler_relatorio(abrir(RAIZ / f"testes/relatorios/{arq}.txt"))
    c = copy.deepcopy(json.loads((RAIZ / f"exemplos/{exemplo}.json").read_text(encoding="utf-8")))
    c["material"].update(gama=23, fck=20, Ecm=25000, G=8900)
    c["armadura"].update(ARM)
    c["estrutura"].update(est)
    c.setdefault("capacidade", {}).update(cap)
    c["cargas"] = [{"nome": f"L{i}", **dict(zip(CARGA, q)), "tipo": "design" if i == 0 else "service"} for i, q in enumerate(g["cargas"])]
    c["geometria"].update(hz=g["hz"], l=g["l"], h=0 if arq in ("u2", "u3", "u4") else 0.5)
    for i, cm in enumerate(c["camadas"]):
        cm.update({k: v[i] for k, v in {**dict(gamma=[18.5, 17.5], gamma_sat=[20, 19.5]), **solo}.items()})
        if g["Es"]:
            cm["Es"] = g["Es"][i]
    n = caso.normalizar(c)
    return n, calculo.calcular(n), g


@pytest.mark.parametrize("caso_", CASOS, ids=[x[0] for x in CASOS])
def test_relatorio(caso_):
    c, r, g = montar(*caso_)
    m = conferir.comparar(c, r, g)
    for x in m["linhas"]:
        print(x["nome"], round(x["manual"], 3), x["geo5"], None if x["dif"] is None else round(x["dif"], 2), x["ok"])
    assert m["confere"], m["fora"]


@pytest.mark.parametrize("arq,exemplo", [("geral", "5_forma_geral"), ("circular2", "4_circular"), ("retangular2", "1_molas"), ("drenado2", "2_drenado"),
                                         ("nao_drenado2", "3_nao_drenado")])
def test_exemplo_completo(arq, exemplo):
    """Rodadas feitas pelo próprio app no GEO5."""
    c = caso.normalizar(json.loads((RAIZ / f"exemplos/{exemplo}.json").read_text(encoding="utf-8")))
    m = conferir.comparar(c, calculo.calcular(c), ler_relatorio(abrir(RAIZ / f"testes/relatorios/{arq}.txt")))
    assert m["confere"], m["fora"]


# l, Ryu, sy, resistência no recalque máximo (600 mm), lidos na tela Settlement do GEO5
SERIE = [(5, 1305.01, 8.1, 6495.12), (7.5, 3738.29, 19.2, 11652.55), (12.5, 11525.94, 43.7, 21427.47), (25, 40801.87, 96.5, 49847.39),
         (30, 52523.54, 116.4, 60368.41), (40, 75851.11, 141.9, 82587.64), (50, 99345.06, 148.0, 106753.15)]


@pytest.mark.parametrize("l,Ryu,sy,Rlim", SERIE)
def test_recalque_drenado(l, Ryu, sy, Rlim):
    c = json.loads((RAIZ / "testes/relatorios/drenado_base.json").read_text(encoding="utf-8"))
    c["geometria"]["l"], c["capacidade"]["slim"] = l, 600
    s = calculo.calcular(caso.normalizar(c))["rec"]
    assert s["Ryu"] == pytest.approx(Ryu, rel=0.005)
    assert s["sy"] * 1000 == pytest.approx(sy + 0.05, rel=0.01)
    assert s["Rlim"] == pytest.approx(Rlim, rel=0.03)
