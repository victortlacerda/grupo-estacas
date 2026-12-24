"""Método das molas contra o relatório do GEO5 2024 Pile Group (caso padrão do programa, kh e kv de 0 a 10 MN/m³, kp = 200 MN/m)."""
import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from grupo import calculo, caso  # noqa: E402

# estaca (x; y): N máx., N mín., M máx., V máx. de todas as cargas
GEO5 = {(-4, -2): (2624.41, 1420.32, 380.71, 93.82), (0, -2): (2360.41, 1407.67, 311.81, 65.49), (4, -2): (2714.04, 1455.33, 455.23, 114.02),
        (-4, 2): (2211.93, 1226.92, 455.90, 110.63), (0, 2): (1995.65, 1218.33, 366.56, 75.87), (4, 2): (2301.56, 1261.93, 519.75, 128.21)}


@pytest.fixture(scope="module")
def r():
    c = copy.deepcopy(json.loads((RAIZ / "exemplos/1_molas.json").read_text(encoding="utf-8")))
    c["material"].update(gama=23, fck=20, Ecm=25000, G=8900)
    return caso.normalizar(c), calculo.calcular(caso.normalizar(c))


def test_esforcos_por_estaca(r):
    c, r = r
    for i, e in enumerate(c["planta"]["estacas"]):
        es = [q["estacas"][i] for q in r["cargas"]]
        meu = (max(x["N"].max() for x in es), min(x["N"].min() for x in es), max(x["M"].max() for x in es), max(x["V"].max() for x in es))
        assert meu == pytest.approx(GEO5[(e["x"], e["y"])], rel=0.002)


def test_deslocamentos_de_servico(r):
    s = next(q for q in r[1]["cargas"] if q["tipo"] == "service")
    assert (s["recalque"], s["horizontal"], s["rotacao"]) == (pytest.approx(8.0, abs=0.06), pytest.approx(6.8, abs=0.06), pytest.approx(0.014, abs=0.0006))


def test_secao_circular():
    """Dimensioning do GEO5: 6 Ø 30, cobrimento de 40 mm, C20, sem estribo."""
    from grupo.concreto import Secao
    s = Secao(1.0, 6, 30, 40, 1e-6, 20, 500, 1.4, 1.15, 500)
    u, N, M = s.uso(2714.04, 519.75)
    assert (N, M) == (pytest.approx(6169.80, rel=0.004), pytest.approx(1181.53, rel=0.004))
    assert s.cortante(128.21, 200)["Vc"] == pytest.approx(466.75, rel=0.0005)
    a = s.armadura(2714.04)
    assert (100 * a["rho"], 100 * a["min"]) == (pytest.approx(0.540, abs=0.001), pytest.approx(0.4))
