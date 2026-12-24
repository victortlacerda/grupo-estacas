"""Bloco e locação das estacas (quadro Structure). x para a direita e y para baixo na planta, origem no centro do bloco."""
from __future__ import annotations

import math

TOL = 1e-6


def _hull(pts):
    pts = sorted(set((round(x, 9), round(y, 9)) for x, y in pts))
    if len(pts) < 3:
        return pts
    def meia(ps):
        h = []
        for p in ps:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return meia(pts) + meia(pts[::-1])


def dist_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    c = dx * dx + dy * dy
    t = 0 if c == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / c))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def posicoes(pts, curvo=False):
    """Posição da estaca no grupo: canto (vértice do contorno das estacas), borda (sobre um lado) ou interna.
    No círculo, na elipse e no polígono regular (curvo) o GEO5 trata todas as estacas do contorno como de borda."""
    h = _hull(pts)
    if len(h) < 3:                      # estacas em linha: as das pontas são cantos
        return ["canto" if any(math.dist(p, q) < 1e-4 for q in h) or len(pts) < 3 else "borda" for p in pts]
    def pos(p):
        if any(math.dist(p, q) < 1e-4 for q in h):
            return "borda" if curvo else "canto"
        return "borda" if min(dist_seg(p, h[i], h[(i + 1) % len(h)]) for i in range(len(h))) < 1e-4 else "interna"
    return [pos(p) for p in pts]


def area_centro(pol):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pol, pol[1:] + pol[:1]):
        k = x0 * y1 - x1 * y0
        a, cx, cy = a + k / 2, cx + (x0 + x1) * k / 6, cy + (y0 + y1) * k / 6
    return abs(a), cx / a, cy / a


def dentro(p, pol):
    d = False
    for (x0, y0), (x1, y1) in zip(pol, pol[1:] + pol[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            d = not d
    return d


def retangular(e):
    nx, ny = int(e["nx"]), int(e["ny"])
    pil = [((i - (nx - 1) / 2) * e["sx"], (j - (ny - 1) / 2) * e["sy"]) for j in range(ny) for i in range(nx)]
    a, b = e["bx"] / 2, e["by"] / 2
    return [(-a, -b), (a, -b), (a, b), (-a, b)], pil


def _elipse(a, b, n=240):
    return [(a * math.cos(2 * math.pi * k / n), b * math.sin(2 * math.pi * k / n)) for k in range(n)]


def circular(e):
    return eliptica({**e, "a": e["r"], "b": e["r"]})


def eliptica(e):
    """Estacas a partir do eixo +x, com ângulo paramétrico igual, a o + d/2 da borda do bloco."""
    f, n = e["o"] + e["d"] / 2, int(e["n"])
    pil = _elipse(e["a"] - f, e["b"] - f, n)
    return _elipse(e["a"], e["b"]), pil + ([(0.0, 0.0)] if e.get("centro") else [])


def poligonal(e):
    """Polígono regular de n1 lados h, vértice em +x; n estacas por lado, contando as dos vértices."""
    k, n, a = int(e["n1"]), int(e["n"]), math.pi / int(e["n1"])
    R = e["h"] / (2 * math.sin(a))
    r = R - (e["o"] + e["d"] / 2) / math.cos(a)
    v = _elipse(r, r, k)
    pil = [(p[0] + (q[0] - p[0]) * j / (n - 1), p[1] + (q[1] - p[1]) * j / (n - 1)) for p, q in zip(v, v[1:] + v[:1]) for j in range(n - 1)]
    return _elipse(R, R, k), pil + ([(0.0, 0.0)] if e.get("centro") else [])


def geral(e):
    """Contorno do bloco: envoltória convexa das estacas afastada de o + d/2."""
    pts, f = e["estacas"], e["o"] + e["d"] / 2
    h = _hull(pts)
    if len(h) == 2:                     # estacas em linha: retângulo em volta
        (x0, y0), (x1, y1) = h
        L = math.dist(*h)
        ux, uy = (x1 - x0) / L * f, (y1 - y0) / L * f
        return [(x0 - ux + uy, y0 - uy - ux), (x1 + ux + uy, y1 + uy - ux), (x1 + ux - uy, y1 + uy + ux), (x0 - ux - uy, y0 - uy + ux)], pts
    out = []
    for p, q, r in zip(h[-1:] + h[:-1], h, h[1:] + h[:1]):
        n1, n2 = ((q[1] - p[1]) / math.dist(p, q), (p[0] - q[0]) / math.dist(p, q)), ((r[1] - q[1]) / math.dist(q, r), (q[0] - r[0]) / math.dist(q, r))
        k = f / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        bx, by = (n1[0] + n2[0]) * k, (n1[1] + n2[1]) * k
        t, lim = math.hypot(bx, by), f / math.sin(math.radians(25))
        if t > lim * 1.0001:            # canto com menos de 50°: o GEO5 apara a ponta do bloco
            sen = f / t                 # seno de metade do ângulo do canto
            w = (t - lim) * sen / math.sqrt(1 - sen * sen)
            ux, uy = bx / t, by / t
            m = (q[0] + ux * lim, q[1] + uy * lim)
            out += [(m[0] + uy * w, m[1] - ux * w), (m[0] - uy * w, m[1] + ux * w)]
        else:
            out.append((q[0] + bx, q[1] + by))
    return out, pts


def area_exata(e):
    return math.pi * e["r"] ** 2 if e["forma"] == "circular" else math.pi * e["a"] * e["b"] if e["forma"] == "eliptica" else None


def _c(id_, rotulo, padrao, inteiro=False, minimo=None):
    return {"id": id_, "rotulo": rotulo, "padrao": padrao, "inteiro": inteiro, "minimo": minimo}


_D = _c("d", "d: diâmetro da estaca (m)", 1.0)
_O = _c("o", "o: folga do bloco além da estaca, cap overlap (m)", 1.0)
_CE = {"id": "centro", "rotulo": "Estaca no centro (consider the pile in the center)", "padrao": False, "sim_nao": True}
FORMAS = [
    {"id": "retangular", "nome": "Retangular", "campos": [
        _c("bx", "b<sub>x</sub>: largura do bloco (m)", 12.0), _c("by", "b<sub>y</sub>: largura do bloco (m)", 8.0),
        _c("nx", "n<sub>x</sub>: número de estacas", 3, True, 1), _c("ny", "n<sub>y</sub>: número de estacas", 2, True, 1), _D,
        _c("sx", "s<sub>x</sub>: espaçamento (m)", 4.0), _c("sy", "s<sub>y</sub>: espaçamento (m)", 4.0)]},
    {"id": "circular", "nome": "Circular", "campos": [_c("r", "r: raio do bloco (m)", 5.0), _c("n", "n: número de estacas", 6, True, 2), _D, _O, _CE]},
    {"id": "eliptica", "nome": "Elíptica", "campos": [_c("a", "a: semieixo maior (m)", 10.0), _c("b", "b: semieixo menor (m)", 8.0), _c("n", "n: número de estacas", 10, True, 2), _D, _O, _CE]},
    {"id": "poligonal", "nome": "Polígono regular", "campos": [_c("n1", "n<sub>1</sub>: número de lados", 5, True, 3), _c("h", "h: comprimento do lado (m)", 10.0),
                                                             _c("n", "n: estacas em um lado", 3, True, 2), _D, _O, _CE]},
    {"id": "geral", "nome": "Forma geral, por pontos (general shape)", "campos": [_D, _O]},
]


def gerar(e):
    return {"retangular": retangular, "circular": circular, "eliptica": eliptica, "poligonal": poligonal, "geral": geral}[e["forma"]](e)
