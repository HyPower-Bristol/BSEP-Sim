// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: line charts in the Abaqus XY style (white card, 1-px rules, end-of-line labels, hover readout). Series colours are CSS tokens (--s1...).
   cfg: h, series[{n,c,x,y,dash,w}], xlo, xhi, ylo, yhi, unit, dec, xlab, xticks[], limit{y,label}, vline{x,label}, mark{x,y,label}, shade{x0,x1,y0,y1,c},
        sync ('x': follows and sets the shared station cursor in mm), xfmt(x), tipTitle(x), yticks[], zero, right (right margin) */
(function (C) {
  const { el, cv, interp, H } = C;
  C.charts = [];
  C.cursorX = null; const cursorListeners = [];
  C.onCursor = f => cursorListeners.push(f);
  C.setCursor = (x, src) => { C.A.cursor = x; cursorListeners.forEach(f => { try { f(x, src); } catch (e) { console.error(e); } }); };
  C.clearCharts = () => { C.charts.length = 0; cursorListeners.length = 0; };

  /* Callers pass kelvin with unit = the display unit of temperature; convert here so the axis, limit and readout agree after a unit switch. */
  const convT = (cfg, fn, unit) => {
    const t = v => (typeof v === 'number' ? fn(v) : v), o = Object.assign({}, cfg, { unit });
    if (cfg.series) o.series = cfg.series.map(s => Object.assign({}, s, { y: s.y ? s.y.map(t) : s.y }));
    ['limit', 'mark'].forEach(k => { if (cfg[k]) o[k] = Object.assign({}, cfg[k], { y: t(cfg[k].y) }); });
    if (cfg.marks) o.marks = cfg.marks.map(m => Object.assign({}, m, { y: t(m.y) }));
    if (cfg.shade) o.shade = Object.assign({}, cfg.shade, { y0: t(cfg.shade.y0), y1: t(cfg.shade.y1) });
    if (cfg.yticks) o.yticks = cfg.yticks.map(t);
    ['ylo', 'yhi'].forEach(k => { if (typeof cfg[k] === 'number') o[k] = t(cfg[k]); });
    return o;
  };
  /* the name at the end of a line in at most two lines of w px, cut with an ellipsis only when that is not enough */
  let ruler = null;
  const nameLines = (n, w) => {
    ruler = ruler || document.createElement('canvas').getContext('2d'); ruler.font = '11.5px ' + getComputedStyle(document.body).fontFamily;
    const wide = t => ruler.measureText(t).width > w, cut = t => { if (!wide(t)) return t; while (t.length > 3 && wide(t + '…')) t = t.slice(0, -1); return t.trimEnd() + '…'; }, s = String(n == null ? '' : n); if (!wide(s)) return [s];
    const p = s.split(' '); let k = p.length - 1; while (k > 0 && wide(p.slice(0, k).join(' '))) k--; return k ? [p.slice(0, k).join(' '), cut(p.slice(k).join(' '))] : [cut(s)];
  };
  /* the place [x, baseline, anchor] where a label of w px stands on the fewest lines, the first of equals. lines: lists of [x, y] in px, null for a gap */
  const clearSpot = (lines, w, places) => { const hits = ([x, y, a]) => { const x0 = a === 'end' ? x - w : x, x1 = x0 + w; return lines.filter(l => l.some((p, i) => { const q = l[i + 1]; if (!p || !q) return false; const lo = Math.max(x0, Math.min(p[0], q[0])), hi = Math.min(x1, Math.max(p[0], q[0])); if (lo > hi) return false; const at = v => (q[0] === p[0] ? p[1] : p[1] + (q[1] - p[1]) * (v - p[0]) / (q[0] - p[0])), a0 = at(lo), a1 = at(hi); return Math.min(a0, a1) <= y + 3 && Math.max(a0, a1) >= y - 10; })).length; }, n = places.map(hits); return places[n.indexOf(Math.min(...n))]; };
  C.clearSpot = clearSpot;
  C.chart = (host, cfg) => {
    if (!host) return;
    if (cfg.unit && cfg.unit === KIND.T.u() && cfg.unit !== 'K') cfg = convT(cfg, KIND.T.to, cfg.unit);
    else if (cfg.unit && /^bar(\((abs|g)\))?$/.test(cfg.unit) && KIND.P.u() !== 'bar') cfg = convT(cfg, v => KIND.P.to(v * 1e5), KIND.P.u() + cfg.unit.slice(3));
    else { const named = window.IMPERIAL && IMPERIAL.named(cfg.unit, U), cu = named ? { f: v => v * named.k, u: named.text } : C.conv(cfg.unit); if (cu) cfg = convT(cfg, cu.f, cu.u); }      /* also 'Flow area, mm²' */
    /* x in mm or kg/s: the series stay as they are (the shared cursor is in mm), the ticks and the label are in the unit on the screen */
    const xu = /(^|[\s,])(mm²|mm|kg\/s|km|kg|m\/s|m|L)(?=$|[\s,)])/.exec(cfg.xlab || ''), xc = xu && C.conv(xu[2]); if (xc) cfg = Object.assign({}, cfg, { xlab: cfg.xlab.replace(xu[0], xu[1] + xc.u) });
    const W = host.clientWidth; if (W < 80) return;
    const hh = cfg.h || 150, m = { l: cfg.ml || 54, r: cfg.right === undefined ? 112 : cfg.right, t: 20, b: cfg.xlab ? 34 : 8 };
    host.innerHTML = ''; host.classList.add('chart');
    const svg = el('svg', { width: W, height: hh, viewBox: '0 0 ' + W + ' ' + hh, role: 'img', 'aria-label': ((cfg.ylab || cfg.unit || 'Chart') + (cfg.xlab ? ' against ' + cfg.xlab : '') + ((cfg.series || []).length ? ': ' + cfg.series.map(s => s.n).filter(Boolean).join(', ') : '')).replace(/<[^>]*>/g, '') }); svg.style.cssText = 'width:100%;height:auto;max-width:' + W + 'px'; host.appendChild(svg);
    const ink = cv('--ink'), ink2 = cv('--ink2'), grid = cv('--grid'), axis = cv('--axis'), surf = cv('--surf');
    let xlo = cfg.xlo, xhi = cfg.xhi, ylo = cfg.ylo, yhi = cfg.yhi;
    if (xlo == null || xhi == null) { let a = 1e18, b = -1e18; cfg.series.forEach(s => s.x.forEach(v => { if (isFinite(v)) { a = Math.min(a, v); b = Math.max(b, v); } })); xlo = xlo == null ? a : xlo; xhi = xhi == null ? b : xhi; }
    if (ylo == null || yhi == null) {
      let a = 1e18, b = -1e18; cfg.series.forEach(s => s.y.forEach((v, i) => { if (v != null && isFinite(v) && s.x[i] >= xlo && s.x[i] <= xhi) { a = Math.min(a, v); b = Math.max(b, v); } }));
      if (cfg.limit && isFinite(cfg.limit.y)) { a = Math.min(a, cfg.limit.y); b = Math.max(b, cfg.limit.y); } if (cfg.zero) { a = Math.min(a, 0); }
      if (!(b > a)) { b = a + 1; } const t = niceTicks(a, b, 5); ylo = ylo == null ? Math.min(a, t[0]) : ylo; yhi = yhi == null ? Math.max(b, t[t.length - 1]) : yhi;
      if (!(yhi > ylo)) yhi = ylo + 1;
    }
    const sx = x => m.l + (x - xlo) / (xhi - xlo || 1) * (W - m.l - m.r), sy = y => m.t + (1 - (y - ylo) / (yhi - ylo || 1)) * (hh - m.t - m.b);
    const yt = cfg.yticks || niceTicks(ylo, yhi, Math.max(2, Math.round((hh - m.t - m.b) / 34)));
    yt.forEach((t, i) => {
      svg.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: sy(t), y2: sy(t), stroke: (cfg.zero && t === 0) ? axis : grid, 'shape-rendering': 'crispEdges' }));
      svg.appendChild(el('text', { x: m.l - 8, y: sy(t) + 4, 'text-anchor': 'end', class: 'tick', fill: ink2 }, cfg.yfmt ? cfg.yfmt(t) : fmt(t, cfg.dec == null ? (Math.abs(t) >= 100 ? 0 : (yt[1] - yt[0] < 1 ? 2 : 1)) : cfg.dec)));
    });
    if (cfg.unit) { const long_ = String(cfg.unit).length * 6.2 > m.l - 8; svg.appendChild(el('text', { x: long_ ? 2 : m.l - 8, y: 11, 'text-anchor': long_ ? 'start' : 'end', class: 'unit', fill: ink2 }, cfg.unit)); }
    const xs1 = xc ? xc.f(1) : 1, xt = cfg.xticks || niceTicks(xlo * xs1, xhi * xs1, Math.max(3, Math.round((W - m.l - m.r) / 90))).map(t => t / xs1);
    /* enough decimals that neighbouring ticks read differently */
    const gap = xt.length > 1 ? Math.abs(xt[1] - xt[0]) * xs1 : 1, xd = Math.max(Math.abs(xhi - xlo) * xs1 < 10 ? 1 : 0, gap > 0 ? Math.min(4, [0, 1, 2, 3].find(d => Math.abs(gap * 10 ** d - Math.round(gap * 10 ** d)) < 1e-6 * 10 ** d + 1e-9) ?? 4) : 0);
    if (cfg.xlab) {
      xt.forEach(t => { if (t < xlo - 1e-9 || t > xhi + 1e-9) return; svg.appendChild(el('line', { x1: sx(t), x2: sx(t), y1: hh - m.b, y2: hh - m.b + 4, stroke: axis })); svg.appendChild(el('text', { x: sx(t), y: hh - 19, 'text-anchor': 'middle', class: 'tick', fill: ink2 }, cfg.xfmt ? cfg.xfmt(t) : fmt(t * xs1, xd))); });
      svg.appendChild(el('text', { x: m.l + (W - m.l - m.r) / 2, y: hh - 3, 'text-anchor': 'middle', class: 'unit', fill: ink2 }, cfg.xlab));
    }
    svg.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: hh - m.b, y2: hh - m.b, stroke: axis, 'shape-rendering': 'crispEdges' }));
    const lines = (cfg.series || []).map(s => s.x.map((x, i) => (s.y[i] == null || !isFinite(s.y[i]) || x < xlo - 1e-9 || x > xhi + 1e-9 ? null : [sx(x), sy(s.y[i])])));
    if (cfg.shade) { const s = cfg.shade, x0 = sx(Math.max(xlo, s.x0 == null ? xlo : s.x0)), x1 = sx(Math.min(xhi, s.x1 == null ? xhi : s.x1)); svg.appendChild(el('rect', { x: x0, y: sy(s.y1 == null ? yhi : s.y1), width: Math.max(0, x1 - x0), height: Math.abs(sy(s.y0 == null ? ylo : s.y0) - sy(s.y1 == null ? yhi : s.y1)), fill: cv(s.c || '--crit'), opacity: s.op || 0.08 })); }
    if (cfg.limit && isFinite(cfg.limit.y)) { const y = sy(cfg.limit.y); svg.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: y, y2: y, stroke: cv('--crit'), 'stroke-width': 1.25, 'stroke-dasharray': '5 4' })); const t = cfg.limit.label || 'Limit', w = t.length * 6.4, [lx, ly, a] = clearSpot(lines, w, [[W - m.r - 6, y - 6, 'end'], [m.l + 6, y - 6, 'start'], [W - m.r - 6, y + 14, 'end'], [m.l + 6, y + 14, 'start'], [(m.l + W - m.r) / 2, y - 6, 'start']].filter(p => p[1] < hh - m.b - 3).concat(w + 8 <= m.r ? [[W - m.r + 8, y + 4, 'start']] : [])); svg.appendChild(el('text', { x: lx, y: ly, 'text-anchor': a, class: 'lab', fill: ink2 }, t)); }
    if (cfg.vline && cfg.vline.x != null) { const x = sx(cfg.vline.x); svg.appendChild(el('line', { x1: x, x2: x, y1: m.t, y2: hh - m.b, stroke: cv('--crit'), 'stroke-width': 1.25, 'stroke-dasharray': '5 4' })); const t = cfg.vline.label || '', w = t.length * 6.4, ys = []; for (let y = hh - m.b - 8; y > m.t + 8; y -= 16) ys.push(y); ys.push(m.t - 7);      /* last the top margin, above every curve */ const [lx, ly, a] = clearSpot(lines, w, ys.flatMap(y => [[x + 6, y, 'start'], [x - 6, y, 'end']]).filter(p => (p[2] === 'end' ? p[0] - w > m.l : p[0] + w < W - m.r)).concat([[x + 6, hh - m.b - 8, 'start']])); svg.appendChild(el('text', { x: lx, y: ly, 'text-anchor': a, class: 'lab', fill: ink2 }, t)); }
    (cfg.vlines || []).forEach((l, i) => { const x = sx(l.x); svg.appendChild(el('line', { x1: x, x2: x, y1: m.t, y2: hh - m.b, stroke: cv(l.c || '--ink2'), 'stroke-width': 1.1, 'stroke-dasharray': '3 3' })); });
    (cfg.vlines || []).forEach((l, i) => { const x = sx(l.x); if (l.label) svg.appendChild(el('text', { 'paint-order': 'stroke', stroke: surf, 'stroke-width': 3, x: x + (x > W - m.r - 90 ? -4 : 4), y: m.t + 10 + 13 * (i % 3), 'text-anchor': x > W - m.r - 90 ? 'end' : 'start', class: 'lab', fill: ink2 }, l.label)); });
    const labPos = (x, t) => { const w = String(t == null ? '' : t).length * 6.4 / 2 + 2; return x - w < m.l + 2 ? { x: m.l + 4, 'text-anchor': 'start' } : x + w > W - m.r ? { x: W - m.r - 2, 'text-anchor': 'end' } : { x, 'text-anchor': 'middle' }; };
    const ends = [];
    cfg.series.forEach(s => {
      let d = '', pen = false;
      for (let i = 0; i < s.x.length; i++) { const x = s.x[i], y = s.y[i]; if (y == null || !isFinite(y) || x < xlo - 1e-9 || x > xhi + 1e-9) { pen = false; continue; } d += (pen ? 'L' : 'M') + sx(x).toFixed(1) + ',' + sy(y).toFixed(1); pen = true; }
      if (!d) return;
      const p = el('path', { d, fill: 'none', stroke: cv(s.c), 'stroke-width': s.w || 1.75, 'stroke-linejoin': 'round' }); if (s.dash) p.setAttribute('stroke-dasharray', s.dash); if (s.op) p.setAttribute('opacity', s.op); svg.appendChild(p);
      let li = s.y.length - 1; while (li > 0 && (s.y[li] == null || !isFinite(s.y[li]))) li--; if (s.label !== false && cfg.right !== 0) ends.push({ s, x: sx(Math.min(xhi, s.x[li])), y: sy(s.y[li]) + (s.dy || 0) });
    });
    ends.forEach(e => { e.t = nameLines(e.s.n, m.r - 12); });      /* a long name takes a second line */
    ends.sort((a, b) => a.y - b.y); for (let i = 1; i < ends.length; i++) { const h = 13 * ends[i - 1].t.length; if (ends[i].y - ends[i - 1].y < h) ends[i].y = ends[i - 1].y + h; }
    for (let i = ends.length - 1, low = hh - 6; i >= 0; i--) { low -= 13 * (ends[i].t.length - 1); if (ends[i].y > low) ends[i].y = low; low = ends[i].y - 13; }      /* the last names stay inside the figure */
    ends.forEach(e => { if (m.r < 40) return; svg.appendChild(el('circle', { cx: e.x, cy: e.y, r: 2.5, fill: cv(e.s.c) })); e.t.forEach((t, i) => svg.appendChild(el('text', { x: e.x + 7, y: e.y + 4 + 13 * i, class: 'lab', fill: ink2 }, t))); });
    if (cfg.mark) { const x = sx(cfg.mark.x), y = sy(cfg.mark.y); svg.appendChild(el('circle', { cx: x, cy: y, r: 4.5, fill: surf, stroke: ink, 'stroke-width': 1.75 })); svg.appendChild(el('text', Object.assign({ y: y - 10, class: 'lab strong', fill: ink }, labPos(x, cfg.mark.label)), cfg.mark.label)); }
    (cfg.marks || []).forEach(mk => { const x = sx(mk.x), y = sy(mk.y); svg.appendChild(el('circle', { cx: x, cy: y, r: 4, fill: mk.fill ? cv(mk.fill) : surf, stroke: ink, 'stroke-width': 1.5 })); svg.appendChild(el('text', Object.assign({ y: y + (mk.dy == null ? -9 : mk.dy), class: 'lab strong', fill: ink }, mk.left ? { x: x - 9, 'text-anchor': 'end' } : labPos(x, mk.label)), mk.label)); });
    const cl = el('line', { y1: m.t, y2: hh - m.b, stroke: ink2, opacity: 0.7, display: 'none' }); svg.appendChild(cl);
    const dots = cfg.series.map(s => { const d = el('circle', { r: 3.6, fill: cv(s.c), stroke: surf, 'stroke-width': 2, display: 'none' }); svg.appendChild(d); return d; });
    const tip = document.createElement('div'); tip.className = 'ctip'; host.appendChild(tip);
    const hit = el('rect', { x: m.l, y: 0, width: Math.max(0, W - m.l - m.r), height: hh, fill: 'transparent', style: 'cursor:crosshair' }); svg.appendChild(hit);
    const at = (s, x) => { let a = 1e18, b = -1e18; for (const v of s.x) { if (v < a) a = v; if (v > b) b = v; } if (x < a - 1e-9 || x > b + 1e-9) return null; const idx = []; const xs = [], ys = []; s.x.forEach((v, i) => { if (s.y[i] != null && isFinite(s.y[i])) { xs.push(v); ys.push(s.y[i]); } }); if (!xs.length) return null; if (xs[0] > xs[xs.length - 1]) { xs.reverse(); ys.reverse(); } return interp(xs, ys, x); };
    const upd = (x, src, show) => {
      if (x == null || x < xlo || x > xhi) { cl.setAttribute('display', 'none'); dots.forEach(d => d.setAttribute('display', 'none')); tip.classList.remove('on'); return; }
      cl.setAttribute('display', ''); cl.setAttribute('x1', sx(x)); cl.setAttribute('x2', sx(x)); const rows = [];
      cfg.series.forEach((s, j) => { const y = at(s, x); if (y == null) dots[j].setAttribute('display', 'none'); else { dots[j].setAttribute('display', ''); dots[j].setAttribute('cx', sx(x)); dots[j].setAttribute('cy', sy(y)); rows.push([s, y]); } });
      if (show) {
        tip.innerHTML = '<div class="th">' + H(cfg.tipTitle ? cfg.tipTitle(x) : fmt(x, 2)) + '</div>' + rows.map(r => '<div class="tr2"><i style="background:' + cv(r[0].c) + '"></i><span>' + H(r[0].n) + '</span><b>' + fmt(r[1], cfg.dec == null ? (Math.abs(r[1]) >= 100 ? 0 : 1) : cfg.dec) + '</b><u>' + H(cfg.unit || '') + '</u></div>').join('');
        tip.classList.add('on'); const w = tip.offsetWidth, px = sx(x); tip.style.left = (px + 14 + w > W - 4 ? px - 14 - w : px + 14) + 'px'; tip.style.top = '8px';
      } else tip.classList.remove('on');
    };
    const xOf = e => { const r = svg.getBoundingClientRect(); return xlo + ((e.clientX - r.left) * W / (r.width || W) - m.l) / (W - m.l - m.r) * (xhi - xlo); };
    hit.addEventListener('mousemove', e => { const x = Math.max(xlo, Math.min(xhi, xOf(e))); if (cfg.sync) C.setCursor(x, host); else upd(x, host, true); });
    hit.addEventListener('mouseleave', () => { if (cfg.sync) C.setCursor(C.A.cursor, null); else upd(null); });
    if (cfg.onspan) {                                       // drag across the chart: onspan(from, to)
      let x0 = null; const box = el('rect', { y: m.t, height: hh - m.t - m.b, fill: cv('--s1'), opacity: 0.15, display: 'none', 'pointer-events': 'none' }), lim = e => Math.max(xlo, Math.min(xhi, xOf(e))); svg.appendChild(box); hit.style.touchAction = 'pan-y';
      hit.addEventListener('pointerdown', e => { x0 = lim(e); hit.setPointerCapture(e.pointerId); });
      hit.addEventListener('pointermove', e => { if (x0 == null) return; const a = Math.min(x0, lim(e)), b = Math.max(x0, lim(e)); box.setAttribute('display', ''); box.setAttribute('x', sx(a)); box.setAttribute('width', sx(b) - sx(a)); });
      hit.addEventListener('pointerup', e => { if (x0 == null) return; const a = Math.min(x0, lim(e)), b = Math.max(x0, lim(e)); x0 = null; box.setAttribute('display', 'none'); if (sx(b) - sx(a) > 6) cfg.onspan(a, b); });
      hit.addEventListener('pointercancel', () => { x0 = null; box.setAttribute('display', 'none'); });
    }
    hit.addEventListener('click', e => { if (cfg.onclick) cfg.onclick(Math.max(xlo, Math.min(xhi, xOf(e)))); });
    if (cfg.sync) { const f = (x, src) => { if (!host.isConnected) return; upd(x, src, src === host); }; cursorListeners.push(f); f(C.A.cursor, null); }
    else if (cfg.rest != null) upd(cfg.rest, null, false);
    return { upd };
  };

  /* small bar list (utilisation, margins): rows [{n, v, max, c, text}] */
  C.bars = (host, rows) => {
    host.innerHTML = rows.map(r => '<div style="display:flex;align-items:center;gap:8px;height:20px"><span style="width:190px;flex:none;color:#444;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="' + H(r.n) + '">' + H(r.n) + '</span><span style="flex:1;height:8px;background:#e3e5e9;position:relative"><i style="position:absolute;left:0;top:0;bottom:0;width:' + Math.max(0, Math.min(100, r.v / r.max * 100)) + '%;background:' + cv(r.c || '--s1') + '"></i></span><b style="width:70px;text-align:right;font-weight:600">' + H(r.text) + '</b></div>').join('');
  };
})(CAE);
