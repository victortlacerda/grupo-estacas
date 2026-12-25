"use strict";
const $ = (id) => document.getElementById(id), $$ = (s) => [...document.querySelectorAll(s)];
const br = (v, c = 2) => v == null ? "–" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let cat = null, caso = null, exemplos = [], pedido = 0, relogio = null;

async function api(url, corpo) {
  const r = await fetch(url, corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
  const d = await r.json();
  if (!r.ok || d.erro && url !== "/api/estado") throw new Error(d.erro || r.statusText);
  return d;
}
const ler = (p) => p.split(".").reduce((o, k) => o == null ? o : o[k], caso);
function gravar(p, v) { const ks = p.split("."), u = ks.pop(); let o = caso; for (const k of ks) o = o[k] ??= {}; o[u] = v; }
const valor = (el) => el.type === "checkbox" ? el.checked : el.type === "number" ? (el.value === "" ? null : Number(el.value)) : el.value;
const texto = (v) => Array.isArray(v) ? v.map((p) => p.join(" ")).join("; ") : v ?? "";

// ---------------------------------------------------------------- tabelas
function colunasSolo() {
  const base = [["nome", "Nome", "text"], ["espessura", "espessura (m)"], ["gamma", "γ (kN/m³)"], ["gamma_sat", "γ<sub>sat</sub> (kN/m³)"], ["nu", "ν"], ["Eoed", "E<sub>oed</sub> (MPa)"]];
  const t = caso.molas?.kh_tipo;
  if (caso.analise === "coesivo") return [...base, ["cu", "c<sub>u</sub> (kPa)"]];
  if (caso.analise === "nao_coesivo") return [...base, ["tipo", "Tipo", { nao_coesivo: "não coesivo (cohesionless)", coesivo: "coesivo (cohesive)" }], ["phi", "φ<sub>ef</sub> (°)", "nao_coesivo"], ["delta", "δ (°)", "nao_coesivo"], ["K", "K", "nao_coesivo"], ["cu", "c<sub>u</sub> (kPa)", "coesivo"], ["alfa", "α", "coesivo"], ["Es", "E<sub>s</sub> (MPa)"]];
  if (["constant", "vesic"].includes(t)) return [...base, ["Edef", t === "vesic" ? "E do solo (MPa)" : "E<sub>def</sub> (MPa)"]];
  if (t === "linear") return [...base, ["k", "k (MN/m³)"]];
  if (t === "matlock") return [...base, ["nh", "n<sub>h</sub> (MN/m³)"]];
  if (t === "csn") return [...base, ["tipo", "Tipo", { nao_coesivo: "não coesivo", coesivo: "coesivo" }], ["Edef", "E<sub>def</sub> (MPa)", "coesivo"], ["nh", "n<sub>h</sub> (MN/m³)", "nao_coesivo"]];
  return base;
}
const COL_CARGA = [["nome", "Nome", "text"], ["N", "N (kN)"], ["Mx", "M<sub>x</sub> (kNm)"], ["My", "M<sub>y</sub> (kNm)"], ["Hx", "H<sub>x</sub> (kN)"], ["Hy", "H<sub>y</sub> (kN)"], ["Mz", "M<sub>z</sub> (kNm)"], ["tipo", "Tipo", { design: "design", service: "service" }]];
function tabela(id, cols, lista) {
  const t = $(id);
  t.tHead.innerHTML = "<tr>" + cols.map((c) => `<th>${c[1]}</th>`).join("") + "<th></th></tr>";
  t.tBodies[0].innerHTML = lista.map((l, i) => "<tr>" + cols.map(([k, r, tp]) => {
    const rot = `aria-label="${r.replace(/<[^>]+>/g, "")}, linha ${i + 1}"`;
    if (tp && typeof tp === "object") return `<td><select data-l="${i}" data-k="${k}" ${rot}>${Object.entries(tp).map(([v, n]) => `<option value="${v}" ${l[k] === v ? "selected" : ""}>${n}</option>`).join("")}</select></td>`;
    const off = (id === "camadas" && k === "espessura" && i === lista.length - 1) || (["coesivo", "nao_coesivo"].includes(tp) && (l.tipo || "nao_coesivo") !== tp);
    return `<td><input data-l="${i}" data-k="${k}" ${rot} type="${tp === "text" ? "text" : "number"}" step="any" value="${off ? "" : esc(l[k] ?? "")}" ${off ? "disabled" : ""}></td>`;
  }).join("") + `<td><button type="button" data-tira="${i}" ${lista.length < 2 ? "disabled" : ""} aria-label="Remover linha ${i + 1}">×</button></td></tr>`).join("");
}
function tabelas() { tabela("camadas", colunasSolo(), caso.camadas); tabela("cargas", COL_CARGA, caso.cargas); }

// ---------------------------------------------------------------- formulário
function icone(f) {
  if (!f.contorno.length) return '<svg viewBox="0 0 54 48"><text x="27" y="33" text-anchor="middle" font-size="26" fill="#333">?</text></svg>';
  const X = f.contorno.map((p) => p[0]), Y = f.contorno.map((p) => p[1]), k = Math.min(46 / (Math.max(...X) - Math.min(...X)), 42 / (Math.max(...Y) - Math.min(...Y)));
  const S = ([x, y]) => [27 + x * k, 24 + y * k];
  return `<svg viewBox="0 0 54 48"><polygon points="${f.contorno.map((p) => S(p).map((v) => v.toFixed(1)).join()).join(" ")}" fill="#c9ccd1" stroke="#222"/>${f.estacas.map((p) => { const [x, y] = S(p); return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.6" fill="#f7b6ea" stroke="#a0128a"/>`; }).join("")}</svg>`;
}
function mostrar() {
  const f = cat.formas.find((x) => x.id === caso.estrutura.forma), ch = (d, v) => $$(`[data-${d}]`).forEach((e) => { e.hidden = !e.dataset[d].split(" ").includes(v); });
  ch("se", caso.analise); ch("ct", caso.molas?.contorno); ch("kh", caso.molas?.kh_tipo);
  $$("[data-ef]").forEach((e) => { e.hidden = caso.analise !== "nao_coesivo" || caso.eficiencia?.tipo !== e.dataset.ef; });
  $("formas").innerHTML = cat.formas.map((x) => `<button type="button" data-forma="${x.id}" class="${x.id === f.id ? "ativa" : ""}" title="${esc(x.nome)}" aria-label="${esc(x.nome)}">${icone(x)}</button>`).join("");
  $("forma-nome").textContent = f.nome;
  $("campos-forma").innerHTML = f.campos.map((k) => k.sim_nao ? `<label class="linha"><input data-p="estrutura.${k.id}" type="checkbox"> ${k.rotulo}</label>` : `<label>${k.rotulo}<input data-p="estrutura.${k.id}" type="number" step="${k.inteiro ? 1 : "any"}"></label>`).join("");
  $("estacas-geral").hidden = f.id !== "geral";
  $$("[data-p]").forEach((e) => { const v = ler(e.dataset.p); if (e.type === "checkbox") e.checked = !!v; else e.value = texto(v); });
  $("dica-solo").innerHTML = caso.analise === "nao_coesivo" ? "δ: atrito entre a estaca e o solo (NAVFAC: 0,75φ para concreto). K: coeficiente de empuxo lateral. α: adesão da NAVFAC DM 7.2. E<sub>s</sub>: módulo secante, usado na curva de recalque." : caso.analise === "coesivo" ? "c<sub>u</sub>: resistência não drenada. E<sub>oed</sub> e ν entram no recalque." : "O GEO5 exige E<sub>oed</sub> e ν no cadastro do solo; no método das molas eles não mudam o resultado.";
  tabelas();
}
function completar(c) {
  const p = structuredClone(cat.padrao);
  const junta = (a, b) => { for (const [k, v] of Object.entries(b)) if (v && typeof v === "object" && !Array.isArray(v) && a[k]) junta(a[k], v); else a[k] = v; return a; };
  return junta(p, c);
}
function mudou() { clearTimeout(relogio); relogio = setTimeout(atualizar, 250); }
function carregar(c) { caso = completar(c); mostrar(); atualizar(); }

// ---------------------------------------------------------------- desenhos
const cota = (el, p, x, y, rot, W, H) => { const v = ler(p); el.insertAdjacentHTML("beforeend", `<label class="cota" style="left:${100 * x / W}%;top:${100 * y / H}%">${rot} <input data-cota="${p}" value="${v == null ? "" : String(v).replace(".", ",")}" inputmode="decimal"></label>`); };
const linha = (x1, y1, x2, y2, ex = "") => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#1b7a3d" ${ex}/>`;
const COTA = 'marker-start="url(#s)" marker-end="url(#s)"';
const DEF = '<defs><marker id="s" viewBox="-5 -5 10 10" markerWidth="7" markerHeight="7" orient="auto"><path d="M-3,3L3,-3" stroke="#1b7a3d" stroke-width="1.6"/></marker><marker id="f" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="#c62828"/></marker></defs>';
function planta(q) {
  const el = $("planta"), W = 420, H = 380, m = 58, X = q.contorno.map((p) => p[0]), Y = q.contorno.map((p) => p[1]);
  const x0 = Math.min(...X), x1 = Math.max(...X), y0 = Math.min(...Y), y1 = Math.max(...Y), k = Math.min((W - 2 * m) / (x1 - x0), (H - 2 * m) / (y1 - y0));
  const S = (x, y) => [W / 2 + (x - (x0 + x1) / 2) * k, H / 2 + (y - (y0 + y1) / 2) * k];
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Planta do bloco com as estacas numeradas">${DEF}<polygon points="${q.contorno.map((p) => S(...p).join()).join(" ")}" fill="#e2e4e8" stroke="#333"/>`;
  for (const e of q.estacas) { const [x, y] = S(e.x, e.y); s += `<circle cx="${x}" cy="${y}" r="${q.d / 2 * k}" fill="${{ canto: "#e9a3dc", borda: "#f8dcf3" }[e.posicao] || "#fff"}" stroke="#a0128a"/><text x="${x}" y="${y + 4}" text-anchor="middle" font-size="11">${e.n}</text>`; }
  const [ox, oy] = S(0, 0);
  s += `<g stroke="#c62828" stroke-width="1.4" fill="#c62828" font-size="11"><line x1="${ox}" y1="${oy}" x2="${ox + 34}" y2="${oy}" marker-end="url(#f)"/><line x1="${ox}" y1="${oy}" x2="${ox}" y2="${oy + 34}" marker-end="url(#f)"/><text x="${ox + 37}" y="${oy - 4}" stroke="none">x</text><text x="${ox + 5}" y="${oy + 44}" stroke="none">y</text></g>`;
  const [a, b] = S(x0, y0), [c, d] = S(x1, y1), cs = [];
  if (caso.estrutura.forma === "retangular") {
    s += linha(a, d + 40, c, d + 40, COTA) + linha(a - 40, b, a - 40, d, COTA); cs.push(["bx", (a + c) / 2, d + 40, "bx"], ["by", a - 34, (b + d) / 2, "by"]);
    const e = caso.estrutura, [p1, p2] = S(q.estacas[0].x, q.estacas[0].y);
    if (e.nx > 1) { const x2 = p1 + e.sx * k; s += linha(p1, b - 16, x2, b - 16, COTA); cs.push(["sx", (p1 + x2) / 2, b - 18, "sx"]); }
    if (e.ny > 1) { const y2 = p2 + e.sy * k; s += linha(c + 16, p2, c + 16, y2, COTA); cs.push(["sy", c + 26, (p2 + y2) / 2, "sy"]); }
    cs.push(["d", c - 14, b - 42, "d"], ["nx", W / 2 - 60, 12, "nx"], ["ny", W / 2 + 10, 12, "ny"]);
  } else cs.push(["d", W / 2, 14, "d"]);
  el.innerHTML = s + "</svg>"; cs.forEach(([p, x, y, r]) => cota(el, "estrutura." + p, x, y, r, W, H));
}
function corte(q) {
  const el = $("corte"), W = 420, H = 380, g = q.geo, X = q.contorno.map((p) => p[0]), x0 = Math.min(...X), x1 = Math.max(...X);
  const zt = Math.min(0, g.z_cab - g.t), zb = g.z_ponta + 0.12 * g.l, k = Math.min((H - 40) / (zb - zt), (W - 190) / (x1 - x0)), xc = W / 2 - 4, xm = (x0 + x1) / 2;
  const x = (v) => xc + (v - xm) * k, z = (v) => 24 + (v - zt) * k, base = z(zb);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Corte com o bloco, as estacas e as camadas">${DEF}`;
  q.camadas.forEach((cm, i) => { const a = Math.max(cm.z_topo, g.hz), b = Math.min(cm.z_base, zb); if (b > a) s += `<rect x="4" y="${z(a)}" width="${W - 8}" height="${z(b) - z(a)}" fill="${Vista3D.SOLOS[i % 6]}" fill-opacity=".75" stroke="#8a6d3b" stroke-width=".6"/><text x="8" y="${z(a) + 13}" font-size="11" fill="#5d4a22">${esc(cm.nome)}</text>`; });
  s += `<line x1="4" y1="${z(0)}" x2="${W - 4}" y2="${z(0)}" stroke="#2e7d32" stroke-dasharray="7 4" stroke-width="1.6"/><line x1="4" y1="${z(g.hz)}" x2="${W - 4}" y2="${z(g.hz)}" stroke="#6d2c1f" stroke-width="2"/>`;
  if (q.NA != null && q.NA < zb) s += `<line x1="4" y1="${z(q.NA)}" x2="${W - 4}" y2="${z(q.NA)}" stroke="#1565c0" stroke-width="1.4" stroke-dasharray="10 3 2 3"/><text x="${W - 8}" y="${z(q.NA) - 3}" text-anchor="end" font-size="11" fill="#1565c0">NA</text>`;
  for (const p of new Set(q.estacas.map((e) => e.x.toFixed(3)))) s += `<rect x="${x(+p - q.d / 2)}" y="${z(g.z_cab)}" width="${q.d * k}" height="${g.l * k}" fill="#c9ccd1" stroke="#7b1fa2"/>`;
  s += `<rect x="${x(x0)}" y="${z(g.z_cab - g.t)}" width="${(x1 - x0) * k}" height="${g.t * k}" fill="#b5bac2" stroke="#7b1fa2" stroke-width="1.4"/>`;
  const r = x(x1) + 22, l = x(x0) - 22;
  s += linha(r, z(g.z_cab - g.t), r, z(g.z_cab), COTA) + linha(r, z(g.z_cab), r, z(g.z_ponta), COTA) + linha(l, z(0), l, z(g.hz), COTA);
  if (g.h > 0) s += linha(l + 10, z(g.z_cab), l + 10, z(g.hz), COTA);
  el.innerHTML = s + "</svg>";
  cota(el, "geometria.t", r + 34, z(g.z_cab - g.t / 2), "t", W, H); cota(el, "geometria.l", r + 34, z(g.z_cab + g.l / 2), "l", W, H);
  cota(el, "geometria.hz", l - 36, z(g.hz / 2), "hz", W, H); cota(el, "geometria.h", l - 36, Math.max(z(g.hz - g.h / 2), z(g.hz / 2) + 20), "h", W, H);
  if (caso.NA != null) cota(el, "NA", W - 44, Math.min(z(caso.NA) + 14, H - 10), "GWT", W, H);
}

// ---------------------------------------------------------------- resultado
function resultado(r) {
  $("veredito").innerHTML = r.ok ? '<span class="ok">Atende</span>' : '<span class="nok">Não atende</span>';
  let h = r.avisos.map((a) => `<p class="dica">${esc(a)}</p>`).join("");
  h += r.blocos.map((b) => `<h2>${esc(b.titulo)}</h2><div class="rolar"><table><thead><tr>${b.cab.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${b.linhas.map((l) => `<tr>${l.map((v) => `<td class="${v === "atende" ? "ok" : v === "não atende" ? "nok" : ""}">${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>${b.nota ? `<p class="dica">${esc(b.nota)}</p>` : ""}`).join("");
  $("resultado").innerHTML = h;
}
async function atualizar() {
  const n = ++pedido;
  try {
    const q = await api("/api/croqui", { caso }); if (n !== pedido) return;
    if (!document.activeElement?.dataset?.cota) { planta(q); corte(q); }
    const r = await api("/api/calcular", { caso }); if (n !== pedido) return;
    $("erro").hidden = true; $("painel").style.opacity = 1; resultado(r); Vista3D.desenhar($("v3d"), { ...q, N: r.N });
  } catch (e) { if (n === pedido) { $("erro").textContent = e.message; $("erro").hidden = false; $("veredito").textContent = ""; $("resultado").innerHTML = ""; } }
}

// ---------------------------------------------------------------- rodar
async function rodar(geo5) {
  const bs = [$("so-memoria"), $("com-geo5")]; bs.forEach((b) => { b.disabled = true; });
  $("msg-rodar").textContent = "Rodando…"; $("arquivos").innerHTML = $("comparacao").innerHTML = ""; $("log").hidden = false; $("log").textContent = "";
  try {
    await api("/api/executar", { caso, geo5 });
    for (;;) {
      await new Promise((r) => setTimeout(r, 900)); const e = await api("/api/estado");
      $("log").textContent = e.log.join("\n"); $("log").scrollTop = 1e6;
      if (e.rodando) continue;
      if (e.erro) throw new Error(e.erro);
      const r = e.resultado; $("msg-rodar").innerHTML = r.ok ? '<span class="ok">Pronto. O grupo atende.</span>' : '<span class="nok">Pronto. O grupo não atende; veja a memória.</span>';
      $("arquivos").innerHTML = "<p>" + Object.entries(r.arquivos).map(([k, v]) => `<a href="${v}" target="_blank">Memória em ${k.toUpperCase()}</a>`).join(" · ") + `</p><p class="dica">Pasta: ${esc(r.pasta)}</p>`;
      if (r.comparacao) $("comparacao").innerHTML = `<h2>Comparação com o GEO5</h2><table><thead><tr><th>Grandeza</th><th>Manual</th><th>GEO5</th><th>Diferença</th></tr></thead><tbody>${r.comparacao.linhas.map((l) => `<tr><td>${esc(l.nome)}</td><td>${br(l.manual, l.casas)}</td><td>${br(l.geo5, l.casas)}</td><td class="${l.ok ? "ok" : "nok"}">${l.dif == null ? "–" : br(Math.abs(l.dif) < 0.05 ? 0 : l.dif, 1) + " %"}</td></tr>`).join("")}</tbody></table>`;
      break;
    }
  } catch (e) { $("msg-rodar").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
  bs.forEach((b) => { b.disabled = false; });
}

// ---------------------------------------------------------------- eventos
document.addEventListener("input", (ev) => {
  const e = ev.target, d = e.dataset;
  if (d.p) { gravar(d.p, valor(e)); if (e.tagName === "SELECT") mostrar(); mudou(); }
  else if (d.l !== undefined) { const t = e.closest("table").id; caso[t][d.l][d.k] = valor(e); if (e.tagName === "SELECT") tabelas(); mudou(); }
});
document.addEventListener("change", (ev) => {
  const e = ev.target; if (!e.dataset.cota) return;
  const v = Number(e.value.replace(",", ".")); if (e.value.trim() === "" || !isFinite(v)) return atualizar();
  gravar(e.dataset.cota, v); mostrar(); e.blur(); atualizar();
});
document.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && ev.target.dataset.cota) ev.target.blur(); });
document.addEventListener("click", (ev) => {
  const e = ev.target.closest("button"); if (!e) return;
  if (e.dataset.aba) { $$("#abas button").forEach((b) => b.classList.toggle("ativa", b === e)); $$(".aba").forEach((a) => { a.hidden = a.id !== "aba-" + e.dataset.aba; }); }
  else if (e.dataset.forma) {
    const f = cat.formas.find((x) => x.id === e.dataset.forma); caso.estrutura.forma = f.id; f.campos.forEach((k) => { if (k.id === "n") caso.estrutura.n = k.padrao; else caso.estrutura[k.id] ??= k.padrao; }); mostrar(); mudou();
  } else if (e.dataset.tira !== undefined) { caso[e.closest("table").id].splice(+e.dataset.tira, 1); tabelas(); mudou(); }
});
$("mais-camada").onclick = () => { const u = caso.camadas[caso.camadas.length - 1]; u.espessura ??= 5; caso.camadas.push({ ...u, nome: `Solo ${caso.camadas.length + 1}`, espessura: null }); tabelas(); mudou(); };
$("mais-carga").onclick = () => { caso.cargas.push({ ...caso.cargas[caso.cargas.length - 1], nome: `Carga ${caso.cargas.length + 1}` }); tabelas(); mudou(); };
$("modulos").onclick = async () => { try { Object.assign(caso.material, await api("/api/modulos", { fck: caso.material.fck })); mostrar(); mudou(); } catch (e) { $("erro").textContent = e.message; $("erro").hidden = false; } };
$("so-memoria").onclick = () => rodar(false); $("com-geo5").onclick = () => rodar(true);
$("exemplo").onchange = (e) => carregar(exemplos[e.target.value].caso);
$("salvar").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(caso, null, 1)], { type: "application/json" })); a.download = (caso.nome || "grupo") + ".json"; a.click(); };
$("abrir").onclick = () => $("arquivo").click();
$("arquivo").onchange = async (e) => { try { carregar(JSON.parse(await e.target.files[0].text())); } catch { $("erro").textContent = "O arquivo não é um caso deste programa."; $("erro").hidden = false; } e.target.value = ""; };
(async () => { [cat, exemplos] = [await api("/api/catalogo"), await api("/api/exemplos")]; $("exemplo").innerHTML = exemplos.map((x, i) => `<option value="${i}">${esc(x.caso.nome)}</option>`).join(""); carregar(exemplos[0].caso); })();
