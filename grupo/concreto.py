"""Seção circular de concreto armado em flexo-compressão e força cortante, ABNT NBR 6118. Unidades: kN, m, MPa nas tensões."""
from __future__ import annotations

import math

import numpy as np

ES = 210000.0


def ecs(fck, alfa_e):
    """Módulo secante (NBR 6118, 8.2.8), em MPa."""
    eci = alfa_e * 5600 * math.sqrt(fck) if fck <= 50 else 21500 * alfa_e * (fck / 10 + 1.25) ** (1 / 3)
    return min(0.8 + 0.2 * fck / 80, 1.0) * eci


def _par(fck):
    if fck <= 50:
        return 0.0035, 0.002, 2.0
    x = (90 - fck) / 100
    return 0.0026 + 0.035 * x ** 4, 0.002 + 0.000085 * (fck - 50) ** 0.53, 1.4 + 23.4 * x ** 4


class Secao:
    def __init__(self, d, n, fi, cob, fi_t, fck, fyk, gama_c, gama_s, fywk=None):
        """d em m; fi e fi_t em mm; cob em mm."""
        self.d, self.n, self.fi, self.fi_t = d, n, fi, fi_t
        self.fywd = (fywk or fyk) / gama_s
        self.fcd, self.fyd = fck / gama_c, fyk / gama_s
        self.fck, self.fyk, self.gama_c, self.gama_s = fck, fyk, gama_c, gama_s
        self.ecu, self.ec2, _ = _par(fck)
        self._curva = None
        self.lam = 0.8 if fck <= 50 else 0.8 - (fck - 50) / 400
        # bloco retangular; 0,9 porque a largura da seção diminui para a borda comprimida (NBR 6118, 17.2.2 e)
        self.sc = 0.9 * (0.85 if fck <= 50 else 0.85 * (1 - (fck - 50) / 200)) * self.fcd
        self.rs = d / 2 - (cob + fi_t + fi / 2) / 1000
        self.As = n * math.pi * fi ** 2 / 4 / 1e6
        self.Ac = math.pi * d * d / 4
        ys = [self.rs * math.cos(2 * math.pi * k / n) for k in range(n)]
        self.ys, self.As1 = np.array(ys), self.As / n

    def _segmento(self, a):
        """Área e momento estático (em relação ao centro) do segmento circular de altura a."""
        r = self.d / 2
        t = math.acos(max(-1.0, min(1.0, 1 - a / r)))
        return r * r * (t - math.sin(t) * math.cos(t)), 2 / 3 * (r * math.sin(t)) ** 3

    def esforcos(self, x):
        """N e M resistentes com a linha neutra à profundidade x (a partir da borda comprimida)."""
        d, ds = self.d, self.d / 2 - self.ys.min()
        c = (1 - self.ec2 / self.ecu) * d
        if x < self.ecu / (self.ecu + 0.010) * ds:
            k = 0.010 / (ds - x)                        # domínio 2: aço a 10‰
        elif x <= d:
            k = self.ecu / x                            # domínios 3 e 4
        else:
            k = self.ec2 / (x - c)                      # domínio 5
        e = lambda y: k * (x - (d / 2 - y))  # noqa: E731
        Ac, S = self._segmento(min(max(self.lam * x, 0.0), d))
        ss = np.clip(ES * e(self.ys), -self.fyd, self.fyd)
        N = self.sc * Ac + (ss * self.As1).sum()
        M = self.sc * S + (ss * self.As1 * self.ys).sum()
        return N * 1000, M * 1000

    def curva(self):
        xs = np.concatenate([-np.geomspace(100, 0.001, 40) * self.d, np.linspace(0, 1.3, 160) * self.d, np.geomspace(1.3, 200, 60) * self.d])
        return [self.esforcos(x) for x in xs]

    def Mrd(self, Nd):
        """Momento resistente para Nd (compressão positiva); None se Nd está fora do alcance da seção."""
        a, b = -200 * self.d, 200 * self.d
        if not self.esforcos(a)[0] <= Nd <= self.esforcos(b)[0]:
            return None
        for _ in range(80):
            m = (a + b) / 2
            if self.esforcos(m)[0] < Nd:
                a = m
            else:
                b = m
        return max(self.esforcos((a + b) / 2)[1], 0.0)

    def uso(self, Nd, Md):
        """Uso da seção com excentricidade constante: |0L|/|0R|, e o ponto (NRd; MRd) da curva."""
        if abs(Nd) < 1e-9 and Md < 1e-9:
            return 0.0, 0.0, 0.0
        if self._curva is None:
            xs = np.concatenate([-np.geomspace(200, 0.001, 60), np.linspace(0, 1.4, 700), np.geomspace(1.4, 400, 80)]) * self.d
            self._curva = np.array([self.esforcos(x) for x in xs])
        N, M = self._curva[:, 0], self._curva[:, 1]
        v = N * Md - M * Nd                         # muda de sinal onde a curva cruza a semirreta 0L
        for i in np.nonzero(v[:-1] * v[1:] <= 0)[0]:
            f = v[i] / (v[i] - v[i + 1]) if v[i] != v[i + 1] else 0.0
            Nr, Mr = N[i] + f * (N[i + 1] - N[i]), M[i] + f * (M[i + 1] - M[i])
            k = (Nr * Nd + Mr * Md) / (Nd * Nd + Md * Md)
            if k > 0:
                return 1 / k, float(Nr), float(Mr)
        Nr = N.max() if Nd > 0 else N.min()         # só força normal
        return Nd / Nr, float(Nr), 0.0

    def cortante(self, Vd, s_t, ramos=2):
        """Modelo I de cálculo (NBR 6118, 17.4.2.2), com bw = 0,88·D e d = 0,80·D (simplified method do GEO5); s_t em mm."""
        bw, du = 0.88 * self.d, 0.80 * self.d
        fctd = 0.7 * 0.3 * self.fck ** (2 / 3) / self.gama_c if self.fck <= 50 else 0.7 * 2.12 * math.log(1 + 0.11 * self.fck) / self.gama_c
        VRd2 = 0.27 * (1 - self.fck / 250) * self.fcd * bw * du * 1000
        Vc = 0.6 * fctd * bw * du * 1000
        Asw = ramos * math.pi * self.fi_t ** 2 / 4 / 1e6 / (s_t / 1000)
        Vsw = Asw * 0.9 * du * min(self.fywd, 435.0) * 1000
        return {"bw": bw, "d": du, "fctd": fctd, "VRd2": VRd2, "Vc": Vc, "Vsw": Vsw, "VRd3": Vc + Vsw, "Asw_s": Asw * 1e4, "ok": Vd <= VRd2 and Vd <= Vc + Vsw}

    def armadura(self, Nd):
        """Taxa de armadura e limites de pilar (NBR 6118, 17.3.5.3)."""
        r, m = self.As / self.Ac, max(0.15 * max(Nd, 0) / 1000 / (self.fyd * self.Ac), 0.004)
        return {"rho": r, "min": m, "max": 0.08, "ok": m <= r <= 0.08}
