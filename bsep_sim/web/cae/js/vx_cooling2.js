// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 4, Cooling, apart from the channel pages and the wall temperature page (js/views.js, js/vx_cooling.js). Each page draws what it is about:
   the coolant, its way through the jacket, the wall as a stack of layers, heat, pressure, the start and the stop, and the checks of the wall. */
(function (C) {
  const V = C.views, { A } = C;
  const need = 'The cooling run has no result for this design.', wait = 'Calculating';
  const lim = m => { const l = m.t1.limit_defs && m.t1.limit_defs.T_wg_max; return l && l.max; };
  const cool = m => [].concat(m.cfg.cooling || [])[0] || {}, sum = m => m.t2 && m.t2.summary, CN = { WATER: 'water', IPA: 'isopropanol', ETHANOL: 'ethanol', LOX: 'liquid oxygen' }, cname = m => { const c = cool(m).coolant || ''; return CN[c] || c; };
  const sorted = (x, y) => { const i = x.map((_, k) => k).sort((a, b) => x[a] - x[b]); return [i.map(k => x[k]), i.map(k => y[k])]; };
  const along = (x, y, v) => { const [a, b] = sorted(x, y); return C.interp(a, b, Math.max(a[0], Math.min(a[a.length - 1], v))); };
  const at = (m, k, x) => along(m.L.x, m.L[k], x);
  /* the station on the screen, or where the wall is hottest */
  const hot = m => m.L.x[m.L.T_wg.indexOf(Math.max(...m.L.T_wg))], st = m => Math.max(m.L.x[0], Math.min(m.L.x[m.L.x.length - 1], A.cursor == null ? hot(m) : A.cursor)), where = m => (A.cursor == null ? 'hottest station, ' : '') + 'x = ' + C.mmT(st(m), 1);
  const here = m => (m.L ? where(m) + ', 1-D run' : '');
  const q2 = v => fmt(v, 2) + ' MW/m²', T = v => C.T(v), P = (pa, dp) => kd('P', pa, dp == null ? 1 : dp) + ' ' + ku('P');
  const top = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  const task = (m, id, name, params, run, label) => m.task(id, name, params, { run: run !== false, label, stage: 'cooling' });
  const state = (t, idle) => (t && t.d ? '' : t && t.busy ? wait : t && t.err ? 'This could not be worked out: ' + t.err : idle || wait);
  const figT = m => task(m, 'fig-cool', 'fig_cooling', {}, true, 'Cooling figures');
  /* a station value of the cooling figures */
  const fig = (d, k, x) => along(d.legs[0].x_mm, d.legs[0][k], x);

  /* ---- drawing helpers ---- */
  const inv = (d, px, py) => [(px - d.ox) / d.s + d.x0, (d.oy - py) / d.sy + d.y0];
  const arrow = (d, a, b, col, w, f) => {
    col = col || 'var(--ink)'; d.path([a, b], { c: col, w: w || 1.6, same: true, f }); if (d.other) return;
    const px = d.X(b[0]), py = d.Y(b[1]), ang = Math.atan2(py - d.Y(a[1]), px - d.X(a[0])), s = 5 + (w || 1.6), P_ = (l, o) => inv(d, px - l * Math.cos(ang) + o * Math.sin(ang), py - l * Math.sin(ang) - o * Math.cos(ang));
    d.path([P_(0, 0), P_(s * 1.5, s * 0.65), P_(s * 1.5, -s * 0.65)], { fill: col, c: 'none', f });
  };
  const txt = (d, x, y, t, o) => d.textPx(d.X(x), d.Y(y), t, o);
  const box = (d, x0, y0, x1, y1, fill, o) => d.path([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], Object.assign({ fill, c: 'none' }, o));
  /* the whole engine cut along the axis, upper half, with the wall as it is built */
  const half = (d, m, o) => { o = o || {}; const a = o.a == null ? m.xmin : o.a, b = o.b == null ? m.xmax : o.b; d.frame(a, o.y0 || 0, b, o.y1 || Math.max(top(m, a), top(m, b)), { pad: o.pad || [50, 50, 26, 50] }); V.layers(d, m, a, b); d.axis(); };
  const engineBox = m => [m.xmin, 0, m.xmax, top(m, m.xmin) + 1];
  /* a band along the wall from r + lo to r + hi (mm outward of the gas face), in the colour of f(x) */
  const strip = (d, m, lo, hi, f, k) => { const g = m.gxs; for (let i = 0; i < g.length - 1; i++) { const a = g[i], b = g[i + 1], c = f((a + b) / 2); if (c == null) continue; d.path([[a, m.rAt(a) + lo(a)], [b, m.rAt(b) + lo(b)], [b, m.rAt(b) + hi(b)], [a, m.rAt(a) + hi(a)]], { fill: c, c: 'none', f: k }); } };
  const outline = (d, m, f, o) => d.path(m.gxs.map(x => [x, f(x)]), o);
  const cellAt = (d, m, x, o) => V.cell(d, m, x, o);
  const wallBox = m => { if (!m.L) return [0, 0, 0, 0]; const x = st(m), r = m.rAt(x); return [x - 1.5, r, x + 1.5, top(m, x)]; };
  const col = (m, v, k) => { const r = (m.ranges && m.ranges[k || 'wall_t']) || [300, 1300]; return V.ramp(v, r[0], r[1]); };
  /* ticks of a chart whose y is a temperature or a pressure already in the shown unit */
  const chart = (d, x0, y0, x1, y1, o, pad) => { d.frame(x0, y0, x1, y1, { free: true, pad: pad || [30, 22, 44, 54] }); d.ticks(o); };
  /* camera frame for the whole engine turned by yaw and pitch: the far end rises and the near end is enlarged by perspective */
  const whole = (m, yaw, pitch, wall) => { const L = m.xmax - m.xmin, D = Math.PI / 180; return { span: 2.35 * (Math.max(m.rAt(m.xmin), m.rAt(m.xmax)) + (wall || 3)) + 1.2 * L * Math.sin(yaw * D) * Math.sin(pitch * D), wide: 1.3 * L }; };
  const span = (v, f) => { const a = Math.min(...v), b = Math.max(...v), p = (b - a || 1) * (f || 0.08); return [a - p, b + p]; };
  /* the engine wall as a small silhouette along the bottom of a chart */
  const ghost = (d, m, y0, h) => { const rm = m.rAt(m.xmin); d.path([[m.xmin, y0]].concat(m.gxs.map(x => [x, y0 + m.rAt(x) / rm * h]), [[m.xmax, y0]]), { fill: 'var(--grid)', c: 'none' }); };
  const open3 = (id, field, title, extra) => Object.assign({ id, title, sub: () => '3-D, drag to turn', h: 300, cad: m => (m.L ? { look: [28, 18], at: [0.15 * m.rt, 0, 0], span: 5 * m.rt, cut: 60, field } : need), draw(d, m) { if (!m.L) return; const x = m.xt; d.note(...d.at([x, -m.rt, 0]), -40, 46, 'Throat Ø' + C.mmT(2 * m.rt, 1), { f: 'dt' }); } }, extra);

  /* ================================================ 4.1 coolant ================================================ */
  const pt = { id: 'pt', title: 'Coolant pressure and temperature', sub: () => '1-D run', h: 320, noScale: true,
    draw(d, m) {
      if (!m.L) return need; const t = figT(m); if (state(t)) return state(t); const f = t.d, L = f.legs[0], TK = v => KIND.T.to(v), PP = v => KIND.P.to(v * 1e5);
      const key = L.T_pc.some(v => v != null) ? 'T_pc' : 'T_sat', name = key === 'T_pc' ? 'pseudo-critical temperature' : 'boiling temperature';
      const b = L.T_b.map((v, i) => [TK(v), PP(L.p_bar[i])]), w = L.T_wc.map((v, i) => [TK(v), PP(L.p_bar[i])]), s = L[key].map((v, i) => (v == null ? null : [TK(v), PP(L.p_bar[i])])).filter(Boolean).sort((a, z) => a[1] - z[1]), pc = f.p_crit_bar == null ? null : PP(f.p_crit_bar);
      const all = b.concat(w, s), [x0, x1] = span(all.map(p => p[0]), 0.1), [y0, y1] = span(all.map(p => p[1]).concat(pc == null ? [] : [pc]), 0.22); chart(d, x0, y0, x1, y1, { x: 'Coolant temperature, ' + ku('T'), y: ku('P') + '(abs)' }, [46, 22, 44, 54]);
      if (s.length > 1) { d.path(s, { c: 'bad', w: 1.6, dash: '6 4' }); d.note(...s[s.length - 1], 10, -14, name[0].toUpperCase() + name.slice(1), { c: 'bad' }); }
      if (pc != null) { d.path([[x0, pc], [x1, pc]], { c: 'soft', dash: '2 4' }); txt(d, x1, pc, 'Critical pressure ' + P(f.p_crit_bar * 1e5), { a: 'end', c: 'soft' }); }
      d.path(w, { c: '#c9702b', w: 2 }); d.path(b, { c: '#3b7dd8', w: 3, f: 'cool' });
      const n = b.length, i0 = L.T_b.indexOf(Math.min(...L.T_b)), i1 = L.T_b.indexOf(Math.max(...L.T_b)); d.circle; d.note(...b[i0], 24, 26, 'Inlet ' + T(L.T_b[i0]) + ', ' + P(L.p_bar[i0] * 1e5), { f: 'tin pin' }); d.note(...b[i1], 20, 30, 'Outlet ' + T(L.T_b[i1]) + ', ' + P(L.p_bar[i1] * 1e5));
      const im = L.T_wc.indexOf(Math.max(...L.T_wc)); d.note(...w[im], -30, -24, 'Hottest channel wall ' + T(L.T_wc[im]));
      d.key([['#3b7dd8', cname(m)[0].toUpperCase() + cname(m).slice(1) + ', bulk'], ['#c9702b', 'at the channel wall']]);
    } };
  const coolant3 = { id: 'coolant3', title: 'Coolant in the jacket', sub: () => '3-D, coloured by coolant temperature', h: 320,
    cad: m => (m.L ? { look: [28, 20], at: [(m.xmin + m.xmax) / 2, 0, 0], ...whole(m, 28, 20), cut: 60, field: 'coolant_t' } : need),
    draw(d, m) { if (!m.L) return; const up = cool(m).direction !== 'co', a = up ? m.xmax : m.xmin, b = up ? m.xmin : m.xmax, s = sum(m); d.note(...d.at([a, top(m, a), 0]), up ? -30 : 30, -26, 'In ' + T(cool(m).T_in), { f: 'tin' }); if (s) d.note(...d.at([b, top(m, b), 0]), up ? 30 : -30, -26, 'Out ' + T(s.coolant_T_out)); } };
  V.add('4.1', [pt, coolant3]);

  /* ================================================ 4.4 manifolds and jacket ================================================ */
  const ends = m => { const c = cool(m), v = (z, dflt) => (typeof z === 'number' ? z * 1e3 : { injector: m.xmin, throat: 0, exit: m.xmax }[z == null ? dflt : z]); return [v(c.x_from, 'injector'), v(c.x_to, 'exit')]; };
  const passes = m => { const c = cool(m); return c.layout === 'up_and_back' ? 2 : c.layout === 'multi_pass' ? c.passes || 3 : 1; };
  const path = { id: 'flowpath', title: 'Way of the coolant', sub: m => { const n = passes(m); return (n > 1 ? n + ' passes, ' : 'single pass, ') + (cool(m).direction === 'co' ? 'starting at the injector end' : 'starting at the exit end'); }, h: 300, wide: true, x: true, box: engineBox,
    draw(d, m) {
      if (!cool(m).coolant) return need;
      const n = passes(m), up = cool(m).direction !== 'co', [a, b] = ends(m), s = sum(m), c = m.t2 && m.t2.circuits && m.t2.circuits[0], mf = cool(m).manifold, rm = top(m, m.xmin), gap = 0.11 * rm, xs = m.gxs.filter(x => x >= a && x <= b);
      const side = (x, area) => (area ? Math.sqrt(area) * 1e3 : 0), y1 = rm + gap * (n + 1.5);
      half(d, m, { y1, a: m.xmin - 4, b: m.xmax + 4, pad: [44, 20, 48, 20] });
      for (let i = 0; i < n; i++) { const o = x => top(m, x) + gap * (i + 0.8), rev = (i % 2 === 0) === up, pts = xs.map(x => [x, o(x)]); d.path(pts, { c: '#3b7dd8', w: 2.2, same: true, f: 'lay dirn' }); [0.16, 0.5, 0.84].forEach(u => { const k = Math.round(u * (pts.length - 2)); arrow(d, pts[rev ? k + 1 : k], pts[rev ? k : k + 1], '#3b7dd8', 2.2, 'dirn'); }); }
      if (mf) [[up ? b : a, mf.inlet_area], [(n % 2 ? !up : up) ? b : a, mf.outlet_area]].forEach(([x, ar]) => { const w = side(x, ar), r = top(m, x); box(d, x - w / 2, r, x + w / 2, r + w, d.hatch(V.COL.shell, true), { c: 'ink', w: 1.2 }); });
      const inR = up, outR = n % 2 ? !up : up, end = right => (right ? b : a), lab = (right, dy, t, f) => { const x = end(right); d.note(x, top(m, x) + gap * 0.8, right ? -14 : 14, dy, t, { f }); };
      lab(inR, -30, 'In: ' + (s && c ? P(c.p_in) + '(abs), ' : '') + T(cool(m).T_in), 'tin pin'); lab(outR, inR === outR ? -50 : -30, 'Out: ' + (s && c ? P(c.p_out) + '(abs), ' + T(s.coolant_T_out) : 'no result yet'), 'dpj');
      if (s && c) d.textPx(d.W / 2, d.H - 26, kd('M', c.mdot, 3) + ' ' + ku('M') + ' of ' + cname(m) + ', jacket drop ' + P(s.jacket_dp), { b: 1 });
      d.textPx(d.W / 2, d.H - 8, mf ? 'Square rings of the stated flow areas' : 'No ring manifold in this design', { c: 'soft' });
    } };
  const jacket3 = { id: 'jacket3', title: 'Jacket', sub: () => '3-D, outer wall clear, drag to turn', h: 300, wide: true, box: engineBox,
    cad: m => (m.L ? { look: [34, 22], at: [(m.xmin + m.xmax) / 2, 0, 0], ...whole(m, 34, 22), alpha: 0.18, hide: ['inj'], field: 'coolant_t' } : need),
    draw(d, m) { if (!m.L) return; const x = m.xt; d.note(...d.at([x, -top(m, x), 0]), -40, 40, Math.round(m.S.n[0]) + ' channels', { f: 'lay' }); } };
  const ringSec = { id: 'ring', title: 'Ring manifold sections', sub: () => 'square of the stated flow area, cut', h: 260, wide: true, when: m => !!cool(m).manifold,
    draw(d, m) {
      const mf = cool(m).manifold, a = Math.sqrt(mf.inlet_area) * 1e3, b = Math.sqrt(mf.outlet_area) * 1e3, M = Math.max(a, b), gap = M * 1.4; d.frame(-M * 0.2, -M * 0.5, a + gap + b + M * 0.2, M * 1.1, { pad: [20, 30, 20, 30] });
      [[0, a, 'Inlet', mf.inlet_area], [a + gap, b, 'Outlet', mf.outlet_area]].forEach(([x, w, n, ar]) => { box(d, x, 0, x + w, w, V.COL.fluid, { c: 'ink', w: 1.4 }); d.dim([x, w], [x + w, w], 14, C.mmT(w, 1)); txt(d, x + w / 2, -M * 0.22, n + ', ' + fmt(ar * 1e6, 0) + ' mm²', { b: 1 }); });
    } };
  V.add('4.4', [path, jacket3, ringSec]);

  /* ================================================ 4.2 gas side ================================================ */
  const gasStack = { id: 'gasstack', title: 'From the gas into the coolant', sub: m => (m.L ? where(m) + ', gas film not to scale' : ''), h: 340, at: true, noScale: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const t = figT(m); if (state(t)) return state(t); const x = st(m), f = t.d, TK = v => KIND.T.to(v), Taw = fig(f, 'T_aw', x), a = at(m, 'T_wg', x), b = at(m, 'T_wc', x), c = at(m, 'T_b', x), tw = m.wallAt(x), h = m.hAt(x), film = tw * 1.6, x0 = -film * 1.9, x1 = tw + h * 0.6, dep = m.cfg.deposit && m.cfg.deposit.thickness, small = d.W < 520;
      d.frame(x0, TK(c) - (TK(Taw) - TK(c)) * 0.12, x1, TK(Taw) + (TK(Taw) - TK(c)) * 0.12, { free: true, pad: [24, 24, small ? 88 : 40, 54] }); box(d, x0, d.y0, -film, d.y1, V.COL.gas); box(d, -film, d.y0, 0, d.y1, '#f6dcc3'); box(d, 0, d.y0, tw, d.y1, d.hatch(V.COL.liner), { f: 'liner' }); box(d, tw, d.y0, x1, d.y1, V.COL.fluid);
      const names = (x, up, t, o) => txt(d, x, d.y0 + (d.y1 - d.y0) * (small && up ? 0.1 : 0.03), t, o); d.ticks({ y: ku('T') }); names((x0 - film) / 2, 0, 'Gas', { c: 'soft' }); names(-film / 2, 1, 'Gas film', { c: 'soft', f: 'sil' }); names(tw / 2, 0, (small ? '' : 'Liner ') + C.mmT(tw, 2), { f: 'wl' }); names((tw + x1) / 2, 1, small ? 'Coolant' : cname(m)[0].toUpperCase() + cname(m).slice(1), {});
      const k = Math.min(0.08, 0.3 * tw); d.path([[x0, TK(Taw)], [-film, TK(Taw)], [-film * 0.45, TK(a) + (TK(Taw) - TK(a)) * 0.35], [0, TK(a)], [tw, TK(b)], [tw + k, TK(c) + (TK(b) - TK(c)) * 0.25], [tw + 3 * k, TK(c)], [x1, TK(c)]], { c: 'ink', w: 2.4 });
      d.note(-film * 1.35, TK(Taw), 0, 26, 'Gas drives with ' + T(Taw), { f: 'sc' }); d.note(0, TK(a), small ? -10 : 14, small ? 30 : 46, 'Hot face ' + T(a), { f: 'lim' }); d.note(tw, TK(b), 24, -20, 'Channel side ' + T(b)); d.note((tw + x1) / 2 + 0.1, TK(c), 0, -22, 'Bulk ' + T(c), { f: 'tin' });
      const L = lim(m); if (L) { d.path([[0, TK(L)], [tw, TK(L)]], { c: 'bad', dash: '6 4', same: true, f: 'lim' }); txt(d, tw, TK(L) + (d.y1 - d.y0) * 0.02, 'Limit ' + T(L), { a: 'end', c: 'bad' }); }
      const qc = fig(f, 'q_conv', x), qr = fig(f, 'q_rad', x), yq = TK(c) + (TK(Taw) - TK(c)) * 0.17; arrow(d, [-film * 1.5, yq], [-0.04 * film, yq], '#c9702b', 3.5, 'sc'); if (!small) txt(d, -film * 0.75, yq + (d.y1 - d.y0) * 0.04, 'Convection ' + q2(qc), { f: 'sc' });
      if (qr > 0) { const yr = TK(c) + (TK(Taw) - TK(c)) * 0.06; arrow(d, [-film * 1.5, yr], [-0.04 * film, yr], '#b45309', 1.4, 'ra'); if (!small) txt(d, -film * 0.75, yr + (d.y1 - d.y0) * 0.035, 'Radiation ' + q2(qr), { f: 'ra' }); }
      const hg = 'h gas ' + fmt(fig(f, 'h_g', x), 0) + ' W/(m² K)';
      if (!small) d.note(-film * 0.4, TK(a) + (TK(Taw) - TK(a)) * 0.5, 26, -28, hg, { f: 'sc hl' });
      else [hg, 'Convection ' + q2(qc)].concat(qr > 0 ? ['Radiation ' + q2(qr)] : []).forEach((t, i) => d.textPx(6, d.H - 56 + i * 16, t, { a: 'start' }));
      if (dep) d.textPx(6, d.H - 8, 'Includes a ' + C.umT(dep * 1e6, 0) + ' deposit on the hot face', { a: 'start', c: 'soft' });
    } };
  V.add('4.2', [gasStack, open3('flux3', 'q', 'Heat flux on the wall')]);

  /* ================================================ 4.5 steady result ================================================ */
  const section = { id: 'steady', title: 'Wall coloured by temperature', sub: here, h: 320, at: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const x = st(m), [a, b, c] = ['T_wg', 'T_wc', 'T_b'].map(k => at(m, k, x)), r = (m.ranges && m.ranges.wall_t) || [c, a];
      const cc = cellAt(d, m, x, { pad: [40, 90, 22, 90], n: 1, gas: 0.9, liner: col(m, (a + b) / 2), fill: () => col(m, c), shell: '#cfd4dc' }); if (!cc) return need; const e = cc.half * cc.r;
      d.note(...cc.at(-e * 0.4, 0, 0), -10, 28, 'Hot wall ' + T(a), { f: 'lim' }); d.note(...cc.at(-cc.w * 0.2, cc.tw, 0), -cc.w * d.s, -(cc.h + cc.co) * d.s - 16, 'Channel wall ' + T(b)); d.note(...cc.at(cc.w * 0.1, cc.tw + cc.h / 2, 0), cc.w * d.s, -(cc.h / 2 + cc.co) * d.s - 16, 'Coolant ' + T(c), { f: 'cool tin' });
      d.dim(cc.at(e, 0, 0), cc.at(e, cc.tw, 0), 12, C.mmT(cc.tw, 2), { f: 'wl', along: 'y', side: 1, pos: 0.2 }); d.dim(cc.at(e, cc.tw, 0), cc.at(e, cc.tw + cc.h, 0), 12, C.mmT(cc.h, 2), { along: 'y', side: 1, pos: 0.75 });
      d.key([[col(m, r[0]), T(r[0])], [col(m, (r[0] + r[1]) / 2), T((r[0] + r[1]) / 2)], [col(m, r[1]), T(r[1])]]);
    } };
  V.add('4.5', [section, open3('steady3', 'wall_t', 'Throat in wall temperature')]);

  /* ---- 4.5/cool: how close the channel wall comes to boiling or the pseudo-critical temperature, along the engine ---- */
  const margin = (m, f) => { const L = f.legs[0], key = L.T_pc.some(v => v != null) ? 'T_pc' : 'T_sat'; return { key, name: key === 'T_pc' ? 'pseudo-critical' : 'boiling', d: x => { const s = fig(f, key, x); return s == null || !isFinite(s) ? null : fig(f, 'T_wc', x) - s; } }; };
  const coolAlong = { id: 'coolalong', title: 'Wall and coolant limit', noScale: true, sub: m => 'channel side against the ' + (figT(m) && figT(m).d ? margin(m, figT(m).d).name : 'boiling') + ' temperature, wall drawn 3× thick', h: 300, wide: true, x: true, box: engineBox,
    draw(d, m) {
      if (!m.L) return need; const t = figT(m); if (state(t)) return state(t); const f = t.d, g = margin(m, f), xs = m.gxs.filter(x => g.d(x) != null); if (!xs.length) return 'Neither a boiling nor a pseudo-critical temperature is known for this coolant.';
      const w = x => 3 * (top(m, x) - m.rAt(x)), over = x => g.d(x) != null && g.d(x) > 0; d.frame(m.xmin, 0, m.xmax, m.rAt(m.xmin) + w(m.xmin), { pad: [58, 30, 40, 30] }); d.axis();
      const v = xs.map(g.d), M = Math.max(30, ...v.map(Math.abs)), c = u => V.ramp(u, -M, M); strip(d, m, () => 0, w, x => (g.d(x) == null ? null : c(g.d(x))), 'cool'); outline(d, m, m.rAt, { c: 'ink', w: 1.4 }); outline(d, m, x => m.rAt(x) + w(x), { c: 'ink', w: 0.9 });
      let a = null; const runs = []; m.gxs.forEach((x, i) => { if (over(x) && a == null) a = x; if (a != null && (!over(x) || i === m.gxs.length - 1)) { runs.push([a, x]); a = null; } });
      runs.forEach(([p, q]) => d.path(m.gxs.filter(x => x >= p && x <= q).map(x => [x, m.rAt(x) + w(x) + 1.6]), { c: 'bad', w: 3, same: true }));
      const iw = xs[v.indexOf(Math.max(...v))], il = xs[v.indexOf(Math.min(...v))];
      d.note(iw, m.rAt(iw) + w(iw), iw > (m.xmin + m.xmax) / 2 ? -30 : 30, 34 - d.Y(m.rAt(iw) + w(iw)), (Math.max(...v) > 0 ? 'Most above: ' : 'Closest: ') + T(fig(f, 'T_wc', iw)) + ', ' + C.dT(Math.abs(g.d(iw)), 0) + (g.d(iw) > 0 ? ' over' : ' under'), {});
      d.note(il, m.rAt(il), 20, 34, g.d(il) > 0 ? 'Least over: ' + C.dT(g.d(il), 0) : 'Furthest under: ' + C.dT(-g.d(il), 0), {});
      const len = C.mmT(runs.reduce((s, r) => s + r[1] - r[0], 0), 0), small = d.W < 520; d.textPx(d.W / 2, d.H - 10, runs.length ? (small ? 'Red line: over the limit for ' + len : 'Red line: above the ' + g.name + ' temperature over ' + len + ' of the ' + C.mmT(m.xmax - m.xmin, 0) + ' engine') : small ? 'Under the limit everywhere' : 'The channel wall stays under the ' + g.name + ' temperature everywhere', { b: 1, c: runs.length ? 'bad' : 'ink' });
      d.key([[c(-M * 0.9), C.dT(M, 0) + ' under'], [c(0), 'at it'], [c(M * 0.9), C.dT(M, 0) + ' over']]);
    } };
  const coolSec = { id: 'coolsec', title: 'Flow in one channel', sub: here, h: 320, wide: true, at: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const t = figT(m); if (state(t)) return state(t); const x = st(m), f = t.d, small = d.W < 520, c = cellAt(d, m, x, { pad: small ? [158, 40, 8, 50] : [52, 170, 24, 50], n: 1, gas: 0.6 }); if (!c) return need;
      const p = c.at(c.w / 2, c.tw + c.h * 0.6, 0); d.dim(c.at(-c.w / 2, c.tw + c.h, 0), c.at(c.w / 2, c.tw + c.h, 0), c.co * d.s + 8, C.mmT(c.width, 2), {}); d.dim(c.at(-c.half * c.r, c.tw, 0), c.at(-c.half * c.r, c.tw + c.h, 0), -8, C.mmT(c.h, 2), { along: 'y', side: -1 });
      const rows = [['Velocity', fmt(at(m, 'velocity', x), 1) + ' m/s'], ['Reynolds number', fmt(fig(f, 'Re', x), 0)], ['Prandtl number', fmt(fig(f, 'Pr', x), 1)], ['h coolant', fmt(at(m, 'h_c', x), 0) + ' W/(m² K)'], ['Rib as a fin', fmt(100 * fig(f, 'eta_fin', x), 0) + ' %'], ['Bulk', T(at(m, 'T_b', x))], ['Wall', T(at(m, 'T_wc', x))]];
      if (!small) d.note(...p, 40, -30, 'Coolant', { f: 'cool' }); const ry = i => (small ? 16 + i * 18 : 42 + i * 20); rows.forEach((r, i) => d.textPx(small ? 10 : d.W - 162, ry(i), r[0], { a: 'start', c: 'soft' })); rows.forEach((r, i) => d.textPx(small ? d.W - 10 : d.W - 4, ry(i), r[1], { a: 'end' }));
    } };
  V.add('4.5/cool', [coolAlong, coolSec]);

  /* ---- 4.5/q: the heat balance ---- */
  const balance = { id: 'balance', title: 'Heat balance at the station', sub: here, h: 340, at: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const t = figT(m); if (state(t)) return state(t); const x = st(m), f = t.d, G = 0.75 * (top(m, x) - m.rAt(x)), small = d.W < 520, c = cellAt(d, m, x, { pad: small ? [10, 10, 150, 10] : [16, 180, 28, 180], n: 1, gas: G }); if (!c) return need;
      const qc = fig(f, 'q_conv', x), qr = fig(f, 'q_rad', x), q = at(m, 'q_MW_m2', x), e = c.half * c.r, A_ = (u, y0, y1, w, col_, k) => arrow(d, c.at(u, y0, 0), c.at(u, y1, 0), col_, w, k), w = v => Math.max(1.5, 12 * v / (qc + qr));
      A_(-e * 0.45, -G, -0.02, w(qc), '#c9702b', 'sc'); if (qr > 0) A_(e * 0.1, -G, -0.02, w(qr), '#b45309', 'ra');
      A_(c.w * 0.05, c.tw * 0.1, c.tw * 0.98, Math.min(9, w(q)), '#b91c1c', 'wl'); A_(c.w * 0.05, c.tw, c.tw + c.h * 0.7, w(q), '#1d4ed8', 'cool');
      const rows = [['Convection', q2(qc), '#c9702b', 'sc'], ['Radiation', qr > 0 ? q2(qr) : '', '#b45309', 'ra'], ['Through the liner', q2(q), '#b91c1c', 'wl'], ['Into the coolant', q2(q), '#1d4ed8', 'cool']].filter(r => r[1]), jk = sum(m), all = jk ? fmt(jk.Q_jacket / 1e3, 0) + ' kW' : '';
      if (small) {
        rows.concat([['Hot face', T(at(m, 'T_wg', x))], ['Channel side', T(at(m, 'T_wc', x))]]).forEach((r, i) => { const y = d.H - 130 + i * 18; d.textPx(10, y, r[0], { a: 'start', c: 'soft' }); d.textPx(d.W - 10, y, r[1], { a: 'end' }); if (r[2]) d.raw('<rect x="1" y="' + (y - 9) + '" width="5" height="10" fill="' + r[2] + '"/>'); });
        d.textPx(6, d.H - 22, 'Arrow width follows the flux', { a: 'start', c: 'soft' }); if (all) d.textPx(6, d.H - 7, 'Whole jacket: ' + all + ' into the coolant', { a: 'start', c: 'soft' });
        return;
      }
      d.note(...c.at(-e * 0.45, -G * 0.55, 0), -30, 0, 'Convection ' + q2(qc), { f: 'sc' }); if (qr > 0) d.note(...c.at(e * 0.1, -G * 0.55, 0), 30, 0, 'Radiation ' + q2(qr), { f: 'ra' });
      d.note(...c.at(c.w * 0.05, c.tw * 0.5, 0), e * d.s, 14, 'Through the liner ' + q2(q), { f: 'wl' }); d.note(...c.at(c.w * 0.05, c.tw + c.h * 0.5, 0), e * d.s, -18, 'Into the coolant ' + q2(q), { f: 'cool' });
      d.note(...c.at(-e * 0.9, 0, 0), -30, -4, 'Hot face ' + T(at(m, 'T_wg', x))); d.note(...c.at(-e * 0.9, c.tw, 0), -30, -14, 'Channel side ' + T(at(m, 'T_wc', x)));
      d.textPx(6, d.H - 8, 'Arrow width follows the flux' + (all ? '. Whole jacket: ' + all + ' into the coolant' : ''), { a: 'start', c: 'soft' });
    } };
  V.add('4.5/q', [balance, open3('flux3q', 'q', 'Where the heat goes in')]);

  /* ---- 4.5/p: tank to chamber ---- */
  const steps = { id: 'steps', title: 'Tank to chamber pressure', sub: () => 'the coolant supply, each loss in turn', h: 340, wide: true, noScale: true,
    draw(d, m) {
      const b = m.t2 && m.t2.feed_budget, c = cool(m), k = b && (c.coolant === ((m.cfg.operating || {}).oxidizer || 'LOX') ? b.ox : b.fuel); if (!k) return m.t2 ? 'This design holds no feed pressures. Add a delivery pressure on the Feed stage.' : need;
      const r = k.rows.filter(v => v.included && isFinite(v.dp) && v.dp > 0).slice().reverse(), P_ = v => KIND.P.to(v), del = k.p_delivery, need_ = r.reduce((s, v) => s + v.dp, 0), hi = P_(Math.max(del || 0, need_)) * 1.12, n = r.length + 2;
      const missing = k.missing && k.missing.length ? k.missing.length : 0;
      if (d.W < 520) {      /* a phone: the same steps as rows, pressure to the right */
        let q_ = del == null ? need_ : del; const rows = [['Delivery', 0, q_, '#9db7dd', P(q_)]]; r.forEach((v, j) => { const jk = /jacket|cool/i.test(v.label); rows.push([v.label, q_ - v.dp, q_, jk ? 'var(--mod)' : '#e3a76f', (j < r.length - 1 ? '-' : '') + P(v.dp), jk ? 'dpj' : '']); q_ -= v.dp; }); if (del != null) rows.push([k.margin < 0 ? 'Short' : 'To spare', 0, Math.max(0, q_), k.margin < 0 ? '#e58080' : '#a9cfa4', P(k.margin)]);
        d.frame(0, 0, hi, rows.length, { free: true, pad: [4, 88, missing ? 26 : 6, 8] }); const step = (d.Y(0) - d.Y(1));
        rows.forEach((v, i) => { const y = rows.length - i - 1, py = d.Y(y + 1); box(d, P_(v[1]), y + 0.08, P_(v[2]), y + 0.5, v[3], { f: v[5] || '', c: 'ink', w: 0.8 }); d.textPx(8, py + Math.min(14, step * 0.4), v[0], { a: 'start', sz: 11 }); d.textPx(d.W - 6, d.Y(y) - step * 0.22, v[4], { a: 'end' }); });
        if (missing) d.textPx(8, d.H - 8, missing + ' losses not counted in this design', { a: 'start', c: 'soft' });
        return;
      }
      chart(d, 0, 0, n, hi, { y: ku('P') + '(abs)' }, [34, 12, 62, 54]);
      let p = del == null ? need_ : del; const bar = (i, lo, up, fill, f) => box(d, i + 0.15, P_(lo), i + 0.85, P_(up), fill, { f, c: 'ink', w: 0.8 });
      const name = (i, t1, t2) => { d.textPx(d.X(i + 0.5), d.Y(0) + 16, t1, { sz: 11 }); if (t2) d.textPx(d.X(i + 0.5), d.Y(0) + 30, t2, { sz: 11 }); };
      const two = s => { const w = String(s).split(' '), h = Math.ceil(w.length / 2); return w.length > 1 ? [w.slice(0, h).join(' '), w.slice(h).join(' ')] : [s, '']; };
      bar(0, 0, p, '#9db7dd'); name(0, 'Delivery'); txt(d, 0.5, P_(p) + hi * 0.03, P(p), {});
      r.forEach((v, j) => { const i = j + 1, jk = /jacket|cool/i.test(v.label); bar(i, p - v.dp, p, jk ? 'var(--mod)' : '#e3a76f', jk ? 'dpj' : ''); d.path([[i - 0.15, P_(p)], [i + 0.15, P_(p)]], { c: 'soft', dash: '3 3' }); txt(d, i + 0.5, P_(p) + hi * 0.03, (j < r.length - 1 ? '-' : '') + (j === r.length - 1 ? '' : P(v.dp)), { f: jk ? 'dpj' : '' }); if (j === r.length - 1) txt(d, i + 0.5, P_(p) + hi * 0.03, P(v.dp), {}); name(i, ...two(v.label)); p -= v.dp; });
      if (del != null) { const i = n - 1, sp = k.margin; bar(i, 0, Math.max(0, p), sp < 0 ? '#e58080' : '#a9cfa4'); txt(d, i + 0.5, P_(Math.max(0, p)) + hi * 0.03, P(sp), { c: sp < 0 ? 'bad' : 'ink' }); name(i, sp < 0 ? 'Short' : 'To spare'); }
      if (k.missing && k.missing.length) d.textPx(d.W - 6, 18, 'Not counted: ' + k.missing.slice(0, 3).join(', ').toLowerCase() + (k.missing.length > 3 ? ' and ' + (k.missing.length - 3) + ' more' : ''), { a: 'end', c: 'soft' });
    } };
  const worst = m => { const x = m.L.x, p = m.L.p_bar; let i = 0, g = 0; for (let k = 1; k < x.length; k++) { const v = Math.abs(p[k] - p[k - 1]) / Math.max(1e-6, x[k] - x[k - 1]); if (v > g) { g = v; i = k; } } return { x: (x[i] + x[i - 1]) / 2, g }; };
  const lossSec = { id: 'losssec', title: 'Steepest pressure loss', sub: m => (m.L ? 'x = ' + C.mmT(worst(m).x, 1) + ', 1-D run' : ''), h: 320, wide: true, box: m => { if (!m.L) return [0, 0, 0, 0]; const x = worst(m).x; return [x - 1.5, m.rAt(x), x + 1.5, top(m, x)]; },
    draw(d, m) {
      if (!m.L) return need; const w = worst(m), x = w.x, c = cellAt(d, m, x, { pad: d.W < 520 ? [44, 62, 40, 14] : [44, 130, 40, 60], n: 3, gas: 0.6 }); if (!c) return need;
      d.dim(c.at(-c.w / 2, c.tw + c.h, 0), c.at(c.w / 2, c.tw + c.h, 0), c.co * d.s + 10, C.mmT(c.width, 2), {}); d.dim(c.at(c.half * c.r, c.tw, 0), c.at(c.half * c.r, c.tw + c.h, 0), 8, C.mmT(c.h, 2), { along: 'y', side: 1 });
      d.note(...c.at(0, c.tw + c.h / 2, 0), 30, -(c.h / 2 + c.co) * d.s - 30, fmt(at(m, 'velocity', x), 1) + ' m/s', {}); d.textPx(d.W / 2, d.H - 24, 'Loses ' + kd('P', w.g * 1e5 * 10, 2) + ' ' + ku('P') + ' in ' + C.mmT(10, 0) + ' of engine here', { b: 1 }); d.textPx(d.W / 2, d.H - 8, Math.round(c.nch) + ' channels, ' + C.mmT(c.rib, 2) + ' rib between', { c: 'soft' });
    } };
  V.add('4.5/p', [steps, lossSec]);

  /* ================================================ 4.6 start-up and shutdown ================================================ */
  const trT = m => { const cs = C.cases; if (!cs) return null; return task(m, 'cs-tr', cs.tname(), cs.params(), true, 'Start-up and shutdown'); };
  const tr = m => { const t = trT(m); if (t && t.d) return t.d.run || t.d; return null; }, trState = m => (cool(m).coolant && cool(m).coolant !== 'IPA' ? 'The start-up model holds isopropanol as the coolant only.' : !m.cfg.cooling ? need : state(trT(m), 'Run start-up to see this.'));
  /* when full pressure is first and last reached */
  const phase = r => { const i = r.pc_n.findIndex(v => v >= 0.95), j = r.pc_n.length - 1 - r.pc_n.slice().reverse().findIndex(v => v >= 0.95); return { up: r.t[Math.max(0, i)], cut: i < 0 ? r.t[r.t.length - 1] : r.t[j] }; };
  const picked = {};      /* the moment chosen on the time line of a page */
  const frameAt = (r, t) => { const f = r.frames; let b = 0; f.t.forEach((v, i) => { if (Math.abs(v - t) < Math.abs(f.t[b] - t)) b = i; }); return b; };
  const row = (r, k, i, x) => along(r.frames.x_mm, r.frames[k][i], x);
  const hotT = (r, m) => { let b = 0; r.frames.T_wg.forEach((v, i) => { if (Math.max(...v) > Math.max(...r.frames.T_wg[b])) b = i; }); return r.frames.t[b]; };
  const pick = (id, r, dflt) => (picked[id] == null ? dflt : Math.max(r.t[0], Math.min(r.t[r.t.length - 1], picked[id])));
  /* chamber pressure over time with the phases named. The handle picks the moment that the other views show */
  const timeline = (id, w, dflt, extra) => ({ id: 'time-' + id, title: 'Firing', sub: () => 'drag the handle to pick the moment', h: 220, wide: true, noScale: true,
    draw(d, m) {
      const s = trState(m); if (s) return s; const r = tr(m), p = phase(r), [t0, t1] = w(r, p), t = pick(id, r, dflt(r, p, m));
      chart(d, t0, 0, t1, 1.35, { x: 'Time from ignition, s', y: 'Share of design value', ny: 3 }, [44, 20, 44, 50]);
      const keep = a => r.t.map((v, i) => [v, a[i]]).filter(v => v[0] >= t0 && v[0] <= t1), mx = Math.max(...r.mdot) || 1;
      [[t0, p.up, 'Start', '#fdf1e4'], [p.up, p.cut, 'Full pressure', '#e7efe2'], [p.cut, t1, 'Shutdown', '#e6ecf5']].forEach(([a, b, n, f]) => { a = Math.max(a, t0); b = Math.min(b, t1); if (b - a > (t1 - t0) * 0.01) { box(d, a, 0, b, 1.18, f); txt(d, (a + b) / 2, 1.22, n, { c: 'soft' }); } });
      d.path(keep(r.pc_n), { c: 'ink', w: 2, f: 'trp tsd' }); d.path(keep(r.mdot.map(v => v / mx)), { c: '#3b7dd8', w: 1.6, dash: '5 4', f: 'tld tfl' });
      d.path([[t, 0], [t, 1.12]], { c: 'mod', w: 2, same: true }); d.drag(t, 1.12, { axis: 'x', on: v => { picked[id] = v; V.draw(); } });
      d.textPx(d.X(t) + (d.X(t) > d.W - 110 ? -8 : 8), d.Y(1.06), fmt(t, 2) + ' s', { a: d.X(t) > d.W - 110 ? 'end' : 'start', b: 1 });
      d.textPx(d.W - 6, 14, d.W < 520 ? 'Dashed: coolant flow' : 'Solid: chamber pressure. Dashed: coolant flow', { a: 'end', c: 'soft' });
    } });
  const momentSec = { id: 'moment', title: 'Wall at the moment picked', sub: m => (tr(m) && m.L ? 'at the station, ' + where(m) : ''), h: 320, wide: true, at: true, box: wallBox,
    draw(d, m) {
      const s = trState(m); if (s) return s; if (!m.L) return need; const r = tr(m), p = phase(r), t = pick('all', r, hotT(r, m)), i = frameAt(r, t), x = st(m), [a, b, c, o] = ['T_wg', 'T_wc', 'T_b', 'T_co'].map(k => row(r, k, i, x));
      const cc = cellAt(d, m, x, { pad: [34, 60, 18, 60], n: 1, gas: 0.9, liner: col(m, (a + b) / 2), fill: () => col(m, c), shell: col(m, o) }); if (!cc) return need; const e = cc.half * cc.r;
      d.note(...cc.at(-e * 0.4, 0, 0), -14, 26, 'Hot face ' + T(a), { f: 'lim' }); d.note(...cc.at(-cc.w * 0.4, cc.tw, 0), -40, 6, 'Channel side ' + T(b)); d.text(...cc.at(0, cc.tw + cc.h * 0.45, 0), T(c), { b: 1 }); d.note(...cc.at(e * 0.5, cc.tw + cc.h + cc.co * 0.6, 0), 30, -18, 'Outer wall ' + T(o));
      d.textPx(6, 16, fmt(r.frames.t[i], 2) + ' s, chamber ' + fmt(100 * r.frames.pc_n[i], 0) + ' %', { a: 'start', b: 1 });
    } };
  const momentRun = { id: 'momentx', title: 'Hot wall at that moment', noScale: true, sub: () => 'liner drawn 4× thick', h: 320, wide: true, x: true, box: engineBox,
    draw(d, m) {
      const s = trState(m); if (s) return s; const r = tr(m), t = pick('all', r, hotT(r, m)), i = frameAt(r, t), w = x => 4 * m.wallAt(x), X = r.frames.x_mm, T_ = r.frames.T_wg[i];
      d.frame(m.xmin, 0, m.xmax, m.rAt(m.xmin) + w(m.xmin), { pad: [46, 20, 30, 20] }); d.axis(); strip(d, m, () => 0, w, x => col(m, along(X, T_, x)), 'wl'); outline(d, m, m.rAt, { c: 'ink' }); outline(d, m, x => m.rAt(x) + w(x), { c: 'ink', w: 0.8 });
      const k = T_.indexOf(Math.max(...T_)), x = X[k]; d.note(x, m.rAt(x) + w(x), x > 0 ? -20 : 20, -24, 'Hottest ' + T(T_[k]), { f: 'lim' });
      const rg = (m.ranges && m.ranges.wall_t) || [300, 1300]; d.key([[col(m, rg[0]), T(rg[0])], [col(m, (rg[0] + rg[1]) / 2), T((rg[0] + rg[1]) / 2)], [col(m, rg[1]), T(rg[1])]]);
    } };
  V.add('4.6', [timeline('all', r => [r.t[0], r.t[r.t.length - 1]], (r, p, m) => hotT(r, m)), momentSec, momentRun]);

  /* the wall at several moments of the start or the stop */
  const MOMS = ['#94a3b8', '#3b7dd8', '#16a34a', '#d97706', '#b91c1c'];
  const moments = (r, up) => { const p = phase(r), end = r.t[r.t.length - 1]; return up ? [0.15, 0.35, 0.6, 1].map(u => u * p.up).concat([Math.min(end, p.up + 1)]) : [p.cut, p.cut + 0.2, p.cut + 0.6, Math.min(end, p.cut + 1.5), end]; };
  const times = (d, sets) => { const step = Math.min(74, (d.W - 8) / sets.length), dash = Math.min(14, step - 48); sets.forEach((z, j) => { const px = 6 + j * step; d.raw('<path d="M' + px + ' 12h' + dash + '" stroke="' + MOMS[j] + '" stroke-width="3"/>'); d.textPx(px + dash + 3, 16, fmt(z.t, 2) + ' s', { a: 'start', sz: 11 }); }); };
  const depthView = (id, up) => ({ id: 'depth-' + id, title: 'Through the wall at the station', sub: m => (m.L ? where(m) : ''), h: 340, at: true, noScale: true, box: wallBox,
    draw(d, m) {
      const s = trState(m); if (s) return s; if (!m.L) return need; const r = tr(m), x = st(m), tw = m.wallAt(x), h = m.hAt(x), co = m.shellT, ms = moments(r, up), TK = v => KIND.T.to(v);
      const sets = ms.map(t => { const i = frameAt(r, t); return { t: r.frames.t[i], v: ['T_wg', 'T_wc', 'T_b', 'T_co'].map(k => TK(row(r, k, i, x))) }; }), all = sets.flatMap(z => z.v), [y0, y1] = span(all, 0.16), X1 = tw + h + co, x0 = -0.3 * tw;
      d.frame(x0, y0, X1, y1, { free: true, pad: [46, 14, 44, 54] }); box(d, x0, y0, 0, y1, V.COL.gas); box(d, 0, y0, tw, y1, d.hatch(V.COL.liner), { f: 'liner' }); box(d, tw, y0, tw + h, y1, V.COL.fluid); box(d, tw + h, y0, X1, y1, d.hatch(V.COL.shell, true));
      d.ticks({ x: 'Depth from the hot face, ' + ku('Lmm'), y: ku('T'), fx: v => (v < 0 ? '' : String(+KIND.Lmm.to(v / 1e3).toPrecision(3))) });
      sets.forEach((z, j) => { const [a, b, c, o] = z.v, k = Math.min(0.08, 0.3 * tw); d.path([[0, a], [tw, b], [tw + k, c], [tw + h - k, c], [tw + h, o], [X1, o]], { c: MOMS[j], w: 2.2 }); });
      times(d, sets);
      d.textPx(d.X(tw / 2), d.Y(y0) - 8, 'Liner', {}); d.textPx(d.X(tw + h / 2), d.Y(y0) - 8, 'Coolant', {}); d.textPx(d.X(tw + h + co / 2), d.Y(y0) - 8, 'Outer wall', {});
      const L = lim(m); if (L && TK(L) < y1) { d.path([[0, TK(L)], [tw, TK(L)]], { c: 'bad', dash: '6 4', same: true, f: 'lim' }); d.textPx(d.X(tw) + 4, d.Y(TK(L)) - 5, 'Limit ' + T(L), { a: 'start', c: 'bad' }); }
    } });
  const runView = (id, up) => ({ id: 'run-' + id, title: 'Hot wall along the engine', sub: () => 'at the same moments, engine wall below', h: 340, x: true, noScale: true, box: engineBox,
    draw(d, m) {
      const s = trState(m); if (s) return s; const r = tr(m), ms = moments(r, up), TK = v => KIND.T.to(v), X = r.frames.x_mm, sets = ms.map(t => { const i = frameAt(r, t); return { t: r.frames.t[i], v: r.frames.T_wg[i].map(TK), wc: r.frames.T_wc[i] }; });
      const all = sets.flatMap(z => z.v), [a, b] = span(all, 0.06), y0 = a - (b - a) * 0.28, y1 = b + (b - a) * 0.08; chart(d, m.xmin, y0, m.xmax, y1, { x: 'x from the throat, ' + ku('Lmm'), y: ku('T'), fx: v => String(+KIND.Lmm.to(v / 1e3).toPrecision(3)) }, [46, 16, 44, 54]); ghost(d, m, y0, (a - y0) * 0.9);
      sets.forEach((z, j) => { const [xs, ys] = sorted(X, z.v); d.path(xs.map((x, i) => [x, ys[i]]), { c: MOMS[j], w: 2 }); });
      times(d, sets);
      const L = lim(m); if (L && TK(L) < y1) { d.path([[m.xmin, TK(L)], [m.xmax, TK(L)]], { c: 'bad', dash: '6 4', same: true, f: 'lim' }); txt(d, m.xmin, TK(L), 'Limit ' + T(L), { a: 'start', c: 'bad' }); }
    } });
  V.add('4.6/up', [depthView('up', true), runView('up', true)]);
  V.add('4.6/down', [depthView('down', false), runView('down', false)]);

  /* ---- soak-back ---- */
  const soakT = m => (A.soakP ? m.task('soak', 'soak_back', A.soakP) : null), soakSt = m => { const t = soakT(m); return t && t.d && !t.old ? '' : t && t.busy ? wait : 'Run soak-back to see this.'; };
  const soakPick = (b, t) => { let i = 0; b.t.forEach((v, k) => { if (Math.abs(v - t) < Math.abs(b.t[i] - t)) i = k; }); return i; };
  const soakNow = b => Math.max(0, Math.min(b.t[b.t.length - 1], picked.soak == null ? Math.min(b.t[b.t.length - 1], 5) : picked.soak));
  const soakTime = { id: 'soaktime', title: 'Wall after cut-off', sub: () => 'drag the handle', h: 300, noScale: true,
    draw(d, m) {
      const s = soakSt(m); if (s) return s; const B = soakT(m).d.bounds, F = B.fast, S_ = B.slow, TK = v => KIND.T.to(v), t1 = F.t[F.t.length - 1], t = soakNow(F), ys = F.T_wc_max.concat(S_.T_wc_max, F.T_closeout_max, S_.T_closeout_max).map(TK), [y0, y1] = span(ys, 0.14);
      chart(d, 0, y0, t1, y1, { x: 'Time after cut-off, s', y: ku('T') }, [46, 20, 44, 54]);
      const ln = (b, k, c, dash) => d.path(b.t.map((v, i) => [v, TK(b[k][i])]), { c, w: 2, dash }); ln(F, 'T_wc_max', '#b91c1c'); ln(S_, 'T_wc_max', '#b91c1c', '6 4'); ln(F, 'T_closeout_max', '#3b7dd8'); ln(S_, 'T_closeout_max', '#3b7dd8', '6 4');
      d.path([[t, y0], [t, y1]], { c: 'mod', w: 2, same: true }); d.drag(t, y0 + (y1 - y0) * 0.92, { axis: 'x', on: v => { picked.soak = v; V.draw(); } }); d.textPx(d.X(t) + 8, d.Y(y0 + (y1 - y0) * 0.92) + 4, fmt(t, 1) + ' s', { a: 'start', b: 1 });
      d.key([['#b91c1c', 'Liner'], ['#3b7dd8', 'Outer wall']]); d.textPx(d.W - 6, 34, 'Solid: fast boiling. Dashed: slow boiling', { a: 'end', c: 'soft' });
    } };
  const soakSec = (id, title, key) => ({ id: 'soak-' + id, title, sub: () => 'whole jacket', h: 300, box: m => (m.L ? wallBox(m) : [0, 0, 0, 0]),
    draw(d, m) {
      const s = soakSt(m); if (s) return s; if (!m.L) return need; const b = soakT(m).d.bounds[key], i = soakPick(b, soakNow(b)), a = b.T_wc_max[i], o = b.T_closeout_max[i], tb = b.T_b_max[i], lf = b.liquid_fraction[i], x = st(m);
      const c = cellAt(d, m, x, { pad: [34, 60, 30, 60], n: 1, gas: 0.7, liner: col(m, a), fill: () => (lf > 0.005 ? col(m, tb) : '#f1f5f9'), shell: col(m, o) }); if (!c) return need; const e = c.half * c.r;
      d.note(...c.at(-e * 0.4, c.tw * 0.5, 0), -20, 34, 'Liner ' + T(a)); d.note(...c.at(e * 0.5, c.tw + c.h + c.co * 0.6, 0), 30, -16, 'Outer wall ' + T(o)); d.note(...c.at(0, c.tw + c.h * 0.5, 0), -e * d.s - 14, -30, lf > 0.005 ? 'Coolant ' + T(tb) : 'Dry');
      d.textPx(6, 16, fmt(b.t[i], 1) + ' s, ' + fmt(100 * lf, 0) + ' % of the coolant left', { a: 'start', b: 1 });
      d.textPx(d.W / 2, d.H - 8, b.summary.dry_start_s == null ? 'First part of the jacket stays wet' : 'First part of the jacket dry after ' + fmt(b.summary.dry_start_s, 1) + ' s', { c: 'soft' });
    } });
  V.add('4.6/soak', [soakTime, soakSec('fast', 'Wall, fast boiling', 'fast'), soakSec('slow', 'Wall, slow boiling', 'slow')]);

  /* ================================================ 4.7 sweep and what-if ================================================ */
  const sweep = m => { const t0 = A.tk['cool-sw']; if (!t0 || !t0.params) return null; const t = m.task('cool-sw', 'st_range', t0.params); return t && t.d && !t.old ? { t, p: t0.params } : null; };
  const sweepName = p => { const r = (C.ROWS.cooling || []).find(z => (z.multi || [z.path || z.rp]).join() === p.paths.join()); return r ? { lab: String(r.lab).replace(/<[^>]+>/g, ''), kind: C.rowKindOf(r), unit: C.rowUnitOf(r), f: r.k } : { lab: p.paths[0], kind: '', unit: '', f: '' }; };
  const swSec = (id, which, title) => ({ id: 'sw-' + id, title, sub: m => (sweep(m) ? 'at the throat' : ''), h: 300, box: m => (m.L ? [-1.5, m.rt, 1.5, top(m, 0)] : [0, 0, 0, 0]),
    draw(d, m) {
      if (!m.S) return need; const w = sweep(m); if (!w) return 'Run the sweep to see this.'; const rows = w.t.d.rows.filter(r => !r.error && r.T_wg != null); if (!rows.length) return 'No point of the sweep has a solution.'; const n = sweepName(w.p);
      const cur = (() => { let v = m.cfg; w.p.paths[0].split('.').forEach(k => { v = v == null ? v : v[k]; }); return +v; })(), near = rows.reduce((a, r) => (Math.abs(r.x - cur) < Math.abs(a.x - cur) ? r : a), rows[0]), r = which === 'lo' ? rows[0] : which === 'hi' ? rows[rows.length - 1] : near, val = which === 'mid' && isFinite(cur) ? cur : r.x;
      const p = w.p.paths[0].split('.'), key = p[2], isAt = key === 'width' || key === 'height' || key === 'wall', s = m.t1.circuits[0].sections, i = C.mkViz.idxNear(C.mkViz.sortSec(s).x_mm, 0), ss = C.mkViz.sortSec(s);
      const sec = Object.fromEntries(Object.entries(ss).map(([k, v]) => [k, Array.isArray(v) ? v.slice() : v]));
      if (isAt && (w.p.paths.length > 1 || p[3] === 'throat')) sec[key + '_mm'] = sec[key + '_mm'].map(() => val * 1e3);
      if (key === 'n_channels') sec.n_channels = sec.n_channels.map(() => val); if (key === 'helix_deg') sec.helix_deg = (sec.helix_deg || sec.x_mm).map(() => val);
      const mm = Object.assign({}, m, { t1: Object.assign({}, m.t1, { circuits: [Object.assign({}, m.t1.circuits[0], { sections: sec })] }) });
      const over = r.limit_K && r.T_wg > r.limit_K, c = cellAt(d, mm, 0, { pad: [44, 20, 46, 20], n: 3, gas: 0.5, liner: col(m, r.T_wg) }); if (!c) return need;
      d.textPx(d.W / 2, 18, n.lab + ' ' + sig(n.kind ? KIND[n.kind].to(val) : val, 4) + (n.unit ? (n.unit === '°' ? '' : ' ') + n.unit : '') + (which === 'mid' ? ', this design' : ''), { b: 1, f: n.f });
      d.textPx(d.W / 2, d.H - 24, 'Hot wall ' + T(r.T_wg) + (over ? ', over the limit' : ''), { b: 1, c: over ? 'bad' : 'ink', f: 'lim' }); d.textPx(d.W / 2, d.H - 8, 'Jacket drop ' + P(r.jacket_dp) + (which === 'mid' && near.x !== cur && isFinite(cur) ? ' (nearest run ' + sig(n.kind ? KIND[n.kind].to(near.x) : near.x, 3) + ')' : ''), { c: 'soft' });
    } });
  V.add('4.7/sweep', [swSec('lo', 'lo', 'Lowest value'), swSec('mid', 'mid', 'This design'), swSec('hi', 'hi', 'Highest value')]);

  const sensRes = m => { const run = C.studyOf && C.studyOf('4.7/sens'), d = run && run.result && run.result.d, s = sum(m); return d && d.base && s && Math.abs(d.base.T_wg_max_K - s.T_wg_max) < 0.5 ? d : null; };
  /* a study that ends does not redraw the views, so look again while one runs */
  let poll = 0; const sensWait = () => { const r = C.studyOf && C.studyOf('4.7/sens'); if (!r) return 'Run the what-if to see this.'; if (r.status !== 'Running') return r.result ? 'The what-if on this page is of an earlier design. Run it again.' : 'The what-if did not finish.'; if (!poll) poll = setTimeout(() => { poll = 0; V.draw(); }, 700); return 'The what-if is running.'; };
  const PART = { liner_thickness: 'liner', channel_width: 'width', channel_height: 'height', n_channels: 'count', roughness: 'rough', coolant_T_in: 'tin', gas_scale: 'gas', pc: 'gas', of: 'gas', eta_cstar: 'gas', thrust: 'gas', delivery_pressure: 'feed' };
  const SHORT = { liner_thickness: 'Liner thickness', channel_width: 'Channel width', channel_height: 'Channel height', n_channels: 'Channel count', roughness: 'Channel roughness', coolant_T_in: 'Inlet temperature', gas_scale: 'Gas-side heat load', pc: 'Chamber pressure', of: 'Mixture ratio', eta_cstar: 'c* efficiency', thrust: 'Thrust', delivery_pressure: 'Fuel delivery pressure' };
  const sensSec = { id: 'sens', title: 'What moves the hot wall', sub: () => 'throat section, change for one step up', h: 380, wide: true, box: m => (m.L ? [-1.5, m.rt, 1.5, top(m, 0)] : [0, 0, 0, 0]),
    draw(d, m) {
      if (!m.S) return need; const s = sensRes(m); if (!s) return sensWait();
      const rows = s.rows.filter(r => r.output === 'T_wg_max_K' && isFinite(r.y_hi) && isFinite(r.y0)).map(r => ({ r, v: r.y_hi - r.y0 })).sort((a, b) => Math.abs(b.v) - Math.abs(a.v)), small = d.W < 700, c = cellAt(d, m, 0, { pad: small ? [6, 40, 190, 40] : [30, 270, 20, 270], n: 1, gas: 1.1 }); if (!c) return need;
      const e = c.half * c.r, P_ = { gas: c.at(-e * 0.3, -0.45, 0), liner: c.at(-e * 0.6, c.tw * 0.5, 0), width: c.at(-c.w * 0.45, c.tw + c.h * 0.4, 0), height: c.at(c.w * 0.4, c.tw + c.h * 0.9, 0), count: c.at(e * 0.75, c.tw + c.h * 0.5, 0), rough: c.at(c.w * 0.45, c.tw + c.h * 0.2, 0), tin: c.at(0, c.tw + c.h * 0.6, 0), feed: c.at(c.w * 0.1, c.tw + c.h * 0.75, 0) };
      const dv = v => (v > 0 ? '+' : v < 0 ? '-' : '') + C.dT(Math.abs(v), Math.abs(v) < 10 ? 1 : 0), left = ['gas', 'liner', 'width', 'tin'], shown = rows.filter(z => PART[z.r.input] && Math.abs(z.v) >= 0.05), side = { l: [], r: [] };
      shown.slice(0, 8).forEach((z, i) => (left.includes(PART[z.r.input]) && side.l.length < 5 ? side.l : side.r).push([z, i]));
      if (small) { shown.slice(0, 8).forEach((z, i) => { const y = d.H - 172 + i * 19, to = P_[PART[z.r.input]], at_ = [d.X(to[0]) + ((i % 3) - 1) * 14, d.Y(to[1]) + (PART[z.r.input] === 'gas' ? (i % 2) * 16 - 8 : 0)]; d.textPx(10, y, (i + 1) + '. ' + (SHORT[z.r.input] || z.r.input_label), { a: 'start', b: i < 3 ? 1 : 0 }); d.textPx(d.W - 10, y, dv(z.v), { a: 'end', b: i < 3 ? 1 : 0 }); d.textPx(at_[0], at_[1], String(i + 1), { b: 1, c: i < 3 ? 'mod' : 'ink' }); }); d.textPx(10, d.H - 6, 'Numbers on the part, largest change first', { a: 'start', c: 'soft' }); return; }
      [['l', 10, 'start'], ['r', d.W - 10, 'end']].forEach(([k, px, a]) => side[k].forEach(([z, i], j) => { const y = 40 + j * (d.H - 80) / Math.max(1, side[k].length - 1 || 1), t = (i + 1) + '. ' + (SHORT[z.r.input] || z.r.input_label) + ' ' + dv(z.v), to = P_[PART[z.r.input]], f = { liner: 'wl', width: 'wth', height: 'hth', count: 'n', rough: 'ra', tin: 'tin' }[PART[z.r.input]] || ''; d.textPx(px, y, t, { a, b: i < 3 ? 1 : 0, f }); if (!d.other) { const x0 = k === 'l' ? 14 + 230 : d.W - 244; d.path([inv(d, x0, y - 4), to], { c: i < 3 ? 'mod' : 'soft', w: Math.max(1, 5 * Math.abs(z.v) / Math.abs(shown[0].v)), same: true, f }); } }));
      d.textPx(d.W / 2, d.H - 6, 'Line width follows the size of the change. Steps as in the table below', { c: 'soft' });
    } };
  V.add('4.7/sens', [sensSec]);

  /* ================================================ 4.16 boundary layer ================================================ */
  const layerT = m => task(m, 'layer', 'layer', {}, true, 'Boundary layer');
  const BAND = ['#3b7dd8', '#d97706', '#b91c1c', '#8b95a5'];
  const layMag = d_ => { const s = d_.summary; return Math.max(1, Math.floor(0.4 * Math.max(...d_.r) / Math.max(...d_.delta))); };
  const layAlong = { id: 'layalong', title: 'Boundary layer on the wall', noScale: true, sub: m => { const t = layerT(m); return t && t.d ? 'thickness drawn ' + layMag(t.d) + '× thick, coloured by acceleration' : ''; }, h: 320, wide: true, x: true, box: engineBox,
    draw(d, m) {
      const t = layerT(m); if (state(t)) return state(t); const b = t.d, k = layMag(b), X = b.x.map(v => v * 1e3), R = b.r.map(v => v * 1e3), D = b.delta.map(v => v * 1e3), rm = Math.max(...R);
      d.frame(X[0], 0, X[X.length - 1], rm * 1.04, { pad: [56, 20, 34, 20] }); d.axis();
      for (let i = 0; i < X.length - 1; i++) if (b.cooled[i]) d.path([[X[i], R[i]], [X[i + 1], R[i + 1]], [X[i + 1], Math.max(0, R[i + 1] - k * D[i + 1])], [X[i], Math.max(0, R[i] - k * D[i])]], { fill: BAND[b.band[i]] + '55', c: 'none' });
      d.path(X.map((x, i) => [x, R[i]]), { c: 'ink', w: 2 }); d.path(X.map((x, i) => [x, Math.max(0, R[i] - k * D[i])]), { c: 'mod', w: 1.6 });
      const s = b.summary, it = X.reduce((a, v, i) => (Math.abs(v) < Math.abs(X[a]) ? i : a), 0), ie = X.length - 1, im = X.reduce((a, v, i) => (v < 0 && D[i] > D[a] ? i : a), 0);
      if (s.delta_max != null) d.note(X[im], R[im] - k * D[im], -60, 30, 'Thickest before the throat ' + C.mmT(s.delta_max * 1e3, 2), {}); if (s.delta_throat != null) d.note(X[it], R[it], -14, -44, 'Throat ' + C.mmT(s.delta_throat * 1e3, 2), { f: 'dt' }); if (s.delta_exit != null) d.note(X[ie], R[ie] - k * D[ie], -40, 24, 'Exit ' + C.mmT(s.delta_exit * 1e3, 2), {});
      const lm = v => fmt(1e6 * v, 1); d.key([[BAND[0], 'K up to ' + lm(b.limits[0]) + ' millionths'], [BAND[1], 'to ' + lm(b.limits[1])], [BAND[2], 'above']]);
    } };
  const layCross = { id: 'laycross', title: 'Across the passage at the station', sub: m => (m.L ? where(m) + ', to scale' : ''), h: 320, wide: true, at: true,
    box: m => { if (!m.L) return [0, 0, 0, 0]; const x = st(m); return [x - 1.5, 0, x + 1.5, m.rAt(x)]; },
    draw(d, m) {
      const t = layerT(m); if (state(t)) return state(t); if (!m.L) return need; const b = t.d, x = st(m) / 1e3, i = b.x.reduce((a, v, j) => (Math.abs(v - x) < Math.abs(b.x[a] - x) ? j : a), 0), R = b.r[i] * 1e3, D = b.delta[i] * 1e3, Ds = b.delta_star[i] * 1e3;
      d.frame(-R, -R, R, R, { pad: [20, 130, 30, 20] }); d.circle(0, 0, R, { fill: '#f0a868', c: 'ink', w: 2 }); d.circle(0, 0, Math.max(0, R - D), { fill: V.COL.gas, c: 'mod', w: 1 });
      d.note(R * Math.cos(0.75), R * Math.sin(0.75), 40, -14, 'Layer ' + C.mmT(D, 2), {}); d.note((R - D / 2) * Math.cos(-0.6), (R - D / 2) * Math.sin(-0.6), 40, 14, fmt(100 * (1 - Math.pow((R - D) / R, 2)), 0) + ' % of the area', {}); d.text(0, R * 0.12, 'Core gas', { b: 1 });
      d.dim([-R, -R * 0.25], [R, -R * 0.25], 0, 'Ø' + C.mmT(2 * R, 1), { f: 'dt' });
      d.textPx(d.W / 2 - 55, d.H - 22, 'Displacement thickness ' + C.mmT(Ds, 3), { c: 'soft' }); d.textPx(d.W / 2 - 55, d.H - 6, 'Acceleration K ' + fmt(1e6 * b.K[i], 2) + ' millionths', { c: 'soft' });
    } };
  V.add('4.16', [layAlong, layCross]);

  /* ================================================ 4.14 chamber without a jacket ================================================ */
  const uncT = m => { if (A.uncP) { const t = m.task('uncooled', 'uncooled_chamber', A.uncP); if (t && !t.old && (t.d || t.busy || t.err)) return t; } return task(m, 'vx-unc', 'uncooled_chamber', m.cfg.uncooled ? {} : { concept: 'heat_sink', thickness_mm: 10, burn: 5, emissivity: null, T_limit: null }, true, 'Chamber without a jacket'); };
  const uncWhat = u => ({ heat_sink: 'Heat sink', radiation: 'Radiation-cooled', ablative: 'Ablative' }[u.concept] || '') + (u.concept === 'radiation' ? '' : ', ' + fmt(u.burn, 0) + ' s burn');
  const uncRows = t => { const p = t.d.profile; return sorted(p.map(r => r.x_mm), p).reverse ? p.slice().sort((a, b) => a.x_mm - b.x_mm) : p; };
  const uncWall = (p, x) => C.interp(p.map(r => r.x_mm), p.map(r => r.wall_mm), x);
  const uncAlong = { id: 'uncwall', title: 'Plain wall, no jacket', sub: m => { const t = uncT(m); return t && t.d ? uncWhat(t.d.used) + ', colour is the bore after the burn' : ''; }, h: 340, wide: true, x: true, box: engineBox,
    draw(d, m) {
      const t = uncT(m); if (state(t)) return state(t); const u = t.d, p = uncRows(t), has = p[0] && p[0].T_bore_K != null, X = p.map(r => r.x_mm), TB = p.map(r => (has ? r.T_bore_K : 0)), w = x => uncWall(p, x), xm = m.xmin, xe = m.xmax;
      d.frame(xm, 0, xe, Math.max(m.rAt(xm) + w(xm), m.rAt(xe) + w(xe)), { pad: [56, 30, 34, 30] }); d.axis(); const [lo, hi] = span(TB, 0.02), c = x => (has ? V.ramp(C.interp(X, TB, x), lo, hi) : V.COL.liner);
      strip(d, m, () => 0, w, c, ''); outline(d, m, m.rAt, { c: 'ink', w: 1.6 }); outline(d, m, x => m.rAt(x) + w(x), { c: 'ink' }); d.path([[xm, m.rAt(xm)], [xm, m.rAt(xm) + w(xm)]], { c: 'ink' }); d.path([[xe, m.rAt(xe)], [xe, m.rAt(xe) + w(xe)]], { c: 'ink' });
      d.dim([xm + 12, m.rAt(xm)], [xm + 12, m.rAt(xm) + w(xm)], 0, C.mmT(w(xm), 1), { along: 'y', side: 1 });
      if (has) { const i = TB.indexOf(Math.max(...TB)); d.note(X[i], m.rAt(X[i]), 20, 36, 'Hottest bore ' + T(TB[i]), {}); const o = p[i].T_outer_K; if (o != null) d.note(X[i], m.rAt(X[i]) + w(X[i]), 20, -40, 'Outside there ' + T(o), {}); d.key([[V.ramp(lo, lo, hi), T(lo)], [V.ramp((lo + hi) / 2, lo, hi), T((lo + hi) / 2)], [V.ramp(hi, lo, hi), T(hi)]]); }
      const s = u.summary, v = u.verdict, said = [s.unc_time_to_limit != null ? 'Limit reached after ' + fmt(s.unc_time_to_limit, 2) + ' s' : '', v && v.limit ? (v.status === 'fail' ? 'Over ' : 'Limit ') + T(v.limit) : ''].filter(Boolean); (d.W < 520 ? said : [said.join('. ')]).forEach((t, i, all) => d.textPx(d.W / 2, d.H - 8 - (all.length - 1 - i) * 16, t, { b: 1, c: v && v.status === 'fail' ? 'bad' : 'ink' }));
    } };
  /* cutting the ends of a long outline into triangles is slow, so the solid is kept until the shape changes */
  const kept = new Map(), solidOf = (key, pts) => { if (!kept.has(key)) { if (kept.size > 3) kept.clear(); kept.set(key, Object.assign({ id: 'plain', key, group: 'body' }, V.solid.turn(pts, { from: 150, to: 390, n: 64 }))); } return kept.get(key); };
  const unc3 = { id: 'unc3', title: 'Chamber without a jacket', sub: () => '3-D cut, drag to turn', h: 360, wide: true, box: engineBox,
    cad: m => { const t = uncT(m); if (state(t)) return state(t); const p = uncRows(t), w = x => uncWall(p, x), xs = m.gxs.filter((x, i) => i % 4 === 0 || i === m.gxs.length - 1 || Math.abs(x) < 1.5 * m.rt && i % 2 === 0), pts = xs.map(x => [x, m.rAt(x)]).concat(xs.slice().reverse().map(x => [x, m.rAt(x) + w(x)])); return { look: [28, 20], at: [(m.xmin + m.xmax) / 2, 0, 0], ...whole(m, 28, 20, w(m.xmin)), engine: false, solids: () => [solidOf(pts.length + '-' + m.xmax + '-' + w(0) + '-' + w(m.xmin) + '-' + m.rt, pts)] }; },
    draw(d, m) { const t = uncT(m); if (!t || !t.d) return; const p = uncRows(t), x = m.xt; d.note(...d.at([x, -(m.rt + uncWall(p, x)), 0]), -40, 20, 'Solid wall ' + C.mmT(uncWall(p, x), 1), {}); } };
  V.add('4.14', [uncAlong, unc3]);

  /* ================================================ 4.8 hot-wall roughness ================================================ */
  const rg = m => (m.cfg.gas_side || {}).roughness, optsOn = m => !!(rg(m) || m.cfg.coating || Object.values(m.cfg.screens || {}).some(Boolean)), optsT = m => task(m, 'opts', 'opts_results', {}, optsOn(m), 'Options results');
  /* a rough surface, teeth of height h along u0..u1: the height is to scale, the shape is a drawing */
  const teeth = (d, u0, u1, base, h, n, up, fill) => { const pts = [[u0, base]]; for (let i = 0; i <= n * 2; i++) pts.push([u0 + (u1 - u0) * i / (n * 2), base + (up ? 1 : -1) * (i % 2 ? h : 0) * (i % 4 === 1 ? 1 : 0.72)]); pts.push([u1, base]); d.path(pts, { fill, c: 'ink', w: 1 }); };
  const roughHot = { id: 'roughhot', title: 'Hot face against the laminar sublayer', when: m => !!rg(m), sub: m => (rg(m) && m.L ? where(m) + ', heights to scale, tooth shape drawn' : ''), h: 300, at: true,
    draw(d, m) {
      if (!m.L) return need; const t = optsT(m); if (state(t)) return state(t); const r = t.d.rough; if (!r) return 'No roughness result for this design.';
      const x = st(m), ksp = along(r.x_mm, r.ks_plus, x), F = along(r.x_mm, r.F, x), ks = r.ks_um, yp = r.smooth_below === 'boldman_20' ? 20 : 5, sub = yp * ks / ksp, M = Math.max(ks, sub) * 2.1, w = M * 3.2;
      d.frame(0, -M * 0.35, w, M, { pad: [24, 24, 30, 24] }); box(d, 0, 0, w, M, V.COL.gas); box(d, 0, 0, w, sub, '#f6c9a2'); teeth(d, 0, w, 0, ks, 11, true, d.hatch(V.COL.liner)); box(d, 0, -M * 0.35, w, 0, d.hatch(V.COL.liner));
      d.path([[0, sub], [w, sub]], { c: '#c9702b', w: 2, dash: '7 4' });
      d.dim([w * 0.06, 0], [w * 0.06, ks], 0, 'Sand grain ' + C.umT(ks, 1), { f: 'o_rval', along: 'y', side: 1 }); d.dim([w * 0.93, 0], [w * 0.93, sub], 0, 'Sublayer ' + C.umT(sub, 1), { along: 'y', side: -1 });
      d.textPx(d.W / 2, d.Y(M) + 14, ks > sub ? 'Peaks stand out of the sublayer: heat transfer times ' + fmt(F, 2) : 'Peaks stay inside the sublayer: the wall acts smooth', { b: 1 });
      d.textPx(d.W / 2, d.H - 8, 'Roughness number ks+ ' + fmt(ksp, 1) + ', sublayer taken to y+ = ' + yp, { c: 'soft' });
    } };
  const raSec = { id: 'rachan', title: 'Channel wall roughness', sub: m => (m.L ? 'channel at ' + where(m) + ', surface magnified' : ''), h: 300, at: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const x = st(m), ra = cool(m).ra, c = cellAt(d, m, x, { pad: [20, 190, 20, 30], n: 1, gas: 0.6 }); if (!c) return need; if (ra == null) return 'The channel roughness is set by the print orientation in this design.';
      const p = c.at(c.w / 2, c.tw + c.h * 0.5, 0); if (d.other) return; const bx = d.W - 176, by = 50, bw = 160, bh = 150, um = ra * 1e6, sc = 40 / um;
      d.raw('<rect x="' + bx + '" y="' + by + '" width="' + bw + '" height="' + bh + '" rx="6" fill="' + V.COL.fluid + '" stroke="var(--ink)"/>'); let path_ = 'M' + bx + ' ' + (by + bh) + 'V' + (by + 100); for (let i = 0; i <= 16; i++) path_ += 'L' + (bx + i * bw / 16) + ' ' + (by + 100 + (i % 2 ? -1 : 1) * sc * um * (i % 4 < 2 ? 1 : 0.8)); d.raw('<path d="' + path_ + 'V' + (by + bh) + 'Z" fill="' + V.COL.liner + '" stroke="var(--ink)"/>'); d.raw('<path d="M' + d.X(p[0]) + ' ' + d.Y(p[1]) + 'L' + bx + ' ' + (by + 60) + '" stroke="var(--ink)" fill="none" stroke-dasharray="3 3"/>');
      d.raw('<path d="M' + bx + ' ' + (by + 100) + 'h' + bw + '" stroke="var(--ink)" stroke-dasharray="6 4" fill="none"/>'); d.textPx(bx + bw / 2, by + 22, 'Ra ' + C.umT(um, 1), { b: 1, f: 'ra' }); d.textPx(bx + bw / 2, by + 40, 'mean height about the line', { sz: 11 }); d.textPx(bx + bw / 2, by + bh + 16, 'Shape of the teeth is drawn', { c: 'soft', sz: 11 });
      d.note(...c.at(-c.w * 0.3, c.tw + c.h * 0.5, 0), -60, -(c.h / 2 + c.co) * d.s - 8, 'h coolant ' + fmt(at(m, 'h_c', x), 0) + ' W/(m² K)', {});
    } };
  V.add('4.8', [roughHot, raSec]);

  /* ================================================ 4.9 coating ================================================ */
  const coatRes = m => { if (!m.cfg.coating) return null; const t = optsT(m); return t && t.d && t.d.coating; };
  const coatStack = { id: 'coatstack', title: 'Wall as a stack', sub: m => (m.L ? where(m) + ', to scale' + (m.cfg.coating ? '' : ', no coating in this design') : ''), h: 340, at: true, noScale: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const x = st(m), ct = m.cfg.coating, r = coatRes(m); if (ct && !r) return state(optsT(m)) || wait;
      const dep = (m.cfg.deposit && m.cfg.deposit.thickness || 0) * 1e3, tc = ct ? ct.thickness * 1e3 : 0, tw = m.wallAt(x), h = m.hAt(x), TK = v => KIND.T.to(v), gas = (tw + tc + dep) * 0.35, x0 = -tc - dep - gas, x1 = tw + Math.min(h, tw * 1.2);
      const pts = []; if (r) pts.push([-tc, along(r.x_mm, r.T_surface, x), 'Coating face'], [0, along(r.x_mm, r.T_metal, x), 'Metal hot face']); else pts.push([0, at(m, 'T_wg', x), 'Hot face']);
      pts.push([tw, at(m, 'T_wc', x), 'Channel side']); const Tb = at(m, 'T_b', x), all = pts.map(p => TK(p[1])).concat(TK(Tb)), [y0, y1] = span(all, 0.2);
      d.frame(x0, y0, x1, y1, { free: true, pad: [46, 24, 44, 54] }); box(d, x0, y0, -tc - dep, y1, V.COL.gas); if (dep) box(d, -tc - dep, y0, -tc, y1, '#6b6258', { f: '' }); if (tc) box(d, -tc, y0, 0, y1, d.hatch('#e8d9a0', true), { f: 'o_ct o_coat' }); box(d, 0, y0, tw, y1, d.hatch(V.COL.liner), { f: 'liner' }); box(d, tw, y0, x1, y1, V.COL.fluid);
      d.ticks({ x: 'Depth from the metal face, ' + ku('Lmm'), y: ku('T'), fx: v => String(+KIND.Lmm.to(v / 1e3).toPrecision(2)) });
      const line = pts.map(p => [p[0], TK(p[1])]); d.path(line.concat([[tw + 0.05 * tw, TK(Tb)], [x1, TK(Tb)]]), { c: 'ink', w: 2.4 });
      pts.forEach((p, i) => d.note(p[0], TK(p[1]), 20, i === pts.length - 1 ? -20 : i === 0 ? 24 : 34, p[2] + ' ' + T(p[1]), {}));
      d.note((tw + x1) / 2, TK(Tb), 0, -18, 'Coolant ' + T(Tb), {});
      const lay = [[-tc - dep, -tc, 'Deposit ' + C.umT(dep * 1e3, 0), ''], [-tc, 0, 'Coating ' + C.umT(tc * 1e3, 0), 'o_ct'], [0, tw, 'Liner ' + C.mmT(tw, 2), 'wl']].filter(l => l[1] > l[0]);
      lay.forEach((l, i) => d.note((l[0] + l[1]) / 2, y1 - (y1 - y0) * 0.02, i === lay.length - 1 ? 0 : 20, -20, l[2], { f: l[3] }));
      const L = lim(m); if (L && TK(L) < y1) { d.path([[0, TK(L)], [tw, TK(L)]], { c: 'bad', dash: '6 4', same: true }); txt(d, tw, TK(L) - (y1 - y0) * 0.05, 'Limit ' + T(L), { a: 'end', c: 'bad' }); }
      if (ct) d.textPx(d.W - 6, d.H - 8, 'Coating ' + fmt(ct.conductivity, 2) + ' W/(m K)', { a: 'end', c: 'soft' });
    } };
  const coatSec = { id: 'coatsec', title: 'Where the coating sits', when: m => !!m.cfg.coating, sub: here, h: 300, at: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const x = st(m), ct = m.cfg.coating, tc = ct.thickness * 1e3, c = cellAt(d, m, x, { pad: [30, 110, 20, 40], n: 3, gas: 1 }); if (!c) return need;
      d.path(c.arc(c.r, -c.half, c.half).concat(c.arc(c.r - tc, c.half, -c.half)), { fill: '#e8d9a0', c: 'ink', w: 0.8, f: 'o_ct' }); const e = c.half * c.r; d.dim(c.at(e, -tc, 0), c.at(e, 0, 0), 10, C.umT(tc * 1e3, 0), { f: 'o_ct', along: 'y', side: 1 }); d.dim(c.at(e, 0, 0), c.at(e, c.tw, 0), 10, C.mmT(c.tw, 2), { f: 'wl', along: 'y', side: 1, pos: 0.7 });
      d.note(...c.at(-e * 0.5, -tc / 2, 0), 0, 34, 'Coating over channels and ribs', { f: 'o_coat' });
    } };
  V.add('4.9', [coatStack, coatSec]);

  /* ================================================ 4.15 wall near the injector ================================================ */
  const headT = m => task(m, 'headend', 'opts_results', {}, !!(m.cfg.screens || {}).head_end, 'Wall near the injector');
  const head = m => { if (!(m.cfg.screens || {}).head_end) return null; const t = headT(m); return t && t.d && t.d.head ? t.d : null; };
  const injEnd = { id: 'injend', title: 'Injector end of the wall', sub: () => 'cut along the axis', h: 340, x: true, left: true, box: m => [m.xmin, 0, Math.min(m.xmax, m.xmin + 2.2 * m.rAt(m.xmin)), top(m, m.xmin) + 1],
    draw(d, m) {
      const h = head(m), rc = m.rAt(m.xmin), far = h ? h.summary.head_x_end_mm : null, x1 = Math.min(0, far == null ? m.xmin + 2 * rc : Math.max(far + 0.6 * rc, m.xmin + 2 * rc)), plate = 0.16 * rc, y1 = top(m, m.xmin) + 0.5 * rc;
      half(d, m, { a: m.xmin, b: x1, y0: 0, y1, pad: [20, 30, 26, 60] }); box(d, m.xmin - plate, 0, m.xmin, top(m, m.xmin), d.hatch(V.COL.shell), { c: 'ink' }); d.note(m.xmin - plate / 2, rc * (far != null ? 0.06 : 0.55), 26, -6, 'Injector face', {});
      if (far != null) { const s = h.summary, e = Math.min(x1, far); d.path(V.wall(m, m.xmin, e), { c: 'bad', w: 4, f: 'o_she' }); d.dim([m.xmin, top(m, m.xmin)], [e, top(m, e)], 14, 'Measured-chamber data: ' + C.mmT(e - m.xmin, 0) + ' from the face', { along: 'x', f: 'o_she' });
        const q = v => q2(v / 1e6); const lines = [['At the face, this run', m.L ? q2(at(m, 'q_MW_m2', m.xmin)) + ', ' + T(at(m, 'T_wg', m.xmin)) : ''], ['Mean heat flux in that length', ''], ['this run', q(s.head_q_march)], ['triplet data', q(s.head_triplet_q_mid)], ['platelet data', q(s.head_platelet_q_mid)], ['gaseous oxygen data', q(s.head_gox_q_mid)]];
        lines.forEach((l, i) => { d.textPx(d.X(m.xmin) + 20, d.Y(rc * 0.78) + i * 17, l[0], { a: 'start', b: i === 1 ? 1 : 0, c: i === 1 ? 'ink' : 'soft' }); if (l[1]) d.textPx(d.X(m.xmin) + 230, d.Y(rc * 0.78) + i * 17, l[1], { a: 'end' }); }); }
      else { d.textPx(d.X((m.xmin + x1) / 2), d.Y(rc * 0.25), 'Wall near the injector is off:', { c: 'soft' }); d.textPx(d.X((m.xmin + x1) / 2), d.Y(rc * 0.25) + 16, 'this run treats this end like the rest', { c: 'soft' }); }
      if (far == null && m.L) { const x = m.xmin + 0.3 * (x1 - m.xmin); d.note(x, m.rAt(x), 14, 26, 'At the face ' + T(at(m, 'T_wg', m.xmin)), {}); d.note(x, m.rAt(x), 14, 46, q2(at(m, 'q_MW_m2', m.xmin)), {}); }
    } };
  const inj3 = { id: 'inj3', title: 'Corner at the injector', sub: () => '3-D cut, drag to turn', h: 340, box: injEnd.box,
    cad: m => (m.L ? { look: [40, 24], at: [m.xmin + 0.5 * m.rAt(m.xmin), -0.2 * m.rAt(m.xmin), 0], span: 2.9 * m.rAt(m.xmin), cut: 90, field: 'q' } : need),
    draw(d, m) { if (!m.L) return; d.note(...d.at([m.xmin, -top(m, m.xmin), 0]), 10, 36, 'Injector end', {}); } };
  V.add('4.15', [injEnd, inj3]);

  /* ================================================ 4.10 screens ================================================ */
  /* curvature of the channel path at x, normal to the wall: Euler and Meusnier on the contour and the spiral angle */
  const bend = (m, x) => { const e = 0.04 * m.rt, r0 = m.rAt(x - e), r1 = m.rAt(x), r2 = m.rAt(x + e), d1 = (r2 - r0) / (2 * e), d2 = (r2 - 2 * r1 + r0) / (e * e), s = m.t1.circuits[0].sections, b = (s.helix_deg ? along(s.x_mm, s.helix_deg, x) : 0) * Math.PI / 180, km = d2 / Math.pow(1 + d1 * d1, 1.5); return Math.cos(Math.atan(d1)) / (r1 + m.wallAt(x) + m.hAt(x) / 2) * Math.sin(b) ** 2 - km * Math.cos(b) ** 2; };
  const bendView = { id: 'bend', title: 'Throat bend', sub: () => 'along the axis', h: 320, x: true, box: m => [-1.4 * m.rt, 0.6 * m.rt, 1.4 * m.rt, top(m, 1.4 * m.rt) + 1],
    draw(d, m) {
      if (!m.S) return need; const a = Math.max(m.xmin, -1.5 * m.rt), b = Math.min(m.xmax, 1.5 * m.rt), y1 = Math.max(top(m, a), top(m, b)); d.frame(a, m.rt * 0.35, b, y1 + 0.3 * m.rt, { pad: [16, 40, 20, 40] }); V.layers(d, m, a, b);
      const k = bend(m, 0), R = 1 / Math.abs(k), y = m.rt + m.wallAt(0) + m.hAt(0) / 2; d.path(m.gxs.filter(x => x > a && x < b).map(x => [x, m.rAt(x) + m.wallAt(x) + m.hAt(x) / 2]), { c: '#1d4ed8', w: 1.6, dash: '6 3', same: true, f: 'o_scv' });
      d.note(0, y, -20, -64, 'Bend radius ' + C.mmT(R, 1), { f: 'o_scv' }); d.note(0, m.rt, 20, 44, k < 0 ? 'Liner face outside the bend' : 'Liner face inside the bend', {});
      const r = optsT(m), S = r && r.d && r.d.summary; if (S && S.c0_curv_h_factor_max != null) d.textPx(d.W / 2, d.H - 6, 'Coolant heat transfer times ' + fmt(S.c0_curv_h_factor_min, 2) + ' to ' + fmt(S.c0_curv_h_factor_max, 2) + ' (in the run)', { b: 1, f: 'o_scv' }); else d.textPx(d.W / 2, d.H - 6, 'The curvature factor is not in the run', { c: 'soft', f: 'o_scv' });
    } };
  const swirl = { id: 'swirl', title: 'Swirl at the throat', sub: () => 'swirl sketched', h: 320, box: wallBox,
    draw(d, m) {
      if (!m.S) return need; const c = cellAt(d, m, 0, { pad: [40, 60, 30, 60], n: 1, gas: 0.5 }); if (!c) return need; const k = bend(m, 0), out = k < 0 ? -1 : 1;
      const cx = c.w * 0.23, cy = c.tw + c.h * 0.5, rx = c.w * 0.18, ry = c.h * 0.3;
      [[-1, -1], [1, 1]].forEach(([s, turn]) => { const pts = Array.from({ length: 28 }, (_, i) => { const a = Math.PI / 2 - turn * out * i / 30 * 2 * Math.PI; return c.at(s * cx + rx * Math.cos(a), cy + ry * Math.sin(a), 0); }); d.path(pts, { c: '#1d4ed8', w: 1.6, same: true, f: 'o_scv' }); arrow(d, pts[26], pts[27], '#1d4ed8', 1.6, 'o_scv'); });
      d.note(...c.at(0, c.tw + c.h * 0.9, 0), 50, -c.co * d.s - 26, 'Two counter-turning cells', { f: 'o_scv' }); d.note(...c.at(-c.w * 0.3, c.tw, 0), -30, 40, 'Liner ' + C.mmT(c.tw, 2), { f: 'wl' }); d.textPx(d.W / 2, d.H - 6, C.mmT(c.width, 2) + ' wide, ' + C.mmT(c.h, 2) + ' high', { c: 'soft' });
    } };
  const axial = { id: 'axial', title: 'Heat along the wall', noScale: true, sub: m => (m.L ? 'liner 4× thick' : ''), h: 320, x: true,
    draw(d, m) {
      if (!m.L) return need; const a = Math.max(m.xmin, -2.5 * m.rt), b = Math.min(m.xmax, 2.5 * m.rt), w = x => 4 * m.wallAt(x), ho = m.L.x.reduce((p, v, i) => (v >= a && v <= b && m.L.T_wg[i] > m.L.T_wg[p] ? i : p), m.L.x.findIndex(v => v >= a)), xh = m.L.x[ho];
      d.frame(a, m.rt * 0.75, b, Math.max(m.rAt(a), m.rAt(b)) + w(a), { pad: [52, 20, 30, 20] }); const xs = m.gxs.filter(x => x >= a && x <= b); for (let i = 0; i < xs.length - 1; i++) d.path([[xs[i], m.rAt(xs[i])], [xs[i + 1], m.rAt(xs[i + 1])], [xs[i + 1], m.rAt(xs[i + 1]) + w(xs[i + 1])], [xs[i], m.rAt(xs[i]) + w(xs[i])]], { fill: col(m, at(m, 'T_wg', (xs[i] + xs[i + 1]) / 2)), c: 'none' });
      d.path(xs.map(x => [x, m.rAt(x)]), { c: 'ink' }); d.path(xs.map(x => [x, m.rAt(x) + w(x)]), { c: 'ink', w: 0.8 });
      [-1, 1].forEach(s => { const p = xh + s * 0.1 * m.rt, q = xh + s * 0.8 * m.rt; if (q > a && q < b) arrow(d, [p, m.rAt(p) + w(p) / 2], [q, m.rAt(q) + w(q) / 2], 'var(--ink)', 2.5, 'o_sax'); });
      const t = optsT(m), S = t && t.d && t.d.summary, on = (m.cfg.screens || {}).axial_conduction && S && S.axial_T_peak_1d != null;
      d.note(xh, m.rAt(xh) + w(xh), 0, -30, 'Hottest ' + T(at(m, 'T_wg', xh)), {});
      d.textPx(d.W / 2, 16, on ? 'Peak ' + T(S.axial_T_peak_1d) + ' without, ' + T(S.axial_T_peak_screen) + ' with conduction along the wall (drop ' + C.dT(S.axial_peak_drop, 1) + ')' : 'Conduction along the wall is not worked out', { b: 1, f: 'o_sax' });
    } };
  V.add('4.10', [axial, bendView, swirl]);

  /* ================================================ 4.11 channel fault ================================================ */
  const faultT = m => { if (!A.faultP) return null; const t = m.task('fault', 'cae_fault', A.faultP); return t && t.d && !t.old ? t.d : null; };
  const worstCase = f => { const ok = f.cases.slice(1).filter(c => c.line_faulty); return ok.find(c => c.case === f.worst) || ok[0]; };
  const faultSec = { id: 'fault', title: 'Blocked channel and neighbours', sub: m => { const f = faultT(m); const c = f && worstCase(f); return c ? c.case.replace(/ \(.*\)/, '') + ' in the middle channel, at ' + (m.L ? where(m) : '') : m.L ? where(m) : ''; }, h: 340, at: true, wide: true, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const x = st(m), f = faultT(m), c = f && worstCase(f), vv = c && c.line_faulty, o = c && c.line_others, Tf = vv && along(vv.x_mm, vv.T_wg, x), To = o && along(o.x_mm, o.T_wg, x);
      const cc = cellAt(d, m, x, { pad: [44, 40, 52, 40], n: 5, gas: 0.8, fill: k => (k === 0 ? '#e0703f' : V.COL.fluid) }); if (!cc) return need;
      d.note(...cc.at(0, cc.tw + cc.h / 2, 0), 0, -(cc.h / 2 + cc.co) * d.s - 22, c ? 'Starved: ' + fmt(100 * c.m_faulty_over_nom, 0) + ' % of the flow' : 'The channel taken as faulty', {});
      d.note(...cc.at(0, cc.tw + cc.h / 2, 1), 40, cc.h * d.s + 66, To != null ? 'Beside it ' + T(To) : 'Healthy neighbour', {}); if (c) { d.note(...cc.at(0, 0, 0), -30, 34, 'Under it ' + T(Tf), {}); d.note(...cc.at(0, cc.tw + cc.h * 0.25, -1), -50, -(cc.co + cc.h) * d.s - 10, 'Flow there ' + fmt(100 * c.m_others_over_nom, 0) + ' %', {}); }
      const note = c ? ['Peak anywhere ' + T(c.faulty.T_wg_max) + ', healthy ' + T(f.cases[0].faulty.T_wg_max), f.limit_K ? 'Limit ' + T(f.limit_K) : ''] : ['Run the channel what-if for temperatures.', 'No conduction between channels']; d.textPx(d.W / 2, d.H - 22, note[0], { b: c ? 1 : 0, c: c ? 'ink' : 'soft' }); d.textPx(d.W / 2, d.H - 6, note[1], { c: 'soft' });
    } };
  const chanSolid = (m, g) => { const P_ = [], N = [], n = g.x_mm.length, nb = g.n_channels, pts = i => { const r0 = g.r_mm[i] + g.t_mm[i], r1 = r0 + g.h_mm[i] * 1.05, half = g.w_circ_mm[i] / (2 * r0), th = g.phase_rad[i]; return [[r0, th - half], [r0, th + half], [r1, th + half], [r1, th - half]].map(([r, a]) => [g.x_mm[i], r * Math.cos(a), r * Math.sin(a)]); };
    const tri = (a, b, c) => { const u = b.map((v, k) => v - a[k]), w = c.map((v, k) => v - a[k]), nn = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], l = Math.hypot(...nn) || 1; [a, b, c].forEach(p => { P_.push(...p); N.push(...nn.map(v => v / l)); }); };
    for (let i = 0; i < n - 1; i++) { const a = pts(i), b = pts(i + 1); for (let k = 0; k < 4; k++) { const j = (k + 1) % 4; tri(a[k], a[j], b[j]); tri(a[k], b[j], b[k]); } } return { P: P_, N }; };
  const fault3 = { id: 'fault3', title: 'Which channel', sub: () => '3-D, outer wall off, drag to turn', h: 300, wide: true, box: engineBox,
    cad: m => { if (!m.L) return need; const t = m.task('g3d', 'geom3d', { nx: 220 }, { run: true, label: '3-D geometry' }); if (!t || !t.d) return 'Building the 3-D geometry'; const g = t.d.circuits ? t.d.circuits[0] : t.d; if (!g.phase_rad) return 'No channel path for this design.'; return { look: [30, 20], at: [(m.xmin + m.xmax) / 2, 0, 0], ...whole(m, 30, 20), hide: ['closeout', 'inj'], solids: () => [Object.assign({ id: 'bad', key: g.phase_rad.length + '-' + g.phase_rad[5] + '-' + g.r_mm[5] + '-' + g.n_channels, group: 'fit', paint: [0.85, 0.12, 0.1] }, chanSolid(m, g))] }; },
    draw(d, m) { const t = m.task('g3d', 'geom3d', { nx: 220 }, { run: true }); if (!t || !t.d || !t.d.phase_rad) return; const g = t.d, i = Math.round(g.x_mm.length * 0.25), r = g.r_mm[i] + g.t_mm[i] + g.h_mm[i]; d.note(...d.at([g.x_mm[i], r * Math.cos(g.phase_rad[i]), r * Math.sin(g.phase_rad[i])]), 20, -40, 'Faulty channel, 1 of ' + g.n_channels, {}); } };
  V.add('4.11', [faultSec, fault3]);

  /* ================================================ 4.12 thermocouples ================================================ */
  const tcP = m => { const s = A.tc || {}, dl = String(s.depths || '0.2, 0.5, 0.8').split(/[,;\s]+/).filter(Boolean).map(v => KIND.Lmm.from(+v) * 1e3).filter(v => v >= 0 && isFinite(v)).slice(0, 6); return dl.length ? dl : [0.2, 0.5, 0.8]; };
  const tcT = m => { const s = A.tc || {}; if (s.applied) { const t = m.task('r8-tc', 'tc', s.applied); if (t && t.d && !t.old) return t; } if (!m.L) return null; return task(m, 'vx-tc', 'tc', { x_mm: +hot(m).toFixed(3), depth_mm: tcP(m), model: s.model || 'auto' }, true, 'Thermocouple readings'); };
  const TCC = '#b45309';
  const tcSec = { id: 'tcsec', title: 'In the wall', sub: m => { const t = tcT(m); return t && t.d ? (t.d.readings[0].model === '2d' ? '2-D' : '1-D') + ', x = ' + C.mmT(t.d.readings[0].x_mm, 1) : ''; }, h: 320, box: wallBox,
    draw(d, m) {
      if (!m.L) return need; const t = tcT(m); if (state(t)) return state(t); const rd = t.d.readings, x = rd[0].x_mm, c = cellAt(d, m, x, { pad: [20, 130, 20, 40], n: 1, gas: 0.6 }); if (!c) return need;
      rd.forEach((r, i) => { const u = (r.s_mm || 0), p = c.at(u, r.depth_mm, 0); d.path([c.at(u, c.H + 0.4, 0), p], { c: '#6b7280', w: 1.4, same: true }); d.circle(p[0], p[1], 5 / d.s, { fill: '#ffd23f', c: 'ink' }); d.textPx(d.X(p[0]) - 9, d.Y(p[1]) + 4, 'TC' + (i + 1), { a: 'end' }); d.note(p[0], p[1], 50, ((rd.length - 1) / 2 - i) * 22 + 4, T(r.reading_K), {}); });
      d.note(...c.at(-c.half * c.r * 0.5, 0, 0), -10, 28, 'Hot face there ' + T(rd[0].T_wg_K), {});
      d.dim(c.at(-c.half * c.r, 0, 0), c.at(-c.half * c.r, c.tw, 0), -10, C.mmT(c.tw, 2), { f: 'wl', along: 'y', side: -1 });
      d.textPx(6, 14, (d.W < 420 ? 'Depths ' : 'Depths from the hot face: ') + rd.map(r => C.mmT(r.depth_mm, 2)).join(', '), { a: 'start', c: 'soft' });
    } };
  const tcErr = { id: 'tcerr', title: 'What a reading leaves out', sub: () => '', h: 320, noScale: true,
    draw(d, m) {
      if (!m.L) return need; const t = tcT(m); if (state(t)) return state(t); const rd = t.d.readings, TK = v => KIND.T.to(v), tol = +(A.tc && A.tc.tol) || 0, all = rd.flatMap(r => [r.reading_K, r.T_wg_K, r.reading_1d_K || r.reading_K]).map(TK), [a, b] = span(all, 0.14), n = rd.length;
      d.frame(a, 0, b, n + 0.6, { free: true, pad: [30, 30, 44, 60] }); d.ticks({ x: ku('T') });
      const hf = TK(rd[0].T_wg_K); d.path([[hf, 0], [hf, n + 0.1]], { c: 'bad', w: 2 }); txt(d, hf, n + 0.3, 'Hot face ' + T(rd[0].T_wg_K), { c: 'bad' });
      rd.forEach((r, i) => { const y = n - i - 0.5, v = TK(r.reading_K); d.textPx(8, d.Y(y) + 4, 'TC' + (i + 1), { a: 'start' }); d.path([[v, y], [hf, y]], { c: 'soft', dash: '3 3' }); d.circle; d.path([[v, y - 0.18], [v, y + 0.18]], { c: TCC, w: 4 }); d.textPx(d.X(Math.min(v, TK(r.reading_1d_K || r.reading_K))) - 8, d.Y(y) + 4, T(r.reading_K), { a: 'end', b: 1 }); d.textPx((d.X(v) + d.X(hf)) / 2, d.Y(y) - 6, C.dT(r.T_wg_K - r.reading_K, 0) + ' below', { c: 'soft' });
        if (r.reading_1d_K != null) { const w = TK(r.reading_1d_K); d.path([[w, y - 0.14], [w, y + 0.14]], { c: '#6b7280', w: 2 }); d.textPx(d.X(w), d.Y(y) + 24, '1-D ' + T(r.reading_1d_K), { c: 'soft', sz: 11 }); } });
    } };
  const tc3 = { id: 'tc3', title: 'On the engine', sub: () => '3-D, drag to turn', h: 300, box: engineBox,
    cad: m => { if (!m.L) return need; const t = tcT(m); if (state(t)) return state(t); const rd = t.d.readings, x = rd[0].x_mm, r = m.rAt(x), pins = rd.map((q, i) => { const a = (50 + i * 22) * Math.PI / 180, dir = [0, Math.cos(a), Math.sin(a)], P_ = v => [x, v * dir[1], v * dir[2]]; return V.solid.bar(P_(r + q.depth_mm), P_(top(m, x) + 12), 1.1, 0, { n: 24 }); });
      return { look: [30, 28], at: [x - 2 * m.rt, 0, 0], span: 7.5 * m.rt, hide: ['inj'], field: 'wall_t', solids: () => pins.map((p, i) => Object.assign({ id: 'pin' + i, key: x + '-' + rd[i].depth_mm + '-' + r, paint: [0.95, 0.75, 0.15] }, p)) }; },
    draw(d, m) { const t = tcT(m); if (!t || !t.d || !m.L) return; const x = t.d.readings[0].x_mm, r = top(m, x) + 12, a = 50 * Math.PI / 180; d.note(...d.at([x, r * Math.cos(a), r * Math.sin(a)]), -30, -24, t.d.readings.length + ' thermocouples', {}); } };
  V.add('4.12', [tcSec, tcErr, tc3]);
})(CAE);
