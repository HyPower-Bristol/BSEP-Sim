// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 7 Feed, native. Pressure waterfall for each side (delivery, lines, jacket, orifice, injector, p_c, spare) from tier 1 and 2, the AEL stand
   limits and tank sizing from the 'fire' task on the frozen design, and the N2O self-pressurisation state when the oxidiser is N2O. Lines, valves, tanks,
   pressurant and the burn come from the feed_system block ('feed_system' and 'feed_burn' tasks, bsep_sim/feed). */
(function (C) {
  const { q, qa, H, SY, GL, A, wk, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, T1_, T2_, el, cv } = C, ST = C.STAGE, mx = C.mx;
  const J1 = { p0: 92, m0: 1.41 };                         // AEL J1 IPA line: available bar(g) = 92 (1 - (flow / 1.41 kg/s)^2)

  /* more inspector rows, always listed (empty limits stay blank) */
  const addRows = () => {
    const rows = C.ROWS && C.ROWS.feed; if (!rows || rows.some(r => r.k === 'lo')) return;
    const R = (k, lab, path, o) => Object.assign({ k, lab, path, kind: 'P', opt: 1, wk: 'feed' }, o);
    rows.splice(rows.findIndex(r => r.k === 'lf') + 1, 0, R('lo', 'LOx line ' + SY.dp, 'feed.dp_lines_ox'), R('of', 'Fuel orifice ' + SY.dp, 'feed.dp_orifice_fuel'), R('oo', 'LOx orifice ' + SY.dp, 'feed.dp_orifice_ox'));
    rows.splice(rows.findIndex(r => r.k === 'mf') + 1, 0, R('mo', 'LOx flow limit', 'feed.mdot_ox_max', { kind: 'M' }));
  };
  addRows();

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
    if (b) { const at = ks => b.rows.filter(r => r.included && ks.includes(r.key)).reduce((n, r) => n + r.dp, 0), path = b.rows.filter(r => r.included && !['pc', 'injector', 'orifice', 'jacket', 'lines'].includes(r.key)).reduce((n, r) => n + r.dp, 0); lines.push([b.missing.length ? 'Fittings*' : 'Fittings', path, '--s6', 'drop']); jdp = b.rows.some(r => r.key === 'jacket') ? at(['jacket']) : null; }
    if (jdp != null) lines.push(['Jacket', jdp, '--s2', 'drop']);
    lines.push(['Orifice', x.orifice, '--s4', 'drop'], ['Injector', x.injector_dp, '--s5', 'drop']);
    const items = []; let lvl = 0;
    lines.forEach(l => { if (l[3] === 'tot') { lvl = l[1]; items.push({ n: l[0], lo: 0, hi: bar(l[1]), c: l[2], t: fmt(bar(l[1]), bar(l[1]) >= 100 ? 0 : 1), lvl: bar(lvl) }); } else { const hi = lvl; lvl -= l[1]; items.push({ n: l[0], lo: bar(lvl), hi: bar(hi), c: l[2], t: Math.abs(bar(l[1])) < 0.05 ? '0' : '-' + fmt(bar(l[1]), 1), lvl: bar(lvl) }); } });
    const spare = lvl - pc; items.push({ n: jdp != null || b ? 'Spare' : 'Left', lo: bar(Math.min(pc, lvl)), hi: bar(Math.max(pc, lvl)), c: spare < 0 ? '--crit' : '--s3', t: (spare >= 0 ? '+' : '-') + fmt(Math.abs(bar(spare)), 1), neg: spare < 0, lvl: null });
    items.push({ n: 'pc', lo: 0, hi: bar(pc), c: '--s7', t: fmt(bar(pc), 0) });
    return { items, spare, left: C.supplyLeft(b), sum: lines.map(l => l[1]).concat([pc]) };
  }
  const handCalc = (b, jdp) => 'Hand calc, ' + ku('P') + ': ' + fmt(bar(b.sum[0]), 2) + b.sum.slice(1).map(v => ' - ' + fmt(bar(v), 2)).join('') + ' = ' + (b.spare >= 0 ? '' : '') + fmt(bar(b.spare), 2) + (b.spare < 0 ? ' (short)' : ' spare');

  /* ---------- N2O state ---------- */
  async function n2oCurve() {
    if (A.n2oCurve) return A.n2oCurve; if (A.n2oBusy) return null; A.n2oBusy = true; const Ts = []; for (let T = 250; T <= 306; T += 4) Ts.push(T);
    try { const r = await Promise.all(Ts.map(T => api('GET', '/api/n2o?T=' + T))); A.n2oCurve = { T: Ts, p: r.map(x => x.p_sat) }; } catch (e) { A.n2oCurve = { err: e.message }; }
    A.n2oBusy = false; C.pageRefresh(); return A.n2oCurve;
  }

  /* ---------- feed system: parts of each line, tanks and gas, the burn ---------- */
  { const g = C.STATE.TREE.find(x => x.stage === 'feed'), k = g && g.kids.find(x => x.id === '7.3'), t = g && g.kids.find(x => x.id === '7.2'); if (t) t.label = 'Stand tanks'; if (k) { delete k.coming; k.sec = 'sec-lines'; g.kids.push({ id: '7.4', label: 'Tanks and pressurant gas', sec: 'sec-gas' }, { id: '7.5', label: 'Burn', sec: 'sec-burn' }, { id: '7.6', label: 'Start and stop', sec: 'sec-start' }, { id: '7.7', label: 'Shut-in liquid', sec: 'sec-trap' }, { id: '7.8', label: 'Jacket manifold', sec: 'sec-manifold' }, { id: '7.9', label: 'Test sequence', sec: 'sec-sequence' }, { id: '7.10', label: 'Calibrate from a fire', sec: 'sec-feedcal' }); } }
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
  const XK = { mL: { to: v => v * 1e6, from: v => v / 1e6, u: () => 'mL' }, L: { to: v => v * 1e3, from: v => v / 1e3, u: () => 'L' }, mm2: { to: v => v * 1e6, from: v => v / 1e6, u: () => 'mm²' }, ms: { to: v => v * 1e3, from: v => v / 1e3, u: () => 'ms' }, W: { to: v => v, from: v => v, u: () => 'W' }, pct: { to: v => v * 100, from: v => v / 100, u: () => '%' }, '': { to: v => v, from: v => v, u: () => '' } };
  const kn = k => XK[k] || KIND[k];
  const at = path => path.split('.').reduce((o, k) => (o == null ? o : o[k]), engine.cfg);
  const show = (v, k) => (v == null ? '' : String(+kn(k).to(v).toPrecision(5)));
  const inp = (path, k, o) => { o = o || {}; return '<input class="txt" style="width:' + (o.w || 58) + 'px;text-align:right" data-fp="' + path + '" data-fk="' + k + '"' + (o.opt ? ' data-opt="1" placeholder="' + (o.ph || '') + '"' : '') + ' value="' + show(at(path), k) + '" aria-label="' + H(o.lab || path) + '"> ' + kn(k).u(); };
  const sel = (path, ch) => '<select data-fp="' + path + '" data-fk="s">' + Object.keys(ch).map(c => '<option value="' + c + '"' + (at(path) === c ? ' selected' : '') + '>' + ch[c] + '</option>').join('') + '</select>';
  C.fsKit = { XK, kn, at, inp, sel };                      // the igniter page uses the same input boxes
  const sysCards = () => card('sec-lines', 'feed-line', 'Lines and valves', 'pressure from the tank to the engine inlet at the design flow', '<div id="fsLines"></div>')
    + card('sec-gas', 'feed-gas', 'Tanks and pressurant gas', 'what the tanks and bottle hold, and what the burn needs', '<div id="fsGas"></div><div id="fsSize"></div>')
    + card('sec-burn', 'feed-burn', 'Burn', 'pressures, p<sub>c</sub> and O/F with time', '<div class="act"><button class="bt sm def" id="fsRun">Run the burn</button><span class="hint" id="fsMsg"></span></div><div class="two" id="fsCh" hidden><div id="ch-fsp"></div><div id="ch-fsg"></div><div id="ch-fspc"></div><div id="ch-fsof"></div></div><div id="fsBurn"></div>')
    + card('sec-start', 'feed-start', 'Start and stop', 'pressure waves in the lines and the chamber pressure', '<div id="fsEv"></div><div class="two" id="fsTrCh" hidden><div id="ch-fstp"></div><div id="ch-fstc"></div></div><div id="fsTr"></div>')
    + card('sec-trap', 'feed-trapped', 'Shut-in liquid', 'line segments closed at both ends', '<div id="fsTrap"></div>')
    + (C.manifoldCard ? C.manifoldCard.html() : '') + (C.ringCard ? C.ringCard.html() : '') + (C.sequenceCard ? C.sequenceCard.html() : '') + (C.feedCalCard ? C.feedCalCard.html() : '');
  /* size of this part alone that leaves no spare pressure */
  const least = z => (!z ? '' : z.d_min != null ? '<span title="Bore that leaves no spare pressure, other parts unchanged">least ' + kd('Lmm', z.d_min, 2) + ' ' + ku('Lmm') + '</span>' : z.kv_min != null ? '<span title="K_v that leaves no spare pressure, other parts unchanged. Now ' + fmt(z.kv, 2) + '">least K<sub>v</sub> ' + fmt(z.kv_min, 2) + '</span>' : '');
  const SD = () => [['fuel', mx.prop().fuelName], ['ox', mx.prop().oxName]];
  const burnS = () => +A.feedBurn || 5;
  /* what a card shows while the design has no feed system: each one can be open on its own, as a branch of the tree.
     On the whole Feed page the button of the first card is enough, so the others are hidden (st_more.css) and a branch shows its own (branch.js) */
  C.needFeed = t => '<div class="empty">' + (t || 'Needs a feed system.') + '</div><div class="act needfeed"><button class="bt sm" data-fsadd="1">Start from the demo system</button></div>';

  const sys = {
    draw() {
      const L = q('#fsLines'), g = q('#fsGas'); if (!L || !g) return; const fs = engine.cfg.feed_system;
      if (!fs) {
        L.innerHTML = '<div class="empty">This design has no feed system.</div><div class="act"><button class="bt sm def" id="fsAdd">Start from the demo system</button></div>';
        q('#fsSize').innerHTML = q('#fsTr').innerHTML = ''; [g, q('#fsBurn'), q('#fsEv'), q('#fsTrap')].forEach(x => { x.innerHTML = C.needFeed(); }); q('#fsTrCh').hidden = true; q('#fsCh').hidden = true; q('#fsMsg').textContent = ''; q('#fsRun').disabled = true; return;
      }
      q('#fsRun').disabled = false;
      const r = mx.auto('feed-sys', 'feed_system', { burn_s: burnS() }, 'Feed line budget', 'feed'), d = r.t && r.t.err ? null : r.d, note = d ? '' : mx.note(Object.assign({}, r, { d: null }));
      const busy = document.activeElement && document.activeElement.closest('#fsLines, #fsGas') && document.activeElement.dataset.fp;
      if (!busy) { L.innerHTML = '<div class="two">' + SD().map(s => '<div>' + this.line(s[0], s[1], fs[s[0]], d && d.sides[s[0]]) + '</div>').join('') + '</div>' + note; g.innerHTML = this.gas(fs); }
      q('#fsSize').innerHTML = d ? this.size(d) : note; this.burn(); this.tr(fs); this.trap(fs);
    },
    line(s, name, side, d) {
      const n = d && d.rows.length === side.line.length ? d.rows : null, b = 'feed_system.' + s + '.line.';
      const rows = side.line.map((p, i) => '<tr><td class="sy">' + H(p.name || (p.kind === 'fitting' ? FITS[p.type] : p.kind === 'valve' ? VALVES[p.type] + ' valve' : '')) + (p.name || p.kind === 'fitting' || p.kind === 'valve' ? '' : KNAME[p.kind])
        + '<div class="fsin">' + PF[p.kind].map(f => (f[1] ? '<span>' + f[1] + ' ' : '<span>') + (typeof f[2] === 'object' ? sel(b + i + '.' + f[0], f[2]) : inp(b + i + '.' + f[0], f[2], { opt: f[3], ph: f[3] ? 'open' : '', lab: KNAME[p.kind].replace(/<[^>]+>/g, '') + ' ' + f[0] })) + '</span>').join('') + (n ? least(n[i].size) : '') + '</div></td>'
        + '<td class="n">' + (n && n[i].v != null ? fmt(n[i].v, 1) : '-') + '</td><td class="n">' + (n ? kd('P', n[i].dp, 2) : '-') + '</td><td class="n">' + (n ? kd('P', n[i].p_out, 1) : '-') + '</td><td class="n"><button class="bt sm" data-fdel="' + s + ':' + i + '" aria-label="Remove">✕</button></td></tr>').join('');
      return '<div class="sub2">' + name + ' line</div><table class="q mt"><tr class="gh"><th>Part</th><th class="n">m/s</th><th class="n">' + SY.dp + ' ' + ku('P') + '</th><th class="n">p after<br>' + ku('P') + '(abs)</th><th></th></tr>' + rows + '</table><div class="act"><select data-fnew="' + s + '"><option value="">Add a part</option>'
        + Object.keys(NEWP).map(k => '<option value="' + k + '">' + KNAME[k].replace(/<[^>]+>/g, '') + '</option>').join('') + '</select></div>'
        + (d ? rTable('At the design flow', [['Line loss', kd('P', d.dp_line, 2), ku('P'), 'feed-line'], ['Reaches the engine', kd('P', d.p_delivered, 1), ku('P') + '(abs)', 'feed-line'], ['Engine needs', kd('P', d.p_required, 1), ku('P') + '(abs)', 'feed'], ['Spare', kd('P', d.margin, 2), ku('P') + (d.margin >= 0 && (d.not_included.length || d.doubts.length) ? ' not checked' : ''), 'feed-line', d.margin < 0 || d.not_included.length || d.doubts.length ? 'need' : 'solve'], ['Tank pressure needed', kd('P', d.p_tank_needed, 1), ku('P') + '(abs)', 'feed-line']]
          .concat(d.venturis.length ? [['Venturi flow', fmt(d.venturis[0].flow, 4), 'kg/s', 'feed-venturi'], ['Throat for the design flow', kd('Lmm', d.venturis[0].throat_for_design, 3), ku('Lmm'), 'feed-venturi'], ['Venturi outlet / inlet p', fmt(d.venturis[0].ratio, 2), 'limit ' + fmt(d.venturis[0].recovery, 2), 'feed-venturi', d.venturis[0].ratio > d.venturis[0].recovery ? 'need' : 'solve']] : []))
          + '<div class="act"><button class="bt sm" data-fuse="' + s + '">Use in the pressure budget</button></div>' : '');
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
        + (b ? rTable('Pressurant bottle', [['Volume needed', fmt(b.volume_needed * 1e3, 2), 'L', 'feed-gas', b.volume_needed > b.volume ? 'need' : 'solve'], ['Volume held', fmt(b.volume * 1e3, 2), 'L', 'feed-gas', 'fixed'], ['Ideal-gas volume', fmt(b.volume_ideal[d.gas_model] * 1e3, 2), 'L', 'feed-gas'], ['Gas mass', fmt(b.mass, 2), 'kg', 'feed-gas'], ['Lowest usable pressure', kd('P', b.p_end, 0), ku('P') + '(abs)', 'feed-gas']]) : '') + mx.flags(d.flags);
    },
    burn() {
      const o = q('#fsBurn'), t = A.tk['feed-burn'], now = C.fresh('feed-burn', { burn_s: burnS() }), m = q('#fsMsg'); if (!o) return;
      m.textContent = burnS() + ' s, set in Stand tanks above'; q('#fsCh').hidden = !(t && t.d && !t.busy && !t.err);
      if (t && t.busy) { o.innerHTML = C.progBox('feed_burn', 'Burn'); return; } if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (!t || !t.d) { o.innerHTML = '<div class="hint">Not run. About 10 s.</div>'; return; }
      if (!now) m.textContent = 'Inputs changed since this run';
      const d = t.d, s = d.series, u = d.summary, x = d.t, P = a => a.map(v => (v == null ? null : KIND.P.to(v))), n = SD(), tt = v => fmt(v, 2) + ' s', com = { xlab: 'time, s', xlo: 0, xhi: Math.max(x[x.length - 1], 0.1), tipTitle: tt, h: 170 };
      C.chart(q('#ch-fsp'), Object.assign({ series: [{ n: n[0][1] + ' tank', c: '--s1', x, y: P(s.p_tank_fuel) }, { n: n[1][1] + ' tank', c: '--s3', x, y: P(s.p_tank_ox), dash: '5 4' }], unit: ku('P') + '(abs)', dec: 1 }, com));
      const bt = s.gas_used[s.gas_used.length - 1] > 0 && s.p_bottle[0] != null; q('#ch-fsg').hidden = !bt;
      if (bt) C.chart(q('#ch-fsg'), Object.assign({ series: [{ n: 'Bottle', c: '--s4', x, y: P(s.p_bottle) }], unit: ku('P') + '(abs)', dec: 0, zero: true }, com));
      C.chart(q('#ch-fspc'), Object.assign({ series: [{ n: 'Chamber', c: '--s2', x, y: P(s.pc) }], unit: ku('P') + '(abs)', dec: 1 }, com));
      C.chart(q('#ch-fsof'), Object.assign({ series: [{ n: 'O/F', c: '--s5', x, y: s.of }], unit: 'O/F', dec: u.of_max - u.of_min < 0.05 ? 4 : 2 }, com));
      const pr = (a, b, k, dp) => kd(k, a, dp) + ' to ' + kd(k, b, dp);
      o.innerHTML = rTable('Over the burn', [['Burn', fmt(u.burn, 2), 's', 'feed-burn', u.burn < u.burn_asked - 1e-6 ? 'need' : 'solve'], ['p<sub>c</sub>', pr(u.pc_start, u.pc_end, 'P', 1), ku('P') + '(abs)', 'feed-burn'], ['O/F', fmt(u.of_start, 3) + ' to ' + fmt(u.of_end, 3), '', 'feed-burn'], ['Thrust', pr(u.thrust_start, u.thrust_end, 'F'), ku('F'), 'feed-burn'],
        ['Hottest wall', u.T_wg_end == null ? kd('T', u.T_wg_start, 0) : pr(u.T_wg_start, u.T_wg_end, 'T'), ku('T'), 'feed-burn'], ['Lowest ' + SY.dp + '/p<sub>c</sub>, fuel', fmt(u.dpi_pc_min_fuel, 3), '', 'feed-burn'], ['Lowest ' + SY.dp + '/p<sub>c</sub>, ' + n[1][1], fmt(u.dpi_pc_min_ox, 3), '', 'feed-burn'], ['Gas used', fmt(u.gas_used, 2), 'kg', 'feed-gas']])
        + mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(c => ['<span title="' + H(c.method) + '">' + H(c.quantity) + '</span>', kd('P', c.sim, 2), kd('P', c.hand, 2), fmt(c.ratio, 3)])) + mx.flags(d.flags);
    }
  };
  Object.assign(sys, {
    editing(id) { const a = document.activeElement; return a && a.closest(id) && a.dataset.fp; },
    /* valve times and the start or stop run */
    tr(fs) {
      const e = q('#fsEv'), o = q('#fsTr'); if (!e) return; const S = SD(), what = A.feedWhat || 'start', t = A.tk['feed-' + what];
      if (!fs.start) { e.innerHTML = '<div class="act"><button class="bt sm def" data-fs="times">Add valve times</button></div>'; o.innerHTML = ''; q('#fsTrCh').hidden = true; return; }
      const row = (lab, f, k, opt) => [lab].concat(S.map(s => inp('feed_system.start.' + s[0] + '.' + f, k, { opt, ph: 'none' })));
      if (!this.editing('#fsEv')) e.innerHTML = mx.table(['Main valve', S[0][1], S[1][1]], [row('Starts to open', 'open_at', 'ms'), row('Opening stroke', 'open_time', 'ms'), row('Starts to shut', 'close_at', 'ms'), row('Shutting stroke', 'close_time', 'ms'), row('Volume after the pipes', 'volume', 'mL', 1), ['Line rating'].concat(S.map(s => inp('feed_system.' + s[0] + '.rating', 'P', { opt: 1, ph: 'none' })))])
        + '<div class="act"><label>Igniter on ' + inp('feed_system.start.ignition_at', 'ms', { opt: 1, ph: 'none' }) + '</label><label>Delay to burning ' + inp('feed_system.start.ignition_delay', 'ms', { opt: 1, ph: 'none' }) + '</label><label>Run ' + inp('feed_system.start.duration', 'ms') + '</label></div>'
        + '<div class="act"><button class="bt sm def" data-fs="start">Run the start</button><button class="bt sm" data-fs="stop">Run the stop</button></div>';
      q('#fsTrCh').hidden = !(t && t.d && !t.busy && !t.err);
      if (t && t.busy) { o.innerHTML = C.progBox('feed_transient', what === 'start' ? 'Start' : 'Stop'); return; } if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (!t || !t.d) { o.innerHTML = '<div class="hint">Not run. About 15 s.</div>'; return; }
      const d = t.d, s = d.series, u = d.summary, x = d.t.map(v => v * 1e3), P = a => a.map(v => KIND.P.to(v)), com = { xlab: 'time, ms', xlo: 0, xhi: x[x.length - 1], tipTitle: v => fmt(v, 1) + ' ms', h: 180, unit: ku('P') + '(abs)', dec: 0, zero: true };
      C.chart(q('#ch-fstp'), Object.assign({ series: [{ n: S[0][1] + ' at the valve', c: '--s1', x, y: P(s.p_valve_fuel) }, { n: S[1][1] + ' at the valve', c: '--s3', x, y: P(s.p_valve_ox) }, { n: S[0][1] + ' at the engine', c: '--s1', x, y: P(s.p_engine_fuel), dash: '4 3' }, { n: S[1][1] + ' at the engine', c: '--s3', x, y: P(s.p_engine_ox), dash: '4 3' }] }, com));
      C.chart(q('#ch-fstc'), Object.assign({ series: [{ n: 'Chamber', c: '--s2', x, y: P(s.pc) }] }, com));
      const ms = v => (v == null ? '-' : fmt(v * 1e3, 1)), f = (lab, g) => [lab].concat(S.map(k => g(u.sides[k[0]]))), st = u.what === 'start';
      o.innerHTML = '<div class="hint">Lines: ' + S[0][1] + ' blue, ' + S[1][1] + ' green. Solid at the main valve, dashed at the engine.</div>' + (C.fresh('feed-' + u.what, { what: u.what }) ? '' : '<div class="hint">Inputs changed since this run</div>') + mx.table([st ? 'Start' : 'Stop', S[0][1], S[1][1]], [f('Highest line pressure, ' + ku('P') + '(abs)', k => kd('P', k.peak, 0)), f('at, ms', k => ms(k.peak_t)), f('Sudden-stop rise, ' + ku('P'), k => kd('P', k.joukowsky, 0)), f('Wave speed, m/s', k => fmt(k.wave_speed, 0))]
        .concat(st ? [f('Reaches the chamber, ms', k => ms(k.arrives)), ['Collected before burning, g', fmt(u.held_fuel * 1e3, 1), fmt(u.held_ox * 1e3, 1)]] : [f('Left after the valve, g', k => fmt(k.held_after * 1e3, 0))]))
        + (st ? rTable('Ignition', (u.t_ignition == null ? [['Burning starts', 'not in this run', '', 'feed-start', 'need']] : [['Burning starts', ms(u.t_ignition), 'ms', 'feed-start'], ['90 % of steady p<sub>c</sub>', ms(u.t_90), 'ms', 'feed-start']]).concat(u.screened ? [['Can burn at once', fmt(u.burns * 1e3, 1), 'g', 'feed-hardstart'], ['Upper bound if it does', kd('P', u.p_bound, 0), ku('P') + '(abs)', 'feed-hardstart'], ['Mass that gives steady p<sub>c</sub>', fmt(u.mass_at_pc * 1e3, 2), 'g', 'feed-hardstart']] : [['Hard-start screen', 'not run', '', 'feed-hardstart', 'need']])) : '')
        + (d.checks.length ? mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(c => ['<span title="' + H(c.method) + '">' + H(c.quantity) + '</span>', kd('P', c.sim, 2), kd('P', c.hand, 2), fmt(c.ratio, 3)])) : '') + mx.flags(d.flags);
    },
    trap(fs) {
      const o = q('#fsTrap'), L = fs.trapped || []; if (!o || this.editing('#fsTrap')) return;
      const add = '<div class="act">' + SD().map(s => '<button class="bt sm" data-fs="seg:' + s[0] + '">Add ' + s[1] + ' segment</button>').join('') + '</div>';
      if (!L.length) { o.innerHTML = add; return; }
      const r = mx.auto('feed-trap', 'feed_trapped', {}, 'Shut-in liquid', 'feed'), d = r.t && r.t.err ? null : r.d, g = d && d.segments.length === L.length ? d.segments : null, b = 'feed_system.trapped.';
      const F = [['p', 'shut in at', 'P'], ['limit', 'limit', 'P'], ['volume', '', 'mL'], ['heat', 'heat', 'W', 1], ['T_env', 'warms to', 'T'], ['relief', 'relief at', 'P', 1], ['relief_cda', 'area', 'mm2', 1]];
      o.innerHTML = '<table class="q mt"><tr class="gh"><th>Segment</th><th class="n">' + ku('P') + '/K</th><th class="n">K to<br>the limit</th><th class="n">s to<br>the limit</th><th class="n">relief<br>mm²</th><th></th></tr>' + L.map((x, i) => { const v = g && g[i]; return '<tr><td class="sy">' + H(x.name) + ', ' + SD().find(s => s[0] === x.side)[1]
        + '</td><td class="n">' + (v ? kd('P', v.rate, 1) : '-') + '</td><td class="n">' + (v && v.rise_limit != null ? fmt(v.rise_limit, 1) : '-') + '</td><td class="n">' + (v && v.time_limit != null ? fmt(v.time_limit, 1) : '-') + '</td><td class="n">' + (v && v.relief ? '<span title="' + H(v.relief.state) + '">' + fmt(v.relief.cda_needed * 1e6, 3) + '</span>' : v && v.relief_missing ? 'not checked' : '-') + '</td><td class="n"><button class="bt sm" data-fs="cut:' + i + '" aria-label="Remove">✕</button></td></tr><tr class="fsrow"><td colspan="6">' + '<div class="fsin">' + F.map(f => '<span>' + f[1] + ' ' + inp(b + i + '.' + f[0], f[2], { opt: f[3], ph: 'none', lab: x.name + ' ' + f[0] }) + '</span>').join('') + '</div></td></tr>'; }).join('') + '</table>' + add
        + (g ? mx.flags([...new Set([].concat(...g.map(v => v.flags)))]) : d ? '' : mx.note(Object.assign({}, r, { d: null })));
    },
    async act(k) {
      const ed = (p, v) => { engine.edit(p, v); C.noteChange(); this.draw(); };
      if (k === 'times') { try { ed('feed_system.start', (await engine.run('feed_example', {})).system.start); } catch (e) { C.log(e.message, 'e'); } return; }
      if (k === 'start' || k === 'stop') { A.feedWhat = k; C.task('feed-' + k, 'feed_transient', { what: k }, { run: true, label: k === 'start' ? 'Start' : 'Stop', stage: 'feed' }); this.tr(engine.cfg.feed_system); return; }
      const [a, v] = k.split(':'), L = at('feed_system.trapped') || [];
      if (a === 'cut') ed('feed_system.trapped', L.filter((_, j) => j !== +v));
      if (a === 'seg') { const p = at('feed_system.' + v + '.tank.p'); ed('feed_system.trapped', L.concat([{ name: 'Segment ' + (L.length + 1), side: v, volume: 1e-4, p, limit: 2 * p, T_env: 300 }])); }
    }
  });
  const parseF = e => { const k = e.dataset.fk, v = e.value.trim(); if (k === 's') return v; if (!v && e.dataset.opt) return null; const x = num(v); return isNum(x) ? kn(k).from(x) : undefined; };
  document.addEventListener('change', e => {
    const t = e.target; if (!t.dataset) return;
    if (t.dataset.fp) { const v = parseF(t); if (v === undefined) { t.classList.add('bad'); return; } t.classList.remove('bad'); t.blur();
      /* a value typed over a calibrated one no longer comes from the fire, so its source goes */
      const src = /line_factor$/.test(t.dataset.fp) ? t.dataset.fp + '_source' : /^feed_system\.(fuel|ox)\.line\.\d+\.cda$/.test(t.dataset.fp) ? t.dataset.fp.replace(/cda$/, 'source') : '';
      engine.edit(Object.assign({ [t.dataset.fp]: v }, src && at(src) ? { [src]: '' } : {}, /line_factor$/.test(t.dataset.fp) && at(t.dataset.fp + '_flow') ? { [t.dataset.fp + '_flow']: null } : {})); C.noteChange(); sys.draw(); }
    if (t.dataset.fnew && t.value) { const p = 'feed_system.' + t.dataset.fnew + '.line'; engine.edit(p, at(p).concat([Object.assign({}, NEWP[t.value])])); C.noteChange(); sys.draw(); }
  });
  document.addEventListener('click', async e => {
    const x = e.target.closest('[data-fdel]'), u = e.target.closest('[data-fuse]');
    if (x) { const [s, i] = x.dataset.fdel.split(':'), p = 'feed_system.' + s + '.line', l = at(p); if (l.length > 1) { engine.edit(p, l.filter((_, j) => j !== +i)); C.noteChange(); sys.draw(); } }
    if (u) { const s = u.dataset.fuse, d = (C.taskData('feed-sys') || {}).sides; if (d) { const dp = Math.max(0, d[s].dp_line); engine.edit({ ['feed.dp_lines_' + s]: dp, ['feed.dp_lines_note_' + s]: d[s].doubts.length ? { dp, text: d[s].doubts.join('. ') } : null, ['feed.p_' + s + '_delivery']: d[s].p_tank + d[s].head }); C.noteChange(); } }
    if (e.target.closest('#fsAdd, [data-fsadd]')) { try { const d = await engine.run('feed_example', {}); engine.edit('feed_system', d.system); C.noteChange(); C.pageRefresh(); } catch (er) { C.log(er.message, 'e'); } }
    const a = e.target.closest('[data-fs]'); if (a) sys.act(a.dataset.fs);
    if (e.target.closest('#fsRun')) { C.task('feed-burn', 'feed_burn', { burn_s: burnS() }, { run: true, label: 'Burn, ' + burnS() + ' s', stage: 'feed' }); sys.burn(); }
  });

  ST.feed = {
    html() {
      addRows(); const ox = mx.prop().ox;
      return skeleton(
        card('sec-budget', 'feed', 'Pressure budget', 'delivery down to the spare, absolute pressure', '<div class="two"><div><div class="sub2">Fuel side</div><div id="wfFuel"></div><div class="hint" id="wfFuelH"></div></div><div><div class="sub2">' + mx.prop().oxName + ' side</div><div id="wfOx"></div><div class="hint" id="wfOxH"></div></div></div>')
        + (C.supplyCard ? C.supplyCard.html() : '') + (ox === 'N2O' ? card('sec-n2o', 'n2o-feed', 'N2O at the tank', 'self-pressurised: the tank pressure is the vapour pressure', '<div id="ch-n2o"></div><div id="n2oTbl"></div>') : '')
        + card('sec-stand', 'feed', 'Stand limits', 'AEL J1, ICD AEDN-1904 issue 2', '<div id="ch-stand"></div><div id="standTbl"></div>')
        + card('sec-tanks', 'feed', 'Stand tanks', 'stand tank against the fire you want', '<div class="act"><label>Fire time <input id="feedBurn" class="txt" value="' + (A.feedBurn || 5) + '" style="width:52px;text-align:right"> s</label><span class="hint" id="tankMsg"></span></div><div id="tankTbl"></div>')
        + sysCards(),
        '<div id="feedBanner"></div>' + inspector() + '<div class="panelbox"><div id="results"></div></div>');
    },
    update() {
      addRows(); q('#banner').innerHTML = C.banner(); C.fillInspector('feed'); const t = T1_(), t2 = T2_(); if (!t) return;
      if (!engine.cfg.feed || !t.feed || !t.feed.fuel) { q('#wfFuel').innerHTML = '<div class="empty">This design has no feed block.</div><div class="act"><button class="bt sm def" id="addFeedB">Add a feed block</button></div>'; return; }
      const f = t.feed, pc = t.perf.pc, jdp = t2 && t2.summary ? t2.summary.jacket_dp : null, ox = mx.prop();
      const bf = budgetItems(f.fuel, jdp, pc, C.supplyBudget('fuel')), bo = budgetItems(f.ox, null, pc, C.supplyBudget('ox')), chip = b => (b.spare < 0 || b.left ? 'need' : 'solve'), nc = b => (b.spare >= 0 && b.left ? ' not checked' : '');
      waterfall(q('#wfFuel'), bf.items, { unit: ku('P') + '(abs)' }); waterfall(q('#wfOx'), bo.items, { unit: ku('P') + '(abs)' });
      q('#wfFuelH').textContent = (jdp == null && hasCooling() ? 'Jacket drop is still being calculated. ' : '') + handCalc(bf) + (bf.left ? '. * ' + bf.left : ''); q('#wfOxH').textContent = handCalc(bo) + (bo.left ? '. * ' + bo.left : '');
      const flowRow = (nm, x) => [nm + ' flow', fmt(x.mdot, 4), 'kg/s', 'feed'];
      q('#results').innerHTML = rTable('Fuel side', [['Delivery', kd('P', f.fuel.delivery, 1), ku('P') + '(abs)', 'feed', 'fixed'], ['Pressure needed', kd('P', f.fuel.delivery - bf.spare, 1), ku('P') + '(abs)', 'feed'], ['Spare', kd('P', bf.spare, 2), ku('P') + nc(bf), 'feed', chip(bf)], flowRow('Fuel', f.fuel), ['Stand flow limit', f.fuel.mdot_max != null ? fmt(f.fuel.mdot_max, 2) : 'none', 'kg/s', 'feed', 'limit']])
        + rTable(ox.oxName + ' side', [['Delivery', kd('P', f.ox.delivery, 1), ku('P') + '(abs)', 'feed', 'fixed'], ['Spare', kd('P', bo.spare, 2), ku('P') + nc(bo), 'feed', chip(bo)], flowRow(ox.oxName, f.ox), ['Stand flow limit', f.ox.mdot_max != null ? fmt(f.ox.mdot_max, 2) : 'none', 'kg/s', 'feed', 'limit']]);
      q('#feedBanner').innerHTML = (bf.spare < 0 ? '<div class="banner bad">' + GL.fail + '<span>No spare fuel pressure: short by ' + kd('P', -bf.spare, 2) + ' ' + ku('P') + '.</span></div>' : '') + (bo.spare < 0 ? '<div class="banner bad">' + GL.fail + '<span>' + ox.oxName + ' side is short by ' + kd('P', -bo.spare, 2) + ' ' + ku('P') + '.</span></div>' : '')
        + (bf.left && bf.spare >= 0 || bo.left && bo.spare >= 0 ? '<div class="banner">' + GL.need + '<span>Supply pressure not checked: a loss is missing or not checked. </span><button class="bt sm" data-supgo>Enter them</button></div>' : '');
      if (C.supplyCard) C.supplyCard.draw(); if (ox.ox === 'N2O') this.n2o(t, f); this.stand(t, f, bf); this.tanks(t); sys.draw(); if (C.manifoldCard) C.manifoldCard.draw(); if (C.ringCard) C.ringCard.draw(); if (C.sequenceCard) C.sequenceCard.draw(); if (C.feedCalCard) C.feedCalCard.draw();
    },
    n2o(t, f) {
      const p = t.propellant, h = q('#n2oTbl'); if (!h || !p || p.n2o_p_sat == null) return; const mg = p.n2o_p_sat_margin;
      h.innerHTML = rTable('State', [['Tank T', kd('T', p.n2o_T_tank, 1), ku('T'), 'n2o-feed', 'fixed'], [C.sub('p', 'sat'), kd('P', p.n2o_p_sat, 1), ku('P'), 'n2o-feed'], [C.sub('ρ', 'liquid'), fmt(p.n2o_rho_liquid, 0), 'kg/m³', 'n2o-feed'], [C.sub('T', 'r'), fmt(p.n2o_T_reduced, 3), '', 'n2o-hazard'], [C.sub('p', 'sat') + ' - ' + C.sub('p', 'inj'), mg == null ? '-' : kd('P', mg, 1), ku('P'), 'n2o-feed', mg != null && mg < 0 ? 'need' : 'solve']]);
      n2oCurve(); const cur = A.n2oCurve; if (!cur || cur.err) { q('#ch-n2o').innerHTML = emptyMsg(cur && cur.err ? H(cur.err) : 'Calculating'); return; }
      C.chart(q('#ch-n2o'), { h: 150, series: [{ n: 'Vapour p', c: '--s1', x: cur.T.map(T => KIND.T.to(T)), y: cur.p.map(v => KIND.P.to(v)) }], unit: ku('P') + '(abs)', xlab: 'tank T, ' + ku('T'), dec: 0, limit: { y: KIND.P.to(f.ox.delivery), label: 'Delivery ' + kd('P', f.ox.delivery, 1) }, mark: { x: KIND.T.to(p.n2o_T_tank), y: KIND.P.to(p.n2o_p_sat), label: 'Tank' }, tipTitle: x => fmt(x, 1) + ' ' + ku('T'), right: 24 });
    },
    stand(t, f, bf) {
      const host = q('#ch-stand'), tbl = q('#standTbl'); if (!host) return; const r = mx.auto('fire-feed', 'fire', { setting: mx.setting(t.perf.pc, t.perf.of) }, 'Predicted fire (stand limits, tanks)', 'feed'), d = r.d, mf = f.fuel.mdot, ipa = mx.prop().fuel === 'IPA';
      const fe = d && d.feed;
      if (ipa) {
        const xs = [], ys = []; for (let m = 0; m <= J1.m0 * 0.999; m += 0.02) { xs.push(m); ys.push(KIND.P.to(J1.p0 * (1 - Math.pow(m / J1.m0, 2)) * 1e5)); }
        const need = fe ? fe.p_fuel_required : f.fuel.delivery - bf.spare;
        C.chart(host, { h: 160, series: [{ n: 'J1 limit', c: '--s1', x: xs, y: ys }], xlo: 0, xhi: J1.m0, unit: ku('P') + '(g)', xlab: 'IPA flow, kg/s', dec: 0, marks: [{ x: mf, y: KIND.P.to(need - 101325), label: 'Needed', dy: 18 }, { x: mf, y: KIND.P.to(f.fuel.delivery - 101325), label: 'Set', dy: -9 }], tipTitle: x => C.flowT(x, 2), right: 24 });
      } else host.innerHTML = '<div class="hint">The J1 delivery line is held for IPA. This fuel has no stand curve.</div>';
      if (!d) { tbl.innerHTML = mx.note(r, 'about 15 s'); return; }
      const fd = d.feed, st = d.propellant || {}, left = s => (((fd.not_included || {})[s] || []).length ? ' not checked' : '');
      tbl.innerHTML = rTable('Limits in force', [['Fuel delivery, stand limit', kd('P', fd.p_fuel_limit - 101325, 1), ku('P') + '(g)', 'feed', 'limit'], ['Fuel pressure needed', kd('P', fd.p_fuel_required - 101325, 1), ku('P') + '(g)', 'feed'], ['Fuel margin to the stand', kd('P', fd.p_fuel_margin, 2), ku('P') + left('fuel'), 'feed', fd.p_fuel_margin < 0 || left('fuel') ? 'need' : 'solve'],
        [mx.prop().oxName + ' delivery, stand limit', kd('P', fd.p_ox_limit - 101325, 1), ku('P') + '(g)', 'feed', 'limit'], [mx.prop().oxName + ' margin to the stand', kd('P', fd.p_ox_margin, 2), ku('P') + left('ox'), 'feed', fd.p_ox_margin < 0 || left('ox') ? 'need' : 'solve']])
        + mx.flags([].concat((d.checks || []).filter(c => /pressure|flow|stand|burn/i.test(c.name) && c.status !== 'ok').map(c => c.name + ': ' + c.status)));
      A.feedStand = d;
    },
    tanks(t) {
      const host = q('#tankTbl'); if (!host) return; const d = A.feedStand, pr = d && d.propellant; if (!pr) { host.innerHTML = '<div class="hint">Waiting for the predicted fire.</div>'; return; }
      const b = +A.feedBurn || 5, mf = t.perf.mdot_fuel, mo = t.perf.mdot_ox, st = pr.fuel_start_stop_kg, fuelL = 11.5;        // usable fuel tank, ICD AEDN-1904 p9
      const Lf = (mf * b + st) / pr.fuel_tank_kg * fuelL;
      host.innerHTML = mx.table(['', 'Stand tank', 'This fire', 'Longest fire'], [['Fuel, usable kg', fmt(pr.fuel_tank_kg, 2), fmt(mf * b + st, 2), fmt(pr.burn_fuel_s, 1) + ' s'], ['Fuel volume, L', fmt(fuelL, 1), fmt(Lf, 1), ''], [mx.prop().oxName + ', kg', fmt(pr.ox_tank_kg, 1), fmt(mo * b, 2), fmt(pr.burn_ox_s, 0) + ' s']])
        + '<div class="hint">Fuel includes ' + fmt(st, 1) + ' kg for start, stop and purge. Longest fire is the shorter of the two tanks: ' + fmt(pr.burn_available_s, 1) + ' s.</div>';
      const m = q('#tankMsg'); if (m) m.textContent = Lf > fuelL ? 'This fire needs more fuel than the stand tank holds.' : '';
    }
  };
  function sub_(a, b) { return a + '<sub>' + b + '</sub>'; }

  document.addEventListener('input', e => { if (e.target.id === 'feedBurn') { const v = num(e.target.value); if (isNum(v) && v > 0 && v < 600) { A.feedBurn = v; e.target.classList.remove('bad'); ST.feed.tanks(T1_()); sys.draw(); } else e.target.classList.add('bad'); } });
  document.addEventListener('click', e => { if (e.target.closest('#addFeedB')) { engine.edit('feed', { p_fuel_delivery: engine.cfg.operating.pc * 1.5, p_ox_delivery: engine.cfg.operating.pc * 1.5, dp_inj_over_pc_fuel: 0.2, dp_inj_over_pc_ox: 0.2 }); C.noteChange(); } });
  C.feedViz = { waterfall, budgetItems };
})(CAE);
