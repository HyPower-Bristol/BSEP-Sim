// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode: T8 Stand. A stand on record (limits, channels, instruments), the fire of T1 against it and what its instruments should read.
   The cards of test_stand_runs.js follow below. Tasks: stand_library, stand_fire, stand_save, stand_delete (bsep_sim/stand, docs/models/stand.md). */
(function (C) {
  const { q, H, GL, A } = C, TM = C.TM, init0 = TM.fireInit;
  TM.st = { list: null, rec: null, pick: 'AEL J1', i: 0, last: null };      /* there from the start: the page can be opened while a frozen copy is still loading */
  TM.fireInit = () => { init0(); TM.st.last = null; };
  const S = () => TM.st, clone = TM.clone, flags = l => (l && l.length ? '<ul class="flagl">' + l.map(f => '<li>' + H(C.unitText(f)) + '</li>').join('') + '</ul>' : '');
  const KINDS = [['load_cell', 'Load cell'], ['coriolis', 'Mass flow meter'], ['turbine', 'Turbine meter'], ['orifice', 'Orifice meter'], ['pressure', 'Pressure transducer']];
  const MEAS = { load_cell: [['thrust', 'Thrust']], pressure: [['pc', 'Chamber pressure'], ['p_fuel', 'Fuel delivery'], ['p_ox', 'Oxidiser delivery']] }, FLOW = [['mdot_fuel', 'Fuel flow'], ['mdot_ox', 'Oxidiser flow']];
  const ofRec = () => S().rec || {}, L = () => (ofRec().limits = ofRec().limits || {}), R = () => (ofRec().readings = ofRec().readings || { instruments: [] });
  const unit = k => ({ load_cell: { kind: 'F' }, coriolis: { kind: 'M' }, turbine: { scale: 1e3, unit: 'L/s' }, orifice: { kind: 'P' }, pressure: { kind: 'P', basis: 'g' } }[k]);
  /* a limit typed over a record is the user's own: it loses the source on record, and the record its built-in name (stand/library.py own) */
  const same = (a, b) => (a == null || b == null ? a == null && b == null : typeof a === 'object' ? Object.keys(b).every(k => same(a[k], b[k])) : sig(a, 5) === sig(b, 5));      // to the digits shown
  const touch = k => {
    const r = ofRec(), was = (S().list || []).find(x => x.name === S().pick); if (!was) return; r.source = r.source || {}; const rest = (r.changed || []).filter(x => x !== k), back = same(L()[k], (was.limits || {})[k]);
    if (back) { L()[k] = clone((was.limits || {})[k]); if ((was.source || {})[k]) r.source[k] = was.source[k]; r.changed = (was.changed || []).includes(k) ? rest.concat([k]) : rest; } else { delete r.source[k]; r.changed = rest.concat([k]).sort(); }
    if (was.built_in && !back && r.name === was.name) r.name = was.name + ', changed'; else if (was.built_in && !r.changed.length && r.name === was.name + ', changed') r.name = was.name;
    const el = q('[data-tm="st.name"]'); if (el) el.value = r.name; srcRows();
  };
  /* one source for each limit that was changed: a source belongs to the limit it was typed for */
  const LAB = { fuel_curve: 'Fuel pressure against flow', ox_curve: 'Oxidiser pressure against flow' }, srcRows = () => { const b = q('#t8Src'), ch = (ofRec().changed || []).filter(k => L()[k] != null); if (b) b.innerHTML = ch.length ? TM.tbl('Sources of the limits you changed', ch.map(k => ({ id: 'ss.' + k, lab: LAB[k] || k, text_in: true, ph: 'none', wk: 'stand-library', get: () => (ofRec().source || {})[k] || '', set: v => { if (v.trim()) ofRec().source[k] = v.trim(); else delete ofRec().source[k]; } }))) : ''; };
  const lim = (k, lab, o) => Object.assign({ id: 'st.' + (LAB[k] = lab, k), lab, opt: true, ph: 'not known', get: () => L()[k], set: v => { L()[k] = v; touch(k); }, wk: 'stand-library' }, o);
  const curve = (s, k, lab, o) => Object.assign({ id: 'st.' + s + k, lab, opt: true, ph: 'not known', wk: 'stand-library', get: () => (L()[s + '_curve'] || S()['c' + s] || {})[k], set: v => {
    const c = Object.assign({}, S()['c' + s] || L()[s + '_curve'] || {}, { [k]: v }); S()['c' + s] = c; L()[s + '_curve'] = c.p0 && c.mdot0 ? { p0: c.p0, mdot0: c.mdot0 } : null; touch(s + '_curve'); } }, o);
  const limRows = () => [lim('p_fuel_max', 'Fuel pressure, most', { kind: 'P', basis: 'abs' }), curve('fuel', 'p0', 'Fuel pressure, no flow', { kind: 'P', basis: 'g' }), curve('fuel', 'mdot0', 'Fuel flow, no pressure', { kind: 'M' }), lim('mdot_fuel_max', 'Fuel flow, most', { kind: 'M' }),
    lim('p_ox_max', 'Oxidiser pressure, most', { kind: 'P', basis: 'abs' }), curve('ox', 'p0', 'Oxidiser pressure, no flow', { kind: 'P', basis: 'g' }), curve('ox', 'mdot0', 'Oxidiser flow, no pressure', { kind: 'M' }), lim('mdot_ox_max', 'Oxidiser flow, most', { kind: 'M' }),
    lim('fuel_tank', 'Fuel tank, usable', { scale: 1e3, unit: 'L' }), lim('fuel_start_stop', 'Fuel lost, start and stop', { unit: 'kg', zero: true }), lim('ox_tank', 'Oxidiser tank, usable', { scale: 1e3, unit: 'L' }), lim('ox_start_stop', 'Oxidiser lost, chill and start', { unit: 'kg', zero: true }), lim('thrust_max', 'Thrust, most', { kind: 'F' })];
  const insRows = () => {
    const l = R().instruments, i = Math.min(S().i, l.length - 1), m = l[i]; if (!m) return [];
    const f = (k, lab, o) => Object.assign({ id: 'si.' + k, lab, opt: true, ph: 'not known', zero: true, get: () => m[k], set: v => { m[k] = v; }, wk: 'stand-readings' }, o), pc = { scale: 100, unit: '%' }, re = () => TM.nodes.T8.fillIn();
    return [{ id: 'si.pick', lab: 'Instrument', wk: 'stand-readings', sel: l.map((x, j) => [j, x.name]), get: () => i, set: v => { S().i = +v; }, after: re }, { id: 'si.name', lab: 'Name', text_in: true, get: () => m.name, set: v => { m.name = v; } },
      { id: 'si.kind', lab: 'Kind', sel: KINDS, get: () => m.kind, set: v => { l[i] = { name: m.name, kind: v, measures: (MEAS[v] || FLOW)[0][0], cda: v === 'orifice' ? 1e-5 : undefined }; }, after: re }, { id: 'si.meas', lab: 'Measures', sel: MEAS[m.kind] || FLOW, get: () => m.measures, set: v => { m.measures = v; } },
      f('full_scale', 'Full scale', unit(m.kind)), f('low', 'Smallest reading', unit(m.kind)), f('err_rd', 'Error, of reading', pc), f('err_fs', 'Error, of full scale', pc), f('source', 'Source of the error', { text_in: true })]
      .concat(m.kind === 'load_cell' ? [f('offset', 'Feed line force', { kind: 'F', pos: false }), f('err_offset', 'Its error', { kind: 'F' })] : m.kind === 'turbine' ? [f('err_T', 'Liquid T error', { kind: 'dT' }), f('k_factor', 'Pulses', { scale: 1e-3, unit: '/L' })]
        : m.kind === 'orifice' ? [f('cda', 'Effective area', { scale: 1e6, unit: 'mm²', opt: false }), f('err_cda', 'Error of the area', pc), f('err_T', 'Liquid T error', { kind: 'dT' })] : []);
  };
  const genRows = () => [{ id: 'sr.thr', lab: 'Throat diameter error', kind: 'Lmm', opt: true, ph: 'not known', zero: true, dp: 3, get: () => R().err_throat, set: v => { R().err_throat = v; }, wk: 'stand-readings' }, { id: 'sr.baro', lab: 'Barometer error', scale: 0.01, unit: 'mbar', opt: true, ph: 'not known', zero: true, get: () => R().err_baro, set: v => { R().err_baro = v; }, wk: 'stand-readings' }];
  const clean = () => { const r = clone(ofRec()); delete r.built_in; if (r.readings && !r.readings.instruments.length) r.readings = null; (r.readings ? r.readings.instruments : []).forEach(i => Object.keys(i).forEach(k => { if (i[k] == null) delete i[k]; })); return r; };
  const load = async keep => {
    const d = await engine.run('stand_library', {}), s = S(); s.list = d.stands; d.flags.forEach(f => C.log(f, 'w')); const r = d.stands.find(x => x.name === s.pick) || d.stands[0]; if (!keep || !s.rec) { s.rec = clone(r); s.pick = r.name; s.i = 0; s.cfuel = s.cox = null; }
  };
  const params = () => ({ record: clean(), setting: TM.setting() });
  TM.nodes.T8 = {
    html: () => TM.page('<div id="t8Banner"></div>' + TM.card('sec-stlim', 'stand-library', 'The fire on this stand', 'settings of T1 against the stand', '<div id="t8Lim"></div>') + TM.card('sec-stread', 'stand-readings', 'Expected readings', 'and how well the fire will be known', '<div id="t8Read"></div>') + TM.standCards.map(c => c.html()).join(''),
      '<div class="panelbox"><div id="t8In"></div><div class="act" style="padding:6px 0"><button class="bt sm def" id="t8Run">Check this fire</button><button class="bt sm" id="t8Add">Add an instrument</button><button class="bt sm" id="t8Rm">Remove it</button></div><div class="act" style="padding:0 0 6px"><button class="bt sm" id="t8Save">Save the stand</button><button class="bt sm" id="t8Del">Delete</button></div><div class="hint" id="t8Msg"></div></div>'),
    after() { TM.standCards.forEach(c => c.draw()); if (S().list) this.fillIn(); else load().then(() => { this.fillIn(); this.update(); }).catch(e => C.log('Stands: ' + e.message, 'e')); },
    run() { this.go(); },
    fillIn() {
      const b = q('#t8In'), s = S(); if (!b || !s.rec) return;
      b.innerHTML = TM.tbl('Stand', [{ id: 'st.pick', lab: 'On record', wk: 'stand-library', sel: s.list.map(x => [x.name, x.name]), get: () => s.pick, set: v => { s.pick = v; s.rec = clone(s.list.find(x => x.name === v)); s.i = 0; s.cfuel = s.cox = null; }, after: () => { this.fillIn(); this.update(); } }, { id: 'st.name', wk: 'stand-library', lab: 'Name to save as', text_in: true, get: () => s.rec.name, set: v => { s.rec.name = v; } }])
        + TM.tbl('Limits', limRows()) + '<div id="t8Src"></div>' + TM.tbl('Instruments', insRows().concat(R().instruments.length ? genRows() : []));
      srcRows(); q('#t8Del').disabled = !!(s.list.find(x => x.name === s.pick) || {}).built_in; q('#t8Rm').disabled = !R().instruments.length;
    },
    go() { const m = q('#t8Msg'); let p; try { p = params(); } catch (e) { m.textContent = e.message; return; } m.textContent = ''; S().last = p; TM.run('t8fire', 'stand_fire', p, 'Stand check'); this.update(); },
    update() {
      const a = q('#t8Lim'), b = q('#t8Read'); if (!a) return; TM.standCards.forEach(c => c.result()); const s = S(), t = s.last ? TM.get('t8fire', s.last) : null, d = t && t.d; let stale = false;
      try { stale = !!(d && JSON.stringify(params()) !== JSON.stringify(s.last)); } catch (e) { stale = true; }
      q('#t8Banner').innerHTML = TM.taskBanner(stale ? Object.assign({}, t, { old: true }) : t, 'Pick a stand, then Check this fire. About 15 s.');
      if (!d) { a.innerHTML = '<div class="empty">' + (t && t.busy ? '' : 'Not checked yet.') + '</div>'; b.innerHTML = ''; return; }
      const c = d.check, V = (v, u) => (v == null ? '-' : u === 'Pa' ? kd('P', v, 1) + ' ' + ku('P') + '(abs)' : u === 'N' ? kd('F', v) + ' ' + ku('F') : fmt(v, u === 's' ? 1 : 3) + ' ' + u), W = { ok: ['pass', 'Within'], fail: ['fail', 'Outside'], 'not checked': ['need', 'Not checked'] };
      const vw = c.verdict === 'ok' ? ['pass', 'Within every limit of ' + c.stand] : c.verdict === 'fail' ? ['fail', 'Outside a limit of ' + c.stand] : ['need', 'Not fully checked against ' + c.stand + ', see the list'];
      a.innerHTML = '<div class="banner' + (c.verdict === 'fail' ? ' bad' : '') + '">' + GL[vw[0]] + '<span>' + H(vw[1]) + '</span></div><div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Check</th><th>State</th><th style="text-align:right">This fire</th><th style="text-align:right">Limit</th></tr>'
        + c.rows.map(r => '<tr title="' + H((c.changed.includes(r.key) ? 'Changed by the user. ' : '') + (r.source || 'No source on record')) + '"><td class="sy">' + H(r.name) + '</td><td class="tm-st">' + GL[W[r.status][0]] + '<span>' + W[r.status][1] + '</span></td><td class="v">' + V(r.value, r.unit) + '</td><td class="v">' + (r.limit == null ? '-' : (r.kind === 'min' ? 'at least ' : '') + V(r.limit, r.unit)) + '</td></tr>').join('') + '</table></div>'
        + '<table class="q"><tr class="gh"><th colspan="2">Channels</th></tr>' + Object.entries({ thrust: 'Thrust', mdot_fuel: 'Fuel flow', mdot_ox: 'Oxidiser flow', pc: 'Chamber pressure', p_fuel: 'Fuel delivery', p_ox: 'Oxidiser delivery' }).map(e => '<tr><td class="sy">' + e[1] + '</td><td class="v">' + H(c.channels[e[0]] || 'none on record') + '</td></tr>').join('') + '</table>' + flags(c.flags);
      const r = d.readings; if (!r) { b.innerHTML = '<div class="empty">No instruments on record for this stand. Add one on the right.</div>'; return; }
      const read = x => (x.unit === 'Pa' ? kd('P', x.reading, 2) + ' ' + ku('P') + (x.kind === 'pressure' ? '(g)' : '') : x.unit === 'N' ? kd('F', x.reading) + ' ' + ku('F') : x.unit === 'm3/s' ? fmt(x.reading * 1e3, 4) + ' L/s' : fmt(x.reading, 4) + ' ' + x.unit), pct = (v, n) => (v == null ? 'not checked' : fmt(100 * v, n) + ' %');
      b.innerHTML = '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Instrument</th><th style="text-align:right">Reads</th><th style="text-align:right">Of full scale</th><th style="text-align:right">Error</th></tr>' + r.instruments.map(x => '<tr title="' + H(x.source || 'no source given') + '"><td class="sy">' + H(x.name) + '</td><td class="v">' + read(x) + (x.pulses ? '<br>' + fmt(x.pulses, 0) + ' pulses/s' : '') + '</td><td class="v">' + pct(x.share, 0) + '</td><td class="v">' + (!x.in_range ? 'out of range' : x.rel == null ? 'not checked' : '±' + pct(x.rel, 2)) + '</td></tr>').join('')
        + '</table><table class="q tm-chk"><tr class="gh"><th>Result of the fire</th><th style="text-align:right">Expected</th><th style="text-align:right">Error</th></tr>' + r.results.map(x => '<tr><td class="sy">' + H(x.name) + '</td><td class="v">' + fmt(x.value, { of: 3, mdot: 4, cstar: 0, isp: 1, cf: 3 }[x.key]) + { of: '', mdot: ' kg/s', cstar: ' m/s', isp: ' s', cf: '' }[x.key] + '</td><td class="v">' + (x.rel == null ? 'not checked' : '±' + pct(x.rel, 2)) + '</td></tr>').join('') + '</table></div>'
        + TM.ro('Thrust and the weather', [['At this ambient pressure', kd('F', r.site.thrust), ku('F'), 'stand-readings', 'solve'], ['At 1.01325 bar', kd('F', r.site.standard), ku('F'), 'stand-readings', 'solve'], ['Change for 10 mbar more', fmt(KIND.F.to(10 * r.site.per_mbar), 1), ku('F'), 'stand-readings', 'solve']])
        + (r.checks.length ? '<table class="q tm-chk"><tr class="gh"><th>Check</th><th style="text-align:right">Model</th><th style="text-align:right">Check value</th><th style="text-align:right">Ratio</th></tr>' + r.checks.map(k => '<tr title="' + H(k.method) + '"><td class="sy">' + H(k.quantity) + '</td><td class="v">' + pct(k.sim, 3) + '</td><td class="v">' + pct(k.hand, 3) + '</td><td class="v">' + fmt(k.ratio, 3) + '</td></tr>').join('') + '</table>' : '') + flags(r.flags);
    }
  };
  document.addEventListener('click', async e => {
    if (A.node !== 'T8' || A.mode !== 'test') return; const n = TM.nodes.T8, s = S(), m = q('#t8Msg'), id = (e.target.closest('button') || {}).id;
    if (id === 't8Run') n.go();
    if (id === 't8Add') { const l = R().instruments; l.push({ name: 'Instrument ' + (l.length + 1), kind: 'load_cell', measures: 'thrust' }); s.i = l.length - 1; n.fillIn(); }
    if (id === 't8Rm') { R().instruments.splice(Math.min(s.i, R().instruments.length - 1), 1); s.i = 0; n.fillIn(); }
    try {
      if (id === 't8Save') { const r = await engine.run('stand_save', { record: clean() }); s.pick = r.name; await load(); n.fillIn(); m.textContent = 'Saved as ' + r.name + '.'; }
      if (id === 't8Del') { await engine.run('stand_delete', { name: s.pick }); s.pick = 'AEL J1'; await load(); n.fillIn(); n.update(); m.textContent = 'Deleted.'; }
    } catch (er) { m.textContent = er.message; }
  });
})(CAE);
