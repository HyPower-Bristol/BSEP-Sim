// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ Figures added to the pages an engineer would look on ============
   One small framework: each figure is registered for a page, draws into a card appended below that page's own content, gets its title as a
   wiki link (data-wk, ids in wikimap.js), the plot toolbar of chartCore (hover readout, PNG, CSV) and follows the colour scheme.
   Data comes from the tasks fig_cooling / fig_stress / fig_sweep / fig_cases (bsep_sim/server/figures.py) or from tier 1 and 2. */
const FIGK = ['k1', 'k2', 'k3', 'k4', 'k5', 'k6'];   // categorical series classes in fixed order (css/charts.css tokens --k1..--k6)
const FIG = { list: [], ui: {}, busy: {} };
const figAdd = d => FIG.list.push(d);
const nz = a => (a || []).map(v => v == null ? NaN : v);
const figXc = v => KIND.Lmm.to(v * 1e-3);
const figSer = (L, key, f) => nz(L[key]).map(f || (v => v));
function figGeom() {
  const t = T1(); if (!t || !t.geometry) return null; const g = t.geometry, xc = figXc, n = g.contour_x_mm.length;
  return { xc, xlo: xc(g.contour_x_mm[0]), xhi: xc(g.contour_x_mm[n - 1]), strip: { x: g.contour_x_mm.map(xc), r: g.contour_r_mm.map(xc), throat: 0 } };
}
const figBase = (G, o) => Object.assign({ aspect: .34, minH: 190, maxH: 330, xlo: G.xlo, xhi: G.xhi, station: 1, onclick: v => setStation(v / figXc(1)), xfmt: v => fmt(v, 0), xlab: 'x, ' + ul() }, o);
const figLegHTML = ser => '<div class="chips figleg">' + ser.filter(s => s.name).map(s => '<span class="chipb leg"><span class="swl ' + s.cls + ' ' + (s.dash || '') + '"></span>' + esc(s.name) + '</span>').join('') + '</div>';
const figTip = (G, ser, unit, dp) => xx => '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + ser.filter(s => s.name).map(s => tipRow(s.cls + ' ' + (s.dash || ''), s.name, isNum(lerpArr(s.x, s.y, xx)) ? fmt(lerpArr(s.x, s.y, xx), dp === undefined ? dig(lerpArr(s.x, s.y, xx)) : dp) + (unit ? ' ' + unit : '') : '-')).join('');
const figCsvXY = (G, ser, xl) => () => ({ head: ['series', xl || 'x, ' + ul(), 'value'], rows: ser.flatMap(s => s.x.map((x, i) => [s.name || s.cls, x, s.y[i]])) });
const figLim = (y, label, bad) => ({ y, cls: bad ? 'lim-bad' : 'lim-warn', label, tcls: bad ? 't-err' : 't-warn' });
const figRange = (ser, pad) => { const v = ser.flatMap(s => s.y).filter(isNum); if (!v.length) return [0, 1]; const lo = Math.min(...v), hi = Math.max(...v), p = (hi - lo) * (pad == null ? .08 : pad) || Math.abs(hi) * .05 || 1; return [lo - p, hi + p] };
/* a column of small charts that share the x axis and one cursor */
function figPanels(body, id, G, panels, group) {
  body.innerHTML = panels.map((p, i) => '<div class="chart fgp" id="' + id + '-' + i + '"></div>').join('') + (panels.legend || '');
  panels.forEach((p, i) => {
    const ser = p.ser, lim = p.limits || [], r = p.lo != null ? [p.lo, p.hi] : figRange(ser.concat(p.rangeExtra || []).concat(lim.map(l => ({ y: [l.y] }))));
    chartCore(id + '-' + i, figBase(G, { aspect: panels.length === 1 ? .32 : .2, minH: panels.length === 1 ? 210 : 132, maxH: panels.length === 1 ? 300 : 170, group, series: ser.map(s => ({ x: s.x, y: s.y, cls: s.cls, dash: s.dash, w: s.w, label: s.name })), lo: r[0], hi: r[1], limits: lim, bands: p.bands, marks: p.marks, vlines: i === 0 ? [{ x: 0, label: 'Throat', cls: 'kn' }] : [], extra: p.extra,
      ylab: p.ylab, xlab: i === panels.length - 1 ? 'x, ' + ul() : null, noxt: i < panels.length - 1, mb: i === panels.length - 1 ? 52 : 8, yfmt: p.yfmt || ((v, dp) => fmt(v, dp === undefined ? dig(v) : dp)), tip: figTip(G, ser, p.unit, p.dp), csv: figCsvXY(G, ser) }))
  })
}
/* hand-built SVG inside a chart frame, with the same PNG and CSV buttons */
function figCustom(id, W, H, inner, csv) {
  const box = $(id); if (!box) return; box.style.setProperty('--h', H + 'px');
  box.innerHTML = '<svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '">' + inner + '<g class="dyn"></g></svg><div class="tip"></div><div class="ptb" role="toolbar" aria-label="Plot tools"><span class="ro"></span><button type="button" data-pt="png" title="Save this plot as a PNG picture">PNG</button><button type="button" data-pt="csv" title="Save the plotted values as CSV">CSV</button></div>';
  CHARTS[id] = { box, cfg: { series: [], csv }, X: x => x, Y: y => y, mt: 0, end: H, W, H, ml: 0, sx: 1, ky: 1, xlo: 0, xhi: 1 }
}
/* single-hue ramp: step i of n, light to dark by magnitude */
const figQ = (i, n) => 'q' + Math.round(i / Math.max(1, n - 1) * 6);
const figTaskBusy = names => names.some(n => TK[n] && TK[n].busy);
function figNeed(def) {
  const out = [];
  for (const nd of def.need || []) {
    const [name, params] = nd; autoTask(name, params || {}, true);
    const b = tkBanner(name), d = tkData(name); if (b && !d) out.push(b); else if (!d) out.push('<div class="empty">' + spinner + '<span>Working it out</span></div>')
  }
  return out.join('')
}
function figCard(def) {
  return '<div class="card figc" id="fc-' + def.id + '" data-fig="' + def.id + '"><div class="ch"><h2 data-wk="' + def.wiki + '">' + esc(def.title) + '</h2><div class="figctl" id="fx-' + def.id + '"></div></div><div class="figsub cap" id="fs-' + def.id + '"></div><div class="figbody" id="fb-' + def.id + '"></div></div>'
}
function figRender(page, force) {
  const host = $('figHost'); if (!host) return;
  const defs = FIG.list.filter(d => d.page === page && (!d.when || d.when()) && (d.nocool || hasCooling())); if (!defs.length) return;
  for (const def of defs) {
    if (!$('fc-' + def.id)) host.insertAdjacentHTML('beforeend', figCard(def));
    const body = $('fb-' + def.id); if (!body || !T1() || (!def.nocool && (!hasCooling() || !T2()))) continue;
    const G = figGeom(); if (!G) continue;
    if (def.ctl && !$('fx-' + def.id).dataset.built) { $('fx-' + def.id).innerHTML = def.ctl(); $('fx-' + def.id).dataset.built = 1; syncSegs() }
    const msg = figNeed(def);
    if (msg) { if (!body.dataset.msg || body.dataset.msg !== msg) { body.innerHTML = '<div class="figmsg">' + msg + '</div>'; body.dataset.msg = msg } continue }
    delete body.dataset.msg; if (body.querySelector('.figmsg')) { body.innerHTML = ''; force = true }
    const sig = [engine.v2, U.p, U.t, U.l, document.documentElement.dataset.scheme, body.clientWidth, ...(def.need || []).map(n => (TK[n[0]] || {}).dkey), def.sigx ? def.sigx() : ''].join('|'); if (!force && body.dataset.sig === sig && body.children.length) continue; body.dataset.sig = sig;
    try { const r = def.draw(body, G, def); $('fs-' + def.id).textContent = (r && r.sub) || def.sub || '' } catch (e) { console.error(def.id, e); body.innerHTML = '<div class="alert err block">' + ic('err') + '<span>This figure could not be drawn: ' + esc(e.message) + '</span></div>' }
  }
}
/* put a host at the end of a page and redraw the figures whenever the page updates, redraws or the station moves */
function figHook(page) {
  const P = PAGES[page]; if (!P) return; const h0 = P.html, up = P.update, rd = P.redraw, st = P.station, af = P.after;
  P.html = function () { return h0.call(this) + '<div class="figs" id="figHost"></div>' };
  P.update = function () { const r = up && up.apply(this, arguments); figRender(page); return r };
  P.redraw = function () { const r = rd && rd.apply(this, arguments); figRender(page, true); return r };
  P.station = function () { const r = st && st.apply(this, arguments); FIG.list.filter(d => d.page === page && d.onStation).forEach(d => { if ($('fb-' + d.id)) try { d.onStation($('fb-' + d.id), figGeom()) } catch (e) { } }); return r };
  if (!P.update) P.update = () => figRender(page);
}
const figResize = debounce(() => { const P = PAGES[S.page]; P && P.redraw && P.redraw() }, 120);

/* ---------- shared data ---------- */
const FC = () => tkData('fig_cooling'), FST = () => tkData('fig_stress');
const FCL = () => { const d = FC(); return d && d.legs[0] };
const needC = ['fig_cooling', {}], needS = ['fig_stress', {}];
const kT = v => KIND.T.to(v);
const kBar = v => KIND.P.to(v * 1e5);

/* ================= COOLING page ================= */
/* 1. coolant margin: where the coolant and its wall film sit against saturation or the pseudo-critical temperature */
figAdd({
  id: 'coolant-margin', page: 'cooling', title: 'Coolant margin', wiki: 'fig-coolant-margin', need: [needC],
  draw(body, G) {
    const d = FC(), L = d.legs[0], x = nz(L.x_mm).map(figXc), crit = d.coolant === 'IPA' && L.T_pc.some(v => v != null), sat = L.T_sat.some(v => v != null);
    const ser = [{ x, y: figSer(L, 'T_wc', kT), cls: 'k3', name: 'Coolant-side wall' }, { x, y: figSer(L, 'T_b', kT), cls: 'k2', dash: 'd1', name: 'Coolant, bulk' }];
    if (crit) ser.push({ x, y: figSer(L, 'T_pc', kT), cls: 'k1', dash: 'd2', name: 'Pseudo-critical temperature' }); else if (sat) ser.push({ x, y: figSer(L, 'T_sat', kT), cls: 'k1', dash: 'd2', name: 'Saturation temperature' });
    const idx = L.x_mm.map((_, i) => i).filter(i => crit ? (L.T_b[i] < L.T_pc[i] && L.T_pc[i] < L.T_wc[i]) : (L.T_sat[i] != null && L.T_wc[i] > L.T_sat[i])), xa = idx.length ? x[idx[0]] : null, xb = idx.length ? x[idx[idx.length - 1]] : null;
    const panels = [{ ser, ylab: 'Temperature, ' + ut(), unit: ut(), dp: 0, yfmt: v => fmt(v, 0), extra: xa == null ? null : (c) => '<rect class="band-warn" x="' + c.X(Math.min(xa, xb)) + '" y="' + c.mt + '" width="' + Math.max(2, Math.abs(c.X(xb) - c.X(xa))) + '" height="' + (c.end - c.mt) + '"/>' }];
    const cm = L.chf_margin.some(v => v != null) ? { ser: [{ x, y: figSer(L, 'chf_margin'), cls: 'k1', w: 'thick', name: 'Burnout heat flux / wall heat flux' }], ylab: 'CHF margin', unit: '', dp: 2, limits: [figLim(1, 'Margin 1: burnout', true)], bands: [{ y0: -1, y1: 1, cls: 'band-bad' }], lo: 0, hi: Math.max(3, ...L.chf_margin.filter(isNum)) * 1.05, yfmt: v => fmt(v, 1) } : null;
    if (cm) panels.push(cm); panels.legend = figLegHTML(ser);
    figPanels(body, 'fg-coolant-margin', G, panels, 'cm');
    const word = xa == null ? (crit ? 'Wall film stays on one side of the pseudo-critical temperature' : 'The wall stays below saturation') : (crit ? 'Wall film is above, bulk below the pseudo-critical temperature from x = ' + fmt(xa, 0) + ' to ' + fmt(xb, 0) + ' ' + ul() : 'Wall above saturation from x = ' + fmt(xa, 0) + ' to ' + fmt(xb, 0) + ' ' + ul());
    body.insertAdjacentHTML('beforeend', '<div class="figkv">' + kvi('Coolant', d.coolant, '') + kvi('Peak coolant-side wall', LS(Math.max(...L.T_wc.filter(isNum))), '') + kvi('Peak bulk', LS(Math.max(...L.T_b.filter(isNum))), '') + (crit ? kvi('Pseudo-critical', LS(L.T_pc.filter(isNum)[0]), '') : sat ? kvi('Min CHF margin', fmt(Math.min(...L.chf_margin.filter(isNum)), 2), '') : '') + '</div>');
    return { sub: word + (crit ? '. No coking limit is held: unvalidated.' : '.') }
  }
});

/* 2. wall temperature budget: where the temperature drop between gas and coolant is spent */
figAdd({
  id: 'wall-budget', page: 'cooling', title: 'Temperature drop, gas to coolant', wiki: 'fig-wall-budget', need: [needC],
  draw(body, G) {
    const d = FC(), L = d.legs[0], x = nz(L.x_mm).map(figXc), dg = L.T_aw.map((v, i) => v - L.T_wg[i]), dl = L.T_wg.map((v, i) => v - L.T_wc[i]), dc = L.T_wc.map((v, i) => v - L.T_b[i]);
    const ser = [{ x, y: dg, cls: 'k1', name: 'Gas film', w: 'thick' }, { x, y: dl, cls: 'k3', name: 'Liner' }, { x, y: dc, cls: 'k2', dash: 'd1', name: 'Coolant film' }];
    body.innerHTML = '<div id="wbBar" class="budget"></div><div class="chart" id="fg-wall-budget"></div>' + figLegHTML(ser);
    const r = figRange(ser, .06);
    chartCore('fg-wall-budget', figBase(G, { aspect: .3, minH: 170, maxH: 260, series: ser.map(s => ({ x: s.x, y: s.y.map(v => dKx(v)), cls: s.cls, dash: s.dash, w: s.w, label: s.name })), lo: 0, hi: Math.max(...dg, ...dl, ...dc) * 1.06, ylab: 'Temperature drop, ' + ut(), yfmt: v => fmt(v, 0), vlines: [{ x: 0, label: 'Throat', cls: 'kn' }], tip: figTip(G, ser.map(s => Object.assign({}, s, { y: s.y })), ut(), 0), csv: figCsvXY(G, ser.map(s => Object.assign({}, s, { y: s.y })), 'x, ' + ul()) }));
    this.onStation(body, G);
    return { sub: 'Gas-side driving temperature ' + LS(d.T0) + ' (model stagnation temperature); ' + (d.gas_side || '') + '.' }
  },
  onStation(body, G) {
    const L = FCL(), el = $('wbBar'); if (!L || !el) return; const xm = S.station, i = L.x_mm.reduce((b, v, j) => Math.abs(v - xm) < Math.abs(L.x_mm[b] - xm) ? j : b, 0), dg = L.T_aw[i] - L.T_wg[i], dl = L.T_wg[i] - L.T_wc[i], dc = L.T_wc[i] - L.T_b[i], tot = dg + dl + dc;
    const seg = (cls, lab, v) => '<div class="bseg ' + cls + '" style="flex:' + Math.max(v, tot * .04) + '"><b>' + fmt(KIND.dT.to(v), 0) + '</b><span>' + lab + '</span></div>';
    el.innerHTML = '<div class="cap">At x = ' + Lm(xm * 1e-3, 1) + ' ' + ul() + ', ' + ut() + ' of drop</div><div class="bar">' + seg('b1', 'gas film', dg) + seg('b2', 'liner', dl) + seg('b3', 'coolant film', dc) + '</div>'
  }
});
const dKx = v => KIND.dT.to(v);

/* 3. printability margins along x */
const PRN = [['roof_deg', 'Overhang from vertical', 'deg', 'roof_min', 1, 0], ['rib_mm', 'Rib between channels', 'mm', 'rib_min', 0, 1], ['width_mm', 'Channel width and height', 'mm', 'channel_min', 0, 1], ['wall_mm', 'Liner thickness', 'mm', 'liner_min', 0, 1]];
figAdd({
  id: 'printability', page: 'cooling', title: 'Printability along the engine', wiki: 'fig-printability',
  draw(body, G) {
    const t = T1(), c = t.circuits[0], s = c.sections, pr = c.printability, x = s.x_mm.map(figXc), chk = Object.fromEntries(((pr && pr.checks) || []).map(k => [k.name, k])), panels = [];
    const legend = [];
    PRN.forEach(([k, name, unit, lim, a, b]) => {
      const mm = unit === 'mm', over = k === 'roof_deg', f = v => mm ? KIND.Lmm.to(v * 1e-3) : over ? 90 - v : v, y = nz(s[k]).map(f), ser = [{ x, y, cls: 'k1', w: 'thick', name: k === 'width_mm' ? 'Width' : name }];
      if (k === 'width_mm') ser.push({ x, y: nz(s.height_mm).map(f), cls: 'k2', dash: 'd1', name: 'Height' });
      const l = chk[lim], lv = l && l.min != null ? (mm ? KIND.Lmm.to(l.min) : f(l.min)) : null;      /* the overhang has a ceiling where the others have a floor */
      panels.push({ ser, ylab: name + ', ' + (mm ? ul() : unit), unit: mm ? ul() : unit, dp: mm ? 2 : 0, limits: lv != null ? [figLim(lv, (over ? 'Upper limit ' : 'Lower limit ') + fmt(lv, mm ? 2 : 0) + (l.ok ? '' : ': not met'), !l.ok)] : [], bands: lv != null ? [over ? { y0: lv, y1: 1e9, cls: 'band-bad' } : { y0: -1e9, y1: lv, cls: 'band-bad' }] : [], rangeExtra: lv != null ? [{ y: [lv * (over ? 1.15 : .85)] }] : [], yfmt: (v, dp) => fmt(v, mm ? (dp === undefined ? 1 : dp) : 0) });
    });
    panels.legend = figLegHTML([{ cls: 'k1', name: 'Value' }, { cls: 'k2', dash: 'd1', name: 'Channel height (width panel)' }]);
    figPanels(body, 'fg-printability', G, panels, 'prn');
    const mark = pr && pr.within_limits;
    body.insertAdjacentHTML('beforeend', '<div class="figkv">' + kvi('Largest overhang', fmt(90 - pr.min_roof_deg, 0), 'deg at x ' + Lm(pr.min_roof_x_mm * 1e-3, 0) + ' ' + ul()) + kvi('Thinnest rib tip', Lm(pr.min_rib_tip, 2), ul()) + kvi('Smallest channel', Lm(pr.min_channel, 2), ul()) + kvi('Print direction', pr.build === 'nozzle_down' ? 'Nozzle down' : 'Nozzle up', '') + '</div>');
    return { sub: mark ? 'Every limit is met. Limits are the ones set for this design, sourced in the checks.' : 'A limit is not met: the shaded side of the panel.' }
  }
});

/* 4. roof angle histogram, weighted by the roof area */
figAdd({
  id: 'roof-hist', page: 'cooling', title: 'Overhang angle by area', wiki: 'fig-printability',
  draw(body, G) {
    const c = T1().circuits[0], s = c.sections, pr = c.printability, chk = (pr.checks || []).find(k => k.name === 'roof_min'), lim = 90 - (chk && chk.min != null ? chk.min : 35), n = s.x_mm.length, bins = Array(18).fill(0), w0 = 5, lo0 = 0;
    for (let i = 0; i < n; i++) { const dx = i === 0 ? s.x_mm[1] - s.x_mm[0] : i === n - 1 ? s.x_mm[n - 1] - s.x_mm[n - 2] : (s.x_mm[i + 1] - s.x_mm[i - 1]) / 2, a = 90 - s.roof_deg[i]; if (!isNum(a)) continue; const w = dx * s.width_mm[i] * s.n_channels[i], k = clamp(Math.ceil((a - lo0) / w0 - 1e-9) - 1, 0, 17);      /* an angle on a bin edge, such as the limit, counts below it */ bins[k] += w }
    const tot = bins.reduce((a, b) => a + b, 0), pc = bins.map(v => v / tot * 100), mx = Math.max(...pc) * 1.15;
    body.innerHTML = '<div class="chart" id="fg-roof-hist"></div>'; const W = body.clientWidth || 600, H = 230, ml = 58, mr = 12, mt = 24, mb = 40, bw = (W - ml - mr) / 18, Y = v => mt + (1 - v / mx) * (H - mt - mb);
    let svg = niceTicks(0, mx, 4).map(t => '<line class="grid" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(t) + '" y2="' + Y(t) + '"/><text x="' + (ml - 8) + '" y="' + (Y(t) + 4) + '" text-anchor="end">' + fmt(t, 0) + '</text>').join('') + '<text x="6" y="12">Share of roof area, %</text>';
    pc.forEach((v, i) => { const a0 = lo0 + i * w0, past = a0 >= lim; svg += '<rect class="' + (past ? 'bad-fill' : 'accent-fill') + '" x="' + (ml + i * bw + 2) + '" y="' + Y(v) + '" width="' + (bw - 4) + '" height="' + (H - mb - Y(v)) + '"><title>' + a0 + ' to ' + (a0 + w0) + ' deg: ' + fmt(v, 1) + ' % of the roof area</title></rect><text x="' + (ml + i * bw + bw / 2) + '" y="' + (H - mb + 16) + '" text-anchor="middle">' + a0 + '</text>' });
    const xl = ml + (lim - lo0) / w0 * bw; svg += '<line class="lim-bad" x1="' + xl + '" x2="' + xl + '" y1="' + mt + '" y2="' + (H - mb) + '"/><text class="hl t-err" x="' + (xl + 6) + '" y="' + (mt + 12) + '">Limit ' + fmt(lim, 0) + ' deg</text><text x="' + (W - mr) + '" y="' + (H - 6) + '" text-anchor="end">Overhang from vertical, deg (bins of 5)</text>';
    figCustom('fg-roof-hist', W, H, svg, () => ({ head: ['angle_from_deg', 'angle_to_deg', 'percent_of_roof_area'], rows: pc.map((v, i) => [lo0 + i * w0, lo0 + (i + 1) * w0, +v.toFixed(3)]) }));
    return { sub: 'Roof area taken as channel width x length along the axis x number of channels. ' + fmt(pc.filter((_, i) => lo0 + i * w0 >= lim).reduce((a, b) => a + b, 0), 1) + ' % lies over the limit.' }
  }
});

/* 5. three stations side by side */
figAdd({
  id: 'xs-strip', page: 'cooling', title: 'Three stations side by side', wiki: 'fig-xs-strip', need: [needC],
  draw(body, G) {
    const t = T1(), c = t.circuits[0], s = c.sections, L = FCL(), ci = engine.cfg.cooling[0], n = s.x_mm.length, ix = [0, s.x_mm.reduce((b, v, i) => Math.abs(v) < Math.abs(s.x_mm[b]) ? i : b, 0), n - 1];
    const W = body.clientWidth || 700, H = 300, col = (W - 20) / 3, st = engine.cfg.structures, co = st && st.closeout_thickness ? st.closeout_thickness * 1e3 : 1.0; let svg = '', rows = [];
    const top = Math.max(...ix.map(i => s.wall_mm[i] + s.height_mm[i] + co)), sc = Math.min(1.9 * (H - 110) / (2 * top) * 1, (col - 40) / (2 * Math.max(...ix.map(i => s.pitch_mm[i]))));
    ix.forEach((i, k) => {
      const w = s.width_mm[i], h = s.height_mm[i], tw = s.wall_mm[i], pitch = s.pitch_mm[i], H0 = tw + h + co, ox = 10 + k * col + (col - 2 * pitch * sc) / 2, oy = 64, X = v => ox + v * sc, Y = v => oy + (H0 - v) * sc;
      const out = chanOutline(w, h, ci.roof_gable_deg || 0, (ci.corner_fillet || 0) * 1e3, s.apex_mm ? [s.apex_mm[i], s.apex_y_mm[i]] : null), li = L.x_mm.reduce((b, v, j) => Math.abs(v - s.x_mm[i]) < Math.abs(L.x_mm[b] - s.x_mm[i]) ? j : b, 0);
      svg += '<g><title>x = ' + fmt(figXc(s.x_mm[i] * 1), 1) + ' ' + ul() + ': click to move the station here</title><rect class="ribfill" x="' + X(0) + '" y="' + Y(H0) + '" width="' + (2 * pitch * sc) + '" height="' + (H0 * sc) + '"/>';
      if (out) for (let r = 0; r < 2; r++) svg += '<path class="chanfill" d="' + out.map((p, j) => (j ? 'L' : 'M') + X(p[0] + r * pitch).toFixed(1) + ' ' + Y(tw + p[1]).toFixed(1)).join('') + 'Z"/>';
      svg += '<text x="' + (ox + pitch * sc) + '" y="22" text-anchor="middle" class="strong">' + (k === 0 ? 'Injector end' : k === 1 ? 'Throat' : 'Exit end') + '</text><text x="' + (ox + pitch * sc) + '" y="40" text-anchor="middle">x ' + fmt(figXc(s.x_mm[i]), 0) + ' ' + ul() + ', ' + fmt(KIND.Lmm.to(w * 1e-3), 2) + ' x ' + fmt(KIND.Lmm.to(h * 1e-3), 2) + ' ' + ul() + '</text>';
      const yy = oy + H0 * sc + 18; svg += '<text x="' + (ox + pitch * sc) + '" y="' + yy + '" text-anchor="middle" class="strong">Hot wall ' + LS(L.T_wg[li]) + '</text><text x="' + (ox + pitch * sc) + '" y="' + (yy + 17) + '" text-anchor="middle">Coolant-side wall ' + LS(L.T_wc[li]) + '</text><text x="' + (ox + pitch * sc) + '" y="' + (yy + 34) + '" text-anchor="middle">Coolant ' + LS(L.T_b[li]) + '</text><text x="' + (ox + pitch * sc) + '" y="' + (Y(0) - 6 + 0) + '" text-anchor="middle" class="cap" style="display:none"></text></g>';
      rows.push([s.x_mm[i], w, h, tw, pitch, s.roof_deg[i], L.T_wg[li], L.T_wc[li], L.T_b[li]])
    });
    body.innerHTML = '<div class="chart" id="fg-xs-strip"></div>'; figCustom('fg-xs-strip', W, H, svg, () => ({ head: ['x_mm', 'width_mm', 'height_mm', 'liner_mm', 'pitch_mm', 'roof_deg_from_horizontal', 'T_hot_wall_K', 'T_coolant_wall_K', 'T_coolant_K'], rows }));
    $('fg-xs-strip').querySelectorAll('g').forEach((g, k) => { g.style.cursor = 'pointer'; g.onclick = () => setStation(s.x_mm[ix[k]]) });
    return { sub: 'Channel shape from the section table (two channels and the rib between), temperatures from the march. The 2-D field is on Heatmaps.' }
  }
});

/* 6. cooling sweep, 7. heat-load cases (run on request: each point is a full march) */
const SWV = {
  n_channels: ['Number of channels', '', c => [-3, -2, -1, 0, 1, 2, 3].map(d => c + d).filter(v => v >= 3), v => v, v => v],
  helix: ['Channel angle', 'deg', c => [-15, -10, -5, 0, 5, 10, 14], v => v, v => v],
  width: ['Channel width at the throat', 'mm', c => [.7, .85, 1, 1.15, 1.3, 1.5, 1.8], v => v, v => v],
  height: ['Channel height at the throat', 'mm', c => [.7, .85, 1, 1.15, 1.3, 1.5, 1.8], v => v, v => v],
  wall: ['Liner thickness at the throat', 'mm', c => [.6, .8, 1, 1.2, 1.4, 1.7, 2], v => v, v => v],
  roughness: ['Surface roughness Ra', 'µm', c => [0, 3e-6, 6e-6, 10e-6, 15e-6, 20e-6, 30e-6], v => v, v => v],
  p_in: ['Coolant inlet pressure', 'bar', c => [.8, .9, 1, 1.1, 1.2, 1.3].map(f => c * f), v => v, v => v],
  flow_fraction: ['Share of the fuel through the jacket', '', c => [.6, .7, .8, .9, 1], v => v, v => v]
};
const swX = (var_, v) => { const c = engine.cfg.cooling[0]; if (var_ === 'width' || var_ === 'height' || var_ === 'wall') return KIND.Lmm.to(c[var_].throat * v); if (var_ === 'roughness') return v * 1e6; if (var_ === 'p_in') return KIND.P.to(v); return v };
const swUnit = var_ => var_ === 'width' || var_ === 'height' || var_ === 'wall' ? ul() : var_ === 'p_in' ? upr() : SWV[var_][1];
const swCurX = (var_, d) => var_ === 'width' || var_ === 'height' || var_ === 'wall' ? swX(var_, 1) : var_ === 'roughness' ? d.current * 1e6 : var_ === 'p_in' ? KIND.P.to(d.current) : d.current;
const swVals = var_ => { const c = engine.cfg.cooling[0], cur = var_ === 'n_channels' ? c.n_channels : var_ === 'roughness' ? 0 : var_ === 'p_in' ? ((T2() && T2().circuits[0].p_in) || c.p_in) : c.flow_fraction; return SWV[var_][2](cur) };
FIG.sw = { var: 'wall', view: 'peak' };
figAdd({
  id: 'cool-sweep', page: 'cooling', sigx: () => ((TK.fig_sweep || {}).dkey || '') + ((TK.fig_sweep || {}).busy ? 'b' : '') + ((TK.fig_sweep || {}).err || ''),  title: 'Cooling sweep: which input buys margin', wiki: 'fig-cool-sweep',
  ctl: () => '<select class="cmenu" id="fgSwVar" aria-label="Input to vary">' + Object.entries(SWV).map(([k, v]) => '<option value="' + k + '"' + (k === FIG.sw.var ? ' selected' : '') + '>' + v[0] + '</option>').join('') + '</select>' + segHTML('fgsv', [['peak', 'Peak wall and drop'], ['along', 'Wall along x'], ['trade', 'Trade path']], FIG.sw.view) + '<button class="btn sm prom" id="fgSwRun">Run sweep</button>',
  draw(body, G) {
    const t = TK.fig_sweep, d = t && t.data && t.data.var === FIG.sw.var ? t.data : (t && t.data), busy = t && t.busy;
    if (!d) { body.innerHTML = busy ? tkBanner('fig_sweep') : (t && t.err ? tkBanner('fig_sweep') : '<div class="empty">' + IC.info + '<span>Choose an input and press Run sweep. Each point is a full cooling march, about 2 seconds.</span></div>'); return { sub: '' } }
    const stale = tkStale('fig_sweep'); body.classList.toggle('busy', stale);
    const ok = d.points.filter(p => !p.error), xs = ok.map(p => swX(d.var, p.v)), cx = swCurX(d.var, d), view = FIG.sw.view, un = swUnit(d.var), xl = d.label + (un ? ', ' + un : ''), lims = (T2().limits || []).filter(l => l.unit === 'K' && l.max != null);
    const xf = v => fmt(v, d.var === 'flow_fraction' || d.var === 'width' || d.var === 'height' || d.var === 'wall' ? 2 : d.var === 'helix' || d.var === 'p_in' || d.var === 'roughness' ? 0 : 0), err = d.points.filter(p => p.error);
    const note = err.length ? '<p class="cap">' + err.length + ' of ' + d.points.length + ' points did not solve (' + esc(err[0].error) + ').</p>' : '';
    if (!ok.length) { body.innerHTML = '<div class="alert err block">' + ic('err') + '<span>No point solved. ' + esc(err[0] ? err[0].error : '') + '</span></div>'; return { sub: '' } }
    const csv = () => ({ head: [d.label + ' (' + un + ')', 'peak_hot_wall_K', 'jacket_drop_bar', 'coolant_outlet_K', 'inlet_pressure_bar', 'min_CHF_margin'], rows: ok.map((p, i) => [xs[i], p.T_wg_max, p.dp_bar, p.T_out, p.p_in_bar, p.chf_margin_min]) });
    const mk = (y, cls) => ({ x: cx, y, cls: 'k5', label: 'This design', tcls: 'k5', sel: 1 });
    if (view === 'peak') {
      const yT = ok.map(p => kT(p.T_wg_max)), yD = ok.map(p => kBar(p.dp_bar)), cur = ok.find(p => Math.abs(swX(d.var, p.v) - cx) < 1e-6 * Math.max(1, Math.abs(cx)));
      body.innerHTML = '<div class="chart fgp" id="fg-cool-sweep-0"></div><div class="chart fgp" id="fg-cool-sweep-1"></div>' + note;
      const base = o => Object.assign({ aspect: .22, minH: 150, maxH: 210, xlo: Math.min(...xs), xhi: Math.max(...xs), group: 'sw', station: 0, onclick: null, xfmt: xf, mb: 14, csv }, o);
      const rT = figRange([{ y: yT }].concat(lims.filter(l => l.max < Math.max(...ok.map(p => p.T_wg_max)) * 1.2).map(l => ({ y: [kT(l.max)] }))), .15);
      chartCore('fg-cool-sweep-0', base({ series: [{ x: xs, y: yT, cls: 'k1', w: 'thick', label: 'Peak hot wall' }], marks: xs.map((x, i) => ({ x, y: yT[i], cls: 'k1' })).concat(cur ? [{ x: cx, y: kT(cur.T_wg_max), cls: 'k5', sel: 1, label: 'This design', tcls: 'k5' }] : []), lo: rT[0], hi: rT[1], ylab: 'Peak hot wall, ' + ut(), yfmt: v => fmt(v, 0), limits: lims.map(l => figLim(kT(l.max), (l.name === 'T_wg_melt' ? 'Melting ' : 'Strength data end ') + LS(l.max), l.name === 'T_wg_melt')), tip: x => '<b>' + xl + ' ' + xf(x) + '</b>' + tipRow('k1', 'Peak hot wall', fmt(lerpArr(xs, yT, x), 0) + ' ' + ut()) + tipRow('k2', 'Jacket drop', fmt(lerpArr(xs, yD, x), 1) + ' ' + upr()) }));
      const rD = figRange([{ y: yD }], .15);
      chartCore('fg-cool-sweep-1', base({ series: [{ x: xs, y: yD, cls: 'k2', w: 'thick', label: 'Jacket drop' }], marks: xs.map((x, i) => ({ x, y: yD[i], cls: 'k2' })).concat(cur ? [{ x: cx, y: kBar(cur.dp_bar), cls: 'k5', sel: 1 }] : []), lo: rD[0], hi: rD[1], ylab: 'Jacket drop, ' + upr(), xlab: xl, mb: 52, yfmt: (v, dp) => fmt(v, dp === undefined ? 1 : dp), tip: x => '<b>' + xl + ' ' + xf(x) + '</b>' + tipRow('k2', 'Jacket drop', fmt(lerpArr(xs, yD, x), 1) + ' ' + upr()) }))
    } else if (view === 'along') {
      const ser = ok.map((p, i) => ({ x: p.x_mm.map(figXc), y: nz(p.T_wg_x).map(kT), cls: figQ(i, ok.length), w: Math.abs(swX(d.var, p.v) - cx) < 1e-6 * Math.max(1, Math.abs(cx)) ? 'thick' : '', label: xf(xs[i]) + ' ' + un, endLabel: 1, endOut: 1, name: xf(xs[i]) + (un ? ' ' + un : '') })), r = figRange(ser, .06);
      body.innerHTML = '<div class="chart" id="fg-cool-sweep"></div>' + '<div class="chips figleg"><span class="cap">' + esc(d.label) + ' (light to dark, low to high, thick = this design):</span>' + ser.map(s => '<span class="chipb leg"><span class="swl ' + s.cls + '"></span>' + s.name + '</span>').join('') + '</div>' + note;
      chartCore('fg-cool-sweep', figBase(G, { aspect: .34, maxH: 320, series: ser, lo: Math.floor(r[0] / 50) * 50, hi: r[1], ylab: 'Hot-wall temperature, ' + ut(), yfmt: v => fmt(v, 0), mr: 84, limits: lims.map(l => figLim(kT(l.max), (l.name === 'T_wg_melt' ? 'Melting ' : 'Strength data end ') + LS(l.max), l.name === 'T_wg_melt')), tip: figTip(G, ser, ut(), 0), csv: () => ({ head: [xl, 'x, ' + ul(), 'hot_wall_K'], rows: ok.flatMap((p, i) => p.x_mm.map((x, j) => [xs[i], x, p.T_wg_x[j]])) }) }))
    } else {
      const px = ok.map(p => kBar(p.dp_bar)), py = ok.map(p => kT(p.T_wg_max)), r = figRange([{ y: py }], .12), rx = figRange([{ y: px }], .12);
      body.innerHTML = '<div class="chart" id="fg-cool-sweep"></div>' + note;
      chartCore('fg-cool-sweep', { aspect: .4, minH: 240, maxH: 330, xlo: rx[0], xhi: rx[1], lo: r[0], hi: r[1], series: [{ x: px, y: py, cls: 'k3', label: '', nodot: 1 }], marks: ok.map((p, i) => ({ x: px[i], y: py[i], cls: Math.abs(swX(d.var, p.v) - cx) < 1e-6 * Math.max(1, Math.abs(cx)) ? 'k5' : 'k1', sel: Math.abs(swX(d.var, p.v) - cx) < 1e-6 * Math.max(1, Math.abs(cx)), label: xf(xs[i]) + (un ? ' ' + un : ''), dx: 8 })), xlab: 'Jacket drop, ' + upr(), ylab: 'Peak hot wall, ' + ut(), xfmt: (v, dp) => fmt(v, dp === undefined ? 1 : dp), yfmt: v => fmt(v, 0), limits: lims.map(l => figLim(kT(l.max), (l.name === 'T_wg_melt' ? 'Melting ' : 'Strength data end ') + LS(l.max), l.name === 'T_wg_melt')), csv, tip: x => '<b>' + fmt(x, 1) + ' ' + upr() + '</b>' })
    }
    return { sub: d.label + ' varied alone. Every point is a full march of this design. What-if on the model. No uncertainty band.' }
  }
});
SEG.fgsv = v => { FIG.sw.view = v; const P = PAGES[S.page]; P && P.redraw && P.redraw(); syncSegs() };
document.addEventListener('change', e => { if (e.target.id === 'fgSwVar') { FIG.sw.var = e.target.value; const P = PAGES[S.page]; P && P.redraw && P.redraw() } });
document.addEventListener('click', e => {
  if (e.target.closest('#fgSwRun')) { const v = FIG.sw.var; runT('fig_sweep', { var: v, values: swVals(v) }) }
  if (e.target.closest('#fgCaseRun')) runT('fig_cases', {})
});
figAdd({
  id: 'heat-cases', page: 'cooling', sigx: () => ((TK.fig_cases || {}).dkey || '') + ((TK.fig_cases || {}).busy ? 'b' : '') + ((TK.fig_cases || {}).err || ''),  title: 'Hot wall under every heat-load basis', wiki: 'fig-heat-cases',
  ctl: () => '<button class="btn sm prom" id="fgCaseRun">Run all cases</button>',
  draw(body, G) {
    const t = TK.fig_cases, d = t && t.data; if (!d) { body.innerHTML = t && (t.busy || t.err) ? tkBanner('fig_cases') : '<div class="empty">' + IC.info + '<span>Press Run all cases: a cooling march of this design under each held heat-load basis.</span></div>'; return { sub: '' } }
    body.classList.toggle('busy', tkStale('fig_cases')); const cases = d.cases.filter(c => !c.error), lims = (T2().limits || []).filter(l => l.unit === 'K' && l.max != null);
    const ser = cases.map((c, i) => ({ x: c.x_mm.map(figXc), y: c.T_wg.map(kT), cls: FIGK[i % FIGK.length], dash: THEME.dashes[Math.floor(i / FIGK.length) % THEME.dashes.length], w: c.current ? 'thick' : '', name: c.label + (c.current ? ' (this design)' : ''), label: c.label })), r = figRange(ser, .05);
    body.innerHTML = '<div class="chart" id="fg-heat-cases"></div>' + figLegHTML(ser) + (d.cases.some(c => c.error) ? '<p class="cap">' + d.cases.filter(c => c.error).length + ' cases did not solve.</p>' : '');
    chartCore('fg-heat-cases', figBase(G, { aspect: .34, maxH: 330, series: ser, lo: Math.floor(r[0] / 50) * 50, hi: r[1], ylab: 'Hot-wall temperature, ' + ut(), yfmt: v => fmt(v, 0), limits: lims.filter(l => kT(l.max) < r[1]).map(l => figLim(kT(l.max), (l.name === 'T_wg_melt' ? 'Melting ' : 'Strength data end ') + LS(l.max), l.name === 'T_wg_melt')), tip: figTip(G, ser, ut(), 0), csv: () => ({ head: ['case', 'basis', 'x, ' + ul(), 'hot_wall_K'], rows: cases.flatMap(c => c.x_mm.map((x, j) => [c.label, c.basis, x, c.T_wg[j]])) }) }));
    return { sub: 'Peak hot wall ' + LS(Math.min(...cases.map(c => c.T_wg_max))) + ' to ' + LS(Math.max(...cases.map(c => c.T_wg_max))) + ' across ' + cases.length + ' bases. One curve per basis.' }
  }
});

/* ================= RESULTS > CHARTS ================= */
figAdd({
  id: 'stacked', page: 'charts', title: 'Cause and effect along the engine', wiki: 'fig-stacked',
  draw(body, G) {
    const legs = legsSorted(), L = legs[0]; if (!L) return; const x = L.x.map(figXc), ser = k => nz(L[k]);
    const panels = [
      { ser: [{ x, y: ser('T_wg').map(kT), cls: 'k1', w: 'thick', name: 'Hot wall' }, { x, y: ser('T_wc').map(kT), cls: 'k3', name: 'Coolant-side wall' }, { x, y: ser('T_b').map(kT), cls: 'k2', dash: 'd1', name: 'Coolant' }], ylab: 'Temperature, ' + ut(), unit: ut(), dp: 0, yfmt: v => fmt(v, 0) },
      { ser: [{ x, y: ser('q'), cls: 'k1', w: 'thick', name: 'Heat flux' }], ylab: 'Heat flux, MW/m²', unit: 'MW/m²', dp: 1, lo: 0, hi: Math.max(...ser('q').filter(isNum)) * 1.08, yfmt: v => fmt(v, 0) },
      { ser: [{ x, y: ser('p').map(kBar), cls: 'k2', w: 'thick', name: 'Coolant pressure' }], ylab: 'Coolant pressure, ' + upr(), unit: upr(), dp: 1, yfmt: (v, dp) => fmt(v, dp === undefined ? 0 : dp) },
      { ser: [{ x, y: ser('u'), cls: 'k3', w: 'thick', name: 'Coolant speed' }], ylab: 'Coolant speed, m/s', unit: 'm/s', dp: 1, lo: 0, hi: Math.max(...ser('u').filter(isNum)) * 1.08, yfmt: v => fmt(v, 0) }];
    if (engine.cfg.structures) autoTask('fig_stress', {}, true); const sd = FST(); if (sd && engine.cfg.structures) { const sx = sd.stations.x_mm.map(figXc); panels.push({ ser: [{ x: sx, y: nz(sd.stations.sf_yield), cls: 'k4', w: 'thick', name: 'Yield safety factor' }], ylab: 'Yield safety factor', unit: '', dp: 2, lo: 0, hi: Math.max(1.5, ...nz(sd.stations.sf_yield).filter(isNum)) * 1.05, limits: [figLim(1, 'Factor 1', false)], bands: [{ y0: 0, y1: 1, cls: 'band-warn' }], yfmt: v => fmt(v, 1) }) }
    panels.legend = figLegHTML(panels[0].ser);
    figPanels(body, 'fg-stacked', G, panels, 'stk');
    return { sub: 'One cursor across all panels: move along any of them. Click to set the station.' }
  }
});
figAdd({
  id: 'gas-side', page: 'charts', title: 'Gas side along the engine', wiki: 'fig-gas-side', need: [needC],
  draw(body, G) {
    const d = FC(), L = d.legs[0], x = nz(L.x_mm).map(figXc), nzl = d.nozzle, nx = nzl.x_mm.map(figXc);
    const panels = [{ ser: [{ x, y: nz(L.h_g), cls: 'k1', w: 'thick', name: 'Effective gas-side coefficient' }], ylab: 'Gas-side coefficient, W/(m² K)', unit: 'W/(m² K)', dp: 0, lo: 0, hi: Math.max(...nz(L.h_g).filter(isNum)) * 1.08, yfmt: v => fmt(v, 0) },
      { ser: [{ x, y: nz(L.mach), cls: 'k2', w: 'thick', name: 'Mach number' }], ylab: 'Mach number', unit: '', dp: 2, lo: 0, hi: Math.max(...nz(L.mach).filter(isNum)) * 1.08, yfmt: v => fmt(v, 1) },
      { ser: [{ x: nx, y: nz(nzl.p_wall_bar).map(kBar), cls: 'k3', w: 'thick', name: 'Wall static pressure' }], ylab: 'Wall pressure, ' + upr(), unit: upr(), dp: 1, yfmt: (v, dp) => fmt(v, dp === undefined ? 0 : dp) }];
    panels.legend = ''; figPanels(body, 'fg-gas-side', G, panels, 'gas');
    return { sub: 'Driving temperature ' + LS(d.T0) + '. Coefficient = wall heat flux over (driving temperature minus hot wall), so it includes film and silica. Mach and pressure: 1-D isentropic.' }
  }
});
figAdd({
  id: 'heat-split', page: 'charts', title: 'Heat flux: convective and radiative', wiki: 'fig-heat-split', need: [needC],
  draw(body, G) {
    const d = FC(), L = d.legs[0], x = nz(L.x_mm).map(figXc), cum = nz(L.Q_cum_kW);
    const panels = [{ ser: [{ x, y: nz(L.q_total), cls: 'k1', w: 'thick', name: 'Total' }, { x, y: nz(L.q_conv), cls: 'k2', dash: 'd1', name: 'Convective' }, { x, y: nz(L.q_rad), cls: 'k3', dash: 'd2', name: 'Radiative' }], ylab: 'Heat flux, MW/m²', unit: 'MW/m²', dp: 2, lo: 0, hi: Math.max(...nz(L.q_total).filter(isNum)) * 1.08, yfmt: v => fmt(v, 0) },
      { ser: [{ x, y: cum, cls: 'k4', w: 'thick', name: 'Heat absorbed by the coolant so far' }], ylab: 'Heat absorbed, kW', unit: 'kW', dp: 0, lo: 0, hi: Math.max(...cum.filter(isNum)) * 1.08, yfmt: v => fmt(v, 0) }];
    panels.legend = figLegHTML(panels[0].ser.concat(panels[1].ser)); figPanels(body, 'fg-heat-split', G, panels, 'hs');
    const maxQ = Math.max(...cum.filter(isNum));
    return { sub: (d.radiation ? 'Radiation is on. ' : 'Radiation is off: the radiative curve is zero. ') + 'Coolant heat at the outlet end ' + fmt(maxQ, 0) + ' kW. The jacket heat is ' + fmt(d.Q_total_kW, 0) + ' kW (' + fmt((maxQ / d.Q_total_kW - 1) * 100, 1) + ' % apart).' }
  }
});
figAdd({
  id: 'jacket-flow', page: 'charts', title: 'Flow in the jacket', wiki: 'fig-jacket-flow', need: [needC],
  draw(body, G) {
    const d = FC(), L = d.legs[0], x = nz(L.x_mm).map(figXc);
    const one = (k, name, cls, unit, dp, zero) => ({ ser: [{ x, y: nz(L[k]), cls, w: 'thick', name }], ylab: unit ? name + ', ' + unit : name, unit, dp, lo: zero ? 0 : undefined, hi: zero ? Math.max(...nz(L[k]).filter(isNum)) * 1.08 : undefined, yfmt: (v, d_) => fmt(v, d_ === undefined ? dig(v) : d_) });
    const panels = [one('Re', 'Reynolds number', 'k2', '', 0, 1), one('Nu', 'Nusselt number', 'k1', '', 0, 1), one('eta_fin', 'Fin efficiency', 'k3', '', 2, 1), one('dp_cum_bar', 'Pressure lost so far', 'k4', upr(), 1, 1)];
    panels[3].ser[0].y = panels[3].ser[0].y.map(kBar); panels[3].hi = Math.max(...panels[3].ser[0].y.filter(isNum)) * 1.08; panels.legend = '';
    figPanels(body, 'fg-jacket-flow', G, panels, 'jf');
    return { sub: 'Flow runs ' + (engine.cfg.cooling[0].direction === 'counter' ? 'right to left' : 'left to right') + '. Jacket drop ' + kd('P', T2().circuits[0].dp, 1) + ' ' + upr() + ' plus ' + fmt(kBar(d.dp_manifold_bar), 2) + ' ' + upr() + ' in the manifolds. Hydraulic diameter ' + fmt(KIND.Lmm.to(L.Dh_mm[0] * 1e-3), 2) + ' ' + ul() + '.' }
  }
});
FIG.pp = { q: 'cp' };
const PPQ = { cp: ['Specific heat', 'J/(kg K)', 0], rho: ['Density', 'kg/m³', 0], k: ['Conductivity', 'W/(m K)', 3], mu: ['Viscosity', 'mPa s', 2] };
figAdd({
  id: 'coolant-props', page: 'charts', title: 'Where the coolant sits on its property curve', wiki: 'fig-coolant-props', need: [needC],
  ctl: () => segHTML('fpq', Object.entries(PPQ).map(([k, v]) => [k, v[0]]), FIG.pp.q),
  draw(body, G) {
    const d = FC(), L = d.legs[0], pr = d.props, q = FIG.pp.q, f = q === 'mu' ? v => v * 1e3 : v => v, xT = pr.T.map(kT), y = pr[q].map(f), rg = d.ranges, lo = Math.min(...nz(L.T_b)), hi = Math.max(...nz(L.T_b)), wlo = Math.min(...nz(L.T_wc)), whi = Math.max(...nz(L.T_wc));
    const vl = []; if (d.coolant === 'IPA') { if (q === 'k') vl.push({ x: kT(rg.k_K[1]), label: 'Conductivity checked to ' + LS(rg.k_K[1]), cls: 'k1' }); if (q === 'mu') vl.push({ x: kT(rg.mu_K[1]), label: 'Viscosity checked to ' + LS(rg.mu_K[1]), cls: 'k1' }); vl.push({ x: kT(rg.eos_K[1]), label: 'Equation of state to ' + LS(rg.eos_K[1]), cls: 'k3' }) }
    const tpc = L.T_pc.find(isNum); if (tpc) vl.push({ x: kT(tpc), label: 'Pseudo-critical', cls: 'k2' });
    body.innerHTML = '<div class="chart" id="fg-coolant-props"></div><div class="chips figleg"><span class="chipb leg"><span class="swl k2 band"></span>Bulk coolant range</span><span class="chipb leg"><span class="swl k1 band"></span>Wall-side range</span></div>';
    const r = figRange([{ y }], .08);
    chartCore('fg-coolant-props', { aspect: .36, minH: 220, maxH: 320, xlo: xT[0], xhi: xT[xT.length - 1], lo: q === 'mu' || q === 'k' || q === 'rho' ? Math.min(0, r[0]) : 0, hi: r[1], series: [{ x: xT, y, cls: 'k3', w: 'thick', label: PPQ[q][0] }], vlines: vl,
      extra: c => '<rect class="band-ok" x="' + c.X(kT(lo)) + '" y="' + c.mt + '" width="' + Math.max(2, c.X(kT(hi)) - c.X(kT(lo))) + '" height="' + (c.end - c.mt) + '"/><rect class="band-warn" x="' + c.X(kT(wlo)) + '" y="' + c.mt + '" width="' + Math.max(2, c.X(kT(whi)) - c.X(kT(wlo))) + '" height="' + (c.end - c.mt) + '"/>',
      xlab: 'Temperature, ' + ut(), ylab: PPQ[q][0] + ', ' + PPQ[q][1], xfmt: v => fmt(v, 0), yfmt: (v, dp) => fmt(v, dp === undefined ? PPQ[q][2] : Math.max(dp, PPQ[q][2])), tip: xx => '<b>' + fmt(xx, 0) + ' ' + ut() + '</b>' + tipRow('k3', PPQ[q][0], fmt(lerpArr(xT, y, xx), PPQ[q][2]) + ' ' + PPQ[q][1]), csv: () => ({ head: ['T, ' + ut(), 'cp_J_kgK', 'rho_kg_m3', 'k_W_mK', 'mu_Pa_s'], rows: pr.T.map((T_, i) => [kT(T_), pr.cp[i], pr.rho[i], pr.k[i], pr.mu[i]]) }) });
    return { sub: 'At the mean jacket pressure ' + fmt(kBar(pr.p_bar), 0) + ' ' + upr() + '. Shaded: the bulk coolant and the wall-side range met along the jacket. Lines mark where the property data stop being checked.' }
  }
});
SEG.fpq = v => { FIG.pp.q = v; const P = PAGES[S.page]; P && P.redraw && P.redraw(); syncSegs() };

/* imported curves: a CSV (x in the display length unit, then one value column) drawn dashed over the model, labelled by its file name */
FIG.imp = { name: '', x: null, y: null, q: 'T_wg' };
const IMQ = { T_wg: ['Hot wall', 'T'], T_wc: ['Coolant-side wall', 'T'], T_b: ['Coolant', 'T'], q: ['Heat flux, MW/m²', ''], p: ['Coolant pressure', 'P'] };
figAdd({
  id: 'import-overlay', page: 'charts', title: 'Compare with a curve from another tool', wiki: 'fig-import-overlay',
  ctl: () => segHTML('fimq', Object.entries(IMQ).map(([k, v]) => [k, v[0]]), FIG.imp.q) + '<label class="btn sm" for="fimFile">Load CSV</label><input type="file" id="fimFile" accept=".csv,.txt" hidden>' + '<button class="btn sm gh" id="fimClr">Clear</button>',
  draw(body, G) {
    const L = legsSorted()[0], q = FIG.imp.q, kk = IMQ[q][1], cv = v => kk === 'T' ? kT(v) : kk === 'P' ? kBar(v) : v, x = L.x.map(figXc), y = L[q].map(cv), ser = [{ x, y, cls: 'k1', w: 'thick', name: 'This design' }];
    if (FIG.imp.x) ser.push({ x: FIG.imp.x, y: FIG.imp.y, cls: 'k2', dash: 'd1', name: FIG.imp.name });
    const r = figRange(ser, .08), u = kk === 'T' ? ut() : kk === 'P' ? upr() : 'MW/m²';
    body.innerHTML = '<div class="chart" id="fg-import-overlay"></div>' + figLegHTML(ser) + (FIG.imp.x ? '' : '<p class="cap">No file loaded. Two columns: x in ' + esc(ul()) + ' and the value in ' + esc(u) + ' (header row allowed). The curve is drawn unscaled.</p>');
    chartCore('fg-import-overlay', figBase(G, { aspect: .34, maxH: 320, series: ser.map(s => ({ x: s.x, y: s.y, cls: s.cls, dash: s.dash, w: s.w, label: s.name })), lo: r[0], hi: r[1], ylab: IMQ[q][0] + (kk === 'T' || kk === 'P' ? ', ' + u : ''), yfmt: (v, dp) => fmt(v, dp === undefined ? dig(v) : dp), tip: figTip(G, ser, u), csv: figCsvXY(G, ser) }));
    return { sub: FIG.imp.x ? FIG.imp.name + ': ' + FIG.imp.x.length + ' points.' : '' }
  }
});
SEG.fimq = v => { FIG.imp.q = v; const P = PAGES[S.page]; P && P.redraw && P.redraw(); syncSegs() };
document.addEventListener('change', e => {
  if (e.target.id !== 'fimFile' || !e.target.files[0]) return; const f = e.target.files[0], rd = new FileReader();
  rd.onload = () => { const rows = String(rd.result).split(/\r?\n/).map(l => l.split(/[,;\t]+/).map(num)).filter(r => r.length >= 2 && isNum(r[0]) && isNum(r[1])); if (rows.length < 2) { log('err', 'The file has no two numeric columns'); return } rows.sort((a, b) => a[0] - b[0]); FIG.imp.name = f.name.replace(/\.[^.]+$/, ''); FIG.imp.x = rows.map(r => r[0]); FIG.imp.y = rows.map(r => r[1]); const P = PAGES[S.page]; P && P.redraw && P.redraw() };
  rd.readAsText(f); e.target.value = ''
});
document.addEventListener('click', e => { if (e.target.closest('#fimClr')) { FIG.imp.x = FIG.imp.y = null; const P = PAGES[S.page]; P && P.redraw && P.redraw() } });

/* ================= DESIGN > STRUCTURES ================= */
figAdd({
  id: 'stress-allow', page: 'struct', title: 'Stress against what the metal can take', wiki: 'fig-stress-allow', need: [needS], when: () => !!engine.cfg.structures,
  draw(body, G) {
    const st = FST().stations, x = st.x_mm.map(figXc), ser = [{ x, y: nz(st.vm_hot), cls: 'k1', w: 'thick', name: 'Hot-face von Mises' }, { x, y: nz(st.sy_hot), cls: 'k3', name: 'Yield at the wall temperature' }, { x, y: nz(st.sigma_th), cls: 'k2', dash: 'd1', name: 'Thermal gradient' }, { x, y: nz(st.sigma_p), cls: 'k4', dash: 'd2', name: 'Pressure hoop' }];
    if (st.sigma_mis.some(v => isNum(v) && v !== 0)) ser.push({ x, y: nz(st.sigma_mis).map(Math.abs), cls: 'k5', dash: 'd3', name: 'Closeout mismatch (size)' });
    body.innerHTML = '<div class="chart" id="fg-stress-allow"></div>' + figLegHTML(ser); const r = figRange(ser, .06);
    chartCore('fg-stress-allow', figBase(G, { aspect: .36, maxH: 340, series: ser.map(s => ({ x: s.x, y: s.y, cls: s.cls, dash: s.dash, w: s.w, label: s.name })), lo: 0, hi: r[1], ylab: 'Stress, MPa', yfmt: v => fmt(v, 0), vlines: [{ x: 0, label: 'Throat', cls: 'kn' }], tip: figTip(G, ser, 'MPa', 0), csv: () => ({ head: ['x_mm', 'T_hot_wall_K', 'von_Mises_hot_MPa', 'yield_MPa', 'thermal_MPa', 'pressure_hoop_MPa', 'closeout_mismatch_MPa'], rows: st.x_mm.map((v, i) => [v, st.T_wg[i], st.vm_hot[i], st.sy_hot[i], st.sigma_th[i], st.sigma_p[i], st.sigma_mis[i]]) }) }));
    return { sub: 'Elastic screen at the hot face. Where the stress lies above the yield line the hot face yields every fire. Yield is the held value at the local temperature.' }
  }
});
const BREEB = { elastic: x => 1 - x, shake: x => x <= .5 ? 2 : null, ratchet: x => x <= .5 ? 1 / x : 4 * (1 - x) };
figAdd({
  id: 'bree', page: 'struct', title: 'Bree diagram: does each station shake down?', wiki: 'fig-bree', need: [needS], when: () => !!engine.cfg.structures,
  draw(body, G) {
    const d = FST(), st = d.stations, pts = st.x_mm.map((xm, i) => ({ xm, X: st.bree_X[i], Y: st.bree_Y[i], T: st.T_wg[i] })).filter(p => isNum(p.X) && isNum(p.Y)), W = body.clientWidth || 600, H = Math.round(clamp(W * .62, 300, 440)), ml = 56, mr = 16, mt = 14, mb = 44;
    const xm_ = Math.max(...pts.map(p => p.X)) > .5 ? 1.1 : .62, ym_ = clamp(Math.ceil(Math.max(...pts.map(p => p.Y), 2.4) * 1.05), 3, 12), X = v => ml + v / xm_ * (W - ml - mr), Y = v => mt + (1 - v / ym_) * (H - mt - mb), n = pts.length;
    body.innerHTML = '<div class="chart" id="fg-bree"></div><div class="chips figleg"><span class="cap">Station position, injector end to exit (light to dark)</span><span class="chipb leg"><span class="swl q0"></span></span><span class="chipb leg"><span class="swl q6"></span></span><span class="chipb leg"><span class="swl k5"></span>Throat</span></div>';
    const path = f => { let s = ''; for (let i = 0; i <= 110; i++) { const v = i / 100, y = f(v); if (y == null || y > ym_) { if (y != null && y > ym_) s += (s ? 'L' : 'M') + X(v) + ' ' + Y(ym_); continue } s += (s ? 'L' : 'M') + X(v).toFixed(1) + ' ' + Y(y).toFixed(1) } return s };
    let svg = [0, 1, 2, 3, 4, 5, 6, 8, 10, 12].filter(v => v <= ym_).map(v => '<line class="grid" x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(v) + '" y2="' + Y(v) + '"/><text x="' + (ml - 8) + '" y="' + (Y(v) + 4) + '" text-anchor="end">' + v + '</text>').join('') + [0, .25, .5, .75, 1].filter(v => v <= xm_).map(v => '<line class="grid v" x1="' + X(v) + '" x2="' + X(v) + '" y1="' + mt + '" y2="' + (H - mb) + '"/><text x="' + X(v) + '" y="' + (H - mb + 18) + '" text-anchor="middle">' + v + '</text>').join('');
    let rc = ''; for (let v = 1 / ym_; v <= .5001; v += .005) rc += (rc ? 'L' : 'M') + X(v).toFixed(1) + ' ' + Y(Math.min(1 / v, ym_)).toFixed(1);
    svg += '<clipPath id="brc"><rect x="' + ml + '" y="' + mt + '" width="' + (W - ml - mr) + '" height="' + (H - mt - mb) + '"/></clipPath><g clip-path="url(#brc)"><path class="band-ok-p" d="M' + X(0) + ' ' + Y(0) + 'L' + X(1) + ' ' + Y(0) + 'L' + X(0) + ' ' + Y(1) + 'Z"/><path class="ln k3" d="M' + X(0) + ' ' + Y(1) + 'L' + X(1) + ' ' + Y(0) + '"/><path class="ln k1 d1" d="M' + X(0) + ' ' + Y(2) + 'L' + X(.5) + ' ' + Y(2) + '"/><path class="ln k1" d="M' + X(.5) + ' ' + Y(2) + 'L' + X(1) + ' ' + Y(0) + '"/><path class="ln k1 d2" d="' + rc + '"/>';
    svg += '<text class="hl" x="' + (X(.1)) + '" y="' + (Y(.45)) + '">Elastic</text><text class="hl" x="' + X(.12) + '" y="' + Y(1.5) + '">Shakedown</text><text class="hl" x="' + X(.12) + '" y="' + Y(Math.min(ym_ - .3, 3.2)) + '">Plastic cycling</text><text class="hl" x="' + X(.72) + '" y="' + Y(1.6) + '">Ratcheting</text>';
    const thr = pts.reduce((b, p, i) => Math.abs(p.xm) < Math.abs(pts[b].xm) ? i : b, 0);
    pts.forEach((p, i) => { const q = Math.round(i / Math.max(1, n - 1) * 6), px = X(Math.min(p.X, xm_)), py = Y(Math.min(p.Y, ym_)); svg += '<circle class="bdot q' + q + (i === thr ? ' thr' : '') + '" cx="' + px.toFixed(1) + '" cy="' + py.toFixed(1) + '" r="' + (i === thr ? 7 : 4) + '"><title>x ' + fmt(figXc(p.xm), 0) + ' ' + ul() + ': X ' + fmt(p.X, 2) + ', Y ' + fmt(p.Y, 2) + ', hot wall ' + LS(p.T) + '</title></circle>' });
    svg += '<text x="' + (W - mr) + '" y="' + (H - 6) + '" text-anchor="end">Pressure stress / yield, X</text><text x="6" y="10">Thermal stress / yield, Y</text>';
    figCustom('fg-bree', W, H, svg, () => ({ head: ['x_mm', 'T_hot_wall_K', 'X_pressure_over_yield', 'Y_thermal_over_yield'], rows: pts.map(p => [p.xm, p.T, p.X, p.Y]) }));
    const inN = pts.filter(p => p.Y > BREEB.elastic(p.X)).length;
    return { sub: inN + ' of ' + n + ' stations are outside the elastic region. ' + 'Boundaries: Bree 1967, as coded in the three-fire tool. The closeout mismatch is not in X or Y.' }
  }
});
figAdd({
  id: 'fatigue', page: 'struct', title: 'Life against the requirement', wiki: 'fig-fatigue', need: [needS], when: () => !!engine.cfg.structures,
  draw(body, G) {
    const d = FST(), st = d.stations, ok = st.life.some(v => v != null);
    if (!ok) { body.innerHTML = '<div class="empty">' + IC.info + '<span>Life not assessed. The tensile data condition has no reduction of area, or the wall is past the fatigue data. No life value is shown.</span></div>'; return { sub: '' } }
    const x = st.x_mm.map(figXc), y = st.life.map(v => v == null ? NaN : Math.log10(Math.max(v, 1))), ser = [{ x, y, cls: 'k1', w: 'thick', name: 'Estimated life' }], req = d.required_cycles, tops = Math.ceil(Math.max(...y.filter(isNum), req ? Math.log10(req) : 0) + .3);
    body.innerHTML = '<div class="chart" id="fg-fatigue"></div>' + figLegHTML(ser);
    chartCore('fg-fatigue', figBase(G, { aspect: .34, maxH: 320, series: ser.map(s => ({ x: s.x, y: s.y, cls: s.cls, w: s.w, label: s.name })), lo: 0, hi: tops, ylab: 'Fires to failure', yfmt: v => fmt(Math.pow(10, v), 0), limits: req ? [figLim(Math.log10(req), 'Required ' + fmt(req, 0) + ' fires', false)] : [], bands: req ? [{ y0: -1, y1: Math.log10(req), cls: 'band-bad' }] : [], vlines: [{ x: 0, label: 'Throat', cls: 'kn' }], tip: xx => '<b>x = ' + fmt(xx, 1) + ' ' + ul() + '</b>' + tipRow('k1', 'Estimated life', fmt(Math.pow(10, lerpArr(x, y, xx)), 0) + ' fires'), csv: () => ({ head: ['x_mm', 'life_fires', 'strain_range_mismatch'], rows: st.x_mm.map((v, i) => [v, st.life[i], st.eps_mismatch[i]]) }) }));
    return { sub: 'Universal-slopes life of the rib ligament. Outside 61 to 168,000 fires the number is an extrapolation.' }
  }
});
FIG.win = { };
figAdd({
  id: 'thick-window', page: 'struct', sigx: () => ((TK.fig_sweep || {}).dkey || '') + ((TK.fig_sweep || {}).busy ? 'b' : '') + ((TK.fig_sweep || {}).err || ''),  title: 'Liner thickness window at the throat', wiki: 'fig-thick-window', when: () => !!engine.cfg.structures,
  ctl: () => '<button class="btn sm prom" id="fwRun">Run thickness sweep</button>',
  draw(body, G) {
    const t = TK.fig_sweep, d = t && t.data && t.data.var === 'wall' ? t.data : null;
    if (!d) { body.innerHTML = t && t.busy ? tkBanner('fig_sweep') : '<div class="empty">' + IC.info + '<span>Press Run thickness sweep: a cooling march and stress screen at each liner thickness, about 15 seconds. The same run feeds the sweep figure on Cooling.</span></div>'; return { sub: '' } }
    const ok = d.points.filter(p => !p.error && p.throat), xs = ok.map(p => KIND.Lmm.to(engine.cfg.cooling[0].wall.throat * p.v)), lim = ((T1().circuits[0].printability || {}).checks || []).find(k => k.name === 'liner_min') || null;
    if (ok.length < 2) { body.innerHTML = '<div class="empty">' + IC.warn + '<span>Fewer than two thicknesses fall inside the held material data, so no window is drawn.</span></div>'; return { sub: '' } }
    const ser = [{ x: xs, y: ok.map(p => Math.abs(p.throat.sigma_th)), cls: 'k2', dash: 'd1', name: 'Thermal gradient' }, { x: xs, y: ok.map(p => Math.abs(p.throat.sigma_p)), cls: 'k4', dash: 'd2', name: 'Pressure hoop' }, { x: xs, y: ok.map(p => p.throat.sy_hot), cls: 'k3', name: 'Yield at the hot-face temperature' }, { x: xs, y: ok.map(p => p.throat.vm_hot), cls: 'k1', w: 'thick', name: 'Hot-face von Mises' }], r = figRange(ser, .06), cx = KIND.Lmm.to(engine.cfg.cooling[0].wall.throat), m = engine.cfg.structures;
    body.classList.toggle('busy', tkStale('fig_sweep')); body.innerHTML = '<div class="chart" id="fg-thick-window"></div>' + figLegHTML(ser) + '<p class="cap">Points where the hot wall passes the end of the held data are left out.</p>';
    chartCore('fg-thick-window', { aspect: .36, minH: 230, maxH: 330, xlo: Math.min(...xs), xhi: Math.max(...xs), lo: 0, hi: r[1], series: ser.map(s => ({ x: s.x, y: s.y, cls: s.cls, dash: s.dash, w: s.w, label: s.name })), marks: ser[3].x.map((x, i) => ({ x, y: ser[3].y[i], cls: 'k1' })), vlines: [{ x: cx, label: 'This design ' + fmt(cx, 2) + ' ' + ul(), cls: 'k3' }].concat(lim ? [{ x: KIND.Lmm.to(lim.min), label: 'Print limit', cls: 'k1' }] : []), xlab: 'Liner thickness at the throat, ' + ul(), ylab: 'Stress, MPa', xfmt: (v, dp) => fmt(v, 1), yfmt: v => fmt(v, 0), tip: xx => '<b>' + fmt(xx, 2) + ' ' + ul() + '</b>' + ser.map(s => tipRow(s.cls + ' ' + (s.dash || ''), s.name, fmt(lerpArr(s.x, s.y, xx), 0) + ' MPa')).join(''), csv: () => ({ head: ['liner_mm', 'T_hot_wall_K', 'thermal_MPa', 'pressure_hoop_MPa', 'yield_MPa', 'von_Mises_MPa', 'sf_yield'], rows: ok.map((p, i) => [xs[i], p.throat.T_wg, p.throat.sigma_th, p.throat.sigma_p, p.throat.sy_hot, p.throat.vm_hot, p.throat.sf_yield]) }) });
    return { sub: 'Each point: full march at that liner thickness, then the structures screen at the throat. Thicker liners hold the pressure but run hotter, so the thermal stress grows and the yield falls.' }
  }
});
document.addEventListener('click', e => { if (e.target.closest('#fwRun')) runT('fig_sweep', { var: 'wall', values: [.6, .8, 1, 1.2, 1.4, 1.7, 2] }) });

for (const pg of ['cooling', 'charts', 'struct']) figHook(pg);
window.addEventListener('resize', figResize);
