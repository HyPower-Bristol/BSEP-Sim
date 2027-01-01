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
  /* low, the open design and high of one input, each with its sizes */
  const points = (m, x) => {
    const o = m.cfg.operating; let lo, hi;
    if (x === 'of') { const l = ofSpan(m, 2); if (typeof l === 'string') return l; [lo, hi] = l; }
    else { const d = task(m, 'cb-sw-pc', 'sweep', { name: 'pc' }, 'Sweep'); if (typeof d === 'string') return d; const v = d.rows.map(r => r.pc_bar); lo = Math.min(...v); hi = Math.max(...v); }
    const now = x === 'of' ? o.of : o.pc / 1e5, l = [...new Set([lo, now, hi].map(v => +v.toFixed(3)))].sort((a, b) => a - b), d = geoSweep(m, 'vx-p' + x, { [x]: l });
    return typeof d === 'string' ? d : d.rows.map(r => ({ r, mine: Math.abs((x === 'of' ? r.of : r.pc_bar) - now) < 2e-3, name: x === 'of' ? 'O/F ' + fmt(r.of, 2) : bar(r.pc_bar * 1e5, 0) }));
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
      let sat = []; if (side === 'fuel' && s.cooled) { const f = task(m, 'fig-cooling', 'fig_cooling', {}, 'Station columns'); if (typeof f !== 'string') sat = f.legs[0].T_sat.map((t, i) => [t, f.legs[0].p_bar[i] * 1e5]).filter(q => q[0] != null).sort((a, b) => a[1] - b[1]); }
      const tx = v => KIND.T.to(v), ly = v => Math.log10(KIND.P.to(v)), Ts = each(m).flatMap(g => { const st = states(g, side).l.filter(q => !q.gas && q.T); const pr = propRow(g, side); return st.map(q => q.T).concat(pr ? [pr.boil, pr.T_crit] : []); }), Ps = each(m).flatMap(g => states(g, side).l.map(q => q.p).concat([(propRow(g, side) || r).p_crit]));
      const t0 = Math.min(...Ts) - 30, t1 = Math.max(...Ts) + 45, p0 = 0.6e5, p1 = Math.max(...Ps) * 2.2, narrow = d.W < 560;
      const foot = lines(d, pts.length) + 10, plotB = d.H - foot - 36;
      px(d, tx(t0), tx(t1), 52, 14); const yy = v => Y(d, plotB - (ly(v) - ly(p0)) / (ly(p1) - ly(p0)) * (plotB - 22)), R = (a, b, c, e, fill) => d.path([[tx(a), yy(c)], [tx(b), yy(c)], [tx(b), yy(e)], [tx(a), yy(e)]], { fill, c: 'none' });
      const col = side === 'fuel' ? FU : OX, atm = 101325;
      R(t0, r.boil, atm, p1, col + '26'); R(r.T_crit, t1, r.p_crit, p1, '#8892a626');
      const disp = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].filter(v => v >= KIND.P.to(p0) && v <= KIND.P.to(p1));
      disp.forEach(v => { const y = d.Y(yy(KIND.P.from(v))); d.raw('<path d="M' + d.X(d.x0) + ' ' + y + 'H' + d.X(d.x1) + '" stroke="var(--grid)" fill="none"/>'); d.textPx(d.X(d.x0) - 5, y + 4, String(v), { a: 'end', sz: 11, c: 'soft' }); });
      d.raw('<path d="M' + d.X(d.x0) + ' 20V' + plotB + 'H' + d.X(d.x1) + '" stroke="var(--axis)" fill="none"/>'); d.textPx(4, 13, ku('P') + '(abs)', { a: 'start', c: 'soft' });
      xaxis(d, plotB, nice(d.x0, d.x1, narrow ? 4 : 8), String, 'Temperature, ' + ku('T'));
      d.path([[tx(r.T_crit), yy(p0)], [tx(r.T_crit), yy(p1)]], { c: 'soft', dash: '3 4' }); d.path([[tx(t0), yy(r.p_crit)], [tx(t1), yy(r.p_crit)]], { c: 'soft', dash: '3 4' });
      if (sat.length > 1) d.path(sat.map(q => [tx(q[0]), yy(q[1])]), { c: 'bad', w: 2.4 });
      txt(d, d.X(tx(t0)) + 8, 34, 'Liquid', { a: 'start', b: 1, c: col }); txt(d, d.X(d.x1) - 6, 34, 'Supercritical', { a: 'end', c: 'soft' });
      /* a number stands at its point. Where two would cover each other, the second steps aside and a line leads back to its true place */
      const seen = []; const list = pts.map(q => { const true_ = [d.X(tx(q.T)), d.Y(yy(q.p))], at = true_.slice(); while (seen.some(o => Math.hypot(o[0] - at[0], o[1] - at[1]) < 18)) at[0] += 20; seen.push(at); if (at[0] !== true_[0]) { line(d, [true_, at], { c: 'soft', w: 1, same: true }); d.circle(tx(q.T), yy(q.p), 2.5 / d.s, { fill: col, c: 'none' }); } return [at[0], at[1], stateText(q), col, s.f]; });
      seen.forEach(p_ => d.boxes.push([p_[0] - 10, p_[1] - 10, p_[0] + 10, p_[1] + 10]));
      const mark = (T, p, t, dx, dy) => { d.circle(tx(T), yy(p), 4 / d.s, { fill: '#fff', c: 'ink', w: 1.6, same: false }); d.note(tx(T), yy(p), dx, dy, t, {}); };
      mark(r.boil, atm, 'Boils at 1 atm, ' + C.T(r.boil), 14, -8); mark(r.T_crit, r.p_crit, 'Critical point, ' + C.T(r.T_crit) + ', ' + bar(r.p_crit), tx(r.T_crit) > (d.x0 + d.x1) / 2 ? -14 : 14, 24);
      if (sat.length > 1) d.note(tx(sat[0][0]), yy(sat[0][1]), -14, 24, 'Boils here along the jacket', {});
      if (pts.length > 1) line(d, pts.map(q => [d.X(tx(q.T)), d.Y(yy(q.p))]), { c: col, w: 1.2, dash: '5 4' });
      dots(d, list, d.H - foot + 14); if (!(sat.length > 1)) txt(d, d.X(d.x1) - 6, plotB - 8, narrow ? 'Boiling line not drawn' : 'The boiling line between the two points is not drawn: it is not in the property data', { a: 'end', c: 'soft' });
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
  const pairThroat = {
    id: 'pair-t', noScale: true, title: 'Throat and exit each pair needs', wide: true, h: 340, sub: m => 'seen from the exit, one scale, ' + C.forceT(m.t1.perf.thrust, 0) + ' at ' + bar(m.t1.perf.pc, 0) + ', each pair at its best O/F, 1-D ideal',
    draw(d, m) {
      const l = pairSizes(m); if (typeof l === 'string') return l; px(d); const g = grid(d, l.length), dmax = Math.max(...each(m).flatMap(x => { const z = pairSizes(x); return typeof z === 'string' ? [] : z.map(q => q.de); })), k = Math.min(g.w - 14, g.h - 66) / dmax;
      l.forEach((q, i) => { const [cx, top] = g.at(i), cy = top + 22 + dmax * k / 2, c = (r, o) => d.circle(X(d, cx), Y(d, cy), r * k / d.s, o);
        c(q.de / 2, { c: q.mine ? 'mod' : 'soft', w: q.mine ? 2.2 : 1.2, fill: q.mine ? '#fbe6d2' : '#eef0f4', same: false }); c(q.dt / 2, { c: 'ink', w: 1.4, fill: '#8b93a3', same: false });
        txt(d, cx, top + 15, pairName(q.r.pair), { b: q.mine, f: 'fuel ox', c: q.mine ? 'mod' : 'ink' });
        txt(d, cx, cy + dmax * k / 2 + 17, 'throat ' + dia(q.dt), { f: 'dt' }); txt(d, cx, cy + dmax * k / 2 + 33, 'exit ' + dia(q.de), { c: 'soft', f: 'eps' }); });
    }
  };
  const pairTank = {
    id: 'pair-v', noScale: true, title: 'Tank volume for the burn', wide: true, h: 260, sub: m => 'both propellants together, heights to one scale' + (burnOf(m) ? ', ' + fmt(burnOf(m), 1) + ' s burn' : ''),
    draw(d, m) {
      const l = pairSizes(m); if (typeof l === 'string') return l; if (!burnOf(m)) return 'No burn time is set for this design.'; px(d); const g = grid(d, l.length), vmax = Math.max(...each(m).flatMap(x => { const z = pairSizes(x); return typeof z === 'string' ? [] : z.map(q => q.vol || 0); }));
      l.forEach((q, i) => { const [cx, top] = g.at(i), h = g.h - 70, w = Math.min(54, g.w - 40), bot = top + g.h - 42;
        if (q.vol) can(d, cx - w / 2, bot, w, Math.max(6, q.vol / vmax * h), q.mine ? '#e8a565' : '#c8cfda', 'fuel ox');
        txt(d, cx, top + g.h - 20, pairName(q.r.pair), { b: q.mine, c: q.mine ? 'mod' : 'ink' }); txt(d, cx, top + g.h - 4, q.vol ? fmt(q.vol, 1) + ' L, ' + flow(q.md) : 'no density held', { c: 'soft', f: 'md' }); });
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
  const PANELS = [['Gas temperature', 'gas_t', m => x => KIND.T.to(m.tgas(x)), () => ku('T'), 0], ['Gas pressure', 'pc', m => x => KIND.P.to(m.pwall(x) * 1e5), () => ku('P') + '(abs)', 1], ['Mach number', 'mach', m => x => m.mach(x), () => '', 2]];
  const gasAlong = {
    id: 'gas-x', noScale: true, title: 'Gas along the engine', wide: true, x: true, h: 640, sub: () => '1-D isentropic with the chamber gamma, engine drawn to scale above', box: m => [m.xmin, 0, m.xmax, outer(m, m.xmin)],
    draw(d, m) {
      const L = 52, Rp = 20, sc = (d.W - L - Rp) / (Math.max(...each(m).map(g => g.xmax)) - Math.min(...each(m).map(g => g.xmin)) + 16), R = Math.max(...each(m).map(g => outer(g, g.xmin))), eng = Math.min(260, 2 * R * sc), top = 8, mid = top + eng / 2;
      px(d, m.xmin - 16, m.xmax, L, Rp); const k = Math.min(d.s, eng / 2 / R), y = r => Y(d, mid - r * k), prof = V.wall(m, m.xmin, m.xmax);
      d.path(prof.map(p => [p[0], y(p[1])]).concat(prof.slice().reverse().map(p => [p[0], y(-p[1])])), { fill: V.COL.gas, c: 'none' });
      [1, -1].forEach(s => { d.path(prof.map(p => [p[0], y(s * p[1])]), { c: 'ink', w: 1.4 }); d.path(prof.map(p => [p[0], y(s * outer(m, p[0]))]), { c: 'soft', w: 0.8 }); });
      d.path([[m.xmin - 16, y(0)], [m.xmax, y(0)]], { c: 'line', dash: '14 3 2 3', same: true });
      if (k < d.s * 0.98) d.textPx(d.X(m.xmin) + 6, mid - 6, 'radius drawn ' + fmt(k / d.s, 2) + ' times the length scale', { a: 'start', c: 'soft' });
      const xs = prof.map(p => p[0]), gap = 30, h = (d.H - top - eng - 40 - 3 * gap) / 3, narrow = d.W < 560;
      PANELS.forEach(([name, f, fn, unit, dp], i) => {
        const pt = top + eng + gap + i * (h + gap), vals = each(m).flatMap(g => g.cx.map(fn(g))), hi = Math.max(...vals) * 1.16, lo = 0, fm = fn(m), yy = panel(d, pt, h, lo, hi, name + (unit() ? ', ' + unit() : ''));
        d.path(xs.map(x => [x, yy(fm(x))]), { c: 'mod', w: 2.4, f }); d.path([[m.xt, yy(lo)], [m.xt, yy(hi)]], { c: 'line', dash: '3 4', same: true });
        [[m.xmin, 'start', 6], [m.xt, 'start', 6], [m.xmax, 'end', -2]].forEach(([x, a, dx]) => { const v = fm(x); d.circle(x, yy(v), 3 / d.s, { fill: 'var(--mod)', c: 'none' }); txt(d, d.X(x) + dx, d.Y(yy(v)) + (v > 0.7 * hi ? 17 : -8), fmt(v, dp === 1 && v > 10 ? 1 : dp), { a, f }); });
        if (i === 0) txt(d, d.X(m.xt), pt - 5, 'throat', { c: 'soft' });
      });
      xaxis(d, d.H - 40, nice(m.xmin, m.xmax, narrow ? 4 : 9), v => String(+KIND.Lmm.to(v / 1e3).toPrecision(4)), 'x from the throat, ' + ku('Lmm'));
    }
  };
  const gasAt = {
    id: 'gas-at', title: 'Gas at the station', at: true, wide: true, h: 210, noScale: true, sub: m => (A.cursor == null ? 'throat, move over a chart for another station' : 'x = ' + C.mmT(clamp(A.cursor, m.xmin, m.xmax), 1)) + ', 1-D',
    box: m => { const x = A.cursor == null ? m.xt : clamp(A.cursor, m.xmin, m.xmax); return [x - 1, -m.rAt(x), x + 1, m.rAt(x)]; },
    draw(d, m) {
      px(d); const x = A.cursor == null ? m.xt : clamp(A.cursor, m.xmin, m.xmax), r = m.rAt(x), rmax = Math.max(...each(m).map(g => Math.max(g.rAt(g.xmin), g.rAt(g.xmax)))), narrow = d.W < 620, R = Math.min(d.H / 2 - (narrow ? 62 : 24), narrow ? d.W / 4 : 90), k = R / rmax, cx = narrow ? d.W / 2 : R + 60, cy = narrow ? R + 10 : d.H / 2 - 10, col = V.ramp(m.tgas(x), m.ranges.gas_t[0], m.ranges.gas_t[1]);
      d.circle(X(d, cx), Y(d, cy), r * k / d.s, { fill: col, c: 'ink', w: 2, same: false });
      line(d, [[cx - r * k, cy], [cx + r * k, cy]], { c: 'ink', w: 1 }); line(d, head(cx + r * k, cy, 0, 8), { fill: 'var(--ink)', c: 'none' }); line(d, head(cx - r * k, cy, Math.PI, 8), { fill: 'var(--ink)', c: 'none' });
      txt(d, cx, cy + r * k + 22, 'gas section ' + dia(2 * r), { f: 'dt contr eps' });
      const rows = [['Temperature', C.T(m.tgas(x)), 'gas_t'], ['Pressure', bar(m.pwall(x) * 1e5), 'pc'], ['Mach number', fmt(m.mach(x), 2), 'mach'], [narrow ? 'Area / throat' : 'Area over throat area', fmt(Math.pow(r / m.rt, 2), 2), 'eps']];
      rows.forEach(([n, v, f], i) => { const tx = narrow ? 12 + (i % 2) * d.W / 2 : 2 * R + 160 + i * (d.W - 2 * R - 170) / 4, y = narrow ? d.H - 72 + Math.floor(i / 2) * 42 : d.H / 2 - 16; txt(d, tx, y, n, { a: 'start', c: 'soft' }); txt(d, tx, y + 22, v, { a: 'start', b: 1, sz: 15, f }); });
    }
  };

  /* ---------------- 1.3 over O/F ---------------- */
  const ofCurves = {
    id: 'of-gas', noScale: true, title: 'Temperature, c* and flow over O/F', wide: true, h: 520, sub: m => 'equilibrium, ' + bar(m.t1.perf.pc, 0) + ', thrust held at ' + C.forceT(m.t1.perf.thrust, 0),
    draw(d, m) {
      const dat = ofRows(m); if (typeof dat === 'string') return dat; const rows = dat.rows, p = m.t1.perf, all = each(m).flatMap(g => { const z = ofRows(g); return typeof z === 'string' ? [] : z.rows; }), xs = all.map(r => r.of);
      px(d, Math.min(...xs), Math.max(...xs), 56, 20); const best = rows.reduce((a, b) => (b.cstar_ideal > a.cstar_ideal ? b : a)), narrow = d.W < 560;
      const P = [['Chamber temperature, ' + ku('T'), r => KIND.T.to(r.tc_K), KIND.T.to(p.tc), 0], ['Ideal c*, m/s', r => r.cstar_ideal, p.cstar_ideal, 0], [(narrow ? 'Mass flow, ' + ku('M') : 'Mass flow for the thrust, ' + ku('M') + '  (oxidiser blue, fuel orange)'), r => KIND.M.to(r.mdot), KIND.M.to(p.mdot), 3]];
      const gap = 30, h = (d.H - 20 - 44 - 3 * gap) / 3 + 4;
      P.forEach(([name, f, now, dp], i) => {
        const pt = 24 + i * (h + gap), vals = all.map(f).concat(now), hi = Math.max(...vals), lo = i === 2 ? 0 : Math.min(...vals), pad = (hi - lo) * 0.2, yy = panel(d, pt, h, i === 2 ? 0 : lo - pad, hi + pad, name);
        if (i === 2) { const ox = rows.map(r => [r.of, yy(KIND.M.to(r.mdot_ox))]), base = rows.map(r => [r.of, yy(0)]).reverse(); d.path(ox.concat(base), { fill: OX + '40', c: 'none' }); d.path(rows.map(r => [r.of, yy(f(r))]).concat(ox.slice().reverse()), { fill: FU + '40', c: 'none' }); }
        d.path(rows.map(r => [r.of, yy(f(r))]), { c: 'mod', w: 2.4, f: i === 2 ? 'md' : 'of' });
        d.path([[p.of, yy(i === 2 ? 0 : lo - pad)], [p.of, yy(hi + pad)]], { c: 'ink', dash: '5 4', same: true });
        d.path([[best.of, yy(i === 2 ? 0 : lo - pad)], [best.of, yy(hi + pad)]], { c: '#2f7d4f', dash: '2 3', same: true });
        d.circle(p.of, yy(now), 4 / d.s, { fill: 'var(--ink)', c: 'none' }); txt(d, d.X(p.of) + 7, d.Y(yy(now)) + (i === 2 ? -9 : 15), fmt(now, dp), { a: 'start', b: 1, f: i === 2 ? 'md' : 'of' });
        if (i === 1) { d.circle(best.of, yy(best.cstar_ideal), 4 / d.s, { fill: '#2f7d4f', c: 'none' }); txt(d, d.X(best.of), d.Y(yy(best.cstar_ideal)) - 9, fmt(best.cstar_ideal, 0), {}); }
        if (i === 0) { txt(d, d.X(p.of) + (p.of < best.of ? -6 : 6), pt + h - 8, narrow ? 'design ' + fmt(p.of, 2) : 'this design, O/F ' + fmt(p.of, 2), { a: p.of < best.of ? 'end' : 'start', f: 'of' }); txt(d, d.X(best.of) + (p.of < best.of ? 6 : -6), pt + h - 8, (narrow ? 'best c* ' : 'best c* at O/F ') + fmt(best.of, 2), { a: p.of < best.of ? 'start' : 'end' }); }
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

  /* ---------------- 1.3 composition ---------------- */
  const SP = { CO: '#7b6fd0', H2: '#4aa8d8', H2O: '#2f7f6f', CO2: '#c9702b', H: '#d5b23c', OH: '#c8537a', O2: '#3b7dd8', CH4: '#7a8a3a', O: '#a0522d', NO: '#8a5fb0', N2: '#8d99ab' }, spc = n => SP[n] || '#9aa2b1';
  const white = (d, x, y, t, sz) => d.raw('<text x="' + x + '" y="' + y + '" text-anchor="middle" font-weight="600" style="fill:#fff;stroke:none;font-size:' + sz + 'px">' + t + '</text>');      /* without the halo of the views */
  const STN = [['chamber', 'Chamber'], ['throat', 'Throat'], ['exit', 'Exit']], sub_ = n => n.replace(/(\d+)/g, '<tspan baseline-shift="sub" style="font-size:9px">$1</tspan>');
  const shares = g => { const l = Object.entries(g.species).filter(([, v]) => Math.max(...v) >= 0.01).sort((a, b) => b[1][0] - a[1][0]); return l; };
  const mixAlong = {
    id: 'mix-x', noScale: true, title: 'Composition at three stations', wide: true, x: true, h: 360, sub: () => 'mole fractions, CEA equilibrium. Nothing is known between the stations', box: m => [m.xmin, 0, m.xmax, outer(m, m.xmin)],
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
      if (contourFile(m)) return 'The contour is from a file, so other sizes are not drawn.'; const l = points(m, x); if (typeof l === 'string') return l; px(d);
      const S = each(m).flatMap(g => { const z = points(g, x); return typeof z === 'string' ? [] : z.map(q => shape(g, q.r)); }), left = Math.max(...S.map(q => -q.x0)), right = Math.max(...S.map(q => q.x1)), R = Math.max(...S.map(q => q.r)), narrow = d.W < 620, tw = narrow ? 0 : 250, rh = (d.H - 8) / l.length, head_ = narrow ? 36 : 8;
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
  const rowsOf = rowsView('of', 'of-out', 'The engine over O/F'), rowsPc = rowsView('pc', 'pc-out', 'The engine over chamber pressure');
  V.add('1.1', [flows, pathView(['fuel', 'ox'])]);
  V.add('1.1/fuel', [range('fuel'), pathView(['fuel'])]);
  V.add('1.1/ox', [range('ox'), pathView(['ox'])]);
  V.add('1.1/pairs', [pairThroat, pairTank]);
  V.add('1.2', [opFlow, opCircles]);
  V.add('1.3', [gasAlong, mixBars, ofFlows]);
  V.add('1.3/x', [gasAlong, gasAt]);
  V.add('1.3/of', [ofCurves, Object.assign({}, ofFlows, { wide: true })]);
  V.add('1.3/mix', [mixAlong, Object.assign({}, mixBars, { wide: true })]);
  V.add('1.4', [rowsPc, rowsOf]);
  V.add('1.5', [corners, winMap]);
  /* the lines under Sweeps come and go (DYN): their views are made from what each one varies */
  const sweepOf = id => { let L = null; try { L = JSON.parse(localStorage.getItem('bsepCaeSweeps') || 'null'); } catch (e) { L = null; } const x = (Array.isArray(L) ? L : []).find(q => q.id === id); return x ? x.x : id.split('/')[1]; };
  const lineViews = x => (x === 'of' ? [rowsOf, ringView(m => points(m, 'of'), 'of-ring', 'Throat and exit', 'of')] : x === 'pc' ? [rowsPc, ringView(m => points(m, 'pc'), 'pc-ring', 'Throat and exit', 'pc')]
    : x === 'eps' ? [ringView(epsPts, 'eps-ring', 'Throat and exit over the area ratio', 'eps')] : [ringView(fourPc, 'p4-ring', 'Throat and exit at four pressures', 'pc'), rowsOf]);
  V.add('1.4/*', id => lineViews(sweepOf(id)));
})(CAE);
