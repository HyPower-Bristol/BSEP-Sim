// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the pictures of a CFD solve, three views on one colour scale: the whole of it, the throat, and the throat with the cells of the solver.
     C.flowPics(host, d, o)   the gas flow: d is the answer of the task `flow`. o { q, lines (draw the streamlines), wall { x, r }, station, view, lo, hi, above, whole (only the first view) }
     C.enginePic(host, d)     the layers of the one-dimensional march: d is the answer of the task `engine_section`
     C.jacketPics(host, d)    the cooled wall: d is `picture` of the task `cht_jacket`
   They draw with C.fieldPlot (field_plot.js). Called again on the same host they keep the zoom. */
(function (C) {
  const { H, q, A } = C, FQ = { mach: ['Mach number'], T: ['Gas temperature', 'T', KIND.T.to, 'heat'], p: ['Gas pressure', 'P', v => KIND.P.to(v * 1e5)], rho: ['Gas density', 'kg/m³'], speed: ['Gas speed', 'm/s'] };
  C.flowName = k => { const f = FQ[k], u = f[2] ? ku(f[1]) + (k === 'p' ? '(abs)' : '') : f[1] || ''; return { name: f[0], unit: u, disp: f[2] || null, map: f[3] || 'field' }; };
  const cards = (host, id, titles) => {
    if (host._pics !== id || !host.querySelector('.fp-a')) { host._pics = id; host.innerHTML = '<div class="fpics">' + titles.map((t, i) => '<figure class="' + (i ? 'half' : '') + '"><figcaption>' + t + '</figcaption><div class="fp-' + 'abc'[i] + '"></div></figure>').join('') + '</div>'; }
    return ['a', 'b', 'c'].slice(0, titles.length).map(k => host.querySelector('.fp-' + k));
  };
  const height = (host, view, bar, lo, hi) => Math.round(Math.max(lo, Math.min(hi, (host.clientWidth - 60 - (bar ? 88 : 0)) * (view[3] - view[2]) / (view[1] - view[0]) + 46)));
  const ends = C.ends = v => { let a = Infinity, b = -Infinity; for (const x of v) if (x != null) { if (x < a) a = x; if (x > b) b = x; } return [a, b]; };
  const pair = (x, r, s) => x.map((v, i) => [v, (s || 1) * r[i]]);

  /* a click sets the station, a drag does not */
  const stations = (a, box) => { a._box = box; if (a._st) return; a._st = true; let at = null; a.addEventListener('pointerdown', ev => { at = [ev.clientX, ev.clientY]; }); a.addEventListener('click', ev => { if (!at || Math.hypot(ev.clientX - at[0], ev.clientY - at[1]) > 4) return; const r = a.getBoundingClientRect(), x = a._plot.T.inv([ev.clientX - r.left, ev.clientY - r.top])[0]; C.setCursor(Math.max(a._box[0], Math.min(a._box[1], x)), 'hm'); }); };
  const stationLine = box => (A.cursor == null ? [] : [{ pts: [[A.cursor, box[2]], [A.cursor, box[3]]], c: '#d3232a', w: 1.5, dash: [4, 3] }]);

  C.flowPics = (host, d, o) => {
    const m = d.mesh, N = C.flowName(o.q), v = m.v[o.q], f = N.disp || (x => x), c = f(0), k = f(1) - c, [lo, hi] = o.lo != null ? [o.lo, o.hi] : C.roundEnds(...ends(v).map(f)).map(x => (x - c) / k);
    const w = o.wall, de = w && 2 * w.r[w.r.length - 1], box = o.view || (d.plume && w ? [ends(m.x)[0], w.x[w.x.length - 1] + 3.5 * de, -1.1 * de, 1.1 * de] : [...ends(m.x), -ends(m.r)[1], ends(m.r)[1]]),      /* the jet further out swings by more than its own pressure from step to step */
      held = d.plume && w && d.summary && d.summary.plume_settled_d, from = held == null || held === false ? null : w.x[w.x.length - 1] + held * de,
      rt = w ? Math.min(...w.r) : null, near = [-1.55 * rt, 2.05 * rt, 0, 1.62 * rt], three = !o.whole && rt;
    const [a, b, e] = cards(host, 'flow' + !!three + !!d.plume, [H(N.name) + (d.plume ? ', nozzle and plume. Plume UNVALIDATED, indicative only' : ', whole nozzle')].concat(three ? [H(N.name) + ' at the throat', 'The cells of the solver, same place'] : []));
    const over = (close) => { const L = [], l = o.lines && d.lines, both = (x, r, s) => (close ? [1] : [1, -1]).forEach(g => L.push(Object.assign({ pts: pair(x, r, g) }, s)));
      if (l) { l.streamlines.forEach(s => { both(s.x, s.r, { c: 'rgba(0,0,0,.28)', w: close ? 3 : 2.4 }); both(s.x, s.r, { c: 'rgba(255,255,255,.9)', w: close ? 1.3 : 1 }); }); if (l.sonic) { both(l.sonic.x, l.sonic.r, { c: '#fff', w: 5 }); both(l.sonic.x, l.sonic.r, { c: '#15181d', w: 2.4 }); if (close) { const i = Math.floor(l.sonic.x.length * 0.35); L.push({ label: 'Mach 1', at: [l.sonic.x[i] + 0.06 * rt, l.sonic.r[i]], align: 'left', bold: true }); } } }
      if (w) both(w.x, w.r, { w: close ? 2.6 : 2 }); if (!close) L.push({ pts: [[box[0], 0], [box[1], 0]], c: 'rgba(20,20,20,.55)', w: 0.8, dash: [10, 3, 2, 3] }); if (from != null && !close && from < box[1]) { const [X, R] = [ends(m.x)[1], ends(m.r)[1]]; L.push({ pts: [[from, -R], [X, -R], [X, R], [from, R]], close: true, fill: 'rgba(255,255,255,.3)', w: 0 }, { pts: [[from, -R], [from, R]], c: '#fff', w: 1.6, dash: [6, 4] }, { label: 'Does not settle from here on', at: [from + 0.06 * de, box[3] - 0.14 * de], align: 'left', bold: true }); }
      if (o.station && !close) L.push(...stationLine(box)); return L; };
    const all = Object.assign({ x: m.x, y: m.r, quads: m.quads, v, lo, hi, name: N.name, unit: N.unit, disp: N.disp, map: N.map, above: o.above, marks: false, outline: false, xname: 'x', yname: 'r' });
    const p = C.fieldPlot(a, Object.assign({}, all, { mirror: 'y', over: over(false), view: box, h: height(a, box, true, 170, 440), spots: three ? [{ x: 0.15 * rt, y: 0, r: 1.5 * rt }] : null, aria: N.name + ' of the gas' }));
    if (three) { C.fieldPlot(b, Object.assign({}, all, { over: over(true), view: near, h: height(b, near, false, 180, 420), scale: false, frame: true })); C.fieldPlot(e, Object.assign({}, all, { over: w ? [{ pts: pair(w.x, w.r), w: 2.6 }] : null, view: near, h: height(e, near, false, 180, 420), scale: false, frame: true, mesh: true, meshC: '#ffffff' })); }
    if (o.station) stations(a, box);
    return p;
  };

  /* the engine in layers: gas, liner, coolant, and closeout or uncooled wall in grey (answer of `engine_section`) */
  C.enginePic = (host, d) => {
    const L = d.layers, n = d.x.length, x = [], y = [], v = [], Q = [], band = (lo, hi, a, b, on) => { const n0 = x.length; for (let i = 0; i < n; i++) { x.push(d.x[i], d.x[i]); y.push(lo ? lo[i] : 0, hi[i]); v.push(a && a[i], b && b[i]); if (i && (!on || (on(i) && on(i - 1)))) { const k = n0 + 2 * i; Q.push(k - 2, k, k + 1, k - 1); } } }, cool = i => L.cooled[i], bare = i => !L.cooled[i];
    if (L.T_gas) band(null, L.r, L.T_gas, L.T_gas); band(L.r, L.liner, L.T_wg, L.T_wc, cool); band(L.liner, L.channel, L.T_b, L.T_b, cool); band(L.channel, L.closeout, null, null, cool); band(L.r, L.liner, null, null, bare);
    const top = Math.max(...L.closeout), box = [d.x[0], d.x[n - 1], -top, top], lines = [1, -1].flatMap(s => [L.r, L.liner, L.channel, L.closeout].map((e, i) => ({ pts: pair(d.x, e, s).filter((_, j) => i < 2 || L.cooled[j]), w: i ? 0.8 : 1.6 })));
    C.fieldPlot(host, { x, y, v, quads: Uint32Array.from(Q), mirror: 'y', lo: d.zmin, hi: d.zmax, name: 'Temperature', unit: ku('T'), disp: KIND.T.to, map: 'heat', dec: 0, marks: false, outline: false, xname: 'x', yname: 'r', view: box, h: height(host, box, true, 190, 480), over: lines.concat(stationLine(box)), aria: 'Temperature in the whole engine' }); stations(host, box);
  };

  /* the cut wall of both sides, and the hot face seen behind it, as one mesh */
  const wallMesh = (W, whole) => {
    const x = [], y = [], v = [], Q = [], grid = (ni, nj, at) => { const n0 = x.length; for (let i = 0; i < ni; i++) for (let j = 0; j < nj; j++) { const p = at(i, j); x.push(p[0]); y.push(p[1]); v.push(p[2]); if (i && j) { const k = n0 + i * nj + j; Q.push(k, k - 1, k - nj - 1, k - nj); } } };
    for (const w of W) {
      const nz = w.T[0].length, n = w.n_channels, nc = w.hot[0].length, half = Math.floor(n / 2) * nc + (n % 2 ? Math.round(nc / 2) : 0);
      if (whole) grid(w.x_hot.length, half + 1, (i, j) => [w.x_hot[i], w.r_hot[i] * Math.cos(Math.PI * j / half), w.hot[i][j % nc]]);
      for (const s of whole ? [1, -1] : [1]) grid(w.x.length, nz, (i, j) => { const z = w.H[i] * j / (nz - 1); return [w.x[i] + z * w.ex[i], s * (w.r[i] + z * w.er[i]), (s < 0 && w.T_low || w.T)[i][j]]; });
    }
    return { x, y, v, quads: Uint32Array.from(Q) };
  };
  C.jacketPics = (host, d) => {
    const W = d.windows, a0 = d.all || (d.all = wallMesh(W, true)), n0 = d.near || (d.near = wallMesh(W, false)), f = KIND.T.to, c = f(0), k = f(1) - c, [lo, hi] = C.roundEnds(f(Math.min(ends(a0.v)[0], ...d.channels.map(h => h.T))), f(ends(a0.v)[1])).map(t => (t - c) / k), pal = C.fieldPal('heat', 256);
    const col = T => pal[Math.max(0, Math.min(255, Math.round((T - lo) / (hi - lo) * 255)))], rt = Math.min(...W.map(w => Math.min(...w.r))), near = [-0.62 * rt, 0.62 * rt, 0.965 * rt, 1.5 * rt], box = [...ends(a0.x), ...ends(a0.y)];
    const holes = (s, w_) => d.channels.filter(h => !h.side || h.side === s).map(h => ({ pts: pair(h.x, h.r, s), close: true, fill: col(h.T), c: '#000', w: w_ })), rims = s => W.flatMap(w => [{ pts: pair(w.x, w.r, s), w: 1 }, { pts: w.x.map((x, i) => [x + w.H[i] * w.ex[i], s * (w.r[i] + w.H[i] * w.er[i])]), w: 1 }]);
    const [a, b, e] = cards(host, 'jacket', ['Half of the cooled wall, hot face behind the cut. UNVALIDATED', 'The wall at the throat', 'The cells of the solver, same place']), all = { lo, hi, name: 'Temperature', unit: ku('T'), disp: f, map: 'heat', marks: false, outline: false, xname: 'x', yname: 'r', dec: 0 };
    C.fieldPlot(a, Object.assign({}, all, a0, { view: [box[0] - 1, box[1] + 1, box[2] - 1, box[3] + 1], h: height(a, box, true, 190, 520), over: [1, -1].flatMap(s => holes(s, 0.6).concat(rims(s))), spots: [{ x: 0, y: 1.2 * rt, r: 0.62 * rt }], aria: 'Temperature of the cooled wall, cut in half' }));
    C.fieldPlot(b, Object.assign({}, all, n0, { view: near, h: height(b, near, false, 180, 420), scale: false, frame: true, over: holes(1, 1).concat(rims(1)) }));
    C.fieldPlot(e, Object.assign({}, all, n0, { view: near, h: height(e, near, false, 180, 420), scale: false, frame: true, over: d.mesh.map(l => ({ pts: l, c: 'rgba(255,255,255,.6)', w: 0.6 })).concat(holes(1, 1), rims(1)) }));
  };
})(CAE);
