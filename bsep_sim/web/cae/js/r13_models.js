// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: cards of the second physics round, each on the stage it belongs to.
   Combustion: products (gas_products). Nozzle: chamber Mach number and freeze point (gas_products), sizing checks (rules_of_thumb).
   Injector: face plate (injector_face). Cooling: soak-back (soak_back), chamber without a jacket (uncooled_chamber). Channel curvature and the supercritical
   check are rows of the Screens card in opts.js. Docs: thermochem-expansion, rules-of-thumb, heat-injector-face, heat-soak-back, heat-uncooled. */
(function (C) {
  const { q, H, GL, A, wk, card, emptyMsg, busyNote } = C, ST = C.STAGE, OP = C.OPTS, { badge, ot, kv, chip, onOff, num_, KU } = OP;
  const cfg = () => engine.cfg || {}, op = () => cfg().operating || {}, T = v => kd('T', v, 0), mm = v => kd('Lmm', v, 2);
  const flags = d => ((d && d.flags) || []).map(f => '<div class="flg">' + GL.warn + '<span>' + H(C.unitText(f)) + '</span></div>').join('');
  const wait = t => (t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : emptyMsg('Calculating') + busyNote(t));
  const chem = s => H(s).replace(/\d+/g, n => '<sub>' + n + '</sub>');

  /* ---- inputs ---- */
  const faOn = () => !!op().finite_area, fc = () => cfg().injector_face || null;
  C.ROWS.nozzle.push(
    { k: 'fa', lab: 'Finite-area chamber', wk: 'finite-area', vkey: 'operating.finite_area', html: () => onOff('gas.fa', faOn()), stateFn: () => (faOn() ? 'fixed' : 'off') },
    { k: 'fze', lab: 'Freeze from area ratio', path: 'operating.freeze_eps', kind: '', opt: 1, ph: 'off', wk: 'freeze-point' });
  OP.sets['gas.fa'] = v => engine.edit('operating.finite_area', v === 'on');
  const face = patch => ({ injector_face: Object.assign({}, fc(), patch) }), noFace = () => !fc(), frow = (k, lab, field, o) => num_(k, lab, Object.assign({ wk: 'injector-face', vkey: 'injector_face.' + field, rp: 'injector_face.' + field, hide: noFace, get: () => (fc() || {})[field], set: si => face({ [field]: si }) }, o));
  C.faceRows = [
    { k: 'f_on', lab: 'Face plate check', wk: 'injector-face', vkey: 'injector_face.on', hide: () => !cfg().feed || !(cfg().injector || cfg().orifice_injector), html: () => onOff('face.on', !!fc()), stateFn: () => (fc() ? 'fixed' : 'off') },
    frow('f_t', 'Plate between fuel and gas', 'thickness', { kind: 'Lmm', dp: 3 }),
    frow('f_g', 'Fuel gallery height', 'gallery_height', { kind: 'Lmm', dp: 3, hide: () => !fc() || fc().h_back != null }),
    frow('f_l', 'Plate limit', 'T_limit', { kind: 'T', blank: 1 })];
  OP.sets['face.on'] = v => { if (v === 'on') engine.edit('injector_face', A.faceMem || { thickness: 3e-3, gallery_height: 3e-3 }); else { A.faceMem = fc(); engine.edit('injector_face', null); } };
  if (C.syncInjRows) C.syncInjRows();

  /* ---- Combustion: products. Nozzle: chamber Mach number and freeze point ---- */
  const gas = stage => C.task('gasprod', 'gas_products', {}, { run: true, auto: true, label: 'Combustion products', stage });
  const products = () => {
    const host = q('#prodBody'); if (!host) return; const t = gas('combustion'), d = t && t.d; if (!d) { host.innerHTML = wait(t); return; }
    const rows = Object.entries(d.species).filter(([, x]) => Math.max(...x) >= 1e-4);
    host.innerHTML = ot(['Mole fraction', 'Chamber', 'Throat', 'Exit'], rows.map(([n, x]) => [chem(n)].concat(x.map(v => (v < 5e-5 ? '0' : fmt(v, 4))))).concat([['Temperature, ' + KU()].concat(d.stations.map(s => T(s.T_K))), ['Pressure, ' + ku('P') + '(abs)'].concat(d.stations.map(s => kd('P', s.p_Pa, 2)))]))
      + '<div class="hint">CEA, ' + H(d.basis) + '. Species below 0.0001 left out.</div>';
  };
  const expand = () => {
    const host = q('#expandBody'); if (!host) return; const t = gas('nozzle'), d = t && t.d; if (!d) { host.innerHTML = wait(t); return; }
    const f = d.finite_area;
    host.innerHTML = kv([['Mach number at the end of the cylinder', fmt(f.mach, 3), '', 'finite-area', 'solve', ''], ['Contraction ratio', fmt(f.contraction, 2), '', 'finite-area', 'solve', ''], ['Stagnation pressure lost to heating', fmt(100 * (1 - 1 / f.pinj_over_pinf), 2), '%', 'finite-area', 'solve', '']])
      + '<div class="hint">' + (f.applied ? 'The loss is in the performance numbers.' : 'The loss is not in the performance numbers. Switch on Finite-area chamber to include it.') + '</div>'
      + ot([wk('freeze-point', 'Expansion'), 'Vacuum I<sub>sp</sub>, s', 'Ambient I<sub>sp</sub>, s', 'Exit, ' + KU()], d.freeze.map(r => [H(r.expansion.charAt(0).toUpperCase() + r.expansion.slice(1)), fmt(r.isp_vac_s, 1), fmt(r.isp_amb_s, 1), T(r.T_exit_K)]))
      + '<div class="hint">Ideal I<sub>sp</sub>, before c* efficiency and losses.' + (op().freeze_eps != null ? ' The design freezes from area ratio ' + fmt(op().freeze_eps, 2) + '.' : '') + '</div>';
  };

  /* ---- Nozzle: sizing checks ---- */
  const rules = () => {
    const host = q('#rulesBody'); if (!host) return; const t = C.task('rules', 'rules_of_thumb', {}, { run: true, label: 'Sizing checks', stage: 'nozzle' }), d = t && t.d; if (!d) { host.innerHTML = wait(t); return; }
    const n = v => sig(v, 3), u = r => (r.unit === '-' ? '' : ' ' + H(r.unit)), rng = r => (r.low == null && r.high == null ? 'none held' : r.low == null ? 'up to ' + n(r.high) + u(r) : r.high == null ? 'from ' + n(r.low) + u(r) : n(r.low) + ' to ' + n(r.high) + u(r));
    host.innerHTML = ot(['Check', 'Design', 'Usual range', ''], d.rows.map(r => ['<span title="' + H([r.source, r.note].filter(Boolean).join('. ')) + '">' + H(r.check) + '</span>', n(r.value) + u(r), rng(r), r.status === 'inside' ? chip('pass', 'Inside') : /^(below|above)$/.test(r.status) ? '<span class="rg warn">' + GL.warn + (r.status === 'below' ? 'Below' : 'Above') + '</span>' : chip('idle', 'Not checked')]))
      + '<div class="hint">Ranges for comparison, not limits. Point at a row for its source.</div>';
  };

  /* ---- Injector: face plate ---- */
  const CASE = { low: 'Low, 0.30 of the barrel flux', mid: 'Mean, 0.51', high: 'High, 0.78', given: 'Given flux' };
  /* the model decides (heat.injector_face.verdict): a case below the limit whose data do not reach it is no pass */
  const verdict = v => {
    if (!v) return chip('idle', 'Not checked'); const o = v.outside.length > 0;
    return v.status === 'pass' ? chip('pass', 'Within') : v.status === 'fail' ? chip('fail', o ? 'Over, outside the data' : 'Over') : v.status === 'no limit' ? chip('idle', o ? 'No limit, outside the data' : 'No limit') : chip('idle', 'Outside the data');
  };
  const plate = () => {
    const host = q('#fplateBody'); if (!host) return;
    if (!fc()) { host.innerHTML = '<div class="hint">Off. Switch on Face plate check in the inputs' + (cfg().feed ? '' : '. It needs feed pressures') + '.</div>'; return; }
    const t = C.task('fplate', 'injector_face', {}, { run: true, label: 'Injector face plate', stage: 'injector' }), d = t && t.d; if (!d) { host.innerHTML = wait(t); return; }
    const S = d.summary, why = [...new Set(d.cases.flatMap(c => ((d.verdicts || {})[c] || {}).outside || []))];
    host.innerHTML = ot(['Heat flux on the face', 'MW/m²', 'Hot face, ' + KU(), 'Fuel side, ' + KU(), ''], d.cases.map(c => { const v = S['face_' + c + '_T_max']; return [CASE[c] || H(c), fmt(S['face_' + c + '_q_mean'] / 1e6, 2), T(v), T(S['face_' + c + '_T_back_max']), verdict((d.verdicts || {})[c])]; }))
      + (d.limit_note ? '<div class="hint">' + H(C.unitText(d.limit_note.charAt(0).toUpperCase() + d.limit_note.slice(1))) + '.</div>' : '')
      + (why.length ? '<div class="hint">Outside the data: ' + H(C.unitText(why.join(', and '))) + '.</div>' : '')
      + kv([['Fuel temperature rise behind the plate', fmt(KIND.dT.to(S.face_fuel_rise), 1), ku('dT'), 'injector-face', 'solve', ''], ['Time to settle', S.face_time_constant == null ? '-' : fmt(S.face_time_constant, 2), S.face_time_constant == null ? '' : 's', 'injector-face', 'solve', ''], ['Plate material', H(String(d.material).replace(/_/g, ' ')), '', 'injector-face', 'idle']]) + flags(d);
  };

  /* ---- forms that run on a button ---- */
  const fld = (id, lab, unit, ph) => '<label>' + lab + (unit ? ', ' + unit : '') + '<input type="text" class="txt" data-r13="' + id + '" inputmode="decimal" size="7" value="' + H(IN[id] == null ? '' : IN[id]) + '"' + (ph ? ' placeholder="' + ph + '"' : '') + '></label>';
  const IN = A.r13 = { soak: '60', concept: 'heat_sink', wall: '', burn: '5', emis: '', lim: '' };
  const read = id => { const s = String(IN[id] == null ? '' : IN[id]).trim(); if (!s) return null; const v = Number(s); return isFinite(v) && v > 0 ? v : NaN; };
  const old = (t, id) => (t && t.key !== engine.key() + JSON.stringify(A[id] || {}) ? '<div class="hint">Out of date: the design changed since this run. Run it again.</div>' : '');

  const soakForm = () => '<div class="act">' + fld('soak', 'Time after cut-off', 's') + '<button class="bt sm def" id="soak-run">Run soak-back</button><span class="hint" id="soak-msg"></span></div>';
  const soak = () => {
    const host = q('#soakBody'); if (!host) return; const f = q('#soakForm'); if (f && !f.firstChild) f.innerHTML = soakForm();
    const t = A.tk.soak, b = q('#soak-run'); if (b) b.disabled = !!(t && t.busy) || !cfg().cooling;
    if (!cfg().cooling) { host.innerHTML = '<div class="hint">Needs a cooling circuit.</div>'; return; }
    if (!t) { host.innerHTML = '<div class="hint">Not run. About 20 s.</div>'; return; } if (!t.d) { host.innerHTML = wait(t); return; }
    const d = t.d, B = d.bounds, F = B.fast, L = B.slow, s = (k, f_) => [f_(F.summary[k]), f_(L.summary[k])], sec = v => (v == null ? 'not reached' : fmt(v, 1) + ' s');
    host.innerHTML = old(t, 'soakP') + ot(['', 'Fast boiling', 'Slow boiling'], [['Coolant boiled off'].concat(s('boiled_fraction', v => fmt(100 * v, 0) + ' %')), ['Mass boiled off, g'].concat(s('boiled_g', v => fmt(v, 1))), ['First part of the jacket dry after'].concat(s('dry_start_s', sec)), ['Vapour flow, peak, g/s'].concat(s('vapour_rate_max_g_s', v => fmt(v, 1))), ['Closeout, peak, ' + KU()].concat(s('T_closeout_max_K', T)), ['Metal at the end, peak, ' + KU()].concat(s('T_metal_end_max_K', T))])
      + '<div id="soak-T"></div><div id="soak-m"></div>' + flags(d);
    const tip = x => fmt(x, 1) + ' s after cut-off';
    C.chart(q('#soak-T'), { h: 160, series: [{ n: 'Liner, fast', c: '--s2', x: F.t, y: F.T_wc_max }, { n: 'Liner, slow', c: '--s2', x: L.t, y: L.T_wc_max, dash: '5 4' }, { n: 'Closeout, fast', c: '--s1', x: F.t, y: F.T_closeout_max }, { n: 'Closeout, slow', c: '--s1', x: L.t, y: L.T_closeout_max, dash: '5 4' }], xlo: 0, unit: KU(), dec: 0, tipTitle: tip });
    C.chart(q('#soak-m'), { h: 120, series: [{ n: 'Liquid, fast', c: '--s7', x: F.t, y: F.liquid_fraction.map(v => 100 * v) }, { n: 'Liquid, slow', c: '--s7', x: L.t, y: L.liquid_fraction.map(v => 100 * v), dash: '5 4' }], xlo: 0, ylo: 0, yhi: 100, unit: '%', dec: 0, xlab: 'time after cut-off, s', tipTitle: tip });
  };
  const runSoak = () => { const v = read('soak'), m = q('#soak-msg'); if (!v || v > 3600) { m.textContent = 'Time: above 0 and up to 3600 s.'; return; } m.textContent = ''; A.soakP = { time: v }; delete A.tk.soak; C.task('soak', 'soak_back', A.soakP, { run: true, label: 'Soak-back', stage: 'cooling' }); soak(); };

  const CON = [['heat_sink', 'Heat sink'], ['radiation', 'Radiation-cooled'], ['ablative', 'Ablative']];
  /* the form starts from the design's own block and again when the block or the display units change. What it shows is what runs. */
  const blk = () => cfg().uncooled || null, tk3 = b => [b.thickness.chamber, b.thickness.throat, b.thickness.exit], even = b => !b.thickness.points && new Set(tk3(b)).size === 1;
  const varied = () => { const b = blk(); return b && IN.concept === b.concept && !even(b) ? (b.thickness.points ? 'as designed' : tk3(b).map(v => num(KIND.Lmm.to(v))).join(', ')) : ''; };
  const num = v => String(+v.toPrecision(4)), wall0 = c => num(KIND.Lmm.to(c === 'radiation' ? 1e-3 : 0.01));
  const seed = () => {
    const b = blk(), k = JSON.stringify(b) + ku('Lmm') + ku('T'); if (IN.seed === k) return false; IN.seed = k;
    IN.concept = b ? b.concept : 'heat_sink'; fill(); return true;
  };
  const fill = () => {
    const b = blk(); if (!b || b.concept !== IN.concept) { IN.wall = wall0(IN.concept); if (!b) Object.assign(IN, { burn: '5', emis: '', lim: '' }); return; }
    IN.wall = even(b) ? num(KIND.Lmm.to(b.thickness.chamber)) : ''; IN.burn = num(b.burn); IN.emis = b.emissivity == null ? '' : num(b.emissivity); IN.lim = b.T_limit == null ? '' : num(KIND.T.to(b.T_limit));
  };
  const uncForm = () => {
    return '<div class="act"><label>Wall<select class="txt" data-r13="concept">' + CON.map(c => '<option value="' + c[0] + '"' + (c[0] === IN.concept ? ' selected' : '') + '>' + c[1] + '</option>').join('') + '</select></label>' + fld('wall', 'Thickness', ku('Lmm'), varied()) + (IN.concept === 'radiation' ? '' : fld('burn', 'Burn', 's'))
      + (IN.concept === 'ablative' ? '' : fld('emis', 'Emissivity', '', IN.concept === 'radiation' ? 'required' : 'none') + fld('lim', 'Limit', KU(), 'material')) + '<button class="bt sm def" id="unc-run">Run</button><span class="hint" id="unc-msg"></span></div>';
  };
  const uncooled = () => {
    const host = q('#uncBody'); if (!host) return; const f = q('#uncForm'), again = seed(); if (f && (again || !f.firstChild)) f.innerHTML = uncForm();
    const t = A.tk.uncooled, b = q('#unc-run'); if (b) b.disabled = !!(t && t.busy);
    if (!t) { host.innerHTML = '<div class="hint">Not run. The same engine with a plain wall in place of the jacket.</div>'; return; } if (!t.d) { host.innerHTML = wait(t); return; }
    const d = t.d, S = d.summary, P = d.profile, rows = [], add = (k, lab, v, u) => { if (S[k] != null) rows.push([lab, v(S[k]), u, 'uncooled', 'solve', '']); };
    add('unc_T_max', 'Hottest bore', T, KU()); add('unc_T_outer_max', 'Outer surface, peak', T, KU()); add('unc_T_equalised_max', 'Wall after the heat has spread, peak', T, KU()); add('unc_time_to_limit', 'Limit reached after', v => fmt(v, 2), 's'); add('unc_limit_margin', 'Below the limit by', v => fmt(KIND.dT.to(v), 0), ku('dT'));
    add('unc_char_depth', 'Char depth', mm, ku('Lmm')); add('unc_char_margin', 'Wall left under the char', mm, ku('Lmm')); add('unc_erosion_high', 'Throat erosion, up to', mm, ku('Lmm'));
    const u = d.used, um = u ? u.thickness_mm.map(v => num(KIND.Lmm.to(v / 1e3))) : [];
    const used = u ? '<div class="hint">Run with: ' + H(CON.find(c => c[0] === u.concept)[1].toLowerCase()) + ', wall ' + (u.along_the_axis ? 'thickness as designed' : (new Set(um).size === 1 ? um[0] : um.join(', ')) + ' ' + ku('Lmm')) + (u.material ? ', ' + H(u.material.replace(/_/g, ' ')) : '')
      + (u.concept === 'radiation' ? '' : ', burn ' + num(u.burn) + ' s') + (u.concept === 'heat_sink' ? ', start at ' + T(u.T_start) + ' ' + KU() : '') + (u.concept === 'ablative' ? '' : u.emissivity == null ? ', no radiation outside' : ', emissivity ' + num(u.emissivity)) + (u.concept === 'ablative' ? '' : u.T_limit == null ? ', limit from the material data' : ', limit ' + T(u.T_limit) + ' ' + KU()) + '.</div>' : '';
    /* the model decides (heat.uncooled.verdict): above the material data nothing passes, above melting everything fails */
    const W = d.verdict, vd = !W ? '' : '<div class="act">' + (W.status === 'pass' ? chip('pass', 'Below the limit') : W.status === 'fail' ? chip('fail', W.basis === 'melting' ? 'Melts' : 'Over the limit') : chip('idle', 'Not checked')) + (W.why ? '<span class="hint">' + H(C.unitText(W.why)) + '.</span>' : '') + '</div>';
    host.innerHTML = old(t, 'uncP') + used + vd + kv(rows) + '<div id="unc-x"></div><div id="unc-t"></div>' + flags(d);
    const m = C.model, x = P.map(r => r.x_mm), ser = [['T_bore_K', 'Bore', '--s2'], ['T_outer_K', 'Outer', '--s1'], ['T_equalised_K', 'Spread out', '--s3']].filter(a => P[0] && P[0][a[0]] != null).map(a => ({ n: a[1], c: a[2], x, y: P.map(r => r[a[0]]) }));
    if (ser.length) C.chart(q('#unc-x'), { h: 160, series: ser, xlo: m ? m.xmin : undefined, xhi: m ? m.xmax : undefined, unit: KU(), dec: 0, xlab: 'x, mm from throat', sync: true, tipTitle: v => 'x ' + fmt(v, 1) + ' mm' });
    if (d.history) C.chart(q('#unc-t'), { h: 140, series: [{ n: 'Bore, peak', c: '--s2', x: d.history.t, y: d.history.T_bore_max }, { n: 'Outer, peak', c: '--s1', x: d.history.t, y: d.history.T_outer_max }], xlo: 0, unit: KU(), dec: 0, xlab: 'burn time, s', tipTitle: v => fmt(v, 2) + ' s' });
  };
  const runUnc = () => {
    const m = q('#unc-msg'), c = IN.concept, w = read('wall'), b = read('burn'), e = read('emis'), l = read('lim'), p = { concept: c };
    if (!w && !(w === null && varied())) { m.textContent = 'Give the wall thickness.'; return; } if (w) p.thickness_mm = KIND.Lmm.from(w) * 1e3;
    if (c !== 'radiation') { if (!b || b > 600) { m.textContent = 'Burn: above 0 and up to 600 s.'; return; } p.burn = b; }
    if (c !== 'ablative') {
      if (c === 'radiation' && e == null) { m.textContent = 'Give the emissivity of the outer surface. None is assumed.'; return; }
      if (e != null) { if (!(e <= 1)) { m.textContent = 'Emissivity: above 0 and up to 1.'; return; } p.emissivity = e; } else p.emissivity = null;
      p.T_limit = null; if (l != null) { if (!isFinite(l)) { m.textContent = 'The limit needs to be a number.'; return; } p.T_limit = KIND.T.from(l); }
    }
    m.textContent = ''; A.uncP = p; delete A.tk.uncooled; C.task('uncooled', 'uncooled_chamber', p, { run: true, label: 'Chamber without a jacket', stage: 'cooling' }); uncooled();
  };
  document.addEventListener('click', e => { if (e.target.closest('#soak-run')) runSoak(); if (e.target.closest('#unc-run')) runUnc(); });
  document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.r13; if (k && k !== 'concept') IN[k] = e.target.value; });
  document.addEventListener('change', e => { if (e.target.dataset && e.target.dataset.r13 === 'concept') { IN.concept = e.target.value; fill(); q('#uncForm').innerHTML = uncForm(); } });

  /* ---- the tree entries of these cards ---- */
  const got = id => (C.taskData && C.taskData(id)) || null, busy = id => () => !!(A.tk[id] && A.tk[id].busy), run_ = id => { const t = A.tk[id]; return t && t.d && !old(t, id === 'soak' ? 'soakP' : 'uncP') ? t.d : null; }, stale = id => { const t = A.tk[id]; return t && t.d && old(t, id === 'soak' ? 'soakP' : 'uncP') ? ['stale', 'Inputs changed since this run'] : null; };
  const flip = (is, name, run) => ({ get label() { return is() ? 'Switch ' + name + ' off' : 'Switch ' + name + ' on'; }, run: () => { run(is() ? 'off' : 'on'); C.noteChange(); } });
  C.branch('2.8', { act: flip(faOn, 'the finite-area chamber', v => OP.sets['gas.fa'](v)), key: () => { const d = got('gasprod'); return d ? 'M ' + fmt(d.finite_area.mach, 3) : ''; } });
  C.branch('2.9', { act: { label: 'Save as CSV', run: () => saveText(csvOf(['check', 'value', 'low', 'high', 'unit', 'status', 'source'], got('rules').rows.map(r => [r.check, r.value, r.low, r.high, r.unit, r.status, r.source])), 'sizing-checks.csv'), off: () => (got('rules') ? '' : 'Calculating') },
    key: () => { const d = got('rules'), n = d ? d.rows.filter(r => /^(below|above)$/.test(r.status)).length : 0; return d ? (n ? n + ' outside' : 'inside') : ''; } });
  C.branch('4.6/soak', { act: { label: 'Run soak-back', doing: 'Running', run: runSoak, busy: busy('soak') }, about: () => 'Coolant left in the jacket after cut-off, and the wall it cools', st: () => stale('soak'),
    key: () => { const d = run_('soak'), v = d && d.bounds.fast.summary.dry_start_s; return !d ? '' : v == null ? 'stays wet' : 'dry ' + fmt(v, 1) + ' s'; } });
  C.branch('4.14', { act: { label: 'Run the plain wall', doing: 'Running', run: runUnc, busy: busy('uncooled') }, key: () => { const d = run_('uncooled'), v = d && d.summary.unc_T_max; return v == null ? '' : T(v) + ' ' + KU(); },
    st: () => { const d = run_('uncooled'), w = d && d.verdict; return !w ? stale('uncooled') : w.status === 'pass' ? ['pass', 'Below the limit'] : w.status === 'fail' ? ['fail', C.unitText(w.why || (w.basis === 'melting' ? 'Melts' : 'Over the limit'))] : ['warn', C.unitText(w.why || 'Not checked')]; } });
  C.branch('6.11', { act: Object.assign(flip(() => !!fc(), 'the face plate check', v => OP.sets['face.on'](v)), { off: () => (!cfg().feed ? 'Needs feed pressures' : !(cfg().injector || cfg().orifice_injector) ? 'No injector' : '') }),
    key: () => { const d = fc() && got('fplate'), v = d && d.summary.face_mid_T_max; return v == null ? '' : T(v) + ' ' + KU(); },
    st: () => { const d = fc() && got('fplate'); if (!d) return fc() ? ['warn', 'NOT CHECKED: the face plate has not run for these inputs'] : null; const v = d.cases.map(c => (d.verdicts || {})[c]).filter(Boolean), n = v.filter(x => x.status === 'fail').length; return n ? ['fail', 'The hot face is over its limit in ' + n + ' of ' + d.cases.length + ' cases'] : v.length === d.cases.length && v.every(x => x.status === 'pass') ? ['pass', 'Within the limit in every case'] : ['warn', 'Not checked in every case']; } });

  C.CARDS = Object.assign(C.CARDS || {}, { products, expand, rules, fplate: plate, soak, uncooled });          // tests/cae_cards.js runs them by name

  /* ---- mount: after every script has loaded, so a stage rewritten in another file keeps the cards ---- */
  const mount = (stage, cards, upd) => {
    const S = ST[stage]; if (!S) return; const h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => cards() + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) upd.forEach(f => { try { f(); } catch (e) { console.error(e); } }); return r; };
  };
  setTimeout(() => {
    mount('combustion', () => card('sec-products', 'gas-products', 'Combustion products', 'mole fractions along the nozzle', '<div id="prodBody"></div>'), [products]);
    mount('nozzle', () => card('sec-expand', 'finite-area', 'Chamber Mach number and freeze point', '', '<div id="expandBody"></div>') + card('sec-rules', 'sizing-rules', 'Sizing checks', 'the design against published ranges', '<div id="rulesBody"></div>'), [expand, rules]);
    mount('injector', () => card('sec-fplate', 'injector-face', 'Face plate', 'heat flux and steady temperature', '<div id="fplateBody"></div>', badge()), [plate]);
    mount('cooling', () => card('sec-soak', 'soak-back', 'Soak-back after cut-off', 'coolant left in the jacket', '<div id="soakForm"></div><div id="soakBody"></div>', badge()) + card('sec-uncooled', 'uncooled', 'Chamber without a jacket', 'for short fires', '<div id="uncForm"></div><div id="uncBody"></div>', badge()), [soak, uncooled]);
  }, 0);
})(CAE);
