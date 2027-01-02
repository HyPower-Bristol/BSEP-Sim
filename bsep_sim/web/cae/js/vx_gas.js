// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 1, Combustion (see js/views.js). Where the propellants go, what they are at each point, what the gas is along the engine and over O/F,
   and what the engine looks like at other operating points. Charts along the engine are drawn in a free frame with x in mm and y in px from the bottom, so that they
   line up with the wall drawn above them. Property and saturation values come from server tasks only. */
(function (C) {
  const V = C.views, { A } = C, OX = '#3b7dd8', FU = '#c9702b', G0 = 9.80665;
  const short = { IPA: 'IPA', ETHANOL: 'ethanol', METHANE: 'methane', RP1: 'RP-1', LOX: 'LOx', N2O: 'N2O', WATER: 'water' }, nm = n => short[n] || n;
  const fuelOf = m => m.cfg.operating.fuel || 'IPA', oxOf = m => m.cfg.operating.oxidizer || 'LOX', pairOf = m => oxOf(m) + '/' + fuelOf(m), cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const pairName = p => p.split('/').map(nm).join(' / ');
  const other = () => (C.compare && C.compare.model()) || null, each = m => [C.model || m, other()].filter(Boolean);      /* one scale for both designs: the same two whichever of them is being drawn */
  const jacket = m => [].concat(m.cfg.cooling || [])[0] || null, circ = m => (m.t2 && m.t2.circuits && m.t2.circuits[0]) || null;
  const bar = (pa, dp) => C.barT(pa / 1e5, dp === undefined ? (pa > 1e7 ? 0 : pa >= 2e5 ? 1 : 2) : dp, '(abs)'), flow = v => C.flowT(v, v < 10 ? 3 : 1), dia = v => 'Ø' + C.mmT(v, 1);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  /* ---------------- server tasks ---------------- */
  /* a result, or a short sentence while there is none */
  const task = (m, id, name, params, label) => { const t = m.task(id, name, params, { run: true, label, stage: 'combustion' });  return t && t.d ? t.d : t && t.err ? t.err : 'Calculating'; };
  const props = (m, kind) => task(m, 'cb-' + kind, 'propellant_data', { kind }, 'Propellant data');
  const propRow = (m, kind) => { const d = props(m, kind); return typeof d === 'string' ? null : d.rows.find(r => r.used) || null; };
  const products = m => task(m, 'gasprod', 'gas_products', {}, 'Combustion products');
  /* the O/F span of the sweeps, as the cards of this stage take it: around the best O/F of the pair */
  const ofSpan = (m, n) => {
    const o = m.cfg.operating; let best = null;
    if (!o.user_fuel && !o.user_oxidizer) { const d = task(m, 'cb-own', 'propellant_compare', { pairs: [pairOf(m)], basis: 'isp_amb', curve: 2, own: true }, 'Best O/F'); if (d === 'Calculating') return d; best = typeof d === 'string' || d.rows[0].error ? null : d.rows[0].of; }
    const lo = best ? Math.min(0.4 * best, 0.9 * o.of) : 0.6 * o.of, hi = best ? Math.max(1.25 * best, 1.1 * o.of) : 1.5 * o.of;
    return Array.from({ length: n }, (_, i) => +(lo + (hi - lo) * i / (n - 1)).toFixed(3));
  };
  const geoSweep = (m, id, axes) => task(m, id, 'sweep', { axes, geometry: true }, 'Sizes at other points');
  const ofRows = m => { const l = ofSpan(m, 25); return typeof l === 'string' ? l : geoSweep(m, 'vx-of', { of: l }); };
  /* low, the open design and high chamber pressure, each with its sizes */
  const points = m => {
    const o = m.cfg.operating; let lo, hi;
    { const d = task(m, 'cb-sw-pc', 'sweep', { name: 'pc' }, 'Sweep'); if (typeof d === 'string') return d; const v = d.rows.map(r => r.pc_bar); lo = Math.min(...v); hi = Math.max(...v); }
    const now = o.pc / 1e5, l = [...new Set([lo, now, hi].map(v => +v.toFixed(3)))].sort((a, b) => a - b), d = geoSweep(m, 'vx-ppc', { pc: l });
    return typeof d === 'string' ? d : d.rows.map(r => ({ r, mine: Math.abs(r.pc_bar - now) < 2e-3, name: bar(r.pc_bar * 1e5, 0) }));
  };

  /* ---------------- drawing helpers ---------------- */
  /* a frame in px: x to the right, y up from the bottom. With x0 and x1 the x axis is in mm or in the unit of a chart, between the paddings */
  const px = (d, x0, x1, l, r) => { d.frame(x0 == null ? 0 : x0, 0, x1 == null ? d.W : x1, d.H, { free: true, pad: [0, r || 0, 0, l || 0] }); d.sy = 1; d.oy = d.H; return d; };
  const X = (d, v) => (v - d.ox) / d.s + d.x0, Y = (d, top) => (d.oy - top) / d.sy + d.y0;      /* from px to the frame */
  const txt = (d, x, top, t, o) => d.text(X(d, x), Y(d, top), t, o);
  const line = (d, l, o) => d.path(l.map(p => [X(d, p[0]), Y(d, p[1])]), o);      /* points in px */
  const box = (d, x, top, w, h, o) => line(d, [[x, top], [x + w, top], [x + w, top + h], [x, top + h]], Object.assign({ close: true }, o));
  const head = (x, y, a, s) => [[x, y], [x - s * Math.cos(a - 0.45), y - s * Math.sin(a - 0.45)], [x - s * Math.cos(a + 0.45), y - s * Math.sin(a + 0.45)]];
  /* a flow: a line of width w through px points, with an arrow head at its end */
  const pipe = (d, l, col, w, f, same) => { const a = l[l.length - 2], b = l[l.length - 1], an = Math.atan2(b[1] - a[1], b[0] - a[0]), s = Math.max(8, w * 2.2), end = [b[0] - s * 0.8 * Math.cos(an), b[1] - s * 0.8 * Math.sin(an)]; line(d, l.slice(0, -1).concat([end]), { c: col, w, f, same }); line(d, head(b[0], b[1], an, s), { fill: col, c: 'none' }); };
  const nice = (lo, hi, n) => { const s0 = (hi - lo) / n || 1, p = Math.pow(10, Math.floor(Math.log10(s0))), s = [1, 2, 2.5, 5, 10].map(k => k * p).find(k => k >= s0 * 0.999), t = []; for (let v = Math.ceil(lo / s - 1e-6) * s; v <= hi + s * 1e-6; v += s) t.push(+v.toPrecision(9)); return t; };
  /* a panel of a chart between the px lines top and top + h: grid, numbers at the left and a name. Returns value -> frame y */
  const panel = (d, top, h, lo, hi, name, o) => {
    o = o || {}; const l = d.X(d.x0), r = d.X(d.x1), f = v => Y(d, top + h - (v - lo) / (hi - lo) * h);
    nice(lo, hi, o.n || 3).forEach(v => { d.raw('<path d="M' + l + ' ' + d.Y(f(v)) + 'H' + r + '" stroke="var(--grid)" fill="none"/>'); d.textPx(l - 5, d.Y(f(v)) + 4, String(v), { a: 'end', sz: 11, c: 'soft' }); });
    d.raw('<path d="M' + l + ' ' + top + 'V' + (top + h) + 'H' + r + '" stroke="var(--axis)" fill="none"/>'); d.textPx(l + 6, top - 5, name, { a: 'start', c: 'soft' }); return f;
  };
  const xaxis = (d, top, vals, fm, name) => { vals.forEach(v => { d.raw('<path d="M' + d.X(v) + ' ' + top + 'v4" stroke="var(--axis)" fill="none"/>'); d.textPx(d.X(v), top + 16, fm(v), { sz: 11, c: 'soft' }); }); d.textPx((d.X(d.x0) + d.X(d.x1)) / 2, top + 31, name, { c: 'soft' }); };

  /* ---------------- the engine, cut, both halves ---------------- */
  const outer = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  const cut = (d, m, f) => {
    const a = m.xmin, b = m.xmax, w = V.wall(m, a, b); if (d.other) { d.path(w, { c: 'ink' }); d.path(w.map(p => [p[0], -p[1]]), { c: 'ink' }); return; }
    V.layers(d, m, a, b); const low = f_ => w.map(p => [p[0], -f_(p)]), inner = p => p[1], out_ = p => outer(m, p[0]);
    d.path([[a, 0]].concat(low(inner), [[b, 0]]), { fill: V.COL.gas, c: 'none' }); d.path(low(inner).concat(low(out_).reverse()), { fill: '#dcc3b4', c: 'none' });
    d.path(w.map(p => [p[0], -p[1]]), { c: 'ink', w: 1.4 }); d.path(w.map(p => [p[0], -outer(m, p[0])]), { c: 'ink', w: 0.9 });
    d.path([[a - 16, -outer(m, a)], [a, -outer(m, a)], [a, outer(m, a)], [a - 16, outer(m, a)]], { fill: '#b9c0cb', c: 'none', f }); d.axis();
  };
  /* numbered points on a picture with their list under it, so that long labels never crowd the drawing. l: [px, py, text, colour, f] */
  const dots = (d, l, top) => {
    const cols = l.wide ? 1 : d.W > 700 ? 2 : 1, n = Math.ceil(l.length / cols);
    l.forEach((p, i) => { const dot = (x, y) => d.raw('<circle cx="' + x + '" cy="' + y + '" r="8.5" fill="' + p[3] + '" stroke="#fff" stroke-width="1.5"/><text x="' + x + '" y="' + (y + 4) + '" text-anchor="middle" style="font-size:11px;fill:#fff;stroke:none" font-weight="600">' + (i + 1) + '</text>', p[4]); dot(p[0], p[1]); const x = 14 + Math.floor(i / n) * (d.W / cols), y = top + (i % n) * 19; dot(x, y); if (other() && d.W < 620) d.textPx(x + 14, y + 4, p[2], { a: 'start', f: p[4] }); else txt(d, x + 14, y + 4, p[2], { a: 'start', f: p[4] }); });
  };
  const lines = (d, count, one) => 19 * (d.W > 700 && !one ? Math.ceil(count / 2) : count);

  /* ---------------- the paths of the propellants ---------------- */
  /* the states of one propellant from its tank to the chamber */
  const states = (m, side) => {
    const o = m.cfg.operating, fuel = side === 'fuel', fd = m.t1.feed && m.t1.feed[side], c = circ(m), j = jacket(m), name = fuel ? fuelOf(m) : oxOf(m), cooled = !!(j && m.S && j.coolant === name), row = propRow(m, side), T0 = (fuel ? o.fuel_T : o.ox_T) || (row && row.T), l = [];
    if (fd && fd.delivery) l.push({ k: 'feed', n: 'Feed delivery', p: fd.delivery, T: T0 });
    if (cooled && c) l.push({ k: 'jin', n: 'Jacket inlet', p: c.p_in, T: c.T_in, note: 'needed' }, { k: 'jout', n: 'Jacket outlet', p: c.p_out, T: c.T_out });
    const inj = fd ? m.t1.perf.pc + fd.injector_dp + (fd.orifice || 0) : null; if (inj) l.push({ k: 'inj', n: 'Ahead of the injector', p: inj, T: cooled && c ? c.T_out : T0 });
    l.push({ k: 'pc', n: 'Chamber', p: m.t1.perf.pc, T: m.t1.perf.tc, gas: true });
    return { l, cooled, name, mdot: fuel ? m.t1.perf.mdot_fuel : m.t1.perf.mdot_ox, f: fuel ? 'fuel fT' : 'ox oT' };
  };
  const stateText = s => s.n + ': ' + bar(s.p) + (s.note ? ' ' + s.note : '') + (s.T ? ', ' + (s.gas ? 'gas ' : '') + C.T(s.T) : '');
  /* both or one of the propellants on the cut engine */
  const pathView = sides => ({
    id: 'path-' + sides.join(''), title: sides.length > 1 ? 'Where each one goes' : sides[0] === 'fuel' ? 'Fuel path' : 'Oxidiser path', wide: true, h: sides.length > 1 ? 390 : 360,
    sub: m => 'cut along the axis, manifolds and feed pipes drawn schematically', x: true, box: m => [m.xmin, 0, m.xmax, outer(m, m.xmin)],
    draw(d, m) {
      const S = sides.map(s => states(m, s)), many = S.length > 1, list = many ? [] : S[0].l, rows = many ? 2 : list.length, foot = lines(d, rows, many) + 14, R = outer(m, m.xmin), pad = [70, 40, foot + 30, 46];
      d.frame(m.xmin - 16, -R, m.xmax, R, { pad }); cut(d, m, 'fuel ox');
      const xa = d.X(m.xmin), xe = d.X(m.xmax), mid = d.Y(0), top = d.Y(R), bot = d.Y(-R), pts = [];
      const rc = (x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) / 2, chanAt = x => [d.X(x), d.Y(rc(x))];
      S.forEach(s => {
        const fuel = s === S[0] && sides[0] === 'fuel', col = fuel ? FU : OX, upper = fuel, ym = upper ? top : bot, sg = upper ? -1 : 1, headX = d.X(m.xmin - 8), y0 = upper ? top - 44 : bot + 24, at = {};
        const j = jacket(m), lo = s.cooled && j.direction !== 'co';      /* counterflow: in at the exit end */
        if (s.cooled) {
          const xin = lo ? m.xmax - 2 : m.xmin + 2, xout = lo ? m.xmin + 2 : m.xmax - 2, yc = upper ? 1 : -1, ch = V.wall(m, m.xmin + 2, m.xmax - 2).map(p => [d.X(p[0]), d.Y(yc * rc(p[0]))]); if (lo) ch.reverse();
          const ip = [d.X(xin), d.Y(yc * rc(xin))], op = [d.X(xout), d.Y(yc * rc(xout))];
          pipe(d, [[ip[0], y0], ip], col, 3, s.f, true); line(d, ch, { c: col, w: 2.6, f: 'cool' }); const k = Math.floor(ch.length / 2); line(d, head(ch[k][0], ch[k][1], Math.atan2(ch[k][1] - ch[k - 1][1], ch[k][0] - ch[k - 1][0]), 11), { fill: col, c: 'none' });
          pipe(d, [op, [headX, op[1]], [headX, mid + sg * 12], [xa + 14, mid + sg * 12]], col, 3, s.f, true);
          at.feed = [ip[0], y0 + 4]; at.jin = [ip[0], ip[1] + sg * 16]; at.jout = [op[0] + (lo ? 24 : -24), op[1]]; at.inj = [headX, mid + sg * 12]; at.pc = [xa + 34, mid + sg * 12];
        } else {
          pipe(d, [[headX, y0], [headX, mid + sg * 12], [xa + 18, mid + sg * 12]], col, 3, s.f, true);
          at.feed = [headX, y0 + 4]; at.inj = [headX, (ym + mid) / 2 + sg * 8]; at.pc = [xa + 36, mid + sg * 12];
        }
        txt(d, (s.cooled ? d.X(lo ? m.xmax - 2 : m.xmin + 2) : headX) + (s.cooled && lo ? -12 : 12), upper ? y0 + 10 : y0 + 2, cap(nm(s.name)) + ' ' + flow(s.mdot) + (s.cooled ? ', through the jacket' : ', straight to the injector'), { a: s.cooled && lo ? 'end' : 'start', b: 1, c: col, f: s.f });
        const q = s.l.find(z => z.k === 'inj');
        if (many) pts.push([...at.inj, cap(nm(s.name)) + ' at the injector: ' + (q ? bar(q.p) + (q.T ? ', ' + C.T(q.T) : '') : 'no feed entered'), col, s.f]);
        else s.l.forEach(q => pts.push([...at[q.k], stateText(q), col, s.f]));
      });
      pts.wide = many; dots(d, pts, d.H - foot + 14);
      if (!S.some(s => s.cooled)) txt(d, xe, bot + 20, jacket(m) ? 'The jacket is cooled with ' + nm(jacket(m).coolant) : 'This design has no cooling jacket', { a: 'end', c: 'soft' });
    }
  });

  /* ---------------- 1.1 flows and tanks ---------------- */
  const burnOf = m => (m.cfg.transient && m.cfg.transient.burn) || null;
  /* a tank as a cylinder seen from the side, height h px */
  const can = (d, x, bottom, w, h, col, f) => { const e = Math.min(9, w * 0.16), top = bottom - h, ell = (y, a, b) => Array.from({ length: 21 }, (_, i) => { const t = a + (b - a) * i / 20; return [x + w / 2 + w / 2 * Math.cos(t), y + e * Math.sin(t)]; }); line(d, [[x, top]].concat(ell(bottom, Math.PI, 0), [[x + w, top]], ell(top, 0, -Math.PI)), { fill: col, c: 'none', f }); line(d, [[x, top]].concat(ell(bottom, Math.PI, 0), [[x + w, top]]), { c: 'ink', w: 1.2 }); line(d, ell(top, 0, 2 * Math.PI), { c: 'ink', w: 1.2, fill: '#ffffff55' }); line(d, ell(top, 0, 2 * Math.PI), { c: 'ink', w: 1.2 }); };
  const flows = {
    id: 'flows', noScale: true, title: 'Flows to the chamber', wide: true, h: 300, sub: m => 'flow widths to one scale, tank heights to one volume scale' + (burnOf(m) ? ' for the ' + fmt(burnOf(m), 1) + ' s burn' : ''),
    draw(d, m) {
      px(d); const p = m.t1.perf, burn = burnOf(m), sides = ['ox', 'fuel'].map(s => { const r = propRow(m, s), md = s === 'fuel' ? p.mdot_fuel : p.mdot_ox, rho = r && r.rho; return { s, n: s === 'fuel' ? fuelOf(m) : oxOf(m), md, rho, q: rho ? md / rho * 1000 : null, vol: rho && burn ? md * burn / rho * 1000 : null, col: s === 'fuel' ? FU : OX, f: s === 'fuel' ? 'fuel' : 'ox' }; });
      const W = d.W, narrow = W < 560, vmax = Math.max(0, ...each(m).flatMap(g => ['ox', 'fuel'].map(s => { const r = propRow(g, s), b = burnOf(g); return r && r.rho && b ? (s === 'fuel' ? g.t1.perf.mdot_fuel : g.t1.perf.mdot_ox) * b / r.rho * 1000 : 0; }))), mmax = Math.max(...each(m).map(g => g.t1.perf.mdot));
      const cw = narrow ? 44 : 70, xt = narrow ? 8 : 40, xm = W * (narrow ? 0.66 : 0.62), xc = W - (narrow ? 78 : 190), k = 46 / mmax, mid = d.H / 2, ys = [mid - 70, mid + 70];
      sides.forEach((s, i) => {
        const bottom = i ? d.H - 20 : mid - 14, hmax = mid - 66, h = s.vol ? Math.max(10, s.vol / vmax * hmax) : 30, y = ys[i], w = Math.max(3, s.md * k), yin = mid + (i ? 1 : -1) * w / 2 * 0.98, x0 = xt + cw;
        can(d, xt, bottom, cw, h, s.col, s.f);
        const ymid = bottom - h / 2;
        line(d, [[x0, ymid], [x0 + 14, ymid], [x0 + 14, y], [xm - 50, y], [xm, yin], [xc, yin]], { c: s.col, w, f: s.f, same: false });
        const tx = x0 + (narrow ? 20 : 30), below = i ? 1 : -1, ty = y + below * (w / 2 + 14);
        txt(d, tx, i ? ty : ty - 17, cap(nm(s.n)) + ' ' + flow(s.md), { a: 'start', b: 1, f: s.f });
        txt(d, tx, i ? ty + 17 : ty, (s.q == null ? 'no density held' : fmt(s.q, 2) + ' L/s') + (s.vol == null ? '' : ', ' + fmt(s.vol, 1) + ' L of tank'), { a: 'start', c: 'soft', f: s.f });
      });
      box(d, xc, mid - 36, W - xc - 8, 72, { fill: V.COL.gas, c: 'ink' });
      txt(d, (xc + W - 8) / 2, mid - 12, narrow ? 'Chamber' : 'Into the chamber', { b: 1 }); txt(d, (xc + W - 8) / 2, mid + 7, flow(p.mdot), { f: 'md' }); txt(d, (xc + W - 8) / 2, mid + 25, 'O/F ' + fmt(p.of, 2), { f: 'of' });
    }
  };

  /* ---------------- 1.1 liquid range ---------------- */
  const range = side => ({
    id: 'range-' + side, noScale: true, title: 'Liquid range', wide: true, h: 320, sub: m => 'pressure over temperature for ' + nm(side === 'fuel' ? fuelOf(m) : oxOf(m)) + ', pressure on a log scale',
    draw(d, m) {
      const dat = props(m, side); if (typeof dat === 'string') return dat; const r = dat.rows.find(q => q.used); if (!r || r.error || !isNum(r.boil)) return 'No boiling or critical point is held for this propellant.';
      const s = states(m, side), pts = s.l.filter(q => !q.gas && q.T && q.p);
      const sat = r.boiling || [];
      const tx = v => KIND.T.to(v), ly = v => Math.log10(KIND.P.to(v)), Ts = each(m).flatMap(g => { const st = states(g, side).l.filter(q => !q.gas && q.T); const pr = propRow(g, side); return st.map(q => q.T).concat(pr ? [pr.boil, pr.T_crit] : []); }), Ps = each(m).flatMap(g => states(g, side).l.map(q => q.p).concat([(propRow(g, side) || r).p_crit]));
      const t0 = Math.min(...Ts) - 30, t1 = Math.max(...Ts) + 45, p0 = 0.6e5, p1 = Math.max(...Ps) * 2.2, narrow = d.W < 560;
      const foot = lines(d, pts.length) + 10, plotB = d.H - foot - 36;
      px(d, tx(t0), tx(t1), 52, 14); const yy = v => Y(d, plotB - (ly(v) - ly(p0)) / (ly(p1) - ly(p0)) * (plotB - 22)), R = (a, b, c, e, fill) => d.path([[tx(a), yy(c)], [tx(b), yy(c)], [tx(b), yy(e)], [tx(a), yy(e)]], { fill, c: 'none' });
      const col = side === 'fuel' ? FU : OX, atm = 101325;
      if (sat.length) { const l = sat.filter(q => q[0] > t0 && q[1] > p0); d.path([[t0, p1], [t0, Math.max(p0, l[0][1])], ...l, [r.T_crit, p1]].map(q => [tx(q[0]), yy(q[1])]), { fill: col + '26', c: 'none' }); } R(r.T_crit, t1, r.p_crit, p1, '#8892a626');
      const disp = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].filter(v => v >= KIND.P.to(p0) && v <= KIND.P.to(p1));
      disp.forEach(v => { const y = d.Y(yy(KIND.P.from(v))); d.raw('<path d="M' + d.X(d.x0) + ' ' + y + 'H' + d.X(d.x1) + '" stroke="var(--grid)" fill="none"/>'); d.textPx(d.X(d.x0) - 5, y + 4, String(v), { a: 'end', sz: 11, c: 'soft' }); });
      d.raw('<path d="M' + d.X(d.x0) + ' 20V' + plotB + 'H' + d.X(d.x1) + '" stroke="var(--axis)" fill="none"/>'); d.textPx(4, 13, ku('P') + '(abs)', { a: 'start', c: 'soft' });
      xaxis(d, plotB, nice(d.x0, d.x1, narrow ? 4 : 8), String, 'Temperature, ' + ku('T'));
      d.path([[tx(r.T_crit), yy(p0)], [tx(r.T_crit), yy(p1)]], { c: 'soft', dash: '3 4' }); d.path([[tx(t0), yy(r.p_crit)], [tx(t1), yy(r.p_crit)]], { c: 'soft', dash: '3 4' });
      if (sat.length) d.path(sat.filter(q => q[0] > t0 && q[1] > p0).map(q => [tx(q[0]), yy(q[1])]), { c: 'bad', w: 2.4 });
      txt(d, d.X(tx(t0)) + 8, 34, 'Liquid', { a: 'start', b: 1, c: col }); txt(d, d.X(d.x1) - 6, 34, 'Supercritical', { a: 'end', c: 'soft' });
      /* a number stands at its point. Where two would cover each other, the second steps aside and a line leads back to its true place */
      const seen = []; const list = pts.map(q => { const true_ = [d.X(tx(q.T)), d.Y(yy(q.p))], at = true_.slice(); const step = true_[0] > d.W - 60 ? -20 : 20; while (seen.some(o => Math.hypot(o[0] - at[0], o[1] - at[1]) < 18)) at[0] += step;      /* leftwards by the right edge, so that a number stays on the picture */ seen.push(at); if (at[0] !== true_[0]) { line(d, [true_, at], { c: 'soft', w: 1, same: true }); d.circle(tx(q.T), yy(q.p), 2.5 / d.s, { fill: col, c: 'none' }); } return [at[0], at[1], stateText(q), col, s.f]; });
      seen.forEach(p_ => d.boxes.push([p_[0] - 10, p_[1] - 10, p_[0] + 10, p_[1] + 10]));
      const mark = (T, p, t, dx, dy) => { d.circle(tx(T), yy(p), 4 / d.s, { fill: '#fff', c: 'ink', w: 1.6, same: false }); d.note(tx(T), yy(p), dx, dy, t, {}); };
      mark(r.boil, atm, 'Boils at 1 atm, ' + C.T(r.boil), 14, -8); mark(r.T_crit, r.p_crit, 'Critical point, ' + C.T(r.T_crit) + ', ' + bar(r.p_crit), tx(r.T_crit) > (d.x0 + d.x1) / 2 ? -14 : 14, 24);
      if (sat.length) { const q = sat[Math.floor(sat.length * 0.45)]; d.note(tx(q[0]), yy(q[1]), 26, 18, 'Boiling line', {}); }
      if (pts.length > 1) line(d, pts.map(q => [d.X(tx(q.T)), d.Y(yy(q.p))]), { c: col, w: 1.2, dash: '5 4' });
      dots(d, list, d.H - foot + 14);
    }
  });

  /* ---------------- 1.1 pairs ---------------- */
  const pairList = m => { const S = C.CB_ || {}, all = ['LOX/IPA', 'LOX/ETHANOL', 'LOX/METHANE', 'LOX/RP1', 'N2O/IPA', 'N2O/ETHANOL', 'N2O/METHANE', 'N2O/RP1'], l = S.all ? all.slice() : all.slice(0, 6), o = m.cfg.operating; if (!l.includes(pairOf(m)) && !o.user_fuel && !o.user_oxidizer) l.push(pairOf(m)); return { pairs: l, basis: S.basis || 'isp_amb', curve: 24 }; };
  /* size and tank volume of each pair for the thrust and pressure of the design, from c* and Isp of the comparison */
  const pairSizes = m => {
    const d = task(m, 'cb-pairs', 'propellant_compare', pairList(m), 'Propellant pairs'); if (typeof d === 'string') return d; const p = m.t1.perf, eta = m.cfg.operating.eta_cstar || 1, burn = burnOf(m);
    return d.rows.filter(r => !r.error).map(r => { const At = p.thrust * r.cstar_m_s / (p.pc * G0 * r.isp_amb_s), dt = 2 * Math.sqrt(At / Math.PI) * 1e3, md = p.thrust / (G0 * r.isp_amb_s * eta); return { r, dt, de: dt * Math.sqrt(m.cfg.chamber.eps), md, vol: r.bulk_density && burn ? md * burn / r.bulk_density * 1000 : null, mine: r.pair === pairOf(m) }; });
  };
  const grid = (d, n) => { const cols = d.W > 700 ? n : d.W > 420 ? 4 : 3, rows = Math.ceil(n / cols); return { cols, rows, w: d.W / cols, h: d.H / rows, at: i => [(i % cols + 0.5) * d.W / cols, Math.floor(i / cols) * d.H / rows] }; };
  /* the tank of each pair split into oxidiser and fuel, one volume scale */
  const pairTanks = m => {
    const l = pairSizes(m); if (typeof l === 'string') return l; const ox = props(m, 'ox'), fu = props(m, 'fuel'); if (typeof ox === 'string') return ox; if (typeof fu === 'string') return fu;
    const burn = burnOf(m), rho = (t, n) => { const r = t.rows.find(q => q.name === n); return r && r.rho; };
    return l.map(q => { const [o, f] = q.r.pair.split('/'), ro = rho(ox, o), rf = rho(fu, f), k = burn && ro && rf ? q.md * burn * 1000 / (1 + q.r.of) : 0; return Object.assign({ vox: k * q.r.of / ro, vf: k / rf, ok: !!k }, q); });
  };
  const pairTank = {
    id: 'pair-v', noScale: true, title: 'Tank volume of each pair', wide: true, get h() { return typeof innerWidth === 'number' && innerWidth < 700 ? 640 : 340; },
    sub: m => 'oxidiser (blue) on fuel (orange) at one scale, ' + C.forceT(m.t1.perf.thrust, 0) + ' at ' + bar(m.t1.perf.pc, 0) + (burnOf(m) ? ' for ' + fmt(burnOf(m), 1) + ' s' : '') + ', each at its best O/F, 1-D ideal',
    draw(d, m) {
      const l = pairTanks(m); if (typeof l === 'string') return l; if (!burnOf(m)) return 'No burn time is set for this design.'; px(d); const narrow = d.W < 560, g = grid(d, l.length), vmax = Math.max(...each(m).flatMap(x => { const z = pairTanks(x); return typeof z === 'string' ? [] : z.map(q => q.vox + q.vf); }), 1e-9);
      l.forEach((q, i) => { const [cx, top] = g.at(i), H = g.h - 114, w = Math.min(56, g.w - 40), bot = top + g.h - 74, hf = q.vf / vmax * H, ho = q.vox / vmax * H;
        if (q.ok) { can(d, cx - w / 2, bot, w, hf, q.mine ? FU : FU + '80', 'fuel'); can(d, cx - w / 2, bot - hf, w, ho, q.mine ? OX : OX + '80', 'ox');
          if (hf > 14) txt(d, cx, bot - hf / 2 + 5, fmt(q.vf, 1) + ' L', { b: 1, f: 'fuel' }); if (ho > 14) txt(d, cx, bot - hf - ho / 2 + 5, fmt(q.vox, 1) + ' L', { b: 1, f: 'ox' }); }
        else txt(d, cx, bot - 20, 'no density', { c: 'soft' });
        txt(d, cx, bot + 24, pairName(q.r.pair), { b: q.mine, c: q.mine ? 'mod' : 'ink' });
        txt(d, cx, bot + 41, q.ok ? fmt(q.vox + q.vf, 1) + ' L in all' : '', { b: q.mine });
        txt(d, cx, bot + 57, (narrow ? '' : 'flow ') + flow(q.md), { c: 'soft', f: 'md' }); txt(d, cx, bot + 72, 'throat ' + dia(q.dt), { c: 'soft', f: 'dt' }); });
    }
  };

  /* ---------------- 1.2 the operating point ---------------- */
  const opFlow = {
    id: 'op-flow', title: 'State through the engine', wide: true, h: 390, x: true, sub: () => 'gas values from CEA, equilibrium', box: m => [m.xmin, 0, m.xmax, outer(m, m.xmin)],
    draw(d, m) {
      const g = products(m); if (typeof g === 'string') return g; const p = m.t1.perf, [ch, th, ex] = g.stations, S = ['ox', 'fuel'].map(s => states(m, s)), narrow = d.W < 560, R = outer(m, m.xmin), foot = lines(d, 6) + 16;
      d.frame(m.xmin - 16, -R, m.xmax, R, { pad: [28, 24, foot + 22, 28] }); cut(d, m, 'pc');
      const at = x => [d.X(x), d.Y(0)], xin = m.xmin - 8, xc = (m.xmin + m.xt) / 2;
      d.path([[m.xt, -m.rt], [m.xt, m.rt]], { c: 'mod', dash: '4 3' }); d.path([[m.xmax, -m.rAt(m.xmax)], [m.xmax, m.rAt(m.xmax)]], { c: 'mod', dash: '4 3' });
      d.path([[xc, 0], [m.xt - 1.2 * m.rt, 0]], { c: 'mod', w: 3 }); line(d, head(d.X(m.xt - 1.2 * m.rt) + 9, d.Y(0), 0, 12), { fill: 'var(--mod)', c: 'none' });
      txt(d, d.X(xc), d.Y(0) - 9, flow(p.mdot), { b: 1, f: 'md' });
      const fi = S[1].l.find(q => q.k === 'jin') || S[1].l.find(q => q.k === 'inj'), oi = S[0].l.find(q => q.k === 'inj');
      const list = [
        [...at(xin), cap(nm(S[0].name)) + ' in: ' + flow(S[0].mdot) + (oi ? ' at ' + bar(oi.p) : ''), '#6b7385', 'ox'],
        [d.X(xin), d.Y(0) + 24, cap(nm(S[1].name)) + ' in: ' + flow(S[1].mdot) + (fi ? ' at ' + bar(fi.p) : ''), '#6b7385', 'fuel'],
        [...at(m.xmin + 14), 'Chamber: ' + bar(ch.p_Pa) + ', ' + C.T(ch.T_K) + (narrow ? '' : ', ' + dia(2 * m.rAt(m.xmin))), '#b4531d', 'pc'],
        [...at(m.xt), 'Throat: ' + bar(th.p_Pa) + ', ' + C.T(th.T_K) + (narrow ? '' : ', ' + dia(2 * m.rt)) + ', Mach 1', '#b4531d', 'dt'],
        [...at(m.xmax - 4), 'Exit: ' + bar(ex.p_Pa) + ', ' + C.T(ex.T_K) + (narrow ? '' : ', ' + dia(2 * m.rAt(m.xmax))) + ', Mach ' + fmt(ex.mach, 2), '#b4531d', 'eps'],
        [d.X(m.xmax) - 12, d.Y(0) - 26, 'Thrust ' + C.forceT(p.thrust, 0) + ', sea level ' + SYI + ' ' + fmt(p.isp_sl, 1) + ' s' + (narrow ? '' : ', c* ' + fmt(p.cstar, 0) + ' m/s'), '#2f6f4f', 'thrust eta']];
      dots(d, list, d.H - foot + 12);
    }
  };
  const SYI = 'Isp';
  const opCircles = {
    id: 'op-circ', noScale: true, title: 'Chamber, throat and exit', wide: true, h: 270, sub: () => 'seen along the axis, one scale',
    draw(d, m) {
      px(d); const g = m.t1.geometry, l = [['Chamber', g.d_c, g.A_c, 'contr'], ['Throat', g.d_t, g.A_t, 'dt thrust pc'], ['Exit', g.d_e, g.A_e, 'eps']], w = d.W / 3, dm = Math.max(...each(m).flatMap(x => [x.t1.geometry.d_c, x.t1.geometry.d_e])), k = Math.min(w - 12, d.H - 90) / dm;
      l.forEach(([n, dd, ar, f], i) => { const cx = w * (i + 0.5), cy = d.H / 2 - 8; d.circle(X(d, cx), Y(d, cy), dd * k / 2 / d.s, { fill: n === 'Throat' ? '#fbe6d2' : '#eef0f4', c: n === 'Throat' ? 'mod' : 'ink', w: 1.8, same: false }); txt(d, cx, 20, n, { b: 1 });
        const y = cy + dm * k / 2 + 20; txt(d, cx, y, dia(dd * 1e3), { f }); txt(d, cx, y + 17, fmt(ar * 1e4, 2) + ' cm²', { c: 'soft', f }); });
    }
  };

  /* ---------------- 1.3 the gas along the engine ---------------- */
  const PANELS = [['Gas temperature', 'gas_t', g => x => KIND.T.to(g.T(x)), () => ku('T'), 0], ['Gas pressure', 'pc', g => x => KIND.P.to(g.p(x)), () => ku('P') + '(abs)', 1], ['Mach number', 'mach', g => x => g.M(x), () => '', 2]];
  const gasAlong = {
    id: 'gas-x', noScale: true, title: 'Gas along the engine', wide: true, x: true, h: 640, sub: () => '1-D, CEA, the same solution as on Composition', box: m => [m.xmin, 0, m.xmax, outer(m, m.xmin)],
    draw(d, m) {
      const gas = C.gasAlong(m); if (!gas) return 'The gas along the engine is being worked out.';
      const L = 52, Rp = 20, sc = (d.W - L - Rp) / (Math.max(...each(m).map(g => g.xmax)) - Math.min(...each(m).map(g => g.xmin)) + 16), R = Math.max(...each(m).map(g => outer(g, g.xmin))), eng = Math.min(260, 2 * R * sc), top = 8, mid = top + eng / 2;
      px(d, m.xmin - 16, m.xmax, L, Rp); const k = Math.min(d.s, eng / 2 / R), y = r => Y(d, mid - r * k), prof = V.wall(m, m.xmin, m.xmax);
      d.path(prof.map(p => [p[0], y(p[1])]).concat(prof.slice().reverse().map(p => [p[0], y(-p[1])])), { fill: V.COL.gas, c: 'none' });
      [1, -1].forEach(s => { d.path(prof.map(p => [p[0], y(s * p[1])]), { c: 'ink', w: 1.4 }); d.path(prof.map(p => [p[0], y(s * outer(m, p[0]))]), { c: 'soft', w: 0.8 }); });
      d.path([[m.xmin - 16, y(0)], [m.xmax, y(0)]], { c: 'line', dash: '14 3 2 3', same: true });
      if (k < d.s * 0.98) d.textPx(d.X(m.xmin) + 6, mid - 6, 'radius drawn ' + fmt(k / d.s, 2) + ' times the length scale', { a: 'start', c: 'soft' });
      const xs = prof.map(p => p[0]), gap = 30, h = (d.H - top - eng - 40 - 3 * gap) / 3, narrow = d.W < 560;
      PANELS.forEach(([name, f, fn, unit, dp], i) => {
        const pt = top + eng + gap + i * (h + gap), vals = each(m).flatMap(z => { const g = C.gasAlong(z); return g ? z.cx.map(fn(g)) : []; }), hi = Math.max(...vals) * 1.16, lo = 0, fm = fn(gas), yy = panel(d, pt, h, lo, hi, name + (unit() ? ', ' + unit() : ''));
        d.path(xs.map(x => [x, yy(fm(x))]), { c: 'mod', w: 2.4, f }); d.path([[m.xt, yy(lo)], [m.xt, yy(hi)]], { c: 'line', dash: '3 4', same: true });
        [[m.xmin, 'start', 6], [m.xt, 'start', 6], [m.xmax, 'end', -2]].forEach(([x, a, dx]) => { const v = fm(x); d.circle(x, yy(v), 3 / d.s, { fill: 'var(--mod)', c: 'none' }); txt(d, d.X(x) + dx, d.Y(yy(v)) + (v > 0.7 * hi ? 17 : -8), fmt(v, dp === 1 && v > 10 ? 1 : dp), { a, f }); });
        if (i === 0) txt(d, d.X(m.xt), pt - 5, 'throat', { c: 'soft' });
      });
      const ux = KIND.Lmm.to(1e-3); xaxis(d, d.H - 40, nice(m.xmin * ux, m.xmax * ux, narrow ? 4 : 9).map(v => v / ux), v => String(+KIND.Lmm.to(v / 1e3).toPrecision(4)), 'x from the throat, ' + ku('Lmm'));
    }
  };
  const cur = m => clamp(A.cursor == null ? m.xt : A.cursor, m.xmin, m.xmax);
  const gasAt = {
    id: 'gas-at', title: 'Gas at the key stations', at: true, wide: true, h: 190, noScale: true, sub: () => '1-D, CEA. The last column follows the pointer on the charts',
    box: m => { const x = cur(m); return [x - 1, -m.rAt(x), x + 1, m.rAt(x)]; },
    draw(d, m) {
      const gas = C.gasAlong(m); if (!gas) return 'The gas along the engine is being worked out.';
      px(d); const narrow = d.W < 560, x = cur(m), cols = [['Injector face', m.xmin], ['Throat', m.xt], ['Exit', m.xmax], ['x = ' + C.mmT(x, 1), x]], x0 = narrow ? 8 : 24, first = narrow ? 82 : 190, w = (d.W - x0 - first) / 4;
      const rows = [['Diameter', q => 'Ø' + (narrow ? C.mmT(2 * m.rAt(q), 1).replace(/ \S+$/, '') : C.mmT(2 * m.rAt(q), 1)), 'dt contr eps'], [narrow ? 'A / At' : 'Area / throat area', q => fmt(Math.pow(m.rAt(q) / m.rt, 2), 2), 'eps'], ['Temperature', q => C.T(gas.T(q)), 'gas_t'], ['Pressure', q => (narrow ? C.barT(gas.p(q) / 1e5, gas.p(q) < 2e5 ? 2 : 1) : bar(gas.p(q))), 'pc'], ['Mach number', q => fmt(gas.M(q), 2), 'mach']];
      cols.forEach(([n], i) => txt(d, x0 + first + w * (i + 1) - 8, 18, n, { a: 'end', b: 1, sz: narrow ? 11 : null, c: i === 3 ? 'mod' : 'ink' }));
      rows.forEach(([n, get, f], j) => { const y = 46 + j * 30; line(d, [[x0, y - 19], [d.W - 8, y - 19]], { c: 'line', w: 1, same: true }); txt(d, x0, y, n, { a: 'start', c: 'soft', sz: narrow ? 11 : null }); cols.forEach(([, q], i) => txt(d, x0 + first + w * (i + 1) - 8, y, get(q), { a: 'end', sz: narrow ? 11 : null, f })); });
    }
  };

  /* ---------------- 1.3 over O/F ---------------- */
  const ofCurves = {
    id: 'of-gas', noScale: true, title: 'Temperature, c* and flow over O/F', wide: true, h: 520, sub: m => 'equilibrium, ' + bar(m.t1.perf.pc, 0) + ', thrust held at ' + C.forceT(m.t1.perf.thrust, 0),
    draw(d, m) {
      const dat = ofRows(m); if (typeof dat === 'string') return dat; const rows = dat.rows, p = m.t1.perf, all = each(m).flatMap(g => { const z = ofRows(g); return typeof z === 'string' ? [] : z.rows; }), xs = all.map(r => r.of);
      px(d, Math.min(...xs), Math.max(...xs), 56, 20); const best = rows.reduce((a, b) => (b.cstar_ideal > a.cstar_ideal ? b : a)), narrow = d.W < 560;
      const P = [['Chamber temperature, ' + ku('T'), r => KIND.T.to(r.tc_K), KIND.T.to(p.tc), 0], ['Ideal c*, ' + C.uu('m/s'), r => C.uv(r.cstar_ideal, 'm/s'), C.uv(p.cstar_ideal, 'm/s'), 0], [(narrow ? 'Mass flow, ' + ku('M') : 'Mass flow for the thrust, ' + ku('M') + '  (oxidiser blue, fuel orange)'), r => KIND.M.to(r.mdot), KIND.M.to(p.mdot), 3]];
      const gap = 30, h = (d.H - 20 - 44 - 3 * gap) / 3 + 4;
      const flip = p.of < best.of && d.X(p.of) - d.X(rows[0].of) < 150;      // no room for the name of the design between it and the axis
      P.forEach(([name, f, now, dp], i) => {
        const pt = 24 + i * (h + gap), vals = all.map(f).concat(now), hi = Math.max(...vals), lo = i === 2 ? 0 : Math.min(...vals), pad = (hi - lo) * 0.2, yy = panel(d, pt, h, i === 2 ? 0 : lo - pad, hi + pad, name);
        if (i === 2) { const ox = rows.map(r => [r.of, yy(KIND.M.to(r.mdot_ox))]), base = rows.map(r => [r.of, yy(0)]).reverse(); d.path(ox.concat(base), { fill: OX + '40', c: 'none' }); d.path(rows.map(r => [r.of, yy(f(r))]).concat(ox.slice().reverse()), { fill: FU + '40', c: 'none' }); }
        d.path(rows.map(r => [r.of, yy(f(r))]), { c: 'mod', w: 2.4, f: i === 2 ? 'md' : 'of' });
        d.path([[p.of, yy(i === 2 ? 0 : lo - pad)], [p.of, yy(hi + pad)]], { c: 'ink', dash: '5 4', same: true });
        d.path([[best.of, yy(i === 2 ? 0 : lo - pad)], [best.of, yy(hi + pad)]], { c: '#2f7d4f', dash: '2 3', same: true });
        d.circle(p.of, yy(now), 4 / d.s, { fill: 'var(--ink)', c: 'none' }); txt(d, d.X(p.of) + 7, d.Y(yy(now)) + (i === 2 || i === 0 && flip ? -9 : 15), fmt(now, dp), { a: 'start', b: 1, f: i === 2 ? 'md' : 'of' });
        if (i === 1) { d.circle(best.of, yy(f(best)), 4 / d.s, { fill: '#2f7d4f', c: 'none' }); txt(d, d.X(best.of), d.Y(yy(f(best))) - 9, fmt(f(best), 0), {}); }
        if (i === 0) { const me = narrow ? 'design ' + fmt(p.of, 2) : 'this design, O/F ' + fmt(p.of, 2), left = p.of < best.of && !flip; txt(d, d.X(p.of) + (left ? -6 : 6), pt + h - 8, me, { a: left ? 'end' : 'start', f: 'of' }); txt(d, d.X(best.of) + (p.of < best.of ? 6 : -6), pt + h - 8, (narrow ? 'best c* ' : 'best c* at O/F ') + fmt(best.of, 2), { a: p.of < best.of ? 'start' : 'end' }); }
      });
      xaxis(d, d.H - 40, nice(d.x0, d.x1, narrow ? 5 : 10), String, 'Mixture ratio O/F');
    }
  };
  /* the flows at a few mixtures, as bars: what O/F does to the tanks */
  const ofFlows = {
    id: 'of-flows', noScale: true, title: 'Flow split at four mixtures', h: 300, sub: () => 'for the same thrust, bars to one scale',
    draw(d, m) {
      const dat = ofRows(m); if (typeof dat === 'string') return dat; const rows = dat.rows, p = m.t1.perf, best = rows.reduce((a, b) => (b.isp_amb_eff > a.isp_amb_eff ? b : a));
      const l = [rows[0], { of: p.of, mdot_ox: p.mdot_ox, mdot_fuel: p.mdot_fuel, mdot: p.mdot, mine: true }, best, rows[rows.length - 1]].sort((a, b) => a.of - b.of);
      px(d); const mmax = Math.max(...each(m).flatMap(g => { const z = ofRows(g); return typeof z === 'string' ? [] : z.rows.map(r => r.mdot); })), w = d.W / l.length, base = d.H - 58, k = (base - 44) / mmax;
      l.forEach((r, i) => { const cx = w * (i + 0.5), bw = Math.min(46, w - 22), ho = r.mdot_ox * k, hf = r.mdot_fuel * k;
        box(d, cx - bw / 2, base - ho, bw, ho, { fill: OX, c: r.mine ? 'ink' : 'none', w: 2, f: 'of', same: false }); box(d, cx - bw / 2, base - ho - hf, bw, hf, { fill: FU, c: r.mine ? 'ink' : 'none', w: 2, f: 'of', same: false });
        txt(d, cx, base - ho - hf - 7, flow(r.mdot), { f: 'md', b: r.mine }); txt(d, cx, base + 17, 'O/F ' + fmt(r.of, 2), { b: r.mine, f: 'of' });
        txt(d, cx, base + 34, r.mine ? 'this design' : r === best ? 'best Isp' : i ? 'high' : 'low', { c: 'soft' }); });
      txt(d, 8, 14, cap(nm(fuelOf(m))) + ' on top, ' + nm(oxOf(m)) + ' below', { a: 'start', c: 'soft' });
    }
  };

  /* what O/F changes, at four mixtures: temperature, Isp, tank split and throat, each on its own scale from zero */
  const ofShow = {
    id: 'of-show', noScale: true, title: 'What changes with O/F', wide: true, get h() { return typeof innerWidth === 'number' && innerWidth < 700 ? 620 : 320; }, sub: m => bar(m.t1.perf.pc, 0) + ', thrust held at ' + C.forceT(m.t1.perf.thrust, 0),
    draw(d, m) {
      const dat = ofRows(m); if (typeof dat === 'string') return dat; const rows = dat.rows, p = m.t1.perf, best = rows.reduce((a, b) => (b.isp_amb_eff > a.isp_amb_eff ? b : a)), near = rows.reduce((a, b) => (Math.abs(b.of - p.of) < Math.abs(a.of - p.of) ? b : a));
      const ox = propRow(m, 'ox'), fu = propRow(m, 'fuel'), burn = burnOf(m), tank = !!(burn && ox && ox.rho && fu && fu.rho);
      const g = geoSweep(m, 'vx-pof', { of: [p.of] }); if (typeof g === 'string') return g;
      const mine = Object.assign({}, near, g.rows[0], { of: p.of, mine: true }), l = [rows[0], mine, best, rows[rows.length - 1]].sort((a, b) => a.of - b.of);
      const split = r => (tank ? [r.mdot_ox * burn / ox.rho * 1000, r.mdot_fuel * burn / fu.rho * 1000].map(v => C.uv(v, 'L')) : [r.mdot_ox, r.mdot_fuel]);
      const P = [['Chamber temperature, ' + ku('T'), r => [KIND.T.to(r.tc_K)], 0, 'of'], ['Isp at sea level, s', r => [r.isp_amb_eff], 1, 'of'], [tank ? 'Tank volume, ' + C.uu('L') : 'Mass flow, ' + ku('M'), r => (tank ? split(r) : split(r).map(v => KIND.M.to(v))), tank ? (C.conv('L') ? 2 : 1) : 3, 'of md'], ['Throat diameter, ' + ku('Lmm'), r => [KIND.Lmm.to(r.d_t_mm / 1e3)], U.l === 'in' ? 3 : 1, 'dt']];
      px(d); const narrow = d.W < 700, cols = narrow ? 2 : 4, cw = d.W / cols, ch = d.H / (narrow ? 2 : 1), two = !!other() && cw < 250;      /* two: compared in narrow panels, where the numbers under the bars need two lines */
      const late = [], say = (...a) => late.push(a);      /* the numbers go over all the bars */
      P.forEach(([name, get, dp, f], k) => { const x = (k % cols) * cw, y = Math.floor(k / cols) * ch, base = y + ch - (two ? 60 : 43), top = y + 50, vmax = Math.max(...l.map(r => get(r).reduce((a, b) => a + b, 0))), sc = (base - top) / vmax, bw = Math.min(44, (cw - 20) / 4 - 8), step = (cw - 16) / 4;
        txt(d, x + cw / 2, y + 16, name, { b: 1 }); if (k === 2) txt(d, x + cw / 2, y + 32, 'oxidiser blue, fuel orange', { c: 'soft', sz: 11 });
        l.forEach((r, i) => { const cx = x + 8 + step * (i + 0.5), v = get(r), tot = v.reduce((a, b) => a + b, 0); let yb = base;
          v.forEach((q, j) => { const hh = q * sc, col = v.length > 1 ? (j ? FU : OX) : r.mine ? '#e8a565' : '#aab4c6'; box(d, cx - bw / 2, yb - hh, bw, hh, { fill: col, c: r.mine ? 'ink' : 'none', w: 2, f, same: false }); yb -= hh; });
          say(cx, yb - 6, fmt(tot, dp), { b: r.mine, sz: 11, f }); say(cx, base + 16, fmt(r.of, 2), { b: r.mine, sz: 11, f: 'of', down: true }); });
        line(d, [[x + 8, base], [x + cw - 8, base]], { c: 'line', w: 1, same: true }); say(x + cw / 2, base + (two ? 45 : 28), 'O/F, design ' + fmt(p.of, 2), { c: 'soft', sz: 11 }); say(x + cw / 2, base + (two ? 57 : 40), 'best Isp ' + fmt(best.of, 2), { c: 'soft', sz: 11 }); });
      late.forEach(a => txt(d, ...a));
    }
  };

  /* ---------------- 1.3 composition ---------------- */
  const SP = { CO: '#7b6fd0', H2: '#4aa8d8', H2O: '#2f7f6f', CO2: '#c9702b', H: '#d5b23c', OH: '#c8537a', O2: '#3b7dd8', CH4: '#7a8a3a', O: '#a0522d', NO: '#8a5fb0', N2: '#8d99ab' }, spc = n => SP[n] || '#9aa2b1';
  const white = (d, x, y, t, sz) => d.raw('<text x="' + x + '" y="' + y + '" text-anchor="middle" font-weight="600" style="fill:#fff;stroke:none;font-size:' + sz + 'px">' + t + '</text>');      /* without the halo of the views */
  const STN = [['chamber', 'Chamber'], ['throat', 'Throat'], ['exit', 'Exit']], sub_ = n => n.replace(/(\d+)/g, '<tspan baseline-shift="sub" style="font-size:9px">$1</tspan>');
  const shares = g => { const l = Object.entries(g.species).filter(([, v]) => Math.max(...v) >= 0.01).sort((a, b) => b[1][0] - a[1][0]); return l; };
  const mixAlong = {
    id: 'mix-x', noScale: true, title: 'Composition at three stations', wide: true, x: true, h: 360, sub: () => 'mole fractions, CEA equilibrium, known at these stations only. Freezing is on ' + C.STATE.num('2.8'), box: m => [m.xmin, 0, m.xmax, outer(m, m.xmin)],
    draw(d, m) {
      const g = products(m); if (typeof g === 'string') return g; const sp = shares(g), narrow = d.W < 560, R = Math.max(...each(m).map(q => outer(q, q.xmin))), L = 12, Rp = 12;
      px(d, m.xmin - 16, m.xmax, L, Rp); const eng = Math.min(110, 2 * R * d.s), top = 6, mid = top + eng / 2, k = Math.min(d.s, eng / 2 / R), y = r => Y(d, mid - r * k), prof = V.wall(m, m.xmin, m.xmax);
      d.path(prof.map(p => [p[0], y(p[1])]).concat(prof.slice().reverse().map(p => [p[0], y(-p[1])])), { fill: V.COL.gas, c: 'none' });
      [1, -1].forEach(s => { d.path(prof.map(p => [p[0], y(s * p[1])]), { c: 'ink', w: 1.4 }); d.path(prof.map(p => [p[0], y(s * outer(m, p[0]))]), { c: 'soft', w: 0.8 }); });
      const bw = narrow ? 46 : 78, xsta = [(m.xmin + m.xt) / 2, m.xt, m.xmax], pos = xsta.map(x => d.X(x));
      pos[2] = Math.min(pos[2], d.W - bw / 2 - (narrow ? 20 : 4)); pos[1] = Math.min(pos[1], pos[2] - bw - 40); pos[0] = Math.min(pos[0], pos[1] - bw - 40);
      const bt = top + eng + 40, bh = d.H - bt - 58;
      STN.forEach(([, n], i) => {
        line(d, [[d.X(xsta[i]), mid - m.rAt(xsta[i]) * k], [d.X(xsta[i]), mid + m.rAt(xsta[i]) * k]], { c: 'mod', w: 1.6, dash: '4 3' }); line(d, [[d.X(xsta[i]), top + eng + 4], [pos[i], bt - 20]], { c: 'line', w: 1, same: true });
        const st = g.stations[i]; txt(d, pos[i], bt - 7, n, { b: 1 }); let yb = bt;
        const tot = sp.reduce((s, [, v]) => s + v[i], 0), l = sp.map(([k_, v]) => [k_, v[i]]).concat(1 - tot > 0.002 ? [['other', 1 - tot]] : []);
        l.forEach(([k_, v]) => { const hh = v * bh; box(d, pos[i] - bw / 2, yb, bw, hh, { fill: spc(k_), c: 'none', f: 'of', same: false }); if (hh > 14) white(d, pos[i], yb + hh / 2 + 4, sub_(k_) + (narrow ? '' : ' ' + fmt(v * 100, 1) + ' %'), narrow ? 10 : 11); yb += hh; });
        txt(d, pos[i], bt + bh + 16, C.T(st.T_K), { f: 'gas_t' }); txt(d, pos[i], bt + bh + 33, narrow ? C.barT(st.p_Pa / 1e5, st.p_Pa < 2e5 ? 2 : 1) : bar(st.p_Pa), { c: 'soft', f: 'pc' });
      });
      let lx = 8, ly = d.H - 8; sp.forEach(([n]) => { d.raw('<rect x="' + lx + '" y="' + (ly - 9) + '" width="10" height="10" fill="' + spc(n) + '"/>'); d.textPx(lx + 14, ly, sub_(n), { a: 'start', sz: 11 }); lx += 52; });
    }
  };
  const mixBars = {
    id: 'mix-b', noScale: true, title: 'Each molecule from chamber to exit', wide: false, h: 320, sub: () => 'mole fractions',
    draw(d, m) {
      const g = products(m); if (typeof g === 'string') return g; const sp = shares(g); px(d);
      const max = Math.max(...each(m).flatMap(x => { const z = products(x); return typeof z === 'string' ? [] : shares(z).flatMap(e => e[1]); })), n = sp.length, h = (d.H - 30) / n, x0 = 42, w = d.W - x0 - 60, sh = ['ff', 'aa', '66'];
      STN.forEach(([, nn], i) => { d.raw('<rect x="' + (x0 + i * 82) + '" y="5" width="10" height="10" fill="#5a6377' + sh[i] + '"/>'); d.textPx(x0 + i * 82 + 14, 14, nn, { a: 'start', sz: 11 }); });
      sp.forEach(([k_, v], i) => { const y = 26 + i * h, bh = Math.min(13, (h - 5) / 3); d.textPx(8, y + 1.5 * bh + 4, sub_(k_), { a: 'start', b: 1 });
        v.forEach((q, j) => { box(d, x0, y + j * bh, q / max * w, bh - 1, { fill: spc(k_) + sh[j], c: 'none', same: false }); txt(d, x0 + q / max * w + 5, y + j * bh + bh - 2, fmt(q * 100, 1) + ' %', { a: 'start', sz: 10, f: 'of' }); }); });
    }
  };

  /* ---------------- outlines of the engine at other operating points ---------------- */
  const contourFile = m => !!(m.cfg.chamber || {}).contour_xr;
  /* the contour of another operating point at the same area and contraction ratio: throat to exit and the converging part grow with the throat, the cylinder is as long as the sweep says */
  const shape = (m, r) => {
    const s = r.d_t_mm / (2 * m.rt), cyl = (m.t1.geometry.segments || []).find(q => /^cyl/.test(q.name)), a = cyl ? cyl.x1_mm : m.xmin, rc = m.rAt(m.xmin) * s, x0 = -r.l_chamber_mm;
    const p = [[x0, rc]].concat(V.wall(m, a, m.xmax).map(q => [q[0] * s, q[1] * s]));
    return { p, x0, x1: m.xmax * s, r: Math.max(rc, m.rAt(m.xmax) * s), len: m.xmax * s - x0 };
  };
  const outline = (d, pts, ox, oy, k, o) => { const up = pts.map(p => [ox + p[0] * k, oy - p[1] * k]), dn = pts.slice().reverse().map(p => [ox + p[0] * k, oy + p[1] * k]); line(d, up.concat(dn), Object.assign({ close: true }, o)); };
  /* one row for each point, all at one scale and with the throats under one another. l: [{ r, name, mine }] */
  const rowsView = (x, id, title) => ({
    id, title, wide: true, h: 450, noScale: true, sub: m => 'outlines of the gas side at one scale, area ratio ' + fmt(m.cfg.chamber.eps, 1) + ' and thrust held',
    draw(d, m) {
      if (contourFile(m)) return 'The contour is from a file, so other sizes are not drawn.'; const l = points(m); if (typeof l === 'string') return l; px(d);
      const S = each(m).flatMap(g => { const z = points(g); return typeof z === 'string' ? [] : z.map(q => shape(g, q.r)); }), left = Math.max(...S.map(q => -q.x0)), right = Math.max(...S.map(q => q.x1)), R = Math.max(...S.map(q => q.r)), narrow = d.W < 620, tw = narrow ? 0 : 250, rh = (d.H - 8) / l.length, head_ = narrow ? 36 : 8;
      const k = Math.min((d.W - tw - 30) / (left + right), (rh - head_ - 6) / (2 * R)), ox = 16 + left * k, mine = l.find(q => q.mine) || l[0], ghost = shape(m, mine.r);
      line(d, [[ox, 4], [ox, d.H - 4]], { c: 'line', w: 1, dash: '3 4', same: true });
      l.forEach((q, i) => { const s = shape(m, q.r), oy = 6 + i * rh + head_ + (rh - head_) / 2;
        outline(d, s.p, ox, oy, k, { fill: q.mine ? '#fbe6d2' : V.COL.gas, c: q.mine ? 'mod' : 'ink', w: q.mine ? 2.2 : 1.3, f: x, same: false }); if (!q.mine) outline(d, ghost.p, ox, oy, k, { c: 'mod', w: 1, dash: '4 3', same: true });
        const a = narrow ? 10 : ox + right * k + 36, ty = narrow ? 6 + i * rh + 14 : oy - 14;
        txt(d, a, ty, q.name + (q.mine ? ', this design' : ''), { a: 'start', b: 1, f: x, c: q.mine ? 'mod' : 'ink' });
        const more = [['throat ' + dia(q.r.d_t_mm), 'dt'], ['exit ' + dia(q.r.d_t_mm * Math.sqrt(q.r.eps)), 'eps']].concat(narrow ? [] : [['injector to exit ' + C.mmT(s.len, 1), 'ls'], [flow(q.r.mdot), 'md']]);
        more.forEach(([t, f], j) => txt(d, a + (narrow ? j * 130 : 0), ty + (narrow ? 17 : 17 * (j + 1)), t, { a: 'start', f, c: j > 1 ? 'soft' : 'ink' })); });
    }
  });
  /* throat and exit of each point as circles over one another, at one scale */
  const ringView = (get, id, title, f) => ({
    id, title, h: 300, noScale: true, wide: true, sub: () => 'seen from the exit, one scale',
    draw(d, m) {
      const l = get(m); if (typeof l === 'string') return l; px(d); const dmax = Math.max(...each(m).flatMap(g => { const z = get(g); return typeof z === 'string' ? [] : z.map(q => q.r.d_t_mm * Math.sqrt(q.r.eps)); })), w = d.W / l.length, k = Math.min(w - 10, d.H - 100) / dmax;
      l.forEach((q, i) => { const cx = w * (i + 0.5), cy = d.H / 2 - 16, de = q.r.d_t_mm * Math.sqrt(q.r.eps); d.circle(X(d, cx), Y(d, cy), de * k / 2 / d.s, { fill: q.mine ? '#fbe6d2' : '#eef0f4', c: q.mine ? 'mod' : 'ink', w: 1.5, same: false }); d.circle(X(d, cx), Y(d, cy), q.r.d_t_mm * k / 2 / d.s, { fill: '#8b93a3', c: 'ink', w: 1.2, same: false });
        const y = cy + dmax * k / 2 + 20; txt(d, cx, y, q.name, { b: q.mine, f }); txt(d, cx, y + 17, 'throat ' + dia(q.r.d_t_mm), { f: 'dt' }); txt(d, cx, y + 34, 'exit ' + dia(de), { c: 'soft' }); });
    }
  });
  /* O/F at several pressures: the sizes at the design O/F for four pressures of the sweep */
  const fourPc = m => { const d = task(m, 'cb-sw-pc', 'sweep', { name: 'pc' }, 'Sweep'); if (typeof d === 'string') return d; const v = d.rows.map(r => r.pc_bar), lo = Math.min(...v), hi = Math.max(...v), now = m.cfg.operating.pc / 1e5, l = [...new Set([lo, now, (now + hi) / 2, hi].map(x => +x.toFixed(2)))].sort((a, b) => a - b), g = geoSweep(m, 'vx-p4', { pc: l }); return typeof g === 'string' ? g : g.rows.map(r => ({ r, mine: Math.abs(r.pc_bar - now) < 2e-2, name: bar(r.pc_bar * 1e5, 0) })); };
  /* an area-ratio sweep of the user's own: only throat and exit are known, drawn seen from the exit */
  const epsPts = m => { const d = task(m, 'cb-sw-eps', 'sweep', { name: 'eps' }, 'Sweep'); if (typeof d === 'string') return d; const v = d.rows.map(r => r.eps), now = m.cfg.chamber.eps, l = [...new Set([Math.min(...v), now, Math.max(...v)])].sort((a, b) => a - b), g = geoSweep(m, 'vx-pe', { eps: l }); return typeof g === 'string' ? g : g.rows.map(r => ({ r, mine: Math.abs(r.eps - now) < 1e-6, name: 'area ratio ' + fmt(r.eps, 1) })); };

  /* ---------------- 1.5 the window ---------------- */
  const winPoints = m => {
    const o = m.cfg.operating, pcs = [0.8, 1.2].map(k => +(k * o.pc / 1e5).toFixed(2)), ofs = [0.8, 1.2].map(k => +(k * o.of).toFixed(3));
    const g = geoSweep(m, 'vx-wg', { pc: pcs, of: ofs }); if (typeof g === 'string') return g;
    const j = jacket(m) ? task(m, 'vx-win', 'st_opmap', { pc_bar: pcs, of: ofs }, 'Corners of the window') : null;
    return { pcs, ofs, rows: g.rows.map(r => ({ r, j: j && typeof j !== 'string' ? j.points.find(p => Math.abs(p.pc_bar - r.pc_bar) < 1e-3 && Math.abs(p.of - r.of) < 1e-3) : null })), wait: typeof j === 'string' ? j : null, limit: j && typeof j !== 'string' ? j.limit_K : null, jacket: !!j };
  };
  const verdict = p => (!p ? null : p.error ? { bad: true, why: 'no solution' } : p.wall_ok === false ? { bad: true, why: 'wall over its limit' } : p.pressure_margin_bar < 0 ? { bad: true, why: 'short of pressure' } : p.burnout === 'FAIL' ? { bad: true, why: 'coolant dries out at the wall' } : p.wall_ok == null || p.wall_close || p.burnout || p.coolant_not_checked ? { open: true, why: 'within limits, not fully checked' } : { why: 'within limits' });
  const corners = {
    id: 'win-eng', noScale: true, title: 'Engine at the window corners', wide: true, h: 480, sub: () => 'pressure and O/F 20 % below and above the design, thrust held, gas side to one scale',
    draw(d, m) {
      if (contourFile(m)) return 'The contour is from a file, so other sizes are not drawn.'; const w = winPoints(m); if (typeof w === 'string') return w; px(d);
      const S = each(m).flatMap(g => { const z = winPoints(g); return typeof z === 'string' ? [] : z.rows.map(q => shape(g, q.r)); }), left = Math.max(...S.map(q => -q.x0)), right = Math.max(...S.map(q => q.x1)), R = Math.max(...S.map(q => q.r)), narrow = d.W < 620, cols = narrow ? 1 : 2, rows = Math.ceil(4 / cols), cw = d.W / cols, ch = d.H / rows, k = Math.min((cw - 30) / (left + right), (ch - 66) / (2 * R));
      const order = w.rows.slice().sort((a, b) => b.r.pc_bar - a.r.pc_bar || a.r.of - b.r.of);
      order.forEach((q, i) => { const x = (i % cols) * cw, y = Math.floor(i / cols) * ch, s = shape(m, q.r), v = verdict(q.j), ox = x + (cw - (left + right) * k) / 2 + left * k, oy = y + 58 + (ch - 62) / 2;
        outline(d, s.p, ox, oy, k, { fill: v && v.bad ? '#f7d9d6' : V.COL.gas, c: v && v.bad ? 'bad' : 'ink', w: 1.5, f: 'pc of', same: false });
        txt(d, x + 12, y + 15, bar(q.r.pc_bar * 1e5, 0) + ', O/F ' + fmt(q.r.of, 2) + ', throat ' + dia(q.r.d_t_mm), { a: 'start', b: 1, f: 'pc of' });
        const p = q.j; txt(d, x + 12, y + 32, !w.jacket ? 'no cooling jacket, wall not worked out' : !p ? (w.wait || 'no result') : p.error ? 'no cooling solution here' : 'hot wall ' + C.T(p.T_wg_max_K) + (p.pressure_margin_bar == null ? '' : ', spare pressure ' + C.barT(p.pressure_margin_bar, 1)), { a: 'start', f: 'pc of' });
        if (v) txt(d, x + 12, y + 49, v.why, { a: 'start', c: v.bad ? 'bad' : 'soft' }); });
    }
  };
  const winMap = {
    id: 'win-map', noScale: true, title: 'The window', wide: true, h: 300, sub: () => 'chamber pressure over O/F',
    draw(d, m) {
      const w = winPoints(m); if (typeof w === 'string') return w; const o = m.cfg.operating, all = each(m), ofs = all.map(g => g.cfg.operating.of), pcs = all.map(g => g.cfg.operating.pc / 1e5);
      const x0 = Math.min(...ofs) * 0.65, x1 = Math.max(...ofs) * 1.35, lo = KIND.P.to(Math.min(...pcs) * 1e5 * 0.65), hi = KIND.P.to(Math.max(...pcs) * 1e5 * 1.35);
      d.frame(x0, lo, x1, hi, { free: true, pad: [28, 20, 44, 52] }); d.ticks({ x: 'Mixture ratio O/F', y: ku('P') + '(abs)' });
      const P = b => KIND.P.to(b * 1e5), [a, b] = w.ofs, [c, e] = w.pcs;
      d.path([[a, P(c)], [b, P(c)], [b, P(e)], [a, P(e)]], { c: 'mod', w: 1.5, dash: '5 4', close: true });
      w.rows.forEach(q => { const v = verdict(q.j), px_ = q.r.of, py = P(q.r.pc_bar), col = !v ? '#8892a6' : v.bad ? 'var(--crit)' : v.open ? '#d59a1c' : '#2f7d4f';
        d.circle(px_, py, 6 / d.s, { fill: col, c: '#fff', w: 1.5, same: false }); d.text(px_, py, '', {});
        const right = q.r.of > o.of; if (q.j && !q.j.error) d.note(px_, py, right ? -12 : 12, q.r.pc_bar > o.pc / 1e5 ? 22 : -12, C.T(q.j.T_wg_max_K), { f: 'pc of' }); });
      d.circle(o.of, P(o.pc / 1e5), 6 / d.s, { fill: 'var(--ink)', c: '#fff', w: 1.5, same: false }); d.note(o.of, P(o.pc / 1e5), 14, -14, 'this design', { f: 'pc of' });
      d.textPx(d.W - 6, 14, !w.jacket ? 'no jacket, limits not checked' : d.W < 420 ? 'red: limit broken' : 'green within limits, amber not fully checked, red broken', { a: 'end', c: 'soft', sz: 11 });
    }
  };

  /* ---------------- the pages ---------------- */
  const rowsPc = rowsView('pc', 'pc-out', 'The engine over chamber pressure');
  V.add('1.1', [flows, pathView(['fuel', 'ox'])]);
  V.add('1.1/fuel', [range('fuel'), pathView(['fuel'])]);
  V.add('1.1/ox', [range('ox'), pathView(['ox'])]);
  V.add('1.1/pairs', [pairTank]);
  V.add('1.2', [opFlow, opCircles]);
  V.add('1.3', [gasAlong, mixBars, ofFlows]);
  V.add('1.3/x', [gasAlong, gasAt]);
  V.add('1.3/of', [ofCurves, Object.assign({}, ofFlows, { wide: true })]);
  V.add('1.3/mix', [mixAlong, Object.assign({}, mixBars, { wide: true })]);
  V.add('1.4', [rowsPc, ofShow]);
  V.add('1.5', [corners, winMap]);
  /* the lines under Sweeps come and go (DYN): their views are made from what each one varies */
  const sweepOf = id => { let L = null; try { L = JSON.parse(localStorage.getItem('bsepCaeSweeps') || 'null'); } catch (e) { L = null; } const x = (Array.isArray(L) ? L : []).find(q => q.id === id); return x ? x.x : id.split('/')[1]; };
  const lineViews = x => (x === 'of' ? [ofShow] : x === 'pc' ? [rowsPc, ringView(points, 'pc-ring', 'Throat and exit', 'pc')]
    : x === 'eps' ? [ringView(epsPts, 'eps-ring', 'Throat and exit over the area ratio', 'eps')] : [ringView(fourPc, 'p4-ring', 'Throat and exit at four pressures', 'pc'), ofShow]);
  V.add('1.4/*', id => lineViews(sweepOf(id)));

  /* ================================================================ the picture of the engine (js/focus.js) ================================================================ */
  /* kit of the three stages: a point on the gas wall, a station line across the gas, a stretch of the wall in both halves, and the tag of a result on its way */
  const HI = '#ffe27a', clip = (m, x) => clamp(x, m.xmin, m.xmax);
  const fx = C.fx = {
    p: (m, x, o) => Object.assign({ x: clip(m, x), r: m.rAt(clip(m, x)) }, o),
    wait: (m, t) => ({ t, v: 'calculating', x: m.xt, r: m.rt }),
    stn: (d, m, x, o) => d.path([[x, -m.rAt(x)], [x, m.rAt(x)]], Object.assign({ c: HI, w: 2, dash: '6 4' }, o)),
    wall: (d, m, a, b, o) => [1, -1].forEach(s => d.path(V.wall(m, clip(m, a), clip(m, b)).map(p => [p[0], s * p[1]]), Object.assign({ c: HI, w: 3 }, o))),
    throat: (d, m) => fx.wall(d, m, m.xt - 0.7 * m.rt, m.xt + 0.7 * m.rt, { w: 5 }),
    lip: (d, m) => fx.wall(d, m, m.xmax - 0.6 * m.rt, m.xmax, { w: 5 }),
    /* the gas between two stations, outlined */
    zone: (d, m, a, b) => { fx.wall(d, m, a, b); fx.stn(d, m, a, { dash: '' }); fx.stn(d, m, b, { dash: '' }); }
  };
  const mid = (m, t, v, o, k) => Object.assign({ t, v, x: m.xmin + (k || 0.45) * (m.xt - m.xmin), r: m.rAt(m.xmin) }, o), face = (m, t, v, o) => Object.assign({ t, v, x: m.xmin, r: 0.6 * m.rAt(m.xmin) }, o), thr = (m, t, v, o) => Object.assign({ t, v, x: m.xt, r: m.rt }, o), exit_ = (m, t, v, o) => Object.assign({ t, v, x: m.xmax, r: m.rAt(m.xmax) }, o);
  const add = (ids, tags, draw) => C.focus.add(ids, { tags, draw });
  const pcT = m => mid(m, 'Chamber pressure', bar(m.t1.perf.pc), { f: 'pc' }, 0.3), tcT = m => mid(m, 'Chamber temperature', C.T(m.t1.perf.tc), {}, 0.65), ofT = m => face(m, 'Mixture ratio O/F', fmt(m.t1.perf.of, 2), { f: 'of', low: true }), dtT = m => thr(m, 'Throat', dia(2 * m.rt), { f: 'dt' }), ispT = m => exit_(m, 'Isp, sea level', fmt(m.t1.perf.isp_sl, 1) + ' s');
  const feed = (d, m, s) => { const y = s === 'ox' ? 0.45 : -0.45, r = m.rAt(m.xmin), x = m.xmin; d.path([[x - 0.9 * r, y * r], [x, y * r]], { c: s === 'ox' ? '#8cc0ff' : '#ffb36b', w: 5 }); d.path([[x - 4, y * r + 4], [x, y * r], [x - 4, y * r - 4]], { c: s === 'ox' ? '#8cc0ff' : '#ffb36b', w: 3 }); };
  const faceLine = (d, m) => d.path([[m.xmin, -m.rAt(m.xmin)], [m.xmin, m.rAt(m.xmin)]], { c: HI, w: 4 });
  add('combustion', m => [pcT(m), tcT(m), ofT(m), exit_(m, 'c*', fmt(m.t1.perf.cstar, 0) + ' m/s'), face(m, 'Mass flow', flow(m.t1.perf.mdot), { f: 'md' })], (d, m) => { fx.zone(d, m, m.xmin, m.xt); faceLine(d, m); });
  add('1.1', m => { const p = m.t1.perf; return [face(m, cap(nm(oxOf(m))) + ' in', flow(p.mdot_ox), { f: 'ox' }), face(m, cap(nm(fuelOf(m))) + ' in', flow(p.mdot_fuel), { f: 'fuel', low: true }), pcT(m), exit_(m, 'Mixture ratio O/F', fmt(p.of, 2), { f: 'of' })]; }, (d, m) => { faceLine(d, m); feed(d, m, 'ox'); feed(d, m, 'fuel'); });
  const side = s => m => {
    const z = states(m, s), q = k => z.l.find(a => a.k === k), t = (a, n, o) => a && Object.assign({ t: n, v: bar(a.p) + (a.T ? ', ' + C.T(a.T) : '') }, o), j = jacket(m), lo = j && j.direction !== 'co', inj = q('inj'), out = z.cooled && q('jin');
    return [face(m, cap(nm(z.name)) + ' flow', flow(z.mdot), { f: z.f.split(' ')[0], low: s === 'fuel' }), out ? t(q('jin'), 'Jacket inlet', fx.p(m, lo ? m.xmax : m.xmin)) : t(q('feed'), 'Feed delivery', { x: m.xmin, r: m.rAt(m.xmin), f: z.f }), out && t(q('jout'), 'Jacket outlet', fx.p(m, lo ? m.xmin : m.xmax)), inj && !(out && q('jout') && bar(inj.p) + C.T(inj.T) === bar(q('jout').p) + C.T(q('jout').T)) && t(inj, 'At the injector', { x: m.xmin, r: 0.3 * m.rAt(m.xmin), low: s !== 'fuel' }), !inj && !q('feed') && mid(m, 'Chamber', bar(m.t1.perf.pc))];
  };
  const route = s => (d, m) => { const j = jacket(m), fuel = s === 'fuel'; if (j && m.S && j.coolant === (fuel ? fuelOf(m) : oxOf(m))) fx.wall(d, m, m.xmin, m.xmax, { c: fuel ? '#ffb36b' : '#8cc0ff', w: 5 }); faceLine(d, m); feed(d, m, s); };
  add('1.1/fuel', side('fuel'), route('fuel')); add('1.1/ox', side('ox'), route('ox'));
  const sized = (d, m) => { fx.throat(d, m); fx.lip(d, m); };
  add('1.1/pairs', m => {
    const l = pairSizes(m); if (typeof l === 'string') return [fx.wait(m, 'Propellant pairs')]; const q = l.find(z => z.mine), eta = m.cfg.operating.eta_cstar || 1; if (!q) return [dtT(m), pcT(m)];
    return [mid(m, pairName(q.r.pair) + ' best O/F', fmt(q.r.of, 2)), thr(m, 'Throat at that O/F', dia(q.dt), { f: 'dt' }), exit_(m, 'Exit at that O/F', dia(q.de), { f: 'eps' }), exit_(m, 'Isp at that O/F', fmt(q.r.isp_amb_s * eta, 1) + ' s', { low: true }), ofT(m)];
  }, sized);
  add('1.2', m => [pcT(m), thr(m, 'Throat', dia(2 * m.rt), { f: 'dt' }), exit_(m, 'Thrust', C.forceT(m.t1.perf.thrust, 0), { f: 'thrust' }), face(m, 'Mass flow', flow(m.t1.perf.mdot), { f: 'md', low: true }), tcT(m), ofT(m)], (d, m) => { fx.zone(d, m, m.xmin, m.xt); faceLine(d, m); });
  add('1.3', m => { const p = m.t1.perf; return [tcT(m), exit_(m, 'γ', fmt(p.gamma, 3)), thr(m, 'c*', fmt(p.cstar, 0) + ' m/s'), face(m, 'Molar mass', fmt(p.mw, 2) + ' g/mol', { low: true }), ofT(m)]; }, (d, m) => { fx.zone(d, m, m.xmin, m.xt); });
  const STS = m => [['Chamber', m.xmin + 0.3 * (m.xt - m.xmin)], ['Throat', m.xt], ['Exit', m.xmax]], stations = (d, m) => STS(m).forEach(([, x]) => fx.stn(d, m, x));
  add('1.3/x', m => { const g = C.gasAlong(m); return g ? STS(m).map(([n, x], i) => fx.p(m, x, { t: n, v: C.T(g.T(x)) + ', ' + bar(g.p(x)), f: i === 1 ? 'gas_t' : 'pc' })).concat(fx.p(m, m.xmax, { t: 'Exit Mach', v: fmt(g.M(m.xmax), 2), low: true, f: 'mach' })) : [fx.wait(m, 'Gas temperature')]; }, stations);
  add('1.3/of', m => {
    const p = m.t1.perf, d = ofRows(m), best = typeof d !== 'string' && d.rows.reduce((a, b) => (b.cstar_ideal > a.cstar_ideal ? b : a));
    return [tcT(m), ofT(m), thr(m, 'Ideal c*', fmt(p.cstar_ideal, 0) + ' m/s'), best ? exit_(m, 'Best c* at O/F', fmt(best.of, 2), { f: 'of' }) : fx.wait(m, 'Best c*'), face(m, 'Mass flow', flow(p.mdot), { f: 'md', low: true })];
  }, (d, m) => { fx.zone(d, m, m.xmin, m.xt); faceLine(d, m); });
  add('1.3/mix', m => {
    const g = products(m); if (typeof g === 'string') return [fx.wait(m, 'Composition')]; const sp = shares(g);
    return STS(m).map(([n, x], i) => { const top2 = sp.map(([k, v]) => [k, v[i]]).sort((a, b) => b[1] - a[1]).slice(0, 2); return fx.p(m, x, { t: n, v: top2.map(([k, v]) => k + ' ' + fmt(100 * v, 1) + ' %').join(', '), f: 'of' }); });
  }, stations);
  add('1.4', m => [pcT(m), ofT(m), dtT(m), ispT(m), exit_(m, 'Thrust held', C.forceT(m.t1.perf.thrust, 0), { low: true })], sized);
  add('1.4/*', m => {
    const id = C.focus.id(), x = sweepOf(id), p = m.t1.perf, ex = exit_(m, 'Exit', dia(2 * m.rAt(m.xmax)), { f: 'eps' });
    if (x === 'pc') return [pcT(m), dtT(m), ex, ispT(m)];
    if (x === 'eps') return [exit_(m, 'Area ratio', fmt(m.cfg.chamber.eps, 1), { f: 'eps' }), Object.assign(ex, { low: true }), dtT(m), mid(m, 'Chamber pressure', bar(p.pc), { f: 'pc' })];
    const d = ofRows(m), best = typeof d !== 'string' && d.rows.reduce((a, b) => (b.isp_amb_eff > a.isp_amb_eff ? b : a));
    return [ofT(m), tcT(m), dtT(m), ispT(m), x === 'both' ? face(m, 'Chamber pressure', bar(p.pc), { f: 'pc' }) : best ? face(m, 'Best Isp at O/F', fmt(best.of, 2), { f: 'of' }) : fx.wait(m, 'Best O/F')];
  }, sized);
  add('1.5', m => {
    const w = C.wallMargin && C.wallMargin(), L = m.L && C.limitK && C.limitK(), i = m.L ? m.L.T_wg.indexOf(Math.max(...m.L.T_wg)) : 0, hot = m.L ? m.L.x[i] : m.xt;
    return [w && fx.p(m, hot, { t: 'Hot wall, as judged', v: C.T(w.T), bad: w.margin < 0, f: 'lim' }), w && fx.p(m, hot, { t: 'Limit', v: C.T(L), low: true, f: 'lim' }), pcT(m), ofT(m), !jacket(m) && mid(m, 'Cooling jacket', 'none', { low: true })];
  }, (d, m) => { if (m.L) fx.wall(d, m, m.xmin, m.xmax); else fx.zone(d, m, m.xmin, m.xt); });
})(CAE);
