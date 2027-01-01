// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode: T1 Predict fire and T2 Envelope. Tasks: fire, nozzle (swap), envelope (existing server tasks; the settings are the FireSetting of
   engine/offdesign.py, pressures absolute, SI). Each result carries a hand check that recomputes the headline numbers from other result fields. */
(function (C) {
  const { q, qa, H, GL, A, SY, wk, cap } = C, TM = C.TM, dg = TM.dg;
  const G0 = 9.80665;
  const defaults = () => {
    const c = A.frozen.cfg, o = c.operating || {}, f = c.feed || {};
    return { mode: 'c', pc: o.pc, of: o.of, pf: f.p_fuel_delivery || o.pc * 1.5, po: f.p_ox_delivery || o.pc * 1.5, mf: null, mo: null, burn: 5, fuelT: fuelSupplyT(c), oxT: o.ox_T || null, pamb: o.p_amb || 101325,
      eta: '', cf: null, hf: null, water: 'no', wm: null, wp: null, wt: 293.15, orif: null, pjo: null,
      sw: { eps: null, div: 'parabola', alpha: 15, tn: (c.chamber || {}).theta_n_deg, te: (c.chamber || {}).theta_e_deg, lf: (c.chamber || {}).l_frac } };
  };
  TM.fireInit = () => { TM.f = defaults(); TM.env = { axis: 'pc', pcLo: null, pcHi: null, ofLo: null, ofHi: null, burn: null, nPc: 6, nOf: 5 }; TM.lastP = null; TM.lastEnv = null; TM.lastSw = null; TM.cal = TM.cal || {}; };
  const calApplied = () => { const a = {}; Object.values(TM.cal).forEach(c => { if (c.status === 'accepted') a[c.kind] = c; }); return a; };
  TM.calApplied = calApplied;

  /* ---------------- settings ---------------- */
  const parseEta = s => {
    s = String(s || '').trim(); if (!s) return null; const n = num(s); if (isNum(n)) { if (!(n > 0 && n <= 1.05)) throw new Error('c* efficiency is a number above 0 and at most 1.05'); return n; }
    const pts = s.split(/[;,]/).map(x => x.trim()).filter(Boolean).map(x => { const m = /^([\d.]+)\s*:\s*([\d.]+)$/.exec(x); if (!m) throw new Error('c* efficiency: a number, or pairs like "60:0.94, 40:0.92" (chamber pressure in the unit shown : efficiency)'); return [KIND.P.from(+m[1]), +m[2]]; });
    if (pts.length < 2) throw new Error('A c* efficiency map needs at least two pairs.'); return pts;
  };
  TM.setting = () => {
    const f = TM.f, o = { burn: f.burn, fuel_T: f.fuelT, p_amb: f.pamb };
    const need = (v, n) => { if (!(isNum(v) && v > 0)) throw new Error(n + ' must be a number above zero.'); return v; };
    if (f.mode === 'c') { o.pc = need(f.pc, 'Chamber pressure'); o.of = need(f.of, 'O/F'); }
    else if (f.mode === 'b') { o.p_fuel_delivery = need(f.pf, 'Fuel delivery pressure'); o.p_ox_delivery = need(f.po, C.oxName() + ' delivery pressure'); }
    else { const t = engine.s.t1; o.mdot_fuel = need(f.mf != null ? f.mf : t && t.perf.mdot_fuel, 'Fuel flow'); o.mdot_ox = need(f.mo != null ? f.mo : t && t.perf.mdot_ox, C.oxName() + ' flow'); }
    need(f.burn, 'Burn time'); need(f.fuelT, 'Fuel temperature'); need(f.pamb, 'Ambient pressure');
    if (f.oxT) o.ox_T = need(f.oxT, C.oxName() + ' temperature');
    const ap = calApplied(); const eta = parseEta(f.eta); if (eta != null) o.eta_cstar = eta; else if (ap.eta_cstar) o.eta_cstar = ap.eta_cstar.value;
    if (isNum(f.hf)) o.heat_factor = need(f.hf, 'Heat-load factor'); else if (ap.heat_factor) o.heat_factor = ap.heat_factor.value;
    if (f.cf != null) { if (!(f.cf > 0 && f.cf <= 1)) throw new Error('Coolant fraction is above 0 and at most 1.'); o.coolant_fraction = f.cf; }
    if (f.water === 'yes') { o.coolant = 'WATER'; o.water_mdot = need(f.wm, 'Water flow'); o.water_p_in = need(f.wp, 'Water inlet pressure'); o.water_T_in = need(f.wt, 'Water temperature'); }
    if (f.orif && f.pjo) throw new Error('Give a restrictor flow area or a held jacket outlet pressure, one of the two.');
    if (f.orif) o.jacket_orifice_cda = f.orif; if (f.pjo) o.p_jacket_out = f.pjo;
    return o;
  };
  const tagFor = k => { const a = calApplied()[k]; return a ? 'inferred from ' + a.file : null; };
  const rows1 = () => {
    const f = TM.f, S = (id, lab, k, o) => Object.assign({ id: 'f.' + id, lab, kind: k, get: () => f[id], set: v => { f[id] = v; } }, o || {});
    const m1 = engine.s.t1;
    const r = [{ id: 'f.mode', lab: 'Give two of', wk: 'balance', sel: [['c', 'p_c and O/F'], ['b', 'Delivery pressures'], ['f', 'Flows']], get: () => f.mode, set: v => { f.mode = v; }, after: () => TM.nodes.T1.fillIn() }];
    if (f.mode === 'c') r.push(S('pc', SY.pc, 'P', { wk: 'balance', dp: 5, basis: 'abs' }), S('of', SY.of, '', { wk: 'balance' }));
    else if (f.mode === 'b') r.push(S('pf', 'Fuel delivery', 'P', { wk: 'balance', basis: 'abs' }), S('po', C.oxName() + ' delivery', 'P', { wk: 'balance', basis: 'abs' }));
    else r.push(S('mf', SY.md + ' fuel', 'M', { wk: 'balance', get: () => (f.mf != null ? f.mf : m1 && m1.perf.mdot_fuel), dp: 5 }), S('mo', SY.md + ' LOx', 'M', { wk: 'balance', get: () => (f.mo != null ? f.mo : m1 && m1.perf.mdot_ox), dp: 5 }));
    r.push(S('burn', 'Burn time', '', { unit: 's', dp: 4, wk: 'test-plan' }), S('fuelT', 'Fuel inlet T', 'T', { wk: 'balance' }), S('oxT', C.oxName() + ' inlet T', 'T', { opt: true, ph: kd('T', 90.17, 2), wk: 'balance' }),
      S('pamb', 'Ambient p', 'P', { wk: 'balance', basis: 'abs' }),
      { id: 'f.eta', lab: 'c* efficiency', wk: 'perf', text_in: true, get: () => f.eta, set: v => { f.eta = v; }, opt: true, ph: tagFor('eta_cstar') ? 'inferred ' + sig(calApplied().eta_cstar.value, 4) : 'design', tag: tagFor('eta_cstar'), unit: '', rowcls: '' },
      S('cf', 'Coolant fraction', '', { opt: true, ph: '1', wk: 'balance' }), S('hf', 'Heat-load factor', '', { opt: true, ph: tagFor('heat_factor') ? 'inferred ' + sig(calApplied().heat_factor.value, 3) : '1', tag: tagFor('heat_factor'), wk: 'heat-load' }),
      { id: 'f.water', lab: 'Water in the jacket', sel: [['no', 'No'], ['yes', 'Yes']], get: () => f.water, set: v => { f.water = v; }, after: () => TM.nodes.T1.fillIn(), wk: 'balance' });
    if (f.water === 'yes') r.push(S('wm', SY.md + ' water', 'M', { opt: false }), S('wp', 'Water inlet p', 'P', { basis: 'abs' }), S('wt', 'Water inlet T', 'T'));
    r.push(S('orif', 'Jacket restrictor', '', { scale: 1e6, unit: 'mm²', opt: true, ph: 'none', wk: 'balance' }), S('pjo', 'Held jacket outlet p', 'P', { basis: 'abs', opt: true, ph: 'none', wk: 'balance' }));
    return r;
  };
  /* the eta input is free text, so it needs the text row path */
  const origRow = TM.row;

  TM.nodes.T1 = {
    html: () => TM.page('<div id="t1Banner"></div>' + TM.card('sec-fire', 'balance', 'The fire', 'fixed hardware, the two settings you give, everything else solved', '<div id="t1Fire"></div>') + TM.card('sec-checks', 'limit-defs', 'Limit checks', 'each against its held limit with the source', '<div id="t1Checks"></div>', '') + TM.card('sec-hand', 'handcalc', 'Hand check', 'each headline number recomputed from other result fields', '<div id="t1Hand"></div>') + TM.card('sec-swap', 'nozzle-swap', 'Nozzle swap', 'a different divergent part on the same chamber', '<div id="t1SwapIn"></div><div id="t1Swap"></div>'),
      '<div class="panelbox" id="sec-set"><div id="t1In"></div><div class="act" style="padding:6px 0"><button class="bt sm def" id="t1Run">Predict fire</button><span class="hint" id="t1Msg"></span></div></div><div class="panelbox"><div id="t1Pb"></div></div>'),
    after() { this.fillIn(); this.fillSwap(); },
    run() { this.go(); },
    fillIn() { const b = q('#t1In'); if (!b) return; TM.specs = Object.assign({}, TM.specs); b.innerHTML = TM.tbl('Operating conditions', rows1()); },
    go() {
      const m = q('#t1Msg'); let st; try { st = TM.setting(); } catch (e) { if (m) m.textContent = e.message; C.log('Predict fire: ' + e.message, 'e'); return; } if (m) m.textContent = '';
      TM.lastP = { setting: st }; TM.run('t1fire', 'fire', { setting: st }, 'Predict fire'); this.update(); C.log('The job "Predict fire" has been submitted for analysis.');
    },
    update() {
      const t = TM.lastP ? TM.get('t1fire', TM.lastP) : null, bn = q('#t1Banner'); if (!q('#t1Fire')) return;
      bn.innerHTML = TM.taskBanner(t, 'Press Predict fire. About 15 s on the first run.');
      const d = t && t.d; if (!d) { q('#t1Fire').innerHTML = t && t.busy ? '' : '<div class="empty">' + (t && t.err ? H(t.err) : t && t.superseded ? 'Cancelled.' : 'No prediction yet.') + '</div>'; q('#t1Checks').innerHTML = ''; q('#t1Hand').innerHTML = ''; this.swapUpdate(); return; }
      const [gs, word] = TM.status(d.status), pf = d.performance || {}, fd = d.feed || {}, th = d.thermal || {}, co = d.coolant || {}, pv = d.provenance || {};
      const eta = isNum(pf.eta_cstar) ? fmt(pf.eta_cstar, 3) : '-';
      q('#t1Fire').innerHTML = '<div class="tm-verd">' + GL[gs] + '<b>' + word + '</b><span>' + H(d.infeasible || '') + '</span></div>' + (d.status === 'infeasible' ? '' :
        TM.ro('Performance', [[SY.pc, kd('P', pf.pc_bar * 1e5, 2), ku('P') + '(abs)', 'perf', 'solve'], [SY.of, fmt(pf.of, 3), '', 'perf', 'solve'], ['Thrust, sea level', fmt(pf.thrust, 0), 'N', 'perf', 'solve'], [SY.isp + ', sea level', fmt(pf.isp_sl, 1), 's', 'delivered', 'solve'], [SY.md + ' fuel', fmt(pf.mdot_fuel, 4), 'kg/s', 'perf', 'solve'], [SY.md + ' LOx', fmt(pf.mdot_ox, 4), 'kg/s', 'perf', 'solve'], [SY.cs + ' delivered', fmt(pf.cstar, 0), 'm/s', 'perf', 'solve']])
        + '<div class="hint">' + SY.isp + ' is the delivered value (' + H(pf.isp_basis || '') + ') at c* efficiency ' + eta + '. ' + H(pv.eta_cstar || '') + '. Ideal thrust at this point ' + C.forceT(pf.thrust_ideal_1d, 0) + '.</div>'
        + TM.ro('Stand pressures and wall', [['Fuel needed at the stand', kd('P', fd.p_fuel_gauge_bar * 1e5, 1), ku('P') + '(g)', 'feed', 'solve'], [C.oxName() + ' needed at the stand', kd('P', fd.p_ox_gauge_bar * 1e5, 1), ku('P') + '(g)', 'feed', 'solve'], ...[['fuel', 'fuel'], ['ox', 'LOx']].map(([s, n]) => { const left = ((fd.not_included || {})[s] || []).length; return ['Spare ' + n + ' pressure', kd('P', fd['p_' + s + '_margin'] || 0, 2), ku('P') + (left ? ' not checked' : ''), 'feed', left ? 'need' : 'solve']; }), ['Jacket ' + SY.dp, kd('P', fd.dp_jacket || 0, 2), ku('P'), 'feed', 'solve'], ['Peak hot wall', kd('T', TM.hotWall(d).v, 0), ku('T'), 'wall-limit', 'solve'], ['Coolant outlet', kd('T', co.T_out, 0), ku('T'), 'coolant-props', 'solve']])
        + '<div class="hint">Peak hot wall: ' + TM.hotWall(d).how + '. ' + H(co.state || '') + '. Burn available from the tanks ' + dg((d.propellant || {}).burn_available_s, 1) + ' s; fuel used ' + dg((d.propellant || {}).fuel_used_kg, 2) + ' kg, LOx ' + dg((d.propellant || {}).ox_used_kg, 2) + ' kg. Tank pressure drift during the burn is not modelled.</div>'
        + '<ul class="tm-flags">' + (d.flags || []).map(x => '<li>' + H(C.noteText(x)) + '</li>').join('') + '</ul>');
      const kk = c => (c.unit === 'K' ? 'T' : c.unit === 'Pa' ? 'P' : ''), fv = (c, v) => (v == null ? '-' : kk(c) ? kd(kk(c), v, 1) + ' ' + ku(kk(c)) : C.conv(c.unit) ? C.valueText(v, 3, c.unit) : fmt(v, dig(v)) + (c.unit && c.unit !== '-' ? ' ' + H(c.unit) : ''));
      q('#t1Checks').innerHTML = '<table class="q tm-chk"><tr class="gh"><th>Check</th><th style="text-align:right">Value</th><th style="text-align:right">Limit</th><th>State</th></tr>' + (d.checks || []).map(c => { const g = c.status === 'ok' ? 'pass' : c.status === 'caution' ? 'warn' : c.status === 'fail' ? 'fail' : c.status === 'not checked' ? 'need' : /chug|Reynolds/i.test(c.name) ? 'warn' : 'idle', open = /chug|Reynolds/i.test(c.name) && c.status !== 'ok' && c.status !== 'fail', w = { ok: 'Within', caution: 'Close', fail: 'Over', 'not checked': 'Not checked', unvalidated: c.limit == null ? 'No limit held' : 'Unvalidated', 'n/a': 'Not checked' }[c.status] || c.status || ''; return '<tr><td class="sy">' + C.limitLink(c.name) + '<span class="tm-src"><br>' + H(C.noteText(open ? c.note || c.source : c.source)) + '</span></td><td class="v"><b>' + fv(c, c.value) + '</b></td><td class="v"><b>' + fv(c, c.limit) + '</b></td><td class="tm-st">' + GL[g] + '<span>' + w + '</span></td></tr>'; }).join('') + '</table>';
      /* pressure budget */
      const bars = [{ n: 'Delivery needed', v: fd.p_fuel_required / 1e5, c: '--s1' }, { n: 'Lines', v: (fd.dp_lines_fuel || 0) / 1e5, c: '--axis' }, { n: ((fd.not_included || {}).fuel || []).length ? 'Fittings, turns: part missing' : 'Fittings, turns', v: (fd.dp_path_fuel || 0) / 1e5, c: '--s6' }, { n: 'Jacket ' + SY.dp.replace(/<[^>]+>/g, 'Δp'), v: (fd.dp_jacket || 0) / 1e5, c: '--s2' }, { n: 'Injector Δp', v: (d.injector || {}).dp_fuel / 1e5, c: '--s5' }, { n: 'Chamber p_c', v: pf.pc / 1e5, c: '--s7' }];
      const pb = q('#t1Pb'); if (pb) { pb.innerHTML = '<table class="q"><tr class="gh"><th colspan="3">Fuel pressure budget</th></tr></table><div id="t1Bars"></div>'; C.bars(q('#t1Bars'), bars.map(b => ({ n: b.n, v: Math.abs(b.v), max: (fd.p_fuel_limit || fd.p_fuel_required) / 1e5 * 1.02, c: b.c, text: kd('P', b.v * 1e5, 1) + ' ' + ku('P') }))); }
      /* hand check */
      const hc = [], add = (lab, sim, hand, u, dp) => u === 'bar(abs)' ? hc.push([lab, KIND.P.to(sim * 1e5), KIND.P.to(hand * 1e5), ku('P') + '(abs)', dp === 3 && ku('P') !== 'bar' ? 1 : dp]) : u === 'kg/s' ? hc.push([lab, KIND.M.to(sim), KIND.M.to(hand), ku('M'), dp]) : hc.push([lab, sim, hand, u, dp]);
      const At = pf.A_t_m2, mdot = pf.mdot_total;
      if (isNum(At) && isNum(pf.eta_cstar) && isNum(pf.cstar_ideal)) add('Total flow ' + SY.md + ' = ' + SY.pc + ' A<sub>t</sub> / (η c*<sub>ideal</sub>)', mdot, pf.pc * At / (pf.eta_cstar * pf.cstar_ideal), 'kg/s', 4);
      add(SY.isp + ' = F / (' + SY.md + ' g<sub>0</sub>)', pf.isp_sl, pf.thrust / (pf.mdot_total * G0), 's', 2);
      add('Fuel flow = ' + SY.md + ' / (1 + O/F)', pf.mdot_fuel, mdot / (1 + pf.of), 'kg/s', 4);
      if (isNum(fd.p_fuel_required)) add('Fuel pressure = ' + SY.pc + ' + Δp<sub>inj</sub> + Δp<sub>jacket</sub> + Δp<sub>fittings</sub> + Δp<sub>lines</sub>', fd.p_fuel_required / 1e5, (pf.pc + (d.injector || {}).dp_fuel + fd.dp_jacket + fd.dp_path_fuel + fd.dp_lines_fuel) / 1e5, 'bar(abs)', 3);
      if (isNum(fd.p_ox_required)) add(C.oxName() + ' pressure = ' + SY.pc + ' + Δp<sub>inj</sub> + fittings + lines', fd.p_ox_required / 1e5, (pf.pc + (d.injector || {}).dp_ox + fd.dp_path_ox + (fd.dp_lines_ox || 0)) / 1e5, 'bar(abs)', 3);
      q('#t1Hand').innerHTML = '<table class="q tm-chk"><tr class="gh"><th>Relation</th><th style="text-align:right">Simulation</th><th style="text-align:right">By hand</th><th>Difference</th></tr>' + hc.map(r => { const has = isNum(r[1]) && isNum(r[2]) && r[2] !== 0, dv = has ? (r[1] / r[2] - 1) * 100 : 0, ok = Math.abs(dv) < 0.5; return '<tr><td class="sy">' + wk('balance', r[0]) + '</td><td class="v"><b>' + fmt(r[1], r[4]) + '</b><u>' + r[3] + '</u></td><td class="v"><b>' + fmt(r[2], r[4]) + '</b><u>' + r[3] + '</u></td><td class="tm-st">' + (!has ? GL.need + '<span>Not checked</span>' : (ok ? GL.pass : GL.warn) + '<span>' + (dv >= 0 ? '+' : '') + fmt(dv, 2) + ' %</span>') + '</td></tr>'; }).join('') + '</table><div class="hint">Every relation uses numbers printed in the result above. A difference under 0.5 % means the simulation and the hand formula agree.</div>';
      this.swapUpdate();
    },
    /* nozzle swap */
    fillSwap() {
      const b = q('#t1SwapIn'); if (!b) return; const sw = TM.f.sw, ch = A.frozen.cfg.chamber || {};
      const rows = [{ id: 'sw.eps', lab: SY.eps, kind: '', get: () => sw.eps, set: v => { sw.eps = v; }, ph: sig(ch.eps || 0, 4), dp: 4, wk: 'nozzle-swap' }, { id: 'sw.div', lab: 'Nozzle shape', sel: [['parabola', 'Bell'], ['cone', 'Cone']], get: () => sw.div, set: v => { sw.div = v; }, after: () => TM.nodes.T1.fillSwap(), wk: 'delivered' }];
      if (sw.div === 'cone') rows.push({ id: 'sw.al', lab: 'Cone half angle', unit: '°', get: () => sw.alpha, set: v => { sw.alpha = v; }, wk: 'delivered' });
      else rows.push({ id: 'sw.tn', lab: 'Bell start angle', unit: '°', get: () => sw.tn, set: v => { sw.tn = v; }, wk: 'delivered' }, { id: 'sw.te', lab: 'Bell exit angle', unit: '°', get: () => sw.te, set: v => { sw.te = v; }, wk: 'delivered' }, { id: 'sw.lf', lab: 'Bell length', get: () => sw.lf, set: v => { sw.lf = v; }, wk: 'delivered' });
      b.innerHTML = TM.tbl('', rows) + '<div class="act"><button class="bt sm" id="t1SwRun">Evaluate swap</button><span class="hint" id="t1SwMsg">Uses the settings on the right. The chamber, injector and channels stay as frozen.</span></div>';
    },
    swapGo() {
      const sw = TM.f.sw, m = q('#t1SwMsg'); if (!(sw.eps > 1)) { m.textContent = 'Give an area ratio above 1.'; return; } let st; try { st = TM.setting(); } catch (e) { m.textContent = e.message; return; }
      const change = sw.div === 'cone' ? { eps: sw.eps, divergent: 'cone', alpha_deg: sw.alpha } : { eps: sw.eps, divergent: 'parabola', theta_n_deg: sw.tn, theta_e_deg: sw.te, l_frac: sw.lf };
      if (sw.div === 'parabola' && !(isNum(sw.tn) && isNum(sw.te) && isNum(sw.lf))) { m.textContent = 'A bell needs the start angle, exit angle and length.'; return; }
      TM.lastSw = { mode: 'swap', setting: st, change }; TM.run('t1swap', 'nozzle', TM.lastSw, 'Nozzle swap'); m.textContent = ''; this.swapUpdate();
    },
    swapUpdate() {
      const b = q('#t1Swap'); if (!b) return; const t = TM.lastSw ? TM.get('t1swap', TM.lastSw) : null; if (!t) { b.innerHTML = ''; return; }
      if (t.busy || t.err) { b.innerHTML = TM.taskBanner(t); return; } const d = t.d, e = d.existing.performance, s = d.swapped.performance, de = d.delta || {}, sep = d.separation || {};
      const row = (lab, a, b2, dl, u, dp) => '<tr><td class="sy">' + lab + '</td><td class="v"><b>' + fmt(a, dp) + '</b></td><td class="v"><b>' + fmt(b2, dp) + '</b></td><td class="v">' + (dl == null ? '' : (dl >= 0 ? '+' : '') + fmt(dl, dp)) + '<u>' + u + '</u></td></tr>';
      b.innerHTML = (t.old ? TM.taskBanner(t) : '') + '<table class="q"><tr class="gh"><th>' + H(d.label || '') + '</th><th style="text-align:right">Frozen</th><th style="text-align:right">Swapped</th><th style="text-align:right">Change</th></tr>'
        + row('Thrust, sea level', KIND.F.to(e.thrust), KIND.F.to(s.thrust), de.thrust == null ? null : KIND.F.to(de.thrust), ku('F'), 0) + row(SY.isp + ', sea level', e.isp_sl, s.isp_sl, de.isp_sl, 's', 1) + row('Fuel needed, gauge', KIND.P.to(d.existing.feed.p_fuel_gauge_bar * 1e5), KIND.P.to(d.swapped.feed.p_fuel_gauge_bar * 1e5), KIND.P.to(de.p_fuel_gauge_bar * 1e5), ku('P'), 1) + row('Peak hot wall, 1-D run', KIND.T.to(d.existing.thermal.T_wg_max), KIND.T.to(d.swapped.thermal.T_wg_max), d.swapped.thermal.T_wg_max - d.existing.thermal.T_wg_max, ku('T'), 0) + '</table>'
        + '<div class="hint">Nozzle ' + (sep.separated ? 'flow separates at sea level' : 'flows full at sea level') + ' (p<sub>e</sub>/p<sub>sep</sub> ' + dg(sep.pe_over_psep, 2) + '). Held from the frozen copy: ' + H((d.frozen || []).join('; ')) + '. ' + H(d.lam_note || '') + '</div>';
    }
  };
  document.addEventListener('click', e => { if (A.mode !== 'test' || A.node !== 'T1') return; if (e.target.closest('#t1Run')) TM.nodes.T1.go(); if (e.target.closest('#t1SwRun')) TM.nodes.T1.swapGo(); });

  /* ---------------- T2 Envelope ---------------- */
  const limName = r => (!r ? '' : /saturation|boiling|two-phase/.test(r) ? 'Boiling in the jacket' : /cannot pass|no steady/.test(r) ? 'Jacket cannot pass the flow' : String(r).replace(/^unsolved: /, ''));
  const COLS = { ok: '--tm-ok', caution: '--tm-warn', unvalidated: '--tm-open', fail: '--tm-bad', infeasible: '--tm-un' };
  const envRows = () => {
    const e = TM.env, S = (id, lab, k, o) => Object.assign({ id: 'e.' + id, lab, kind: k, get: () => e[id], set: v => { e[id] = v; }, opt: true, ph: 'auto' }, o || {});
    return [{ id: 'e.axis', lab: 'Map axis', sel: [['pc', 'Chamber pressure'], ['mdot', 'Total flow']], get: () => e.axis, set: v => { e.axis = v; }, wk: 'envelope' },
      S('pcLo', SY.pc + ' from', 'P', { wk: 'envelope', basis: 'abs' }), S('pcHi', SY.pc + ' to', 'P', { wk: 'envelope', basis: 'abs' }), S('ofLo', SY.of + ' from', '', { wk: 'envelope' }), S('ofHi', SY.of + ' to', '', { wk: 'envelope' }), S('burn', 'Burn time', '', { unit: 's', ph: 'none', wk: 'envelope' }),
      S('nPc', 'Grid, pressure nodes', '', { opt: false, ph: '', dp: 3, wk: 'envelope' }), S('nOf', 'Grid, O/F nodes', '', { opt: false, ph: '', dp: 3, wk: 'envelope' })];
  };
  const envParams = () => {
    const e = TM.env, p = { axis: e.axis, n_pc_nodes: Math.round(e.nPc), n_of_nodes: Math.round(e.nOf), n_pc: 50, n_of: 40 };
    p.pc_bar = [e.pcLo ? e.pcLo / 1e5 : null, e.pcHi ? e.pcHi / 1e5 : null]; p.of = [e.ofLo || null, e.ofHi || null]; if (e.burn) p.burn = e.burn;
    if (p.pc_bar[0] && p.pc_bar[1] && !(p.pc_bar[1] > p.pc_bar[0])) throw new Error('The upper pressure must be above the lower one.'); if (p.of[0] && p.of[1] && !(p.of[1] > p.of[0])) throw new Error('The upper O/F must be above the lower one.');
    if (!(p.n_pc_nodes >= 2 && p.n_pc_nodes <= 12 && p.n_of_nodes >= 2 && p.n_of_nodes <= 10)) throw new Error('Grid: 2 to 12 pressure nodes and 2 to 10 O/F nodes.');
    return p;
  };
  TM.nodes.T2 = {
    html: () => TM.page('<div id="t2Banner"></div>' + TM.card('sec-map', 'envelope', 'Allowed map', 'where the engine as built may be fired', '<div id="t2Map"></div><div class="tm-keys"><span class="key"><i class="tm-k ok"></i>Allowed</span><span class="key"><i class="tm-k warn"></i>Close to a limit</span><span class="key"><i class="tm-k open"></i>Not shown to be safe</span><span class="key"><i class="tm-k bad"></i>Over a limit</span><span class="key"><i class="tm-k un"></i>Cannot be solved</span><span class="key"><i class="tm-k pt"></i>Fire set in T1</span></div><div id="t2Hov" class="hint">Hover a cell for the limit that binds in it.</div>')
      + TM.card('sec-thr', 'throttle', 'Throttle', 'thrust along the map at the O/F nearest the design', '<div id="t2Thr"></div><div id="t2Hand"></div>') + TM.card('sec-lim', 'limit-defs', 'What limits the map', 'the first limit reached names each cell', '<div id="t2Lim"></div>'),
      '<div class="panelbox"><div id="t2In"></div><div class="act" style="padding:6px 0"><button class="bt sm def" id="t2Run">Draw the map</button><span class="hint" id="t2Msg"></span></div></div>'),
    after() { this.fillIn(); },
    fillIn() { const b = q('#t2In'); if (b) b.innerHTML = TM.tbl('Ranges', envRows()) + '<div class="hint">Blank ranges are set around the design point. The first map solves a coarse grid, which takes minutes, and is then kept on disk.</div>'; },
    run() { this.go(); },
    go() { const m = q('#t2Msg'); let p; try { p = envParams(); } catch (e) { m.textContent = e.message; return; } m.textContent = ''; TM.lastEnv = p; TM.run('t2env', 'envelope', p, 'Envelope'); this.update(); C.log('The job "Envelope" has been submitted for analysis.'); },
    update() {
      const t = TM.lastEnv ? TM.get('t2env', TM.lastEnv) : null; if (!q('#t2Map')) return; q('#t2Banner').innerHTML = TM.taskBanner(t, 'Press Draw the map.');
      const d = t && t.d; if (!d) { q('#t2Map').innerHTML = t && t.busy ? '' : '<div class="empty">No map yet.</div>'; q('#t2Thr').innerHTML = ''; q('#t2Lim').innerHTML = ''; q('#t2Hand').innerHTML = ''; return; }
      this.draw(d);
      const flat = d.status.flat(), nOk = flat.filter(s => s === 'ok').length, lim = {}; d.limiting.forEach((r, i) => r.forEach((n, j) => { if (d.status[i][j] !== 'ok' && n) lim[n] = (lim[n] || 0) + 1; }));
      q('#t2Lim').innerHTML = '<div class="hint">' + H(d.hardware) + '. ' + fmt(nOk / flat.length * 100, 0) + ' % of the map is within every limit. Grid ' + d.nodes[0] + ' by ' + d.nodes[1] + ' fires, ' + fmt(d.grid_seconds, 0) + ' s.</div>' + ((d.not_checked || []).length ? '<div class="banner">' + GL.need + '<span>Part of this map is not checked</span></div><ul class="tm-flags">' + d.not_checked.map(x => '<li>' + H(C.unitText(x)) + '</li>').join('') + '</ul>' : '') + '<table class="q"><tr class="gh"><th>First limit reached</th><th style="text-align:right">Cells</th><th>Source</th></tr>' + Object.entries(lim).sort((a, b) => b[1] - a[1]).map(([n, c]) => '<tr><td class="sy">' + H(limName(n)) + '</td><td class="v"><b>' + c + '</b></td><td class="tm-src">' + H(d.sources[n] || '') + '</td></tr>').join('') + '</table>' + (d.node_unsolved ? '<div class="hint">' + d.node_unsolved + ' grid fires could not be solved: ' + H(d.node_reasons.map(limName).join('; ')) + '.</div>' : '') + (d.notes || []).map(n => '<div class="banner stl">' + GL.warn + '<span>' + H(n) + '</span></div>').join('');
      /* throttle: thrust against the x axis at the O/F nearest the design */
      const of0 = (A.frozen.cfg.operating || {}).of, th = d.fields && d.fields.thrust; let j0 = 0; d.of.forEach((v, j) => { if (Math.abs(v - of0) < Math.abs(d.of[j0] - of0)) j0 = j; });
      if (th) { const xs = [], ys = []; d.x.forEach((x, i) => { if (th[i][j0] != null) { xs.push(x); ys.push(th[i][j0]); } });
        if (xs.length > 1) { const kk = d.axis === 'pc' ? 'P' : 'M', xc = xs.map(v => (d.axis === 'pc' ? KIND.P.to(v * 1e5) : KIND.M.to(v))); C.chart(q('#t2Thr'), { h: 150, series: [{ n: 'Thrust', c: '--s2', x: xc, y: ys }], unit: 'N', xlab: (d.axis === 'pc' ? 'Chamber pressure, ' + ku('P') + '(abs)' : 'Total flow, ' + ku('M')) + ', O/F ' + fmt(d.of[j0], 2), dec: 0, right: 60, tipTitle: x => fmt(x, 1) });
          const f1 = taskOf('t1fire'), pts = [0, Math.floor((xs.length - 1) / 2), xs.length - 1];
          if (d.axis === 'pc' && f1 && f1.performance) { const ref = f1.performance; q('#t2Hand').innerHTML = '<table class="q tm-chk"><tr class="gh"><th>By hand: F scales with ' + SY.pc + ' at fixed O/F and ε</th><th style="text-align:right">Map</th><th style="text-align:right">Scaled from T1</th><th>Difference</th></tr>' + pts.map(i => { const hand = ref.thrust * xs[i] / ref.pc_bar, dv = (ys[i] / hand - 1) * 100; return '<tr><td class="sy">' + fmt(KIND.P.to(xs[i] * 1e5), 1) + ' ' + ku('P') + '(abs)</td><td class="v"><b>' + kd('F', ys[i], 0) + '</b><u>' + ku('F') + '</u></td><td class="v"><b>' + kd('F', hand, 0) + '</b><u>' + ku('F') + '</u></td><td class="tm-st">' + (Math.abs(dv) < 8 ? GL.pass : GL.warn) + '<span>' + (dv >= 0 ? '+' : '') + fmt(dv, 1) + ' %</span></td></tr>'; }).join('') + '</table><div class="hint">C<sub>F</sub> and the nozzle losses change with ' + SY.pc + ' and O/F, so a few percent of difference is expected. The scale reference is the T1 prediction' + (ref.of && Math.abs(ref.of - d.of[j0]) > 0.05 ? ' (at O/F ' + fmt(ref.of, 2) + ', the map row is at ' + fmt(d.of[j0], 2) + ')' : '') + '.</div>'; } else q('#t2Hand').innerHTML = ''; }
        else { q('#t2Thr').innerHTML = '<div class="empty">No solved cell on this row.</div>'; q('#t2Hand').innerHTML = ''; } }
    },
    draw(d) {
      const host = q('#t2Map'), W = host.clientWidth; if (W < 120) return; const h = 300, ml = 58, mb = 36, mt = 8, mr = 10, nx = d.x.length, ny = d.of.length, X0 = d.x[0], X1 = d.x[nx - 1], Y0 = d.of[0], Y1 = d.of[ny - 1];
      const xs = v => (d.axis === 'pc' ? KIND.P.to(v * 1e5) : KIND.M.to(v)), px = i => ml + (xs(d.x[i]) - xs(X0)) / ((xs(X1) - xs(X0)) || 1) * (W - ml - mr), py = j => mt + (1 - (d.of[j] - Y0) / ((Y1 - Y0) || 1)) * (h - mt - mb);
      const ink2 = C.cv('--ink2'), s = []; const cw = i => { const a = i ? (px(i) + px(i - 1)) / 2 : px(i), b = i < nx - 1 ? (px(i) + px(i + 1)) / 2 : px(i); return [a, b]; }, ch = j => { const a = j ? (py(j) + py(j - 1)) / 2 : py(j), b = j < ny - 1 ? (py(j) + py(j + 1)) / 2 : py(j); return [b, a]; };
      for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) { const [x0, x1] = cw(i), [y0, y1] = ch(j); s.push('<rect x="' + x0.toFixed(1) + '" y="' + y0.toFixed(1) + '" width="' + (x1 - x0 + 0.6).toFixed(1) + '" height="' + (y1 - y0 + 0.6).toFixed(1) + '" fill="' + C.cv(COLS[d.status[i][j]] || '--tm-un') + '"/>'); }
      for (const t of niceTicks(xs(X0), xs(X1), 8)) { const x = ml + (t - xs(X0)) / ((xs(X1) - xs(X0)) || 1) * (W - ml - mr); s.push('<text x="' + x + '" y="' + (h - mb + 14) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + fmt(t, dig(t)) + '</text>'); }
      for (const t of niceTicks(Y0, Y1, 6)) s.push('<text x="' + (ml - 8) + '" y="' + (mt + (1 - (t - Y0) / ((Y1 - Y0) || 1)) * (h - mt - mb) + 4) + '" text-anchor="end" class="tick" fill="' + ink2 + '">' + fmt(t, 2) + '</text>');
      s.push('<text x="' + ((W + ml) / 2) + '" y="' + (h - 4) + '" text-anchor="middle" class="unit" fill="' + ink2 + '">' + (d.axis === 'pc' ? 'Chamber pressure, ' + ku('P') + '(abs)' : 'Total flow, ' + ku('M')) + '</text><text x="12" y="' + (h / 2) + '" text-anchor="middle" class="unit" fill="' + ink2 + '" transform="rotate(-90 12 ' + (h / 2) + ')">O/F</text>');
      const f = TM.f, pt = TM.setting_safe(); if (pt && d.axis === 'pc' && pt.pc && pt.pc / 1e5 >= X0 && pt.pc / 1e5 <= X1 && pt.of >= Y0 && pt.of <= Y1) { const x = ml + (KIND.P.to(pt.pc) - xs(X0)) / ((xs(X1) - xs(X0)) || 1) * (W - ml - mr), y = mt + (1 - (pt.of - Y0) / ((Y1 - Y0) || 1)) * (h - mt - mb); s.push('<circle cx="' + x + '" cy="' + y + '" r="5.5" fill="#fff" stroke="#111" stroke-width="2"/>'); }
      host.innerHTML = '<svg width="' + W + '" height="' + h + '" class="tm-map">' + s.join('') + '<rect class="tm-hit" x="' + ml + '" y="' + mt + '" width="' + (W - ml - mr) + '" height="' + (h - mt - mb) + '" fill="transparent"/></svg>';
      const hit = q('.tm-hit', host); hit.addEventListener('mousemove', ev => { const r = hit.getBoundingClientRect(), i = Math.max(0, Math.min(nx - 1, Math.round((ev.clientX - r.left) / r.width * (nx - 1)))), j = Math.max(0, Math.min(ny - 1, Math.round((1 - (ev.clientY - r.top) / r.height) * (ny - 1)))), st = d.status[i][j];
        q('#t2Hov').innerHTML = (d.axis === 'pc' ? SY.pc + ' ' + kv('P', d.x[i] * 1e5, 1) : 'Flow ' + kv('M', d.x[i], 3)) + ', O/F ' + fmt(d.of[j], 2) + ': <b>' + ({ ok: 'Allowed', caution: 'Close to a limit', unvalidated: 'Not shown to be safe', fail: 'Over a limit', infeasible: 'Cannot be solved' }[st]) + '</b>' + (st !== 'ok' ? ' by ' + H(limName(d.limiting[i][j])) : ''); });
    }
  };
  TM.setting_safe = () => { try { return TM.setting(); } catch (e) { return null; } };
  document.addEventListener('click', e => { if (A.mode === 'test' && A.node === 'T2' && e.target.closest('#t2Run')) TM.nodes.T2.go(); });
  const taskOf = TM.taskOf;
})(CAE);
