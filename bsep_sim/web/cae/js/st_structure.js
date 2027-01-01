// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 5 Structure, native. Replaces the round-1 page of stages3.js (same section ids, so the tree still scrolls to them).
   Design point: checks at a glance, hot-face stress against yield, Bree diagram, life against requirement, liner-thickness window, survival checks
   (proof and burst, buckling, creep, throat growth, trapped liquid), printed-IN718 condition, 2-D wall cell, three-fire check, inputs as chip rows.
   Start-up and Shutdown: the transient solver frames (js/cases.js). Three fires: the verdict table and the per-fire rows.
   Tasks: stress, fig_stress, survival, survival_printed, wall2d, fig_sweep, three_fires, three_fires_cycles (server/st_tasks.py), transient. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, CHIPW, A, wk, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, busyNote } = C, ST = C.STAGE;
  const T1_ = () => engine.s.t1, T2_ = () => engine.s.t2, tkey = () => engine.key();
  const nf = (v, d) => (isNum(v) ? fmt(v, d == null ? (Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 10 ? 1 : 2) : d) : 'n/a');
  const pk = Pa => (isNum(Pa) ? kd('P', Pa, 1) : 'n/a'), uP = () => ku('P');
  const SC = C.stx = { tm: null };
  const VERDICT = { yes: ['pass', 'Passes'], no: ['fail', 'Fails'], 'cannot say': ['warn', 'Cannot say'] };

  /* ---- inputs: every structures input as a chip row. Requirements are Limits, the rest Fixed. ---- */
  C.ROWS.structure = [
    { k: 'fires', lab: 'Fires required', path: 'structures.required_cycles', kind: '', int: 1, opt: 1, wk: 'three-fires', asLimit: 1 },
    { k: 'sf', lab: 'Yield factor required', path: 'structures.required_sf_yield', kind: '', opt: 1, wk: 'stress', asLimit: 1 },
    { k: 'meop', lab: 'MEOP, gauge', path: 'structures.meop_g', kind: 'P', basis: 'g', opt: 1, wk: 'st-proof-burst' },
    { k: 'rv', lab: 'Relief valve opens at, gauge', path: 'structures.relief_g', kind: 'P', basis: 'g', opt: 1, ph: 'none', noVar: 1, wk: 'st-proof-burst' },
    { k: 'pf', lab: 'Proof factor', path: 'structures.proof_factor', kind: '', opt: 1, ph: '1.5 (default)', def: 1.5, wk: 'st-proof-burst' },
    { k: 'bf', lab: 'Burst factor', path: 'structures.burst_factor', kind: '', opt: 1, ph: '2.5 (default)', def: 2.5, wk: 'st-proof-burst' },
    { k: 'pr', lab: 'Printed condition', path: 'structures.printed', type: 'choice', wk: 'st-printed' },
    { k: 'nf', lab: 'Fires, creep screen', path: 'structures.n_fires', kind: '', int: 1, opt: 1, wk: 'st-creep' },
    { k: 'bt', lab: 'Burn time', path: 'structures.burn_time', kind: '', unit: 's', opt: 1, wk: 'st-creep' },
    { k: 'co', lab: 'Outer wall thickness', path: 'structures.closeout_thickness', kind: 'Lmm', dp: 3, wk: 'stress' },
    { k: 'ts', lab: 'Start wall T', path: 'structures.T_start', kind: 'T', opt: 1, wk: 'stress' },
    { k: 'cond', lab: 'Tensile data', path: 'structures.tensile_condition', type: 'choice', wk: 'allowables', choices: () => (/718/.test((engine.cfg || {}).liner || '') ? TENSILE : null) }];
  /* the tensile tables held for IN718 (structures/allowables.py). Another liner brings its own data and has no choice here */
  var TENSILE = [['wrought_Haynes_plate', 'Wrought plate, Haynes'], ['wrought_Haynes_sheet', 'Wrought sheet, Haynes'], ['wrought_SM_T19', 'Wrought, Special Metals table 19'], ['wrought_SM_T20', 'Wrought, Special Metals table 20'], ['lpbf_STDA_Li2024', 'LPBF, solution and aged, to 923 K'], ['lpbf_ST_Li2024', 'LPBF, solution treated, to 923 K'], ['lpbf_AB_Li2024', 'LPBF, as built, to 923 K']];
  const rs0 = C.rowState; C.rowState = r => (r.asLimit ? 'limit' : rs0(r));
  if (typeof CHOICE_WORDS === 'object') Object.assign(CHOICE_WORDS, { wrought: 'Wrought table', lpbf_HIP_HT_Sufiiarov2022: 'LPBF, HIP and heat treated', lpbf_STDA_Li2024: 'LPBF, solution and aged', lpbf_ST_Li2024: 'LPBF, solution treated', lpbf_AB_Li2024: 'LPBF, as built' });

  /* ---- the life field in the viewport: creep fraction plus fatigue fraction where a fatigue life is held ---- */
  const bm = C.buildModel;
  C.buildModel = () => {
    const m = bm(); if (!m) return m; m.ranges.life = [0, 1];
    const L = A.stLife && A.stLife.key === tkey() ? A.stLife : null;
    if (m.F && L) { const v = m.F.x.map(x => C.interp(L.x, L.v, x)); m.F.life = v; const hi = Math.max(...v, 1e-6), t = niceTicks(0, hi, 5); m.ranges.life = [0, Math.max(hi, t[t.length - 1])]; }
    return m;
  };
  const buildLife = () => {
    const sv = C.taskData('st-surv'), fs = A.figStress && A.figStress.key === tkey() ? A.figStress.d : null; if (!sv || !sv.assessed || !fs) return;
    const g = fs.stations, cr = sv.creep, nF = REQ();
    const [x, ...r] = [cr.x_mm], v = x.map((xx, i) => (cr.fraction_liner[i] || 0) + (() => { const [gx, gl] = C.sorted(g.x_mm, g.life.map(u => (u == null ? NaN : u))); const l = C.interp(gx, gl, xx); return isNum(l) && l > 0 ? nF / l : 0; })());
    A.stLife = { key: tkey(), x, v };
  };

  SC.survDone = () => { buildLife(); C.buildModel(); C.drawView(); };

  /* ---- layout ---- */
  const REQ = () => { const s = engine.cfg.structures || {}; return Math.max(s.required_cycles || 0, s.n_fires || 0) || 3; };          /* the larger of the two counts, as in structures/checks.py */
  const glance = (st, label, wkid, v, u, note, sec, word) => '<tr' + (sec ? ' data-goto="' + sec + '" style="cursor:pointer"' : '') + '><td style="width:20px"><span style="display:block;width:14px;height:14px">' + GL[st] + '</span></td><td class="sy">' + wk(wkid, label) + (note ? '<div class="hint" style="padding:0">' + H(note) + '</div>' : '') + '</td><td class="v"><b>' + v + '</b><u>' + (u || '') + '</u></td><td class="s" style="width:76px">' + (word || C.STATE.WORD[st]) + '</td></tr>';
  const caseBar = () => A.cs === 'Design point' ? '' : '<div class="cs-note">Case: ' + H(A.cs) + '. <a data-act-case="Design point">Back to Design point</a></div>';

  const bareCard = () => card('sec-ststart', 'stress', 'This design has no structures check', '', '<div class="hint">NOT CHECKED. A structures check compares the stress of the cooled wall with its strength. It needs an outer wall and a strength table, and starts from:</div><ul class="hint"><li>an outer wall of 1 mm</li><li>wrought IN718 plate, Haynes data</li></ul><div class="act"><button class="bt sm def mainact" id="addSt">Add a structures check</button></div>');
  const designHTML = () => skeleton(
    bareCard() + C.coolStart.html() + C.STR.loads() + card('sec-glance', 'stress', 'Checks at a glance', 'click a row for its section', '<div id="glance"></div>')
    + C.STR.worst() + card('sec-stress', 'fig-stress-allow', 'Hot-face stress against yield', 'components along the engine', '<div id="ch-sig"></div><div id="sigTbl"></div>', '<span class="lgb" id="sig-leg"></span>')
    + card('sec-util', 'stress', 'Utilisation', 'hot-face von Mises over yield. Above 1 the hot face yields, in each fire if the Melan ratio is above 1 too', '<div id="ch-util"></div><div id="utilTbl"></div>')
    + card('sec-bree', 'fig-bree', 'Bree diagram', 'every station. Pressure stress over yield across, thermal stress over yield up', '<div id="ch-bree"></div>', '<span class="hint" style="padding:0">injector end light, exit dark, throat ringed</span>')
    + card('sec-window', 'fig-thick-window', 'Liner thickness window', 'stress and yield at the throat against liner thickness', '<div id="ch-win"></div>')
    + card('sec-printed', 'st-printed', 'Printed IN718 condition', 'pick a row to use it. Strength ratios to the wrought table', '<div id="printedBody"></div>')
    + card('sec-fe', 'fig-xs-strip', 'Wall cell', 'finite elements of one channel with half a rib on each side', '<div id="feBody"></div><div class="meshchk" data-mesh="wall"></div>')
    + C.STR.fe4() + card('sec-sector', 'sector-3d', '3-D sector', 'one channel pitch with its helix, beside the 2-D cell', '<div class="act"><label>x from the throat, <span id="s3u">' + ku('Lmm') + '</span> <input class="txt" id="s3x" placeholder="hottest" inputmode="decimal" style="width:64px"></label><label><input type="checkbox" id="s3fine"> Finer mesh, about twice as slow</label><button class="bt sm def mainact" id="s3run">Solve the sector</button><label>Input files for <select id="s3solver"><option value="abaqus">Abaqus</option><option value="calculix">CalculiX</option></select></label><button class="bt sm" id="s3decks">Solve and save the files</button><span class="hint" id="s3msg"></span></div><div id="s3pic" hidden></div><div id="s3out"></div><div id="ch-s3"></div><div class="meshchk" data-mesh="sector"></div>')
    + C.STR.lifeSum() + card('sec-fires', 'three-fires', 'Three fires', 'cyclic elastic-plastic slice, three fires of 5 s, about 2 min', '<div id="tfBody"></div>')
    + chartCard('sec-tf1', 'three-fires', 'Plastic strain range per fire', 'hot face, each station and property bracket', 'tf-c1') + chartCard('sec-tf2', 'three-fires', 'Ductility used, running total', '1 is used up', 'tf-c2')
    + card('sec-life', 'fig-fatigue', 'Life against requirement', 'fires to failure along the engine', '<div id="ch-life"></div>')
    + C.STR.margins() + card('sec-stlist', 'st-checklist', 'All checks of the pressure parts', 'a check without its inputs or data is never a pass', '<div id="listBody"></div>') + card('sec-split', 'st-checklist', 'Load split while firing', 'primary and secondary stress of each part of the wall', '<div id="splitBody"></div>')
    + card('sec-checks', 'st-proof-burst', 'Proof and burst', '', '<div id="survBody"></div>') + card('sec-buck', 'st-buckling', 'Buckling under the coolant pressure', '', '<div id="buckBody"></div>') + card('sec-creep', 'st-creep', 'Creep over the fires', '', '<div id="creepBody"></div>')
    + card('sec-throat', 'st-throat-growth', 'Throat growth while firing', '', '<div id="growBody"></div>') + card('sec-trap', 'st-trapped', 'Liquid closed into the jacket after cut-off', '', '<div id="trapBody"></div>') + C.STR.joints() + C.STR.model3d(),
    inspector() + '<div class="panelbox" id="sec-res"><div id="results"></div></div><div class="panelbox"><div id="flags" style="padding:6px 0"></div></div>');

  const transHTML = () => skeleton(C.coolStart.html() + caseBar()
    + card('sec-case', 'transient', A.cs, 'transient solver, circuit 0. The viewport and the charts follow the time bar', '<div id="csHead"></div>')
    + chartCard('cs-along', 'wall-temp', 'Temperature along the engine', 'at the time on the bar', 'cs-ch-x')
    + chartCard('cs-time', 'transient', 'Peak temperatures against time', 'click to move the time bar', 'cs-ch-t')
    + chartCard('cs-flow', 'transient', 'Chamber pressure and coolant flow', 'fractions of the steady values', 'cs-ch-f')
    + card('cs-stress', 'stress', 'Stress during ' + (A.cs === 'Start-up' ? 'start-up' : 'shutdown'), '', '<div id="cs-stress-b"></div>')
    + card('cs-surv', 'st-buckling', 'Survival checks for this case', 'from the survival checks, same hardware', '<div id="cs-surv-b"></div>'),
    inspector() + '<div class="panelbox" id="sec-res"><div id="results"></div></div><div class="panelbox"><div id="flags" style="padding:6px 0"></div></div>');

  const firesHTML = () => skeleton(C.coolStart.html() + caseBar()
    + card('sec-fires', 'three-fires', 'Three fires', 'cyclic elastic-plastic slice, three fires of 5 s, 2 to 3 minutes', '<div id="tfBody"></div>')
    + chartCard('tf-ch1', 'three-fires', 'Plastic strain range per fire', 'hot face, each station and property bracket', 'tf-c1')
    + chartCard('tf-ch2', 'three-fires', 'Ductility used, running total', 'ratchet exhaustion. 1 is used up', 'tf-c2')
    + card('tf-sum', 'stress', 'Wall screen next to it', 'elastic screen at the same wall', '<div id="glance"></div>'),
    inspector() + '<div class="panelbox" id="sec-res"><div id="results"></div></div><div class="panelbox"><div id="flags" style="padding:6px 0"></div></div>');

  const kindCase = () => ({ 'Start-up': 'startup', Shutdown: 'shutdown', 'Three fires': 'fires' })[A.cs] || 'design';

  ST.structure = {
    html: () => ({ design: designHTML, startup: transHTML, shutdown: transHTML, fires: firesHTML })[kindCase()](),
    update() {
      if (A.tk.tf && A.tk.tf.d && SC.tfFetched !== A.tk.tf.t0) { SC.tfFetched = A.tk.tf.t0; delete A.tk['st-tfc']; }
      q('#banner').innerHTML = C.banner(); C.fillInspector('structure'); const t1 = T1_(); if (!t1) return;
      if (!engine.cfg.structures) { C.STR.instead('<div class="empty">NOT CHECKED: this design has no structures block. <button class="bt sm" id="addSt">Add a structures check</button></div>'); return; }
      if (!engine.ready2()) { C.STR.instead(emptyMsg(C.coolWait('Waiting for the cooling run'))); return; }
      const t = C.task('stress', 'stress', {}, { run: !C.STR.stopped('stress'), label: 'Structural wall screen', stage: 'structure', done: () => { A.ran.structure = { sig: C.sigs() }; } });
      const f = C.task('fig-stress', 'fig_stress', {}, { run: !C.STR.stopped('fig-stress') && !!(t && t.d && t.d.summary.structures_ok), label: 'Stress figures', stage: 'structure', done: d => { A.figStress = { key: tkey(), d }; } });
      if (f && f.d) A.figStress = { key: tkey(), d: f.d };
      clearTimeout(SC.tm); const key0 = tkey();
      SC.tm = setTimeout(() => {
        if (tkey() !== key0 || A.stage !== 'structure' || A.mode !== 'design') return; const sp = (id, name, p, label, done) => (C.STR.stopped(id) ? null : C.task(id, name, p, { run: true, label, stage: 'structure', done })), on = x => { const e = q(x); return !!(e && e.offsetParent); };      /* a job that was cancelled waits for its button */
        sp('st-surv', 'survival', {}, 'Pressure checks', SC.survDone);
        if (on('#feBody') && T2_() && T2_().summary && T2_().summary.T_wg_max_x_mm != null) sp('st-fe', 'wall2d', { x_mm: [SC.feX != null ? SC.feX : T2_().summary.T_wg_max_x_mm] }, 'Wall cell FE');
        if (on('#feL')) sp('st-line', 'wall_line', {}, 'Wall along the engine');
        if (on('#ch-win') && t && t.d) sp('st-win', 'fig_sweep', { var: 'wall', values: [0.6, 0.8, 1, 1.2, 1.4, 1.7, 2] }, 'Liner thickness window');
        if (!noTask('three_fires')) sp('st-tfc', 'three_fires_cycles', { case: SC.tfCase || 'asis' }, 'Three-fire results on file');
        if (kindCase() === 'startup' || kindCase() === 'shutdown') C.cases.ensure();
      }, 500);
      this.side(t);
      const k = kindCase();
      if (k === 'design') { this.glance(t); this.charts(t, f); this.window(); this.survival(); this.printed(); this.fe(); this.tf(); this.sector(); if (C.meshDraw) C.meshDraw(); if (q('#tf-c1') && q('#tf-c1').offsetParent) this.tfCharts(); C.STR.draw(t, f && f.d ? f.d : null); }
      else if (k === 'fires') { this.glance(t); this.tf(); this.tfCharts(); }
      else this.caseCharts();
    },
    cursor() {
      const x = A.cursor; const b = q('#ch-bree'); if (b && b.dataset.pts) { const pts = JSON.parse(b.dataset.pts), ring = q('#breeRing'); if (ring && x != null && pts.length) { let bi = 0; pts.forEach((p, i) => { if (Math.abs(p[0] - x) < Math.abs(pts[bi][0] - x)) bi = i; }); ring.setAttribute('cx', pts[bi][1]); ring.setAttribute('cy', pts[bi][2]); ring.setAttribute('display', ''); } }
    },

    /* ---------- side: results with solve chips, flags ---------- */
    side(t) {
      const sv = C.taskData('st-surv'), rows = [];
      if (t && t.d) { const s = t.d.summary; rows.push(['Yield factor, hot face', nf(s.min_sf_yield), '', 'stress'], ['Melan ratio, hot face', nf(s.max_melan_hot), '', 'stress'], ['Shakedown ratio', nf(s.max_shakedown_ratio), '', 'stress']); }
      if (sv && sv.assessed) rows.push(['MEOP used', pk(sv.meop_bar * 1e5), uP() + '(g)', 'st-proof-burst'], ['Recommended proof pressure', '<span style="color:var(--mod)">' + pk(sv.proof_bar * 1e5) + '</span>', uP() + '(g)', 'st-proof-burst'], ['Design burst pressure', pk(sv.burst_bar * 1e5), uP() + '(g)', 'st-proof-burst'], ['First yield in proof', pk(sv.first_yield_bar * 1e5), uP() + '(g)', 'st-proof-burst']);
      q('#results').innerHTML = rows.length ? rTable('Results', rows) : '<div class="hint">Results appear here when the checks finish.</div>';
      const fl = []; if (t && t.d) fl.push(...(t.d.flags || [])); if (sv && sv.flags) fl.push(...sv.flags);
      q('#flags').innerHTML = (t && t.d ? rTable('Data', (C.linerDataRows && C.linerDataRows()) || [['Tensile', H(String(t.d.conditions.tensile).replace(/_/g, ' ')), '', 'allowables', 'fixed'], ['Modulus', H(String(t.d.conditions.modulus).replace(/_/g, ' ')), '', 'allowables', 'fixed'], ['Expansion', H(String(t.d.conditions.expansion).replace(/_/g, ' ')), '', 'allowables', 'fixed']]) : '') + (fl.length ? '<details style="padding:2px 0 4px"><summary style="cursor:pointer;color:var(--ink2);padding:4px 0">Notes (' + fl.length + ')</summary><ul style="padding:2px 0 4px 14px;list-style:disc;color:#444;font-size:11px">' + fl.map(x => '<li>' + H(x) + '</li>').join('') + '</ul></details>' : '');
    },

    /* ---------- at a glance ---------- */
    glance(t) {
      const h = q('#glance'); if (!h) return;
      if (!t || !t.d) { h.innerHTML = emptyMsg(t && t.err ? H(t.err) : 'Running the wall screen, about 6 s') + busyNote(t); return; }
      const d = t.d, s = d.summary, c = d.conditions, sv = C.taskData('st-surv'), tfT = C.fresh('tf', { case: SC.tfCase || 'asis' }), tf = (tfT && tfT.d) || (C.taskData('st-tfc') && C.taskData('st-tfc').found ? C.taskData('st-tfc') : null), ok = s.structures_ok !== 0 && s.structures_ok !== false;
      if (!ok || !isNum(s.min_sf_yield)) { const no = CAE_FIX.noMetal(d.flags); h.innerHTML = '<div class="banner' + (no ? '">' + GL.warn : ' bad">' + GL.fail) + '<span>' + H(no ? CAE_FIX.screenRow(d.flags)[1] : (d.flags || [])[0] || 'The wall screen has no result for this design.') + '</span></div>'; return; }
      const sf = s.min_sf_yield, req = c.required_sf_yield, hot = s.max_melan_hot, shk = s.max_shakedown_ratio, rows = [
        glance(sf >= (req || 1) ? (s.structures_beyond_data ? 'idle' : 'pass') : (req ? 'fail' : 'warn'), 'Yield factor, hot face', 'stress', nf(sf), '', s.structures_beyond_data ? 'Strength, modulus or expansion is used beyond its data' : sf < 1 ? 'Below 1: the hot face yields ' + (hot <= 1 ? 'in the first fire, then stays elastic' : 'each fire') + ' (elastic screen)' : '', 'sec-stress', s.structures_beyond_data && sf >= (req || 1) ? 'NOT CHECKED' : null),
        glance(hot <= 1 ? (s.structures_beyond_data ? 'idle' : 'pass') : 'warn', 'Melan ratio, hot face', 'stress', nf(hot), '', hot > 1 ? 'Cyclic plasticity at the hot face' : '', 'sec-bree', s.structures_beyond_data && hot <= 1 ? 'NOT CHECKED' : null),
        glance(shk <= 1 ? (s.structures_beyond_data ? 'idle' : 'pass') : 'warn', 'Shakedown ratio', 'stress', nf(shk), '', '', 'sec-bree', s.structures_beyond_data && shk <= 1 ? 'NOT CHECKED' : null),
        lifeTile(s, d.fatigue)];
      if (sv && sv.assessed) {
        const b = sv.buckling, lig = Math.min(...['startup', 'steady', 'shutdown'].map(k => b[k].ligament.MS)), ring = Math.min(...['startup', 'steady', 'shutdown'].map(k => b[k].ring_on_ties.MS)), uns = Math.min(...['startup', 'steady', 'shutdown'].map(k => b[k].unsupported_liner.MS)), cr = sv.creep.liner_screen, crow = rowOf(sv, /^Creep/), tr = trapOf(sv), tile = (re, lab, id, v, sub) => { const r = rowOf(sv, re); return glance(CK[r.status], lab, id, v, '', (r.status === 'NOT CHECKED' ? r.why : sub) || '', 'sec-checks', r.status === 'NOT CHECKED' ? 'NOT CHECKED' : null); };
        rows.push(tile(/^Jacket.*proof/, 'Proof margin', 'st-proof-burst', nf(sv.min_MS_proof), 'Recommended proof ' + pk(sv.proof_bar * 1e5) + ' ' + uP() + '(g)'),
          tile(/^Jacket.*burst/, 'Burst margin', 'st-proof-burst', nf(sv.min_MS_burst), ''),
          tile(lig < ring ? /buckling between/ : /buckling as a ring/, 'Buckling margin, ligament and ring on ties', 'st-buckling', nf(Math.min(lig, ring)), uns < 0 ? 'The liner alone would buckle (margin ' + nf(uns) + '): it relies on the rib ties' : ''),
          glance(CK[crow.status], 'Creep life used, hot face', 'st-creep', isNum(cr.fraction) ? nf(cr.fraction * 100, cr.fraction < 0.1 ? 1 : 0) : 'n/a', isNum(cr.fraction) ? '%' : '', crow.why, 'sec-checks', crow.status === 'NOT CHECKED' ? 'NOT CHECKED' : null),
          glance(sv.checklist.verdict === 'FAIL' ? 'fail' : sv.checklist.verdict === 'PASS' ? 'pass' : 'warn', 'Pressure parts, all checks', 'st-checklist', sv.checklist.failed.length + ' failed', '', sv.checklist.not_checked.length ? sv.checklist.not_checked.length + ' not checked: ' + sv.checklist.not_checked.join(', ').toLowerCase() : '', 'sec-checks'),
          glance('idle', 'Throat growth, ring-restrained', 'st-throat-growth', nf(sv.throat_growth.eps_ring * 100, 2), '%', 'p_c ' + nf(sv.throat_growth.ring.dpc_frac * 100, 1) + ' %, thrust ' + nf(sv.throat_growth.ring.dthrust_frac * 100, 2) + ' %', 'sec-checks', 'Information'),
          tr ? glance(tr.over ? 'warn' : 'pass', 'Trapped liquid reaches MEOP after', 'st-trapped', nf(KIND.dT.to(tr.reach), 1), ku('dT'), tr.over ? 'Closed in after cut-off the jacket can pass MEOP: the soak-back bound is ' + nf(KIND.dT.to(tr.bound), 0) + ' ' + ku('dT') : '', 'sec-checks') : '');
      } else rows.push(glance(sv && sv.assessed === false ? 'idle' : 'idle', 'Survival checks', 'st-proof-burst', sv && sv.assessed === false ? 'n/a' : 'running', '', sv && sv.assessed === false ? sv.why : '', 'sec-checks', sv && sv.assessed === false ? 'NOT CHECKED' : null));
      if (noTask('three_fires')) rows.push(glance('idle', 'Three fires, as built', 'three-fires', 'Not checked', '', 'The check is not part of this version', 'sec-fires'));
      else if (tf) { const o = worstOverall(tf.rows); rows.push(glance(VERDICT[o][0], 'Three fires, as built', 'three-fires', VERDICT[o][1], '', 'Throat and hottest station, 2-D slice', 'sec-fires')); }
      h.innerHTML = '<table class="q">' + rows.join('') + '</table>';
    },

    /* ---------- design-point charts ---------- */
    charts(t, f) {
      const m = C.model; if (!m || !q('#ch-sig')) return; const xr = [m.xmin, m.xmax];      // a result may land after the page was left
      if (f && f.d) {
        const g = f.d.stations; q('#sig-leg').innerHTML = '';
        C.chart(q('#ch-sig'), { h: 220, series: [{ n: 'von Mises, hot face', c: '--mod', x: g.x_mm, y: g.vm_hot, w: 2.2 }, { n: 'Yield, local T', c: '--ink', x: g.x_mm, y: g.sy_hot, dash: '5 4', w: 1.4 }, { n: 'Thermal', c: '--s2', x: g.x_mm, y: g.sigma_th }, { n: 'Pressure', c: '--s1', x: g.x_mm, y: g.sigma_p }], xlo: xr[0], xhi: xr[1], ylo: 0, unit: 'MPa', sync: true, dec: 0, tipTitle: x => 'x ' + C.mmT(x, 1) });
        const ut = g.vm_hot.map((v, i) => (v != null && g.sy_hot[i] ? v / g.sy_hot[i] : null));
        C.chart(q('#ch-util'), { h: 190, series: [{ n: 'Utilisation', c: '--mod', x: g.x_mm, y: ut, w: 2 }], xlo: xr[0], xhi: xr[1], ylo: 0, limit: { y: 1, label: 'Yield' }, shade: { y0: 1, c: '--crit' }, sync: true, dec: 2, xlab: 'x, mm from throat', tipTitle: x => 'x ' + C.mmT(x, 1) });
        this.bree(f.d); this.life(f.d, t);
      } else { const s0 = t && t.d && t.d.summary, w = s0 && !s0.structures_ok ? 'No result: ' + H(CAE_FIX.noScreen(t.d.flags)) + '.' : f && f.err ? H(f.err) : 'Calculating'; ['#ch-sig', '#ch-util', '#ch-bree', '#ch-life'].forEach(i => { const e = q(i); if (e) e.innerHTML = emptyMsg(w); }); }
    },
    bree(d) {
      const host = q('#ch-bree'); if (!host) return; const st = d.stations, W = host.clientWidth || 600, Hh = Math.round(Math.max(280, Math.min(380, W * 0.42))), ml = 56, mr = 18, mt = 12, mb = 40;
      const pts = st.x_mm.map((xm, i) => ({ xm, X: st.bree_X[i], Y: st.bree_Y[i], T: st.T_wg[i] })).filter(p => isNum(p.X) && isNum(p.Y)); if (!pts.length) { host.innerHTML = emptyMsg('No stations with both stresses'); return; }
      const xm_ = Math.max(...pts.map(p => p.X)) > 0.5 ? 1.1 : 0.62, ym_ = Math.max(3, Math.min(12, Math.ceil(Math.max(...pts.map(p => p.Y), 2.4) * 1.05))), X = v => ml + v / xm_ * (W - ml - mr), Y = v => mt + (1 - v / ym_) * (Hh - mt - mb), n = pts.length;
      const ink2 = C.cv('--ink2'), grid = C.cv('--grid'), axis = C.cv('--axis'), crit = C.cv('--crit'), ink = C.cv('--ink');
      let s = [0, 1, 2, 3, 4, 6, 8, 10, 12].filter(v => v <= ym_).map(v => '<line x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(v) + '" y2="' + Y(v) + '" stroke="' + grid + '"/><text x="' + (ml - 8) + '" y="' + (Y(v) + 4) + '" text-anchor="end" class="tick" fill="' + ink2 + '">' + v + '</text>').join('')
        + [0, 0.25, 0.5, 0.75, 1].filter(v => v <= xm_).map(v => '<line x1="' + X(v) + '" x2="' + X(v) + '" y1="' + mt + '" y2="' + (Hh - mb) + '" stroke="' + grid + '"/><text x="' + X(v) + '" y="' + (Hh - mb + 16) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + v + '</text>').join('');
      let rc = ''; for (let v = 1 / ym_; v <= 0.5001; v += 0.005) rc += (rc ? 'L' : 'M') + X(v).toFixed(1) + ' ' + Y(Math.min(1 / v, ym_)).toFixed(1);
      s += '<clipPath id="brc"><rect x="' + ml + '" y="' + mt + '" width="' + (W - ml - mr) + '" height="' + (Hh - mt - mb) + '"/></clipPath><g clip-path="url(#brc)"><path d="M' + X(0) + ' ' + Y(0) + 'L' + X(1) + ' ' + Y(0) + 'L' + X(0) + ' ' + Y(1) + 'Z" fill="' + C.cv('--st-ok') + '" opacity=".1"/><path d="M' + X(0) + ' ' + Y(1) + 'L' + X(1) + ' ' + Y(0) + '" stroke="' + C.cv('--st-ok') + '" fill="none" stroke-width="1.4"/>'
        + '<path d="M' + X(0) + ' ' + Y(2) + 'L' + X(0.5) + ' ' + Y(2) + '" stroke="' + ink + '" fill="none" stroke-dasharray="5 4"/><path d="M' + X(0.5) + ' ' + Y(2) + 'L' + X(1) + ' ' + Y(0) + '" stroke="' + ink + '" fill="none"/><path d="' + rc + '" stroke="' + ink2 + '" fill="none" stroke-dasharray="2 3"/></g>';
      const rt = W - mr - 6, lb = (y, t) => '<text x="' + rt + '" y="' + Y(y) + '" text-anchor="end" class="lab" fill="' + ink2 + '">' + t + '</text>';
      const el_ = Math.max(0, 1 - xm_), sh_ = Math.max(0, Math.min(2, 4 - 4 * xm_)), in_ = xm_ > 0.5 && xm_ < 0.75;      /* each name between the two lines that bound its region at the right edge */
      s += lb(in_ ? el_ / 2 - 0.06 : 0.35, 'Elastic') + lb(in_ ? (el_ + sh_) / 2 - 0.06 : 1.5, 'Shakedown') + lb(Math.min(ym_ - 0.4, 3.0), 'Plastic cycling') + (xm_ > 0.9 ? lb(0.8, 'Ratcheting') : '');
      const thr = pts.reduce((b, p, i) => (Math.abs(p.xm) < Math.abs(pts[b].xm) ? i : b), 0), xy = [];
      pts.forEach((p, i) => { const px = X(Math.min(p.X, xm_)), py = Y(Math.min(p.Y, ym_)), o = 0.2 + 0.8 * i / Math.max(1, n - 1); xy.push([p.xm, +px.toFixed(1), +py.toFixed(1)]); s += '<circle data-x="' + p.xm + '" cx="' + px.toFixed(1) + '" cy="' + py.toFixed(1) + '" r="' + (i === thr ? 5.5 : 3.6) + '" style="fill:var(--mod);fill-opacity:' + o.toFixed(2) + ';stroke:' + (i === thr ? ink : 'none') + ';stroke-width:1.6;cursor:pointer"><title>x ' + C.mmT(p.xm, 0) + ': X ' + fmt(p.X, 2) + ', Y ' + fmt(p.Y, 2) + ', hot wall ' + C.T(p.T, 0) + '</title></circle>'; });
      s += '<circle id="breeRing" display="none" r="8" fill="none" stroke="' + ink + '" stroke-width="1.5"/><text x="' + (W - mr) + '" y="' + (Hh - 4) + '" text-anchor="end" class="unit" fill="' + ink2 + '">Pressure stress / yield</text><text x="6" y="10" class="unit" fill="' + ink2 + '">Thermal stress / yield</text>';
      host.innerHTML = '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" style="display:block">' + s + '</svg><div class="hint">' + pts.filter(p => p.Y > 1 - p.X).length + ' of ' + n + ' stations lie outside the elastic region. The diagram leaves out the restraint by the cold outer wall, so it shows less yielding than Utilisation, which counts it. Boundaries: Bree 1967.</div>';
      host.classList.add('chart'); host.dataset.pts = JSON.stringify(xy); qa('circle[data-x]', host).forEach(c => { c.onclick = () => C.setCursor(+c.dataset.x, 'bree'); }); this.cursor();
    },
    life(d, t) {
      const host = q('#ch-life'); if (!host) return; const st = d.stations, m = C.model, xr = [m.xmin, m.xmax], req = REQ(), sv = C.taskData('st-surv'), lg = v => (v != null && v > 0 ? Math.log10(v) : null);
      const fat = st.life.map(lg), ser = [], cr = sv && sv.assessed ? sv.creep : null; let note = '';
      if (fat.some(isNum)) ser.push({ n: 'Fatigue life', c: '--mod', x: st.x_mm, y: fat, w: 2.2 }); else note = 'Fatigue life not assessed: the tensile data have no reduction of area, or the wall is past the fatigue data. ';
      if (cr) { const n = cr.n_fires; ser.push({ n: 'Creep-limited', c: '--s2', x: cr.x_mm, y: cr.fraction_liner.map(v => (v > 0 ? lg(n / v) : null)), dash: '5 4', w: 1.8 }); note += 'Creep-limited: the creep fraction of ' + n + ' fires scaled linearly to 1, with the stress held at yield.'; }
      const all = [].concat(...ser.map(s => s.y.filter(isNum))); if (!ser.length || !all.length) { host.innerHTML = emptyMsg('No life value for this wall. ' + note); return; }
      const hi = Math.ceil(Math.max(...all, lg(req)) + 0.3), lo = Math.floor(Math.min(...all, lg(req)) - 0.3);
      C.chart(host, { h: 200, series: ser, xlo: xr[0], xhi: xr[1], ylo: Math.max(0, lo), yhi: hi, unit: 'fires', limit: { y: lg(req), label: 'Required ' + fmt(req, 0) }, yfmt: v => fmt(Math.pow(10, v), 0), dec: 0, sync: true, xlab: 'x, mm from throat', tipTitle: x => 'x ' + C.mmT(x, 1) });
      host.insertAdjacentHTML('beforeend', '<div class="hint">' + H(note) + ' Chart tips read as log10 of the fires.</div>');
    },
    window() {
      const host = q('#ch-win'); if (!host) return; const t = A.tk['st-win'];
      if (!t || (!t.d && !t.err)) { host.innerHTML = C.STR.stopped('st-win') ? emptyMsg('Cancelled') : t && t.busy ? C.progBox('fig_sweep', 'Liner thickness, about 15 s') : emptyMsg('Waiting for the wall screen'); return; }
      if (t.err) { host.innerHTML = emptyMsg(H(t.err)); return; } const d = t.d, ok = d.points.filter(p => !p.error && p.throat);
      if (ok.length < 2) { host.innerHTML = emptyMsg('Fewer than two thicknesses fall inside the held material data, so no window is drawn.'); return; }
      const w0 = (engine.cfg.cooling || [{}])[0].wall.throat, xs = ok.map(p => KIND.Lmm.to(w0 * p.v)), lim = ((T1_().circuits[0].printability || {}).checks || []).find(k => k.name === 'liner_min'), ser = [
        { n: 'von Mises', c: '--mod', x: xs, y: ok.map(p => p.throat.vm_hot), w: 2.2 }, { n: 'Yield, hot face', c: '--ink', x: xs, y: ok.map(p => p.throat.sy_hot), dash: '5 4', w: 1.4 }, { n: 'Thermal', c: '--s2', x: xs, y: ok.map(p => Math.abs(p.throat.sigma_th)) }, { n: 'Pressure', c: '--s1', x: xs, y: ok.map(p => Math.abs(p.throat.sigma_p)) }];
      const cx = KIND.Lmm.to(w0); C.chart(host, { h: 230, series: ser, xlo: Math.min(...xs), xhi: Math.max(...xs), ylo: 0, unit: 'MPa', dec: 0, xlab: 'Liner thickness at the throat, ' + ku('Lmm'), xfmt: v => fmt(v, 2), vline: { x: cx, label: 'This design ' + fmt(cx, 2) }, tipTitle: x => fmt(x, 2) + ' ' + ku('Lmm') });
      host.insertAdjacentHTML('beforeend', '<div class="hint">Each point: cooling march at that thickness, then the throat stress screen.' + (lim ? ' Print limit ' + fmt(KIND.Lmm.to(lim.min), 2) + ' ' + ku('Lmm') + '.' : '') + ' Points where the hot wall passes the end of the held data are left out.</div>');
    },

    /* ---------- 3-D sector (structures/sector3d.py) ---------- */
    sector() {
      const h = q('#s3out'), t = C.STR.sec3(); if (!h) return; C.SEC3.draw(t && t.d);
      const u = q('#s3u'); if (u.textContent !== ku('Lmm')) { u.textContent = ku('Lmm'); q('#s3x').value = ''; }      /* a typed place does not change its meaning with the unit */
      if (!t || (!t.d && !t.err)) { h.innerHTML = t && t.busy ? C.progBox('sector3d', '3-D sector') : emptyMsg(C.STR.stopped('st-sec3') ? 'Cancelled. NOT CHECKED.' : 'Not run for this design. One channel pitch with its helix, 1.5 pitches long, about 20 s.'); q('#ch-s3').innerHTML = ''; q('#ch-s3').className = ''; return; }
      if (t.err) { h.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      const d = t.d, K = v => kd('T', v, 0), MP = v => fmt(v / 1e6, 0);
      h.innerHTML = '<div class="tm-scroll"><table class="q wide"><tr class="gh"><th>x ' + C.mmT(d.x0 * 1e3, 1) + ' to ' + C.mmT(d.x1 * 1e3, 1) + ', helix ' + fmt(d.helix_deg, 0) + '°' + (d.fine ? ', finer mesh' : '') + '</th>' + ['Temperature ' + ku('T'), 'von Mises MPa', 'Hoop MPa', 'Axial MPa', 'Yield MPa', 'Stress / yield'].map(s => '<th style="text-align:right">' + s + '</th>').join('') + '</tr>' + d.rows.map(r => '<tr><td class="sy">' + H(r.label[0].toUpperCase() + r.label.slice(1)) + '</td><td class="v">' + K(r.T) + '</td>' + [r.vm, r.hoop, r.axial].map(v => '<td class="v">' + MP(v) + '</td>').join('') + (r.sy == null ? '<td class="v" colspan="2">NOT CHECKED</td>' : '<td class="v">' + MP(r.sy) + '</td><td class="v">' + fmt(r.use, 2) + '</td>') + '</tr>').join('') + '</table></div>'
        + (d.two_d.rows.length ? '<table class="q"><tr class="gh"><th>Against the 2-D cell of this station</th><th style="text-align:right">3-D</th><th style="text-align:right">2-D</th><th></th></tr>' + d.two_d.rows.map(r => { const c = v => (r.unit === 'K' ? K(v) : fmt(v, 0)); return '<tr><td class="sy">' + H(r.label[0].toUpperCase() + r.label.slice(1)) + '</td><td class="v">' + c(r.sector) + '</td><td class="v">' + c(r.cell) + '</td><td style="padding-left:8px">' + (r.unit === 'K' ? ku('T') : r.unit) + '</td></tr>'; }).join('') + '</table>' : '<div class="hint">' + H(d.two_d.why) + '</div>')
        + '<ul class="flagl">' + d.flags.map(f => '<li>' + H(C.unitText(f)) + '</li>').join('') + '</ul>';
      C.chart(q('#ch-s3'), { h: 150, series: [{ n: 'von Mises, hot face', c: '--mod', x: d.profile.pitch, y: d.profile.vm.map(v => v / 1e6), w: 2 }], xlo: -0.5, xhi: 0.5, ylo: 0, unit: 'MPa', dec: 0, right: 12, sync: false, xlab: 'across one channel pitch, channel in the middle', xfmt: v => fmt(v, 2), tipTitle: x => fmt(x, 2) + ' of a pitch' });
      if (d.decks && !t.saved) { t.saved = true; Object.entries(d.decks).forEach(([n, x]) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([x], { type: 'text/plain' })); a.download = n; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }); q('#s3msg').textContent = 'mesh.inp, heat.inp and stress.inp saved. Keep them in one folder.'; }
    },

    /* ---------- survival checks ---------- */
    survival() {
      const hosts = ['#survBody', '#buckBody', '#creepBody', '#growBody', '#trapBody', '#listBody', '#splitBody'].map(x => q(x)); if (!hosts[0]) return; const t = A.tk['st-surv'], sv = C.taskData('st-surv'), say = x => hosts.forEach(e => { e.innerHTML = x; });
      if (!sv) { say(t && t.err && !t.busy ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : C.STR.stopped('st-surv') ? emptyMsg('Cancelled. NOT CHECKED.') : t && t.busy ? C.progBox('survival', 'Survival checks') : emptyMsg('Waiting for the wall screen')); return; }
      if (!sv.assessed) { say('<div class="banner">' + GL.warn + '<span>NOT CHECKED: ' + H(C.survWhy(sv)) + '</span></div>'); return; }
      const NAME = C.STR.MEMBER = { closeout_hoop: 'Outer wall, hoop', closeout_panel: 'Outer wall between ribs', liner_ligament: 'Liner between ribs', rib: 'Ribs', ring_composite: 'Liner, rib and outer wall ring' }, ms = v => (isNum(v) ? nf(v) : 'n/a');
      const cell = c => '<td class="v" style="width:90px" title="' + c.status + '"><span style="display:inline-block;width:13px;height:13px;vertical-align:-2px;margin-right:4px">' + GL[CK[c.status]] + '</span><b>' + ms(c.MS) + '</b>' + (c.status === 'NOT CHECKED' ? '<br>NOT CHECKED' : '') + '</td>';
      const press = '<table class="q"><tr class="gh"><th colspan="3">Pressures</th></tr>' + [['MEOP, gauge', pk(sv.meop_bar * 1e5), uP() + '(g)', 'st-proof-burst', (sv.meop_basis === 'structures.meop_g' ? 'set in the inputs' : 'feed delivery pressure minus ambient')], ...(isNum(sv.supply_bar) ? [['Supply, with a valve closed behind the jacket', pk(sv.supply_bar * 1e5), uP() + '(g)', 'st-proof-burst', 'delivery pressure minus ambient']] : []), ['Recommended proof pressure, ' + nf(sv.proof_factor, 2) + ' x MEOP', '<span style="color:var(--mod)">' + pk(sv.proof_bar * 1e5) + '</span>', uP() + '(g)', 'st-proof-burst', 'at room temperature, no yield'], ['Design burst, ' + nf(sv.burst_factor, 2) + ' x MEOP', pk(sv.burst_bar * 1e5), uP() + '(g)', 'st-proof-burst', 'at operating temperature'], ['First yield in proof', pk(sv.first_yield_bar * 1e5), uP() + '(g)', 'st-proof-burst', '']].map(r => '<tr><td class="sy">' + wk(r[3], r[0]) + (r[4] ? '<div class="hint" style="padding:0">' + H(r[4]) + '</div>' : '') + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td class="s s-solve">' + CHIPG.solve + '<span>Solve</span></td></tr>').join('') + '</table>';
      const at = m => ' <span class="hint" style="padding:0">x ' + C.mmT(m.x_mm, 0) + '</span>', mem = '<div class="tm-scroll"><table class="q wide"><tr class="gh"><th>Member, margin of safety</th><th style="text-align:right">Proof stress</th><th style="text-align:right;width:90px">Proof</th><th style="text-align:right">Burst stress</th><th style="text-align:right;width:90px">Burst</th></tr>' + sv.members.map(m => '<tr><td class="sy">' + H(NAME[m.member] || m.member.replace(/_/g, ' ')) + at(m.proof) + '</td><td class="v"><b>' + nf(m.proof.stress_MPa, 0) + '</b><u>of ' + nf(m.proof.allow_MPa, 0) + ' MPa</u></td>' + cell(m.proof) + '<td class="v"><b>' + nf(m.burst.stress_MPa, 0) + '</b><u>of ' + nf(m.burst.allow_MPa, 0) + ' MPa</u></td>' + cell(m.burst) + '</tr>').join('') + '</table></div><div class="hint">' + H(sv.standard) + '. Pressure stress only. A surge at start or stop is not in it.</div>';
      const B = sv.buckling, SCN = [['startup', 'Start-up'], ['steady', 'Steady'], ['shutdown', 'Shutdown']], ROW = [['ligament', 'Liner between ribs'], ['ring_on_ties', 'Liner ring on the ribs'], ['unsupported_liner', 'Liner alone, no support']];
      const buck = '<table class="q"><tr class="gh"><th>Buckling, margin of safety</th>' + SCN.map(s => '<th style="text-align:right;width:90px">' + s[1] + '</th>').join('') + '</tr>' + ROW.map(r => '<tr><td class="sy">' + wk('st-buckling', r[1]) + '</td>' + SCN.map(s => { const c = B[s[0]][r[0]], v = c.MS; return r[0] === 'unsupported_liner' ? '<td class="v" style="width:90px"><span style="display:inline-block;width:13px;height:13px;vertical-align:-2px;margin-right:4px">' + GL[c.status === 'FAIL' ? 'warn' : CK[c.status]] + '</span><b>' + ms(v) + '</b></td>' : cell(c); }).join('') + '</tr>').join('') + '</table><div class="hint">Coolant at MEOP and gas at ambient for start-up and shutdown. Firing pressures for steady. A negative margin of the liner alone means that it needs the ribs and the outer wall (NASA SP-8007).</div>';
      const REG = { E: 'Elastic', S: 'Shakes down', P: 'Yields each fire', R: 'Ratchets' }, MP = v => (isNum(v) ? fmt(v / 1e6, 0) : '-'), LS = sv.load_split.rows.filter((r, i, a) => !(i % 2 && a[i - 1].x === r.x));
      const list = '<table class="q"><tr class="gh"><th>Check</th><th>Result</th><th style="text-align:right">Value</th><th>Wanted</th></tr>' + sv.checklist.rows.map(r => '<tr><td class="sy">' + wk('st-checklist', H(r.name)) + (r.why ? '<div class="hint" style="padding:0;white-space:normal">' + H(C.unitText(r.why)) + '</div>' : '') + '</td><td style="white-space:nowrap"><span style="display:inline-block;width:13px;height:13px;vertical-align:-2px;margin-right:4px">' + GL[CK[r.status]] + '</span>' + r.status + '</td><td class="v">' + (isNum(r.value) ? nf(r.value) : '-') + '</td><td class="hint" style="padding:0 8px;white-space:normal">' + H(C.unitText(r.limit || '')) + '</td></tr>').join('') + '</table>';
      const split = '<div class="tm-scroll"><table class="q wide"><tr class="gh"><th>Part, stress in MPa</th><th style="text-align:right">Membrane</th><th style="text-align:right">Bending</th><th style="text-align:right">Gradient</th><th style="text-align:right">Restraint</th><th style="text-align:right">Yield</th><th style="text-align:right">Pressure / limit</th><th style="text-align:right">Range / limit</th><th>Region</th></tr>'
        + LS.map(r => '<tr><td class="sy">' + H(r.member[0].toUpperCase() + r.member.slice(1)) + '<div class="hint" style="padding:0">worst for ' + (LS.filter(q => q.member === r.member).length > 1 ? r.governs : 'both') + ', x ' + kd('Lmm', r.x, 0) + ' ' + ku('Lmm') + '</div></td>' + [r.pm, r.pb, r.gradient, r.restraint, r.sy].map(v => '<td class="v" style="padding-left:8px">' + MP(v) + '</td>').join('') + '<td class="v">' + nf(r.primary_use, 3) + '</td><td class="v">' + nf(r.range_use, 2) + '</td><td style="padding-left:8px">' + REG[r.region] + '</td></tr>').join('') + '</table></div><div class="hint">Membrane and bending are primary: pressure causes them and they do not relax. Gradient and restraint are secondary: held-back thermal expansion, which yielding relaxes. Unvalidated.</div>';
      const L3 = v => fmt(KIND.Lmm.to(v), 3), size = '<table class="q"><tr class="gh"><th>Wall thickness, ' + ku('Lmm') + '</th><th style="text-align:right">Needed</th><th style="text-align:right">Given</th><th></th></tr>' + sv.sizing.map(r => '<tr><td class="sy">' + H(r.part[0].toUpperCase() + r.part.slice(1) + ', ' + r.criterion) + '</td><td class="v">' + (r.needed == null ? '-' : L3(r.needed)) + '</td><td class="v">' + (r.given == null ? '-' : L3(r.given)) + '</td><td style="padding-left:8px">' + (r.ok == null ? 'NOT CHECKED' : r.ok ? 'PASS' : 'FAIL') + (r.why ? '<div class="hint" style="padding:0">' + H(r.why) + '</div>' : '') + '</td></tr>').join('') + '</table>';
      const cr = sv.creep, g = sv.throat_growth, th = sv.trapped.heating_to_reach, tp = trapOf(sv);
      const mx = Math.max(...cr.fraction_liner.filter(isNum), 0);
      const creep = '<table class="q"><tr class="gh"><th colspan="3">Creep, ' + cr.n_fires + ' fires of ' + nf(cr.burn_time, 1) + ' s' + (cr.blank.length ? ' (NOT CHECKED: set the fires and the burn time)' : '') + '</th></tr>' + [['Life used, hot face', isNum(cr.liner_screen.fraction) ? nf(cr.liner_screen.fraction * 100, cr.liner_screen.fraction < 0.1 ? 1 : 0) : 'NOT CHECKED', isNum(cr.liner_screen.fraction) ? '%' : '', 'st-creep'], ['Rupture time at that place', isNum(cr.liner_screen.hours) ? nf(cr.liner_screen.hours * 60, 1) : 'n/a', 'min', 'st-creep'], ['Spread of the tests, on life', isNum(cr.liner_screen.spread) ? '×' + nf(cr.liner_screen.spread, 0) : 'n/a', '', 'st-creep'], ['Hottest wall', kd('T', cr.T_max, 0), ku('T'), 'st-creep']].map(r => '<tr><td class="sy">' + wk(r[3], r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td class="s s-solve">' + CHIPG.solve + '<span>Solve</span></td></tr>').join('') + '</table>'
        + (cr.liner_screen.why ? '<div class="hint">' + H(C.unitText(cr.liner_screen.why)) + '.</div>' : '') + (cr.above_data_K > 0 ? '<div class="hint">The wall is ' + nf(KIND.dT.to(cr.above_data_K), 0) + ' ' + ku('dT') + ' above the highest held rupture test, so the life is extrapolated. Below ' + kd('T', 1033, 0) + ' ' + ku('T') + ' no creep damage is assessed.</div>' : '') + '<div id="ch-creep"></div>';
      const grow = '<table class="q"><tr class="gh"><th colspan="3">Throat growth, at the throat</th></tr>' + [['Hot-face strain, ring-restrained', nf(g.eps_ring * 100, 2), '%'], ['Hot-face strain, free', nf(g.eps_free * 100, 2), '%'], ['Change in ' + SY.pc + ', ring-restrained', nf(g.ring.dpc_frac * 100, 2), '%'], ['Change in thrust', nf(g.ring.dthrust_frac * 100, 3), '%'], ['Throat area, ring-restrained', nf(g.ring.area_ratio * 100 - 100, 2), '%'], ['Throat area, free', nf(g.free.area_ratio * 100 - 100, 2), '%'], ['Change in ' + SY.pc + ', free', nf(g.free.dpc_frac * 100, 2), '%'], ['Change in thrust, free', nf(g.free.dthrust_frac * 100, 3), '%']].map(r => '<tr><td class="sy">' + wk('st-throat-growth', r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td class="s s-solve">' + CHIPG.solve + '<span>Solve</span></td></tr>').join('') + '</table><div class="hint">Elastic thermal strain only. Permanent growth from ratcheting is NOT CHECKED.</div>';
      const trap = th ? '<table class="q"><tr class="gh"><th colspan="3">Trapped liquid after cut-off</th></tr>' + [['Heating to reach MEOP', nf(KIND.dT.to(th.MEOP), 1), ku('dT')], ['Heating to reach the proof pressure', nf(KIND.dT.to(th.proof), 1), ku('dT')]].concat(tp && tp.bound != null ? [['Soak-back heating, upper bound', nf(KIND.dT.to(tp.bound), 0), ku('dT')]] : []).map(r => '<tr><td class="sy">' + wk('st-trapped', r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td class="s s-solve">' + CHIPG.solve + '<span>Solve</span></td></tr>').join('') + '</table>' + (tp && tp.over ? '<div class="banner" style="margin:6px 8px">' + GL.warn + '<span>Liquid closed into the jacket at both ends reaches MEOP after ' + C.dT(tp.reach, 1) + ' of heating. The soak-back heating bound is ' + C.dT(tp.bound, 0) + '. Leave the outlet open or fit a relief valve after cut-off.</span></div>' : '') : emptyMsg('NOT CHECKED: no result for this coolant');
      [press + '<div id="ch-proof"></div>' + mem + size, '<div id="ch-buck"></div>' + buck, creep, grow, trap].forEach((x, i) => { hosts[i].innerHTML = x; }); q('#listBody').innerHTML = list; q('#splitBody').innerHTML = split; C.STR.surv(sv, tp);
      const m = C.model; if (m && cr.x_mm.length) C.chart(q('#ch-creep'), { h: 180, series: [{ n: 'Hot face', c: '--mod', x: cr.x_mm, y: cr.fraction_liner.map(v => (v == null ? null : v * 100)), w: 2 }, { n: 'Pressure only', c: '--s2', x: cr.x_mm, y: cr.fraction_primary.map(v => (v == null ? null : v * 100)), dash: '5 4' }], xlo: m.xmin, xhi: m.xmax, ylo: 0, unit: '% of creep life', sync: true, dec: mx < 5 ? 1 : 0, tipTitle: x => 'x ' + C.mmT(x, 1), right: 96 });
    },

    /* ---------- printed condition ---------- */
    printed() {
      const h = q('#printedBody'); if (!h) return; const t0_ = A.tk['st-prn'], t = t0_ && !t0_.busy && !t0_.key.startsWith(engine.key()) ? null : t0_, cur = (engine.cfg.structures || {}).printed || 'wrought', sv = C.taskData('st-surv');
      const LAB = { wrought: 'Wrought table (default)', lpbf_HIP_HT_Sufiiarov2022: 'LPBF, HIP and heat treated', lpbf_STDA_Li2024: 'LPBF, solution and aged', lpbf_ST_Li2024: 'LPBF, solution treated', lpbf_AB_Li2024: 'LPBF, as built' }, conds = Object.keys(LAB);
      const rows = t && t.d ? t.d.rows : null, by = {}; (rows || []).forEach(r => { by[r.condition] = r; });
      const PC = { proof: ['Jacket and closeout at proof pressure'], burst: ['Jacket and closeout at burst pressure'], buckle: ['Liner buckling between the ribs', 'Liner buckling as a ring held by the ribs'], creep: ['Creep rupture of the hot face'] };
      const cell = (list, k, v) => { const hit = list.filter(x => PC[k].includes(x.name) && x.status !== 'PASS'), bad = hit.find(x => x.status === 'FAIL') || hit[0]; return '<td class="v"' + (bad ? ' title="' + H(bad.why || '') + '"' : '') + '>' + v + (bad ? '<div class="hint" style="padding:0">' + bad.status + '</div>' : '') + '</td>'; };
      const pct = f => (isNum(f) ? nf(f * 100, 1) : '-');
      const body = conds.map(c => { const r = by[c], on = c === cur; return '<tr class="' + (on ? 'cur' : '') + '" data-prn="' + c + '" style="cursor:pointer"><td class="sy"><span class="rb' + (on ? ' on' : '') + '"></span>' + H(LAB[c]) + '</td>' + (on && !r && sv && sv.assessed ? cell(sv.checklist.rows, 'proof', nf(sv.min_MS_proof)) + cell(sv.checklist.rows, 'burst', nf(sv.min_MS_burst)) + cell(sv.checklist.rows, 'buckle', nf(Math.min(...['startup', 'steady', 'shutdown'].map(k => sv.buckling[k].ligament.MS)))) + cell(sv.checklist.rows, 'creep', pct(sv.creep.liner_screen.fraction)) : r && !r.error ? cell(r.checklist, 'proof', nf(r.min_MS_proof)) + cell(r.checklist, 'burst', nf(r.min_MS_burst)) + cell(r.checklist, 'buckle', nf(r.MS_buckle)) + cell(r.checklist, 'creep', pct(r.creep_hotface)) : '<td class="v" colspan="4" style="color:var(--ink3)">' + (r && r.error ? H(r.error) : '') + '</td>') + '</tr>'; }).join('');
      h.innerHTML = (t && t.busy ? C.progBox('survival_printed', 'Printed conditions') : '<div class="act">' + (C.branchShown && C.branchShown() ? '' : '<button class="bt sm" id="prnRun">' + (rows ? 'Compare again' : 'Compare all conditions') + '</button>') + '<span class="hint" style="padding:0">' + (t && t.superseded ? 'Cancelled. ' : '') + 'About 30 s, five runs of the pressure checks. The wall stress of 5.2 keeps the tensile data of the inputs.</span></div>') + '<div id="ch-prn"></div><table class="q prn"><tr class="gh"><th>Condition</th><th style="text-align:right">Proof</th><th style="text-align:right">Burst</th><th style="text-align:right">Buckling</th><th style="text-align:right">Creep %</th></tr>' + body + '</table>'
        + '<div class="hint">Margins of safety, minimum over members. A printed condition scales yield, ultimate strength and elongation by the measured LPBF to wrought ratio at the tested temperatures (capped at 1). Reduction of area, fatigue, creep, build direction and porosity are not held for LPBF: the creep column uses the wrought data.</div>' + (t && t.d ? '<ul class="plist">' + Object.entries(t.d.coverage).slice(0, 8).map(e => '<li>' + H(e[0]) + ': ' + H(e[1]) + '</li>').join('') + '</ul>' : ''); C.STR.printed(rows, LAB, cur);
    },

    /* ---------- 2-D wall cell ---------- */
    fe() {
      const host = q('#feBody'); if (!host) return; const t = A.tk['st-fe'];
      if (!t || (!t.d && !t.err)) { host.innerHTML = C.STR.stopped('st-fe') ? emptyMsg('Cancelled') : t && t.busy ? C.progBox('wall2d', 'Wall cell') : emptyMsg(C.coolWait('Waiting for the cooling march')); return; } if (t.err) { host.innerHTML = emptyMsg(H(t.err)); return; }
      const s0 = t.d.stations[0], s = C.wallCell(s0, SC.feFlat), me = s.mesh, pr = s0.printed, fk = SC.feK || 'vm', sel = SC.feX == null ? 'hot' : SC.feX === 0 ? 'thr' : 'cur';
      const o = { mesh: !!SC.feMesh, moved: !!SC.feMove }, key = [s.x_mm, fk, tkey(), !!me.vm_MPa, !!SC.feFlat, !!pr].join(), box = (id, k, l) => '<label><input type="checkbox" id="' + id + '"' + (k ? ' checked' : '') + '> ' + l + '</label>';
      if (host._k !== key || !q('#feT', host)) { host._k = key; host.innerHTML = '<div class="feline"><div class="sub2 feh">Stress along the engine<span class="hint" id="feLn" style="padding:0;font-weight:400"></span></div><div id="feL"></div></div><div class="act"><label>Station <select id="feSel"><option value="hot"' + (sel === 'hot' ? ' selected' : '') + '>Hottest</option><option value="thr"' + (sel === 'thr' ? ' selected' : '') + '>Throat</option><option value="cur"' + (sel === 'cur' ? ' selected' : '') + '>At the cursor</option></select></label><span class="hint" style="padding:0">x ' + C.mmT(s.x_mm, 1) + '</span>' + (pr ? '<label>Channel <select id="feFlat"><option value=""' + (SC.feFlat ? '' : ' selected') + '>As printed</option><option value="1"' + (SC.feFlat ? ' selected' : '') + '>Plain rectangle</option></select></label>' : '') + box('feMesh', o.mesh, 'Mesh') + (me.move_um ? box('feMove', o.moved, 'Shape under load, movement drawn ' + fmt(C.wallMove(s), 0) + ' times larger') : '') + '<button class="bt sm" id="feFit">Reset the view</button></div>'
        + '<div class="fecells"><div><div class="sub2 feh">Temperature</div><div id="feT"></div></div><div>' + (me.vm_MPa ? '<div class="sub2 feh">Stress ' + C.SEC3.seg('fek', fk) + '<span class="hint" style="padding:0">elastic</span></div><div id="feV"></div><div id="feLgV"></div></div><div class="fen"><div class="sub2 feh">Mesh in the circle</div><div id="feN"></div>' : '<div class="hint" style="width:320px;padding:8px 0">Stress not shown: ' + H(t.d.stress_note || 'no stress data for this liner') + '</div>') + '</div></div><div class="hint">Hot gas at the top. Click a picture to zoom with the wheel, drag to move it, double-click to go back.' + (pr ? ' The printed shape is UNVALIDATED.' : s0.printed_note ? ' ' + H(s0.printed_note) + '.' : '') + '</div>'
        + '<table class="q"><tr class="gh"><th colspan="3">Cell at this station</th></tr>' + [['Peak, FE' + (pr ? ', plain rectangle' : ''), kd('T', s.fe.T_wg_max, 0), ku('T')], ...(pr ? [['Peak, FE, channel as printed', kd('T', pr.T_wg_max, 0), ku('T')]].concat(pr.vm_hot ? [['Hot-face stress, plain rectangle', fmt(Math.max(...s0.mesh.vm_MPa), 0), 'MPa'], ['Hot-face stress, channel as printed', fmt(pr.vm_hot, 0), 'MPa'], ['Highest stress on the channel wall, as printed', fmt(pr.vm_wet, 0), 'MPa']] : []) : []), ['Peak, cooling march', kd('T', s.march.T_wg, 0), ku('T')], ['Liner', fmt(KIND.Lmm.to(s.liner_mm * 1e-3), 2), ku('Lmm')], ['Channel, width by height', fmt(KIND.Lmm.to(s.width_mm * 1e-3), 2) + ' x ' + fmt(KIND.Lmm.to(s.height_mm * 1e-3), 2), ku('Lmm')], ['Outer wall', fmt(KIND.Lmm.to(s.closeout_mm * 1e-3), 2) + (s.closeout_assumed ? ' (assumed)' : ''), ku('Lmm')]].map(r => '<tr' + (/as printed/.test(r[0]) ? ' data-why="UNVALIDATED with the printed channel shape"' : '') + '><td class="sy">' + r[0] + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td class="s s-solve">' + CHIPG.solve + '<span>Solve</span></td></tr>').join('') + '</table>'; }
      const L = A.tk['st-line'], ld = L && L.d && L.key.startsWith(engine.key()) ? L.d : null, hl = q('#feL'); q('#feLn').textContent = ld && ld.stations.length > 1 ? 'The wall is cut through the middle of a rib. The hot face behind the cut has the ' + (fk === 'vm' || fk === 'use' ? 'highest' : 'largest') + ' value across the channel, so it reads more than the cut. ' + ld.stations.length + ' stations are solved (marks along the bottom), with straight lines in between. The red ring is the section below.' + (ld.skipped.length ? ' ' + ld.skipped.length + ' stations NOT CHECKED: ' + ld.skipped[0].why + '.' : '') : '';
      if (ld && ld.stations.length > 1) q('#feLn').textContent += C.wallLine(hl, ld, me.vm_MPa ? (fk === 'use' ? fk : fk + '_MPa') : 'T', s.x_mm, Math.round(Math.max(190, Math.min(330, hl.clientWidth * 0.34)))); else hl.innerHTML = L && L.err ? emptyMsg(H(L.err)) : C.STR.stopped('st-line') ? emptyMsg('Cancelled') : C.progBox('wall_line', 'Wall along the engine');
      o.h = Math.round(C.wallH(640)); C.wallPlot(q('#feT'), s, 'T', o); if (me.vm_MPa) { const k = fk === 'use' ? fk : fk + '_MPa'; C.wallPlot(q('#feV'), s, k, Object.assign({ ring: 1 }, o)); C.wallPlot(q('#feN'), s, k, { near: 1, moved: o.moved, h: Math.min(o.h, q('#feN').clientWidth) }); q('#feLgV').innerHTML = C.SEC3.none(me[k]); }
    },

    /* ---------- three fires ---------- */
    tf() {
      const o = q('#tfBody'); if (!o) return; const gone = noTask('three_fires'); if (gone) { o.innerHTML = '<div class="banner stl">' + GL.idle + '<span><b>Not checked.</b> ' + H(gone) + '</span></div>'; return; } const t = C.fresh('tf', { case: SC.tfCase || 'asis' }), disk = C.taskData('st-tfc');
      const ctl = '<div class="act"><label>Heat-load case <select id="tfCase">' + [['asis', 'As in this design'], ['gas2.3x', '2.3x less heat'], ['JPLmed', 'JPL measured, median'], ['JPLhigh', 'JPL measured, highest'], ['JPLmed+PDMS', 'JPL median with silica layer'], ['JPLhigh+PDMS', 'JPL highest with silica layer']].map(c => '<option value="' + c[0] + '"' + (c[0] === (SC.tfCase || 'asis') ? ' selected' : '') + '>' + c[1] + '</option>').join('') + '</select></label>' + (C.branchShown && C.branchShown() ? '' : '<button class="bt sm def" id="tfRun">Run the three-fire check</button>') + '</div>';
      let rows = null, src = '';
      if (t && t.busy) { o.innerHTML = ctl + C.progBox('three_fires', 'Three fires'); return; }
      if (t && t.err) { o.innerHTML = ctl + '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (t && t.d) { rows = t.d.rows; src = 'This session.'; } else if (disk && disk.found) { rows = disk.rows; src = 'Last run on file for exactly this design.'; }
      if (!rows && C.STR.noFires()) { o.innerHTML = '<div class="banner">' + GL.warn + '<span><b>NOT CHECKED: ' + H(C.unitText(C.STR.noFires())) + '.</b> Fatigue and creep are on the page Life.</span></div>' + C.STR.fireModes(); return; }
      if (!rows) { o.innerHTML = ctl + '<div class="empty">' + (C.STR.stopped('tf') ? 'Cancelled. ' : '') + 'NOT CHECKED: not run for this design and case.</div><div class="hint">Three fires at the throat and the hottest station, with plastic strain, on the start, burn and stop of the transient block (5 s where none is set). It takes 2 to 3 minutes.</div>'; return; }
      const vd = v => '<span class="st-pill">' + GL[(VERDICT[v] || ['idle'])[0]] + H(v == null ? '-' : (VERDICT[v] || [0, v])[1]) + '</span>', ov = worstOverall(rows), ovh = worstOverall(rows, 'overall_homog');
      o.innerHTML = ctl + '<div class="verdict ' + VERDICT[ov][0] + '">' + GL[VERDICT[ov][0]] + '<b>' + VERDICT[ov][1] + ' three fires, as built</b><span>Homogenised properties: ' + VERDICT[ovh][1].toLowerCase() + '. ' + src + '</span></div>'
        + '<table class="q"><tr class="gh"><th>Station</th><th>Bracket</th><th>Limit load</th><th>Creep</th><th>Fatigue</th><th>Ratchet</th><th>Melting</th></tr>' + rows.map(r => '<tr><td class="sy">' + H(r.station) + ' <span class="hint" style="padding:0">x ' + C.mmT(r.x_mm, 1) + ', ' + C.T(r.T_peak_K, 0) + '</span></td><td>' + H(r.bracket || '') + '</td><td>' + vd(r.a_verdict) + '</td><td>' + vd(r.b_verdict) + '</td><td>' + vd(r.c_verdict) + '</td><td>' + vd(r.d_verdict) + '</td><td>' + vd(r.e_verdict_asbuilt) + '</td></tr>').join('') + '</table>'
        + '<div class="hint">' + H(t && t.d ? t.d.limits.map(C.unitText).join('. ') + '.' : 'UNVALIDATED. The start and stop are assumed shapes, and the 2-D slice misses the 3-D hot spot past the throat.') + '</div>';
    },
    tfCharts() {
      const d = C.taskData('st-tfc'); if (!d || !d.found || !d.perfire.length) { ['#tf-c1', '#tf-c2'].forEach(i => { const e = q(i); if (e) e.innerHTML = emptyMsg(noTask('three_fires') ? 'Not checked: the three-fire check is not part of this version.' : d && d.found === false ? 'NOT CHECKED: no three-fire result for this design.' : 'Waiting'); }); return; }
      const pf = d.perfire.filter(r => r.probe === 'hc' && r.hardening === 'kin'), groups = {}; pf.forEach(r => { (groups[r.station + ', ' + r.bracket] = groups[r.station + ', ' + r.bracket] || []).push(r); });
      const cols = ['--mod', '--s2', '--s1', '--s3', '--s4', '--s5'], mk = key => Object.keys(groups).map((k, i) => ({ n: k, c: cols[i % cols.length], x: groups[k].map(r => r.fire), y: groups[k].map(r => r[key]), dash: i % 2 ? '5 4' : null })), nfm = Math.max(...pf.map(r => r.fire));
      C.chart(q('#tf-c1'), { h: 150, series: mk('dEps_p_eq_pct'), xlo: 1, xhi: nfm, ylo: 0, xticks: Array.from({ length: nfm }, (_, i) => i + 1), unit: '%', dec: 2, xlab: 'Fire', xfmt: v => fmt(v, 0), tipTitle: x => 'Fire ' + fmt(x, 0), right: 150 });
      C.chart(q('#tf-c2'), { h: 150, series: mk('exhaustion_cum'), xlo: 1, xhi: nfm, ylo: 0, limit: { y: 1, label: 'Used up' }, xticks: Array.from({ length: nfm }, (_, i) => i + 1), dec: 2, xlab: 'Fire', xfmt: v => fmt(v, 0), tipTitle: x => 'Fire ' + fmt(x, 0), right: 150 });
    },

    /* ---------- Start-up and Shutdown ---------- */
    caseCharts() {
      const cs = C.cases, d = cs.data(), head = q('#csHead'); if (!head) return; const tk = cs.task();
      if (!d) { head.innerHTML = tk && tk.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(tk.err) + '</span></div>' : emptyMsg('The transient solver is running, about 1 minute') + (tk && tk.busy ? '<div class="hint">' + Math.round(((C.cases.prog() || {}).frac || 0) * 100) + '%</div>' : ''); ['#cs-ch-x', '#cs-ch-t', '#cs-ch-f', '#cs-stress-b', '#cs-surv-b'].forEach(i => { const e = q(i); if (e) e.innerHTML = ''; }); return; }
      const s = d.summary, su = A.cs === 'Start-up', W = cs.win();
      const rows = su ? [['Hot wall at 95 % of steady after', nf(s.t_Twg95_s, 2), 's'], ['Hot-wall overshoot', nf(s.Twg_overshoot_K, 0), ku('dT')], ['Coolant outlet at 95 % after', nf(s.t_Tout95_s, 2), 's'], ['Peak closeout mismatch', nf(s.closeout_mismatch_peak_K, 0), ku('dT')], ['Steady closeout mismatch', nf(s.closeout_mismatch_steady_K, 0), ku('dT')]]
        : [['Hot wall after cut-off, highest', kd('T', s.post_cutoff_Twc_max_K, 0), ku('T')], ['Coolant after cut-off, highest', kd('T', s.post_cutoff_Tb_max_K, 0), ku('T')], ['Time with the wall above boiling', nf(s.superheat_time_s, 2), 's'], ['Bulk boiling from', nf(s.bulk_boiling_t_s, 2), 's']];
      head.innerHTML = '<table class="q"><tr class="gh"><th colspan="3">Transient summary</th></tr>' + rows.map(r => '<tr><td class="sy">' + wk('transient', r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + r[2] + '</u></td><td class="s s-solve">' + CHIPG.solve + '<span>Solve</span></td></tr>').join('') + '</table>' + ((d.flags || []).slice(0, 2).map(f => '<div class="hint">' + H(C.unitText(f)) + '</div>').join(''));
      this.caseTick();
      const fr = d.frames, i0 = W[0], i1 = W[1], ts = d.t, sel = k => ts.map((t, j) => (t >= fr.t[i0] - 1e-9 && t <= fr.t[i1] + 1e-9 ? d[k][j] : null));
      C.chart(q('#cs-ch-t'), { h: 150, series: [{ n: 'Hot wall', c: '--mod', x: ts, y: d.T_wg_max, w: 2.2 }, { n: 'Coolant-side wall', c: '--s2', x: ts, y: d.T_wc_max }, { n: 'Coolant outlet', c: '--s1', x: ts, y: d.T_b_out }], xlo: fr.t[i0], xhi: fr.t[i1], unit: C.uT(), dec: 0, xlab: 'Time, s', rest: fr.t[cs.idx()], tipTitle: x => 't = ' + fmt(x, 2) + ' s', onclick: x => cs.setTime(x), right: 130 });
      C.chart(q('#cs-ch-f'), { h: 120, series: [{ n: 'Chamber pressure', c: '--mod', x: ts, y: d.pc_n, w: 2 }, { n: 'Coolant flow', c: '--s1', x: ts, y: d.mdot.map(v => v / Math.max(...d.mdot)), dash: '5 4' }], xlo: fr.t[i0], xhi: fr.t[i1], ylo: 0, dec: 2, rest: fr.t[cs.idx()], tipTitle: x => 't = ' + fmt(x, 2) + ' s', onclick: x => cs.setTime(x), right: 130 });
      const sb = q('#cs-stress-b'), ss = d.startup_stress;
      if (su && ss && ss.length) {
        sb.innerHTML = '<div id="cs-ch-s"></div><div class="hint">Elastic wall screen at each solver time on the transient wall temperatures, from ' + fmt(ss[0].t, 2) + ' s to cut-off. The closeout lag is in the mismatch stress. Below 1 the hot face yields.</div>';
        C.chart(q('#cs-ch-s'), { h: 130, series: [{ n: 'Yield factor', c: '--mod', x: ss.map(r => r.t), y: ss.map(r => r.min_sf_yield), w: 2.2 }, { n: 'Melan ratio', c: '--s2', x: ss.map(r => r.t), y: ss.map(r => r.max_melan_hot), dash: '5 4' }], xlo: fr.t[i0], xhi: fr.t[i1], ylo: 0, limit: { y: 1, label: 'Ratio 1' }, dec: 2, rest: fr.t[cs.idx()], tipTitle: x => 't = ' + fmt(x, 2) + ' s', onclick: x => cs.setTime(x), right: 130 });
      } else sb.innerHTML = emptyMsg(su ? 'No start-up stress rows (the structures screen is outside the held tables at these temperatures).' : 'The solver does not compute stress after cut-off. Closeout mismatch and wall temperatures are in the summary above.');
      const sv = C.taskData('st-surv'), cb = q('#cs-surv-b'), k = su ? 'startup' : 'shutdown';
      if (sv && sv.assessed) { const b = sv.buckling[k], tr = trapOf(sv); cb.innerHTML = '<table class="q"><tr class="gh"><th colspan="3">Buckling, ' + (su ? 'start-up: cold wall, coolant at MEOP, gas at ambient' : 'shutdown: steady wall, coolant at MEOP, gas at ambient') + '</th></tr>' + [['Liner between ribs', b.ligament], ['Liner ring on the ribs', b.ring_on_ties], ['Liner alone, no support', b.unsupported_liner]].map(r => '<tr><td class="sy">' + wk('st-buckling', r[0]) + '</td><td class="v"><span style="display:inline-block;width:13px;height:13px;vertical-align:-2px;margin-right:4px">' + GL[r[0].indexOf('alone') >= 0 && r[1].status === 'FAIL' ? 'warn' : CK[r[1].status]] + '</span><b>' + nf(r[1].MS) + '</b>' + (r[1].status === 'NOT CHECKED' ? ' NOT CHECKED' : '') + '</td><td class="s s-solve">' + CHIPG.solve + '<span>Solve</span></td></tr>').join('') + '</table>' + (!su && tr && tr.over ? '<div class="banner" style="margin:6px 8px">' + GL.warn + '<span>After cut-off, liquid closed into the jacket reaches MEOP after ' + nf(KIND.dT.to(tr.reach), 1) + ' ' + ku('dT') + ' of heating. The soak-back bound is ' + nf(KIND.dT.to(tr.bound), 0) + ' ' + ku('dT') + '.</span></div>' : ''); }
      else cb.innerHTML = emptyMsg(sv && sv.assessed === false ? 'NOT CHECKED: ' + H(C.survWhy(sv)) : 'Running the survival checks');
    },
    caseTick() {
      const cs = C.cases, d = cs.data(); if (!d || !q('#cs-ch-x')) return; const fr = d.frames, i = cs.idx(), X = fr.x_mm.slice(), o = X.map((x, j) => j).sort((a, b) => X[a] - X[b]), xs = o.map(j => X[j]), g = a => o.map(j => a[i][j]);
      const all = [].concat(...fr.T_wg.slice(cs.win()[0], cs.win()[1] + 1), ...fr.T_b.slice(cs.win()[0], cs.win()[1] + 1)).filter(isNum), m = C.model;
      C.chart(q('#cs-ch-x'), { h: 168, series: [{ n: 'Hot wall', c: '--mod', x: xs, y: g(fr.T_wg), w: 2.2 }, { n: 'Coolant-side wall', c: '--s2', x: xs, y: g(fr.T_wc) }, { n: 'Coolant', c: '--s1', x: xs, y: g(fr.T_b) }, { n: 'Closeout', c: '--s3', x: xs, y: g(fr.T_co), dash: '5 4' }], xlo: m ? m.xmin : xs[0], xhi: m ? m.xmax : xs[xs.length - 1], ylo: Math.floor(Math.min(...all) / 50) * 50, yhi: Math.ceil(Math.max(...all) / 50) * 50, unit: C.uT(), dec: 0, sync: true, xlab: 'x, mm from throat', tipTitle: x => 'x ' + C.mmT(x, 1) + ', t = ' + fmt(fr.t[i], 2) + ' s' });
    }
  };

  const CK = { PASS: 'pass', FAIL: 'fail', 'NOT CHECKED': 'idle' }, rowOf = (sv, re) => sv.checklist.rows.find(r => re.test(r.name));
  const lifeTile = (s, r) => { const st = r ? r.status : 'NOT CHECKED'; return glance(CK[st], 'Life, fires', 'life', isNum(s.min_life) ? nf(s.min_life, 0) : 'n/a', '', r ? r.why || r.limit : 'no verdict in the result', 'sec-life', st === 'NOT CHECKED' ? st : null); };
  const trapOf = sv => { const t = sv.trapped, h = t.heating_to_reach, w = t.worst; if (!h || !w) return null; const bound = w.T2 - w.T0; return { reach: h.MEOP, bound, over: isNum(bound) && h.MEOP < bound }; };
  const worstOverall = (rows, key) => { key = key || 'overall_asbuilt'; const vs = (rows || []).map(r => r[key]); return vs.includes('no') ? 'no' : vs.includes('cannot say') ? 'cannot say' : 'yes'; };

  /* ---- clicks ---- */
  document.addEventListener('click', e => {
    const g = e.target.closest('tr[data-goto]'); if (g && A.stage === 'structure') { const el = q('#' + g.dataset.goto); if (el) C.scrollToEl(el); }
    const p = e.target.closest('tr[data-prn]'); if (p && A.stage === 'structure') { engine.edit('structures.printed', p.dataset.prn); C.log('Printed condition: ' + p.dataset.prn); C.noteChange(); }
    if (e.target.closest('#prnRun')) { C.task('st-prn', 'survival_printed', {}, { run: true, label: 'Printed IN718 conditions', stage: 'structure' }); ST.structure.printed(); }
    const run3 = e.target.closest('#s3run') || e.target.closest('#s3decks'); if (run3) {
      const v = q('#s3x').value.trim(), x = v === '' ? null : KIND.Lmm.from(Number(v)) * 1e3; if (x !== null && !Number.isFinite(x)) { q('#s3msg').textContent = 'Give x as a number of ' + ku('Lmm') + ' from the throat, or leave it blank for the hottest place.'; return; }
      q('#s3msg').textContent = ''; delete A.tk['st-sec3']; C.task('st-sec3', 'sector3d', { x_mm: x, fine: q('#s3fine').checked, decks: run3.id === 's3decks' ? q('#s3solver').value : null }, { run: true, label: '3-D sector', stage: 'structure' }); ST.structure.sector();
    }
    if (e.target.closest('#feFit')) ['#feT', '#feV', '#feN'].forEach(i => { const h = q(i); if (h && h._plot) h._plot.fit(); });
    const fk = e.target.closest('[data-fek]'); if (fk) { SC.feK = fk.dataset.fek; ST.structure.fe(); }
    const b = e.target.closest('[data-act-case]'); if (b) C.cases.pick(b.dataset.actCase);
  });
  document.addEventListener('change', e => {
    if (e.target.id === 'tfCase') { SC.tfCase = e.target.value; C.task('st-tfc', 'three_fires_cycles', { case: SC.tfCase }, { run: true, label: 'Three-fire results on file', stage: 'structure' }); ST.structure.tf(); }
    if (e.target.id === 'feFlat') { SC.feFlat = !!e.target.value; ST.structure.fe(); }
    if (e.target.id === 'feMesh') { SC.feMesh = e.target.checked; ST.structure.fe(); } if (e.target.id === 'feMove') { SC.feMove = e.target.checked; ST.structure.fe(); }
    if (e.target.id === 'feSel') {
      const v = e.target.value, t2 = T2_(); SC.feX = v === 'hot' ? null : v === 'thr' ? 0 : (A.cursor != null ? A.cursor : 0); delete A.tk['st-fe'];
      C.task('st-fe', 'wall2d', { x_mm: [SC.feX != null ? SC.feX : t2.summary.T_wg_max_x_mm] }, { run: true, label: 'Wall cell FE', stage: 'structure' }); ST.structure.fe();
    }
  });
  /* the three-fire results (disk or run) refresh the page and take the same task slot after a run */
  C.STRUCT_KIND = kindCase;
})(CAE);
