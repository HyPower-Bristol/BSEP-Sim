// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of the rest of stage 2 (see js/views.js): expansion, bell in a length, size limits, losses, altitude, exhaust, sweeps, cut-back and swap,
   chamber Mach number and sizing checks. A jet is drawn only as far as a result holds it: no plume boundary is made up. */
(function (C) {
  const V = C.views, A = C.A, D2R = Math.PI / 180, TAN = Math.tan(15 * D2R);
  const ch = m => m.cfg.chamber || {}, file = m => !!ch(m).contour_xr, noFile = 'The wall comes from a file, so its shape has no inputs here.';
  const mm = (v, dp) => C.mmT(v, dp), dia = (v, dp) => 'Ø' + C.mmT(v, dp), deg = v => fmt(v, 1) + '°', bar = (v, dp) => C.barT(v, dp == null ? 2 : dp, '(abs)');
  const LU = () => C.conv('mm'), lf = v => (LU() ? LU().f(v) : v), lu = () => (LU() ? LU().u : 'mm');
  const top = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT, re = m => m.rAt(m.xmax), epsOf = (m, x) => Math.pow(m.rAt(x) / m.rt, 2);
  const xEps = (m, e) => (e <= 1.0001 ? m.xt : e > epsOf(m, m.xmax) * 1.0001 ? null : C.interp(...(() => { const l = m.cx.filter(x => x >= m.xt); return [l.map(x => epsOf(m, x)), l]; })(), e));
  const slope = (m, x) => { const h = 0.004 * (m.xmax - m.xmin), a = Math.max(m.xmin, x - h), b = Math.min(m.xmax, x + h); return Math.atan((m.rAt(b) - m.rAt(a)) / (b - a || 1)) / D2R; };
  const exitAngle = m => { const p = m.t1.perf, c = ch(m); return p.bell_theta_e_deg || p.moc_theta_exit_deg || (c.divergent === 'cone' && !file(m) ? c.alpha_deg : null) || slope(m, m.xmax); };
  const task = (m, id, name, params, o) => { const t = m.task(id, name, params, o); return t && !t.old ? t : null; };
  const mirror = l => l.map(p => [p[0], -p[1]]);
  /* the inside of the engine between two stations, both halves */
  const full = (d, m, a, b, o) => { const l = V.wall(m, a, b), r = mirror(l); d.path(l.concat(r.slice().reverse()), { fill: V.COL.gas, c: 'none' }); d.path(l, Object.assign({ c: 'ink', w: 1.5 }, o)); d.path(r, Object.assign({ c: 'ink', w: 1.5 }, o)); };
  /* an arrow between two points of the drawing, with a head of fixed size */
  const arrow = (d, a, b, o) => { const h = 7 / d.s, u = Math.atan2(b[1] - a[1], b[0] - a[0]); o = Object.assign({ same: true }, o); d.path([a, b], Object.assign({ w: 1.6 }, o)); d.path([b, [b[0] - h * Math.cos(u - 0.4), b[1] - h * Math.sin(u - 0.4)], [b[0] - h * Math.cos(u + 0.4), b[1] - h * Math.sin(u + 0.4)]], Object.assign({ w: 1.6, close: true }, o)); };
  const red = t => '<tspan fill="var(--crit)">' + t + '</tspan>';
  /* on a narrow picture the values stand in rows under the drawing, not on it */
  const narrow = d => d.W < 500, rows = (d, l) => l.filter(r => r[0]).forEach((r, i, a) => d.textPx(8, d.H - 8 - 17 * (a.length - 1 - i), r[0], { a: 'start', f: r[1] }));

  /* ================================================================ 2.1 expansion ================================================================ */
  /* pressures at the exit in bar, and where the flow leaves the wall if the server says it does */
  const press = m => { const p = m.t1.perf, pe = p.pe / 1e5, pa = (m.cfg.operating.p_amb || 101325) / 1e5, f = (m.t1.flags || []).map(t => /separated at eps ([\d.]+)/.exec(t)).find(Boolean); return { pe, pa, ps: p.pe_over_psep > 0 && isFinite(p.pe_over_psep) ? pe / p.pe_over_psep : null, sep: p.separated && f ? xEps(m, +f[1]) : null, eps: f && +f[1] }; };
  const exit = {
    id: 'nz-exit', title: 'Exit', sub: () => 'jet not drawn', h: 320, x: true, box: m => [m.xmax - 0.7 * re(m), 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const R = re(m), q = press(m), x0 = Math.max(m.xt, Math.min(m.xmax - 0.9 * R, q.sep == null ? m.xmax : q.sep - 0.25 * R)), H = top(m, m.xmax), over = q.pe < q.pa; d.frame(x0, 0, m.xmax + 1.2 * R, Math.max(H, 1.4 * R), { pad: [10, 8, 10, 8], clip: true }); V.layers(d, m, x0, m.xmax); d.axis();
      d.dim([m.xmax, 0], [m.xmax, R], -0.01, dia(2 * R, 1), { f: 'eps', side: -1, pos: 0.35 }); d.note(m.xmax, 0.72 * R, -26, 16, 'Exit p ' + bar(q.pe), { f: 'pe eps' });
      for (const k of [0.15, 0.45, 0.75]) { const x = m.xmax + k * R; arrow(d, [x, (over ? 1.33 : 0.72) * R], [x, (over ? 0.95 : 1.1) * R], { c: 'mod', f: 'pam' }); }
      d.text(m.xmax + 0.45 * R, 1.36 * R, 'Ambient ' + bar(q.pa), { f: 'pam', c: 'mod' }); d.text(m.xmax + 0.6 * R, 0.5 * R, 'p / ambient ' + fmt(q.pe / q.pa, 2), { f: 'pe pam' }); d.text(m.xmax + 0.6 * R, 0.33 * R, over ? 'Over-expanded' : 'Under-expanded', { c: 'soft' });
      if (q.sep != null) { d.path([[q.sep, 0], [q.sep, m.rAt(q.sep)]], { c: 'bad', dash: '5 3' }); d.textPx(8, 18, red('Flow leaves the wall at ε ' + fmt(q.eps, 2)), { a: 'start', f: 'eps pam' }); }
    }
  };
  const wallp = {
    id: 'nz-wallp', title: 'Wall pressure down the bell', sub: () => '1-D, log scale', h: 320, x: true, noScale: true,
    draw(d, m) {
      const q = press(m), x0 = Math.max(m.xmin, -0.9 * m.rt), x1 = m.xmax, lo = Math.log10(Math.min(q.pa, q.pe, q.ps || q.pe) * 0.7), hi = Math.log10(m.pwall(x0) * 1.15), H = hi - lo, base = hi + 0.16 * H, k = 0.5 * H / re(m), Y = v => Math.log10(v);
      d.frame(x0, lo, x1, base + 0.52 * H, { free: true, pad: [8, 118, 40, 54] }); const w = V.wall(m, x0, x1).map(p => [p[0], base + k * p[1]]); d.path([[x0, base]].concat(w, [[x1, base]]), { fill: V.COL.gas, c: 'none' }); d.path(w, { c: 'ink', w: 1.6, f: 'eps' }); d.path([[x0, base], [x1, base]], { c: 'line', dash: '12 3 2 3' });
      for (const v of [0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100].filter(v => Y(v) > lo && Y(v) < hi)) { d.path([[x0, Y(v)], [x1, Y(v)]], { c: 'var(--grid)', same: true }); d.textPx(d.X(x0) - 5, d.Y(Y(v)) + 4, fmt(KIND.P.to(v * 1e5), v < 1 ? 2 : 0), { a: 'end', sz: 11, c: 'soft' }); }
      d.ticks({ x: 'x from the throat, ' + lu(), fx: v => String(+lf(v).toPrecision(3)) }); d.textPx(4, d.Y(hi) - 6, ku('P') + '(abs)', { a: 'start', c: 'soft' });
      const line = (v, t, o) => { d.path([[x0, Y(v)], [x1, Y(v)]], o); d.textPx(d.X(x1) + 6, d.Y(Y(v)) + 4, t, { a: 'start', c: o.c, f: o.f }); }, near = Math.abs(Y(q.pa) - Y(q.pe)) * d.sy < 16;
      line(q.pa, 'Ambient ' + fmt(KIND.P.to(q.pa * 1e5), 2), { c: 'soft', dash: '6 4', f: 'pam' }); if (q.ps) line(q.ps, 'Separation ' + fmt(KIND.P.to(q.ps * 1e5), 2), { c: 'bad', dash: '3 3', f: 'pam' });
      const xs = m.gxs.filter(x => x >= x0); d.path(xs.map(x => [x, Y(m.pwall(x))]), { c: 'mod', w: 2.4, f: 'pe eps' }); d.circle(x1, Y(q.pe), 3 / d.s, { fill: 'var(--mod)', c: 'mod' }); d.textPx(d.X(x1) + 6, d.Y(Y(q.pe)) + (near ? (q.pe < q.pa ? 17 : -9) : 4), 'Exit ' + fmt(KIND.P.to(q.pe * 1e5), 2), { a: 'start', c: 'mod', f: 'pe eps' });
      const xa = q.pe < q.pa && xs.find(x => x > 0 && m.pwall(x) <= q.pa); if (xa) { d.path([[xa, Y(q.pa)], [xa, base + k * m.rAt(xa)]], { c: 'soft', dash: '2 3', same: true }); if (q.sep == null) d.note(xa, base + 0.22 * k * m.rAt(xa), -30, 0, 'Wall at ambient, x ' + mm(xa, 1), { f: 'pam' }); }
      if (q.sep != null) { d.path([[q.sep, lo], [q.sep, base + k * m.rAt(q.sep)]], { c: 'bad', w: 1.4, same: true }); const t = [['Flow leaves the wall', 'bad'], ['at x ' + mm(q.sep, 1), 'bad']].concat(xa ? [['Wall at ambient', 'soft'], ['at x ' + mm(xa, 1), 'soft']] : []); t.forEach((r, i) => d.textPx(d.X(q.sep) + 6, d.Y(hi) + 12 + 15 * i + (i > 1 ? 5 : 0), r[0], { a: 'start', c: r[1], f: 'pam' })); }
    }
  };
  const wall3 = {
    id: 'nz-wall3', title: 'Wall pressure on the engine', sub: () => '3-D, drag to turn', h: 320, box: m => [-m.rt, 0, m.xmax, top(m, m.xmax) + 1],
    cad: m => ({ look: [34, 16], at: [m.xmax - 1.3 * re(m), 0, 0], span: 3.6 * re(m), wide: 5.8 * re(m), cut: 60, field: 'wall_p' }),
    draw(d, m) { const R = re(m), r = (m.ranges || {}).wall_p; if (r) d.bar(KIND.P.to(r[0] * 1e5), KIND.P.to(r[1] * 1e5), ku('P') + '(abs)'); d.note(...d.at([m.xmax, -R, 0]), -30, 30, 'Exit ' + bar(m.t1.perf.pe / 1e5), { f: 'pe' }); d.note(...d.at([0, -m.rt, 0]), -50, 44, 'Throat ' + bar(m.pwall(0), 1)); }
  };

  /* ================================================================ 2.2 bell inside a length, size limits ================================================================ */
  const UNIT = { m: 1e3, mm: 1, cm: 10, in: 25.4 };
  const lim = (m, k, side) => { const l = (m.cfg.limits || {})[k]; return l && l[side] != null ? l[side] * UNIT[l.unit || 'm'] : null; };
  /* the limits of the search: what is typed on its card, else those of the design. mm */
  const bellLim = m => { const v = A.bell || {}; return { L: v.max_length != null ? v.max_length * 1e3 : lim(m, 'length', 'max'), D: v.max_exit != null ? v.max_exit * 1e3 : lim(m, 'exit_diameter', 'max') }; };
  const found = m => { const v = A.bell || { flow: false }, p = { flow: !!v.flow, engine: true }; ['max_length', 'max_exit', 'max_angle'].forEach(k => { if (v[k] != null) p[k] = v[k]; }); const t = task(m, 'bell-length', 'nozzle_optimise', p), d = t && t.d; return d && d.better && d.contours && d.contours.best ? d.contours.best.x.map((x, i) => [x * 1e3, d.contours.best.r[i] * 1e3]).filter(q => q[0] >= 0) : null; };
  const searched = m => { const v = A.bell || { flow: false }, p = { flow: !!v.flow, engine: true }; ['max_length', 'max_exit', 'max_angle'].forEach(k => { if (v[k] != null) p[k] = v[k]; }); const t = task(m, 'bell-length', 'nozzle_optimise', p); return !t ? 'press Find the bell to add the best one' : t.busy ? 'the search is running' : t.err ? 'the search gave no bell' : found(m) ? '' : 'no bell inside the limits is better'; };
  /* a 15 degree cone of the same throat, throat arc and exit: its outline and throat to exit */
  const cone = m => { const R2 = (ch(m).r2_over_rt || 0) * m.rt, x = R2 * Math.sin(15 * D2R), y = m.rt + R2 * (1 - Math.cos(15 * D2R)), L = x + (re(m) - y) / TAN, arc = Array.from({ length: 9 }, (_, i) => [R2 * Math.sin(15 * D2R * i / 8), m.rt + R2 * (1 - Math.cos(15 * D2R * i / 8))]); return { L, p: arc.concat([[L, re(m)]]) }; };
  const envelope = {
    id: 'fit-env', title: 'Engine in its envelope', sub: m => { const l = bellLim(m); return l.L || l.D ? 'injector face to exit' : 'no length or exit limit given yet'; }, h: 260, wide: true, x: true, box: m => [m.xmin, 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      if (file(m)) return noFile; const l = bellLim(m), f = found(m), R = re(m), rc = m.rAt(m.xmin), xl = l.L && m.xmin + l.L, x1 = Math.max(m.xmax, xl || 0), h = Math.max(R, rc, (l.D || 0) / 2), len = m.xmax - m.xmin;
      const thin = narrow(d); d.frame(m.xmin, -h, x1, h, { pad: thin ? [12, 12, 70, 12] : [28, 112, 56, 14] }); full(d, m, m.xmin, m.xmax); d.axis(); if (f) { d.path(f, { c: 'mod', w: 2.4 }); d.path(mirror(f), { c: 'mod', w: 2.4 }); }
      if (thin) { for (const s of [1, -1]) if (l.D) d.path([[m.xmin, s * l.D / 2], [xl || m.xmax, s * l.D / 2]], { c: 2 * R <= l.D * 1.000001 ? 'mod' : 'bad', dash: '7 4', same: true }); if (xl) d.path([[xl, -h], [xl, h]], { c: len <= l.L * 1.000001 ? 'mod' : 'bad', dash: '7 4', same: true }); rows(d, [['Length ' + mm(len, 1) + (l.L ? ', at most ' + mm(l.L, 1) + (len <= l.L * 1.000001 ? '' : ', too long') : '')], ['Exit ' + dia(2 * R, 1) + (l.D ? ', at most ' + dia(l.D, 1) + (2 * R <= l.D * 1.000001 ? '' : ', too wide') : ''), 'eps']]); return; }
      const over = (ok, t) => (ok ? t : red(t)); if (l.D) { const y = l.D / 2, a = xl || m.xmax; for (const s of [1, -1]) d.path([[m.xmin, s * y], [a, s * y]], { c: 2 * R <= l.D * 1.000001 ? 'mod' : 'bad', dash: '7 4', w: 1.3, same: true }); d.note(m.xmin + 0.25 * len, y, 14, -12, over(2 * R <= l.D * 1.000001, 'Exit at most ' + dia(l.D, 1))); }
      if (xl) { d.path([[xl, -h], [xl, h]], { c: len <= l.L * 1.000001 ? 'mod' : 'bad', dash: '7 4', w: 1.3, same: true }); d.dim([m.xmin, -h], [xl, -h], -42, over(len <= l.L * 1.000001, 'Limit ' + mm(l.L, 1) + ', ' + mm(Math.abs(l.L - len), 1) + (len <= l.L ? ' to spare' : ' too long')), { along: 'x' }); }
      d.dim([m.xmin, -rc], [m.xmax, -R], -((h - rc) * d.s + 26), 'This design ' + mm(len, 1), { along: 'x' }); d.dim([m.xmax, -R], [m.xmax, R], x1 > m.xmax ? 10 : 14, dia(2 * R, 1), { f: 'eps', side: 1 });
    }
  };
  const fitbell = {
    id: 'fit-bell', title: 'Bell against a 15° cone', sub: m => 'throat to exit' + (searched(m) ? ', ' + searched(m) : ''), h: 300, wide: true, x: true, box: m => [0, 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      if (file(m)) return noFile; const l = bellLim(m), f = found(m), c = cone(m), R = re(m), xl = l.L && m.xmin + l.L, fx = f ? f[f.length - 1] : null, x1 = Math.max(m.xmax, c.L, xl > 0 ? xl : 0, fx ? fx[0] : 0), h = Math.max(R, (l.D || 0) / 2, fx ? fx[1] : 0), x0 = -0.7 * m.rt;
      const thin = narrow(d); d.frame(x0, 0, x1, h, { pad: thin ? [30, 12, 84, 12] : [30, 130, f ? 94 : 70, 58] }); const w = V.wall(m, x0, m.xmax); d.path([[x0, 0]].concat(w, [[m.xmax, 0]]), { fill: V.COL.gas, c: 'none' }); d.axis();
      d.path(c.p, { c: 'soft', dash: '6 4', w: 1.5 }); d.path(w, { c: 'ink', w: 2, f: 'eps' }); if (f) d.path(f, { c: 'mod', w: 2.4 });
      d.key([['var(--ink)', thin ? 'Now' : 'This design'], ['var(--ink2)', thin ? '15° cone' : '15° cone, same exit']].concat(f ? [['var(--mod)', thin ? 'Best' : 'Best bell']] : []));
      if (thin) { if (xl > 0) d.path([[xl, 0], [xl, h]], { c: 'mod', dash: '2 3', same: true }); if (l.D) d.path([[x0, l.D / 2], [x1, l.D / 2]], { c: 'mod', dash: '2 3', same: true }); rows(d, [['Throat to exit ' + mm(m.xmax, 1) + ', cone ' + mm(c.L, 1)], [f && 'Best bell ' + mm(fx[0], 1)], ['Throat ' + dia(2 * m.rt, 2) + ', exit ' + dia(2 * R, 1), 'eps'], [(l.L || l.D) && 'Dotted: the limits']]); return; }
      d.dim([0, 0], [0, m.rt], 12, dia(2 * m.rt, 2), { side: -1 }); d.dim([m.xmax, 0], [m.xmax, R], -Math.max(12, (x1 - m.xmax) * d.s + 12), dia(2 * R, 1), { f: 'eps', side: 1 });
      d.dim([0, 0], [m.xmax, 0], -24, 'This design ' + mm(m.xmax, 1), { along: 'x' }); d.dim([0, 0], [c.L, 0], -46, 'Cone ' + mm(c.L, 1), { along: 'x' }); if (f) d.dim([0, 0], [fx[0], 0], -68, 'Best bell ' + mm(fx[0], 1), { along: 'x' });
      if (xl > 0) { d.path([[xl, 0], [xl, h]], { c: 'mod', dash: '2 3', same: true }); d.note(xl, 0.35 * h, 10, 0, 'Length limit, ' + mm(xl, 1) + ' past the throat'); }
      if (l.D) { d.path([[x0, l.D / 2], [x1, l.D / 2]], { c: 'mod', dash: '2 3', same: true }); d.note(0.3 * x1, l.D / 2, 0, -12, 'Exit limit ' + dia(l.D, 1)); }
    }
  };
  const gates = {
    id: 'size-gates', title: 'Sizes against the limits', sub: () => 'cut along the axis', h: 320, wide: true, x: true, box: m => [m.xmin, 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const t = lim(m, 'throat_diameter', 'min'), e = lim(m, 'exit_diameter', 'max'), L = lim(m, 'length', 'max'), R = re(m), rc = m.rAt(m.xmin), len = m.xmax - m.xmin, xl = L && m.xmin + L, x1 = Math.max(m.xmax, xl || 0), h = Math.max(R, rc, (e || 0) / 2);
      const thin = narrow(d); d.frame(m.xmin, -h, x1, h, { pad: thin ? [12, 12, 70, 12] : [40, 120, 46, 24] }); full(d, m, m.xmin, m.xmax); d.axis();
      const say = (ok, name, gap) => (ok ? name + ', ' + gap + ' to spare' : red(name + ', ' + gap + ' over')), dt = 2 * m.rt, de = 2 * R;
      if (t) { const ok = dt >= t * 0.999999; d.circle(0, 0, t / 2, { c: ok ? 'mod' : 'bad', w: 2, dash: ok ? '' : '5 3' }); }
      if (thin) { if (e) for (const s of [1, -1]) d.path([[0.35 * m.xmax, s * e / 2], [m.xmax + 0.08 * len, s * e / 2]], { c: de <= e * 1.000001 ? 'mod' : 'bad', w: 2, dash: '7 3', same: true }); if (L) d.path([[xl, -h], [xl, h]], { c: len <= L * 1.000001 ? 'mod' : 'bad', w: 2, dash: '7 3', same: true });
        const lim_ = (name, v, l, ok, f) => [name + ' ' + v + (l == null ? ', no limit' : ok ? ', limit ' + l : red(', over the limit ' + l)), f]; rows(d, [lim_('Throat', dia(dt, 2), t ? 'at least ' + dia(t, 2) : null, t && dt >= t * 0.999999), lim_('Exit', dia(de, 1), e ? 'at most ' + dia(e, 1) : null, e && de <= e * 1.000001, 'eps'), lim_('Length', mm(len, 1), L ? 'at most ' + mm(L, 1) : null, L && len <= L * 1.000001)]); return; }
      d.dim([0, -m.rt], [0, m.rt], -0.01, '', {}); d.note(0, m.rt, -30, -Math.max(28, (h - m.rt) * d.s + 14), 'Throat ' + dia(dt, 2) + (t ? ', ' + (dt >= t * 0.999999 ? 'passes a ' + dia(t, 2) + ' plug' : red('too small for a ' + dia(t, 2) + ' plug')) : ', no limit set'));
      if (e) { const ok = de <= e * 1.000001; for (const s of [1, -1]) d.path([[0.35 * m.xmax, s * e / 2], [m.xmax + 0.08 * len, s * e / 2]], { c: ok ? 'mod' : 'bad', w: 2, dash: '7 3', same: true }); }
      d.dim([m.xmax, -R], [m.xmax, R], (x1 - m.xmax) * d.s + 16, dia(de, 1), { f: 'eps', side: 1 });
      d.note(m.xmax, R, -20, -Math.max(16, (h - R) * d.s + 14), e ? say(de <= e * 1.000001, 'Exit at most ' + dia(e, 1), mm(Math.abs(e - de), 1)) : 'Exit, no limit set', { f: 'eps' });
      if (L) { const ok = len <= L * 1.000001; d.path([[xl, -h], [xl, h]], { c: ok ? 'mod' : 'bad', w: 2, dash: '7 3', same: true }); }
      d.dim([m.xmin, -rc], [m.xmax, -R], -((h - rc) * d.s + 28), 'Injector face to exit ' + mm(len, 1) + (L ? ', ' + (len <= L * 1.000001 ? 'at most ' + mm(L, 1) : red('over ' + mm(L, 1))) : ', no limit set'), { along: 'x' });
    }
  };
  const gauge = {
    id: 'size-ring', title: 'Ring gauge at the exit', sub: m => '3-D, bore ' + dia(lim(m, 'exit_diameter', 'max'), 1), h: 320, wide: true, when: m => lim(m, 'exit_diameter', 'max') != null,
    cad: m => { const r = lim(m, 'exit_diameter', 'max') / 2, t = 0.14 * re(m), R = Math.max(r, re(m)) + 0.35 * re(m); return { look: [48, 14], at: [m.xmax - 0.6 * re(m), 0, 0], span: 3.2 * R, wide: 5 * R, solids: () => [Object.assign({ id: 'ring', key: [r, R, m.xmax, t].join(), group: 'fit' }, V.solid.turn([[0, r], [t, r], [t, R], [0, R]], { at: [m.xmax + 0.45 * re(m), 0, 0], n: 72 }))] }; },
    draw(d, m) { const r = lim(m, 'exit_diameter', 'max') / 2, ok = re(m) <= r * 1.000001; d.note(...d.at([m.xmax + 0.45 * re(m), r, 0]), 60, -30, ok ? 'Exit fits inside the bore, ' + mm(2 * (r - re(m)), 1) + ' to spare' : red('Exit is ' + mm(2 * (re(m) - r), 1) + ' wider than the ring'), { f: 'eps' }); }
  };

  /* ================================================================ 2.3 losses ================================================================ */
  const layer = {
    id: 'loss-bl', title: 'Flow area the boundary layer takes', sub: () => 'looking into the nozzle', h: 300, noScale: true,
    draw(d, m) {
      if (m.t1.perf.separated) return 'The flow separates, so no boundary-layer value is given.'; if (!m.cfg.losses) return 'The boundary layer is left out. Add the loss calculation to see it.'; const t = task(m, 'vx-delivered', 'delivered', {}, { run: true, auto: true, label: 'Delivered losses' }), l = t && t.d && t.d.delivered;
      if (!l || l.bl_delta_star_exit_mm == null) return (t && t.err) || (t && t.d ? 'No boundary-layer value for this design.' : 'The losses are being worked out.');
      const R = re(m), r = m.rt, de = l.bl_delta_star_exit_mm, dt = l.bl_delta_star_throat_mm, mag = [1, 2, 5, 10, 20, 50, 100, 200, 500].filter(k => k * de <= 0.16 * R).pop() || 1, x = R + r + 0.45 * R;
      d.frame(-R, -R, x + r, R, { pad: [24, 20, 50, 20] }); const ring = (cx, rr, t) => { d.circle(cx, 0, rr, { fill: d.hatch('#e9b9a0'), c: 'ink', w: 1.6, f: 'lbl' }); d.circle(cx, 0, Math.max(0.05 * rr, rr - mag * t), { fill: V.COL.gas, c: 'mod', dash: '5 3', f: 'lbl' }); };
      ring(0, R, de); ring(x, r, dt);
      d.textPx(d.X(0), d.Y(R) - 8, 'Exit ' + dia(2 * R, 1), { f: 'eps' }); d.textPx(d.X(x), d.Y(r) - 8, 'Throat ' + dia(2 * r, 2));
      d.textPx(d.X(0), d.Y(-R) + 18, 'Layer ' + mm(de, 3) + ', drawn ' + mag + ' times', { f: 'lbl' }); d.textPx(narrow(d) ? d.W - 6 : d.X(x), d.Y(-R) + (narrow(d) ? 34 : 18), 'Layer ' + mm(dt, 3) + ', drawn ' + mag + ' times', { f: 'lbl', a: narrow(d) ? 'end' : 'middle' });
      d.textPx(d.X(0), d.Y(0) + 4, 'Effective ε ' + fmt(l.eps_effective, 2), { f: 'eps lbl', b: 1 }); d.textPx(d.X(0), d.Y(0) + 22, 'geometric ' + fmt(epsOf(m, m.xmax), 2), { c: 'soft' });
    }
  };
  const diverge = {
    id: 'loss-div', title: 'Flow leaving at an angle', sub: () => 'half section', h: 300, x: true, box: m => [m.xmax - re(m), 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const R = re(m), p = m.t1.perf, th = exitAngle(m), x0 = Math.max(m.xt, m.xmax - 1.1 * R), L = 0.75 * R, t = th * D2R; d.frame(x0, 0, m.xmax + 1.45 * R, Math.max(top(m, m.xmax), R + L * Math.sin(t) + 0.15 * R), { pad: [14, 20, 44, 20], clip: !narrow(d) }); V.layers(d, m, x0, m.xmax); d.axis();
      arrow(d, [m.xmax, R], [m.xmax + L * Math.cos(t), R + L * Math.sin(t)], { c: 'mod' }); arrow(d, [m.xmax, 0.06 * R], [m.xmax + L, 0.06 * R], { c: 'mod' }); d.angle(m.xmax, R, th, '', { f: 'te div lf', R: 0.55 * L * d.s }); d.note(m.xmax + 0.8 * L * Math.cos(t), R + 0.8 * L * Math.sin(t), 8, -22, deg(th) + ' at the wall', { f: 'te div lf' });
      d.note(m.xmax + 0.7 * L, 0.06 * R, 14, -24, '0° on the axis'); const cost = p.isp_sl_div != null && 'Costs ' + fmt(p.isp_sl - p.isp_sl_div, 1) + ' s of specific impulse';
      if (narrow(d)) { rows(d, [['λ ' + fmt(p.lambda_div, 4) + ' of the thrust is along the axis', 'div lf'], [cost, 'div lf']]); return; }
      d.note(m.xmax, 0.55 * R, 26, 0, 'λ ' + fmt(p.lambda_div, 4) + ' of the thrust is along the axis', { f: 'div lf' });
      if (cost) d.textPx(d.X(m.xmax) + 26, d.Y(0.55 * R) + 20, cost, { a: 'start', f: 'div lf' });
    }
  };

  /* ================================================================ 2.4 altitude and throttle ================================================================ */
  const altitude = {
    id: 'alt-pa', title: 'Exit pressure against the air', sub: () => 'US Standard Atmosphere, log scale, 1-D', h: 300, noScale: true,
    draw(d, m) {
      const t = task(m, 'sw-alt', 'sweep', { name: 'altitude' }, { run: true, label: 'Altitude sweep' }); if (!t || !t.d) return t && t.err ? t.err : 'Working out the altitudes.'; const rows = t.d.rows.filter(r => !r.error), pe = m.t1.perf.pe / 1e5;
      const xs = rows.map(r => r.alt / 1e3), ys = rows.map(r => Math.log10(r.p_amb_bar)), lo = Math.log10(Math.min(pe, rows[rows.length - 1].p_amb_bar) * 0.8), hi = Math.log10(Math.max(pe, rows[0].p_amb_bar) * 1.6), x1 = xs[xs.length - 1];
      d.frame(xs[0], lo, x1, hi, { free: true, pad: [24, 24, 40, 50] }); const sep = rows.filter(r => r.separated); if (sep.length) { const a = sep[sep.length - 1].alt / 1e3; d.path([[xs[0], lo], [a || x1 / 50, lo], [a || x1 / 50, hi], [xs[0], hi]], { fill: 'rgba(220,38,38,.12)', c: 'none' }); d.textPx(d.X(a) + 4, d.Y(hi) + 14, red('Flow separates below ' + fmt(a, 1) + ' km'), { a: 'start' }); }
      for (const v of [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1].filter(v => Math.log10(v) > lo && Math.log10(v) < hi)) { d.path([[xs[0], Math.log10(v)], [x1, Math.log10(v)]], { c: 'var(--grid)', same: true }); d.textPx(d.X(xs[0]) - 5, d.Y(Math.log10(v)) + 4, String(+KIND.P.to(v * 1e5).toPrecision(2)), { a: 'end', sz: 11, c: 'soft' }); }
      d.ticks({ x: 'Altitude, km' }); d.textPx(4, d.Y(hi) - 8, ku('P') + '(abs)', { a: 'start', c: 'soft' }); d.path(xs.map((x, i) => [x, ys[i]]), { c: 'ink', w: 2, f: 'pam' }); d.path([[xs[0], Math.log10(pe)], [x1, Math.log10(pe)]], { c: 'mod', w: 2.2, f: 'eps' });
      d.textPx(d.X(x1) - 4, d.Y(Math.log10(pe)) - 7, 'Exit p ' + bar(pe), { a: 'end', c: 'mod', f: 'eps' }); d.note(xs[3], ys[3], 30, -16, 'Ambient', { f: 'pam' });
      const i = ys.findIndex(v => v <= Math.log10(pe)); if (i > 0) { const a = xs[i - 1] + (xs[i] - xs[i - 1]) * (ys[i - 1] - Math.log10(pe)) / (ys[i - 1] - ys[i]); d.path([[a, lo], [a, Math.log10(pe)]], { c: 'soft', dash: '4 3' }); d.circle(a, Math.log10(pe), 3.5 / d.s, { fill: 'var(--mod)', c: 'mod' }); d.note(a, Math.log10(pe), 26, -34, 'Exit matches the air at ' + fmt(a, 1) + ' km', { f: 'eps pe' }); if (!narrow(d)) { const o = { a: 'end', c: 'soft' }, ty = d.Y(pe > 0.25 ? -1 : 0); d.textPx(d.X(x1) - 6, ty, 'Over-expanded below ' + fmt(a, 1) + ' km,', o); d.textPx(d.X(x1) - 6, ty + 17, 'under-expanded above', o); } } else d.textPx(d.X(x1 / 2), d.Y(lo) - 24, i === 0 ? 'Under-expanded from sea level up' : 'Over-expanded at every altitude shown', { c: 'soft' });
    }
  };
  const throttle = {
    id: 'alt-thr', title: 'Separation margin when throttled', sub: () => 'fixed hardware, sea level', h: 300, noScale: true,
    draw(d, m) {
      const pc = m.cfg.operating.pc / 1e5, low = (C.NZ_ && C.NZ_.low) || 50, pts = Array.from({ length: 5 }, (_, i) => +(+(low / 100 + (1 - low / 100) * i / 4).toPrecision(5) * pc).toFixed(3)), t = task(m, 'nz-throttle', 'throttle', { pc_bar: pts });
      const rows = t && t.d ? t.d.rows.filter(r => !r.error && r.pe_over_psep != null) : []; if (rows.length < 2) return t && t.busy ? 'Working out the throttle points.' : 'Run the throttle points to see the separation margin at lower chamber pressure.';
      const xs = rows.map(r => KIND.P.to(r.pc_bar * 1e5)), ys = rows.map(r => r.pe_over_psep), x0 = Math.min(...xs), x1 = Math.max(...xs), w = x1 - x0, y1 = Math.max(1.4, ...ys) * 1.15;
      d.frame(x0 - 0.06 * w, 0, x1 + 0.06 * w, y1, { free: true, pad: [28, 24, 40, 46] }); d.path([[d.x0, 0], [d.x1, 0], [d.x1, 1], [d.x0, 1]], { fill: 'rgba(220,38,38,.12)', c: 'none' }); d.ticks({ x: 'Chamber pressure, ' + ku('P') + '(abs)', y: 'Exit p / separation p' }); d.path([[d.x0, 1], [d.x1, 1]], { c: 'bad', dash: '6 4', same: true }); d.textPx(d.X(d.x1) - 4, d.Y(1) + 16, red('Below 1 the flow separates'), { a: 'end' });
      d.path(xs.map((x, i) => [x, ys[i]]), { c: 'mod', w: 2.2 }); xs.forEach((x, i) => { d.circle(x, ys[i], 4 / d.s, { fill: rows[i].nozzle_separated ? 'var(--crit)' : 'var(--mod)', c: 'none' }); d.textPx(d.X(x) - (i ? 6 : -6), d.Y(ys[i]) - 9, fmt(ys[i], 2), { a: i ? 'end' : 'start' }); });
    }
  };

  /* ================================================================ 2.5 the 2-D flow ================================================================ */
  /* the run of the card on the page, started here so that the views fill themselves. The result, or the text that says why there is none */
  const flow2 = m => { const t = task(m, 'nz-flow', 'flow', C.NZ_.flowP(), { run: true, auto: true, label: 'Gas flow, 2-D', stage: 'nozzle' }); return t && t.d && t.d.lines && t.d.grids ? t.d : t && t.err ? t.err : 'Solving the gas flow.'; };
  const sonic = {
    id: 'flow-m1', title: 'Mach 1 at the throat', sub: () => 'half section, 2-D', h: 320, box: m => [-0.8 * m.rt, 0, 0.8 * m.rt, 1.15 * m.rt],
    draw(d, m) {
      const r = flow2(m); if (typeof r === 'string') return r; const l = r.lines.sonic; if (!l) return 'No Mach 1 line was found in this solution.';
      const rt = m.rt, xa = r.lines.sonic_axis_mm, xw = r.lines.sonic_wall_mm, w = Math.max(0.8 * rt, 1.4 * Math.abs(xa), 1.4 * Math.abs(xw)), past = v => mm(Math.abs(v), 2) + (v < 0 ? ' before' : ' past') + ' the throat';
      d.frame(-w, 0, w, Math.max(top(m, -w), top(m, w)), { pad: [16, 14, 62, 14], clip: true }); V.layers(d, m, -w, w); d.axis();
      d.path([[0, 0], [0, rt]], { c: 'soft', dash: '6 4', w: 1.6, same: true }); d.path(l.x.map((x, i) => [x, l.r[i]]), { c: 'mod', w: 2.6 });
      d.text(-0.6 * w, 0.6 * rt, 'Mach < 1', { c: 'soft' }); d.text(0.6 * w, 0.6 * rt, 'Mach > 1', { c: 'soft' }); d.note(0, 0.45 * rt, -18, 8, '1-D: flat', {});
      d.note(l.x[Math.floor(l.x.length * 0.7)], l.r[Math.floor(l.x.length * 0.7)], 20, 0, '2-D', {});
      rows(d, [['At the wall ' + past(xw), 'dt r1'], ['On the axis ' + past(xa), 'dt']]);
    }
  };
  /* one quantity over the radius at the exit plane: the 2-D values beside the single 1-D one */
  const across = (id, title, key, one, o) => ({
    id, title, sub: () => 'at the exit, 2-D', h: 320, noScale: true,
    draw(d, m) {
      const r = flow2(m); if (typeof r === 'string') return r; const z = r.grids[key].z; let i = r.x.length - 1; while (i > 0 && r.x[i] > m.xmax + 1e-6) i--;
      const p = r.r.map((y, j) => [z[j][i], y]).filter(q => q[1] >= -1e-6 && q[0] != null).map(q => [o.to(q[0]), q[1]]); if (p.length < 2) return 'No values at the exit plane.';
      const v1 = o.to(one(m)), amb = o.amb && o.to(o.amb(m)), all = p.map(q => q[0]).concat(v1, amb || []), a = Math.min(...all), b = Math.max(...all), w = b - a || 1, R = m.rAt(m.xmax), val = v => fmt(v, o.dp);
      d.frame(a - 0.12 * w, 0, b + 0.12 * w, 1.24 * R, { free: true, pad: [26, 16, 44, 46] }); d.ticks({ x: o.name(), y: 'Radius, ' + lu(), fy: y => (y <= R ? String(+lf(y).toPrecision(3)) : ''), nx: narrow(d) ? 4 : 5 });
      d.path([[d.x0, R], [d.x1, R]], { c: 'ink', w: 2, f: 'eps', same: true }); d.textPx(d.X(d.x1) - 4, d.Y(R) - 5, 'Wall', { a: 'end', c: 'soft' });
      const line = (v, t, c, dash, y) => { d.path([[v, 0], [v, R]], { c, dash, w: 1.6, same: true }); d.textPx(d.X(v), d.Y(y), t, { c }); };
      line(v1, '1-D ' + val(v1), 'soft', '6 4', 1.08 * R); if (amb != null) line(amb, 'Ambient ' + val(amb), 'bad', '3 3', 1.18 * R);
      d.path(p, { c: 'mod', w: 2.6, f: 'eps' }); const lo = p[0], hi = p[p.length - 1];
      [[lo, 'Axis ', -14], [hi, 'Near the wall ', 30]].forEach(([q, t, dy]) => { d.circle(q[0], q[1], 3.5 / d.s, { fill: 'var(--mod)', c: 'none' }); d.note(q[0], q[1], d.X(q[0]) > d.W / 2 ? -14 : 14, dy, t + val(q[0])); });
    }
  });
  const exitMach = across('flow-exit-m', 'Mach across the exit', 'mach', m => m.mach(m.xmax), { to: v => v, dp: 2, name: () => 'Mach number' });
  const exitP = across('flow-exit-p', 'Pressure across the exit', 'p', m => m.pwall(m.xmax), { to: v => KIND.P.to(v * 1e5), dp: 3, name: () => 'Pressure, ' + ku('P') + '(abs)', amb: m => (m.cfg.operating.p_amb || 101325) / 1e5 });
  const leaving = {
    id: 'flow-angle', title: 'Which way the gas leaves', sub: () => 'streamlines, 2-D', h: 320, x: true, box: m => [m.xmax - re(m), 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const r = flow2(m); if (typeof r === 'string') return r; const R = re(m), xe = m.xmax, x0 = Math.max(m.xt, xe - 1.1 * R), h = 0.08 * R;
      d.frame(x0, 0, xe + 0.8 * R, top(m, xe) + 0.12 * R, { pad: [12, 12, 48, 12], clip: true }); V.layers(d, m, x0, xe); d.axis();
      const mid = r.lines.streamlines.filter(s => s.x[0] <= x0 && s.x[s.x.length - 1] >= xe - h);
      mid.forEach((s, i) => {
        const at = x => C.interp(s.x, s.r, x), end = Math.min(xe, s.x[s.x.length - 1]), y = at(end), t = Math.atan((y - at(end - h)) / h), L = 0.4 * R, tip = [end + L * Math.cos(t), y + L * Math.sin(t)];
        d.path(s.x.map((x, j) => [x, s.r[j]]).filter(q => q[0] >= x0 && q[0] <= end), { c: 'soft', w: 1.2 }); arrow(d, [end, y], tip, { c: 'mod' });
        if (i % 2 === 0) d.textPx(d.X(tip[0]) + 6, d.Y(tip[1]) + 4, deg(t / D2R), { a: 'start' });
      });
      rows(d, [['Wall at the exit ' + deg(exitAngle(m)), 'te lf'], ['Lines hold 10 to 95 % of the mass flow']]);
    }
  };
  /* a plume point of the card: one value along the axis behind the exit */
  const point = m => { const p = C.NZ_.point(m.cfg.operating.pc), t = task(m, ...p.args, { run: false }); return Object.assign(p, { t, d: t && t.d && t.d.mesh ? t.d : null }); };
  const axis = (id, title, key, o) => Object.assign({
    id, title, sub: m => { const p = point(m); return p.alt + ' km, ' + bar(p.pc, 1) + ', UNVALIDATED'; }, h: 300, noScale: true,
    draw(d, m) {
      const p = point(m); if (!p.d) return p.t && p.t.err ? p.t.err : p.t && p.t.busy ? 'Solving the plume.' : 'Press Compute the plume points to solve this point.';
      const g = p.d.mesh, y0 = Math.min(...g.r.map(Math.abs)), xe = m.xmax, D = 2 * re(m), l = g.x.map((x, i) => [(x - xe) / D, o.to(g.v[key][i]), Math.abs(g.r[i])]).filter(q => q[2] <= y0 + 1e-6 && q[0] >= 0).sort((a, b) => a[0] - b[0]); if (l.length < 2) return 'No values on the axis behind the exit.';
      const amb = o.amb && o.to(p.d.one_d.p_amb / 1e5), ys = l.map(q => q[1]).concat(amb || []), a = Math.min(...ys), b = Math.max(...ys), w = b - a || 1, x1 = l[l.length - 1][0], held = p.d.summary.plume_settled_d;
      d.frame(0, Math.max(0, a - 0.1 * w), x1, b + 0.22 * w, { free: true, pad: [28, 16, 44, 46] });
      if (held != null && held !== false && held < x1) { d.path([[held, d.y0], [x1, d.y0], [x1, d.y1], [held, d.y1]], { fill: 'rgba(127,127,127,.15)', c: 'none' }); d.textPx(d.X(x1) - 4, d.Y(d.y1) + 14, narrow(d) ? 'Unsettled' : 'Does not settle from here on', { a: 'end', c: 'soft' }); }
      d.ticks({ x: 'Exit diameters behind the exit', y: '' }); d.textPx(4, d.Y(d.y1) - 10, o.name(), { a: 'start', c: 'soft' });
      if (amb != null) { d.path([[0, amb], [x1, amb]], { c: 'bad', dash: '6 4', w: 1.4, same: true }); d.textPx(d.X(x1) - 4, d.Y(amb) - 5, 'Ambient ' + fmt(amb, o.dp), { a: 'end', c: 'bad' }); }
      d.path(l.map(q => [q[0], q[1]]), { c: 'mod', w: 2.2 }); d.circle(0, l[0][1], 3.5 / d.s, { fill: 'var(--mod)', c: 'none' }); d.note(0, l[0][1], 16, -12, 'At the exit ' + fmt(l[0][1], o.dp));
    }
  }, o.extra);
  const axisP = axis('pl-axis-p', 'Pressure on the axis', 'p', { to: v => KIND.P.to(v * 1e5), dp: 2, amb: true, name: () => ku('P') + '(abs)' });
  const axisM = axis('pl-axis-m', 'Mach number on the axis', 'mach', { to: v => v, dp: 2, name: () => 'Mach number', extra: { when: m => !!point(m).d } });

  /* ================================================================ 2.5 exhaust on the stand ================================================================ */
  const exhaustIn = () => A.xhV || { distance: 0.5, angle_deg: 30, shape: 'plate' };
  const stand = {
    id: 'xh-stand', title: 'Engine and deflector on the stand', sub: () => 'side view, plate size not an input', h: 340, wide: true, x: true, box: m => [m.xmax - re(m), 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const v = exhaustIn(); if (!(v.distance > 0) || !(v.angle_deg > 0)) return 'Give the distance and the angle of the plate.';
      const t = task(m, 'vx-exhaust', 'exhaust', v, { run: true, auto: true, label: 'Exhaust loads' }); if (!t || !t.d) return t && t.err ? t.err : 'Working out the loads.';
      const r = t.d, R = re(m), D = r.distance * 1e3, a = r.angle_deg * D2R, P = m.xmax + D, half = 2.2 * R, ux = Math.cos(a) * half, uy = Math.sin(a) * half, core = Math.min(r.core_length * 1e3, D), s = r.radiation && r.radiation.distance * 1e3, h = Math.max(uy * 1.5, 2.2 * R, s ? Math.min(s, 6 * R) + 0.3 * R : 0), thin = narrow(d), x0 = thin ? -1.5 * m.rt : m.xmin;
      d.frame(x0, -h - 0.6 * R, P + ux + 0.08 * D, h + 0.4 * R, { pad: [16, 16, thin ? 112 : 16, 16] }); full(d, m, x0, m.xmax); d.path([[x0, 0], [P + ux, 0]], { c: 'line', dash: '12 3 2 3' });
      d.path([[m.xmax, R], [m.xmax + core, R], [m.xmax + core, -R], [m.xmax, -R]], { fill: 'rgba(233,120,40,.16)', c: 'none' }); d.path([[m.xmax, R], [m.xmax + core, R]], { c: '#c9702b', dash: '5 4' }); d.path([[m.xmax, -R], [m.xmax + core, -R]], { c: '#c9702b', dash: '5 4' });
      const plate = r.shape === 'wedge' ? [[P + ux, uy], [P, 0], [P + ux, -uy]] : r.shape === 'bucket' ? [[P - ux, -uy], [P + ux, uy]].concat([[P + ux + 0.45 * half, uy]]) : [[P - ux, -uy], [P + ux, uy]]; d.path(plate, { c: 'ink', w: 5 });
      const kN = v_ => C.forceT(v_, 0), peak = 'Peak ' + kd('P', r.p_peak, 2) + ' ' + ku('P') + '(abs)', far = kd('Lm', r.distance, 3) + ' ' + ku('Lm') + ', ' + fmt(r.x_over_d, 1) + ' exit diameters', F = r.force, big = Math.max(F.along, F.side) || 1, al = 2.4 * R * F.along / big, sd = 2.4 * R * F.side / big, cx = P + 0.4 * ux, cy = 0.4 * uy * (r.shape === 'wedge' ? 0 : 1), rad = r.radiation, q = v_ => fmt(v_ / 1e3, 2), heat = rad && q(rad.low.beside) + ' to ' + q(rad.high.beside) + ' kW/m²';
      arrow(d, [P, 0], [P + al, 0], { c: 'mod', w: 2.4 }); if (sd > 0) arrow(d, [P, 0], [P, -sd], { c: 'mod', w: 2.4 });
      d.angle(P, 0, r.angle_deg, deg(r.angle_deg), { R: thin ? 26 : Math.min(70, 0.7 * half * d.s) });
      const ys = s && Math.min(s, h - 0.3 * R); if (s) d.path([[m.xmax, ys], [m.xmax + core, ys]], { c: 'ink', w: 3 });
      if (thin) { rows(d, [['Exit ' + dia(2 * R, 1) + ', plate at ' + kd('Lm', r.distance, 3) + ' ' + ku('Lm')], ['Along the jet ' + kN(F.along) + ', across ' + kN(F.side)], [peak], ['Jet core of the model ' + mm(r.core_length * 1e3, 0) + ' long'], [heat && 'Radiation at ' + kd('Lm', rad.distance, 2) + ' ' + ku('Lm') + ': ' + heat]]); return; }
      d.note(m.xmax + 0.45 * core, R, 0, -30, 'Jet core of the model, ' + (r.core_length * 1e3 < D ? 'ends at ' + mm(r.core_length * 1e3, 0) : 'reaches the plate'));
      d.note(m.xmax, -R, -30, 24, 'Exit ' + dia(2 * R, 1)); d.dim([m.xmax, -R], [P, -h], -0.01, far, { along: 'x' });
      d.note(P + al, 0, 16, 26, 'Along the jet ' + kN(F.along)); if (sd > 0) d.note(P, -sd, -20, 14, 'Across ' + kN(F.side)); d.note(cx, cy, -30, -34, peak);
      if (s) d.note(m.xmax + core / 2, ys, -10, -12, 'Surface at ' + kd('Lm', rad.distance, 2) + ' ' + ku('Lm') + ': ' + heat + (s > ys ? ', not to scale' : ''));
    }
  };

  /* ================================================================ 2.6 sweeps ================================================================ */
  const geo = (lo, hi) => () => [lo, hi];
  const SW = { eps: ['chamber.eps', 'Area ratio', e => [Math.max(1.5, 0.35 * e), Math.min(500, 2.5 * e)]], ls: ['chamber.l_star', 'L*', v => [Math.max(0.1, 0.5 * v), Math.min(10, 1.7 * v)]], contr: ['chamber.contraction', 'Contraction ratio', v => [Math.max(1.5, 0.4 * v), Math.min(50, 2 * v)]],
    tc: ['chamber.theta_conv_deg', 'Convergent angle', geo(15, 60)], rcu: ['chamber.r_cu_over_rt', 'Chamber arc / throat radius', geo(0, 4)], lf: ['chamber.l_frac', 'Bell length over a 15° cone', geo(0.6, 1)], r1: ['chamber.r1_over_rt', 'Upstream radius / throat radius', geo(0.75, 3)], r2: ['chamber.r2_over_rt', 'Downstream radius / throat radius', geo(0.2, 2)] };
  /* the input of the sweep line on the screen, as br_nozzle.js keeps it */
  const lineX = () => { const k = C.nodeNow && C.nodeNow(); if (!k) return 'eps'; let l; try { l = JSON.parse(localStorage.getItem('bsepCaeNozzleSweeps') || 'null'); } catch (e) { l = null; } const s = Array.isArray(l) && l.find(x => x && x.id === k.id); return s ? s.x : { '2.6/lstar': 'ls', '2.6/alt': 'alt' }[k.id] || 'eps'; };
  const swTask = (m, key) => { const [path, name, span] = SW[key] || SW.eps, now = path.split('.').reduce((a, k) => (a == null ? a : a[k]), m.cfg); if (now == null) return null; const [lo, hi] = span(now).map(v => +v.toPrecision(3)), vals = [lo, now, hi]; return { vals, t: task(m, 'vx-sw-' + key, 'st_nozzle', { items: vals.map(v => ({ x: v, patch: { [path]: v } })), contour: true }, { run: true, auto: true, label: name + ', three outlines' }) }; };
  const outlines = (d, m, key) => {
    if (file(m)) return noFile; const [path, name, span] = SW[key] || SW.eps, now = path.split('.').reduce((a, k) => (a == null ? a : a[k]), m.cfg); if (now == null) return 'This design has no ' + name.toLowerCase() + '.';
    const { t, vals } = swTask(m, key);
    if (!t || !t.d) return t && t.err ? t.err : 'Working out three contours.'; const val = v => (key === 'ls' ? kd('Lm', v, 2) + ' ' + ku('Lm') : key === 'tc' ? deg(v) : fmt(v, v < 10 ? 2 : 1));
    const ST_ = [['var(--ink2)', 'soft', '7 4', 1.6], ['var(--ink)', 'ink', '', 2.4], ['var(--mod)', 'mod', '', 1.8]];
    const L = t.d.rows.map((r, i) => (r.error || !r.contour ? null : { i, v: vals[i], p: r.contour.x_mm.map((x, j) => [x, r.contour.r_mm[j]]) })).filter(Boolean); if (!L.length) return 'No contour could be made over this range.';
    const bellOnly = ['eps', 'lf', 'r1', 'r2'].includes(key), x0 = bellOnly ? -2.5 * m.rt : Math.min(...L.map(l => l.p[0][0])), x1 = Math.max(...L.map(l => l.p[l.p.length - 1][0])), h = Math.max(...L.map(l => Math.max(...l.p.map(p => p[1])))), n = L.length;
    d.frame(x0, 0, x1, h, { pad: [30, 20, 30 + 20 * n, 30] }); d.axis(); for (const l of L) { const [, c, dash, w] = ST_[l.i]; d.path(l.p.filter(p => p[0] >= x0), { c, dash, w, f: key }); const e = l.p[bellOnly ? l.p.length - 1 : 0]; d.note(e[0], e[1], 12, bellOnly ? (l.i === L[L.length - 1].i ? -12 : 22) : -16 - 16 * l.i, val(l.v), { f: key }); }
    d.textPx(10, 14, name + (bellOnly ? ', chamber cut off at the left' : '') + (L.length < 3 ? ', a value that cannot be built is left out' : ''), { a: 'start', c: 'soft' });
    const short_ = narrow(d); L.forEach((l, j) => { const [col] = ST_[l.i], e = l.p[l.p.length - 1], y = d.H - 20 * (n - j) + 12; d.raw('<path d="M10 ' + (y - 4) + 'h22" stroke="' + col + '" stroke-width="' + ST_[l.i][3] + '" stroke-dasharray="' + ST_[l.i][2] + '"/>'); d.textPx(38, y, val(l.v) + (l.i === 1 ? (short_ ? ', now' : ', this design') : '') + ':  length ' + mm(e[0] - l.p[0][0], 1) + ', exit ' + dia(2 * e[1], 1) + (short_ ? '' : ', throat ' + dia(2 * Math.min(...l.p.map(p => p[1])), 2)), { a: 'start', f: key }); });
    d.circle(x1, h, 0.1 / d.s, { c: 'none' });
  };
  const sweep = { id: 'sw-out', title: 'Contours over the area ratio', sub: () => 'half outline, all at one scale, throats in line', h: 320, wide: true, draw: (d, m) => outlines(d, m, 'eps') };
  const line = { id: 'sw-line', title: 'Contours over this sweep', sub: () => 'half outline, low, present and high value at one scale', h: 320, wide: true, when: () => lineX() !== 'alt', draw: (d, m) => outlines(d, m, lineX()) };
  const lineAlt = Object.assign({}, altitude, { id: 'sw-alt', wide: true, when: () => lineX() === 'alt' });

  /* ================================================================ 2.7 cut-back and swap ================================================================ */
  /* what the card of the page is set to, and its result once it has run */
  const nz = () => A.nz || { mode: 'cut', target: 'eps', val: 6 };
  const change = () => { const z = nz(); if (z.mode === 'swap') { const c = { eps: +z.sEps, divergent: z.sDiv }; if (z.sDiv === 'cone') c.alpha_deg = +z.sAlpha; else { c.theta_n_deg = +z.sTn; c.theta_e_deg = +z.sTe; c.l_frac = +z.sLf; } return c; } const v = num(String(z.val)); return { [z.target]: z.target === 'pe' ? v * 1e5 : z.target === 'length' ? v * 1e-3 : v }; };
  const nzRes = m => { const z = nz(), mx = C.mx; if (z.pc == null || !mx) return null; const t = task(m, 'nzext', 'nozzle', { mode: z.mode, change: change(), setting: mx.setting(z.pc, z.of) }); return t && t.busy ? { busy: true } : t && t.d && t.d.mode === z.mode ? t.d : null; };
  const cutAt = m => { const z = nz(), v = +z.val; if (z.mode !== 'cut') return null; const x = z.target === 'length' ? v : z.target === 'eps' ? xEps(m, v) : m.cx.find(x_ => x_ > m.xt && m.pwall(x_) <= v); return x > m.xt + 1e-3 && x < m.xmax - 1e-3 ? x : null; };
  const noCut = 'The cut lies outside this nozzle. It has to be between the throat and the exit.';
  const cut = {
    id: 'nz-cut', title: 'The change to the nozzle', sub: () => 'half section', h: 320, wide: true, x: true, box: m => [m.xt, 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const z = nz(), r = nzRes(m), x0 = Math.max(m.xmin, -0.9 * m.rt), R = re(m);
      if (z.mode === 'swap') {
        if (r && r.busy) return 'Working out the swapped nozzle.'; if (!r || !r.contour_xr) return 'Press Work out the change to see the new divergent part.'; const p = r.contour_xr.map(q => [q[0] * 1e3, q[1] * 1e3]).filter(q => q[0] >= 0), e = p[p.length - 1], x1 = Math.max(m.xmax, e[0]), h = Math.max(R, e[1]);
        d.frame(x0, 0, x1, Math.max(h, top(m, m.xmax)), { pad: [30, 130, 58, 50] }); V.layers(d, m, x0, m.xmax); d.axis(); d.path(p, { c: 'mod', w: 3, f: 'eps' }); d.key([['var(--ink)', 'Now'], ['var(--mod)', 'Swapped']]);
        d.dim([m.xmax, 0], [m.xmax, R], -Math.max(14, (x1 - m.xmax) * d.s + 14), dia(2 * R, 1), { side: 1 }); d.note(e[0], e[1], 24, -18, 'New exit ' + dia(2 * e[1], 1) + ', ε ' + fmt(Math.pow(e[1] / m.rt, 2), 2), { f: 'eps' });
        d.dim([0, 0], [m.xmax, 0], -14, 'Now ' + mm(m.xmax, 1), { along: 'x' }); d.dim([0, 0], [e[0], 0], -34, 'Swapped ' + mm(e[0], 1), { along: 'x' }); return;
      }
      const xc = cutAt(m); if (xc == null) return noCut; const rc = m.rAt(xc), th = slope(m, xc), dl = r && r.sea_level, sp = r && r.separation && r.separation['cut-back'];
      d.frame(x0, 0, m.xmax, top(m, m.xmax), { pad: [30, 130, 58, 50] }); V.layers(d, m, x0, xc); d.axis();
      const gone = V.wall(m, xc, m.xmax), out = gone.map(p => [p[0], top(m, p[0])]).reverse(); d.path(gone.concat(out), { fill: d.hatch('#f1c7c7'), c: 'bad', w: 1.2, dash: '5 3' }); d.path([[xc, 0], [xc, top(m, xc) + 0.18 * R]], { c: 'bad', w: 1.6, dash: '7 3 2 3' });
      d.note((xc + m.xmax) / 2, top(m, (xc + m.xmax) / 2), -10, -24, red('Cut off, ' + mm(m.xmax - xc, 1)), { f: 'eps' }); d.dim([xc, 0], [xc, rc], 0.01, '', {}); d.note(xc, 0.5 * rc, -34, 0, 'New exit ' + dia(2 * rc, 1) + ', ε ' + fmt(epsOf(m, xc), 2), { f: 'eps' });
      d.dim([m.xmax, 0], [m.xmax, R], -14, 'was ' + dia(2 * R, 1), { side: 1 }); d.angle(xc, rc, th, '', { R: 44 }); d.note(xc, rc, -40, -44, 'Wall at the new exit ' + deg(th), {});
      d.dim([0, 0], [xc, 0], -14, 'Throat to new exit ' + mm(xc, 1), { along: 'x' }); d.dim([0, 0], [m.xmax, 0], -34, 'was ' + mm(m.xmax, 1), { along: 'x' });
      d.textPx(d.W - 6, 16, !dl ? (r ? 'Working out thrust and separation' : 'Press Work out the change for thrust and separation') : 'Sea-level thrust ' + C.forceT(dl.thrust_new, 0) + ', was ' + C.forceT(dl.thrust_existing, 0) + (sp && sp.separated ? ', ' + red('separates') : ''), { a: 'end', c: 'soft' });
    }
  };
  const cut3 = {
    id: 'nz-cut3', wide: true, title: 'Engine after the cut', sub: () => '3-D, drag to turn', h: 300, when: () => nz().mode === 'cut', box: m => [m.xt, 0, cutAt(m) || m.xmax, top(m, m.xmax) + 1],
    cad: m => { const x = cutAt(m); return x == null ? noCut : { look: [52, 18], at: [x - 1.4 * re(m), 0, 0], span: 3.6 * re(m), wide: 4.6 * re(m), cross: x }; },
    draw(d, m) { const x = cutAt(m); d.note(...d.at([x, -m.rAt(x), 0]), -40, 34, 'New exit ' + dia(2 * m.rAt(x), 1), { f: 'eps' }); }
  };

  /* ================================================================ 2.8 chamber Mach number and freeze point ================================================================ */
  const gas = m => { const t = task(m, 'gasprod', 'gas_products', {}, { run: true, auto: true, label: 'Combustion products' }); return !t || !t.d ? (t && t.err) || 'Working out the gas.' : t.d; };
  const chamber = {
    id: 'mach-cham', title: 'Flow from the injector to the throat', sub: m => { const g = gas(m); return typeof g !== 'string' && !g.finite_area.applied ? 'loss not in the performance numbers' : 'loss in the performance numbers'; }, h: 300, wide: true, x: true, box: m => [m.xmin, 0, 0, top(m, m.xmin) + 1],
    draw(d, m) {
      const g = gas(m); if (typeof g === 'string') return g; const f = g.finite_area, rc = m.rAt(m.xmin), con = (m.t1.geometry.segments || []).find(s => /^cyl/.test(s.name)), xe = con ? con.x1_mm : m.xmin / 3, x1 = 0.55 * m.rt;
      const thin = narrow(d); d.frame(m.xmin, -rc, x1, rc, { pad: thin ? [16, 20, 90, 12] : [40, 60, 44, 16] }); full(d, m, m.xmin, x1); d.axis(); for (const [x, s] of [[m.xmin + 0.08 * (xe - m.xmin), 0.12], [m.xmin + 0.55 * (xe - m.xmin), 0.17], [xe, 0.22], [-0.45 * m.rt, 0.3]]) arrow(d, [x, 0], [x + s * (xe - m.xmin) * 0.7, 0], { c: 'mod', w: 2 });
      d.path([[xe, -rc], [xe, rc]], { c: 'soft', dash: '4 3', f: 'contr' }); d.path([[0, -m.rt], [0, m.rt]], { c: 'soft', dash: '4 3' });
      const face = 'Injector face p is ' + fmt(f.pinj_over_pend, 3) + ' times p at the cylinder end', end = 'Mach ' + fmt(f.mach, 3) + ', ' + C.T(f.T_end_K) + ' at the cylinder end', lost = 'Stagnation pressure lost to heating ' + fmt(100 * (1 - 1 / f.pinj_over_pinf), 2) + ' %';
      if (thin) { rows(d, [['Cylinder end: Mach ' + fmt(f.mach, 3) + ', ' + C.T(f.T_end_K), 'fa contr'], ['Injector face p / end p ' + fmt(f.pinj_over_pend, 3), 'fa contr'], ['Stagnation p lost to heating ' + fmt(100 * (1 - 1 / f.pinj_over_pinf), 2) + ' %', 'fa contr'], ['Cylinder ' + mm(xe - m.xmin, 1) + ', contraction ' + fmt(f.contraction, 2), 'contr']]); return; }
      d.note(m.xmin, 0.6 * rc, 24, 0, face, { f: 'fa contr' }); d.note(xe, rc, -10, -18, end, { f: 'fa contr' }); d.note(0, m.rt, 22, -30, 'Mach 1');
      d.text(m.xmin + 0.66 * (xe - m.xmin), 0.42 * rc, lost, { f: 'fa contr' });
      d.dim([m.xmin, -rc], [xe, -rc], -22, 'Cylinder ' + mm(xe - m.xmin, 1), { along: 'x' }); d.dim([m.xmin + 0.3 * (xe - m.xmin), -rc], [m.xmin + 0.3 * (xe - m.xmin), rc], -0.01, 'Contraction ' + fmt(f.contraction, 2), { f: 'contr', side: 1, pos: 0.25 });
    }
  };
  const freeze = {
    id: 'mach-freeze', title: 'Where the reactions freeze', sub: () => 'ideal vacuum specific impulse against shifting equilibrium', h: 320, wide: true, x: true, box: m => [0, 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const g = gas(m); if (typeof g === 'string') return g; const eq = g.freeze.find(r => r.expansion === 'equilibrium'), R = re(m), x0 = -0.9 * m.rt, own = m.cfg.operating.freeze_eps;
      d.frame(x0, 0, m.xmax, 1.75 * R, { pad: [16, 60, 26, 20] }); const w = V.wall(m, x0, m.xmax); d.path([[x0, 0]].concat(w, [[m.xmax, 0]]), { fill: V.COL.gas, c: 'none' }); d.path(w, { c: 'ink', w: 1.8, f: 'eps' }); d.axis();
      const ch_ = g.freeze.find(r => /at the chamber/.test(r.expansion)), pts = g.freeze.map(r => { const a = /area ratio ([\d.]+)/.exec(r.expansion), x = a && xEps(m, +a[1]); return x == null ? null : { e: +a[1], x, loss: eq.isp_vac_s - r.isp_vac_s }; }).filter(Boolean).sort((a, b) => a.e - b.e);
      pts.forEach((p, i) => { d.path([[p.x, 0], [p.x, m.rAt(p.x)]], { c: 'mod', dash: '4 3' }); d.note(p.x, m.rAt(p.x), 40 + 6 * i, -(d.Y(m.rAt(p.x)) - 24 - 22 * i), (p.e === 1 ? 'Frozen from the throat' : 'Frozen from ε ' + fmt(p.e, 2)) + ': −' + fmt(p.loss, 2) + ' s', { f: 'fze' }); });
      d.note(m.xmax, R, -30, -(d.Y(R) - 24), 'Equilibrium to the exit: ' + fmt(eq.isp_vac_s, 1) + ' s', { f: 'fze' }); if (ch_) d.note(x0, 0.5 * m.rt, 10, 0, 'Frozen at the chamber: −' + fmt(eq.isp_vac_s - ch_.isp_vac_s, 2) + ' s', { f: 'fze' });
      if (own != null) { const x = xEps(m, own); if (x != null) { d.path([[x, 0], [x, m.rAt(x)]], { c: 'bad', w: 2 }); d.note(x, 0.3 * m.rAt(x), 30, 0, 'This design freezes here, ε ' + fmt(own, 2), { f: 'fze' }); } }
      d.dim([m.xmax, 0], [m.xmax, R], -14, 'ε ' + fmt(epsOf(m, m.xmax), 2), { f: 'eps', side: 1 });
    }
  };

  /* ================================================================ 2.9 sizing checks ================================================================ */
  const rules = m => { const t = task(m, 'rules', 'rules_of_thumb', {}, { run: true, label: 'Sizing checks' }); if (!t || !t.d) return (t && t.err) || 'Working out the checks.'; return name => t.d.rows.find(r => r.check === name); };
  const out = r => r && /^(below|above)$/.test(r.status);
  /* a value beside its usual range, red outside it */
  const ruled = (r, name, f) => { if (!r) return null; const rg = r.low == null && r.high == null ? '' : r.low == null ? ', usual up to ' + f(r.high) : r.high == null ? ', usual from ' + f(r.low) : r.low === r.high ? ', usual ' + f(r.low) : ', usual ' + f(r.low) + ' to ' + f(r.high), t = name + ' ' + f(r.value) + rg; return !out(r) ? t : C.compare && C.compare.model() ? t + ', outside' : red(t); };
  const n2 = v => sig(v, 3), ang = v => sig(v, 3) + '°', lstar = v => kd('Lm', v, 2) + ' ' + ku('Lm');
  const sizing = {
    id: 'rule-all', title: 'Sizing rules on the contour', sub: () => 'red is outside the usual range', h: 320, wide: true, x: true, box: m => [m.xmin, 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const get = rules(m); if (typeof get === 'string') return get; const R = re(m), rc = m.rAt(m.xmin), h = Math.max(R, rc), Ls = get('Characteristic length L*'), used = get('Characteristic length L*, range used in practice'), cr = get('Contraction ratio'), bl = get('Bell length over a 15 deg cone'), half = get('Cone half angle'), mc = get('Mach number in the chamber cylinder'), st = get('Propellant stay time');
      const thin = narrow(d); d.frame(m.xmin, -h, m.xmax, h, { pad: thin ? [12, 12, 150, 12] : [54, 30, 66, 20] }); full(d, m, m.xmin, m.xmax); d.axis();
      if (out(cr)) for (const s of [1, -1]) d.path([[m.xmin, s * rc], [0.4 * m.xmin, s * rc]], { c: 'bad', w: 3 });
      const time = v => sig(v, 3) + ' ms', bell = ruled(bl, thin ? 'Bell over 15° cone' : 'Bell length over a 15° cone', n2) || ruled(half, 'Cone half angle', ang);
      if (thin) { rows(d, [[ruled(cr, 'Contraction', n2), 'contr'], [ruled(Ls, 'L*', lstar), 'ls'], [ruled(used, 'In practice', lstar), 'ls'], [ruled(st, 'Stay time', time), 'ls contr'], [ruled(mc, 'Cylinder Mach', n2), 'contr'], [bell, 'lf'], ['Face to throat ' + mm(-m.xmin, 1) + ', to exit ' + mm(m.xmax, 1), 'ls']]); return; }
      const at = (x, y, dx, dy, t, f) => t && d.note(x, y, dx, dy, t, { f }), inside = (x, y, t, f) => t && d.text(x, y, t, { f, a: 'start' });
      at(m.xmin + 0.05 * (0 - m.xmin), rc, 0, -36, ruled(cr, 'Contraction ratio', n2), 'contr'); inside(0.62 * m.xmin, 0.4 * rc, ruled(Ls, 'L*', lstar), 'ls'); inside(0.62 * m.xmin, 0.18 * rc, ruled(used, 'In practice', lstar), 'ls'); inside(0.62 * m.xmin, -0.3 * rc, ruled(st, 'Stay time', time), 'ls contr'); inside(0.62 * m.xmin, -0.6 * rc, ruled(mc, 'Cylinder Mach', n2), 'contr');
      at(m.xmax, R, -40, -34, bell, 'lf');
      d.dim([m.xmin, -rc], [0, -m.rt], -((h - rc) * d.s + 28), 'Injector face to throat ' + mm(-m.xmin, 1), { f: 'ls', along: 'x' }); d.dim([0, -m.rt], [m.xmax, -R], -((h - R) * d.s + 28), mm(m.xmax, 1), { along: 'x' });
    }
  };
  const ruleThroat = {
    id: 'rule-throat', title: 'Rules at the throat', sub: () => 'half section', h: 300, wide: true, x: true, when: m => !file(m), box: m => [-1.6 * m.rt, 0, 1.2 * m.rt, 2 * m.rt],
    draw(d, m) {
      const get = rules(m); if (typeof get === 'string') return get; const rt = m.rt, c = ch(m), S = m.t1.geometry.segments || [], seg = re_ => S.find(s => re_.test(s.name)), r1 = seg(/R1/), r2 = seg(/R2/), x0 = Math.max(m.xmin, (r1 ? r1.x0_mm : -rt) - 1.1 * rt), x1 = Math.min(m.xmax, (r2 ? r2.x1_mm : rt) + 1.4 * rt), up = get('Upstream throat radius over throat radius'), dn = get('Downstream throat radius over throat radius'), cv = get('Convergent half angle');
      const thin = narrow(d); d.frame(x0, 0, x1, Math.max(m.rAt(x0), m.rAt(x1), 2.1 * rt), { pad: [16, 16, thin ? 72 : 20, 16], clip: true }); V.layers(d, m, x0, x1); d.axis(); d.dim([0, 0], [0, rt], -0.01, 'Ø' + mm(2 * rt, 2), { side: 1, pos: 0.3 });
      if (thin) { if (r1) d.path(V.wall(m, r1.x0_mm, 0), { c: out(up) ? 'bad' : 'mod', w: 3 }); if (r2) d.path(V.wall(m, 0, r2.x1_mm), { c: out(dn) ? 'bad' : 'mod', w: 3 }); rows(d, [[ruled(cv, 'Convergent angle', ang), 'tc'], [ruled(up, 'Upstream R / Rt', n2), 'r1'], [ruled(dn, 'Downstream R / Rt', n2), 'r2']]); return; }
      if (r1 && up) { d.path(V.wall(m, r1.x0_mm, 0), { c: out(up) ? 'bad' : 'mod', w: 3 }); d.note(0.5 * r1.x0_mm, m.rAt(0.5 * r1.x0_mm), -20, 62, ruled(up, 'Radius / throat radius', n2), { f: 'r1' }); }
      if (r2 && dn) { d.path(V.wall(m, 0, r2.x1_mm), { c: out(dn) ? 'bad' : 'mod', w: 3 }); d.note(0.6 * r2.x1_mm, m.rAt(0.6 * r2.x1_mm), 30, 62, ruled(dn, 'Radius / throat radius', n2), { f: 'r2' }); }
      if (r1 && cv) { d.angle(r1.x0_mm, m.rAt(r1.x0_mm), 180 - c.theta_conv_deg, '', { from: 180, R: 44, f: 'tc' }); d.note(r1.x0_mm - 0.25 * rt, m.rAt(r1.x0_mm) + 0.1 * rt, -20, -40, ruled(cv, 'Convergent half angle', ang), { f: 'tc' }); }
    }
  };

  V.add('2.1', [exit, wallp, wall3]);
  V.add('2.2/fit', [envelope, fitbell]);
  V.add('2.2/size', [gates, gauge]);
  V.add('2.3', [layer, diverge]);
  V.add('2.4', [altitude, throttle]);
  /* the card on the page says so, and so does each view of the same run */
  [sonic, exitMach, exitP, leaving].forEach(v => { const draw = v.draw; v.draw = (d, m) => { const why = draw(d, m), r = flow2(m); if (!why && typeof r !== 'string' && r.summary && !r.summary.converged) d.textPx(8, 14, 'NOT CHECKED: the solver did not converge', { a: 'start', c: 'bad' }); return why; }; });
  V.add('2.5', [sonic, exitMach, exitP]);
  V.add('2.5/in', [leaving, exitMach, exitP]);
  V.add('2.5/plume', [axisP, axisM]);
  V.add('2.5/out', [stand]);
  V.add('2.6', [sweep]);
  V.add('2.7', [cut, cut3]);
  V.add('2.8', [chamber, freeze]);
  V.add('2.9', [sizing, ruleThroat]);
  V.add('2.6/*', [line, lineAlt]);

  /* ================================================================ the picture of the engine (js/focus.js) ================================================================ */
  const F = () => C.fx, at_ = (ids, tags, draw, field) => C.focus.add(ids, { tags, draw }, field);
  const thr = (m, t, v, o) => Object.assign({ t, v, x: m.xt, r: m.rt }, o), ex = (m, t, v, o) => Object.assign({ t, v, x: m.xmax, r: re(m) }, o), along = (m, k, t, v, o) => { const x = m.xmin + k * (m.xmax - m.xmin); return Object.assign({ t, v, x, r: m.rAt(x) }, o); };
  const thrD = m => dia(2 * m.rt, 2), exitD = m => dia(2 * re(m), 1), faceL = m => mm(m.xmax - m.xmin, 1), ms_ = v => fmt(v, 2) + ' s';
  const bellPath = (d, m) => F().wall(d, m, m.xt, m.xmax, { w: 4 });
  at_('2.1', m => { const q = press(m); return [ex(m, 'Exit pressure', bar(q.pe), { f: 'pe' }), ex(m, 'Area ratio', fmt(m.t1.perf.eps, 2), { f: 'eps', low: true }), along(m, 0.97, 'Ambient', bar(q.pa), { f: 'pam' }), along(m, 0.9, 'p / ambient', fmt(q.pe / q.pa, 2), { f: 'pe pam', low: true }), q.sep != null && F().p(m, q.sep, { t: 'Flow leaves wall', v: 'ε ' + fmt(q.eps, 2), bad: true })]; }, (d, m) => { const q = press(m); bellPath(d, m); if (q.sep != null) F().stn(d, m, q.sep, { c: '#ff8b80', dash: '' }); });
  /* the limits of a page, as dashed lines about the section */
  const limits = (d, m, D, L) => { const c = '#ffe27a'; if (D) for (const s of [1, -1]) d.path([[m.xmax - 0.25 * (m.xmax - m.xmin), s * D / 2], [m.xmax + 6, s * D / 2]], { c, dash: '6 4', w: 2 }); if (L) d.path([[m.xmin + L, -Math.max(re(m), m.rAt(m.xmin))], [m.xmin + L, Math.max(re(m), m.rAt(m.xmin))]], { c, dash: '6 4', w: 2 }); };
  const over = (v, l) => l != null && v > l * 1.000001;
  at_('2.2/fit', m => { const l = bellLim(m), f = !file(m) && found(m), len = m.xmax - m.xmin; return [ex(m, 'Injector to exit', faceL(m), { bad: over(len, l.L) }), l.L ? ex(m, 'Length limit', mm(l.L, 1), { low: true }) : along(m, 0.5, 'Length limit', 'not given', { low: true }), ex(m, 'Exit', exitD(m), { f: 'eps', bad: over(2 * re(m), l.D) }), l.D && ex(m, 'Exit limit', dia(l.D, 1), { low: true }), f && along(m, 0.92, 'Best bell', mm(f[f.length - 1][0], 1) + ' past throat')]; }, (d, m) => { const l = bellLim(m); bellPath(d, m); limits(d, m, l.D, l.L); });
  at_('2.2/size', m => { const t = lim(m, 'throat_diameter', 'min'), e = lim(m, 'exit_diameter', 'max'), L = lim(m, 'length', 'max'), len = m.xmax - m.xmin; return [thr(m, 'Throat', thrD(m), { f: 'dt', bad: t != null && 2 * m.rt < t * 0.999999 }), ex(m, 'Exit', exitD(m), { f: 'eps', bad: over(2 * re(m), e) }), along(m, 0.4, 'Injector to exit', faceL(m), { bad: over(len, L) }), t && thr(m, 'Smallest throat', dia(t, 2), { low: true }), e && ex(m, 'Largest exit', dia(e, 1), { low: true }), L && along(m, 0.4, 'Longest', mm(L, 1), { low: true }), !(t || e || L) && along(m, 0.4, 'Limits', 'none set', { low: true })]; }, (d, m) => { F().throat(d, m); F().lip(d, m); limits(d, m, lim(m, 'exit_diameter', 'max'), lim(m, 'length', 'max')); });
  const deliv = m => { if (m.t1.perf.separated || !m.cfg.losses) return null; const t = task(m, 'vx-delivered', 'delivered', {}, { run: true, auto: true, label: 'Delivered losses' }); return t && t.d ? t.d.delivered : undefined; };
  at_('2.3', m => { const p = m.t1.perf, l = deliv(m); return [ex(m, 'Divergence λ', fmt(p.lambda_div, 4), { f: 'div lf' }), p.isp_sl_div != null && ex(m, 'Lost to angle', ms_(p.isp_sl - p.isp_sl_div), { low: true, f: 'div lf' }), l === undefined ? F().wait(m, 'Boundary layer') : l && l.bl_delta_star_exit_mm != null ? along(m, 0.93, 'Boundary layer, exit', mm(l.bl_delta_star_exit_mm, 3), { f: 'lbl' }) : along(m, 0.93, 'Boundary layer', 'not worked out'), l && l.bl_delta_star_throat_mm != null && thr(m, 'Layer at throat', mm(l.bl_delta_star_throat_mm, 3), { low: true, f: 'lbl' }), along(m, 0.4, 'c* efficiency', fmt(m.cfg.operating.eta_cstar || 1, 2), { f: 'eta' })]; }, (d, m) => { bellPath(d, m); const a = exitAngle(m) * D2R, L = 0.25 * re(m); [1, -1].forEach(s => arrow(d, [m.xmax, s * re(m) * 0.9], [m.xmax + L * Math.cos(a), s * (re(m) * 0.9 + L * Math.sin(a))], { c: '#ffe27a' })); });
  /* the altitude at which the air is down to the exit pressure, from the sweep that the view draws */
  const matchAlt = m => { const t = task(m, 'sw-alt', 'sweep', { name: 'altitude' }, { run: true, label: 'Altitude sweep' }); if (!t || !t.d) return undefined; const r = t.d.rows.filter(z => !z.error), y = r.map(z => Math.log10(z.p_amb_bar)), p = Math.log10(m.t1.perf.pe / 1e5), i = y.findIndex(v => v <= p); return i > 0 ? (r[i - 1].alt + (r[i].alt - r[i - 1].alt) * (y[i - 1] - p) / (y[i - 1] - y[i])) / 1e3 : null; };
  const altTags = m => { const q = press(m), a = matchAlt(m); return [ex(m, 'Exit pressure', bar(q.pe), { f: 'pe' }), ex(m, 'Sea-level air', bar(q.pa), { f: 'pam', low: true }), a === undefined ? F().wait(m, 'Matching altitude') : along(m, 0.9, 'Matches the air', a == null ? 'not below 30 km' : 'at ' + fmt(a, 1) + ' km'), q.ps && along(m, 0.9, 'Separation below', bar(q.ps), { low: true, bad: q.pe < q.ps })]; };
  at_('2.4', altTags, (d, m) => { const q = press(m); bellPath(d, m); F().lip(d, m); if (q.sep != null) F().stn(d, m, q.sep, { c: '#ff8b80', dash: '' }); });
  at_('2.5 2.5/in', m => { const t = A.tk['nz-flow'], s = t && t.d && !t.busy && t.key.startsWith(engine.key()) && t.d.summary, p = m.t1.perf; return s ? [ex(m, 'Thrust, 2-D', kd('F', s.thrust_amb, 0) + ' ' + ku('F')), thr(m, 'Throat Cd, 2-D', fmt(s.cd, 4)), ex(m, 'Thrust, 1-D', kd('F', (t.d.one_d || {}).thrust_amb, 0) + ' ' + ku('F'), { low: true })] : [ex(m, 'Exit Mach, 1-D', fmt(m.mach(m.xmax), 2)), thr(m, '2-D solution', t && t.busy ? 'calculating' : 'not run yet'), thr(m, 'Throat Cd, 1-D', p.cd_throat == null ? 'not stated' : fmt(p.cd_throat, 4), { low: true })]; }, (d, m) => F().zone(d, m, -m.rt, m.xmax));
  at_('2.5/plume', m => { const p = point(m), o = p.d && p.d.one_d; return [ex(m, 'Altitude', p.alt + ' km', { f: 'pam', low: true }), thr(m, 'Chamber pressure', bar(p.pc, 1)), o ? ex(m, 'Air there', bar(o.p_amb / 1e5, 3), { f: 'pam' }) : thr(m, 'This point', p.t && p.t.busy ? 'calculating' : 'not solved yet', { low: true })]; }, (d, m) => F().lip(d, m), 'plain');
  at_('2.5/out', m => {
    const v = exhaustIn(), t = v.distance > 0 && v.angle_deg > 0 && task(m, 'vx-exhaust', 'exhaust', v, { run: true, auto: true, label: 'Exhaust loads' }), r = t && t.d;
    if (!r) return [ex(m, 'Exit', exitD(m), { f: 'eps' }), ex(m, 'Loads', t && t.err ? 'not worked out' : t ? 'calculating' : 'give the plate', { low: true })];
    return [ex(m, 'Exit', exitD(m), { f: 'eps' }), ex(m, 'Plate distance', kd('Lm', r.distance, 3) + ' ' + ku('Lm'), { low: true }), along(m, 0.9, 'Force along jet', C.forceT(r.force.along, 0)), along(m, 0.9, 'Force across', C.forceT(r.force.side, 0), { low: true }), along(m, 0.6, 'Peak on plate', kd('P', r.p_peak, 2) + ' ' + ku('P') + '(abs)')];
  }, (d, m) => { F().lip(d, m); const R = re(m); [1, -1].forEach(s => d.path([[m.xmax, s * R], [m.xmax + 1.6 * R, s * R]], { c: '#ffe27a', dash: '6 4', w: 1.6 })); arrow(d, [m.xmax + 0.2 * R, 0], [m.xmax + 1.6 * R, 0], { c: '#ffe27a', w: 2.4 }); });
  C.focus.add('2.5/out', { room: () => [0, 70, 0, 0] });
  /* the low and the high contour of a sweep as dashed ghosts */
  const ghosts = (d, m, key) => { if (file(m)) return; const t = swTask(m, key); if (!t || !t.t || !t.t.d) return; t.t.d.rows.forEach((r, i) => { if (i === 1 || r.error || !r.contour) return; const p = r.contour.x_mm.map((x, j) => [x, r.contour.r_mm[j]]).filter(q => q[0] >= m.xmin - 20 && q[0] <= m.xmax + 0.08 * (m.xmax - m.xmin)); [1, -1].forEach(s => d.path(p.map(q => [q[0], s * q[1]]), { c: '#ffe27a', dash: '6 4', w: 1.6 })); }); };
  const swTags = key => m => {
    if (key === 'alt') return altTags(m); const [, name] = SW[key] || SW.eps, t = file(m) ? null : swTask(m, key), vals = t && t.vals, f = v => (key === 'ls' ? kd('Lm', v, 2) + ' ' + ku('Lm') : key === 'tc' ? deg(v) : fmt(v, v < 10 ? 2 : 1));
    return [along(m, 0.35, key === 'ls' ? 'L*' : key === 'eps' ? 'Area ratio' : name, vals ? f(vals[1]) : 'none', { f: key }), vals && along(m, 0.35, 'Dashed, swept', f(vals[0]) + ' to ' + f(vals[2]), { low: true }), ex(m, 'Exit', exitD(m), { f: 'eps' }), along(m, 0.6, 'Injector to exit', faceL(m), { f: 'ls' }), thr(m, 'Throat', thrD(m), { f: 'dt', low: true }), key === 'eps' && ex(m, 'Thrust coefficient', fmt(m.t1.perf.cf_amb, 3), { low: true })];
  };
  at_('2.6', swTags('eps'), (d, m) => ghosts(d, m, 'eps'), 'plain');
  at_('2.6/*', m => swTags(lineX())(m), (d, m) => (lineX() === 'alt' ? F().lip(d, m) : ghosts(d, m, lineX())), 'plain');
  const cylEnd = m => { const s = (m.t1.geometry.segments || []).find(q => /^cyl/.test(q.name)); return s ? s.x1_mm : m.xmin / 3; };
  const frozen = (m, g) => { const eq = g.freeze.find(r => r.expansion === 'equilibrium'); return g.freeze.map(r => { const a = /area ratio ([\d.]+)/.exec(r.expansion), x = a && xEps(m, +a[1]); return x == null ? null : { e: +a[1], x, loss: eq.isp_vac_s - r.isp_vac_s }; }).filter(Boolean).sort((a, b) => a.e - b.e); };
  at_('2.8', m => { const g = gas(m); if (typeof g === 'string') return [F().wait(m, 'Gas')]; const f = g.finite_area, p = frozen(m, g); return [F().p(m, cylEnd(m), { t: 'Cylinder end Mach', v: fmt(f.mach, 3), f: 'fa contr' }), F().p(m, m.xmin, { t: 'Pressure lost', v: fmt(100 * (1 - 1 / f.pinj_over_pinf), 2) + ' %', low: true, f: 'fa' })].concat(p.filter((q, i) => i === 0 || i === p.length - 1).map((q, i) => F().p(m, q.x, { t: q.e === 1 ? 'Frozen at throat' : 'Frozen from ε ' + fmt(q.e, 2), v: '−' + ms_(q.loss), f: 'fze', low: i > 0 }))); }, (d, m) => { const g = gas(m); F().stn(d, m, cylEnd(m), { dash: '' }); if (typeof g !== 'string') frozen(m, g).forEach(q => F().stn(d, m, q.x)); });
  const NAME = [['Characteristic length L*', 'L*', 'lstar', 0.25, 'ls'], ['Characteristic length L*, range used in practice', 'L* in practice', 'lstar', 0.4, 'ls'], ['Contraction ratio', 'Contraction ratio', 'n', 0.1, 'contr'], ['Bell length over a 15 deg cone', 'Bell over cone', 'n', 0.93, 'lf'], ['Cone half angle', 'Cone half angle', 'ang', 0.93, 'al'], ['Mach number in the chamber cylinder', 'Cylinder Mach', 'n', 0.5, 'contr'], ['Propellant stay time', 'Stay time', 'ms', 0.55, 'ls'], ['Upstream throat radius over throat radius', 'Upstream R / Rt', 'n', null, 'r1'], ['Downstream throat radius over throat radius', 'Downstream R / Rt', 'n', null, 'r2'], ['Convergent half angle', 'Convergent angle', 'ang', null, 'tc']];
  const fmtR = { lstar, n: n2, ang, ms: v => sig(v, 3) + ' ms' };
  at_('2.9', m => {
    const get = rules(m); if (typeof get === 'string') return [F().wait(m, 'Sizing checks')]; const l = NAME.map(([k, t, u, where, f]) => { const r = get(k); return out(r) ? Object.assign({ t, v: fmtR[u](r.value) + ', ' + r.status, f }, where == null ? F().p(m, k[0] === 'D' ? 0.4 * m.rt : -0.8 * m.rt) : F().p(m, m.xmin + where * (m.xmax - m.xmin))) : null; }).filter(Boolean);
    return l.length ? [thr(m, 'Outside usual range', String(l.length), { low: true })].concat(l) : [thr(m, 'Usual ranges', 'all inside')];
  }, (d, m) => { const get = rules(m); if (typeof get === 'string') return; if (NAME.some(n => n[3] == null && out(get(n[0])))) F().throat(d, m); if (out(get('Contraction ratio'))) F().wall(d, m, m.xmin, 0.4 * m.xmin, { w: 5 }); }, 'plain');
  const newExit = m => { if (nz().mode === 'swap') { const r = nzRes(m), p = r && r.contour_xr; return p ? { x: p[p.length - 1][0] * 1e3, r: p[p.length - 1][1] * 1e3, p: p.map(q => [q[0] * 1e3, q[1] * 1e3]).filter(q => q[0] >= 0) } : null; } const x = cutAt(m); return x == null ? null : { x, r: m.rAt(x) }; };
  at_('2.7', m => { const n = newExit(m), swap = nz().mode === 'swap'; if (!n) return [ex(m, swap ? 'New divergent part' : 'Cut', swap ? 'not worked out' : 'outside the nozzle'), ex(m, 'Exit now', exitD(m), { low: true })]; return [{ t: 'New exit', v: dia(2 * n.r, 1), x: n.x, r: n.r, f: 'eps' }, { t: 'New area ratio', v: fmt(Math.pow(n.r / m.rt, 2), 2), x: n.x, r: n.r, low: true, f: 'eps' }, swap ? ex(m, 'Throat to new exit', mm(n.x, 1)) : along(m, 0.97, 'Cut off', mm(m.xmax - n.x, 1)), ex(m, 'Exit now', exitD(m), { low: true })]; }, (d, m) => { const n = newExit(m); if (!n) return; if (n.p) [1, -1].forEach(s => d.path(n.p.map(q => [q[0], s * q[1]]), { c: '#ffe27a', dash: '6 4', w: 2 })); else { F().wall(d, m, n.x, m.xmax, { c: '#ff8b80', w: 4 }); F().stn(d, m, n.x, { dash: '' }); } }, 'plain');
})(CAE);
