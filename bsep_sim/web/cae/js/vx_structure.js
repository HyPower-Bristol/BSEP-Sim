// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 5, Structure: loads, wall stress, fires and life, and the 3-D model (see js/views.js).
   No result here holds a displacement of the wall, so no shape is drawn deformed. Stresses, strengths and lives come from the tasks the pages run. */
(function (C) {
  const V = C.views, { A } = C;

  /* ================================================================ data ================================================================ */
  /* a task the page has started. The compared design asks for its own, all of them quick */
  const task = (m, id, name, p) => { const t = m.task(id, name, p || {}, { run: m !== C.model }); return t && !t.old ? t : null; };
  const noWall = m => (![].concat(m.cfg.cooling || []).length || !m.S ? 'This design has no cooling jacket.' : !m.cfg.structures ? 'This design has no structures check.' : null);
  const fig = m => {
    const t = task(m, 'fig-stress', 'fig_stress'), g = t && t.d && t.d.stations; if (!g || !g.vm_hot.some(v => v != null)) return null;
    const u = g.vm_hot.map((v, i) => (v != null && g.sy_hot[i] ? v / g.sy_hot[i] : null)), top = u.indexOf(Math.max(...u.map(v => (v == null ? -1 : v))));
    if (!m.F) { const [x, vm] = C.sorted(g.x_mm, C.arr(g.vm_hot)); m.F = { x, vm, util: vm.map((v, i) => v / C.sorted(g.x_mm, C.arr(g.sy_hot))[1][i]) }; }      /* the compared design: for its 3-D colours */
    return { g, u, top };
  };
  const noFig = m => noWall(m) || (() => { const t = task(m, 'fig-stress', 'fig_stress'), a = task(m, 'stress', 'stress'); if (a && a.d && !a.d.summary.structures_ok) return 'Not checked: ' + CAE_FIX.noScreen(a.d.flags) + '.'; return (t && (t.err || t.d)) || (a && a.err) ? 'The wall screen has no result for this design.' : 'Waiting for the wall screen.'; })();
  const surv = m => { const t = task(m, 'st-surv', 'survival'); return t && t.d && t.d.assessed ? t.d : null; };
  const noSurv = m => noWall(m) || (() => { const t = task(m, 'st-surv', 'survival'); if (t && t.d && (t.d.screen || []).length) return 'Not checked: ' + CAE_FIX.noScreen(t.d.screen) + '.'; return t && (t.err || t.d) ? 'The pressure checks have no result for this design.' : 'Waiting for the pressure checks.'; })();
  /* the index of the station nearest to x, and x kept on the wall */
  const near = (xs, x) => xs.reduce((b, v, i) => (Math.abs(v - x) < Math.abs(xs[b] - x) ? i : b), 0);
  const station = (m, xs, dflt) => Math.max(Math.min(...xs), Math.min(Math.max(...xs), A.cursor == null ? dflt : A.cursor));
  const meop = m => { const s = m.cfg.structures || {}, f = m.cfg.feed; return s.meop_g != null ? s.meop_g / 1e5 : f && f.p_fuel_delivery ? (f.p_fuel_delivery - (m.cfg.operating.p_amb || 101325)) / 1e5 : null; };
  const fires = m => { const s = m.cfg.structures || {}; return Math.max(s.required_cycles || 0, s.n_fires || 0) || 3; };
  const burn = m => (m.cfg.structures || {}).burn_time || 5;
  const MPa = v => fmt(v, Math.abs(v) < 10 ? 1 : 0) + ' MPa', atX = x => 'x = ' + C.mmT(Math.abs(x) < 0.05 ? 0 : x, 1), bar = (v, k) => C.barT(v, 1, k || '(abs)');
  const pct = f => (f < 0.001 ? 'under 0.1 %' : fmt(f * 100, f < 0.1 ? 1 : 0) + ' %');

  /* the other design of a comparison, for a drawing that scales itself: both then share the scale */
  const other = m => { const g = C.compare && C.compare.model(); return g ? (m === g ? C.model : g) : null; };

  /* ================================================================ drawing helpers ================================================================ */
  /* an arrow in px from a to b */
  const arrow = (d, a, b, o) => {
    o = o || {}; const t = Math.atan2(b[1] - a[1], b[0] - a[0]), h = o.h || 7, c = o.c || 'currentColor', p = (k, n) => (b[0] - k * Math.cos(t) - n * Math.sin(t)).toFixed(1) + ' ' + (b[1] - k * Math.sin(t) + n * Math.cos(t)).toFixed(1);
    return d.raw('<path d="M' + a[0].toFixed(1) + ' ' + a[1].toFixed(1) + 'L' + p(h - 1, 0) + '" stroke="' + c + '" stroke-width="' + (o.w || 1.4) + '" fill="none"/><path d="M' + p(0, 0) + 'L' + p(h, h * 0.42) + 'L' + p(h, -h * 0.42) + 'Z" fill="' + c + '"/>', o.f);
  };
  const P = (d, p) => [d.X(p[0]), d.Y(p[1])];
  /* a text at a place in px. It goes through K.text, so a compared design adds its value in brackets */
  const say = (d, x, y, t, o) => d.text(d.x0 + (x - d.ox) / d.s, d.y0 + (d.oy - y) / d.sy, t, o);
  /* the wall cut across at a station (V.cell), one channel and half a rib on each side, with the labels in a column on the right. l: [point in (t, y), text, feature, tone] */
  const cell = (d, m, x, o) => {
    const narrow = d.W < 520, c = V.cell(d, m, x, { n: 1, gas: o.gas == null ? 1.1 : o.gas, pad: [o.top || 22, narrow ? d.W * 0.52 : d.W * 0.5, 10, o.left || (narrow ? 8 : 40)], liner: o.liner, fill: o.fill }); if (!c) return null;
    c.e = c.half * c.r; c.tx = Math.max(...[c.tw, c.tw + c.h, c.H].map(y => d.X(c.at(c.e, y)[0]))) + (narrow ? 26 : 44); return c;
  };
  /* broken into lines that fit w px */
  const wrap = (t, w) => t.split(' ').reduce((l, s) => { const last = l[l.length - 1]; if (last && (last.length + s.length + 1) * 6.6 <= w) l[l.length - 1] = last + ' ' + s; else l.push(s); return l; }, []);
  const labels = (d, c, list) => {
    const room = d.W - c.tx - 4, l = list.filter(Boolean).map(a => ({ p: P(d, c.at(a[0][0], a[0][1])), t: [].concat(a[1]).flatMap(s => wrap(s, room)), f: a[2], tone: a[3] })).sort((a, b) => a.p[1] - b.p[1]), n = l.length;
    const tall = l.reduce((s, a) => s + a.t.length * 13, 0), gap = Math.max(2, Math.min(10, (d.H - 24 - tall) / Math.max(1, n - 1))), H = a => a.t.length * 13 + gap;
    let y = 14; l.forEach(a => { a.y = Math.max(y, a.p[1]); y = a.y + H(a); }); y = d.H - 6 + gap; for (let i = n - 1; i >= 0; i--) { l[i].y = Math.min(l[i].y, y - H(l[i]) + 13); y = l[i].y - 13; }
    l.forEach(a => {
      d.raw('<path d="M' + a.p[0].toFixed(1) + ' ' + a.p[1].toFixed(1) + 'L' + (c.tx - 4).toFixed(1) + ' ' + (a.y - 4).toFixed(1) + '" stroke="currentColor" stroke-width="1" fill="none" opacity=".6"/><circle cx="' + a.p[0].toFixed(1) + '" cy="' + a.p[1].toFixed(1) + '" r="2" fill="currentColor"/>');
      a.t.forEach((s, i) => say(d, c.tx, a.y + i * 13, s, { a: 'start', f: a.f, c: a.tone, b: !i }));
    });
  };
  const box = (m, x) => { const r = m.rAt(x), s = 0.012 * (m.xmax - m.xmin); return [x - s, r, x + s, r + m.wallAt(x) + m.hAt(x) + m.shellT]; };
  const rout = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  /* the upper half of the engine cut along the axis, to scale. room: mm left free above and below the axis */
  const engineCut = (d, m, o) => { const top = Math.max(...m.gxs.map(x => rout(m, x))); d.frame(m.xmin, o.y0 || 0, m.xmax, top + (o.above || 0), { pad: o.pad || [24, 20, 26, 20] }); V.layers(d, m, m.xmin, m.xmax); d.axis(); return top; };
  /* a band of colour outside the wall, px wide: a value along the engine. It is not the wall thickness */
  const band = (d, m, f, col, px) => { const xs = m.gxs; for (let i = 1; i < xs.length; i++) { const a = xs[i - 1], b = xs[i], v = f((a + b) / 2); if (v == null || !isFinite(v)) continue; const ya = rout(m, a) + 3 / d.sy, yb = rout(m, b) + 3 / d.sy, t = px / d.sy; d.path([[a, ya], [b + 0.5 / d.s, yb], [b + 0.5 / d.s, yb + t], [a, ya + t]], { fill: col(v), c: 'none' }); } };

  /* ================================================================ 5.1 loads ================================================================ */
  const loadX = m => station(m, m.L.x, m.L.x[m.L.p_bar.indexOf(Math.max(...m.L.p_bar))]);
  const loadCell = {
    id: 'st-loads', title: 'Loads on the wall', h: 320, at: true, noScale: true,
    sub: m => (m.L && m.S ? 'steady firing, ' + atX(loadX(m)) + (A.cursor == null ? ', highest coolant pressure' : '') + ', 1-D' : ''), box: m => (m.L && m.S ? box(m, loadX(m)) : [0, 0, 0, 0]),
    draw(d, m) {
      if (!m.L || !m.S) return noWall(m) || 'The cooling run has no result for this design.'; const x = loadX(m), at = k => C.interp(m.L.x, m.L[k], x), p = at('p_bar'), pg = m.pwall(x), pa = (m.cfg.operating.p_amb || 101325) / 1e5;
      const c = cell(d, m, x, { top: 34, gas: 1.2 }); if (!c) return 'The cooling run has no result for this design.'; const e = c.e, len = v => 10 + 30 * v / Math.max(p, pg), tw = c.tw, h = c.h, w = c.w / 2;
      /* gas on the hot face, coolant on the walls of the channel, ambient on the outside */
      [-0.55, 0, 0.55].forEach(k => { const q = P(d, c.at(k * e, 0)); arrow(d, [q[0], q[1] + len(pg)], q, { c: '#b45309' }); const o = P(d, c.at(k * e, c.H)); arrow(d, [o[0], o[1] - len(pa)], o, { c: 'var(--ink2)' }); });
      const mid = P(d, c.at(0, tw + h / 2)), lp = Math.min(len(p), 0.8 * Math.abs(P(d, c.at(w, tw))[0] - mid[0]), 0.8 * Math.abs(P(d, c.at(0, tw))[1] - mid[1]));
      [[0, tw], [0, tw + h], [-w, tw + h / 2], [w, tw + h / 2]].forEach(a => { const q = P(d, c.at(a[0], a[1])); arrow(d, [q[0] + (mid[0] - q[0]) * lp / (Math.hypot(mid[0] - q[0], mid[1] - q[1]) || 1), q[1] + (mid[1] - q[1]) * lp / (Math.hypot(mid[0] - q[0], mid[1] - q[1]) || 1)], q, { c: '#1d4ed8', h: 6 }); });
      labels(d, c, [[[0.55 * e, c.H], ['Outside', bar(pa)]], [[w, tw + h * 0.8], ['Coolant ' + bar(p), 'at ' + C.T(at('T_b'))]], [[0.6 * e, tw], ['Coolant-side face', C.T(at('T_wc'))]], [[0.55 * e, 0], ['Hot face', C.T(at('T_wg'))]], [[0.3 * e, -0.5], ['Gas ' + bar(pg), 'pressure difference ' + C.barT(p - pg, 1)]]]);
    }
  };
  const cases = {
    id: 'st-cases', title: 'Coolant pressure in each load case', sub: () => 'gauge, on the jacket side', h: 320, noScale: true,
    draw(d, m) {
      const s = m.cfg.structures || {}, M = meop(m); if (M == null) return 'No value: give MEOP or a fuel delivery pressure.'; const pf = s.proof_factor || 1.5, bf = s.burst_factor || 2.5, pa = (m.cfg.operating.p_amb || 101325) / 1e5, run = m.L ? Math.max(...m.L.p_bar) - pa : null, rv = s.relief_g != null ? s.relief_g / 1e5 : null;
      d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] }); const rows = [['Start-up', M, 'meop', 'cold'], ['Steady', run, '', 'hot'], ['Shutdown', M, 'meop', 'hot'], ['Proof test', pf * M, 'pf meop', 'cold'], ['Burst', bf * M, 'bf meop', 'hot']], x0 = 80, w = d.W - x0 - 130, o = other(m), oM = o && meop(o), max = Math.max(...rows.map(r => r[1] || 0), rv || 0, oM ? ((o.cfg.structures || {}).burst_factor || 2.5) * oM : 0), X = v => x0 + w * v / max, step = (d.H - 70) / rows.length;
      rows.forEach((r, i) => {
        const y = 28 + i * step; say(d, x0 - 8, y + 15, r[0], { a: 'end', f: r[2] || undefined }); if (r[1] == null) return void say(d, x0 + 4, y + 15, 'needs the cooling run', { a: 'start', c: 'soft' });
        d.path([[x0, d.H - y], [X(r[1]), d.H - y], [X(r[1]), d.H - y - 20], [x0, d.H - y - 20]], { fill: r[3] === 'hot' ? 'var(--mod)' : '#7c9cc0', c: 'none', f: r[2] || undefined }); say(d, X(r[1]) + 6, y + 15, C.barT(r[1], 0, '(g)'), { a: 'start', f: r[2] || undefined });
      });
      d.path([[x0, d.H - 20], [x0, 36]], { c: 'soft', same: true });
      if (rv != null) { d.path([[X(rv), d.H - 22], [X(rv), 40]], { c: 'bad', dash: '5 4' }); say(d, X(rv), 16, 'Relief valve opens ' + C.barT(rv, 0, '(g)'), { f: 'rv', c: 'bad' }); }
      say(d, x0, 18, rv == null ? 'MEOP ' + C.barT(M, 0, '(g)') : '', { a: 'start', f: 'meop' }); say(d, x0, d.H - 24, 'Blue-grey: cold wall, ' + C.T(s.T_start != null ? s.T_start : 293.15, 0), { a: 'start', f: 'ts', c: 'soft' }); say(d, x0, d.H - 8, 'Creep counts ' + fmt(s.n_fires || 3, 0) + ' fires of ' + fmt(burn(m), 1) + ' s', { a: 'start', f: 'nf bt', c: 'soft' });
    }
  };
  /* ================================================================ 5.2 wall stress ================================================================ */
  const stX = (m, s) => station(m, s.g.x_mm, s.g.x_mm[s.top]);
  const where = m => { const s = fig(m); return s && m.S ? atX(stX(m, s)) + (A.cursor == null ? ', most used station' : '') + ', 2-D temperatures' : ''; };
  const atBox = m => { const s = fig(m); return s && m.S ? box(m, stX(m, s)) : [0, 0, 0, 0]; };
  const stressCell = {
    id: 'st-cell', title: 'Stress in the wall', sub: where, h: 330, at: true, noScale: true, box: atBox,
    draw(d, m) {
      const s = fig(m); if (!s || !m.S) return noFig(m); const x = stX(m, s), i = near(s.g.x_mm, x), g = s.g, u = s.u[i], col = u == null ? '#8f96a3' : V.ramp(u, ...((m.ranges || {}).util || [0, 1]));
      const c = cell(d, m, x, { gas: 1.1 }); if (!c || u == null) return noFig(m); const e = c.e, tw = c.tw;
      d.path(Array.from({ length: 21 }, (_, k) => c.at(-e + k * e / 10, 0)), { c: col, w: 6 });
      /* the hot metal wants to grow and is held: arrows push it together from both sides */
      const q = P(d, c.at(0, 0)), dx = Math.abs(P(d, c.at(e, 0))[0] - q[0]); [-1, 1].forEach(k => arrow(d, [q[0] + k * dx * 0.92, q[1] + 16], [q[0] + k * dx * 0.22, q[1] + 16], { c: 'var(--crit)', w: 2.4, h: 10 }));
      const a = P(d, c.at(0, tw)); arrow(d, [a[0], a[1] - Math.min(34, 0.7 * (a[1] - P(d, c.at(0, tw + c.h))[1]))], a, { c: '#1d4ed8', w: 2 });
      labels(d, c, [
        [[0.8 * e, c.H - c.co / 2], ['Cold outer wall holds the growth', MPa(g.sigma_mis[i])], 'co ts'],
        [[0, tw + c.h * 0.6], ['Coolant pressure bends the liner', MPa(g.sigma_bend[i]) + ' at the rib'], ''],
        [[0.75 * e, tw * 0.55], ['Hot against cool side of the liner', MPa(g.sigma_th[i])], ''],
        [[0.5 * e, 0], ['Hot face ' + C.T(g.T_wg[i]), 'von Mises ' + MPa(g.vm_hot[i])], '', u > 1 ? 'bad' : 'ink'],
        [[0.3 * e, -0.7], ['Yield there ' + MPa(g.sy_hot[i]), fmt(u, u < 3 ? 2 : 1) + ' × yield'], 'cond sf', u > 1 ? 'bad' : 'ink']]);
    }
  };
  /* the thermal part varies across the liner, the restraint by the outer wall is the same everywhere: the axial stress of the screen */
  const through = {
    id: 'st-thru', title: 'Stress across the liner', sub: where, h: 330, at: true, noScale: true,
    draw(d, m) {
      const s = fig(m); if (!s || !m.S) return noFig(m); const x = stX(m, s), i = near(s.g.x_mm, x), g = s.g, tw = m.wallAt(x), hot = g.sigma_mis[i] - g.sigma_th[i], cold = g.sigma_mis[i] + g.sigma_th[i], sy = g.sy_hot[i]; if (s.u[i] == null) return noFig(m);
      const lo = Math.min(hot, -sy), hi = Math.max(cold, sy), r = hi - lo; d.frame(0, lo - 0.14 * r, tw, hi + 0.14 * r, { free: true, pad: [24, 24, 44, 60] });
      d.path([[0, d.y0], [tw, d.y0], [tw, d.y1], [0, d.y1]], { fill: d.hatch(V.COL.liner), c: 'none', op: 0.35 });
      d.ticks({ x: 'Depth from the hot face, ' + ku('Lmm'), ux: KIND.Lmm.to(1e-3), y: 'Axial stress, MPa', ny: 6, fx: v => String(+KIND.Lmm.to(v / 1e3).toPrecision(3)) });
      d.path([[0, 0], [tw, 0]], { c: 'soft', same: true });
      [sy, -sy].forEach(v => d.path([[0, v], [tw, v]], { c: 'bad', dash: '6 4' })); say(d, d.X(tw) - 4, d.Y(sy) - 6, 'Yield at the hot face ±' + MPa(sy), { a: 'end', c: 'bad', f: 'cond' });
      d.path([[0, g.sigma_mis[i]], [tw, g.sigma_mis[i]]], { c: 'mod', dash: '3 3', f: 'co ts' }); say(d, d.X(0) + 6, d.Y(g.sigma_mis[i]) - 7, 'From the outer wall ' + MPa(g.sigma_mis[i]), { a: 'start', f: 'co ts', c: 'mod' });
      d.path([[0, hot], [tw, cold]], { c: 'ink', w: 2.4 }); d.circle(0, hot, 3 / d.s, { fill: 'currentColor' });
      say(d, d.X(0) + 8, d.Y(hot) + (d.Y(hot) > d.H - 60 ? -10 : 16), 'Hot face ' + MPa(hot), { a: 'start', b: 1 }); say(d, d.X(tw) - 6, d.Y(cold) - 8, 'Coolant side ' + MPa(cold), { a: 'end', b: 1 });
      say(d, d.X(tw) - 4, d.Y(-sy) + 15, 'Minus is compression', { a: 'end', c: 'soft' });
    }
  };
  /* before a 3-D picture: the geometry asked with a redraw when it lands */
  const ready3 = m => { if (m === C.model) m.task('g3d', 'geom3d', { nx: 220 }, { run: true, label: '3-D geometry', done: () => V.draw() }); return m === C.model || !!(C.model && C.model.F); };
  const open3 = (id, title, field, sub) => ({
    id, title, h: 330, sub: () => sub,
    cad: m => (!ready3(m) ? 'Waiting for the wall screen.' : field === 'wall_t' ? (m.L ? { look: [28, 18], at: [0.15 * m.rt, 0, 0], span: 5 * m.rt, cut: 60, field } : 'The cooling run has no result for this design.') : fig(m) && m.S ? { look: [28, 18], at: [0.15 * m.rt, 0, 0], span: 5 * m.rt, cut: 60, field } : noFig(m)),
    draw(d, m) {
      const s = fig(m); if (!s) return; const v = field === 'util' ? s.u : s.g.vm_hot, [lo, hi] = (m.ranges || {})[field] || [0, 1], peak = v[v.indexOf(Math.max(...v.filter(a => a != null)))];
      d.bar(lo, hi, field === 'util' ? 'Stress / yield' : 'von Mises, MPa', a => fmt(a, field === 'util' ? 1 : 0)); d.textPx(8, d.H - 10, 'Highest ' + (field === 'util' ? fmt(peak, 1) + ' × yield' : MPa(peak)), { a: 'start', b: 1 });
    }
  });
  const usedCell = {
    id: 'st-used', title: 'Strength used in each part', sub: where, h: 330, at: true, noScale: true, box: atBox,
    draw(d, m) {
      const s = fig(m), t = task(m, 'stress', 'stress'), g = t && t.d && t.d.stations; if (!s || !g || !m.S) return noFig(m); const x = stX(m, s), i = near(g.x_mm, x), j = near(s.g.x_mm, x), ul = s.u[j], ur = g.sf_rib[i] ? 1 / g.sf_rib[i] : null; if (ul == null) return noFig(m);
      const R = (m.ranges || {}).util || [0, 1], col = u => V.ramp(u, ...R), c = cell(d, m, x, { gas: 0.7, left: d.W < 520 ? 8 : 20, liner: col(ul), shell: null }); if (!c) return noFig(m); const e = c.e, w = c.w / 2, tw = c.tw, h = c.h;
      if (ur != null) [-1, 1].forEach(k => d.path([c.at(k * w, tw), c.at(k * e, tw), c.at(k * e, tw + h), c.at(k * w, tw + h)], { fill: col(ur), c: 'ink', w: 0.8, close: true }));
      const use = u => (u == null ? 'no value' : u < 0.01 ? 'under 1 % of yield' : u < 1 ? fmt(u * 100, 0) + ' % of yield' : fmt(u, u < 3 ? 2 : 1) + ' × yield');
      labels(d, c, [[[0, c.H - c.co / 2], ['Outer wall', 'not in this screen'], 'co'], [[(w + e) / 2, tw + h * 0.7], ['Ribs', use(ur)], ''], [[0.6 * e, tw * 0.5], ['Liner, hot face', use(ul)], 'cond sf', ul > 1 ? 'bad' : 'ink']]);
      d.bar(R[0], R[1], 'Stress / yield', a => fmt(a, 1));
    }
  };

  /* the pressure stress and the thermal gradient stress of the liner as Bree took them, and which region the pair falls in (the boundaries of the chart) */
  const region = (X, Y) => (X + Y <= 1 ? 'elastic' : X <= 0.5 ? (Y <= 2 ? 'shakedown' : X * Y <= 1 ? 'plastic cycling' : 'ratcheting') : Y <= 4 * (1 - X) ? 'shakedown' : 'ratcheting');
  const breeX = (m, s) => station(m, s.g.x_mm, s.g.x_mm[s.g.bree_Y.indexOf(Math.max(...s.g.bree_Y.filter(v => v != null)))]);
  const strip = {
    id: 'st-strip', title: 'The liner as the diagram sees it', h: 320, at: true, noScale: true, sub: m => { const s = fig(m); return s && m.S ? atX(breeX(m, s)) + (A.cursor == null ? ', highest thermal stress' : '') + ', 2-D temperatures' : ''; }, box: m => { const s = fig(m); return s && m.S ? box(m, breeX(m, s)) : [0, 0, 0, 0]; },
    draw(d, m) {
      const s = fig(m); if (!s || !m.S) return noFig(m); const x = breeX(m, s), i = near(s.g.x_mm, x), g = s.g, X = g.bree_X[i], Y = g.bree_Y[i]; if (X == null || Y == null) return noFig(m);
      d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] }); const narrow = d.W < 450, w = Math.min(190, d.W * 0.34), h = 90, cx = d.W * (narrow ? 0.27 : 0.3), y0 = 100, x0 = cx - w / 2, x1 = cx + w / 2, Yp = y => d.H - y;
      d.path([[x0, Yp(y0)], [x1, Yp(y0)], [x1, Yp(y0 + h)], [x0, Yp(y0 + h)]], { fill: d.hatch(V.COL.liner), c: 'ink', close: true, f: 'co' });
      [0.2, 0.5, 0.8].forEach(k => { const y = y0 + h * k, L = Math.min(40, d.W * 0.07); arrow(d, [x0, y], [x0 - L, y], { c: '#1d4ed8' }); arrow(d, [x1, y], [x1 + L, y], { c: '#1d4ed8' }); });
      say(d, cx, 30, (narrow ? 'Pressure ' : 'Pressure stress ') + MPa(g.sigma_p[i]) + (narrow ? '' : ', steady'), { c: 'ink', b: 1 }); say(d, cx, 45, narrow ? '÷ yield = X ' + fmt(X, 2) : '÷ yield ' + MPa(g.sy_hot[i]) + ' = X ' + fmt(X, 2), { f: 'cond' });
      say(d, cx, y0 - 10, 'Coolant side ' + C.T(g.T_wc[i]), { c: 'soft' }); say(d, cx, y0 + h + 18, 'Hot face ' + C.T(g.T_wg[i]), { c: 'soft' });
      /* the thermal stress across the thickness: compression on the hot face, tension behind */
      const ax = d.W * (narrow ? 0.74 : 0.72), a = Math.min(90, d.W * 0.17); d.path([[ax, Yp(y0 - 6)], [ax, Yp(y0 + h + 6)]], { c: 'soft', same: true }); d.path([[ax + a, Yp(y0)], [ax, Yp(y0)], [ax, Yp(y0 + h / 2)]], { fill: 'rgba(29,78,216,.18)', c: 'none' }); d.path([[ax - a, Yp(y0 + h)], [ax, Yp(y0 + h)], [ax, Yp(y0 + h / 2)]], { fill: 'rgba(220,38,38,.2)', c: 'none' }); d.path([[ax + a, Yp(y0)], [ax - a, Yp(y0 + h)]], { c: 'ink', w: 2 });
      say(d, ax, y0 - 10, 'Tension +' + MPa(g.sigma_th[i]), {}); say(d, ax, y0 + h + 18, 'Compression ' + MPa(-g.sigma_th[i]), {});
      say(d, ax, 30, narrow ? 'Thermal' : 'Thermal stress across', { b: 1 }); say(d, ax, 45, '÷ yield = Y ' + fmt(Y, 2), {});
      say(d, d.W / 2, d.H - 40, (narrow ? 'Lies in the ' : 'This point lies in the ') + region(X, Y) + ' region' + (narrow ? '' : ' of the diagram'), { b: 1 }); say(d, d.W / 2, d.H - 20, narrow ? 'Outer wall hold is not in the diagram' : 'The hold by the outer wall is not in the diagram', { c: 'soft' });
    }
  };
  /* one fire of the hot face with the hold of the outer wall counted: held strain, no hardening. The Melan ratio is von Mises over (yield hot + yield cold) */
  const loop = {
    id: 'st-loop', title: 'Does the hot face shake down', h: 320, at: true, noScale: true, sub: () => 'idealised, no hardening',
    draw(d, m) {
      const s = fig(m); if (!s || !m.S) return noFig(m); const x = breeX(m, s), i = near(s.g.x_mm, x), g = s.g, vm = g.vm_hot[i], sh = g.sy_hot[i], mel = g.melan_hot[i]; if (!vm || !sh || !mel) return noFig(m); const sc = vm / mel - sh;
      const res = vm - sh, over = res > sc, hiS = Math.max(sc, res, 0) * 1.15 + 1, loS = -sh - 0.28 * (sc + sh);
      d.frame(-vm * 1.08, loS, vm * 0.08, hiS, { free: true, pad: [24, 20, 44, 62] }); d.ticks({ x: 'Strain × modulus, MPa (minus is compression)', y: 'Stress, MPa', nx: d.W < 450 ? 3 : 5 });
      d.path([[d.x0, 0], [d.x1, 0]], { c: 'soft', same: true }); [[-sh, 'Yield hot −' + MPa(sh)], [sc, 'Yield cold +' + MPa(sc)]].forEach(([v, t]) => { d.path([[d.x0, v], [d.x1, v]], { c: 'bad', dash: '6 4' }); say(d, v > 0 ? d.X(d.x0) + 6 : d.X(d.x1) - 4, d.Y(v) + (v > 0 ? -6 : 16), t, { a: v > 0 ? 'start' : 'end', c: 'bad', f: 'cond' }); });
      const heat = vm <= sh ? [[0, 0], [-vm, -vm]] : [[0, 0], [-sh, -sh], [-vm, -sh]], cool = over ? [heat[heat.length - 1], [-vm + sh + sc, sc], [0, sc]] : [heat[heat.length - 1], [0, vm <= sh ? 0 : res]];
      d.path(heat, { c: 'var(--crit)', w: 2.4 }); d.path(cool, { c: '#1d4ed8', w: 2.4 });
      say(d, d.X(-vm) + 2, d.Y(-Math.min(sh, vm)) + 16, 'End of the fire', { a: 'start', c: 'bad' }); say(d, d.X(0) - 4, d.Y(over ? sc : Math.max(res, 0)) - (over ? 20 : 8), over ? 'Yields again when cold' : 'Cold: stays elastic', { a: 'end', c: 'mod' });
      say(d, over ? d.X(-vm + sh + sc * 0.3) + 14 : d.X(d.x0 * 0.4), d.Y(sc * (over ? 0.3 : 0.45)) + 4, 'Melan ratio ' + fmt(mel, 2) + (mel > 1 ? ': plastic cycling' : ': shakes down'), { a: over ? 'start' : 'middle', b: 1, c: mel > 1 ? 'bad' : 'ink' });
    }
  };

  /* the engine upright, as it stands on the build plate, with the two directions of the stress */
  const buildDir = {
    id: 'st-build', title: 'Build direction and stress', h: 380, noScale: true,
    sub: () => 'cut along the axis, to scale',
    draw(d, m) {
      if (noWall(m)) return noWall(m); const g3 = m.task('g3d', 'geom3d', { nx: 220 }, { run: true, label: '3-D geometry', done: () => V.draw() }), G = g3 && g3.d; if (!G || !G.build) return 'The 3-D geometry has no result for this design.'; const s = fig(m), up = G.build === 'nozzle_up', L = m.xmax - m.xmin, Y = x => (up ? x - m.xmin : m.xmax - x), R = Math.max(...m.gxs.map(x => rout(m, x)));
      d.frame(-R, 0, R, L, { pad: [24, Math.max(120, d.W * 0.42), 40, Math.max(70, d.W * 0.18)] });
      [-1, 1].forEach(k => { const f = r => m.gxs.map(x => [k * r(x), Y(x)]); d.path(f(m.rAt).concat(f(x => rout(m, x)).reverse()), { fill: d.hatch(V.COL.liner, k < 0), c: 'ink', w: 1, close: true, f: 'pr' }); });
      d.path([[0, -0.02 * L], [0, 1.02 * L]], { c: 'soft', dash: '14 3 2 3', same: true });
      d.path([[-R * 1.25, 0], [R * 1.25, 0]], { c: 'ink', w: 5, same: true }); say(d, d.X(0), d.Y(0) + 18, 'Build plate, ' + (up ? 'injector end down' : 'nozzle end down'), {});
      for (let k = 1; k < 12; k++) { const y = L * k / 12, x = up ? m.xmin + y : m.xmax - y; [-1, 1].forEach(q => d.path([[q * m.rAt(x), y], [q * rout(m, x), y]], { c: '#0e1117', w: 0.8, same: true })); }
      const bx = d.X(-R) - 34; arrow(d, [bx, d.Y(L * 0.15)], [bx, d.Y(L * 0.75)], { c: 'var(--mod)', w: 3, h: 12 }); say(d, bx, d.Y(L * 0.75) - 9, 'Build', { c: 'mod', b: 1 });
      const xs = s ? s.g.x_mm[s.top] : m.xt, y = Y(xs), i = s ? near(s.g.x_mm, xs) : 0, ax = s && s.u[i] != null ? s.g.sigma_mis[i] - s.g.sigma_th[i] : null, q = [d.X(rout(m, xs)), d.Y(y)], tx = d.X(R) + 14;
      arrow(d, [q[0] + 5, q[1] + 30], [q[0] + 5, q[1] + 3], { c: 'var(--crit)', w: 2 }); arrow(d, [q[0] + 5, q[1] - 30], [q[0] + 5, q[1] - 3], { c: 'var(--crit)', w: 2 });
      let ty = Math.max(30, Math.min(d.H - 200, q[1] - 40)); const room = d.W - tx - 4, put = (t, o) => wrap(t, room).forEach(l => { say(d, tx, ty, l, Object.assign({ a: 'start' }, o)); ty += 14; });
      hoopMark(d, q);
      put('Along the build (axial)', { b: 1 }); put(ax == null ? 'No stress result' : MPa(ax) + ' on the hot face'); ty += 10;
      put('Around (hoop), in the layer', { b: 1 }); if (ax != null) put(MPa(ax - s.g.sigma_bend[i]) + ' at the rib'); ty += 4; if (s) put(atX(xs) + ', most used', { c: 'soft' });
      ty += 14; put('One printed strength is used for both directions: build direction data are not held', { c: 'soft', f: 'pr' });
    }
  };
  /* stress out of the page */
  const hoopMark = (d, q) => d.raw('<circle cx="' + (q[0] + 5).toFixed(1) + '" cy="' + q[1].toFixed(1) + '" r="6" fill="#fff" stroke="var(--crit)" stroke-width="1.6"/><path d="M' + (q[0] + 1).toFixed(1) + ' ' + (q[1] - 4).toFixed(1) + 'l8 8m0 -8l-8 8" stroke="var(--crit)" stroke-width="1.4"/>');
  const PRN = { wrought: 'wrought table', lpbf_HIP_HT_Sufiiarov2022: 'printed, HIP and heat treated', lpbf_STDA_Li2024: 'printed, solution and aged', lpbf_ST_Li2024: 'printed, solution treated', lpbf_AB_Li2024: 'printed, as built' };
  const prnCell = {
    id: 'st-prn', title: 'Margins in this condition', h: 380, noScale: true, sub: m => 'proof and burst, ' + (PRN[(m.cfg.structures || {}).printed || 'wrought'] || ''), box: m => (m.S ? box(m, m.xt) : [0, 0, 0, 0]),
    draw(d, m) {
      const sv = surv(m); if (!sv || !m.S) return noSurv(m); const c = cell(d, m, m.xt, { gas: 0.9 }); if (!c) return noSurv(m); const e = c.e, w = c.w / 2, tw = c.tw, h = c.h;
      const row = (k, name, pt) => { const r = sv.members.find(a => a.member === k); if (!r) return null; const n = v => (v.MS == null ? 'not checked' : fmt(v.MS, Math.abs(v.MS) < 10 ? 2 : 0)), bad = r.proof.MS < 0 || r.burst.MS < 0; return [pt, [name, 'proof ' + n(r.proof) + ', burst ' + n(r.burst)], 'pr', bad ? 'bad' : 'ink']; };
      labels(d, c, [row('closeout_hoop', 'Outer wall, hoop', [0.5 * e, c.H - c.co * 0.3]), row('closeout_panel', 'Outer wall between ribs', [0, c.H - c.co * 0.75]), row('ring_composite', 'Liner, ribs, outer wall as a ring', [0.7 * e, tw + h + c.co * 0.1]), row('rib', 'Rib', [(w + e) / 2, tw + h / 2]), row('liner_ligament', 'Liner between ribs', [0.3 * e, tw / 2])]);
      say(d, 10, d.H - 8, 'Margin below 0 fails. Section at the throat', { a: 'start', c: 'soft' });
    }
  };

  /* ================================================================ 5.4 fires and life ================================================================ */
  const creepAt = (sv, x) => C.interp(sv.creep.x_mm, C.arr(sv.creep.fraction_liner), x);
  const creepTop = sv => { const f = sv.creep.fraction_liner; let b = -1; f.forEach((v, i) => { if (v != null && (b < 0 || v > f[b])) b = i; }); return b < 0 ? null : { x: sv.creep.x_mm[b], f: f[b] }; };
  const along = {
    id: 'st-sites', title: 'Where the wall is tried hardest', h: 340, x: true, noScale: true, sub: m => 'band: share of the creep life used by ' + fmt((surv(m) || { creep: {} }).creep.n_fires || fires(m), 0) + ' fires', box: m => [m.xmin, 0, m.xmax, rout(m, m.xmin)],
    draw(d, m) {
      const sv = surv(m), s = fig(m); if (!sv) return noSurv(m); if (!s || !m.S) return noFig(m); const cr = sv.creep, T = creepTop(sv); if (!T) return 'No creep value: no creep data are held for this liner.';
      const top = Math.max(...m.gxs.map(x => rout(m, x))), pw = d.W - 60; let sc = pw / (m.xmax - m.xmin); sc = Math.min(sc, (d.H * 0.34) / top);
      d.frame(m.xmin, 0, m.xmax, top, { pad: [52, 30, d.H - 52 - top * sc, 30] }); V.layers(d, m, m.xmin, m.xmax); d.axis();
      const o = other(m), ot = o && surv(o) && creepTop(surv(o)), full = Math.max(T.f, ot ? ot.f : 0), R = [0, full], col = v => V.ramp(v, ...R); band(d, m, x => creepAt(sv, x), col, 7);
      const hot = cr.x_mm[cr.T.indexOf(Math.max(...cr.T))], yx = s.g.x_mm[s.top];
      /* the share below, on the same axis along the engine */
      const y0 = d.H - 34, y1 = d.Y(0) + 44, Yp = f => y0 - (y0 - y1) * f / (full * 1.15), mm = y => d.y0 + (d.oy - y) / d.sy, pts = cr.x_mm.map((x, i) => (cr.fraction_liner[i] == null ? null : [x, mm(Yp(cr.fraction_liner[i]))])).filter(Boolean);
      d.path([[m.xmin, mm(y0)], [m.xmax, mm(y0)]], { c: 'soft', same: true }); d.path(pts, { c: 'mod', w: 2.4, f: 'nf bt' }); say(d, d.X(m.xmin), y1 - 8, 'Share of creep life used', { a: 'start', c: 'soft' });
      const mark = (x, y, t, o) => { d.path([[x, mm(y0)], [x, rout(m, x) + 12 / d.sy]], { c: o.c, dash: '4 3', w: 1, same: true }); say(d, d.X(x) + (o.a === 'end' ? -5 : o.a === 'start' ? 5 : 0), y, t, o); };
      const a = x => (d.X(x) > d.W * 0.62 ? 'end' : d.X(x) < d.W * 0.3 ? 'start' : 'middle');
      mark(T.x, 18, 'Most creep: ' + pct(T.f) + ' at ' + atX(T.x), { a: a(T.x), c: 'mod', f: 'nf bt', b: 1 });
      mark(hot, 34, 'Hottest wall, 2-D ' + C.T(Math.max(...cr.T)) + (cr.above_data_K > 0 ? ', past the rupture tests' : ''), { a: a(hot), c: 'bad' });
      mark(yx, Yp(full * 0.97), 'Most yielding: ' + fmt(s.u[s.top], 1) + ' × yield at ' + atX(yx), { a: a(yx), c: 'ink' });
      d.circle(T.x, mm(Yp(T.f)), 4 / d.s, { fill: 'var(--mod)', same: true }); say(d, d.X(m.xmin), y0 + 16, atX(m.xmin), { a: 'start', c: 'soft' }); say(d, d.X(m.xmax), y0 + 16, atX(m.xmax), { a: 'end', c: 'soft' }); if (d.W > 480) say(d, d.X(0), y0 + 16, 'throat', { c: 'soft' });
    }
  };
  const siteCell = (id, title, pick) => {
    const xOf = m => { const sv = surv(m), s = fig(m); return sv && s && m.S && creepTop(sv) ? pick(sv, s) : null; };
    return {
    id, title, h: 340, noScale: true, sub: m => (xOf(m) == null ? '' : atX(xOf(m)) + ', 2-D temperatures'), box: m => (xOf(m) == null ? [0, 0, 0, 0] : box(m, xOf(m))),
    draw(d, m) {
      const x = xOf(m); if (x == null) return surv(m) ? noFig(m) : noSurv(m); const sv = surv(m), s = fig(m), i = near(s.g.x_mm, x), c = cell(d, m, x, { gas: 1 }); if (!c || s.u[i] == null) return noFig(m); const e = c.e, g = s.g, cr = sv.creep, T = g.T_wg[i];
      d.path(Array.from({ length: 21 }, (_, k) => c.at(-e + k * e / 10, 0)), { c: 'var(--crit)', w: 5 });
      const sm = task(m, 'stress', 'stress'), life = g.life[i] != null ? fmt(g.life[i], 0) + ' fires' : sm && sm.d && sm.d.fatigue && sm.d.fatigue.status === 'NOT CHECKED' ? 'not checked, no data' : 'no value', tf = tfRows(m), V3 = { yes: 'survives', no: 'fails', 'cannot say': 'cannot say' }, o = tf && (tf.some(r => r.overall_asbuilt === 'no') ? 'no' : tf.some(r => r.overall_asbuilt === 'cannot say') ? 'cannot say' : 'yes');
      labels(d, c, [
        [[0.5 * e, c.H - c.co / 2], ['Three fires, as built', o ? V3[o] : 'not run'], 'fires', o === 'no' ? 'bad' : 'ink'],
        [[0, c.tw + c.h / 2], ['Fatigue life', life], 'fires cond'],
        [[0.7 * e, c.tw * 0.6], ['Creep, ' + fmt(cr.n_fires, 0) + ' fires of ' + fmt(cr.burn_time, 1) + ' s', pct(creepAt(sv, x)) + ' of the life'], 'nf bt'],
        [[0.4 * e, 0], ['Hot face ' + C.T(T), fmt(s.u[i], s.u[i] < 3 ? 2 : 1) + ' × yield'], '', s.u[i] > 1 ? 'bad' : 'ink'],
        [[0.2 * e, -0.6], g.melan_hot[i] > 1 ? ['Yields when hot and again cold', 'Melan ratio ' + fmt(g.melan_hot[i], 2)] : ['Shakes down', 'Melan ratio ' + fmt(g.melan_hot[i], 2)], '', g.melan_hot[i] > 1 ? 'bad' : 'ink']]);
    }
    };
  };
  /* the rows of a three-fire run: the one of this session, or the one on file */
  const tfRows = m => { const a = m.task('tf', 'three_fires', { case: (C.stx && C.stx.tfCase) || 'asis' }), b = task(m, 'st-tfc', 'three_fires_cycles', { case: (C.stx && C.stx.tfCase) || 'asis' }), r = (a && !a.old && a.d && a.d.rows) || (b && b.d && b.d.found && b.d.rows); return r && r.length ? r : null; };
  const tfWhy = m => { const b = task(m, 'st-tfc', 'three_fires_cycles', { case: (C.stx && C.stx.tfCase) || 'asis' }); return b && b.d && b.d.why; };
  const tfX = m => { const s = m.t2 && m.t2.summary; return [['Throat', m.xt], ['Hottest wall', s && s.T_wg_max_x_mm]]; };
  const tfWhere = {
    id: 'st-tfwhere', title: 'The two places the run solves', h: 270, x: true, noScale: true, sub: () => 'cut to scale, 1-D temperatures', box: m => box(m, m.xt),
    draw(d, m) {
      if (noWall(m)) return noWall(m); if (!m.L) return 'The cooling run has no result for this design.'; const why = tfWhy(m), top = Math.max(...m.gxs.map(x => rout(m, x)));
      d.frame(m.xmin, 0, m.xmax, top, { pad: [d.W < 520 ? 118 : 78, 20, 40, 20] }); V.layers(d, m, m.xmin, m.xmax); d.axis();
      const tf = tfRows(m);
      tfX(m).forEach(([n, x], k) => { if (x == null) return; const q = P(d, [x, rout(m, x)]), T = C.interp(m.L.x, m.L.T_wg, x), r = tf && tf.filter(a => a.station === (k ? 'hottest' : 'throat')), o = r && r.length && (r.some(a => a.overall_asbuilt === 'no') ? 'fails' : r.some(a => a.overall_asbuilt === 'cannot say') ? 'cannot say' : 'survives');
        d.path([[x, m.rAt(x)], [x, rout(m, x)]], { c: 'var(--crit)', w: 4 }); const narrow = d.W < 520, tx = narrow ? 8 : q[0] + (k ? -1 : 1) * Math.min(90, d.W * 0.12), ty = narrow ? 18 + k * 50 : 20, a = k && !narrow ? 'end' : 'start';
        if (!narrow) d.raw('<path d="M' + q[0].toFixed(1) + ' ' + q[1].toFixed(1) + 'L' + tx.toFixed(1) + ' ' + (ty + 34) + '" stroke="currentColor" fill="none" opacity=".6"/>'); say(d, tx, ty, n + ', ' + atX(x), { a, b: 1 }); say(d, tx, ty + 15, 'hot face ' + C.T(T), { a }); say(d, narrow ? 130 : tx, narrow ? ty + 15 : ty + 30, o ? o : 'not run', { a, f: 'fires', c: o === 'fails' ? 'bad' : 'soft' }); });
      wrap(why ? 'Not checked: ' + why : 'Each fire: start, ' + fmt((m.cfg.transient || {}).burn || 5, 1) + ' s burn, stop, then cooling to cold', d.W - 16).forEach((t, k, l) => say(d, d.W / 2, d.H - 10 - 14 * (l.length - 1 - k), t, { c: why ? 'bad' : 'soft' }));
    }
  };
  const tfAfter = {
    id: 'st-tfafter', title: 'Hot face after each fire', h: 270, noScale: true, sub: () => 'ductility used, 1 is all. No displacement, so no shape',
    draw(d, m) {
      const t = task(m, 'st-tfc', 'three_fires_cycles', { case: (C.stx && C.stx.tfCase) || 'asis' }), p = t && t.d && t.d.found && t.d.perfire; if (!p || !p.length) return noWall(m) || (tfWhy(m) ? 'Not checked: ' + tfWhy(m) + '.' : 'Run three fires to see this. It takes 2 to 3 minutes.');
      d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] }); const fs = [...new Set(p.map(a => a.fire))].sort((a, b) => a - b), x0 = 92, w = (d.W - x0 - 10) / fs.length;
      const most = (l, k) => { const v = l.map(a => a[k]).filter(isNum); return v.length ? Math.max(...v) : null; };
      fs.forEach((f, j) => say(d, x0 + w * (j + 0.5), 20, 'Fire ' + fmt(f, 0), { b: 1, f: 'fires' }));
      [['Throat', 'throat'], ['Hottest wall', 'hottest']].forEach(([n, k], r) => { const y = 40 + r * 100; say(d, 8, y + 22, n, { a: 'start', b: 1 });
        fs.forEach((f, j) => { const l = p.filter(a => a.station === k && a.fire === f && a.probe !== 'cw'), u = most(l, 'exhaustion_cum'), e = most(l, 'dEps_p_eq_pct'), a = x0 + w * j + 8, b = x0 + w * (j + 1) - 8;
          d.path([[a, d.H - y], [b, d.H - y], [b, d.H - y - 30], [a, d.H - y - 30]], { fill: u == null ? '#8f96a3' : V.ramp(u, 0, 1), c: 'ink', close: true });
          say(d, (a + b) / 2, y + 48, u == null ? 'no value' : fmt(u, 2) + ' used', { c: u >= 1 ? 'bad' : 'ink' }); say(d, (a + b) / 2, y + 64, e == null ? '' : fmt(e, 2) + (d.W < 520 ? ' %' : ' % plastic'), { c: 'soft' }); }); });
      say(d, d.W / 2, d.H - 8, d.W < 520 ? '% is the plastic strain range. Highest of all points' : 'Highest over the points and property brackets', { c: 'soft' });
    }
  };

  /* ================================================================ 5.6 the 3-D model ================================================================ */
  const field = () => (A.field && A.field.structure) || 'mises';
  const cad3 = (m, hide, dx = 0) => { if (noWall(m)) return noWall(m); if (!ready3(m) && ['mises', 'util'].includes(field())) return 'Waiting for the wall screen.'; let f = field(); const s = fig(m); if ((f === 'mises' || f === 'util') && !s) return noFig(m); if (f === 'life' && !(m.F && m.F.life)) return 'Life used has no result yet.'; if (f === 'wall_t' && !m.L) return 'The cooling run has no result for this design.'; return { look: [30, 16], at: [(m.xmin + m.xmax) / 2 + dx * (m.xmax - m.xmin), 0, 0], span: 3 * Math.max(...m.gxs.map(x => rout(m, x))), wide: (1.16 + 2 * dx) * (m.xmax - m.xmin), cut: 60, hide, field: f }; };
  const bar3 = (d, m) => { const f = field(), N = { mises: 'von Mises, MPa', util: 'Stress / yield', life: 'Life used', wall_t: 'Wall, ' + ku('T') }[f], R = (m.ranges || {})[f]; if (N && R) d.bar(R[0], R[1], N, v => (f === 'wall_t' ? String(Math.round(KIND.T.to(v))) : fmt(v, f === 'util' || f === 'life' ? 2 : 0))); };
  const liner3 = {
    id: 'st-liner3', title: 'Liner and ribs', sub: () => 'outer wall taken off, drag to turn', h: 360, cad: m => cad3(m, ['closeout', 'inj'], 0.09),
    draw(d, m) { bar3(d, m); if (m.S) say(d, 8, d.H - 10, 'Liner ' + C.mmT(m.wallAt(m.xt), 2) + ' at the throat, ' + fmt(C.interp(m.S.x, m.S.n, m.xt), 0) + ' channels', { a: 'start', b: 1 }); }
  };
  const shell3 = {
    id: 'st-shell3', title: 'Outer wall alone', sub: () => '3-D, drag to turn', h: 360, cad: m => cad3(m, ['liner', 'chan', 'inj']),
    draw(d, m) {
      if (field() === 'wall_t') bar3(d, m); const sv = surv(m), r = sv && sv.members.find(a => a.member === 'closeout_hoop'), w = d.W - 12;
      const lines = [['Outer wall ' + C.mmT(m.shellT, 2) + ' thick', { b: 1, f: 'co' }]].concat(r ? wrap('Hoop at proof ' + MPa(r.proof.stress_MPa) + ' of ' + MPa(r.proof.allow_MPa) + ' allowed', w).map(t => [t, {}]) : [], field() !== 'wall_t' ? wrap('No colour: the wall screen gives it no stress', w).map(t => [t, { c: 'soft' }]) : []);
      lines.forEach(([t, o], i) => say(d, 8, d.H - 10 - 16 * (lines.length - 1 - i), t, Object.assign({ a: 'start' }, o)));
    }
  };

  const sect3 = open3('st-3mises', 'Cut open, coloured by stress', 'mises', '3-D, von Mises of the hot face, drag to turn');
  const use3 = open3('st-3util', 'Cut open, coloured by use', 'util', '3-D, von Mises over yield, drag to turn');
  V.add('5.1', [loadCell, cases]);
  V.add('5.2', [stressCell, sect3]);
  V.add('5.2/hot', [stressCell, through]);
  V.add('5.2/util', [use3, usedCell]);
  V.add('5.2/bree', [strip, loop]);
  V.add('5.2/printed', [buildDir, prnCell]);
  const creepCell = siteCell('st-creepsite', 'Section with the most creep', sv => creepTop(sv).x), useCell = siteCell('st-site', 'Section that yields most', (sv, s) => s.g.x_mm[s.top]);
  V.add('5.4', [along, useCell]);
  V.add('5.4/fires', [tfWhere, tfAfter]);
  V.add('5.4/life', [along, creepCell]);
  V.add('5.6', [liner3, shell3]);
  /* ================================================================ the picture of the engine ================================================================ */
  if (C.focus) {
    const K = C.focus.kit, Kt = K.tag, Kat = K.at, full = K.full;
    /* one entry. Tags and marks only where the design has a jacket and a structures check */
    const page = (ids, tags, draw) => C.focus.add(ids, { note: m => noWall(m) ? noWall(m).replace(/\.$/, '') : '', draw: (d, m) => { if (draw && !noWall(m)) draw(d, m); },
      tags: m => (noWall(m) ? [Kt('Structure check', !m.S ? 'no jacket' : 'not in this design', Kat(m, 0, 0))] : tags(m)) });
    /* what a run that has no result yet says */
    const pend = (m, t, id, name, p) => { const k = m.task(id, name, p || {}, { run: m !== C.model }); return Kt(t, k && k.busy ? 'calculating' : k && (k.err || k.d) ? 'no result' : !engine.ready2() && !(C.coolFail && C.coolFail()) ? 'calculating' : 'not run', Kat(m, m.xt, 0)); };
    const wait = (m, t) => pend(m, t, 'fig-stress', 'fig_stress'), waitS = (m, t) => pend(m, t, 'st-surv', 'survival');
    C.focus.struct = { page, pend };
    const sum = m => { const t = task(m, 'stress', 'stress'); return t && t.d && t.d.summary.structures_ok ? t.d.summary : null; };
    const over = v => fmt(v, v < 3 ? 2 : 1) + ' × yield', ms = v => (isNum(v) ? fmt(v, Math.abs(v) < 10 ? 2 : 0) : 'not checked');
    const minSf = m => { const s = sum(m), rq = (m.cfg.structures || {}).required_sf_yield; return s && isNum(s.min_sf_yield) ? { v: s.min_sf_yield, bad: !!rq && s.min_sf_yield < rq, rq } : null; };
    const hot2 = (m, s, i, low) => Kt('Hot face there, 2-D', C.T(s.g.T_wg[i]), Kat(m, s.g.x_mm[i], 0, low));
    const cutAt = f => (d, m) => { const x = f(m); if (x != null) K.cut(d, m, x); };
    const most = m => { const s = fig(m); return s ? stX(m, s) : null; };
    /* the stretches of the wall where the hot face is above yield */
    const yields = (d, m) => { const s = fig(m); if (!s) return; let a = null; const l = s.g.x_mm.map((x, i) => [x, s.u[i]]).sort((p, q) => p[0] - q[0]); l.forEach(([x, u], i) => { if (u > 1 && a == null) a = x; if (a != null && (!(u > 1) || i === l.length - 1)) { K.face(d, m, a, u > 1 ? x : l[i - 1][0], K.HI, 4); a = null; } }); };
    const creepT = m => { const sv = surv(m); return sv ? creepTop(sv) : null; };
    const fatigueT = (m, low) => { const t = task(m, 'stress', 'stress'), s = sum(m); if (!s) return null; const f = t.d.fatigue; return Kt('Fatigue life', isNum(s.min_life) ? fmt(s.min_life, 0) + ' fires' : 'not checked', Kat(m, most(m) == null ? m.xt : most(m), 0, low), { bad: !!f && f.status === 'FAIL' }); };
    const creepTag = (m, low) => { const c = creepT(m); return c ? Kt('Creep life used', pct(c.f), Kat(m, c.x, 0, low), { bad: c.f > 1 }) : waitS(m, 'Creep'); };
    const V3W = { yes: 'survives', no: 'fails', 'cannot say': 'cannot say' }, verdict = r => (r.some(a => a.overall_asbuilt === 'no') ? 'no' : r.some(a => a.overall_asbuilt === 'cannot say') ? 'cannot say' : 'yes');
    const firesTag = (m, low) => { const r = tfRows(m), t = m.task('tf', 'three_fires', { case: (C.stx && C.stx.tfCase) || 'asis' }), v = r && verdict(r); return Kt('Three fires, as built', v ? V3W[v] : t && t.busy ? 'calculating' : tfWhy(m) ? 'not checked' : 'not run', Kat(m, m.xt, full(m, m.xt), low), { bad: v === 'no' }); };

    page('structure', m => { const sf = minSf(m), x = most(m), sv = surv(m), c = C.coolTags; return [sf ? Kt('Yield factor', fmt(sf.v, 2), Kat(m, x == null ? m.xt : x, 0), { bad: sf.bad }) : wait(m, 'Wall stress'), c && c.wall(m), sv ? Kt('Lowest pressure margin', ms(Math.min(sv.min_MS_proof, sv.min_MS_burst)), Kat(m, m.xt, full(m, m.xt), true), { bad: Math.min(sv.min_MS_proof, sv.min_MS_burst) < 0 }) : waitS(m, 'Pressure checks'), fatigueT(m, true), creepTag(m, true)]; }, cutAt(most));

    page('5.1', m => { const M = meop(m), c = m.cfg.structures, x = m.L && loadX(m), pa = (m.cfg.operating.p_amb || 101325) / 1e5; if (M == null) return [Kt('MEOP', 'not given', Kat(m, m.xt, 0))];
      return [Kt('MEOP', C.barT(M, 0, '(g)'), Kat(m, 0.75 * m.xmin, full(m, 0.75 * m.xmin))), Kt('Proof test', C.barT((c.proof_factor || 1.5) * M, 0, '(g)'), Kat(m, 0.4 * m.xmin, full(m, 0.4 * m.xmin))), Kt('Burst', C.barT((c.burst_factor || 2.5) * M, 0, '(g)'), Kat(m, m.xt, full(m, m.xt))), m.L ? Kt('Coolant, highest', bar(C.interp(m.L.x, m.L.p_bar, x)), Kat(m, x, m.wallAt(x), true)) : Kt('Coolant pressure', 'calculating', Kat(m, m.xt, 0, true)), m.L && Kt('Hot face there, 1-D', C.T(C.interp(m.L.x, m.L.T_wg, x)), Kat(m, x, 0, true)), Kt('Gas there', m.L ? bar(m.pwall(x)) : 'calculating', Kat(m, x, 0))]; },
      (d, m) => { K.zone(d, m, m.xmin, m.xmax, m.wallAt, x => m.wallAt(x) + m.hAt(x), { w: 1.4 }); if (m.L) K.cut(d, m, loadX(m)); });

    const stress = (m, second) => { const s = fig(m), sf = minSf(m); if (!s || !sf) return [wait(m, 'Wall stress')]; const x = stX(m, s), i = near(s.g.x_mm, x), g = s.g;
      return [Kt('von Mises, hot face', MPa(g.vm_hot[i]), Kat(m, x, 0)), Kt('Yield there', MPa(g.sy_hot[i]), Kat(m, x, 0, true)), Kt('Yield factor, lowest', fmt(sf.v, 2), Kat(m, x, full(m, x)), { bad: sf.bad })].concat(second ? [Kt('From the outer wall', MPa(g.sigma_mis[i]), Kat(m, x, full(m, x), true)), Kt('Hot against cool side', MPa(g.sigma_th[i]), Kat(m, x, 0.5 * m.wallAt(x))), hot2(m, s, i)] : [hot2(m, s, i, true)]); };
    page('5.2', m => stress(m), cutAt(most));
    page('5.2/hot', m => stress(m, true), cutAt(most));
    page('5.2/util', m => { const s = fig(m); if (!s) return [wait(m, 'Wall stress')]; const x = s.g.x_mm[s.top], i = s.top, u = s.u.filter(v => v != null), n = u.filter(v => v > 1).length;
      return [Kt('Highest use', over(s.u[i]), Kat(m, x, 0)), Kt('Above yield at', n + ' of ' + u.length + ' stations', Kat(m, x, full(m, x), true)), Kt('At the throat', over(s.u[near(s.g.x_mm, m.xt)]), Kat(m, m.xt, 0, true)), hot2(m, s, i)]; }, yields);
    page('5.2/bree', m => { const s = fig(m); if (!s) return [wait(m, 'Wall stress')]; const x = breeX(m, s), i = near(s.g.x_mm, x), g = s.g, X = g.bree_X[i], Y = g.bree_Y[i]; if (X == null || Y == null) return [wait(m, 'Bree point')];
      return [Kt('Region', region(X, Y), Kat(m, x, 0)), Kt('Pressure, X', fmt(X, 2), Kat(m, x, full(m, x), true)), Kt('Thermal, Y', fmt(Y, 2), Kat(m, x, m.wallAt(x))), g.melan_hot[i] && Kt('Melan ratio', fmt(g.melan_hot[i], 2), Kat(m, x, 0, true)), hot2(m, s, i)]; }, cutAt(m => { const s = fig(m); return s ? breeX(m, s) : null; }));
    page('5.2/printed', m => { const sv = surv(m), c = m.cfg.structures.printed || 'wrought', one = (n, v, low) => Kt(n, ms(v), Kat(m, m.xt, full(m, m.xt), low), { bad: v < 0 });
      return [Kt('Condition', PRN[c] || c, Kat(m, 0.5 * m.xmin, 0)), sv ? one('Proof margin, lowest', sv.min_MS_proof) : waitS(m, 'Pressure checks'), sv && one('Burst margin, lowest', sv.min_MS_burst, true), Kt('Strength used both ways', 'axial and hoop', Kat(m, m.xt, 0, true))]; }, cutAt(m => m.xt));

    page('5.4', m => [fatigueT(m) || wait(m, 'Fatigue life'), creepTag(m), firesTag(m), Kt('Fires required', fmt(fires(m), 0), Kat(m, m.xmin * 0.6, 0, true))], (d, m) => { const x = most(m), c = creepT(m); if (x != null) K.cut(d, m, x); if (c) K.cut(d, m, c.x); });
    page('5.4/fires', m => { const r = tfRows(m), one = ([n, x], k) => { if (x == null || !m.L) return null; const l = r && r.filter(a => a.station === (k ? 'hottest' : 'throat')), v = l && l.length && verdict(l); return Kt(n + (v ? '' : ', 1-D'), v ? V3W[v] + ', ' + C.T(C.interp(m.L.x, m.L.T_wg, x)) + ' 1-D' : C.T(C.interp(m.L.x, m.L.T_wg, x)), Kat(m, x, 0, !!k), { bad: v === 'no' }); };
      return [firesTag(m)].concat(tfX(m).map(one), Kt('Burn', fmt((m.cfg.transient || {}).burn || 5, 1) + ' s, three times', Kat(m, m.xmin * 0.6, 0, true))); }, (d, m) => tfX(m).forEach(([, x]) => { if (x != null) K.cut(d, m, x); }));
    page('5.4/life', m => { const c = creepT(m); return [fatigueT(m) || wait(m, 'Fatigue life'), creepTag(m), Kt('Fires required', fmt(fires(m), 0), Kat(m, m.xmin * 0.6, 0, true)), c && m.t2 && wait2(m, c)]; }, (d, m) => { const c = creepT(m); if (c) K.cut(d, m, c.x); const x = most(m); if (x != null) K.cut(d, m, x); });
    const wait2 = (m, c) => { const s = fig(m); return s ? hot2(m, s, near(s.g.x_mm, c.x), true) : null; };

    page('5.6', m => { const s = fig(m), sf = minSf(m); if (!s) return [wait(m, 'Wall stress')]; const x = s.g.x_mm[s.top], vm = Math.max(...s.g.vm_hot.filter(v => v != null)), xv = s.g.x_mm[s.g.vm_hot.indexOf(vm)];
      return [Kt('von Mises, highest', MPa(vm), Kat(m, xv, 0)), Kt('Highest use', over(s.u[s.top]), Kat(m, x, full(m, x))), m.L && Kt('Hot wall, highest, 1-D', C.T(Math.max(...m.L.T_wg)), Kat(m, m.L.x[m.L.T_wg.indexOf(Math.max(...m.L.T_wg))], 0, true)), Kt('Outer wall', C.mmT(m.shellT, 2), Kat(m, m.xmin * 0.5, full(m, m.xmin * 0.5)))]; }, cutAt(most));
  }
})(CAE);
