"use strict";
// Aba Otimizador: módulo opcional. Cria a própria aba; sem este arquivo o programa funciona igual.
(() => {
  const OT = () => caso.otimizador ??= {};
  const CAP = { nao_coesivo: "solo drenado: NAVFAC DM 7.2 com eficiência do grupo", coesivo: "solo não drenado: bloco de terra e soma das estacas", nenhuma: "não verificar" };
  const LIM = [["recalque", "Recalque máximo do bloco (mm)", "molas coesivo"], ["horizontal", "Deslocamento horizontal máximo (mm)", "molas"], ["rotacao", "Rotação máxima (°)", "molas"], ["sigma", "Tensão média máxima no concreto da estaca (MPa)", "molas nao_coesivo coesivo"]];
  const PRE = [["estaca", "Concreto da estaca (R$/m³)"], ["bloco", "Concreto do bloco (R$/m³)"], ["aco", "Aço das estacas (R$/kg)"], ["perfuracao", "Perfuração (R$/m)"]];
  const UN = { recalque: "mm", horizontal: "mm", rotacao: "°" };
  let vars = [], res = null, antes = null, sel = null, aplicada = null, ver = 0;

  const nav = $("abas"), bt = document.createElement("button");
  bt.dataset.aba = "otimizador"; bt.textContent = "Otimizador"; nav.insertBefore(bt, nav.querySelector("[data-aba=calcular]"));
  const aba = document.createElement("div"); aba.className = "aba"; aba.id = "aba-otimizador"; aba.hidden = true; $("aba-calcular").before(aba);
  aba.insertAdjacentHTML("beforebegin", `<style>#aba-otimizador table{font-variant-numeric:tabular-nums} #ot-faixas input{min-width:46px;padding:5px 5px} #ot-faixas td:first-child{min-width:150px} #aba-otimizador td{white-space:nowrap} #aba-otimizador td:first-child{white-space:normal} .ot-cartoes{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin:8px 0}
    .ot-cartao{border:1px solid var(--linha);border-radius:6px;padding:10px 12px} .ot-cartao.sel{border:2px solid var(--azul);padding:9px 11px} .ot-cartao h3{margin:0 0 4px;font-size:14px} .ot-cartao p{margin:2px 0} .ot-cartao button{margin-top:8px}
    #ot-lista tr[data-i]{cursor:pointer} #ot-lista tr.sel td{background:#e6f0f8} #ot-graf svg{width:100%;height:auto;display:block} .ot-barra{display:inline-block;width:90px;height:8px;background:#e6eaee;border-radius:4px;vertical-align:middle;overflow:hidden} .ot-barra i{display:block;height:100%;background:var(--azul)} .ot-barra i.x{background:var(--vermelho)}
    #ot-lista td{white-space:nowrap}</style>`);

  const inp = (k, v, r, ex = "") => `<input data-ot="${k}" value="${esc(v ?? "")}" aria-label="${esc(r)}" inputmode="decimal" ${ex}>`;
  const campo = (k, r, d = "") => `<label>${r}${inp(k, k.split(".").reduce((o, x) => o?.[x], OT()), r)}${d ? `<span class="dica">${d}</span>` : ""}</label>`;

  function solos(cap) {
    const drenado = cap === "nao_coesivo", l = caso.camadas;
    const cols = drenado ? [["phi", "φ<sub>ef</sub> (°)", "nao_coesivo"], ["delta", "δ (°)", "nao_coesivo"], ["K", "K", "nao_coesivo"], ["cu", "c<sub>u</sub> (kPa)", "coesivo"], ["alfa", "α", "coesivo"]] : [["cu", "c<sub>u</sub> (kPa)"]];
    const v = (p, r, d = "") => `<label>${r}<input data-op="${p}" type="number" step="any" value="${ler(p) ?? ""}">${d ? `<span class="dica">${d}</span>` : ""}</label>`;
    const op = (p, o) => `<select data-op="${p}">${Object.entries(o).map(([k, n]) => `<option value="${k}" ${ler(p) === k ? "selected" : ""}>${n}</option>`).join("")}</select>`;
    let h = `<div class="rolar"><table><thead><tr><th>Camada</th>${drenado ? "<th>Tipo</th>" : ""}${cols.map((c) => `<th>${c[1]}</th>`).join("")}</tr></thead><tbody>` + l.map((cm, i) => `<tr><td>${esc(cm.nome)}</td>` +
      (drenado ? `<td><select data-os="${i}" data-k="tipo" aria-label="Tipo da camada ${i + 1}"><option value="nao_coesivo">não coesivo</option><option value="coesivo" ${cm.tipo === "coesivo" ? "selected" : ""}>coesivo</option></select></td>` : "") +
      cols.map(([k, , t]) => { const off = t && (cm.tipo || "nao_coesivo") !== t; return `<td><input data-os="${i}" data-k="${k}" type="number" step="any" aria-label="${k}, camada ${i + 1}" value="${off ? "" : cm[k] ?? ""}" ${off ? "disabled" : ""}></td>`; }).join("") + "</tr>").join("") + "</tbody></table></div><div class=\"campos\">";
    h += v("SF", "SF<sub>cp</sub>: fator de segurança do grupo", "Vale também para a estaca mais carregada.") + v("capacidade.Nc", "N<sub>c</sub> (ponta em solo coesivo)");
    if (drenado) h += `<label>Execução da estaca${op("capacidade.execucao", { cravada: "cravada (driven)", escavada: "escavada (bored)" })}</label>` + v("capacidade.kdc", "k<sub>dc</sub> (critical depth)") + v("capacidade.Nq", "N<sub>q</sub>", "Em branco: calculado.") +
      `<label>Eficiência do grupo η<sub>g</sub>${op("eficiencia.tipo", { la_barre: "La Barré", seiler: "Seiler-Keeney", ufc: "UFC 3-220-01A", input: "informada" })}</label>` + (caso.eficiencia?.tipo === "input" ? v("eficiencia.valor", "η<sub>g</sub> informada") : "");
    return h + "</div>";
  }

  function montar() {
    const o = OT(), an = caso.analise, cap = an === "molas" ? o.capacidade : an;
    aba.innerHTML = `<h2>Otimizador <small>opcional</small></h2>
      <p class="dica">Testa as combinações das faixas abaixo com o cálculo manual e compara as que atendem. O caso só muda quando você aplica uma opção. A mais barata nem sempre é a melhor: compare também a utilização de cada verificação.</p>
      <h2>Medidas a variar</h2><div class="rolar"><table id="ot-faixas"><thead><tr><th>Medida</th><th>Atual</th><th>Mínimo</th><th>Máximo</th><th>Passo</th><th>ou lista</th></tr></thead><tbody>${vars.map((v) => { const f = o.faixas?.[v.id] || {}; return `<tr><td>${esc(v.nome)}</td><td>${br(v.atual, Number.isInteger(v.atual) ? 0 : 2)}</td>${["min", "max", "passo"].map((k) => `<td>${inp(`faixas.${v.id}.${k}`, f[k], `${v.nome}, ${k}`)}</td>`).join("")}<td>${inp(`faixas.${v.id}.lista`, f.lista, `${v.nome}, lista`, 'placeholder="0,6; 0,8" style="min-width:92px"')}</td></tr>`; }).join("")}</tbody></table></div>
      <p class="dica">Linha em branco: a medida fica como está no caso. ${caso.estrutura.forma === "retangular" || caso.estrutura.forma === "circular" ? "O bloco acompanha as estacas." : "Nesta forma as estacas ficam no lugar; para variar número e espaçamento, use o bloco retangular ou o circular."} <span id="ot-n"></span></p>
      <div class="campos">${campo("folga", "Folga do bloco além da face das estacas (m)", "Em branco: a folga do caso atual.")}${campo("pilar.ax", "Pilar, medida em x (m)")}${campo("pilar.ay", "Pilar, medida em y (m)", "Verifica o bloco rígido: t ≥ (a − a<sub>p</sub>)/3, NBR 6118, 22.7.1.")}</div>
      <h2>Capacidade do solo</h2>
      ${an === "molas" ? `<label>O método das molas não verifica se o solo suporta a carga. Verificar com<select data-ot="capacidade"><option value="">escolha</option>${Object.entries(CAP).map(([k, n]) => `<option value="${k}" ${o.capacidade === k ? "selected" : ""}>${n}</option>`).join("")}</select></label>` : `<p class="dica">Pela análise do caso, ${CAP[an]}.</p>`}
      ${an === "molas" && cap && cap !== "nenhuma" ? solos(cap) : ""}${an === "coesivo" ? `<div class="campos"><label>N<sub>c</sub> (ponta da estaca isolada)<input data-op="capacidade.Nc" type="number" step="any" value="${ler("capacidade.Nc") ?? ""}"></label></div>` : ""}
      <h2>Limites</h2><div class="campos">${LIM.filter((l) => l[2].split(" ").includes(an)).map(([k, r]) => campo("limites." + k, r)).join("")}</div>
      <p class="dica">Em branco: o valor aparece na comparação, mas não reprova. ${an === "nao_coesivo" ? "O recalque é comparado com o s<sub>lim</sub> da aba Análise." : ""}</p>
      ${an === "molas" ? `<label class="linha"><input type="checkbox" data-ot="tracao" ${o.tracao ? "checked" : ""}> Aceitar estaca tracionada (o programa não verifica o arrancamento)</label>
      <label class="linha"><input type="checkbox" data-ot="dimensiona" ${o.dimensiona === false ? "" : "checked"}> Dimensionar o número de barras, com o diâmetro da aba Armadura</label>
      <div class="campos">${campo("dmax", "Diâmetro máximo do agregado (mm)", "Espaço livre entre barras: NBR 6118, 18.4.2.2. Em branco: só 20 mm e o diâmetro da barra.")}</div>` : ""}
      <h2>Preços unitários <small>opcional</small></h2><div class="campos">${PRE.filter((p) => an === "molas" || p[0] !== "aco").map(([k, r]) => campo("precos." + k, r)).join("")}</div>
      <p class="dica">Sem preços, o consumo é o volume de concreto${an === "molas" ? " e o aço das estacas" : ""}.</p>
      <p><button id="ot-ir" class="principal">Procurar opções</button> <button id="ot-parar" hidden>Parar</button> <span id="ot-msg"></span></p><div id="ot-res"></div>`;
    $("ot-ir").onclick = procurar; $("ot-parar").onclick = () => api("/api/otimizador/parar", {}).catch(() => {});
    resultadoOt();
  }
  let espera = 0;
  const contar = () => { clearTimeout(espera); espera = setTimeout(ler_, 200); };       // espera a digitação parar
  async function ler_() {
    const n = ++ver;
    let d; try { d = await api("/api/otimizador/dados", { caso }); } catch (e) { d = { falha: e.message }; }
    if (n !== ver) return;
    if (d.falha) { if ($("ot-n")) $("ot-n").innerHTML = `<span class="nok">${esc(d.falha)}</span>`; return; }
    const outras = JSON.stringify(d.variaveis) !== JSON.stringify(vars); vars = d.variaveis;
    if (outras) montar();
    $("ot-n").textContent = d.combinacoes > 1 ? `${br(d.combinacoes, 0)} combinações.` : "";
  }

  async function procurar() {
    const m = $("ot-msg"); $("ot-ir").disabled = true; m.textContent = "Começando…"; res = null; $("ot-res").innerHTML = "";
    try {
      await api("/api/otimizador/iniciar", { caso }); $("ot-parar").hidden = false;
      for (;;) {
        await new Promise((r) => setTimeout(r, 500)); const e = await api("/api/otimizador/estado", {});
        const falta = e.k > 20 ? e.segundos / e.k * (e.n - e.k) : null;
        $("ot-msg").textContent = `${br(e.k, 0)} de ${br(e.n, 0)}, ${br(e.passam, 0)} atendem${falta == null ? "" : `, faltam cerca de ${falta < 60 ? Math.ceil(falta) + " s" : Math.ceil(falta / 60) + " min"}`}`;
        if (e.rodando) continue;
        if (e.falha) throw new Error(e.falha);
        res = e.resultado; sel = null; $("ot-msg").textContent = ""; break;
      }
    } catch (e) { $("ot-msg").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
    if ($("ot-ir")) { $("ot-ir").disabled = false; $("ot-parar").hidden = true; }
    resultadoOt();
  }

  const nome = (o) => o.marcas?.length ? o.marcas.map((m) => m[0].toUpperCase() + m.slice(1)).join(" e ") : "";
  const consumo = (o) => o.custo != null ? `R$ ${br(o.custo, 0)}` : `${br(o.volume, 1)} m³`;
  const temAco = () => caso.analise === "molas";
  function grafico() {
    const W = 560, H = 250, e0 = res.eixos[0], pts = [...res.fronteira, ...(res.atual ? [res.atual] : [])], xs = [...res.nuvem.map((p) => p[0]), ...pts.map((o) => o[e0])], ys = [...res.nuvem.map((p) => p[1]), ...pts.map((o) => o.uso)].filter((v) => v != null);
    const passo = (d) => { const p = 10 ** Math.floor(Math.log10(d || 1)); return [1, 2, 5, 10].map((k) => k * p).find((k) => d / k <= 5); };
    const x1 = Math.max(...xs), x0 = Math.min(...xs), px = passo(x1 - x0 || x1 || 1), a = Math.floor(x0 / px) * px, b = Math.max(Math.ceil(x1 / px) * px, a + px), yt = Math.max(1, Math.min(2, Math.max(...ys)));
    const X = (v) => 48 + (v - a) / (b - a) * (W - 66), Y = (v) => H - 38 - Math.min(v, yt) / yt * (H - 56), cor = { "econômica": "#b45f06", "equilibrada": "#155a8a", "conservadora": "#1b7a3d" };
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Consumo e utilização das opções que atendem">`;
    for (let v = a; v <= b + px / 2; v += px) s += `<line x1="${X(v)}" y1="${Y(0)}" x2="${X(v)}" y2="${Y(yt)}" stroke="#eceff2"/><text x="${X(v)}" y="${H - 22}" text-anchor="middle" font-size="11" fill="#5b6875">${br(v, px < 1 ? 1 : 0)}</text>`;
    for (let v = 0; v <= yt + .01; v += .25) s += `<line x1="48" y1="${Y(v)}" x2="${W - 18}" y2="${Y(v)}" stroke="${Math.abs(v - 1) < .01 ? "#b3261e" : "#eceff2"}"/><text x="42" y="${Y(v) + 4}" text-anchor="end" font-size="11" fill="#5b6875">${br(v, 2)}</text>`;
    s += `<text x="${W - 18}" y="${H - 6}" text-anchor="end" font-size="11" fill="#5b6875">${e0 === "custo" ? "custo (R$)" : "concreto, estacas e bloco (m³)"}</text><text x="48" y="11" font-size="11" fill="#5b6875">maior utilização (1,00 é o limite)</text>`;
    s += res.nuvem.map(([x, y]) => `<circle cx="${X(x).toFixed(1)}" cy="${Y(y).toFixed(1)}" r="2" fill="#b9c2cb"/>`).join("");
    s += res.fronteira.map((o, i) => o.marcas.length ? "" : `<circle data-i="${i}" cx="${X(o[e0])}" cy="${Y(o.uso)}" r="4" fill="#fff" stroke="#5b6875" stroke-width="1.5" style="cursor:pointer"><title>${esc(o.arranjo)} d ${br(o.d)} l ${br(o.l)}</title></circle>`).join("");
    if (res.atual) { const u = res.atual.uso ?? yt; s += `<path d="M${X(res.atual[e0]) - 5},${Y(u) - 5}l10,10m0,-10l-10,10" stroke="#1c2733" stroke-width="2"/><text x="${X(res.atual[e0]) + 8}" y="${Y(u) + 4}" font-size="11">caso atual</text>`; }
    s += res.fronteira.map((o, i) => { if (!o.marcas.length) return ""; const x = X(o[e0]), dir = x > W - 130; return `<circle data-i="${i}" cx="${x}" cy="${Y(o.uso)}" r="6" fill="${cor[o.marcas[0]]}" style="cursor:pointer"/><text x="${x + (dir ? -10 : 10)}" y="${Y(o.uso) - 7}" text-anchor="${dir ? "end" : "start"}" font-size="12" font-weight="600" fill="${cor[o.marcas[0]]}">${esc(nome(o))}</text>`; }).join("");
    return `<div id="ot-graf">${s}</svg></div>`;
  }
  const verifs = (o) => `<table><thead><tr><th>Verificação</th><th>Solicitação</th><th>Limite</th><th>Utilização</th><th>Folga</th><th></th></tr></thead><tbody>${o.ver.map((v) => { const c = v.un === "" ? 2 : v.un === "kN" ? 0 : 2, f = v.uso == null; return `<tr><td>${esc(v.nome)}</td><td>${br(v.sol, c)} ${v.un}</td><td>${br(v.lim, c)} ${v.un}</td><td class="${f || v.uso > 1 + 1e-9 ? "nok" : ""}">${f ? "não atende" : br(v.uso, 2)}</td><td>${f ? "–" : br(100 * (1 - v.uso), 0) + " %"}</td><td><span class="ot-barra"><i class="${f || v.uso > 1 + 1e-9 ? "x" : ""}" style="width:${f ? 100 : Math.min(100, 100 * v.uso)}%"></i></span></td></tr>`; }).join("")}</tbody></table>
    ${o.ver.some((v) => !v.conta) ? '<p class="dica">Altura do bloco rígido e taxas de armadura são exigências de norma: têm de atender, mas não entram na maior utilização.</p>' : ""}${o.ver.some((v) => v.un === "kN") ? '<p class="dica">Nas capacidades, o limite é a resistência dividida pelo SF<sub>cp</sub>, e a solicitação é a maior de todas as cargas, com o peso do bloco.</p>' : ""}`;
  const medidas = (o) => `${o.arranjo.includes("x") ? `${o.arranjo} = ${o.estacas}` : o.estacas} estacas, d = ${br(o.d)} m, l = ${br(o.l)} m`;
  function cartao(o, i) {
    return `<div class="ot-cartao ${sel === i ? "sel" : ""}"><h3>${esc(nome(o))}</h3><p>${medidas(o)}</p><p>Espaçamento ${br(o.esp)} m, bloco ${br(o.bx)} x ${br(o.by)} x ${br(o.t)} m</p>${o.barras ? `<p>${o.barras} barras de ${br(caso.armadura.fi, 0)} mm por estaca</p>` : ""}<p><b>${consumo(o)}</b>${o.custo != null ? ` · ${br(o.volume, 1)} m³` : ""}${o.aco ? ` · ${br(o.aco, 0)} kg de aço` : ""}</p><p>Menor folga <b>${br(100 * (1 - o.uso), 0)} %</b> (utilização ${br(o.uso)})<br><span class="dica">${esc(o.governa || "")}</span></p><button type="button" data-i="${i}">Ver detalhes</button></div>`;
  }
  function resultadoOt() {
    const el = $("ot-res"); if (!el || !res) return;
    const motivos = res.motivos.length ? `<p class="dica">Motivos de reprovação (um grupo pode ter mais de um): ${res.motivos.map(([m, n]) => `${esc(m)} (${br(n, 0)})`).join("; ")}.</p>` : "";
    if (!res.fronteira.length) { el.innerHTML = `<h2>Resultado</h2><p class="nok">Nenhuma das ${br(res.feitas, 0)} combinações atende.</p>${motivos}<p>Amplie as faixas ou reveja os limites.</p>`; return; }
    const ex = [["recalque", "Recalque"], ["horizontal", "Desl. horiz."], ["rotacao", "Rotação"]].filter(([k]) => res.fronteira.some((o) => o[k] != null)), aco = temAco();
    const ordem = ["econômica", "equilibrada", "conservadora"], marc = res.fronteira.map((o, i) => [o, i]).filter(([o]) => o.marcas.length).sort((a, b) => ordem.indexOf(a[0].marcas[0]) - ordem.indexOf(b[0].marcas[0]));
    const lin = (o, i) => `<tr ${i < 0 ? "" : `data-i="${i}" tabindex="0"`} class="${i >= 0 && i === sel ? "sel" : ""}"><td>${i < 0 ? "<b>Caso atual</b>" + (o.ok ? "" : ' <span class="nok">não atende</span>') : nome(o) ? `<b>${esc(nome(o))}</b>` : ""}</td><td>${esc(o.arranjo)}</td><td>${br(o.d)}</td><td>${br(o.l)}</td><td>${br(o.esp)}</td><td>${br(o.bx)} x ${br(o.by)} x ${br(o.t)}</td><td>${br(o.vol_estacas, 1)}</td><td>${br(o.vol_bloco, 1)}</td>${aco ? `<td>${o.barras ? o.barras : "–"}</td><td>${o.aco ? br(o.aco, 0) : "–"}</td>` : ""}${res.eixos[0] === "custo" ? `<td>${br(o.custo, 0)}</td>` : ""}${ex.map(([k]) => `<td>${br(o[k], k === "rotacao" ? 3 : 1)}</td>`).join("")}<td>${o.uso == null ? "–" : br(o.uso)}</td><td>${esc(o.governa || "")}</td></tr>`;
    el.innerHTML = `<h2>Resultado</h2>${res.completo ? "" : "<p><b>Busca interrompida:</b> as opções abaixo saem só das combinações já calculadas.</p>"}
      <p>${br(res.feitas, 0)} combinações calculadas, ${br(res.feitas - res.reprovadas, 0)} atendem. ${res.fronteira.length > 1 ? `As ${br(res.fronteira.length, 0)} abaixo são as que nenhuma outra supera ao mesmo tempo em consumo e em utilização.` : "Uma delas supera todas as outras em consumo e em utilização."}</p>
      <div class="ot-cartoes">${marc.map(([o, i]) => cartao(o, i)).join("")}</div>${grafico()}
      <p class="dica">Econômica: menor ${res.eixos[0] === "custo" ? "custo" : "volume de concreto, e depois menor aço"}. Conservadora: menor utilização dentro das faixas dadas. Equilibrada: a mais próxima do ponto ideal, que teria o menor consumo e a menor utilização juntos, com os dois eixos de 0 a 1.${aco ? " Um mesmo grupo pode aparecer com duas armaduras: a mínima que atende e a que tira a flexão da posição de verificação mais apertada." : ""}</p>
      <div id="ot-det"></div>
      <h2>Comparação</h2><div class="rolar" style="max-height:420px"><table id="ot-lista"><thead><tr><th>Opção</th><th>Estacas</th><th>d (m)</th><th>l (m)</th><th>s (m)</th><th>Bloco (m)</th><th>Concreto, estacas (m³)</th><th>Concreto, bloco (m³)</th>${aco ? "<th>Barras</th><th>Aço (kg)</th>" : ""}${res.eixos[0] === "custo" ? "<th>Custo (R$)</th>" : ""}${ex.map(([k, r]) => `<th>${r} (${UN[k]})</th>`).join("")}<th>Maior utilização</th><th>Verificação que governa</th></tr></thead><tbody>${res.atual ? lin(res.atual, -1) : ""}${res.fronteira.map(lin).join("")}</tbody></table></div>
      <p class="dica">Da mais equilibrada para a menos. Clique em uma linha para ver as verificações.</p><button type="button" id="ot-csv">Baixar a comparação (CSV)</button>
      ${motivos}${res.avisos.map((a) => `<p class="dica">${esc(a)}</p>`).join("")}`;
    $("ot-csv").onclick = csv; detalhe();
  }
  function detalhe() {
    const el = $("ot-det"); if (!el) return;
    const volta = antes ? '<button type="button" id="ot-volta">Voltar ao caso anterior</button>' : "";
    if (sel == null) { el.innerHTML = volta ? `<p>${volta}</p>` : ""; } else {
      const o = res.fronteira[sel];
      el.innerHTML = `<h2>Verificações ${nome(o) ? "da opção " + esc(nome(o).toLowerCase()) : "da opção escolhida"}</h2><p>${medidas(o)}, bloco ${br(o.bx)} x ${br(o.by)} x ${br(o.t)} m</p><div class="rolar">${verifs(o)}</div><p><button type="button" id="ot-usar" class="principal">Aplicar ao caso</button> ${volta} ${aplicada === o ? '<span class="ok">Aplicada. O desenho e o resultado ao lado já são os dela.</span>' : ""}</p>`;
      $("ot-usar").onclick = () => { antes ??= structuredClone(caso); const ot = caso.otimizador; caso = completar(structuredClone(o.caso)); caso.otimizador = ot; mostrar(); atualizar(); aplicada = o; contar(); detalhe(); };
    }
    if ($("ot-volta")) $("ot-volta").onclick = () => { const ot = caso.otimizador; caso = antes; caso.otimizador = ot; antes = aplicada = null; mostrar(); atualizar(); contar(); detalhe(); };
  }
  function csv() {
    const n = (v, c = 3) => v == null ? "" : String(+Number(v).toFixed(c)).replace(".", ","), todas = [...(res.atual ? [res.atual] : []), ...res.fronteira], nv = [...new Set(todas.flatMap((o) => o.ver.map((v) => v.nome)))];
    const cab = ["Opção", "Arranjo", "Estacas", "d (m)", "l (m)", "s (m)", "bx (m)", "by (m)", "t (m)", "Concreto estacas (m³)", "Concreto bloco (m³)", "Barras por estaca", "Aço (kg)", "Custo (R$)", "Recalque (mm)", "Desl. horizontal (mm)", "Rotação (°)", "Maior utilização", ...nv.map((v) => "Utilização: " + v)];
    const ls = todas.map((o) => [o === res.atual ? "Caso atual" : nome(o), o.arranjo, o.estacas, n(o.d), n(o.l), n(o.esp), n(o.bx), n(o.by), n(o.t), n(o.vol_estacas), n(o.vol_bloco), o.barras ?? "", n(o.aco, 0), n(o.custo, 2), n(o.recalque), n(o.horizontal), n(o.rotacao, 5), n(o.uso), ...nv.map((k) => n(o.ver.find((v) => v.nome === k)?.uso))]);
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff" + [cab, ...ls].map((l) => l.map((x) => `"${String(x).replace(/"/g, '""')}"`).join(";")).join("\r\n")], { type: "text/csv" })); a.download = (caso.nome || "grupo") + " - opções.csv"; a.click();
  }

  const seleciona = (i) => { sel = i; $$("#ot-lista tr[data-i]").forEach((t) => t.classList.toggle("sel", +t.dataset.i === i)); $$(".ot-cartao").forEach((c) => c.classList.toggle("sel", +c.querySelector("button").dataset.i === i)); detalhe(); $("ot-det").scrollIntoView({ block: "nearest" }); };
  aba.addEventListener("click", (ev) => { const e = ev.target.closest("[data-i]"); if (e) seleciona(+e.dataset.i); });
  aba.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && ev.target.dataset.i && ev.target.tagName === "TR") seleciona(+ev.target.dataset.i); });
  aba.addEventListener("input", (ev) => {
    const e = ev.target, d = e.dataset;
    if (d.ot) { gravar("otimizador." + d.ot, e.type === "checkbox" ? e.checked : e.value); if (d.ot === "capacidade") montar(); contar(); }
    else if (d.op) { gravar(d.op, valor(e)); if (d.op === "eficiencia.tipo") montar(); mudou(); }
    else if (d.os !== undefined) { caso.camadas[d.os][d.k] = valor(e); if (d.k === "tipo") montar(); mudou(); }
  });
  let aberto = null;
  bt.addEventListener("click", () => { if (aberto !== caso) { if (!antes || antes.nome !== caso.nome) { res = null; antes = null; } aberto = caso; } vars = []; montar(); ler_(); });
})();
