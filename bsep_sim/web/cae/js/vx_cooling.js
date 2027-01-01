// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 4, Cooling (see js/views.js). The wall at the station with its temperatures, and the engine cut open in the colours of a result. */
(function (C) {
  const V = C.views, { A } = C, at = (m, k, x) => C.interp(m.L.x, m.L[k], x), lim = m => { const l = m.t1.limit_defs && m.t1.limit_defs.T_wg_max; return l && l.max; };
  /* the station on the screen, or where the wall is hottest */
  const hot = m => m.L.x[m.L.T_wg.indexOf(Math.max(...m.L.T_wg))], st = m => Math.max(m.L.x[0], Math.min(m.L.x[m.L.x.length - 1], A.cursor == null ? hot(m) : A.cursor)), where = m => (A.cursor == null ? 'hottest station, ' : '') + 'x = ' + C.mmT(st(m), 1) + ', 1-D run', need = 'The cooling run has no result for this design.';

  const section = { id: 'cell', title: 'Wall at the station', sub: m => (m.L ? where(m) : ''), h: 300, at: true, box: m => { if (!m.L) return [0, 0, 0, 0]; const x = st(m), r = m.rAt(x); return [x - 1, r, x + 1, r + m.wallAt(x) + m.hAt(x) + m.shellT]; },
    draw(d, m) {
      if (!m.L) return need; const x = st(m), T = ['T_wg', 'T_wc', 'T_b'].map(k => at(m, k, x)), c = V.cell(d, m, x, { pad: [38, 84, 14, 96], n: 1, gas: 0.9 }); if (!c) return need; const e = c.half * c.r;
      d.note(...c.at(-e * 0.5, 0, 0), -30, 30, 'Hot wall ' + C.T(T[0])); d.note(...c.at(-c.w * 0.3, c.tw, 0), -70, 12, 'Channel wall ' + C.T(T[1])); d.text(...c.at(0, c.tw + c.h / 2, 0), C.T(T[2]), { b: 1 });
      d.dim(c.at(e, 0, 0), c.at(e, c.tw, 0), 14, 'Liner ' + C.mmT(c.tw, 2), { f: 'wl', along: 'y', side: 1 }); d.dim(c.at(e, c.tw, 0), c.at(e, c.tw + c.h, 0), 14, 'Channel ' + C.mmT(c.h, 2), { f: 'hth', along: 'y', side: 1, pos: 0.7 });
      d.dim(c.at(-c.w / 2, c.tw + c.h, 0), c.at(c.w / 2, c.tw + c.h, 0), c.co * d.s + 10, C.mmT(c.w, 2), { f: 'wth' });
    } };
  /* the temperature from the hot face to the coolant, to scale in depth */
  const through = { id: 'through', title: 'Temperature through the wall', sub: m => (m.L ? where(m) : ''), h: 300, at: true, noScale: true,
    draw(d, m) {
      if (!m.L) return need; const x = st(m), [a, b, c] = ['T_wg', 'T_wc', 'T_b'].map(k => KIND.T.to(at(m, k, x))), tw = m.wallAt(x), h = m.hAt(x), L = lim(m) && KIND.T.to(lim(m)), x0 = -0.35 * (tw + h * 0.5), x1 = tw + h * 0.5; d.frame(x0, Math.min(c, b) - 40, x1, Math.max(a, L || a) + 60, { free: true, pad: [30, 20, 44, 52] });
      const B = (p, q, f) => d.path([[p, d.y0], [q, d.y0], [q, d.y1], [p, d.y1]], { fill: f, c: 'none' }); B(x0, 0, V.COL.gas); B(0, tw, d.hatch(V.COL.liner)); B(tw, x1, V.COL.fluid); d.ticks({ x: 'Depth from the hot face, ' + ku('Lmm'), y: ku('T'), fx: v => (v < 0 ? '' : String(+KIND.Lmm.to(v / 1e3).toPrecision(3))) });
      if (L) { d.path([[x0, L], [x1, L]], { c: 'bad', dash: '6 4', same: true }); d.textPx(d.X(x1) - 4, d.Y(L) - 6, 'Limit ' + C.T(lim(m)), { a: 'end', c: 'bad' }); }
      const t = Math.min(0.06, 0.25 * tw); d.path([[0, a], [tw, b], [tw + t, c + (b - c) * 0.25], [tw + 3 * t, c], [x1, c]], { c: 'ink', w: 2.2 }); d.note(0, a, -8, 30, 'Hot face ' + C.T(KIND.T.from(a))); d.note(tw, b, 14, -14, 'Channel wall ' + C.T(KIND.T.from(b))); d.textPx(d.X((tw + x1) / 2), d.Y(c) - 10, 'Coolant ' + C.T(KIND.T.from(c))); d.textPx(d.X(x0 / 2), d.H - 54, 'Gas', { c: 'soft' });
    } };
  /* the engine cut open, a result in colour */
  const open3 = (field, title) => ({ id: 'open-' + field, title, sub: () => '3-D', h: 300, cad: m => (m.L ? { look: [28, 18], at: [0.15 * m.rt, 0, 0], span: 5 * m.rt, cut: 60, field } : need) });
  V.add('4.5/tw', [section, through, open3('wall_t', 'Throat in wall temperature')]);
})(CAE);
