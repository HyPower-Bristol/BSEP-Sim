// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 7, Feed (see js/views.js). Schematics with the pressure at each point, tanks and lines drawn to scale, valve times and the ring at
   the jacket inlet. The schematics are drawn in px (screen coordinates, y down): flat() sets the frame and Y() turns them into the units of the kit. */
(function (C) {
  const V = C.views, { A, q, H } = C, FC = '#c9702b', OC = '#3b7dd8', GAS = '#dfe4ec', STEEL = '#b9c0cb', SIDES = ['fuel', 'ox'], col = s => (s === 'fuel' ? FC : OC);

  /* ================================================================ drawing in px ================================================================ */
  const flat = d => d.frame(0, 0, d.W, d.H, { pad: [0, 0, 0, 0] });
  const path = (d, pts, o) => d.path(pts.map(p => [p[0], d.H - p[1]]), o);
  const line = (d, x0, y0, x1, y1, o) => path(d, [[x0, y0], [x1, y1]], o);
  const rect = (d, x, y, w, h, o) => path(d, [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], Object.assign({ close: true }, o));
  const dot = (d, x, y, r, o) => d.circle(x, d.H - y, r, o);
  const name = (d, x, y, t, o) => d.textPx(x, y, t, o);                       // a word, the same in both designs
  const val = (d, x, y, t, o) => d.text(x, d.H - y, t, Object.assign({}, o, { f: (o && o.f) || 'at.' + Math.round(x) + '.' + Math.round(y) }));      // a number: gets the compared design's in brackets. Without an input it is matched by its place
  const arrow = (d, x, y, dx, dy, c) => { const l = Math.hypot(dx, dy) || 1, u = dx / l, v = dy / l; path(d, [[x, y], [x - 8 * u + 4 * v, y - 8 * v - 4 * u], [x - 8 * u - 4 * v, y - 8 * v + 4 * u]], { fill: c, c: 'none' }); };
  const chars = t => String(t).replace(/<[^>]+>/g, '').length * 6.4;
  const wrap = (t, w) => { const out = ['']; for (const s of String(t).split(' ')) { const i = out.length - 1, n = (out[i] ? out[i] + ' ' : '') + s; if (chars(n) > w && out[i] && out.length < 2) out.push(s); else out[i] = n; } return out; };
  /* the width of the strip of views, for a height that follows the layout */
  const vw = () => { const e = typeof document !== 'undefined' && q('#vx'); const w = (e && e.clientWidth) || 900; return C.compare && C.compare.model() && C.compare.side() ? w / 2 : w; };

  /* a view whose layout depends on its height: a narrow one is drawn at 0.9 of h (views.js), which is taken back */
  const tall = v => (vw() < 440 ? Math.ceil(v / 0.9) : v);

  /* ================================================================ words and numbers ================================================================ */
  const nm = (m, s) => { const o = m.cfg.operating || {}, t = String(s === 'fuel' ? o.fuel || 'Fuel' : o.oxidizer || 'LOX'); return t === 'LOX' ? 'LOx' : t.length > 3 ? t[0] + t.slice(1).toLowerCase().replace(/_/g, ' ') : t; };
  const P = (v, dp) => kd('P', v, dp == null ? 1 : dp), PU = (v, dp) => P(v, dp) + ' ' + ku('P'), mm = (v, dp) => kd('Lmm', v, dp == null ? 2 : dp) + ' ' + ku('Lmm'), Len = v => kd('Lm', v, 2) + ' ' + ku('Lm'), Ms = v => kd('M', v, 3) + ' ' + ku('M');
  const Lt = (v, dp) => fmt(v * 1e3, dp == null ? 2 : dp) + ' L', mL = v => fmt(v * 1e6, 0) + ' mL', ms = v => fmt(v * 1e3, v && Math.abs(v) < 0.01 ? 1 : 0) + ' ms', mono = v => (Math.abs(v) < 500 ? '0' : (v < 0 ? '+' : '−') + P(Math.abs(v), Math.abs(v) < 1e5 ? 2 : 1));
  const burnS = () => +A.feedBurn || 5, FS = m => m.cfg.feed_system;
  /* the result of a run, or the sentence that says why there is none */
  const res = (m, id, task, params, run, how) => { const t = m.task(id, task, params, run ? { run: true, label: how } : undefined); if (t && t.busy) return { msg: 'Calculating.' }; if (t && t.err) return { msg: 'This run has no result: ' + t.err }; return t && t.d ? { d: t.d, old: !!t.old } : { msg: how }; };
  const sysRes = m => res(m, 'feed-sys', 'feed_system', { burn_s: burnS() }, true, 'Feed line budget');
  const NEED_FS = 'Add a feed system to see this.';

  /* a click on a part goes to its input in the cards of the page */
  if (typeof document !== 'undefined') document.addEventListener('click', e => {
    const f = e.target.closest && e.target.closest('#vx [data-f]'); if (!f) return;
    for (const k of f.dataset.f.split(' ')) { const [kind, ...r] = k.split('.'), p = r.join('.'), s = kind === 'fp' ? '[data-fp="' + p + '"]' : kind === 'sup' ? '[data-sup="' + p + '.how"]' : kind === 'rg' ? '[data-rg="' + p + '"]' : k === 'burn' ? '[data-fburn]' : ''; const i = s && [].find.call(document.querySelectorAll(s), x => x.offsetParent); if (i) { i.focus(); i.scrollIntoView({ block: 'nearest' }); return; } }
  });

  /* ================================================================ symbols, centred at x, y ================================================================ */
  const chamber = (d, m, x, y, w, h, f) => { const n = m.cx.length, x0 = m.cx[0], L = m.cx[n - 1] - x0, R = Math.max(...m.cr), k = Math.min(w / L, h / 2 / R), X = v => x - L * k / 2 + (v - x0) * k, up = m.cx.map((v, i) => [X(v), y - m.cr[i] * k]), dn = m.cx.map((v, i) => [X(v), y + m.cr[i] * k]).reverse(); path(d, up.concat(dn), { fill: '#fdf1e4', c: 'none' }); path(d, up, { c: 'ink', w: 1.6, f, same: true }); path(d, dn.reverse(), { c: 'ink', w: 1.6, same: true }); line(d, up[0][0], up[0][1], up[0][0], y + m.cr[0] * k, { c: 'ink', w: 3, same: true }); };
  const SYM = {
    valve(d, x, y, c, f, open) { for (const s of [-1, 1]) path(d, [[x + s * 12, y - 8], [x, y], [x + s * 12, y + 8]], { fill: open === 0 ? c : '#fff', c: 'none', f }), path(d, [[x + s * 12, y - 8], [x, y], [x + s * 12, y + 8]], { c: 'ink', close: true, f }); line(d, x, y, x, y - 14, { c: 'ink' }); line(d, x - 6, y - 14, x + 6, y - 14, { c: 'ink', w: 2 }); },
    filter(d, x, y, c, f) { path(d, [[x - 12, y], [x, y - 12], [x + 12, y], [x, y + 12]], { fill: '#fff', c: 'none', f }); path(d, [[x - 12, y], [x, y - 12], [x + 12, y], [x, y + 12]], { c: 'ink', close: true, f }); line(d, x, y - 12, x, y + 12, { c: 'ink', dash: '3 2' }); },
    orifice(d, x, y, c, f) { for (const s of [-1, 1]) { line(d, x, y + s * 13, x, y + s * 4, { c: 'ink', w: 4, f }); } },
    venturi(d, x, y, c, f) { for (const s of [-1, 1]) path(d, [[x - 14, y + s * 11], [x - 3, y + s * 4], [x + 14, y + s * 11]], { c: 'ink', w: 2, f }); },
    entrance(d, x, y, c, f) { for (const s of [-1, 1]) path(d, [[x - 10, y + s * 13], [x - 4, y + s * 5], [x + 10, y + s * 5]], { c: 'ink', w: 2, f }); },
    elbow(d, x, y, c, f) { rect(d, x - 10, y - 10, 20, 20, { fill: '#fff', c: 'none', f }); rect(d, x - 10, y - 10, 20, 20, { c: 'ink', f }); path(d, [[x - 10, y], [x - 4, y + 1], [x - 1, y + 4], [x, y + 10]], { c, w: 3 }); },
    change(d, x, y, c, f) { path(d, [[x - 10, y - 9], [x + 10, y - 4], [x + 10, y + 4], [x - 10, y + 9]], { c: 'ink', close: true, f }); },
    loss(d, x, y, c, f) { rect(d, x - 11, y - 9, 22, 18, { fill: '#fff', c: 'none', f }); rect(d, x - 11, y - 9, 22, 18, { c: 'ink', f }); name(d, x, y + 4, 'K', { sz: 11 }); },
    pipe(d, x, y, c, f) { line(d, x - 20, y, x + 20, y, { c, w: 7, f }); },
    manifold(d, x, y, c, f) { dot(d, x, y, 13, { fill: '#fff', c: 'ink', f }); dot(d, x, y, 7, { c: 'ink', f }); },
    jacket(d, x, y, c, f) { rect(d, x - 20, y - 13, 40, 26, { fill: V.COL.liner, c: 'none', f }); for (const k of [-8, 0, 8]) rect(d, x - 18, y + k - 2.5, 36, 5, { fill: '#a9d3e6', c: 'ink', w: 0.6, f }); },
    injector(d, x, y, c, f) { rect(d, x - 5, y - 15, 10, 30, { fill: STEEL, c: 'none', f }); rect(d, x - 5, y - 15, 10, 30, { c: 'ink', f }); for (const k of [-8, 0, 8]) line(d, x - 5, y + k, x + 5, y + k, { c, w: 2.5 }); },
    supply(d, x, y, c, f) { path(d, [[x - 18, y - 11], [x + 6, y - 11], [x + 18, y], [x + 6, y + 11], [x - 18, y + 11]], { fill: c, c: 'none', op: 0.8, f }); },
    tank(d, x, y, c, f) { tank(d, x - 13, y - 17, 26, 34, 0.7, c, f); }
  };
  /* a tank: domed ends, the liquid up to the level (0 to 1 of the straight part and the ends together) */
  const tank = (d, x, y, w, h, level, c, f, o) => {
    o = o || {}; const e = Math.min(w / 4, h / 5), pts = [], ry = yy => { const t = yy < y + e ? (y + e - yy) / e : yy > y + h - e ? (yy - (y + h - e)) / e : 0; return w / 2 * Math.sqrt(Math.max(0, 1 - t * t * 0.75)); }, ys = [0, 0.25, 0.5, 0.75, 1].map(k => y + e * k).concat([0, 0.25, 0.5, 0.75, 1].map(k => y + h - e + e * k));
    const band = (a, b, fill, op) => { if (b - a < 0.3) return; const l = [a].concat(ys.filter(v => v > a && v < b), [b]); path(d, l.map(v => [x + w / 2 - ry(v), v]).concat(l.slice().reverse().map(v => [x + w / 2 + ry(v), v])), { fill, c: 'none', op, f }); };
    band(y, y + h, o.gas || GAS); band(y + h * (1 - Math.max(0, Math.min(1, level))), y + h, c, 0.6);
    path(d, ys.map(v => [x + w / 2 - ry(v), v]).concat(ys.slice().reverse().map(v => [x + w / 2 + ry(v), v])), { c: 'ink', w: 1.6, close: true, dash: o.dash, f, same: true }); return band;
  };

  /* ================================================================ a path as a schematic, wrapping into rows ================================================================ */
  const CW = () => (C.compare && C.compare.model() ? 132 : 104), RH = 136;
  const rowsOf = (n, w) => Math.ceil(n / Math.max(2, Math.floor((w - 12) / CW())));
  /* items: { sym, name, lines: [under], node: pressure after it, f, miss }. Returns the y under the chain */
  const chain = (d, m, items, y0, c) => {
    const per = Math.max(2, Math.floor((d.W - 12) / CW())), rows = Math.ceil(items.length / per), cw = (d.W - 12) / Math.min(per, items.length);
    items.forEach((it, i) => {
      const k = i % per, r = Math.floor(i / per), x = 6 + cw * (k + 0.5), y = y0 + r * RH + 62, last = i === items.length - 1;
      if (k || i) line(d, x - cw / 2, y, x, y, { c, w: 3 }); if (!last && k < per - 1) line(d, x, y, x + cw / 2, y, { c, w: 3 });
      if (!last && k === per - 1) { path(d, [[x, y], [x + cw / 2 - 3, y], [x + cw / 2 - 3, y + 62], [6, y + 62], [6, y + RH], [6 + 4, y + RH]], { c, w: 3 }); }
      if (it.sym === 'chamber') chamber(d, m, x + 6, y, Math.min(86, cw - 14), 44, it.f); else if (it.miss) { rect(d, x - 16, y - 12, 32, 24, { fill: 'var(--panel, #fff)', c: 'none', f: it.f }); rect(d, x - 16, y - 12, 32, 24, { c: 'soft', dash: '4 3', f: it.f }); name(d, x, y + 4, '?', { c: 'soft' }); } else SYM[it.sym](d, x, y, c, it.f);
      wrap(it.name, cw - 6).forEach((t, j, a) => name(d, x, y - 36 + (j - a.length + 1) * 13 + 4, t, { f: it.f, b: 1 }));
      (it.lines || []).forEach((t, j) => (t && val(d, x, y + 32 + j * 14, t, { f: it.f, c: it.tone && j === it.tone[0] ? it.tone[1] : it.miss ? 'soft' : 'ink' })));
      if (it.node != null && !last) val(d, k < per - 1 ? x + cw / 2 : x + cw / 2 - 20, y - 16, it.node, { b: 1, f: it.f });
    });
    return y0 + rows * RH;
  };

  /* ---------- the pressure budget ---------- */
  const budget = (m, s) => { const t = (m.t2 && m.t2.feed_budget) || (m.t1.feed && m.t1.feed.budget); return t && t[s] && t[s].p_delivery != null ? t[s] : null; };
  const KSYM = { lines: 'pipe', inlet_fitting: 'entrance', inlet_manifold: 'manifold', turn_in: 'elbow', pass_turn: 'elbow', turn_out: 'elbow', jacket: 'jacket', injector_manifold: 'manifold', orifice: 'orifice', injector: 'injector', ring: 'manifold' };
  const LABEL = { lines: 'Lines', jacket: 'Jacket', orifice: 'Orifice', injector: 'Injector' };
  const key = (s, k) => (k === 'lines' ? (s === 'fuel' ? 'lf' : 'lo') : k === 'orifice' ? (s === 'fuel' ? 'of' : 'oo') : k === 'injector' ? (s === 'fuel' ? 'dpf' : 'dpo') : k === 'jacket' ? 'jacket' : 'sup.' + s + '.' + k);
  const feeds = (m, s) => { const c = [].concat(m.cfg.cooling || [])[0], o = m.cfg.operating; return !!c && (c.coolant === (o.oxidizer || 'LOX') ? s === 'ox' : c.coolant !== 'WATER' && s === 'fuel'); };
  /* the path of a side in flow order. all: also the parts that are not entered */
  const pathItems = (m, s, all) => {
    const b = budget(m, s); let p = b.p_delivery; const out = [{ sym: 'supply', name: nm(m, s) + ' delivery', node: P(p), lines: [PU(p)], f: s === 'fuel' ? 'pf' : 'po' }];
    b.rows.slice().reverse().filter(r => r.key !== 'pc' && (all || r.included)).forEach(r => { if (r.included) p -= r.dp; out.push({ sym: KSYM[r.key] || 'loss', name: LABEL[r.key] || r.label, miss: !r.included, lines: [r.included ? mono(r.dp) + ' ' + ku('P') : 'not included'], node: P(p), f: key(s, r.key) }); });
    if (feeds(m, s) && !b.rows.some(r => r.key === 'jacket')) out[out.length - 1].lines.push('jacket not solved');
    const pc = m.t1.perf.pc; out.push({ sym: 'chamber', name: 'Chamber', lines: ['pc ' + PU(pc), (b.margin < 0 ? 'short ' : 'spare ') + PU(Math.abs(b.margin))], tone: [1, b.margin < 0 ? 'bad' : 'mod'], f: s === 'fuel' ? 'sp' : 'po' }); return out;
  };
  const missing = b => b.rows.filter(r => !r.included).length;
  const NEED_P = 'Add the feed pressures to see this.';
  const budgetView = (sides, all) => ({
    noScale: true, id: 'bud' + sides.join('') + (all ? 'all' : ''), title: sides.length > 1 ? 'Both sides, delivery to chamber' : 'Path of the propellant', wide: true, sub: () => 'pressures in ' + ku('P') + ' absolute, schematic',
    get h() { const m = C.model; if (!m || !budget(m, 'fuel')) return 120; const w = vw() - 2; return tall(sides.reduce((a, s) => a + rowsOf(pathItems(m, s, all).length, w) * RH + (all || !missing(budget(m, s)) ? 4 : 36), 4)); },
    draw(d, m) {
      if (!budget(m, sides[0])) return NEED_P; flat(d); let y = 0;
      for (const s of sides) { const b = budget(m, s); y = chain(d, m, pathItems(m, s, all), y, col(s)); if (!all && missing(b)) { const said = [nm(m, s) + ': ' + missing(b) + ' loss' + (missing(b) > 1 ? 'es' : '') + ' not included,', 'so the real pressure needed is higher']; (d.W < 520 ? said : [said.join(' ')]).forEach((t, k) => name(d, 8, y + 8 + k * 14, t, { a: 'start', c: 'soft' })); y += 32; } y += 4; }
    }
  });

  /* ---------- fittings and manifolds: each loss as a bar at its place ---------- */
  const lossView = {
    id: 'loss', title: 'Loss at each place on the path', wide: true, sub: () => 'losses in ' + ku('P') + ', bars at one scale',
    get h() { return tall(vw() < 640 ? 520 : 390); },
    draw(d, m) {
      if (!budget(m, 'fuel')) return NEED_P; flat(d);
      const list = s => budget(m, s).rows.slice().reverse().filter(r => r.key !== 'pc'), max = Math.max(...SIDES.flatMap(s => list(s).map(r => r.dp || 0))), narrow = d.W < 640, H2 = d.H / 2;
      SIDES.forEach((s, j) => {
        const l = list(s), y = j * H2 + 40, x0 = narrow ? 4 : 96, cw = (d.W - x0 - 4) / l.length, base = j * H2 + H2 - 16, full = base - y - 62;
        name(d, 6, narrow ? j * H2 + 12 : y + 4, nm(m, s) + ' side', { a: 'start', b: 1 }); line(d, x0, y, d.W - 4, y, { c: col(s), w: 3 });
        l.forEach((r, i) => {
          const x = x0 + cw * (i + 0.5), f = key(s, r.key), mine = !['lines', 'jacket', 'injector', 'orifice'].includes(r.key), sym = KSYM[r.key] || 'loss';
          if (r.included) SYM[sym](d, x, y, col(s), f); else { rect(d, x - 14, y - 11, 28, 22, { fill: 'var(--panel, #fff)', c: 'none', f }); rect(d, x - 14, y - 11, 28, 22, { c: 'soft', dash: '4 3', f }); }
          wrap(narrow ? (r.label || '').replace('of the channels', '').replace('into the channels', 'in').replace('manifold', 'manif.').replace(' fitting', ' fit.').replace(' channels', '') : LABEL[r.key] || r.label, cw - 4).forEach((t, k) => name(d, x, y + 27 + k * 12, t, { sz: narrow ? 9 : 11, f }));
          const h = r.included ? Math.max(1.5, full * r.dp / max) : 0; if (h) { rect(d, x - Math.min(18, cw * 0.3), base - h, Math.min(36, cw * 0.6), h, { fill: mine ? col(s) : STEEL, c: 'none', f }); }
          val(d, x, base - h - 5, r.included ? (r.dp < 500 ? '0' : P(r.dp, 2)) : narrow ? 'none' : 'not entered', { f, c: r.included ? 'ink' : 'soft', sz: narrow ? 9 : 11 });
          line(d, x - cw / 2 + 3, base, x + cw / 2 - 3, base, { c: 'line' });
        });
        if (!narrow) name(d, 6, base - 4, 'Loss, ' + ku('P'), { a: 'start', c: 'soft', sz: 11 });
      });
    }
  };

  /* ---------- the stand tanks ---------- */
  const STAND = { fuel: 11.5e-3, ox: 157e-3 };      // usable volume of the AEL J1 tanks, ICD AEDN-1904 issue 2 p8 and p9, the volumes the predicted fire works with
  const setting = m => { const o = m.cfg.operating || {}; return Object.assign({ pc: m.t1.perf.pc, of: m.t1.perf.of }, o.oxidizer === 'N2O' && isNum(o.ox_T) ? { ox_T: o.ox_T } : {}); };      /* as the card asks for it */
  const fire = m => res(m, 'fire-feed', 'fire', { setting: setting(m) }, true, 'Predicted fire (stand limits, tanks)');
  const use = (m, d, s) => { const p = d.propellant || {}, held = p[s + '_tank_kg'], st = s === 'fuel' ? p.fuel_start_stop_kg : 0, burn = m.t1.perf['mdot_' + s] * burnS(); return isNum(held) ? { held, st, burn, used: st + burn, left: held - st - burn } : null; };
  const noCool = m => !(m.cfg.cooling || []).length;
  const standTanks = {
    id: 'stand', title: 'Stand tanks, before and after the fire', wide: true, sub: () => 'tank volumes to one scale, shape assumed, level as share of the usable volume',
    get h() { return tall(vw() < 560 ? 520 : 320); },
    draw(d, m) {
      if (noCool(m)) return 'The fire on the stand tanks is worked with a cooled engine, and this one has no jacket.'; const r = fire(m); if (!r.d) return r.msg === 'Predicted fire (stand limits, tanks)' ? 'The predicted fire has no result yet.' : r.msg; const u = SIDES.map(s => use(m, r.d, s)); if (u.some(x => !x)) return 'The stand holds no tank for one of these propellants.'; flat(d);
      const two = d.W < 560, gh = two ? d.H / 2 : d.H, gw = two ? d.W : d.W / 2, big = gh - 100, size = v => big * Math.cbrt(v / STAND.ox);
      SIDES.forEach((s, j) => {
        const x = two ? 0 : j * gw, y = two ? j * gh : 0, h = size(STAND[s]), w = h * 0.55, base = y + gh - 52, xs = [x + gw * 0.28, x + gw * 0.7], after = u[j].left / u[j].held;
        name(d, x + gw / 2, y + 16, nm(m, s) + ' tank, ' + Lt(STAND[s], 1) + ' usable', { b: 1 });
        [1, after].forEach((lv, k) => { tank(d, xs[k] - w / 2, base - h, w, h, lv, col(s), 'burn'); line(d, xs[k], base, xs[k], base + 8, { c: col(s), w: 3 }); name(d, xs[k], base + 22, k ? 'After ' + fmt(burnS(), 1) + ' s' : 'Before', { f: 'burn' }); val(d, xs[k], base + 37, k ? (u[j].left < 0 ? 'short ' + fmt(-u[j].left, 2) + ' kg' : fmt(u[j].left, u[j].left > 99 ? 1 : 2) + ' kg left') : fmt(u[j].held, u[j].held > 99 ? 1 : 2) + ' kg', { f: 'burn', c: k && u[j].left < 0 ? 'bad' : 'ink' }); });
        arrow(d, xs[1] - w / 2 - 8, base - h / 2, 1, 0, 'var(--ink2)'); line(d, xs[0] + w / 2 + 6, base - h / 2, xs[1] - w / 2 - 14, base - h / 2, { c: 'soft' }); val(d, (xs[0] + xs[1]) / 2, base - h / 2 - 8, '−' + fmt(u[j].used, 2) + ' kg', { f: 'burn' });
      });
    }
  };
  const standOne = s => ({
    noScale: true, id: 'stand' + s, title: 'Stand tank through the fire', wide: false, h: 340, sub: () => 'level to scale of the usable volume, shape assumed',
    draw(d, m) {
      if (noCool(m)) return 'The fire on the stand tank is worked with a cooled engine, and this one has no jacket.'; const r = fire(m); if (!r.d) return r.msg; const u = use(m, r.d, s); if (!u) return 'The stand holds no tank for this propellant.'; flat(d);
      const h = d.H - 84, w = Math.min(h * 0.55, d.W * 0.3), x = Math.max(70, d.W * 0.4 - w / 2), y = 34, Y = kg => y + h * (1 - Math.max(0, kg) / u.held), L = kg => Lt(kg / u.held * STAND[s]);
      const band = tank(d, x, y, w, h, 1, col(s), 'burn'), top = Y(u.left + u.burn), low = Y(u.left); if (u.st) band(y, top, '#ffffff', 0.55); band(top, low, u.left < 0 ? 'var(--crit)' : '#ffffff', 0.35); line(d, x, low, x + w, low, { c: 'ink', w: 1.4, dash: '6 3' }); if (u.st) line(d, x + 4, top, x + w - 4, top, { c: 'soft', dash: '2 3' });
      name(d, x + w / 2, 18, 'Gas above, ' + Lt(STAND[s], 1) + ' of liquid below', { sz: 11, c: 'soft' }); line(d, x + w / 2, y + h, x + w / 2, y + h + 20, { c: col(s), w: 6 }); arrow(d, x + w / 2, y + h + 28, 0, 1, col(s)); name(d, x + w / 2 + 10, y + h + 27, 'Outlet to the engine', { a: 'start' });
      const lx = x + w + 30, note = (yy, ly, l1, l2, tone) => { path(d, [[x + w - 8, yy], [x + w + 10, yy], [lx - 4, ly]], { c: 'soft' }); name(d, lx, ly, l1, { a: 'start', b: 1, f: 'burn' }); val(d, lx, ly + 15, l2, { a: 'start', f: 'burn', c: tone }); };
      let ly = y + 12; if (u.st) { note((y + top) / 2, ly, 'Start, stop and purge', fmt(u.st, 2) + ' kg, ' + L(u.st)); ly += 44; }
      note((top + low) / 2, Math.max(ly, (top + low) / 2 - 8), 'Burn of ' + fmt(burnS(), 1) + ' s', fmt(u.burn, 2) + ' kg, ' + L(u.burn)); ly = Math.max(ly + 44, (low + y + h) / 2);
      if (u.left >= 0) note((low + y + h) / 2, ly, 'Left after the fire', fmt(u.left, 2) + ' kg, ' + L(u.left)); else note(y + h - 4, y + h - 24, 'Runs dry', 'short by ' + fmt(-u.left, 2) + ' kg', 'bad');
      val(d, x - 10, y + h / 2, fmt(u.held, u.held > 99 ? 1 : 2) + ' kg', { a: 'end', b: 1 }); name(d, x - 10, y + h / 2 + 15, 'when full', { a: 'end', c: 'soft' });
    }
  });

  /* ================================================================ lines ================================================================ */
  const VN = { ball: 'Ball valve', butterfly: 'Butterfly valve', gate: 'Gate valve', poppet: 'Poppet valve', venturi: 'Venturi valve', check_poppet: 'Check valve', check_swing: 'Check valve' };
  const FN = { entrance: 'Entrance', elbow_90: '90° elbow', elbow_90_medium: '90° elbow', elbow_90_long: '90° elbow', elbow_45: '45° elbow', tee: 'Tee' };
  const KN = { pipe: 'Pipe', change: 'Bore change', loss: 'Loss part', filter: 'Filter', orifice: 'Orifice', venturi: 'Venturi' };
  const pname = p => p.name || (p.kind === 'fitting' ? FN[p.type] + (p.count > 1 ? ' × ' + p.count : '') : p.kind === 'valve' ? VN[p.type] : KN[p.kind]);
  const psym = p => (p.kind === 'fitting' ? (p.type === 'entrance' ? 'entrance' : 'elbow') : p.kind);
  const bore = p => p.d || p.d_out || null;
  const pf = (s, i, p) => 'fp.feed_system.' + s + '.line.' + i + '.' + ({ pipe: 'd', fitting: 'd', valve: 'd', change: 'd_in', loss: 'kv', filter: 'dp_ref', orifice: 'cda', venturi: 'd_throat' }[p.kind]);
  /* the parts of a line with their results, and the sentence when there are none */
  const lineData = (m, s) => { const fs = FS(m), r = sysRes(m), x = r.d && r.d.sides[s]; return { parts: fs[s].line, x, rows: x && x.rows.length === fs[s].line.length ? x.rows : null, msg: r.msg }; };
  const unrolled = sides => ({
    noScale: true, id: 'run' + sides.join(''), title: sides.length > 1 ? 'Both lines, unrolled' : 'Line, unrolled', wide: true, sub: () => 'pipe lengths to one scale, bore drawn wider than that, pressures in ' + ku('P') + ' absolute',
    get h() { const m = C.model; if (!m || !FS(m)) return 100; const w = vw(); return tall(sides.reduce((a, s) => a + (w < 760 ? 150 + FS(m)[s].line.length * 18 : 300), 0)); },
    draw(d, m) {
      if (!FS(m)) return NEED_FS; flat(d); const narrow = d.W < 760, all = sides.map(s => lineData(m, s)), Lp = a => a.parts.reduce((n, p) => n + (p.kind === 'pipe' ? p.length : 0), 0), dmax = Math.max(...all.flatMap(a => a.parts.map(p => bore(p) || 0)));
      const end = narrow ? 40 : 76, slot = narrow ? 24 : 58, free = a => d.W - 2 * end - slot * a.parts.filter(p => p.kind !== 'pipe').length, k = Math.max(20, Math.min(...all.map(a => free(a) / (Lp(a) || 1))));
      let top = 0;
      sides.forEach((s, j) => {
        const a = all[j], H = narrow ? 150 + a.parts.length * 18 : 300, y = top + (narrow ? 62 : 150), c = col(s), tk = FS(m)[s].tank; let x = end; const placed = [];
        name(d, 6, top + 16, nm(m, s) + ' line', { a: 'start', b: 1 }); name(d, d.W - 6, top + 16, Len(Lp(a)) + ' of pipe drawn', { a: 'end', c: 'soft', sz: 11 });
        SYM.tank(d, end - 22, y, c, 'fp.feed_system.' + s + '.tank.p'); name(d, end - 22, y + 30, 'Tank', { sz: 11 }); val(d, end - 22, y + 44, P(a.x ? a.x.p_tank : tk.p), { f: 'fp.feed_system.' + s + '.tank.p', b: 1 });
        let dia = bore(a.parts.find(bore) || {}) || dmax; const at = [];
        line(d, end - 9, y, x, y, { c, w: 4 });
        a.parts.forEach((p, i) => { dia = bore(p) || dia; const th = Math.max(5, 22 * dia / dmax), w = p.kind === 'pipe' ? Math.max(10, p.length * k) : slot, f = pf(s, i, p); rect(d, x, y - th / 2, w, th, { fill: c, c: 'none', op: 0.75, f }); if (p.kind !== 'pipe') SYM[psym(p)](d, x + w / 2, y, c, f); else { line(d, x, y - th / 2 - 3, x, y + th / 2 + 3, { c: 'ink' }); line(d, x + w, y - th / 2 - 3, x + w, y + th / 2 + 3, { c: 'ink' }); } at.push({ x: x + w / 2, th, p, i, f }); x += w; });
        line(d, x, y, d.W - end + 18, y, { c, w: 4 }); arrow(d, d.W - end + 30, y, 1, 0, c); name(d, d.W - end + 24, y + 30, 'Engine', { sz: 11 });
        if (a.x) { val(d, d.W - end + 24, y + 44, P(a.x.p_delivered), { b: 1 }); val(d, d.W - end + 24, y + 58, 'needs ' + P(a.x.p_required), { sz: 11, c: a.x.margin < 0 ? 'bad' : 'soft' }); }
        at.forEach((q_, n) => {
          const p = q_.p, row = a.rows && a.rows[n], size = p.kind === 'pipe' ? mm(p.d) + ' × ' + Len(p.length) : bore(p) ? mm(bore(p)) + ' bore' : p.kind === 'orifice' ? 'CdA ' + fmt(p.cda * 1e6, 1) + ' mm²' : p.kind === 'filter' ? 'clean ' + PU(p.dp_ref, 2) : p.kind === 'loss' ? 'Kv ' + fmt(p.kv, 1) : '';
          const res_ = row ? (row.v != null && p.kind === 'pipe' ? fmt(row.v, 1) + ' m/s, ' : '') + mono(row.dp) + ' ' + ku('P') : '', after = row ? 'then ' + PU(row.p_out, 2) : '';
          if (narrow) { dot(d, q_.x, y - 22 - (n % 2) * 14, 7, { fill: '#fff', c: 'ink', f: q_.f }); name(d, q_.x, y - 18 - (n % 2) * 14, String(n + 1), { sz: 10, f: q_.f }); val(d, 8, y + 78 + n * 18, (n + 1) + '  ' + pname(p) + (res_ ? ': ' + res_ + ', ' + after : ''), { a: 'start', f: q_.f, sz: 11 }); return; }
          /* the label goes to the first level, above or below the line, where it is clear of the labels before it */
          const text = [pname(p), size, res_, after].filter(Boolean), w = Math.max(...text.map(chars)) * (C.compare.model() ? 1.5 : 1), xx = Math.max(w / 2 + 4, Math.min(d.W - w / 2 - 4, q_.x)), LV = [-1, 1, -2, 2], boxAt = l => { const h = text.length * 14, y0 = l < 0 ? y - 30 - h - (-l - 1) * 62 : y + 62 + (l - 1) * 62 - 20; return [xx - w / 2 - 3, y0, xx + w / 2 + 3, y0 + h + 2]; }, over = b => placed.reduce((n, q2) => n + Math.max(0, Math.min(b[2], q2[2]) - Math.max(b[0], q2[0])) * Math.max(0, Math.min(b[3], q2[3]) - Math.max(b[1], q2[1])), 0);
          const l = LV.reduce((best, v) => (over(boxAt(v)) < over(boxAt(best)) ? v : best), LV[n % 2]), b = boxAt(l); placed.push(b);
          line(d, q_.x, y + Math.sign(l) * (q_.th / 2 + (p.kind === 'pipe' ? 2 : 8)), xx, l < 0 ? b[3] - 1 : b[1] + 1, { c: 'line' });
          text.forEach((t, z) => val(d, xx, b[1] + 12 + z * 14, t, { f: q_.f, b: z === 0, c: z === 0 ? 'ink' : 'soft', sz: 11.5 }));
        });
        if (!a.rows) name(d, d.W / 2, top + H - 6, a.msg || 'Calculating.', { c: 'soft' }); top += H;
      });
    }
  });
  const bores = s => ({
    noScale: true, id: 'bore' + s, title: 'Bore of each part', wide: true, h: 250, sub: () => 'sections at one scale, magnified, dashed: smallest that leaves no spare pressure',
    draw(d, m) {
      if (!FS(m)) return NEED_FS; flat(d); const a = lineData(m, s), seen = [];
      a.parts.forEach((p, i) => { const v = bore(p) || (p.kind === 'venturi' ? p.d_throat : null); if (!v) return; const least = a.rows && a.rows[i].size && a.rows[i].size.d_min, vel = a.rows && a.rows[i].v, k = v + (p.kind === 'venturi' ? 't' : ''), g = seen.find(x => x.k === k); if (g) { g.n.push(pname(p)); if (least > (g.least || 0)) { g.least = least; g.f = pf(s, i, p); } if (vel > (g.v || 0)) g.v = vel; } else seen.push({ k, d: v, n: [pname(p)], least, v: vel, f: pf(s, i, p), throat: p.kind === 'venturi' }); });
      if (!seen.length) return 'No part of this line has a bore.'; const per = Math.max(1, Math.min(seen.length, Math.floor(d.W / 170))), rows = Math.ceil(seen.length / per), cw = d.W / per, ch = d.H / rows, dmax = Math.max(...seen.map(g => g.d)), R = Math.min(cw * 0.3, (ch - 74) / 2);
      seen.forEach((g, i) => { const x = cw * (i % per + 0.5), y = ch * Math.floor(i / per) + R + 10, r = R * g.d / dmax; dot(d, x, y, r + 4, { fill: STEEL, c: 'ink', f: g.f }); dot(d, x, y, r, { fill: col(s), c: 'ink', f: g.f });
        if (g.least) dot(d, x, y, R * g.least / dmax, { c: '#fff', w: 2, dash: '5 4', f: g.f, same: true });
        val(d, x, y + R + 20, (g.throat ? 'Throat ' : 'Ø ') + mm(g.d) + (g.v ? ', ' + fmt(g.v, 1) + ' m/s' : ''), { b: 1, f: g.f }); if (g.least) val(d, x, y + R + 35, 'least ' + mm(g.least), { f: g.f, c: g.least > g.d ? 'bad' : 'soft' });
        wrap([...new Set(g.n)].join(', '), cw - 8).forEach((t, j) => name(d, x, y + R + (g.least ? 50 : 35) + j * 13, t, { sz: 11, c: 'soft', f: g.f })); });
      const px = R * 2 / (dmax * 1000); name(d, d.W - 6, 14, 'magnified ' + fmt(px / (96 / 25.4), 1) + ' times', { a: 'end', sz: 11, c: 'soft' });
    }
  });

  /* ================================================================ tanks and pressurant gas ================================================================ */
  const gasView = {
    id: 'gas', title: 'Bottle and tanks', wide: true, sub: () => 'volumes to one scale, shapes assumed, pressures in ' + ku('P') + ' absolute',
    get h() { return tall(vw() < 640 ? 640 : 500); },
    draw(d, m) {
      const fs = FS(m); if (!fs) return NEED_FS; flat(d); const r = sysRes(m), x = r.d, b = fs.bottle, narrow = d.W < 640, vols = [fs.fuel.tank.volume, fs.ox.tank.volume].concat(b ? [b.volume, (x && x.bottle && x.bottle.volume_needed) || 0] : []), vmax = Math.max(...vols), big = narrow ? 170 : Math.min(230, d.H - 270), size = v => big * Math.cbrt(v / vmax), ttop = narrow ? 300 : 110, tx = narrow ? [d.W * 0.3, d.W * 0.76] : [d.W * 0.52, d.W * 0.78], bx = narrow ? d.W * 0.4 : d.W * 0.16;
      const regd = SIDES.filter(s => fs[s].pressurisation === 'regulated'), busY = narrow ? 244 : 54;
      if (b && regd.length) {
        const h = size(b.volume), w = h * 0.5, by = narrow ? 44 : 110, f = 'fp.feed_system.bottle.volume', px = bx + Math.max(w / 2 + 14, narrow ? 78 : 0);
        tank(d, bx - w / 2, by, w, h, 0, col('fuel'), f, { gas: '#aeb8c8' }); const need = x && x.bottle && x.bottle.volume_needed; if (need) { const hn = size(need); tank(d, bx - hn * 0.25, by + h - hn, hn * 0.5, hn, 0, 'none', f, { gas: 'none', dash: '5 4' }); }
        name(d, bx, 20, (fs.gas === 'HE' ? 'Helium' : 'Nitrogen') + ' bottle', { b: 1 }); val(d, bx, 36, Lt(b.volume, 1) + ' at ' + PU(b.p, 0), { f: 'fp.feed_system.bottle.p' });
        if (need) val(d, bx, by + h + 18, 'needs ' + Lt(need, 1) + ' (dashed)', { f, c: need > b.volume ? 'bad' : 'soft' });
        path(d, [[bx + w / 2 * 0.2, by], [bx + w / 2 * 0.2, by - 2], [px, by - 2], [px, busY], [tx[tx.length - 1], busY]], { c: '#7b879b', w: 3 }); line(d, Math.min(tx[0], px), busY, px, busY, { c: '#7b879b', w: 3 });
      }
      SIDES.forEach((s, j) => {
        const S = fs[s], t = S.tank, h = size(t.volume), w = h * 0.55, cx = tx[j], top = ttop + (big - h), z = x && x.sides[s], p = 'fp.feed_system.' + s + '.', used = z ? z.liquid_needed * (1 - t.unusable) : null, left = used == null ? null : t.liquid - used;
        const reg = S.pressurisation === 'regulated'; if (reg && b) { line(d, cx, busY, cx, top, { c: '#7b879b', w: 3 }); const ry = (busY + top) / 2; path(d, [[cx - 9, ry - 9], [cx + 9, ry - 9], [cx, ry]], { fill: '#fff', c: 'ink', f: p + 'regulator.droop' }); path(d, [[cx - 9, ry + 9], [cx + 9, ry + 9], [cx, ry]], { fill: '#fff', c: 'ink', f: p + 'regulator.droop' }); line(d, cx, ry, cx + 13, ry, { c: 'ink' }); dot(d, cx + 18, ry, 5, { fill: '#fff', c: 'ink' });
          val(d, cx - 14, ry - 2, 'set ' + PU(t.p), { a: 'end', f: p + 'tank.p', sz: narrow ? 10 : 11 }); if (z && z.regulator) val(d, cx - 14, ry + 12, 'needs ' + fmt(z.regulator.area_needed * 1e6, 1) + ' mm²', { a: 'end', f: p + 'regulator.cda', sz: narrow ? 10 : 11, c: 'soft' }); }
        tank(d, cx - w / 2, top, w, h, t.liquid / t.volume, col(s), p + 'tank.volume');
        const Y = v => top + h * (1 - v / t.volume); if (left != null) line(d, cx - w / 2, Y(Math.max(0, left)), cx + w / 2, Y(Math.max(0, left)), { c: left < t.liquid * t.unusable ? 'bad' : 'ink', w: 2, dash: '6 3' }); if (t.unusable) line(d, cx - w / 2 + 3, Y(t.liquid * t.unusable), cx + w / 2 - 3, Y(t.liquid * t.unusable), { c: 'soft', dash: '2 2' });
        line(d, cx, top + h, cx, top + h + 14, { c: col(s), w: 5 }); arrow(d, cx, top + h + 22, 0, 1, col(s));
        let y = top + h + 38; const put = (t_, o) => { val(d, cx, y, t_, o); y += 14.5; };
        name(d, cx, y, nm(m, s) + ' tank, ' + Lt(t.volume, 1), { b: 1, f: p + 'tank.volume' }); y += 15; put('liquid ' + Lt(t.liquid) + (reg ? '' : ' at ' + PU(t.p)), { f: p + 'tank.liquid' });
        if (used != null) { put('burn takes ' + Lt(used), { f: 'burn' }); put(left < 0 ? 'short by ' + Lt(-left) : Lt(left) + ' left', { f: 'burn', c: left < t.liquid * t.unusable ? 'bad' : 'ink' }); } if (t.unusable) put(fmt(t.unusable * 100, 0) + ' % cannot be used', { f: p + 'tank.unusable', c: 'soft' });
      });
      name(d, 6, d.H - 6, x ? 'Dashed line in a tank: level after ' + fmt(x.burn, 1) + ' s' + (regd.length < 2 ? '. Blowdown tanks have no bottle line' : '') : r.msg, { a: 'start', sz: 11, c: 'soft' });
    }
  };

  /* ================================================================ the burn at one moment ================================================================ */
  let tBurn = null;
  const handle = (d, x0, x1, y, t, T, marks, on) => { const X = v => x0 + (x1 - x0) * v / T; line(d, x0, y, x1, y, { c: 'line', w: 3 }); marks.forEach(([v, s]) => { line(d, X(v), y - 5, X(v), y + 5, { c: 'ink' }); name(d, X(v), y + 20, s, { sz: 11, c: 'soft' }); }); line(d, X(t), y - 14, X(t), y + 8, { c: 'mod', w: 2 }); d.drag(X(t), d.H - y, { axis: 'x', on: v => { on(Math.max(0, Math.min(1, (v - x0) / (x1 - x0))) * T); C.views.draw(); } }); };
  const idx = (t, v) => { let i = 0; while (i < t.length - 1 && t[i + 1] <= v) i++; return i; };
  const burnView = {
    id: 'burn', title: 'The burn at one moment', wide: true, sub: () => 'drag the marker on the time line, pressures in ' + ku('P') + ' absolute',
    get h() { return tall(vw() < 640 ? 520 : 390); },
    draw(d, m) {
      const fs = FS(m); if (!fs) return NEED_FS; const r = res(m, 'feed-burn', 'feed_burn', { burn_s: burnS() }, false, 'Run the burn to see this.'); if (!r.d) return r.msg; flat(d);
      const x = r.d, S = x.series, T = x.t[x.t.length - 1], t = tBurn == null ? T : Math.min(tBurn, T), i = idx(x.t, t), narrow = d.W < 640, tx = narrow ? d.W * 0.4 : d.W * 0.37, ys = narrow ? [150, 300] : [86, 232], cx = narrow ? d.W - 60 : d.W - 150, cy = (ys[0] + ys[1]) / 2, bx = narrow ? 44 : d.W * 0.1;
      const has = fs.bottle && S.p_bottle[0] != null; if (has) { const by = narrow ? 14 : cy - 70; tank(d, bx - 22, by, 44, narrow ? 60 : 96, 0, '', 'fp.feed_system.bottle.p', { gas: '#aeb8c8' }); name(d, narrow ? bx + 32 : bx, narrow ? by + 16 : by + 114, 'Bottle', { b: 1, a: narrow ? 'start' : 'middle' }); val(d, narrow ? bx + 32 : bx, narrow ? by + 32 : by + 130, PU(S.p_bottle[i]), { a: narrow ? 'start' : 'middle' }); val(d, narrow ? bx + 32 : bx, narrow ? by + 47 : by + 145, fmt(S.gas_used[i], 2) + ' kg used', { a: narrow ? 'start' : 'middle', c: 'soft' }); }
      SIDES.forEach((s, j) => {
        const tk = fs[s].tank, y = ys[j], c = col(s), lv = S['liquid_' + s][i] / tk.volume, f = 'fp.feed_system.' + s + '.tank.volume';
        const hx = bx + (j ? 52 : 0), hy = j ? y - 60 : 18;      /* the gas header runs over the top, clear of the tanks and their numbers */
        if (has && !narrow && fs[s].pressurisation === 'regulated') path(d, [[bx, cy - 70], [bx, 18], [hx, 18], [hx, hy], [tx, hy], [tx, y - 45]], { c: '#7b879b', w: 2 });
        tank(d, tx - 28, y - 45, 56, 90, lv, c, f); val(d, tx - 36, y - 24, PU(S['p_tank_' + s][i], 2), { a: 'end', b: 1 }); name(d, tx - 36, y - 40, nm(m, s) + ' tank', { a: 'end' }); val(d, tx - 36, y - 8, Lt(S['liquid_' + s][i]) + ' liquid', { a: 'end', f });
        const ex = cx - (narrow ? 34 : 70), yy = cy + (j ? 12 : -12); path(d, [[tx, y + 45], [tx, y + (j ? 45 : 58)], [tx + 40, y + (j ? 45 : 58)], [ex - 30, yy], [ex, yy]], { c, w: 3 }); arrow(d, ex + 4, yy, 1, 0, c);
        val(d, tx + 46, y + (j ? 62 : 14), Ms(S['mdot_' + s][i]), { a: 'start', b: 1 }); val(d, tx + 46, y + (j ? 76 : 30), 'engine inlet ' + PU(S['p_inlet_' + s][i]), { a: 'start' });
      });
      chamber(d, m, cx, cy, narrow ? 66 : 130, 70, 'pc'); const lines = ['pc ' + PU(S.pc[i]), 'O/F ' + fmt(S.of[i], 3), 'thrust ' + C.forceT(S.thrust[i], 0)]; lines.forEach((l, k) => val(d, cx, cy + 56 + k * 16, l, { b: !k }));
      handle(d, 30, d.W - 30, d.H - 38, t, T, [[0, '0 s'], [T / 2, fmt(T / 2, 1) + ' s'], [T, fmt(T, 1) + ' s']], v => { tBurn = v; }); val(d, d.W / 2, d.H - 58, 't = ' + fmt(t, 2) + ' s' + (r.old ? ', inputs changed since this run' : ''), { b: 1 });
    }
  };

  /* ================================================================ start and stop ================================================================ */
  const tr = (m, w) => res(m, 'feed-' + w, 'feed_transient', { what: w }, false, 'Run the ' + w + ' to see this.');
  const pathOf = (pts, X, Y) => pts.map(p => [X(p[0]), Y(p[1])]);
  /* valve strokes and igniter against time, with what a run found */
  const strip = (d, m, w, x0, y0, wd) => {
    const st = FS(m).start, r = tr(m, w), u = r.d && r.d.summary, shut = w === 'stop', end = s => (shut ? st[s].close_at + st[s].close_time : st[s].open_at + st[s].open_time), T = (shut ? Math.max(0.01, end('fuel'), end('ox')) * 1.6 : Math.max(0.01, end('fuel'), end('ox'), (u && u.t_90) || 0) * 1.08), lw = wd < 520 ? 66 : 96, X = v => x0 + lw + (wd - lw - 12) * Math.max(0, Math.min(T, v)) / T, f = (s, k) => 'fp.feed_system.start.' + s + '.' + k;
    name(d, x0 + 6, y0 + 14, shut ? 'Stop, from the stop command' : 'Start, from the start command', { a: 'start', b: 1 }); let y = y0 + 30;
    niceTicks(0, T, wd < 520 ? 3 : 5).filter(v => v <= T).forEach(v => { line(d, X(v), y, X(v), y0 + 214, { c: 'line', w: 0.5 }); name(d, X(v), y0 + 228, fmt(v * 1e3, 0), { sz: 11, c: 'soft' }); }); name(d, x0 + wd - 6, y0 + 243, 'ms', { a: 'end', sz: 11, c: 'soft' });
    SIDES.forEach(s => {
      const v = st[s], a = shut ? v.close_at : v.open_at, b = end(s), c = col(s), h = 30, Y = o => y + h - h * o, pts = shut ? [[0, 1], [a, 1], [b, 0], [T, 0]] : [[0, 0], [a, 0], [b, 1], [T, 1]];
      name(d, x0 + 6, y + 13, nm(m, s), { a: 'start', b: 1 }); name(d, x0 + 6, y + 27, 'valve', { a: 'start', sz: 11, c: 'soft' }); path(d, pathOf(pts, X, Y).concat([[X(T), y + h], [X(0), y + h]]), { fill: c, c: 'none', op: 0.35, f: f(s, shut ? 'close_time' : 'open_time') }); path(d, pathOf(pts, X, Y), { c, w: 2, f: f(s, shut ? 'close_time' : 'open_time') });
      val(d, X(T), y - 3, (shut ? 'shuts ' : 'opens ') + ms(a) + ' to ' + ms(b), { a: 'end', f: f(s, shut ? 'close_at' : 'open_at'), sz: 11 });
      const z = u && u.sides[s]; if (z && !shut && z.arrives != null) { line(d, X(z.arrives), y - 2, X(z.arrives), y + h, { c: 'ink', dash: '3 2' }); val(d, X(z.arrives) + 4, y + (s === 'fuel' ? 14 : 28), 'in chamber ' + ms(z.arrives), { a: 'start', sz: 11 }); } if (z && shut) val(d, X(T), y + 22, fmt(z.held_after * 1e3, 0) + ' g left behind', { a: 'end', sz: 11 });
      y += 52;
    });
    if (!shut) { name(d, x0 + 6, y + 14, 'Igniter', { a: 'start', b: 1 }); if (st.ignition_at != null) { rect(d, X(st.ignition_at), y + 4, Math.max(3, X(T) - X(st.ignition_at)), 12, { fill: 'var(--mod)', c: 'none', op: 0.4, f: 'fp.feed_system.start.ignition_at' }); val(d, X(T), y + 14, 'on from ' + ms(st.ignition_at) + (u && u.t_ignition != null ? ', burns at ' + ms(u.t_ignition) : ''), { a: 'end', sz: 11, f: 'fp.feed_system.start.ignition_at' }); } else name(d, X(0) + 4, y + 14, 'no time entered', { a: 'start', sz: 11, c: 'soft' }); y += 24; }
    const py = shut ? y : y - 2, ph = y0 + 214 - py; if (r.d) { const S = r.d.series, pm = Math.max(...S.pc), pts = r.d.t.map((v, i) => [v, S.pc[i]]).filter(p => p[0] <= T); name(d, x0 + 6, py + 20, 'Chamber', { a: 'start', b: 1 }); val(d, x0 + 6, py + 34, PU(pm), { a: 'start', sz: 11 }); path(d, pathOf(pts, X, p => py + ph - (ph - 8) * p / pm), { c: 'ink', w: 1.8, f: 'pc' }); } else name(d, X(T / 2), py + ph / 2, r.msg, { c: 'soft' });
  };
  const valves = {
    id: 'strip', title: 'Valves and igniter', wide: true, sub: () => 'strokes as entered, ' + ku('P') + ' absolute',
    get h() { return tall(vw() < 900 ? 510 : 260); },
    draw(d, m) { const fs = FS(m); if (!fs) return NEED_FS; if (!fs.start) return 'Add valve times to see this.'; flat(d); const one = d.W < 900; strip(d, m, 'start', 0, 0, one ? d.W : d.W / 2); strip(d, m, 'stop', one ? 0 : d.W / 2, one ? 256 : 0, one ? d.W : d.W / 2); }
  };
  /* the liquid path past each main valve: pipes, the volume entered after them, injector, chamber. Volumes to one scale as lengths of the same bore */
  const tPick = { start: null, stop: null };
  const MAIN = ['ball', 'butterfly', 'gate', 'poppet'];
  const past = (m, s) => { const S = FS(m)[s], j = S.line.findIndex(p => p.kind === 'valve' && MAIN.includes(p.type)); if (j < 0) return null; const pipes = S.line.slice(j + 1).filter(p => p.kind === 'pipe'), vol = pipes.reduce((n, p) => n + Math.PI / 4 * p.d * p.d * p.length, 0), last = pipes[pipes.length - 1] || S.line[j]; return { valve: S.line[j], pipes, vol, len: pipes.reduce((n, p) => n + p.length, 0), extra: FS(m).start[s].volume || 0, d: last.d }; };
  const down = w => ({
    noScale: true, id: 'down' + w, title: w === 'start' ? 'How far each propellant is' : 'Liquid behind the shut valves', wide: true, h: 420, sub: () => 'volumes to one scale, drawn as pipe of the line bore',
    draw(d, m) {
      const fs = FS(m); if (!fs) return NEED_FS; if (!fs.start) return 'Add valve times to see this.'; const ps = SIDES.map(s => past(m, s)); if (ps.some(p => !p)) return 'Each line needs a main valve for this.'; flat(d);
      const r = tr(m, w), x = r.d, u = x && x.summary, shut = w === 'stop', narrow = d.W < 640, st = fs.start, cw = narrow ? 60 : 150, x0 = narrow ? 44 : 110, x1 = d.W - cw - 26;
      const eq = p => p.len + p.extra / (Math.PI / 4 * p.d * p.d), k = (x1 - x0 - 30) / Math.max(...ps.map(eq)), end = s => (shut ? st[s].close_at + st[s].close_time : st[s].open_at + st[s].open_time);
      const T = shut ? Math.max(0.01, end('fuel'), end('ox')) * 2 : Math.max(0.01, (u && u.t_90) || Math.max(end('fuel'), end('ox'))) * 1.5, t = x ? Math.min(T, tPick[w] == null ? (shut ? T : (u.sides.fuel.arrives || T / 2) * 0.6) : tPick[w]) : null, i = x ? idx(x.t, t) : 0, ys = [90, 240];
      const cy = (ys[0] + ys[1]) / 2; chamber(d, m, d.W - cw / 2 - 6, cy, cw, 74, 'pc'); if (x) { val(d, d.W - cw / 2 - 6, cy + 58, 'pc ' + PU(x.series.pc[i]), { b: 1 }); }
      SIDES.forEach((s, j) => {
        const p = ps[j], y = ys[j], c = col(s), lp = p.len * k, le = p.extra / (Math.PI / 4 * p.d * p.d) * k, th = 26, z = u && u.sides[s], open = x ? x.series['open_' + s][i] : null, shutDone = t != null && t >= end(s);
        const state = !x ? '' : shut ? (shutDone ? 'left' : 'full') : t < st[s].open_at ? 'empty' : z.arrives != null && t >= z.arrives ? 'full' : 'filling';
        const fill = (xx, w_, f) => { rect(d, xx, y - th / 2, w_, th, { fill: state === 'full' || !x ? c : state === 'left' ? c : '#fff', c: 'none', op: !x ? 0.25 : state === 'left' ? 0.4 : 0.8, f }); if (state === 'filling') for (let h = 4; h < w_; h += 11) line(d, xx + h, y + th / 2, xx + Math.min(w_, h + 9), y - th / 2, { c, w: 2 }); rect(d, xx, y - th / 2, w_, th, { c: 'ink', f }); };
        line(d, 6, y, x0 - 12, y, { c, w: 6 }); SYM.valve(d, x0 - 12, y, c, 'fp.feed_system.start.' + s + (shut ? '.close_time' : '.open_time'), open);
        name(d, 6, y - 44, nm(m, s), { a: 'start', b: 1 }); if (open == null) name(d, x0 - 16, y - 22, 'valve', { a: 'end', sz: 11 }); else val(d, x0 - 16, y - 22, fmt(open * 100, 0) + ' % open', { a: 'end', sz: 11 });
        fill(x0, lp, 'fp.feed_system.' + s + '.line.' + fs[s].line.indexOf(p.pipes[0] || p.valve) + '.' + (p.pipes[0] ? 'length' : 'd')); if (le > 0.5) fill(x0 + lp + 4, le, 'fp.feed_system.start.' + s + '.volume');
        const xi = x0 + lp + (le > 0.5 ? 4 + le : 0) + 14; line(d, xi - 14, y, xi, y, { c, w: 4 }); SYM.injector(d, xi, y, c, 'dp' + s[0]); path(d, [[xi + 5, y], [xi + 16, y], [d.W - cw - 12, cy + (j ? 16 : -16)]], { c: state === 'full' && !shut ? c : 'line', w: 2, dash: state === 'full' && !shut ? null : '5 4' });
        const cap = [[x0 + Math.max(36, lp / 2), 'pipe ' + Len(p.len) + ', ' + mL(p.vol)], [x0 + lp + le / 2 + 4, 'after the pipes ' + mL(p.extra)]]; val(d, x0, y - th / 2 - 22, narrow ? 'pipe ' + mL(p.vol) : cap[0][1], { a: 'start', f: 'fp.feed_system.' + s + '.line.0.d' }); if (le > 0.5) val(d, x0 + lp + 4 + le, y - th / 2 - 7, narrow ? 'rest ' + mL(p.extra) : cap[1][1], { a: 'end', f: 'fp.feed_system.start.' + s + '.volume' });
        const below = y + th / 2 + 17; if (x) val(d, x0, below, shut ? (shutDone ? fmt(z.held_after * 1e3, 0) + ' g of liquid left behind the valve' : 'flowing, ' + Ms(x.series['mdot_' + s][i])) : state === 'empty' ? 'valve not open yet, empty' : state === 'filling' ? 'filling, reaches the chamber at ' + (z.arrives == null ? 'no time in this run' : ms(z.arrives)) : 'full, ' + Ms(x.series['mdot_' + s][i]) + ' into the engine', { a: 'start', b: 1, sz: 12 });
        if (x) val(d, x0, below + 16, 'at the valve ' + P(x.series['p_valve_' + s][i]) + ', at the engine ' + PU(x.series['p_engine_' + s][i]), { a: 'start', c: 'soft', sz: 11 });
        if (shut) { const q_ = m.task('feed-sequence', 'feed_sequence', {}), sd = q_ && q_.d && q_.d.sides[s]; if (sd && sd.push_out != null) val(d, x0, below + 32, 'purge pushes it into the chamber in ' + ms(sd.push_out), { a: 'start', c: 'soft', sz: 11 }); }
      });
      if (x) { val(d, d.W / 2, d.H - 58, 't = ' + ms(t) + (r.old ? ', inputs changed since this run' : ''), { b: 1 }); const marks = shut ? [[0, '0'], [end('fuel'), ms(end('fuel'))], [T, ms(T)]] : [[0, '0'], [u.sides.fuel.arrives || T / 2, ms(u.sides.fuel.arrives || T / 2) + ' in chamber'], [T, ms(T)]]; handle(d, 30, d.W - 30, d.H - 36, t, T, marks, v => { tPick[w] = v; }); }
      else name(d, d.W / 2, d.H - 30, r.msg, { c: 'soft' });
      if (shut && !m.task('feed-sequence', 'feed_sequence', {})) name(d, d.W - 6, 16, narrow ? 'Run the sequence for the purge' : 'The test sequence run says how the purge clears it', { a: 'end', c: 'soft', sz: 11 });
    }
  });

  /* ================================================================ the test sequence ================================================================ */
  const sequence = {
    id: 'seq', title: 'Valves, igniter and chamber pressure', wide: true, sub: () => 'three windows, each with its own time scale',
    get h() { const m = C.model, t = m && m.task('feed-sequence', 'feed_sequence', {}); if (!t || !t.d) return 120; const n = new Set(t.d.events.map(e => e.name + e.side)).size; return tall(vw() < 640 ? 174 + n * 34 : 180 + n * 20); },
    draw(d, m) {
      const fs = FS(m); if (!fs) return NEED_FS; const r = res(m, 'feed-sequence', 'feed_sequence', {}, false, 'Run the sequence to see this.'); if (!r.d) return r.msg; flat(d);
      const x = r.d, ev = x.events, narrow = d.W < 640, lw = narrow ? 6 : 210, rows = []; ev.forEach(e => { if (!rows.includes(e.name + '|' + e.side)) rows.push(e.name + '|' + e.side); });
      const win = [['Before the start', Math.min(x.begins, -0.1), 0, 0.3], ['Start', 0, Math.max(x.t_90 || 0, x.t_ignition, 0.01) * 1.3, 0.35], ['Stop', x.burn, x.ends, 0.35]]; let xx = lw; const W = d.W - lw - 8; for (const w of win) { w.push(xx, w[3] * W); xx += w[3] * W; }
      const X = (w, v) => w[4] + 6 + Math.max(0, Math.min(1, (v - w[1]) / ((w[2] - w[1]) || 1))) * (w[5] - 12), rh = narrow ? 34 : 20, top = 34, bot = top + rows.length * rh;
      const colr = s => (s === 'ox' ? OC : s === 'fuel' ? FC : s === 'igniter' ? '#b7791f' : 'var(--mod)');
      for (const w of win) { rect(d, w[4] + 2, top - 4, w[5] - 4, bot - top + 4 + 74, { fill: 'var(--grid)', c: 'none', op: 0.25 }); name(d, w[4] + w[5] / 2, 14, w[0], { b: 1 }); name(d, X(w, w[1]), bot + 90, fmt(w[1], w[2] - w[1] < 1 ? 2 : 1), { a: 'start', sz: 11, c: 'soft' }); name(d, X(w, w[2]), bot + 90, fmt(w[2], w[2] - w[1] < 1 ? 2 : 1) + ' s', { a: 'end', sz: 11, c: 'soft' }); }
      rows.forEach((key_, i) => {
        const [n, s] = key_.split('|'), y = top + i * rh, label = n + (s === 'ox' ? ', ' + nm(m, 'ox') : s === 'fuel' ? ', ' + nm(m, 'fuel') : '');
        name(d, narrow ? 6 : lw - 6, y + 14, label, { a: narrow ? 'start' : 'end', sz: 11 });
        ev.filter(e => e.name === n && e.side === s).forEach(e => { for (const w of win) { const a = Math.max(e.start, w[1]), b = Math.min(e.end, w[2]); if (b > a || (e.start === e.end && e.start >= w[1] && e.start < w[2])) rect(d, X(w, a), y + (narrow ? 20 : 4), Math.max(3, X(w, b) - X(w, a)), 11, { fill: colr(s), c: 'none', op: e.bound ? 0.45 : 0.9, f: 'fp.feed_system.sequence.' + (/chill/i.test(n) ? 'chill.p' : /purge/i.test(n) ? 'purge_' + (s === 'ox' ? 'ox' : 'fuel') + '.p' : 'hold') }); } });
      });
      const runs = [tr(m, 'start'), tr(m, 'stop')], pcs = [x.t_90, x.p_bound], pmax = Math.max(...runs.map(q_ => (q_.d ? Math.max(...q_.d.series.pc) : 0)), m.t1.perf.pc), Y = p => bot + 70 - 58 * p / pmax;
      name(d, narrow ? 6 : lw - 6, bot + (narrow ? 10 : 28), 'Chamber pressure', { a: narrow ? 'start' : 'end', b: 1 }); val(d, narrow ? 130 : lw - 6, bot + (narrow ? 10 : 43), PU(m.t1.perf.pc), { a: narrow ? 'start' : 'end', f: 'pc', sz: 11 });
      runs.forEach((q_, j) => { const w = win[j + 1]; if (q_.d) path(d, q_.d.t.map((v, i) => [v + (j ? x.burn : 0), q_.d.series.pc[i]]).filter(p => p[0] <= w[2]).map(p => [X(w, p[0]), Y(p[1])]), { c: 'ink', w: 1.8, f: 'pc' }); else { name(d, w[4] + w[5] / 2, bot + 36, 'Run the ' + (j ? 'stop' : 'start'), { sz: 11, c: 'soft' }); name(d, w[4] + w[5] / 2, bot + 50, 'for its pressure', { sz: 11, c: 'soft' }); } });
      line(d, win[0][4] + 6, Y(0), win[0][4] + win[0][5] - 6, Y(0), { c: 'ink', w: 1.8 });
      line(d, X(win[1], x.t_ignition), top, X(win[1], x.t_ignition), bot + 70, { c: 'ink', dash: '4 3' }); val(d, X(win[1], x.t_ignition) - 3, bot + 60, 'burns at ' + ms(x.t_ignition), { a: 'end', sz: 11 });
      const foot = [(x.lead < 0 ? nm(m, 'fuel') : nm(m, 'ox')) + ' reaches the chamber first by ' + ms(Math.abs(x.lead))].concat(ev.some(e => e.bound) ? ['pale bars are shortest possible times'] : [], r.old ? ['inputs changed since this run'] : []);
      (narrow ? foot : [foot.join(', ')]).forEach((t, k, a) => val(d, 6, d.H - 6 - (a.length - 1 - k) * 14, t, { a: 'start', sz: 11, c: 'soft' }));
    }
  };

  /* ================================================================ shut-in liquid ================================================================ */
  const trapped = {
    id: 'trap', title: 'Closed segments', wide: true, sub: () => 'pressure on one scale, ' + ku('P') + ' absolute',
    get h() { const m = C.model, n = (m && FS(m) && (FS(m).trapped || []).length) || 0; if (!n) return 100; return tall(Math.ceil(n / Math.max(1, Math.floor(vw() / 300))) * 320); },
    draw(d, m) {
      const fs = FS(m); if (!fs) return NEED_FS; const L = fs.trapped || []; if (!L.length) return 'Enter a shut-in segment to see this.'; flat(d);
      const r = res(m, 'feed-trap', 'feed_trapped', {}, true, 'Shut-in liquid'), G = r.d && r.d.segments.length === L.length ? r.d.segments : null;
      const per = Math.max(1, Math.min(L.length, Math.floor(d.W / 300))), cw = d.W / per, pm = Math.max(...L.map(s => Math.max(s.limit || 0, s.relief || 0, s.p))) * 1.12;
      L.forEach((s, i) => {
        const x0 = (i % per) * cw, y0 = Math.floor(i / per) * 320, c = col(s.side), g = G && G[i], f = k => 'fp.feed_system.trapped.' + i + '.' + k, mid = x0 + cw / 2;
        name(d, mid, y0 + 16, s.name, { b: 1 }); const y = y0 + 52, a = x0 + 30, b = x0 + cw - 30;
        line(d, a - 20, y, a, y, { c: 'line', w: 4 }); line(d, b, y, b + 20, y, { c: 'line', w: 4 }); rect(d, a, y - 11, b - a, 22, { fill: c, c: 'none', op: 0.75, f: f('volume') }); rect(d, a, y - 11, b - a, 22, { c: 'ink', f: f('volume') }); SYM.valve(d, a, y, c, f('p'), 0); SYM.valve(d, b, y, c, f('p'), 0);
        val(d, mid, y + 30, mL(s.volume) + ' shut in' + (s.heat ? ', ' + fmt(s.heat, 0) + ' W of heat' : ''), { f: f('volume') });
        /* the gauge: the start pressure, the relief setting and the limit of the part */
        const gy = y0 + 104, gh = 130, gx = x0 + 62, Y = p => gy + gh * (1 - p / pm); rect(d, gx, gy, 20, gh, { c: 'ink' }); rect(d, gx, Y(s.p), 20, gy + gh - Y(s.p), { fill: c, c: 'none', op: 0.75, f: f('p') });
        const mark = (p, t, tone, k, dash) => { line(d, gx - 6, Y(p), gx + 30, Y(p), { c: tone, w: 2, dash, f: f(k) }); val(d, gx + 34, Y(p) + 4, t + ' ' + P(p), { a: 'start', f: f(k), c: tone }); };
        const marks = [[s.limit, 'limit', 'bad', 'limit'], [s.relief, 'relief', 'ink', 'relief', '5 3'], [s.p, 'shut in at', 'ink', 'p']].filter(v => v[0] != null); marks.forEach(v => mark(...v));
        let ty = gy + gh + 24; const put = (t, o) => { val(d, mid, ty, t, o); ty += 16; };
        if (g) { put('+' + P(g.rate, 1) + ' ' + ku('P') + ' for each ' + ku('dT') + ' of warming', {}); if (g.rise_limit != null) put(C.dT(g.rise_limit, 1) + ' to the limit' + (g.time_limit != null ? ', ' + fmt(g.time_limit, 1) + ' s' : ''), { b: 1 }); put(g.relief ? 'relief needs ' + fmt(g.relief.cda_needed * 1e6, 3) + ' mm²' + (s.relief_cda ? ', has ' + fmt(s.relief_cda * 1e6, 3) : '') : s.relief ? 'relief area not worked out' : 'no relief valve', { f: f('relief_cda'), c: !s.relief ? 'bad' : 'ink' }); }
        else put(r.msg || 'Calculating.', { c: 'soft' });
      });
    }
  };

  /* ================================================================ the ring at the jacket inlet ================================================================ */
  const inletX = m => (([].concat(m.cfg.cooling || [])[0] || {}).direction === 'counter' ? m.xmax : m.xmin);
  const shapeRes = m => res(m, 'manifold-shape', 'manifold_shape', {}, !!m.cfg.manifold_shape, 'Size the ring to see this.');
  const shape = m => { if (!(m.cfg.cooling || []).length) return { msg: 'This engine has no cooling jacket.' }; if (!m.cfg.manifold_shape) return { msg: 'Size the ring to see this.' }; const r = shapeRes(m); return r.d && !r.d.shape ? { msg: 'No ring in this range of sides meets the flow spread.' } : r; };
  const sideAt = (s, deg) => { const a = s.angle; let i = 0; while (i < a.length - 2 && a[i + 1] < deg) i++; return s.side[i] + (s.side[i + 1] - s.side[i]) * Math.max(0, Math.min(1, (deg - a[i]) / ((a[i + 1] - a[i]) || 1))); };
  /* a ring seen along the axis, in mm. side(deg) in m, the angle from the first channel, which is at the top */
  const front = (d, cx, cy, k, rw, side, o) => {
    const P_ = (a, r) => [cx + r * k * Math.sin(a * Math.PI / 180), cy - r * k * Math.cos(a * Math.PI / 180)], A_ = Array.from({ length: 145 }, (_, i) => i * 2.5), outer = A_.map(a => P_(a, rw + side(a) * 1000)), inner = A_.map(a => P_(a, rw));
    for (let i = 0; i < 144; i++) path(d, [outer[i], outer[i + 1], inner[i + 1], inner[i]], { fill: '#a9d3e6', c: 'none', f: o.f }); path(d, outer, { c: 'ink', w: 1.4, f: o.f, same: true }); path(d, inner, { c: 'ink', w: 1.4, same: true });
    for (let j = 0; j < o.ports; j++) { const a = o.port + 360 * j / o.ports, r = rw + side(a) * 1000, p = P_(a, r), q_ = P_(a, r + 24 / k); line(d, q_[0], q_[1], p[0], p[1], { c: 'mod', w: 7, f: o.pf }); arrow(d, p[0], p[1], p[0] - q_[0], p[1] - q_[1], 'var(--ink)'); name(d, q_[0] + (q_[0] - cx > 0 ? 6 : -6), q_[1] + (q_[1] > cy ? 10 : -2), 'port ' + (j + 1), { a: q_[0] - cx > 0 ? 'start' : 'end', f: o.pf }); }
    return P_;
  };
  const ringFront = {
    id: 'ringf', title: 'Ring seen along the axis', h: 380, left: true, sub: () => 'to scale', box: m => [inletX(m) - 3, 0, inletX(m) + 3, m.rAt(inletX(m)) + 8],
    draw(d, m) {
      const r = shape(m); if (!r.d) return r.msg; flat(d); const s = r.d.shape, c = r.d.circuit, rw = c.r_wall * 1000, k = Math.min(d.W - 100, d.H - 104) / 2 / (rw + Math.max(...s.side) * 1000 + 4), cx = d.W / 2, cy = d.H / 2 - 16, flows = s.cases[0].m, lo = Math.min(...flows), hi = Math.max(...flows);
      const P_ = front(d, cx, cy, k, rw, a => sideAt(s, a), { ports: s.ports, port: s.port_angle, f: 'fp.manifold_shape.side_port', pf: 'fp.manifold_shape.ports' });
      s.channel_angle.forEach((a, i) => { const w = 360 / flows.length * 0.28; path(d, [P_(a - w, rw - 0.4), P_(a + w, rw - 0.4), P_(a + w, rw * 0.8), P_(a - w, rw * 0.8)], { fill: V.ramp(flows[i], lo, hi), c: 'ink', w: 0.5, f: 'chan' }); });
      val(d, cx, cy - 10, c.n + ' channels'); val(d, cx, cy + 7, 'spread ' + fmt(100 * s.spread, 2) + ' %', { b: 1, f: 'fp.manifold_shape.target' }); val(d, cx, cy + 24, Ms(c.mdot));
      for (let i = 0; i < 60; i++) rect(d, d.W / 2 - 90 + i * 3, d.H - 36, 3.6, 10, { fill: V.ramp(lo + (hi - lo) * i / 59, lo, hi), c: 'none' }); val(d, d.W / 2 - 96, d.H - 27, fmt(lo, 3), { a: 'end', sz: 11 }); val(d, d.W / 2 + 96, d.H - 27, fmt(hi, 3), { a: 'start', sz: 11 }); name(d, d.W / 2, d.H - 10, 'channel flow over the mean flow', { sz: 11, c: 'soft' });
    }
  };
  /* sections of the ring on the wall, to scale: liner, channel, outer wall, ring. list: [{ name, side (m), f }], rw: radius of the outer wall face, mm */
  const sections = (d, m, list, x) => {
    const tw = m.wallAt(x), h = m.hAt(x), co = m.shellT, smax = Math.max(...list.map(s => s.side * 1000)), H = tw + h + co + smax, cw = d.W / list.length, k = Math.min((d.H - 120) / H, cw * 0.5 / smax), base = d.H - 40;
    list.forEach((s, i) => {
      const cx = cw * (i + 0.5), a = s.side * 1000 * k, wd = Math.min(cw - 16, a + 70), x0 = cx - wd / 2; let y = base; const lay = (t, fill, f) => { rect(d, x0, y - t * k, wd, t * k, { fill, c: 'none', f }); rect(d, x0, y - t * k, wd, t * k, { c: 'ink', w: 0.8, f }); y -= t * k; };
      lay(tw, V.COL.liner, 'wl'); lay(h, '#a9d3e6', 'hth'); lay(co, V.COL.shell, 'shell'); const t = Math.max(2, Math.min(a * 0.14, 8));
      rect(d, cx - a / 2 - t, y - a - t, a + 2 * t, a + t, { fill: V.COL.shell, c: 'ink', f: s.f }); rect(d, cx - a / 2, y - a, a, a, { fill: '#a9d3e6', c: 'ink', w: 1.4, f: s.f });
      name(d, cx, 16, s.name, { b: 1, f: s.f }); val(d, cx, 33, mm(s.side) + ' square', { f: s.f }); val(d, cx, 49, fmt(s.side * s.side * 1e6, 1) + ' mm²', { f: s.f, c: 'soft' });
      line(d, cx - a / 2, y - a - t - 8, cx + a / 2, y - a - t - 8, { c: 'ink' }); for (const e of [-1, 1]) line(d, cx + e * a / 2, y - a - t - 12, cx + e * a / 2, y - a - t - 4, { c: 'ink' });
    });
    name(d, 6, d.H - 22, 'From the bottom: liner, channel, outer wall, ring', { a: 'start', sz: 11, c: 'soft' }); name(d, 6, d.H - 7, 'Ring wall thickness is not known and not to scale', { a: 'start', sz: 11, c: 'soft' });
  };
  const ringSec = {
    id: 'rings', title: 'Section of the ring', h: 380, when: m => !!m.cfg.manifold_shape, sub: () => 'to scale', box: m => [inletX(m) - 3, m.rAt(inletX(m)), inletX(m) + 3, m.rAt(inletX(m)) + 8],
    draw(d, m) { const r = shape(m); if (!r.d) return r.msg; flat(d); const s = r.d.shape; sections(d, m, [{ name: 'At a port', side: s.side_port, f: 'fp.manifold_shape.side_port' }, { name: 'Midway', side: s.side_end, f: 'fp.manifold_shape.side_end' }], inletX(m)); }
  };
  const ring3d = {
    id: 'ring3', title: 'Ring on the engine', h: 380, when: m => !!m.cfg.manifold_shape, sub: () => '3-D, drag to turn', box: m => [inletX(m) - 4, 0, inletX(m) + 4, m.rAt(inletX(m)) + 10],
    cad: m => {
      const r = shape(m); if (!r.d) return r.msg; const s = r.d.shape, rw = r.d.circuit.r_wall * 1000, x = inletX(m), x0 = x === m.xmax ? x - s.side_port * 1000 : x;
      return { look: [x === m.xmax ? 55 : -55, 18], at: [(m.xmin + m.xmax) / 2, 0, 0], span: 2.7 * (rw + 8), wide: (m.xmax - m.xmin) * 1.15,
        solids: () => [{ id: 'ring', key: [s.side_port, s.side_end, s.ports, rw, x].join(), group: 'col', P: null, ...V.solid.join(...Array.from({ length: 72 }, (_, i) => { const a = s.side.length && sideAt(s, (i + 0.5) * 5) * 1000; return V.solid.turn([[x0, rw], [x0 + a, rw], [x0 + a, rw + a], [x0, rw + a]], { from: i * 5, to: (i + 1) * 5, n: 72 }); })) }] };
    },
    draw(d, m) { const r = shape(m); if (!r.d) return; const s = r.d.shape, rw = r.d.circuit.r_wall * 1000, x = inletX(m), a = s.side_port * 1000; const q_ = [x === m.xmax ? x - a / 2 : x + a / 2, rw + a, 0]; d.note(...d.at(q_), -40, 22 - d.at(q_)[1], 'Inlet ring, ' + mm(s.side_port) + ' at a port', { f: 'fp.manifold_shape.side_port' }); }   /* at the top, clear of the engine */
  };
  /* the card runs this with params of its own, so the view reads what the card last found for the design as it is */
  const opt = m => { if (!(m.cfg.cooling || []).length) return { msg: 'This engine has no cooling jacket.' }; const t = A.tk && A.tk['ring-opt']; if (m === C.model && t && t.busy) return { msg: 'Calculating.' }; const x = m === C.model && C.taskData('ring-opt'); return x ? { d: x } : { msg: 'Find the ring to see this.' }; };
  const rgName = (d, r) => [{ name: 'Now', side: d.start.side, s: d.start }, { name: d.better ? 'Found' : 'Found: as now', side: d.best.side, s: d.best }];
  const optSec = {
    id: 'opts', title: 'Section of the header', h: 380, wide: true, sub: () => 'to scale', box: m => [inletX(m) - 3, m.rAt(inletX(m)), inletX(m) + 3, m.rAt(inletX(m)) + 8],
    draw(d, m) { const r = opt(m); if (!r.d) return r.msg; flat(d); sections(d, m, rgName(r.d).map(s => ({ name: s.name, side: s.side, f: 'rg.side' })), inletX(m)); }
  };
  const optPorts = {
    id: 'optp', title: 'Ports on the ring', wide: true, sub: () => 'seen along the axis, ring to scale', box: m => [inletX(m) - 3, 0, inletX(m) + 3, m.rAt(inletX(m)) + 8],
    get h() { return tall(vw() < 640 ? 640 : 350); },
    draw(d, m) {
      const r = opt(m); if (!r.d) return r.msg; flat(d); const x = r.d, rw = (x.start_ring.r_c - x.start_ring.side / 2) * 1000, two = d.W >= 640, cw = two ? d.W / 2 : d.W, ch = two ? d.H : d.H / 2, k = Math.min(cw - 110, ch - 110) / 2 / (rw + Math.max(x.start.side, x.best.side) * 1000);
      rgName(x).forEach((g, i) => {
        const cx = (two ? i * cw : 0) + cw / 2, cy = (two ? 0 : i * ch) + ch / 2, s = g.s; front(d, cx, cy - 8, k, rw, () => s.side, { ports: s.ports, port: s.port_deg, f: 'rg.side', pf: 'rg.ports' });
        name(d, cx - cw / 2 + 8, cy - ch / 2 + 16, g.name, { a: 'start', b: 1 }); val(d, cx, cy - 16, s.ports + (s.ports > 1 ? ' ports' : ' port'), { f: 'rg.ports', b: 1 }); val(d, cx, cy + 1, 'spread ' + fmt(100 * s.spread, 2) + ' %', { f: 'rg.spread', b: 1 }); val(d, cx, cy + 18, mm(s.side) + ' side', { f: 'rg.side' }); val(d, cx, cy + ch / 2 - 6, 'channel flow ' + fmt(s.lowest, 4) + ' to ' + fmt(s.highest, 4) + ' of the mean');
      });
    }
  };

  /* ================================================================ calibration from a fire ================================================================ */
  const calView = {
    id: 'cal', title: 'Where each reading is taken', wide: true, sub: () => 'schematic, ' + ku('P') + ' absolute, ranges over the entered fires',
    get h() { return tall(vw() < 640 ? 530 : 420); },
    draw(d, m) {
      const fs = FS(m); if (!fs) return NEED_FS; flat(d); const fires = fs.fires || [], r = res(m, 'feed-cal', 'feed_calibrate', {}, false, 'Calibrate to see the coefficients.'), narrow = d.W < 640;
      SIDES.forEach((s, j) => {
        const y = j * d.H / 2 + 92, c = col(s), rd = k => { const v = fires.map(f => f[s] && f[s][k]).filter(isNum); if (!v.length) return 'no reading'; const a = Math.min(...v), b = Math.max(...v), t = x => (k === 'mdot' ? kd('M', x, 3) : P(x, 1)); return (t(a) === t(b) ? t(a) : t(a) + ' to ' + t(b)) + ' ' + ku(k === 'mdot' ? 'M' : 'P'); };
        const orf = fs[s].line.findIndex(p => p.kind === 'orifice'), X = f => 20 + (d.W - 40) * f, tx = X(0.06), fx = X(narrow ? 0.3 : 0.27), ox = X(0.64), ex = X(0.92), f = 'fp.feed_system.' + s + '.';
        SYM.tank(d, tx, y, c, f + 'tank.p'); line(d, tx + 13, y, ex, y, { c, w: 4 }); arrow(d, ex + 14, y, 1, 0, c); name(d, ex + 4, y + 22, 'engine', { sz: 11 });
        dot(d, fx, y, 10, { fill: '#fff', c: 'ink' }); path(d, [[fx - 5, y - 4], [fx + 5, y + 4]], { c: 'ink' }); path(d, [[fx - 5, y + 4], [fx + 5, y - 4]], { c: 'ink' }); name(d, fx, y + 26, 'flow meter', { sz: 11 }); val(d, fx, y + 40, rd('mdot'), { sz: 11, b: 1 });
        if (orf >= 0) { SYM.orifice(d, ox, y, c, f + 'line.' + orf + '.cda'); }
        const gauge = (x, t, v, up, f_) => { const gy = y - 30; line(d, x, y, x, gy + 9, { c: 'ink' }); dot(d, x, gy, 9, { fill: '#fff', c: 'mod', w: 2, f: f_ }); name(d, x, gy + 4, 'P', { sz: 11 }); name(d, x, gy - 28 - up, t, { sz: 11, f: f_ }); val(d, x, gy - 14 - up, v, { sz: 11, b: 1, f: f_ }); };
        gauge(tx, 'tank gas', rd('p_tank'), 0, f + 'tank.p'); gauge(ex - 14, 'engine inlet', rd('p_engine'), 0);
        if (orf >= 0 && !narrow) { gauge(ox - 45, 'ahead of orifice', rd('p_orifice_in'), 0); gauge(ox + 45, 'behind it', rd('p_orifice_out'), 0); }
        else if (orf >= 0) for (const e of [-1, 1]) { line(d, ox + e * 18, y, ox + e * 18, y - 21, { c: 'ink' }); dot(d, ox + e * 18, y - 30, 9, { fill: '#fff', c: 'mod', w: 2 }); name(d, ox + e * 18, y - 26, 'P', { sz: 11 }); }
        name(d, X(0), j * d.H / 2 + 14, nm(m, s) + ' side', { a: 'start', b: 1 });
        const res_ = r.d && r.d.sides[s], by = y + 56; path(d, [[tx, by - 6], [tx, by], [ex - 14, by], [ex - 14, by - 6]], { c: 'soft' });
        const fac = res_ && res_.factor != null ? 'Line loss factor × ' + fmt(res_.factor, 3) : 'Line loss factor × ' + fmt(fs[s].line_factor, 3) + ' as entered';
        val(d, (tx + ex) / 2, by + 16, fac, { b: 1, c: 'mod', f: f + 'line_factor' }); name(d, (tx + ex) / 2, by + 31, narrow ? 'from flow and both pressures' : 'from the flow, the tank pressure and the engine pressure' + (orf >= 0 ? ', less the orifice' : ''), { sz: 11, c: 'soft' });
        if (orf >= 0) val(d, ox, y + 28, res_ && res_.cda != null ? 'CdA ' + fmt(res_.cda * 1e6, 2) + ' mm²' : 'CdA ' + fmt(fs[s].line[orf].cda * 1e6, 2) + ' mm² as entered', { b: 1, c: 'mod', f: f + 'line.' + orf + '.cda' });
        if (res_ && res_.held_out != null) val(d, (tx + ex) / 2, by + 46, 'a fire left out is predicted within ' + PU(res_.held_out, 2), { sz: 11 });
        if (narrow && orf >= 0) { val(d, (tx + ex) / 2, by + 61, 'ahead of the orifice ' + rd('p_orifice_in'), { sz: 11 }); val(d, (tx + ex) / 2, by + 75, 'behind it ' + rd('p_orifice_out'), { sz: 11 }); }
      });
      name(d, d.W - 6, 14, fires.length + (fires.length === 1 ? ' fire entered' : ' fires entered') + (r.d ? (r.old ? ', inputs changed' : '') : ', not calibrated'), { a: 'end', sz: 11, c: 'soft' });
    }
  };

  [lossView, standTanks, gasView, burnView, valves, sequence, trapped, ringFront, ringSec, ring3d, optSec, optPorts, calView].forEach(v => { v.noScale = true; });
  /* ================================================================ the picture of the engine: the two supplies and where they enter (js/focus.js) ================================================================ */
  const sumOf = m => (m.t2 || {}).summary || {}, F_ = m => m.t1.feed || {}, inlet = m => (noCool(m) ? null : inletX(m)), LX = s => (s === 'fuel' ? 34 : 34);
  const out = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  /* each supply from its tank at the left to where it enters. on: the sides in colour, the other is grey. lit: what the page is about (tank, line, jacket, ring, shut) */
  const plumb = (d, m, o) => {
    const e = d.e, big = d.W >= 560, xT = tankX(e), yo = e.cy, wall = x => e.Y(-out(m, x) * 1 - (e.wk - 1) * (out(m, x) - m.rAt(x))), xi = inlet(m), yb = e.Y(-e.rout) + 15, ph = (pts, c, w) => d.raw('<path d="' + pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('') + '" fill="none" stroke="' + c + '" stroke-width="' + w + '" stroke-linejoin="round"/>');
    const head = (x, y, a, c) => d.raw('<path d="M0 0L-9 -5V5Z" fill="' + c + '" transform="translate(' + x.toFixed(1) + ' ' + y.toFixed(1) + ') rotate(' + a + ')"/>'), grey = '#8d9bb3';
    SIDES.forEach(s => {
      const c = o.on.includes(s) ? (s === 'fuel' ? '#f0994f' : '#6fb1ff') : grey, w = o.on.includes(s) ? 5 : 3, xf = e.X(m.x0inj) - 2, yt = s === 'fuel' ? yb : yo, lit = o.on.includes(s) && o.lit;
      if (s === 'fuel' && xi != null) {
        const xe = e.X(xi) + (xi === m.xmax ? -5 : 5), yw = wall(xi) + 2; ph([[xT, yt], [xe, yt], [xe, yw + 8]], c, w); head(xe, yw, -90, c);
        if (o.on.includes(s)) { const a = m.gxs, mid = x => m.rAt(x) + (m.wallAt(x) + m.hAt(x) / 2) * e.wk; ph((xi === m.xmax ? a.slice().reverse() : a).map(x => [e.X(x), e.Y(-mid(x))]), e.leg ? '#ffffffcc' : c, e.leg ? 1.6 : Math.max(2.5, m.hAt(0) * e.wk * e.s)); if (xi === m.xmax) head(e.X(m.xmin) - 2, e.Y(-mid(m.xmin)), 180, '#fff'); }
      } else { ph([[xT, yt], [xf - 7, s === 'fuel' ? yt : yt]].concat(s === 'fuel' ? [[xf - 7, e.Y(-m.rt)]] : []), c, w); head(xf, s === 'fuel' ? e.Y(-m.rt) : yt, 0, c); }
      const tw = big ? 30 : 20, th = big ? 42 : 30, x = xT - tw / 2, y = yt - th / 2; d.raw('<rect x="' + x + '" y="' + y + '" width="' + tw + '" height="' + th + '" rx="9" fill="#e7ecf4" stroke="' + (lit === 'tank' ? '#ffe27a' : '#0e1117') + '" stroke-width="' + (lit === 'tank' ? 2.5 : 1) + '"/><rect x="' + (x + 2) + '" y="' + (y + th * 0.34) + '" width="' + (tw - 4) + '" height="' + (th * 0.66 - 2) + '" rx="7" fill="' + c + '"/>');
      d.raw('<text x="' + xT + '" y="' + (y + th - 8) + '" text-anchor="middle" style="fill:#0e1117;font-size:10px;font-weight:600">' + H(nm(m, s).slice(0, 4)) + '</text>');
      if (big && (lit === 'line' || lit === 'valve' || lit === 'shut')) { const xv = (xT + xf) / 2 + (s === 'fuel' ? 24 : 8); d.raw('<path d="M' + (xv - 11) + ' ' + (yt - 8) + 'L' + (xv + 11) + ' ' + (yt + 8) + 'V' + (yt - 8) + 'L' + (xv - 11) + ' ' + (yt + 8) + 'Z" fill="' + (lit === 'shut' ? '#ff8b80' : '#fff') + '" stroke="' + (lit === 'shut' ? '#7f1d1d' : '#0e1117') + '"/>'); }
    });
    if (o.lit === 'ring' && xi != null) [1, -1].forEach(k => { const r = out(m, xi), a = Math.max(4, (o.side || 6) * e.s), x = e.X(xi) - (xi === m.xmax ? a : 0), y = k > 0 ? e.Y(r) - a : e.Y(-r); d.raw('<rect x="' + x + '" y="' + y + '" width="' + a + '" height="' + a + '" fill="#f0994f" stroke="#ffe27a" stroke-width="2"/>'); });
  };
  const tankX = e => (e.W < 560 ? 20 : e.leg ? 158 : 44);      /* right of the colour scale where there is one */
  const room = (m, W) => (W < 560 ? [0, 0, 34, 40] : [0, 8, 34, 128]);
  /* points of the labels: px on the picture in the section, so they are left out in 3-D */
  const atTank = s => e => [tankX(e), s === 'fuel' ? e.Y(-e.rout) + 15 : e.cy], atLine = s => e => [(e.X(e.xa) + tankX(e)) / 2 + (s === 'fuel' ? 24 : 8), s === 'fuel' ? e.Y(-e.rout) + 15 : e.cy];
  const tag = (s, t, v, where, o) => Object.assign({ t, v, low: s === 'fuel' }, where, o), iX = m => ({ x: inlet(m) == null ? m.xmin : inlet(m), r: out(m, inlet(m) == null ? m.xmin : inlet(m)) }), iH = m => ({ x: m.x0inj + 4, r: 0.35 * m.rAt(m.xmin) }), iC = m => ({ x: m.xmin + 0.35 * (m.xmax - m.xmin), r: 0.3 * m.rAt(m.xmin) });
  C.views.plumb = { plumb, room, atTank, atLine, tag, iX, iH, iC, out };      /* also for the pages of Test mode (focus_pages.js) */
  const spareOf = (m, s) => { const v = sumOf(m)[(s === 'fuel' ? 'fuel' : 'ox') + '_p_margin']; return isNum(v) ? { t: nm(m, s) + (v < 0 ? ' short by' : ' to spare'), v: PU(Math.abs(v), Math.abs(v) < 1e5 ? 2 : 1), bad: v < 0 } : null; };
  const gaps_ = (m, s) => { const n = ((F_(m)[s] || {}).not_included || []).length; return n ? { t: nm(m, s) + ' not included', v: n + (n > 1 ? ' losses' : ' loss'), bad: true } : null; };
  const steps = s => m => { const f = F_(m)[s], pc = m.t1.perf.pc; if (!f) return []; const t = sumOf(m), sp = spareOf(m, s), ms_ = gaps_(m, s); return [tag(s, nm(m, s) + ' delivered', PU(f.delivery), { at: atTank(s) }), s === 'fuel' && isNum(t.p_in) && inlet(m) != null ? tag(s, 'Jacket inlet', PU(t.p_in), iX(m)) : null, s === 'fuel' && isNum(t.jacket_dp) ? tag(s, 'Jacket loss', P(t.jacket_dp) + ' ' + ku('P'), { x: 0, r: m.rt + m.wallAt(0) + m.hAt(0) / 2 }) : null, tag(s, nm(m, s) + ' at the injector', PU(pc + f.injector_dp), iH(m)), sp && tag(s, sp.t, sp.v, { at: atLine(s) }, { bad: sp.bad }), ms_ && Object.assign(ms_, { low: s === 'fuel' })].filter(Boolean); };
  const chamberP = m => ({ t: 'Chamber', v: PU(m.t1.perf.pc), x: iC(m).x, r: iC(m).r, f: 'pc' }), none = (m, t) => ({ t, v: 'no feed system yet', x: m.x0inj, r: m.rAt(m.xmin), bad: true });
  const page = (ids, on, lit, tags, field) => { if (C.focus) C.focus.add(ids, { room, tags, note: () => 'pressures are absolute', draw: (d, m) => plumb(d, m, { on, lit: typeof lit === 'function' ? lit(m) : lit, side: lit === 'ring' && shape(m).d ? shape(m).d.shape.side_port * 1e3 : 0 }) }, field || 'plain'); };
  const sys = (m, s) => { const r = FS(m) && sysRes(m); return r && r.d && r.d.sides[s]; }, flow = (m, s) => tag(s, nm(m, s) + ' flow', Ms(m.t1.perf['mdot_' + s]), s === 'fuel' ? iX(m) : iH(m)), both = f => m => SIDES.flatMap(s => f(s)(m));
  const pick = (l, ...n) => n.map(i => l[i]).filter(Boolean);
  page('feed 7.1', SIDES, 'jacket', m => both(steps)(m).concat(chamberP(m)), 'press'); page('7.1/fuel', ['fuel'], 'jacket', m => steps('fuel')(m).concat(chamberP(m)), 'press'); page('7.1/ox', ['ox'], '', m => steps('ox')(m).concat(chamberP(m)));
  page('7.1/loss', SIDES, 'line', m => SIDES.flatMap(s => { const f = F_(m)[s] || {}, e = (f.not_included || []); return e.slice(0, 4).map((n, i) => tag(s, n, 'not entered', /jacket|channels/i.test(n) ? { x: /out/.test(n) ? m.xmin + 4 : iX(m).x, r: out(m, iX(m).x) } : /Injector/.test(n) ? iH(m) : s === 'fuel' ? iX(m) : { x: m.x0inj, r: 1 }, { bad: true })); }));
  const tankTags = s => m => { const r = fire(m), u = r.d && use(m, r.d, s); return [u && tag(s, nm(m, s) + ' tank', fmt(u.held, u.held > 99 ? 0 : 2) + ' kg', { at: atTank(s) }), u && tag(s, nm(m, s) + ' ' + (u.left < 0 ? 'short after ' + fmt(burnS(), 1) + ' s' : 'left after ' + fmt(burnS(), 1) + ' s'), fmt(Math.abs(u.left), 2) + ' kg', { at: atLine(s) }, { bad: u.left < 0 }), flow(m, s)].filter(Boolean); };
  page('7.2', SIDES, 'tank', both(tankTags)); page('7.2/fuel', ['fuel'], 'tank', tankTags('fuel')); page('7.2/ox', ['ox'], 'tank', tankTags('ox'));
  const lineTags = s => m => { const z = sys(m, s), l = FS(m) && FS(m)[s].line.length, t = nm(m, s); return z ? [tag(s, t + ' tank', PU(z.p_tank), { at: atTank(s) }), tag(s, t + ' line, ' + l + ' parts', '−' + P(z.dp_line, 2) + ' ' + ku('P'), { at: atLine(s) }), tag(s, t + ' at the engine', PU(z.p_delivered), s === 'fuel' ? iX(m) : iH(m)), tag(s, t + (z.margin < 0 ? ' short by' : ' to spare'), P(Math.abs(z.margin), 2) + ' ' + ku('P'), { x: m.xmin + 0.3 * (m.xmax - m.xmin), r: s === 'fuel' ? out(m, m.xmin) : 2 }, { bad: z.margin < 0 })] : !F_(m)[s] ? [flow(m, s)] : [tag(s, t + ' needed at the engine', PU(sumOf(m)[(s === 'fuel' ? 'fuel' : 'ox') + '_p_required'] || F_(m)[s].injector_requirement), s === 'fuel' ? iX(m) : iH(m)), flow(m, s)]; };
  page('7.3', SIDES, 'line', both(lineTags)); page('7.3/fuel', ['fuel'], 'line', lineTags('fuel')); page('7.3/ox', ['ox'], 'line', lineTags('ox'));
  page('7.4', SIDES, 'tank', m => SIDES.flatMap(s => { const z = sys(m, s), k = FS(m) && FS(m)[s].tank; return z ? [tag(s, nm(m, s) + ' tank', PU(z.p_tank), { at: atTank(s) }), tag(s, nm(m, s) + ' loaded', Lt(k.liquid) + ', needs ' + Lt(z.liquid_needed), { at: atLine(s) }, { bad: z.liquid_needed > k.liquid }), flow(m, s)] : [flow(m, s)]; }));
  page('7.5', SIDES, 'tank', m => both(lineTags)(m).concat(chamberP(m))); page('7.10', SIDES, 'line', m => both(steps)(m).concat(chamberP(m)));
  const timeTags = w => m => { const fs = FS(m), st = fs && fs.start; if (!st) return [none(m, 'Valve times'), flow(m, 'fuel'), flow(m, 'ox')]; const t = w && tr(m, w), u = t && t.d && t.d.summary; return SIDES.flatMap(s => { const z = u && u.sides[s], a = w === 'stop' ? st[s].close_at : st[s].open_at, b = w === 'stop' ? st[s].close_time : st[s].open_time; return [tag(s, nm(m, s) + ' valve ' + (w === 'stop' ? 'shuts' : 'opens'), fmt(a * 1e3, 1) + ' to ' + fmt((a + b) * 1e3, 1) + ' ms', { at: atLine(s) }), z && z.arrives != null && w !== 'stop' ? tag(s, nm(m, s) + ' in the chamber', ms(z.arrives), iH(m)) : tag(s, nm(m, s) + ' volume to fill', mL(st[s].volume), iH(m))]; }); };
  page('7.6', SIDES, 'valve', timeTags('')); page('7.6/start', SIDES, 'valve', timeTags('start')); page('7.6/stop', SIDES, 'shut', timeTags('stop')); page('7.9', SIDES, 'valve', timeTags('start'));
  page('7.7', SIDES, 'shut', m => { const l = (FS(m) || {}).trapped || [], r = l.length ? res(m, 'feed-trap', 'feed_trapped', {}, true, 'Shut-in liquid') : null; return l.length ? l.slice(0, 5).map(z => tag(z.side, (z.name || nm(m, z.side)) + ', limit ' + PU(z.limit, 0), mL(z.volume) + ' shut in', /jacket/i.test(z.name) ? { x: 0, r: out(m, 0) } : { at: atLine(z.side) })) : [none(m, 'Shut-in liquid')]; });
  const ringTags = m => { const r = shape(m), s = r.d && r.d.shape, x = iX(m), c = (m.t2 && m.t2.circuits || [])[0]; return inlet(m) == null ? [] : s ? [Object.assign({ t: 'Ring at a port', v: mm(s.side_port) + ' square' }, x), Object.assign({ t: 'Flow spread', v: fmt(100 * s.spread, 2) + ' %', low: true, bad: isNum(s.target) && s.spread > s.target }, x), Object.assign({ t: 'Ports', v: String(s.ports), low: true }, { x: x.x - 12, r: x.r })] : [Object.assign({ t: 'The ring goes here', v: 'not sized' }, x), tag('fuel', 'Flow into the jacket', Ms(m.t1.perf.mdot_fuel), x)]; };
  page('7.8 7.8/ring', ['fuel'], 'ring', ringTags);

  V.add('7.1', [budgetView(SIDES, false)]); V.add('7.1/fuel', [budgetView(['fuel'], true)]); V.add('7.1/ox', [budgetView(['ox'], true)]); V.add('7.1/loss', [lossView]);
  V.add('7.2', [standTanks]); V.add('7.2/fuel', [standOne('fuel')]); V.add('7.2/ox', [standOne('ox')]);
  V.add('7.3', [unrolled(SIDES)]); V.add('7.3/fuel', [unrolled(['fuel']), bores('fuel')]); V.add('7.3/ox', [unrolled(['ox']), bores('ox')]);
  V.add('7.4', [gasView]); V.add('7.5', [burnView]);
  V.add('7.6', [valves]); V.add('7.6/start', [down('start')]); V.add('7.6/stop', [down('stop')]);
  V.add('7.7', [trapped]); V.add('7.8', [ringFront, ringSec, ring3d]); V.add('7.8/ring', [optSec, optPorts]);
  V.add('7.9', [sequence]); V.add('7.10', [calView]);
})(CAE);
