// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of the stability, orifice, cold flow, face plate, boiling and plate stress pages of stage 6 (see js/views.js). Numbers come from the same server
   tasks as the cards of these pages. The one element drawing is the view of 6.1 (js/vx_injector.js), drawn there without its sizes. */
(function (C) {
  const V = C.views, OX = '#3b7dd8', FU = '#c9702b', TINT = { ox: '#c3d8f6', fuel: '#f4d9bf' }, INK = { ox: OX, fuel: FU }, GAS = '#fdf1e4', WATER = '#a9d3e6', PI = Math.PI;
  const inj = m => m.cfg.injector || {}, pc = m => m.cfg.operating.pc, feed = m => m.t1.feed || {};
  const has = m => !!(m.cfg.injector || m.cfg.orifice_injector) && !(m.cfg.operating || {}).fuel_water;
  const NAME = m => (m.cfg.operating.oxidizer === 'N2O' ? 'N2O' : 'LOx'), Name = (m, k) => (k === 'ox' ? NAME(m) : 'Fuel');
  const bar = (pa, dp) => C.barT(pa / 1e5, dp == null ? 1 : dp, '(abs)'), dbar = (pa, dp) => C.barT(pa / 1e5, dp == null ? 1 : dp), mm = (v, dp) => C.mmT(v, dp == null ? 2 : dp), TT = v => C.T(v);
  const flow = v => (v < 1 ? fmt(v * 1e3, 1) + ' g/s' : C.flowT(v, 3)), hz = v => fmt(v, 0) + ' Hz';

  /* a server task of the views, or the sentence to show while there is no result */
  const get = (m, id, name, params, label) => { const t = m.task(id, name, params || {}, { run: true, label, stage: 'injector' }) || {}; if (t.err) return label + ' has no result for this design. The cards below say why.'; return t.d || t.prev || 'Calculating ' + label.toLowerCase() + '.'; };
  const withd = (f, ...a) => (d, m) => { const r = get(m, ...a); return typeof r === 'string' ? r : f(d, m, r); };
  const STAB = ['stab', 'stability', {}, 'Chug screen'], INJ = ['injector', 'injector', {}, 'Injector sizing'];
  const COLD = ['cold', 'cold_flow', { fuel_fluid: 'WATER', ox_fluid: 'WATER', dp_bar: [2, 4, 6, 8, 10, 12, 16, 20] }, 'Cold-flow prediction'];

  /* ---------- drawing in pixels, for schematics: y runs down ---------- */
  const px = d => { d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] }); const P = (x, y) => [x, d.H - y];
    const A = { P,
      line: (pts, o) => d.path(pts.map(p => P(p[0], p[1])), Object.assign({ same: true }, o)),
      box: (x, y, w, h, o) => d.path([P(x, y), P(x + w, y), P(x + w, y + h), P(x, y + h)], Object.assign({ fill: '#fff', c: 'ink', same: true }, o)),
      text: (x, y, t, o) => d.textPx(x, y, d.both(t, (o || {}).f), o),
      head: (x, y, dir, c) => { const [ux, uy] = { r: [1, 0], l: [-1, 0], u: [0, -1], d: [0, 1] }[dir]; return d.path([P(x, y), P(x - 8 * ux + 4 * uy, y - 8 * uy + 4 * ux), P(x - 8 * ux - 4 * uy, y - 8 * uy - 4 * ux)], { fill: c || 'var(--ink)', c: 'none', same: true }); },
      flow: (pts, c, o) => { A.line(pts, Object.assign({ c, w: 2.4 }, o)); const [a, b] = pts.slice(-2); A.head(b[0], b[1], b[0] > a[0] ? 'r' : b[0] < a[0] ? 'l' : b[1] > a[1] ? 'd' : 'u', c); },
      gauge: (x, y, f) => { d.circle(x, d.H - y, 9, { fill: '#fff', c: 'ink', f, same: true }); return A.line([[x, y], [x + 5, y - 5]], { c: 'ink' }); },
      tank: (x, y, w, h, fill, f) => { A.box(x, y, w, h, { f }); A.box(x + 1.5, y + h * 0.3, w - 3, h * 0.7 - 1.5, { fill, c: 'none', f }); },
    };
    return A; };

  /* the element of page 6.1 without its sizes, in a frame with room of our own */
  const element = (d, m, pad) => C.injElement(d, m, pad);
  /* one label block in a margin, each line with the key of its input */
  const block = (d, x, y, lines, a) => lines.filter(Boolean).forEach((l, i) => d.textPx(x, y + 16 * i, d.both(l[0], l[1]), { a: a || 'start', c: l[2], f: l[1], b: l[3] }));
  const elSub = t => m => t + (m.cfg.orifice_injector ? ', one hole of each side, positions and unset lengths are not given' : '');
  /* the element with a block of text for each side: at the left margin on a wide view, under it on a narrow one */
  const elementWith = (d, m, left, right) => {
    const narrow = d.W < 640, n = Math.max(left.length, right.length), e = element(d, m, narrow ? [20, 10, 24 + 16 * (left.length + right.length + 1), 10] : [24, 230, 24, 230]); if (typeof e === 'string') return e;
    if (narrow) block(d, 8, d.H - 16 * (left.length + right.length + 1) + 6, left.concat([['']], right));
    else { const y = Math.max(30, d.H / 2 - 8 * n); block(d, 10, y, left); block(d, d.W - 10, y, right, 'end'); }
    d.textPx(d.W - 6, 14, 'Chamber side →', { a: 'end', c: 'soft' });
    return e;
  };

  /* ================================================================ 6.3 stability: mode shapes ================================================================ */
  /* the textbook shapes of a closed cylinder: Bessel J_m across, cosine along. The eigenvalue is found here, not typed */
  const J = (n, x) => { let s = 0; const N = 24; for (let i = 0; i <= N; i++) { const t = PI * i / N; s += (i === 0 || i === N ? 0.5 : 1) * Math.cos(n * t - x * Math.sin(t)); } return s / N; };
  const roots = {}, root = n => { if (roots[n] == null) { const dj = x => (J(n, x + 1e-4) - J(n, x - 1e-4)); let a = 0.5, b = a; while (b < 12 && dj(a) * dj(b += 0.2) > 0) a = b; for (let i = 0; i < 30; i++) { const c = (a + b) / 2; if (dj(a) * dj(c) > 0) a = c; else b = c; } roots[n] = a; } return roots[n]; };
  const order = name => (/R$/.test(name) ? 0 : parseInt(name, 10));
  const mix = (a, b, t) => 'rgb(' + a.map((v, i) => Math.round(v + (b[i] - v) * t)).join(',') + ')';
  const press = p => mix([247, 247, 247], p > 0 ? [214, 66, 55] : [46, 110, 200], Math.min(1, Math.abs(p)));
  const clock = { ph: 0 }, PLAY = { range: () => [0, 1], get: () => clock.ph, set: v => { clock.ph = v; }, s: 4 };
  const slow = f => fmt(Math.round(f * PLAY.s / 1000) * 1000, 0) + '×';
  const phase = () => Math.cos(2 * PI * clock.ph);
  /* the moment in the cycle, as a handle on a line: pixel frame or not, given in drawing units */
  const timeline = (d, x0, x1, y) => { d.path([[x0, y], [x1, y]], { c: 'line', w: 2, same: true }); d.drag(x0 + (x1 - x0) * clock.ph, y, { axis: 'x', on: v => { clock.ph = Math.max(0, Math.min(0.999, (v - x0) / (x1 - x0))); V.draw(); } }); };

  /* the pattern across the chamber at (cx, cy), radius R, in drawing units */
  const disc = (d, cx, cy, R, name) => {
    const n = order(name), a = root(n), NR = 9, NT = 40, amp = phase() / (n ? Math.abs(J(n, Math.min(a, root(n)))) : 1);
    for (let i = 0; i < NR; i++) { const r0 = R * i / NR, r1 = R * (i + 1) / NR, j = J(n, a * (i + 0.5) / NR);
      for (let k = 0; k < (n ? NT : 1); k++) { const pt = (r, t) => [cx + r * Math.sin(t), cy + r * Math.cos(t)];
        let pts; if (n) { const t0 = 2 * PI * k / NT, t1 = 2 * PI * (k + 1) / NT; pts = [pt(r0, t0), pt(r1, t0), pt(r1, (t0 + t1) / 2), pt(r1, t1), pt(r0, t1)]; } else pts = Array.from({ length: 41 }, (_, q) => pt(r1, 2 * PI * q / 40)).concat(Array.from({ length: 41 }, (_, q) => pt(r0, -2 * PI * q / 40)));
        const col = press(j * amp * (n ? Math.cos(n * (2 * PI * (k + 0.5) / NT)) : 1)); d.path(pts, { fill: col, c: col, w: 0.6, same: true }); } }
    d.circle(cx, cy, R, { c: 'ink', w: 1.8, f: 'n', same: true });
    if (n) for (let k = 0; k < n; k++) { const t = (k + 0.5) * PI / n; d.path([[cx - R * Math.sin(t), cy - R * Math.cos(t)], [cx + R * Math.sin(t), cy + R * Math.cos(t)]], { c: 'ink', dash: '4 3', same: true }); }
    else { let r = a * 0.5; while (J(0, r) > 0 && r < a) r += 0.02; d.circle(cx, cy, R * r / a, { c: 'ink', dash: '4 3', same: true }); }
  };
  const LONG = { T: ' tangential', R: ' radial', L: ' longitudinal' }, modeName = k => k.slice(0, -1) + (k[0] === '1' ? 'st' : k[0] === '2' ? 'nd' : 'rd') + LONG[k.slice(-1)];
  /* a row, or two rows on a narrow view, of discs. info(name) gives the lines under one */
  const discs = (d, D, names, info) => {
    const narrow = d.W < 560, cols = narrow && names.length > 3 ? 2 : names.length, rows = Math.ceil(names.length / cols), lines = Math.max(...names.map(k => info(k).length)), w = d.W / cols, h = (d.H - 34) / rows, R = Math.max(20, Math.min(w / 2 - 6, (h - 16 * lines - (narrow ? 38 : 24)) / 2));
    const A = px(d);
    names.forEach((k, i) => { const cx = w * (i % cols + 0.5), y = h * Math.floor(i / cols), cy = y + 18 + R; A.text(cx, y + 14, narrow ? k : modeName(k), { b: 1, f: 'n' }); disc(d, cx, d.H - cy, R, k); info(k).forEach((l, j) => A.text(cx, cy + R + 16 + 16 * j, l[0], { c: l[1], f: l[2] || 'n' })); });
    return A;
  };
  const key = (d, A, mmD) => { timeline(d, d.W / 2 - 80, d.W / 2 + 80, d.W < 560 ? 26 : 12); A.text(8, d.H - 8, 'Red: pressure up, blue: down', { a: 'start', c: 'soft' }); if (d.W >= 560) A.text(d.W - 8, d.H - 8, 'Bore Ø' + mm(mmD, 1) + ', dashed: no pressure change', { a: 'end', c: 'soft' }); };
  const acoustic = f => withd((d, m, r) => (r.acoustics && r.acoustics.modes ? f(d, m, r.acoustics, r) : 'No acoustic modes for this design.'), ...STAB);
  const across = { id: 'across', title: 'Modes across the chamber', sub: () => 'seen from the chamber, textbook shapes of a closed cylinder', h: 300, wide: true, play: PLAY, noScale: true, box: m => [m.xmin, 0, m.xmin + 0.6 * m.rAt(m.xmin), m.rAt(m.xmin)],
    draw: acoustic((d, m, ac) => {
      const names = ['1T', '2T', '1R'].filter(k => ac.modes[k]); if (!names.length) return 'No transverse modes for this design.';
      const A = discs(d, ac.D_mm, names, k => [[hz(ac.modes[k])], [(d.W < 560 ? '' : 'played ') + slow(ac.modes[k]) + ' slower', 'soft']]); key(d, A, ac.D_mm);
    }) };
  /* the longitudinal pattern on the real contour, injector face to throat */
  const chamberMode = (d, m, q, x0, xe, yc, H, L) => {
    const N = 60, X = f => x0 + (xe - x0) * f, r = f => m.rAt(m.xmin + (m.xt - m.xmin) * f) / m.rAt(m.xmin) * H, amp = phase();
    for (let i = 0; i < N; i++) { const a = i / N, b = (i + 1) / N, col = press(Math.cos(q * PI * Math.min(1, (a + b) / 2 * (m.xt - m.xmin) / L)) * amp); d.path([[X(a), yc - r(a)], [X(b), yc - r(b)], [X(b), yc + r(b)], [X(a), yc + r(a)]], { fill: col, c: col, w: 0.6, same: true }); }
    const edge = s => Array.from({ length: N + 1 }, (_, i) => [X(i / N), yc + s * r(i / N)]); d.path(edge(1), { c: 'ink', w: 1.6, same: true }); d.path(edge(-1), { c: 'ink', w: 1.6, same: true }); d.path([[x0, yc - H], [x0, yc + H]], { c: 'ink', w: 2.4, same: true });
    for (let k = 0; k < q; k++) { const f = (k + 0.5) / q * L / (m.xt - m.xmin); if (f < 1) d.path([[X(f), yc - r(f)], [X(f), yc + r(f)]], { c: 'ink', dash: '4 3', same: true }); }
  };
  const along = { id: 'along', title: 'Modes along the chamber', sub: () => 'half waves from the injector face to the throat, closed at both ends', h: 250, wide: true, play: PLAY, noScale: true, box: m => [m.xmin, 0, m.xt, m.rAt(m.xmin)], left: true,
    draw: acoustic((d, m, ac) => {
      const names = ['1L', '2L'].filter(k => ac.modes[k]); if (!names.length) return 'No longitudinal modes for this design.';
      const A = px(d), narrow = d.W < 560, n = names.length, w = narrow ? d.W : d.W / n, h = narrow ? (d.H - 30) / n : d.H - 30;
      names.forEach((k, i) => {
        const ox = narrow ? 0 : w * i, oy = narrow ? h * i : 0, x0 = ox + 18, xe = ox + w - 18, H = Math.max(16, Math.min((h - 64) / 2, (xe - x0) * m.rAt(m.xmin) / (m.xt - m.xmin))), yc = oy + 24 + H;
        A.text(ox + w / 2, oy + 14, modeName(k) + ', ' + hz(ac.modes[k]), { b: 1, f: 'n' });
        chamberMode(d, m, parseInt(k, 10), x0, xe, d.H - yc, H, ac.L_mm);
        A.text(x0, yc + H + 16, 'Injector face', { a: 'start', c: 'soft' }); A.text(xe, yc + H + 16, 'Throat', { a: 'end', c: 'soft' });
        A.text(ox + w / 2, yc + H + 32, (narrow ? '' : 'Length ' + mm(ac.L_mm, 1) + ', ') + 'played ' + slow(ac.modes[k]) + ' slower', { c: 'soft', f: 'n' });
      });
      timeline(d, d.W / 2 - 80, d.W / 2 + 80, 12);
    }) };

  /* ---------- the chug loop: tank, line, injector, chamber ---------- */
  const chain = { id: 'chain', title: 'The feed and chamber loop', sub: () => 'schematic', h: 300, wide: true, noScale: true,
    draw: withd((d, m, s) => {
      const F = feed(m); if (!F.ox || !F.fuel) return 'The feed has no pressures for this design.';
      const A = px(d), narrow = d.W < 640, W = d.W, x = f => 8 + (W - 16) * f, y = narrow ? { ox: 56, fuel: 160 } : { ox: 66, fuel: 190 }, hh = 44, yb = d.H - 48;
      const cx0 = x(narrow ? 0.76 : 0.72), cw = x(1) - cx0;
      A.box(cx0, y.ox - 32, cw, y.fuel - y.ox + 64, { fill: GAS, f: 'n' });
      A.text(cx0 + cw / 2, (y.ox + y.fuel) / 2 - 14, 'Chamber', { b: 1 }); A.text(cx0 + cw / 2, (y.ox + y.fuel) / 2 + 4, bar(pc(m), 1), { f: 'pc' });
      A.text(cx0 + cw / 2, (y.ox + y.fuel) / 2 + 24, narrow ? 'gas ' + fmt(s.theta_g_ms, 2) + ' ms' : 'Gas stays ' + fmt(s.theta_g_ms, 2) + ' ms', { c: 'soft' });
      for (const k of ['ox', 'fuel']) {
        const f = F[k], Y = y[k], tw = narrow ? 44 : 70, tx = x(0), ix = x(narrow ? 0.46 : 0.46), iw = narrow ? 44 : 84, before = f.delivery - f.injector_requirement;
        A.tank(tx, Y - hh / 2, tw, hh, TINT[k]); A.text(tx, Y - hh / 2 - 8, Name(m, k) + ' supply', { a: 'start', c: INK[k] }); A.text(tx, Y + hh / 2 + 16, bar(f.delivery, 0), { a: 'start' });
        A.flow([[tx + tw, Y], [ix, Y]], INK[k]); A.flow([[ix + iw, Y], [cx0, Y]], INK[k]);
        A.box(ix, Y - 17, iw, 34, { fill: V.COL.shell, f: k === 'ox' ? 'dpo' : 'dpf' }); A.text(ix + iw / 2, Y + 4, narrow ? 'Inj' : 'Injector', { f: k === 'ox' ? 'dpo' : 'dpf' });
        A.text(ix + iw / 2, Y - 25, (narrow ? 'Δp ' : 'Injector Δp ') + dbar(f.injector_dp, 1), { f: k === 'ox' ? 'dpo' : 'dpf' }); A.text(ix + iw / 2, Y + 34, 'Δp/pc ' + fmt(s['dp_' + k + '_over_pc'], 2), { f: k === 'ox' ? 'dpo' : 'dpf', b: 1 });
        if (!narrow) { A.text((tx + tw + ix) / 2, Y - 10, (k === 'fuel' && m.cfg.cooling ? 'Lines and jacket ' : 'Lines and valves ') + dbar(before, 1)); A.text((tx + tw + ix) / 2, Y + 18, 'flow ' + flow(f.mdot), { c: 'soft' }); }
      }
      A.line([[cx0 + cw / 2, y.fuel + 32], [cx0 + cw / 2, yb], [x(0.52), yb]], { c: 'mod', w: 1.8, dash: '7 4' }); A.flow([[x(0.52), yb], [x(0.52), y.fuel + 42]], 'var(--mod)', { dash: '7 4' });
      A.text(W / 2, d.H - 28, narrow ? 'A pressure rise cuts the flow' : 'A rise of chamber pressure cuts both flows, and the gas that is missing later lets it fall', { c: 'mod' });
      A.text(W / 2, d.H - 8, 'Gain sum ' + fmt(s.gain_sum, 2) + (s.unconditionally_stable ? ', below 1: stable at any lag' : narrow ? ', above 1: lag decides' : ', above 1: the time lag decides'), { b: 1, c: s.unconditionally_stable ? 'ink' : 'bad', f: 'dpo dpf' });
    }, ...STAB) };
  const lags = { id: 'lags', title: 'The lags in time', sub: () => 'one time scale', h: 220, wide: true, noScale: true,
    draw: withd((d, m, s) => {
      const L = s.lag || {}, rows = [['Gas stays in the chamber', s.theta_g_ms, '#9aa3af', 'n'], ['Combustion lag', L.tau_ms, 'var(--mod)', 'n'], ['Longest lag that stays stable', isFinite(L.tau_crit_ms) ? L.tau_crit_ms : null, '#5c9e6a', 'dpo dpf']].filter(r => isNum(r[1]));
      if (!rows.length) return 'No lags for this design.';
      const narrow = d.W < 560, max = Math.max(...rows.map(r => r[1])) * 1.15;
      d.frame(0, 0, max, rows.length, { free: true, pad: [8, 20, narrow ? 82 : 66, 20] }); d.ticks({ x: 'Time, ms', nx: narrow ? 4 : 8 });
      rows.forEach((r, i) => { const top = rows.length - i; d.path([[0, top - 0.86], [r[1], top - 0.86], [r[1], top - 0.46], [0, top - 0.46]], { fill: r[2], c: 'ink', f: r[3] }); d.textPx(d.X(0) + 2, d.Y(top - 0.32), d.both(r[0] + ', ' + fmt(r[1], r[1] < 1 ? 3 : 2) + ' ms', r[3]), { a: 'start', f: r[3] }); });
      if (L.source) { const t = L.applies ? 'Lag from ' + L.source : 'The combustion lag was measured on another element and does not apply here'; const w = narrow ? ['The combustion lag was measured on', 'another element, so it only indicates'] : [t.length > 130 ? t.slice(0, t.indexOf('.')) : t]; (L.applies && narrow ? [] : w).forEach((l, i) => d.textPx(d.W / 2, d.H - 18 + 14 * i - (narrow ? 2 : -12), l, { c: 'soft' })); }
    }, ...STAB) };
  const loops = { when: has };
  V.add('6.3', [Object.assign({}, loops, across), Object.assign({}, loops, along), Object.assign({}, loops, chain)]);
  V.add('6.3/chug', [Object.assign({}, loops, chain), Object.assign({}, loops, lags)]);

  /* ---------- high frequency: which modes grow, against the lag, and the devices on the face ---------- */
  const TONE = { grows: 'bad', 'may grow': 'mod', decays: 'ink' };
  const hfd = f => withd((d, m, r) => (r.high_frequency && r.high_frequency.modes.length ? f(d, m, r.high_frequency, r) : 'The high-frequency screen has no modes for this design.'), ...INJ);
  const screen = { id: 'screen', title: 'Which modes the screen lets grow', sub: () => 'textbook shapes of a closed cylinder', h: 340, wide: true, play: PLAY, noScale: true, box: m => [m.xmin, 0, m.xmin + 0.6 * m.rAt(m.xmin), m.rAt(m.xmin)],
    draw: hfd((d, m, h) => {
      const by = {}; h.modes.forEach(q => { by[q.mode] = q; }); const names = ['1T', '2T', '3T', '1R'].filter(k => by[k]); if (!names.length) return 'No transverse modes in the screen.';
      const info = k => { const q = by[k], c = q.cavity && q.cavity.result; return [[hz(q.f_hz)], [q.result || 'no n and tau', TONE[q.result], 'hfn hft']].concat(q.cavity ? [['with cavities: ' + (c || 'not known'), TONE[c], 'hfca hfcd hfch']] : []); };
      const A = discs(d, h.chamber.diameter_mm, names, info); key(d, A, h.chamber.diameter_mm);
    }) };
  const freq = { id: 'freq', title: 'Modes against the most sensitive frequency', sub: () => 'frequency axis', h: 240, wide: true, noScale: true,
    draw: hfd((d, m, h) => {
      const q = h.combustion, narrow = d.W < 560, fmax = Math.max(...h.modes.map(x => x.f_hz)) * 1.08;
      d.frame(0, 0, fmax, 1, { free: true, pad: [26, 24, 48, 24] }); d.ticks({ x: 'Frequency, Hz', nx: narrow ? 4 : 8 });
      if (q.tau_ms != null) { const f = t => 1 / (2 * t * 1e-3), a = f(q.tau_ms * (1 + q.spread)), b = Math.min(fmax, f(q.tau_ms * (1 - q.spread)));
        d.path([[a, 0], [b, 0], [b, 1], [a, 1]], { fill: 'color-mix(in srgb, var(--mod) 16%, #fff)', c: 'none', f: 'hft' }); d.path([[q.sensitive_hz, 0], [q.sensitive_hz, 1]], { c: 'mod', w: 2, dash: '6 3', f: 'hft' });
        d.textPx(d.W - 8, 16, d.both('Most sensitive ' + hz(q.sensitive_hz) + (narrow ? '' : ', band: lag ' + fmt(100 * q.spread, 0) + ' % either way'), 'hft'), { a: 'end', c: 'mod', f: 'hft' }); }
      const l = h.modes.slice().sort((a, b) => a.f_hz - b.f_hz);
      l.forEach((x, i) => { const y = 0.34 + 0.2 * (i % 3), c = x.result === 'grows' ? 'bad' : x.result === 'may grow' ? 'mod' : 'ink'; d.path([[x.f_hz, 0], [x.f_hz, y]], { c, w: 2.5, f: 'n' }); d.circle(x.f_hz, y, 3.5 / d.s, { fill: '#fff', c, w: 2 }); d.textPx(d.X(x.f_hz), d.Y(y) - 9, x.mode, { b: 1, c, f: 'n' }); });
    }) };
  const hfc = m => inj(m).high_frequency || {};
  const devices = { id: 'dev', title: 'Cavities and baffle', sub: m => (hfc(m).cavity ? 'cavities drawn as one slot round the rim, the shape is not set' : 'baffle blades'), h: 320, wide: true, when: m => has(m) && !!(hfc(m).cavity || hfc(m).baffle), box: m => [m.xmin, 0, m.xmin + 0.6 * m.rAt(m.xmin), m.rAt(m.xmin)],
    draw(d, m) {
      const R = m.rAt(m.xmin), c = hfc(m).cavity, b = hfc(m).baffle, L = b ? b.length * 1e3 : 0, dep = c ? c.depth * 1e3 : 0, slot = c ? R * (1 - Math.sqrt(1 - c.area_fraction)) : 0, narrow = d.W < 560, gap = 0.5 * R, len = Math.max(L, R * 0.8);
      const sx = 2 * R + gap + dep; d.frame(-R, -R, sx + len, R, { pad: [28, 16, 44, 16] });
      d.circle(0, 0, R, { fill: '#e4e7ec', c: 'ink', w: 1.8 });
      if (c) { d.circle(0, 0, R - slot, { c: 'mod', w: 1.4, f: 'hfca' }); d.circle(0, 0, R - slot / 2, { c: 'mod', w: Math.max(1, slot * d.s), op: 0.5, f: 'hfca' }); }
      if (b) for (let i = 0; i < b.blades; i++) { const t = 2 * PI * i / b.blades; d.path([[0, 0], [R * Math.sin(t), R * Math.cos(t)]], { c: 'ink', w: 4, f: 'hfbn' }); }
      /* the section along the axis, face at the left */
      const x = sx, rect = (a, e, u, v, fill, f) => d.path([[x + a, u], [x + e, u], [x + e, v], [x + a, v]], { fill, c: 'ink', f });
      rect(0, len, -R, R, GAS); rect(-dep - 2, 0, -R, R, d.hatch(V.COL.shell));
      if (c) for (const s of [1, -1]) rect(-dep, 0, s * R, s * (R - slot), GAS, 'hfcd hfca');
      if (b) { rect(0, L, -0.02 * R, 0.02 * R, V.COL.shell, 'hfbl'); if (b.blades !== 2) rect(0, L, R - 0.04 * R, R, V.COL.shell, 'hfbl'); d.dim([x, -R], [x + L, -R], -16, 'Blade ' + mm(L, 1), { along: 'x', f: 'hfbl' }); }
      if (c) { d.dim([x - dep, R], [x, R], 12, (narrow ? '' : 'Cavity depth ') + mm(dep, 1), { along: 'x', f: 'hfcd' }); d.textPx(d.X(0), d.H - 6, d.both((narrow ? 'Slot ' : 'Open area ' + fmt(100 * c.area_fraction, 0) + ' % of the face, slot ') + mm(slot, 1), 'hfca'), { f: 'hfca', c: 'mod' }); }
      if (b) d.textPx(d.X(0), 16, d.both(b.blades + (b.blades === 1 ? ' blade' : ' blades'), 'hfbn'), { f: 'hfbn' });
      d.textPx(d.W - 6, 16, 'Bore Ø' + mm(2 * R, 1), { a: 'end', c: 'soft' });
    } };
  V.add('6.3/hf', [Object.assign({}, loops, screen), Object.assign({}, loops, freq), devices]);

  /* ================================================================ 6.5 orifice calculator ================================================================ */
  const ORI = { fluid: 'water', mdot: 0.5, n: 24, p_up: 40e5, p_down: 30e5, T: 293.15, l_over_d: 5 };      /* the form's start values, run once so that the page opens with a result */
  const ori = f => (d, m) => {
    let t = m.task('orifice', 'orifice', ORI); if (!t) t = m.task('orifice', 'orifice', ORI, { run: true, label: 'Orifice sizing', stage: 'injector' });
    if (!t) return 'Press Size to see the orifice.'; if (t.err) return 'The orifice sizing has no result. The card below says why.'; const r = t.d || t.prev; return r ? f(d, m, r, t.params || ORI) : 'Calculating the orifice.';
  };
  const cc = r => (r.K > 0 && r.Cd_cavitating ? r.Cd_cavitating / Math.sqrt(r.K) : null);      /* the contraction coefficient the server used */
  const orifice = { id: 'ori', title: 'One hole, cut along its axis', h: 320, wide: true,
    sub: (m, d) => 'to scale, the stream inside is a sketch',
    draw: ori((d, m, r, p) => {
      const D = r.d_hole * 1e3, known = r.l_over_d != null, L = (known ? r.l_over_d : 5) * D, k = cc(r), dv = k ? D * Math.sqrt(k) : D, cav = r.cavitating, gas = r.regime !== 'liquid', narrow = d.W < 560;
      const up = 1.8 * D, out = 3 * D, H = 2.1 * D, x0 = -up, x1 = L + out;
      d.frame(x0, -H, x1, H, { pad: [30, narrow ? 12 : 120, 52, narrow ? 12 : 110] });
      const fill = gas ? '#e6e9ef' : WATER;
      d.path([[x0, -H], [0, -H], [0, H], [x0, H]], { fill, c: 'none' });
      for (const s of [1, -1]) d.path([[0, s * D / 2], [L, s * D / 2], [L, s * H], [0, s * H]], { fill: d.hatch(V.COL.shell), c: 'ink', w: 1.4, dash: known ? null : '6 4', f: 'l_over_d' });
      d.path([[0, D / 2], [L, D / 2], [L, -D / 2], [0, -D / 2]], { fill, c: 'none' });
      /* the jet: it contracts after the sharp edge, then fills the hole again unless it cavitates */
      const xv = Math.min(0.55 * D, L * 0.4), xr = cav ? L : Math.min(L, 2 * D), rv = dv / 2, jet = cav ? rv : D / 2;
      if (k) for (const s of [1, -1]) { d.path([[0, s * D / 2], [xv, s * rv], [xr, s * (cav ? rv : D / 2)], [xr, s * D / 2]], { fill: cav ? '#fff' : 'color-mix(in srgb, var(--mod) 14%, #fff)', c: 'mod', dash: '4 3' }); }
      d.path([[L, jet], [x1, jet * 1.06], [x1, -jet * 1.06], [L, -jet]], { fill, c: 'ink' }); d.axis();
      for (const u of [-1.2 * D, 0, 1.2 * D]) { const b = [-0.35 * up, u * 0.35], t = Math.atan2(b[1] - u, b[0] - x0 * 0.85), at = (a, n) => [b[0] - (a * Math.cos(t) + n * Math.sin(t)) / d.s, b[1] - (a * Math.sin(t) - n * Math.cos(t)) / d.s]; d.path([[x0 * 0.85, u], b], { c: 'ink', w: 1.4 }); d.path([b, at(9, 4), at(9, -4)], { fill: 'var(--ink)', c: 'none' }); }
      d.dim([L, -D / 2], [L, D / 2], 22, 'Ø ' + mm(D, 3), { side: 1, f: 'd' });
      if (known) d.dim([0, -H], [L, -H], -22, (narrow ? '' : 'Length ') + mm(L, 2) + (narrow ? '' : ', L/d ' + fmt(r.l_over_d, 1)), { along: 'x', f: 'l_over_d' }); else d.textPx(d.X(L / 2), d.Y(-H) + 16, 'Length not given', { c: 'soft', f: 'l_over_d' });
      if (k) d.note(xv, rv, narrow ? 0 : 40, -(H - rv) * d.s * 0.55, cav ? 'Vapour round the stream, area ' + fmt(k, 2) + ' of the hole' : 'Stream narrows to ' + fmt(k, 2) + ' of the area', { f: 'cd' });
      d.textPx(6, 16, 'Inlet ' + bar(p.p_up != null ? p.p_up : r.p_up, 2), { a: 'start', f: 'p_up' }); d.textPx(d.W - 6, 16, 'Outlet ' + bar(r.p_down, 2), { a: 'end', f: 'p_down' });
      d.textPx(6, d.H - 6, (gas ? r.regime : r.fluid[0].toUpperCase() + r.fluid.slice(1)) + ', ' + TT(r.T), { a: 'start', f: 'T' });
      d.textPx(d.W - 6, d.H - 6, flow(r.mdot_hole || r.mdot / r.n_holes) + ' per hole, ' + r.n_holes + ' holes', { a: 'end', f: 'mdot n' });
      if (r.velocity != null && !narrow) d.note(L + out * 0.55, -jet * 0.5, 10, (H + jet * 0.5) * d.s * 0.55, fmt(r.velocity, 1) + ' m/s mean, Cd ' + fmt(r.Cd, 3), { f: 'cd' });
      else d.textPx(d.W / 2, narrow ? 32 : 16, 'Cd ' + fmt(r.Cd, 3), { f: 'cd' });
    }) };
  const cdk = { id: 'cdk', title: 'Flow coefficient against cavitation number', sub: () => 'the lower line sets the flow', h: 280, wide: true, noScale: true,
    draw: ori((d, m, r) => {
      const k = cc(r); if (!k || r.Cd_noncavitating == null) return r.regime === 'liquid' ? 'The cavitation line needs a correlated flow coefficient and a vapour pressure. Take Cd from length / diameter to see this.' : 'This is for liquids.';
      const K = r.K, nc = r.Cd_noncavitating, Kc = (nc / k) ** 2, xmax = Math.max(K, Kc) * 1.5, ymax = Math.max(1, nc * 1.2), narrow = d.W < 560;
      d.frame(1, 0, xmax, ymax, { free: true, pad: [28, 24, 44, 46] }); d.ticks({ x: 'Cavitation number K = (p1 − pv) / (p1 − p2)', y: 'Cd', nx: narrow ? 4 : 8 });
      const curve = Array.from({ length: 60 }, (_, i) => { const x = 1 + (xmax - 1) * i / 59; return [x, Math.min(ymax, k * Math.sqrt(x))]; });
      d.path(curve.filter(q => q[1] < ymax), { c: 'soft', dash: '5 3' }); d.path([[1, nc], [xmax, nc]], { c: 'soft', dash: '5 3', f: 'l_over_d' });
      d.path(curve.map(q => [q[0], Math.min(q[1], nc)]), { c: 'mod', w: 3 });
      d.circle(K, r.Cd, 5 / d.s, { fill: 'var(--mod)', c: 'ink' });
      d.note(K, r.Cd, -20, 34, 'This hole, K ' + fmt(K, 2) + ', Cd ' + fmt(r.Cd, 3), { f: 'p_up p_down' });
      d.textPx(d.X(xmax) - 4, d.Y(nc) - 8, 'No cavitation, Cd ' + fmt(nc, 3), { a: 'end', f: 'l_over_d' });
      d.textPx(d.X(1) + 8, d.Y(0.12 * ymax), 'Left of K ' + fmt(Kc, 2) + ': cavitating', { a: 'start', c: 'soft' });
    }) };
  V.add('6.5', [orifice, cdk]);

  /* ================================================================ 6.10 cold flow ================================================================ */
  const dpDesign = (m, k) => (feed(m)[k] || {}).injector_dp, atDp = (rows, field, dp) => { const x = rows.map(r => r.dp_bar); return dp < x[0] || dp > x[x.length - 1] ? null : C.interp(x, rows.map(r => r[field]), dp); };
  const nEl = m => inj(m).n_elements, cold = f => withd(f, ...COLD);
  const F_INJ = { ox: 'ox_injector_kg_s', fuel: 'fuel_injector_kg_s' };
  /* the rig: water supply with its gauge, the injector head, the catch tank */
  const rig = { id: 'rig', title: 'The water flow stand', sub: () => 'schematic, one circuit at a time, at the design pressure drop', h: 270, wide: true, noScale: true,
    draw: cold((d, m, r) => {
      const A = px(d), narrow = d.W < 640, W = d.W, rows = ['ox', 'fuel'], h = (d.H - 26) / 2;
      rows.forEach((k, i) => {
        const top = h * i + 4, Y = top + 56, tw = narrow ? 50 : 90, tx = 10, ix = W * (narrow ? 0.55 : 0.5), iw = narrow ? 40 : 60, cx = W - (narrow ? 70 : 170), cw = narrow ? 58 : 100, dp = dpDesign(m, k), md = dp && atDp(r.rows, F_INJ[k], dp / 1e5), f = k === 'ox' ? 'dpo' : 'dpf';
        A.text(tx, top + 12, Name(m, k) + ' circuit with water', { a: 'start', b: 1, c: INK[k] });
        A.tank(tx, Y - 30, tw, 56, WATER, f);
        A.flow([[tx + tw, Y], [ix, Y]], '#3f86ad'); const gx = (tx + tw + ix) / 2; A.line([[gx, Y], [gx, Y - 14]], { c: 'ink' }); A.gauge(gx, Y - 22, f);
        A.text(gx + 16, Y - 20, (narrow ? '' : 'Gauge ') + (dp ? C.barT(dp / 1e5, 1, '(g)') : ''), { a: 'start', f });
        A.box(ix, Y - 20, iw, 40, { fill: V.COL.shell, f: 'n' }); A.box(ix + 4, Y - 6, iw - 8, 12, { fill: WATER, c: 'none' });
        A.text(ix + iw / 2, Y + 38, narrow ? 'Injector' : 'Injector, ' + (nEl(m) ? nEl(m) + (nEl(m) === 1 ? ' element' : ' elements') : 'all holes'), { f: 'n' });
        for (const s of [-1, 0, 1]) A.line([[ix + iw, Y + s * 4], [cx + cw * (0.35 + 0.12 * s), Y + 10]], { c: '#3f86ad', w: 2 });
        A.tank(cx, Y - 4, cw, 44, WATER); A.text(cx + cw / 2, Y + 56, 'Catch tank', { c: 'soft' });
        A.text(cx + cw / 2, Y - 14, md == null ? 'not tabulated' : flow(md), { b: 1, f });
        if (!narrow) A.text(cx - 12, Y + 36, 'Open to air', { a: 'end', c: 'soft' });
      });
      A.text(W / 2, d.H - 6, (narrow ? 'Water, ' : 'Predicted flow of water at ') + TT(r.T) + ', discharging to ambient air', { c: 'soft' });
    }) };
  /* what a test of one circuit finds: its flow area */
  const cda = { id: 'cda', title: 'What the test measures', sub: elSub('one element, cut: the flow area of each side'), h: 340, wide: true,
    draw: cold((d, m, r) => {
      const n = nEl(m), a = k => r.injector_cda[k] * 1e6, t = cfTask(m), lines = k => { const meas = t && t.circuits && t.circuits[k];
        return [[Name(m, k), null, INK[k], 1], ['Design CdA ' + fmt(a(k), 2) + ' mm²', k === 'ox' ? 'cdo dpo' : 'cdf dpf'], n ? ['per element ' + fmt(a(k) / n, 3) + ' mm²', 'n'] : null, [meas ? 'Measured ' + fmt(meas.cda_mm2, 2) + ' mm²' : 'Not yet tested', 'n', meas ? 'mod' : 'soft']]; };
      const e = elementWith(d, m, lines('fuel'), lines('ox')); if (typeof e === 'string') return e;
    }) };
  /* the reduced test points of the card, if any were reduced for this design */
  const cfTask = m => { const a = m.task('cfred', 'cold_flow_reduction', {}); if (!a || !a.params) return null; const t = m.task('cfred', 'cold_flow_reduction', a.params); return t && !t.old && t.d ? t.d : null; };
  V.add('6.10', [Object.assign({ when: has }, rig), Object.assign({ when: has }, cda)]);

  /* ---- 6.10/water: one element with water against the hot flow ---- */
  const water = { id: 'water', title: 'One element: water against the engine', sub: elSub('cut along its axis, the same pressure drop'), h: 360, wide: true,
    draw: cold((d, m, r) => {
      const n = nEl(m) || 1, side = k => { const dp = dpDesign(m, k), md = dp && atDp(r.rows, F_INJ[k], dp / 1e5), hot = (feed(m)[k] || {}).mdot, f = k === 'ox' ? 'dpo' : 'dpf';
        return [[Name(m, k), null, INK[k], 1], ['Drop ' + (dp ? dbar(dp, 1) : 'not set'), f], ['Water ' + (md == null ? 'not tabulated' : flow(md / n)), 'n', 'mod', 1], ['In the engine ' + flow(hot / n), 'n'], md == null ? null : ['Water / engine ' + fmt(md / hot, 2), 'n', 'soft']]; };
      const e = elementWith(d, m, side('fuel'), side('ox')); if (typeof e === 'string') return e;
      d.textPx(8, 14, nEl(m) ? 'Flow per element, ' + n + ' elements' : 'Flow of the whole circuit', { a: 'start', c: 'soft' });
    }) };
  const drop = { v: null };
  const series = { id: 'series', title: 'Fuel through the jacket and then the injector', sub: () => 'schematic, water, drag the handle to change the total pressure drop', h: 280, wide: true, noScale: true, box: m => [m.xmin, 0, m.xmax, m.rmax],
    when: m => has(m) && !!m.cfg.cooling,
    play: { range: m => [2, 20], get: () => drop.v, set: v => { drop.v = v; }, s: 8 },
    draw: cold((d, m, r) => {
      const rows = r.rows.filter(q => q.jacket_ok && q.fuel_jacket_plus_injector_kg_s != null); if (!rows.length) return 'The jacket is not in the cold-flow prediction.';
      const lo = r.rows[0].dp_bar, hi = r.rows[r.rows.length - 1].dp_bar, total = Math.max(lo, Math.min(hi, drop.v == null ? dpDesign(m, 'fuel') / 1e5 : drop.v));
      const md = atDp(r.rows, 'fuel_jacket_plus_injector_kg_s', total), jdp = atDp(r.rows, 'jacket_dp_bar', total), idp = total - jdp;
      const A = px(d), narrow = d.W < 640, W = d.W, Y = 92, tw = narrow ? 40 : 80, jx = W * 0.27, jw = W * 0.26, ix = W * 0.66, iw = narrow ? 34 : 60, cx = W - (narrow ? 56 : 130), cw = narrow ? 48 : 90;
      A.tank(10, Y - 30, tw, 56, WATER);
      A.flow([[10 + tw, Y], [jx, Y]], '#3f86ad'); A.flow([[jx + jw, Y], [ix, Y]], '#3f86ad');
      A.box(jx, Y - 22, jw, 44, { fill: V.COL.shell, f: 'liner chan' }); A.line([[jx + 6, Y], [jx + jw - 6, Y]], { c: WATER, w: 12 }); A.text(jx + jw / 2, Y + 40, narrow ? 'Jacket' : 'Cooling jacket', { f: 'chan' });
      A.box(ix, Y - 20, iw, 40, { fill: V.COL.shell, f: 'n' }); A.text(ix + iw / 2, Y + 40, 'Injector', { f: 'n' });
      for (const s of [-1, 0, 1]) A.line([[ix + iw, Y + s * 4], [cx + cw * (0.35 + 0.12 * s), Y + 10]], { c: '#3f86ad', w: 2 });
      A.tank(cx, Y - 4, cw, 44, WATER);
      for (const x of [(10 + tw + jx) / 2, (jx + jw + ix) / 2]) { A.line([[x, Y], [x, Y - 14]], { c: 'ink' }); A.gauge(x, Y - 22); }
      A.text((10 + tw + jx) / 2, Y - 40, C.barT(total, 1, '(g)'), { b: 1 }); A.text((jx + jw + ix) / 2, Y - 40, C.barT(idp, 1, '(g)'), { b: 1 });
      A.text(cx + cw / 2, Y - 14, flow(md), { b: 1, c: 'mod' });
      /* the pressure falls along the path */
      const P0 = 160, P1 = d.H - 34, Yp = v => P1 - (P1 - P0) * v / total, pts = [[10 + tw / 2, Yp(total)], [jx, Yp(total)], [jx + jw, Yp(idp)], [ix, Yp(idp)], [ix + iw, Yp(0)], [cx + cw / 2, Yp(0)]];
      A.line(pts.concat([[10 + tw / 2, P1]]), { fill: 'color-mix(in srgb, var(--mod) 14%, #fff)', c: 'none', same: true }); A.line(pts, { c: 'mod', w: 2.4 }); A.line([[10, P1], [W - 10, P1]], { c: 'line' });
      A.text(jx + jw * 0.8, Yp(total) - 4, 'Jacket ' + C.barT(jdp, 1), { f: 'chan' }); A.text(ix + iw + 6, Yp(idp) - 6, (narrow ? '' : 'Injector ') + C.barT(idp, 1), { a: 'start', f: 'dpf' });
      A.text(W / 2, d.H - 20, 'Pressure along the path, total ' + C.barT(total, 1), { c: 'soft' });
      d.path([[W * 0.2, 8], [W * 0.8, 8]], { c: 'line', w: 2, same: true });
      d.drag(W * (0.2 + 0.6 * (total - lo) / (hi - lo)), 8, { axis: 'x', on: v => { drop.v = lo + (hi - lo) * Math.max(0, Math.min(1, (v / W - 0.2) / 0.6)); V.draw(); } });
    }) };
  V.add('6.10/water', [Object.assign({ when: has }, water), series]);

  /* ---- 6.10/test: how the readings are taken, and measured against design ---- */
  const readings = { id: 'read', title: 'The three kinds of reading', sub: () => 'schematic', h: 200, wide: true, noScale: true, when: has,
    draw(d) {
      const A = px(d), narrow = d.W < 640, W = d.W, n = 3, w = narrow ? W : W / n, h = narrow ? d.H / n : d.H;
      [['zero', 'zero: valve shut', 'reads the gauge offset'], ['line', 'line: injector off', 'reads the loss of the line'], ['test', 'test: injector on', 'loss and offset are taken off']].forEach(([k, t, s], i) => {
        const ox = narrow ? 0 : w * i, oy = narrow ? h * i : 0, Y = oy + (narrow ? 40 : 100), x = ox + 10, gx = x + w * 0.4, ex = x + w * 0.68;
        if (narrow) A.text(8, oy + 14, t + ', ' + s, { a: 'start' }); else A.text(ox + w / 2, oy + 28, t, { b: 1 });
        A.tank(x, Y - 16, 30, 34, WATER); A.line([[x + 30, Y], [ex, Y]], { c: '#3f86ad', w: 2.4 }); A.line([[gx, Y], [gx, Y - 8]], { c: 'ink' }); A.gauge(gx, Y - 16);
        const vx = x + w * 0.22; A.line([[vx - 7, Y - 7], [vx + 7, Y + 7], [vx + 7, Y - 7], [vx - 7, Y + 7], [vx - 7, Y - 7]], { fill: k === 'zero' ? 'var(--ink)' : '#fff', c: 'ink' });
        if (k === 'test') A.box(ex, Y - 13, 24, 26, { fill: V.COL.shell });
        if (k !== 'zero') for (const u of k === 'test' ? [-6, 0, 6] : [0]) A.line([[ex + (k === 'test' ? 24 : 0), Y + u * 0.3], [ex + 44, Y + 14 + u]], { c: '#3f86ad', w: 2 });
        if (!narrow) A.text(ox + w / 2, Y + 60, s, { c: 'soft' });
      });
    } };
  const measured = { id: 'meas', title: 'Measured against design', sub: () => 'flow against pressure drop, dashed: the design flow area', h: 320, wide: true, noScale: true, when: m => has(m) && !!cfTask(m),
    draw(d, m) {
      const t = cfTask(m); if (!t) return; const keys = ['fuel', 'ox'].filter(k => t.circuits[k]), narrow = d.W < 600;
      const all = keys.flatMap(k => t.circuits[k].points), xmax = Math.max(...all.map(p => p.dp_bar), ...keys.map(k => t.circuits[k].dp_design_bar)) * 1.1, curve = (c, a) => Array.from({ length: 50 }, (_, i) => { const x = xmax * i / 49; return [x, a * 1e-6 * Math.sqrt(2 * c.points[0].rho * x * 1e5)]; });
      const ymax = Math.max(...keys.map(k => curve(t.circuits[k], Math.max(t.circuits[k].cda_mm2, t.circuits[k].design_cda_mm2))[49][1])) * 1.1;
      d.frame(0, 0, xmax, ymax, { free: true, pad: [66, 24, 44, 52] }); d.ticks({ x: 'Pressure drop, ' + ku('P'), y: 'Water flow, ' + ku('M'), nx: narrow ? 4 : 8, fx: v => kd('P', v * 1e5, 0), fy: v => kd('M', v, 2) });
      keys.forEach((k, i) => { const c = t.circuits[k];
        d.path(curve(c, c.design_cda_mm2), { c: INK[k], dash: '6 3', w: 1.6, f: k === 'ox' ? 'cdo' : 'cdf' }); d.path(curve(c, c.cda_mm2), { c: INK[k], w: 2 });
        c.points.forEach(p => d.circle(p.dp_bar, p.mdot, 4 / d.s, { fill: INK[k], c: 'ink' }));
        d.textPx(8, 14 + 16 * i, Name(m, k) + ': CdA ' + fmt(c.cda_mm2, 2) + ' measured, ' + fmt(c.design_cda_mm2, 2) + ' mm² design (' + (c.ratio >= 1 ? '+' : '−') + fmt(100 * Math.abs(c.ratio - 1), 1) + ' %)', { a: 'start', c: INK[k] }); });
    } };
  const cdEl = { id: 'cdel', title: 'Flow coefficient on the element', sub: elSub('measured against predicted'), h: 320, wide: true, when: has,
    draw: withd((d, m, r) => {
      const t = cfTask(m), g = r.geometry, side = k => { const c = t && t.circuits[k]; return [[Name(m, k), null, INK[k], 1], ['Predicted Cd ' + fmt(g.circuits[k].cd, 3), k === 'ox' ? 'cdo' : 'cdf'], c ? ['Measured Cd ' + fmt(c.cd, 3), 'n', 'mod', 1] : ['Not yet tested', 'n', 'soft'], c ? ['Measured / predicted ' + fmt(c.cd / c.design_cd, 3), 'n'] : null]; };
      const e = elementWith(d, m, side('fuel'), side('ox')); if (typeof e === 'string') return e;
    }, ...INJ) };
  V.add('6.10/test', [readings, cdEl, measured]);

  /* ================================================================ 6.12 boiling at the injector ================================================================ */
  const ST = { liquid: 'stays liquid', 'boils in the holes': 'boils in the holes', 'boils before the holes': 'boils before the holes', gas: 'is a gas already', 'not known': 'not known' };
  const boil = f => withd((d, m, r) => (r.boiling ? f(d, m, r.boiling, r) : 'No boiling check for this injector.'), ...INJ);
  const boilEl = { id: 'bel', title: 'The element and the state of each propellant', sub: elSub('cut along its axis'), h: 340, wide: true, box: m => [m.xmin, 0, m.xmin + 0.5 * m.rAt(m.xmin), m.rAt(m.xmin)], when: has,
    draw: boil((d, m, b) => {
      const side = k => { const q = b[k], f = k === 'ox' ? 'dpo' : 'dpf'; return [[Name(m, k) + ' at ' + TT(q.T), k === 'fuel' ? 'liner' : 'n', INK[k], 1], ['Ahead of holes ' + bar(q.p_in), f], q.p_vap == null ? null : ['Vapour pressure ' + bar(q.p_vap), 'n'], ['It ' + ST[q.state], 'n', q.ok ? 'mod' : 'bad', 1]]; };
      const e = elementWith(d, m, side('fuel'), side('ox').concat([['Chamber ' + bar(pc(m)), 'pc']])); if (typeof e === 'string') return e;
    }) };
  const path = { id: 'path', title: 'Pressure along the flow against the vapour pressure', sub: () => 'absolute pressure, the drop sits in the holes', h: 300, wide: true, noScale: true, when: has,
    draw: boil((d, m, b) => {
      const narrow = d.W < 600, keys = ['fuel', 'ox'], top = Math.max(...keys.map(k => Math.max(b[k].p_in, b[k].p_vap || 0))) * 1.22, A = px(d), w = narrow ? d.W : d.W / 2, h = narrow ? d.H / 2 : d.H;
      keys.forEach((k, i) => {
        const q = b[k], ox = narrow ? 0 : w * i, oy = narrow ? h * i : 0, x0 = ox + 12, x1 = ox + w - 12, y0 = oy + 30, y1 = oy + h - 24, Y = v => y1 - (y1 - y0) * v / top, X = f => x0 + (x1 - x0) * f, f = k === 'ox' ? 'dpo' : 'dpf';
        A.text(ox + w / 2, oy + 14, Name(m, k) + ' ' + ST[q.state], { b: 1, c: q.ok ? INK[k] : 'bad' });
        if (q.p_vap != null) { A.box(x0, Y(Math.min(q.p_vap, top)), x1 - x0, y1 - Y(Math.min(q.p_vap, top)), { fill: 'color-mix(in srgb, var(--crit) 10%, #fff)', c: 'none' }); A.line([[x0, Y(q.p_vap)], [x1, Y(q.p_vap)]], { c: 'bad', dash: '6 3', w: 1.6 }); A.text(x0 + 4, Y(q.p_vap) - 6, 'Vapour ' + bar(q.p_vap), { a: 'start', c: 'bad' }); }
        A.line([[x0, Y(q.p_in)], [X(0.4), Y(q.p_in)], [X(0.62), Y(q.pc)], [x1, Y(q.pc)]], { c: INK[k], w: 3, f }); A.line([[x0, y1], [x1, y1]], { c: 'line' });
        A.text(x0 + 4, Y(q.p_in) - 8, bar(q.p_in), { a: 'start', f }); A.text(x1 - 4, Y(q.pc) - 8, bar(q.pc), { a: 'end', f: 'pc' });
        if (q.p_vap != null && q.pc > q.p_vap) { const x = X(0.82); A.line([[x, Y(q.pc) + 3], [x, Y(q.p_vap) - 3]], { c: 'ink' }); A.head(x, Y(q.p_vap) - 1, 'd'); A.text(x - 6, (Y(q.pc) + Y(q.p_vap)) / 2 + 4, 'spare ' + dbar(q.pc - q.p_vap), { a: 'end' }); }
        A.text(X(0.2), y1 + 16, 'Manifold', { c: 'soft' }); A.text(X(0.51), y1 + 16, 'Holes', { c: 'soft' }); A.text(X(0.81), y1 + 16, 'Chamber', { c: 'soft' });
      });
    }) };
  V.add('6.12', [boilEl, path]);

  /* ================================================================ 6.11 face plate ================================================================ */
  const fc = m => m.cfg.injector_face, R = m => m.rAt(m.xmin);
  /* the fuel passage of one element through the plate, as heat.injector_face takes it, and the round share of the face around it */
  const passage = m => {
    const r = get(m, ...INJ); if (typeof r === 'string') return r; const row = (r.resized && r.resized.find(q => /^fuel/.test(q.circuit))) || (r.elements || [])[1]; if (!row) return 'The injector gives no fuel passage.';
    const rh = row.R_n_mm != null ? row.R_n_mm : row.d_hole_mm / 2, n = m.cfg.injector ? m.cfg.injector.n_elements : row.n_holes; if (!isNum(rh) || !isNum(n)) return 'The face heat model has no round fuel passage for this element type.'; return { r, rh, n, rc: R(m) / Math.sqrt(n) };
  };
  const plate = f => (d, m) => { if (!has(m)) return 'No injector.'; const p = passage(m); if (typeof p === 'string') return p; let t = null; if (fc(m)) { t = get(m, 'fplate', 'injector_face', {}, 'Face plate'); if (typeof t === 'string') return t; } return f(d, m, p, t); };
  const heat = t => { const S = t.summary; return { hot: S.face_mid_T_max != null ? S.face_mid_T_max : S.face_T_max, back: S.face_mid_T_back_max != null ? S.face_mid_T_back_max : S.face_T_coolant, q: S.face_mid_q_mean != null ? S.face_mid_q_mean : S.face_given_q_mean, name: S.face_mid_T_max != null ? 'mean heat flux case' : 'given heat flux' }; };
  const Trange = h => [Math.floor(h.back / 100) * 100 - 100, Math.ceil(h.hot / 100) * 100];
  /* the plate between z0 (back) and z1 (hot face) drawn in n layers, colour evenly from one face to the other. at(z) gives the four corners */
  const layersT = (h, n, draw) => { const [lo, hi] = Trange(h); for (let i = 0; i < n; i++) draw(i / n, (i + 1) / n, V.ramp(h.back + (h.hot - h.back) * (i + 0.5) / n, lo, hi)); };
  const facesec = { id: 'fsec', title: 'The face plate, cut across', h: 330, wide: true, box: m => [m.xmin - 4, 0, m.xmin + 2, R(m)],
    sub: m => (fc(m) ? 'colour goes evenly from one face to the other, peak values of each' : 'switch on Face plate check for its temperatures'),
    draw: plate((d, m, p, t) => {
      const Rc = R(m), F = p.r.face || {}, th = fc(m) ? fc(m).thickness * 1e3 : F.plate_thickness_mm, gal = fc(m) && fc(m).gallery_height ? fc(m).gallery_height * 1e3 : null; if (th == null) return 'No plate thickness yet. Switch on Face plate check in the inputs.';
      const narrow = d.W < 600, deep = (gal || th) + th, front = Math.max(2.5 * th, 0.2 * Rc); d.frame(-Rc, -front, Rc, deep, { pad: [24, narrow ? 10 : 90, narrow ? 82 : 66, narrow ? 10 : 110] });
      const h = t && heat(t), box = (u0, u1, z0, z1, fill, q) => d.path([[u0, z0], [u1, z0], [u1, z1], [u0, z1]], Object.assign({ fill, c: 'ink' }, q));
      box(-Rc, Rc, th, th + (gal || th), TINT.fuel, { f: 'f_g' }); box(-Rc, Rc, -front, 0, GAS, { c: 'none' });
      if (gal) box(-Rc, Rc, th + gal, th + gal + 0.25 * th, d.hatch(V.COL.shell, true), {});
      if (h) layersT(h, 8, (a, b, col) => box(-Rc, Rc, th * (1 - a), th * (1 - b), col, { c: col, w: 0.4, same: true })); else box(-Rc, Rc, 0, th, d.hatch(V.COL.shell), {});
      box(-Rc, Rc, 0, th, 'none', { w: 1.4, f: 'f_t' });
      const els = (F.elements || []).filter(e => Math.abs(e.y_mm) < p.rh);
      for (const e of els) box(e.x_mm - p.rh, e.x_mm + p.rh, 0, th, TINT.fuel, { f: 'f_t' });
      d.axis && d.path([[0, -front], [0, deep]], { c: 'line', dash: '12 3 2 3', same: true });
      d.dim([Rc, 0], [Rc, th], narrow ? 4 : 14, narrow ? '' : mm(th, 2), { f: 'f_t', side: 1 });
      if (gal && !narrow) d.dim([Rc, th], [Rc, th + gal], 14, 'gallery ' + mm(gal, 1), { f: 'f_g', side: 1 });
      d.dim([-Rc, -front], [Rc, -front], -8, 'Face Ø' + mm(2 * Rc, 1), { along: 'x' });
      d.textPx(6, 16, 'Fuel side', { a: 'start', c: FU }); d.textPx(6, d.H - (narrow ? 22 : 6), 'Hot gas side', { a: 'start', c: 'soft' });
      const l = narrow ? d.H - 6 : d.H - 6;
      if (h) { d.note(-Rc * 0.25, 0, 0, (front * 0.55) * d.s, 'Hot face ' + TT(h.hot), { f: 'f_l' }); d.note(narrow ? -Rc * 0.4 : Rc * 0.5, th, 0, -((gal || th) * 0.5) * d.s - 4, 'Fuel side ' + TT(h.back), { f: 'f_t f_g' }); d.textPx(d.W - 6, l, d.both('Heat in ' + fmt(h.q / 1e6, 2) + ' MW/m²' + (narrow ? '' : ', ' + h.name), 'f_on'), { a: 'end', f: 'f_on' }); }
      d.textPx(6, 32, els.length + ' of ' + p.n + ' passages cut', { a: 'start', c: 'soft' });
    }) };
  const cellsec = { id: 'fcell', title: 'One passage and its share of the face', sub: () => 'half section of the round share the heat model uses, magnified', h: 330, wide: true, noScale: false,
    draw: plate((d, m, p, t) => {
      if (!t) return 'Switch on Face plate check to see this.'; const th = fc(m).thickness * 1e3, rh = p.rh, rc = p.rc, h = heat(t), S = t.summary, narrow = d.W < 600, W = rc - rh;
      d.frame(0, -0.9 * th, rc, 1.9 * th, { pad: [34, narrow ? 12 : 190, 50, narrow ? 12 : 60] });
      const box = (u0, u1, z0, z1, fill, q) => d.path([[u0, z0], [u1, z0], [u1, z1], [u0, z1]], Object.assign({ fill, c: 'ink' }, q));
      box(0, rh, -0.9 * th, 1.9 * th, TINT.fuel, { c: 'none' }); box(rh, rc, th, 1.9 * th, TINT.fuel, { c: 'none' }); box(rh, rc, -0.9 * th, 0, GAS, { c: 'none' });
      layersT(h, 10, (a, b, col) => box(rh, rc, th * (1 - a), th * (1 - b), col, { c: col, w: 0.4, same: true })); box(rh, rc, 0, th, 'none', { w: 1.4, f: 'f_t' });
      d.path([[0, -0.9 * th], [0, 1.9 * th]], { c: 'line', dash: '12 3 2 3', same: true }); d.path([[rc, -0.9 * th], [rc, 1.9 * th]], { c: 'ink', dash: '5 3' });
      const arrow = (a, b, col) => { d.path([a, b], { c: col, w: 2, same: true }); const dx = d.X(b[0]) - d.X(a[0]), dy = d.Y(b[1]) - d.Y(a[1]), l = Math.hypot(dx, dy), ux = dx / l, uy = dy / l, P = (k, n) => [b[0] + (-ux * k + uy * n) / d.s, b[1] - (-uy * k - ux * n) / d.sy]; d.path([b, P(8, 4), P(8, -4)], { fill: col, c: 'none' }); };
      for (const f of [0.18, 0.5, 0.82]) arrow([rh + W * f, -0.55 * th], [rh + W * f, -0.06 * th], '#d64237');
      for (const f of [0.35, 0.65]) arrow([rh + W * f, 1.04 * th], [rh + W * f, 1.5 * th], FU);
      arrow([rh + W * 0.12, th * 0.5], [rh * 0.55, th * 0.5], FU); arrow([rh * 0.4, 1.8 * th], [rh * 0.4, -0.7 * th], FU);
      d.dim([rh, -0.9 * th], [rc, -0.9 * th], -10, 'Plate to edge ' + mm(W, 2), { along: 'x', f: 'n' }); d.dim([0, 1.9 * th], [rh, 1.9 * th], 8, 'R ' + mm(rh, 2), { along: 'x', f: 'n' });
      d.dim([rc, 0], [rc, th], 10, mm(th, 2), { f: 'f_t', side: 1 });
      d.textPx(d.X(rh + W * 0.5), d.Y(1.72 * th), d.both('Fuel behind, ' + TT(S.face_T_coolant), 'f_g'), { f: 'f_g', c: FU });
      if (!narrow) { d.note(rc * 0.93, th, 28, -22, 'Fuel side ' + TT(h.back), { f: 'f_g' }); d.note(rc * 0.93, 0, 28, 22, 'Hot face ' + TT(h.hot), { f: 'f_on' }); }
      const cases = t.cases.map(c => [(c === 'given' ? 'Given flux' : c === 'low' ? 'Low flux' : c === 'mid' ? 'Mean flux' : 'High flux') + ': hot face ' + TT(S['face_' + c + '_T_max']), 'f_on', ((t.verdicts || {})[c] || {}).status === 'fail' ? 'bad' : 'ink']);
      const info = [['Peak by heat flux case', 'f_on', 'soft']].concat(cases, [[fmt(100 * S.face_bore_share, 0) + ' % leaves by the passage', 'n', 'soft'], [fmt(100 * (1 - S.face_bore_share), 0) + ' % by the back face', 'n', 'soft'], t.T_limit != null ? ['Limit ' + TT(t.T_limit), 'f_l'] : null].filter(Boolean));
      if (narrow) d.textPx(d.W / 2, d.H - 4, d.both('Hot face ' + TT(h.hot) + ', back ' + TT(h.back), 'f_on'), { f: 'f_on' }); else block(d, d.W - 210, 30, info);
      d.textPx(6, 16, 'Passage', { a: 'start', c: FU }); d.textPx(d.X(rc), 16, 'Edge of the share', { a: 'end', c: 'soft' });
    }) };
  /* the face seen from the chamber: the passages, and the round share of it that the heat model gives each one */
  const faceplan = { id: 'fplan', title: 'The face and the share each passage cools', sub: () => 'seen from the chamber', h: 320, wide: true, box: m => [m.xmin - 4, 0, m.xmin + 2, R(m)], left: true,
    draw: plate((d, m, p, t) => {
      const F = p.r.face || {}, els = F.elements || [], Rc = R(m), narrow = d.W < 600; if (!els.length) return 'Element positions are not given for this injector.';
      d.frame(-Rc, -Rc, Rc, Rc, { pad: [20, narrow ? 10 : 210, narrow ? 72 : 48, narrow ? 10 : 210] });
      d.circle(0, 0, Rc, { fill: '#e4e7ec', c: 'ink', w: 1.8 });
      els.forEach(e => { d.circle(e.x_mm, e.y_mm, p.rc, { c: 'mod', dash: '5 3', f: 'n' }); d.circle(e.x_mm, e.y_mm, p.rh, { fill: TINT.fuel, c: 'ink', f: 'n' }); });
      d.dim([-Rc, -Rc], [Rc, -Rc], -24, 'Face Ø' + mm(2 * Rc, 1), { along: 'x' });
      const e = els.slice().sort((a, b) => b.x_mm - a.x_mm)[0], lines = [['Fuel passage Ø' + mm(2 * p.rh, 2), 'n', FU], ['Share of each, Ø' + mm(2 * p.rc, 1), 'n', 'mod'], [p.n + ' passages', 'n'], fc(m) ? ['Plate ' + mm(fc(m).thickness * 1e3, 2) + ' thick', 'f_t'] : ['Face plate check is off', 'f_on', 'soft'], fc(m) ? null : ['Switch it on for temperatures', 'f_on', 'soft']].filter(Boolean);
      if (narrow) d.textPx(d.W / 2, d.H - 6, fc(m) ? p.n + ' passages' : 'Switch on Face plate check for temperatures', { f: 'f_on', c: 'soft' });
      else { block(d, d.W - 200, d.H / 2 - 36, lines); d.note(e.x_mm, e.y_mm, -(d.X(e.x_mm) - d.X(-Rc)) - 10, -30, 'Fuel passage', { f: 'n' }); }
    }) };
  const RGB = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  const plate3 = { id: 'f3d', title: 'Face plate, cut open', sub: m => '3-D, drag to turn' + (fc(m) ? ', colour: temperature through the plate' : ''), h: 340, wide: true, box: facesec.box,
    cad: m => {
      if (!has(m)) return 'No injector.'; const p = passage(m); if (typeof p === 'string') return p; let t = null; if (fc(m)) { t = get(m, 'fplate', 'injector_face', {}, 'Face plate'); if (typeof t === 'string') return t; }
      const F = p.r.face || {}, Rc = R(m), th = fc(m) ? fc(m).thickness * 1e3 : F.plate_thickness_mm; if (th == null) return 'No plate thickness yet. Switch on Face plate check.';
      const x0 = m.xmin, gal = fc(m) && fc(m).gallery_height ? fc(m).gallery_height * 1e3 : th;
      return { engine: false, look: [-62, 26], at: [x0 - th, -0.4 * Rc, 0], span: 1.4 * Rc, wide: 2.4 * Rc, solids: () => {
        const T = V.solid.turn, half = { from: 90, to: 270, n: 96, at: [x0, 0, 0] }, h = t && heat(t), out = [], key = [Rc, th, p.rh, p.n, h && h.hot, h && h.back].join();
        if (h) layersT(h, 6, (a, b, col) => out.push({ id: 'l' + a, paint: RGB(col.startsWith('#') ? col : '#888888'), ...T([[-th * (1 - a), 0], [-th * (1 - b), 0], [-th * (1 - b), Rc], [-th * (1 - a), Rc]], half) }));
        else out.push({ id: 'plate', group: 'mach', ...T([[-th, 0], [0, 0], [0, Rc], [-th, Rc]], half) });
        (F.elements || []).forEach((e, i) => { if (e.y_mm > p.rh) return;      /* the lower half of the plate, so that the picture is wide */ out.push({ id: 'e' + i, paint: RGB(FU), ...V.solid.bar([x0 - th - gal, e.y_mm, -e.x_mm], [x0 + 0.06 * th + 0.1, e.y_mm, -e.x_mm], p.rh, p.rh * 0.75, { n: 32 }) }); });
        return out.map(q => Object.assign(q, { key }));
      } };
    },
    draw(d, m) { if (d.at && fc(m)) d.textPx(8, d.H - 8, 'Fuel side, passages to the gallery. Lower half', { a: 'start', f: 'f_g' }); } };
  const checked = m => has(m) && !!fc(m);
  V.add('6.11', [Object.assign({ when: checked }, facesec), Object.assign({ when: checked }, cellsec), Object.assign({ when: has }, faceplan), Object.assign({ when: checked }, plate3)]);

  /* ================================================================ 6.13 plate and dome stress ================================================================ */
  const sp = m => m.cfg.structures || {};
  const stress = f => (d, m) => { if (!sp(m).injector_plate && !sp(m).injector_dome) return 'Add a face plate or a propellant dome to see this.'; const r = get(m, 'injplate', 'injector_plate', {}, 'Face plate and dome'); return typeof r === 'string' ? r : f(d, m, r); };
  const MPa = v => fmt(v / 1e6, 0) + ' MPa', used = p => (p.MS == null ? null : Math.max(p.proof.stress / p.Sy, p.burst.stress / p.Su));
  const fillOf = (p, hi) => (p.MS == null ? '#cfd4dc' : V.ramp(used(p), 0, hi || 1.2));
  /* the bent shape of the plate, w at radius fraction q over the deflection at the centre, for the edge the result took. Poisson's ratio follows from its own edge-simple stress */
  const bend = (r, p) => {
    const edge = p.proof.edge; if (edge === 'clamped') return q => (1 - q * q) ** 2;
    const a = p.radius * 1e3, t = p.thickness * 1e3, nu = Math.max(0, Math.min(0.5, 8 * p.proof.solid * t * t / (3 * r.proof_factor * p.pressure * a * a) - 3)), k = (5 + nu) / (1 + nu); return q => (1 - q * q) * (k - q * q) / k;
  };
  /* the larger bending stress at the radius fraction q over its largest anywhere, plate theory with the same Poisson's ratio as the bent shape */
  const along_ = (r, p) => {
    const t = p.thickness * 1e3, a = p.radius * 1e3, nu = Math.max(0, Math.min(0.5, 8 * p.proof.solid * t * t / (3 * r.proof_factor * p.pressure * a * a) - 3)), c = p.proof.edge === 'clamped';
    const s = q => (c ? Math.max(Math.abs(1 + nu - (3 + nu) * q * q), Math.abs(1 + nu - (1 + 3 * nu) * q * q)) : Math.max((3 + nu) * (1 - q * q), 3 + nu - (1 + 3 * nu) * q * q)), top = Math.max(...Array.from({ length: 101 }, (_, i) => s(i / 100)));
    return q => s(q) / top;
  };
  /* a bar of the ramp from 0 to hi (share of strength), in px, with a mark at 100 % */
  const shareBar = (d, x, y, w, hi) => { const n = 24; for (let i = 0; i < n; i++) d.raw('<rect x="' + (x + w * i / n).toFixed(1) + '" y="' + y + '" width="' + (w / n + 0.6).toFixed(1) + '" height="9" fill="' + V.ramp(hi * (i + 0.5) / n, 0, hi) + '"/>'); d.raw('<path d="M' + (x + w / hi).toFixed(1) + ' ' + (y - 3) + 'v15" stroke="var(--ink)" stroke-width="1.6"/>'); d.textPx(x, y - 6, 'Share of strength', { a: 'start', c: 'soft' }); d.textPx(x, y + 22, '0', { a: 'start', sz: 11 }); d.textPx(x + w / hi, y + 22, '100 %', { sz: 11 }); if (hi > 1.25) d.textPx(x + w, y + 22, fmt(100 * hi, 0) + ' %', { a: 'end', sz: 11 }); };
  const factor = (a, w) => { const f = 0.12 * a / w, k = 10 ** Math.floor(Math.log10(f)); return Math.max(1, Math.round(f / k) * k); };
  const scaleTop = r => Math.max(1.2, ...Object.values(r.parts).map(p => used(p) || 0));
  const bent = { id: 'bent', title: 'Plate and dome under proof pressure', h: 400, wide: true,
    sub: m => 'section' + (sp(m).injector_plate ? ', bending exaggerated, plate colour along the radius from plate theory, scaled to the calculated peak' : ''),
    draw: stress((d, m, r) => {
      const P = r.parts.injector_plate, D = r.parts.injector_dome, narrow = d.W < 640, hi = scaleTop(r);
      const a = P ? P.radius * 1e3 : 0, t = P ? P.thickness * 1e3 : 0, w = P && P.MS != null ? P.proof.deflection * 1e3 : 0, ex = w > 0 ? factor(a, w) : 1;
      const ra = D ? D.radius * 1e3 : 0, dt = D ? D.thickness * 1e3 : 0, b = D ? (sp(m).injector_dome.height || 0) * 1e3 : 0, U = Math.max(a, ra + dt), up = D ? b + dt + 0.22 * U : 0.35 * U, down = t + w * ex + 0.3 * U;
      d.frame(-U, -down, U, up, { pad: [narrow ? 62 : 24, narrow ? 10 : 270, narrow ? 96 : 30, narrow ? 10 : 30] });
      const pts = (f, n) => Array.from({ length: (n || 60) + 1 }, (_, i) => { const u = -1 + 2 * i / (n || 60); return f(u); });
      if (D) {
        const y0 = 0.08 * U, out = b ? pts(u => [(ra + dt) * Math.sin(u * PI / 2), y0 + (b + dt) * Math.cos(u * PI / 2)]) : [[-ra - dt, y0 + dt], [ra + dt, y0 + dt]], inn = b ? pts(u => [ra * Math.sin(u * PI / 2), y0 + b * Math.cos(u * PI / 2)]) : [[-ra, y0], [ra, y0]];
        const shape = b ? out.concat(inn.slice().reverse()) : [[-ra - dt, y0], [ra + dt, y0], [ra + dt, y0 + dt], [-ra - dt, y0 + dt]];
        d.path(shape, { fill: fillOf(D, hi), c: D.MS != null && Math.min(D.MS, D.MS_burst) < 0 ? 'bad' : 'ink', w: 1.4, f: 'id_t id_m' });
        d.dim([-ra, y0], [ra, y0], -4, (narrow ? 'Ø' : 'Dome inside Ø') + mm(2 * ra, 1), { along: 'x', f: 'id_a' });
        if (D.MS != null) { const at = D.proof.where === 'crown' || !b ? [0, y0 + (b || 0) + dt / 2] : [ra + dt / 2, y0 + 0.15 * b]; d.circle(at[0], at[1], 4 / d.s, { fill: 'var(--crit)', c: 'ink' });
          const lines = [['Dome ' + mm(dt, 2) + ' wall', 'id_t', 'ink', 1], ['Proof ' + MPa(D.proof.stress) + ' of ' + MPa(D.Sy), 'id_m'], ['Burst ' + MPa(D.burst.stress) + ' of ' + MPa(D.Su), 'id_m', D.MS_burst < 0 ? 'bad' : 'ink'], ['Worst at the ' + (b ? D.proof.where : D.proof.where), 'id_h', 'soft']];
          if (!narrow) block(d, d.W - 10, 30, lines, 'end'); else block(d, 8, d.H - 78, lines.slice(0, 2)); }
        else d.textPx(d.W / 2, 16, 'Dome not checked', { c: 'bad' });
      }
      if (P) {
        const f = bend(r, P), y = u => -w * ex * f(Math.min(1, Math.abs(u))), top = pts(u => [u * a, y(u)]), bot = pts(u => [u * a, y(u) - t]);
        d.path([[-a, 0], [a, 0], [a, -t], [-a, -t]].concat([[-a, 0]]), { c: 'soft', dash: '5 3' });
        if (P.MS != null) { const k = along_(r, P); for (let i = 0; i < 60; i++) { const col = V.ramp(used(P) * k(Math.abs(-1 + (i + 0.5) / 30)), 0, hi); d.path([top[i], top[i + 1], bot[i + 1], bot[i]], { fill: col, c: col, w: 0.5, same: true }); } }
        d.path(top.concat(bot.slice().reverse()), { close: true, fill: P.MS != null ? null : fillOf(P), c: P.MS != null && Math.min(P.MS, P.MS_burst) < 0 ? 'bad' : 'ink', w: 1.4, f: 'ip_t ip_m' });
        for (const u of [-0.75, -0.45, -0.15, 0.15, 0.45, 0.75]) { const x = u * a, y1 = y(u), h = 0.1 * U; d.path([[x, y1 + h], [x, y1 + 1.5 / d.s]], { c: 'mod', w: 1.6, f: 'ip_b' }); d.path([[x, y1 + 1 / d.s], [x - 3 / d.s, y1 + 8 / d.s], [x + 3 / d.s, y1 + 8 / d.s]], { fill: 'var(--mod)', c: 'none' }); }
        if (P.MS != null) {
          const at = P.proof.where === 'centre' ? [0, y(0) - t / 2] : [a - 0.02 * a, -t / 2]; d.circle(at[0], at[1], 4 / d.s, { fill: 'var(--crit)', c: 'ink' });
          d.dim([0, 0], [0, -w * ex], 0.001, 'Bends ' + mm(w, 3), { side: 1, f: 'ip_t' });
          const lines = [['Plate ' + mm(t, 2) + ' thick', 'ip_t', 'ink', 1], [C.barT(P.pressure / 1e5, 1, '(g)') + ', proof ×' + fmt(r.proof_factor, 2), 'n'], ['Proof ' + MPa(P.proof.stress) + ' of ' + MPa(P.Sy), 'ip_m ip_l', P.MS < 0 ? 'bad' : 'ink'], ['Burst ' + MPa(P.burst.stress) + ' of ' + MPa(P.Su), 'ip_m ip_l', P.MS_burst < 0 ? 'bad' : 'ink'], ['Worst at the ' + P.proof.where + ', ' + P.proof.edge + ' edge', 'ip_e', 'soft'], P.ligament ? ['Metal between holes ' + fmt(P.ligament, 2), 'ip_l', 'soft'] : null, P.needed ? ['Needs ' + mm(P.needed * 1e3, 2), 'ip_t', P.needed > P.thickness ? 'bad' : 'ink', 1] : null].filter(Boolean);
          if (!narrow) block(d, d.W - 10, d.H - 18 - 16 * (lines.length - 1), lines, 'end'); else block(d, 8, d.H - 46, [lines[0], lines[2], lines[3]]);
        }
        d.dim([-a, -down + 0.08 * U], [a, -down + 0.08 * U], -1, (narrow ? 'Ø' : 'Plate Ø') + mm(2 * a, 1), { along: 'x', f: 'ip_a' });
      }
      if (ex > 1) d.textPx(8, 16, 'Bending ×' + fmt(ex, 0), { a: 'start', b: 1 });
      if (Object.values(r.parts).some(p => p.MS != null)) shareBar(d, narrow ? 8 : d.W - 190, narrow ? 34 : d.H / 2 - 24, narrow ? Math.min(220, d.W - 40) : 180, hi);
    }) };
  const dome3 = { id: 'pd3', title: 'Plate and dome, cut open', sub: () => '3-D, drag to turn, plate bending exaggerated as in A, colour: peak share of strength', h: 340, wide: true,
    cad: m => {
      if (!sp(m).injector_plate && !sp(m).injector_dome) return 'Add a face plate or a propellant dome to see this.'; const r = get(m, 'injplate', 'injector_plate', {}, 'Face plate and dome'); if (typeof r === 'string') return r;
      const P = r.parts.injector_plate, D = r.parts.injector_dome, U = Math.max(P ? P.radius * 1e3 : 0, D ? (D.radius + D.thickness) * 1e3 : 0), b = D ? (sp(m).injector_dome.height || 0) * 1e3 : 0, dt = D ? D.thickness * 1e3 : 0;
      return { engine: false, look: [40, 20], at: [-(b + dt) / 3, -0.05 * U, 0], span: 2.4 * U, wide: 2.6 * U, solids: () => {
        const T = V.solid.turn, half = { from: 180, to: 360, n: 72 }, out = [], col = p => { const c = fillOf(p); return RGB(c.startsWith('#') ? c : '#cfd4dc'); }, key = JSON.stringify(r.parts);
        if (P) { const a = P.radius * 1e3, t = P.thickness * 1e3, w = P.MS != null ? P.proof.deflection * 1e3 : 0, ex = w > 0 ? factor(a, w) : 1, f = bend(r, P), q = Array.from({ length: 31 }, (_, i) => i / 30), front = q.map(u => [w * ex * f(u), u * a]), back = q.map(u => [w * ex * f(u) - t, u * a]).reverse(); out.push({ id: 'plate', paint: col(P), ...T(front.concat(back), half) }); }
        if (D) { const a = D.radius * 1e3, x0 = -(P ? P.thickness * 1e3 : 0) - 0.02 * U;
          if (b) { const q = Array.from({ length: 31 }, (_, i) => i / 30 * PI / 2), outer = q.map(c => [x0 - (b + dt) * Math.cos(c), (a + dt) * Math.sin(c)]), inner = q.map(c => [x0 - b * Math.cos(c), a * Math.sin(c)]).reverse(); out.push({ id: 'dome', paint: col(D), ...T(outer.concat(inner), half) }); }
          else out.push({ id: 'dome', paint: col(D), ...T([[x0 - dt - 0.25 * U, 0], [x0 - 0.25 * U, 0], [x0 - 0.25 * U, a], [x0 - dt - 0.25 * U, a]], half) }); }
        return out.map(p => Object.assign(p, { key }));
      } };
    },
    draw(d, m) {
      if (!d.at) return; const r = get(m, 'injplate', 'injector_plate', {}, 'Face plate and dome'); if (typeof r === 'string') return;
      const P = r.parts.injector_plate, D = r.parts.injector_dome;
      if (P) d.note(...d.at([0, -P.radius * 1e3, 0]), 40, 10, 'Face plate' + (used(P) != null ? ', ' + fmt(100 * used(P), 0) + ' % of strength' : ''), { f: 'ip_t' });
      if (D) { const b = (sp(m).injector_dome.height || 0) * 1e3; d.note(...d.at([-b * 0.7, (D.radius * 1e3) * 0.72, 0]), -40, -16, 'Dome' + (used(D) != null ? ', ' + fmt(100 * used(D), 0) + ' % of strength' : ''), { f: 'id_t' }); }
    } };
  V.add('6.13', [bent, Object.assign({ when: m => !!(sp(m).injector_plate || sp(m).injector_dome) }, dome3)]);

  /* ================================================ the picture of the engine: the injector head, the chamber or the face that the page is about (js/focus.js) ================================================ */
  const mark = C.injMark, HI = '#ffe27a';
  const page = (ids, task, tags, draw) => C.focus && C.focus.add(ids, { draw: draw || mark.head, tags: m => { if (!has(m) && task !== any && task !== plateTask) return mark.wait(m, ''); const r = task(m); return typeof r === 'string' ? mark.wait(m, r) : tags(m, r).filter(Boolean); } }, 'plain');
  const stab = m => get(m, ...STAB), injr = m => get(m, ...INJ), any = () => ({}), plateTask = m => (!sp(m).injector_plate && !sp(m).injector_dome ? { none: true } : get(m, 'injplate', 'injector_plate', {}, 'Face plate and dome'));
  const chamber = (d, m) => mark.zone(d, m, m.xt);
  const at = (m, k, r, low) => Object.assign(mark.in(m, k, r), low ? { low: true } : {});
  const modeTag = (m, ac, k, x, low, f) => ac.modes[k] && { t: modeName(k), v: hz(ac.modes[k]), ...at(m, x, 0.6, low), f };
  const gain = (m, s) => ({ t: 'Gain sum', v: fmt(s.gain_sum, 2), ...at(m, 0.06, 0.4), f: 'dpo dpf' });
  page('6.3', stab, (m, s) => (s.acoustics && s.acoustics.modes ? [modeTag(m, s.acoustics, '1T', 0.05, false), modeTag(m, s.acoustics, '1R', 0.2, true), modeTag(m, s.acoustics, '1L', 0.6, false), gain(m, s)] : [gain(m, s)]), chamber);
  page('6.3/chug', stab, (m, s) => [gain(m, s), { t: 'LOx Δp / pc', v: fmt(s.dp_ox_over_pc, 2), ...mark.at(m), f: 'dpo' }, { t: 'Fuel Δp / pc', v: fmt(s.dp_fuel_over_pc, 2), ...mark.at(m), low: true, f: 'dpf' }, { t: 'Gas stays', v: fmt(s.theta_g_ms, 2) + ' ms', ...at(m, 0.5, 0.4) }, s.lag && isNum(s.lag.tau_ms) && { t: 'Combustion lag', v: fmt(s.lag.tau_ms, s.lag.tau_ms < 1 ? 3 : 2) + ' ms', ...at(m, 0.2, 0.4, true) }], (d, m) => { mark.head(d, m); chamber(d, m); });
  page('6.3/hf', injr, (m, r) => { const h = r.high_frequency; if (!h || !h.modes.length) return [{ t: 'High frequency', v: 'no modes', ...mark.at(m) }];
    const q = h.combustion, known = h.modes.filter(x => x.result), of = k => { const x = h.modes.find(y => y.mode === k); return x && { t: modeName(k), v: hz(x.f_hz) + (x.result ? ', ' + x.result : ''), ...at(m, k === '1T' ? 0.05 : 0.25, 0.7, k === '1R'), f: 'hfn hft' }; };
    return [known.length ? { t: 'Modes that may grow', v: known.filter(x => x.result !== 'decays').length + ' of ' + known.length, ...mark.at(m) } : null, of('1T'), of('1R'), isNum(q.sensitive_hz) && { t: 'Most sensitive', v: hz(q.sensitive_hz), ...mark.at(m), low: true, f: 'hft' }]; }, (d, m) => { mark.face(d, m); mark.zone(d, m, m.xmin + 0.6 * m.rAt(m.xmin)); });
  page('6.5', any, m => { const t = m.task('orifice', 'orifice', ORI), r = t && (t.d || t.prev); if (!r) return [{ t: 'Orifice', v: t && t.err ? 'no result' : t ? 'calculating' : 'press Size', ...mark.at(m) }];
    return [{ t: 'Hole diameter', v: 'Ø' + mm(r.d_hole * 1e3, 3), ...mark.at(m), f: 'd' }, { t: 'Per hole', v: flow(r.mdot_hole || r.mdot / r.n_holes), ...mark.at(m), low: true }, { t: 'Cd', v: fmt(r.Cd, 3), ...at(m, 0.1, 0.5), f: 'cd' }, isNum(r.K) && { t: 'Cavitation number', v: fmt(r.K, 2), ...at(m, 0.1, 0.5, true) }]; }, mark.face);
  /* water leaving the face */
  const spout = (d, m) => { mark.head(d, m); const R = m.rAt(m.xmin); for (const y of [-0.5, 0, 0.5]) for (const k of [-0.2, 0, 0.2]) d.path([[m.xmin, y * R], [m.xmin + 0.9 * R, (y + k) * R]], { c: '#8fd3ff', w: 1.4 }); };
  const coldTags = (m, r) => ['ox', 'fuel'].flatMap(k => { const dp = dpDesign(m, k), md = dp && atDp(r.rows, F_INJ[k], dp / 1e5); return [{ t: Name(m, k) + ' water flow', v: md == null ? 'not tabulated' : flow(md), ...at(m, 0.12, 0.6, k === 'fuel') }, { t: Name(m, k) + ' CdA', v: fmt(r.injector_cda[k] * 1e6, 2) + ' mm²', ...mark.at(m), low: k === 'fuel', f: k === 'ox' ? 'cdo' : 'cdf' }]; });
  const dpTag = m => dpDesign(m, 'fuel') && { t: 'At a drop of', v: C.barT(dpDesign(m, 'fuel') / 1e5, 1), ...at(m, 0.35, 0.2) };
  page('6.10', m => get(m, ...COLD), (m, r) => coldTags(m, r).concat(dpTag(m)), spout);
  page('6.10/water', m => get(m, ...COLD), (m, r) => coldTags(m, r).filter(t => /water/.test(t.t)).concat(dpTag(m), m.cfg.cooling && (() => { const dp = dpDesign(m, 'fuel'), q = dp && atDp(r.rows.filter(x => x.jacket_ok), 'fuel_jacket_plus_injector_kg_s', dp / 1e5); return q && { t: 'Through jacket too', v: flow(q), ...at(m, 0.6, 1) }; })()), spout);
  page('6.10/test', m => get(m, ...COLD), (m, r) => { const t = cfTask(m); return ['ox', 'fuel'].flatMap(k => { const c = t && t.circuits[k]; return [{ t: Name(m, k) + ' design CdA', v: fmt(r.injector_cda[k] * 1e6, 2) + ' mm²', ...mark.at(m), low: k === 'fuel', f: k === 'ox' ? 'cdo' : 'cdf' }, { t: Name(m, k) + ' measured', v: c ? fmt(c.cda_mm2, 2) + ' mm²' : 'not tested', ...at(m, 0.12, 0.6, k === 'fuel') }]; }); }, spout);
  page('6.12', injr, (m, r) => { const b = r.boiling; if (!b) return [{ t: 'Boiling check', v: 'none', ...mark.at(m) }]; return ['fuel', 'ox'].flatMap(k => [{ t: Name(m, k) + ' ' + TT(b[k].T), v: ST[b[k].state], ...mark.at(m), low: k === 'fuel', bad: !b[k].ok }, b[k].p_vap != null && { t: Name(m, k) + ' vapour pressure', v: bar(b[k].p_vap), ...at(m, 0.08, 0.5, k === 'fuel') }]).concat({ t: 'Chamber', v: bar(pc(m)), ...at(m, 0.4, 0.3), f: 'pc' }); });
  page('6.11', passage, (m, p) => { if (!fc(m)) return [{ t: 'Face plate check', v: 'off', ...mark.at(m), f: 'f_on' }, { t: 'Fuel passage', v: 'Ø' + mm(2 * p.rh, 2), ...at(m, 0.05, 0.5) }, { t: 'Share of each', v: 'Ø' + mm(2 * p.rc, 1), ...at(m, 0.05, 0.5, true) }];
    const t = get(m, 'fplate', 'injector_face', {}, 'Face plate'); if (typeof t === 'string') return mark.wait(m, t); const h = heat(t);
    return [{ t: 'Hot face', v: TT(h.hot), x: m.xmin, r: 0.6 * m.rAt(m.xmin), f: 'f_on' }, { t: 'Fuel side', v: TT(h.back), ...mark.at(m), f: 'f_g' }, { t: 'Plate', v: mm(fc(m).thickness * 1e3, 2) + ' thick', ...mark.at(m), low: true, f: 'f_t' }, { t: 'Heat in', v: fmt(h.q / 1e6, 2) + ' MW/m²', x: m.xmin, r: 0.4 * m.rAt(m.xmin), low: true }, t.T_limit != null && { t: 'Plate limit', v: TT(t.T_limit), ...at(m, 0.2, 0.2), f: 'f_l' }]; }, mark.face);
  page('6.13', plateTask, (m, r) => { if (r.none) return [{ t: 'Not checked', v: 'no sizes yet', ...mark.at(m) }]; const P = r.parts.injector_plate, D = r.parts.injector_dome, part = (p, n, low) => p && p.MS != null && [{ t: n + ' at proof', v: MPa(p.proof.stress) + ' of ' + MPa(p.Sy), ...mark.at(m), low, bad: p.MS < 0 }, { t: n + ' at burst', v: MPa(p.burst.stress) + ' of ' + MPa(p.Su), ...mark.at(m), low, bad: p.MS_burst < 0 }];
    return [].concat(part(P, 'Plate', false) || [], part(D, 'Dome', true) || [], P ? [{ t: 'Plate thickness', v: mm(P.thickness * 1e3, 2), ...mark.at(m), f: 'ip_t' }, P.needed ? { t: 'Thickness needed', v: mm(P.needed * 1e3, 2), ...mark.at(m), low: true, bad: P.needed > P.thickness, f: 'ip_t' } : null] : []); });
})(CAE);
