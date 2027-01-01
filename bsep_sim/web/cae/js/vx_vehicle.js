// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 10, Vehicle (see js/views.js). The vehicle, its engine bay and lower end, the flight with a play button, the tanks as they drain, the limits, the
   highest apogee and the landing points. The vehicle itself is not part of an engine design: it is the table of the page (A.fl, A.flEng), the same for a compared design.
   The engine drawn in the bay is the design's own, placed with its exit at the nozzle station of the vehicle. Drawings of the vehicle are in mm from the nose. */
(function (C) {
  const V = C.views, A = C.A, OX = '#3b7dd8', FU = '#c9702b', SKIN = '#e7eaf0', FIN = '#b9c0cc', G0 = 9.80665, nz = v => (v == null ? '' : v);
  const len = (v, dp) => kd('Lm', v, dp == null ? 2 : dp) + ' ' + ku('Lm'), mm = (v, dp) => C.mmT(v, dp == null ? 0 : dp), kg = (v, dp) => fmt(v, dp == null ? 1 : dp) + ' kg', F = v => C.forceT(v, 0), metres = v => fmt(v, 0) + ' m';
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), sum = l => l.reduce((a, x) => a + x, 0), lerp = (xs, ys, x) => C.interp(xs, ys, x);

  /* ================================================================ the vehicle and its results ================================================================ */
  const need = what => (!A.vehicleOn ? 'Switch the vehicle on with the button at the top to ' + what + '.' : !A.fl ? 'Loading the vehicle.' : !A.fl.cfg || !A.fl.cfg.body ? 'This vehicle file has no body.' : '');
  const noseR = (b, x) => {                                        // radius of the nose at x from the tip, both in m
    const L = b.nose_length, R = b.radius, u = clamp(x / L, 0, 1), k = b.nose_parameter;
    switch (b.nose_shape) {
      case 'cone': return R * u;
      case 'ellipsoid': return R * Math.sqrt(1 - (1 - u) * (1 - u));
      case 'power': return R * Math.pow(u, k == null ? 0.5 : k);
      case 'parabolic': { const p = k == null ? 1 : k; return R * (2 * u - p * u * u) / (2 - p); }
      case 'haack': { const t = Math.acos(1 - 2 * u), s = Math.sin(t); return R / Math.sqrt(Math.PI) * Math.sqrt(Math.max(0, t - Math.sin(2 * t) / 2 + (k || 0) * s * s * s)); }
      default: { const rho = (R * R + L * L) / (2 * R); return Math.sqrt(rho * rho - (L - u * L) * (L - u * L)) + R - rho; }
    }
  };
  /* everything of the airframe in mm: outline [[x, r]], fins, tanks, nozzle station. d: a flight of it, whose sized tanks count */
  const shape = d => {
    const c = A.fl.cfg, b = c.body, M = 1000, out = [];
    for (let i = 0; i <= 40; i++) { const x = b.nose_length * i / 40; out.push([x * M, noseR(b, x) * M]); }
    let x = b.nose_length, r = b.radius; const joints = [x * M]; if (b.body_length) { x += b.body_length; out.push([x * M, r * M]); }
    const stages = [{ sections: b.sections || [], fins: [].concat(c.fins || [], c.more_fins || []), st: c }].concat((c.boosters || []).map(s => ({ sections: s.sections, fins: s.fins || [], st: s })));
    const fins = [], tanks = [];
    stages.forEach((s, i) => {
      for (const q of s.sections) { x += q.length; r = q.radius; out.push([x * M, r * M]); }
      joints.push(x * M);
      for (const f of s.fins) { const te = x - (f.root_te_from_tail || 0), le = te - f.root_chord, rr = atR(out, le * M) / M; fins.push({ n: f.n, t: f.thickness * M, span: f.semispan * M, root: f.root_chord * M, pts: [[le * M, rr * M], [(le + f.sweep_x) * M, (rr + f.semispan) * M], [(le + f.sweep_x + f.tip_chord) * M, (rr + f.semispan) * M], [te * M, rr * M]] }); }
      for (const [k, n, name, col] of [['ox', 'ox_tank', 'Oxidiser', OX], ['fuel', 'fuel_tank', 'Fuel', FU]]) {
        const t = s.st[n], got = !i && d && d.tanks && d.tanks[k]; if (!t) continue; const L = got ? got.length : t.length;
        tanks.push({ k, n, i, name, col, x0: (t.x_outlet - L) * M, x1: t.x_outlet * M, L: L * M, r: t.radius * M, rho: t.density, load: got ? got.mass : null });
      }
    });
    const L = x * M, rb = Math.max(...out.map(p => p[1])), rm = Math.max(rb, ...fins.map(f => f.pts[1][1]));
    return { c, out, fins, tanks, joints, L, R: b.radius * M, rb, rm, noz: c.engine.nozzle_station * M, r: x_ => atR(out, x_) };
  };
  const atR = (out, x) => lerp(out.map(p => p[0]), out.map(p => p[1]), x);

  /* the engine of the design in the vehicle: x from the nose in mm of the station xe of the engine, and its outer radius there */
  const engineIn = (m, S) => {
    const off = S.noz - m.xmax, top = x => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT, xs = [m.xmin].concat(m.cx.filter((x, i) => !(i % 12) && x > m.xmin && x < m.xmax), [m.xt, m.xmax]).sort((a, b) => a - b);
    let wide = xs[0]; xs.forEach(x => { if (top(x) > top(wide)) wide = x; });
    return { off, x0: m.xmin + off, x1: m.xmax + off, xs, top, wide: wide + off, rw: top(wide), L: m.xmax - m.xmin, re: m.rAt(m.xmax) };
  };
  /* the engine cut along the axis, at Y = s * r */
  const drawEngine = (d, m, E, o) => {
    o = o || {}; const at = (f, s) => E.xs.map(x => [x + E.off, s * f(x)]);
    for (const s of [1, -1]) d.path(at(E.top, s).concat(at(m.rAt, s).reverse()), { fill: d.hatch(V.COL.liner, s < 0), c: 'none', f: o.f });
    for (const s of [1, -1]) { d.path(at(E.top, s), { c: 'ink', w: 0.9 }); d.path(at(m.rAt, s), { c: 'ink', w: 1.2 }); }
    d.path([[E.x0, E.top(m.xmin)], [E.x0, -E.top(m.xmin)]], { c: 'ink', w: 1.6 });
  };
  /* a round mark. One that the compared design has at the same place adds no second outline */
  const ring = (d, x, y, r, o) => { const k = [d.X(x), d.Y(y), r * d.s].map(Math.round).join(); d.had = d.had || {}; if (!d.other) d.had[k] = 1; else if (d.had[k]) return d; return d.circle(x, y, r, o); };
  /* centre of gravity and of pressure on a vehicle lying along the axis */
  const cgMark = (d, x, y, f) => { if (d.other) return ring(d, x, y, 7 / d.s, { c: 'ink' }); const px = d.X(x), py = d.Y(y); d.had = d.had || {}; d.had[[px, py, 7].map(Math.round).join()] = 1; d.raw('<circle cx="' + px.toFixed(1) + '" cy="' + py.toFixed(1) + '" r="7" fill="#fff" stroke="#10151d" stroke-width="1.4"/><path d="M' + px.toFixed(1) + ' ' + py.toFixed(1) + 'v-7a7 7 0 0 1 7 7zM' + px.toFixed(1) + ' ' + py.toFixed(1) + 'v7a7 7 0 0 1 -7 -7z" fill="#10151d"/>', f); };
  const cpMark = (d, x, y) => { ring(d, x, y, 7 / d.s, { c: 'bad', w: 2.2 }); ring(d, x, y, 2 / d.s, { c: 'bad', fill: 'var(--crit)' }); };
  const body = (d, S, o) => {
    o = o || {}; const up = S.out, both = up.concat(up.slice().reverse().map(p => [p[0], -p[1]]));
    S.fins.forEach(f => { for (const s of [1, -1]) d.path(f.pts.map(p => [p[0], s * p[1]]), { fill: FIN, c: 'none' }); });
    d.path(both, { fill: o.fill || SKIN, c: 'none' }); d.path(both, { close: true, c: 'ink', w: 1.2 });
    S.fins.forEach(f => { for (const s of [1, -1]) d.path(f.pts.map(p => [p[0], s * p[1]]), { c: 'ink', w: 1 }); });
    S.joints.forEach(x => d.path([[x, S.r(x)], [x, -S.r(x)]], { c: 'line', w: 0.8 }));
  };
  const tankBox = (d, t, fill) => {                                 // fill 0 to 1: the propellant lies against the outlet
    const f = 'fl:' + (t.i ? 'boosters.' + (t.i - 1) + '.' : '') + t.n + '.length', box = (a, b) => [[a, t.r], [b, t.r], [b, -t.r], [a, -t.r]];
    d.path(box(t.x0, t.x1), { fill: '#fff', c: 'none', f }); if (fill > 0) d.path(box(t.x1 - t.L * Math.min(1, fill), t.x1), { fill: t.col, c: 'none', op: 0.75, f }); d.path(box(t.x0, t.x1), { close: true, c: t.col, w: 1.6 });
  };

  /* the flight of the page, as its own cards read it. In the design modes of the thrust it belongs to the design, so the compared design gets its own */
  const params = () => {
    const E = A.flEng, p = { flight: clone(A.fl.cfg) };
    if (E.mode !== 'table') { p.thrust = { mode: E.mode }; if (E.mode === 'schedule') p.thrust.rows = E.rows.split(/\n/).filter(x => x.trim()).map(x => x.split(/[,;\t ]+/).filter(Boolean).map(Number)); else p.thrust.burn = +E.burn; if (E.size) p.thrust.ullage = E.ullage / 100; }
    return p;
  };
  const task = (m, id, extra, ran, tag, label) => {
    const p = Object.assign(params(), extra), table = A.flEng.mode === 'table';
    if (table) { const t = A.tk[id]; return !t ? null : ran === tag(JSON.stringify([params(), 0])) ? t : { old: true }; }
    if (m === C.model) return m.task(id, id, p);
    const mine = C.model.task(id, id, p); return !mine || mine.old ? mine : m.task(id, id, p, mine.d ? { run: true, label } : undefined);      /* the compared one is flown only beside a flight of the open one */
  };
  const flight = m => task(m, 'flight', {}, A.flRan, k => k, 'Flight of the compared design');
  /* { d } or { say } */
  const flown = (m, what) => {
    const n = need(what); if (n) return { say: n }; const t = flight(m);
    return !t || t.old ? { say: (t ? 'The inputs changed after the last flight. ' : '') + 'Fly the vehicle with the button at the top to ' + what + '.' } : t.busy ? { say: 'Calculating the flight' } : t.err ? { say: 'No flight: ' + t.err } : t.d ? { d: t.d } : { say: 'No flight result.' };
  };
  const lift = (S, d) => (d && C.liftoffPoints ? C.liftoffPoints(S.c, d) : null);
  const dryCg = S => { const l = S.c.dry || [], m = sum(l.map(x => x.mass)); return { m, x: m ? sum(l.map(x => x.mass * x.x_cg)) / m * 1000 : null }; };

  /* ================================================================ labels in a column ================================================================ */
  /* items: { at: [x, y] in the drawing, t: [lines], c, f }. They stand at px colX, in the order of their points, with a leader each */
  const column = (d, colX, items, o) => {
    o = o || {}; const l = items.filter(Boolean).map(i => Object.assign({ px: d.X(i.at[0]), py: d.Y(i.at[1]), h: 15 * i.t.length + 7 }, i)).sort((a, b) => a.py - b.py), lo = o.top || 14, hi = d.H - (o.bottom || 6);
    let y = lo; l.forEach(i => { i.y = Math.max(y, i.py - 4); y = i.y + i.h; }); let end = hi; for (let k = l.length - 1; k >= 0; k--) { l[k].y = Math.max(lo, Math.min(l[k].y, end - l[k].h + 12)); end = l[k].y - 5; }
    l.forEach(i => {
      d.raw('<path d="M' + i.px.toFixed(1) + ' ' + i.py.toFixed(1) + 'L' + (colX - 12) + ' ' + (i.y - 4).toFixed(1) + 'H' + (colX - 3) + '" fill="none" stroke="currentColor" stroke-width="1" opacity=".6"/><circle cx="' + i.px.toFixed(1) + '" cy="' + i.py.toFixed(1) + '" r="2" fill="currentColor"/>', i.f);
      i.t.forEach((t, j) => d.textPx(colX, i.y + 15 * j, d.both(t, i.f), { a: 'start', b: !j, c: i.c, f: i.f }));
    });
  };

  /* ================================================================ 10.1 Vehicle ================================================================ */
  const vehicle = {
    id: 'veh', title: 'The vehicle', sub: () => 'side view', h: 310, wide: true,
    draw(d, m) {
      const n = need('draw it'); if (n) return n; const fl = flight(m), got = fl && fl.d, S = shape(got), E = engineIn(m, S), narrow = d.W < 620, lo = lift(S, got), dry = dryCg(S);
      d.frame(0, -S.rm, S.L, S.rm, { pad: [narrow ? 16 : 58, narrow ? 12 : 74, narrow ? 128 : 86, 12] }); body(d, S); S.tanks.forEach(t => tankBox(d, t, t.load == null ? 1 : t.load / (t.rho * Math.PI * (t.r / 1000) ** 2 * t.L / 1000))); drawEngine(d, m, E, { f: 'fl:engine.nozzle_station' }); d.axis();
      const top = S.rm;
      if (!narrow) S.tanks.forEach(t => d.dim([t.x0, top], [t.x1, top], 12, t.name + ' ' + len(t.L / 1000), { f: 'fl:' + (t.i ? 'boosters.' + (t.i - 1) + '.' : '') + t.n + '.length', along: 'x' }));
      if (!narrow) d.dim([0, top], [S.c.body.nose_length * 1000, top], 12, ('Nose ') + len(S.c.body.nose_length), { f: 'fl:body.nose_length', along: 'x' });
      d.dim([0, -top], [S.L, -top], narrow ? -64 : -54, 'Length ' + len(S.L / 1000), { f: 'fl:body.body_length', along: 'x' });
      if (!narrow) {
        const x = S.L; d.dim([x, -S.rm], [x, S.rm], -16, 'Ø' + len(2 * S.rm / 1000), { f: 'fl:fins.semispan', side: 1 });
      }
      if (!narrow) d.dim([S.c.body.nose_length * 1000, -S.R], [S.c.body.nose_length * 1000, S.R], -0.01, 'Ø' + mm(2 * S.R, 1), { f: 'fl:body.radius', side: 1 });
      const cg = lo ? lo.cg * 1000 : dry.x;
      if (cg != null) { cgMark(d, cg, 0, 'fl:dry.0.x_cg'); d.note(cg, -6 / d.s, -10, narrow ? 44 : 38, 'Centre of gravity' + (lo ? '' : ', dry,') + ' ' + len(cg / 1000), { f: 'fl:dry.0.x_cg' }); }
      const foot = l => (narrow ? l : [l.join(', ')]).forEach((t, i, a) => d.textPx(d.W / 2, d.H - 5 - 15 * (a.length - 1 - i), d.both(t), { c: 'soft', f: 'sum' + i }));
      if (lo) { cpMark(d, lo.cp * 1000, 0); d.note(lo.cp * 1000, -7 / d.s, 14, narrow ? 24 : 38, 'Centre of pressure ' + len(lo.cp), { c: 'bad', f: 'cp' }); foot(['Lift-off ' + kg(got.summary.liftoff_mass) + ', dry ' + kg(dry.m), 'static margin ' + fmt(got.summary.static_margin_0, 1) + ' calibres']); }
      else foot(['Dry ' + kg(dry.m)].concat(got ? [] : ['fly it for the centre of pressure']));
    }
  };

  const bay = {
    id: 'vehbay', title: 'Engine bay', sub: () => 'cut along the axis', h: 340,
    draw(d, m) {
      const n = need('see the engine in it'); if (n) return n; const fl = flight(m), S = shape(fl && fl.d), E = engineIn(m, S), above = S.tanks.filter(t => !t.i && t.x1 <= E.x0 + E.L).sort((a, b) => b.x1 - a.x1)[0];
      const x0 = Math.min(E.x0 - 90, above ? above.x1 - 110 : E.x0 - 90), x1 = Math.max(S.noz, S.r(S.noz) ? S.noz : E.x1) + 15, R = S.r(E.wide) || S.R, Y = R + 12;
      d.frame(x0, -Y, x1, Y, { pad: [52, 14, 58, 14], clip: true }); const skin = S.out.filter(p => p[0] > x0 && p[0] < Math.min(x1, S.L)), line = [[x0, S.r(x0)]].concat(skin, [[Math.min(x1, S.L), S.r(Math.min(x1, S.L))]]);
      for (const s of [1, -1]) d.path(line.map(p => [p[0], s * p[1]]), { c: 'ink', w: 2.4, f: 'fl:body.radius' });
      S.tanks.filter(t => t.x1 > x0 && !t.i).forEach(t => tankBox(d, Object.assign({}, t, { x0: Math.max(x0, t.x0), L: t.x1 - Math.max(x0, t.x0) }), 1)); drawEngine(d, m, E); d.axis();
      if (above) { const gap = E.x0 - above.x1; if (gap > 0) d.dim([above.x1, R], [E.x0, R], 14, mm(gap) + ' free', { along: 'x' }); d.text(above.x1 - 55, -above.r * 0.55, above.name + ' tank', { b: true }); }
      d.dim([E.x0, -R], [E.x1, -R], -14, 'Chamber and nozzle ' + mm(E.L), { along: 'x' });
      const cl = S.r(E.wide) - E.rw; d.dim([E.wide, E.rw], [E.wide, S.r(E.wide)], -0.01, mm(cl, 1) + (cl < 0 ? ' TOO WIDE' : ''), { side: -1, pos: 0.4 });
      d.dim([E.x1, -E.re], [E.x1, E.re], -0.01, 'Ø' + mm(2 * E.re, 1), { f: 'eps', side: -1, pos: 0.5 });
      const ae = S.c.engine.exit_area, own = Math.PI * E.re * E.re / 1e6, off = Math.abs(ae - own) > 0.02 * own;
      const ex = ['Exit at ' + len(S.noz / 1000) + ' from the nose'].concat(off ? ['The vehicle table has an exit of Ø' + mm(2000 * Math.sqrt(ae / Math.PI), 1)] : []);
      (d.W < 520 ? ex : [ex.join('. ')]).forEach((t, i, a) => d.textPx(d.W / 2, d.H - 22 - 15 * (a.length - 1 - i), d.both(t, 'fl:engine.exit_area'), { c: off ? 'bad' : 'soft', f: 'fl:engine.exit_area' }));
      d.textPx(d.W / 2, d.H - 6, (d.W < 420 ? 'No injector head, lines or mount' : 'Engine of this design. Injector head, lines and mount are not drawn'), { c: 'soft' });
    }
  };

  /* ---- the lower end in 3-D, in the axes of the engine ---- */
  const BLUE = [0.23, 0.49, 0.85], ORANGE = [0.79, 0.44, 0.17];
  const lowerEnd = (m, S, E, x0, cut) => {
    const T = V.solid, out = [], sh = x => x - E.off, end = S.L, skin = [[x0, S.r(x0)]].concat(S.out.filter(p => p[0] > x0), [[end, S.r(end)]]), half = { from: cut + 90, to: cut + 270, n: 72 };
    out.push(Object.assign({ id: 'skin', fin: ['#c3c9d4', 0.55, 0, 0, 0] }, T.turn(skin.map(p => [sh(p[0]), p[1]]).concat(skin.slice().reverse().map(p => [sh(p[0]), p[1] - 2])), half)));
    S.tanks.filter(t => t.x1 > x0 && !t.i).forEach(t => { const a = Math.max(x0, t.x0); out.push(Object.assign({ id: 'tank' + t.k, paint: t.k === 'ox' ? BLUE : ORANGE }, T.turn([[sh(a), 0], [sh(t.x1), 0], [sh(t.x1), t.r], [sh(a), t.r]], half))); });
    S.fins.forEach((f, i) => { const y0 = f.pts[0][1] - 2; for (let k = 0; k < f.n; k++) { const a = (cut + 180 + 360 * k / f.n) * Math.PI / 180; if (Math.cos((a * 180 / Math.PI - cut - 180) * Math.PI / 180) < -0.01) continue; const dir = [0, Math.cos(a), Math.sin(a)], nrm = [0, -Math.sin(a), Math.cos(a)], p = f.pts.map((q, j) => [sh(q[0]), j === 0 || j === 3 ? y0 : q[1]]); out.push(Object.assign({ id: 'fin' + i + '-' + k, fin: ['#9aa3b2', 0.5, 0, 0, 0] }, slab(p, dir, nrm, Math.max(3, f.t)))); } });
    out.forEach(o => { o.key = [x0, E.off, S.L, S.R, S.rm, cut, o.P.length, o.P[0], o.P[1], o.P[2]].join(); });
    return out;
  };
  /* a plate: outline [[x, h]] in the plane of the axis and dir, t thick along nrm */
  const slab = (pts, dir, nrm, t) => {
    const P = [], N = [], at = (p, s) => [p[0] + nrm[0] * s * t / 2, dir[1] * p[1] + nrm[1] * s * t / 2, dir[2] * p[1] + nrm[2] * s * t / 2], tri = (a, b, c, n) => { for (const v of [a, b, c]) { P.push(...v); N.push(...n); } };
    for (const T of V.solid.ears(pts)) for (const s of [1, -1]) { const v = T.map(j => at(pts[j], s)); if (s < 0) v.reverse(); tri(v[0], v[1], v[2], nrm.map(c => c * s)); }
    pts.forEach((p, i) => { const q = pts[(i + 1) % pts.length], dx = q[0] - p[0], dh = q[1] - p[1], l = Math.hypot(dx, dh) || 1, n = [-dh / l, dir[1] * dx / l, dir[2] * dx / l]; tri(at(p, 1), at(q, 1), at(q, -1), n); tri(at(p, 1), at(q, -1), at(p, -1), n); });
    return { P, N };
  };
  const lowFrom = (S, E, whole) => { const t = S.tanks.filter(k => !k.i); return t.length ? (whole ? Math.min(...t.map(k => k.x0)) - 60 : Math.max(...t.map(k => k.x1)) - 220) : E.x0 - 300; };
  const cut3 = (id, whole) => ({
    id, title: whole ? 'Tanks and engine, cut open' : 'Lower end, cut open', sub: () => '3-D, drag to turn', h: 340, wide: whole,
    cad: m => {
      const n = need('see it cut open'); if (n) return n; const fl = flight(m), S = shape(fl && fl.d), E = engineIn(m, S), top = S.tanks.filter(t => !t.i);
      const x0 = lowFrom(S, E, whole), mid = (x0 + S.L) / 2 - E.off;
      return { look: [18, 18], flat: true, at: [mid, 0, 0], span: 2.5 * S.rm, wide: (S.L - x0) * 1.12, cut: 90, hide: ['inj'], solids: () => lowerEnd(m, S, E, x0, 90) };
    },
    draw(d, m) {
      const fl = flight(m), S = shape(fl && fl.d), E = engineIn(m, S), x0 = lowFrom(S, E, whole), top = S.tanks.filter(t => !t.i && t.x1 > x0);
      top.forEach(t => { const x = whole ? (t.x0 + t.x1) / 2 : t.x1 - 90; d.note(...d.at([x - E.off, t.r * 0.6, 0]), 0, -(d.at([0, 0, 0])[1] > 100 ? 66 : 40), t.name + ' tank', { f: 'fl:' + t.n + '.radius' }); });
      d.note(...d.at([m.xt, -m.rt, 0]), 0, 74, 'Engine of this design', {});
      if (S.fins.length) { const f = S.fins[0], p = f.pts; d.note(...d.at([(p[1][0] + p[2][0]) / 2 - E.off, 0, -p[1][1] * 0.9]), -40, -40, S.fins[0].n + ' fins', { f: 'fl:fins.n' }); }
    }
  });

  /* ================================================================ 10.2 Flight ================================================================ */
  let now = 0;
  const timeEnd = d => (d.descent ? d.descent.t[d.descent.t.length - 1] : d.t[d.t.length - 1]);
  const moment = (d, t) => {
    const up = d.t[d.t.length - 1], down = d.descent && t > up, g = k => lerp(d.t, d[k], Math.max(t, d.t[0]));
    if (down) { const e = d.descent; return { t, down, alt: lerp(e.t, e.altitude, t), x: lerp(e.t, e.downrange, t), rate: lerp(e.t, e.rate, t), mass: d.mass[d.mass.length - 1], thrust: 0 }; }
    const a = [0].concat(d.t); return { t, alt: lerp(a, [0].concat(d.altitude), t), x: lerp(a, [0].concat(d.downrange), t), mach: t <= 0 ? 0 : g('mach'), q: t <= 0 ? 0 : g('q'), mass: t <= 0 ? d.summary.liftoff_mass : g('mass'), thrust: g('thrust'), acc: g('acceleration'), margin: t <= 0 ? d.summary.static_margin_0 : g('margin') };
  };
  /* what is left in each tank at a moment, the centres of gravity and pressure there, mm from the nose */
  const state = (S, d, p) => {
    const e = S.c.engine, h = d.history, share = h && h.m_ox + h.m_fuel > 0 ? h.m_ox / (h.m_ox + h.m_fuel) : e.history ? null : e.of / (1 + e.of), used = d.summary.liftoff_mass - p.mass, left = {};
    for (const t of S.tanks) if (!t.i && t.load != null && share != null) left[t.k] = Math.max(0, t.load - used * (t.k === 'ox' ? share : 1 - share));
    let cg = null; const lo = lift(S, d);
    if (lo && left.ox != null && left.fuel != null) { const l = (S.c.dry || []).map(x => [x.mass, x.x_cg * 1000]); S.tanks.forEach(t => l.push([left[t.k], t.x1 - left[t.k] / (t.rho * Math.PI * (t.r / 1000) ** 2) * 500])); cg = sum(l.map(x => x[0] * x[1])) / sum(l.map(x => x[0])); }
    return { left, cg, cp: cg != null && isNum(p.margin) ? cg + p.margin * 2 * S.R : null };
  };
  const EV = n => n.charAt(0).toUpperCase() + n.slice(1);
  const play = { range: m => { const f = flown(m, ''); return f.d ? [0, timeEnd(f.d)] : null; }, get: () => now, set: v => { now = v; if (C.vehPaint) C.vehPaint(); }, s: 12 };
  C.vehNow = () => now;
  const path = {
    id: 'vehpath', title: 'The flight', sub: () => 'height and distance at one scale, descent dashed', h: 500, noScale: true, play,
    draw(d, m) {
      const f = flown(m, 'see the flight'); if (f.say) return f.say; const r = f.d, s = r.summary, T = timeEnd(r), t = clamp(now, 0, T), pad = [30, 14, 74, 60];
      const land = r.descent ? r.descent.downrange[r.descent.downrange.length - 1] : 0, xm = Math.max(1, land, ...r.downrange), ym = Math.max(1, ...r.altitude) * 1.04, wide = (d.W - pad[1] - pad[3]) / (d.H - pad[0] - pad[2]);
      const span = Math.max(xm * 1.05, ym * wide), x0 = -Math.min(span - xm * 1.05, span * 0.08); d.frame(x0, 0, x0 + span, Math.max(ym, span / wide), { pad });
      d.ticks({ x: 'distance from the pad, m', y: 'height, m', nx: d.W < 500 ? 4 : 6, ny: 5, fx: v => (v < 0 ? '' : fmt(v, 0)), fy: v => fmt(v, 0) });
      const asc = [[0, 0]].concat(r.t.map((_, i) => [r.downrange[i], r.altitude[i]])); d.path(asc, { c: 'mod', w: 2.4 });
      if (r.descent) d.path(r.descent.t.map((_, i) => [r.descent.downrange[i], r.descent.altitude[i]]), { c: 'soft', w: 1.6, dash: '6 4' });
      const at = e => { const p = moment(r, e.t); return [e.name === 'landing' ? land : p.x, e.altitude]; };
      const ev = r.events.filter(e => !(e.name === 'rail exit')), rail = r.events.find(e => e.name === 'rail exit');
      ev.forEach(e => ring(d, ...at(e), 3.5 / d.s, { c: 'ink', fill: '#ffd54a' }));
      const colX = clamp(d.X(xm) + 28, d.W * 0.4, d.W - 172);
      column(d, colX, ev.map(e => ({ at: at(e), t: [EV(e.name) + ', ' + fmt(e.t, 1) + ' s', e.name === 'landing' ? metres(s.landing_distance_m) + ' out at ' + fmt(e.speed, 0) + ' m/s' : metres(e.altitude) + ', ' + fmt(e.speed, 0) + ' m/s'] })).concat(rail ? [{ at: at(rail), t: ['Off the rail, ' + fmt(rail.t, 2) + ' s', fmt(rail.speed, 1) + ' m/s'], f: 'fl:launch.rail_length' }] : []), { top: 30, bottom: pad[2] });
      /* the vehicle where it is now, drawn along the path, and the time line under the chart */
      const p = moment(r, t), q = moment(r, Math.min(T, t + 0.3)), o = moment(r, Math.max(0, t - 0.3)); let ang = t < r.t[0] + 0.05 ? (r && A.fl.cfg.launch.elevation_deg) * Math.PI / 180 : Math.atan2(q.alt - o.alt, q.x - o.x);
      const u = [Math.cos(ang), Math.sin(ang)], P = (a, b) => [p.x + (a * u[0] - b * u[1]) / d.s, p.alt + (a * u[1] + b * u[0]) / d.s];
      if (p.thrust > 0) d.path([P(-11, 3), P(-24, 0), P(-11, -3)], { fill: '#f59e0b', c: 'none' });
      d.path([P(13, 0), P(5, 4), P(-7, 4), P(-11, 8), P(-11, -8), P(-7, -4), P(5, -4)], { fill: '#10151d', c: 'none' });
      const y = -50 / d.s, X = tt => x0 + span * (0.02 + 0.96 * tt / T); d.path([[X(0), y], [X(T), y]], { c: 'line', w: 4, same: true }); d.path([[X(0), y], [X(t), y]], { c: 'mod', w: 4, same: true });
      d.textPx(d.X(x0 + span / 2), d.H - 5, 't ' + fmt(t, 1) + ' s, ' + metres(p.alt) + ' high' + (p.down ? ', falling at ' + fmt(p.rate, 0) + ' m/s' : p.mach != null ? ', Mach ' + fmt(p.mach, 2) : ''), {});
      d.drag(X(t), y, { axis: 'x', on: v => { now = clamp(((v - x0) / span - 0.02) / 0.96, 0, 1) * T; if (C.vehPaint) C.vehPaint(); V.draw(); } });
    }
  };
  const forces = {
    id: 'vehnow', title: 'The vehicle at this moment', sub: () => 'arrows to one force scale', h: 500, noScale: true, play,
    draw(d, m) {
      const f = flown(m, 'see the forces on it'); if (f.say) return f.say; const r = f.d, S = shape(r), p = moment(r, clamp(now, 0, timeEnd(r))), st = state(S, r, p), E = engineIn(m, S);
      const narrow = d.W < 420, left = narrow ? 24 : 40, vw = Math.min(190, d.W * (narrow ? 0.34 : 0.4)); d.frame(-S.rm, 0, S.rm, S.L, { pad: [16, d.W - vw - left, 118, left] }); const P = (x, y) => [y, S.L - x];                     /* upright, nose up */
      const poly = (l, o) => d.path(l.map(q => P(...q)), o), body_ = S.out.concat(S.out.slice().reverse().map(q => [q[0], -q[1]]));
      S.fins.forEach(fn => { for (const s of [1, -1]) poly(fn.pts.map(q => [q[0], s * q[1]]), { fill: FIN, c: 'none' }); }); poly(body_, { fill: SKIN, c: 'none' }); poly(body_, { close: true, c: 'ink' });
      S.tanks.forEach(t => { const cap = t.rho * Math.PI * (t.r / 1000) ** 2 * t.L / 1000, got = !t.i && st.left[t.k], fill = got === false || got == null ? 0 : got / cap; poly([[t.x0, t.r], [t.x1, t.r], [t.x1, -t.r], [t.x0, -t.r]], { fill: '#fff', c: 'none' }); if (fill > 0) poly([[t.x1 - t.L * fill, t.r], [t.x1, t.r], [t.x1, -t.r], [t.x1 - t.L * fill, -t.r]], { fill: t.col, c: 'none' }); poly([[t.x0, t.r], [t.x1, t.r], [t.x1, -t.r], [t.x0, -t.r]], { close: true, c: t.col, w: 1.4 }); });
      for (const s of [1, -1]) poly(E.xs.map(x => [x + E.off, s * E.top(x)]), { c: 'ink', w: 1 });
      const big = Math.max(...r.thrust, r.summary.liftoff_mass * G0), arrow = (px, py, l, col, key) => { if (!(Math.abs(l) > 3)) return; const dir = Math.sign(l), tip = py + l; d.raw('<path d="M' + px.toFixed(1) + ' ' + py.toFixed(1) + 'V' + (tip - 9 * dir).toFixed(1) + '" stroke="' + col + '" stroke-width="3.5" fill="none"/><path d="M' + px.toFixed(1) + ' ' + tip.toFixed(1) + 'l-6 ' + (-10 * dir) + 'h12z" fill="' + col + '"/>', key); };
      if (p.thrust > 0) { const y = d.Y(0), a = d.X(0); d.raw('<path d="M' + (a - 5).toFixed(1) + ' ' + y + 'Q' + a.toFixed(1) + ' ' + (y + 46) + ' ' + (a + 5).toFixed(1) + ' ' + y + 'Z" fill="#f59e0b" opacity=".85"/>'); }
      const W = p.mass * G0, lT = 88 * p.thrust / big, lW = 88 * W / big, cgy = st.cg != null ? d.Y(S.L - st.cg) : d.Y(S.L / 2);
      arrow(d.X(-S.rm) - 16, d.Y(0) + 6 + lT, -lT, '#d97706', 'fl:engine.thrust_sl'); arrow(d.X(S.rm) + 14, cgy, lW, '#475569', 'fl:dry.0.mass');
      if (p.thrust > 0) d.textPx(d.X(-S.rm) - 16, d.Y(0) + 24 + lT, 'Thrust', { sz: 11 }); d.textPx(d.X(S.rm) + 14, cgy + Math.max(lW, 6) + 15, 'Weight', { sz: 11 });
      if (st.cg != null) { cgMark(d, 0, S.L - st.cg, 'fl:dry.0.x_cg'); if (st.cp != null) cpMark(d, 0, S.L - st.cp); }
      if (p.t <= r.t[0] && S.c.launch.rail_length > 0) { const x = d.X(-S.R) - 5; d.raw('<path d="M' + x.toFixed(1) + ' ' + (d.Y(0) + 8).toFixed(1) + 'V4" stroke="var(--ink2)" stroke-width="3" stroke-dasharray="10 3" fill="none"/>', 'fl:launch.rail_length'); }
      const tx = vw + (narrow ? 32 : 36), rows = [['Time', fmt(p.t, 1) + ' s'], ['Height', metres(p.alt)], ['Thrust', F(p.thrust), 'fl:engine.thrust_sl'], ['Weight at 1 g', F(W), 'fl:dry.0.mass'], ['Thrust over weight', p.thrust > 0 ? fmt(p.thrust / W, 1) : 'motor off'], ['Mass', kg(p.mass)]];
      S.tanks.forEach(t => { if (!t.i && st.left[t.k] != null) rows.push([t.name + ' left', kg(st.left[t.k]), 'fl:' + t.n + '.length']); });
      if (p.mach != null) rows.push(['Mach number', fmt(p.mach, 2)], ['Dynamic pressure', fmt(p.q / 1e3, 0) + ' kPa']);
      if (st.cg != null) rows.push(['Centre of gravity', len(st.cg / 1000)]); if (st.cp != null) rows.push(['Centre of pressure', len(st.cp / 1000)]); if (isNum(p.margin)) rows.push(['Static margin', fmt(p.margin, 1) + ' cal']);
      if (p.down) rows.push(['Falling at', fmt(p.rate, 0) + ' m/s']); else if (p.t <= r.t[0]) rows.push(['Rail', len(S.c.launch.rail_length), 'fl:launch.rail_length']);
      rows.forEach((q, i) => { d.textPx(tx, 24 + 24 * i, q[0], { a: 'start', c: 'soft', f: q[2] }); d.textPx(d.W - 10, 24 + 24 * i, d.both(q[1], q[2]), { a: 'end', b: true, f: q[2] }); });
    }
  };

  /* ================================================================ 10.3 Engine and tanks ================================================================ */
  let burnT = 0;
  const burnEnd = r => { const i = r.thrust.map(v => v > 0).lastIndexOf(true); return i < 0 ? 0 : r.t[Math.min(r.t.length - 1, i + 1)]; };
  const section = {
    id: 'vehsec', title: 'Tanks and engine in the body', sub: m => 'cut along the axis' + (A.flEng.mode === 'table' ? '' : ', split held at the whole-burn O/F'), h: 320, wide: true,
    play: { range: m => { const f = flown(m, ''); return f.d ? [0, burnEnd(f.d)] : null; }, get: () => burnT, set: v => { burnT = v; }, s: 8 },
    draw(d, m) {
      const n = need('see the engine and tanks'); if (n) return n; const fl = flight(m), got = fl && fl.d, S = shape(got), E = engineIn(m, S), tk = S.tanks.filter(t => !t.i).sort((a, b) => a.x0 - b.x0), narrow = d.W < 620;
      const T = got ? burnEnd(got) : 0, t = clamp(burnT, 0, T), p = got && moment(got, t), st = got ? state(S, got, p) : { left: {} };
      const x0 = Math.min(E.x0, ...tk.map(k => k.x0)) - 90, x1 = Math.min(S.L, Math.max(E.x1, ...tk.map(k => k.x1))) + 10, R = S.R;
      d.frame(x0, -R, x1, R, { pad: [48, 12, 98, 12], clip: true }); const line = [[x0, S.r(x0)]].concat(S.out.filter(q => q[0] > x0 && q[0] < x1), [[x1, S.r(x1)]]);
      for (const s of [1, -1]) d.path(line.map(q => [q[0], s * q[1]]), { c: 'ink', w: 2.4, f: 'fl:body.radius' });
      const cap = k => k.rho * Math.PI * (k.r / 1000) ** 2 * k.L / 1000;
      tk.forEach(k => { const left = st.left[k.k]; tankBox(d, k, left == null ? (k.load == null ? 0 : k.load / cap(k)) : left / cap(k)); d.dim([k.x0, R], [k.x1, R], 16, (narrow ? '' : k.name + ' tank ') + len(k.L / 1000), { f: 'fl:' + k.n + '.length', along: 'x' }); });
      drawEngine(d, m, E); d.axis(); tk.forEach(k => { const left = st.left[k.k]; d.text((k.x0 + k.x1) / 2, -k.r * 0.55, left != null ? fmt(left, 1) + (narrow ? ' kg' : ' of ' + kg(k.load) + ', Ø' + mm(2 * k.r)) : 'Ø' + mm(2 * k.r), { f: 'fl:' + k.n + '.radius', b: true }); });
      const gaps = []; for (let i = 1; i < tk.length; i++) gaps.push([tk[i - 1].x1, tk[i].x0]); if (tk.length) gaps.push([tk[tk.length - 1].x1, E.x0]);
      gaps.forEach(([a, b]) => { const g = b - a; if (Math.abs(g) > (narrow ? 150 : 1)) d.dim([a, -R], [b, -R], -16, g > 0 ? mm(g) : 'OVERLAP ' + mm(-g), { along: 'x' }); });
      if (!narrow) d.dim([E.x0, R], [E.x1, R], 16, 'engine ' + mm(E.L), { along: 'x' });
      const cl = S.r(E.wide) - E.rw; d.textPx(d.W / 2, d.H - 40, d.both((narrow ? 'Engine clearance ' : 'Engine to the body radius ') + mm(cl, 1) + (tk.length ? (narrow ? ', tank ' : ', tank to body ') + mm(S.R - Math.max(...tk.map(k => k.r)), 1) : '')), { c: cl < 0 ? 'bad' : 'soft' });
      const ull = tk.filter(k => k.load != null).map(k => k.name.toLowerCase() + ' ' + fmt(Math.max(0, 100 * (1 - k.load / cap(k))), 0) + ' %');
      d.textPx(d.W / 2, d.H - 23, ull.length ? d.both('Ullage at lift-off: ' + ull.join(', '), 'fl:ox_tank.length') : 'Fly the vehicle to see the propellant load and how it drains', { c: 'soft', f: 'fl:ox_tank.length' });
      if (!got) return;
      const X = v => x0 + (x1 - x0) * (0.03 + 0.94 * v / (T || 1)), y = -R - 48 / d.s; d.path([[X(0), y], [X(T), y]], { c: 'line', w: 4, same: true }); d.path([[X(0), y], [X(t), y]], { c: 'mod', w: 4, same: true });
      d.textPx(d.W / 2, d.H - 6, 't ' + fmt(t, 1) + ' s of ' + fmt(T, 1) + ' s, thrust ' + F(p.thrust), {});
      d.drag(X(t), y, { axis: 'x', on: v => { burnT = clamp(((v - x0) / (x1 - x0) - 0.03) / 0.94, 0, 1) * T; V.draw(); } });
    }
  };

  /* ================================================================ 10.4 Limits ================================================================ */
  const lim = (r, name) => (r.checks || []).filter(c => c.name.startsWith(name));
  const word = { pass: 'pass', fail: 'FAIL', not_checked: 'NOT CHECKED' };
  const num = v => fmt(v, Number.isInteger(v) ? 0 : 1);
  /* the second line of a limit: what is allowed and whether it holds */
  const verdict = c => (!c ? 'no limit set' : c.status === 'not_checked' ? 'NOT CHECKED: ' + c.note : [c.min != null ? 'least ' + num(c.min) : '', c.max != null ? 'most ' + num(c.max) : ''].filter(Boolean).join(', ') + ': ' + word[c.status]);
  const margins = {
    id: 'vehsm', title: 'Static margin on the vehicle', sub: () => 'side view, distances behind the lift-off centre of gravity', h: 270, wide: true,
    draw(d, m) {
      const f = flown(m, 'see the static margin'); if (f.say) return f.say; const r = f.d, s = r.summary, S = shape(r), lo = lift(S, r); if (!lo) return 'Static margin at lift-off ' + fmt(s.static_margin_0, 2) + ' calibres. The centre of gravity is not worked out for this layout.';
      const D = 2 * S.R, cg = lo.cg * 1000, X = k => cg + k * D, c = S.c.checks || {}, mn = s.static_margin_min, mx = s.static_margin_max, narrow = d.W < 620;
      d.frame(0, -S.rm, S.L, S.rm, { pad: [34, 14, 110, 14] }); body(d, S); d.axis();
      const y0 = -S.rm - 14 / d.s, y1 = y0 - 20 / d.s, band = (a, b, ya, yb, o) => d.path([[a, ya], [b, ya], [b, yb], [a, yb]], o);
      const a = c.min_static_margin, z = c.max_static_margin, set = isNum(a) || isNum(z);
      if (set) { const p = Math.max(0, X(isNum(a) ? a : 0)), q = Math.min(S.L, X(isNum(z) ? z : (S.L - cg) / D)); if (q > p) { band(p, q, y0, y1, { fill: '#cfe8d4', c: 'none' }); d.textPx((d.X(p) + d.X(q)) / 2, d.Y(y1) + 28, 'Allowed: ' + (isNum(a) ? 'from ' + sig(a, 3) : '') + (isNum(z) ? ' to ' + sig(z, 3) : '') + ' cal', { c: 'soft', f: 'fl:checks.min_static_margin' }); } }
      else d.textPx(d.W / 2, d.Y(y1) + 28, 'No limit set on the static margin', { c: 'soft', f: 'fl:checks.min_static_margin' });
      if (isNum(mn) && isNum(mx)) { const bad = lim(r, 'Smallest static').concat(lim(r, 'Largest static')).some(k => k.status === 'fail'); band(X(mn), Math.max(X(mx), X(mn) + 3 / d.s), y0 - 5 / d.s, y1 + 5 / d.s, { fill: bad ? 'var(--crit)' : 'var(--mod)', c: 'none' });
        d.textPx(d.X(X((mn + mx) / 2)), d.Y(y1) + 14, d.both('To burnout: ' + fmt(mn, 1) + ' to ' + fmt(mx, 1) + ' cal', 'sm'), { b: true, c: bad ? 'bad' : 'ink' }); }
      cgMark(d, cg, 0, 'fl:dry.0.x_cg'); cpMark(d, lo.cp * 1000, 0); d.dim([cg, S.rm], [lo.cp * 1000, S.rm], 12, fmt(s.static_margin_0, 2) + ' cal at lift-off', { along: 'x' });
      d.note(cg, -6 / d.s, -14, 30, 'Centre of gravity'); d.note(lo.cp * 1000, 6 / d.s, narrow ? 12 : 30, narrow ? 36 : -20, 'Centre of pressure', { c: 'bad' });
      d.textPx(d.W / 2, d.H - 6, '1 calibre = one body diameter, ' + mm(D, 1), { c: 'soft', f: 'fl:body.radius' });
    }
  };
  const along = {
    id: 'vehlim', title: 'Limits along the flight', sub: () => 'a sketch of the path, each limit where it applies', h: 380, wide: true, noScale: true,
    draw(d, m) {
      const f = flown(m, 'check the limits'); if (f.say) return f.say; const r = f.d, s = r.summary, dn = r.descent, narrow = d.W < 620;
      const T = timeEnd(r), up = r.t[r.t.length - 1], xm = Math.max(1, ...r.downrange, ...(dn ? dn.downrange : [])), ym = Math.max(1, ...r.altitude), colW = narrow ? 188 : 340;
      d.frame(0, 0, xm, ym, { free: true, pad: [24, colW + 20, 28, 20] });
      d.path([[0, 0], [xm, 0]], { c: 'ink', w: 1.4 }); d.path([[0, 0]].concat(r.t.map((_, i) => [r.downrange[i], r.altitude[i]])), { c: 'mod', w: 2.4 }); if (dn) d.path(dn.t.map((_, i) => [dn.downrange[i], dn.altitude[i]]), { c: 'soft', w: 1.6, dash: '6 4' });
      const pt = t => { const p = moment(r, t); return [p.x, p.alt]; }, items = [];
      const item = (name, value, unit, dp, at, key, label) => { const rows = lim(r, name); const list = rows.length ? rows : [null]; list.forEach((c, i) => { if (i && !c) return; const v = c && c.value != null ? c.value : value; items.push({ at, f: key, c: c && c.status === 'fail' ? 'bad' : 'ink', t: [(label || name) + (v == null ? '' : ' ' + fmt(v, dp) + ' ' + unit), narrow && c && c.status === 'not_checked' ? 'NOT CHECKED' : verdict(c)] }); }); };
      const ia = r.acceleration.indexOf(Math.max(...r.acceleration)), iq = r.q.indexOf(Math.max(...r.q)), rail = r.events.find(e => e.name === 'rail exit');
      item('Speed leaving the rail', s.rail_exit_speed, 'm/s', 1, rail ? pt(rail.t) : [0, 0], 'fl:checks.min_rail_exit_speed', 'Off the rail');
      item('Largest acceleration', s.max_acceleration, 'm/s²', 0, pt(r.t[ia]), 'fl:checks.max_acceleration', 'Acceleration');
      const open = r.events.find(e => / opens$/.test(e.name));
      item('Descent rate', null, 'm/s', 1, open ? pt(open.t) : pt(Math.min(T, up + (T - up) * 0.2)), 'fl:checks.max_first_descent_rate', 'Descent');
      if (!lim(r, 'Descent rate').length && !(dn && dn.devices.length)) items[items.length - 1].t = ['Descent: no parachute', 'no limit set'];
      item('Landing speed', s.landing_speed, 'm/s', 0, dn ? [dn.downrange[dn.downrange.length - 1], 0] : [0, 0], 'fl:checks.max_landing_speed', 'Landing speed');
      item('Landing distance', s.landing_distance_m, 'm', 0, dn ? [dn.downrange[dn.downrange.length - 1] / 2, 0] : [0, 0], 'fl:checks.max_landing_distance', 'Distance');
      lim(r, 'Fin flutter').forEach(c => items.push({ at: pt(r.t[iq]), f: 'fl:fins.shear_modulus_psi', c: c.status === 'fail' ? 'bad' : 'ink', t: [narrow ? 'Fin flutter' : 'Fin flutter, ' + fmt(s.max_q_pa / 1e3, 0) + ' kPa at most', c.status === 'not_checked' && narrow ? 'NOT CHECKED' : c.status === 'pass' ? 'pass' : word[c.status] + ': ' + c.note] }));
      lim(r, 'Tank layout').forEach(c => items.push({ at: [0, 0], c: 'bad', t: ['Tank layout: FAIL', c.note] }));
      items.forEach(i => ring(d, i.at[0], i.at[1], 4 / d.s, { c: i.c === 'bad' ? 'bad' : 'ink', fill: i.c === 'bad' ? 'var(--crit)' : '#ffd54a' }));
      column(d, d.W - colW, items, { top: 16, bottom: 26 });
      d.textPx(d.X(0), d.H - 8, 'Apogee ' + metres(s.apogee_m) + ', no limit on it', { a: 'start', c: 'soft' });
    }
  };

  /* ================================================================ 10.5 Highest apogee ================================================================ */
  /* the search of the page, for the inputs on it. It is never run from here */
  const search = m => {
    const n = need('compare engines'); if (n) return { say: n }; const O = A.flOpt, p = { flight: clone(A.fl.cfg) }; if (!O.of) return { say: 'Press Find the engine at the top to see this design and the best one.' };
    for (const [k, name] of [['of', 'of'], ['pc', 'pc_bar'], ['eps', 'eps']]) if (O[k].on) p[name] = [parseFloat(O[k].lo), parseFloat(O[k].hi)]; const s = parseFloat(O.s); if (s > 0) p.sigma_over_rho = s;
    const t = m.task('flight_apogee', 'flight_apogee', p);
    return !t || t.old ? { say: m !== C.model ? 'The search was not run for this design.' : (t ? 'The inputs changed after the last search. ' : '') + 'Press Find the engine at the top to see this design and the best one.' } : t.busy ? { say: 'Calculating, about a minute' } : t.err ? { say: t.err } : !t.d ? { say: 'No search result.' } : !t.d.best ? { say: 'No engine in these ranges flies within the limits.' } : { d: t.d };
  };
  const best = {
    id: 'vehbest', title: 'This design and the best engine', sub: () => 'same airframe and tanks, filled for the engine', h: 380, wide: true, noScale: true,
    draw(d, m) {
      const f = search(m); if (f.say) return f.say; const r = f.d, now_ = r.now && !r.now.error ? r.now : null, b = r.best, dry = dryCg(shape()).m + (A.flOpt.s && parseFloat(A.flOpt.s) > 0 ? NaN : 0);
      const narrow = d.W < 520, two = [[narrow ? 'Yours' : 'This design', now_, 'var(--ink2)'], [narrow ? 'Best' : 'Best engine', b, 'var(--mod)']], ym = Math.max(b.apogee_m, now_ ? now_.apogee_m : 0), mm_ = Math.max(b.liftoff_mass_kg, now_ ? now_.liftoff_mass_kg : 0), half = d.W / 2, top = 66, base = d.H - 62, H_ = base - top;
      const bar = (x, w, y0, h, fill, o) => d.raw('<rect x="' + x.toFixed(1) + '" y="' + (y0 - h).toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + Math.max(0, h).toFixed(1) + '" fill="' + fill + '"' + (o || '') + '/>');
      d.textPx(half * 0.5, 16, narrow ? 'Apogee' : 'Apogee, to one height scale', { b: true }); d.textPx(half * 1.5, 16, narrow ? 'Lift-off mass' : 'Lift-off mass, to one mass scale', { b: true });
      d.raw('<path d="M12 ' + base + 'H' + (d.W - 12) + '" stroke="var(--ink)" fill="none"/>');
      two.forEach(([name, v, col], i) => {
        const x = half * (i ? 0.68 : 0.28), w = Math.min(46, half * 0.18);
        d.textPx(x, base + 18, name, { b: true }); d.textPx(half + x, base + 18, name, { b: true });
        if (!v) { d.textPx(x, base - 8, 'did not fly', { c: 'bad' }); return; }
        const h = H_ * v.apogee_m / ym; d.raw('<path d="M' + x + ' ' + base + 'V' + (base - h).toFixed(1) + '" stroke="' + col + '" stroke-width="3" fill="none"/><path d="M' + x + ' ' + (base - h - 9).toFixed(1) + 'l5 8v9h-10v-9z" fill="' + col + '"/>');
        d.textPx(x, base - h - 14, metres(v.apogee_m), { b: true });
        d.textPx(x, base + 34, narrow ? fmt(v.rail_exit_m_s, 0) + ' m/s' : 'rail ' + fmt(v.rail_exit_m_s, 1) + ' m/s', { c: 'soft' }); d.textPx(x, base + 49, narrow ? fmt(v.flight_burn_s, 1) + ' s' : 'burn ' + fmt(v.flight_burn_s, 1) + ' s', { c: 'soft' });
        const xm_ = half + x, k = H_ / mm_, prop = isNum(dry) ? v.liftoff_mass_kg - dry : null;
        if (prop != null) { bar(xm_ - w / 2, w, base, dry * k, FIN); bar(xm_ - w / 2, w, base - dry * k, prop * k, col); const side = (y, t, on) => (narrow ? d.raw('<text x="' + xm_.toFixed(1) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="middle" fill="' + on + '" style="font-size:11px;stroke:none">' + t + '</text>') : d.textPx(xm_ + w / 2 + 6, y + 4, t, { a: 'start' })); side(base - dry * k / 2, narrow ? fmt(dry, 1) : 'dry ' + kg(dry), '#10151d'); side(base - dry * k - prop * k / 2, narrow ? fmt(prop, 1) : kg(prop), '#fff'); }
        else bar(xm_ - w / 2, w, base, v.liftoff_mass_kg * k, col);
        d.textPx(xm_, base - v.liftoff_mass_kg * k - 7, kg(v.liftoff_mass_kg), { b: true });
      });
      d.textPx(half * 1.5, 34, isNum(dry) ? narrow ? 'grey: dry, kg' : 'grey: dry, the rest is propellant' : 'with the tank walls of each engine', { c: 'soft' });
      d.textPx(d.W - 8, d.H - 2, now_ ? 'Best flies ' + metres(b.apogee_m - now_.apogee_m) + ' higher' : '', { a: 'end', c: 'soft' });
    }
  };
  const flownEngines = (path_, name, key) => ({
    id: 'veh' + key, title: 'Apogee against ' + name, sub: () => 'every engine of the search', h: 280, noScale: true,
    when: m => { const f = search(m); return !!f.d && f.d.variables.some(v => v.path === path_); },
    draw(d, m) {
      const f = search(m); if (f.say) return f.say; const r = f.d, v = r.variables.find(x => x.path === path_); if (!v) return 'Not varied in this search.';
      const l = (r.study.designs || []).filter(x => isNum(x[path_]) && isNum(x['apogee_m@base'])); if (!l.length) return 'No engines to show.';
      const ys = l.map(x => x['apogee_m@base']), y0 = Math.min(...ys), y1 = Math.max(...ys), pad = (y1 - y0) * 0.08 || 1, sc = v.scale || 1, X = x => x[path_] / sc;
      d.frame(v.low, y0 - pad, v.high, y1 + pad, { free: true, pad: [40, 22, 40, 62] }); d.ticks({ x: v.label + (v.unit ? ', ' + v.unit : ''), y: 'apogee, m', ny: 4, fy: q => fmt(q, 0) });
      const rx = 2.6 / d.s, dot = (x, y, o) => d.raw('<circle cx="' + d.X(x).toFixed(1) + '" cy="' + d.Y(y).toFixed(1) + '" r="' + o.r + '" fill="' + o.fill + '" stroke="' + (o.c || 'none') + '" stroke-width="1.5"/>', key === 'eps' ? 'fo:eps.on' : 'fo:' + key + '.on');
      l.forEach(x => dot(X(x), x['apogee_m@base'], x.feasible ? { r: 2.6, fill: 'var(--mod)' } : { r: 2.6, fill: 'none', c: 'var(--axis)' }));
      const first = l.find(x => x.tag === 'start'); if (first && first['apogee_m@base']) { dot(X(first), first['apogee_m@base'], { r: 5.5, fill: '#fff', c: 'var(--ink)' }); d.note(X(first), first['apogee_m@base'], X(first) > (v.low + v.high) / 2 ? -14 : 14, 18, 'This design'); }
      dot(v.best, r.best.apogee_m, { r: 5.5, fill: '#ffd54a', c: 'var(--ink)' }); d.note(v.best, r.best.apogee_m, v.best > (v.low + v.high) / 2 ? -14 : 14, -12, 'Best ' + sig(v.best, 3));
      if (l.some(x => !x.feasible)) d.textPx(d.W - 8, d.H - 4, 'open rings: refused', { a: 'end', c: 'soft' });
    }
  });

  /* ================================================================ 10.6 Spread ================================================================ */
  const spread = m => {
    const n = need('fly the spread'); if (n) return { say: n }; const S_ = A.flSpr, t = task(m, 'flight_spread', { sd: Object.assign({}, S_.sd), n: S_.n }, S_.ran, k => JSON.stringify([k, S_.sd, S_.n]), 'Spread of the compared design');
    return !t || t.old ? { say: (t ? 'The inputs changed after these flights. ' : '') + (Object.keys(S_.sd).length ? 'Fly the spread with the button at the top to see where it lands.' : 'Give the standard deviation of at least one input, then fly the spread, to see where it lands.') } : t.busy ? { say: 'Calculating the flights' } : t.err ? { say: t.err } : t.d ? { d: t.d } : { say: 'No spread result.' };
  };
  const nice = raw => { const p = Math.pow(10, Math.floor(Math.log10(raw))); return [1, 2, 5, 10].map(k => k * p).find(k => k >= raw); };
  const landing = {
    id: 'vehland', title: 'Landing points on the ground', sub: () => 'seen from above, north up, one scale', h: 480, noScale: true,
    draw(d, m) {
      const f = spread(m); if (f.say) return f.say; const r = f.d, e = r.ellipse, ca = Math.cos(e.angle), sa = Math.sin(e.angle), ell = Array.from({ length: 73 }, (_, i) => { const p = i * Math.PI / 36, u = e.a * Math.cos(p), v = e.b * Math.sin(p); return [e.east + u * ca - v * sa, e.north + u * sa + v * ca]; });
      const max = (A.fl.cfg.checks || {}).max_landing_distance, xs = r.east.concat(ell.map(p => p[0]), 0), ys = r.north.concat(ell.map(p => p[1]), 0), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      const far = Math.max(...r.east.map((x, i) => Math.hypot(x, r.north[i]))), pad = 0.06 * Math.max(x1 - x0, y1 - y0, 1);
      d.frame(x0 - pad, y0 - pad, x1 + pad, y1 + pad, { pad: [16, 16, 44, 16] });
      const step = nice(far / 5), dir = Math.atan2(sum(r.north), sum(r.east)), side = dir + (Math.cos(dir) > 0 ? 0.42 : -0.42);
      const rings = []; for (let k = 1; k * step <= far + step; k++) { const R = k * step; ring(d, 0, 0, R, { c: 'line', w: 1, same: true }); rings.push(R); }
      if (isNum(max)) { ring(d, 0, 0, max, { c: 'bad', w: 1.8, dash: '7 4', f: 'fl:checks.max_landing_distance' }); }
      d.path(ell, { close: true, c: 'mod', w: 1.8 });
      r.east.forEach((x, i) => ring(d, x, r.north[i], 3.2 / d.s, { c: 'ink', w: 0.8, fill: isNum(max) && Math.hypot(x, r.north[i]) > max ? 'var(--crit)' : '#ffd54a', same: false }));
      d.path([[-9 / d.s, 0], [9 / d.s, 0]], { c: 'ink', w: 2.4 }); d.path([[0, -9 / d.s], [0, 9 / d.s]], { c: 'ink', w: 2.4 }); d.note(0, 0, Math.cos(dir) > 0 ? -14 : 14, 14, 'Pad');
      d.note(ell[54][0], ell[54][1], 10, 34, 'Two standard deviations', { f: 'fs:wind_east' }); d.note(e.east, e.north, -10, -30, 'Centre, ' + metres(Math.hypot(e.east, e.north)) + ' out');
      for (const R of rings) {      /* the ring's distance, at the first place along it that is clear of the other labels */
        for (const a of [0, 0.25, -0.25, 0.5, -0.5].map(v => side + v)) { const x = R * Math.cos(a), y = R * Math.sin(a), px = d.X(x), py = d.Y(y); if (px > 30 && px < d.W - 30 && py > 14 && py < d.H - 44 && !d.boxes.some(b => px + 24 > b[0] && px - 24 < b[2] && py + 4 > b[1] && py - 11 < b[3])) { d.text(x, y, metres(R), { c: 'soft' }); break; } }
      }
      d.raw('<path d="M' + (d.W - 18) + ' 46V18l-5 9M' + (d.W - 18) + ' 18l5 9" stroke="var(--ink)" fill="none" stroke-width="1.6"/>'); d.textPx(d.W - 18, 60, 'N', { b: true });
      d.textPx(8, d.H - 22, r.ok + ' flights' + (r.ok < r.n ? ', ' + (r.n - r.ok) + ' refused' : '') + ', rings every ' + metres(step) + ' from the pad', { a: 'start', c: 'soft' });
      if (isNum(max)) d.textPx(8, d.H - 6, 'Red ring: most allowed, ' + metres(max), { a: 'start', c: 'bad', f: 'fl:checks.max_landing_distance' });
    }
  };
  const reach = {
    id: 'vehreach', title: 'How far from the pad', sub: () => 'share of the flights that land within a distance', h: 480, noScale: true,
    draw(d, m) {
      const f = spread(m); if (f.say) return f.say; const r = f.d, l = r.east.map((x, i) => Math.hypot(x, r.north[i])).sort((a, b) => a - b), n = l.length; if (!n) return 'No landing points.';
      const max = (A.fl.cfg.checks || {}).max_landing_distance, lo = Math.min(l[0], isNum(max) ? max : l[0]), hi = Math.max(l[n - 1], isNum(max) ? max : l[n - 1]), pad = (hi - lo) * 0.07 || 1;
      d.frame(lo - pad, 0, hi + pad, 100, { free: true, pad: [40, 22, 48, 52] }); d.ticks({ x: 'distance from the pad, m', y: 'flights, %', nx: d.W < 420 ? 3 : 5, ny: 4, fx: v => fmt(v, 0) });
      const steps = [[lo - pad, 0]]; l.forEach((v, i) => steps.push([v, 100 * i / n], [v, 100 * (i + 1) / n])); steps.push([hi + pad, 100]); d.path(steps, { c: 'mod', w: 2.2 });
      [[0.5, 'Half'], [0.95, '95 %']].forEach(([q, t]) => { const v = l[Math.min(n - 1, Math.ceil(q * n) - 1)]; ring(d, v, 100 * q, 4 / d.s, { c: 'ink', fill: '#ffd54a' }); d.note(v, 100 * q, q > 0.9 ? -16 : 16, q > 0.9 ? -10 : 16, t + ' within ' + metres(v)); });
      if (isNum(max)) { d.path([[max, 0], [max, 100]], { c: 'bad', w: 1.8, dash: '7 4', f: 'fl:checks.max_landing_distance' }); d.textPx(d.X(max), d.H - 62, fmt(100 * l.filter(v => v <= max).length / n, 0) + ' % inside ' + metres(max), { c: 'bad', f: 'fl:checks.max_landing_distance' }); }
      else d.textPx(d.W / 2, 22, 'No limit set on the landing distance', { c: 'soft', f: 'fl:checks.max_landing_distance' });
    }
  };

  V.add('10.1', [vehicle, bay, cut3('vehcut', false)]);
  V.add('10.2', [path, forces]);
  V.add('10.3', [section, cut3('vehcut3', true)]);
  V.add('10.4', [margins, along]);
  V.add('10.5', [best, flownEngines('operating.of', 'O/F', 'of'), flownEngines('chamber.eps', 'area ratio', 'eps'), flownEngines('operating.pc', 'chamber pressure', 'pc')]);
  V.add('10.6', [landing, reach]);

  /* ================================================================ the numbers on the picture of the vehicle ================================================================ */
  /* at: a point that the picture of js/st_vehicle.js names. A tag whose point the picture on the screen does not have stands in the strip alone */
  const T = (t, v, at, o) => Object.assign({ t, v, at }, o), busy = id => (A.tk[id] || {}).busy;
  const failed = (d, re) => (d.checks || []).some(c => c.status === 'fail' && re.test(c.name));
  const page = (id, tags) => C.focus.add(id, { tags: m => (!A.fl || !A.fl.cfg || !A.fl.cfg.body ? [T('Vehicle', A.fl ? 'no body' : 'calculating', 'body')] : tags(m, A.fl.cfg, A.vehicleOn ? flown(m, '').d : null, A.fl.cfg.body)) });
  const dims = (c, d, b) => { const S = shape(d); return [T('Length', len(S.L / 1000), 'len', { low: true, f: 'fl:body.body_length' }), T('Body diameter', mm(2000 * b.radius, 1), 'dia', { f: 'fl:body.radius' }), T('Dry mass', kg(dryCg(S).m, 2), 'cg', { low: true, f: 'fl:dry.0.mass' })]; };
  page('vehicle', (m, c, d, b) => dims(c, d, b).concat(d ? [T('Lift-off mass', kg(d.summary.liftoff_mass), 'body'), T('Apogee', metres(d.summary.apogee_m), 'nose')] : []));
  page('10.1', (m, c, d, b) => { const l = dims(c, d, b), fin = [].concat(c.fins || [])[0]; return [l[0], l[1], T('Nose length', len(b.nose_length), 'nose', { f: 'fl:body.nose_length' }), fin && T('Fin span', mm(1000 * fin.semispan, 1), 'fin', { f: 'fl:fins.semispan' }), l[2]]; });
  page('10.2', (m, c, d) => {
    if (busy('flight')) return [T('Flight', 'calculating', 'body')];
    if (!d) return [T('Rail length', len(c.launch.rail_length), 'nose', { f: 'fl:launch.rail_length' }), T('Elevation', fmt(c.launch.elevation_deg, 1) + '°', 'nose', { f: 'fl:launch.elevation_deg' }), T('Parachutes', String((c.recovery || []).length || 'none'), 'body'), T('Flight', 'not flown yet', 'eng', { low: true })];
    const s = d.summary, p = moment(d, clamp(now, 0, timeEnd(d)));
    return [T('Apogee', metres(s.apogee_m), 'apogee'), T('Time', fmt(p.t, 1) + ' s', 'now'), T('Height', metres(p.alt), 'now'), p.mach != null ? T('Mach number', fmt(p.mach, 2), 'now') : T('Falling at', fmt(p.rate, 0) + ' m/s', 'now'),
      s.rail_exit_speed != null && T('Speed off rail', fmt(s.rail_exit_speed, 1) + ' m/s', 'rail', { bad: failed(d, /rail/), f: 'fl:checks.min_rail_exit_speed' }), s.landing_speed != null && T('Landing speed', fmt(s.landing_speed, 1) + ' m/s', 'land', { bad: failed(d, /^Landing speed/), f: 'fl:checks.max_landing_speed' })];
  });
  page('10.3', (m, c, d) => {
    const S = shape(d), E = engineIn(m, S), tk = S.tanks.filter(t => !t.i), at = t => t.k;
    return tk.map(t => T(t.name + ' tank', len(t.L / 1000), at(t), { f: 'fl:' + t.n + '.length' })).concat([T('Engine length', mm(E.L), 'eng'), A.flEng.mode === 'table' && !c.engine.history && T('Table thrust', F(c.engine.thrust_sl), 'eng', { f: 'fl:engine.thrust_sl' })],
      tk.map(t => t.load != null && T(t.name + ' loaded', kg(t.load, 2), at(t), { low: true })), busy('flight') ? [T('Flight', 'calculating', 'body', { low: true })] : []);
  });
  page('10.4', (m, c, d, b) => {
    const S = shape(d), lo = lift(S, d), dry = dryCg(S);
    if (busy('flight')) return [T('Limits', 'calculating', 'body')];
    if (!d) return [T('Centre of gravity, dry', len(dry.x / 1000), 'cg', { f: 'fl:dry.0.x_cg' }), T('Centre of pressure', 'after a flight', 'body'), T('Limits', 'not checked yet', 'nose')];
    const s = d.summary;
    return [T('Static margin', fmt(s.static_margin_0, 2) + ' cal', 'cp', { bad: failed(d, /static margin/i) }), lo && T('Centre of gravity', len(lo.cg), 'cg'), lo && T('Centre of pressure', len(lo.cp), 'cp', { low: true }), s.rail_exit_speed != null && T('Speed off rail', fmt(s.rail_exit_speed, 1) + ' m/s', 'nose', { bad: failed(d, /rail/), f: 'fl:checks.min_rail_exit_speed' })];
  });
  page('10.5', (m, c, d) => {
    if (busy('flight_apogee')) return [T('Best engine', 'calculating', 'eng')];
    const r = search(m).d, own = r && r.now && !r.now.error ? r.now : null;
    if (!r) return [d && T('Apogee flown', metres(d.summary.apogee_m), 'nose'), T('Best engine', 'not searched', 'eng')];
    return [T('Best apogee', metres(r.best.apogee_m), 'nose'), own && T('This design', metres(own.apogee_m), 'nose'), own && T('Gain', metres(r.best.apogee_m - own.apogee_m), 'body')].concat(r.variables.map(v => T({ 'operating.of': 'Best O/F', 'operating.pc': 'Best chamber pressure', 'chamber.eps': 'Best area ratio' }[v.path] || v.label, sig(v.best, 3) + (v.unit ? ' ' + v.unit : ''), 'eng', { low: true })));
  });
  page('10.6', (m, c, d) => {
    if (busy('flight_spread')) return [T('Landing spread', 'calculating', 'body')];
    const r = spread(m).d, max = (c.checks || {}).max_landing_distance;
    if (!r) return [d && d.summary.landing_distance_m != null && T('Landing distance', metres(d.summary.landing_distance_m), 'body', { bad: failed(d, /^Landing distance/) }), d && d.summary.landing_speed != null && T('Landing speed', fmt(d.summary.landing_speed, 1) + ' m/s', 'nose', { bad: failed(d, /^Landing speed/) }), T('Landing spread', 'not flown yet', 'eng', { low: true })];
    const l = r.east.map((x, i) => Math.hypot(x, r.north[i])).sort((a, b) => a - b), e = r.ellipse;
    return [l.length && T('95 % land within', metres(l[Math.ceil(0.95 * l.length) - 1]), 'ring'), T('Ellipse centre out', metres(Math.hypot(e.east, e.north)), 'centre'), T('Two sigma ellipse', fmt(2 * e.a, 0) + ' by ' + fmt(2 * e.b, 0) + ' m', 'edge'), isNum(max) && T('Inside the limit', fmt(100 * l.filter(v => v <= max).length / l.length, 0) + ' %', 'ring', { bad: l[l.length - 1] > max, f: 'fl:checks.max_landing_distance' }), T('Flights', r.ok < r.n ? r.ok + ' of ' + r.n + ', ' + (r.n - r.ok) + ' refused' : String(r.ok), 'pad', { bad: r.ok < r.n })];
  });

  /* a label of a vehicle input goes to its box: 'fl:body.radius' is the box data-fl="body.radius" */
  document.addEventListener('click', e => {
    const f = e.target.closest && e.target.closest('#vx [data-f],#vp [data-f]'), k = f && /^(fl|fe|fs|fo):(.+)$/.exec(f.dataset.f); if (!k) return;
    const i = document.querySelector('[data-' + k[1] + '="' + CSS.escape(k[2]) + '"]'); if (i) { i.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); i.focus({ preventScroll: true }); if (i.select) i.select(); }
  });
})(CAE);
