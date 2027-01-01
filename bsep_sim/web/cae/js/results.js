// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Results tab, native. Charts with one shared cursor (the figures of server/figures.py), heatmaps (whole engine, wall section, the 2-D gas flow),
   the 3-D wall, CFD gallery, compare designs, datasheet, report, hand checks, warnings, station data and the verification registry.
   Every number comes from the live results (engine.s.t1 / t2 / hand) or from the same server tasks the old pages used (fig_cooling, engine_section, wall2d, flow, surface,
   datasheet, report). Pages are registered in C.natPages (studies.js), which replaces the old iframe embed of the same page. */
(function (C) {
  const { q, qa, H, GL, A, cap, cv } = C, ST = C.STATE;
  const KC = ['--k1', '--k2', '--k3', '--k4', '--k5', '--k6'];
  const nz = a => (a || []).map(v => (v == null ? NaN : v));
  const kT = v => KIND.T.to(v), kB = v => KIND.P.to(v * 1e5);
  const T1 = () => engine.s.t1, T2 = () => engine.s.t2;
  const cool = () => !!(engine.cfg && (engine.cfg.cooling || []).length);
  const needCool = () => '<div class="banner">' + GL.need + '<span>No cooling circuit. Add one in Cooling.</span></div>';
  const wait = what => ((C.coolFail() || C.coolNone()) && /cooling march/.test(what) ? '<div class="empty">' + C.coolWait('') + '</div>' : C.waitBox(GL.running + ' ' + what));
  const task = (id, name, params, run) => C.task(id, name, params || {}, { run: run !== false, label: name, stage: 'cooling' });
  const taskBox = (t, msg) => !t ? '' : t.busy ? C.progBox(t.name, msg || 'Calculating') : t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : '';
  const legs = () => { const t2 = T2(); if (!t2) return []; const out = []; for (const c of t2.circuits) for (const leg of c.legs) { const ix = leg.x_mm.map((_, i) => i).sort((a, b) => leg.x_mm[a] - leg.x_mm[b]), g = k => ix.map(i => leg[k][i]); out.push({ c: c.index, leg: leg.leg, x: g('x_mm'), T_wg: g('T_wg'), T_wc: g('T_wc'), T_b: g('T_b'), q: g('q_MW_m2'), p: g('p_bar'), u: g('velocity'), h: g('h_c'), w: g('width_mm'), hh: g('height_mm'), rib: g('rib_mm') }); } return out; };
  const xr = () => { const g = T1().geometry; return [g.contour_x_mm[0], g.contour_x_mm[g.contour_x_mm.length - 1]]; };
  const kv_ = (l, v, u) => '<div class="ro"><span>' + l + '</span><b>' + v + '</b><u>' + (u || '') + '</u></div>';
  const key2 = items => '<div class="key2">' + items.map(i => '<span><i style="background:var(' + i[0] + ')"></i>' + i[1] + '</span>').join('') + '</div>';
  const card = (id, wk, title, subt, body, right) => C.card(id, wk, title, subt, body, right);
  const dt = (head, rows) => '<table class="dt"><thead><tr>' + head.map(h => '<th' + (h[1] ? ' class="n"' : '') + '>' + h[0] + '</th>').join('') + '</tr></thead><tbody>' + rows.map(r => '<tr' + (r.cls ? ' class="' + r.cls + '"' : '') + '>' + r.cells.map((c, i) => '<td' + (head[i] && head[i][1] ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</tbody></table>';
  const csvBtn = (id, label) => '<button class="bt sm" data-csv="' + id + '">' + (label || 'CSV') + '</button>';

  /* ================================================================== stacked charts with the shared cursor ================================================================== */
  const stackHosts = (idp, n, h) => Array.from({ length: n }, (_, i) => '<div class="pn" id="' + idp + i + '"></div>').join('');
  const drawStack = (idp, panels, ex) => {
    const [xlo, xhi] = xr();
    panels.forEach((p, i) => { const host = q('#' + idp + i); if (!host) return; C.chart(host, Object.assign({ h: p.h || 128, xlo, xhi, sync: true, tipTitle: x => 'x ' + C.mmT(x, 1), xlab: i === panels.length - 1 ? 'x, mm (throat at 0)' : null, right: 128 }, p, { series: p.ser }, ex || {})); });
  };
  const ser = (L, k, f, n, c, dash) => ({ n, c, x: L.x, y: nz(L[k]).map(f), dash, w: 1.9 });

  const cardStacked = () => {
    const L = legs()[0]; if (!L) return card('rc-stack', 'fig-stacked', 'Cause and effect along the engine', '', T2() ? '' : wait('The cooling march is running'));
    const lim = (T2().limits || []).find(l => l.name === 'T_wg_max' && l.max != null), P = [
      { ser: [ser(L, 'T_wg', kT, 'Hot wall', '--k1'), ser(L, 'T_wc', kT, 'Coolant-side wall', '--k3'), ser(L, 'T_b', kT, 'Coolant', '--k2', '5 3')], unit: ku('T'), dec: 0, limit: lim ? { y: kT(lim.max), label: 'Strength limit' } : null, h: 150 },
      { ser: [ser(L, 'q', v => v, 'Heat flux', '--k1')], unit: 'MW/m²', dec: 1, zero: true },
      { ser: [ser(L, 'p', kB, 'Coolant pressure', '--k2')], unit: ku('P'), dec: 0 },
      { ser: [ser(L, 'u', v => v, 'Coolant speed', '--k3')], unit: 'm/s', dec: 0, zero: true }];
    return { html: card('rc-stack', 'fig-stacked', 'Cause and effect along the engine', 'one cursor across every panel. Hover any chart', stackHosts('stk', P.length), csvBtn('stations')), draw: () => drawStack('stk', P) };
  };
  const figCharts = () => {
    const t = C.coolNone() ? null : task('fig-cooling', 'fig_cooling', {}), d = t && t.d, out = [];
    if (!d) return [{ html: card('rc-fig', 'fig-coolant-margin', 'Gas side, heat split, coolant margin and jacket flow', '', '<div class="hint">' + (C.coolNone() ? C.coolWait('') : t && t.err ? H(t.err) : 'The station columns are being worked out') + '</div>' + taskBox(t, 'Station columns')) }];
    const L = d.legs[0], x = nz(L.x_mm), nzl = d.nozzle, mk = (k, f) => ({ x, y: nz(L[k]).map(f || (v => v)) });
    const mkS = (k, n, c, f, dash) => Object.assign({ n, c, dash, w: 1.9 }, mk(k, f));
    // coolant margin
    const crit = d.coolant === 'IPA' && L.T_pc.some(v => v != null), sat = L.T_sat.some(v => v != null);
    const cm = [mkS('T_wc', 'Coolant-side wall', '--k3', kT), mkS('T_b', 'Coolant, bulk', '--k2', kT, '5 3')]; if (crit) cm.push(mkS('T_pc', 'Pseudo-critical', '--k1', kT, '2 3')); else if (sat) cm.push(mkS('T_sat', 'Saturation', '--k1', kT, '2 3'));
    const mp = [{ ser: cm, unit: ku('T'), dec: 0, h: 140 }]; if (L.chf_margin.some(v => v != null)) mp.push({ ser: [mkS('chf_margin', 'Burnout margin', '--k1')], unit: '', dec: 1, zero: true, limit: { y: 1, label: 'Burnout' } });
    out.push({ html: card('rc-margin', 'fig-coolant-margin', 'Coolant margin', (crit ? 'bulk below, wall film above the pseudo-critical temperature marks the risk. No coking limit is held.' : sat ? 'wall against saturation and the burnout margin' : 'coolant temperatures'), stackHosts('cmg', mp.length)), draw: () => drawStack('cmg', mp) });
    // budget
    const dg = L.T_aw.map((v, i) => v - L.T_wg[i]), dl = L.T_wg.map((v, i) => v - L.T_wc[i]), dc = L.T_wc.map((v, i) => v - L.T_b[i]);
    const bp = [{ ser: [{ n: 'Gas film', c: '--k1', x, y: dg }, { n: 'Liner', c: '--k3', x, y: dl }, { n: 'Coolant film', c: '--k2', x, y: dc, dash: '5 3' }], unit: ku('T'), dec: 0, zero: true, h: 140 }];
    out.push({ html: card('rc-budget', 'fig-wall-budget', 'Temperature drop, gas to coolant', 'where the drop between the driving temperature ' + fmt(kT(d.T0), 0) + ' ' + ku('T') + ' and the coolant is spent', stackHosts('bud', 1)), draw: () => drawStack('bud', bp) });
    // gas side
    const gp = [{ ser: [mkS('h_g', 'Effective gas-side coefficient', '--k1')], unit: 'W/(m² K)', dec: 0, zero: true }, { ser: [mkS('mach', 'Mach number', '--k2')], unit: '', dec: 1, zero: true }, { ser: [{ n: 'Wall pressure', c: '--k3', x: nz(nzl.x_mm), y: nz(nzl.p_wall_bar).map(kB), w: 1.9 }], unit: ku('P') + '(abs)', dec: 0 }];
    out.push({ html: card('rc-gas', 'fig-gas-side', 'Gas side along the engine', 'coefficient includes film and silica. Mach and pressure are 1-D isentropic', stackHosts('gas', gp.length)), draw: () => drawStack('gas', gp) });
    // heat split
    const hs = [{ ser: [mkS('q_total', 'Total', '--k1'), mkS('q_conv', 'Convective', '--k2', null, '5 3'), mkS('q_rad', 'Radiative', '--k3', null, '2 3')], unit: 'MW/m²', dec: 1, zero: true }, { ser: [mkS('Q_cum_kW', 'Heat absorbed so far', '--k4')], unit: 'kW', dec: 0, zero: true }];
    out.push({ html: card('rc-split', 'fig-heat-split', 'Heat flux: convective and radiative', (d.radiation ? 'radiation is on' : 'radiation is off, so the radiative curve is zero') + '. Jacket heat ' + fmt(d.Q_total_kW, 0) + ' kW', stackHosts('hsp', hs.length)), draw: () => drawStack('hsp', hs) });
    // jacket flow
    const jf = [mkS('Re', 'Reynolds number', '--k2'), mkS('Nu', 'Nusselt number', '--k1'), mkS('eta_fin', 'Fin efficiency', '--k3'), mkS('dp_cum_bar', 'Pressure lost so far', '--k4', kB)].map((s, i) => ({ ser: [s], unit: i === 3 ? ku('P') : '', dec: i === 2 ? 2 : i === 3 ? 1 : 0, zero: true, h: 112 }));
    out.push({ html: card('rc-jacket', 'fig-jacket-flow', 'Flow in the jacket', 'manifolds take ' + fmt(kB(d.dp_manifold_bar), 2) + ' ' + ku('P') + ' on top of the jacket drop', stackHosts('jkt', jf.length)), draw: () => drawStack('jkt', jf) });
    // properties
    const pr = d.props, PQ = { cp: ['Specific heat', 'J/(kg K)'], rho: ['Density', 'kg/m³'], k: ['Conductivity', 'W/(m K)'], mu: ['Viscosity', 'mPa s'] }, pq = C.resFig.pq;
    out.push({ html: card('rc-props', 'fig-coolant-props', 'Where the coolant sits on its property curve', 'at the mean jacket pressure ' + fmt(kB(pr.p_bar), 0) + ' ' + ku('P') + '(abs)', '<div id="prp"></div>', '<div class="seg" data-pq="1">' + Object.keys(PQ).map(k => '<button data-v="' + k + '" class="' + (pq === k ? 'on' : '') + '">' + PQ[k][0] + '</button>').join('') + '</div>'),
      draw: () => { const f = pq === 'mu' ? v => v * 1e3 : v => v, y = pr[pq].map(f), xT = pr.T.map(kT); const lo = Math.min(...nz(L.T_b).filter(isFinite)), hi = Math.max(...nz(L.T_b).filter(isFinite)), wlo = Math.min(...nz(L.T_wc).filter(isFinite)), whi = Math.max(...nz(L.T_wc).filter(isFinite));
        C.chart(q('#prp'), { h: 190, series: [{ n: PQ[pq][0], c: '--k3', x: xT, y, w: 2 }], xlo: xT[0], xhi: xT[xT.length - 1], unit: PQ[pq][1], xlab: 'Temperature, ' + ku('T'), dec: pq === 'k' ? 3 : pq === 'mu' ? 2 : 0, shade: { x0: kT(lo), x1: kT(hi), c: '--k2', op: 0.12 }, vline: L.T_pc.find(isFinite) ? { x: kT(L.T_pc.find(isFinite)), label: 'Pseudo-critical' } : null, tipTitle: v => fmt(v, 0) + ' ' + ku('T'), zero: pq !== 'k' && pq !== 'mu' });
        void wlo; void whi; } });
    // overlay
    const im = C.resFig.imp, IMQ = { T_wg: ['Hot wall', 'T'], T_wc: ['Coolant-side wall', 'T'], T_b: ['Coolant', 'T'], q: ['Heat flux, MW/m²', ''], p: ['Coolant pressure', 'P'] };
    /* largest and mean difference of the loaded curve from this design, in the unit of the chart. No verdict: that needs stated limits */
    const impGap = () => {
      const L = legs()[0], kk = IMQ[im.q][1], ys = L[im.q === 'q' ? 'q' : im.q === 'p' ? 'p' : im.q].map(v => kk === 'T' ? kT(v) : kk === 'P' ? kB(v) : v), d = [];
      im.x.forEach((x, i) => { const j = L.x.findIndex(v => v >= x); if (j < 0 || (j === 0 && x < L.x[0])) return; const t = j ? (x - L.x[j - 1]) / (L.x[j] - L.x[j - 1] || 1) : 1; d.push([im.y[i] - (j ? ys[j - 1] + t * (ys[j] - ys[j - 1]) : ys[0]), x]); });
      if (!d.length) return '<div class="hint">No point of the file lies on the wall of this design, so there is no difference. x is in mm from the throat.</div>';
      const big = d.reduce((a, b) => (Math.abs(b[0]) > Math.abs(a[0]) ? b : a)), u = kk === 'T' ? ku('T') : kk === 'P' ? ku('P') : 'MW/m²', f = v => (v > 0 ? '+' : '') + +v.toPrecision(3) + ' ' + u;
      return '<div class="hint">File less this design at ' + d.length + ' of ' + im.x.length + ' points: largest difference ' + f(big[0]) + ' at x ' + C.mmT(big[1], 1) + ', mean ' + f(d.reduce((s, v) => s + v[0], 0) / d.length) + '.</div>';
    };
    if (legs().length) out.push({ html: card('rc-imp', 'fig-import-overlay', 'Compare with a curve from another tool', im.x ? H(im.name) + ', ' + im.x.length + ' points' : 'a CSV with x in mm and one value column', '<div id="imp"></div>' + (im.x ? impGap() : '<div class="hint">No file loaded. Two columns: x in mm and the value in the unit shown above the chart (a header row is allowed).</div>') + '<div class="act"><button class="bt sm" data-open-emb="r:outside">Outside results: judge against limits</button></div>', '<div class="seg" data-imq="1">' + Object.keys(IMQ).map(k => '<button data-v="' + k + '" class="' + (im.q === k ? 'on' : '') + '">' + IMQ[k][0] + '</button>').join('') + '</div><label class="bt sm" for="impFile">Load CSV</label><input type="file" id="impFile" accept=".csv,.txt" hidden>' + (im.x ? '<button class="bt sm" id="impClr">Clear</button>' : '')),
      draw: () => { const Lg = legs()[0], kk = IMQ[im.q][1], f = v => kk === 'T' ? kT(v) : kk === 'P' ? kB(v) : v, s = [{ n: 'This design', c: '--k1', x: Lg.x, y: Lg[im.q === 'q' ? 'q' : im.q === 'p' ? 'p' : im.q].map(f), w: 2 }]; if (im.x) s.push({ n: im.name, c: '--k2', x: im.x, y: im.y, dash: '5 3', w: 2 }); const [xlo, xhi] = xr(); C.chart(q('#imp'), { h: 190, series: s, xlo, xhi, sync: true, xlab: 'x, mm', unit: kk === 'T' ? ku('T') : kk === 'P' ? ku('P') + '(abs)' : 'MW/m²', dec: 0, right: 128, tipTitle: x => 'x ' + C.mmT(x, 1) }); } });
    return out;
  };
  C.resFig = { pq: 'cp', imp: { name: '', x: null, y: null, q: 'T_wg' } };

  const pgCharts = () => {
    if (!cool()) return { html: needCool() }; if (!T1()) return { html: wait('Waiting for the first calculation') };
    const s = cardStacked(), f = figCharts(), parts = [s].concat(f);
    return { html: '<div class="lcol">' + parts.map(p => p.html).join('') + '</div>', draw: () => parts.forEach(p => p.draw && p.draw()) };
  };

  /* ================================================================== heatmaps ================================================================== */
  const hexRGB = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const lutAt = f => { const cols = (A.cmap === 'rainbow' ? C.RAINBOW : C.PERCEPT).map(hexRGB), t = Math.max(0, Math.min(1, f)) * (cols.length - 1), i = Math.min(cols.length - 2, Math.floor(t)), u = t - i; return cols[i].map((v, k) => Math.round(v + (cols[i + 1][k] - v) * u)); };
  const HM = { view: 'engine', exag: 1, gas: true, q: 'mach', wallq: 'T', plume: false, quality: 'fast' };
  const FQ = { mach: ['Mach number', ''], T: ['Static gas temperature', 'K'], p: ['Static gas pressure', 'bar(abs)'], rho: ['Gas density', 'kg/m³'], speed: ['Gas speed', 'm/s'] };
  /* d: { x0, x1, y0, y1, nx, ny, z[j][i] (j grows with y), lo, hi, contour:{x,r}, sym, probe(x,y) } */
  const heat = (host, d, o) => {
    const W = host.clientWidth; if (W < 100) return; const Hh = o.h || 330, dpr = window.devicePixelRatio || 1; host.innerHTML = '<canvas></canvas><div class="hprobe" hidden></div>';
    const cvs = host.firstElementChild; cvs.width = Math.round(W * dpr); cvs.height = Math.round(Hh * dpr); cvs.style.width = W + 'px'; cvs.style.height = Hh + 'px'; const g = cvs.getContext('2d'); g.scale(dpr, dpr);
    const pad = 22, s = Math.min((W - 2 * pad) / (d.x1 - d.x0), (Hh - 2 * pad - 14) / (d.y1 - d.y0)), cx = (d.x0 + d.x1) / 2, cy = (d.y0 + d.y1) / 2, X = x => W / 2 + (x - cx) * s, Y = y => (Hh - 14) / 2 - (y - cy) * s, xi = px => (px - W / 2) / s + cx, yi = py => ((Hh - 14) / 2 - py) / s + cy;
    g.fillStyle = '#fff'; g.fillRect(0, 0, W, Hh); const img = g.createImageData(Math.round(W * dpr), Math.round(Hh * dpr)), IW = img.width, a = img.data, dx = (d.x1 - d.x0) / (d.nx - 1), dy = (d.y1 - d.y0) / (d.ny - 1), lut = Array.from({ length: 256 }, (_, i) => lutAt(i / 255));
    for (let py = 0; py < img.height; py++) { const j = Math.round((yi(py / dpr) - d.y0) / dy); if (j < 0 || j >= d.ny) continue; for (let px = 0; px < IW; px++) { const i = Math.round((xi(px / dpr) - d.x0) / dx); if (i < 0 || i >= d.nx) continue; const z = d.z[j][i], k = (py * IW + px) * 4; let c; if (z != null && isFinite(z)) c = lut[Math.max(0, Math.min(255, Math.round((z - d.lo) / ((d.hi - d.lo) || 1) * 255)))]; else if (d.grey && d.grey[j][i]) c = d.grey[j][i] === 1 ? [140, 149, 159] : [201, 209, 217]; else continue; a[k] = c[0]; a[k + 1] = c[1]; a[k + 2] = c[2]; a[k + 3] = 255; } }
    g.setTransform(1, 0, 0, 1, 0, 0); g.putImageData(img, 0, 0); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (d.contour) { g.strokeStyle = '#111'; g.lineWidth = 1.3; (d.sym === false ? [1] : [1, -1]).forEach(sg => { g.beginPath(); d.contour.x.forEach((x, i) => { const px = X(x), py = Y(sg * d.contour.r[i]); i ? g.lineTo(px, py) : g.moveTo(px, py); }); g.stroke(); }); }
    if (d.lines) { const path = (l, sg) => { g.beginPath(); l.x.forEach((x, i) => { const px = X(x), py = Y(sg * l.r[i]); i ? g.lineTo(px, py) : g.moveTo(px, py); }); g.stroke(); }, both = (ls, w, c) => { g.lineWidth = w; g.strokeStyle = c; ls.forEach(l => { path(l, 1); path(l, -1); }); };
      both(d.lines.streamlines, 2.2, 'rgba(255,255,255,.6)'); both(d.lines.streamlines, 1, '#1f2328'); if (d.lines.sonic) { both([d.lines.sonic], 5, '#fff'); both([d.lines.sonic], 2.6, '#1f2328'); } g.lineWidth = 1; }
    g.strokeStyle = '#555'; g.setLineDash([10, 3, 2, 3]); g.beginPath(); g.moveTo(0, Math.round(Y(0)) + .5); g.lineTo(W, Math.round(Y(0)) + .5); g.stroke(); g.setLineDash([]);
    const stn = () => { if (!o.station || A.cursor == null) return; g.strokeStyle = '#d62d2d'; g.lineWidth = 1.5; g.setLineDash([4, 3]); g.beginPath(); g.moveTo(Math.round(X(A.cursor)) + .5, 0); g.lineTo(Math.round(X(A.cursor)) + .5, Hh - 14); g.stroke(); g.setLineDash([]); }; stn();
    g.fillStyle = '#444'; g.font = '11px sans-serif'; g.textBaseline = 'middle'; const step = [1, 2, 5, 10, 20, 25, 50, 100].find(v => v * s >= 55) || 100; g.strokeStyle = '#888'; g.lineWidth = 1; g.fillStyle = '#fff'; g.fillRect(0, Hh - 14, W, 14); g.fillStyle = '#444';
    for (let x = Math.ceil(xi(0) / step) * step; X(x) < W - 70; x += step) { const px = Math.round(X(x)) + .5; g.beginPath(); g.moveTo(px, Hh - 14); g.lineTo(px, Hh - 10); g.stroke(); g.fillText(fmt(x, 0), px + 3, Hh - 6); } g.textAlign = 'right'; g.fillText(o.xlab || 'x, mm', W - 4, Hh - 6);
    const pr = host.lastElementChild; cvs.onmousemove = e => { const r = cvs.getBoundingClientRect(), x = xi(e.clientX - r.left), y = yi(e.clientY - r.top), t = d.probe && d.probe(x, y); if (t) { pr.hidden = false; pr.textContent = t; pr.style.left = Math.min(W - 200, e.clientX - r.left + 12) + 'px'; pr.style.top = (e.clientY - r.top + 12) + 'px'; } else pr.hidden = true; if (x >= d.x0 && x <= d.x1 && o.station) C.setCursor(x, 'hm'); };
    cvs.onmouseleave = () => { pr.hidden = true; }; cvs.onclick = e => { const r = cvs.getBoundingClientRect(), x = xi(e.clientX - r.left); if (o.station) C.setCursor(Math.max(d.x0, Math.min(d.x1, x)), 'hm'); };
    return { redrawStation: () => { /* the cursor line is repainted on the next draw */ } };
  };
  const legendBar = (lo, hi, f, title) => '<div class="lgd"><span class="lt">' + H(title) + '</span><span>' + f(lo) + '</span><i style="background:linear-gradient(90deg,' + (A.cmap === 'rainbow' ? C.RAINBOW : C.PERCEPT).join(',') + ')"></i><span>' + f(hi) + '</span></div>';
  const wallGrid = (s, vals) => {
    const m = s.mesh, pitch = s.pitch_mm, nx = 360, Hh = s.liner_mm + s.height_mm + s.closeout_mm, W = 3 * pitch, ny = Math.round(nx * Hh / W) + 1, grid = Array.from({ length: ny }, () => new Array(nx).fill(null)), xs = m.x_mm, ys = m.depth_mm, sx = nx / W, sy = ny / Hh, half = pitch / 2;
    for (const t of m.triangles) for (let rep = 0; rep < 6; rep++) { const mir = rep % 2, off = Math.floor(rep / 2) * pitch, Pt = t.map(i => [(mir ? -xs[i] : xs[i]) + half + off, ys[i], vals[i]]); const x0 = Math.floor(Math.min(...Pt.map(p => p[0])) * sx), x1 = Math.ceil(Math.max(...Pt.map(p => p[0])) * sx), y0 = Math.floor(Math.min(...Pt.map(p => p[1])) * sy), y1 = Math.ceil(Math.max(...Pt.map(p => p[1])) * sy), den = (Pt[1][1] - Pt[2][1]) * (Pt[0][0] - Pt[2][0]) + (Pt[2][0] - Pt[1][0]) * (Pt[0][1] - Pt[2][1]); if (Math.abs(den) < 1e-18) continue;
      for (let j = Math.max(0, y0); j <= Math.min(ny - 1, y1); j++) for (let i = Math.max(0, x0); i <= Math.min(nx - 1, x1); i++) { const px = (i + .5) / sx, py = (j + .5) / sy, l1 = ((Pt[1][1] - Pt[2][1]) * (px - Pt[2][0]) + (Pt[2][0] - Pt[1][0]) * (py - Pt[2][1])) / den, l2 = ((Pt[2][1] - Pt[0][1]) * (px - Pt[2][0]) + (Pt[0][0] - Pt[2][0]) * (py - Pt[2][1])) / den, l3 = 1 - l1 - l2; if (l1 >= -1e-6 && l2 >= -1e-6 && l3 >= -1e-6) grid[j][i] = l1 * Pt[0][2] + l2 * Pt[1][2] + l3 * Pt[2][2]; } }
    return { grid: grid.slice().reverse(), nx, ny, W, Hh };
  };
  const pgHeat = () => {
    const seg = '<div class="seg" data-hv="1">' + [['engine', 'Whole engine'], ['wall', 'Wall section'], ['flow', 'Gas flow']].map(v => '<button data-v="' + v[0] + '" class="' + (HM.view === v[0] ? 'on' : '') + '">' + v[1] + '</button>').join('') + '</div>';
    let tools = '', body = '', draw = null, info = '';
    if (HM.view !== 'flow' && !cool()) return { html: '<div class="xyt"><div class="cbd">' + seg + '</div></div>' + needCool() };
    if (HM.view === 'engine') {
      tools = '<label>Layer thickness <select data-hx="1">' + [1, 3, 5, 10].map(x => '<option value="' + x + '"' + (x === HM.exag ? ' selected' : '') + '>' + (x === 1 ? 'True scale' : x + ' times') + '</option>').join('') + '</select></label><label><input type="checkbox" data-hgas="1"' + (HM.gas ? ' checked' : '') + '> Gas core</label>';
      const t = task('hm-engine', 'engine_section', { exaggerate: HM.exag, show_gas: HM.gas, nx: 520, ny: 360 }), d = t && t.d || (t && t.prev), tg = T1().geometry;
      body = d ? '<div id="hmv"></div>' + legendBar(d.zmin, d.zmax, v => fmt(kT(v), 0), 'Temperature, ' + ku('T')) + '<div class="hint">Closeout and uncooled wall are grey. ' + (d.exaggerate === 1 ? 'True scale.' : 'Wall layers drawn ' + d.exaggerate + ' times thicker.') + ' Click sets the station.</div>' : '<div class="empty">' + (t && t.err ? H(t.err) : 'Calculating') + '</div>';
      if (d) draw = () => { const nx = d.x.length, ny = d.y.length; heat(q('#hmv'), { x0: d.x[0], x1: d.x[nx - 1], y0: d.y[0], y1: d.y[ny - 1], nx, ny, z: d.z, grey: d.grey, lo: d.zmin, hi: d.zmax, contour: { x: tg.contour_x_mm, r: tg.contour_r_mm }, probe: (x, y) => { const i = Math.round((x - d.x[0]) / ((d.x[nx - 1] - d.x[0]) / (nx - 1))), j = Math.round((y - d.y[0]) / ((d.y[ny - 1] - d.y[0]) / (ny - 1))); if (i < 0 || j < 0 || i >= nx || j >= ny) return null; const z = d.z[j][i]; return z == null ? (d.grey[j][i] === 1 ? 'Channel closeout' : d.grey[j][i] === 2 ? 'Uncooled wall' : null) : fmt(kT(z), 0) + ' ' + ku('T') + ' at x ' + C.mmT(x, 1); } }, { station: true, h: 340 }); };
      body = taskBox(t) + body;
    } else if (HM.view === 'wall') {
      tools = '<div class="seg" data-hwq="1">' + [['T', 'Temperature'], ['vm', 'Von Mises stress']].map(v => '<button data-v="' + v[0] + '" class="' + (HM.wallq === v[0] ? 'on' : '') + '">' + v[1] + '</button>').join('') + '</div><button class="bt def sm" id="hm-wall">Solve at the station x = ' + C.mmT(A.cursor == null ? T2().summary.T_wg_max_x_mm : A.cursor, 1) + '</button>';
      const t = task('hm-wall', 'wall2d', { x_mm: [Math.round((A.cursor == null ? T2().summary.T_wg_max_x_mm : A.cursor) * 100) / 100] }, false), d = t && t.d;
      if (d) { const s = d.stations[0], vals = HM.wallq === 'vm' && s.mesh.vm_MPa ? s.mesh.vm_MPa : s.mesh.T, lo = Math.min(...vals), hi = Math.max(...vals), WG = wallGrid(s, vals); body = '<div id="hmv"></div>' + legendBar(lo, hi, v => HM.wallq === 'vm' ? fmt(v, 0) : fmt(kT(v), 0), HM.wallq === 'vm' ? 'Von Mises, MPa' : 'Temperature, ' + ku('T')) + '<div class="hint">Hot gas on the top face, three channels, rib between. Ring section drawn unrolled, rectangular channel.' + (d.stress_note ? ' Temperatures only: the 2-D stress uses IN718 tables.' : '') + '</div>';
        draw = () => heat(q('#hmv'), { x0: 0, x1: WG.W, y0: -WG.Hh, y1: 0, nx: WG.nx, ny: WG.ny, z: WG.grid, lo, hi, sym: false, probe: (x, y) => { const i = Math.round(x / (WG.W / (WG.nx - 1))), j = Math.round(-y / (WG.Hh / (WG.ny - 1))); if (i < 0 || j < 0 || i >= WG.nx || j >= WG.ny) return null; const z = WG.grid[WG.ny - 1 - j][i]; return z == null ? null : HM.wallq === 'vm' ? fmt(z, 0) + ' MPa' : fmt(kT(z), 0) + ' ' + ku('T'); } }, { h: 300, xlab: 'across the cell, mm' });
        info = dt([['Station'], ['Temperature', 1], ['Stress', 1]], (s.points || []).map(p => ({ cells: [H(p.point), fmt(kT(p.T), 0) + ' ' + ku('T'), p.vm != null ? fmt(p.vm, 0) + ' MPa' : '-'] }))); }
      else body = '<div class="empty">' + (t && t.busy ? 'Solving' : 'Press Solve for the 2-D temperature and stress in the wall at the station.') + '</div>';
      body = taskBox(t, 'Solving the wall cell') + body;
    } else {
      tools = '<div class="seg" data-hfq="1">' + Object.keys(FQ).map(k => '<button data-v="' + k + '" class="' + (HM.q === k ? 'on' : '') + '">' + FQ[k][0] + '</button>').join('') + '</div><label><input type="checkbox" data-hplume="1"' + (HM.plume ? ' checked' : '') + '> Plume</label><label><input type="checkbox" data-hlines="1"' + (HM.lines === false ? '' : ' checked') + '> Streamlines and sonic line</label><div class="seg" data-hqual="1">' + [['fast', 'Fast'], ['fine', 'Fine']].map(v => '<button data-v="' + v[0] + '" class="' + (HM.quality === v[0] ? 'on' : '') + '">' + v[1] + '</button>').join('') + '</div><button class="bt def sm" id="hm-flow">Run gas flow</button>';
      const t = task('hm-flow', 'flow', { plume: HM.plume, quality: HM.quality }, false), d = t && t.d || (t && t.prev), tg = T1() && T1().geometry;
      if (d) { const gq = d.grids[HM.q], nx = d.x.length, ny = d.r.length; let lo = 1e99, hi = -1e99; for (const row of gq.z) for (const v of row) if (v != null && isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } const s = d.summary, o1 = d.one_d || {};
        const bad = (d.flags || []).find(f => /^plume.shocks.failed/i.test(f));                   // stays in sight above the picture
        body = (bad ? '<div class="banner bad">' + GL.fail + '<span><b>Shock positions failed their check: they are not good to 10 %.</b> ' + H(bad.slice(bad.indexOf('Of 45'))) + '. ' + C.wk('plume-cfd', 'Details') + '</span></div>' : '') + '<div id="hmv"></div>' + legendBar(lo, hi, v => fmt(v, hi > 100 ? 0 : 2), FQ[HM.q][0] + (gq.unit ? ', ' + gq.unit : '')) + '<div class="hint">The 2-D axisymmetric solve is kept while you switch quantity. Click sets the station.' + (HM.lines !== false && d.lines ? ' ' + C.wk('flow-lines', 'Thick line: Mach 1. Thin lines: 10 to 95 % of the mass flow inside.') : '') + '</div>';
        draw = () => heat(q('#hmv'), { x0: d.x[0], x1: d.x[nx - 1], y0: d.r[0], y1: d.r[ny - 1], nx, ny, z: gq.z, lo, hi, lines: HM.lines === false ? null : d.lines, contour: tg ? { x: tg.contour_x_mm, r: tg.contour_r_mm } : null, probe: (x, y) => { const i = Math.round((x - d.x[0]) / ((d.x[nx - 1] - d.x[0]) / (nx - 1))), j = Math.round((y - d.r[0]) / ((d.r[ny - 1] - d.r[0]) / (ny - 1))); if (i < 0 || j < 0 || i >= nx || j >= ny) return null; const z = gq.z[j][i]; return z == null ? null : fmt(z, hi > 100 ? 0 : 3) + ' ' + gq.unit + ' at x ' + C.mmT(x, 1); } }, { station: true, h: 320 });
        info = '<div class="two"><div>' + kv_('Thrust at sea level, 2-D', fmt(KIND.F.to(s.thrust_amb), 0), ku('F')) + (o1.thrust_amb ? kv_('1-D thrust', fmt(KIND.F.to(o1.thrust_amb), 0), ku('F')) : '') + kv_('Mass flow, 2-D', fmt(KIND.M.to(s.mdot), 4), ku('M')) + kv_('Throat discharge coefficient', fmt(s.cd, 4), '') + kv_('Vacuum Isp, 2-D', fmt(s.isp_vac, 1), 's') + (d.lines && d.lines.sonic ? kv_('Sonic line from the throat plane, on the axis', kd('Lmm', d.lines.sonic_axis_mm / 1e3, 2), ku('Lmm')) + kv_('Sonic line from the throat plane, at the wall', kd('Lmm', d.lines.sonic_wall_mm / 1e3, 2), ku('Lmm')) : '') + kv_('Converged', s.converged ? 'yes, ' + s.iterations + ' iterations, ' + fmt(s.seconds, 1) + ' s' : 'no', '') + '</div><div>' + (d.flags || []).filter(f => f !== bad).map(f => '<div class="hint">' + H(f) + '</div>').join('') + '</div></div>'; }
      else body = '<div class="empty">' + (t && t.busy ? 'The 2-D solver takes about 10 seconds, with the plume about 45.' : 'Press Run gas flow.') + '</div>';
      body = taskBox(t, 'Solving the gas flow') + body;
    }
    return { html: '<div class="xyt"><div class="cap"><span class="wk" tabindex="0" role="link" data-wkgo="perf" style="cursor:pointer">Heatmaps</span></div><div class="cbd"><div class="htools">' + seg + tools + '</div>' + body + info + '</div></div>', draw };
  };

  /* ================================================================== 3-D wall (the shared viewport, js/view3d.js) ================================================================== */
  const W3 = { q: 'T_wg' };
  const SQ = { T_wg: 'Hot-wall temperature', T_wc: 'Coolant-side wall temperature', T_b: 'Coolant temperature', q: 'Heat flux', p: 'Coolant pressure' };
  const pgWall3d = () => {
    if (!cool()) return { html: needCool() };
    const g = T1() && T1().geometry, tools = '<div class="seg" data-w3q="1">' + Object.keys(SQ).map(k => '<button data-v="' + k + '" class="' + (W3.q === k ? 'on' : '') + '">' + SQ[k] + '</button>').join('') + '</div>';
    return { html: '<div class="xyt">' + cap('fig-anim-section', '3-D wall', 'drag to orbit, Shift and drag to pan, click, then wheel to zoom, click to set the station') + '<div class="cbd"><div class="htools">' + tools + '</div><div class="v3big" id="glBox"></div><div class="hint">' + (g && g.contour_x_mm ? 'True proportions: ' + C.mmT(g.contour_x_mm[g.contour_x_mm.length - 1] - g.contour_x_mm[0], 0) + ' long, ' + C.mmT(2 * g.contour_r_mm[0], 1) + ' chamber, ' + C.mmT(2 * g.contour_r_mm[g.contour_r_mm.length - 1], 1) + ' exit (gas side). ' : '') + 'Channels follow the helix angle along x. Options holds the cuts, parts, opacity, coolant flow, PNG and WebM export.</div></div></div>',
      draw: () => { const host = q('#glBox'); if (host && C.view3d) C.view3d.results(host, W3.q, id => { if (SQ[id]) { W3.q = id; qa('[data-w3q] button', host.parentNode).forEach(b => b.classList.toggle('on', b.dataset.v === id)); } }); } };
  };

  /* ================================================================== CFD gallery ================================================================== */
  const GAL = { data: null, err: null, busy: false };
  const pgCfd = () => {
    if (!GAL.data && !GAL.err && !GAL.busy) { GAL.busy = true; api('GET', '/api/gallery').then(d => { GAL.data = d; GAL.busy = false; render(); }, e => { GAL.err = e.message; GAL.busy = false; render(); }); }
    if (GAL.err) return { html: '<div class="banner bad">' + GL.fail + '<span>' + H(GAL.err) + '</span></div>' }; if (!GAL.data) return { html: wait('Loading the gallery') };
    const card = (g, gi) => '<div class="xyt">' + cap('cfd-gas', H(g.title) + (g.withdrawn ? ' <em class="wd">' + H(GAL.data.tag) + '</em>' : ''), H(g.doc)) + '<div class="cbd">' + (g.withdrawn ? '<div class="banner">' + GL.warn + '<span><b>Withdrawn.</b> ' + H(g.withdrawn) + '</span></div>' : '') + '<div class="gal">' + g.images.map((im, ii) => '<figure><button data-gal="' + gi + ':' + ii + '" aria-label="' + H(im.caption || g.title) + '"><img loading="lazy" src="' + H(im.url) + '" alt="' + H(im.caption) + '"></button><figcaption>' + H(C.unitText(im.caption)) + '</figcaption></figure>').join('') + '</div></div></div>';
    const of = old => GAL.data.groups.map((g, gi) => (!!g.withdrawn === old ? card(g, gi) : '')).join(''), gone = of(true);
    return { html: '<div class="hint">CFD runs, separate from the design on screen.</div>' + of(false) + (gone ? '<details class="notes"><summary>Withdrawn runs, not for numbers</summary>' + gone + '</details>' : '') };
  };

  /* ================================================================== compare designs ================================================================== */
  const CMP = { sel: new Set(['current']), res: {}, busy: false, q: 'T_wg', list: null };
  const cmpLabel = k => k === 'current' ? 'This design (open)' : k.startsWith('version:') ? 'Version V' + k.slice(8) : (k.startsWith('preset:') && C.PRESET_LABEL[k.slice(7)]) || k.replace(/^(design|preset):/, '');      /* the name as it is saved: two designs can differ by a space and an underscore only */
  const cmpBody = async k => { if (k === 'current') return { config: engine.noFault(engine.cfg), states: clone(engine.states) }; if (k.startsWith('version:')) return { config: engine.noFault((A.versions[+k.slice(8)] || {}).cfg) }; const [kind, n] = k.split(/:(.*)/s); return { config: engine.noFault((await api('GET', '/api/' + (kind === 'preset' ? 'presets' : 'designs') + '/' + encodeURIComponent(n))).config) }; };
  const cmpRun = async () => {
    CMP.busy = true; render(); const G0 = 9.80665;
    for (const k of CMP.sel) { if (k !== 'current' && CMP.res[k]) continue; delete CMP.res[k];
      try { const b = await cmpBody(k), t1 = await api('POST', '/api/tier1', b); let t2 = null; if (t1.circuits.length) t2 = await api('POST', '/api/tier2', Object.assign({}, b, { options: { hand_checks: false } })); CMP.res[k] = { t1, t2, cfg: b.config }; } catch (e) { CMP.res[k] = { err: e.message }; } render(); }
    CMP.diff = null; const okk = [...CMP.sel].filter(k => CMP.res[k] && !CMP.res[k].err);
    if (okk.length > 1) { try { CMP.diff = { a: okk[0], sets: await Promise.all(okk.slice(1).map(async k => Object.assign({ b: k }, await api('POST', '/api/design-diff', { a: CMP.res[okk[0]].cfg, b: CMP.res[k].cfg })))) }; } catch (e) { CMP.diff = { err: e.message }; } }
    CMP.busy = false; void G0; render();
  };
  /* [state, check] of the limits of one design that are broken or not checked: r is { t1, t2 } of the server */
  const cmpOpen = r => {
    const s = (r.t2 || {}).summary || {}, L = [...new Map(((r.t1 || {}).limits || []).concat((r.t2 || {}).limits || []).map(l => [l.name, C.shownLimit(l)])).values()], out = L.filter(l => !l.ok).map(l => (l.ok === false ? ['Failed', l.label] : ['Not checked', l.not_checked ? l.label + ': ' + l.not_checked.replace(/^NOT CHECKED: /, '') : l.label]));
    if (r.t2 && !L.some(l => l.name === 'T_wg_max')) out.push(['Not checked', 'Peak hot-wall temperature: no strength limit is held for this liner']);
    if (!r.t2) out.push(['Not checked', 'Hot wall and coolant: there is no cooling result']);
    L.filter(l => l.ok && l.close).forEach(l => out.push(['Not checked', l.label + ': close to the limit, and the one-dimensional value can read low']));
    if (s.coolant_not_checked_stations > 0) out.push(['Not checked', 'Coolant side at ' + s.coolant_not_checked_stations + ' stations: outside the range of the correlation']);
    return out.concat([['Not checked', 'Start-up, shutdown and wall strength are not part of this comparison']]);
  };
  const openHTML = ks => '<div class="xyt">' + cap('design-diff', 'Checks that failed or are open', 'limits of each design') + '<div class="cbd" style="overflow-x:auto">' + dt([['Design'], ['State'], ['Check']], ks.flatMap(k => cmpOpen(CMP.res[k]).map(o => ({ cls: o[0] === 'Failed' ? 'bad' : 'warnrow', cells: [H(cmpLabel(k)), o[0], H(C.unitText(o[1]))] })))) + '</div></div>';
  /* the inputs that differ from the first design, each marked */
  const diffHTML = () => {
    const D = CMP.diff; if (!D) return ''; if (D.err) return '<div class="banner bad">' + GL.fail + '<span>' + H(D.err) + '</span></div>';
    const v = x => H(typeof x === 'number' ? String(+x.toPrecision(7)) : String(x));
    return D.sets.map(s => '<div class="xyt">' + cap('design-diff', 'Changed inputs: ' + H(cmpLabel(D.a)) + ' and ' + H(cmpLabel(s.b)), s.rows.length + ' of ' + s.n + ' inputs differ') + '<div class="cbd scrolly" style="overflow-x:auto">' + (s.rows.length ? dt([['Input'], [H(cmpLabel(D.a)), 1], [H(cmpLabel(s.b)), 1]], s.rows.map(r => ({ cls: 'chg', cells: [H(r.path), v(r.a), v(r.b)] }))) : '<div class="hint">Every input is the same.</div>') + '</div></div>').join('');
  };
  const lowDrop = k => ((CMP.res[k].t2 || {}).flags || []).find(f => /^jacket pressure drop/i.test(f));
  const pgCompare = () => {
    if (!CMP.list) { CMP.list = { designs: [], presets: [] }; Promise.all([api('GET', '/api/designs'), api('GET', '/api/presets')]).then(([d, p]) => { CMP.list = { designs: d.designs, presets: p.presets }; render(); }).catch(() => { }); }
    const items = ['current'].concat(A.versions.slice(1).map(v => 'version:' + v.n), CMP.list.designs.map(d => 'design:' + d.name), CMP.list.presets.map(d => 'preset:' + d.name));
    const pick = '<div class="cmppick">' + items.map(k => '<label><input type="checkbox" data-cmpk="' + H(k) + '"' + (CMP.sel.has(k) ? ' checked' : '') + '>' + H(cmpLabel(k)) + '</label>').join('') + '</div><div class="act"><button class="bt def" id="cmp-go">Compare</button><span class="hint">Tick two or more. Kept versions of this design come from Studies, Use this design.</span></div>';
    const keys = [...CMP.sel].filter(k => CMP.res[k]), ok = keys.filter(k => !CMP.res[k].err); let out = '', draw = null;
    if (keys.length) {
      const g = (k, f) => { try { return f(CMP.res[k]); } catch (e) { return null; } }, rows = [['Thrust the throat is sized for', k => g(k, r => r.t1.perf.thrust), 'F', 0], ['Chamber pressure', k => g(k, r => r.t1.perf.pc), 'P', 1], ['O/F', k => g(k, r => r.t1.perf.of), '', 2], ['Area ratio', k => g(k, r => r.t1.perf.eps), '', 2], ['Throat diameter', k => g(k, r => r.t1.geometry.d_t), 'Lmm', 2], ['Sea-level Isp, s', k => g(k, r => r.t1.perf.isp_sl_div || r.t1.perf.isp_sl), '', 1], ['Total flow', k => g(k, r => r.t1.perf.mdot), 'M', 4], ['Channels', k => g(k, r => r.cfg.cooling && r.cfg.cooling[0].n_channels), '', 0], ['Liner', k => g(k, r => r.cfg.liner), 'S', 0],
        ['Peak hot wall, as held to the limit', k => g(k, r => C.wallT(r.t2)), 'T', 0], ['Hot-wall margin to the limit', k => g(k, r => { const l = r.t2.limits.find(x => x.name === 'T_wg_max'); return l ? l.max - l.value : null; }), 'dT', 0], ['Peak coolant-side wall', k => g(k, r => r.t2.summary.T_wc_max), 'T', 0], ['Peak heat flux, MW/m²', k => g(k, r => r.t2.summary.q_max / 1e6), '', 2], ['Heat into the coolant, kW', k => g(k, r => r.t2.summary.Q_jacket / 1e3), '', 1], ['Coolant outlet', k => g(k, r => r.t2.summary.coolant_T_out), 'T', 0], ['Jacket pressure drop', k => g(k, r => r.t2.summary.jacket_dp), 'P', 2], ['Spare fuel pressure', k => g(k, r => r.t2.summary.fuel_p_margin), 'P', 2, k => g(k, r => { const s = r.t2.summary, b = (r.t2.feed_budget || {}).fuel; return s.fuel_p_margin >= 0 && s.fuel_p_not_included ? '<div class="hint" title="' + H(C.supplyLeft(b)) + '">not checked</div>' : ''; }) || '']];
      const fv = (v, k_, dp) => v == null ? '-' : k_ === 'S' ? H(String(v).replace(/_/g, ' ')) : k_ ? fmt(KIND[k_].to(v), dp) + ' <span class="u">' + ku(k_) + '</span>' : fmt(v, dp);
      const diff = ok.length === 2 ? (r => { const a = r[1](ok[0]), b = r[1](ok[1]); return a == null || b == null || r[2] === 'S' ? '-' : sgn(r[2] && r[2] !== 'dT' ? KIND[r[2]].to(b) - KIND[r[2]].to(a) : b - a, r[3]); }) : null;
      out = '<div class="xyt">' + cap('report', 'Side by side', ok.length === 2 ? 'the last column is the second design minus the first' : '') + '<div class="cbd" style="overflow-x:auto">' + dt([['Quantity']].concat(keys.map(k => [H(cmpLabel(k)) + (CMP.res[k].err ? ' ' + GL.fail : ''), 1])).concat(diff ? [['Difference', 1]] : []), rows.map(r => ({ cells: [r[0]].concat(keys.map(k => CMP.res[k].err ? '-' : fv(r[1](k), r[2], r[3]) + (r[4] ? r[4](k) : ''))).concat(diff ? [diff(r)] : []) }))) + (l => l.length ? '<div class="banner stl">' + GL.warn + '<span>' + H(lowDrop(l[0]).split('. Circuit ')[0]) + '. This holds for ' + H(l.map(cmpLabel).join(', ')) + '.</span></div>' : '')(keys.filter(lowDrop)) + keys.filter(k => CMP.res[k].err).map(k => '<div class="banner bad">' + GL.fail + '<span>' + H(cmpLabel(k)) + ': ' + H(CMP.res[k].err) + '</span></div>').join('') + '</div></div>'
        + (ok.length ? openHTML(ok) : '') + diffHTML()
        + '<div class="xyt">' + cap('fig-stacked', 'Along the engine', 'overlay of the designs', '<div class="seg" data-cq="1">' + [['T_wg', 'Hot wall'], ['T_wc', 'Coolant-side wall'], ['T_b', 'Coolant'], ['q_MW_m2', 'Heat flux'], ['p_bar', 'Pressure']].map(v => '<button data-v="' + v[0] + '" class="' + (CMP.q === v[0] ? 'on' : '') + '">' + v[1] + '</button>').join('') + '</div>') + '<div class="cbd"><div id="cmpch"></div></div></div>';
      draw = () => { const ks = keys.filter(k => CMP.res[k].t2), qn = CMP.q, cvv = v => qn.startsWith('T_') ? kT(v) : qn === 'p_bar' ? kB(v) : v, S = ks.map((k, i) => { const leg = CMP.res[k].t2.circuits[0].legs[0], ix = leg.x_mm.map((_, j) => j).sort((a, b) => leg.x_mm[a] - leg.x_mm[b]); return { n: cmpLabel(k), c: KC[i % 6], x: ix.map(j => leg.x_mm[j]), y: ix.map(j => cvv(leg[qn][j])), dash: i >= 6 ? '5 3' : null, w: 2 }; }); if (!S.length) return; C.chart(q('#cmpch'), { h: 230, series: S, unit: qn.startsWith('T_') ? ku('T') : qn === 'p_bar' ? ku('P') + '(abs)' : 'MW/m²', xlab: 'x, mm', right: 150, dec: 0, tipTitle: x => 'x ' + C.mmT(x, 1) }); };
    } else if (CMP.busy) out = wait('Solving');
    return { html: '<div class="xyt">' + cap('report', 'Compare designs', 'the open design, kept versions, saved designs and presets') + '<div class="cbd">' + pick + '</div></div>' + out, draw };
  };

  /* ================================================================== datasheet and report ================================================================== */
  const DS = { rpt: null, busy: false, err: null };
  const pgDatasheet = () => {
    if (!T1()) return { html: wait('Waiting for the first calculation') };
    const t = task('datasheet', 'datasheet', {}, false), d = t && t.d;
    const head = '<div class="act"><button class="bt def" id="ds-run">Build the datasheet</button>' + (d && d.files && d.files.pdf ? '<a class="bt" href="/files/runs/' + H(d.files.pdf) + '" download>Datasheet PDF</a><a class="bt" href="/files/runs/' + H(d.files.html) + '" target="_blank" rel="noopener">Datasheet HTML</a>' : '') + '<button class="bt" id="ds-rpt">Report PDF</button>' + (DS.rpt ? '<a class="bt" href="/files/runs/' + H(DS.rpt) + '" download>Download report PDF</a>' : '') + '</div>' + (DS.busy ? C.progBox('report', 'Building the report PDF') : '') + (DS.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(DS.err) + '</span></div>' : '') + taskBox(t, 'Building the datasheet');
    const said = d && CAE_FIX.oldSheet(t), old = said ? '<div class="banner bad" id="ds-old">' + GL.warn + '<span>' + H(said) + '</span></div>' : '';
    let body = ''; if (d) { let last = null, rows = []; const sc = { failed: 'bad', open: 'unval', passed: 'valid', input: 'input', 'cross-checked': 'cross', validated: 'valid', UNVALIDATED: 'unval' }; for (const r of d.rows) { if (r.group !== last) { last = r.group; rows.push({ cls: 'grp', cells: ['<b>' + H(r.group) + '</b>', '', '', '', '', '', ''] }); } rows.push({ cells: [H(r.quantity), '<b>' + H(r.value) + '</b>', '<span class="dst ' + (sc[r.status] || '') + '">' + H(r.engine) + '</span>', H(r.rank).replace(' ', '&nbsp;'), H(r.limit), r.check === 'n/a' ? '' : /OUTSIDE|FAILED:/.test(r.check) ? '<b class="dsout">' + H(r.check) + '</b>' : H(r.check), '<span class="hint">' + H(r.source) + '</span>'] }); }
      body = '<div class="xyt"><div class="cbd scrolly">' + dt([['Quantity'], ['Value', 1], ['This engine'], ['Evidence for the model (1 to 5)'], ['Limit'], ['Check'], ['Source']], rows) + '<div class="hint">' + H(d.legend || '') + '</div></div></div><div class="figrow">' + ['contour', 'section', 'wall'].map(k => '<div class="xyt"><div class="cbd dsfig">' + (d.figures[k] || '') + '</div></div>').join('') + '</div>'; }
    return { html: '<div class="xyt">' + cap('datasheet', 'Datasheet', 'one page: status on this engine, evidence for the model, limit, check and source of each row') + '<div class="cbd">' + head + old + '</div></div>' + body };
  };
  /* the safety case page: open points first, no pass colour, and the statement that it gives no approval */
  const SF = { full: false };
  const pgSafety = () => {
    if (!T1()) return { html: wait('Waiting for the first calculation') };
    const t = task('safety', 'safety_case', { full: SF.full }, false), d = t && !t.old ? t.d : null, f = d && d.files;
    let h = '<div class="xyt">' + cap('safety-case', 'Safety case', 'the design checks, open points first') + '<div class="cbd"><div class="optrow"><label><input type="checkbox" id="sf-full"' + (SF.full ? ' checked' : '') + '> Include start-up, shutdown and the residual band (a few minutes)</label></div><div class="act"><button class="bt def" id="sf-run">Collect the checks</button>' + (f ? ['html', 'pdf', 'md'].filter(k => f[k]).map(k => '<a class="bt" href="/files/runs/' + H(f[k]) + '"' + (k === 'html' ? ' target="_blank" rel="noopener"' : ' download') + '>' + k.toUpperCase() + '</a>').join('') : '') + '</div>'
      + (t && t.old && t.d ? '<div class="hint">The design has changed. Collect the checks again.</div>' : '') + taskBox(t && !t.old ? t : null, 'Collecting the checks') + '</div></div>';
    if (d) {
      h += '<div class="banner">' + GL.warn + '<span>' + H(d.statement) + '</span></div><div class="xyt"><div class="cbd"><b>' + H(d.headline) + '</b></div></div>';
      const ST = { FAILED: 'bad', 'NOT CHECKED': 'warnrow' };
      for (const [k, title] of Object.entries(d.titles)) {
        const rows = d.rows.filter(r => r.state === k), out = k === 'NOT CHECKED' ? d.outside.map(o => ({ cells: [H(k), H(o.subject), 'No check in the program', H(o.why), ''] })) : [], mark = k in ST, cut = c => (mark ? c : c.slice(1));
        h += '<div class="xyt">' + cap('safety-case', H(title) + ' (' + rows.length + (out.length ? ' and ' + out.length + ' subjects without a check' : '') + ')', '') + '<div class="cbd" style="overflow-x:auto">' + (rows.length || out.length ? dt(cut([['State'], ['Subject'], ['Check'], ['Required, or why it is open'], ['Result']]), rows.map(r => ({ cls: ST[k] || '', cells: cut([H(k), H(r.subject), H(r.check), H(r.criterion), H(r.result)]) })).concat(out)) : '<div class="hint">None.</div>') + (out.length ? '<div class="hint">The subjects without a check are the program\'s own list, which is not complete.</div>' : '') + '</div></div>';
      }
      if ((d.notes || []).length) h += '<div class="xyt">' + cap('safety-case', 'Warnings and notes of the analysis (' + d.notes.length + ')', 'the most serious first') + '<div class="cbd">' + d.notes.map(n => '<div class="hint">' + H(C.unitText(n)) + '</div>').join('') + '</div></div>';
      if (d.registry.length || d.hand.length) h += '<div class="xyt">' + cap('registry', 'Checks of the program that are open', '') + '<div class="cbd" style="overflow-x:auto">' + dt([['Entry'], ['Status'], ['Result']], d.registry.map(r => ({ cls: r.status === 'FAILED' ? 'bad' : '', cells: [H(r.title), H(r.status), H(r.headline)] })).concat(d.hand.map(x => ({ cells: [H(x[0]), 'Hand calculation', H(x[1])] })))) + '</div></div>';
    }
    return { html: h, wire: wireSafety };
  };
  const wireSafety = root => {
    const c = q('#sf-full', root), b = q('#sf-run', root); if (c) c.onchange = () => { SF.full = c.checked; };
    if (b) b.onclick = () => { delete A.tk.safety; C.task('safety', 'safety_case', { full: SF.full }, { run: true, label: 'Safety case', stage: 'cooling', done: () => render() }); render(); };
  };
  const RP = { res: null, err: null, busy: false, band: false, tr: false, sens: true, name: '' };
  const pgReport = () => {
    const o = RP.res && RP.res.urls;
    return { html: '<div class="xyt">' + cap('report', 'Design report', 'HTML, Markdown, data and PDF for the design on screen') + '<div class="cbd"><div class="optrow"><label><input type="checkbox" data-rpo="band"' + (RP.band ? ' checked' : '') + '> Include the residual band (slow)</label><label><input type="checkbox" data-rpo="sens"' + (RP.sens ? ' checked' : '') + '> Include the what-if sensitivity (one to three minutes)</label><label><input type="checkbox" data-rpo="tr"' + (RP.tr ? ' checked' : '') + '> Include start-up and shutdown (slow)</label></div><div class="act"><button class="bt def" id="rp-go">Build the report</button><button class="bt" id="rp-pdf">Build the report with a PDF</button><button class="bt" id="rp-zip">Download the data (zip)</button></div>'
      + (RP.busy ? C.progBox('report', 'Building the report') : '') + (RP.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(RP.err) + '</span></div>' : '')
      + (RP.res ? '<div class="banner ok">' + GL.pass + '<span>Report built in ' + fmt(RP.res.seconds, 1) + ' s for ' + H(RP.name) + '. ' + Object.entries(o || {}).filter(([k]) => ['html', 'md'].includes(k)).map(([k, u]) => '<a href="' + H(u) + '" target="_blank" rel="noopener">Open ' + k.toUpperCase() + '</a>').join(' ') + (RP.res.files && RP.res.files.pdf ? ' <a href="/files/runs/' + H(RP.res.files.pdf) + '" download>Download the PDF</a>' : '') + (RP.res.folder ? ' <a href="/api/report-zip/' + H(encodeURIComponent(RP.res.folder.split(/[\\/]/).pop())) + '" download>Download as one zip to send</a>' : '') + (RP.res.note ? '<br>' + H(RP.res.note) : '') + '</span></div>' + (o && o.html ? '<iframe class="rpframe" title="Report preview" src="' + H(o.html) + '"></iframe>' : '') : '') + '</div></div>' };
  };
  /* as a task of the session, so that the page shows the step it is at and can cancel it */
  const report = async params => { const r = await engine.run('report', params); r.urls = Object.fromEntries(Object.entries(r.files).map(([k, v]) => [k, '/files/runs/' + v])); return r; };
  const rpGo = async pdf => { RP.busy = true; RP.err = null; RP.name = engine.cfg.name; render(); try { RP.res = await report({ band: RP.band, transient: RP.tr, sensitivity: RP.sens, pdf: !!pdf }); } catch (e) { RP.err = e.superseded ? null : e.message; RP.res = null; } RP.busy = false; render(); };

  /* ================================================================== checks and trust ================================================================== */
  const VERD = { 'lines up': ['ok', 'Lines up'], 'explained difference': ['warn', 'Explained difference'], 'does not line up': ['fail', 'Does not line up'] };
  const unitFmt = (v, u) => { if (!isNum(v)) return '-'; if (u === '-') u = ''; if (C.conv(u)) return C.valueText(v, u === 'bar' ? 3 : 4, u); const m = { Pa: 'P', K: 'T', N: 'F', 'kg/s': 'M', m: 'Lmm' }[u]; if (m) return kv(m, v); return fmt(v, dig(v)) + (u ? ' ' + u : ''); };
  const HANDWK = { Performance: 'hand-performance', Geometry: 'hand-geometry', Nozzle: 'hand-nozzle', Stability: 'hand-stability', 'Hot gas side': 'hand-gas', Cooling: 'hand-cooling', Structures: 'hand-structures', Feed: 'hand-feed', Injector: 'hand-injector', Transient: 'hand-transient' };
  const pgHand = () => {
    const h = engine.s.hand; if (!h) return { html: '<div class="xyt"><div class="cbd">' + (cool() ? wait('Hand checks arrive after the cooling march finishes') : needCool()) + '</div></div>' };
    const sum = Object.entries(h.summary).map(([k, v]) => '<span class="vd ' + (VERD[k] || ['idle'])[0] + '">' + GL[(VERD[k] || ['idle'])[0]] + fmt(v) + ' ' + k + '</span>').join(' ');
    return { html: '<div class="xyt">' + cap('hand-performance', 'Hand checks', 'a hand calculation beside each simulated quantity. Ratio is hand over simulation') + '<div class="cbd"><div class="vds">' + sum + '</div><div class="hint" style="padding:2px 0 6px">The bands are tolerances set before each comparison (UNVALIDATED). Lines up means the hand number is inside its band.' + ((h.skipped || []).length ? ' Not run: ' + H(h.skipped.join('; ')) + '.' : '') + '</div>' + dt([['Quantity and method'], ['Hand', 1], ['Simulation', 1], ['Ratio', 1], ['Verdict']], h.rows.map((r, i) => { const v = VERD[r.status] || ['idle', r.status], gh = i && h.rows[i - 1].sim === r.sim ? '' : '<div class="hint" style="padding:6px 0 2px;text-transform:uppercase;letter-spacing:.04em">' + H(r.sim) + '</div>'; return { cells: [gh + '<span class="wk" tabindex="0" role="link" data-wkgo="' + (HANDWK[r.sim] || 'hand-performance') + '"><b>' + H(C.unitText(r.quantity)) + '</b></span><br><span class="hint">' + H(C.unitText(r.formula)) + (r.inputs ? ' | ' + H(C.unitText(r.inputs)) : '') + '</span>', '<b>' + unitFmt(r.hand, r.unit) + '</b>', '<b>' + unitFmt(r.sim_value, r.unit) + '</b>', fmt(r.ratio, 3), '<span class="vd ' + v[0] + '">' + GL[v[0]] + v[1] + '</span><br><span class="hint">' + H(C.unitText(r.expected)) + '</span>'] }; })) + '</div></div>' };
  };
  const messages = () => {
    const out = [], t1 = T1(), t2 = T2(), push = (sev, text, src) => out.push({ sev, text, src });
    for (let l of [...(t1 ? t1.limits || [] : []), ...(t2 ? t2.limits || [] : [])]) if (l.ok === null) push('warn', C.unitText(l.not_checked) + '.', l.name); else if (!l.ok) { l = C.shownLimit(l); const k = l.unit === 'K' ? 'T' : l.unit === 'Pa' ? 'P' : l.unit === 'm' ? 'Lmm' : ''; const f = v => k ? kv(k, v) : fmt(v, 2) + ' ' + l.unit; push('err', l.label + ': ' + f(l.value) + ' is ' + (l.max != null && l.value > l.max ? 'above the limit of ' + f(l.max) : 'below the limit of ' + f(l.min)) + '. Source: ' + l.source + '.', l.name); }
    if (t1) for (const c of t1.circuits || []) for (let k of (c.printability || {}).checks || []) if (!k.ok) push('err', (k = C.shownLimit(k)).label + ' is ' + (k.unit === 'm' ? C.mmT(k.value * 1e3, 2) + ', floor ' + C.mmT(k.min * 1e3, 2) : fmt(k.value, 2) + ' ' + (k.unit || 'mm') + ', limit ' + fmt(k.min != null ? k.min : k.max, 2)) + ' (circuit ' + (c.index + 1) + '). Source: ' + k.source + '.', k.name);
    if (t1 && t1.feed) for (const [s, nm] of [['fuel', 'Fuel'], ['ox', 'Oxidiser']]) if (t1.feed[s] && t1.feed[s].available_for_jacket < 0) push('err', nm + ' delivery pressure is short by ' + kv('P', -t1.feed[s].available_for_jacket) + ' before the jacket.', 'feed');
    const hand = engine.s.hand; if (hand) for (const r of hand.rows) if (r.status === 'does not line up') push('warn', 'Hand check "' + r.quantity + '" does not line up: ' + (r.note || ''), 'hand');
    for (const f of [...(t1 ? t1.flags : []), ...(t2 ? t2.flags : []), ...(engine.s.losses ? engine.s.losses.flags || [] : [])]) push(/UNVALIDATED|extrapolat|STRUCTURES|FEED|WALL SUPERHEAT|NOT_|not converged/i.test(f) ? 'warn' : 'info', f, f);
    const st = C.stress_(); if (st && st.summary) { const s = st.summary; if (isNum(s.max_melan_hot) && s.max_melan_hot > 1) push('warn', 'Hot-face Melan ratio ' + fmt(s.max_melan_hot, 2) + ' is above 1: cyclic yielding at the hot face.', 'structures'); if (st.fatigue && st.fatigue.status === 'FAIL') push('err', 'Estimated life ' + fmt(st.fatigue.value) + ' fires, wanted ' + st.fatigue.limit + '.', 'structures'); }
    out.forEach(x => { x.text = C.unitText(x.text); });
    const seen = new Set(); return out.filter(x => { const k = x.sev + '|' + x.text; if (seen.has(k)) return false; seen.add(k); return true; });
  };
  const WF = { f: 'all' };
  const pgWarn = () => {
    const all = messages(), m = all.filter(x => WF.f === 'all' || (WF.f === 'warn' ? x.sev !== 'info' : x.sev === 'info')), W = { err: 'Over limit', warn: 'Warning', info: 'Note' }, G = { err: GL.fail, warn: GL.warn, info: GL.idle };
    return { html: '<div class="xyt">' + cap('hand-performance', 'Everything the solver flagged', all.length + ' messages', '<div class="seg" data-wf="1">' + [['all', 'All'], ['warn', 'Warnings'], ['info', 'Notes']].map(v => '<button data-v="' + v[0] + '" class="' + (WF.f === v[0] ? 'on' : '') + '">' + v[1] + '</button>').join('') + '</div>') + '<div class="cbd">' + (m.length ? m.map(x => '<div class="msgr ' + x.sev + '" title="' + H(x.src || '') + '">' + G[x.sev] + '<span><b>' + W[x.sev] + '</b> ' + H(x.text) + '</span></div>').join('') : '<div class="hint">Nothing to show.</div>') + '</div></div>' };
  };
  const stationRows = () => { const out = []; for (const L of legs()) L.x.forEach((x, i) => out.push([x, L.T_wg[i], L.T_wc[i], L.T_b[i], L.q[i], L.p[i], L.u[i], L.h[i]])); return out; };
  const pgStation = () => {
    const r = stationRows(); if (!r.length) return { html: '<div class="xyt"><div class="cbd">' + (cool() ? wait('The cooling march is running') : needCool()) + '</div></div>' };
    return { html: '<div class="xyt">' + cap('wall-temp', 'Solver stations', r.length + ' rows. Click a row to set the station', csvBtn('stations', 'Export CSV')) + '<div class="cbd scrolly tall">' + dt([['x, ' + ku('Lmm'), 1], ['Hot wall, ' + ku('T'), 1], ['Coolant-side wall, ' + ku('T'), 1], ['Coolant, ' + ku('T'), 1], ['Heat flux, MW/m²', 1], ['Pressure, ' + ku('P') + '(abs)', 1], ['Speed, m/s', 1], ['Coefficient, W/(m² K)', 1]], r.map((s, i) => ({ cls: A.cursor != null && Math.abs(s[0] - A.cursor) < 0.6 ? 'sel' : '', cells: [kd('Lmm', s[0] * 1e-3, 1) + '<i data-x="' + s[0] + '"></i>', fmt(kT(s[1]), 1), fmt(kT(s[2]), 1), fmt(kT(s[3]), 1), fmt(s[4], 3), fmt(kB(s[5]), 2), fmt(s[6], 1), fmt(s[7])] }))) + '</div></div>' };
  };
  /* What-if sensitivity of the open design: runs by itself when the design has settled. */
  const SE = { out: null, by: 'stated', add: false };
  const SEP = { ranges: true, ipa_table: true, step: 0.05, stations: 40, outputs: ['T_wg_max_K', 'isp_ideal_s', 'T_coolant_out_K', 'jacket_dp_bar', 'pressure_margin_bar'] };
  const unit_ = u => H(C.qty(u).u), num_ = (v, u) => { const x = C.qty(u).to(v); return fmt(x, dig(x)); };
  const short = s => H(String(s).replace(/ \(.*/, ''));
  const pgSens = () => {
    const ready = !engine.blocked() && !engine.stale1() && (!cool() || engine.ready2()), t = C.task('sens', 'sensitivity', cool() ? SEP : Object.assign({}, SEP, { outputs: ['isp_ideal_s', 'cstar_m_s', 'mdot_kg_s', 'r_t_mm'] }), { run: ready, label: 'What-if sensitivity', stage: 'cooling' }), d = t && !t.old ? t.d : null, pr = engine.s.tprog.sensitivity || {};
    if (!SE.meta) api('GET', '/api/sensitivity/meta').then(m => { SE.meta = m; render(); }, () => { SE.meta = { inputs: [] }; });
    let h = '';
    if (t && t.err && !t.old) h += '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>';
    else if (!d) h += '<div class="xyt"><div class="cbd">' + (ready || !cool() ? C.waitBox(GL.running + ' <span id="se-msg">' + H(pr.msg || 'One input at a time') + '</span>') : wait('The cooling march is running')) + '</div></div>';
    else {
      const outs = Object.keys(d.outputs); SE.out = outs.includes(SE.out) ? SE.out : outs.includes('T_wg_max_K') ? 'T_wg_max_K' : outs[0]; const o = d.outputs[SE.out], u = C.qty(o.unit).u ? ' ' + unit_(o.unit) : '', st = SE.by === 'stated';
      const rows = d.rows.filter(r => r.output === SE.out), bars = (st ? d.stated : d.tornado)[SE.out].map(n => rows.find(r => r.input === n)).filter(r => (st ? r.r_swing : Math.abs(r.swing)) > 0);
      const svg = bars.length ? C.tornado(bars.map(r => st ? { label: r.input_label, unit: r.input_unit, x_lo: r.r_lo, x_hi: r.r_hi, y_lo: r.ry_lo, y_hi: r.ry_hi, y0: r.y0 } : { label: r.input_label, unit: r.input_unit, x_lo: r.x_lo, x_hi: r.x_hi, y_lo: r.y_lo, y_hi: r.y_hi, y0: r.y0 }), st, o.unit) : '<div class="empty">' + (st && !d.ranges.length ? 'No input of this design has a stated range.' : 'No input moves this result.') + '</div>';
      h += '<div class="xyt">' + cap('sens-tornado', 'What-if: ' + H(o.label), st ? 'each input over its stated range, the others held' : 'each input moved by 5 %, the channel count by 1, the others held', '<select id="se-out">' + outs.map(k => '<option value="' + k + '"' + (k === SE.out ? ' selected' : '') + '>' + H(d.outputs[k].label) + '</option>').join('') + '</select>')
        + '<div class="cbd"><div class="seg" data-seby="1">' + [['stated', 'Stated ranges'], ['step', 'Equal steps']].map(v => '<button data-v="' + v[0] + '" class="' + (SE.by === v[0] ? 'on' : '') + '">' + v[1] + '</button>').join('') + '</div><div class="hint">A what-if. No uncertainty is stated.</div>' + (d.notes || []).map(n => '<div class="hint">' + H(C.unitText(CAE_FIX.plain(n))) + '</div>').join('') + '<div class="key2">' + (st ? '<span><i class="kf"></i>low to high end of the range</span>' : '<span><i class="kf"></i>input lower</span><span><i class="kg"></i>input higher</span>') + '<span>this design ' + num_(d.base[SE.out], o.unit) + u + '</span></div><div style="overflow-x:auto">' + svg + '</div></div></div>';
      h += '<div class="xyt">' + cap('sens-table', 'Derivatives of ' + H(o.label), 'central differences') + '<div class="cbd" style="overflow-x:auto">' + dt([['Input'], ['Derivative,' + (u || ' 1') + ' per unit', 1], ['Value', 1], ['Unit'], ['% per %', 1]], rows.map(r => { const dy = r.dydx == null ? NaN : C.qty(o.unit).d(r.dydx) / C.qty(r.input_unit).d(1); return { cells: [short(r.input_label), !isFinite(dy) ? 'not solved' : dy === 0 ? '0' : fmt(dy, dig(dy) + 1), num_(r.x0, r.input_unit), unit_(r.input_unit), r.elasticity == null || !isFinite(r.elasticity) ? '' : fmt(r.elasticity, 3)] }; })) + d.inputs.filter(i => i.failed.length).map(i => '<div class="hint">' + short(i.label) + ': ' + H(CAE_FIX.plain(i.failed.join('. ').replace(/\b[A-Z]\w*Error: /g, ''))) + '</div>').join('') + '</div></div>';
      const un = d.uncertainty.outputs[SE.out];
      h += '<div class="xyt">' + cap('uncertainty', 'Known uncertainty of ' + H(o.label), 'stated errors and held residuals only') + '<div class="cbd" style="overflow-x:auto"><div class="banner' + (un.terms.length ? '' : ' stl') + '">' + (un.terms.length ? GL.warn : GL.idle) + '<span>' + H(C.unitText(CAE_FIX.plain(un.text))) + '</span></div>' + (un.terms.length ? dt([['Term'], ['Result from', 1], ['to', 1], ['Standard', 1], ['Kind']], un.terms.map(t => ({ cells: [short(t.label), num_(t.y_lo, o.unit), num_(t.y_hi, o.unit), t.standard == null ? '' : (x => fmt(x, dig(x)))(C.qty(o.unit).d(t.standard)), t.kind === 'residual' ? 'Held residual' : 'Measurement'] }))) : '') + '</div></div>';
      const lab = Object.fromEntries(d.inputs.map(i => [i.name, i.label]));
      h += '<div class="xyt">' + cap('stated-ranges', 'Stated ranges', 'what the bars use') + '<div class="cbd" style="overflow-x:auto">' + dt([['Input'], ['From', 1], ['To', 1], ['Unit'], ['Source']], d.ranges.map(r => ({ cells: [short(r.label), num_(r.lo, r.unit), num_(r.hi, r.unit), unit_(r.unit), H(C.unitText(r.source)) + (r.note ? '<div class="hint" style="padding:0">' + H(C.unitText(r.note)) + '</div>' : '')] })).concat(d.held.map(x => ({ cells: [short(lab[x[0]] || x[0]), '', '', '', 'Held: ' + H(C.unitText(x[1]))] })))) + '</div></div>';
    }
    return { html: h + errorsCard() };
  };
  const errorsCard = () => {
    const L = engine.cfg.stated_errors || [], ins = ((SE.meta || {}).inputs || []).filter(i => i.can_state_error), by = Object.fromEntries(ins.map(i => [i.name, i])), free = ins.filter(i => !L.some(e => e.input === i.name));
    return '<div class="xyt">' + cap('stated-errors', 'Errors of the inputs', 'saved with the design, each with its source') + '<div class="cbd" style="overflow-x:auto">' + (L.length ? dt([['Input'], ['±', 1], ['Unit'], ['Meaning'], ['Source'], ['']], L.map((e, i) => ({ cells: [short((by[e.input] || {}).label || e.input), (x => fmt(x, dig(x)))(e.percent ? e.plus_minus : C.qty((by[e.input] || {}).unit).d(e.plus_minus)), e.percent ? '%' : unit_((by[e.input] || {}).unit || ''), e.kind === 'standard' ? 'Standard uncertainty' : 'Limits', H(e.source), '<button class="bt sm" data-sedel="' + i + '">Remove</button>'] }))) : '<div class="hint">None stated.</div>')
      + (SE.add ? '<div class="rowf"><label>Input</label><select id="se-in">' + free.map(i => '<option value="' + i.name + '">' + short(i.label) + (i.unit === '-' ? '' : ', ' + unit_(i.unit)) + '</option>').join('') + '</select><label>±</label><input id="se-pm" size="7" inputmode="decimal"><select id="se-pc"><option value="">in its unit</option><option value="1">%</option></select><select id="se-kind"><option value="limit">Limits</option><option value="standard">Standard uncertainty</option></select></div><div class="rowf"><label>Source</label><input id="se-src" size="34" placeholder="data sheet, certificate, report"><button class="bt def" id="se-ok">Add</button><button class="bt sm" id="se-no">Close</button></div>' : '<div class="act"><button class="bt sm" id="se-add">Add an error...</button></div>') + (SE.msg ? '<div class="banner bad">' + GL.fail + '<span>' + H(SE.msg) + '</span></div>' : '') + '</div></div>';
  };
  const wireSens = root => {
    segs(root, 'data-seby', v => { SE.by = v; render(); }); const s = q('#se-out', root); if (s) s.onchange = () => { SE.out = s.value; render(); };
    const set = L => { SE.msg = ''; engine.edit({ stated_errors: L.length ? L : null }); render(); };
    qa('[data-sedel]', root).forEach(b => b.onclick = () => set((engine.cfg.stated_errors || []).filter((_, i) => i !== +b.dataset.sedel)));
    const a = q('#se-add', root); if (a) a.onclick = () => { SE.add = true; render(); }; const n = q('#se-no', root); if (n) n.onclick = () => { SE.add = false; SE.msg = ''; render(); };
    const ok = q('#se-ok', root); if (ok) ok.onclick = () => {
      const pm = num(q('#se-pm', root).value), src = q('#se-src', root).value.trim(); if (!isNum(pm) || pm <= 0) { SE.msg = 'Give a value above 0.'; ok.blur(); return render(); } if (src.length < 4) { SE.msg = 'Give the source of the number.'; ok.blur(); return render(); }
      const nm = q('#se-in', root).value, pc = !!q('#se-pc', root).value;
      SE.add = false; ok.blur(); set((engine.cfg.stated_errors || []).concat([{ input: nm, plus_minus: pc ? pm : +C.qty(((SE.meta.inputs || []).find(i => i.name === nm) || {}).unit).di(pm).toPrecision(8), percent: pc, kind: q('#se-kind', root).value, source: src }]));
    };
  };
  engine.on('taskprog', () => { const m = q('#se-msg'), p = engine.s.tprog.sensitivity; if (m && p && p.msg) m.textContent = p.msg; });
  const VF = { rows: null, err: null, busy: false, tab: null };
  const VSTAT = { VERIFIED: ['pass', 'Verified'], 'VALIDATED-WITH-RESIDUAL': ['pass', 'Validated, with a residual'], 'CROSS-CHECKED': ['idle', 'Cross-checked'], PENDING: ['warn', 'Pending'], BLOCKED: ['fail', 'Blocked'], FAILED: ['failed', 'Failed'] };      /* what it failed against is in Kind: a measurement, another code or an exact solution */
  const vfWord = C.vfWord = r => (r.status === 'FAILED' ? { validation: 'Failed against measurement', 'cross-code': 'Does not agree with the other code', verification: 'Failed against its reference' }[r.kind] : null) || (VSTAT[r.status] || [0, r.status])[1];
  const pgVerify = () => {
    if (!VF.rows && !VF.err && !VF.busy) { VF.busy = true; api('GET', '/api/verify').then(d => { VF.rows = d.rows; VF.busy = false; render(); }, e => { VF.err = e.message; VF.busy = false; render(); }); }
    if (VF.err) return { html: '<div class="banner bad">' + GL.fail + '<span>' + H(VF.err) + '</span></div>' }; if (!VF.rows) return { html: wait('Running the registry') };
    const cnt = {}; VF.rows.forEach(r => { cnt[r.status] = (cnt[r.status] || 0) + 1; });
    return { html: '<div class="xyt">' + cap('registry', 'Verification registry', 'checks, their references and extent, each in the units of its record', '<button class="bt sm" id="vf-table">Check the IPA property table</button>') + '<div class="cbd"><div class="vds">' + Object.entries(cnt).map(([k, v]) => '<span class="vd ' + (VSTAT[k] || ['idle'])[0] + '">' + GL[(VSTAT[k] || ['idle'])[0]] + v + ' ' + (VSTAT[k] || [0, k])[1].toLowerCase() + '</span>').join(' ') + '</div><div id="vf-tab">' + (VF.tab || '') + '</div><div class="vftable">' + dt([['Check'], ['Kind'], ['Status'], ['Result'], ['Evidence and page']], VF.rows.map(r => { const s = VSTAT[r.status] || ['idle', r.status]; return { cells: [C.wk('registry', '<b class="rec">' + H(r.title) + '</b>'), H(r.kind), '<span class="vd ' + s[0] + '">' + GL[s[0]] + vfWord(r) + '</span>', '<span class="rec">' + H(r.headline) + '</span>', '<span class="hint">' + H(r.sources) + '<br>' + H(r.doc) + '</span>'] }; })) + '</div></div></div>' };
  };

  /* worked examples: the printed answer of a book or report beside the program's own */
  const EX = { rows: null, err: null, busy: false, open: new Set() };
  const pgExamples = () => {
    if (!EX.rows && !EX.err && !EX.busy) { EX.busy = true; api('GET', '/api/examples').then(d => { EX.rows = d.rows; EX.busy = false; render(); }, e => { EX.err = e.message; EX.busy = false; render(); }); }
    if (EX.err) return { html: '<div class="banner bad">' + GL.fail + '<span>' + H(EX.err) + '</span></div>' }; if (!EX.rows) return { html: wait('Working the examples') };
    const n = EX.rows.filter(e => e.ok).length, topics = ['Combustion', 'Nozzle', 'Cooling', 'Structure', 'Injector', 'Feed', 'Vehicle'].filter(t => EX.rows.some(e => e.topic === t));
    const one = e => '<details class="wex" id="ex-' + H(e.id) + '"' + (EX.open.has(e.id) ? ' open' : '') + '><summary>' + GL[e.ok ? 'pass' : 'fail'] + '<b>' + H(e.title) + '</b><span class="hint">' + H(e.source_text.split(',')[0]) + ', ' + H(e.where) + '</span></summary><p>' + H(e.question) + '</p>'
      + dt([['Given'], ['', 1]], e.given.map(g => ({ cells: [H(g.name), H(g.value)] }))) + '<p><b>By hand.</b> ' + H(e.by_hand) + '</p>'
      + [false, true].map(r => e.answers.filter(a => !!a.read === r)).filter(g => g.length).map(g => dt([['Answer'], [g[0].read ? 'Read from the figure' : 'Printed', 1], ['BSEP-Sim', 1], ['Band', 1], ['']], g.map(a => ({ cells: [H(a.name), H(a.printed + ' ' + a.unit), H(a.shown + ' ' + a.unit), '±' + (a.band < 1e-3 ? a.band.toExponential(1) : a.band), GL[a.ok ? 'pass' : 'fail'] + (a.ok ? 'agrees' : 'does not agree')] })))).join('')
      + '<div class="hint">' + H(e.source_text) + '. ' + H(e.note) + '</div></details>';
    return { html: '<div class="xyt">' + cap('worked-examples', 'Worked examples', n + ' of ' + EX.rows.length + ' agree with the answer printed in the source. They do not use the design on screen') + '<div class="cbd">'
      + topics.map(t => '<div class="sub2">' + H(t) + '</div>' + EX.rows.filter(e => e.topic === t).map(one).join('')).join('') + '</div></div>' };
  };

  /* ================================================================== registration and wiring ================================================================== */
  const PG = { 'r:charts': pgCharts, 'r:heat': pgHeat, 'r:wall3d': pgWall3d, 'r:cfd': pgCfd, 'r:compare': pgCompare, 'r:report': pgReport, 'r:datasheet': pgDatasheet, 'r:safety': pgSafety, 'r:hand': pgHand, 'r:warn': pgWarn, 'r:station': pgStation, 'r:sens': pgSens, 'r:verify': pgVerify, 'r:examples': pgExamples };
  const pid = () => (A.emb && PG[A.emb.page] ? A.emb.page : null);
  let busy = false;
  const render = C.renderResults = () => {
    const id = pid(); if (!id || A.tab !== 'results') return; const c = q('#content'), nat = q('#nat'); if (!c || !nat) return; if (!T1()) { nat.innerHTML = '<div class="natpage">' + wait('Waiting for the first calculation') + '</div>'; return; }
    const ae = document.activeElement; if (ae && nat.contains(ae) && ae.tagName === 'INPUT' && !['checkbox', 'radio', 'file'].includes(ae.type)) return;
    const st = window.scrollY; C.clearCharts(); C.onCursor(C.natCursor); let p; try { p = PG[id](); } catch (e) { console.error(e); p = { html: '<div class="banner bad">' + GL.fail + '<span>' + H(e.message) + '</span></div>' }; }
    C.keepFocus(nat, () => { nat.innerHTML = '<div class="natpage" style="--mod:var(--a-neutral)">' + p.html + '</div>'; }); wire(nat); if (p.wire) p.wire(nat); if (id === 'r:sens') wireSens(nat); if (p.draw) { try { p.draw(); } catch (e) { console.error(e); } } window.scrollTo(0, st); C.natCursor(A.cursor);
  };
  C.resRender = () => render();
  const dbRender = (() => { let t; return () => { clearTimeout(t); t = setTimeout(render, 140); }; })();
  const segs = (root, sel, f) => qa('[' + sel + ']', root).forEach(sg => qa('button', sg).forEach(b => b.onclick = () => f(b.dataset.v)));
  const wire = root => {
    segs(root, 'data-pq', v => { C.resFig.pq = v; render(); }); segs(root, 'data-imq', v => { C.resFig.imp.q = v; render(); });
    segs(root, 'data-hv', v => { HM.view = v; render(); }); segs(root, 'data-hwq', v => { HM.wallq = v; render(); }); segs(root, 'data-hfq', v => { HM.q = v; render(); }); segs(root, 'data-hqual', v => { HM.quality = v; render(); });
    segs(root, 'data-w3q', v => { W3.q = v; render(); }); segs(root, 'data-cq', v => { CMP.q = v; render(); }); segs(root, 'data-wf', v => { WF.f = v; render(); });
    qa('[data-hx]', root).forEach(s => s.onchange = () => { HM.exag = +s.value; render(); }); qa('[data-hgas]', root).forEach(s => s.onchange = () => { HM.gas = s.checked; render(); }); qa('[data-hplume]', root).forEach(s => s.onchange = () => { HM.plume = s.checked; }); qa('[data-hlines]', root).forEach(s => s.onchange = () => { HM.lines = s.checked; render(); });
    const hw = q('#hm-wall', root); if (hw) hw.onclick = () => { task('hm-wall', 'wall2d', { x_mm: [Math.round((A.cursor == null ? T2().summary.T_wg_max_x_mm : A.cursor) * 100) / 100] }, true); render(); };
    const hf = q('#hm-flow', root); if (hf) hf.onclick = () => { delete A.tk['hm-flow']; task('hm-flow', 'flow', { plume: HM.plume, quality: HM.quality }, true); render(); };
    qa('[data-gal]', root).forEach(b => b.onclick = () => { const [a, bb] = b.dataset.gal.split(':').map(Number), g = GAL.data.groups[a], im = g.images[bb]; C.dialog(g.title, '<div style="padding:10px 12px;max-width:80vw;max-height:70vh;overflow:auto">' + (g.withdrawn ? '<div class="banner">' + GL.warn + '<span>' + H(GAL.data.tag) + '. ' + H(g.withdrawn) + '</span></div>' : '') + '<img src="' + H(im.url) + '" style="max-width:100%"><p class="hint">' + H(im.caption) + '</p></div>', [['Close', 'ok', 1]], { w: 900 }); });
    qa('[data-cmpk]', root).forEach(i => i.onchange = () => { i.checked ? CMP.sel.add(i.dataset.cmpk) : CMP.sel.delete(i.dataset.cmpk); });
    const cg = q('#cmp-go', root); if (cg) cg.onclick = () => { if (CMP.sel.size < 2) { C.log('Tick at least two designs.', 'w'); return; } cmpRun(); };
    const dr = q('#ds-run', root); if (dr) dr.onclick = () => { delete A.tk.datasheet; task('datasheet', 'datasheet', {}, true); render(); };
    const dp = q('#ds-rpt', root); if (dp) dp.onclick = async () => { DS.busy = true; DS.err = null; render(); try { const r = await report({ pdf: true, band: false, transient: false }); DS.rpt = r.files && r.files.pdf; if (!DS.rpt) throw new Error('The report has no PDF file.'); } catch (e) { DS.err = e.message; } DS.busy = false; render(); };
    qa('[data-rpo]', root).forEach(i => i.onchange = () => { RP[i.dataset.rpo] = i.checked; });
    const rg = q('#rp-go', root); if (rg) rg.onclick = () => rpGo(false); const rf = q('#rp-pdf', root); if (rf) rf.onclick = () => rpGo(true); const rz = q('#rp-zip', root); if (rz) rz.onclick = async () => { try { await download('/api/export/zip', engine.body(), (engine.cfg.name || 'design') + '_data.zip'); C.log('Exported the data zip.', 'k'); } catch (e) { RP.err = e.message; render(); } };
    qa('.wex', root).forEach(d => { d.ontoggle = () => { EX.open[d.open ? 'add' : 'delete'](d.id.slice(3)); }; });
    const vt = q('#vf-table', root); if (vt) vt.onclick = async () => { VF.tab = '<div class="hint">Comparing the table with the direct model</div>'; render(); try { const d = await api('GET', '/api/verify/table'); VF.tab = '<div class="xyt"><div class="cbd">' + Object.entries(d).filter(([k, v]) => !['task', 'timing_ms'].includes(k) && (typeof v !== 'object' || v === null)).map(([k, v]) => kv_(H(k.replace(/_/g, ' ')), isNum(v) ? fmt(v, dig(v) + 1) : H(v), '')).join('') + '</div></div>'; } catch (e) { VF.tab = '<div class="banner bad">' + GL.fail + '<span>' + H(e.message) + '</span></div>'; } render(); };
    qa('[data-csv]', root).forEach(b => b.onclick = () => { const r = stationRows(); if (!r.length) return; saveText(csvOf(['x_mm', 'T_wg_K', 'T_wc_K', 'T_b_K', 'q_MW_m2', 'p_bar', 'velocity_m_s', 'h_c_W_m2K'], r), (engine.cfg.name || 'design') + '_stations.csv'); });
    qa('tr .n i[data-x]', root).forEach(i => { i.closest('tr').onclick = () => C.setCursor(+i.dataset.x, 'tbl'); });
    const f = q('#impFile', root); if (f) f.onchange = () => { const file = f.files[0]; if (!file) return; const rd = new FileReader(); rd.onload = () => { const rows = String(rd.result).split(/\r?\n/).map(l => l.split(/[,;\t]+/).map(num)).filter(r => r.length >= 2 && isNum(r[0]) && isNum(r[1])); if (rows.length < 2) { C.log('The file has no two numeric columns.', 'e'); return; } rows.sort((a, b) => a[0] - b[0]); C.resFig.imp.name = file.name.replace(/\.[^.]+$/, ''); C.resFig.imp.x = rows.map(r => r[0]); C.resFig.imp.y = rows.map(r => r[1]); render(); }; rd.readAsText(file); };
    const ic = q('#impClr', root); if (ic) ic.onclick = () => { C.resFig.imp.x = C.resFig.imp.y = null; render(); };
  };
  const TITLES = { 'r:charts': 'Results: Charts', 'r:heat': 'Results: Heatmaps', 'r:wall3d': 'Results: 3-D wall', 'r:cfd': 'Results: CFD gallery', 'r:compare': 'Results: Compare designs', 'r:sens': 'Results: What-if sensitivity', 'r:report': 'Results: Report', 'r:datasheet': 'Results: Datasheet', 'r:safety': 'Results: Safety case', 'r:hand': 'Results: Hand checks', 'r:warn': 'Results: Warnings', 'r:station': 'Results: Station data', 'r:verify': 'Results: Verification', 'r:examples': 'Results: Worked examples' };
  const SHOWS = { 'r:charts': 'cooling', 'r:heat': 'cooling', 'r:wall3d': 'cooling', 'r:compare': 'cooling', 'r:station': 'cooling', 'r:cfd': 'nozzle' };      // wall temperature on the wall pages, Mach on the gas pages, else the stage in use
  const register = p => { C.natPages[p] = { title: TITLES[p], stage: SHOWS[p], mount: () => render(), after: () => dbRender() }; };
  Object.keys(PG).forEach(register);
  /* more pages of this tab from other files (result_views.js): id, title, page() -> { html, draw, wire }, the stage whose field the viewport shows */
  C.resPage = (id, title, page, stage) => { PG[id] = page; TITLES[id] = title; SHOWS[id] = stage; register(id); };
  C.resKit = { heat, task, taskBox, legendBar, dt, kv_, needCool, cool, lutAt, render, xr };
  ST.RESULTS.length = 0;
  [['R.1', 'Charts', 'r:charts'], ['R.2', 'Heatmaps', 'r:heat'], ['R.2b', '3-D wall', 'r:wall3d'], ['R.2c', 'CFD cross-checks', 'r:cfd'], ['R.4', 'Compare designs', 'r:compare'], ['R.4b', 'What-if sensitivity', 'r:sens'], ['R.5', 'Report', 'r:report'], ['R.5b', 'Datasheet', 'r:datasheet'], ['R.5c', 'Safety case', 'r:safety'], ['R.6', 'Hand checks', 'r:hand'], ['R.6b', 'Warnings', 'r:warn'], ['R.6c', 'Station data', 'r:station'], ['R.6d', 'Verification', 'r:verify'], ['R.6e', 'Worked examples', 'r:examples']].forEach(a => ST.RESULTS.push({ id: a[0], label: a[1], emb: a[2] }));
  ['tier1', 'tier2', 'hand', 'losses', 'load'].forEach(e => engine.on(e, () => { if (pid()) dbRender(); }));
  document.addEventListener('change', e => { if (e.target && e.target.dataset && e.target.dataset.wi !== undefined) return; });
  window.addEventListener('resize', () => { if (pid()) dbRender(); });
})(CAE);
