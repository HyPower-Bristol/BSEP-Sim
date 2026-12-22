// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the entry range of the inputs that are not part of the design file: the Test pages, thermocouple planning, the nozzle change and the purge.
   The inputs of the design have theirs from the server's schema (bsep_sim/server/schema.py). SI unless a unit is named. The ranges are wide: they stop a slip of
   the unit or the decimal point. Pure, tested in node (tests/test_form_range.py). */
(function (root) {
  const P = [2e5, 4e7], SUP = [1e5, 1.5e8], FLOW = [1e-4, 500], LEN = [1e-5, 0.05];
  const RANGE = {
    /* Test: as built */
    'tm:ab.throat_diameter': [1e-3, 0.5], 'tm:ab.wall_thickness': [1e-4, 0.02], 'tm:ab.channel_width': [1e-4, 0.02], 'tm:ab.channel_height': [1e-4, 0.05], 'tm:ab.roughness_ra': [0, 1e-4],
    'tm:ab.cda_fuel': [1e-8, 1e-2], 'tm:ab.cda_ox': [1e-8, 1e-2], 'tm:ab.tank_fuel_L': [0.1, 1e5], 'tm:ab.tank_ox_L': [0.1, 1e5],
    /* Test: predict fire, nozzle swap, envelope */
    'tm:f.pc': P, 'tm:f.of': [0.3, 20], 'tm:f.pf': SUP, 'tm:f.po': SUP, 'tm:f.mf': FLOW, 'tm:f.mo': FLOW, 'tm:f.burn': [0.05, 3600], 'tm:f.fuelT': [100, 500], 'tm:f.oxT': [55, 350], 'tm:f.pamb': [1, 2e5],
    'tm:f.eta': [0.3, 1.1], 'tm:f.cf': [0.01, 10], 'tm:f.hf': [0.05, 5], 'tm:f.orif': [1e-8, 1e-2], 'tm:f.pjo': [1e5, 1.5e8], 'tm:f.wm': FLOW, 'tm:f.wp': SUP, 'tm:f.wt': [273.15, 400],
    'tm:sw.eps': [1.5, 500], 'tm:sw.al': [3, 45], 'tm:sw.tn': [5, 60], 'tm:sw.te': [0, 30], 'tm:sw.lf': [0.4, 1.5],
    'tm:e.pcLo': P, 'tm:e.pcHi': P, 'tm:e.ofLo': [0.3, 20], 'tm:e.ofHi': [0.3, 20], 'tm:e.burn': [0.05, 3600], 'tm:e.nPc': [2, 40], 'tm:e.nOf': [2, 40],
    /* Test: plan, sensors, safety, cold flow, after the fire */
    'tm:pl.pc': P, 'tm:pl.of': [0.3, 20], 'tm:pl.b': [0.05, 3600], 'tm:sq.ox_lead': [0, 30], 'tm:sq.pc_ramp': [0.01, 30], 'tm:sq.shutdown_ramp': [0.01, 30], 'tm:sq.fuel_lag': [0, 30],
    'tm:sn.d': LEN, 'tm:sn.x': [-5, 5], 'tm:sn.lc': [1, 1e7], 'tm:sn.ff': FLOW, 'tm:sn.fo': FLOW, 'tm:sf.p0': [0, 1.5e8], 'tm:sf.dT': [0.01, 500],
    'tm:cf.T': [55, 400], 'tm:cf.d': SUP.map(v => v / 1e2), 'tm:cm.dp': [1e3, 1.5e8], 'tm:cm.mf': FLOW, 'tm:cm.mo': FLOW, 'tm:cm.t': [-10, 10], 'tm:af.amb': [1, 2e5],
    /* purge and fill */
    'tm:ms.md': [1e-6, 10], 'tm:ms.p': [1e4, 1e8], 'tm:ms.T': [100, 600], 'tm:ms.nv': [0.1, 1000], 'tm:ms.fq': [1e-4, 500],
    /* thermocouple planning */
    'tcf:xs': [-5, 5], 'tcf:x': [-5, 5], 'tcf:depths': [0, 0.05], 'tcf:angle': [-180, 180], 'tcf:dtol': [0, 5e-3], 'tcf:tol': [0, 200], 'tcf:d1': [0, 0.05], 'tcf:d2': [0, 0.05],
    'tcf:reading': [50, 3500], 'tcf:T1': [50, 3500], 'tcf:T2': [50, 3500], 'tcf:tau': [1e-4, 60],
    /* nozzle change */
    'nz:pc': P, 'nz:of': [0.3, 20], 'nz:eps': [1.5, 500], 'nz:pe': [1e3, 5e6], 'nz:length': [1e-3, 5], 'nz:alpha': [1, 45], 'nz:thetaE': [0, 40], 'nz:emis': [0.01, 1], 'nz:thick': [1e-4, 0.05], 'nz:burn': [0.05, 3600],
    'nz:sEps': [1.5, 500], 'nz:sAlpha': [3, 45], 'nz:sTn': [5, 60], 'nz:sTe': [0, 30], 'nz:sLf': [0.4, 1.5]
  };
  /* text: what was typed. c: { name, range, si(v), show(si), unit, words (allowed words of a list), list }. '' when it is right. */
  const error = (text, c) => {
    const parts = c.list ? String(text).split(c.words ? /[,;]+/ : /[,;\s]+/).map(v => v.trim()).filter(Boolean) : [String(text).trim()];
    for (const p of parts) {
      if (p === '' || c.words && c.words.test(p)) continue; const t = p.replace(',', '.').replace('\u2212', '-');
      if (!/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(t)) { if (c.free) continue; return c.name + ': Not a number.'; }
      const v = c.si(parseFloat(t)), R = c.range; if (!(v >= R[0] * (1 - 1e-9 * Math.sign(R[0])) && v <= R[1] * (1 + 1e-9 * Math.sign(R[1])))) return c.name + ': Between ' + c.show(R[0]) + ' and ' + c.show(R[1]) + (c.unit ? ' ' + c.unit : '') + '.';
    }
    return '';
  };
  /* notes of the fire prediction name settings by the key of the engine's own interface. Here they get the label of the input, or the page it is on. */
  const NOTES = [[/set eta_cstar \(number or map against Pc\)/g, 'type a measured c* efficiency above'], [/set pdms false to see the bare wall/g, 'set the Silica layer of the design to 0 to see the bare wall'],
    [/\bA_t Cd with Cd = 1\b/g, 'The throat area is used with a discharge coefficient of 1'], [/\bStand\.fuel_tank_L ?(\/|and|,) ?ox_tank_L\b/g, 'the tank volumes of the stand'], [/\beta_cstar\b/g, 'c* efficiency'], [/\bjacket_orifice_cda\b/g, 'Jacket restrictor'], [/\bp_hold\b|\bp_jacket_out\b/g, 'Held jacket outlet p'], [/\bp_sep\b/g, 'separation pressure']];
  const note = t => NOTES.reduce((s, [re, w]) => s.replace(re, w), String(t == null ? '' : t));
  if (typeof module !== 'undefined' && module.exports) { module.exports = { RANGE, error, note }; return; }
  const C = root.CAE, { H, wk } = C;
  const TC = { xs: 'Lmm', x: 'Lmm', depths: 'Lmm', dtol: 'Lmm', d1: 'Lmm', d2: 'Lmm', reading: 'T', T1: 'T', T2: 'T', tol: 'dT' }, NZK = { pc: 'P', pe: 'P', length: 'Lmm', thick: 'Lmm' };
  C.formError = el => {
    const d = el.dataset, id = d.tm != null ? 'tm:' + d.tm.replace(/^pl\.\d+\./, 'pl.') : d.tcf != null ? 'tcf:' + d.tcf : d.nz != null ? 'nz:' + (d.nz === 'val' ? C.A.nz.target : d.nz) : null, range = id && RANGE[id];
    if (!range || el.type === 'checkbox') return ''; const spec = d.tm != null ? C.TM.specs[d.tm] || {} : {}, k = d.tm != null ? (d.tm === 'cf.d' ? 'P' : spec.kind) : d.tcf != null ? TC[d.tcf] : NZK[id.slice(3)];
    const row = el.closest('tr'), lab = row && row.querySelector('.sy'), K = k && KIND[k], num4 = v => sig(v, 4);
    return error(el.value, { name: ((lab && lab.firstChild && lab.textContent) || 'Value').trim(), range, si: v => (K ? K.from(v) : spec.scale ? v / spec.scale : v), show: v => num4(K ? K.to(v) : spec.scale ? v * spec.scale : v), unit: K ? K.u() : spec.unit || '',
      list: d.tcf === 'xs' || d.tcf === 'depths' || d.tm === 'cf.d', words: d.tcf === 'xs' ? /^(throat|hottest|cursor)$/i : null, free: d.tm === 'f.eta' || d.tcf === 'xs' });
  };
  /* the wiki topic of a limit of the test stand, from the words of its name */
  C.limitLink = name => wk(typeof wikiTarget === 'function' && wikiTarget(name) || (/flow|pressure|thrust|burn/i.test(name) ? 'stand-limits' : 'test-plan'), H(C.noteText(name)));
  C.formRanges = RANGE; C.noteText = t => C.unitText(note(t));
})(typeof window !== 'undefined' ? window : globalThis);
