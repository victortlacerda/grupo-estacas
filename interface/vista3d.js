// Vista 3D do grupo: bloco, estacas cilíndricas, terreno e força N na cabeça de cada estaca. Canvas 2D com projeção própria.
"use strict";
(function () {
  const SOLOS = ["#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0"];
  const st = { giro: 32, altura: 18, zoom: 1, m: null, cv: null };
  const rad = (g) => g * Math.PI / 180, NL = 28;
  function desenhar(cv, m) {
    if (!st.cv) {
      st.cv = cv; let ant = null;
      cv.addEventListener("pointerdown", (e) => { ant = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); });
      cv.addEventListener("pointermove", (e) => { if (!ant) return; st.giro += (e.clientX - ant[0]) * 0.5; st.altura = Math.max(-20, Math.min(89, st.altura + (e.clientY - ant[1]) * 0.4)); ant = [e.clientX, e.clientY]; render(); });
      cv.addEventListener("pointerup", () => { ant = null; });
      cv.addEventListener("wheel", (e) => { e.preventDefault(); st.zoom = Math.max(0.5, Math.min(5, st.zoom * (e.deltaY < 0 ? 1.1 : 0.9))); render(); }, { passive: false });
      cv.addEventListener("dblclick", () => { Object.assign(st, { giro: 32, altura: 18, zoom: 1 }); render(); });
      new ResizeObserver(render).observe(cv);
    }
    st.m = m; render();
  }
  function render() {
    const m = st.m, cv = st.cv; if (!m || !cv.clientWidth) return;
    const W = cv.clientWidth, H = cv.clientHeight, dpr = window.devicePixelRatio || 1; cv.width = W * dpr; cv.height = H * dpr;
    const c = cv.getContext("2d"); c.scale(dpr, dpr); c.lineJoin = "round";
    const g = m.geo, zt = g.z_cab - g.t, X = m.contorno.map((p) => p[0]), Y = m.contorno.map((p) => p[1]);
    const x0 = Math.min(...X), x1 = Math.max(...X), y0 = Math.min(...Y), y1 = Math.max(...Y), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, fol = 0.18 * Math.max(x1 - x0, y1 - y0, g.l * 0.6);
    const co = Math.cos(rad(st.giro)), se = Math.sin(rad(st.giro)), ca = Math.cos(rad(st.altura)), sa = Math.sin(rad(st.altura));
    // x para a direita, y para o observador, z para baixo; prof cresce para o observador
    const P = (x, y, z) => { const a = (x - cx) * co - (y - cy) * se, b = (x - cx) * se + (y - cy) * co; return [a, z * ca + b * sa, b * ca - z * sa]; };
   
    const frente = (a, b, d) => (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]) > 0;
    const q = [[x0 - fol, y0 - fol], [x1 + fol, y0 - fol], [x1 + fol, y1 + fol], [x0 - fol, y1 + fol]], zb = g.z_ponta + 0.06 * g.l;
    // camadas: só as duas faces de trás, para as estacas ficarem à vista
    const tras = [];
    m.camadas.forEach((cm, i) => {
      const a = Math.max(cm.z_topo, g.hz), b = Math.min(cm.z_base, zb); if (b <= a) return;
      q.forEach((p, k) => { const r = q[(k + 1) % 4], pts = [P(...p, a), P(...r, a), P(...r, b), P(...p, b)]; if (!frente(pts[0], pts[3], pts[2])) return; tras.push({ pts, cor: SOLOS[i % 6], borda: "#8a6d3b", alfa: 0.85, lw: 0.7 }); });
    });
    const lados = [];
    const N = m.N || [];
    m.estacas.forEach((e) => {
      const r = m.d / 2, sg = [];
      for (let k = 0; k < NL; k++) {
        const a = 2 * Math.PI * k / NL, b = 2 * Math.PI * (k + 1) / NL, A = [e.x + r * Math.cos(a), e.y + r * Math.sin(a)], B = [e.x + r * Math.cos(b), e.y + r * Math.sin(b)];
        const pts = [P(...A, g.z_cab), P(...B, g.z_cab), P(...B, g.z_ponta), P(...A, g.z_ponta)]; if (!frente(pts[0], pts[3], pts[2])) continue;
        const am = (a + b) / 2, luz = 0.5 + 0.5 * (Math.cos(am) * co - Math.sin(am) * se) * -0.6 + 0.2; sg.push({ pts, luz });
      }
      lados.push({ d: P(e.x, e.y, (g.z_cab + g.z_ponta) / 2)[2], sg });
    });
    lados.sort((a, b) => a.d - b.d);
    const topo = m.contorno.map((p) => P(...p, zt)), fundo = m.contorno.map((p) => P(...p, g.z_cab)), bloco = [];
    m.contorno.forEach((p, k) => { const n = (k + 1) % m.contorno.length, pts = [topo[k], topo[n], fundo[n], fundo[k]]; if (sent(m.contorno) ? frente(pts[0], pts[3], pts[2]) : !frente(pts[0], pts[3], pts[2])) bloco.push({ pts, cor: "#b9bdc6", borda: m.contorno.length < 20 ? "#7b1fa2" : "#b9bdc6", alfa: 0.92, lw: 1.2 }); });
    bloco.sort((a, b) => a.pts[0][2] - b.pts[0][2]);
    bloco[sa >= 0 ? "push" : "unshift"]({ pts: sa >= 0 ? topo : fundo, cor: "#dcdee3", borda: "#7b1fa2", alfa: 0.95, lw: 1.2 });
    const hS = 0.16 * (zb - zt), quadro = [...topo, ...fundo, ...q.flatMap((p) => [P(...p, g.hz), P(...p, zb)]), P(0, 0, zt - 1.3 * hS)];
    const ax = Math.min(...quadro.map((p) => p[0])), bx = Math.max(...quadro.map((p) => p[0])), ay = Math.min(...quadro.map((p) => p[1])), by = Math.max(...quadro.map((p) => p[1]));
    const k = st.zoom * Math.min((W - 30) / (bx - ax), (H - 24) / (by - ay)), S = (p) => [W / 2 + (p[0] - (ax + bx) / 2) * k, H / 2 + (p[1] - (ay + by) / 2) * k];
    const pol = (f) => { c.beginPath(); f.pts.forEach((p, i) => { const [x, y] = S(p); i ? c.lineTo(x, y) : c.moveTo(x, y); }); c.closePath(); c.globalAlpha = f.alfa; if (f.cor) { c.fillStyle = f.cor; c.fill(); } if (f.borda) { c.strokeStyle = f.borda; c.lineWidth = f.lw; c.stroke(); } c.globalAlpha = 1; };
    tras.forEach(pol);
    if (sa < 0) bloco.forEach(pol);
    for (const l of lados) {
      l.sg.forEach((f) => { const v = Math.round(130 + 95 * Math.max(0, Math.min(1, f.luz))); pol({ pts: f.pts, cor: `rgb(${v},${v},${v + 6})`, borda: `rgb(${v},${v},${v + 6})`, alfa: 1, lw: 0.6 }); });
      if (l.sg.length) { const a = l.sg.map((f) => f.pts), xs = a.flat(), e = Math.min(...xs.map((p) => p[0])), d = Math.max(...xs.map((p) => p[0])); c.strokeStyle = "#7b1fa2"; c.lineWidth = 1; for (const v of [e, d]) { const pt = xs.filter((p) => Math.abs(p[0] - v) < 1e-9).sort((u, w) => u[1] - w[1]); const [A, B] = [S(pt[0]), S(pt[pt.length - 1])]; c.beginPath(); c.moveTo(...A); c.lineTo(...B); c.stroke(); } }
    }
    pol({ pts: q.map((p) => P(...p, g.hz)), cor: "#e9d9a0", borda: "#6d2c1f", alfa: 0.35, lw: 1.4 });
    if (sa >= 0) bloco.forEach(pol);
    c.font = "11px Segoe UI, Arial"; c.textAlign = "center";
    m.estacas.forEach((e, i) => {                                  // número e N de projeto de cada estaca, na ponta
      const [x, y] = S(P(e.x, e.y, g.z_ponta)); const t = N.length ? `${e.n}: ${Math.round(N[i]).toLocaleString("pt-BR")} kN` : String(e.n);
      if (m.estacas.length <= 12) { c.lineWidth = 3; c.strokeStyle = "#fff"; c.strokeText(t, x, y + 12); c.fillStyle = N[i] < 0 ? "#b3261e" : "#0d1b7a"; c.fillText(t, x, y + 12); }
    });
    const seta = (a, b, cor, t) => { const A = S(a), B = S(b), an = Math.atan2(B[1] - A[1], B[0] - A[0]); c.strokeStyle = c.fillStyle = cor; c.lineWidth = 1.8; c.beginPath(); c.moveTo(...A); c.lineTo(...B); c.stroke(); c.beginPath(); c.moveTo(...B); for (const s of [-0.4, 0.4]) c.lineTo(B[0] - 9 * Math.cos(an + s), B[1] - 9 * Math.sin(an + s)); c.fill(); if (t) c.fillText(t, (t === "N" ? A : B)[0] + 9, (t === "N" ? A : B)[1] + 4); };
    seta(P(0, 0, zt), P(hS, 0, zt), "#c62828", "x"); seta(P(0, 0, zt), P(0, hS, zt), "#2e7d32", "y"); seta(P(0, 0, zt - hS), P(0, 0, zt), "#1565c0", "N");
  }
  function sent(p) { let a = 0; p.forEach((q, i) => { const r = p[(i + 1) % p.length]; a += q[0] * r[1] - r[0] * q[1]; }); return a > 0; }
  window.Vista3D = { desenhar, SOLOS };
})();
