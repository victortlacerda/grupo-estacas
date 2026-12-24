"""Figuras da memória: planta, corte, vista 3D, esforços e curva de interação da seção."""
from __future__ import annotations

import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .calculo import br  # noqa: E402

SOLOS = ["#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0"]
ROXO = "#7b1fa2"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "mathtext.fontset": "stix"})


def _salvar(fig, arq):
    fig.savefig(arq, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(arq)


def _cota(ax, a, b, txt, vert=False, lado=1, fs=9):
    ax.annotate("", a, b, arrowprops=dict(arrowstyle="<->", color="black", lw=0.8, shrinkA=0, shrinkB=0, mutation_scale=8), zorder=8)
    x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    ax.annotate(txt, (x, y), (lado * 4, 0) if vert else (0, lado * 3), textcoords="offset points", fontsize=fs, zorder=9,
                ha=("left" if lado > 0 else "right") if vert else "center", va="center" if vert else ("bottom" if lado > 0 else "top"),
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.6))


def planta(c, arq):
    p, e = c["planta"], c["estrutura"]
    fig, ax = plt.subplots(figsize=(6.2, 5))
    ax.add_patch(plt.Polygon(p["contorno"], closed=True, fc="#e2e4e8", ec="black"))
    for q in p["estacas"]:
        ax.add_patch(plt.Circle((q["x"], q["y"]), e["d"] / 2, fc={"canto": "#e9a3dc", "borda": "#f8dcf3"}.get(q["posicao"], "white"), ec=ROXO))
        ax.text(q["x"], q["y"], q["n"], ha="center", va="center", fontsize=9)
    X, Y = zip(*p["contorno"])
    x0, x1, y0, y1 = min(X), max(X), min(Y), max(Y)
    m = max(x1 - x0, y1 - y0)
    for dx, dy, n in ((0.12 * m, 0, "x"), (0, 0.12 * m, "y")):
        ax.annotate("", (dx, dy), (0, 0), arrowprops=dict(arrowstyle="->", color="#c62828", lw=1.3), zorder=7)
        ax.annotate(n, (dx, dy), (6, 0) if n == "x" else (8, 4), textcoords="offset points", color="#c62828", ha="center", va="center", zorder=7)
    u = 0.07 * m
    _cota(ax, (x0, y1 + u), (x1, y1 + u), f"bx = {br(x1 - x0)} m")
    _cota(ax, (x0 - u, y0), (x0 - u, y1), f"by = {br(y1 - y0)} m", True, -1)
    if e["forma"] == "retangular":
        a = p["estacas"][0]
        if e["nx"] > 1:
            _cota(ax, (a["x"], y0 - u), (a["x"] + e["sx"], y0 - u), f"sx = {br(e['sx'])} m")
        if e["ny"] > 1:
            _cota(ax, (x1 + u, a["y"]), (x1 + u, a["y"] + e["sy"]), f"sy = {br(e['sy'])} m", True)
    ax.set_xlim(x0 - 0.3 * m, x1 + 0.3 * m)
    ax.set_ylim(y1 + 0.18 * m, y0 - 0.18 * m)
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def corte(c, arq):
    g, p, d = c["geometria"], c["planta"], c["estrutura"]["d"]
    X = [q[0] for q in p["contorno"]]
    x0, x1 = min(X), max(X)
    H, B = g["z_ponta"], x1 - x0
    zb, fol = g["z_ponta"] + 0.12 * g["l"], 0.42 * max(B, 0.5 * H)
    a, b = x0 - fol, x1 + fol
    fig, ax = plt.subplots(figsize=(7.4, 5))
    for i, cm in enumerate(c["camadas"]):
        s, i_ = max(cm["z_topo"], g["hz"]), min(cm["z_base"], zb)
        if i_ > s:
            ax.add_patch(plt.Rectangle((a, s), b - a, i_ - s, fc=SOLOS[i % 6], ec="#8a6d3b", lw=0.7))
            ax.text(a + 0.01 * (b - a), s + 0.015 * H, cm["nome"], va="top", fontsize=9)
    ax.plot([a, b], [0, 0], "--", color="#2e7d32", lw=1.3)
    ax.text(b, -0.01 * H, "terreno original", ha="right", va="bottom", fontsize=8, color="#2e7d32")
    ax.plot([a, b], [g["hz"]] * 2, color="#6d2c1f", lw=1.8)
    if c["NA"] is not None and c["NA"] < zb:
        ax.plot([a, b], [c["NA"]] * 2, "-.", color="#1565c0", lw=1.2)
        ax.text(b, c["NA"], "NA", ha="right", va="bottom", fontsize=9, color="#1565c0")
    for x in sorted({round(q["x"], 3) for q in p["estacas"]}):
        ax.add_patch(plt.Rectangle((x - d / 2, g["z_cab"]), d, g["l"], fc="#d3d6db", ec=ROXO))
    ax.add_patch(plt.Rectangle((x0, g["z_cab"] - g["t"]), B, g["t"], fc="#b5bac2", ec=ROXO, lw=1.3))
    r, l = x1 + 0.16 * fol, x0 - 0.16 * fol
    _cota(ax, (r, g["z_cab"] - g["t"]), (r, g["z_cab"]), f"t = {br(g['t'])} m", True)
    _cota(ax, (r, g["z_cab"]), (r, g["z_ponta"]), f"l = {br(g['l'])} m", True)
    if g["hz"]:
        _cota(ax, (l, 0), (l, g["hz"]), f"hz = {br(g['hz'])} m", True, -1)
    if g["h"]:
        _cota(ax, (l + 0.08 * fol, g["z_cab"]), (l + 0.08 * fol, g["hz"]), "", True)
        ax.text(l - 0.05 * fol, g["hz"] + 0.02 * H, f"h = {br(g['h'])} m", ha="right", va="top", fontsize=9)
    ax.set_xlim(a, b)
    ax.set_ylim(zb, min(0, g["z_cab"] - g["t"]) - 0.06 * H)
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def vista3d(c, N, arq):
    """Projeção paralela, no mesmo desenho da tela: bloco, estacas, camadas atrás e N de projeto."""
    g, p, d = c["geometria"], c["planta"], c["estrutura"]["d"]
    gi, al = math.radians(32), math.radians(18)
    co, se, ca, sa = math.cos(gi), math.sin(gi), math.cos(al), math.sin(al)
    P = lambda x, y, z: (x * co - y * se, z * ca + (x * se + y * co) * sa)  # noqa: E731
    prof = lambda x, y: x * se + y * co  # noqa: E731
    X, Y = zip(*p["contorno"])
    f = 0.18 * max(max(X) - min(X), max(Y) - min(Y), 0.6 * g["l"])
    x0, x1, y0, y1 = min(X) - f, max(X) + f, min(Y) - f, max(Y) + f
    zb = g["z_ponta"] + 0.06 * g["l"]
    fig, ax = plt.subplots(figsize=(6.6, 5))
    pol = lambda pts, fc, ec, al_=1, lw=0.8: ax.add_patch(plt.Polygon(pts, closed=True, fc=fc, ec=ec, alpha=al_, lw=lw))  # noqa: E731
    for i, cm in enumerate(c["camadas"]):
        a, b = max(cm["z_topo"], g["hz"]), min(cm["z_base"], zb)
        if b > a:
            pol([P(x0, y0, a), P(x1, y0, a), P(x1, y0, b), P(x0, y0, b)], SOLOS[i % 6], "#8a6d3b")
            pol([P(x0, y0, a), P(x0, y1, a), P(x0, y1, b), P(x0, y0, b)], SOLOS[i % 6], "#8a6d3b")
    for q in sorted(p["estacas"], key=lambda q: prof(q["x"], q["y"])):
        cx, r, n = P(q["x"], q["y"], 0)[0], d / 2, 24
        for k in range(n):
            xa, xb = cx - r + d * k / n, cx - r + d * (k + 1) / n
            t = 1 - abs((k + 0.5) / n - 0.38) * 1.1
            o = lambda x, z: P(q["x"], q["y"], z)[1] + sa * math.sqrt(max(r * r - (x - cx) ** 2, 0))  # noqa: E731,B023
            ax.add_patch(plt.Polygon([(xa, o(xa, g["z_cab"])), (xb, o(xb, g["z_cab"])), (xb, o(xb, g["z_ponta"])), (xa, o(xa, g["z_ponta"]))], closed=True, fc=str(0.45 + 0.45 * t), ec="none"))
        for s in (-r, r):
            ax.plot([cx + s] * 2, [P(q["x"], q["y"], g["z_cab"])[1], P(q["x"], q["y"], g["z_ponta"])[1]], color=ROXO, lw=0.7, zorder=1)
        if len(p["estacas"]) <= 12:
            ax.text(cx, P(q["x"], q["y"], g["z_ponta"])[1] + sa * r + 0.01 * zb, str(q["n"]) + (f": {br(N[q['n'] - 1], 0)} kN" if N else ""), ha="center", va="top", fontsize=7.5,
                    bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.5), zorder=9)
    pol([P(x0, y0, g["hz"]), P(x1, y0, g["hz"]), P(x1, y1, g["hz"]), P(x0, y1, g["hz"])], "#e9d9a0", "#6d2c1f", 0.35, 1.1)
    zt = g["z_cab"] - g["t"]
    ct = p["contorno"]
    sen = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ct, ct[1:] + ct[:1])) > 0
    for a, b in sorted(zip(ct, ct[1:] + ct[:1]), key=lambda s: prof(*s[0]) + prof(*s[1])):
        nx, ny = (b[1] - a[1], a[0] - b[0]) if sen else (a[1] - b[1], b[0] - a[0])
        if nx * se + ny * co > 0:
            pol([P(*a, zt), P(*b, zt), P(*b, g["z_cab"]), P(*a, g["z_cab"])], "#b9bdc6", ROXO if len(ct) < 20 else "#b9bdc6", 0.95)
    pol([P(*q, zt) for q in ct], "#dcdee3", ROXO, 0.97)
    L = 0.15 * zb
    for a, b, cor, n in (((0, 0, zt), (L, 0, zt), "#c62828", "x"), ((0, 0, zt), (0, L, zt), "#2e7d32", "y"), ((0, 0, zt - L), (0, 0, zt), "#1565c0", "N")):
        ax.annotate("", P(*b), P(*a), arrowprops=dict(arrowstyle="->", color=cor, lw=1.4), zorder=10)
        ax.text(*(P(*a) if n == "N" else P(*b)), f" {n}", color=cor, zorder=10, fontsize=9)
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.invert_yaxis()
    ax.axis("off")
    return _salvar(fig, arq)


def diagramas(c, r, arq):
    """N, M, V e deslocamento da estaca crítica, em todas as cargas."""
    k = r["pior"]["estaca"] - 1
    fig, axs = plt.subplots(1, 4, figsize=(9.2, 4), sharey=True)
    est = ["-", "--", "-.", ":"]
    for i, q in enumerate(r["cargas"]):
        e, s = q["estacas"][k], est[i % 4]
        z = np.array(e["z"])
        for ax, v in zip(axs, (e["N"], e["M"], e["V"], np.hypot(e["ux"], e["uy"]) * 1000)):
            ax.plot(v, z, s, color="black", lw=1.2, label=q["nome"])
    for ax, t in zip(axs, ("N (kN)", "M (kNm)", "V (kN)", "deslocamento\nhorizontal (mm)")):
        ax.set_xlabel(t)
        ax.axvline(0, color="gray", lw=0.6)
        ax.grid(alpha=0.3)
    axs[0].set_ylim(c["geometria"]["l"], 0)
    axs[0].set_ylabel("Profundidade a partir da cabeça (m)")
    axs[0].legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    return _salvar(fig, arq)


def interacao(c, r, arq):
    fig, ax = plt.subplots(figsize=(5.6, 4))
    N, M = zip(*r["secao"].curva())
    ax.plot(M, N, color="black", lw=1.4, label="resistência da seção")
    for q in r["cargas"]:
        if q["estacas"]:
            ax.plot([m for e in q["estacas"] for m in e["M"]], [n for e in q["estacas"] for n in e["N"]], ".", ms=3, label=q["nome"])
    ax.plot(r["pior"]["Med"], r["pior"]["Ned"], "s", mfc="none", mec="#c62828", ms=9, label="ponto crítico")
    ax.set_xlabel("M (kNm)")
    ax.set_ylabel("N (kN), compressão positiva")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return _salvar(fig, arq)


def secao(c, arq):
    a, d = c["armadura"], c["estrutura"]["d"]
    fig, ax = plt.subplots(figsize=(3.2, 3.2))
    ax.add_patch(plt.Circle((0, 0), d / 2, fc="#e2e4e8", ec="black"))
    re = d / 2 - a["cob"] / 1000 - a["fi_t"] / 2000
    ax.add_patch(plt.Circle((0, 0), re, fill=False, ec="#1565c0", lw=1.4))
    rs = re - a["fi_t"] / 2000 - a["fi"] / 2000
    for k in range(a["n"]):
        t = 2 * math.pi * (k + 0.5) / a["n"]
        ax.add_patch(plt.Circle((rs * math.sin(t), rs * math.cos(t)), a["fi"] / 2000, color="black"))
    _cota(ax, (-d / 2, 0.58 * d), (d / 2, 0.58 * d), f"d = {br(d)} m", lado=-1)
    ax.text(0, 0, f"{a['n']} Ø {a['fi']:g}\nestribo Ø {a['fi_t']:g} c/ {a['s_t'] / 10:g} cm", ha="center", va="center", fontsize=9)
    ax.set_xlim(-0.62 * d, 0.62 * d)
    ax.set_ylim(0.72 * d, -0.56 * d)
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def tudo(c, r, pasta):
    f = {"planta": planta(c, pasta / "fig_planta.png"), "corte": corte(c, pasta / "fig_corte.png"), "3d": vista3d(c, r["N"], pasta / "fig_3d.png")}
    if c["analise"] == "molas":
        f.update(diagramas=diagramas(c, r, pasta / "fig_diagramas.png"), interacao=interacao(c, r, pasta / "fig_interacao.png"), secao=secao(c, pasta / "fig_secao.png"))
    return f
