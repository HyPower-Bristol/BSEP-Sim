// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE. Two parts.
   1. CAE_FIX: pure helpers with no DOM (tests/test_cae_fix.py runs them in node): the limit reasons behind every Fail and Check chip, the study patch,
      the Isp loss chain, plain wording for solver errors, input checks.
   2. The browser part: reasons into the state function, Isp waterfall, channel rows, input checks at the field, New engine dialog, console bar,
      whole-page scroll, keyboard and ARIA. Loads last, so it can wrap what the other files define. */
(function (root) {
  const FIX = root.CAE_FIX = {};
  const nf = (v, d) => (typeof v === 'number' && isFinite(v) ? v.toLocaleString('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d }) : 'n/a');
  FIX.nf = nf;

  /* what the datasheet page says when the design changed after its sheet was built: t is the task, marked old by C.task. Null while the sheet is of the design on screen */
  FIX.oldSheet = t => (t && t.d && t.old ? 'This sheet is old. The inputs have changed since it was built at ' + t.d.created + '. It shows the design as it was then, and so do its PDF and HTML. Build it again.' : null);

  /* ---------------- plain wording: no exception text in the UI ---------------- */
  /* what a goal of the optimiser is missing in this design, from the reason the server gives (optimise/metrics.py why_not) */
  FIX.goalNeeds = why => [[/mdot_fuel_max/, 'a fuel flow limit'], [/mdot_ox_max/, 'a LOx flow limit'], [/structures block/, 'a structures check with the built-in IN718 strength data'], [/losses block/, 'the nozzle losses'], [/cooling block/, 'a cooling jacket'],
    [/feed block/, 'feed pressures'], [/bell nozzle/, 'a bell nozzle'], [/flight/, 'a vehicle, which only a study file can give'], [/metric_params(?!.*flight)/, 'factors that only a study file can give']].filter(x => x[0].test(why)).map(x => x[1]).join(' and ') || String(why).replace(/\.$/, '');
  /* names of the program in the words of the pages */
  const NAMES = [[/\beta_c\*\^2/g, '(c* efficiency)²'], [/\beta_c(?:star\b|\*)/g, 'c* efficiency'], [/\bT_wg_max(?:_K)?\b/g, 'peak hot wall'], [/\bT_wc_max(?:_K)?\b/g, 'peak channel wall'], [/\bCf_amb\b/g, 'The thrust coefficient at ambient'], [/\bfuel_p_margin\b|\bpressure_margin_bar\b/g, 'spare fuel pressure'], [/\bjacket_dp(?:_bar)?\b/g, 'jacket pressure drop'], [/\bfeed\.path_fuel\b/g, 'the fuel line'], [/\bfeed\.path_ox\b/g, 'the oxidiser line'], [/\bcollector\.temperature\b/g, 'the coolant temperature in the ring']];
  FIX.names = s => NAMES.reduce((a, [k, w]) => a.replace(k, w), s);
  FIX.plain = msg => {
    let s = String(msg == null ? '' : msg).trim(); if (!s) return 'The calculation did not finish.';
    if (/Traceback|^\s*File "|\bat 0x[0-9a-f]+/m.test(s)) return 'The calculation failed for these inputs.';
    s = s.replace(/^(?:[A-Za-z_.]*(?:Error|Exception|Warning)|Math domain error)\s*:?\s*/, '');
    if (/math domain error/i.test(msg)) return 'These inputs are outside what the solver can calculate (a value of zero or below, or far above the held range).';
    if (/IPA table covers/i.test(s)) return s.replace(/^jacket cannot pass the flow with inlet <= Pc-req \+ 300 bar:\s*/i, 'Inlet pressure above the held IPA property table: ');
    { const g = /metric '(\w+)' is not available: (.+)/.exec(s); if (g) return 'This goal needs ' + FIX.goalNeeds(g[2]) + '.'; }
    if (/float division by zero|division by zero/i.test(s)) return 'A value of zero makes this calculation undefined.';
    if (/must have different signs/i.test(s)) return /jacket cannot pass the flow/i.test(s) ? 'The jacket cannot pass the flow at this inlet pressure with these channels. Widen the channels, raise the delivery pressure or lower the flow.' : 'The solver found no solution for these inputs.';
    if (/did not converge|no solution|brentq|root/i.test(s) && s.length < 160) return 'The solver found no solution for these inputs.';
    if (/^\W*$/.test(s)) return 'The calculation failed for these inputs.';
    s = FIX.names(s.replace(/\s+/g, ' '));
    return s.charAt(0).toUpperCase() + s.slice(1) + (/[.!?]$/.test(s) ? '' : '.');
  };

  /* why Solve to a target failed: the input under its label on the page, no Python names. bar: turns the Pa of a pressure into the unit on the screen */
  FIX.solveWhy = (msg, path, label, bar) => {
    let s = String(msg).replace(/^quantities: /i, '').replace(/\{'([\w.]+)': (?:np\.float64\()?([-+\d.e]+)\)?\}/g, '$1 = $2').replace(/\b[A-Za-z]*(?:Error|Exception): /g, '').split(path).join(label);
    if (bar) s = s.replace(/\b\d+(\.\d+)?e\+0\d\b/g, v => bar(+v)).split(label + ' = ').map((t, i) => (i ? t.replace(/^\d+(\.\d+)?(?![\d.]| ?bar)/, v => bar(+v)) : t)).join(label + ' = ');
    return s;
  };

  /* ---------------- input checks at the field ---------------- */
  /* core quantity and field ranges that stop a non-physical value before it is sent; SI after conversion */
  FIX.RANGE = { thrust: [10, 1e6, 'N'], pc: [2e5, 4e7, 'bar(abs)'], of: [0.3, 20, ''], eps: [1.5, 500, ''], d_t: [1e-3, 0.5, 'mm'], mdot: [1e-3, 500, 'kg/s'], pe: [1e3, 5e6, 'bar(abs)'] };
  FIX.checkNumber = (txt, o) => {
    o = o || {}; const raw = String(txt == null ? '' : txt).trim().replace(/,/g, '.').replace('−', '-');
    if (raw === '') return o.blankOk ? { ok: true, blank: true } : { ok: false, msg: 'Enter a number.' };
    if (!/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(raw)) return { ok: false, msg: 'Not a number.' };
    const v = parseFloat(raw); if (!isFinite(v)) return { ok: false, msg: 'Not a number.' };
    if (Math.abs(v) > 1e9) return { ok: false, msg: 'Too large to be a real value.' };
    if (o.int && !Number.isInteger(v)) return { ok: false, msg: 'A whole number is needed.' };
    if (o.positive && !(v > 0)) return { ok: false, msg: 'Above zero.' };
    if (o.lo != null && v < o.lo) return { ok: false, msg: o.lo === 0 ? 'Zero or above.' : 'At least ' + nf(o.lo, o.lo < 10 ? 2 : 0) + (o.unit ? ' ' + o.unit : '') + '.' };
    if (o.hi != null && v > o.hi) return { ok: false, msg: 'At most ' + nf(o.hi, o.hi < 10 ? 2 : 0) + (o.unit ? ' ' + o.unit : '') + '.' };
    return { ok: true, v };
  };

  /* ---------------- paths in a config ---------------- */
  const steps = p => String(p).split('.').map(s => (/^\d+$/.test(s) ? +s : s));
  FIX.getPath = (o, p) => { let c = o; for (const s of steps(p)) { if (c == null) return undefined; c = c[s]; } return c; };

  /* A study result writes only the keys the study varied (never the whole config: the study runs on a reduced copy with the
     structures, transient and injector blocks switched off, and the optimiser serialises fields the schema does not accept back). */
  FIX.studyPatch = (design, paths, extra) => {
    const patch = {}; (paths || []).forEach(p => { const v = FIX.getPath(design, p); if (v !== undefined) patch[p] = v; }); Object.assign(patch, extra || {}); return patch;
  };
  /* the same patch with no change from the open design removed */
  FIX.changed = (cfg, patch) => { const out = {}; for (const p in patch) if (JSON.stringify(FIX.getPath(cfg, p)) !== JSON.stringify(patch[p])) out[p] = patch[p]; return out; };

  /* ---------------- Isp chain: ideal, c* efficiency, divergence, boundary layer, kinetics, delivered ---------------- */
  FIX.ispChain = (perf, dl) => {
    if (!perf) return null; const eta = perf.eta_cstar, ideal = perf.isp_sl / (eta || 1), items = [{ l: 'Ideal, CEA 1-D', v: ideal, t: 'total' }];
    if (eta && eta < 1) items.push({ l: 'c* efficiency ' + nf(eta, 2), v: perf.isp_sl - ideal });
    items.push({ l: '1-D at c* efficiency', v: perf.isp_sl, t: 'sub' });
    const hasDiv = typeof perf.isp_sl_div === 'number'; if (hasDiv) items.push({ l: 'Nozzle divergence', v: perf.isp_sl_div - perf.isp_sl });
    const full = !!(dl && typeof dl.isp_sl_delivered === 'number');
    if (full) { if (typeof dl.d_isp_bl === 'number') items.push({ l: 'Boundary layer', v: -Math.abs(dl.d_isp_bl) }); if (typeof dl.d_isp_kin === 'number') items.push({ l: 'Reaction rates', v: -Math.abs(dl.d_isp_kin) }); }
    const fin = full ? dl.isp_sl_delivered : hasDiv ? perf.isp_sl_div : perf.isp_sl;
    items.push({ l: full ? 'Delivered' : (hasDiv ? 'Divergence loss only' : '1-D only'), v: fin, t: 'total', partial: !full });
    return { items, delivered: full ? dl.isp_sl_delivered : null, partial: fin, full, ideal };
  };

  /* ---------------- reasons: every Fail and Check says which limit, value against limit ---------------- */
  const SHORT = { rib_tip_min: 'Rib at the roof tip', rib_min: 'Rib', liner_min: 'Liner', channel_min: 'Channel', roof_min: 'Overhang', l_star: 'L*' };
  /* a number with its unit. The app replaces these with the units on the screen. */
  Object.assign(FIX, { T: v => nf(v, 0) + ' K', mm: (v, dp) => nf(v, dp) + ' mm', bar: (v, dp) => nf(v, dp) + ' bar' });
  const limStage = n => (n === 'l_star' ? 'nozzle' : /^T_wg|^fuel_p/.test(n) ? 'cooling' : 'make');
  const limText = (l, printLimit) => {
    if (l.name === 'roof_min') l = Object.assign({}, l, { value: 90 - l.value, max: typeof l.min === 'number' ? 90 - l.min : null, min: typeof l.max === 'number' ? 90 - l.max : null });      // held from horizontal, shown from vertical
    const mm = l.unit === 'm' && l.name !== 'l_star', k = mm ? 1000 : 1, u = mm ? 'mm' : l.unit === 'deg' ? '°' : l.unit || '', dp = mm ? 2 : l.unit === 'deg' ? 0 : l.name === 'l_star' ? 3 : 2;
    const below = typeof l.min === 'number' && l.value < l.min; const lim = below ? l.min : l.max;
    const lim0 = below ? l.min : l.max; while (dp < 6 && nf(l.value * k, dp) === nf(lim0 * k, dp)) dp++;   // a failing value must not print equal to its limit
    const val = v => (mm ? FIX.mm(v * k, dp) : nf(v * k, dp) + ' ' + u);
    return (SHORT[l.name] || l.label || l.name) + ' ' + val(l.value) + ' ' + (below ? '<' : '>') + ' ' + val(lim) + (printLimit ? ' print limit' : ' limit') + (l.name === 'roof_min' ? ', from vertical' : '');
  };
  /* the note over an open result page: why the design on screen has no result, else ''. t1, t2: the first results and the cooling march belong to it */
  FIX.refusal = m => {
    if (m.blocked) return 'The design is not valid: ' + (m.invalid || 'these values do not fit together') + '. The results are those of the last good design.';
    if (!m.error || (m.t1 && m.t2)) return '';
    return (m.t1 ? 'The cooling march has no result: ' : 'The design cannot be worked out: ') + FIX.plain(m.error) + (m.t1 ? ' The cooling figures are those of the last good design.' : ' The results are those of the last good design.');
  };
  FIX.reasons = m => {
    const out = {}, add = (stage, st, text) => { const a = out[stage] = out[stage] || []; if (!a.some(x => x.text === text)) a.push({ st, text }); };
    if (m.refused) m = Object.assign({}, m, { t2: null, stress: null, surv: null, tf: null });      // the march has no answer: what stands is of the design before
    const t1 = m.t1, t2 = m.t2; ((t2 && t2.print_3d) || []).forEach(r => { if (r.ok === false) { const tx = (r.unit === 'deg' ? 'Overhang ' + fmt(90 - r.value, 1) + '\u00b0 > ' + fmt(90 - r.limit, 1) + '\u00b0 from vertical' : r.label + ' ' + fmt(r.value, 2) + ' ' + r.unit + ' < ' + fmt(r.limit, 2) + ' ' + r.unit) + ' on the 3-D channel'; add('make', 'fail', tx); add('cooling', 'fail', tx); } });
    /* one width that does not fit is refused at many stations: the first of each side of the throat stands for them */
    const wide = l => { const got = {}; return l.filter(s => { const g = /exceeds the pitch.* at x = ([-\d.e+]+) m/.exec(s && s.message ? s.message : s), k = g ? (+g[1] < 0 ? 'up' : 'down') : null; if (!k) return true; if (got[k]) return false; return got[k] = true; }); };
    if (t1) {
      (t1.limits || []).forEach(l => { if (l.ok === false) add(limStage(l.name), 'fail', limText(l, false)); });
      const pr = t1.circuits && t1.circuits[0] && t1.circuits[0].printability;
      if (pr) {
        (pr.checks || []).forEach(c => { if (c.ok === false) { const tx = limText(c, true); add('make', 'fail', tx); add('cooling', 'fail', tx); } });
        if (!(pr.checks || []).length) add('make', 'warn', 'Print NOT CHECKED: the design has no print limits');
        wide(pr.problems || []).forEach(s => { const tx = FIX.problem(s); add('make', 'fail', tx); add('cooling', 'fail', tx); });
      }
      wide((t1.flags || []).filter(s => /exceeds the pitch/.test(s))).forEach(s => { if (!(pr && (pr.problems || []).length)) { const tx = FIX.problem(s); add('make', 'fail', tx); add('cooling', 'fail', tx); } });
      (t1.flags || []).forEach(s => { const g = /^throat Cd ([\d.]+).*unvalidated/i.exec(s); if (g) add('combustion', 'warn', 'Throat Cd ' + g[1] + ' is not validated'); });
      if (t1.perf && t1.perf.separated) add('nozzle', 'fail', 'Flow separates: exit p / separation p ' + nf(t1.perf.pe_over_psep, 2) + ' < 1');
      ['fuel', 'ox'].forEach(k => {
        const f = t1.feed && t1.feed[k], nm = k === 'fuel' ? 'Fuel' : 'Oxidiser'; if (!f) return;
        if (f.mdot_ok === false) add('feed', 'fail', nm + ' flow ' + nf(f.mdot, 3) + ' kg/s > ' + nf(f.mdot_max, 3) + ' kg/s stand limit');
        if (k === 'ox' && typeof f.available_for_jacket === 'number' && f.available_for_jacket < 0 && !(t2 && t2.summary && typeof t2.summary.ox_p_margin === 'number')) add('feed', 'fail', 'Spare oxidiser pressure ' + FIX.bar(f.available_for_jacket / 1e5, 1) + ' < 0');
      });
      if (t1.within_limits === false) { const first = [].concat(...['nozzle', 'cooling', 'make', 'feed'].map(s => (out[s] || []).filter(x => x.st === 'fail'))); if (!first.length) add('combustion', 'fail', 'A limit is exceeded'); }
    }
    if (t2 && t2.summary) {
      const s = t2.summary, Tw = s.wall_judged_T_max != null ? s.wall_judged_T_max : s.T_wg_max, ld = (t1 && t1.limit_defs) || {}, tmax = ld.T_wg_max && ld.T_wg_max.max, tmelt = ld.T_wg_melt && ld.T_wg_melt.max;
      if (typeof tmax === 'number' && Tw > tmax) add('cooling', 'fail', 'Hot wall ' + FIX.T(Tw) + ' > ' + FIX.T(tmax) + ' limit');
      if (typeof tmelt === 'number' && Tw > tmelt) add('cooling', 'fail', 'Hot wall ' + FIX.T(Tw) + ' > ' + FIX.T(tmelt) + ' melting');
      /* limit and caution of bsep_sim.heat.boiling: the wall dries out at 1, and the formula scatters by 20 % */
      const chf = Math.min(...[s.chf_margin_min, s.boil_chf_margin_min].filter(v => typeof v === 'number'));
      if (chf < 1.2) { const dry = chf <= 1.000001; add('cooling', dry ? 'fail' : 'warn', 'Burnout margin ' + nf(chf, 2) + (dry ? ' < 1.00, the coolant dries out at the wall' : ' < 1.20, the scatter of its formula')); }
      if (typeof s.fuel_p_margin === 'number' && s.fuel_p_margin < 0) { const tx = 'Spare fuel pressure ' + FIX.bar(s.fuel_p_margin / 1e5, 1) + ' < 0'; add('cooling', 'fail', tx); add('feed', 'fail', tx); }
      if (typeof s.ox_p_margin === 'number' && s.ox_p_margin < 0) { const tx = 'Spare oxidiser pressure ' + FIX.bar(s.ox_p_margin / 1e5, 1) + ' < 0'; if ((t2.circuits || []).some(c => c.coolant === 'LOX')) add('cooling', 'fail', tx); add('feed', 'fail', tx); }
      /* a design with no hot-wall limit of its own is held to the strength data of its liner, as in the studies and the report */
      if (typeof tmax !== 'number') {
        const sl = (t1 && t1.study_limits) || {}, w = (sl.limits || []).find(x => x.kind === 'wall'), only = w && sl.melting && w.limit === sl.melting.limit;
        if (!w || only) add('cooling', 'warn', 'Hot wall NOT CHECKED: no strength limit is set or held for this liner' + (only ? ', only its melting point' : '')); else if (Tw > w.limit && !(Tw > tmelt)) add('cooling', 'fail', 'Hot wall ' + FIX.T(Tw) + ' > ' + FIX.T(w.limit) + ', ' + w.source);
      }
    }
    /* pressure parts: the check list decides. Every FAIL is named in one row, and it comes first so that it is never cut from the list */
    const sv = m.surv, ck = sv && sv.checklist;
    if (ck) {
      const low = t => t.charAt(0).toLowerCase() + t.slice(1), bad = ck.rows.filter(r => r.status === 'FAIL'), open = ck.rows.filter(r => r.status !== 'FAIL' && r.status !== 'PASS');
      if (bad.length) add('structure', 'fail', bad.map((r, i) => (i ? low(r.name) : r.name) + (typeof r.value === 'number' ? ' ' + nf(r.value, 2) : '') + (r.limit ? ' (' + r.limit + ')' : '')).join(', '));
      if (sv.assessed === false) add('structure', 'warn', 'Pressure parts NOT CHECKED: ' + sv.why);
      else if (open.length) add('structure', 'warn', open.length + ' pressure-part checks NOT CHECKED: ' + open.map(r => low(r.name)).join(', '));
    } else if (sv && sv.assessed) {                       /* a result without a check list: its margins can fail, never pass */
      [['Proof', sv.min_MS_proof], ['Burst', sv.min_MS_burst]].forEach(r => { if (typeof r[1] === 'number' && r[1] < 0) add('structure', 'fail', r[0] + ' margin ' + nf(r[1], 2) + ' < 0'); });
      if (!out.structure) add('structure', 'warn', 'Pressure parts NOT CHECKED: no check list in the result');
    } else if (m.stress && m.stress.summary) add('structure', 'warn', 'Pressure parts NOT CHECKED: no result of the survival checks yet');
    const sd = m.stress && m.stress.summary, cond = (m.stress && m.stress.conditions) || {};
    if (sd) {
      const req = cond.required_sf_yield; if (typeof sd.min_sf_yield === 'number') { if (req && sd.min_sf_yield < req) add('structure', 'fail', 'Yield factor ' + nf(sd.min_sf_yield, 2) + ' < ' + nf(req, 2) + ' required'); else if (sd.min_sf_yield < 1) add('structure', 'warn', 'Yield factor ' + nf(sd.min_sf_yield, 2) + ' < 1.00, the hot face yields ' + (sd.max_melan_hot <= 1 ? 'in the first fire, then stays elastic' : 'each fire')); }
      if (typeof sd.max_melan_hot === 'number' && sd.max_melan_hot > 1) add('structure', 'warn', 'Melan ratio ' + nf(sd.max_melan_hot, 2) + ' > 1.00 at the hot face');
      if (typeof sd.max_shakedown_ratio === 'number' && sd.max_shakedown_ratio > 1) add('structure', 'warn', 'Shakedown ratio ' + nf(sd.max_shakedown_ratio, 2) + ' > 1.00');
      const ft = m.stress.fatigue; if (ft && ft.status === 'FAIL' && !(ck && ck.rows.some(r => r.name === ft.name))) add('structure', 'fail', 'Life ' + nf(ft.value, 0) + ' fires (' + ft.limit + ')');
      if (sd.structures_beyond_data) add('structure', 'warn', 'Wall screen NOT CHECKED: a property is used beyond its data');
      if (sd.structures_ok === 0 || sd.structures_ok === false) add('structure', ...FIX.screenRow(m.stress.flags));
    }
    if (m.stab && m.stab.unconditionally_stable === false && typeof m.stab.gain_sum === 'number') add('injector', 'warn', 'Chug gain sum ' + nf(m.stab.gain_sum, 2) + ' > 1.00, stable only for some delays');
    const face = m.inj && m.inj.geometry; if (face && face.checks) {      // what cannot be built fails the stage, every check by name
      const bad = face.checks.filter(c => c.ok === false); if (bad.length) add('injector', 'fail', 'Injector cannot be built: ' + bad.map(c => c.name + ' ' + (c.unit === 'mm' ? FIX.mm(c.value, 2) : nf(c.value, 2)) + ', needs ' + (c.unit === 'mm' ? FIX.mm(c.limit, 2) : nf(c.limit, 2))).join('. '));
    }
    if (m.plate) m.plate.rows.filter(r => r.status === 'FAIL').forEach(r => add('injector', 'fail', r.name + ': margin ' + nf(r.value, 2) + ', needs 0'));
    if (m.injErr) add('injector', 'warn', 'Injector NOT CHECKED: ' + m.injErr);
    if (m.tf && m.tf.length) { const vs = m.tf.map(r => r.overall_asbuilt); if (vs.includes('no')) add('structure', 'fail', 'Three fires: fails as built'); else if (vs.includes('cannot say')) add('structure', 'warn', 'Three fires: cannot say as built'); }
    return out;
  };
  /* why the wall screen gave no result, in one line */
  FIX.noData = flags => { const g = /T = ([\d.]+) K outside the (?:table span|tabulated range) ([\d.]+)-([\d.]+) K/.exec((flags || []).find(x => /no allowable data|no data for/.test(x)) || ''); return g ? { T: +g[1], lo: +g[2], hi: +g[3] } : null; };
  FIX.noMetal = flags => /no data for (.+?) for liner ([^\s:]+)/.exec((flags || []).find(x => /^structures: no data for/i.test(x)) || '');
  /* [state, text]: a metal without strength data was not assessed, so it did not fail. A wall outside the tables of its metal still fails */
  FIX.screenRow = flags => (FIX.noMetal(flags) ? ['warn', 'Wall screen NOT CHECKED: ' + FIX.noScreen(flags)] : ['fail', 'The wall screen has no result: ' + FIX.noScreen(flags)]);
  FIX.noScreen = flags => {
    const no = FIX.noMetal(flags); if (no) return 'no data are held for the ' + no[1].split(', ').map(k => ({ E: 'modulus', nu: "Poisson's ratio", thermal_strain: 'thermal expansion', yield: 'yield strength', uts: 'ultimate strength' }[k] || k)).join(', ') + ' of ' + no[2].replace(/_/g, ' ');
    const f = (flags || []).find(x => /no allowable data|no data for/.test(x)) || '', g = FIX.noData(flags);
    return /no reduction of area/.test(f) ? 'the strength table holds no reduction of area, which the fatigue life needs' : g ? 'the strength tables run from ' + FIX.T(g.lo) + ' to ' + FIX.T(g.hi) + ', and the wall section is at ' + FIX.T(g.T) : 'the wall is outside the material tables';
  };
  /* what a start size of a jacket does not keep, after its wall temperature. T prints a temperature */
  FIX.jacketWhy = (d, T) => (d.limit_K && d.T_wg_max_K > d.limit_K ? ', over its limit of ' + T(d.limit_K) : '') + (d.burnout === 'FAIL' ? ', and the coolant dries out at the wall (' + d.burnout_text.replace(/:.*/, '') + ')' : '');
  FIX.problem = s => {
    s = String(s && s.message ? s.message : s).replace(/^Circuit \d+:\s*/, ''); let g = /channel width ([\d.e+-]+) m exceeds the pitch ([\d.e+-]+) m at x = [\d.e+-]+ m \(x = ([-\d.]+) mm\)/.exec(s);
    if (!g) { g = /channel width ([\d.e+-]+) m exceeds the pitch ([\d.e+-]+) m at x = ([-\d.e+]+) m/i.exec(s); if (g) g[3] = String(+g[3] * 1000); }
    if (g) return 'Channel width ' + FIX.mm(+g[1] * 1000, 2) + ' > ' + FIX.mm(+g[2] * 1000, 2) + ' pitch at x = ' + FIX.mm(+g[3], 1) + (+g[3] < -1 ? ', upstream of the throat' : +g[3] > 1 ? ', downstream of the throat' : '');
    return s.charAt(0).toUpperCase() + s.slice(1);
  };

  /* ---------------- channel dimension with an optional profile (Station3: chamber, throat, exit, or points [[x / r_t, value]]) ---------------- */
  FIX.station = {
    get(st, where) {
      if (!st) return undefined; const p = st.points; if (!p || !p.length) return st[where];
      if (where === 'chamber') return p[0][1]; if (where === 'exit') return p[p.length - 1][1];
      for (let i = 1; i < p.length; i++) if (p[i][0] >= 0) { const a = p[i - 1], b = p[i]; return a[0] === b[0] ? b[1] : a[1] + (b[1] - a[1]) * (0 - a[0]) / (b[0] - a[0]); } return p[p.length - 1][1];
    },
    /* new points with the plateau at `where` set to v: chamber = the run of equal values from the first point, exit = the run to the last, throat = the run around x = 0 */
    set(st, where, v) {
      const p = (st.points || []).map(a => a.slice()), n = p.length, eq = (a, b) => Math.abs(a - b) <= 1e-9 * Math.max(1e-12, Math.abs(a));
      let seed = where === 'chamber' ? 0 : where === 'exit' ? n - 1 : p.reduce((b, q, i) => (Math.abs(q[0]) < Math.abs(p[b][0]) ? i : b), 0);
      const base = p[seed][1], idx = [seed]; for (let i = seed - 1; i >= 0 && eq(p[i][1], base); i--) idx.push(i); for (let i = seed + 1; i < n && eq(p[i][1], base); i++) idx.push(i);
      idx.forEach(i => { p[i][1] = v; }); return p;
    }
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = FIX;
  if (typeof document === 'undefined' || typeof window === 'undefined' || !window.CAE) return;

  /* ===================================================================================================================== browser part */
  const C = window.CAE, { q, qa, H, A, GL, CHIPG, CHIPW } = C, ST = C.STATE, SS = C.STAGE;
  Object.assign(FIX, { T: v => C.T(v, 0), mm: C.mmT, bar: C.barT });

  /* ---------------- reasons into the state function ---------------- */
  C.surv_ = () => (C.taskData ? C.taskData('st-surv') : null);
  C.tfRows_ = () => { try { const t = C.fresh && C.fresh('tf', { case: (C.stx && C.stx.tfCase) || 'asis' }), d = C.taskData('st-tfc'); return (t && t.d && t.d.rows) || (d && d.found && d.rows) || null; } catch (e) { return null; } };
  C.reasons = () => { try { const sr = C.stress_(); return FIX.reasons({ refused: !!C.coolFail(), t1: engine.s.t1, t2: engine.s.t2, stress: sr, surv: C.surv_(), tf: C.tfRows_(), inj: C.taskData('injector'), plate: C.taskData('injplate'), injErr: (C.fresh('injector') || {}).err, stab: (() => { try { return C.taskData('stab'); } catch (e) { return null; } })() }); } catch (e) { console.error(e); return {}; } };
  C.validWhy = () => {
    const v = engine.s.valid; if (!v || v.ok) return ''; const e = (v.errors || [])[0]; if (!e) return '';
    let nm = e.path || ''; try { nm = (typeof labelOf === 'function' && labelOf(e.path)) || e.path; } catch (x) { /* label unknown */ }
    return (nm ? nm + ': ' : '') + (/unknown field/.test(e.message) ? 'not a field of this engine' : FIX.plain(e.message).replace(/\.$/, ''));
  };
  /* the server refused the cooling march (two-phase coolant, no solution): its reason replaces every "running" and "waiting" text */
  /* a message of the server without its long digits */
  C.shortMsg = t => { const m = String(t).replace(/^Cooling channels do not fit: (?=channel width)/, ''), p = FIX.problem(m); return (p !== m.charAt(0).toUpperCase() + m.slice(1) ? p : m).replace(/-?\d+\.\d{5,}(e[-+]?\d+)?/g, d => String(+(+d).toPrecision(4))); };
  const sm0 = C.serverMessage; C.serverMessage = () => { const m = sm0(); return m && C.shortMsg(m); };
  C.coolFail = () => { const er = engine.s.serverError; return er && !engine.ready2() && er.message ? C.shortMsg(er.message) : ''; };
  /* Enter in a field redraws the table it stands in: the keyboard stays in that field */
  document.addEventListener('keydown', e => {
    const t = e.target; if (e.key !== 'Enter' || t.tagName !== 'INPUT' || !t.closest('#page')) return; const ds = Object.entries(t.dataset).filter(([k]) => !['t', 'why', 'badv', 'was'].includes(k)), sel = t.id ? '#' + CSS.escape(t.id) : ds.length ? '#page input' + ds.map(([k, v]) => '[data-' + k.replace(/[A-Z]/g, c => '-' + c.toLowerCase()) + '="' + CSS.escape(v) + '"]').join('') : ''; if (!sel) return;
    const back = () => { const a = document.activeElement; if (a && a !== document.body) return; const n = q(sel); if (n && n.offsetParent) n.focus({ preventScroll: true }); }; [60, 400, 1200, 2500].forEach(ms => setTimeout(back, ms));
  });
  C.coolNone = () => !((engine.cfg || {}).cooling || []).length;
  C.coolBox = () => (C.coolFail() ? '<div class="empty">' + C.coolWait('') + '</div>' : C.waitBox('The cooling run is on its way'));
  C.coolWait = text => { if (C.coolNone()) return 'No cooling circuit.'; const m = C.coolFail(); return m ? 'No cooling result: ' + H(m) : text; };
  const cs0 = C.computeState;
  C.computeState = () => {
    const e = engine.s, p1 = engine.stale1(), p2 = engine.stale2();
    const pending = { combustion: p1, nozzle: p1, injector: p1, make: p1, cooling: p2 && e.t2 !== null && !!(engine.cfg.cooling || []).length, feed: p2 && e.t2 !== null };
    const running = { cooling: false, structure: !!(A.tk.stress && A.tk.stress.busy) };
    C.state = ST.computeState({ cfg: engine.cfg || {}, valid: e.valid, validWhy: C.validWhy(), states: engine.states, t1: e.t1, t2: e.t2, stress: C.stress_(), pending, running, ran: A.ran, sig: C.sigs(), edits: A.edits, frozen: A.frozen, materials: A.materials, needs: C.needs(), reasons: C.reasons(), own: C.ownRuns() });
    const cf = C.coolFail();
    if (cf) {
      for (const id of ['cooling', 'structure', 'feed', 'make']) { const x = C.state.stages[id]; if (x && !['need', 'coming', 'off'].includes(x.status)) Object.assign(x, { status: 'fail', word: 'Fail', why: 'No cooling result: ' + cf.split(':')[0], cause: null, base: 'fail' }); }
      C.state.stale = C.state.stale.filter(id => C.state.stages[id].status === 'stale'); C.state.count = C.state.stale.length;
    }
    if (A.failFor !== A.ran) { A.failFor = A.ran; A.failed = {}; A.failedBr = {}; }      /* another design has its own list */
    const own = C.ownRuns(), has = { structure: [C.surv_() && 'pressure', C.tfRows_() && 'fires'].filter(Boolean), injector: ['injector', 'injplate', 'stab'].filter(id => C.taskData(id)) };
    for (const id in own) has[id] = (has[id] || []).concat(own[id].filter(k => k.run && !k.run.busy).map(k => k.name));
    return ST.holdFails(C.state, A.failed, has);
  };

  /* the banner lists every limit that is exceeded, value against limit */
  const ban0 = C.banner;
  C.banner = () => {
    let h = ban0(); const st = C.state && C.state.stages[A.stage]; if (!st) return h;
    const k = C.nodeNow && C.nodeNow(), own = x => !k || C.aboutBranch(k.id, x), all = (st.reasons || []).filter(x => x.st === 'fail'), rs = all.filter(own), ws = (st.reasons || []).filter(x => x.st === 'warn' && own(x));
    const shut = C.gated(k ? k.id : A.stage); if (shut && !h.includes('No cooling result')) h = '<div class="banner bad">' + GL.fail + '<span>' + H(shut) + '</span></div>' + h;      /* the page of a refused design says so in place of its results */
    if (!shut && st.status === 'fail' && all.length && !rs.length && !C.noResult(k.id)) h = h.replace(/<div class="banner bad">[^]*?<\/span><\/div>/, '');      /* the page of a branch says what is about itself */
    if (!shut && st.status === 'fail' && rs.length) h = h.replace(/<div class="banner bad">[^]*?<\/span><\/div>/, '<div class="banner bad">' + GL.fail + '<span>' + rs.map(x => H(x.text)).join('<br>') + '</span></div>');
    if (['pass', 'warn'].includes(st.status) && ws.length) h += '<div class="banner">' + GL.warn + '<span>' + ws.map(x => H(x.text)).join('<br>') + '</span></div>';
    if (st.status === 'off' && !q('#sec-cstart') && ['cooling', 'structure', 'make'].includes(A.stage)) h += '<div class="banner stl">' + GL.off + '<span>Not cooled. This engine has no cooling circuit.</span></div>';
    if (!k || !/^(5\.6|9\.[2-9])/.test(k.id)) h += C.linerNote_(); return h;
  };

  /* ---------------- non-IN718 liner: note, own data names ---------------- */
  const isIN718 = n => /^IN718|718/.test(n || '');
  C.linerNote_ = () => {
    const L = engine.cfg && engine.cfg.liner; if (!L || isIN718(L) || !['material', 'cooling', 'structure', 'make'].includes(A.stage)) return '';
    return '<div class="banner">' + GL.warn + '<span>The held limits and printed-wall data are for IN718. ' + H(L.replace(/_/g, ' ')) + ' is a what-if. The closeout and shell are assumed to be the same material as the liner.</span></div>';
  };
  /* rows for the Data panel: the liner's own condition and source for yield, modulus and expansion */
  C.linerDataRows = () => {
    const L = engine.cfg && engine.cfg.liner, m = (A.materials || []).find(x => x.name === L); if (!m || isIN718(L)) return null;
    const pick = k => (m.props || []).find(p => p.prop === k), nm = (k, lab) => { const p = pick(k); return [lab, p ? '<span title="' + H(p.source || '') + '">' + H(p.condition || C.matName(m.name)) + '</span>' : 'no data', '', 'allowables', 'fixed']; };
    return [nm('yield', 'Yield and tensile'), nm('E', 'Modulus'), nm('thermal_strain', 'Expansion')];
  };

  /* ---------------- Isp chain as a waterfall, and the delivered value ---------------- */
  C.deliveredIsp = () => {
    const p = engine.s.t1.perf, dl = engine.s.losses && engine.s.vl === engine.s.v ? engine.s.losses.delivered : null, ch = FIX.ispChain(p, dl);
    return { v: ch.full ? ch.delivered : null, partial: ch.partial, full: ch.full, pending: !ch.full && !!engine.cfg.losses, noLosses: !engine.cfg.losses, chain: ch, basis: ch.full ? 'c* efficiency ' + nf(p.eta_cstar, 2) + ', divergence, boundary layer, kinetics' : 'divergence only' };
  };
  C.waterfall = (items, unit, dp) => {
    const tot = items.filter(i => i.t === 'total'), hi = Math.max(...items.map(i => Math.abs(i.t ? i.v : 0)), 1), lo = Math.floor(Math.min(...tot.map(i => i.v)) * 0.94), span = hi - lo || 1;
    let run = 0, rows = ''; const W = v => Math.max(0.5, (v - lo) / span * 100);
    items.forEach(i => {
      if (i.t) { run = i.v; rows += '<div class="wfr tot' + (i.partial ? ' part' : '') + '"><span class="wl">' + H(i.l) + '</span><span class="wt"><i style="width:' + W(i.v).toFixed(1) + '%"></i></span><b>' + nf(i.v, dp) + '</b><u>' + unit + '</u></div>'; return; }
      const a = run, b = run + i.v; run = b; const l = (Math.min(a, b) - lo) / span * 100, w = Math.max(0.6, Math.abs(i.v) / span * 100);
      rows += '<div class="wfr"><span class="wl">' + H(i.l) + '</span><span class="wt"><i class="neg" style="margin-left:' + l.toFixed(1) + '%;width:' + w.toFixed(1) + '%"></i></span><b>' + (i.v >= 0 ? '+' : '−') + nf(Math.abs(i.v), dp) + '</b><u>' + unit + '</u></div>';
    });
    return '<div class="wf">' + rows + (lo > 0 ? '<div class="hint" style="padding:2px 0 0">The bars start at ' + nf(lo, 0) + ' ' + unit + ', not at zero.</div>' : '') + '</div>';
  };
  C.ispHTML = () => {
    const d = C.deliveredIsp(); let note = '';
    if (d.pending) note = 'Boundary-layer and kinetics losses are being calculated. The last row is not the delivered value until they are in.';
    else if (d.noLosses) note = 'This design has no losses block, so boundary layer and kinetics are not in the chain. Delivered cannot be stated.';
    return C.waterfall(d.chain.items, 's', 1) + (note ? '<div class="hint">' + H(note) + '</div>' : '');
  };
  /* margin to the hot-wall limit, as a number */
  C.wallMargin = () => { const t2 = engine.s.t2, L = C.limitK && C.limitK(); if (!t2 || !t2.summary || L == null) return null; const T = C.wallT(t2); return { margin: L - T, limit: L, T, two: t2.summary.wall_judged_solved > 0 && !(T > L && T === t2.summary.T_wg_max) }; };
  C.wallMarginRow = wm => ['Hot wall ' + kd('T', wm.limit - wm.margin, 0) + ' ' + ku('T') + (wm.two ? ', judged on the 2-D section' : '') + ', ' + (wm.margin >= 0 ? 'under' : 'over') + ' its limit of ' + kd('T', wm.limit, 0) + ' ' + ku('T') + ' by', kd('dT', Math.abs(wm.margin), 0), ku('dT'), 'wall-temp'];

  engine.on('losses', () => C.pageRefresh(true));
  /* ---------------- scroll: the whole page scrolls; the old #content pane no longer does ---------------- */
  C.scrollToEl = el => { if (!el) return; const go = () => { const top = el.getBoundingClientRect().top + window.scrollY - 12 - (q('#ctx') ? q('#ctx').offsetHeight + parseFloat(getComputedStyle(q('#ctx')).top || 0) : 32) - parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--pin') || 0); window.scrollTo({ top: Math.max(0, top), behavior: 'auto' }); };
    go(); if (C.focus && C.focus.pin) { C.focus.pin(); go(); } el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); setTimeout(() => el.classList.remove('flash'), 1600); };
  const content = q('#content'); if (content) Object.defineProperty(content, 'scrollTop', { get() { return window.scrollY; }, set(v) { window.scrollTo(0, v); }, configurable: true });

  /* ---------------- console: a one-line bar until opened or a message arrives ---------------- */
  const msg = q('.msg'); let pin = false, tm = 0, last = '';
  const setOpen = on => { if (!msg) return; msg.classList.toggle('col', !on); const b = q('#msgx'); if (b) { b.setAttribute('aria-expanded', on ? 'true' : 'false'); } };
  if (msg) {
    msg.classList.add('col'); const bar = document.createElement('div'); bar.className = 'msgbar'; bar.id = 'msgbar';
    bar.innerHTML = '<button class="ib" id="msgx" type="button" aria-expanded="false" aria-controls="log" title="Show or hide the messages">' + C.ico('msg') + '</button><span class="ml" id="msgl" role="status" aria-live="polite"></span>';
    msg.insertBefore(bar, msg.firstChild);
    q('#msgx').onclick = () => { pin = msg.classList.contains('col'); setOpen(pin); clearTimeout(tm); };
    q('#msgl').onclick = () => q('#msgx').click();
    const log0 = C.log; C.log = (m, cls) => { log0(m, cls); last = m; const l = q('#msgl'); if (l) { l.textContent = m; l.className = 'ml' + (cls ? ' ' + cls : ''); } if (cls === 'e' || cls === 'w') { setOpen(true); clearTimeout(tm); if (!pin) tm = setTimeout(() => { if (!pin && !(document.activeElement && msg.contains(document.activeElement))) setOpen(false); }, 7000); } };
  }

  /* ---------------- keyboard and ARIA ---------------- */
  const aria = () => {
    const mb = q('#menubar'); if (mb) { mb.setAttribute('role', 'menubar'); mb.setAttribute('aria-label', 'Menu'); qa('.mi', mb).forEach((m, i) => { m.setAttribute('role', 'menuitem'); m.setAttribute('aria-haspopup', 'true'); m.tabIndex = i === 0 ? 0 : -1; m.setAttribute('aria-expanded', m.classList.contains('open') ? 'true' : 'false'); }); const hq = q('#helpq'); if (hq) { hq.setAttribute('role', 'button'); hq.tabIndex = 0; hq.setAttribute('aria-label', 'Wiki'); } }
    const tr = q('#tree'); if (tr) { tr.setAttribute('role', 'tree'); tr.setAttribute('aria-label', 'Model tree'); qa('.n', tr).forEach(n => { const d = (n.style.paddingLeft.match(/\d+/) || [4])[0]; n.setAttribute('role', 'treeitem'); n.setAttribute('aria-level', String(Math.round((+d - 4) / 14) + 1)); n.setAttribute('aria-selected', n.classList.contains('sel') ? 'true' : 'false'); const ex = n.querySelector('.ex'); if (ex && !ex.classList.contains('no')) n.setAttribute('aria-expanded', ex.classList.contains('p') ? 'false' : 'true'); n.tabIndex = n.classList.contains('sel') || (!qa('.n.sel', tr).length && n.dataset.id === 'root') ? 0 : -1; n.title = n.title || ''; }); }
    qa('.ib').forEach(b => { if (!b.getAttribute('aria-label')) b.setAttribute('aria-label', b.title || b.dataset.tip || b.dataset.act || 'Button'); });
    const tb = q('#tb1'); if (tb) tb.setAttribute('role', 'toolbar'); qa('.tabs').forEach(t => t.setAttribute('role', 'tablist')); qa('.tabs button').forEach(b => { b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', b.classList.contains('on') ? 'true' : 'false'); });
    const pm = q('#popmenu'); if (pm) { pm.setAttribute('role', 'menu'); qa('div:not(.hd)', pm).forEach(i => { i.setAttribute('role', 'menuitem'); i.tabIndex = -1; }); }
    const md = q('#modal'); if (md) { md.setAttribute('role', 'presentation'); const d = q('.dlg', md); if (d && !d.getAttribute('role')) { d.setAttribute('role', 'dialog'); d.setAttribute('aria-modal', 'true'); const h = q('header', d); if (h) { h.id = 'dlgh'; d.setAttribute('aria-labelledby', 'dlgh'); } } }
    const hp = q('#helpp'); if (hp) { hp.setAttribute('role', 'dialog'); hp.setAttribute('aria-label', 'Wiki'); }
  };
  const obs = new MutationObserver(() => { clearTimeout(obs.t); obs.t = setTimeout(() => { aria(); C.linkRows && C.linkRows(); }, 30); });
  ['#menubar', '#tree', '#tb1', 'body'].forEach(s => { const n = q(s); if (n) obs.observe(n, s === '#tree' ? { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] } : { childList: true, subtree: s !== 'body' }); });
  document.addEventListener('keydown', e => {
    const t = e.target; if (!t || !t.closest) return;
    const mi = t.closest('#menubar .mi'); if (mi) { const all = qa('#menubar .mi'), i = all.indexOf(mi); if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown') { e.preventDefault(); mi.dispatchEvent(new MouseEvent('mousedown', { bubbles: true })); const first = q('#popmenu div:not(.hd)'); if (first) first.focus(); } else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); const n = all[(i + (e.key === 'ArrowRight' ? 1 : all.length - 1)) % all.length]; all.forEach(x => { x.tabIndex = -1; }); n.tabIndex = 0; n.focus(); } return; }
    const pm = t.closest('#popmenu'); if (pm) { const items = qa('div:not(.hd):not(.dis)', pm), i = items.indexOf(t); if (e.key === 'ArrowDown') { e.preventDefault(); (items[i + 1] || items[0]).focus(); } else if (e.key === 'ArrowUp') { e.preventDefault(); (items[i - 1] || items[items.length - 1]).focus(); } else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); t.click(); } else if (e.key === 'Escape') { C.closeMenus(); const o = q('#menubar .mi.open, #menubar .mi[aria-expanded=true]'); if (o) o.focus(); } return; }
    const tn = t.closest('#tree .n'); if (tn) { const all = qa('#tree .n'), i = all.indexOf(tn); if (e.key === 'ArrowDown') { e.preventDefault(); all.forEach(x => { x.tabIndex = -1; }); const n = all[Math.min(all.length - 1, i + 1)]; n.tabIndex = 0; n.focus(); } else if (e.key === 'ArrowUp') { e.preventDefault(); all.forEach(x => { x.tabIndex = -1; }); const n = all[Math.max(0, i - 1)]; n.tabIndex = 0; n.focus(); } else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); tn.click(); } else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { const ex = tn.querySelector('[data-ex]'); const has = ex && !ex.classList.contains('no'), shut = has && ex.classList.contains('p'), right = e.key === 'ArrowRight', to = x => { if (!x) return; all.forEach(y => { y.tabIndex = -1; }); x.tabIndex = 0; x.focus(); }; e.preventDefault(); if (has && right === shut) ex.click(); else if (right && has) to(all[i + 1]); else if (!right) { const pad = parseFloat(tn.style.paddingLeft); to(all.slice(0, i).reverse().find(x => parseFloat(x.style.paddingLeft) < pad)); } } else if (e.key === 'Home' || e.key === 'End') { e.preventDefault(); const x = all[e.key === 'Home' ? 0 : all.length - 1]; all.forEach(y => { y.tabIndex = -1; }); x.tabIndex = 0; x.focus(); } return; }
    if (t.id === 'helpq' && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); t.click(); }
  });
  /* focus stays in an open dialog */
  document.addEventListener('keydown', e => { if (e.key !== 'Tab') return; const d = q('#modal .dlg'); if (!d) return; const f = qa('input:not([disabled]),select,button,[tabindex="0"]', d).filter(x => x.offsetParent !== null); if (!f.length) return; const a = document.activeElement; if (e.shiftKey && (a === f[0] || !d.contains(a))) { e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && (a === f[f.length - 1] || !d.contains(a))) { e.preventDefault(); f[0].focus(); } });
  aria();
  const rm0 = C.renderMenus; C.renderMenus = function () { const r = rm0.apply(this, arguments); aria(); return r; };

  /* ---------------- bad input: refused at the field with a red outline and one line, never sent ---------------- */
  const msgRow = (el, text) => {
    const tr = el.closest('tr') || el.closest('.act') || el.parentElement; if (!tr) return; const inTable = tr.tagName === 'TR', nx = tr.nextElementSibling; if (nx && nx.classList.contains('ferr')) nx.remove();
    if (!text) { el.classList.remove('bad'); el.removeAttribute('aria-invalid'); return; }
    el.classList.add('bad'); el.setAttribute('aria-invalid', 'true'); tr.insertAdjacentHTML('afterend', inTable ? '<tr class="ferr"><td colspan="' + Math.max(3, tr.cells.length) + '" role="alert">' + H(text) + '</td></tr>' : '<div class="ferr hint" role="alert">' + H(text) + '</div>');
  };
  /* the range an input takes at entry, SI: the core quantities here, every other one from the server's schema */
  C.rowRange = r => { if (r.core) return FIX.RANGE[r.core] || null; const p = r.rp || r.path || (r.multi && r.multi[1]), m = p && typeof meta === 'function' && meta(p); return (m && m.range) || null; };
  const outside = (r, si, kk, unit) => { const R = r && C.rowRange(r); return R ? rangeError({ range: R, k: kk && KIND[kk] ? kk : '', unitTxt: kk && KIND[kk] ? ku(kk) : unit || '' }, si) : ''; };
  const rowOf = el => { const tr = el.closest('tr[data-r]'), t = el.closest('table.q[data-inp]'); return tr && t ? (C.ROWS[t.dataset.inp] || []).find(x => x.k === tr.dataset.r) : null; };
  /* one end of a Range or a Limit, or a Target, as typed in the unit on the screen. '' when it is right. A limit may be no whole number */
  C.chipError = (r, text, limit) => { const v = FIX.checkNumber(text, { int: !!r.int && !limit }), kk = C.rowKindOf(r); if (!v.ok) return v.msg; const si = KIND[kk] ? KIND[kk].from(v.v) : v.v; return outside(r, si, kk, C.rowUnitOf(r)) || ((r.limit || kk === 'T') && !(si > 0) ? (kk === 'T' ? 'A temperature must be above absolute zero.' : (KIND[kk] || {}).flip ? 'The value must be below ' + sig(KIND[kk].to(0), 3) + '.' : 'The value must be above 0.') : ''); };
  /* the boxes of the chip dialog that a design is worked with: the value, and the ends of a Range or a Limit, and a Target. '' when they are right */
  C.dialogError = (r, root, kk) => {
    const on = q('input[name=st]:checked', root), st = on && on.value, rad = on && ['range', 'limit', 'target'].includes(st) && !r.asLimit && on.closest('.rad'), dv = q('#dv', root), boxes = rad ? qa('[data-mm]', rad) : dv && !dv.disabled ? [dv] : [];
    for (const el of boxes) {
      el.classList.remove('bad'); if (el.value.trim() === '') continue; const e = C.chipError(r, el.value, st === 'limit'); if (e) { el.classList.add('bad'); el.focus(); return e; }
    }
    if (!rad || !boxes.length) return '';
    const blank = boxes.filter(x => x.value.trim() === ''), [a, b] = boxes;
    if (st === 'target') { if (blank.length) { a.focus(); return 'Give the value to aim at.'; } return ''; }
    if (st === 'range' && blank.length) { blank[0].focus(); return 'Give the lowest and the highest value.'; }
    if (blank.length === 2 && r.limit) return '';      /* a limit that the design has anyway: both blank gives it back */
    if (blank.length === 2) { a.focus(); return 'Give a lowest or a highest value.'; }
    if (!blank.length && !(num(b.value) > num(a.value))) { b.focus(); return 'The highest value must lie above the lowest.'; }
    return '';
  };
  const check = el => {
    const d = el.dataset, nm = (el.closest('tr') && el.closest('tr').querySelector('.sy') ? el.closest('tr').querySelector('.sy').textContent : '').trim();
    if (d.core) {
      const k = d.core, kk = d.k, R = FIX.RANGE[k]; const r0 = FIX.checkNumber(el.value, { positive: true });
      if (!r0.ok) return nm + ': ' + r0.msg; if (!R) return ''; const si = kk && KIND[kk] ? KIND[kk].from(r0.v) : r0.v;
      if (rangeError({ range: R, k: kk && KIND[kk] ? kk : '' }, si)) { const u = kk && KIND[kk] ? ku(kk) : R[2], f = x => (kk && KIND[kk] ? KIND[kk].to(x) : x); return nm + ': between ' + nf(f(R[0]), R[0] < 10 ? 2 : 0) + ' and ' + nf(f(R[1]), 0) + (u ? ' ' + u : '') + '.'; }
      return '';
    }
    const rw = rowOf(el), far = v => { const e = outside(rw, d.k && KIND[d.k] ? KIND[d.k].from(v) : v, d.k, rw && C.rowUnitOf ? C.rowUnitOf(rw) : ''); return e ? nm + ': ' + e + '.' : ''; };
    if (d.multi) { const r0 = FIX.checkNumber(el.value, { positive: true }); return r0.ok ? far(r0.v) : nm + ': ' + r0.msg; }
    if (d.rk) { const r0 = FIX.checkNumber(el.value, { blankOk: !!(rw && rw.blank) }); return !r0.ok ? nm + ': ' + r0.msg : r0.blank ? '' : far(r0.v); }
    if (d.p && el.tagName === 'INPUT') {
      const mt = (typeof meta === 'function' && meta(d.p)) || {}, blankOk = !!(d.opt);
      const r0 = FIX.checkNumber(el.value, { int: !!d.int, blankOk }); if (!r0.ok) return nm + ': ' + r0.msg; if (r0.blank) return '';
      const kk = d.k, si = kk && KIND[kk] ? KIND[kk].from(r0.v) : r0.v;
      if (typeof limitError === 'function' && mt.limits) { const e = limitError({ limits: mt.limits, k: kk || '', unitTxt: kk ? ku(kk) : '' }, si); if (e) return nm + ': ' + e; }
      if (mt.limits && mt.limits.ge0 === undefined && !mt.limits.min && !mt.limits.gt && si < 0 && /^(operating\.(pc|of|eta)|chamber\.(thrust|eps|l_star)|cooling\.0\.(n_channels|wall|T_in))/.test(d.p)) return nm + ': above zero.';
      return far(r0.v);
    }
    return '';
  };
  /* an input outside the design file (Test pages, thermocouples, nozzle change, purge): its range is in form_range.js, and a refused value goes back to the last one */
  const form = el => ['tm', 'tcf', 'nz', 'ex', 'fe', 'fo', 'fl', 'fc', 'fp', 'sz', 'xh', 'ori', 'xf', 'pfc'].some(k => el.dataset[k] != null);
  /* the reason without the name in front of it. A name can hold a colon of its own */
  const bare = el => { const w = el.dataset.why || '', t = el.closest('tr') && el.closest('tr').querySelector('.sy'), nm = (t ? t.textContent : '').trim() + ': '; return w.startsWith(nm) ? w.slice(nm.length) : w.replace(/^[^:]*: /, ''); };
  document.addEventListener('focusin', e => { const el = e.target; if (el.tagName === 'INPUT' && el.dataset && form(el)) el.dataset.was = el.value; });
  document.addEventListener('focusout', e => { const el = e.target; if (!(el.tagName === 'INPUT' && el.dataset && form(el) && el.dataset.why)) return; const lab = el.closest('tr') && el.closest('tr').querySelector('.sy'); msgRow(el, ''); C.log('Not applied: ' + (lab ? lab.textContent.trim() : 'value') + ' "' + el.value + '" was refused, the value is unchanged. ' + bare(el), 'w'); el.dataset.why = ''; el.value = el.dataset.was || ''; });
  const guard = e => {
    const el = e.target; if (!el || el.tagName !== 'INPUT' || !el.closest('#content') || !(el.dataset.core || el.dataset.multi || el.dataset.p || el.dataset.rk || form(el))) return;
    const m = form(el) ? C.formError(el) : check(el); msgRow(el, m); el.dataset.why = m || ''; if (!m && form(el)) el.dataset.was = el.value; if (m) { e.stopPropagation(); e.stopImmediatePropagation(); el.dataset.badv = el.value; }
  };
  document.addEventListener('input', guard, true); document.addEventListener('change', guard, true);
  document.addEventListener('focusout', e => { const el = e.target; if (el && el.classList && el.classList.contains('bad') && el.closest && el.closest('#content table.q[data-inp]')) { msgRow(el, ''); C.log('Not applied: ' + (el.closest('tr').querySelector('.sy') || { textContent: 'value' }).textContent.trim() + ' "' + el.value + '" was refused, the value is unchanged. ' + bare(el), 'w');
    /* the reason stays under the field until something is typed in it or the design changes */
    const k = el.closest('tr').dataset.r, why = bare(el); if (k) refused = { k, inp: el.closest('table.q').dataset.inp, key: engine.key(), text: '"' + el.value + '" was refused. ' + why.charAt(0).toUpperCase() + why.slice(1) }; setTimeout(C.refreshInputs, 0); } });
  /* a result that comes in redraws the inputs, so the reason is put back after each redraw */
  let refused = null;
  const sayRefused = () => {
    if (!refused) return; if (engine.key() !== refused.key) { refused = null; return; }
    const l = qa('#content table.q[data-inp="' + CSS.escape(refused.inp) + '"] tr[data-r="' + CSS.escape(refused.k) + '"] input'), n = l.find(x => x.offsetParent) || l[0]; if (!n || n === document.activeElement || n.closest('tr').nextElementSibling?.classList.contains('ferr')) return;
    msgRow(n, refused.text); n.classList.remove('bad'); n.removeAttribute('aria-invalid');
  };
  document.addEventListener('input', e => { const tr = refused && e.target.closest && e.target.closest('#content table.q[data-inp] tr[data-r]'); if (tr && tr.dataset.r === refused.k) refused = null; }, true);
  const ri0 = C.refreshInputs; C.refreshInputs = (...a) => { const r = ri0(...a); sayRefused(); return r; };
  const fi0 = C.fillInspector; C.fillInspector = (...a) => { const r = fi0(...a); sayRefused(); return r; };

  /* ---------------- start-up and shutdown case: the bar is always there, with progress, completion and a time-out ---------------- */
  (function () {
    const cs = C.cases; if (!cs) return; const TMO = 240000;
    const mount = () => { let b = q('#casebar'); if (b) return b; const ct = q('#content'), top = q('#top'); if (!ct || !top) return null; b = document.createElement('div'); b.id = 'casebar'; b.className = 'casebar'; b.hidden = true; ct.insertBefore(b, top); return b; };
    const bar0 = cs.bar; cs.bar = keep => {
      mount(); bar0(keep); const b = q('#casebar'); if (!b || b.hidden) return; const t = cs.task(), d = cs.data();
      if (!d && t && t.busy) { const p = cs.prog(), s = Math.round((Date.now() - t.t0) / 1000); b.innerHTML = '<span class="cbl">' + H(A.cs) + '</span><span class="cbm" style="min-width:0">Running the transient solver' + (p ? ', ' + Math.round((p.frac || 0) * 100) + ' %' : '') + ', ' + s + ' s of about 60 s</span><div class="pbar" style="flex:1;max-width:260px"><i style="width:' + Math.round(((p && p.frac) || Math.min(0.9, s / 70)) * 100) + '%"></i></div>' + (s > TMO / 1000 ? '<span class="cbm" style="color:var(--st-need)">Taking longer than expected. Cancel and run again.</span>' : '') + '<button class="bt sm" id="cbCancel">Cancel</button>'; return; }
      if (!d && t && t.err) { b.innerHTML = '<span class="cbl">' + H(A.cs) + '</span><span class="cbm" style="color:var(--st-need)">' + H(FIX.plain(t.err)) + '</span><button class="bt sm" id="cbRetry">Run again</button>'; return; }
      if (d && !q('#cbNum', b)) { const i = cs.idx(); b.insertAdjacentHTML('beforeend', '<span class="cbm" id="cbNum" style="min-width:0"></span>'); }
      const n = q('#cbNum', b); if (d && n) { const i = cs.idx(), f = d.frames; n.innerHTML = 'Hot wall <b>' + (f.T_wg[i] ? C.T(Math.max(...f.T_wg[i].filter(v => typeof v === 'number')), 0) : '-') + '</b>, coolant <b>' + (f.T_b[i] ? C.T(Math.max(...f.T_b[i].filter(v => typeof v === 'number')), 0) : '-') + '</b>'; }
    };
    document.addEventListener('click', e => {
      if (e.target.closest('#cbCancel')) { const t = cs.task(); try { engine.cancel(cs.tname()); } catch (x) { /* already gone */ } if (t) { t.busy = false; t.err = 'Cancelled.'; } C.log('The start-up job was cancelled.', 'w'); cs.bar(); }
      if (e.target.closest('#cbRetry')) { delete A.tk['cs-tr']; cs.ensure(); cs.bar(); }
    });
    /* completion message, and a timeout message once, while the job is still running */
    setInterval(() => { if (!cs.transient()) return; const t = cs.task(); if (!t) return; if (t.busy) { cs.bar(true); if (Date.now() - t.t0 > TMO && !t.warned) { t.warned = 1; C.log('The start-up and shutdown job has run for ' + Math.round((Date.now() - t.t0) / 1000) + ' s without finishing. Cancel it from the case bar and run again.', 'w'); } } else if (t.d && !t.said) { t.said = 1; C.log('The job "Start-up and shutdown" has completed in ' + Math.round((Date.now() - t.t0) / 1000) + ' s. The time bar starts at the first frame.', 'k'); cs.bar(); } }, 1000);
    const pr = C.pageRefresh; C.pageRefresh = f => { pr(f); if (cs.transient()) setTimeout(() => cs.bar(true), 130); };
    /* the numbers beside the viewport follow the time bar: the steady table is shaded while a transient case is shown */
    document.body.classList.toggle('transient-case', cs.transient());
  })();
  const pc0 = C.cases && C.cases.pick; if (pc0) C.cases.pick = function (n) { const r = pc0.apply(this, arguments); document.body.classList.toggle('transient-case', C.cases.transient()); return r; };

  /* ---------------- channel inputs: width, height, rib, roof angle as chip rows ---------------- */
  const CH = 'cooling.0.';
  const dimRow = (k, lab, field, where) => ({
    k, lab, kind: 'Lmm', dp: 3, wk: 'channels', vkey: CH + field, stRow: true, rp: CH + field + '.' + where,
    get: () => { const st = ((engine.cfg.cooling || [])[0] || {})[field]; return FIX.station.get(st, where); },
    set: v => { const st = ((engine.cfg.cooling || [])[0] || {})[field]; if (st && st.points && st.points.length) return { [CH + field + '.points']: FIX.station.set(st, where, v) }; return { [CH + field + '.' + where]: v }; },
    hint: 'The channel visualiser shows the section at the cursor station.'
  });
  const ribRow = {
    k: 'rib', lab: 'Rib at the throat', kind: 'Lmm', dp: 3, wk: 'channels', vkey: CH + 'width', rp: CH + 'width.throat',
    get: () => { const t = engine.s.t1, p = t && t.circuits && t.circuits[0] && t.circuits[0].printability; return p ? p.min_rib : undefined; },
    set: v => { const t = engine.s.t1, p = t && t.circuits && t.circuits[0] && t.circuits[0].printability, st = ((engine.cfg.cooling || [])[0] || {}).width; if (!p || !st) return null; const w = FIX.station.get(st, 'throat'), nw = w - (v - p.min_rib); if (!(nw > 0)) return null; return st.points && st.points.length ? { [CH + 'width.points']: FIX.station.set(st, 'throat', nw) } : { [CH + 'width.throat']: nw }; },
    hint: 'The rib is the pitch less the channel width, so this edits the throat width. The print limit is held in Make.'
  };
  const rows = C.ROWS.cooling, at = rows.findIndex(r => r.k === 'hx') + 1;
  rows.splice(at, 0, dimRow('wth', 'Width, throat', 'width', 'throat'), dimRow('wch', 'Width, chamber', 'width', 'chamber'), dimRow('wex', 'Width, exit', 'width', 'exit'), dimRow('hth', 'Height, throat', 'height', 'throat'), dimRow('hch', 'Height, chamber', 'height', 'chamber'), dimRow('hex', 'Height, exit', 'height', 'exit'), ribRow,
    { k: 'roof', lab: 'Largest overhang from vertical', path: 'cooling.0.roof_overhang_deg', kind: 'Ov', seed: 60, opt: 1, wk: 'channels', vkey: CH + 'roof_overhang_deg' });
  const mk = C.ROWS.make; if (mk) { mk.push({ k: 'lrib', lab: 'Rib, print limit', limit: 'rib_min', kind: 'Lmm', wk: 'channels' }, { k: 'lroof', lab: 'Overhang from vertical, print limit', limit: 'roof_min', kind: 'Ov', wk: 'channels' }, { k: 'lch', lab: 'Channel, print limit', limit: 'channel_min', kind: 'Lmm', wk: 'channels' }, { k: 'lli', lab: 'Liner, print limit', limit: 'liner_min', kind: 'Lmm', wk: 'channels' }); }
  const mt = C.ROWS.material; if (mt) mt.push({ k: 'shell', lab: 'Closeout and shell', text: () => (C.matName(engine.cfg.liner || 'none')) + ' (same as the liner)', wk: 'liner' });
  CHIPG.assumed = CHIPG.fixed; CHIPW.assumed = 'Assumed'; CHIPG.warn = '<svg viewBox="0 0 12 12" class="sg"><path d="M6 1.6 11 10.4H1Z" fill="none" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/><path d="M6 4.8v2.6M6 8.7v.1" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>'; CHIPW.warn = 'Check';
  /* profile rows: height and width along x */
  [['hprof', 'Height profile', 'height'], ['wprof', 'Width profile', 'width']].forEach(([k, lab, f]) => rows.splice(rows.findIndex(r => r.k === 'rib'), 0, { k, lab, wk: 'channels', vkey: CH + f, prof: f, text: () => { const st = ((engine.cfg.cooling || [])[0] || {})[f]; return st && st.points ? st.points.length + ' points along x' : 'chamber, throat, exit'; } }));

  /* ---------------- channel profile dialog: points along x (x / throat radius, value) ---------------- */
  C.profileDialog = field => {
    const cl = (engine.cfg.cooling || [])[0]; if (!cl) return; const st = cl[field], nmF = field === 'height' ? 'Channel height' : 'Channel width';
    let pts = st.points ? st.points.map(a => a.slice()) : [[-10, st.chamber], [0, st.throat], [5, st.exit]];
    const body = () => '<div class="profdlg" style="padding:10px 14px"><table><tr><th style="text-align:left">x / throat radius</th><th class="r" style="text-align:right">' + nmF + ', ' + ku('Lmm') + '</th><th></th></tr>' + pts.map((p, i) => '<tr><td><input data-px="' + i + '" value="' + sig(p[0], 4) + '"></td><td class="r"><input data-pv="' + i + '" value="' + sig(KIND.Lmm.to(p[1]), 4) + '"></td><td><button class="bt sm" data-prm="' + i + '"' + (pts.length <= 2 ? ' disabled' : '') + '>Remove</button></td></tr>').join('') + '</table><div class="note" style="margin-top:8px">x is 0 at the throat and positive downstream. Values between points are linear, constant beyond the ends. ' + (st.points ? '' : 'Saving makes this a profile and the chamber, throat and exit rows then edit its end and throat plateaus.') + '</div><div class="ferrl" id="pfErr" role="alert" style="color:var(--st-need);min-height:16px;margin-top:4px"></div><div style="margin-top:4px"><button class="bt sm" id="pAdd">Add a point</button>' + (st.points ? ' <button class="bt sm" id="pOff">Use chamber, throat and exit instead</button>' : '') + '</div></div>';
    const draw = m => { const h = q('.profdlg', m); h.outerHTML = body(); wire(m); };
    const read = m => { const out = []; for (let i = 0; i < pts.length; i++) { const x = FIX.checkNumber(q('[data-px="' + i + '"]', m).value), v = FIX.checkNumber(q('[data-pv="' + i + '"]', m).value, { positive: true }); if (!x.ok) return { err: 'Row ' + (i + 1) + ', x: ' + x.msg }; if (!v.ok) return { err: 'Row ' + (i + 1) + ', value: ' + v.msg }; out.push([x.v, KIND.Lmm.from(v.v)]); } for (let i = 1; i < out.length; i++) if (!(out[i][0] > out[i - 1][0])) return { err: 'x must increase from row to row.' }; return { pts: out }; };
    const wire = m => {
      qa('[data-prm]', m).forEach(b => b.onclick = () => { const r = read(m); if (r.pts) pts = r.pts; pts.splice(+b.dataset.prm, 1); draw(m); });
      q('#pAdd', m).onclick = () => { const r = read(m); if (r.pts) pts = r.pts; const l = pts[pts.length - 1]; pts.push([l[0] + 1, l[1]]); draw(m); };
      const off = q('#pOff', m); if (off) off.onclick = () => { engine.edit({ [CH + field + '.points']: null }); C.log(nmF + ': profile removed, chamber, throat and exit values apply.'); C.afterEdit(); C.closeDialog(); };
    };
    const m = C.dialog('Edit ' + nmF.toLowerCase() + ' along x', body(), [['OK', 'ok', 1], ['Cancel', 'cancel']], { w: 480, on: (k, root) => { if (k !== 'ok') return; const r = read(root); if (r.err) { q('#pfErr', root).textContent = r.err; return false; } engine.edit({ [CH + field + '.points']: r.pts }); C.log('Edited ' + nmF.toLowerCase() + ' profile (' + r.pts.length + ' points).'); C.afterEdit(); } });
    wire(m);
  };

  /* ---------------- New engine: propellants, thrust, p_c, O/F, cooling yes or no ---------------- */
  const PAIRS = [['LOX|IPA', 'LOx and IPA', 0.9], ['LOX|METHANE', 'LOx and methane', 2.1], ['LOX|RP1', 'LOx and RP-1', 1.2], ['N2O|ETHANOL', 'Nitrous oxide and ethanol', 2.0], ['N2O|IPA', 'Nitrous oxide and IPA', 2.5]];
  C.newEngineDialog = () => {
    const dirty = engine.dirty && engine.dirty();
    const body = '<div class="ne" style="padding:12px 14px"><div class="f"><label>Name</label><input type="text" id="neName" value="new_engine" style="text-align:left"></div><div class="f"><label>Propellants</label><select id="nePair">' + PAIRS.map(p => '<option value="' + p[0] + '">' + p[1] + '</option>').join('') + '</select></div>'
      + '<div class="f"><label>Thrust</label><input type="text" id="neF" value="' + sig(KIND.F.to(2000), 4) + '" inputmode="decimal"><u>' + ku('F') + '</u></div><div class="f"><label>Chamber pressure</label><input type="text" id="nePc" value="' + sig(KIND.P.to(30e5), 4) + '" inputmode="decimal"><u>' + ku('P') + '(abs)</u></div><div class="f"><label>O/F</label><input type="text" id="neOF" value="' + PAIRS[0][2].toFixed(1) + '" inputmode="decimal"><u></u></div>'
      + '<div class="f"><label>Cooling jacket</label><select id="neCool"><option value="1">Yes, fuel-cooled channels</option><option value="0">No, not cooled</option></select></div><div class="em" id="neErr" role="alert"></div>'
      + '<div class="note">Starts from the shipped example with this propellant pair and re-sizes it to the thrust and pressure, shape ratios kept. ' + (dirty ? 'The open model has unsaved edits. They are lost.' : '') + '</div></div>';
    let anyway = false;      /* the engine of the answers given, with the jacket of the example, for who wants to work on it */
    const m = C.dialog('New engine', body, [['Create', 'ok', 1], ['Cancel', 'cancel']], {
      w: 500, on: (k, root) => {
        if (k !== 'ok') return; const err = t => { anyway = false; q('#neErr', root).textContent = t; return false; };
        const nm = q('#neName', root).value.trim(); if (!/^[A-Za-z0-9][A-Za-z0-9._ -]{0,79}$/.test(nm)) return err('Name: letters, digits, spaces, . _ and -.');
        const F = FIX.checkNumber(q('#neF', root).value, { lo: KIND.F.to(10), hi: KIND.F.to(1e6), unit: ku('F') }), pc = FIX.checkNumber(q('#nePc', root).value, { lo: KIND.P.to(2e5), hi: KIND.P.to(400e5), unit: ku('P') }), of = FIX.checkNumber(q('#neOF', root).value, { lo: 0.3, hi: 20 });
        if (!F.ok) return err('Thrust: ' + F.msg); if (!pc.ok) return err('Chamber pressure: ' + pc.msg); if (!of.ok) return err('O/F: ' + of.msg);
        const [ox, fuel] = q('#nePair', root).value.split('|'); q('#neErr', root).textContent = 'Sizing the engine, a few seconds.';
        fetch('/api/cae/new_engine', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: nm, oxidizer: ox, fuel, thrust_N: KIND.F.from(F.v), pc_bar: KIND.P.from(pc.v) / 1e5, of: of.v, cooled: q('#neCool', root).value === '1' }) })
          .then(r => r.json().then(j => ({ ok: r.ok, j }))).then(async ({ ok, j }) => {
            if (!ok) { const e = ((j.error || {}).errors || [])[0] || {}; q('#neErr', root).textContent = (e.path ? e.path + ': ' : '') + FIX.plain(e.message || (j.error || {}).message); return; }
            let note = '';
            if ((j.config.cooling || []).length && !anyway) {
              q('#neErr', root).textContent = 'Checking the cooling jacket, about 10 s.'; const r = await fetch('/api/task/jacket_check', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ config: j.config, states: {}, params: { start: true } }) }), d = await r.json(); if (!root.isConnected) return; const T = v => kd('T', v, 0) + ' ' + ku('T');
              if (!r.ok || !d.ok) { const bad = 'No start size of a jacket keeps its limits at O/F ' + fmt(of.v, 2) + (d.T_wg_max_K ? ': the coolest wall is ' + T(d.T_wg_max_K) + FIX.jacketWhy(d, T) : d.error ? ': ' + FIX.plain(d.error) : '');
                if (d.of_ok) { q('#neOF', root).value = d.of_ok; q('#neErr', root).textContent = bad + '. At O/F ' + fmt(d.of_ok, 2) + ' one does, with a wall of ' + T(d.of_T_K) + '. That O/F is entered: press Create.'; } else { q('#neCool', root).value = '0'; q('#neErr', root).textContent = bad + ', nor at a lower O/F. Change the pressure or the thrust, or press Create for an engine without a jacket.'; }
                q('#neErr', root).insertAdjacentHTML('beforeend', ' <button type="button" class="bt sm" id="neAny">Keep O/F ' + fmt(of.v, 2) + ' anyway</button>'); q('#neAny', root).onclick = () => { q('#neOF', root).value = of.v; q('#neCool', root).value = '1'; anyway = true; [...root.querySelectorAll('button')].find(b => b.textContent.trim() === 'Create').click(); }; return; }
              if (d.patch) { Object.assign(j.config, d.patch); note = ' Its channels were sized for this throat: ' + d.patch.cooling[0].n_channels + ' channels, wall ' + T(d.T_wg_max_K) + '.'; }
            }
            if (anyway) note = ' The cooling jacket is the scaled one of the example and was not checked: look at Cooling first.';
            C.closeDialog(); A.ran = {}; A.stress = null; A.tk = {}; A.win = null; A.figStress = null; engine.load(j.config, { kind: 'new', name: nm }); C.log('New engine "' + nm + '": ' + q('#nePair', root).selectedOptions[0].textContent + ', ' + fmt(F.v) + ' ' + ku('F') + ', ' + fmt(pc.v) + ' ' + ku('P') + '.' + note, 'k'); C.gotoStage('combustion');
          }).catch(e => { q('#neErr', root).textContent = FIX.plain(e.message); });
        return false;
      }
    });
    const sel = q('#nePair', m), of = q('#neOF', m); sel.onchange = () => { of.value = PAIRS.find(p => p[0] === sel.value)[2]; };
  };
})(typeof window !== 'undefined' ? window : globalThis);
