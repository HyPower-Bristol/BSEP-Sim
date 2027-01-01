// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 8, Igniter (see js/views.js). The torch cut along its axis and in 3-D, its orifices and pressures, the spark, the times to ready,
   the torch against the engine, late ignition and the start on one time axis. Every size is that of the 'igniter' task or of the design. What they do not set
   (walls, places of holes, the plug) is drawn for reading and said so. */
(function (C) {
  const V = C.views, { q } = C;
  const ADD = 'This design has no igniter. Press Start from the demo torch on this page to add one.', ONLY = 'Only a spark torch has this.';
  const OX = '#3b7dd8', FU = '#c9702b', HOT = '#f97316', D = 'igniter.device.';
  const dev = m => m.cfg.igniter && m.cfg.igniter.device, isT = m => !!dev(m) && dev(m).kind === 'torch';
  const res = m => {
    if (!dev(m)) return { why: ADD }; const t = m.task('igniter', 'igniter', {}, { run: true, label: 'Igniter', stage: 'igniter' });
    if (t && t.err) return { why: 'No igniter result: ' + t.err }; return t && t.d && t.d.kind === dev(m).kind ? { o: t.d, v: dev(m) } : { why: 'Calculating' };
  };
  const torch = m => { const r = res(m); return r.why ? r : r.o.torch ? r : { why: ONLY }; };
  /* the start run of the page. The compared design gets its own once the open one has one */
  const started = m => { const mine = C.model && C.model.task('igniter-start', 'igniter_start', {}), other = m !== C.model; const t = other ? mine && mine.d && m.task('igniter-start', 'igniter_start', {}, { run: true }) : mine; return t && !t.old && t.d && !t.busy ? t.d : null; };

  /* a value placed in px. With a compared design it gets that design's value in brackets, as the labels of the drawing kit do */
  const val = (d, x, y, t, o) => d.textPx(x, y, d.both(t, (o || {}).f), o);
  const ms = t => fmt(t * 1e3, 1) + ' ms', gs = v => fmt(v * 1e3, 2) + ' g/s', Pa = (v, dp) => kd('P', v, dp == null ? 1 : dp) + ' ' + ku('P'), mm = (v, dp) => C.mmT(v * 1e3, dp == null ? 2 : dp);
  const ambient = o => o.delay.p_limit - o.delay.mass_limit * o.delay.bound_per_kg;
  /* sizes of the torch in mm. The length is the volume over the area of the bore, as in the card */
  const sizes = r => {
    const v = r.v, t = r.o.torch, bore = v.d_chamber * 1e3, R = bore / 2, L = v.volume * 1e9 / (Math.PI * R * R), rt = t.throat.d * 500;
    return { bore, R, L, rt, tw: 0.28 * bore, th: 0.4 * bore, lt: 0.6 * bore, ox: t.d_orifice.ox * 500, core: t.d_orifice.core * 500, cool: t.d_orifice.coolant * 500, xp: 0.18 * L, xc: v.coolant_joins === 'chamber' ? 0.84 * L : L + 0.3 * bore };
  };
  const box = (d, x0, y0, x1, y1, fill, o) => d.path([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], Object.assign({ fill, c: 'ink', w: 0.9, close: true }, o));
  const raw = (d, s, f) => d.raw(s, f);
  const line = (d, a, b, col, w, dash) => raw(d, '<path d="M' + d.X(a[0]).toFixed(1) + ' ' + d.Y(a[1]).toFixed(1) + 'L' + d.X(b[0]).toFixed(1) + ' ' + d.Y(b[1]).toFixed(1) + '" stroke="' + col + '" stroke-width="' + (w || 1.5) + '"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + ' fill="none"/>');
  const zig = (d, x, y, h) => { const p = [[x, y], [x - 0.5 * h, y - 0.35 * h], [x + 0.3 * h, y - 0.55 * h], [x - 0.3 * h, y - h]]; d.path(p, { c: '#f59e0b', w: 2.2, same: true }); };

  /* the torch cut along its axis, head face at x = 0. st: what is in it (ox, fuel, spark, hot 0 to 1) */
  const section = (d, m, g, st, at) => {
    const x0 = at ? at[0] : 0, y0 = at ? at[1] : 0, P = (x, y) => [x0 + x, y0 + y], B = (a, b, c, e, fill, o) => box(d, x0 + a, y0 + b, x0 + c, y0 + e, fill, o), { R, L, rt, tw, th, lt } = g;
    const H = R + tw, gas = [P(0, -R), P(L, -R), P(L, -rt), P(L + lt, -rt), P(L + lt, rt), P(L, rt), P(L, R), P(0, R)], wall = d.hatch(V.COL.shell);
    d.path(gas, { fill: st.ox ? '#dcebfb' : '#f4f6f9', c: 'none' });
    if (st.hot > 0) d.raw('<path d="' + gas.map((p, i) => (i ? 'L' : 'M') + d.X(p[0]).toFixed(1) + ' ' + d.Y(p[1]).toFixed(1)).join('') + 'Z" fill="' + HOT + '" opacity="' + (0.25 + 0.65 * st.hot).toFixed(2) + '"/>');
    [1, -1].forEach(s => {
      d.path([P(0, s * R), P(L, s * R), P(L, s * rt), P(L + lt, s * rt), P(L + lt, s * H), P(0, s * H)], { fill: wall, c: 'ink', w: 1, close: true });
    });
    B(-th, -H, 0, H, d.hatch(V.COL.shell, true));
    /* orifices through the head, to scale in diameter */
    B(-th, R / 2 - g.ox, 0, R / 2 + g.ox, OX, { c: 'none', f: D + 'p_ox' }); B(-th, -R / 2 - g.core, 0, -R / 2 + g.core, FU, { c: 'none', f: D + 'of_core' });
    if (g.cool > 0) { if (g.xc < L) B(g.xc - g.cool, -H, g.xc + g.cool, -R, FU, { c: 'none', f: D + 'coolant_joins' }); else B(g.xc - g.cool, -H, g.xc + g.cool, -rt, FU, { c: 'none', f: D + 'coolant_joins' }); }
    if (st.fuel) { d.path([P(0, -R / 2), P(L * 0.22, -R * 0.62), P(L * 0.45, -R * 0.8)], { c: FU, w: 2.5, dash: '2 5', same: true }); if (g.cool > 0 && g.xc < L) d.path([P(g.xc, -R * 0.86), P(L, -R * 0.86)], { c: FU, w: 3, same: true }); }
    /* the plug through the upper wall */
    const pw = 0.09 * g.bore; B(g.xp - 2.2 * pw, H, g.xp + 2.2 * pw, H + 0.28 * g.bore, '#9aa3b2'); B(g.xp - pw, 0.28 * R, g.xp + pw, H, '#f4f1e8', { f: D + 'spark_energy' });
    if (st.spark) zig(d, x0 + g.xp, y0 + 0.28 * R, 0.75 * R);
    d.path([P(-th - 2, 0), P(L + lt + 2, 0)], { c: 'soft', dash: '14 3 2 3', w: 0.8, same: true });
  };
  const frameT = (d, g, pad) => d.frame(-g.th, -(g.R + g.tw), g.L + g.lt, g.R + g.tw + 0.28 * g.bore, { pad });
  const bore = (d, g, x) => d.dim([x, -g.R], [x, g.R], 0, 'Bore ' + C.mmT(g.bore, 1), { f: D + 'd_chamber', along: 'y', side: 1, pos: 0.78 });
  const dims = (d, g, t) => {
    const H = g.R + g.tw, small = d.W < 520; bore(d, g, g.L * 0.4);
    d.dim([0, -H], [g.L, -H], -18, 'Length ' + C.mmT(g.L, 1), { f: D + 'volume', along: 'x' });
    if (small) d.note(g.L + g.lt, g.rt, -6, -44, 'Throat Ø' + mm(t.throat.d), {}); else d.dim([g.L + g.lt, -g.rt], [g.L + g.lt, g.rt], -14, 'Throat Ø' + mm(t.throat.d), { along: 'y', side: 1 });
  };
  const feeds = (d, g, t, flows) => {
    const a = (k, name) => (flows ? name + ' ' + gs(t.flows[k]) : name + ' Ø' + mm(t.d_orifice[k]));
    const small = d.W < 520;
    d.note(-g.th, g.R / 2, small ? -4 : -14, small ? -40 : -34, a('ox', 'Oxygen'), { f: D + 'p_ox' }); d.note(-g.th, -g.R / 2, small ? 4 : -14, small ? 62 : 38, a('core', small ? 'Fuel' : 'Fuel at the spark'), { f: D + 'of_core' });
    if (t.d_orifice.coolant > 0) d.note(g.xc, -(g.R + g.tw), small ? -4 : 8, small ? 70 : 46, a('coolant', 'Cooling fuel'), { f: D + 'coolant_joins' });
  };
  const padT = d => (d.W < 520 ? [76, 16, 104, 16] : [60, 170, 84, 170]);

  const cut = (id, title, o) => Object.assign({ id, title, h: 320, wide: true, sub: () => 'to scale, walls and hole places not sized',
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const g = sizes(r), t = r.o.torch; frameT(d, g, padT(d)); section(d, m, g, { ox: 1, fuel: 1, hot: 0.6 }); dims(d, g, t); feeds(d, g, t, o && o.flows);
      d.note(g.xp, g.R + g.tw + 0.2 * g.bore, d.W < 520 ? 60 : 20, d.W < 520 ? -30 : -14, 'Spark plug', { f: D + 'spark_energy' });
      d.textPx(d.W - 6, 18, Pa(t.pc) + '(abs), mixed gas ' + C.T(t.T_mix), { a: 'end', b: 1, f: D + 'pc' });
    } }, o);

  /* ---- 3-D: the torch cut in half ---- */
  const S = () => V.solid;
  const cad = { id: 'ig3d', title: 'Torch cut open', h: 340, wide: true, sub: () => '3-D, walls and fittings not sized, drag to turn',
    cad: m => {
      const r = torch(m); if (r.why) return r.why; const g = sizes(r), { R, L, rt, tw, th, lt } = g, H = R + tw, key = [L, R, rt, g.ox, g.cool, g.xc].map(v => v.toFixed(3)).join(), half = { from: 180, to: 360, n: 56 }, stub = 0.9 * g.bore;
      return { look: [24, 20], at: [(L + lt - th) / 2 - 1, 0.05 * g.bore, 0], span: 3.6 * g.bore, wide: 1.28 * (L + lt + th + stub), engine: false,
        solids: () => [
          Object.assign({ id: 'tube', key, group: 'mach' }, S().turn([[0, R], [L, R], [L, rt], [L + lt, rt], [L + lt, H], [0, H]], half)),
          Object.assign({ id: 'head', key, group: 'fit' }, S().turn([[-th, 0], [0, 0], [0, H], [-th, H]], half)),
          Object.assign({ id: 'ox', key, paint: [0.23, 0.49, 0.85] }, S().bar([-th - stub, R / 2, 0], [0.2, R / 2, 0], Math.max(g.ox, 0.09 * g.bore))),
          Object.assign({ id: 'fuel', key, paint: [0.79, 0.44, 0.17] }, S().bar([-th - stub, -R / 2, 0], [0.2, -R / 2, 0], Math.max(g.core, 0.07 * g.bore))),
          Object.assign({ id: 'plug', key, paint: [0.93, 0.91, 0.85] }, S().join(S().bar([g.xp, 0.28 * R, 0], [g.xp, H + 0.2 * g.bore, 0], 0.09 * g.bore), S().bar([g.xp, H, 0], [g.xp, H + 0.4 * g.bore, 0], 0.2 * g.bore)))
        ].concat(g.cool > 0 ? [Object.assign({ id: 'cool', key, paint: [0.79, 0.44, 0.17] }, S().bar([g.xc, -H - 0.6 * g.bore, 0], [g.xc, -(g.xc < L ? R : rt), 0], Math.max(g.cool, 0.08 * g.bore)))] : []) };
    },
    draw(d, m) {
      const r = torch(m); if (r.why) return; const g = sizes(r), H = g.R + g.tw; if (!d.at) return;
      d.note(...d.at([-g.th - 0.7 * g.bore, g.R / 2, 0]), -6, -40, 'Oxygen in', { f: D + 'p_ox' }); d.note(...d.at([-g.th - 0.7 * g.bore, -g.R / 2, 0]), -6, 40, 'Fuel in', { f: D + 'p_fuel' });
      d.note(...d.at([g.xp, H + 0.4 * g.bore, 0]), 40, -12, 'Spark plug', { f: D + 'spark_energy' }); d.note(...d.at([g.L + g.lt, 0, 0]), 14, -46, 'Throat', {});
      if (g.cool > 0) d.note(...d.at([g.xc, -H - 0.6 * g.bore, 0]), -40, 16, 'Cooling fuel in', { f: D + 'coolant_joins' });
    } };

  /* ---- a charge: pyrotechnic, hypergolic or a spark in the engine chamber ---- */
  const charge = { id: 'igrel', title: 'Heat released against time', noScale: true, h: 300, when: m => !!dev(m) && !isT(m),
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const v = r.v, P = v.energy / v.duration / 1e3, a = (v.fire_at + (v.delay || 0)) * 1e3, b = a + v.duration * 1e3;
      d.frame(0, 0, b * 1.25, P * 1.35, { free: true, pad: [30, 24, 44, 60] }); d.ticks({ x: 'Time from the start command, ms', y: 'kW' });
      d.path([[a, 0], [a, P], [b, P], [b, 0]], { fill: 'rgba(249,115,22,.35)', c: HOT, w: 2, f: D + 'energy' });
      d.text((a + b) / 2, P * 1.1, fmt(P, 1) + ' kW for ' + ms(v.duration) + ', ' + fmt(v.energy / 1e3, 2) + ' kJ', { b: 1, f: D + 'duration' });
      if (v.delay) d.note(a, 0, 20, -30, 'Full output at ' + fmt(a, 1) + ' ms', { f: D + 'delay' });
    } };

  /* ================================================ 8.1/size ================================================ */
  const holes = { id: 'igholes', title: 'Holes, head on', noScale: true, h: 340, sub: () => 'one scale',
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const t = r.o.torch, v = r.v;
      const L = [['Throat', t.throat.d, t.throat.mdot, '#374151', D + 'eta_cstar'], ['Oxygen', t.d_orifice.ox, t.flows.ox, OX, D + 'p_ox'], ['Fuel at spark', t.d_orifice.core, t.flows.core, FU, D + 'of_core'], ['Cooling fuel', t.d_orifice.coolant, t.flows.coolant, FU, D + 'of']].filter(x => x[1] > 0);
      d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] }); const small = d.W < 520, n = L.length, cols = small ? 2 : n, w = d.W / cols, rows = Math.ceil(n / cols), s = Math.max(1, Math.min((w - 30) / (v.d_chamber * 1e3), (d.H / rows - 84) / (v.d_chamber * 1e3)));
      L.forEach((x, i) => {
        const cx = (i % cols + 0.5) * w, cy = d.H - (Math.floor(i / cols) + 0.5) * (d.H - 18) / rows - 8, R = x[1] * 500 * s;
        if (!i) { d.circle(cx, cy, v.d_chamber * 500 * s, { c: 'soft', dash: '5 4', f: D + 'd_chamber' }); }
        d.circle(cx, cy, Math.max(R, 1), { fill: x[3], c: 'ink', w: 0.8, f: x[4] });
        const top = d.H - cy - v.d_chamber * 500 * s - 10; d.textPx(cx, top - 16, x[0], { b: 1, f: x[4] }); val(d, cx, top, 'Ø' + mm(x[1]), { f: x[4] });
        val(d, cx, d.H - cy + v.d_chamber * 500 * s + 20, gs(x[2]), { c: 'soft', f: D + 'mdot' });
      });
      d.textPx(d.W / 2, d.H - 8, 'Dashed: the ' + mm(v.d_chamber, 1) + ' chamber bore, for size', { c: 'soft' });
    } };
  const levels = { id: 'iglevels', title: 'Supplies to engine', noScale: true, h: 340, sub: () => 'pressure, absolute',
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const t = r.o.torch, v = r.v, pc = m.cfg.operating.pc, small = d.W < 520;
      const L = [[small ? 'O₂ feed' : 'Oxygen supply', v.p_ox, OX, D + 'p_ox'], [small ? 'Fuel feed' : 'Fuel supply', v.p_fuel, FU, D + 'p_fuel'], ['Torch', t.pc, HOT, D + 'pc'], [small ? 'Choked to' : 'Choked up to', t.p_unchoke, '#9aa3b2', D + 'pc'], ['Engine', pc, '#6d28d9', 'pc']];
      const hi = Math.max(...L.map(x => x[1])); d.frame(0, 0, 5, hi * 1.2, { free: true, pad: [22, 14, 44, 14] });
      L.forEach((x, i) => { box(d, i + 0.2, 0, i + 0.8, x[1], x[2], { c: 'none', f: x[3] }); val(d, d.X(i + 0.5), d.Y(x[1] + hi * 0.04), Pa(x[1]), { b: 1, f: x[3] }); d.textPx(d.X(i + 0.5), d.H - 26, x[0], { f: x[3] }); });
      d.path([[0, 0], [5, 0]], { c: 'soft', same: true }); line(d, [1.9, t.pc], [4.1, t.pc], 'var(--ink2)', 1, '5 4');
      d.textPx(d.W / 2, d.H - 8, pc > t.p_unchoke ? (small ? 'Engine ends above the torch: shut it in time' : 'The engine ends above the torch: shut or purge it in time') : 'The engine stays below where the torch unchokes', { c: pc > t.p_unchoke ? 'bad' : 'soft' });
    } };

  /* ================================================ 8.1/spark ================================================ */
  const sparkCut = { id: 'igspark', title: 'At the spark, before it lights', h: 300, sub: () => 'cut to scale, plug not sized',
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const g = sizes(r), s = r.o.torch.spark, H = g.R + g.tw; frameT(d, g, d.W < 520 ? [62, 14, 96, 14] : [62, 40, 82, 40]); section(d, m, g, { ox: 1, fuel: 1, spark: 1 }); bore(d, g, g.L * 0.55);
      d.note(g.xp, g.R * 0.1, 40, -g.R * d.s - 52, 'Spark ' + fmt(r.v.spark_energy * 1e3, 0) + ' mJ, ' + fmt(r.v.spark_rate, 0) + ' per second', { f: D + 'spark_energy' });
      d.note(g.L * 0.72, g.R * 0.35, 10, -g.R * d.s - 30, Pa(s.p_cold, 2) + '(abs) cold', { f: D + 'd_chamber' });
      const y = d.H - 30; val(d, d.W / 2, y, 'O/F at the spark ' + fmt(s.of_core, 1) + ', pressure × bore ' + fmt(s.pd, 0) + ' Pa m', { b: 1, f: D + 'of_core' });
      val(d, d.W / 2, y + 18, s.limit == null ? 'No published ignition limit is held here' : 'Published limit ' + fmt(s.limit, 0) + ' Pa m, margin ×' + fmt(s.margin, 1), { c: s.margin != null && s.margin < s.scatter ? 'bad' : 'ink' });
    } };
  const sparkBore = { id: 'igpd', title: 'Margin against the chamber bore', noScale: true, h: 300, sub: () => 'cold pressure is the same at any bore',
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const s = r.o.torch.spark, v = r.v; if (s.limit == null) return 'No published ignition limit is held at this point.';
      const L = x => KIND.Lmm.to(x), now = L(v.d_chamber), need = L(s.scatter * s.limit / s.p_cold), xhi = Math.max(now, need) * 1.35, k = s.p_cold * v.d_chamber / now, yhi = k * xhi * 1.08;
      d.frame(0, 0, xhi, yhi, { free: true, pad: [28, 24, 44, 60] }); d.ticks({ x: 'Chamber bore at the spark, ' + ku('Lmm'), y: 'Pressure × bore, Pa m' });
      box(d, 0, 0, xhi, s.limit, 'rgba(220,38,38,.13)', { c: 'none' }); box(d, 0, s.limit, xhi, s.scatter * s.limit, 'rgba(245,158,11,.16)', { c: 'none' });
      d.path([[0, s.limit], [xhi, s.limit]], { c: 'bad', dash: '6 4' }); d.text(xhi, s.limit * 0.35, 'Does not light', { a: 'end', c: 'bad' }); d.text(xhi, s.limit * (1 + s.scatter) / 2, 'Some tests did not light', { a: 'end', c: 'soft' });
      d.path([[0, 0], [xhi, k * xhi]], { c: 'ink', w: 2.2 }); line(d, [now, 0], [now, s.pd], 'var(--mod)', 1, '4 3'); d.circle(now, s.pd, 0.001, {});
      d.note(now, s.pd, -30, -28, mm(v.d_chamber, 1) + ': margin ×' + fmt(s.margin, 1), { f: D + 'd_chamber' });
      d.note(need, s.scatter * s.limit, -20, -22, '×' + s.scatter + ' from ' + mm(s.scatter * s.limit / s.p_cold, 1), {});
      d.drag(now, s.pd, { axis: 'x', f: D + 'd_chamber', on: (x, done) => { if (done) V.set(D + 'd_chamber', Math.max(1e-3, Math.round(KIND.Lmm.from(x) * 1e4) / 1e4)); } });
    } };

  /* ================================================ 8.1/time ================================================ */
  let tf = null;      /* the moment of the filling views, s */
  const span = r => r.o.torch.times.ready * 1.3, tNow = r => (tf == null ? span(r) : Math.max(0, Math.min(span(r), tf)));
  const play1 = { range: m => { const r = torch(m); return r.why ? [0, 0] : [0, span(r)]; }, get: () => tf, set: v => { tf = v; }, s: 9 };
  const press = (r, t) => { const o = r.o.torch, c = o.times, a = ambient(r.o); if (t < c.arrive_ox) return a; if (t < c.lights) return a + (o.spark.p_cold - a) * (1 - Math.exp(-(t - c.arrive_ox) / c.tau_cold)); return o.spark.p_cold + (o.pc - o.spark.p_cold) * (1 - Math.exp(-(t - c.lights) / c.tau_hot)); };
  /* bars on a time axis: rows [name, from, to, colour, f, text]. Sets the frame, t in ms. Returns the height in px of the row i */
  const rows = (d, list, hi, o) => {
    const left = d.W < 520 ? 104 : 178, n = list.length, top = 26, rh = (o.bottom - top) / n; d.frame(0, 0, hi, 1, { free: true, pad: [top, o.right || 20, d.H - o.bottom, left] });
    list.forEach((x, i) => {
      const y = top + i * rh, a = d.X(Math.min(hi, x[1])), b = d.X(Math.min(hi, x[2])), w = Math.max(b - a, 2);
      d.textPx(left - 8, y + rh / 2 + 4, x[0], { a: 'end', f: x[4] }); raw(d, '<rect x="' + a.toFixed(1) + '" y="' + (y + rh * 0.18).toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + (rh * 0.64).toFixed(1) + '" rx="2" fill="' + x[3] + '"/>', x[4]);
      if (x[5]) { const inside = a + w + 12 + 6.6 * x[5].length > d.W; val(d, inside ? a - 5 : a + w + 5, y + rh / 2 + 4, x[5], { a: inside ? 'end' : 'start', c: 'soft' }); }
    });
    return i => top + i * rh;
  };
  const axisT = (d, y, hi) => { const st = [2, 5, 10, 20, 50, 100, 200, 500].find(s => (d.X(s) - d.X(0)) >= 30) || 1000; for (let t = 0; t <= hi + 1e-9; t += st) { raw(d, '<path d="M' + d.X(t).toFixed(1) + ' ' + y + 'v4" stroke="var(--axis)"/>'); d.textPx(d.X(t), y + 16, String(t), { sz: 11, c: 'soft' }); } raw(d, '<path d="M' + d.X(0).toFixed(1) + ' ' + y + 'H' + d.X(hi).toFixed(1) + '" stroke="var(--axis)"/>'); d.textPx(d.W - 6, y + 31, 'ms', { a: 'end', sz: 11, c: 'soft' }); };
  const cursor = (d, t, hi, y0, y1, set) => { if (t == null || t > hi) return; raw(d, '<path d="M' + d.X(t).toFixed(1) + ' ' + y0 + 'V' + y1 + '" stroke="var(--mod)" stroke-width="1.6"/>'); d.drag(t, (d.oy - y0) / d.sy + d.y0, { axis: 'x', on: v => { set(Math.max(0, Math.min(hi, v)) / 1e3); V.draw(); } }); };
  /* a curve under the bars: values ys against ts (ms), between the px heights a and b */
  const strip = (d, ts, ys, a, b, top, col, name, f) => { const Y = v => b - (b - a) * v / top, p = ts.map((t, i) => [d.X(t), Y(ys[i])]).filter(k => k[0] <= d.X(d.x1) + 0.5); raw(d, '<path d="' + p.map((k, i) => (i ? 'L' : 'M') + k[0].toFixed(1) + ' ' + k[1].toFixed(1)).join('') + '" fill="none" stroke="' + col + '" stroke-width="2.2"/>', f); d.textPx(d.X(0) - 8, (a + b) / 2, name, { a: 'end', f }); d.textPx(d.X(0) - 8, (a + b) / 2 + 15, 'to ' + Pa(KIND.P.from(top)) + '(abs)', { a: 'end', c: 'soft' }); };

  const filling = { id: 'igfill', title: 'From the valve command to ready', noScale: true, h: 360, wide: true, play: play1, sub: () => 'drag the purple line or press Play',
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const o = r.o.torch, c = o.times, v = r.v, hi = span(r) * 1e3, k = 1e3, small = d.W < 520, mix = Math.max(c.arrive_ox, c.arrive_fuel), t = tNow(r);
      const y = rows(d, [[small ? 'O₂ line fills' : 'Oxygen fills its line', v.ox_open * k, c.arrive_ox * k, OX, D + 'fill_ox', ms(c.arrive_ox)], [small ? 'Fuel line fills' : 'Fuel fills its line', v.fuel_open * k, c.arrive_fuel * k, FU, D + 'fill_fuel', ms(c.arrive_fuel)],
        [small ? 'Chamber fills' : 'Chamber fills and mixes', mix * k, c.mixed * k, '#8b9bb4', D + 'volume', ms(c.mixed)], [small ? 'Next spark' : 'Waits for a spark', c.mixed * k, c.lights * k, '#f59e0b', D + 'spark_rate', ms(c.lights)], [small ? 'Heats' : 'Pressure rises', c.lights * k, c.ready * k, HOT, D + 'pc', (small ? '' : 'ready ') + ms(c.ready)]], hi, { bottom: 178, right: 24 });
      const ts = Array.from({ length: 401 }, (_, i) => hi * i / 400); axisT(d, d.H - 36, hi);
      strip(d, ts, ts.map(x => KIND.P.to(press(r, x / 1e3))), 196, d.H - 40, KIND.P.to(o.pc), HOT, small ? 'Pressure' : 'Torch pressure', D + 'pc');
      cursor(d, t * 1e3, hi, 24, d.H - 36, x => { tf = x; });
      d.textPx(d.W - 6, 16, 'At ' + ms(t) + ': ' + Pa(press(r, t), 2) + '(abs)', { a: 'end', b: 1 });
      d.textPx(6, d.H - 6, 'First-order rises, as the times assume', { a: 'start', sz: 11, c: 'soft' });
    } };
  const moment = { id: 'igmoment', title: 'In the torch at that moment', h: 260, wide: true, play: play1, sub: () => 'cut to scale',
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const g = sizes(r), c = r.o.torch.times, t = tNow(r), v = r.v; frameT(d, g, [46, 30, 40, 30]);
      const lit = t >= c.lights, spark = !lit && t >= v.spark_on && (tf == null || Math.floor(t * v.spark_rate * 3) % 2 === 0);
      section(d, m, g, { ox: t >= c.arrive_ox, fuel: t >= c.arrive_fuel, spark, hot: lit ? 1 - Math.exp(-(t - c.lights) / c.tau_hot) : 0 });
      d.textPx(d.W / 2, 18, 'At ' + ms(t) + ': ' + (t >= c.ready ? 'lit and ready' : lit ? 'lit, pressure rising' : t >= c.mixed ? 'mixture at the spark' : t >= Math.max(c.arrive_ox, c.arrive_fuel) ? 'chamber filling' : t >= c.arrive_ox ? 'oxygen only' : t >= c.arrive_fuel ? 'fuel only' : 'lines filling'), { b: 1 });
      d.textPx(d.W / 2, d.H - 10, Pa(press(r, t), 2) + '(abs), torch valves shut at ' + fmt(v.off * 1e3, 0) + ' ms', { c: 'soft', f: D + 'off' });
    } };

  /* ================================================ 8.2 ================================================ */
  const outer = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  /* the whole chamber cut along the axis, both halves */
  const engine2 = (d, m, gasFill) => {
    const xs = m.gxs; if (gasFill) d.path(xs.map(x => [x, m.rAt(x)]).concat(xs.slice().reverse().map(x => [x, -m.rAt(x)])), { fill: gasFill, c: 'none' });
    [1, -1].forEach(s => d.path(xs.map(x => [x, s * m.rAt(x)]).concat(xs.slice().reverse().map(x => [x, s * outer(m, x)])), { fill: d.hatch(V.COL.liner, s < 0), c: 'ink', w: 1, close: true }));
    d.path([[m.xmin, -outer(m, m.xmin)], [m.xmin, outer(m, m.xmin)]], { c: 'ink', w: 3, same: true }); d.path([[m.xmin - 5, 0], [m.xmax + 5, 0]], { c: 'soft', dash: '14 3 2 3', w: 0.8, same: true });
  };
  const port = m => { const l = (m.cfg.injector || {}).layout; return (l && l.igniter) || null; };
  const beside = { id: 'igat', title: 'Torch and engine at one scale', h: 300, wide: true, sub: m => (port(m) ? 'torch at the port radius, its angle is not set' : 'torch drawn beside the engine for size, its place is not set in the design'),
    draw(d, m) {
      const r = torch(m); if (r.why) return r.why; const g = sizes(r), t = r.o.torch, e = r.o.engine, len = g.L + g.th + g.lt, gap = 14, x0 = m.xmin - gap - len + g.th, ro = outer(m, m.xmin), yt = port(m) ? port(m).radius * 1e3 : 0, small = d.W < 520;
      d.frame(x0 - g.th, -ro, m.xmax, ro, { pad: [54, small ? 20 : 60, 54, small ? 14 : 60] }); engine2(d, m, V.COL.gas); section(d, m, g, { ox: 1, fuel: 1, hot: 0.7 }, [x0, yt]);
      d.note(x0 + g.L * 0.6, yt + g.R + g.tw, -10, small ? -56 : -30, 'Torch, ' + C.mmT(len, 0) + ' long' + (small ? '' : ', ' + gs(t.mdot)), { f: D + 'mdot' });
      if (!small) d.note(m.xmin, -m.rAt(m.xmin) * 0.5, 30, 10, 'Injector face', {});
      d.dim([m.xmin, -ro], [m.xmax, -ro], -28, 'Chamber and nozzle ' + C.mmT(m.xmax - m.xmin, 0), { along: 'x' });
      d.note((m.xmin + m.xmax) / 2, small ? ro : m.rAt((m.xmin + m.xmax) / 2) * 0.4, 20, small ? -24 : 0, 'Bore Ø' + C.mmT(2 * m.rAt(m.xmin), 1) + ', ' + fmt(e.mdot * 1e3, 0) + ' g/s', {});
      if (port(m)) d.note(m.xmin, yt, 20, -20, 'Port at ' + mm(port(m).radius, 1) + ' from the axis', {});
    } };
  const streams = { id: 'igheat', title: 'Igniter heat against the main flow', noScale: true, h: 300, sub: () => 'each pair to one scale',
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const e = r.o.engine, t = r.o.torch, W = d.W, w = W - 40; d.frame(0, 0, W, d.H, { pad: [0, 0, 0, 0] });
      const bar = (y, f, col, k) => raw(d, '<rect x="20" y="' + y + '" width="' + Math.max(w * f, 2).toFixed(1) + '" height="26" fill="' + col + '"/>', k), tx = (y, s, o) => val(d, 20, y, s, Object.assign({ a: 'start' }, o));
      tx(18, 'Engine flow: oxygen ' + fmt(e.mdot_ox * 1e3, 0) + ' g/s and fuel ' + fmt(e.mdot_fuel * 1e3, 0) + ' g/s', { b: 1, f: 'of' }); bar(26, e.mdot_ox / e.mdot, OX, 'of'); raw(d, '<rect x="' + (20 + w * e.mdot_ox / e.mdot).toFixed(1) + '" y="26" width="' + (w * e.mdot_fuel / e.mdot).toFixed(1) + '" height="26" fill="' + FU + '"/>');
      if (e.flow_share != null) { bar(60, e.flow_share, HOT, D + 'mdot'); val(d, 28 + Math.max(w * e.flow_share, 2), 78, (t ? 'Torch ' : 'Igniter ') + gs(e.flow_share * e.mdot) + ', ' + fmt(100 * e.flow_share, 2) + ' % of it', { a: 'start', f: D + 'mdot' }); }
      if (e.heat_need != null && e.power != null) {
        const need = e.heat_need * e.mdot, f = e.power / need; tx(126, 'Heat to bring all of it to ' + C.T(e.T_ignite) + ': ' + fmt(need / 1e3, 0) + ' kW', { b: 1, f: 'igniter.T_ignite' }); bar(134, 1, '#9aa3b2', 'igniter.T_ignite');
        bar(168, Math.min(1, f), HOT, D + 'eta_cstar'); val(d, 28 + Math.max(w * Math.min(1, f), 2), 186, (t ? 'Torch gives ' : 'Igniter gives ') + fmt(e.power / 1e3, 1) + ' kW', { a: 'start' });
        tx(232, 'So it can heat ' + fmt(100 * e.heat_share, 1) + ' % of the flow that far.', { b: 1 }); tx(250, 'Flame spread is not calculated.', { c: 'soft' });
      } else tx(140, 'The heat the main flow needs is not calculated here.', { c: 'soft' });
    } };
  const lateT = { lim: o => o.delay.delay_limit, p: (o, t) => ambient(o) + o.delay.collect * t * o.delay.bound_per_kg };
  const lateChart = { id: 'iglate', title: 'Pressure if it lights late', noScale: true, h: 300, sub: () => 'all of it burning at once, even pressure',
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const o = r.o, l = o.delay, P = v => KIND.P.to(v), hiT = Math.max(l.delay || 0, l.delay_limit) * 1.8, k = 1e3, hi = P(Math.max(lateT.p(o, hiT), l.p_limit)) * 1.08, pc = m.cfg.operating.pc;
      d.frame(0, 0, hiT * k, hi, { free: true, pad: [28, 24, 44, 60] }); d.ticks({ x: 'Delay to burning, ms', y: ku('P') + '(abs)' });
      box(d, 0, P(l.p_limit), hiT * k, hi, 'rgba(220,38,38,.1)', { c: 'none' }); d.path([[0, P(l.p_limit)], [hiT * k, P(l.p_limit)]], { c: 'bad', dash: '6 4', f: 'igniter.p_limit' }); d.text(0.02 * hiT * k, P(l.p_limit) + hi * 0.025, 'Limit ' + Pa(l.p_limit), { a: 'start', c: 'bad', f: 'igniter.p_limit' });
      if (Math.abs(pc - l.p_limit) > 1) { d.path([[0, P(pc)], [hiT * k, P(pc)]], { c: 'soft', dash: '2 4' }); d.text(hiT * k, P(pc) - hi * 0.05, 'Steady ' + Pa(pc), { a: 'end', c: 'soft' }); }
      d.path([[0, P(ambient(o))], [hiT * k, P(lateT.p(o, hiT))]], { c: 'ink', w: 2.2 });
      line(d, [l.delay_limit * k, 0], [l.delay_limit * k, P(l.p_limit)], 'var(--crit)', 1.2, '4 3'); d.note(l.delay_limit * k, P(l.p_limit) * 0.2, 20, 0, 'Limit reached at ' + fmt(l.delay_limit * k, 2) + ' ms', {});
      if (l.checked) { const x = l.delay * k, y = P(l.p_bound); d.circle(x, y, 0.001, {}); d.note(x, y, 2, -104, fmt(x, 2) + ' ms: ' + (d.W < 520 ? '' : fmt(l.mass * 1e3, 2) + ' g, ') + Pa(l.p_bound) + (d.W < 520 ? '' : '(abs)'), { f: 'igniter.delay' }); d.drag(x, y, { axis: 'x', f: 'igniter.delay', on: (v, done) => { if (done) V.set('igniter.delay', Math.max(1e-5, Math.round(v * 100) / 1e5)); } }); }
      else d.textPx(d.W / 2, d.H / 2, 'No delay entered: late ignition is not checked', { c: 'bad', f: 'igniter.delay' });
    } };
  let tl_ = null;      /* the moment of the filling chamber, s */
  const lateEnd = o => (o.delay.delay || o.delay.delay_limit) * 1.15;
  const lateFill = { id: 'igfillc', title: 'Propellant collecting', h: 300, play: { range: m => { const r = res(m); return r.why ? [0, 0] : [0, lateEnd(r.o)]; }, get: () => tl_, set: v => { tl_ = v; }, s: 7 }, sub: () => 'shade shows amount, not place',
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const o = r.o, l = o.delay, end = l.delay || l.delay_limit, t = Math.max(0, Math.min(end, tl_ == null ? end : tl_)), p = lateT.p(o, t), top = Math.max(lateT.p(o, end), l.p_limit), ro = outer(m, m.xmin), over = p > l.p_limit * 1.0001;
      d.frame(m.xmin, -ro, m.xmax, ro, { pad: [46, 20, 46, 20] }); engine2(d, m, '#f4f6f9');
      raw(d, '<path d="' + m.gxs.map(x => [x, m.rAt(x)]).concat(m.gxs.slice().reverse().map(x => [x, -m.rAt(x)])).map((a, i) => (i ? 'L' : 'M') + d.X(a[0]).toFixed(1) + ' ' + d.Y(a[1]).toFixed(1)).join('') + 'Z" fill="' + (over ? '#dc2626' : '#8b5cf6') + '" opacity="' + (0.75 * p / top).toFixed(2) + '"/>');
      d.textPx(d.W / 2, 18, fmt(t * 1e3, 2) + ' ms without burning: ' + fmt(l.collect * t * 1e3, 2) + ' g collected', { b: 1, f: 'igniter.delay' });
      val(d, d.W / 2, d.H - 26, 'Burnt at once now: ' + Pa(p) + '(abs)', { b: 1, c: over ? 'bad' : 'ink' });
      d.textPx(d.W / 2, d.H - 8, 'Full flow ' + fmt(l.collect * 1e3, 0) + ' g/s into ' + fmt(l.volume * 1e6, 0) + ' cm³', { c: 'soft' });
    } };

  /* ================================================ 8.3 ================================================ */
  let ts_ = null;      /* the moment of the start, s */
  const valves = m => { const f = m.cfg.feed_system; return (f && f.start) || null; };
  const startEnd = m => { const r = res(m); if (r.why) return 0; const w = (started(m) || {}).times || {}; return 1.12 * Math.max(r.o.off, r.o.ready, w.t_90 || 0, w.t_ignition || 0); };
  const sNow = m => Math.max(0, Math.min(startEnd(m), ts_ == null ? ((started(m) || {}).times || {}).t_90 || res(m).o.off / 2 : ts_));
  const play3 = { range: m => [0, startEnd(m)], get: () => ts_, set: v => { ts_ = v; }, s: 10 };
  const timeline = { id: 'igstart', title: 'Start on one time axis', noScale: true, wide: true, h: 420, play: play3, sub: m => (started(m) ? 'from the start run' : valves(m) ? 'press Run the start to see when propellant arrives' : 'add valve times to see the main valves'),
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const w = (started(m) || {}).times, run = started(m), v = valves(m), c = r.o.torch && r.o.torch.times, dv = r.v, small = d.W < 520, hi = startEnd(m) * 1e3, k = 1e3, list = [], end = hi;
      const add = (long, short, a, b, col, f, t) => { if (a != null) list.push([small ? short : long, a * k, Math.min(end, b * k), col, f, t]); };
      if (c) { add('Spark, until it lights', 'Spark', dv.spark_on, c.lights, '#f59e0b', D + 'spark_on'); add('Torch oxygen valve', 'Torch O₂', dv.ox_open, dv.off, OX, D + 'ox_open'); add('Torch fuel valve', 'Torch fuel', dv.fuel_open, dv.off, FU, D + 'fuel_open'); add('Torch burning', 'Torch lit', c.lights, dv.off, HOT, D + 'off', small ? '' : 'off ' + fmt(dv.off * 1e3, 0) + ' ms'); }
      else add('Igniter burning', 'Igniter', r.o.ready, r.o.off, HOT, D + 'fire_at', small ? '' : 'off ' + fmt(r.o.off * 1e3, 0) + ' ms');
      if (v) { add('Main fuel valve open', 'Fuel valve', v.fuel.open_at, end / k, '#e9b98c', 'feed_system.start.fuel.open_at'); add('Main oxidiser valve open', 'Ox valve', v.ox.open_at, end / k, '#a9c6ee', 'feed_system.start.ox.open_at'); }
      if (w) { add('Fuel in the chamber', 'Fuel in', w.arrives.fuel, end / k, FU, '', w.arrives.fuel == null ? '' : fmt(w.arrives.fuel * k, 0) + ' ms'); add('Oxidiser in the chamber', 'Ox in', w.arrives.ox, end / k, OX, '', w.arrives.ox == null ? '' : fmt(w.arrives.ox * k, 0) + ' ms'); add('Engine burns', 'Burns', w.t_ignition, end / k, '#7c3aed', '', w.t_ignition == null ? '' : fmt(w.t_ignition * k, 0) + ' ms'); }
      const bottom = run ? d.H - 150 : d.H - 40; rows(d, list, hi, { bottom, right: 20 }); axisT(d, d.H - 36, hi);
      if (run) strip(d, run.t.map(x => x * k), run.series.pc.map(x => KIND.P.to(x)), bottom + 14, d.H - 40, KIND.P.to(Math.max(...run.series.pc)), '#7c3aed', small ? 'Chamber' : 'Chamber pressure', '');
      const t = sNow(m); cursor(d, t * k, hi, 22, d.H - 36, x => { ts_ = x; });
      d.textPx(6, 16, 'At ' + fmt(t * k, 0) + ' ms', { a: 'start', b: 1 });
      if (w && w.t_unchoke != null && w.t_unchoke * k < hi) { const x = w.t_unchoke * k; line(d, [x, 0], [x, 1], 'var(--crit)', 1.2, '4 3'); d.textPx(d.X(x) + 5, 16, 'Torch no longer choked ' + fmt(x, 0) + ' ms', { a: 'start', c: 'bad' }); }
    } };
  const engineAt = { id: 'igstate', title: 'Engine at that moment', wide: true, h: 280, play: play3, sub: () => 'torch beside the engine, shade shows what has arrived',
    draw(d, m) {
      const r = res(m); if (r.why) return r.why; const run = started(m), w = (run || {}).times, v = valves(m), dv = r.v, t = sNow(m), ro = outer(m, m.xmin), c = r.o.torch && r.o.torch.times;
      const burns = w && w.t_ignition != null && t >= w.t_ignition, has = s => w && w.arrives[s] != null && t >= w.arrives[s], lit = t >= r.o.ready && t < r.o.off;
      const g = r.o.torch && sizes(r), len = g ? g.L + g.th + g.lt : 0, x0 = g ? m.xmin - 14 - len + g.th : m.xmin;
      d.frame(g ? x0 - g.th : m.xmin, -ro, m.xmax, ro, { pad: [44, 24, 40, 24] }); engine2(d, m, burns ? '#fb923c' : has('fuel') && has('ox') ? '#c4b5fd' : has('fuel') ? '#f3d3b4' : has('ox') ? '#cfe0f8' : '#f4f6f9');
      if (g) { section(d, m, g, { ox: t >= c.arrive_ox && t < dv.off, fuel: t >= c.arrive_fuel && t < dv.off, spark: t >= dv.spark_on && t < c.lights, hot: t >= c.lights && t < dv.off ? 1 : 0 }, [x0, 0]); d.textPx(d.X(x0 + g.L / 2), d.Y(-(g.R + g.tw)) + 18, lit ? 'Torch lit' : t >= r.o.off ? 'Torch off' : 'Torch not ready', { f: D + 'off' }); }
      const pc = run && C.interp(run.t, run.series.pc, t), state = !w ? 'Run the start to see the chamber' : burns ? 'Engine burns' : has('fuel') && has('ox') ? 'Both propellants in, not yet burning' : has('fuel') ? 'Fuel in the chamber' : has('ox') ? 'Oxidiser in the chamber' : v && t >= Math.min(v.fuel.open_at, v.ox.open_at) ? 'Main lines filling' : 'Chamber empty';
      d.textPx(d.W / 2, 18, 'At ' + fmt(t * 1e3, 0) + ' ms: ' + state, { b: 1 }); if (run) d.textPx(d.W / 2, d.H - 10, 'Chamber pressure ' + Pa(pc) + '(abs)', { c: 'soft' });
    } };

  /* ================================================ the picture of the engine (js/focus.js) ================================================ */
  /* the torch beside the injector face at the scale of the engine: its port is not in the design */
  const at0 = (m, g) => [m.x0inj - g.L - g.lt - 2, 0], room = (m, W) => { const r = torch(m); return [0, 0, 0, W < 560 ? 30 : r.why ? 80 : 130]; };
  const beam = (d, m, r, hot) => { const e = d.e, g = sizes(r), k = e.s * 1, [x, y] = at0(m, g); section(d, m, g, { ox: 1, fuel: 1, hot }, [x, y]); const X0 = e.X(m.xmin), X1 = e.X(m.xmin + 0.3 * (m.xmax - m.xmin)), h = e.s * g.rt, h2 = 3 * h; d.raw('<path d="M' + X0 + ' ' + (e.cy - h) + 'L' + X1 + ' ' + (e.cy - h2) + 'V' + (e.cy + h2) + 'L' + X0 + ' ' + (e.cy + h) + 'Z" fill="#f97316" opacity="' + 0.55 * (hot ? 1 : 0) + '"/><path d="M' + e.X(m.x0inj) + ' ' + e.cy + 'H' + X0 + '" stroke="' + (hot ? '#f97316' : '#e6ecf5') + '" stroke-width="' + Math.max(3, 2 * h) + '"/>'); };
  const ghost = d => { const e = d.e, w = Math.min(70, e.left - 14); d.raw('<rect x="' + (e.left - w - 4) + '" y="' + (e.cy - 15) + '" width="' + w + '" height="30" rx="3" fill="#ffffff22" stroke="#fff" stroke-dasharray="5 4"/>'); };
  const Gx = (m, k) => { const g = sizes(torch(m)), [x] = at0(m, g); return { g, x: x + k * g.L }; };
  const pageF = (ids, tags, o) => C.focus && C.focus.add(ids, { room, note: m => (torch(m).why ? '' : 'torch at the scale of the engine, its place is not set'), draw: (d, m) => { const r = torch(m); if (r.why) { if (!dev(m) || isT(m)) ghost(d); return; } if (o && o.fill) { const t = o.fill(m); if (t) d.raw('<path d="' + m.cx.map((x, i) => (i ? 'L' : 'M') + d.X(x).toFixed(1) + ' ' + d.Y(m.cr[i]).toFixed(1)).concat(m.cx.map((x, i) => 'L' + d.X(x).toFixed(1) + ' ' + d.Y(-m.cr[i]).toFixed(1)).reverse()).join('') + 'Z" fill="' + t + '"/>'); } beam(d, m, r, o && o.cold ? 0 : 0.8); },
    tags: m => { const r = res(m); if (r.why || !r.o.torch) return [{ t: r.why === ADD ? 'No igniter yet' : 'Igniter', v: r.why === ADD ? 'it goes here' : r.why || ({ pyro: 'Pyrotechnic charge', hypergol: 'Hypergolic' }[r.v.kind] || 'Spark in the chamber'), at: e => [e.left - 30, e.cy - 15] }, { t: 'Chamber', v: Pa(m.t1.perf.pc), x: m.xmin + 0.35 * (m.xmax - m.xmin), r: 0.3 * m.rAt(m.xmin) }]; return tags(m, r, r.o, r.o.torch).filter(Boolean); } });
  const noz = (m, r) => { const g = sizes(r); return { x: m.x0inj - g.lt, r: g.rt }; }, body = (m, r, k) => { const g = sizes(r); return { x: at0(m, g)[0] + (k == null ? 0.5 : k) * g.L, r: g.R }; }, ch = (m, k) => ({ x: m.xmin + k * (m.xmax - m.xmin), r: 0.3 * m.rAt(m.xmin) });
  pageF('igniter 8.1', (m, r, o, t) => [{ t: 'Torch flow', v: gs(t.mdot || r.v.mdot), ...body(m, r), f: D + 'mdot' }, { t: 'Torch gas', v: C.T(t.T_mix), ...noz(m, r) }, { t: 'Torch pressure', v: Pa(t.pc), ...body(m, r), low: true, f: D + 'pc' }, { t: 'Torch throat', v: 'Ø' + mm(t.throat.d), ...noz(m, r), low: true }, { t: 'Chamber when it runs', v: Pa(m.t1.perf.pc), ...ch(m, 0.45), low: true }]);
  pageF('8.1/size', (m, r, o, t) => [{ t: 'Oxygen orifice', v: 'Ø' + mm(t.d_orifice.ox) + ', ' + gs(t.flows.ox), ...body(m, r, 0), f: D + 'p_ox' }, { t: 'Torch throat', v: 'Ø' + mm(t.throat.d), ...noz(m, r) }, { t: 'Fuel at the spark', v: 'Ø' + mm(t.d_orifice.core) + ', ' + gs(t.flows.core), ...body(m, r, 0), low: true, f: D + 'of_core' }, t.d_orifice.coolant > 0 && { t: 'Cooling fuel', v: 'Ø' + mm(t.d_orifice.coolant) + ', ' + gs(t.flows.coolant), ...body(m, r, 0.84), low: true }]);
  pageF('8.1/spark', (m, r, o, t) => [{ t: 'Spark', v: fmt(r.v.spark_energy * 1e3, 0) + ' mJ, ' + fmt(r.v.spark_rate, 0) + ' per second', ...body(m, r, 0.18), f: D + 'spark_energy' }, { t: 'O/F at the spark', v: fmt(t.spark.of_core, 1), ...body(m, r, 0.3), low: true, f: D + 'of_core' }, t.spark.margin != null && { t: 'Over the limit that lights', v: '×' + fmt(t.spark.margin, 1), ...body(m, r, 0.6), low: true, bad: t.spark.margin < t.spark.scatter }], { cold: 1 });
  pageF('8.1/time', (m, r, o, t) => [{ t: 'Oxygen arrives', v: ms(t.times.arrive_ox), ...body(m, r, 0) }, { t: 'Lights', v: ms(t.times.lights), ...body(m, r, 0.18), f: D + 'spark_rate' }, { t: 'Ready', v: ms(t.times.ready), ...noz(m, r) }, { t: 'Fuel arrives', v: ms(t.times.arrive_fuel), ...body(m, r, 0), low: true }, { t: 'Torch off', v: fmt(o.off * 1e3, 0) + ' ms', ...body(m, r, 0.9), low: true, f: D + 'off' }]);
  const late = m => { const r = res(m), l = r.o && r.o.delay; return l && l.delay != null ? [{ t: 'Unburnt at ' + fmt(l.delay * 1e3, 2) + ' ms', v: fmt(l.collect * l.delay * 1e3, 2) + ' g', ...ch(m, 0.3) }, { t: 'If it all burns at once', v: Pa(lateT.p(r.o, l.delay)), ...ch(m, 0.3), low: true, bad: lateT.p(r.o, l.delay) > l.p_limit }] : []; };
  pageF('8.2 8.2/heat', (m, r, o) => [{ t: 'Torch', v: gs(o.torch.mdot || r.v.mdot) + (o.engine.flow_share != null ? ', ' + fmt(100 * o.engine.flow_share, 1) + ' % of the flow' : ''), ...body(m, r), f: D + 'mdot' }, o.engine.heat_share != null && { t: 'Can heat of the flow', v: fmt(100 * o.engine.heat_share, 1) + ' %', x: m.xmin + 8, r: 2 }, { t: 'Engine flow', v: kd('M', m.t1.perf.mdot, 3) + ' ' + ku('M'), ...ch(m, 0.5) }].concat(C.focus.id() === '8.2' ? late(m) : []));
  pageF('8.2/late', (m, r, o) => late(m).concat({ t: 'Longest delay within the limit', v: fmt(o.delay.delay_limit * 1e3, 2) + ' ms', ...ch(m, 0.7) }, { t: 'Limit', v: Pa(o.delay.p_limit), ...ch(m, 0.7), low: true }), { fill: () => 'rgba(167,139,250,.55)' });
  pageF('8.3', (m, r, o) => { const w = (started(m) || {}).times, v = valves(m); return [{ t: 'Torch ready', v: ms(o.ready), ...noz(m, r) }, w && w.t_ignition != null ? { t: 'Engine burns', v: ms(w.t_ignition), ...ch(m, 0.4) } : { t: 'Engine start', v: v ? 'press Run the start' : 'needs a feed system', ...ch(m, 0.4) }, { t: 'Torch off', v: fmt(o.off * 1e3, 0) + ' ms', ...body(m, r, 0.5), low: true, f: D + 'off' }, w && w.arrives.fuel != null && { t: 'Fuel arrives', v: ms(w.arrives.fuel), x: m.xmin, r: 0.5 * m.rAt(m.xmin), low: true }, w && w.arrives.ox != null && { t: 'Oxidiser arrives', v: ms(w.arrives.ox), x: m.xmin, r: 0.8 * m.rAt(m.xmin), low: true }]; }, { fill: m => { const w = (started(m) || {}).times; return w && w.t_ignition != null ? 'rgba(251,146,60,.55)' : null; } });

  /* ================================================ the pages ================================================ */
  /* with no igniter one view says how to add one. A charge has no torch inside: its heat release stands in place of the torch views */
  const pages = (first, rest, charges) => [Object.assign({}, first, { when: m => !dev(m) || isT(m) || !charges })].concat((rest || []).map(v => Object.assign({}, v, { when: m => !!dev(m) && (isT(m) || !charges) })), charges ? [charge] : []);
  V.add('8.1', pages(cut('igcut', 'Torch cut along its axis'), [cad], true));
  V.add('8.1/size', pages(cut('igcutf', 'Flows into the torch', { flows: true }), [holes, levels], true));
  V.add('8.1/spark', pages(sparkCut, [sparkBore], true));
  V.add('8.1/time', pages(filling, [moment], true));
  /* a charge has no torch to set beside the engine */
  const torchOnly = { when: m => !!dev(m) && isT(m) };
  V.add('8.2', [Object.assign({}, beside, { when: m => !dev(m) || isT(m) }), Object.assign({}, streams, { when: m => !!dev(m) }), Object.assign({}, lateChart, { when: m => !!dev(m) })]);
  V.add('8.2/heat', [streams, Object.assign({}, beside, torchOnly)]);
  V.add('8.2/late', pages(lateChart, [lateFill], false));
  V.add('8.3', pages(timeline, [engineAt], false));

  /* a label of an igniter input goes to its box in the card */
  document.addEventListener('click', e => {
    const f = e.target.closest && e.target.closest('#vx [data-f^="igniter."],#vx [data-f^="feed_system."]'); if (!f || e.target.closest('[data-drag]')) return; const i = q('[data-fp="' + f.dataset.f.split(' ')[0] + '"]'); if (i && i.offsetParent) { i.focus(); if (i.select) i.select(); }
  });
})(CAE);
