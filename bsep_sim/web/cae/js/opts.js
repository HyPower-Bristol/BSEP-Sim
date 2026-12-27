// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the cooling stage's engine options. Input rows (hot-wall roughness, coating, survival screens; all off by default) are added to
   C.ROWS.cooling and read engine.cfg; the cards (C.optsCards / C.optsUpdate) show their results. Results come from the task opts_results (the live tier 2 does
   not carry these keys); the channel-fault what-if is the task cae_fault (progress, cancel). Docs: docs/models/heat-roughness.md, heat-survival-screens.md.
   Pure helpers are in opts_pure.js (tested in node by tests/test_cae_opts.py). */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, CHIPW, A, wk, cap } = C;
  const OP = C.OPTS = {};
  CHIPG.off = '<svg viewBox="0 0 12 12" class="sg"><path d="M2.5 6h7" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>'; CHIPW.off = 'Off';

  Object.assign(OP, window.CAE_OPTS);

  /* ---- config access ---- */
  const cfg = () => engine.cfg || {}, rg = () => (cfg().gas_side || {}).roughness || null, ct = () => cfg().coating || null, sc = () => cfg().screens || {};
  const boil = () => ((cfg().cooling || [])[0] || {}).correlation === 'liu_winterton', boilable = () => ['IPA', 'ETHANOL', 'WATER'].includes(((cfg().cooling || [])[0] || {}).coolant);
  const cool0 = () => (cfg().cooling || [])[0] || null, curved = () => (cool0() || {}).curvature === 'taylor';
  const basis = () => { const g = rg(); return !g ? 'ks' : g.k_rms != null ? 'k_rms' : g.ra != null ? 'ra' : 'ks'; };
  const BL = { ks: 'sand-grain ks', k_rms: 'rms height', ra: 'Ra' };
  A.optMem = A.optMem || {};
  const sel = (id, cur, opts) => '<select data-ropt="' + id + '" aria-label="' + H(id) + '" style="max-width:150px">' + opts.map(o => '<option value="' + H(o[0]) + '"' + (o[0] === cur ? ' selected' : '') + '>' + H(o[1]) + '</option>').join('') + '</select>';
  const onOff = (id, on) => sel(id, on ? 'on' : 'off', [['off', 'Off'], ['on', 'On']]);
  const state = on => () => (on() ? 'fixed' : 'off');
  const obj = (path, cur, patch) => ({ [path]: Object.assign({}, cur || {}, patch) });
  const num_ = (k, lab, o) => Object.assign({ k, lab, any: 1, kind: '', noVar: 1 }, o);

  OP.rows = [
    { k: 'o_h_rough', head: 'Hot-wall roughness', wk: 'rough', lab: 'Hot-wall roughness' },
    { k: 'o_rough', lab: 'Hot-wall roughness', wk: 'rough', vkey: 'gas_side.roughness.on', html: () => onOff('rough.on', !!rg()), stateFn: state(() => !!rg()) },
    { k: 'o_rbasis', lab: 'Roughness given as', wk: 'rough-inputs', vkey: 'gas_side.roughness.basis', hide: () => !rg(), html: () => sel('rough.basis', basis(), [['ks', 'Sand-grain ks'], ['k_rms', 'rms height'], ['ra', 'Ra']]), stateFn: () => 'fixed' },
    num_('o_rval', null, { get rp() { return 'gas_side.roughness.' + basis(); }, get lab() { return 'Roughness, ' + BL[basis()]; }, wk: 'rough-inputs', vkey: 'gas_side.roughness.value', kind: 'Lum', dp: 4, hide: () => !rg(), get: () => (rg() || {})[basis()], set: si => obj('gas_side.roughness', rg(), { [basis()]: si }) }),
    num_('o_rsk', 'Skewness', { rp: 'gas_side.roughness.skewness', wk: 'rough-inputs', vkey: 'gas_side.roughness.skew', dp: 3, hide: () => !rg() || basis() === 'ks', get: () => (rg() || {}).skewness == null ? 0 : rg().skewness, set: si => obj('gas_side.roughness', rg(), { skewness: si }) }),
    num_('o_rfrom', 'Finished from', { rp: 'gas_side.roughness.finished_from', wk: 'rough-inputs', vkey: 'gas_side.roughness.finished', kind: 'Lmm', blank: 1, dp: 4, hide: () => !rg(), get: () => (rg() || {}).finished_from, set: si => obj('gas_side.roughness', rg(), si == null ? { finished_from: null, finished_to: null } : { finished_from: si, finished_to: (rg() || {}).finished_to == null ? 0 : rg().finished_to }) }),
    num_('o_rto', 'Finished to', { rp: 'gas_side.roughness.finished_to', wk: 'rough-inputs', vkey: 'gas_side.roughness.finished', kind: 'Lmm', blank: 1, dp: 4, hide: () => !rg(), get: () => (rg() || {}).finished_to, set: si => obj('gas_side.roughness', rg(), si == null ? { finished_from: null, finished_to: null } : { finished_to: si, finished_from: (rg() || {}).finished_from == null ? -0.01 : rg().finished_from }) }),
    { k: 'o_rsm', lab: 'Smooth below', wk: 'rough-smooth', vkey: 'gas_side.roughness.smooth', hide: () => !rg(), html: () => sel('rough.smooth', (rg() || {}).smooth_below || 'nikuradse_5', [['nikuradse_5', 'ks+ 5, Nikuradse'], ['boldman_20', 'ks+ 20, Boldman'], ['none', 'No cut-off']]), stateFn: () => 'fixed' },

    { k: 'o_h_coat', head: 'Coating', wk: 'tbc', lab: 'Coating' },
    { k: 'o_coat', lab: 'Coating on the hot wall', wk: 'tbc', vkey: 'coating.on', html: () => onOff('coat.on', !!ct()), stateFn: state(() => !!ct()) },
    num_('o_ct', 'Coating thickness', { rp: 'coating.thickness', wk: 'tbc', vkey: 'coating.thickness', kind: 'Lum', dp: 4, hide: () => !ct(), get: () => (ct() || {}).thickness, set: si => obj('coating', ct(), { thickness: si }) }),
    num_('o_ck', 'Coating conductivity', { rp: 'coating.conductivity', wk: 'tbc', vkey: 'coating.conductivity', unit: 'W/(m K)', dp: 3, hide: () => !ct(), get: () => (ct() || {}).conductivity, set: si => obj('coating', ct(), { conductivity: si }) }),
    num_('o_cbt', 'Bond layer thickness', { rp: 'coating.bond_thickness', wk: 'tbc', vkey: 'coating.bond_thickness', kind: 'Lum', dp: 4, hide: () => !ct(), get: () => (ct() || {}).bond_thickness == null ? 0 : ct().bond_thickness, set: si => obj('coating', ct(), { bond_thickness: si }) }),
    num_('o_cbk', 'Bond layer conductivity', { rp: 'coating.bond_conductivity', wk: 'tbc', vkey: 'coating.bond_conductivity', unit: 'W/(m K)', dp: 3, blank: 1, hide: () => !ct(), get: () => (ct() || {}).bond_conductivity, set: si => obj('coating', ct(), { bond_conductivity: si }) }),
    num_('o_cbl', 'Bond line limit', { rp: 'coating.bond_T_limit', wk: 'tbc', vkey: 'coating.bond_limit', kind: 'T', blank: 1, hide: () => !ct(), get: () => (ct() || {}).bond_T_limit, set: si => obj('coating', ct(), { bond_T_limit: si }) }),
    num_('o_csl', 'Coating surface limit', { rp: 'coating.surface_T_limit', wk: 'tbc', vkey: 'coating.surface_limit', kind: 'T', blank: 1, hide: () => !ct(), get: () => (ct() || {}).surface_T_limit, set: si => obj('coating', ct(), { surface_T_limit: si }) }),

    { k: 'o_h_scr', head: 'Screens', wk: 'screens', lab: 'Screens' },
    { k: 'o_sax', lab: 'Axial conduction', wk: 'axial', vkey: 'screens.axial', html: () => onOff('scr.axial', !!sc().axial_conduction), stateFn: state(() => !!sc().axial_conduction) },
    { k: 'o_sip', lab: 'IPA decomposition', wk: 'ipa-decomp', vkey: 'screens.ipa', html: () => onOff('scr.ipa', !!sc().ipa_decomposition), stateFn: state(() => !!sc().ipa_decomposition) },
    { k: 'o_scv', lab: 'Channel curvature', wk: 'curvature', vkey: 'cooling.curvature', hide: () => !cool0(), html: () => onOff('scr.curv', curved()), stateFn: state(curved) },
    { k: 'o_ssc', lab: 'Supercritical regime', wk: 'supercritical', vkey: 'screens.supercritical', html: () => onOff('scr.sc', !!sc().supercritical_regime), stateFn: state(() => !!sc().supercritical_regime) }
  ];
  C.ROWS.cooling.push(...OP.rows);
  C.ROWS.cooling.push({ k: 'o_sw2', lab: '2-D wall section', wk: 'wall-section', vkey: 'screens.wall_section', html: () => onOff('scr.w2', !!sc().wall_section), stateFn: state(() => !!sc().wall_section) });
  C.ROWS.cooling.push({ k: 'o_boil', lab: 'Boiling at the wall', wk: 'flow-boiling', vkey: 'cooling.correlation', hide: () => !boilable(), html: () => onOff('cool.boil', boil()), stateFn: state(boil) });
  /* the channel count is the count at the exit and throat; a split doubles it toward the injector, so the unit says so */
  const nrow = C.ROWS.cooling.find(r => r.k === 'n'); if (nrow) Object.defineProperty(nrow, 'unit', { get() { const t = engine.s.t1, s = t && t.circuits && t.circuits[0] && t.circuits[0].sections; if (!s) return ''; const hi = Math.max(...s.n_channels); return hi > ((cfg().cooling || [])[0] || {}).n_channels ? 'to ' + hi + ' at the injector' : ''; } });

  const sets = OP.sets = {
    'rough.on': v => { if (v === 'on') engine.edit('gas_side.roughness', A.optMem.rough || { ks: 25e-6 }); else { A.optMem.rough = rg(); engine.edit('gas_side.roughness', null); } },
    'rough.basis': v => { const g = rg(); if (g) engine.edit('gas_side.roughness', OP.convert(g, v)); },
    'rough.smooth': v => { const g = rg(); if (g) engine.edit('gas_side.roughness', Object.assign({}, g, { smooth_below: v })); },
    'coat.on': v => { if (v === 'on') engine.edit('coating', A.optMem.coat || { thickness: 100e-6, conductivity: 0.9 }); else { A.optMem.coat = ct(); engine.edit('coating', null); } },
    'scr.axial': v => engine.edit('screens', Object.assign({ axial_conduction: false, ipa_decomposition: false }, sc(), { axial_conduction: v === 'on' })),
    'scr.ipa': v => engine.edit('screens', Object.assign({ axial_conduction: false, ipa_decomposition: false }, sc(), { ipa_decomposition: v === 'on' })),
    'scr.curv': v => engine.edit('cooling.0.curvature', v === 'on' ? 'taylor' : 'none'),
    'scr.sc': v => engine.edit('screens', Object.assign({ axial_conduction: false, ipa_decomposition: false }, sc(), { supercritical_regime: v === 'on' }))
  };
  sets['cool.boil'] = v => engine.edit('cooling.0.correlation', v === 'on' ? 'liu_winterton' : 'dittus_boelter');
  sets['scr.w2'] = v => engine.edit('screens', Object.assign({ axial_conduction: false, ipa_decomposition: false }, sc(), { wall_section: v === 'on' }));
  document.addEventListener('change', e => { const s = e.target.closest && e.target.closest('select[data-ropt]'); if (!s || !sets[s.dataset.ropt]) return; sets[s.dataset.ropt](s.value); C.log('Edited ' + s.getAttribute('aria-label').replace(/\./g, ' ') + ': ' + s.value); s.blur(); C.afterEdit(); });

  /* ---- result task ---- */
  const scrOn = () => !!(sc().axial_conduction || sc().ipa_decomposition || sc().supercritical_regime || curved() || boil());
  const anyOn = () => !!(rg() || ct() || scrOn());
  const optsTask = () => (anyOn() ? C.task('opts', 'opts_results', {}, { run: true, label: 'Options results', stage: 'cooling' }) : null);
  const badge = () => '<span class="unv" title="No test or CFD result supports this model yet">Unvalidated</span>';
  const ot = (head, rows) => '<table class="ot"><tr>' + head.map(h => '<th>' + h + '</th>').join('') + '</tr>' + rows.map(r => '<tr>' + r.map((c, i) => '<td' + (i ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</table>';
  const flags = (d, re) => (d && d.flags ? d.flags.filter(f => re.test(f)).map(f => '<div class="flg">' + GL.warn + '<span>' + H(C.unitText(f)) + '</span></div>').join('') : '');
  const kv = (rows) => '<table class="q">' + rows.map(r => '<tr><td class="sy">' + (r[3] ? wk(r[3], r[0]) : r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + (r[2] || '') + '</u></td><td class="s s-' + (r[4] || 'solve') + '">' + (r[4] === 'idle' ? '' : (r[5] || '')) + '</td></tr>').join('') + '</table>';
  const chip = (st, word) => '<span class="rg ' + st + '">' + (st === 'pass' ? GL.pass : st === 'fail' ? GL.fail : GL.idle) + word + '</span>';
  const KU = () => ku('T');
  Object.assign(OP, { badge, ot, flags, kv, chip, onOff, sel, num_, KU });          // shared with r13_models.js

  C.optsCards = () => {
    const card = C.card;
    return card('sec-rough', 'rough', 'Hot-wall roughness', 'F = h rough / h smooth along the wall', '<div id="roughBody"></div>', badge())
      + card('sec-coat', 'tbc', 'Coating', 'thermal-barrier layer on the hot face', '<div id="coatBody"></div>', badge())
      + card('sec-screens', 'screens', 'Screens', 'axial conduction, IPA decomposition, channel curvature, supercritical regime, boiling at the wall', '<div id="scrBody"></div>', badge())
      + card('sec-fault', 'fault', 'Channel fault', 'one blocked, partly blocked or rougher channel', '<div id="faultForm"></div><div id="faultBody"></div>', badge());
  };

  OP.faultForm = () => {
    const f = A.faultIn = A.faultIn || { fl: '10, 25, 50', ra: '' }, t = A.tk.fault, busy = t && t.busy;
    return '<div class="act"><label>Flow loss, %<input type="text" class="txt" id="fl-in" value="' + H(f.fl) + '" size="14"></label><label>Channel Ra, ' + ku('Lum') + '<input type="text" class="txt" id="fra-in" value="' + H(f.ra) + '" size="10" placeholder="none"></label>'
      + '<button class="bt sm def" id="fault-run"' + (busy ? ' disabled' : '') + '>Run the channel what-if</button><button class="bt sm" id="fault-cancel"' + (busy ? '' : ' disabled') + '>Cancel</button><span class="hint" id="fault-msg"></span></div>';
  };

  OP.update = () => {
    if (!q('#sec-rough')) return;
    const ff = q('#faultForm'); if (ff && !ff.firstChild) ff.innerHTML = OP.faultForm();
    const t = optsTask(), d = t && t.d, busy = t && t.busy && !d, S = d ? d.summary : {}, on = { r: !!rg(), c: !!ct(), a: !!sc().axial_conduction, i: !!sc().ipa_decomposition };
    const wait = busy ? C.waitBox('Calculating', 'lines') : t && t.err ? '<div class="empty">' + H(t.err) + '</div>' : '';
    /* roughness */
    const rb = q('#roughBody'); if (rb) {
      let h = '';
      if (!on.r) h += '<div class="hint">Off. Switch it on under Hot-wall roughness in the inputs.</div>';
      else if (!d) h += wait || '<div class="hint">Calculating</div>';
      else {
        const r = d.rough || {};
        h += kv([['Factor F, peak', fmt(S.gas_rough_F_max, 2), '', 'rough', 'solve', ''], ['Factor F, throat', fmt(S.gas_rough_F_throat, 2), '', 'rough', 'solve', ''], ['ks+ at the throat', fmt(S.gas_rough_ks_plus_throat, 1), OP.regime(S.gas_rough_ks_plus_throat), 'rough-smooth', 'solve', ''], ['ks+, peak', fmt(S.gas_rough_ks_plus_max, 1), '', 'rough-smooth', 'solve', ''], ['Sand-grain ks', fmt(S.gas_rough_ks * 1e6, 1), ku('Lum'), 'rough-inputs', 'solve', '']]) + '<div id="rough-ch"></div>' + flags(d, /roughness/i);
      }
      rb.innerHTML = h; if (d && on.r) OP.drawRough(q('#rough-ch'), d.rough);
    }
    /* coating */
    const cb = q('#coatBody'); if (cb) {
      let h = '';
      if (!on.c) h = '<div class="hint">Off. Switch it on under Coating in the inputs.</div>';
      else if (!d || !d.coating) h = wait || '<div class="hint">Calculating</div>';
      else {
        const c = d.coating, row = (lab, v, lim, id) => ['<span class="sy">' + wk('tbc', lab) + '</span>', fmt(v, 0) + ' ' + KU(), lim == null ? 'no limit given' : fmt(lim, 0) + ' ' + KU(), lim == null ? chip('idle', 'No limit') : v <= lim ? chip('pass', 'Within') : chip('fail', 'Over by ' + fmt(v - lim, 0) + ' ' + KU())];
        h = ot(['Quantity', 'Peak', 'Limit', ''], [row('Coating surface', S.tbc_T_surface_max, c.surface_T_limit), row('Bond line', S.tbc_T_bond_max, c.bond_T_limit)])
          + '<div class="hint">Bond line peak at x ' + C.mmT(S.tbc_T_bond_x * 1e3, 1) + '. The limits are the ones given in the inputs. None is assumed. Not in the wall stress model.</div><div id="coat-ch"></div>' + flags(d, /tbc/i);
        cb.innerHTML = h; OP.drawCoat(q('#coat-ch'), c); return OP.rest(d, wait);
      }
      cb.innerHTML = h;
    }
    OP.rest(d, wait);
  };
  OP.rest = (d, wait) => {
    const S = d ? d.summary : {};
    const sb = q('#scrBody'); if (sb) {
      let h = '';
      if (!scrOn()) h = '<div class="hint">All off. Switch them on under Screens in the inputs.</div>';
      else if (!d) h = wait || '<div class="hint">Calculating</div>';
      else {
        if (sc().axial_conduction) h += '<div class="sub2">' + wk('axial', 'Axial conduction at the throat') + '</div>' + kv([['Peak, 1-D march', kd('T', S.axial_T_peak_1d, 0), ku('T'), 'axial', 'solve', ''], ['Peak, with conduction', kd('T', S.axial_T_peak_screen, 0), ku('T'), 'axial', 'solve', ''], ['Throat window drop', fmt(KIND.dT.to(S.axial_throat_peak_drop), 1), ku('dT'), 'axial', 'solve', ''], ['Global peak drop', fmt(KIND.dT.to(Math.abs(S.axial_peak_drop) < 0.05 ? 0 : S.axial_peak_drop), 1), ku('dT'), 'axial', 'solve', ''], ['Fin length, throat', fmt(S.axial_fin_length_throat * 1e3, 2), 'mm', 'axial', 'solve', '']]) + '<div id="axial-ch"></div>' + flags(d, /axial/i);
        if (sc().ipa_decomposition) h += '<div class="sub2">' + wk('ipa-decomp', 'IPA decomposition exposure') + '</div>' + (S.ipa_decomp_conv_bulk == null ? '<div class="hint">The coolant is not IPA, so there is no exposure number.</div>' : kv([['Conversion, bulk', OP.sci(S.ipa_decomp_conv_bulk), '', 'ipa-decomp', 'solve', ''], ['Conversion, wall film bound', OP.sci(S.ipa_decomp_conv_wall_film), '', 'ipa-decomp', 'solve', ''], ['Coolant wall, peak', kd('T', S.ipa_decomp_T_wc_max, 0), ku('T'), 'ipa-decomp', 'solve', ''], ['Residence in the jacket', fmt(S.ipa_decomp_residence_s, 3), 's', 'ipa-decomp', 'solve', '']]) + '<div class="hint">An exposure number. No decomposition or coking wall limit is held, so it has no pass or fail.</div>' + flags(d, /ipa decomposition/i));
        if (curved()) h += '<div class="sub2">' + wk('curvature', 'Channel curvature') + '</div>' + kv([['Factor on h, lowest', fmt(S.c0_curv_h_factor_min, 2), '', 'curvature', 'solve', ''], ['Factor on h, highest', fmt(S.c0_curv_h_factor_max, 2), '', 'curvature', 'solve', ''], ['Factor on friction, highest', fmt(S.c0_curv_f_factor_max, 2), '', 'curvature', 'solve', ''], ['Stations where it acts', fmt(100 * S.c0_curv_active_fraction, 0), '%', 'curvature', 'solve', '']]) + '<div class="hint">In the march: the wall temperature and pressure above include it.</div>' + flags(d, /coolant curvature/i);
        if (sc().supercritical_regime) h += '<div class="sub2">' + wk('supercritical', 'Supercritical regime') + '</div>' + (S.sc_buoyancy_max == null ? '' : kv([['Buoyancy group, peak', OP.sci(S.sc_buoyancy_max), '', 'supercritical', 'solve', ''], ['Limit', '1 e-5', '', 'supercritical', 'idle'], ['Acceleration parameter, peak', OP.sci(S.sc_K_max), '', 'supercritical', 'solve', ''], ['From heating alone', OP.sci(S.sc_K_heating_max), '', 'supercritical', 'solve', '']])) + flags(d, /supercritical regime/i);
      }
      if (d && boil()) { const m = S.boil_chf_margin_min; h += '<div class="sub2">' + wk('flow-boiling', 'Boiling at the wall') + '</div>' + (S.boil_stations ? kv([['Stations with boiling', fmt(S.boil_stations, 0), '', 'flow-boiling', 'solve', ''], ['Coefficient at the channel floor, up to', fmt(S.boil_gain_max, 2) + ' times', '', 'flow-boiling', 'solve', ''], ['Critical over actual heat flux, lowest', fmt(m, 2), m > 1.000001 ? (m < 1.2 ? 'less than 1.2, no clear pass' : '') : 'the wall dries out', 'flow-boiling', 'solve', m > 1.000001 ? '' : chip('fail', 'Fail')]]) : '') + flags(d, /^boiling circuit/i); }
      sb.innerHTML = h; if (d && d.axial && sc().axial_conduction) OP.drawAxial(q('#axial-ch'), d.axial);
    }
    OP.fault();
  };

  /* ---- charts ---- */
  OP.drawRough = (host, r) => {
    if (!host || !r) return; const sh = OP.finishedShade(r), m = C.model;
    C.chart(host, { h: 150, series: [{ n: 'F', c: '--s2', x: r.x_mm, y: r.F }], xlo: m ? m.xmin : undefined, xhi: m ? m.xmax : undefined, ylo: 1, unit: '', dec: 2, xlab: 'x, mm from throat', sync: true, shade: sh ? { x0: sh.x0, x1: sh.x1, c: '--s1', op: 0.14 } : null, marks: [{ x: 0, y: C.interp(r.x_mm, r.F, 0), label: 'throat', dy: -10 }], tipTitle: x => 'x ' + C.mmT(x, 1) });
    host.insertAdjacentHTML('beforeend', '<div class="hint">' + (sh ? 'Shaded: finished region, ' + fmt(sh.x0, 0) + ' to ' + C.mmT(sh.x1, 0) + ', treated as smooth. ' : '') + 'F is 1 where the wall is hydraulically smooth.</div>');
  };
  OP.drawCoat = (host, c) => {
    const m = C.model, lim = c.surface_T_limit; if (!host) return;
    const ser = [{ n: 'Coating surface', c: '--s2', x: c.x_mm, y: c.T_surface }, { n: 'Bond line', c: '--s4', x: c.x_mm, y: c.T_bond }];
    if (c.bond_T_limit != null) ser.push({ n: 'Bond limit', c: '--s4', x: c.x_mm, y: c.x_mm.map(() => c.bond_T_limit), dash: '5 4', w: 1.2 });
    C.chart(host, { h: 150, series: ser, xlo: m ? m.xmin : undefined, xhi: m ? m.xmax : undefined, unit: KU(), dec: 0, xlab: 'x, mm from throat', sync: true, limit: lim != null ? { y: lim, label: 'Surface limit ' + fmt(lim, 0) + ' ' + KU() } : null, tipTitle: x => 'x ' + C.mmT(x, 1) });
  };
  OP.drawAxial = (host, a) => {
    if (!host) return; const o = a.x_mm.map((x, i) => i).filter(i => Math.abs(a.x_mm[i]) <= 40);
    C.chart(host, { h: 130, series: [{ n: '1-D march', c: '--s2', x: o.map(i => a.x_mm[i]), y: o.map(i => a.T1[i]) }, { n: 'With conduction', c: '--s1', x: o.map(i => a.x_mm[i]), y: o.map(i => a.T2[i]), dash: '5 4' }], unit: KU(), dec: 0, xlab: 'x, mm from throat', tipTitle: x => 'x ' + C.mmT(x, 1) });
  };


  /* ---- channel fault ---- */
  OP.runFault = () => {
    const f = A.faultIn, fl = OP.parseList(f.fl, 0.01), ra = OP.parseList(f.ra, 1e-6), m = q('#fault-msg');
    if (fl === null || ra === null || (!fl.length && !ra.length) || fl.some(v => v >= 1)) { if (m) m.textContent = 'Flow loss: percentages from 0 to 100, separated by commas. Ra in micrometres.'; return; }
    A.faultP = { flow_loss: fl, ra }; delete A.tk.fault; C.log('The job "Channel fault what-if" has been submitted for analysis.');
    C.task('fault', 'cae_fault', A.faultP, { run: true, label: 'Channel fault what-if', stage: 'cooling' }); q('#faultForm').innerHTML = OP.faultForm(); OP.fault();
  };
  /* 3-D view: the channel the fault result is for. The what-if has no channel position (no conduction between channels), so channel 1 stands in. */
  C.faultChannel = v => { const t = A.tk.fault; if (!t || !t.d || t.busy || (v && v.opts && v.opts.test)) return -1; return t.key === engine.key() + JSON.stringify(A.faultP || {}) ? 0 : -1; };
  const v3 = () => { const V = C.view3d; if (V) [V.stageView && V.stageView(), V.resView && V.resView()].forEach(S => { if (S && S.alive) S.invalidate(); }); };
  OP.fault = () => {
    v3();
    const host = q('#faultBody'); if (!host) return; const t = A.tk.fault, msg = q('#fault-msg'), pr = engine.s.tprog.cae_fault;
    let h = ''; const rb_ = q('#fault-run'), cb_ = q('#fault-cancel'); if (rb_) rb_.disabled = !!(t && t.busy); if (cb_) cb_.disabled = !(t && t.busy);
    if (t && t.busy) { const fr = pr && pr.frac || 0; if (msg) msg.textContent = 'Running, ' + Math.round(fr * 100) + '%'; h = '<div class="pbar"><i style="width:' + Math.round(fr * 100) + '%"></i></div>'; }
    else if (msg) msg.textContent = t && t.superseded ? 'Cancelled' : t && t.err ? t.err : '';
    const d = t && t.d;
    if (d) {
      const stale = t.key !== (engine.key() + JSON.stringify(A.faultP || {})); const lim = d.limit_K;
      h += (stale ? '<div class="hint">Out of date: the design changed since this run. Run it again.</div>' : '') + ot(['Case', 'Flow, faulty / nominal', 'Faulty peak, ' + ku('T'), 'Others peak, ' + ku('T'), 'Faulty minus others, ' + ku('dT'), 'Coolant out, ' + ku('T')], d.cases.map(c => {
        const s = OP.faultStats(c); if (c.case === 'healthy') return ['Healthy', '1.00', kd('T', s.f, 0), kd('T', s.o, 0), '0', kd('T', c.faulty.T_out, 0)];
        return s ? [H(c.case), fmt(c.m_faulty_over_nom, 2), kd('T', s.f, 0) + (lim != null && s.f > lim ? ' ' + GL.fail : ''), kd('T', s.o, 0), fmt(KIND.dT.to(s.d), 0), kd('T', c.faulty.T_out, 0)] : [H(c.case), fmt(c.m_faulty_over_nom, 2), '<span title="' + H(c.failure || '') + '">no steady solution</span>', '', '', ''];
      }));
      const bad = d.cases.filter(c => c.failure); if (bad.length) h += '<div class="hint">' + H(bad.map(c => c.case + ': ' + c.failure).join('. ')) + '</div>';
      h += '<div id="fault-ch"></div><div class="hint">' + H(d.basis) + ' ' + (d.cases.some(c => !c.failure && c.faulty.T_wall_max == null) ? 'The peaks leave out the heat that spreads sideways in the wall: not checked for this layout.' : 'The peaks count the heat that spreads sideways in the wall, the curves do not.') + '</div>';
    } else if (!(t && t.busy)) h += '<div class="hint">Not run. Runs a march at each flow and Ra, takes a few seconds to a few minutes.</div>';
    host.innerHTML = h; if (d) OP.drawFault(q('#fault-ch'), d);
  };
  OP.drawFault = (host, d) => {
    if (!host) return; const ok = d.cases.filter(c => c.line_faulty), m = C.model; if (!ok.length) return;
    const ser = [{ n: 'Healthy', c: '--ink2', x: ok[0].line_faulty.x_mm, y: ok[0].line_faulty.T_wg, dash: '5 4', w: 1.3 }], cols = ['--s2', '--s4', '--s3', '--s5', '--s7', '--s6'];
    ok.slice(1).forEach((c, i) => ser.push({ n: 'Faulty ' + c.case.replace(/ \(.*/, ''), c: cols[i % cols.length], x: c.line_faulty.x_mm, y: c.line_faulty.T_wg, w: 1.9 }));
    const lastOk = ok.length > 1 ? ok[ok.length - 1] : null; if (lastOk && lastOk.line_others) ser.push({ n: 'Others', c: '--s1', x: lastOk.line_others.x_mm, y: lastOk.line_others.T_wg, w: 1.3 });
    C.chart(host, { h: 170, series: ser, xlo: m ? m.xmin : undefined, xhi: m ? m.xmax : undefined, unit: KU(), dec: 0, xlab: 'x, mm from throat', sync: true, limit: d.limit_K ? { y: d.limit_K, label: 'Limit ' + fmt(d.limit_K, 0) + ' ' + KU() } : null, right: 150, tipTitle: x => 'x ' + C.mmT(x, 1) });
    host.insertAdjacentHTML('beforeend', '<div class="hint">Hot-wall temperature of the faulty channel against the others, along the engine.</div>');
  };
  document.addEventListener('click', e => { if (e.target.closest('#fault-run')) OP.runFault(); if (e.target.closest('#fault-cancel')) { engine.cancel('cae_fault'); } });
  document.addEventListener('input', e => { if (e.target.id === 'fl-in') A.faultIn.fl = e.target.value; if (e.target.id === 'fra-in') A.faultIn.ra = e.target.value; });
  engine.on('taskprog', n => { if (n === 'cae_fault' && A.tk.fault && A.tk.fault.busy && q('#fault-msg')) OP.fault(); });

  /* ---- context visualiser: F against x with the finished region shaded ---- */
  if (C.cvisis) C.cvisis.register({
    id: 'rough', title: 'Roughness factor along x', keys: /^cooling:gas_side\.roughness\./,
    draw(host) {
      const t = optsTask(), r = t && t.d && t.d.rough; if (!r) { host.innerHTML = '<div class="hint" style="padding:10px 0">Waiting for the calculation.</div>'; return; }
      host.innerHTML = '<div id="cvrough"></div>'; OP.drawRough(q('#cvrough', host), Object.assign({}, r));
    }
  });
})(CAE);
/* "unvalidated" in server text is shown as the small UNVALIDATED tag, whatever the case it arrives in. The wrap only adds a span; no text is lowercased. */
(function (C) {
  const RX = /\bunvalidated\b/gi; let busy = false, queued = false;
  const skip = n => { for (let e = n.parentElement; e; e = e.parentElement) { const t = e.tagName; if (t === 'SCRIPT' || t === 'STYLE' || t === 'TEXTAREA' || t === 'INPUT' || t === 'SELECT' || t === 'OPTION' || t === 'svg' || t === 'TITLE' || e.classList.contains('unv') || e.id === 'log' || e.id === 'logbar') return true; } return false; };
  C.tagUnv = root => {
    if (!root) return; busy = true;
    try {
      const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), hit = []; let n;
      while ((n = w.nextNode())) { if (n.nodeValue.length > 9 && /unvalidated/i.test(n.nodeValue) && !skip(n)) hit.push(n); }
      for (const t of hit) {
        const f = document.createDocumentFragment(); let last = 0, m; RX.lastIndex = 0; const v = t.nodeValue;
        while ((m = RX.exec(v))) { if (m.index > last) f.appendChild(document.createTextNode(v.slice(last, m.index))); const sp = document.createElement('span'); sp.className = 'unv'; sp.textContent = 'UNVALIDATED'; f.appendChild(sp); last = m.index + m[0].length; }
        if (last < v.length) f.appendChild(document.createTextNode(v.slice(last))); t.parentNode.replaceChild(f, t);
      }
    } finally { busy = false; }
  };
  const go = () => { queued = false; C.tagUnv(document.getElementById('page')); };
  const pg = document.getElementById('page');
  if (pg && window.MutationObserver) new MutationObserver(() => { if (busy || queued) return; queued = true; requestAnimationFrame(go); }).observe(pg, { childList: true, subtree: true, characterData: true });
})(CAE);
