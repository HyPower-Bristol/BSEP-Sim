// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode: T3 Test plan and red lines (sequence, red lines, sensors, stand limits and safety), T4 Pre-fire sheet (one printable page),
   T5 Cold flow. Tasks: plan, cold_flow (existing); stand limits from GET /api/cae/test/stand (engine/hardware.py Stand, AEL ICD AEDN-1904 issue 2). */
(function (C) {
  const { q, qa, H, GL, A, SY, wk } = C, TM = C.TM, dg = TM.dg, taskOf = TM.taskOf;
  const SEQ0 = { ox_lead: 0.5, pc_ramp: 0.25, shutdown_ramp: 0.1, fuel_lag: 0 };
  const init0 = TM.fireInit;
  TM.fireInit = () => {
    init0(); const o = A.frozen.cfg.operating || {}, pc = o.pc, of = o.of;
    TM.pl = { rows: [0.6, 0.8, 1].map(r => ({ pc: pc * r, of, burn: 5 })), seq: Object.assign({}, SEQ0), startup: false, fast: false };
    TM.sn = { tcDepth: 0.0004, tcX: null, lc: 5000, fmF: 1, fmO: 2 }; TM.cfl = { fuel: 'WATER', ox: 'WATER', T: 293.15, dps: '4, 6, 8, 10, 12, 16, 20', dpsU: 'bar' };
    TM.cfm = { dp: 1e6, mf: null, mo: null, tare: 0 }; TM.lastPlan = null; TM.lastCold = null; TM.safe = { T0: null, dT: 1 };
  };
  const fireD = () => { const t = TM.lastP ? TM.get('t1fire', TM.lastP) : null; return t && t.d ? t.d : (taskOf('t1fire') || null); };
  const planD = () => { const t = TM.lastPlan ? TM.get('t3plan', TM.lastPlan) : null; return t && t.d ? t.d : null; };
  TM.fireD = fireD; TM.planD = planD;

  /* ---------------- T3 ---------------- */
  const plRows = () => {
    const pl = TM.pl, r = [];
    pl.rows.forEach((f, i) => { r.push({ id: 'pl.' + i + '.pc', lab: 'Fire ' + (i + 1) + ', ' + SY.pc, kind: 'P', basis: 'abs', wk: 'test-plan', get: () => f.pc, set: v => { f.pc = v; } }, { id: 'pl.' + i + '.of', lab: 'Fire ' + (i + 1) + ', ' + SY.of, kind: '', wk: 'test-plan', get: () => f.of, set: v => { f.of = v; } }, { id: 'pl.' + i + '.b', lab: 'Fire ' + (i + 1) + ', burn', unit: 's', wk: 'test-plan', get: () => f.burn, set: v => { f.burn = v; } }); });
    return r;
  };
  const seqRows = () => { const s = TM.pl.seq; return [['ox_lead', C.oxName() + ' lead'], ['pc_ramp', 'Pressure ramp'], ['shutdown_ramp', 'Shutdown ramp'], ['fuel_lag', 'Fuel lag after LOx closes']].map(([k, l]) => ({ id: 'sq.' + k, lab: l, unit: 's', get: () => s[k], set: v => { s[k] = v; }, zero: k === 'fuel_lag', wk: 'engine-sequence' })); };
  const sensRows = () => { const s = TM.sn; return [
    { id: 'sn.d', lab: 'Thermocouple depth', kind: 'Lmm', get: () => s.tcDepth, set: v => { s.tcDepth = v; }, dp: 3, wk: 'sensors' }, { id: 'sn.x', lab: 'Thermocouple station', kind: 'Lmm', get: () => s.tcX, set: v => { s.tcX = v; }, opt: true, ph: 'throat', pos: false, dp: 4, wk: 'sensors' },
    { id: 'sn.lc', lab: 'Load cell full scale', kind: 'F', get: () => s.lc, set: v => { s.lc = v; }, wk: 'sensors' }, { id: 'sn.ff', lab: 'Fuel flow meter full scale', kind: 'M', get: () => s.fmF, set: v => { s.fmF = v; }, dp: 4, wk: 'sensors' }, { id: 'sn.fo', lab: C.oxName() + ' flow meter full scale', kind: 'M', get: () => s.fmO, set: v => { s.fmO = v; }, dp: 4, wk: 'sensors' }]; };
  const planParams = () => {
    const pl = TM.pl, ap = TM.calApplied(), fires = pl.rows.map((r, i) => {
      if (!(r.pc > 0 && r.of > 0 && r.burn > 0)) throw new Error('Every fire needs a positive pressure, O/F and burn time.');
      const o = { label: 'fire ' + (i + 1), pc: r.pc, of: r.of, burn: r.burn, sequence: Object.assign({}, pl.seq) }; if (ap.eta_cstar) o.eta_cstar = ap.eta_cstar.value; if (ap.heat_factor) o.heat_factor = ap.heat_factor.value; return o; });
    return { fires, startup: pl.startup, fast: pl.fast };
  };
  /* abort limits of one planned fire. The predicted value has its own column, so a prediction is never read as a limit */
  const PRED = { pc: 'pc_bar', T_wg_max: 'T_wg_max', T_wc_max: 'T_wc_max', T_out: 'T_out_max', p_fuel_req: 'p_fuel_set_barg', p_ox_req: 'p_ox_set_barg', mdot_fuel: 'mdot_fuel', mdot_ox: 'mdot_ox', thrust: 'thrust_N' };
  const abortVal = (l, v) => (!isNum(v) ? '-' : /^bar/.test(l.unit) ? kd('P', v * 1e5) + ' ' + ku('P') + l.unit.slice(3) : l.unit === 'K' ? kd(/margin/.test(l.key) ? 'dT' : 'T', v, 0) + ' ' + ku(/margin/.test(l.key) ? 'dT' : 'T') : l.unit === 'N' ? kd('F', v, 0) + ' ' + ku('F') : fmt(v, dig(v)) + (l.unit ? ' ' + H(l.unit) : ''));
  const abortHTML = r => {
    const ls = r.abort_limits || [], rest = (r.abort || []).filter(x => !/^Pc above/i.test(x) && !ls.some(l => x.replace(/^design check[^:]*: /i, '').toLowerCase().startsWith(l.name.toLowerCase() + (l.kind === 'min' ? ' below' : ' above'))));
    return '<div class="sub2">' + H(r.label) + '</div>' + (ls.length ? '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Abort if</th><th style="text-align:right">Limit</th><th style="text-align:right">Predicted</th><th>Source</th></tr>' + ls.map(l => '<tr><td class="sy">' + C.limitLink(l.name) + (l.kind === 'min' ? ' below' : ' above') + (l.readable === false ? '<span class="tm-src">, not measured on the stand</span>' : '') + '</td><td class="v"><b>' + abortVal(l, l.limit) + '</b></td><td class="v">' + abortVal(l, r[PRED[l.key]]) + '</td><td class="tm-src">' + H(C.noteText(l.source || 'no source held')) + '</td></tr>').join('') + '</table></div>' : '')
      + (rest.length ? '<ul class="tm-flags">' + rest.map(x => '<li>' + H(C.noteText(x)) + '</li>').join('') + '</ul>' : '');
  };
  TM.nodes.T3 = {
    html: () => TM.page('<div id="t3Banner"></div>' + TM.card('sec-seq', 'test-plan', 'Sequence and planned fires', 'predicted at four heat loads each', '<div id="t3Plan"></div>')
      + TM.card('sec-red', 'limit-defs', 'Red lines and aborts', 'each limit beside the predicted value', '<div id="t3Red"></div>')
      + TM.card('sec-sens', 'sensors', 'Sensors', 'expected readings and where they sit', '<div id="t3Sens"></div><div id="t3Map"></div><div id="tcT3"></div>')
      + TM.card('sec-stand', 'stand-limits', 'Stand limits', 'AEL ICD AEDN-1904 issue 2', '<div id="t3Stand"></div>') + TM.card('sec-safe', 'test-safety', 'Safety', 'read before every fire', '<div id="t3Safe"></div>'),
      '<div class="panelbox"><div id="t3In"></div><div class="act" style="padding:6px 0"><button class="bt sm" id="plAdd">Add a fire</button><button class="bt sm" id="plDel">Remove last</button><button class="bt sm def" id="plRun">Build the plan</button></div><div class="hint" id="t3Msg"></div></div>'),
    after() { this.fillIn(); if (!TM.stand) api('GET', '/api/cae/test/stand').then(d => { TM.stand = d; if (A.mode === 'test') { TM.update(); C.renderTree(); } }).catch(e => C.log('Stand limits: ' + e.message, 'e')); },
    fillIn() { const b = q('#t3In'); if (!b) return; const pl = TM.pl; b.innerHTML = TM.tbl('Planned fires', plRows()) + TM.tbl('Sequence', seqRows().concat([{ id: 'sq.su', lab: 'Include start-up', wk: 'engine-sequence', sel: [['no', 'No'], ['yes', 'Yes']], get: () => (pl.startup ? 'yes' : 'no'), set: v => { pl.startup = v === 'yes'; } }, { id: 'sq.fast', lab: 'Fast mode', wk: 'engine-sequence', sel: [['no', 'No'], ['yes', 'Yes']], get: () => (pl.fast ? 'yes' : 'no'), set: v => { pl.fast = v === 'yes'; } }])) + TM.tbl('Sensors', sensRows()); },
    run() { this.go(); },
    go() { const m = q('#t3Msg'); let p; try { p = planParams(); } catch (e) { m.textContent = e.message; return; } m.textContent = 'About 27 s per fire and heat load: ' + Math.round(p.fires.length * 4 * (p.fast ? 4 : 27) / 60 * 10) / 10 + ' minutes.'; TM.lastPlan = p; TM.run('t3plan', 'plan', p, 'Test plan'); this.update(); C.log('The job "Test plan" has been submitted for analysis.'); },
    update() {
      if (!q('#t3Plan')) return; const t = TM.lastPlan ? TM.get('t3plan', TM.lastPlan) : null, d = t && t.d, st = TM.stand;
      q('#t3Banner').innerHTML = TM.taskBanner(t, 'Set the fires and the sequence, then Build the plan. The red lines and the stand numbers below are available without it.');
      /* plan table */
      const cols = [['pc_bar', SY.pc, ku('P') + '(abs)', 'P'], ['of', SY.of, ''], ['p_ox_set_barg', C.oxName() + ' set', ku('P') + '(g)', 'P'], ['p_fuel_set_barg', 'Fuel set', ku('P') + '(g)', 'P'], ['mdot_ox', SY.md + ' LOx', ku('M'), 'M'], ['mdot_fuel', SY.md + ' fuel', ku('M'), 'M'], ['thrust_N', 'Thrust', ku('F'), 'F'], ['isp_s', SY.isp, 's'], ['T_out_max', 'Coolant out, highest', ku('T'), 'T'], ['dp_jacket_max_bar', 'Jacket Δp, highest', ku('P'), 'P'], ['T_wg_max', 'Hot wall, highest', ku('T'), 'T']];
      let h = '';
      if (d) { const use = cols.filter(c => d.rows.some(r => r[c[0]] != null));
        h = '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Fire</th><th>State</th>' + use.map(c => '<th style="text-align:right">' + c[1] + (c[2] ? ', ' + c[2] : '') + '</th>').join('') + '</tr>' + d.rows.map(r => { const g = { ok: 'pass', caution: 'warn', unvalidated: 'warn', 'not checked': 'need', fail: 'fail' }[r.status] || 'idle'; return '<tr><td class="sy">' + H(r.label) + '</td><td class="tm-st">' + GL[g] + '<span>' + H(r.status) + '</span></td>' + use.map(c => '<td class="v">' + (isNum(r[c[0]]) ? (c[3] === 'P' ? kd('P', r[c[0]] * 1e5) : c[3] === 'T' ? kd('T', r[c[0]], 0) : c[3] ? kd(c[3], r[c[0]]) : fmt(r[c[0]], dig(r[c[0]]))) : '-') + '</td>').join('') + '</tr>' + (r.infeasible ? '<tr><td colspan="' + (use.length + 2) + '" class="tm-src">' + H(r.label) + ' cannot be solved: ' + H(r.infeasible) + '</td></tr>' : ''); }).join('') + '</table></div><div class="hint">Heat-load spread: ' + Object.entries(d.spread || {}).map(([k, v]) => H(k) + ' (' + v + ')').join(', ') + '. ' + (d.notes || []).map(H).join(' ') + '</div>'
          + '<div class="act"><button class="bt sm" id="plCsv">Export CSV</button></div>'; }
      else h = '<div class="empty">' + (t && t.busy ? '' : 'No plan yet.') + '</div>';
      q('#t3Plan').innerHTML = h;
      /* red lines */
      const f = fireD(), lim = d && d.real_limits && d.real_limits.length ? d.real_limits.map(l => ({ name: l.name, limit: l.limit, caution: l.caution, source: l.source, kind: l.kind })) : (f && f.checks ? f.checks.map(c => ({ name: c.name, limit: c.limit, caution: c.caution, source: c.source, kind: c.kind, unit: c.unit })) : []);
      const fv = TM.fv;
      q('#t3Red').innerHTML = lim.length ? '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Red line</th><th style="text-align:right">Limit</th><th style="text-align:right">Caution</th><th>Source</th></tr>' + lim.map(l => '<tr><td class="sy">' + C.limitLink(l.name) + '</td><td class="v"><b>' + fv(l, l.limit) + '</b></td><td class="v">' + fv(l, l.caution) + '</td><td class="tm-src">' + H(C.noteText(l.source || 'no source held')) + '</td></tr>').join('') + '</table></div>' + (d ? d.rows.map(abortHTML).join('') + '<div class="hint">Go or stop against the previous fire is listed per fire in the exported plan.</div>' : '') : '<div class="empty">Run Predict fire (T1) or build the plan to list the red lines.</div>';
      /* sensors */
      this.sensors(f);
      if (C.tc) C.tc.render('t3');
      /* stand and safety */
      this.standSafety(f, st);
      const pl = q('#plCsv'); if (pl && d) pl.onclick = () => saveText(csvOf(cols.map(c => c[1]), d.rows.map(r => cols.map(c => r[c[0]]))), (A.frozen.name || 'engine') + '_test_plan.csv');
    },
    sensors(f) {
      const s = TM.sn, m = C.model, el = q('#t3Sens'); if (!el) return; const L = m && m.L; let tcTxt = '-', warn = '';
      const x = s.tcX == null ? (m ? m.xt : 0) : s.tcX * 1e3; let wall = null;
      if (L && m) { wall = m.wallAt(x); const Twg = C.interp(L.x, L.T_wg, x), Twc = C.interp(L.x, L.T_wc, x), dmm = s.tcDepth * 1e3; if (dmm > wall) warn = 'The thermocouple depth is beyond the liner wall (' + C.mmT(wall, 2) + ') at this station.'; tcTxt = kd('T', Twg - (Twg - Twc) * Math.min(dmm, wall) / (wall || 1), 0); }
      const rows = []; const pf = f && f.performance;
      rows.push(['Thermocouple at ' + C.mmT(s.tcDepth * 1e3, 2) + ' depth, x ' + C.mmT(x, 1), tcTxt, ku('T'), 'sensors', 'solve']);
      if (pf) { rows.push(['Load cell: thrust, ' + fmt(pf.thrust / s.lc * 100, 0) + ' % of full scale', fmt(pf.thrust, 0), 'N', 'sensors', 'solve'], ['Fuel flow meter, ' + fmt(pf.mdot_fuel / s.fmF * 100, 0) + ' % of full scale', fmt(pf.mdot_fuel, 4), 'kg/s', 'sensors', 'solve'], [C.oxName() + ' flow meter, ' + fmt(pf.mdot_ox / s.fmO * 100, 0) + ' % of full scale', fmt(pf.mdot_ox, 4), 'kg/s', 'sensors', 'solve'], ['Chamber pressure transducer', fmt(pf.pc_bar, 1), 'bar', 'sensors', 'solve']); }
      el.innerHTML = TM.ro('Expected readings', rows) + '<div class="hint">' + (warn ? H(warn) + ' ' : '') + 'The thermocouple value is the steady design-point wall profile read at the thermocouple depth, linear through the liner (a hand calculation). ' + (pf ? '' : 'Run Predict fire (T1) for the load cell and flow meter values. ') + 'Readings above 80 % of a full scale are a poor range.</div>';
      const mp = q('#t3Map'); if (m && mp) { const W = mp.clientWidth; if (W > 120) { const h = 110, xa = m.xmin, xb = m.xmax, sx = v => 20 + (v - xa) / ((xb - xa) || 1) * (W - 40), cy = 55, sc = 38 / Math.max(...m.cr), ink = C.cv('--ink'), ink2 = C.cv('--ink2');
        let up = '', lo = ''; m.cx.forEach((v, i) => { up += (i ? 'L' : 'M') + sx(v).toFixed(1) + ',' + (cy - m.cr[i] * sc).toFixed(1); lo += (i ? 'L' : 'M') + sx(v).toFixed(1) + ',' + (cy + m.cr[i] * sc).toFixed(1); });
        const mk = (xx, yy, lab, dy) => '<circle cx="' + sx(xx) + '" cy="' + yy + '" r="3.6" fill="' + C.cv('--s2') + '" stroke="#fff" stroke-width="1.2"/><text x="' + sx(xx) + '" y="' + (yy + dy) + '" text-anchor="middle" class="lab" fill="' + ink2 + '">' + lab + '</text>';
        mp.innerHTML = '<svg width="' + W + '" height="' + h + '"><path d="' + up + '" fill="none" stroke="' + ink + '" stroke-width="1.5"/><path d="' + lo + '" fill="none" stroke="' + ink + '" stroke-width="1.5"/>' + mk(m.xmin + 8, cy - m.rAt(m.xmin + 8) * sc, 'p_c', -8) + mk(x, cy - (m.rAt(x) + (wall || 1) * 0.5) * sc, 'TC', -8) + '<text x="' + (W - 22) + '" y="' + (cy + 4) + '" text-anchor="end" class="lab" fill="' + ink2 + '">Load cell on the thrust axis, flow meters on the feed lines</text></svg>'; } }
    },
    standSafety(f, st) {
      const el = q('#t3Stand'), sf = q('#t3Safe'); if (!el) return;
      if (!st) { el.innerHTML = '<div class="empty">Reading the stand limits.</div>'; return; }
      const s = st.stand, so = s.source || {}, fd = f && f.feed, pf = f && f.performance, amb = TM.f.pamb || 101325, ab = TM.ab();
      const tkL = (k, d) => (isNum(ab[k]) ? ab[k] : d);
      const rows = [['Fuel delivery pressure, maximum', kd('P', s.p_fuel_max - 101325, 0), ku('P') + '(g)', 'p_fuel_max']].concat(fd && isNum(fd.p_fuel_limit) ? [['Fuel delivery pressure at this fuel flow', kd('P', fd.p_fuel_limit - 101325, 1), ku('P') + '(g)', 'p_fuel_max']] : [], [ [C.oxName() + ' delivery pressure', kd('P', s.p_ox_max - 101325, 0), ku('P') + '(g)', 'p_ox_max'], ['Fuel flow', kd('M', s.mdot_fuel_max, 2), ku('M'), 'mdot_fuel_max'], [C.oxName() + ' flow', kd('M', s.mdot_ox_max, 2), ku('M'), 'mdot_ox_max'], ['Fuel tank', fmt(tkL('tank_fuel_L', s.fuel_tank_L), 1), 'L', 'fuel_tank_L'], [C.oxName() + ' tank', fmt(tkL('tank_ox_L', s.ox_tank_L), 0), 'L', 'ox_tank_L'], ['Thrust', kd('F', s.thrust_max, 0), ku('F'), 'thrust_max']]);
      el.innerHTML = '<table class="q tm-chk"><tr class="gh"><th>Limit</th><th style="text-align:right">Value</th><th>Source</th></tr>' + rows.map(r => '<tr><td class="sy">' + wk('stand-limits', r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td class="tm-src">' + H(so[r[3]] || '') + '</td></tr>').join('') + '</table><div id="t3Util"></div>';
      const u = q('#t3Util');
      if (pf && fd) { const bars = [{ n: 'Fuel pressure', v: (fd.p_fuel_gauge_bar * 1e5 + 101325) / s.p_fuel_max }, { n: C.oxName() + ' pressure', v: (fd.p_ox_gauge_bar * 1e5 + 101325) / s.p_ox_max }, { n: 'Fuel flow', v: pf.mdot_fuel / s.mdot_fuel_max }, { n: C.oxName() + ' flow', v: pf.mdot_ox / s.mdot_ox_max }, { n: 'Thrust', v: pf.thrust / s.thrust_max }];
        u.innerHTML = '<div class="hint">This fire against the stand (full bar = the limit)</div><div id="t3UB"></div>'; C.bars(q('#t3UB'), bars.map(b => ({ n: b.n, v: b.v, max: 1, c: b.v > 1 ? '--crit' : '--s1', text: fmt(b.v * 100, 0) + ' %' })));
        const V0 = s.fuel_tank_L, V = tkL('tank_fuel_L', V0), pr = f.propellant || {}; if (isNum(pr.fuel_tank_kg)) { const m = pr.fuel_tank_kg * V / V0, run = (m - s.fuel_start_stop_kg) / pf.mdot_fuel; u.insertAdjacentHTML('beforeend', TM.ro('Tank run time at this fire', [['Fuel in the tank', fmt(m, 2), 'kg', 'stand-limits', 'solve'], ['Fuel run time, after ' + fmt(s.fuel_start_stop_kg, 1) + ' kg for start and stop', fmt(run, 1), 's', 'stand-limits', 'solve']]) + '<div class="hint">By hand: (' + fmt(m, 2) + ' − ' + fmt(s.fuel_start_stop_kg, 1) + ') kg / ' + C.flowT(pf.mdot_fuel, 4) + ' = ' + fmt(run, 1) + ' s. The simulation says ' + dg(pr.burn_fuel_s, 1) + ' s for the stand tank.</div>'); } }
      /* safety */
      const sa = st.safety, p0 = TM.safe.T0 != null ? TM.safe.T0 : (fd ? fd.p_fuel_gauge_bar : 81), dT = TM.safe.dT, rate = sa.trapped_ipa_bar_per_K;
      sf.innerHTML = '<ul class="tm-safe">' + sa.items.map(i => '<li>' + GL.warn + '<span>' + H(C.unitText(i.text)) + '<em> ' + H(i.source) + '</em>' + (i.id === 'jacket' ? '<span class="tm-trap" id="t3Trap"></span>' : '') + '</span></li>').join('') + '</ul>'
        + '<table class="q"><tr class="gh"><th colspan="3">Trapped IPA in a closed jacket</th></tr>' + TM.row({ id: 'sf.p0', lab: 'Jacket pressure when closed', wk: 'test-safety', kind: 'P', basis: 'g', get: () => p0 * 1e5, set: v => { TM.safe.T0 = v / 1e5; }, after: () => safeRes(), dp: 4 }) + TM.row({ id: 'sf.dT', lab: 'Heating', wk: 'test-safety', kind: 'dT', get: () => dT, set: v => { TM.safe.dT = v; }, after: () => safeRes(), dp: 4 }) + '</table><div id="t3SafeRes"></div>';
      const safeRes = () => {
        const p0b = TM.safe.T0 != null ? TM.safe.T0 : p0, dTb = TM.safe.dT, pTb = p0b + dTb * rate, r = q('#t3SafeRes'); if (!r) return;
        r.innerHTML = TM.ro('', [['Pressure after heating', kd('P', pTb * 1e5, 1), ku('P') + '(g)', 'test-safety', 'solve'], ['Heating to reach MEOP ' + kd('P', sa.meop_bar_g * 1e5, 0) + ' ' + ku('P') + '(g)', fmt(KIND.dT.to(Math.max(0, (sa.meop_bar_g - p0b) / rate)), 2), ku('dT'), 'test-safety', 'solve'], ['Heating to reach the proof pressure ' + kd('P', sa.proof_bar_g * 1e5, 0) + ' ' + ku('P') + '(g)', fmt(KIND.dT.to(Math.max(0, (sa.proof_bar_g - p0b) / rate)), 2), ku('dT'), 'test-safety', 'solve']])
          + '<div class="hint">By hand: about ' + kd('P', rate * 1e5, 0) + ' ' + ku('P') + ' per ' + ku('dT') + ' of heating, so ' + fmt(KIND.dT.to(dTb), 1) + ' ' + ku('dT') + ' adds ' + kd('P', dTb * rate * 1e5, 0) + ' ' + ku('P') + '. ' + (pTb > sa.proof_bar_g ? 'This is above the proof pressure.' : pTb > sa.meop_bar_g ? 'This is above MEOP.' : 'This stays below MEOP.') + '</div>';
      };
      safeRes();
      const tp = q('#t3Trap'); if (tp && C.massR8) { const r = C.massR8.trapped(); tp.innerHTML = r.g != null ? ' Trapped ' + H(r.coolant) + ' in this jacket when full: <b>' + fmt(r.g, 1) + ' g</b> (' + fmt(r.mL, 1) + ' mL at ' + kd('T', r.T, 0) + ' ' + ku('T') + ', ' + kd('P', r.p_bar * 1e5, 1) + ' ' + ku('P') + '), ' + fmt(r.design_g, 1) + ' g while flowing at the design point.' : r.err ? ' Trapped IPA mass: ' + H(r.err) : ' Trapped IPA mass: calculating.'; }
    }
  };
  document.addEventListener('click', e => {
    if (A.mode !== 'test' || A.node !== 'T3') return; const n = TM.nodes.T3;
    if (e.target.closest('#plRun')) n.go();
    if (e.target.closest('#plAdd') && TM.pl.rows.length < 6) { TM.pl.rows.push(Object.assign({}, TM.pl.rows[TM.pl.rows.length - 1])); n.fillIn(); }
    if (e.target.closest('#plDel') && TM.pl.rows.length > 1) { TM.pl.rows.pop(); n.fillIn(); }
  });

  TM.fv = (l, v) => (v == null ? '-' : l.unit === 'bar' ? (/deliver|stand|tank/i.test(l.name) ? kd('P', (v - 1.01325) * 1e5, 2) + ' ' + ku('P') + '(g)' : kd('P', v * 1e5) + ' ' + ku('P') + '(abs)') : l.unit === 'K' || /temp|wall/i.test(l.name) && v > 200 && v < 3000 ? kd('T', v, 0) + ' ' + ku('T') : l.unit === 'Pa' || /pressure/i.test(l.name) && v > 1e5 ? (/deliver|stand|tank/i.test(l.name) ? kd('P', v - 101325, 1) + ' ' + ku('P') + '(g)' : kd('P', v, 1) + ' ' + ku('P') + '(abs)') : fmt(v, dig(v)) + (l.unit && l.unit !== '-' ? ' ' + H(l.unit) : ''));
  /* ---------------- T4 Pre-fire sheet ---------------- */
  const sheetKey = () => JSON.stringify([TM.lastP, TM.lastPlan, TM.sn, TM.pl && TM.pl.seq]) + (fireD() ? 'f' : '') + (planD() ? 'p' : '');
  TM.sheetStale = () => TM.sheetAt != null && TM.sheetAt !== sheetKey();
  const sheetHTML = () => {
    const f = fireD(), d = planD(), st = TM.stand, fz = A.frozen, pf = f && f.performance, fd = f && f.feed, th = f && f.thermal, s = TM.sn, ab = fz.as_built || {};
    const kv_ = (a, b) => '<tr><td>' + a + '</td><td>' + b + '</td></tr>';
    let h = '<h1>Pre-fire sheet: ' + H(fz.name) + '</h1><p class="m">Frozen copy ' + H(fz.when) + ', SHA-256 ' + H(String(fz.hash).slice(0, 16)) + '. ' + (fz.hw ? 'Hardware file ' + H(fz.hw) + '.' : 'No as-built record saved: design values.') + ' Printed ' + C.localStamp(true) + '.</p>';
    h += '<h2>Settings and expected numbers</h2>';
    if (pf) h += '<table>' + kv_('Chamber pressure', kv('P', pf.pc, 1) + '(abs)') + kv_('O/F', fmt(pf.of, 2)) + kv_('Burn time', fmt(TM.f.burn, 1) + ' s') + kv_('Thrust, sea level', C.forceT(pf.thrust, 0)) + kv_('Isp, sea level (delivered, c* efficiency ' + fmt(pf.eta_cstar, 3) + ')', fmt(pf.isp_sl, 1) + ' s') + kv_('Fuel flow, LOx flow', fmt(pf.mdot_fuel, 4) + ', ' + C.flowT(pf.mdot_ox, 4)) + kv_('Fuel set at the stand', C.barT(fd.p_fuel_gauge_bar, 1, '(g)')) + kv_(C.oxName() + ' set at the stand', C.barT(fd.p_ox_gauge_bar, 1, '(g)')) + kv_('Peak hot wall, coolant outlet', kd('T', th.T_wg_max, 0) + ', ' + kd('T', f.coolant.T_out, 0) + ' ' + ku('T')) + kv_('Prediction status', H(TM.status(f.status)[1])) + '</table>'; else h += '<p class="m">No prediction yet. Run Predict fire (T1).</p>';
    if (d) h += '<h2>Planned fires</h2><table><tr><th>Fire</th><th>p<sub>c</sub> bar(abs)</th><th>O/F</th><th>Thrust N</th><th>Fuel set bar(g)</th><th>LOx set bar(g)</th><th>State</th></tr>' + d.rows.map(r => '<tr><td>' + H(r.label) + '</td><td>' + dg(r.pc_bar, 1) + '</td><td>' + dg(r.of, 2) + '</td><td>' + dg(r.thrust_N, 0) + '</td><td>' + dg(r.p_fuel_set_barg, 1) + '</td><td>' + dg(r.p_ox_set_barg, 1) + '</td><td>' + H(r.status) + '</td></tr>').join('') + '</table>';
    h += '<h2>Red lines</h2>'; const chk = (f && f.checks) || [], byName = {}; chk.forEach(c => { byName[c.name] = c; });
    const lim = d && d.real_limits && d.real_limits.length ? d.real_limits.map(l => Object.assign({}, l, byName[l.name] ? { value: byName[l.name].value, status: byName[l.name].status } : {})) : chk;
    const stW = { ok: 'Within', caution: 'Close', fail: 'Over', unvalidated: 'Unvalidated', 'n/a': 'Not checked' };
    h += lim.length ? '<table><tr><th>Red line</th><th>Predicted</th><th>Limit</th><th>State</th><th>Source</th></tr>' + lim.map(l => '<tr><td>' + H(l.name) + '</td><td>' + (l.value == null ? '-' : TM.fv(l, l.value)) + '</td><td>' + (l.limit == null ? '-' : TM.fv(l, l.limit)) + '</td><td>' + H(stW[l.status] || (l.value == null ? 'Run Predict fire' : '')) + '</td><td class="s">' + H(C.noteText(l.source || 'no source held')) + '</td></tr>').join('') + '</table>' : '<p class="m">None listed yet.</p>';
    h += '<h2>Sensors</h2><table>' + kv_('Thermocouple depth, station', C.mmT(s.tcDepth * 1e3, 2) + ', ' + (s.tcX == null ? 'throat' : C.mmT(s.tcX * 1e3, 1))) + kv_('Load cell full scale', C.forceT(s.lc, 0)) + kv_('Flow meters full scale', C.flowT(s.fmF, 2) + ' fuel, ' + C.flowT(s.fmO, 2) + ' LOx') + '</table>';
    h += '<h2>Sequence</h2><table>' + kv_(C.oxName() + ' lead', fmt(TM.pl.seq.ox_lead, 2) + ' s') + kv_('Pressure ramp', fmt(TM.pl.seq.pc_ramp, 2) + ' s') + kv_('Shutdown ramp', fmt(TM.pl.seq.shutdown_ramp, 2) + ' s') + kv_('Fuel lag after LOx closes', fmt(TM.pl.seq.fuel_lag, 2) + ' s') + '</table>';
    if (st) { h += '<h2>Stand and safety</h2><table>' + kv_('Fuel, LOx delivery limit, maximum', C.barT((st.stand.p_fuel_max - 101325) / 1e5, 0, '(g)') + ', ' + C.barT((st.stand.p_ox_max - 101325) / 1e5, 0, '(g)')) + (fd && isNum(fd.p_fuel_limit) ? kv_('Fuel delivery limit at this fuel flow', C.barT((fd.p_fuel_limit - 101325) / 1e5, 1, '(g)')) : '') + kv_('Flow limits', C.flowT(st.stand.mdot_fuel_max, 2) + ' fuel, ' + C.flowT(st.stand.mdot_ox_max, 2) + ' LOx') + kv_('Proof test pressure', C.barT(st.safety.proof_bar_g, 0, '(g)')) + '</table><ul class="w">' + st.safety.items.filter(i => i.id !== 'proof').map(i => '<li>' + H(C.unitText(i.text)) + '</li>').join('') + '</ul>'; }
    h += '<h2>Sign-off</h2><table><tr><td>Test director</td><td class="sg"></td><td>Date</td><td class="sg"></td></tr><tr><td>Safety officer</td><td class="sg"></td><td>Go / no go</td><td class="sg"></td></tr></table>';
    return h;
  };
  const SHEETCSS = 'body{font:12px/1.4 Arial,sans-serif;color:#111;margin:18mm}h1{font-size:18px;margin:0 0 4px}h2{font-size:13px;margin:14px 0 4px;border-bottom:1px solid #111}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ccc;padding:3px 6px;text-align:left;vertical-align:top}th{font-weight:600}.m{color:#555;margin:2px 0}.s{color:#555;font-size:10.5px}.sg{width:30%;border-bottom:1px solid #111}ul.w{margin:6px 0 0 16px}@page{size:A4;margin:0}';
  TM.nodes.T4 = {
    html: () => TM.page('' + TM.card('sec-sheet', 'prefire-sheet', 'Pre-fire sheet', 'one page, built from T1 and T3', '<div class="act"><button class="bt sm def" id="t4Print">Print</button><button class="bt sm" id="t4Html">Save as HTML</button></div><div class="tm-sheet" id="t4Sheet"></div>'), '<div class="panelbox"><div class="hint" style="padding:8px 0">Contents from T1 and T3 as they stand: expected numbers, red lines, sensors, sequence, stand limits and the safety items, with sign-off lines. It is rebuilt every time this page opens.</div></div>'),
    update() { const s = q('#t4Sheet'); if (!s) return; if (!TM.stand) api('GET', '/api/cae/test/stand').then(d => { TM.stand = d; TM.update(); }).catch(() => { }); s.innerHTML = sheetHTML(); TM.sheetAt = sheetKey(); },
    run() { this.print(); },
    print() { const w = window.open('', '_blank'); if (!w) { C.log('The browser blocked the print window.', 'w'); return; } w.document.write('<!doctype html><title>Pre-fire sheet</title><style>' + SHEETCSS + '</style>' + sheetHTML()); w.document.close(); w.focus(); setTimeout(() => w.print(), 300); }
  };
  document.addEventListener('click', e => { if (A.mode !== 'test' || A.node !== 'T4') return; if (e.target.closest('#t4Print')) TM.nodes.T4.print(); if (e.target.closest('#t4Html')) saveText('<!doctype html><meta charset="utf-8"><title>Pre-fire sheet</title><style>' + SHEETCSS + '</style>' + sheetHTML(), (A.frozen.name || 'engine') + '_prefire_sheet.html', 'text/html'); });

  /* ---------------- T5 Cold flow ---------------- */
  const cfRows = () => { const c = TM.cfl; return [{ id: 'cf.f', lab: 'Fuel side fluid', sel: [['WATER', 'Water'], ['IPA', 'IPA'], ['ETHANOL', 'Ethanol']], get: () => c.fuel, set: v => { c.fuel = v; }, wk: 'cold-flow' }, { id: 'cf.o', lab: C.oxName() + ' side fluid', sel: [['WATER', 'Water'], ['LOX', 'LOx']], get: () => c.ox, set: v => { c.ox = v; }, wk: 'cold-flow' }, { id: 'cf.T', lab: 'Temperature', kind: 'T', get: () => c.T, set: v => { c.T = v; }, wk: 'cold-flow' }, { id: 'cf.d', lab: SY.dp + ' list', text_in: true, unit: ku('P'), get: () => dpsShown(), set: v => { c.dps = v; c.dpsU = U.p; }, wk: 'cold-flow' }]; };
  const cfMeas = () => { const m = TM.cfm; return [{ id: 'cm.dp', lab: 'Measured at ' + SY.dp, kind: 'P', get: () => m.dp, set: v => { m.dp = v; }, wk: 'cold-flow' }, { id: 'cm.mf', lab: 'Fuel injector flow', kind: 'M', get: () => m.mf, set: v => { m.mf = v; }, opt: true, ph: 'none', dp: 4, wk: 'cold-flow' }, { id: 'cm.mo', lab: C.oxName() + ' injector flow', kind: 'M', get: () => m.mo, set: v => { m.mo = v; }, opt: true, ph: 'none', dp: 4, wk: 'cold-flow' }, { id: 'cm.t', lab: 'Tare, each circuit', kind: 'M', get: () => m.tare, set: v => { m.tare = v; }, zero: true, dp: 3, wk: 'cold-flow' }]; };
  /* the list is typed text; it is kept with the pressure unit it was typed in and converted when the unit setting changes */
  const dpsShown = () => { const c = TM.cfl; if (c.dpsU !== U.p) { const f = UNITS.p[U.p][0] / UNITS.p[c.dpsU][0]; c.dps = String(c.dps).split(/[,\s;]+/).filter(Boolean).map(t => { const v = num(t); return isNum(v) ? sig(v * f, 4) : t; }).join(', '); c.dpsU = U.p; } return c.dps; };
  const dpList = () => { dpsShown(); const pr = String(TM.cfl.dps).split(/[,\s;]+/).filter(Boolean).map(num); if (!pr.length || pr.length > 20 || pr.some(v => !isNum(v) || v <= 0)) throw new Error('Give 1 to 20 pressure drops above zero, separated by commas.'); return pr.map(v => KIND.P.from(v) / 1e5); };
  /* a row whose series flow was not solved holds null, and null * 1 is 0 */
  const cfNum = (kind, v, dp) => isNum(v) ? fmt(KIND[kind].to(v), dp) : '-';
  TM.nodes.T5 = {
    html: () => TM.page('<div id="t5Banner"></div>' + TM.card('sec-cfp', 'cold-flow', 'Predicted flow', 'each circuit against pressure drop', '<div id="t5Chart"></div><div id="t5Tbl"></div>') + TM.card('sec-cfm', 'cold-flow', 'Measured against predicted', 'CdA against the design with tare', '<div id="t5Meas"></div>'), '<div class="panelbox"><div id="t5In"></div><div class="act" style="padding:6px 0"><button class="bt sm def" id="t5Run">Predict</button><span class="hint" id="t5Msg"></span></div></div>'),
    after() { this.fillIn(); },
    fillIn() { const b = q('#t5In'); if (b) b.innerHTML = TM.tbl('Test', cfRows()) + TM.tbl('Measurement', cfMeas()) + '<div class="hint">Enter a measured flow to compare it with the prediction. Blank circuits are skipped.</div>'; },
    run() { this.go(); },
    go() { const m = q('#t5Msg'); let dps; try { dps = dpList(); } catch (e) { m.textContent = e.message; return; } m.textContent = ''; TM.lastCold = { fuel_fluid: TM.cfl.fuel, ox_fluid: TM.cfl.ox, T: TM.cfl.T, dp_bar: dps }; TM.run('t5cold', 'cold_flow', TM.lastCold, 'Cold flow'); this.update(); C.log('The job "Cold flow" has been submitted for analysis.'); },
    update() {
      if (!q('#t5Chart')) return; const t = TM.lastCold ? TM.get('t5cold', TM.lastCold) : null; q('#t5Banner').innerHTML = TM.taskBanner(t, 'Press Predict.'); const d = t && t.d;
      if (!d) { q('#t5Chart').innerHTML = t && t.busy ? '' : '<div class="empty">No prediction yet.</div>'; q('#t5Tbl').innerHTML = ''; q('#t5Meas').innerHTML = '<div class="empty">Predict first.</div>'; return; }
      const R = d.rows, x = R.map(r => KIND.P.to(r.dp_bar * 1e5)), y = k => R.map(r => isNum(r[k]) ? KIND.M.to(r[k]) : null), bad = R.filter(r => r.jacket_ok === false);
      C.chart(q('#t5Chart'), { h: 170, series: [{ n: 'Fuel injector', c: '--s2', x, y: y('fuel_injector_kg_s') }, { n: C.oxName() + ' injector', c: '--s1', x, y: y('ox_injector_kg_s') }, { n: 'Fuel jacket and injector', c: '--s3', x, y: y('fuel_jacket_plus_injector_kg_s'), dash: '5 4' }].filter(s => s.y.some(isNum)), unit: ku('M'), xlab: 'Pressure drop, ' + ku('P'), zero: true, dec: 3, right: 130, tipTitle: v => fmt(v, 1) + ' ' + ku('P') });
      q('#t5Tbl').innerHTML = '<table class="q tm-chk"><tr class="gh"><th>' + SY.dp + ', ' + ku('P') + '</th><th style="text-align:right">Fuel injector</th><th style="text-align:right">LOx injector</th><th style="text-align:right">Jacket and injector</th><th style="text-align:right">Jacket ' + SY.dp + '</th></tr>' + R.map(r => '<tr><td class="sy">' + fmt(KIND.P.to(r.dp_bar * 1e5), 1) + '</td><td class="v">' + cfNum('M', r.fuel_injector_kg_s, 4) + '</td><td class="v">' + cfNum('M', r.ox_injector_kg_s, 4) + '</td><td class="v">' + cfNum('M', r.fuel_jacket_plus_injector_kg_s, 4) + '</td><td class="v">' + cfNum('P', isNum(r.jacket_dp_bar) ? r.jacket_dp_bar * 1e5 : null, 2) + '</td></tr>').join('') + '</table>' + bad.map(r => '<div class="hint">At ' + fmt(KIND.P.to(r.dp_bar * 1e5), 1) + ' ' + ku('P') + ': ' + H(r.reason) + '</div>').join('') + '<div class="hint">Design CdA: fuel ' + fmt(d.injector_cda.fuel * 1e6, 3) + ' mm², LOx ' + fmt(d.injector_cda.ox * 1e6, 3) + ' mm². ' + H(d.note) + ' Units in kg/s as the unit setting allows.</div>'
        + (R.length > 1 ? (() => { const a = R[0], b = R[R.length - 1], rr = b.fuel_injector_kg_s / a.fuel_injector_kg_s, hh = Math.sqrt(b.dp_bar / a.dp_bar), dv = (rr / hh - 1) * 100; return '<table class="q tm-chk"><tr class="gh"><th>By hand: flow scales as the square root of ' + SY.dp + '</th><th style="text-align:right">Table</th><th style="text-align:right">Square root</th><th>Difference</th></tr><tr><td class="sy">Fuel injector, ' + C.barT(b.dp_bar, 0) + ' against ' + C.barT(a.dp_bar, 0) + '</td><td class="v"><b>' + fmt(rr, 4) + '</b></td><td class="v"><b>' + fmt(hh, 4) + '</b></td><td class="tm-st">' + (Math.abs(dv) < 1 ? GL.pass : GL.warn) + '<span>' + (dv >= 0 ? '+' : '') + fmt(dv, 2) + ' %</span></td></tr></table>'; })() : '');
      if (d.jacket_dp_note) q('#t5Tbl').insertAdjacentHTML('beforeend', '<div class="banner stl">' + GL.warn + '<span>' + H(d.jacket_dp_note) + '</span></div>');
      /* measured */
      const m = TM.cfm, dpb = m.dp / 1e5, interp = k => { const xs = R.map(r => r.dp_bar), ys = R.map(r => r[k] / Math.sqrt(r.dp_bar)); if (dpb < xs[0] * 0.999 || dpb > xs[xs.length - 1] * 1.001) return null; return C.interp(xs, ys, dpb) * Math.sqrt(dpb); };
      const mrow = (lab, k, meas, cda0) => { if (!isNum(meas)) return ''; const pr = interp(k); if (pr == null) return '<tr><td class="sy">' + lab + '</td><td colspan="4" class="hint">The measured pressure drop is outside the predicted range.</td></tr>'; const net = meas - m.tare, ratio = net / pr, dv = (ratio - 1) * 100; return '<tr><td class="sy">' + lab + '</td><td class="v"><b>' + fmt(KIND.M.to(pr), 4) + '</b></td><td class="v"><b>' + fmt(KIND.M.to(net), 4) + '</b></td><td class="v"><b>' + fmt(cda0 * ratio * 1e6, 3) + '</b><u>mm²</u></td><td class="tm-st">' + (Math.abs(dv) < 5 ? GL.pass : GL.warn) + '<span>' + (dv >= 0 ? '+' : '') + fmt(dv, 1) + ' %</span></td></tr>'; };
      const rows = mrow('Fuel injector', 'fuel_injector_kg_s', m.mf, d.injector_cda.fuel) + mrow(C.oxName() + ' injector', 'ox_injector_kg_s', m.mo, d.injector_cda.ox);
      q('#t5Meas').innerHTML = rows ? '<table class="q tm-chk"><tr class="gh"><th>At ' + fmt(KIND.P.to(m.dp), 1) + ' ' + ku('P') + '</th><th style="text-align:right">Predicted ' + ku('M') + '</th><th style="text-align:right">Measured less tare</th><th style="text-align:right">CdA from the measurement</th><th>Against design</th></tr>' + rows + '</table><div class="hint">By hand: CdA scales with flow at the same pressure drop, so CdA = design CdA × (measured − tare) / predicted. Within 5 % is marked as a match. The held factor from water to propellant is 1.000 to 1.003.</div>' : '<div class="empty">Enter a measured flow in the table on the right.</div>';
    }
  };
  document.addEventListener('click', e => { if (A.mode === 'test' && A.node === 'T5' && e.target.closest('#t5Run')) TM.nodes.T5.go(); });
  document.addEventListener('input', e => { if (A.mode === 'test' && A.node === 'T5' && e.target.dataset && /^cm\./.test(e.target.dataset.tm || '')) TM.nodes.T5.update(); });
})(CAE);
