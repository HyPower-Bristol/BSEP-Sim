// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 11, Nozzle extension (see js/views.js). The extension on the nozzle, the exit with its separation point up a climb, the wall
   temperature on the cut and the bolted joint. The extension is not part of the design file: its inputs are those of the last Evaluate, and every number is from the
   'nozzle' task of that run. */
(function (C) {
  const V = C.views, { A, q } = C;
  const ADD = 'This design has no nozzle extension. Press Add an extension on this page.', RUN = 'Press Evaluate on 11.1 to see this.';
  const EXT = '#7c3aed', OX = '#3b7dd8';
  const on = () => !!C.extState();      /* the switch is kept beside the design, not in it */
  /* the run of the page. The compared design gets the same change run on it */
  const res = m => {
    if (!on()) return { why: ADD }; if (![].concat(m.cfg.cooling || []).length) return { why: 'An extension is worked out on a chamber with a cooling jacket, and this design has none.' }; const mine = A.tk.ext; if (!mine || !mine.params) return { why: RUN };
    const other = m !== C.model, t = other ? m.task('ext', 'nozzle', mine.params, { run: true }) : m.task('ext', 'nozzle', mine.params);
    if (t && t.old) return { why: 'The design changed since the extension was evaluated. Press Evaluate on 11.1 again.' }; if (!t) return { why: RUN }; if (t.busy) return { why: 'Calculating' }; if (t.err) return { why: 'The extension has no result: ' + t.err };
    if (!t.d) return { why: RUN };
    const d = t.d, g = d.geometry, xr = g.contour_xr.map(p => [p[0] * 1e3, p[1] * 1e3]), xj = g.joint_x * 1e3, add = [[xj, g.r_exit_old * 1e3]].concat(xr.filter(p => p[0] > xj + 1e-6));
    const step = Math.max(1, Math.floor(add.length / 90)), line = add.filter((p, i) => !(i % step) || i === add.length - 1);
    return { d, g, xj, line, xe: line[line.length - 1][0], re: g.r_exit_new * 1e3, ro: g.r_exit_old * 1e3, th: d.change.thickness * 1e3, joint: (d.change.structure || {}).joint || null, fl: C.extFlange(d), stale: !other && C.extState().status === 'stale' };
  };
  /* a value placed in px. With a compared design it gets that design's value in brackets */
  const val = (d, x, y, t, o) => d.textPx(x, y, d.both(t, (o || {}).f), o);
  const stale = r => (r.stale ? ', inputs changed since this run' : '');
  const rAt = (r, x) => C.interp(r.line.map(p => p[0]), r.line.map(p => p[1]), x);
  const Fn = v => kd('F', v, 0) + ' ' + ku('F'), mm = (v, dp) => C.mmT(v, dp == null ? 1 : dp), pct = v => (v >= 0 ? '+' : '') + fmt(v, 1) + ' %';
  const outer = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  /* the engine up to its exit cut along the axis, then the extension at its true thickness. half: 1 draws the upper half alone */
  const engineCut = (d, m, o) => { const xs = m.gxs; (o && o.half ? [1] : [1, -1]).forEach(s => d.path(xs.map(x => [x, s * m.rAt(x)]).concat(xs.slice().reverse().map(x => [x, s * outer(m, x)])), { fill: d.hatch(V.COL.liner, s < 0), c: 'ink', w: 1, close: true })); };
  const shell = (d, r, o) => { o = o || {}; (o.half ? [1] : [1, -1]).forEach(s => d.path(r.line.map(p => [p[0], s * p[1]]).concat(r.line.slice().reverse().map(p => [p[0], s * (p[1] + r.th)])), { fill: '#c4b5fd', c: EXT, w: 1.2, close: true, f: 'ex.thick' })); };
  const axis = (d, a, b) => d.path([[a, 0], [b, 0]], { c: 'soft', dash: '14 3 2 3', w: 0.8, same: true });
  const flange = (d, r, s) => { const j = r.fl; const R = j.outer_diameter * 500, t = j.thickness * 1e3; [1, -1].filter(k => !s || k === s).forEach(k => [[-t, 0], [0, t]].forEach(([a, b], i) => d.path([[r.xj + a, k * (r.ro + (i ? r.th : 0))], [r.xj + a, k * R], [r.xj + b, k * R], [r.xj + b, k * (r.ro + (i ? r.th : 0))]], { fill: i ? '#c4b5fd' : '#cfd4dc', c: 'ink', w: 1, close: true, f: 'ex.flangeT', dash: j.sketch ? '3 2' : undefined })));
    /* a bolt at the top and the bottom of the cut, through both rings */
    const Rb = j.bolt_circle * 500, rb = Math.sqrt(j.bolt_stress_area / Math.PI) * 1e3, bx = (x0, x1, y0, y1) => d.path([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], { fill: '#5b6270', c: 'ink', w: 0.8, close: true, f: 'ex.boltArea' });
    [1, -1].filter(k => !s || k === s).forEach(k => { bx(r.xj - t - rb, r.xj + t + rb, k * (Rb - rb), k * (Rb + rb)); bx(r.xj - t - rb, r.xj - t, k * (Rb - 1.6 * rb), k * (Rb + 1.6 * rb)); bx(r.xj + t, r.xj + t + rb, k * (Rb - 1.6 * rb), k * (Rb + 1.6 * rb)); }); };
  const jointBox = m => { if (!on()) return null; const r = res(m); if (r.why) return [m.xmax - 5, 0, m.xmax, outer(m, m.xmax)]; return [r.xj - 6, 0, r.xj + 6, (r.fl.outer_diameter * 500) + 1]; };

  /* ================================================ 11.1 ================================================ */
  const onNozzle = { id: 'extcut', title: 'Extension on the nozzle', wide: true, h: 360, box: jointBox, sub: m => 'cut along the axis, to scale' + stale(res(m)),
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const g = r.g, R = Math.max(r.re + r.th, r.fl.outer_diameter * 500, outer(m, m.xmin)), small = d.W < 520;
      d.frame(m.xmin, -R, r.xe, R, { pad: [46, small ? 14 : 110, 62, small ? 14 : 30] }); engineCut(d, m); shell(d, r); flange(d, r); axis(d, m.xmin - 4, r.xe + 4);
      d.path([[r.xj, -R - 2], [r.xj, R + 2]], { c: EXT, dash: '5 4', w: 1.2, same: true }); d.note(r.xj, R, -14, -18, 'Joint at x = ' + mm(r.xj), { f: 'ex.val' }); if (r.fl.sketch) d.note(r.xj, -r.fl.outer_diameter * 500, 30, 14, 'Flange and bolts: sketch', { f: 'ex.flange' });
      d.dim([r.xj, -R], [r.xe, -R], -18, 'Added ' + mm(g.added_length * 1e3), { f: 'ex.val', along: 'x' }); if (!small) d.dim([m.xmin, -R], [r.xj, -R], -18, 'Engine ' + mm(r.xj - m.xmin, 0), { along: 'x' });
      d.dim([r.xe, -r.re], [r.xe, r.re], small ? 12 : -16, small ? 'Ø' + mm(2 * r.re, 0) : 'Exit Ø' + mm(2 * r.re), { f: 'ex.val', along: 'y', side: small ? -1 : 1 });
      if (!small) d.dim([r.xj, -r.ro], [r.xj, r.ro], 30, 'Ø' + mm(2 * r.ro), { along: 'y', side: -1, pos: 0.7 });
      d.note((r.xj + r.xe) / 2, rAt(r, (r.xj + r.xe) / 2) + r.th, -6, -30, 'Wall ' + mm(r.th) + ' ' + C.matName(r.d.change.material), { f: 'ex.thick' });
      d.textPx(d.W / 2, d.H - 8, 'Area ratio ' + fmt(g.eps_old, 1) + ' to ' + fmt(g.eps_new, 1) + ', wall angle at the exit ' + fmt(g.theta_end_deg, 1) + '°', { b: 1, f: 'ex.val ex.shape' });
    } };
  /* ---- 3-D: the engine with the extension in another finish ---- */
  const S = () => V.solid;
  const shellSolid = (r, a, b, o) => S().turn(r.line.slice(a, b).concat(r.line.slice(a, b).reverse().map(p => [p[0], p[1] + r.th])), o);
  const bolts = j => (j.bolt_angles || Array.from({ length: j.n_bolts }, (_, i) => 360 * i / j.n_bolts));
  /* a bolt at the angle a, from x0 to x1, at the diameter of its stress area. The angle is that of the bolt table: 0 to the side, 90 up */
  const boltAt = (j, a, x0, x1, k) => { const off = j.bolt_offset || [0, 0], R = j.bolt_circle * 500, y = (off[1] || 0) * 1e3 + R * Math.sin(a * Math.PI / 180), z = (off[0] || 0) * 1e3 + R * Math.cos(a * Math.PI / 180); return S().bar([x0, y, z], [x1, y, z], Math.sqrt(j.bolt_stress_area / Math.PI) * 1e3 * (k || 1), 0, { n: 24 }); };
  const ring = (j, ri, x0, x1, o) => S().turn([[x0, ri], [x1, ri], [x1, j.outer_diameter * 500], [x0, j.outer_diameter * 500]], o);
  const keyOf = r => [r.xj, r.xe, r.re, r.th, JSON.stringify(r.fl)].join();
  const joined = (r, o) => {
    const j = r.fl, t = j.thickness * 1e3, key = keyOf(r), out = [Object.assign({ id: 'ext', key, fin: ['#8b7bd8', 0.45, 0.2, 0, 0] }, shellSolid(r, 0, undefined, o))];
    out.push(Object.assign({ id: 'f1', key, group: 'mach' }, ring(j, r.ro, r.xj - t, r.xj, o)), Object.assign({ id: 'f2', key, fin: ['#8b7bd8', 0.45, 0.2, 0, 0] }, ring(j, r.ro + r.th, r.xj, r.xj + t, o)),
      Object.assign({ id: 'bolts', key, paint: [0.3, 0.32, 0.36] }, S().join(...bolts(j).filter(a => !(o && o.from) || Math.cos(a * Math.PI / 180) <= 0.01).map(a => S().join(boltAt(j, a, r.xj - t - 2, r.xj + t + 2), boltAt(j, a, r.xj - t - 3, r.xj - t, 1.6), boltAt(j, a, r.xj + t, r.xj + t + 3, 1.6))))));
    return out;
  };
  const engine3 = { id: 'ext3d', title: 'Engine with the extension', wide: true, h: 380, box: jointBox, sub: () => '3-D, the extension in violet, drag to turn',
    cad: m => {
      const r = res(m); if (r.why) return r.why; const len = r.xe - m.xmin, R = Math.max(r.re, r.fl.outer_diameter * 500);
      return { look: [30, 20], at: [(m.xmin + r.xe) / 2, 0, 0], span: 2.9 * R + 0.25 * len, wide: 1.22 * len, cut: 90, solids: () => joined(r, { from: 180, to: 360, n: 72 }) };
    },
    draw(d, m) {
      const r = res(m); if (r.why || !d.at) return; const x = (r.xj + r.xe) / 2;
      d.note(...d.at([x, rAt(r, x) + r.th, 0]), -20, -34, 'Extension, ' + fmt(r.d.mass.mass_kg * 1e3, 0) + ' g shell', { f: 'ex.thick' }); d.note(...d.at([r.xj, -r.fl.outer_diameter * 500, 0]), -40, 30, r.joint ? 'Bolted joint' : 'Flange and bolts: sketch', { f: 'ex.flange' });
    } };
  V.add('11.1', [onNozzle, Object.assign({}, engine3, { when: m => on() })]);

  /* ================================================ 11.2 ================================================ */
  let zt = null;      /* altitude of the climb, km */
  const rows = r => { const a = r.d.altitude, f = k => a[k].filter(x => x.z != null).sort((p, q) => p.z - q.z); return { old: f('existing'), ext: f('extended') }; };
  const atZ = (l, z, k) => C.interp(l.map(x => x.z / 1e3), l.map(x => x[k]), z);
  /* the separation point and the flag of the nearest solved altitude below */
  const below = (l, z) => l.filter(x => x.z / 1e3 <= z + 1e-9).pop() || l[0];
  const sepX = (l, z) => { const i = l.findIndex(x => x.z / 1e3 >= z), a = l[Math.max(0, i - 1)], b = l[Math.max(0, i)]; if (!a.separated) return null; if (!b.separated || b === a) return a.x_sep * 1e3; const f = (z - a.z / 1e3) / (b.z / 1e3 - a.z / 1e3); return (a.x_sep + f * (b.x_sep - a.x_sep)) * 1e3; };
  const zTop = r => { const l = rows(r).ext, k = l.findIndex(x => !x.separated), co = r.d.sea_level.crossover, z = Math.max(k < 0 ? l[l.length - 1].z / 1e3 : l[k].z / 1e3, co && co.z ? co.z / 1e3 : 0) * 1.4; return Math.min(l[l.length - 1].z / 1e3, Math.max(z, 10)); };
  const exit = { id: 'extexit', title: 'The exit on the way up', wide: true, h: 380, box: jointBox, play: { range: m => { const r = res(m); return r.why ? [0, 0] : [0, zTop(r)]; }, get: () => zt, set: v => { zt = v; }, s: 10 },
    sub: m => 'press Play or drag the dot, separation point is a 1-D estimate, jet shape is a sketch' + stale(res(m)),
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const L = rows(r), top = zTop(r), z = Math.max(0, Math.min(top, zt == null ? 0 : zt)), xs = sepX(L.ext, z), a = below(L.ext, z), small = d.W < 520;
      const x0 = r.xj - 0.35 * (r.xe - r.xj), R = r.re + r.th, jet = 0.45 * (r.xe - r.xj);
      d.frame(x0, -R * 1.08, r.xe + jet, R * 1.08, { pad: [62, small ? 10 : 30, 66, small ? 10 : 30], clip: false });
      /* the jet: full to the lip while attached, off the wall from the separation point */
      const xl = xs == null ? r.xe : xs, rl = rAt(r, xl), slope = xs == null ? Math.tan(r.g.theta_end_deg * Math.PI / 180) : 0.04, xx = r.xe + jet, re2 = rl + slope * (xx - xl);
      d.path([[r.xj, -r.ro]].concat(r.line.filter(p => p[0] <= xl).map(p => [p[0], -p[1]]), [[xl, -rl], [xx, -re2], [xx, re2], [xl, rl]], r.line.filter(p => p[0] <= xl).reverse(), [[r.xj, r.ro]]), { fill: 'rgba(249,115,22,.28)', c: 'none' });
      const n = m.gxs.filter(x => x >= x0); [1, -1].forEach(s => d.path(n.map(x => [x, s * m.rAt(x)]).concat(n.slice().reverse().map(x => [x, s * outer(m, x)])), { fill: d.hatch(V.COL.liner, s < 0), c: 'ink', w: 1, close: true }));
      shell(d, r); axis(d, x0, xx);
      d.path([[r.xj, -R * 1.05], [r.xj, R * 1.05]], { c: EXT, dash: '5 4', same: true });
      if (xs != null) { [1, -1].forEach(s => d.circle(xs, s * rl, 3.5 / d.s, { fill: 'var(--crit)', c: 'none' })); d.note(xs, -rl, -20, 34, 'Flow leaves the wall at Ø' + mm(2 * rl), { f: 'ex.val' }); }
      else d.note(r.xe, -r.re, 16, 26, 'Flows full to the lip', {});
      d.note(r.xj, m.rAt(r.xj) + 1, small ? 30 : -20, small ? -40 : -26, 'Old exit Ø' + mm(2 * r.ro), {});
      const F0 = atZ(L.old, z, 'thrust'), F1 = atZ(L.ext, z, 'thrust');
      d.textPx(d.W / 2, 18, 'At ' + fmt(z, 1) + ' km, ' + kd('P', atZ(L.ext, z, 'p_amb'), 2) + ' ' + ku('P') + '(abs) outside', { b: 1 });
      val(d, d.W / 2, 36, small ? Fn(F1) + ' against ' + Fn(F0) : 'Thrust ' + Fn(F1) + ' with it, ' + Fn(F0) + ' without: ' + pct(100 * (F1 / F0 - 1)), { c: F1 < F0 ? 'bad' : 'ink' });
      /* altitude bar */
      const px = t => 20 + (d.W - 40) * t / top, y = d.H - 26, co = r.d.sea_level.crossover;
      d.raw('<path d="M20 ' + y + 'H' + (d.W - 20) + '" stroke="var(--axis)" stroke-width="3"/>'); if (co && co.z != null && co.z / 1e3 < top) { d.raw('<path d="M' + px(co.z / 1e3).toFixed(1) + ' ' + y + 'H' + (d.W - 20) + '" stroke="' + EXT + '" stroke-width="3"/>'); d.textPx(px(co.z / 1e3), y - 9, 'better above ' + fmt(co.z / 1e3, 1) + ' km', { c: 'soft' }); }
      d.textPx(20, y + 18, '0 km', { a: 'start', sz: 11, c: 'soft' }); d.textPx(d.W - 20, y + 18, fmt(top, 0) + ' km', { a: 'end', sz: 11, c: 'soft' });
      const ux = p => (p - d.ox) / d.s + d.x0, uy = (d.oy - y) / d.sy + d.y0; d.drag(ux(px(z)), uy, { axis: 'x', on: v => { zt = Math.max(0, Math.min(top, (d.X(v) - 20) / (d.W - 40) * top)); V.draw(); } });
    } };
  const pcNeed = { id: 'extpc', title: 'Chamber pressure to flow full at the ground', noScale: true, h: 240, sub: () => 'Schmucker estimate, unvalidated',
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const s = r.d.separation, pc = r.d.operating.pc, L = [['Without extension', s.existing.pc_min_full_flow, '#9aa3b2'], ['With extension', s.extended.pc_min_full_flow, '#a78bfa']].filter(x => x[1] != null); if (!L.length) return 'No full-flow pressure for this design.';
      const hi = Math.max(pc, ...L.map(x => x[1])) * 1.25, small = d.W < 520, left = small ? 112 : 130; d.frame(0, 0, hi, 1, { free: true, pad: [36, 20, 36, left] });
      L.forEach((x, i) => { const y = 46 + i * 60; d.raw('<rect x="' + d.X(0) + '" y="' + y + '" width="' + (d.X(x[1]) - d.X(0)).toFixed(1) + '" height="30" fill="' + x[2] + '"/>'); d.textPx(left - 8, y + 20, x[0], { a: 'end' }); const t = kd('P', x[1], 1) + ' ' + ku('P'), inside = d.X(x[1]) + 74 > d.W; val(d, inside ? d.X(x[1]) - 6 : d.X(x[1]) + 6, y + 20, t, { a: inside ? 'end' : 'start', b: 1 }); });
      d.raw('<path d="M' + d.X(pc).toFixed(1) + ' 34V' + (d.H - 30) + '" stroke="var(--ink)" stroke-dasharray="5 4"/>'); d.textPx(d.X(pc), d.H - 14, 'Runs at ' + kd('P', pc, 1) + ' ' + ku('P') + '(abs)', { f: 'ex.pc' }); d.textPx(6, 18, 'Pressure needed, ' + ku('P') + '(abs)', { a: 'start', c: 'soft' });
    } };
  V.add('11.2', [exit, Object.assign({}, pcNeed, { when: m => on() })]);

  /* ================================================ 11.3 ================================================ */
  const temps = r => { const c = r.d.cooling || {}; return c.x && c.T_w ? { x: c.x.map(v => v * 1e3), T: c.T_w } : null; };
  const limit = r => { const c = (r.d.structure || {}).checks || [], x = c.find(k => k.id === 'temperature'); return x && x.limit; };
  const range = r => { const t = temps(r); const a = Math.floor(Math.min(...t.T) / 100) * 100, b = Math.ceil(Math.max(...t.T) / 100) * 100; return [a, b > a ? b : a + 100]; };
  const NOT = r => (r.d.cooling || {}).reason || 'No wall temperature for this way of cooling.';
  const hotCut = { id: 'extTw', title: 'Wall temperature on the extension', wide: true, h: 380, box: jointBox, sub: m => 'cut to scale, wall drawn 3× thick, 1-D' + stale(res(m)),
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const t = temps(r); if (!t) return NOT(r); const [lo, hi] = range(r), T = x => C.interp(t.x, t.T, x), w = 3 * r.th, R = r.re + w, x0 = r.xj - 0.3 * (r.xe - r.xj), small = d.W < 520;
      d.frame(x0, 0.5 * r.ro, r.xe, R, { pad: [56, small ? 66 : 96, 66, 14] });
      const n = m.gxs.filter(x => x >= x0); d.path(n.map(x => [x, m.rAt(x)]).concat(n.slice().reverse().map(x => [x, outer(m, x)])), { fill: d.hatch(V.COL.liner), c: 'ink', w: 1, close: true });
      r.line.slice(1).forEach((p, i) => { const a = r.line[i]; d.path([[a[0], a[1]], [p[0], p[1]], [p[0], p[1] + w], [a[0], a[1] + w]], { fill: V.ramp(T((a[0] + p[0]) / 2), lo, hi), c: 'none', f: 'ex.material ex.emis' }); });
      d.path(r.line.concat(r.line.slice().reverse().map(p => [p[0], p[1] + w])), { c: 'ink', w: 0.9, close: true });
      d.bar(lo, hi, 'Wall, ' + ku('T'), v => String(Math.round(KIND.T.to(v))));
      d.note(r.xj, rAt(r, r.xj) + w, -8, -30, 'At the joint ' + C.T(t.T[0]), {}); d.note(r.xe, r.re + w, -30, -18, 'At the exit ' + C.T(t.T[t.T.length - 1]), {});
      const j = r.d.joint; if (j && j.T_wall_engine_side != null) d.note(r.xj - 0.08 * (r.xe - r.xj), m.rAt(r.xj - 4), 24, 30, 'Cooled side ' + C.T(j.T_wall_engine_side), {});
      const L = limit(r), Tm = Math.max(...t.T); val(d, d.W / 2, d.H - 10, L == null ? 'Hottest ' + C.T(Tm) + ', no temperature limit held for this material' : 'Hottest ' + C.T(Tm) + ', limit ' + C.T(L) + ': ' + C.dT(Math.abs(Tm - L), 0) + (Tm > L ? ' over' : ' to spare'), { b: 1, c: L != null && Tm > L ? 'bad' : 'ink', f: 'ex.material' });
    } };
  const hot3 = { id: 'extTw3', title: 'Temperature in 3-D', wide: true, h: 340, sub: () => 'extension coloured as above, drag to turn',
    cad: m => {
      const r = res(m); if (r.why) return r.why; const t = temps(r); if (!t) return NOT(r); const [lo, hi] = range(r), len = r.xe - m.xmin, n = Math.min(24, r.line.length - 1);
      return { look: [36, 22], at: [(m.xmin + r.xe) / 2 + 0.07 * len, 0, 0], span: 2.9 * r.re + 0.25 * len, wide: 1.4 * len, cut: 90,
        solids: () => Array.from({ length: n }, (_, i) => { const a = Math.floor(i * (r.line.length - 1) / n), b = Math.floor((i + 1) * (r.line.length - 1) / n) + 1, c = V.ramp(C.interp(t.x, t.T, r.line[(a + b - 1) >> 1][0]), lo, hi); return Object.assign({ id: 't' + i, key: keyOf(r) + c, paint: [1, 3, 5].map(k => parseInt(c.slice(k, k + 2), 16) / 255) }, shellSolid(r, a, b, { from: 180, to: 360, n: 72 })); }) };
    },
    draw(d, m) { const r = res(m); if (r.why || !temps(r) || !d.at) return; const [lo, hi] = range(r); d.bar(lo, hi, 'Wall, ' + ku('T'), v => String(Math.round(KIND.T.to(v)))); } };
  V.add('11.3', [hotCut, Object.assign({}, hot3, { when: m => on() })]);

  /* ================================================ 11.4 ================================================ */
  const noJoint = r => (r.why ? r.why : !r.joint ? 'Set Bolted flange to Check it on 11.1 and press Evaluate to see the joint.' : null);
  const jointCut = { id: 'extjoint', title: 'Joint, cut through a bolt', h: 360, box: jointBox, sub: m => 'to scale, bolt at its stress area' + stale(res(m)),
    draw(d, m) {
      const r = res(m), why = noJoint(r); if (why) return why; const j = r.joint, t = j.thickness * 1e3, R = j.outer_diameter * 500, Rb = j.bolt_circle * 500, Rs = j.seal_diameter * 500, rb = Math.sqrt(j.bolt_stress_area / Math.PI) * 1e3, x = r.xj, ro = r.ro, h = R - ro, small = d.W < 520;
      d.frame(x - t - 0.5 * h, ro - 0.22 * h, x + t + 0.5 * h, R + 0.12 * h, { pad: [40, small ? 58 : 80, 46, small ? 66 : 96], clip: false });
      const P = (a, b, c, e, fill, o) => d.path([[a, b], [c, b], [c, e], [a, e]], Object.assign({ fill, c: 'ink', w: 1.2, close: true }, o)), x0 = x - t - 0.45 * h, x1 = x + t + 0.45 * h;
      const en = m.gxs.filter(v => v >= x0 && v < x).concat([x]); d.path(en.map(v => [v, m.rAt(v)]).concat(en.slice().reverse().map(v => [v, outer(m, v)])), { fill: d.hatch(V.COL.liner), c: 'ink', w: 1, close: true });
      const ex = r.line.filter(p => p[0] <= x1); d.path(ex.map(p => [p[0], p[1]]).concat(ex.slice().reverse().map(p => [p[0], p[1] + r.th])), { fill: '#c4b5fd', c: 'ink', w: 1, close: true, f: 'ex.thick' });
      P(x - t, outer(m, x), x, R, d.hatch(V.COL.shell), { f: 'ex.flangeT ex.outerD' }); P(x, ro + r.th, x + t, R, d.hatch('#c4b5fd', true), { f: 'ex.flangeT ex.outerD' });
      P(x - t - 1, Rb - rb, x + t + 1, Rb + rb, '#5b6270', { f: 'ex.boltArea' }); P(x - t - 1 - rb, Rb - 1.6 * rb, x - t - 1, Rb + 1.6 * rb, '#5b6270', { f: 'ex.boltArea' }); P(x + t + 1, Rb - 1.6 * rb, x + t + 1 + rb, Rb + 1.6 * rb, '#5b6270', { f: 'ex.boltArea' });
      d.circle(x, Rs, Math.max(0.5, 3.5 / d.s), { fill: OX, c: 'ink', f: 'ex.sealD' });
      d.note(x, Rs, -t * d.s - 20, 4, 'Seal Ø' + mm(2 * Rs), { f: 'ex.sealD' }); d.note(x - t - 1 - rb, Rb, -24, small ? -52 : -14, (small ? 'Circle Ø' : 'Bolt circle Ø') + mm(2 * Rb), { f: 'ex.boltD' });
      d.dim([x - t, R], [x, R], 14, mm(t), { f: 'ex.flangeT', along: 'x' }); d.note(x + t * 0.6, R, 26, -8, 'Outer Ø' + mm(2 * R), { f: 'ex.outerD' });
      const T = (r.d.structure.joint || {}).T_flange; if (T != null) d.note(x + t * 0.8, ro + r.th + 0.15 * h, 30, 6, 'Flange ' + C.T(T), { f: 'ex.TFlange' });
      d.note(x1 - 0.1 * h, rAt(r, x1 - 0.1 * h), -4, 30, 'Gas side', {});
      d.textPx(d.W / 2, d.H - 10, 'Bore Ø' + mm(2 * ro) + (small ? '' : '. Both rings drawn at the entered thickness'), { c: 'soft' });
    } };
  const face = { id: 'extface', title: 'Bolt loads on the flange face', h: 360, sub: () => 'seen along the axis, to scale',
    draw(d, m) {
      const r = res(m), why = noJoint(r); if (why) return why; const j = r.joint, R = j.outer_diameter * 500, Rb = j.bolt_circle * 500, rb = Math.sqrt(j.bolt_stress_area / Math.PI) * 1e3, J = r.d.structure.joint || {}, off = j.bolt_offset || [0, 0], small = d.W < 520, angles = bolts(j);
      d.frame(-R, -R, R, R, { pad: [44, 30, 48, 30] }); d.circle(0, 0, R, { fill: '#dfe3ea', c: 'ink', f: 'ex.outerD' }); d.circle(0, 0, r.ro, { fill: '#fff', c: 'ink' }); d.circle(0, 0, j.seal_diameter * 500, { c: OX, w: 2.5, f: 'ex.sealD' }); d.circle(0, 0, Rb, { c: 'soft', dash: '6 3 2 3', f: 'ex.boltD' });
      const per = J.per_bolt && J.per_bolt.load, most = per && Math.max(...per);
      angles.forEach((a, i) => { const x = (off[0] || 0) * 1e3 + Rb * Math.cos(a * Math.PI / 180), y = (off[1] || 0) * 1e3 + Rb * Math.sin(a * Math.PI / 180); d.circle(x, y, rb, { fill: per && per[i] === most && most > 0 ? 'var(--crit)' : '#5b6270', c: 'ink', f: 'ex.nBolts ex.boltAngles' }); });
      const loads = Object.entries(J.bolt_load || {}), worst = loads.length ? loads.reduce((a, b) => (b[1] > a[1] ? b : a)) : null;
      val(d, d.W / 2, 18, angles.length + ' bolts, ' + fmt(j.bolt_stress_area * 1e6, 1) + ' mm² each', { b: 1, f: 'ex.nBolts' });
      d.textPx(d.W / 2, 0.5 * d.H - 2, 'Bore Ø' + mm(2 * r.ro), { c: 'soft' });
      val(d, d.W / 2, d.H - 26, worst ? 'Most load on a bolt: ' + Fn(worst[1]) + ', ' + worst[0] + ' case' : 'No bolt load', { b: 1 });
      val(d, d.W / 2, d.H - 8, J.preload_stress != null ? 'Preload ' + fmt(J.preload_stress / 1e6, 0) + ' MPa, ' + Fn(J.preload_stress * j.bolt_stress_area) + ' a bolt' : 'No preload entered', { c: 'soft', f: 'ex.preload' });
    } };
  const joint3 = { id: 'extj3', title: 'Flange and bolts', wide: true, h: 360, box: jointBox, sub: () => '3-D, no seal section or nut shape is set, drag to turn',
    cad: m => {
      const r = res(m), why = noJoint(r); if (why) return why; const R = r.joint.outer_diameter * 500;
      return { look: [52, 18], at: [r.xj, 0, 0], span: 2.5 * R, wide: 3.4 * R, engine: false,
        solids: () => { const t = r.joint.thickness * 1e3, x0 = r.xj - 2.2 * t, x1 = r.xj + 2.5 * t, half = { n: 96 }, k = r.line.findIndex(p => p[0] > x1), key = keyOf(r) + 'j';
          const en = m.gxs.filter(v => v >= x0 && v < r.xj).concat([r.xj]), nozzle = Object.assign({ id: 'noz', key, group: 'body' }, S().turn(en.map(v => [v, m.rAt(v)]).concat(en.slice().reverse().map(v => [v, outer(m, v)])), half));
          return [nozzle].concat(joined(Object.assign({}, r, { line: r.line.slice(0, k < 0 ? undefined : k + 1) }), half).map(p => Object.assign(p, { key }))); } };
    },
    draw(d, m) {
      const r = res(m); if (noJoint(r) || !d.at) return; const j = r.joint, R = j.outer_diameter * 500;
      d.note(...d.at([r.xj - j.thickness * 700, -0.25 * R, 0.968 * R]), -50, 10, 'Flange on the nozzle', { f: 'ex.flangeT' }); d.note(...d.at([r.xj + j.thickness * 500, R, 0]), 30, -18, 'Flange on the extension', { f: 'ex.flangeT' });
    } };
  V.add('11.4', [jointCut, Object.assign({}, face, { when: m => on() }), Object.assign({}, joint3, { when: m => on() })]);

  /* a label of an extension input goes to its box in the table */
  document.addEventListener('click', e => {
    const f = e.target.closest && e.target.closest('#vx [data-f^="ex."]'); if (!f || e.target.closest('[data-drag]')) return; const i = q('[data-ex="' + f.dataset.f.split(' ')[0].slice(3) + '"]'); if (i && i.offsetParent) { i.focus(); if (i.select) i.select(); }
  });

  /* ================================================ the picture of the engine with the extension on it (js/focus.js) ================================================ */
  /* before there is one: the cone that goes on from the nozzle to twice its area, dashed */
  const trial = m => { const a = m.rAt(m.xmax), b = a * Math.SQRT2, s = Math.max(0.1, (m.rAt(m.xmax) - m.rAt(m.xmax - 2)) / 2); return { x: m.xmax + (b - a) / s, a, b }; };
  const fRoom = (m, W) => { const r = res(m), add = (r.why ? trial(m).x : r.xe) - m.xmax, R = r.why ? trial(m).b : Math.max(r.re + r.th, r.fl.outer_diameter * 500), L = m.xmax - m.x0inj, k = (W - 60) / (L + add); return [Math.max(0, (R - m.rmax) * k * 0.9), add * k, Math.max(0, (R - m.rmax) * k * 0.9), 0]; };
  const pageX = (ids, tags, paint) => C.focus && C.focus.add(ids, { room: fRoom, note: m => (res(m).why ? 'dashed: a cone to twice the exit area' : ''),
    draw(d, m) {
      const r = res(m); if (r.why) { const t = trial(m); [1, -1].forEach(s => d.path([[m.xmax, s * t.a], [t.x, s * t.b]], { c: 'ink', dash: '6 4', w: 1.6 })); d.path([[t.x, -t.b], [t.x, t.b]], { c: 'ink', dash: '6 4', w: 1 }); return; }
      if (paint) paint(d, m, r); else shell(d, r); flange(d, r); d.path([[r.xj, -r.ro - 6], [r.xj, r.ro + 6]], { c: '#ffe27a', dash: '5 4', w: 1.4 });
    },
    tags: m => { const r = res(m), p = m.t1.perf, E = { x: m.xmax, r: m.rAt(m.xmax) }, t = r.why && trial(m); return r.why ? [{ t: 'Exit now', v: 'Ø' + mm(2 * m.rAt(m.xmax)) + ', area ratio ' + fmt(p.eps, 1), ...E }, { t: 'Exit pressure', v: kd('P', p.pe, 2) + ' ' + ku('P') + '(abs)', ...E, low: true }, { t: on() ? 'Extension' : 'Not added', v: on() ? (/Calculating/.test(r.why) ? 'calculating' : 'press Evaluate') : 'it goes on here', x: t.x, r: t.b }] : tags(m, r, { x: r.xj, r: r.fl.outer_diameter * 500 }, { x: r.xe, r: r.re }, { x: (r.xj + r.xe) / 2, r: rAt(r, (r.xj + r.xe) / 2) }).filter(Boolean); } }, 'plain');
  pageX('extension 11.1', (m, r, J, E, M) => [{ t: 'Joint', v: 'Ø' + mm(2 * r.ro), ...J }, { t: 'New exit', v: 'Ø' + mm(2 * r.re) + ', area ratio ' + fmt(r.g.eps_new, 1), ...E, f: 'ex.val' }, { t: 'Added length', v: mm(r.g.added_length * 1e3), ...M, low: true }, { t: 'Wall', v: mm(r.th), ...E, low: true, f: 'ex.thick' }]);
  pageX('11.2', (m, r, J, E) => { const L = rows(r), z = zt == null ? 0 : Math.max(0, zt), xs = sepX(L.ext, z), F0 = atZ(L.old, z, 'thrust'), F1 = atZ(L.ext, z, 'thrust'), at = ' at ' + fmt(z, 1) + ' km', co = r.d.sea_level.crossover; return [xs != null ? { t: 'Flow leaves the wall' + at, v: 'Ø' + mm(2 * rAt(r, xs)), x: xs, r: rAt(r, xs), bad: true } : { t: 'Flows full' + at, v: 'to the lip', ...E }, { t: 'Without it', v: Fn(F0), ...J, low: true }, { t: 'With it', v: Fn(F1) + ', ' + pct(100 * (F1 / F0 - 1)), ...E, low: true, bad: F1 < F0 }, co && co.z != null && { t: 'More thrust above', v: fmt(co.z / 1e3, 1) + ' km', x: r.xj, r: r.ro }]; });
  const warm = (d, m, r) => { const t = temps(r); shell(d, r); if (!t) return; const [lo, hi] = range(r), w = Math.max(r.th, 5 / d.s); r.line.slice(1).forEach((p, i) => { const a = r.line[i], c = V.ramp(C.interp(t.x, t.T, (a[0] + p[0]) / 2), lo, hi); [1, -1].forEach(s => d.path([[a[0], s * a[1]], [p[0], s * p[1]], [p[0], s * (p[1] + w)], [a[0], s * (a[1] + w)]], { fill: c, c: 'none' })); }); };
  pageX('11.3', (m, r, J, E, M) => { const t = temps(r); if (!t) return [{ t: 'Wall temperature', v: 'not worked out', ...M, bad: true }]; const L = limit(r), i = t.T.indexOf(Math.max(...t.T)), T = t.T[i]; return [{ t: 'Hottest', v: C.T(T), x: t.x[i], r: rAt(r, t.x[i]), bad: L != null && T > L }, { t: 'At the exit', v: C.T(t.T[t.T.length - 1]), ...E }, { t: 'Limit of ' + C.matName(r.d.change.material), v: L == null ? 'none held' : C.T(L), ...M, low: true, f: 'ex.material' }]; }, warm);
  pageX('11.4', (m, r, J, E, M) => { const j = r.joint, c = ((r.d.structure || {}).checks || []).filter(k => k.status === 'FAIL' || k.status === 'fail'), s = (r.d.structure || {}).joint || {}, l = Object.values(s.bolt_load || {}); return [j ? { t: 'Bolts', v: bolts(j).length + ' on Ø' + mm(j.bolt_circle * 1e3), ...J, f: 'ex.nBolts' } : { t: 'Flange', v: 'not entered', ...J, bad: true }, l.length && { t: 'Most load on a bolt', v: Fn(Math.max(...l)), ...J, low: true }, { t: 'Shell', v: mm(r.th) + ' thick', ...M, f: 'ex.thick' }, { t: 'Checks that fail', v: String(c.length), ...E, low: true, bad: c.length > 0 }]; });
})(CAE);
