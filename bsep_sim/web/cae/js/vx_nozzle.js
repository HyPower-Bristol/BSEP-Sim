// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 2, Nozzle and chamber (see js/views.js). Chamber, throat and bell close up, cut along the axis, with the wall as it is built and
   every size beside the edge it sets. */
(function (C) {
  const V = C.views, ch = m => m.cfg.chamber || {}, file = m => !!ch(m).contour_xr;
  /* stations where the pieces of the contour meet, in mm */
  const seg = m => { const o = {}; (m.t1.geometry.segments || []).forEach(s => { const k = /^cyl/.test(s.name) ? 'cyl' : /chamber arc/.test(s.name) ? 'arc' : /convergent/.test(s.name) ? 'con' : /R1/.test(s.name) ? 'r1' : /R2/.test(s.name) ? 'r2' : 'div'; o[k] = [s.x0_mm, s.x1_mm]; }); return o; };
  const slope = (m, x) => { const h = 0.004 * (m.xmax - m.xmin), a = Math.max(m.xmin, x - h), b = Math.min(m.xmax, x + h); return Math.atan((m.rAt(b) - m.rAt(a)) / (b - a || 1)) * 180 / Math.PI; };
  /* wall angles at the start and the end of the divergent part: the input or the value of the solver, and the drawn wall for a file */
  const angles = (m, a) => { const p = m.t1.perf, c = ch(m), cone = c.divergent === 'cone' && !file(m) ? c.alpha_deg : null; return [p.bell_theta_n_deg || p.moc_theta_arc_deg || cone || slope(m, a + 0.03 * (m.xmax - m.xt)), p.bell_theta_e_deg || p.moc_theta_exit_deg || cone || slope(m, m.xmax)]; };
  const mm = (v, dp) => C.mmT(v, dp), dia = (v, dp) => 'Ø' + C.mmT(v, dp), deg = v => fmt(v, 1) + '°', top = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;

  const throatBox = m => { const Z = seg(m), a = Z.r1 ? Math.min(Z.r1[0], -0.5 * m.rt) : -1.2 * m.rt, b = Z.r2 ? Math.max(Z.r2[1], 0.4 * m.rt) : 0.8 * m.rt; return [Math.max(m.xmin, a - 0.55 * m.rt), 0, Math.min(m.xmax, b + 0.55 * m.rt), 0]; };
  const withTop = (m, b) => { b[3] = Math.max(top(m, b[0]), top(m, b[2]), top(m, m.xt)) + 1; return b; };
  const throat = {
    id: 'throat', title: 'Throat', sub: () => 'cut along the axis', h: 300, x: true, box: m => { const b = withTop(m, throatBox(m)); b[1] = 0.55 * m.rt; return b; },
    draw(d, m) {
      const b = withTop(m, throatBox(m)), Z = seg(m), c = ch(m), rt = m.rt, tn = Z.r2 ? angles(m, Z.r2[1])[0] : null; d.frame(b[0], 0, b[2], b[3], { pad: [16, 62, 24, 62], clip: true }); V.layers(d, m, b[0], b[2]); d.axis();
      d.dim([0, 0], [0, rt], -0.01, 'Ø' + mm(2 * rt, 2), { f: 'dt', side: 1, pos: 0.25 });
      if (!file(m) && Z.r1 && c.r1_over_rt) { d.path(V.wall(m, Z.r1[0], 0), { c: 'mod', w: 3, f: 'r1' }); d.note(Z.r1[0] * 0.55, m.rAt(Z.r1[0] * 0.55), -34, 54, 'R ' + mm(c.r1_over_rt * rt, 2), { f: 'r1' }); d.angle(Z.r1[0], m.rAt(Z.r1[0]), 180 - c.theta_conv_deg, deg(c.theta_conv_deg), { from: 180, R: 40, f: 'tc' }); }
      if (!file(m) && Z.r2 && c.r2_over_rt) { d.path(V.wall(m, 0, Z.r2[1]), { c: 'mod', w: 3, f: 'r2' }); d.note(Z.r2[1] * 0.55, m.rAt(Z.r2[1] * 0.55), 34, 54, 'R ' + mm(c.r2_over_rt * rt, 2), { f: 'r2' }); d.angle(Z.r2[1], m.rAt(Z.r2[1]), tn, deg(tn), { R: 40, f: 'tn al' }); }
    }
  };
  const chamber = {
    id: 'chamber', title: 'Chamber', sub: () => 'cut along the axis', h: 330, wide: true, x: true, left: true, box: m => [m.xmin, 0, m.xt, top(m, m.xmin) + 1],
    draw(d, m) {
      const Z = seg(m), c = ch(m), rc = m.rAt(m.xmin), x1 = Math.min(m.xmax, 0.25 * m.rt); d.frame(m.xmin, -rc, x1, top(m, m.xmin), { pad: [34, 60, 44, 20] }); V.layers(d, m, m.xmin, x1); d.path(V.wall(m, m.xmin, x1).map(p => [p[0], -p[1]]), { c: 'ink', w: 1.2 }); d.axis();
      d.dim([m.xmin + 0.1 * (m.xt - m.xmin), -rc], [m.xmin + 0.1 * (m.xt - m.xmin), rc], -0.01, dia(2 * rc, 1), { f: 'contr', side: 1, pos: 0.28 }); d.dim([m.xmin, -rc], [m.xt, -m.rt], -22, 'Injector to throat ' + mm(m.xt - m.xmin, 1), { f: 'ls', along: 'x' });
      d.dim([0, -m.rt], [0, m.rt], -0.01, dia(2 * m.rt, 2), { f: 'dt', side: -1, pos: 0.2 }); if (Z.cyl) d.dim([Z.cyl[0], top(m, m.xmin)], [Z.cyl[1], top(m, m.xmin)], 12, 'Cylinder ' + mm(Z.cyl[1] - Z.cyl[0], 1), { f: 'ls', along: 'x' });
      if (Z.con) { const a = Z.con[0]; d.angle(a, m.rAt(a), -c.theta_conv_deg, deg(c.theta_conv_deg), { R: 40, f: 'tc' }); d.path(V.wall(m, Z.con[0], Z.con[1]), { c: 'mod', w: 3, f: 'tc' }); } if (Z.arc && c.r_cu_over_rt > 0) { d.path(V.wall(m, Z.arc[0], Z.arc[1]), { c: 'mod', w: 3, f: 'rcu' }); const x = Z.arc[0]; d.note((Z.arc[0] + Z.arc[1]) / 2, m.rAt((Z.arc[0] + Z.arc[1]) / 2), -24, 30, 'R ' + mm(c.r_cu_over_rt * m.rt, 1), { f: 'rcu' }); }
    }
  };
  const bell = {
    id: 'bell', title: 'Bell', sub: () => 'cut along the axis', h: 300, x: true, box: m => [m.xt, 0, m.xmax, top(m, m.xmax) + 1],
    draw(d, m) {
      const Z = seg(m), a = Z.r2 ? Z.r2[1] : 0.4 * m.rt, x0 = Math.max(m.xmin, -0.5 * m.rt), [tn, te] = angles(m, a), re = m.rAt(m.xmax); d.frame(x0, 0, Math.max(m.xmax, ...C.NZ_.otherShapes().map(v => v.p[v.p.length - 1][0])), top(m, m.xmax), { pad: [24, 150, 42, 30] }); V.layers(d, m, x0, m.xmax); d.axis(); const over = C.NZ_.otherShapes(); over.forEach(v => d.path(v.p.filter(p => p[0] >= a), { c: v.c, w: 2 })); d.path(V.wall(m, a, m.xmax), { c: 'mod', w: 3, f: 'div' }); d.key([['var(--mod)', 'This design']].concat(over.map(v => [v.c, v.n])).filter(() => over.length));
      d.dim([0, 0], [0, m.rt], -0.01, dia(2 * m.rt, 2), { f: 'dt', side: 1 }); d.dim([m.xmax, 0], [m.xmax, re], -66, dia(2 * re, 1), { f: 'eps pe', side: 1 }); d.dim([m.xt, 0], [m.xmax, 0], -18, 'Throat to exit ' + mm(m.xmax - m.xt, 1), { f: 'lf', along: 'x' });
      d.angle(a, m.rAt(a), tn, 'start ' + deg(tn), { f: 'tn al', R: 52 }); d.angle(m.xmax, re, te, 'exit ' + deg(te), { f: 'te', R: 36 });
    }
  };
  const open3 = {
    id: 'throat3', title: 'Throat, cut open', sub: () => '3-D, drag to turn', h: 300, box: throat.box,
    cad: m => ({ look: [24, 16], at: [0.1 * m.rt, 0, 0], span: 4.6 * m.rt, cut: 60 }),
    draw(d, m) { const y = m.rt; d.note(...d.at([0, -y * Math.cos(0.1), 0]), -60, 40, 'Throat ' + dia(2 * m.rt, 2), { f: 'dt' }); }
  };
  V.add('2.2', [chamber, throat, bell, open3]); V.add('2.2/chamber', [chamber]); V.add('2.2/throat', [throat, open3]); V.add('2.2/bell', [bell]);

  /* ================================================================ the picture of the engine (js/focus.js) ================================================================ */
  const F = () => C.fx, at = (ids, tags, draw, field) => C.focus.add(ids, { tags, draw }, field);
  const inCh = m => m.xmin + 0.45 * (m.xt - m.xmin), ch_ = (m, t, v, o) => Object.assign({ t, v, x: inCh(m), r: m.rAt(m.xmin) }, o), face = (m, t, v, o) => Object.assign({ t, v, x: m.xmin, r: 0.6 * m.rAt(m.xmin) }, o), thr = (m, t, v, o) => Object.assign({ t, v, x: m.xt, r: m.rt }, o), ex = (m, t, v, o) => Object.assign({ t, v, x: m.xmax, r: m.rAt(m.xmax) }, o), bl = (m, t, v, o) => { const x = m.xt + 0.55 * (m.xmax - m.xt); return Object.assign({ t, v, x, r: m.rAt(x) }, o); };
  const len = m => mm(m.xmax - m.xmin, 1), exitD = m => dia(2 * m.rAt(m.xmax), 1), thrD = m => dia(2 * m.rt, 2);
  at('nozzle', m => [thr(m, 'Throat', thrD(m), { f: 'dt' }), ex(m, 'Exit', exitD(m), { f: 'eps' }), ch_(m, 'Injector to exit', len(m), { f: 'ls' }), ex(m, 'Area ratio', fmt(m.t1.perf.eps, 1), { f: 'eps', low: true }), face(m, 'Chamber', dia(2 * m.rAt(m.xmin), 1), { f: 'contr', low: true })], (d, m) => { F().wall(d, m, m.xmin, m.xmax); }, 'plain');
  at('2.2', m => [thr(m, 'Throat', thrD(m), { f: 'dt' }), ex(m, 'Exit', exitD(m), { f: 'eps' }), face(m, 'Chamber', dia(2 * m.rAt(m.xmin), 1), { f: 'contr' }), ch_(m, 'Injector to throat', mm(m.xt - m.xmin, 1), { f: 'ls', low: true }), bl(m, 'Throat to exit', mm(m.xmax - m.xt, 1), { f: 'lf', low: true })], (d, m) => { const Z = seg(m); [m.xmin, Z.con && Z.con[0], m.xt, m.xmax].forEach(x => x != null && x !== false && F().stn(d, m, x)); });
  at('2.2/chamber', m => { const g = m.t1.geometry, Z = seg(m), c = ch(m); return [ch_(m, 'L*', sig(KIND.Lm.to(g.l_star), 4) + ' ' + ku('Lm'), { f: 'ls' }), face(m, 'Chamber', dia(2 * m.rAt(m.xmin), 1), { f: 'contr' }), Z.cyl && ch_(m, 'Cylinder', mm(Z.cyl[1] - Z.cyl[0], 1), { f: 'ls', low: true }), Z.con && !file(m) && F().p(m, Z.con[0] + 0.4 * (Z.con[1] - Z.con[0]), { t: 'Convergent angle', v: deg(c.theta_conv_deg), f: 'tc' }), face(m, 'Contraction ratio', fmt(g.A_c / g.A_t, 2), { f: 'contr', low: true })]; }, (d, m) => F().zone(d, m, m.xmin, m.xt), 'plain');
  at('2.2/throat', m => { const c = ch(m), Z = seg(m), cd = m.t1.perf.cd_throat; return [thr(m, 'Throat', thrD(m), { f: 'dt' }), !file(m) && Z.r1 && F().p(m, Z.r1[0] * 0.6, { t: 'Upstream radius', v: mm(c.r1_over_rt * m.rt, 2), f: 'r1' }), !file(m) && Z.r2 && F().p(m, Z.r2[1] + 0.5 * m.rt, { t: 'Downstream radius', v: mm(c.r2_over_rt * m.rt, 2), f: 'r2' }), thr(m, 'Throat Cd', cd == null ? 'not stated' : fmt(cd, 4), { low: true })]; }, (d, m) => F().throat(d, m), 'plain');
  at('2.2/bell', m => { const Z = seg(m), a = Z.r2 ? Z.r2[1] : 0.4 * m.rt, [tn, te] = angles(m, a), l = m.t1.perf.lambda_div; return [bl(m, 'Throat to exit', mm(m.xmax - m.xt, 1), { f: 'lf' }), ex(m, 'Exit', exitD(m), { f: 'eps' }), F().p(m, a, { t: 'Start angle', v: deg(tn), f: 'tn al' }), ex(m, 'Exit angle', deg(te), { f: 'te', low: true }), l != null && bl(m, 'Divergence λ', fmt(l, 4), { low: true, f: 'div' })]; }, (d, m) => F().wall(d, m, seg(m).r2 ? seg(m).r2[1] : m.xt, m.xmax, { w: 4 }), 'plain');
})(CAE);
