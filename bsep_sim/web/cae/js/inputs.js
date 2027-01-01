// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: inspector tables in the RPA style (symbol or short word, value, unit, state chip). The chip is the Fixed / Solve / Range / Target / Limit
   state of the quantity. The seven core quantities (thrust, throat, p_c, O/F, flow, area ratio, exit pressure) use the server's quantity states through
   engine.setQ; every other input is Fixed (a config value) or Limit / Solve (read from the results). Edits go through engine.edit, so the live
   recalculation (preview, then the full march), undo, redo and save all work as in the old app. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, CHIPW, A } = C;
  const CORE_K = { thrust: 'F', d_t: 'Lmm', pc: 'P', of: '', mdot: 'M', eps: '', pe: 'P' };
  const CORE_STATES = { thrust: ['fixed', 'solve', 'target'], d_t: ['fixed', 'solve', 'target'], mdot: ['solve', 'fixed', 'target'], pc: ['fixed', 'range', 'target', 'solve'], of: ['fixed', 'range', 'target', 'solve'], eps: ['fixed', 'range', 'solve'], pe: ['solve', 'fixed', 'target'] };
  const OPTS = { // rows per stage: k id, lab (html), wk (wikimap id), path | multi | core, kind (unit kind), st (allowed states), req (value is required)
    combustion: [
      { k: 'thrust', lab: 'Thrust', core: 'thrust', wk: 'perf' }, { k: 'pc', lab: 'Chamber pressure, ' + SY.pc, core: 'pc', wk: 'perf', basis: 'abs' }, { k: 'of', lab: 'Mixture ratio, ' + SY.of, core: 'of', wk: 'perf' },
      { k: 'eta', lab: 'c* efficiency', path: 'operating.eta_cstar', kind: '', dp: 4, wk: 'perf', hint: 'assumed' }, { k: 'fuel', lab: 'Fuel', path: 'operating.fuel', type: 'choice', req: 1, wk: 'prop-cards' }, { k: 'ox', lab: 'Oxidiser', path: 'operating.oxidizer', type: 'choice', req: 1, wk: 'prop-cards' },
      { k: 'fT', lab: 'Fuel inlet T', path: 'operating.fuel_T', kind: 'T', wk: 'perf', sub: v => (v > 330 && (engine.cfg.cooling || []).length ? 'as it leaves the cooling jacket for the injector' : '') },
      { k: 'fp', lab: 'Fuel enthalpy taken at', path: 'operating.fuel_p', type: 'choice', pick: () => fuelPChoices(), wk: 'fuel-pressure', hide: () => fuelPOff() },
      { k: 'fpv', lab: 'Enthalpy pressure', path: 'operating.fuel_p', kind: 'P', plain: 1, wk: 'fuel-pressure', basis: 'abs', hide: () => typeof cfgVal('operating.fuel_p') !== 'number' },
      { k: 'oT', lab: 'Oxidiser tank T', path: 'operating.ox_T', kind: 'T', wk: 'n2o-feed', hide: () => (engine.cfg.operating || {}).oxidizer !== 'N2O' },
      { k: 'dt', lab: 'Throat diameter, ' + SY.Dt, core: 'd_t', wk: 'discharge' }, { k: 'md', lab: 'Mass flow, ' + SY.md, core: 'mdot', wk: 'perf' }],
    nozzle: [
      { k: 'eps', lab: 'Area ratio, exit / throat, ' + SY.eps, core: 'eps', wk: 'delivered' }, { k: 'pe', lab: 'Exit pressure, ' + sub_('p', 'e'), core: 'pe', wk: 'separation', basis: 'abs' }, { k: 'ls', lab: 'Characteristic length, ' + SY.Ls, path: 'chamber.l_star', kind: 'Lm', wk: 'contour', hide: () => isFile() },
      { k: 'contr', lab: 'Contraction ratio', path: 'chamber.contraction', kind: '', wk: 'contour', hide: () => isFile() }, { k: 'pam', lab: 'Ambient pressure', path: 'operating.p_amb', kind: 'P', wk: 'separation', basis: 'abs', sub: v => (U.p === 'atm' || !isNum(v) ? '' : fmt(v / 101325, 3) + ' atm') },
      { k: 'div', lab: 'Nozzle shape', path: 'chamber.divergent', type: 'choice', wk: 'moc', hide: () => isFile() }, { k: 'al', lab: 'Cone half-angle', path: 'chamber.alpha_deg', kind: '', unit: '°', wk: 'bell-angles', hide: () => isFile() || !isCone() },
      { k: 'tn', lab: 'Bell start angle', path: 'chamber.theta_n_deg', kind: '', unit: '°', wk: 'bell-angles', hide: () => isFile() || isTic() || isChart() || isCone() },
      { k: 'te', lab: 'Bell exit angle', path: 'chamber.theta_e_deg', kind: '', unit: '°', wk: 'bell-angles', hide: () => isFile() || isTic() || isChart() || isCone() },
      { k: 'tnc', lab: 'Bell start angle, chart', solved: 'moc', perf: 'bell_theta_n_deg', unit: '°', dp: 1, wk: 'bell-angles', hide: () => !isChart() }, { k: 'tec', lab: 'Bell exit angle, chart', solved: 'moc', perf: 'bell_theta_e_deg', unit: '°', dp: 1, wk: 'bell-angles', hide: () => !isChart() },
      { k: 'mta', lab: 'Throat arc angle', solved: 'moc', perf: 'moc_theta_arc_deg', unit: '°', dp: 2, wk: 'moc', hide: () => !isTic() }, { k: 'mld', lab: 'Divergence λ, MOC', solved: 'moc', perf: 'moc_lambda_div', unit: '', dp: 4, wk: 'moc', hide: () => !isTic() }, { k: 'mmd', lab: 'Design exit Mach', solved: 'moc', perf: 'moc_mach_design', unit: '', dp: 3, wk: 'moc', hide: () => !isTic() || isToc() }, { k: 'mte', lab: 'Exit wall angle', solved: 'moc', perf: 'moc_theta_exit_deg', unit: '°', dp: 2, wk: 'moc', hide: () => !isToc() }, { k: 'lf', lab: 'Bell length, 15° cone is 1', path: 'chamber.l_frac', kind: '', wk: 'delivered', hide: () => isFile() || isCone() },
      { k: 'tc', lab: 'Convergent angle', path: 'chamber.theta_conv_deg', kind: '', unit: '°', wk: 'contour', hide: () => isFile() }, { k: 'rcu', lab: 'Chamber arc radius / throat radius', path: 'chamber.r_cu_over_rt', kind: '', wk: 'contour', hide: () => isFile() },
      { k: 'dt', lab: 'Throat diameter, ' + SY.Dt, core: 'd_t', wk: 'discharge' }, { k: 'r1', lab: 'Upstream radius / throat radius', path: 'chamber.r1_over_rt', kind: '', wk: 'discharge', hide: () => isFile() }, { k: 'r2', lab: 'Downstream radius / throat radius', path: 'chamber.r2_over_rt', kind: '', wk: 'contour', hide: () => isFile() }],
    material: [
      { k: 'liner', lab: 'Liner', path: 'liner', type: 'choice', req: 1, wk: 'liner' }, { k: 'tc', lab: 'Tensile data', path: 'structures.tensile_condition', type: 'choice', wk: 'allowables', hide: () => !(engine.cfg.structures && engine.cfg.liner) },
      { k: 'mc', lab: 'Modulus data', path: 'structures.modulus_condition', type: 'choice', wk: 'allowables', hide: () => !(engine.cfg.structures && engine.cfg.liner) }, { k: 'ec', lab: 'Expansion data', path: 'structures.expansion_condition', type: 'choice', wk: 'allowables', hide: () => !(engine.cfg.structures && engine.cfg.liner) },
      { k: 'ra', lab: 'As-built Ra', path: 'cooling.0.ra', kind: 'Lum', wk: 'liner' }, { k: 'lim', lab: 'Hot-wall limit', limit: 'T_wg_max', kind: 'T', wk: 'wall-limit' }],
    cooling: [
      { k: 'cool', lab: 'Coolant', path: 'cooling.0.coolant', type: 'choice', req: 1, wk: 'coolant-props', only: coolantHere }, { k: 'tin', lab: 'Coolant inlet T', path: 'cooling.0.T_in', kind: 'T', wk: 'coolant-props' },
      { k: 'n', lab: 'Channels', path: 'cooling.0.n_channels', kind: '', int: 1, req: 1, wk: 'channels' }, { k: 'hx', lab: 'Helix', path: 'cooling.0.helix_deg', kind: '', unit: '°', wk: 'channels' },
      { k: 'wl', lab: 'Liner thickness', multi: ['cooling.0.wall.chamber', 'cooling.0.wall.throat', 'cooling.0.wall.exit'], kind: 'Lmm', dp: 3, wk: 'liner' }, { k: 'sil', lab: 'Silica layer', path: 'deposit.thickness', kind: 'Lum', opt: 1, ph: '0', wk: 'silica' },
      { k: 'ra', lab: 'Roughness Ra', path: 'cooling.0.ra', kind: 'Lum', wk: 'liner' }, { k: 'rk', lab: 'Measured as', path: 'cooling.0.ra_kind', type: 'choice', opt: 1, noVar: 1, wk: 'liner' }, { k: 'sc', lab: 'Gas-side scale', path: 'gas_side.scale', kind: '', wk: 'heat-load' },
      { k: 'lim', lab: 'Hot-wall limit', limit: 'T_wg_max', kind: 'T', wk: 'wall-limit' }, { k: 'dpj', lab: 'Jacket pressure drop', solved: 'jacket_dp', kind: 'P', wk: 'cooling-layout' }],
    structure: [
      { k: 'fires', lab: 'Fires required', path: 'structures.required_cycles', kind: '', int: 1, opt: 1, wk: 'three-fires' }, { k: 'sf', lab: 'Yield safety factor', path: 'structures.required_sf_yield', kind: '', opt: 1, wk: 'stress' },
      { k: 'co', lab: 'Closeout thickness', path: 'structures.closeout_thickness', kind: 'Lmm', dp: 3, wk: 'stress' }, { k: 'ts', lab: 'Start wall T', path: 'structures.T_start', kind: 'T', opt: 1, wk: 'stress' },
      { k: 'cond', lab: 'Tensile data', path: 'structures.tensile_condition', type: 'choice', wk: 'allowables' }],
    injector: [
      { k: 'n', lab: 'Elements', path: 'injector.n_elements', kind: '', int: 1, req: 1, wk: 'injector' }, { k: 'dpf', lab: 'Fuel injector ' + SY.dp + ' / ' + SY.pc, path: 'feed.dp_inj_over_pc_fuel', kind: '', dp: 3, wk: 'injector' },
      { k: 'dpo', lab: 'LOx injector ' + SY.dp + ' / ' + SY.pc, path: 'feed.dp_inj_over_pc_ox', kind: '', dp: 3, wk: 'injector' }, { k: 'tp', lab: 'LOx post wall', path: 'injector.t_post', kind: 'Lmm', dp: 3, wk: 'injector' }],
    feed: [
      { k: 'pf', lab: 'Fuel delivery', path: 'feed.p_fuel_delivery', kind: 'P', req: 1, wk: 'feed', basis: 'abs' }, { k: 'po', lab: 'LOx delivery', path: 'feed.p_ox_delivery', kind: 'P', req: 1, wk: 'feed', basis: 'abs' },
      { k: 'lf', lab: 'Fuel line ' + SY.dp, path: 'feed.dp_lines_fuel', kind: 'P', opt: 1, wk: 'feed' }, { k: 'lo', lab: 'LOx line ' + SY.dp, path: 'feed.dp_lines_ox', kind: 'P', opt: 1, wk: 'feed' },
      { k: 'of', lab: 'Fuel orifice ' + SY.dp, path: 'feed.dp_orifice_fuel', kind: 'P', opt: 1, wk: 'feed' }, { k: 'oo', lab: 'LOx orifice ' + SY.dp, path: 'feed.dp_orifice_ox', kind: 'P', opt: 1, wk: 'feed' },
      { k: 'mf', lab: 'Fuel flow limit', path: 'feed.mdot_fuel_max', kind: 'M', opt: 1, wk: 'feed' }, { k: 'mo', lab: 'LOx flow limit', path: 'feed.mdot_ox_max', kind: 'M', opt: 1, wk: 'feed' },
      { k: 'sp', lab: 'Spare fuel pressure', solved: 'fuel_p_margin', kind: 'P', wk: 'feed' }],
    igniter: [], vehicle: [], extension: [],
    make: [
      { k: 'dir', lab: 'Print direction', path: 'cooling.0.build', type: 'choice', wk: 'channels', acts: () => shaped() }, { k: 'ov', lab: 'Largest overhang from vertical, design', path: 'cooling.0.roof_overhang_deg', kind: 'Ov', opt: 1, seed: 60, wk: 'channels' },
      { k: 'fil', lab: 'Corner radius', path: 'cooling.0.corner_fillet', kind: 'Lmm', dp: 3, wk: 'channels' }]
  };
  /* the print direction moves a result only where the roof is shaped, or where the roughness comes from the print angle */
  function shaped() { const c = ((engine.cfg || {}).cooling || [])[0] || {}; return !!(c.roof_overhang_deg || c.roof_overhang_points || c.roof_gable_deg || c.roughness_orientation); }
  C.roofShaped = shaped;
  function sub_(a, b) { return a + '<sub>' + b + '</sub>'; }
  /* the oxidiser of the design by its name: N2O delivery on an N2O engine */
  ['injector', 'feed'].forEach(st => OPTS[st].forEach(r => { if (/^LOx (?!post)/.test(r.lab)) { const t = r.lab.slice(3); Object.defineProperty(r, 'lab', { get: () => C.oxName() + t, enumerable: true, configurable: true }); } }));
  C.ROWS = OPTS;

  const val = r => { if (r.get) return r.get(); if (r.core) return coreVal(r.core); if (r.path) return cfgVal(r.path); if (r.multi) return cfgVal(r.multi[1]); return undefined; };
  const coreVal = k => { const t = engine.s.t1; if (!t) return null; const qv = t.quantities && t.quantities.values; return qv && qv[k] != null ? qv[k] : engine.cur(k); };
  const qEff = k => {
    const st = engine.states, s = st[k]; if (s) return { state: s.state, spec: s };
    const cfg = engine.cfg, fam = SIZE_FAM.includes(k) ? SIZE_FAM : EPS_FAM.includes(k) ? EPS_FAM : null, explicit = Object.keys(st).length > 0;
    if (fam) { const pinnedOther = fam.some(o => o !== k && st[o] && ['fixed', 'target', 'range'].includes(st[o].state)); if (pinnedOther) return { state: 'solve' }; }
    const given = { thrust: cfg.chamber.thrust != null, d_t: cfg.chamber.r_t != null, pc: true, of: true, eps: true, mdot: false, pe: false }[k];
    return given ? { state: 'fixed', implicit: true } : { state: 'solve' };
  };
  C.qEff = qEff;
  const isMissing = r => { if (!r.req) return false; const v = val(r); return v == null || v === '' || (typeof v === 'number' && !isFinite(v)); };
  C.rowState = r => { if (r.stateFn) return r.stateFn(); const cv_ = C.varOf && C.varOf(r); if (cv_ && (cv_.state === 'range' || !r.core)) return cv_.state; if (r.core) return qEff(r.core).state; if (r.text) return r.prof ? 'fixed' : 'assumed'; if (isMissing(r)) return 'need'; if (r.limit) return 'limit'; if (r.solved) return 'solve'; return 'fixed'; };

  /* missing required inputs per stage, read by the state function */
  C.needs = () => {
    const out = {}; if (!engine.cfg) return out;
    for (const id in OPTS) { const miss = OPTS[id].filter(isMissing).map(r => String(r.lab).replace(/<[^>]+>/g, '').toLowerCase()); if (miss.length) out[id] = miss; }
    if (!engine.cfg.injector && !engine.cfg.orifice_injector) out.injector = ['an injector block'];
    if (!engine.cfg.feed) out.feed = ['feed pressures'];
    return out;
  };

  /* ---- display of one value ---- */
  const kindOf = r => (r.kind !== undefined ? r.kind : (r.path ? unitOfSchema(meta(r.path) || {}) : ''));
  const unitTxt = r => { const k = kindOf(r); return k ? ku(k) + (r.basis ? '(' + r.basis + ')' : '') : (r.unit || (r.path && (meta(r.path) || {}).display_unit) || ''); };
  const shown = (r, v) => { if (v == null || (typeof v === 'number' && !isFinite(v))) return ''; const k = kindOf(r); return typeof v === 'number' ? sig(k ? KIND[k].to(v) : v, r.dp || 5) : String(v); };
  const limitOf = r => { const t = engine.s.t1, l = t && t.limit_defs && t.limit_defs[r.limit]; return l || null; };
  const chamber = () => (engine.cfg || {}).chamber || {}, isToc = () => !chamber().contour_xr && chamber().divergent === 'toc', isTic = () => !chamber().contour_xr && (isToc() || chamber().divergent === 'tic');
  const isFile = () => !!chamber().contour_xr, isCone = () => chamber().divergent === 'cone';
  const isChart = () => { const c = chamber(); return !c.contour_xr && c.divergent === 'parabola' && c.theta_n_deg == null && c.theta_e_deg == null; };
  /* an engine is cooled with water or with what it burns */
  function coolantHere(c) { const o = engine.cfg.operating || {}; return c === 'WATER' || c === (o.fuel || 'IPA') || c === (o.oxidizer || 'LOX') || c === ((engine.cfg.cooling || [])[0] || {}).coolant; }
  /* the pressure of the fuel enthalpy: left to the program, ahead of the injector, or a pressure of your own that starts at the one ahead of the injector */
  const fuelPOff = () => cfgVal('operating.fuel_p') == null && ['RP1', 'USER'].includes(cfgVal('operating.fuel'));
  const fuelPChoices = () => { const v = cfgVal('operating.fuel_p'), f = (engine.cfg || {}).feed, own = typeof v === 'number' ? v : Math.round(cfgVal('operating.pc') * (1 + ((f || {}).dp_inj_over_pc_fuel || 0))); return [['', '1 atm or automatic'], ['injector', 'Ahead of the injector'], [String(own), 'Own pressure']]; };
  const solvedOf = r => { const t2 = engine.s.t2; return t2 && t2.summary ? t2.summary[r.solved] : null; };

  C.rangeChoices = r => C.choicesFor(r).filter(c => c[0] !== 'USER');
  C.choicesFor = r => {
    if (r.path === 'liner') return (A.materials || []).map(m => [m.name, C.matName(m.name)]);
    const own = r.choices && r.choices(); if (own) return own;
    const m = meta(r.path); const o = (engine.cfg && engine.cfg.operating) || {}, ch = ((m && m.choices) || []).filter(c => (!r.only || r.only(c)) && (c !== 'USER' || o[r.path === 'operating.fuel' ? 'user_fuel' : 'user_oxidizer']));      /* an own propellant only where the design holds its data */ return ch.map(c => [c, CHOICE_WORDS[c] || (c === 'USER' ? 'Own propellant' : '') || String(c).replace(/_/g, ' ')]);
  };

  const pl = r => String(r.lab == null ? '' : r.lab).replace(/<[^>]*>/g, '').replace(/&[a-z]+;/g, ' ').trim();
  const cell = r => cellValue(r) + ((C.varCell && C.varCell(r)) || '');
  function cellValue(r) {
    const stt = C.rowState(r), ds = 'style="max-width:150px"';
    if (r.html) return r.html(r);
    if (r.text) return '<b>' + H(r.text()) + '</b>';
    if (r.limit) { const l = limitOf(r), lv = l ? (l.max != null ? l.max : l.min) : null; const fl = !!(KIND[kindOf(r)] || {}).flip; return l && lv != null ? '<b>' + (l.min != null && l.max == null ? (fl ? 'up to ' : 'at least ') : l.max != null && l.min == null ? (fl ? 'at least ' : 'up to ') : '') + sig(KIND[kindOf(r)] ? KIND[kindOf(r)].to(lv) : lv, 4) + '</b><u>' + unitTxt(r) + '</u>' : '<b>no limit set</b>'; }
    if (r.perf) { const t1 = engine.s.t1, v = t1 && t1.perf ? t1.perf[r.perf] : null; return v == null ? '<b>-</b>' : '<b>' + fmt(v, r.dp || 2) + '</b><u>' + (r.unit || '') + '</u>'; }
    if (r.solved) { const v = solvedOf(r), low = r.solved === 'fuel_p_margin' && v >= 0 && ((engine.s.t2 || {}).summary || {}).fuel_p_not_included; return v == null ? '<b>-</b>' : '<b>' + kd(kindOf(r), v) + '</b><u>' + ku(kindOf(r)) + (low ? ' not checked' : '') + '</u>'; }
    if (r.core) {
      const k = r.core, e = qEff(k), sp = e.spec || {}, v = coreVal(k), kk = CORE_K[k], u = kk ? ku(kk) + (r.basis ? '(' + r.basis + ')' : '') : '';
      if (e.state === 'fixed' || e.state === 'target') return '<input data-core="' + k + '" data-k="' + kk + '" inputmode="decimal" autocomplete="off" aria-label="' + H(pl(r)) + '" value="' + (sp.value != null ? sig(kk ? KIND[kk].to(sp.value) : sp.value, 5) : (v != null ? sig(kk ? KIND[kk].to(v) : v, 5) : '')) + '"><u>' + u + '</u>';
      if (e.state === 'range') return '<b>' + (sp.min != null ? sig(kk ? KIND[kk].to(sp.min) : sp.min, 4) : '') + ' to ' + (sp.max != null ? sig(kk ? KIND[kk].to(sp.max) : sp.max, 4) : '') + '</b><u>' + u + '</u>';
      if (e.state === 'limit') return '<b>' + (sp.min != null ? sig(kk ? KIND[kk].to(sp.min) : sp.min, 4) : '') + ' to ' + (sp.max != null ? sig(kk ? KIND[kk].to(sp.max) : sp.max, 4) : '') + '</b><u>' + u + '</u>';
      return '<b data-corev="' + k + '">' + (v == null ? '-' : kd(kk, v, kk === '' ? 3 : undefined)) + '</b><u>' + u + '</u>';
    }
    if (r.pick) { const cur = val(r) == null ? '' : String(val(r)); return '<select data-p="' + r.path + '" aria-label="' + H(pl(r)) + '" ' + ds + '>' + r.pick().map(c => '<option value="' + H(c[0]) + '"' + (c[0] === cur ? ' selected' : '') + '>' + H(c[1]) + '</option>').join('') + '</select>'; }
    if (r.type === 'choice') {
      const cur = r.path === 'liner' ? engine.cfg.liner || null : val(r), ch = C.choicesFor(r);      /* no liner set: none is shown as picked */ if (!ch.length) return '<b>' + H(cur == null ? 'none' : String(cur).replace(/_/g, ' ')) + '</b>';
      return '<select data-p="' + r.path + '" aria-label="' + H(pl(r)) + '" ' + ds + '>' + (cur == null ? '<option value="" selected disabled>choose</option>' : '') + ch.map(c => '<option value="' + H(c[0]) + '"' + (c[0] === cur ? ' selected' : '') + '>' + H(c[1]) + '</option>').join('') + '</select>';
    }
    const v = val(r), k = kindOf(r), mt = r.path ? meta(r.path) || {} : {};
    if (r.get) return '<input data-rk="' + r.k + '" data-k="' + k + '" inputmode="decimal" autocomplete="off" aria-label="' + H(pl(r)) + '" value="' + H(shown(r, v)) + '"><u>' + unitTxt(r) + '</u>';
    if (r.multi) return '<input data-multi="' + r.multi.join(',') + '" data-k="' + k + '" inputmode="decimal" autocomplete="off" aria-label="' + H(pl(r)) + '" value="' + H(shown(r, v)) + '"><u>' + unitTxt(r) + '</u>';
    return '<input data-p="' + r.path + '" data-k="' + k + '" data-int="' + (r.int ? 1 : '') + '" data-opt="' + (mt.nullable || r.opt ? 1 : '') + '" inputmode="decimal" autocomplete="off" aria-label="' + H(pl(r)) + '" ' + (mt.nullable || r.opt ? 'placeholder="' + H(r.ph || 'not set') + '" ' : '') + 'value="' + H(shown(r, v)) + '"><u>' + H(unitTxt(r)) + '</u>';
  }
  C.rowHTML = (r, i) => {
    if (r.head) return '<tr class="gh sub"><th colspan="3">' + (r.wk ? C.wk(r.wk, r.head) : r.head) + '</th></tr>';
    if (r.hide && r.hide()) return '';
    const stt = C.rowState(r), canEdit = r.html || r.asLimit ? 0 : !r.limit && !r.solved ? 1 : (r.core || (C.rowAllowed && C.rowAllowed(r)) ? 1 : 0), cls = 's s-' + stt + (canEdit ? ' cl' : '');
    return '<tr' + (stt === 'need' ? ' class="rowbad"' : '') + ' data-r="' + r.k + '"><td class="sy">' + (r.wk ? C.wk(C.symOf(r.lab) || r.wk, r.lab) : r.lab) + '</td><td class="v">' + cell(r) + (r.sub && r.sub(val(r)) ? '<div class="hint" style="padding:0">' + r.sub(val(r)) + '</div>' : '') + '</td><td class="' + cls + '" data-chip="' + i + '"' + (canEdit ? ' tabindex="0" role="button"' : '') + ' aria-label="' + H(pl(r)) + ': ' + H(CHIPW[stt]) + '" title="' + (canEdit ? (stt === 'fixed' ? 'Fixed: a study leaves this value as it is. You can type another. Click to let a study change it' : 'Change how this input is treated') : r.html ? 'Off until switched on' : r.asLimit ? 'A requirement: it sets the pass line' : 'Not an input') + '">' + CHIPG[stt] + '<span>' + CHIPW[stt] + '</span></td></tr>';
  };
  C.inputsHTML = (stage, title) => {
    const rows = OPTS[stage] || []; if (!rows.length) return '';
    return '<table class="q" data-inp="' + stage + '">' + (title === '' ? '' : '<tr class="gh"><th colspan="3">' + (title || 'Inputs') + '</th></tr>') + rows.map((r, i) => C.rowHTML(r, i)).join('') + '</table>';
  };
  /* a number stays beside its unit. A note in place of the unit is longer and wraps, so the table keeps the width of its card */
  C.rTable = (title, rows) => '<table class="q">' + (title ? '<tr class="gh"><th colspan="3">' + title + '</th></tr>' : '') + rows.map(r => { const p = C.unitPair(r[1], r[2]); return [r[0], p[0], p[1], r[3], r[4]]; }).map(r => '<tr><td class="sy">' + (r[3] ? C.wk(r[3], r[0]) : r[0]) + '</td><td class="v' + (/^(calculating|not stated|none|n\/a|no data|held|missing|[-\u2212+]?[\d.,]+)$/.test(r[1]) && String(r[2] || '').length < 13 ? ' num1' : '') + '"><b>' + r[1] + '</b><u>' + (/^(none|-|n\/a|no data|held|missing)$/.test(String(r[1]).replace(/<[^>]+>/g, '')) ? '' : (r[2] || '')) + '</u></td><td class="s s-' + (r[4] || 'solve') + '">' + (r[4] === 'idle' ? '' : CHIPG[r[4] || 'solve'] + '<span>' + CHIPW[r[4] || 'solve'] + '</span>') + '</td></tr>').join('') + '</table>';

  /* ---- committing edits ---- */
  const no = el => el.classList.contains('bad') || !!el.dataset.why;      /* refused while it was typed on: the first digits of 90000 are a value, the whole is not */
  const debCore = debounce(el => {
    if (no(el)) return;
    const k = el.dataset.core, kd_ = el.dataset.k, v = num(el.value); if (!isNum(v) || v <= 0) { el.classList.add('bad'); return; } el.classList.remove('bad');
    engine.setCore(k, kd_ ? KIND[kd_].from(v) : v);
  }, 320);
  const debMulti = debounce(el => {
    if (no(el)) return;
    const v = num(el.value), kd_ = el.dataset.k; if (!isNum(v) || v <= 0) { el.classList.add('bad'); return; } el.classList.remove('bad'); const si = kd_ ? KIND[kd_].from(v) : v, ch = {};
    el.dataset.multi.split(',').forEach(p => { ch[p] = si; }); engine.edit(ch);
  }, 320);
  const rkRow = el => { const tr = el.closest('tr[data-r]'), t = el.closest('table.q[data-inp]'); return tr && t ? (OPTS[t.dataset.inp] || []).find(x => x.k === tr.dataset.r) : null; };
  const debRk = debounce(el => {
    if (no(el)) return;
    const v = num(el.value), kd_ = el.dataset.k, r = rkRow(el), blank = r && r.blank && el.value.trim() === ''; if (!r || (!blank && (!isNum(v) || (v <= 0 && !r.any)))) { if (r) el.classList.add('bad'); return; } el.classList.remove('bad');
    const patch = r.set(blank ? null : kd_ ? KIND[kd_].from(v) : v); if (!patch) { C.log('Not applied: ' + String(r.lab) + ' cannot be set from the values now held.', 'w'); return; } engine.edit(patch); C.afterEdit();
  }, 320);
  document.addEventListener('input', e => { const el = e.target; if (el.dataset && el.dataset.core) debCore(el); else if (el.dataset && el.dataset.multi) debMulti(el); else if (el.dataset && el.dataset.rk) debRk(el); });
  document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset && (e.target.dataset.core || e.target.dataset.multi || e.target.dataset.rk)) e.target.blur(); });

  /* New rows for a table. The row in use keeps its field, the focus and what is typed in it. The rows round it are drawn again, or the solved ones stay at the values of the design before */
  const redraw = (table, html) => {
    const a = document.activeElement, row = a && /^(INPUT|SELECT)$/.test(a.tagName) && table.contains(a) ? a.closest('tr') : null, tmp = document.createElement('table'); tmp.innerHTML = html;
    if (!row) { table.innerHTML = html; return; }
    const body = row.parentElement, rows = [...tmp.rows], i = rows.findIndex(t => t.dataset.r && t.dataset.r === row.dataset.r); if (i < 0) return;
    const say = row.nextElementSibling, keep = say && say.classList.contains('ferr') ? say : row, fresh = [...rows[i].querySelectorAll('input')].find(x => x.type === a.type && !/radio|checkbox/.test(x.type));
    if (fresh && a.value === a.defaultValue) a.value = a.defaultValue = fresh.value;      /* only entered, not typed in */
    [...row.cells].forEach((c, k) => { if (!c.contains(a) && rows[i].cells[k]) c.replaceWith(rows[i].cells[k]); });
    [...body.children].forEach(t => { if (t !== row && t !== keep) t.remove(); });
    row.before(...rows.slice(0, i)); keep.after(...rows.slice(i + 1));
  };
  C.fillInspector = stage => {
    const h = q('#inspector'); if (!h) return; const t = q('table.q[data-inp]', h), html = C.inputsHTML(stage, 'Inputs');
    if (!t || t.dataset.inp !== stage || h.children.length !== 1) { h.innerHTML = html; return; }
    const tmp = document.createElement('div'); tmp.innerHTML = html; redraw(t, tmp.firstElementChild ? tmp.firstElementChild.innerHTML : '');
  };
  C.refreshInputs = () => {
    qa('#content table.q[data-inp]').forEach(t => {
      const stage = t.dataset.inp, rows = OPTS[stage] || [];
      const h = C.inputsHTML(stage, q('th', t) ? q('th', t).innerHTML : '');
      const tmp = document.createElement('div'); tmp.innerHTML = h; const nt = tmp.firstElementChild; if (nt) redraw(t, nt.innerHTML);
    });
  };

  /* ---- state chip dialog (Value / State / Wiki) ---- */
  C.editRow = (stage, i, tab) => {
    const r = (OPTS[stage] || [])[i]; if (!r || r.head || r.html) return; let ti = tab || 0;
    if (r.prof) return C.profileDialog && C.profileDialog(r.prof);
    if (r.text) { C.log(String(r.lab).replace(/<[^>]+>/g, '') + ': ' + r.text() + '. Assumed value. There is no input for it yet.', 'w'); return; }
    if ((r.limit || r.solved) && !(C.rowAllowed && C.rowAllowed(r))) { C.log('This quantity is worked out from the others (' + String(r.lab).replace(/<[^>]+>/g, '') + ')', 'w'); return; }
    const nm = String(r.lab).replace(/<[^>]+>/g, ''), cur = C.rowState(r), allowed = r.core ? CORE_STATES[r.core] : ((C.rowAllowed && C.rowAllowed(r)) || ['fixed']);
    const kk = r.core ? CORE_K[r.core] : kindOf(r), u = kk ? ku(kk) : unitTxt(r);
    const e0 = r.core ? qEff(r.core) : { state: cur, spec: {} }, e = C.chipEff ? C.chipEff(r, e0) : e0, sp = e.spec || {}, v0 = val(r);
    const draw = () => {
      const body = ti === 0 ? '<div class="f"><label>' + nm + '</label><input type="text" id="dv" value="' + H(r.core ? (sp.value != null ? sig(kk ? KIND[kk].to(sp.value) : sp.value, 5) : (v0 != null ? sig(kk ? KIND[kk].to(v0) : v0, 5) : '')) : shown(r, v0)) + '"' + (r.type === 'choice' ? ' disabled' : '') + '><u>' + H(u) + '</u></div>' + (r.hint ? '<div class="note">' + H(r.hint) + '</div>' : '')
        : ti === 1 ? ['fixed', 'solve', 'range', 'target', 'limit'].map(s => { const ok = allowed.includes(s); return '<div class="rad"><input type="radio" name="st" value="' + s + '"' + (s === e.state ? ' checked' : '') + (ok ? '' : ' disabled') + '><span style="width:14px;color:#444">' + CHIPG[s] + '</span><span style="' + (ok ? '' : 'color:#999') + '">' + CHIPW[s] + '</span>' + ((C.chipExtra && C.chipExtra(r, s, sp, kk, u)) || (s === 'range' || s === 'limit' ? '<span style="margin-left:auto"><input type="text" data-mm="min" style="width:70px" value="' + (sp.min != null ? sig(kk ? KIND[kk].to(sp.min) : sp.min, 4) : '') + '"> to <input type="text" data-mm="max" style="width:70px" value="' + (sp.max != null ? sig(kk ? KIND[kk].to(sp.max) : sp.max, 4) : '') + '"> ' + H(u) + '</span>' : '')) + '</div>'; }).join('') + '<div class="note">' + (r.core ? 'Four degrees of freedom: p<sub>c</sub>, O/F, area ratio, engine size. Pinned values (Fixed, Target, Range) must number four.' : (C.chipNote ? C.chipNote(r) : 'Range, Target and Solve run from the Studies tab. Here the value is Fixed.')) + '</div>'
          : '<div class="f"><a style="cursor:pointer" data-wkgo="' + (r.wk || 'perf') + '">Open the wiki page for ' + H(nm) + '</a></div>' + (C.symOf(r.lab) ? '<div class="f"><a style="cursor:pointer" data-wkgo="' + C.symOf(r.lab) + '">Definition</a></div>' : '');
      return '<div class="name"><label>Name:</label><span class="nm">' + H(nm) + '</span></div><div class="dtabs"><button class="' + (ti === 0 ? 'on' : '') + '" data-i="0">Value</button><button class="' + (ti === 1 ? 'on' : '') + '" data-i="1">State</button><button class="' + (ti === 2 ? 'on' : '') + '" data-i="2">Wiki</button></div><div class="dbody">' + body + '</div>';
    };
    const m = C.dialog('Edit ' + nm, draw(), [['OK', 'ok', 1], ['Cancel', 'cancel']], {
      on: (k, root) => {
        if (k !== 'ok') return;
        const dv = q('#dv', root), picked = q('input[name=st]:checked', root), no = C.dialogError ? C.dialogError(r, root, kk) : '';
        { const old = q('.dlgerr', root); if (old) old.remove(); if (no) { q('.dbody', root).insertAdjacentHTML('beforeend', '<div class="dlgerr" role="alert">' + H(no) + '</div>'); return false; } }
        if (r.core) {
          const vtxt = dv ? dv.value : ''; let spec = null; const st = picked ? picked.value : e.state, cv_ = num(vtxt), si = isNum(cv_) ? (kk ? KIND[kk].from(cv_) : cv_) : (sp.value != null ? sp.value : coreVal(r.core));
          const mn = q('[data-mm=min]', root), mx = q('[data-mm=max]', root), lo = mn && num(mn.value), hi = mx && num(mx.value), cur_ = coreVal(r.core);
          if (C.commitVar && C.commitVar(r, st, root, kk)) return C.afterEdit();
          if (st === 'fixed') { return engine.setCore(r.core, si), C.afterEdit(); }
          if (st === 'solve') spec = { state: 'solve' }; else if (st === 'target') { const tv = q('[data-mm=value]', root), t = tv && tv.value !== tv.defaultValue ? num(tv.value) : NaN;      /* left as shown: the full value, not the rounded one */ spec = { state: 'target', value: isNum(t) ? (kk ? KIND[kk].from(t) : t) : si }; }
          else if (st === 'range') spec = { state: 'range', min: isNum(lo) ? (kk ? KIND[kk].from(lo) : lo) : cur_ * 0.8, max: isNum(hi) ? (kk ? KIND[kk].from(hi) : hi) : cur_ * 1.2, n: 15 };
          else spec = { state: 'limit', min: isNum(lo) ? (kk ? KIND[kk].from(lo) : lo) : undefined, max: isNum(hi) ? (kk ? KIND[kk].from(hi) : hi) : undefined };
          engine.setQ(r.core, spec); C.log(nm + ': ' + CHIPW[st]); C.afterEdit();
        } else if (C.commitVar && C.commitVar(r, picked ? picked.value : null, root, kk)) { C.afterEdit();
        } else if (dv && !dv.disabled) {
          const v = num(dv.value); if (!isNum(v)) { if (r.opt && dv.value.trim() === '') { engine.edit(r.path, null); C.afterEdit(); return; } dv.style.borderColor = 'var(--crit)'; return false; }
          const si = kk ? KIND[kk].from(v) : v; if (r.set) { const pt = r.set(si); if (!pt) { C.log('Not applied: ' + nm + ' cannot be set from the values now held.', 'w'); return; } engine.edit(pt); } else if (r.multi) { const ch = {}; r.multi.forEach(p => { ch[p] = si; }); engine.edit(ch); } else engine.edit(r.path, si); C.log('Edited ' + nm); C.afterEdit();
        } else C.afterEdit();      /* Fixed picked on the State page: the Range or Limit is gone, and the page has to show it */
      }
    });
    qa('.dtabs button', m).forEach(b => b.onclick = () => { ti = +b.dataset.i; q('.name', m).remove(); q('.dtabs', m).remove(); q('.dbody', m).remove(); q('header', m).insertAdjacentHTML('afterend', draw()); qa('.dtabs button', m).forEach(x => x.onclick = b.onclick); });
  };
  document.addEventListener('click', e => {
    const c = e.target.closest('[data-chip]'); if (c) { const t = c.closest('table.q[data-inp]'); if (t) C.editRow(t.dataset.inp, +c.dataset.chip, 1); }
  });
  document.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('td[data-chip][role=button]')) { e.preventDefault(); e.target.click(); } });
  C.rowKind = kindOf; C.rowUnit = unitTxt; C.rowVal = val;
  C.afterEdit = () => { C.noteChange(); };
})(CAE);
