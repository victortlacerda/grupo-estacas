"""Recalque da estaca isolada pela teoria linear de Poulos e Davis (1980).

Os ábacos foram lidos ponto a ponto das figuras publicadas na ajuda do GEO5 (mesmas figuras do livro); β0 e I0 foram ajustados aos resultados do GEO5.
"""
from __future__ import annotations

import math

import numpy as np

# β0 e I0: de l/d = 5 a 50 são os valores que o próprio GEO5 usa, tirados de 10 rodadas do Pile Group com K = 1610.
# Abaixo de 5 valem a leitura da figura (I0) e a interpolação até o ponto l/d = 1 da figura (β0), sem conferência no GEO5.
_LDB = [1, 5, 7.5, 10, 12.5, 15, 20, 25, 30, 40, 50]
_B0 = [.38, .2581, .1447, .1045, .0905, .0830, .0679, .0582, .0495, .0383, .0345]
_LDI = [1, 2, 3, 4, 5, 7.5, 10, 12.5, 15, 20, 25, 30, 40, 50]
_I0 = [.45, .345, .284, .243, .2173, .1780, .1526, .1285, .1050, .0891, .0761, .0685, .0545, .04156]
_K = [10, 14, 20, 30, 50, 70, 100, 140, 200, 300, 500, 700, 1000, 1500, 3000, 1e4]
_CK = {2: [.60, .687, .76, .833, .902, .938, .960, .973, .982, .987, .995, .998, 1, 1, 1, 1],
       5: [.45, .522, .622, .715, .843, .894, .927, .948, .964, .981, .994, .997, 1, 1, 1, 1],
       10: [.235, .298, .373, .489, .680, .776, .845, .892, .926, .953, .975, .991, .994, .996, .998, 1],
       25: [.06, .097, .143, .209, .327, .436, .545, .651, .751, .835, .905, .939, .963, .980, .996, 1],
       50: [.02, .032, .049, .076, .122, .168, .24, .331, .449, .587, .753, .828, .885, .928, .976, 1]}
_RK = {1: [1.105, 1.08, 1.055, 1.033, 1.012, 1.008, 1.004, 1.002, 1, 1, 1, 1, 1, 1, 1, 1],
       2: [1.22, 1.164, 1.118, 1.081, 1.051, 1.027, 1.012, 1.005, 1.001, 1, 1, 1, 1, 1, 1, 1],
       5: [1.55, 1.442, 1.356, 1.274, 1.201, 1.157, 1.119, 1.089, 1.063, 1.038, 1.007, 1.001, 1, 1, 1, 1],
       10: [2.29, 2.093, 1.882, 1.667, 1.465, 1.362, 1.28, 1.218, 1.166, 1.118, 1.073, 1.045, 1.025, 1.012, 1, 1],
       25: [4.1, 3.65, 3.24, 2.802, 2.366, 2.103, 1.87, 1.689, 1.529, 1.389, 1.26, 1.193, 1.137, 1.088, 1.033, 1],
       50: [6.8, 5.9, 5.0, 4.2, 3.6, 3.2, 2.83, 2.523, 2.211, 1.923, 1.649, 1.499, 1.38, 1.262, 1.126, 1.004]}
_NU = [0, .05, .1, .15, .2, .25, .3, .35, .4, .45, .5]
_CV = {100: [.633, .665, .692, .714, .734, .754, .78, .811, .854, .917, 1], 1000: [.714, .728, .741, .753, .764, .778, .796, .826, .862, .922, 1]}
_NR = [0, .1, .2, .3, .4, .5]
_RV = {100: [.872, .897, .922, .947, .973, 1], 500: [.827, .86, .894, .928, .964, 1]}
_EB = [1, 1.5, 2, 3, 5, 7, 10, 15, 20, 30, 50, 100, 200, 400, 1000]
_CB = {10: {100: [1, 1.85, 2.65, 3.665, 4.855, 5.525, 6.03, 6.405, 6.628, 6.885, 7.152, 7.35, 7.446, 7.488, 7.50],
            1000: [1, 1.85, 2.65, 3.665, 4.855, 5.55, 6.3, 7.016, 7.413, 7.859, 8.307, 8.719, 8.919, 9.03, 9.06]},
       5: {100: [1, 1.36, 1.631, 2.015, 2.44, 2.70, 2.92, 3.152, 3.269, 3.406, 3.519, 3.589, 3.609, 3.627, 3.636],
           1000: [1, 1.36, 1.631, 2.015, 2.48, 2.75, 3.01, 3.30, 3.468, 3.652, 3.803, 3.918, 3.963, 3.98, 3.992]}}


def _ip(x, xs, ys, lx=False, ly=False):
    if lx:
        x, xs = math.log10(x), np.log10(xs)
    return float(10 ** np.interp(x, xs, np.log10(ys))) if ly else float(np.interp(x, xs, ys))


def _entre(chave, tab, f):
    """Interpola (em escala log) entre as curvas da figura; fora delas usa a curva mais próxima."""
    ks = sorted(tab)
    return float(np.interp(math.log10(chave), np.log10(ks), [f(tab[k]) for k in ks]))


def _prolonga(K, tab, f, kmax=3000):
    """Cν e Rν: fora das duas curvas da figura segue a mesma variação com log K, até kmax."""
    (a, fa), (b, fb) = [(math.log10(k), f(tab[k])) for k in sorted(tab)]
    return float(fa + (fb - fa) * (math.log10(min(max(K, 10 ** a), kmax)) - a) / (b - a))


def fatores(ld, K, nu, Eb_Es):
    """β0, Ck, Cb, Cν, I0, Rk, Rh, Rν para l/d, rigidez relativa K, ν do solo e Eb/Es."""
    K, Eb_Es = max(K, 10), max(Eb_Es, 1)
    f = {"b0": _ip(ld, _LDB, _B0, ly=True), "I0": _ip(ld, _LDI, _I0, ly=True),
         "Ck": _entre(ld, _CK, lambda v: _ip(K, _K, v, True)), "Rk": _entre(ld, _RK, lambda v: _ip(K, _K, v, True)),
         "Cv": _prolonga(K, _CV, lambda v: _ip(nu, _NU, v)), "Rv": _prolonga(K, _RV, lambda v: _ip(nu, _NR, v)),
         "Cb": _entre(ld, _CB, lambda t: _entre(K, t, lambda v: _ip(Eb_Es, _EB, v, True)))}
    f["beta"] = min(f["b0"] * f["Ck"] * f["Cb"] * f["Cv"], 0.99)
    f["Rh"] = 1.0                       # camada compressível sem base rígida informada, como no GEO5
    f["I"] = f["I0"] * f["Rk"] * f["Rh"] * f["Rv"]
    return f
