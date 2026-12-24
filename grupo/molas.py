"""Método das molas (Spring method): bloco rígido e estacas em barras com molas horizontais e verticais.

Modelo conferido com o relatório do GEO5 2024 (diferença de até 0,2 %). Unidades: kN, m, rad; z e N positivos para baixo.
Cada estaca é dividida em 10 barras sem deformação por cortante. A mola horizontal é distribuída na barra (rigidez
consistente), com kh do meio da barra, e a vertical fica no nó de baixo, com kv do meio da barra. A rigidez da estaca é
condensada na cabeça. O bloco é rígido e tem 6 deslocamentos no ponto (0; 0) da sua base.
Sinais do GEO5: a coordenada y das estacas e o eixo y das cargas têm sentidos opostos (+Mx comprime as estacas de y negativo).
"""
from __future__ import annotations

import math

import numpy as np

N_BARRAS = 10                       # divisão usada pelo GEO5
RED_H = {"canto": 1.0, "borda": 0.5, "interna": 0.25}     # fatores que o GEO5 mostra no quadro Analysis
RED_V = {"canto": 0.75, "borda": 0.5, "interna": 0.1}
RED_T = 0.092        # torção na cabeça = RED_T·RED_H·G·Jp/l: valor calibrado nos relatórios do GEO5 (retângulo, círculo e pentágono)


def interp(tab, z):
    zs, vs = zip(*sorted(tab))
    return float(np.interp(z, zs, vs))


def _viga(EI, L):
    return EI / L ** 3 * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L],
                                   [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])


def _mola_viga(k, L):
    """Rigidez consistente da mola transversal distribuída k (kN/m por m), constante na barra."""
    return k * L / 420 * np.array([[156, 22 * L, 54, -13 * L], [22 * L, 4 * L * L, 13 * L, -3 * L * L],
                                   [54, 13 * L, 156, -22 * L], [-13 * L, -3 * L * L, -22 * L, 4 * L * L]])


class Estaca:
    """Rigidez de uma estaca vertical. Flexão: [u, θ] por nó, com θ = du/dz; axial: w por nó."""

    def __init__(self, d, l, E, G, kh, kv, kp, red_h, red_v, contorno, n=N_BARRAS):
        self.n, self.L = n, l / n
        A, I = math.pi * d * d / 4, math.pi * d ** 4 / 64
        self.zs = [i * l / n for i in range(n + 1)]
        N2 = 2 * (n + 1)
        Kf, Ka = np.zeros((N2, N2)), np.zeros((n + 1, n + 1))
        self.kh, self.kv = [], []
        for i in range(n):
            zm = (i + 0.5) * self.L
            h, v = interp(kh, zm) * red_h, interp(kv, zm) * red_v if kv else 0.0
            self.kh.append(h)
            self.kv.append(v)
            ix = slice(2 * i, 2 * i + 4)
            Kf[ix, ix] += _viga(E * I, self.L) + _mola_viga(h * d, self.L)
            ka, kt = E * A / self.L, v * math.pi * d * self.L
            Ka[i:i + 2, i:i + 2] += ka * np.array([[1, -1], [-1, 1]])
            Ka[i + 1, i + 1] += kt
        if contorno == "flutuante":
            Ka[n, n] += kp
        self.fix_f = {"flutuante": [], "apoiada": [2 * n], "engastada": [2 * n, 2 * n + 1]}[contorno]
        self.fix_a = [] if contorno == "flutuante" else [n]
        self.Kf, self.Ka = Kf, Ka
        self.kt = RED_T * red_h * G * math.pi * d ** 4 / 32 / l
        self.EI, self.EA, self.kp = E * I, E * A, kp

    def _cond(self, K, cab, fix):
        liv = [i for i in range(len(K)) if i not in cab and i not in fix]
        X = np.linalg.solve(K[np.ix_(liv, liv)], -K[np.ix_(liv, cab)])
        return K[np.ix_(cab, cab)] + K[np.ix_(cab, liv)] @ X, liv, X

    def cabeca(self, rigida):
        """Rigidez na cabeça: ((u, θ) 2×2, axial). Rótula: θ livre."""
        kf, _, _ = self._cond(self.Kf, [0, 1], self.fix_f)
        if not rigida:
            kf = np.array([[kf[0, 0] - kf[0, 1] ** 2 / kf[1, 1], 0], [0, 0]])
        ka, _, _ = self._cond(self.Ka, [0], self.fix_a)
        return kf, float(ka[0, 0])

    def esforcos(self, u0, t0, w0, rigida):
        """Deslocamentos nodais e esforços (M, V, N) nos nós, a partir do deslocamento da cabeça."""
        cab = [0, 1] if rigida else [0]
        _, liv, X = self._cond(self.Kf, cab, self.fix_f)
        q = np.zeros(len(self.Kf))
        q[cab] = [u0, t0][:len(cab)]
        q[liv] = X @ q[cab]
        _, la, Xa = self._cond(self.Ka, [0], self.fix_a)
        w = np.zeros(self.n + 1)
        w[0] = w0
        w[la] = Xa[:, 0] * w0
        return q[0::2], q[1::2], w

    def diagramas(self, u, t, w, d):
        """M e V por equilíbrio das barras; N nos nós é a média das barras vizinhas, como no GEO5."""
        n, L = self.n, self.L
        M, V = np.zeros(n + 1), np.zeros(n + 1)
        for i in range(n):
            f = (_viga(self.EI, L) + _mola_viga(self.kh[i] * d, L)) @ np.array([u[i], t[i], u[i + 1], t[i + 1]])
            if i == 0:
                V[0], M[0] = f[0], f[1]
            V[i + 1], M[i + 1] = -f[2], -f[3]
        Nb = self.EA / L * (w[:-1] - w[1:])
        return M, V, np.concatenate([[Nb[0]], (Nb[1:] + Nb[:-1]) / 2, [Nb[-1]]])


def deslocamentos_maximos(U, contorno):
    """Recalque e deslocamento horizontal máximos nos cantos do bloco (m) e rotação resultante de φx e φy, como no GEO5 (rad)."""
    uz, uh = [], []
    for x, y in contorno:
        uz.append(U[2] - U[3] * y - U[4] * x)
        uh.append(math.hypot(U[0] + U[5] * y, U[1] + U[5] * x))
    return max(uz), max(uh), float(math.hypot(U[3], U[4]))


def resolver(estacas, cargas, d, l, E, G, kh, kv, kp, contorno="flutuante", rigida=True, reduz=True, peso_bloco=0.0,
             centro=(0.0, 0.0), n=N_BARRAS, t_bloco=0.0):
    """estacas: [{x, y, posicao}]; cargas: [{N, Mx, My, Hx, Hy, Mz}] no topo do bloco em (0; 0).
    Mx gira em torno de x e My em torno de y, com z para baixo; o y das cargas é o oposto do y das estacas."""
    tipos = {p: Estaca(d, l, E, G, kh, kv, kp, RED_H[p] if reduz else 1.0, RED_V[p] if reduz else 1.0, contorno, n=n) for p in RED_H}
    K = np.zeros((6, 6))
    Bs = []
    for e in estacas:
        x, y = e["x"], -e["y"]          # sinal do eixo y das cargas no GEO5
        # deslocamento da cabeça: u = U + ω × r, com r = (x, y, 0); θx' = du_x/dz = ω_y; du_y/dz = −ω_x
        B = np.array([[1, 0, 0, 0, 0, -y], [0, 0, 0, 0, 1, 0], [0, 1, 0, 0, 0, x], [0, 0, 0, -1, 0, 0], [0, 0, 1, y, -x, 0], [0, 0, 0, 0, 0, 1]], float)
        kf, ka = tipos[e["posicao"]].cabeca(rigida)
        Kc = np.zeros((6, 6))
        Kc[0:2, 0:2] = kf
        Kc[2:4, 2:4] = kf
        Kc[4, 4] = ka
        Kc[5, 5] = tipos[e["posicao"]].kt if rigida else 0.0
        K += B.T @ Kc @ B
        Bs.append(B)
    saida = []
    for c in cargas:
        F = np.array([c["Hx"], c["Hy"], c["N"] + peso_bloco, c["Mx"] - centro[1] * peso_bloco, c["My"] - centro[0] * peso_bloco, c["Mz"]], float)
        F[3] += t_bloco * c["Hy"]        # as forças horizontais agem no topo do bloco (z = −t) e o sistema é na base
        F[4] -= t_bloco * c["Hx"]
        U = np.linalg.solve(K, F)
        por = []
        for e, B in zip(estacas, Bs):
            q = B @ U
            es = tipos[e["posicao"]]
            ux, tx, w = es.esforcos(q[0], q[1], q[4], rigida)
            uy, ty, _ = es.esforcos(q[2], q[3], q[4], rigida)
            Mx_, Vx, N = es.diagramas(ux, tx, w, d)
            My_, Vy, _ = es.diagramas(uy, ty, w, d)
            por.append({"z": es.zs, "ux": ux, "uy": uy, "w": w, "Mxz": Mx_, "Myz": My_, "Vx": Vx, "Vy": Vy, "N": N,
                        "M": np.hypot(Mx_, My_), "V": np.hypot(Vx, Vy), "kh": es.kh, "kv": es.kv})
        saida.append({"nome": c.get("nome", ""), "U": U, "F": F, "estacas": por})
    return {"K": K, "cargas": saida, "tipos": tipos}
