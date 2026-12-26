"""Otimizador: cada opção devolvida tem de passar também no cálculo normal do programa, e os critérios têm de valer o que dizem."""
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from grupo import analitica, calculo, otimizador as O  # noqa: E402
from grupo.caso import ErroCaso, normalizar  # noqa: E402


def caso(nome, **ot):
    d = json.loads((RAIZ / "exemplos" / f"{nome}.json").read_text(encoding="utf8"))
    for k, v in json.loads((RAIZ / "exemplos" / "padrao.json").read_text(encoding="utf8")).items():
        if k in ("capacidade", "eficiencia", "SF"):
            d.setdefault(k, v)
    d["otimizador"] = ot
    return d


@pytest.fixture(scope="module")
def molas():
    return O.buscar(caso("1_molas", capacidade="nao_coesivo", folga=0.3, dmax=19, limites={"recalque": 20},
                         faixas={"nx": {"lista": "2; 3"}, "ex": {"lista": "3"}, "ey": {"lista": "3"}, "d": {"lista": "0,8; 1; 1,2"}, "l": {"min": 10, "max": 22, "passo": 6}}))


def test_opcoes_passam_no_calculo_normal(molas):
    assert molas["fronteira"] and molas["reprovadas"] > 0
    for o in molas["fronteira"]:
        r = calculo.calcular(normalizar(o["caso"]))
        c = normalizar(o["caso"])
        assert r["ok"]
        assert o["ok"] and o["uso"] <= 1
        k = {**c, "analise": "nao_coesivo"}
        R = analitica.isolada(k)["Rc"] * analitica.eficiencia(k)["eta"]
        assert o["Nmax"] * c["SF"] <= R * (1 + 1e-6)
        assert (max(q["N"] for q in c["cargas"]) + c["Gcap"] + c["Wp"]) * c["SF"] <= R * o["estacas"] * (1 + 1e-6)
        assert o["recalque"] <= 20


def test_criterios(molas):
    f = molas["fronteira"]
    por = {m: o for o in f for m in o["marcas"]}
    assert por["econômica"]["volume"] == min(o["volume"] for o in f)
    assert por["conservadora"]["uso"] == min(o["uso"] for o in f)
    assert por["equilibrada"]["dist"] == min(o["dist"] for o in f if not {"econômica", "conservadora"} & set(o["marcas"]))
    for a in f:
        assert not any(b is not a and all(b[k] <= a[k] for k in molas["eixos"]) and any(b[k] < a[k] - 1e-6 for k in molas["eixos"]) for b in f)


def test_fronteira_conhecida():
    ops = [{"volume": v, "uso": u} for v, u in ((10, 0.9), (12, 0.5), (30, 0.3), (13, 0.6), (31, 0.3))]
    f = O.escolher(ops, ("volume", "uso"))
    assert {(o["volume"], *o["marcas"]) for o in f} == {(10, "econômica"), (12, "equilibrada"), (30, "conservadora")}


def test_consumo_a_mao():
    d = caso("2_drenado", folga=0.3, precos={"estaca": 500, "perfuracao": 100}, faixas={"nx": {"lista": "2"}, "ny": {"lista": "2"}, "ex": {"lista": "3"}, "ey": {"lista": "3"}, "d": {"lista": "1"}, "l": {"lista": "20"}})
    o = O.buscar(d)["fronteira"][0]
    V = 4 * math.pi / 4 * 20
    assert (o["bx"], o["by"]) == pytest.approx((4.6, 4.6))
    assert o["vol_estacas"] == pytest.approx(V) and o["vol_bloco"] == pytest.approx(4.6 ** 2 * o["t"])
    assert o["custo"] == pytest.approx(500 * V + 100 * 80)


def test_nao_drenado_exige_soma_das_estacas():
    r = O.buscar(caso("3_nao_drenado", faixas={"l": {"min": 10, "max": 30, "passo": 20}}))
    nomes = {x["nome"] for o in r["fronteira"] + [r["atual"]] for x in o["ver"]}
    assert "Soma das estacas isoladas" in nomes


def test_tabela_acompanha_comprimento():
    assert O._cortar([[0, 10], [10, 30]], 5) == [[0, 10], [5, 20]]
    assert O._cortar([[0, 10], [10, 30]], 15) == [[0, 10], [10, 30], [15, 30]]


@pytest.mark.parametrize("ot, texto", [({"faixas": {"l": {"lista": "10"}}}, "capacidade do solo"), ({"capacidade": "nenhuma"}, "pelo menos uma"),
                                       ({"capacidade": "nenhuma", "faixas": {"l": {"min": 10, "max": 20}}}, "passo"), ({"capacidade": "nenhuma", "faixas": {"nx": {"lista": "2,5"}}}, "inteiros"),
                                       ({"capacidade": "nenhuma", "faixas": {"l": {"min": 1, "max": 200, "passo": 0.1}, "d": {"min": 0.3, "max": 2, "passo": 0.01}}}, "combinações")])
def test_mensagens(ot, texto):
    with pytest.raises(ErroCaso, match=texto):
        O.preparar(caso("1_molas", **ot))


def test_parar():
    r = O.buscar(caso("2_drenado", faixas={"l": {"min": 10, "max": 20, "passo": 1}}), lambda k, n, p: k < 3)
    assert r["feitas"] == 3 and not r["completo"]


def test_programa_nao_depende_do_modulo():
    cod = "import sys; sys.modules['grupo.otimizador'] = None; import json; from grupo import caso, calculo, servidor; calculo.calcular(caso.normalizar(json.load(open('exemplos/1_molas.json', encoding='utf8'))))"
    assert subprocess.run([sys.executable, "-c", cod], cwd=RAIZ, capture_output=True).returncode == 0
