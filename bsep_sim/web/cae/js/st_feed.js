// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 7 Feed. A fuel side and an oxidiser side for the pressure budget, the stand tanks and the lines, then the gas, the runs and the checks of the
   whole feed system. Pressures come from tier 1 and 2, the AEL stand limits and tanks from the 'fire' task on the frozen design, and the N2O self-pressurisation
   state is shown when the oxidiser is N2O. Lines, valves, tanks, pressurant and the burn come from the feed_system block ('feed_system' and 'feed_burn' tasks,
   bsep_sim/feed). A card works only while it is on the screen. */
(function (C) {
  const { q, qa, H, SY, GL, A, wk, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, T1_, T2_, el, cv } = C, ST = C.STAGE, mx = C.mx;
  const J1 = { p0: 92, m0: 1.41 };                         // AEL J1 IPA line: available bar(g) = 92 (1 - (flow / 1.41 kg/s)^2)

  /* ---------- waterfall: columns are bars; totals stand on zero, drops hang from the running level ---------- */
  function waterfall(host, items, o) {
    const W = Math.max(260, host.clientWidth || 520), Hh = o.h || 190, m = { l: 48, r: 10, t: 22, b: 36 }, n = items.length, bw = (W - m.l - m.r) / n;
    const top = Math.max(...items.map(i => Math.max(i.lo, i.hi))) * 1.08, bot = Math.min(0, ...items.map(i => Math.min(i.lo, i.hi))) * 1.1;
    const Y = v => m.t + (1 - (v - bot) / (top - bot)) * (Hh - m.t - m.b), ink = cv('--ink'), ink2 = cv('--ink2'), grid = cv('--grid'), axis = cv('--axis');
    let s = '';
    niceTicks(bot, top, 4).forEach(t => { s += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="' + (t === 0 ? axis : grid) + '"/><text x="' + (m.l - 6) + '" y="' + (Y(t) + 4) + '" text-anchor="end" class="tick" fill="' + ink2 + '">' + fmt(t, 0) + '</text>'; });
    s += '<text x="' + (o.unit.length * 6.2 > m.l - 6 ? 2 : m.l - 6) + '" y="11" text-anchor="' + (o.unit.length * 6.2 > m.l - 6 ? 'start' : 'end') + '" class="unit" fill="' + ink2 + '">' + o.unit + '</text>';
    items.forEach((it, i) => {
      const x = m.l + i * bw + bw * 0.14, w = bw * 0.72, y0 = Y(Math.max(it.lo, it.hi)), y1 = Y(Math.min(it.lo, it.hi));
      s += '<rect x="' + x.toFixed(1) + '" y="' + y0.toFixed(1) + '" width="' + w.toFixed(1) + '" height="' + Math.max(1.5, y1 - y0).toFixed(1) + '" fill="' + cv(it.c) + '"' + (it.neg ? ' fill-opacity=".85"' : '') + '/>';
      s += '<text x="' + (x + w / 2).toFixed(1) + '" y="' + (y0 - 5).toFixed(1) + '" text-anchor="middle" class="lab strong" fill="' + ink + '">' + it.t + '</text>';
      s += '<text x="' + (x + w / 2).toFixed(1) + '" y="' + (Hh - 18) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + (bw < 58 ? ({ Delivery: 'Deliv.', Orifice: 'Orif.', Injector: 'Inj.', Jacket: 'Jkt.', Fittings: 'Fit.', 'Fittings*': 'Fit.*' }[it.n] || it.n) : it.n) + '</text>';
      if (i < n - 1 && it.lvl != null) s += '<line x1="' + (x + w).toFixed(1) + '" x2="' + (x + bw * 1.14).toFixed(1) + '" y1="' + Y(it.lvl).toFixed(1) + '" y2="' + Y(it.lvl).toFixed(1) + '" stroke="' + axis + '" stroke-dasharray="3 3"/>';
    });
    host.innerHTML = ''; host.classList.add('chart'); host.insertAdjacentHTML('beforeend', '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" style="display:block">' + s + '</svg>');
  }
  const bar = v => KIND.P.to(v);
  /* b: the budget of the server for this side (engine/supply.py). Without it, while the jacket is still being worked out, the parts known from the inputs */
  function budgetItems(x, jdp, pc, b) {
    const lines = [['Delivery', x.delivery, '--s1', 'tot'], ['Lines', x.lines, '--axis', 'drop']];
    let path = 0;
    if (b) { const at = ks => b.rows.filter(r => r.included && ks.includes(r.key)).reduce((n, r) => n + r.dp, 0); path = b.rows.filter(r => r.included && !['pc', 'injector', 'orifice', 'jacket', 'lines'].includes(r.key)).reduce((n, r) => n + r.dp, 0); lines.push([b.missing.length ? 'Fittings*' : 'Fittings', path, '--s6', 'drop']); jdp = b.rows.some(r => r.key === 'jacket') ? at(['jacket']) : null; }
    if (jdp != null) lines.push(['Jacket', jdp, '--s2', 'drop']);
    lines.push(['Orifice', x.orifice, '--s4', 'drop'], ['Injector', x.injector_dp, '--s5', 'drop']);
    const items = []; let lvl = 0;
    lines.forEach(l => { if (l[3] === 'tot') { lvl = l[1]; items.push({ n: l[0], lo: 0, hi: bar(l[1]), c: l[2], t: fmt(bar(l[1]), bar(l[1]) >= 100 ? 0 : 1), lvl: bar(lvl) }); } else { const hi = lvl; lvl -= l[1]; items.push({ n: l[0], lo: bar(lvl), hi: bar(hi), c: l[2], t: Math.abs(bar(l[1])) < 0.05 ? '0' : '-' + fmt(bar(l[1]), 1), lvl: bar(lvl) }); } });
    const spare = lvl - pc; items.push({ n: jdp != null || b ? 'Spare' : 'Left', lo: bar(Math.min(pc, lvl)), hi: bar(Math.max(pc, lvl)), c: spare < 0 ? '--crit' : '--s3', t: (spare >= 0 ? '+' : '-') + fmt(Math.abs(bar(spare)), 1), neg: spare < 0, lvl: null });
    items.push({ n: 'pc', lo: 0, hi: bar(pc), c: '--s7', t: fmt(bar(pc), 0) });
    return { items, spare, path, left: C.supplyLeft(b), sum: lines.map(l => l[1]).concat([pc]) };
  }
  const handCalc = (b, jdp) => 'Hand calc, ' + ku('P') + ': ' + fmt(bar(b.sum[0]), 2) + b.sum.slice(1).map(v => ' - ' + fmt(bar(v), 2)).join('') + ' = ' + (b.spare >= 0 ? '' : '') + fmt(bar(b.spare), 2) + (b.spare < 0 ? ' (short)' : ' spare');

  /* ---------- N2O state ---------- */
  async function n2oCurve() {
    if (A.n2oCurve) return A.n2oCurve; if (A.n2oBusy) return null; A.n2oBusy = true; const Ts = []; for (let T = 250; T <= 306; T += 4) Ts.push(T);
    try { const r = await Promise.all(Ts.map(T => api('GET', '/api/n2o?T=' + T))); A.n2oCurve = { T: Ts, p: r.map(x => x.p_sat) }; } catch (e) { A.n2oCurve = { err: e.message }; }
    A.n2oBusy = false; C.pageRefresh(); return A.n2oCurve;
  }

  /* ---------- feed system: parts of each line, tanks and gas, the burn ---------- */
  const VALVES = { ball: 'Ball', butterfly: 'Butterfly', gate: 'Gate', poppet: 'Poppet', venturi: 'Venturi', check_poppet: 'Check, poppet', check_swing: 'Check, swing' };
  const FITS = { entrance: 'Entrance', elbow_90: '90° elbow', elbow_90_medium: '90° elbow, medium', elbow_90_long: '90° elbow, long', elbow_45: '45° elbow', tee: 'Tee' };
  /* key inputs of each kind of part: [field, label, unit kind] */
  const PF = {
    pipe: [['d', 'bore', 'Lmm'], ['length', 'length', 'Lm']], fitting: [['type', '', FITS], ['d', 'bore', 'Lmm'], ['count', 'count', '']], valve: [['type', '', VALVES], ['d', 'bore', 'Lmm'], ['opening', 'opening', '', 1]],
    change: [['d_in', 'in', 'Lmm'], ['d_out', 'out', 'Lmm']], loss: [['kv', 'K<sub>v</sub>', '']], filter: [['dp_ref', 'clean ' + SY.dp, 'P'], ['mdot_ref', 'at', 'M'], ['dirt_factor', 'dirt ×', '']],
    orifice: [['cda', 'C<sub>d</sub>A', 'mm2']], venturi: [['d_throat', 'throat', 'Lmm'], ['cd', 'C<sub>d</sub>', '']]
  };
  const NEWP = { pipe: { kind: 'pipe', d: 0.0157, length: 0.5 }, fitting: { kind: 'fitting', type: 'elbow_90', d: 0.0157 }, valve: { kind: 'valve', type: 'ball', d: 0.0127 }, change: { kind: 'change', d_in: 0.0157, d_out: 0.0127 },
    loss: { kind: 'loss', kv: 5 }, filter: { kind: 'filter', dp_ref: 5e4, mdot_ref: 0.6, rho_ref: 998 }, orifice: { kind: 'orifice', cda: 2e-5 }, venturi: { kind: 'venturi', d_throat: 0.005, cd: 0.95 } };
  const KNAME = { pipe: 'Pipe', fitting: 'Fitting', valve: 'Valve', change: 'Bore change', loss: 'Part with a K<sub>v</sub>', filter: 'Filter', orifice: 'Orifice', venturi: 'Cavitating venturi' };
  const XK = { mL: { to: v => v * 1e6, from: v => v / 1e6, u: () => 'mL' }, L: { to: v => C.uv(v * 1e3, 'L'), from: v => C.si(v, 'L') / 1e3, u: () => C.uu('L') }, mm2: { to: v => C.uv(v * 1e6, 'mm²'), from: v => C.si(v, 'mm²') / 1e6, u: () => C.uu('mm²') }, ms: { to: v => v * 1e3, from: v => v / 1e3, u: () => 'ms' }, W: { to: v => v, from: v => v, u: () => 'W' }, pct: { to: v => v * 100, from: v => v / 100, u: () => '%' }, '': { to: v => v, from: v => v, u: () => '' } };
  const kn = k => XK[k] || KIND[k];
  const at = path => path.split('.').reduce((o, k) => (o == null ? o : o[k]), engine.cfg);
  const show = (v, k) => (v == null ? '' : String(+kn(k).to(v).toPrecision(5)));
  const inp = (path, k, o) => { o = o || {}; return '<input class="txt" style="width:' + (o.w || 58) + 'px;text-align:right" data-fp="' + path + '" data-fk="' + k + '"' + (o.opt ? ' data-opt="1" placeholder="' + (o.ph || '') + '"' : '') + ' value="' + show(at(path), k) + '" aria-label="' + H(o.lab || path) + '"> ' + kn(k).u(); };
  const sel = (path, ch) => '<select data-fp="' + path + '" data-fk="s">' + Object.keys(ch).map(c => '<option value="' + c + '"' + (at(path) === c ? ' selected' : '') + '>' + ch[c] + '</option>').join('') + '</select>';
  C.fsKit = { XK, kn, at, inp, sel };                      // the igniter page uses the same input boxes
  const burnS = () => +A.feedBurn || 5, SIDES = ['fuel', 'ox'], shown = C.cardShown;
  const burnBox = lab => '<label>' + lab + ' <input class="txt" data-fburn="1" value="' + burnS() + '" style="width:52px;text-align:right" inputmode="decimal" aria-label="' + lab + '"> s</label><span class="rg fail" role="alert"></span>';
  const sysCards = () => card('sec-lines', 'feed-line', 'Pressure along the lines', 'from the tank to the engine inlet at the design flow', '<div id="fsLines"></div><div id="ch-fsl"></div><div id="fsBoth"></div>')
    + SIDES.map(s => card('sec-line' + s, 'feed-line', '<span data-side="' + s + '"></span> line and valves', 'pressure from the tank to the engine inlet at the design flow', '<div id="fsLine' + s + '" class="fslines"></div>')).join('')
    + card('sec-gas', 'feed-gas', 'Tanks and pressurant gas', 'what the tanks and bottle hold, and what the burn needs', '<div class="act" id="fsGasB">' + burnBox('Burn') + '</div><div id="fsBars"></div><div id="fsGas"></div><div id="fsSize"></div>')
    + (C.manifoldCard ? C.manifoldCard.html() : '') + (C.ringCard ? C.ringCard.html() : '')
    + card('sec-burn', 'feed-burn', 'Burn', 'pressures, p<sub>c</sub> and O/F with time', '<div class="act" id="fsBurnB">' + burnBox('Burn') + '<button class="bt sm def mainact" id="fsRun">Run the burn</button><span class="hint" id="fsMsg"></span></div><div class="two" id="fsCh" hidden><div id="ch-fsp"></div><div id="ch-fsg"></div><div id="ch-fspc"></div><div id="ch-fsof"></div></div><div id="fsBurn"></div>')
    + card('sec-start', 'feed-start', 'Valve and igniter times', 'milliseconds from the command', '<div id="fsEv"></div>')
    + ['start', 'stop'].map(w => card('sec-run' + w, 'feed-start', w === 'start' ? 'Start' : 'Stop', 'pressure waves in the lines and the chamber pressure', '<div class="act"><button class="bt sm def mainact" data-fs="' + w + '">Run the ' + w + '</button></div><div class="two" id="fsTrCh' + w + '" hidden><div id="ch-fstp' + w + '"></div><div id="ch-fstc' + w + '"></div></div><div id="fsTr' + w + '"></div>')).join('')
    + (C.sequenceCard ? C.sequenceCard.html() : '')
    + card('sec-trap', 'feed-trapped', 'Shut-in liquid', 'line segments closed at both ends', '<div id="ch-trap"></div><div id="fsTrap"></div>')
    + (C.feedCalCard ? C.feedCalCard.html() : '');
  /* size of this part alone that leaves no spare pressure */
  const least = z => (!z ? '' : z.d_min != null ? '<span title="Bore that leaves no spare pressure, other parts unchanged">least ' + kd('Lmm', z.d_min, 2) + ' ' + ku('Lmm') + '</span>' : z.kv_min != null ? '<span title="K_v that leaves no spare pressure, other parts unchanged. Now ' + fmt(z.kv, 2) + '">least K<sub>v</sub> ' + fmt(z.kv_min, 2) + '</span>' : '');
  const SD = () => [['fuel', mx.prop().fuelName], ['ox', mx.prop().oxName]];
  /* what a page shows while the design has no feed system: what it will hold, and the way in */
  const HOLDS = {
    'sec-lines': ['Loss, speed and pressure after each pipe, fitting, valve and filter', 'Pressure that reaches the engine against the pressure it needs', 'Smallest size of each part that leaves no spare'],
    'sec-linefuel': ['Parts of the fuel line in order, each with its size and loss', 'Least bore or K<sub>v</sub> of each part'], 'sec-lineox': ['Parts of the oxidiser line in order, each with its size and loss', 'Least bore or K<sub>v</sub> of each part'],
    'sec-gas': ['Liquid and gas volume of each tank for the burn', 'Regulator area and gas flow', 'Size of the pressurant bottle'], 'sec-burn': ['Tank and bottle pressure over the burn', 'Chamber pressure, O/F and thrust', 'Hottest wall and gas used'],
    'sec-start': ['Opening and shutting times of the main valves', 'Time of the igniter', 'Runs of the start and the stop'], 'sec-runstart': ['Line and chamber pressure while the valves open', 'Propellant collected before it burns', 'Pressure of a hard start'], 'sec-runstop': ['Highest pressure at each valve as it shuts', 'Propellant left behind the valve'],
    'sec-trap': ['Pressure of shut-in liquid as it warms', 'Warming and time to the limit of the part', 'Relief area each segment needs'], 'sec-sequence': ['Purge, chill-down, start, stop and purge against time', 'Shortest chill-down and the propellant it takes', 'Which propellant arrives first'],
    'sec-igstart': ['Chamber pressure from the first valve to steady burning', 'When the igniter is ready against when each propellant arrives', 'Igniter times for the start on the Feed page'],
    'sec-feedcal': ['Readings of the fires', 'Line loss factor and orifice area that fit them', 'How well a fire left out is predicted']
  };
  /* the made-up feed system is one for LOx and a fuel that is a liquid in its tank */
  C.demoFeedOff = () => { const o = (engine.cfg || {}).operating || {}, x = o.oxidizer || 'LOX', f = o.fuel || 'IPA'; return x !== 'LOX' ? 'The demo system is made for LOx and has no model of an ' + C.oxName() + ' feed' : f === 'METHANE' ? 'The demo system is made for a fuel that is liquid at room temperature' : ''; };
  C.needFeed = id => mx.startBox('With a feed system in the design this page shows', HOLDS[id], C.demoFeedOff() ? '<span class="hint">' + C.demoFeedOff() + '.</span>' : '<button class="bt sm def mainact"' + (id === 'sec-lines' ? ' id="fsAdd"' : ' data-fsadd="1"') + '>Start from the demo system</button>');
  /* a page that waits for a block shows on its own branch only: the stage page has one card with the way in */
  C.needCard = (id, on) => { const e = q('#' + id); if (e) e.classList.toggle('needx', on); return on; };

  const sys = {
    draw() {
      if (!q('#fsLines')) return; const fs = engine.cfg.feed_system, H0 = { 'sec-lines': 'fsLines', 'sec-linefuel': 'fsLinefuel', 'sec-lineox': 'fsLineox', 'sec-gas': 'fsGas', 'sec-burn': 'fsBurn', 'sec-start': 'fsEv', 'sec-runstart': 'fsTrstart', 'sec-runstop': 'fsTrstop', 'sec-trap': 'fsTrap' };
      qa('[data-side]').forEach(e => { e.textContent = mx.prop()[e.dataset.side + 'Name']; }); qa('#fsGasB,#fsBurnB').forEach(e => { e.hidden = !fs; });
      for (const id in H0) C.needCard(id, !fs && id !== 'sec-lines');
      if (!fs) {
        for (const id in H0) q('#' + H0[id]).innerHTML = C.needFeed(id);
        ['fsBoth', 'fsSize', 'fsBars', 'ch-fsl', 'ch-trap'].forEach(i => { q('#' + i).innerHTML = ''; }); ['fsCh', 'fsTrChstart', 'fsTrChstop'].forEach(i => { q('#' + i).hidden = true; }); return;
      }
      if (q('#fsLines .startbox')) for (const id in H0) q('#' + H0[id]).innerHTML = '';
      const r = this.run(), d = r.t && r.t.err ? null : r.d, note = d ? '' : mx.note(Object.assign({}, r, { d: null })), S = SD();
      if (shown('sec-lines')) { q('#fsLines').innerHTML = note; if (d) this.both(d, S); }
      S.forEach(s => { const L = q('#fsLine' + s[0]); if (shown('sec-line' + s[0]) && !this.editing('#fsLine' + s[0])) { L.innerHTML = '<div id="ch-ln' + s[0] + '"></div>' + this.line(s[0], fs[s[0]], d && d.sides[s[0]]) + note; if (d) this.along(q('#ch-ln' + s[0]), d, [s], 120); } });
      if (shown('sec-gas')) { if (!this.editing('#fsGas')) q('#fsGas').innerHTML = this.gas(fs); q('#fsSize').innerHTML = d ? this.size(d) : note; if (d) this.bars(d, S); }
      if (shown('sec-burn')) this.burn(); if (shown('sec-start')) this.times(fs); ['start', 'stop'].forEach(w => { if (shown('sec-run' + w)) this.tr(fs, w); }); if (shown('sec-trap')) this.trap(fs);
    },
    run: () => mx.auto('feed-sys', 'feed_system', { burn_s: burnS() }, 'Feed line budget', 'feed'),
    data() { const t = C.fresh('feed-sys', { burn_s: burnS() }); return t && t.d; },
    /* why there is no budget yet: the run is on its way, or it gave a reason */
    why() { const t = A.tk['feed-sys']; return t && t.err && !t.busy && t.key.startsWith(engine.key()) ? 'No line budget: ' + CAE_FIX.plain(t.err) : 'Calculating'; },
    /* pressure after each part, and what the engine needs at the end */
    along(host, d, S, h) {
      const n = Math.max(...S.map(s => d.sides[s[0]].rows.length)), P = v => KIND.P.to(v), col = { fuel: '--s1', ox: '--s3' }, all = S.flatMap(s => { const x = d.sides[s[0]]; return [x.p_required, x.rows[0].p_in].concat(x.rows.map(r => r.p_out)).map(P); }), lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo || 1) * 0.12;
      C.chart(host, { h, series: S.map(s => { const x = d.sides[s[0]]; return { n: s[1], c: col[s[0]], x: [0].concat(x.rows.map((_, i) => i + 1)), y: [P(x.rows[0].p_in)].concat(x.rows.map(r => P(r.p_out))) }; }), xlo: 0, xhi: n, ylo: lo - 2.2 * pad, yhi: hi + pad, xticks: Array.from({ length: n + 1 }, (_, i) => i), xfmt: v => (v ? String(v) : 'tank'), unit: ku('P') + '(abs)', dec: 1, xlab: 'part along the line', right: 60,
        marks: S.map(s => ({ x: d.sides[s[0]].rows.length, y: P(d.sides[s[0]].p_required), label: S.length > 1 ? 'Needed' : 'Engine needs', dy: 17 })), tipTitle: v => { const i = Math.round(v); return i ? S.map(s => (d.sides[s[0]].rows[i - 1] || {}).part).filter(Boolean).join(' / ') : 'Tank'; } });
    },
    both(d, S) {
      this.along(q('#ch-fsl'), d, S, 190); const f = (lab, g, u) => [lab + (u ? ', ' + u : '')].concat(S.map(s => g(d.sides[s[0]]))), P = (k, dp) => x => kd('P', x[k], dp), u = ku('P'), a = u + '(abs)';
      q('#fsBoth').innerHTML = mx.table(['At the design flow'].concat(S.map(s => s[1])), [f('Tank, with the head', P('p_tank', 1), a), f('Line loss', P('dp_line', 2), u), f('Reaches the engine', P('p_delivered', 1), a), f('Engine needs', P('p_required', 1), a), f('Spare', x => (x.margin < 0 ? GL.fail : '') + kd('P', x.margin, 2), u), f('Tank pressure needed', P('p_tank_needed', 1), a), f('Fastest flow, m/s', x => fmt(Math.max(...x.rows.map(r => r.v || 0)), 1)), f('Least margin to boiling', x => kd('P', Math.min(...x.rows.map(r => (r.vapour_margin == null ? 1e12 : r.vapour_margin))), 1), u)]);
    },
    bars(d, S) {
      const b = d.bottle, L = v => fmt(v * 1e3, 2) + ' L', row = (n, need, held) => ({ n: n + ' of ' + L(held), v: need, max: held, c: need > held ? '--crit' : '--s1', text: L(need) });
      C.bars(q('#fsBars'), S.map(s => row(s[1] + ' needed', d.sides[s[0]].liquid_needed, d.sides[s[0]].liquid)).concat(b ? [row('Bottle needed', b.volume_needed, b.volume)] : []));
    },
    line(s, side, d) {
      const n = d && d.rows.length === side.line.length ? d.rows : null, b = 'feed_system.' + s + '.line.';
      const rows = side.line.map((p, i) => '<tr><td class="sy">' + H(p.name || (p.kind === 'fitting' ? FITS[p.type] : p.kind === 'valve' ? VALVES[p.type] + ' valve' : '')) + (p.name || p.kind === 'fitting' || p.kind === 'valve' ? '' : KNAME[p.kind])
        + '<div class="fsin">' + PF[p.kind].map(f => (f[1] ? '<span>' + f[1] + ' ' : '<span>') + (typeof f[2] === 'object' ? sel(b + i + '.' + f[0], f[2]) : inp(b + i + '.' + f[0], f[2], { opt: f[3], ph: f[3] ? 'open' : '', lab: KNAME[p.kind].replace(/<[^>]+>/g, '') + ' ' + f[0] })) + '</span>').join('') + (n ? least(n[i].size) : '') + '</div></td>'
        + '<td class="n">' + (n && n[i].v != null ? fmt(n[i].v, 1) : '-') + '</td><td class="n">' + (n ? kd('P', n[i].dp, 2) : '-') + '</td><td class="n">' + (n ? kd('P', n[i].p_out, 1) : '-') + '</td><td class="n"><button class="bt sm" data-fdel="' + s + ':' + i + '" aria-label="Remove">✕</button></td></tr>').join('');
      return '<table class="q mt"><tr class="gh"><th>Part</th><th class="n">m/s</th><th class="n">' + SY.dp + ' ' + ku('P') + '</th><th class="n">p after<br>' + ku('P') + '(abs)</th><th></th></tr>' + rows + '</table><div class="act"><select data-fnew="' + s + '"><option value="">Add a part</option>'
        + Object.keys(NEWP).map(k => '<option value="' + k + '">' + KNAME[k].replace(/<[^>]+>/g, '') + '</option>').join('') + '</select></div>'
        + (d ? rTable('At the design flow', [['Line loss', kd('P', d.dp_line, 2), ku('P'), 'feed-line'], ['Reaches the engine', kd('P', d.p_delivered, 1), ku('P') + '(abs)', 'feed-line'], ['Engine needs', kd('P', d.p_required, 1), ku('P') + '(abs)', 'feed'], ['Spare', kd('P', d.margin, 2), ku('P') + (d.margin >= 0 && (d.not_included.length || d.doubts.length) ? ' not checked' : ''), 'feed-line', d.margin < 0 ? 'fail' : d.not_included.length || d.doubts.length ? 'need' : 'solve'], ['Tank pressure needed', kd('P', d.p_tank_needed, 1), ku('P') + '(abs)', 'feed-line']]
          .concat(d.venturis.length ? [['Venturi flow', fmt(d.venturis[0].flow, 4), 'kg/s', 'feed-venturi'], ['Throat for the design flow', kd('Lmm', d.venturis[0].throat_for_design, 3), ku('Lmm'), 'feed-venturi'], ['Venturi outlet / inlet p', fmt(d.venturis[0].ratio, 2), 'limit ' + fmt(d.venturis[0].recovery, 2), 'feed-venturi', d.venturis[0].ratio > d.venturis[0].recovery ? 'fail' : 'solve']] : []))
          + '<div class="act"><button class="bt sm mainact" data-fuse="' + s + '">Use in the pressure budget</button></div>' : '');
    },
    gas(fs) {
      const row = (lab, f) => [lab].concat(SD().map(s => f('feed_system.' + s[0] + '.', fs[s[0]])));
      return mx.table(['', SD()[0][1], SD()[1][1]], [row('Tank pressure', p => sel(p + 'pressurisation', { regulated: 'Regulated', blowdown: 'Blowdown' })), row('Gas pressure at the start', p => inp(p + 'tank.p', 'P')), row('Tank volume', p => inp(p + 'tank.volume', 'L')), row('Liquid', p => inp(p + 'tank.liquid', 'L')),
        row('Left in the tank', p => inp(p + 'tank.unusable', 'pct')), row('Regulator needs across it', (p, s) => (s.pressurisation === 'regulated' ? inp(p + 'regulator.dp_min', 'P') : '-')), row('Regulator droop', (p, s) => (s.pressurisation === 'regulated' ? inp(p + 'regulator.droop', 'P') : '-')), row('Regulator area', (p, s) => (s.pressurisation === 'regulated' ? inp(p + 'regulator.cda', 'mm2', { opt: 1, ph: 'none' }) : '-')), row('Line loss ×', (p, s) => '<span title="' + H(s.line_factor_source || 'no source') + '">' + inp(p + 'line_factor', '') + '</span>')])
        + SD().filter(s => fs[s[0]].line_factor_source).map(s => '<div class="hint">' + s[1] + ' line loss from ' + H(fs[s[0]].line_factor_source) + '</div>').join('')
        + '<div class="act"><label>Gas ' + sel('feed_system.gas', { N2: 'Nitrogen', HE: 'Helium' }) + '</label><label>Heat to the gas ' + sel('feed_system.gas_model', { adiabatic: 'None', isothermal: 'Holds its temperature' }) + '</label>'
        + (fs.bottle ? '<label>Bottle ' + inp('feed_system.bottle.volume', 'L') + '</label><label>at ' + inp('feed_system.bottle.p', 'P') + '</label>' : '') + '</div>';
    },
    size(d) {
      const b = d.bottle, S = SD();
      const f = (lab, g) => [lab].concat(S.map(s => g(d.sides[s[0]])));
      return mx.table(['For ' + fmt(d.burn, 1) + ' s', S[0][1], S[1][1]], [f('Liquid needed, L', x => fmt(x.liquid_needed * 1e3, 2)), f('Longest burn, s', x => fmt(x.burn_available, 1)), f('Gas volume at the start', x => fmt(x.gas_fraction * 100, 0) + ' %'),
        f('Regulator area, mm²', x => (x.regulator ? fmt(x.regulator.area_needed * 1e6, 2) : '-')), f('Gas flow, g/s', x => (x.regulator ? fmt(x.regulator.gas_flow * 1e3, 0) : '-'))])
        + (b ? rTable('Pressurant bottle', [['Volume needed', fmt(b.volume_needed * 1e3, 2), 'L', 'feed-gas', b.volume_needed > b.volume ? 'fail' : 'solve'], ['Volume held', fmt(b.volume * 1e3, 2), 'L', 'feed-gas', 'fixed'], ['Ideal-gas volume', fmt(b.volume_ideal[d.gas_model] * 1e3, 2), 'L', 'feed-gas'], ['Gas mass', fmt(b.mass, 2), 'kg', 'feed-gas'], ['Lowest usable pressure', kd('P', b.p_end, 0), ku('P') + '(abs)', 'feed-gas']]) : '') + mx.flags(d.flags);
    },
    burn() {
      const o = q('#fsBurn'), t = A.tk['feed-burn'], now = C.fresh('feed-burn', { burn_s: burnS() }), m = q('#fsMsg'); if (!o) return;
      m.textContent = ''; q('#fsCh').hidden = !(t && t.d && !t.busy && !t.err);
      if (t && t.busy) { o.innerHTML = C.progBox('feed_burn', 'Burn'); return; } if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (!t || !t.d) { o.innerHTML = '<div class="hint">Not run. About 10 s.</div>'; return; }
      if (!now) m.textContent = 'Inputs changed since this run';
      const d = t.d, s = d.series, u = d.summary, x = d.t, P = a => a.map(v => (v == null ? null : KIND.P.to(v))), n = SD(), tt = v => fmt(v, 2) + ' s', com = { xlab: 'time, s', xlo: 0, xhi: Math.max(x[x.length - 1], 0.1), tipTitle: tt, h: 170 };
      /* values that hardly move are drawn from zero, so that a hundredth of a bar does not look like a peak */
      const flat = (...ys) => { const v = ys.flat().filter(isNum), lo = Math.min(...v), hi = Math.max(...v); return hi - lo < 0.02 * Math.abs(hi) ? { zero: true } : {}; };
      C.chart(q('#ch-fsp'), Object.assign({ series: [{ n: n[0][1] + ' tank', c: '--s1', x, y: P(s.p_tank_fuel) }, { n: n[1][1] + ' tank', c: '--s3', x, y: P(s.p_tank_ox), dash: '5 4' }], unit: ku('P') + '(abs)', dec: 1 }, com, flat(P(s.p_tank_fuel), P(s.p_tank_ox))));
      const bt = s.gas_used[s.gas_used.length - 1] > 0 && s.p_bottle[0] != null; q('#ch-fsg').hidden = !bt;
      if (bt) C.chart(q('#ch-fsg'), Object.assign({ series: [{ n: 'Bottle', c: '--s4', x, y: P(s.p_bottle) }], unit: ku('P') + '(abs)', dec: 0, zero: true }, com));
      C.chart(q('#ch-fspc'), Object.assign({ series: [{ n: 'Chamber', c: '--s2', x, y: P(s.pc) }], unit: ku('P') + '(abs)', dec: 1 }, com, flat(P(s.pc))));
      C.chart(q('#ch-fsof'), Object.assign({ series: [{ n: 'O/F', c: '--s5', x, y: s.of }], unit: 'O/F', dec: 2 }, com, flat(s.of)));
      const pr = (a, b, k, dp) => kd(k, a, dp) + ' to ' + kd(k, b, dp);
      o.innerHTML = rTable('Over the burn', [['Burn', fmt(u.burn, 2), 's', 'feed-burn', u.burn < u.burn_asked - 1e-6 ? 'fail' : 'solve'], ['p<sub>c</sub>', pr(u.pc_start, u.pc_end, 'P', 1), ku('P') + '(abs)', 'feed-burn'], ['O/F', fmt(u.of_start, 3) + ' to ' + fmt(u.of_end, 3), '', 'feed-burn'], ['Thrust', pr(u.thrust_start, u.thrust_end, 'F'), ku('F'), 'feed-burn'],
        ['Hottest wall', u.T_wg_end == null ? kd('T', u.T_wg_start, 0) : pr(u.T_wg_start, u.T_wg_end, 'T'), ku('T'), 'feed-burn'], ['Lowest ' + SY.dp + '/p<sub>c</sub>, fuel', fmt(u.dpi_pc_min_fuel, 3), '', 'feed-burn'], ['Lowest ' + SY.dp + '/p<sub>c</sub>, ' + n[1][1], fmt(u.dpi_pc_min_ox, 3), '', 'feed-burn'], ['Gas used', fmt(u.gas_used, 2), 'kg', 'feed-gas']])
        + mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(c => ['<span title="' + H(c.method) + '">' + H(c.quantity) + '</span>', kd('P', c.sim, 2), kd('P', c.hand, 2), fmt(c.ratio, 3)])) + mx.flags(d.flags);
    }
  };
  Object.assign(sys, {
    editing(id) { const a = document.activeElement; return a && a.closest(id) && a.dataset.fp; },
    /* valve times */
    times(fs) {
      const e = q('#fsEv'), S = SD(); if (!fs.start) { e.innerHTML = mx.startBox('With valve times this page shows', HOLDS['sec-start'], '<button class="bt sm def mainact" data-fs="times">Add valve times</button>'); return; }
      const row = (lab, f, k, opt) => [lab].concat(S.map(s => inp('feed_system.start.' + s[0] + '.' + f, k, { opt, ph: 'none' })));
      if (!this.editing('#fsEv')) e.innerHTML = mx.table(['Main valve', S[0][1], S[1][1]], [row('Starts to open', 'open_at', 'ms'), row('Opening stroke', 'open_time', 'ms'), row('Starts to shut', 'close_at', 'ms'), row('Shutting stroke', 'close_time', 'ms'), row('Volume after the pipes', 'volume', 'mL', 1), ['Line rating'].concat(S.map(s => inp('feed_system.' + s[0] + '.rating', 'P', { opt: 1, ph: 'none' })))])
        + '<div class="act"><label>Igniter on ' + inp('feed_system.start.ignition_at', 'ms', { opt: 1, ph: 'none' }) + '</label><label>Delay to burning ' + inp('feed_system.start.ignition_delay', 'ms', { opt: 1, ph: 'none' }) + '</label><label>Run ' + inp('feed_system.start.duration', 'ms') + '</label></div>';
    },
    /* the start or the stop */
    tr(fs, what) {
      const o = q('#fsTr' + what), S = SD(), t = A.tk['feed-' + what]; qa('#sec-run' + what + ' [data-fs="' + what + '"]').forEach(b => { b.hidden = !fs.start; });
      if (!fs.start) { o.innerHTML = mx.startBox('With valve times this page shows', HOLDS['sec-run' + what], '<button class="bt sm def mainact" data-fs="times">Add valve times</button>'); q('#fsTrCh' + what).hidden = true; return; }
      q('#fsTrCh' + what).hidden = !(t && t.d && !t.busy && !t.err);
      if (t && t.busy) { o.innerHTML = C.progBox('feed_transient', what === 'start' ? 'Start' : 'Stop'); return; } if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (!t || !t.d) { o.innerHTML = '<div class="hint">Not run. About 15 s.</div>'; return; }
      const d = t.d, s = d.series, u = d.summary, x = d.t.map(v => v * 1e3), P = a => a.map(v => KIND.P.to(v)), com = { xlab: 'time, ms', xlo: 0, xhi: x[x.length - 1], tipTitle: v => fmt(v, 1) + ' ms', h: 180, unit: ku('P') + '(abs)', dec: 0, zero: true };
      C.chart(q('#ch-fstp' + what), Object.assign({ series: [{ n: S[0][1] + ' at the valve', c: '--s1', x, y: P(s.p_valve_fuel) }, { n: S[1][1] + ' at the valve', c: '--s3', x, y: P(s.p_valve_ox) }, { n: S[0][1] + ' at the engine', c: '--s1', x, y: P(s.p_engine_fuel), dash: '4 3' }, { n: S[1][1] + ' at the engine', c: '--s3', x, y: P(s.p_engine_ox), dash: '4 3' }] }, com));
      C.chart(q('#ch-fstc' + what), Object.assign({ series: [{ n: 'Chamber', c: '--s2', x, y: P(s.pc) }] }, com));
      const ms = v => (v == null ? '-' : fmt(v * 1e3, 1)), f = (lab, g) => [lab].concat(S.map(k => g(u.sides[k[0]]))), st = u.what === 'start';
      o.innerHTML = '<div class="hint">Lines: ' + S[0][1] + ' blue, ' + S[1][1] + ' green. Solid at the main valve, dashed at the engine.</div>' + (C.fresh('feed-' + u.what, { what: u.what }) ? '' : '<div class="hint">Inputs changed since this run</div>') + mx.table([st ? 'Start' : 'Stop', S[0][1], S[1][1]], [f('Highest line pressure, ' + ku('P') + '(abs)', k => kd('P', k.peak, 0)), f('at, ms', k => ms(k.peak_t)), f('Sudden-stop rise, ' + ku('P'), k => kd('P', k.joukowsky, 0)), f('Wave speed, m/s', k => fmt(k.wave_speed, 0))]
        .concat(st ? [f('Reaches the chamber, ms', k => ms(k.arrives)), ['Collected before burning, g', fmt(u.held_fuel * 1e3, 1), fmt(u.held_ox * 1e3, 1)]] : [f('Left after the valve, g', k => fmt(k.held_after * 1e3, 0))]))
        + (st ? rTable('Ignition', (u.t_ignition == null ? [['Burning starts', 'not in this run', '', 'feed-start', 'need']] : [['Burning starts', ms(u.t_ignition), 'ms', 'feed-start'], ['90 % of steady p<sub>c</sub>', ms(u.t_90), 'ms', 'feed-start']]).concat(u.screened ? [['Can burn at once', fmt(u.burns * 1e3, 1), 'g', 'feed-hardstart'], ['Pressure if it does', kd('P', u.p_bound, 0), ku('P') + '(abs)', 'feed-hardstart'], ['Mass that gives steady p<sub>c</sub>', fmt(u.mass_at_pc * 1e3, 2), 'g', 'feed-hardstart']] : [['Hard-start screen', 'not run', '', 'feed-hardstart', 'need']])) : '')
        + (d.checks.length ? mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(c => ['<span title="' + H(c.method) + '">' + H(c.quantity) + '</span>', kd('P', c.sim, 2), kd('P', c.hand, 2), fmt(c.ratio, 3)])) : '') + mx.flags(d.flags);
    },
    trap(fs) {
      const o = q('#fsTrap'), L = fs.trapped || []; if (!o || this.editing('#fsTrap')) return;
      const add = '<div class="act">' + SD().map(s => '<button class="bt sm" data-fs="seg:' + s[0] + '">Add ' + s[1] + ' segment</button>').join('') + '</div>';
      if (!L.length) { o.innerHTML = '<div class="hint">No segment entered. Add each line that can be shut at both ends with liquid in it.</div>' + add; q('#ch-trap').innerHTML = ''; return; }
      const r = mx.auto('feed-trap', 'feed_trapped', {}, 'Shut-in liquid', 'feed'), d = r.t && r.t.err ? null : r.d, g = d && d.segments.length === L.length ? d.segments : null, b = 'feed_system.trapped.';
      const T = g && g.filter(v => v.rise_limit != null), dT = v => KIND.dT.to(v), col = ['--s1', '--s3', '--s2', '--s7', '--s5', '--s4'];
      if (T && T.length) C.chart(q('#ch-trap'), { h: 170, series: T.map((v, i) => ({ n: v.name, c: col[i % 6], x: [0, dT(v.rise_limit)], y: [KIND.P.to(v.p), KIND.P.to(v.limit)] })), xlo: 0, xhi: dT(Math.max(...T.map(v => v.rise_limit))), unit: ku('P') + '(abs)', dec: 0, zero: true, xlab: 'warming, ' + ku('dT') + ', up to the limit of the part', tipTitle: x => '+' + fmt(x, 1) + ' ' + ku('dT') }); else q('#ch-trap').innerHTML = '';
      const F = [['p', 'shut in at', 'P'], ['limit', 'limit', 'P'], ['volume', '', 'mL'], ['heat', 'heat', 'W', 1], ['T_env', 'warms to', 'T'], ['relief', 'relief at', 'P', 1], ['relief_cda', 'area', 'mm2', 1]];
      o.innerHTML = '<table class="q mt"><tr class="gh"><th>Segment</th><th class="n">' + ku('P') + '/K</th><th class="n">K to<br>the limit</th><th class="n">s to<br>the limit</th><th class="n">relief<br>mm²</th><th></th></tr>' + L.map((x, i) => { const v = g && g[i]; return '<tr><td class="sy">' + H(x.name) + ', ' + SD().find(s => s[0] === x.side)[1]
        + '</td><td class="n">' + (v ? kd('P', v.rate, 1) : '-') + '</td><td class="n">' + (v && v.rise_limit != null ? fmt(v.rise_limit, 1) : '-') + '</td><td class="n">' + (v && v.time_limit != null ? fmt(v.time_limit, 1) : '-') + '</td><td class="n">' + (v && v.relief ? '<span title="' + H(v.relief.state) + '">' + fmt(v.relief.cda_needed * 1e6, 3) + '</span>' : v && v.relief_missing ? 'not checked' : '-') + '</td><td class="n"><button class="bt sm" data-fs="cut:' + i + '" aria-label="Remove">✕</button></td></tr><tr class="fsrow"><td colspan="6">' + '<div class="fsin">' + F.map(f => '<span>' + f[1] + ' ' + inp(b + i + '.' + f[0], f[2], { opt: f[3], ph: 'none', lab: x.name + ' ' + f[0] }) + '</span>').join('') + '</div></td></tr>'; }).join('') + '</table>' + add
        + (g ? mx.flags([...new Set([].concat(...g.map(v => v.flags)))]) : d ? '' : mx.note(Object.assign({}, r, { d: null })));
    },
    async act(k) {
      const ed = (p, v) => { engine.edit(p, v); C.noteChange(); this.draw(); };
      if (k === 'times') { try { ed('feed_system.start', (await engine.run('feed_example', {})).system.start); } catch (e) { C.log(e.message, 'e'); } return; }
      if (k === 'start' || k === 'stop') { C.task('feed-' + k, 'feed_transient', { what: k }, { run: true, label: k === 'start' ? 'Start' : 'Stop', stage: 'feed' }); this.draw(); return; }
      const [a, v] = k.split(':'), L = at('feed_system.trapped') || [];
      if (a === 'cut') ed('feed_system.trapped', L.filter((_, j) => j !== +v));
      if (a === 'seg') { const p = at('feed_system.' + v + '.tank.p'); ed('feed_system.trapped', L.concat([{ name: 'Segment ' + (L.length + 1), side: v, volume: 1e-4, p, limit: 2 * p, T_env: 300 }])); }
    }
  });
  const parseF = e => { const k = e.dataset.fk, v = e.value.trim(); if (e.tagName === 'SELECT' || /\.source$/.test(e.dataset.fp)) return v;      /* 's' on a number is seconds */ if (!v && e.dataset.opt) return null; const x = num(v); return isNum(x) ? kn(k).from(x) : undefined; };
  document.addEventListener('change', e => {
    const t = e.target; if (!t.dataset) return;
    if (t.dataset.fp) { const v = parseF(t); if (v === undefined) { t.classList.add('bad'); return; } t.classList.remove('bad'); t.blur();
      /* a value typed over a calibrated one no longer comes from the fire, so its source goes */
      const src = /line_factor$/.test(t.dataset.fp) ? t.dataset.fp + '_source' : /^feed_system\.(fuel|ox)\.line\.\d+\.cda$/.test(t.dataset.fp) ? t.dataset.fp.replace(/cda$/, 'source') : '';
      engine.edit(Object.assign({ [t.dataset.fp]: v }, src && at(src) ? { [src]: '' } : {}, /line_factor$/.test(t.dataset.fp) && at(t.dataset.fp + '_flow') ? { [t.dataset.fp + '_flow']: null } : {})); C.noteChange(); sys.draw(); }
    if (t.dataset.fnew && t.value) { const p = 'feed_system.' + t.dataset.fnew + '.line'; engine.edit(p, at(p).concat([Object.assign({}, NEWP[t.value])])); C.noteChange(); sys.draw(); }
  });
  const addSystem = () => { delete A.tk['fs-add']; C.task('fs-add', 'feed_example', {}, { run: true, label: 'Demo feed system', stage: 'feed', done: d => { engine.edit('feed_system', d.system); C.noteChange(); C.pageRefresh(); } }); };
  /* the line loss and the tank pressure of the feed system become the delivery and the line drop of the budget */
  const useLines = l => { const d = (C.taskData('feed-sys') || {}).sides, ch = {}; if (!d) return; l.forEach(s => { const dp = ch['feed.dp_lines_' + s] = Math.max(0, d[s].dp_line); ch['feed.dp_lines_note_' + s] = (d[s].doubts || []).length ? { dp, text: d[s].doubts.join('. ') } : null; ch['feed.p_' + s + '_delivery'] = d[s].p_tank + d[s].head; }); engine.edit(ch); C.noteChange(); C.log('The pressure budget now uses the ' + (l.length > 1 ? 'lines' : mx.prop()[l[0] + 'Name'] + ' line') + ' of the feed system.', 'k'); };
  const runBurn = () => { C.task('feed-burn', 'feed_burn', { burn_s: burnS() }, { run: true, label: 'Burn, ' + burnS() + ' s', stage: 'feed' }); sys.draw(); };
  document.addEventListener('click', e => {
    const x = e.target.closest('[data-fdel]'), u = e.target.closest('[data-fuse]');
    if (x) { const [s, i] = x.dataset.fdel.split(':'), p = 'feed_system.' + s + '.line', l = at(p); if (l.length > 1) { engine.edit(p, l.filter((_, j) => j !== +i)); C.noteChange(); sys.draw(); } }
    if (u) useLines([u.dataset.fuse]);
    if (e.target.closest('#fsAdd, [data-fsadd]')) addSystem();
    const a = e.target.closest('[data-fs]'); if (a) sys.act(a.dataset.fs);
    if (e.target.closest('#fsRun')) runBurn();
  });

  const LV = () => ['Delivery', 'Lines', 'Fittings', 'Orifice', 'Jacket', 'Injector', 'Chamber'], LVS = ['Deliv.', 'Lines', 'Fit.', 'Orif.', 'Jkt.', 'Inj.', 'pc'];
  /* the budget of both sides in Pa. jdp: jacket drop, null while the cooling march runs */
  const budget = () => {
    const t = T1_(), t2 = T2_(), f = t && t.feed; if (!f || !f.fuel || C.coolFail()) return null;      /* a refused design has no jacket drop, so it has no spare pressure either */ const pc = t.perf.pc, none = !!(C.coolNone && C.coolNone()), cool = ((engine.cfg.cooling || [])[0] || {}).coolant, side = none ? '' : cool === (engine.cfg.operating.oxidizer || 'LOX') ? 'ox' : cool === 'WATER' ? '' : 'fuel', jdp = none || !side ? 0 : !C.coolFail() && t2 && t2.summary && isNum(t2.summary.jacket_dp) ? t2.summary.jacket_dp : null;
    return { t, f, pc, jdp, none: none || !side, side, fuel: budgetItems(f.fuel, side === 'fuel' ? jdp : null, pc, C.supplyBudget('fuel')), ox: budgetItems(f.ox, side === 'ox' ? jdp : null, pc, C.supplyBudget('ox')) };      /* the jacket stands on the side that feeds it. Water has a supply of its own */
  };
  const signed = v => (v < 0 ? '-' : '+') + kd('P', Math.abs(v), 1) + ' ' + ku('P');

  ST.feed = {
    html() {
      const ox = mx.prop().ox, side = { fuel: 'Fuel', ox: mx.prop().oxName };
      return skeleton(
        card('sec-budget', 'feed', 'Pressure budget', 'pressure after each part, absolute', '<div id="ch-bud"></div>')
        + card('sec-budfuel', 'feed', 'Fuel side', 'delivery down to the spare, absolute pressure', '<div id="wfFuel"></div><div class="hint" id="wfFuelH"></div><div id="bdFuel"></div>')
        + card('sec-budox', 'feed', side.ox + ' side', 'delivery down to the spare, absolute pressure', '<div id="wfOx"></div><div class="hint" id="wfOxH"></div><div id="bdOx"></div>')
        + (C.supplyCard ? C.supplyCard.html() : '') + (ox === 'N2O' ? card('sec-n2o', 'n2o-feed', 'N2O at the tank', 'self-pressurised: the tank pressure is the vapour pressure', '<div id="ch-n2o"></div><div id="n2oTbl"></div>') : '')
        + card('sec-stand', 'feed', 'Stand limits', 'AEL J1, ICD AEDN-1904 issue 2', '<div id="ch-stand"></div><div id="standTbl"></div>')
        + card('sec-tanks', 'feed', 'Stand tanks', 'stand tank against the fire you want', '<div class="act">' + burnBox('Fire time') + '<span class="hint" id="tankMsg"></span></div><div id="tankTbl"></div>')
        + SIDES.map(s => card('sec-tank' + s, 'feed', side[s] + ' tank', 'used over the fire, against what the stand tank holds', '<div class="act">' + burnBox('Fire time') + '</div><div id="ch-tank' + s + '"></div><div id="tkTbl' + s + '"></div>')).join('')
        + sysCards(),
        inspector() + '<div class="panelbox"><div id="results"></div></div>');
    },
    update() {
      q('#banner').innerHTML = C.banner(); C.fillInspector('feed'); const t = T1_(), b = budget(), ox = mx.prop(); if (!t) return;
      ['sec-budfuel', 'sec-budox', 'sec-stand', 'sec-tanks', 'sec-tankfuel', 'sec-tankox'].forEach(i => C.needCard(i, !b));
      if (!b) {
        const box = l => mx.startBox('With the feed pressures in the design this page shows', l, '<button class="bt sm def mainact" data-feedb="1">Add the feed pressures</button>');
        q('#ch-stand').innerHTML = mx.startBox('With the feed pressures', ['Pressure needed against the delivery line of the stand', 'Margin to each stand limit']); q('#ch-bud').innerHTML = box(['Pressure after the lines, the jacket and the injector of both sides', 'Spare pressure of each side', 'Limits of the test stand']); q('#wfFuel').innerHTML = box(['Fuel delivery, line, jacket and injector drop', 'Spare fuel pressure']); q('#wfOx').innerHTML = box(['Oxidiser delivery, line and injector drop', 'Spare oxidiser pressure']);
        ['#wfFuelH', '#wfOxH', '#bdFuel', '#bdOx', '#results', '#standTbl'].forEach(i => { q(i).innerHTML = ''; }); q('#tankTbl').innerHTML = box(['Longest fire on the stand tanks', 'Propellant for the fire time']); SIDES.forEach(s => { q('#tkTbl' + s).innerHTML = box(['Propellant used over the fire', 'Longest fire on this tank']); q('#ch-tank' + s).innerHTML = ''; });
      } else {
        const bf = b.fuel, bo = b.ox, f = b.f, calc = !b.none && b.jdp == null, more = x => (x.left ? '. * ' + x.left : ''), jw = C.coolFail() ? 'The jacket has no result, so its drop is left out. ' : 'Jacket drop is still being calculated. ';
        if (q('#ch-bud .startbox')) ['#tankTbl', '#tkTblfuel', '#tkTblox', '#wfFuel', '#wfOx'].forEach(i => { q(i).innerHTML = ''; });
        if (shown('sec-budget')) this.levels(b);
        if (shown('sec-budfuel')) waterfall(q('#wfFuel'), bf.items, { unit: ku('P') + '(abs)' }); if (shown('sec-budox')) waterfall(q('#wfOx'), bo.items, { unit: ku('P') + '(abs)' });
        q('#wfFuelH').textContent = (calc && b.side === 'fuel' ? jw : '') + handCalc(bf) + more(bf); q('#wfOxH').textContent = (calc && b.side === 'ox' ? jw : '') + handCalc(bo) + more(bo);
        const flowRow = x => ['Flow', fmt(x.mdot, 4), 'kg/s', 'feed'], tbl = (h, x, y) => rTable(h, [['Delivery', kd('P', x.delivery, 1), ku('P') + '(abs)', 'feed', 'fixed'], ['Pressure needed', kd('P', x.delivery - y.spare, 1), ku('P') + '(abs)', 'feed'], ['Spare', kd('P', y.spare, 2), ku('P') + (y.spare >= 0 && y.left ? ' not checked' : ''), 'feed', y.spare < 0 ? 'fail' : y.left ? 'need' : 'solve'], ['Injector ' + SY.dp + ' / ' + SY.pc, fmt(x.injector_dp / b.pc, 3), '', 'injector'], flowRow(x), ['Stand flow limit', x.mdot_max != null ? fmt(x.mdot_max, 2) : 'none', 'kg/s', 'feed', 'limit']]);
        q('#bdFuel').innerHTML = tbl('', f.fuel, bf); q('#bdOx').innerHTML = tbl('', f.ox, bo); q('#results').innerHTML = tbl('Fuel side', f.fuel, bf) + tbl(ox.oxName + ' side', f.ox, bo);
        if (ox.ox === 'N2O') this.n2o(t, f); if (shown('sec-stand')) this.stand(t, f, bf); this.tanks(t);
      }
      if (C.supplyCard) C.supplyCard.draw(); sys.draw(); if (C.manifoldCard) C.manifoldCard.draw(); if (C.ringCard) C.ringCard.draw(); if (C.sequenceCard) C.sequenceCard.draw(); if (C.feedCalCard) C.feedCalCard.draw();
    },
    /* both sides from the tank to the chamber. The last step down, from the injector to the chamber, is the injector drop and the spare */
    levels(b) {
      const run = (x, j, path) => { let p = x.delivery; return [p].concat([x.lines, path, x.orifice, j, x.injector_dp].map(d => (p -= d)), b.pc).map(v => KIND.P.to(v)); }, n = LV(), w = q('#ch-bud').clientWidth, sh = v => (w < 520 ? LVS : n)[Math.round(v)] || '';
      C.chart(q('#ch-bud'), { h: 200, series: [{ n: 'Fuel', c: '--s1', x: [0, 1, 2, 3, 4, 5, 6], y: run(b.f.fuel, b.side === 'fuel' ? b.jdp || 0 : 0, b.fuel.path), w: 2 }, { n: mx.prop().oxName, c: '--s3', x: [0, 1, 2, 3, 4, 5, 6], y: run(b.f.ox, b.side === 'ox' ? b.jdp || 0 : 0, b.ox.path), w: 2, dash: '6 4' }], xlo: 0, xhi: 6, xticks: [0, 1, 2, 3, 4, 5, 6], xfmt: sh, xlab: 'pressure after', unit: ku('P') + '(abs)', dec: 1, zero: true, right: 56, marks: [{ x: 5.5, y: KIND.P.to(b.pc + b.fuel.spare / 2), label: 'spare ' + signed(b.fuel.spare), dy: 14, left: 1, fill: '--s1' }], tipTitle: v => 'After: ' + n[Math.round(v)] });
    },
    n2o(t, f) {
      const p = t.propellant, h = q('#n2oTbl'); if (!h || !p || p.n2o_p_sat == null) return; const mg = p.n2o_p_sat_margin;
      h.innerHTML = rTable('State', [['Tank T', kd('T', p.n2o_T_tank, 1), ku('T'), 'n2o-feed', 'fixed'], [C.sub('p', 'sat'), kd('P', p.n2o_p_sat, 1), ku('P'), 'n2o-feed'], [C.sub('ρ', 'liquid'), fmt(p.n2o_rho_liquid, 0), 'kg/m³', 'n2o-feed'], [C.sub('T', 'r'), fmt(p.n2o_T_reduced, 3), '', 'n2o-hazard'], [C.sub('p', 'sat') + ' - ' + C.sub('p', 'inj'), mg == null ? '-' : kd('P', mg, 1), ku('P'), 'n2o-feed', mg != null && mg < 0 ? 'fail' : 'solve']]);
      n2oCurve(); const cur = A.n2oCurve; if (!cur || cur.err) { q('#ch-n2o').innerHTML = emptyMsg(cur && cur.err ? H(cur.err) : 'Calculating'); return; }
      C.chart(q('#ch-n2o'), { h: 150, series: [{ n: 'Vapour p', c: '--s1', x: cur.T.map(T => KIND.T.to(T)), y: cur.p.map(v => KIND.P.to(v)) }], unit: ku('P') + '(abs)', xlab: 'tank T, ' + ku('T'), dec: 0, limit: { y: KIND.P.to(f.ox.delivery), label: 'Delivery ' + kd('P', f.ox.delivery, 1) }, mark: { x: KIND.T.to(p.n2o_T_tank), y: KIND.P.to(p.n2o_p_sat), label: 'Tank' }, tipTitle: x => fmt(x, 1) + ' ' + ku('T'), right: 24 });
    },
    fire: t => mx.auto('fire-feed', 'fire', { setting: mx.setting(t.perf.pc, t.perf.of) }, 'Predicted fire (stand limits, tanks)', 'feed'),
    stand(t, f, bf) {
      const host = q('#ch-stand'), tbl = q('#standTbl'); if (!host) return; const r = this.fire(t), d = r.d, mf = f.fuel.mdot, ipa = mx.prop().fuel === 'IPA';
      const fe = d && d.feed;
      if (ipa) {
        const xs = [], ys = []; for (let m = 0; m <= J1.m0 * 0.999; m += 0.02) { xs.push(m); ys.push(KIND.P.to(J1.p0 * (1 - Math.pow(m / J1.m0, 2)) * 1e5)); }
        const need = fe ? fe.p_fuel_required : f.fuel.delivery - bf.spare;
        C.chart(host, { h: 160, series: [{ n: 'J1 limit', c: '--s1', x: xs, y: ys }], xlo: 0, xhi: J1.m0, unit: ku('P') + '(g)', xlab: 'IPA flow, kg/s', dec: 0, marks: [{ x: mf, y: KIND.P.to(need - 101325), label: 'Needed', dy: 18 }, { x: mf, y: KIND.P.to(f.fuel.delivery - 101325), label: 'Set', dy: -9 }], tipTitle: x => C.flowT(x, 2), right: 24 });
      } else host.innerHTML = '<div class="hint">The J1 delivery line is held for IPA. This fuel has no stand curve.</div>';
      if (!d) { tbl.innerHTML = mx.note(r, 'about 15 s'); return; }
      const fd = d.feed, st = d.propellant || {}, left = s => (((fd.not_included || {})[s] || []).length ? ' not checked' : '');
      tbl.innerHTML = rTable('Limits in force', [['Fuel delivery, stand limit', kd('P', fd.p_fuel_limit - 101325, 1), ku('P') + '(g)', 'feed', 'limit'], ['Fuel pressure needed', kd('P', fd.p_fuel_required - 101325, 1), ku('P') + '(g)', 'feed'], ['Fuel margin to the stand', kd('P', fd.p_fuel_margin, 2), ku('P') + left('fuel'), 'feed', fd.p_fuel_margin < 0 ? 'fail' : left('fuel') ? 'need' : 'solve'],
        [mx.prop().oxName + ' delivery, stand limit', kd('P', fd.p_ox_limit - 101325, 1), ku('P') + '(g)', 'feed', 'limit'], [mx.prop().oxName + ' margin to the stand', kd('P', fd.p_ox_margin, 2), ku('P') + left('ox'), 'feed', fd.p_ox_margin < 0 ? 'fail' : left('ox') ? 'need' : 'solve']])
        + mx.flags([].concat((d.checks || []).filter(c => /pressure|flow|stand|burn/i.test(c.name) && c.status !== 'ok').map(c => c.name + ': ' + c.status)));
    },
    /* what the fire takes from the stand tanks: { fuel, ox } in kg, with the longest fire on each */
    use(t) {
      const k = A.tk['fire-feed'], d = k && (k.d || k.prev), pr = d && d.propellant; if (!pr) return null; const b = burnS(), st = pr.fuel_start_stop_kg, mf = t.perf.mdot_fuel, mo = t.perf.mdot_ox;
      return { b, st, longest: pr.burn_available_s, fuel: { rate: mf, start: st, used: mf * b + st, held: pr.fuel_tank_kg, long: pr.burn_fuel_s }, ox: { rate: mo, start: 0, used: mo * b, held: pr.ox_tank_kg, long: pr.burn_ox_s } };
    },
    tanks(t) {
      const on = ['sec-tanks', 'sec-tankfuel', 'sec-tankox'].filter(shown); if (!on.length) return; if (C.coolNone()) { on.forEach(i => { q({ 'sec-tanks': '#tankTbl', 'sec-tankfuel': '#tkTblfuel', 'sec-tankox': '#tkTblox' }[i]).innerHTML = emptyMsg('NOT CHECKED: the fire on the stand tanks is worked with the cooled engine, and this engine has no jacket.'); }); return; }
      const r = this.fire(t), u = this.use(t), S = SD(); if (!u) { on.forEach(i => { q({ 'sec-tanks': '#tankTbl', 'sec-tankfuel': '#tkTblfuel', 'sec-tankox': '#tkTblox' }[i]).innerHTML = mx.note(r, 'about 15 s'); }); return; }
      const L = 11.5, over = x => x.used > x.held;        // L: usable fuel tank, ICD AEDN-1904 p9
      q('#tankTbl').innerHTML = mx.table(['', 'Stand tank', 'This fire', 'Longest fire'], S.map(s => [s[1] + ', kg', fmt(u[s[0]].held, 2), (over(u[s[0]]) ? GL.fail : '') + fmt(u[s[0]].used, 2), fmt(u[s[0]].long, 1) + ' s']).concat([[S[0][1] + ' volume, L', fmt(L, 1), fmt(u.fuel.used / u.fuel.held * L, 1), '']]))
        + '<div class="hint">' + S[0][1] + ' includes ' + fmt(u.st, 1) + ' kg for start, stop and purge. Longest fire on both tanks: ' + fmt(u.longest, 1) + ' s.</div>';
      const m = q('#tankMsg'); m.textContent = S.filter(s => over(u[s[0]])).map(s => 'This fire needs more ' + s[1] + ' than the stand tank holds.').join(' ');
      S.forEach(s => {
        if (!shown('sec-tank' + s[0])) return; const x = u[s[0]], end = Math.max(u.b, Math.min(x.long || 0, 4 * u.b)) * 1.15, full = isNum(x.held) && isNum(x.long) && x.long <= end;      /* no stand tank is held for some liquids */
        if (!isNum(x.used) || !isNum(x.start)) q('#ch-tank' + s[0]).innerHTML = emptyMsg('NOT CHECKED: the stand holds no data for this propellant.'); else C.chart(q('#ch-tank' + s[0]), { h: 180, series: [{ n: 'Used', c: s[0] === 'fuel' ? '--s1' : '--s3', x: [0, end], y: [x.start, x.start + x.rate * end], w: 2 }], xlo: 0, xhi: end, unit: 'kg', dec: 1, zero: true, xlab: 'fire time, s', right: 48, limit: full ? { y: x.held, label: ' ' } : null, marks: [{ x: u.b, y: x.used, label: 'This fire' }].concat(full ? [{ x: x.long, y: x.held, label: 'Stand tank empty', dy: 20, fill: '--ink' }] : []), tipTitle: v => fmt(v, 1) + ' s' });
        q('#tkTbl' + s[0]).innerHTML = rTable('', [['Stand tank holds', fmt(x.held, 2), 'kg', 'feed', 'fixed'], ['This fire takes', fmt(x.used, 2), 'kg', 'feed', over(x) ? 'fail' : 'solve'], ['Share of the tank', isNum(x.held) ? fmt(100 * x.used / x.held, 0) : 'no data', '%', 'feed'], ['Start, stop and purge', fmt(x.start, 1), 'kg', 'feed', 'fixed'], ['Longest fire on this tank', fmt(x.long, 1), 's', 'feed']]);
      });
    }
  };
  function sub_(a, b) { return a + '<sub>' + b + '</sub>'; }

  const setBurn = (v, by, back) => { if (!back) engine.mark('feedBurn'); A.feedBurn = v; qa('[data-fburn]').forEach(i => { if (i !== by) { i.value = v; i.classList.remove('bad'); } }); if (T1_() && q('#tankTbl') && budget()) ST.feed.tanks(T1_()); sys.draw(); };
  document.addEventListener('input', e => { if (!e.target.dataset || !e.target.dataset.fburn) return; const v = num(e.target.value), ok = isNum(v) && v > 0 && v < 600; e.target.classList.toggle('bad', !ok); const m = e.target.parentElement.nextElementSibling; if (m && m.getAttribute('role') === 'alert') m.textContent = ok ? '' : 'Give a time above 0 and below 600 s.'; if (ok) setBurn(v, e.target); });
  engine.holdPage(() => burnS(), v => { if (v !== burnS()) setBurn(v, null, true); });      /* the fire time is undone with the design */
  const addPressures = C.addFeedPressures = () => { const pc = engine.cfg.operating.pc; engine.edit('feed', { p_fuel_delivery: pc * 1.5, p_ox_delivery: pc * 1.5, dp_inj_over_pc_fuel: 0.2, dp_inj_over_pc_ox: 0.2 }); C.noteChange(); };
  document.addEventListener('click', e => { if (e.target.closest('[data-feedb]')) addPressures(); });
  C.feedViz = { waterfall, budgetItems };

  /* ---------- the branches ---------- */
  const busy = (...ids) => () => ids.some(i => A.tk[i] && A.tk[i].busy), fs = () => engine.cfg.feed_system;
  /* the state of a branch from its own runs, for the inputs as they are now. Nothing is said before a run */
  C.runState = (ids, on) => () => {
    if (on && !on()) return null; const V = A.verdicts || {}, k = ids.map(i => V[i]).filter(Boolean); if (busy(...ids)()) return ['running', 'Running']; if (!k.length) return null;
    const bad = k.find(x => x.base === engine.key() && (x.err || x.verdict === 'fail')); if (bad) return ['fail', bad.err || bad.why]; if (k.some(x => x.base !== engine.key() || x.burn != null && x.burn !== burnS())) return ['stale', 'Inputs changed since this run'];
    const nc = k.find(x => x.verdict !== 'ok'); return nc ? ['warn', nc.why || 'Not checked'] : k.length < ids.length ? null : ['pass', 'Checked'];
  };
  /* an action of a page that needs a block first: it adds the block while there is none */
  C.actOr = (has, add, act) => ({ get label() { return has() ? act.label : add.label; }, get doing() { return has() ? act.doing : add.doing; }, run: () => (has() ? act.run() : add.run()), busy: () => { const b = (has() ? act : add).busy; return !!(b && b()); }, off: () => (has() ? (act.off ? act.off() : '') : add.off ? add.off() : '') });
  const addFs = { label: 'Start from the demo system', doing: 'Adding', busy: busy('fs-add'), run: addSystem, off: C.demoFeedOff }, withFs = act => C.actOr(fs, addFs, act), addFeed = { label: 'Add the feed pressures', run: addPressures }, withFeed = act => C.actOr(() => !!engine.cfg.feed, addFeed, act);
  /* the least delivery pressure of a side, up to the next 0.1 bar */
  const least_ = s => { const b = budget(); return !b || s === b.side && b.jdp == null ? null : Math.ceil((b.f[s].delivery - b[s].spare) / 1e4 - 1e-6) * 1e4; };
  /* what the budget of these sides leaves out. With a loss missing the least delivery is a lower bound, never one that works */
  const openLoss = C.openLoss = l => l.map(s => C.supplyLeft(C.supplyBudget(s))).filter(Boolean)[0] || '';
  const setLeast = l => ({ label: l.length > 1 ? 'Set the least delivery' : 'Set the least ' + (l[0] === 'fuel' ? 'fuel' : 'oxidiser') + ' delivery', run: () => { const ch = {}; l.forEach(s => { const p = least_(s); if (p != null) ch['feed.p_' + s + '_delivery'] = p; }); engine.edit(ch); C.noteChange(); C.log('Delivery set to the pressure that the entered losses need, to the next 0.1 bar (one undoable edit).' + (openLoss(l) ? ' NOT CHECKED. ' + openLoss(l) : ''), openLoss(l) ? 'w' : 'k'); },
    off: () => (l.some(s => least_(s) == null) ? 'Waiting for Cooling' : l.every(s => Math.abs(least_(s) - budget().f[s].delivery) < 1e3) ? (openLoss(l) ? 'The least for the losses entered, NOT CHECKED: some losses are not included' : 'The delivery is the least that works') : '') });
  const spareState = s => () => { const b = budget(); if (!b || s === b.side && b.jdp == null) return null; const v = b[s].spare; return v < 0 ? ['fail', 'Short by ' + kd('P', -v, 2) + ' ' + ku('P')] : openLoss([s]) ? ['warn', 'NOT CHECKED. ' + openLoss([s])] : ['pass', 'Pressure to spare']; };
  const about = s => () => { const b = budget(); return b ? kd('P', b.f[s].delivery, 1) + ' delivered, ' + kd('P', b.f[s].delivery - b[s].spare, 1) + ' ' + ku('P') + '(abs) needed' : 'Delivery, drops and spare'; };
  C.branch('7.1', { act: withFeed(setLeast(SIDES)), key: () => { const b = budget(); return b && (b.none || b.jdp != null) ? signed(Math.min(b.fuel.spare, b.ox.spare)) : ''; } });
  SIDES.forEach(s => C.branch('7.1/' + s, { act: withFeed(setLeast([s])), key: () => { const b = budget(); return b && !(s === b.side && b.jdp == null) ? signed(b[s].spare) : ''; }, st: spareState(s), about: about(s) }));
  const used = () => (T1_() ? ST.feed.use(T1_()) : null), longS = v => Math.max(0.1, Math.floor(v * 10) / 10);
  const longAct = f => ({ label: 'Set the longest fire', run: () => { const u = used(); if (u) { setBurn(longS(f(u))); C.log('Fire time ' + burnS() + ' s, the longest on the stand ' + (f(u) === u.longest ? 'tanks' : 'tank') + '.', 'k'); } }, busy: busy('fire-feed'), doing: 'Calculating', off: () => { const u = used(); return !u ? (C.coolNone() ? 'This engine has no jacket' : 'Waiting for the predicted fire') : f(u) > 600 ? 'Longer than 600 s' : Math.abs(longS(f(u)) - burnS()) < 1e-6 ? 'The fire time is the longest' : ''; } });
  const tankState = l => () => { const u = used(); if (!u) return null; const o = l.filter(s => u[s].used > u[s].held); return o.length ? ['fail', 'This fire needs more ' + o.map(s => mx.prop()[s + 'Name']).join(' and ') + ' than the stand tank holds'] : ['pass', 'The stand tank holds enough']; };
  C.branch('7.2', { act: withFeed(longAct(u => u.longest)), key: () => { const u = used(); return u ? fmt(u.longest, 1) + ' s' : ''; } });
  SIDES.forEach(s => C.branch('7.2/' + s, { act: withFeed(longAct(u => u.longest)), key: () => { const u = used(); return u ? fmt(u[s].long, 1) + ' s' : ''; }, st: tankState([s]), about: () => { const u = used(); return u ? fmt(C.uv(u[s].used, 'kg'), 2) + ' of ' + fmt(C.uv(u[s].held, 'kg'), 2) + ' ' + C.uu('kg') + ' for ' + burnS() + ' s' : 'Propellant for the fire against the stand tank'; } }));
  /* the lines can go into the budget while it holds other numbers */
  const linesOff = l => () => { const d = sys.data(), f = engine.cfg.feed || {}; return !d ? sys.why() : l.every(s => Math.abs((f['dp_lines_' + s] || 0) - Math.max(0, d.sides[s].dp_line)) < 1 && Math.abs((f['p_' + s + '_delivery'] || 0) - d.sides[s].p_tank - d.sides[s].head) < 1) ? 'The budget holds these numbers' : ''; };
  const side = s => { const d = fs() && sys.data(); return d && d.sides[s]; };
  C.branch('7.3', { act: withFs({ label: 'Use in the pressure budget', run: () => useLines(SIDES), off: linesOff(SIDES) }), key: () => { const f = side('fuel'), o = side('ox'); return f ? signed(Math.min(f.margin, o.margin)) : ''; } });
  SIDES.forEach(s => C.branch('7.3/' + s, { act: withFs({ label: 'Use in the pressure budget', run: () => useLines([s]), off: linesOff([s]) }), key: () => { const x = side(s); return x ? '-' + kd('P', x.dp_line, 2) + ' ' + ku('P') : ''; }, st: () => { const x = side(s); return x ? (x.margin < 0 ? ['fail', 'The engine gets ' + kd('P', -x.margin, 2) + ' ' + ku('P') + ' too little'] : ['pass', 'Enough pressure reaches the engine']) : null; }, about: () => { const x = side(s); return x ? x.rows.length + ' parts, ' + kd('P', x.p_delivered, 1) + ' ' + ku('P') + '(abs) reaches the engine' : 'Pipes, valves and fittings'; } }));
  const btl = () => { const d = fs() && sys.data(); return d && d.bottle; };
  C.branch('7.4', { act: withFs({ label: 'Size the bottle', run: () => { const b = btl(), v = Math.ceil(b.volume_needed * 1e4 + 1e-9) / 1e4; engine.edit('feed_system.bottle.volume', v); C.noteChange(); C.log('Bottle of ' + fmt(v * 1e3, 1) + ' L, the least for ' + burnS() + ' s to the next 0.1 L (one undoable edit).', 'k'); }, off: () => { if (!sys.data()) return sys.why(); const b = btl(); return !b ? 'No bottle in this system' : Math.abs(Math.ceil(b.volume_needed * 1e4 + 1e-9) / 1e4 - b.volume) < 1e-7 ? 'The bottle is the least size' : ''; } }), key: () => { const b = btl(); return b ? fmt(b.volume_needed * 1e3, 1) + ' L' : ''; }, st: C.runState(['feed-sys'], fs) });
  C.branch('7.5', { act: withFs({ label: 'Run the burn', doing: 'Running', run: runBurn, busy: busy('feed-burn') }), key: () => { const d = fs() && C.taskData('feed-burn'); return d ? fmt(d.summary.burn, 1) + ' s' : ''; }, st: C.runState(['feed-burn'], fs) });
  const timed = act => C.actOr(() => fs() && fs().start, { get label() { return fs() ? 'Add valve times' : addFs.label; }, doing: addFs.doing, busy: addFs.busy, run: () => (fs() ? sys.act('times') : addSystem()) }, act), peak = w => { const d = fs() && C.taskData('feed-' + w), u = d && d.summary; return u ? kd('P', Math.max(u.sides.fuel.peak, u.sides.ox.peak), 0) + ' ' + ku('P') : ''; };
  C.branch('7.6', { act: timed({ label: 'Run start and stop', doing: 'Running', run: () => { sys.act('start'); sys.act('stop'); }, busy: busy('feed-start', 'feed-stop') }) });
  ['start', 'stop'].forEach(w => C.branch('7.6/' + w, { act: timed({ label: 'Run the ' + w, doing: 'Running', run: () => sys.act(w), busy: busy('feed-' + w) }), key: () => peak(w), st: C.runState(['feed-' + w], fs), about: () => (w === 'start' ? 'Pressures while the valves open, and what collects before it burns' : 'Pressure rise at each valve as it shuts') }));
  const trapped = () => { const d = fs() && (fs().trapped || []).length && C.taskData('feed-trap'); return d && d.segments.length === fs().trapped.length ? d.segments : null; };
  C.branch('7.7', { act: withFs({ label: 'Size the relief valves', run: () => { const ch = {}, L = trapped() || []; L.forEach((v, i) => { if (v.relief) ch['feed_system.trapped.' + i + '.relief_cda'] = +(Math.ceil(v.relief.cda_needed * 1e8) / 1e8).toPrecision(4); }); engine.edit(ch); C.noteChange(); C.log('Relief areas set to the least that is needed, to the next 0.01 mm² (one undoable edit).', 'k'); }, busy: busy('feed-trap'), doing: 'Calculating',
    off: () => { const L = fs().trapped || [], d = trapped(); return !L.length ? 'No segment entered' : !L.some(x => x.relief != null) ? 'No segment has a relief pressure' : !d ? 'Calculating' : d.every((v, i) => !v.relief || L[i].relief_cda != null && Math.abs(L[i].relief_cda - Math.ceil(v.relief.cda_needed * 1e8) / 1e8) < 1e-10) ? 'Each relief has the least area' : ''; } }), key: () => { const n = fs() ? (fs().trapped || []).length : 0; return n ? String(n) : ''; }, st: C.runState(['feed-trap'], () => fs() && (fs().trapped || []).length) });
})(CAE);
