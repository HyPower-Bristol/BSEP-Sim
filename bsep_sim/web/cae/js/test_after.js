// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode: T6 After the fire (AEL HDF5 or CSV in, verdict, traces against the prediction with a playhead) and T7 Calibration (inferred items,
   Accept or Reject each, Send to Design). Tasks: datafiles, ael_channels, hardware_files, after_fire (existing). Uploads use POST /api/upload (data/uploads).
   Uncertainty is shown only when a held-out residual or a source-stated measurement error exists; otherwise the label is UNVALIDATED. */
(function (C) {
  const { q, qa, H, GL, A, SY, wk } = C, TM = C.TM, dg = TM.dg;
  const AFCH = { pc: ['Chamber pressure', 1], p_jacket_in: ['Jacket inlet pressure'], T_jacket_in: ['Jacket inlet temperature'], p_jacket_out: ['Jacket outlet pressure'], T_jacket_out: ['Jacket outlet temperature'], mdot_ox: [C.oxName() + ' flow', 1], mdot_fuel: ['Fuel flow', 1], thrust: ['Thrust'] };
  const CH0 = { pc: 'PTX101', p_jacket_in: 'PTX104', T_jacket_in: 'TCX101', p_jacket_out: 'PTX105', T_jacket_out: 'TCX106', mdot_ox: 'M801', mdot_fuel: 'M730', thrust: 'LC190' };
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const pretty = s => String(s).replace(/[_-]+/g, ' ').replace(/^\w/, c => c.toUpperCase());
  const fireInfo = f => {
    let m = /(\d{4})(\d{2})(\d{2})_AEL_J\d(?:_J\d)?_([^/]+)\/\d{8}-(\d+)\.h5$/i.exec(f);
    if (m) return { kind: 'fire', sort: m[1] + m[2] + m[3] + m[5], label: (/^Simultaneous$/i.test(m[4]) ? 'Two stands at once' : pretty(m[4])) + ', ' + (+m[3]) + ' ' + MONTHS[+m[2] - 1] + ' ' + m[1] + ', run ' + m[5] };
    m = /\/r2s(\d\d)_([a-z0-9]+)_tests\.csv$/i.exec('/' + f); if (m) return { kind: 'table', sort: '0' + m[1] + m[2], label: pretty(m[2]) + ', reduced test table (R2S 20' + m[1] + ')' };
    return null;
  };
  const init0 = TM.fireInit;
  TM.fireInit = () => { init0(); TM.af = { path: '', fires: null, files: null, hwfiles: null, hw: '', kind: '', test_id: '', pamb: 101325, label: '', ch: Object.assign({}, CH0), chl: null, t: null, playing: false }; TM.cal = {}; TM.calSrc = null; TM.lastAf = null; };
  const afHw = () => (TM.af.hw === '' ? null : TM.af.hw);
  const hwFor = f => { const lo = String(f).toLowerCase(), nm = (TM.af.hwfiles || []).find(h => { const t = h.split(/[_-]/)[0].toLowerCase(); return t.length > 2 && lo.includes(t); }); return nm || null; };
  const afParams = () => {
    const a = TM.af, p = { path: a.path, p_amb: a.pamb }; if (a.label) p.label = a.label; if (a.test_id) p.test_id = a.test_id;
    if (/\.(h5|hdf5)$/i.test(a.path)) p.channels = Object.fromEntries(Object.entries(a.ch).filter(([, v]) => v)); if (a.map) { p.map = a.map; if (a.win) p.window = a.win; if (a.throat != null) p.throat_d = a.throat; } if (a.hw) p.hardware = a.hw; return p;
  };
  const missing = () => { const a = TM.af; return a.chl && a.chl.path === a.path ? Object.keys(AFCH).filter(k => AFCH[k][1] && !a.chl.channels.some(c => c.id === a.ch[k])) : []; };
  const afD = () => { const t = TM.lastAf ? TM.get('t6after', TM.lastAf) : null; return t && t.d ? t.d : null; };
  TM.afD = afD;
  TM.verdict = d => {
    const post = (d.residuals_posterior || []).filter(r => isNum(r.residual_pct) && !/chamber pressure|O\/F/i.test(r.quantity || '')), off = post.filter(r => Math.abs(r.residual_pct) > 10);
    return { ok: !!post.length && !off.length, none: !post.length, off };
  };

  /* ---------------- T6 ---------------- */
  const afRows = () => {
    const a = TM.af, fires = (a.fires || []).filter(x => x.kind === 'fire').sort((x, y) => y.sort.localeCompare(x.sort)), tabs = (a.fires || []).filter(x => x.kind === 'table');
    const up = (a.files || []).filter(f => /uploads\//.test(f)), r = [];
    r.push({ id: 'af.fire', lab: 'Past fire', sel: [['', fires.length ? 'Choose a fire (' + fires.length + ')' : 'None found under data/']].concat(fires.map(x => [x.path, x.label])), get: () => (fires.some(x => x.path === a.path) ? a.path : ''), set: v => { if (v) pick(v); }, wk: 'after-fire' });
    if (tabs.length) r.push({ id: 'af.tab', lab: 'Reduced test table', sel: [['', 'Choose a table']].concat(tabs.map(x => [x.path, x.label])), get: () => (tabs.some(x => x.path === a.path) ? a.path : ''), set: v => { if (v) pick(v); }, wk: 'after-fire' });
    if (up.length) r.push({ id: 'af.up', lab: 'Uploaded file', sel: [['', 'Choose an uploaded file']].concat(up.map(f => [f, f.split('/').pop()])), get: () => (up.includes(a.path) ? a.path : ''), set: v => { if (v) pick(v); }, wk: 'after-fire' });
    r.push({ id: 'af.hw', lab: 'Hardware fired', sel: [['', 'This frozen copy']].concat((a.hwfiles || []).map(h => [h, pretty(h)])), get: () => a.hw, set: v => { a.hw = v; }, wk: 'as-built-file' },
      { id: 'af.amb', lab: 'Ambient p', kind: 'P', basis: 'abs', get: () => a.pamb, set: v => { a.pamb = v; }, wk: 'after-fire' }, { id: 'af.name', lab: 'Name of this fire', text_in: true, get: () => a.label, set: v => { a.label = v; }, opt: true, ph: 'fire 1', wk: 'after-fire' });
    if (/_tests\.csv$/i.test(a.path)) r.push({ id: 'af.tid', lab: 'Test id', text_in: true, get: () => a.test_id, set: v => { a.test_id = v; }, wk: 'after-fire' });
    if (/\.(h5|hdf5)$/i.test(a.path)) { const L = a.chl && a.chl.path === a.path ? a.chl.channels : null; Object.keys(AFCH).forEach(k => { const row = { id: 'ch.' + k, lab: AFCH[k][0], text_in: true, get: () => a.ch[k], set: v => { a.ch[k] = v; }, opt: !AFCH[k][1], tag: AFCH[k][1] ? null : 'optional', wk: 'after-fire' }; if (L) row.sel = [['', AFCH[k][1] ? 'Choose the channel' : 'Not recorded']].concat(L.map(c => [c.id, c.id + ': ' + (c.name || '') + (c.units ? ' (' + c.units + ')' : '') + (c.rate ? ', ' + sig(c.rate, 4) + ' per s' + (c.even ? '' : ', uneven') : c.samples == null ? ', cannot be read' : '')])); r.push(row); }); }
    return r;
  };
  const pick = path => { const a = TM.af; a.path = path; a.map = a.win = a.throat = null; a.chl = null; a.t = null; if (!a.hw) { const h = hwFor(path); if (h) a.hw = h; } chan(); TM.nodes.T6.fillIn(); TM.nodes.T6.update(); };
  const chan = async () => { const a = TM.af, want = a.path; if (!/\.(h5|hdf5)$/i.test(want) || (a.chl && a.chl.path === want)) return; try { const d = await engine.run('ael_channels', { path: want }); if (a.path === want) { a.chl = d; const was = a.usual || CH0; ['mdot_ox', 'mdot_fuel', 'thrust'].forEach(k => { if (d.usual && d.usual[k] && a.ch[k] === was[k]) a.ch[k] = d.usual[k]; }); a.usual = Object.assign({}, CH0, d.usual); TM.nodes.T6.fillIn(); TM.nodes.T6.update(); } } catch (e) { if (!e.superseded) C.log('Channels: ' + e.message, 'e'); } };
  TM.nodes.T6 = {
    html: () => TM.page('<div id="t6Banner"></div>' + TM.card('sec-file', 'after-fire', 'File', 'AEL HDF5 or a reduced CSV', '<div class="act"><button class="bt sm" id="afUp">Upload a file from this computer</button><input type="file" id="afUpIn" accept=".csv,.h5,.hdf5" hidden><span class="hint" id="afUpMsg"></span></div><div id="t6Pick"></div>')
      + TM.card('sec-verdict', 'after-fire', 'Verdict', 'with the inferred values, against the measurement', '<div id="t6Verd"></div><div id="t6Hand"></div>') + TM.card('sec-traces', 'after-fire', 'Traces against the prediction', 'measured, with the steady window and the predicted values', '<div id="t6Pl"></div><div id="t6Tr"></div>') + TM.card('sec-res', 'after-fire', 'Prediction against the measurement', 'blind, then with the inferred values', '<div id="t6Res"></div>'),
      '<div class="panelbox"><div id="t6In"></div><div class="act" style="padding:6px 0"><button class="bt sm def" id="afRun">Compare with the prediction</button><span class="hint" id="t6Msg"></span></div></div>'),
    async after() {
      this.fillIn(); const a = TM.af; if (!a) return;                    /* no frozen copy is open yet */
      if (!a.fires) { try { a.fires = (await engine.run('datafiles', { fires: true })).files.map(f => Object.assign({ path: f }, fireInfo(f))).filter(x => x.kind); } catch (e) { if (!e.superseded) C.log('Fires: ' + e.message, 'w'); a.fires = []; } }
      if (!a.files) { try { a.files = (await engine.run('datafiles', { q: 'uploads/' })).files; if (a.path && /uploads\//.test(a.path) && !a.files.includes(a.path)) a.files.unshift(a.path); } catch (e) { a.files = a.files || []; } }
      if (!a.hwfiles) { try { a.hwfiles = (await engine.run('hardware_files', {})).files; } catch (e) { a.hwfiles = []; } }
      if (A.mode === 'test' && A.node === 'T6') { this.fillIn(); this.update(); }
    },
    fillIn() { const b = q('#t6In'); if (b && !(document.activeElement && b.contains(document.activeElement) && document.activeElement.tagName === 'INPUT')) { TM.specs = {}; b.innerHTML = TM.tbl('The fire', afRows()); } },
    run() { this.go(); },
    go() {
      const a = TM.af, m = q('#t6Msg'); if (!a.path) { m.textContent = 'Choose a file first.'; return; } if (/_tests\.csv$/i.test(a.path) && !a.test_id) { m.textContent = 'This file is a table of tests. Enter the test id first.'; return; }
      const ms = missing(); if (ms.length) { m.textContent = 'Choose the channel for ' + ms.map(k => AFCH[k][0].toLowerCase()).join(', ') + ' first.'; return; } m.textContent = '';
      TM.lastAf = afParams(); a.t = null; TM.run('t6after', 'after_fire', TM.lastAf, 'After the fire'); this.update(); C.log('The job "After the fire" has been submitted for analysis.');
    },
    update() {
      if (!q('#t6Pick')) return; const a = TM.af, t = TM.lastAf ? TM.get('t6after', TM.lastAf) : null, d = t && t.d, fi = a.path ? fireInfo(a.path) : null, want = a.path ? hwFor(a.path) : null;
      let bn = TM.taskBanner(t, 'Choose a fire, then Compare with the prediction.'); if (t && t.err && want && a.hw !== want && /IPA table|cannot pass|two-phase|saturation|no steady/i.test(t.err)) bn = '<div class="banner bad">' + GL.fail + '<span>This fire does not fit the hardware chosen. It was fired on ' + H(pretty(want)) + '. Choose it under Hardware fired and compare again.</span></div>';
      q('#t6Banner').innerHTML = bn;
      q('#t6Pick').innerHTML = a.path ? '<div class="ro"><span>Chosen</span><b>' + H(fi ? fi.label : a.path.split('/').pop()) + '</b></div>' + (want ? (a.hw === want ? '<div class="hint">The hardware chosen, ' + H(pretty(want)) + ', is the engine that fired this.</div>' : '<div class="banner">' + GL.warn + '<span>This fire is from the ' + H(pretty(want.split(/[_-]/)[0])) + ' engine, but the hardware chosen is ' + (a.hw ? H(pretty(a.hw)) : 'this frozen copy') + '. Pressures and flows from one engine do not fit the jacket of another.</span><button class="bt sm" id="afUseHw" data-hw="' + H(want) + '">Use ' + H(pretty(want)) + '</button></div>') : '<div class="hint">No saved hardware is held for this fire’s engine. The comparison uses ' + (a.hw ? H(pretty(a.hw)) : 'this frozen copy') + '.</div>') + '<div class="hint">The steady window and tare are chosen by the reduction code. The window used is drawn on the traces.</div>' : '<div class="empty">No file chosen.</div>';
      if (!d) { ['#t6Verd', '#t6Hand', '#t6Pl', '#t6Tr', '#t6Res'].forEach(s => { const e = q(s); if (e) e.innerHTML = s === '#t6Verd' ? '<div class="empty">' + (t && t.busy ? '' : 'No comparison yet.') + '</div>' : ''; }); return; }
      this.show(d);
    },
    show(d) {
      const v = TM.verdict(d), post = d.residuals_posterior || [], inf = d.inferred || {};
      q('#t6Verd').innerHTML = '<div class="tm-verd">' + (v.none ? GL.idle : v.ok ? GL.pass : GL.warn) + '<b>' + (v.none ? 'No verdict' : v.ok ? 'Explained' : 'Not fully explained') + '</b><span>' + (v.none ? 'No fitted residuals came back.' : v.ok ? 'With the inferred values every checked quantity is inside the 10 % screening band. No held band exists for this engine.' : 'With the inferred values ' + v.off.map(r => H(r.quantity) + ' is still ' + (r.residual_pct >= 0 ? '+' : '') + fmt(r.residual_pct, 0) + ' % off').join(', ') + '. Inferred c* efficiency and heat load do not account for these. Check nozzle, injector flow and sensors.') + '</span></div>';
      const m = d.measured || {}, At = ((d.blind || {}).performance || {}).A_t_m2, md = (m.mdot_ox || 0) + (m.mdot_fuel || 0), hand = At && md ? m.pc * At / (md * d.cstar_ideal) : null;
      q('#t6Hand').innerHTML = TM.ro('Inferred from this fire', [[SY.cs + ' efficiency', fmt(d.eta_achieved, 4), '', 'after-fire', 'solve'], ['Ideal ' + SY.cs + ' at the measured point', fmt(d.cstar_ideal, 0), 'm/s', 'after-fire', 'solve'], ['Heat-load factor that matches the coolant rise', isNum(inf.heat_factor) ? fmt(inf.heat_factor, 3) : 'not inferred', '', 'heat-load', 'solve']])
        + (hand ? '<table class="q tm-chk"><tr class="gh"><th>By hand: η = ' + SY.pc + ' A<sub>t</sub> / (ṁ c*<sub>ideal</sub>)</th><th style="text-align:right">Reduction</th><th style="text-align:right">By hand</th><th>Difference</th></tr><tr><td class="sy">' + C.barT(m.pc / 1e5, 2) + ' × ' + fmt(At * 1e4, 2) + ' cm² / (' + C.flowT(md, 3) + ' × ' + fmt(d.cstar_ideal, 0) + ' m/s)</td><td class="v"><b>' + fmt(d.eta_achieved, 4) + '</b></td><td class="v"><b>' + fmt(hand, 4) + '</b></td><td class="tm-st">' + (Math.abs(hand / d.eta_achieved - 1) < 0.005 ? GL.pass : GL.warn) + '<span>' + fmt((hand / d.eta_achieved - 1) * 100, 2) + ' %</span></td></tr></table>' : '') + '<ul class="tm-flags">' + (inf.flags || []).concat(d.notes || []).map(x => '<li>' + H(x) + '</li>').join('') + '</ul>';
      /* traces */
      const tr = d.trace && d.trace.series; if (!tr) { q('#t6Pl').innerHTML = '<div class="hint">No traces are drawn for a reduced CSV. A file with the readings over time shows them when it is loaded under T9 Test data.</div>'; q('#t6Tr').innerHTML = ''; }
      else { const ks = ['pc', 'thrust', 'T_jacket_out', 'p_fuel_delivery'].filter(k => tr[k]), t0 = Math.min(...ks.map(k => tr[k].t[0])), t1 = Math.max(...ks.map(k => tr[k].t[tr[k].t.length - 1]));
        if (TM.af.t == null) TM.af.t = d.trace.window ? d.trace.window[0] : t0;
        q('#t6Pl').innerHTML = '<div class="tm-play"><button class="bt sm" id="afPlay">' + (TM.af.playing ? 'Pause' : 'Play') + '</button><input type="range" id="afT" min="' + t0 + '" max="' + t1 + '" step="' + ((t1 - t0) / 400) + '" value="' + TM.af.t + '" aria-label="Playhead"><span id="afRd" class="tm-rd"></span></div>';
        q('#t6Tr').innerHTML = ks.map(k => '<div class="tm-trc"><div class="tm-trl">' + ({ pc: 'Chamber pressure', thrust: 'Thrust', T_jacket_out: 'Coolant outlet temperature', p_fuel_delivery: 'Fuel delivery pressure' })[k] + '</div><div id="t6c-' + k + '"></div></div>').join(''); this.traces(d); }
      /* residual tables */
      const rtab = (rows, title) => rows && rows.length ? '<table class="q tm-chk"><tr class="gh"><th>' + title + '</th><th style="text-align:right">Predicted</th><th style="text-align:right">Measured</th><th style="text-align:right">Miss</th></tr>' + rows.map(r => '<tr><td class="sy">' + H(r.quantity) + '</td><td class="v"><b>' + dg(r.predicted) + '</b><u>' + H(r.unit === '-' ? '' : r.unit) + '</u></td><td class="v"><b>' + dg(r.measured) + '</b></td><td class="v">' + (isNum(r.residual_pct) ? (Math.abs(r.residual_pct) < 5e-5 ? '0' : (r.residual_pct >= 0 ? '+' : '') + fmt(r.residual_pct, 1)) + ' %' : '') + '</td></tr>').join('') + '</table>' : '';
      q('#t6Res').innerHTML = rtab(d.residuals_blind, 'Blind: the design’s own assumptions, measured flows in') + rtab(post, 'With the inferred values (pressure is fitted by construction, the rest is a check)') + ((d.notes || []).length ? '<ul class="flagl">' + d.notes.map(n => '<li>' + H(C.unitText(n)) + '</li>').join('') + '</ul>' : '');
    },
    traces(d) {
      const tr = d.trace.series, w = d.trace.window, spec = { pc: ['Chamber pressure', 'P', 'chamber pressure'], thrust: ['Thrust', 'F', 'thrust'], T_jacket_out: ['Coolant outlet T', 'T', 'coolant outlet temperature'], p_fuel_delivery: ['Fuel delivery pressure', 'P', 'fuel delivery pressure'] }, T = TM.af.t, rd = [];
      Object.keys(spec).forEach(k => { const se = tr[k], host = q('#t6c-' + k); if (!se || !host) return; const [lab, kind, qn] = spec[k], cv = v => KIND[kind].to(v), y = se.v.map(cv), x = se.t, b = (d.residuals_blind || []).find(r => r.quantity === qn), p = (d.residuals_posterior || []).find(r => r.quantity === qn);
        const pv = r => (r && isNum(r.predicted) ? (kind === 'P' ? KIND.P.to(r.predicted * 1e5) : kind === 'T' ? KIND.T.to(r.predicted) : KIND.F.to(r.predicted)) : null);
        const series = [{ n: 'Measured', c: '--s2', x, y }], bv = pv(b), pov = pv(p); if (bv != null) series.push({ n: 'Before the fire', c: '--s1', x: [x[0], x[x.length - 1]], y: [bv, bv], dash: '6 4', w: 1.4 }); if (pov != null && (bv == null || Math.abs(pov - bv) > 1e-9 * Math.abs(bv))) series.push({ n: 'Inferred values', c: '--s3', x: [x[0], x[x.length - 1]], y: [pov, pov], dash: '2 3', w: 1.6 });
        const all = y.concat([bv, pov].filter(v => v != null)), lo = Math.min(...all), hi = Math.max(...all), pd = (hi - lo) * 0.1 || 1;
        C.chart(host, { h: 150, series, unit: ku(kind), xlo: x[0], xhi: x[x.length - 1], ylo: lo - pd, yhi: hi + (k === 'pc' ? 5 : 1) * pd,      /* the names of the events stand above the curve */
          xlab: 'Time, s', dec: kind === 'P' ? 1 : 0, ml: 64, right: 118, vline: { x: T, label: '' }, vlines: (d.trace.events || []).filter(e => e.t >= x[0] && e.t <= x[x.length - 1] && !/^Steady window/.test(e.name)).map(e => ({ x: e.t, label: k === 'pc' && !/^90 %/.test(e.name) ? e.name.split(',')[0] : '' })), shade: w ? { x0: w[0], x1: w[1], c: '--s3', op: 0.1 } : null, tipTitle: t_ => 't ' + fmt(t_, 2) + ' s' });
        const i = C.nearestIdx(x, T); rd.push(lab + ' ' + fmt(y[i], kind === 'P' ? 1 : 0) + ' ' + ku(kind)); });
      const r = q('#afRd'); if (r) r.textContent = 't ' + fmt(T, 2) + ' s   ' + rd.join('   ');
    }
  };
  document.addEventListener('input', e => { if (A.mode === 'test' && A.node === 'T6' && e.target.id === 'afT') { TM.af.t = +e.target.value; const d = afD(); if (d && d.trace) TM.nodes.T6.traces(d); } });
  let tmr = null;
  document.addEventListener('click', async e => {
    if (A.mode !== 'test') return; const a = TM.af;
    if (A.node === 'T6') {
      if (e.target.closest('#afRun')) TM.nodes.T6.go();
      if (e.target.closest('#afUp')) q('#afUpIn').click();
      const u = e.target.closest('#afUseHw'); if (u) { a.hw = u.dataset.hw; TM.nodes.T6.fillIn(); TM.nodes.T6.update(); }
      if (e.target.closest('#afPlay')) {
        const d = afD(); if (!d || !d.trace) return; const b = q('#afT'); a.playing = !a.playing; q('#afPlay').textContent = a.playing ? 'Pause' : 'Play'; clearInterval(tmr);
        if (a.playing) { const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches, step = (+b.max - +b.min) / (reduce ? 8 : 150); tmr = setInterval(() => { if (A.mode !== 'test' || A.node !== 'T6' || !q('#afT')) { clearInterval(tmr); a.playing = false; return; } let t = a.t + step; if (t > +b.max) { t = +b.min; } a.t = t; b.value = t; TM.nodes.T6.traces(d); }, reduce ? 400 : 50); }
      }
    }
    if (A.node === 'T7') TM.t7click(e);
  });
  document.addEventListener('change', async e => {
    if (A.mode !== 'test' || A.node !== 'T6' || e.target.id !== 'afUpIn') return; const f = e.target.files[0], m = q('#afUpMsg'); if (!f) return; e.target.value = ''; m.textContent = 'Uploading ' + f.name + '.';
    try { const r = await fetch('/api/upload?name=' + encodeURIComponent(f.name), { method: 'POST', body: f }), j = await r.json(); if (!r.ok) throw new Error((j.error || {}).message || 'upload failed'); m.textContent = 'Stored as ' + j.path + '.'; TM.af.files = [j.path].concat((TM.af.files || []).filter(x => x !== j.path)); pick(j.path); }      /* the list may still be on its way: the upload is chosen without it */
    catch (er) { m.textContent = ''; C.log('Upload: ' + er.message, 'e'); }
  });

  /* ---------------- T7 Calibration ---------------- */
  const calFrom = d => {
    const inf = d.inferred || {}, b = (d.blind || {}).performance || {}, bi = (d.blind || {}).injector || {}, file = TM.af.path, src = inf.source || 'inferred from this fire', bl = n => (d.residuals_blind || []).find(r => r.quantity === n);
    const pct = r => (r && isNum(r.residual_pct) ? (r.residual_pct >= 0 ? '+' : '') + fmt(r.residual_pct, 1) + ' % blind miss' : '');
    const items = [];
    if (isNum(inf.eta_cstar)) items.push({ kind: 'eta_cstar', label: SY.cs + ' efficiency', labelPlain: 'c* efficiency', value: inf.eta_cstar, before: b.eta_cstar, residual: pct(bl('chamber pressure')) ? 'chamber pressure ' + pct(bl('chamber pressure')) : '' });
    if (isNum(inf.heat_factor)) items.push({ kind: 'heat_factor', label: 'Gas-side heat-load factor', labelPlain: 'Gas-side heat-load factor', value: inf.heat_factor, before: 1, residual: pct(bl('coolant temperature rise')) ? 'coolant rise ' + pct(bl('coolant temperature rise')) : '' });
    if (isNum(inf.cda_fuel)) items.push({ kind: 'cda_fuel', label: 'Fuel injector CdA', labelPlain: 'Fuel injector CdA', value: inf.cda_fuel, before: bi.cda_fuel, unit: 'mm²', residual: pct(bl('jacket dP (inlet - outlet sensors)')) ? 'jacket dP ' + pct(bl('jacket dP (inlet - outlet sensors)')) : '' });
    if (isNum(inf.cda_ox)) items.push({ kind: 'cda_ox', label: C.oxName() + ' injector CdA', labelPlain: C.oxName() + ' injector CdA', value: inf.cda_ox, before: bi.cda_ox, unit: 'mm²', residual: '' });
    items.forEach(it => { it.file = file; it.source = src; it.status = 'pending'; it.uncertainty = 'UNVALIDATED'; TM.cal[it.kind] = it; });
  };
  TM.nodes.T7 = {
    html: () => TM.page('<div id="t7Banner"></div>' + TM.card('sec-items', 'calibration', 'Inferred items', 'Accept or Reject each. Accepted items change the next prediction in T1', '<div id="t7Items"></div>') + TM.card('sec-ba', 'calibration', 'Before and after', 'miss against the measurement, blind and with the inferred values', '<div id="t7Ba"></div>'), '<div class="panelbox"><div id="t7Side"></div></div>'),
    update() {
      if (!q('#t7Items')) return; const d = afD(); q('#t7Banner').innerHTML = d ? '' : '<div class="banner stl">' + GL.stale + '<span>Calibration needs a measured fire. Open T6 After the fire and compare a file first.</span><button class="bt sm" id="t7ToT6">Open T6</button></div>';
      if (d && TM.calSrc !== d) { TM.calSrc = d; calFrom(d); }
      const items = Object.values(TM.cal), cur = it => (it.unit === 'mm²' ? fmt(it.value * 1e6, 3) + ' mm²' : fmt(it.value, 4));
      q('#t7Items').innerHTML = items.length ? '<table class="q tm-chk tm-cal"><tr class="gh"><th>Item</th><th style="text-align:right">Design</th><th style="text-align:right">Inferred</th><th>Source file, uncertainty, held-out residual</th><th></th></tr>' + items.map(it => '<tr class="' + it.status + '" data-k="' + it.kind + '"><td class="sy">' + wk('calibration', it.label) + '</td><td class="v">' + (isNum(it.before) ? (it.unit === 'mm²' ? fmt(it.before * 1e6, 3) + ' mm²' : fmt(it.before, 4)) : '-') + '</td><td class="v"><b>' + cur(it) + '</b></td><td class="tm-src">inferred from ' + H(String(it.file).split('/').pop()) + '<br><span>' + it.uncertainty + (it.residual ? '; ' + H(it.residual) : '') + '</span></td><td class="v tm-acc"><button class="bt sm' + (it.status === 'accepted' ? ' def' : '') + '" data-calt="accept">Accept</button> <button class="bt sm' + (it.status === 'rejected' ? ' def' : '') + '" data-calt="reject">Reject</button></td></tr>').join('') + '<tr><td class="sy">Roughness, feed losses</td><td colspan="4" class="tm-src">Not inferred by the reduction. Nothing to accept.</td></tr></table>' : '<div class="empty">No items yet.</div>';
      const rb = (d && d.residuals_blind || []).filter(r => !/^O\/F/.test(r.quantity) && isNum(r.residual_pct)), rp = d && d.residuals_posterior || [], rows = [];
      rb.forEach(r => { const p = rp.find(x => x.quantity === r.quantity); rows.push({ n: r.quantity, v: Math.min(100, Math.abs(r.residual_pct)), max: 100, c: '--s1', text: (r.residual_pct >= 0 ? '+' : '') + fmt(r.residual_pct, 1) + ' %' }); if (p && isNum(p.residual_pct)) rows.push({ n: '  with inferred', v: Math.min(100, Math.abs(p.residual_pct)), max: 100, c: '--s3', text: (Math.abs(p.residual_pct) < 0.05 ? '0' : (p.residual_pct >= 0 ? '+' : '') + fmt(p.residual_pct, 1)) + ' %' }); });
      const ba = q('#t7Ba'); if (rows.length) { ba.innerHTML = '<div id="t7Bars"></div><div class="tm-keys"><span class="key"><i class="tm-k1"></i>Blind</span><span class="key"><i class="tm-k3"></i>With the inferred values</span></div><div class="hint">Bars: miss against the measurement, capped at 100 %. The p_c miss is fitted by construction. The other bars are the check.</div>'; C.bars(q('#t7Bars'), rows); } else ba.innerHTML = '<div class="empty">No residuals yet.</div>';
      const acc = items.filter(i => i.status === 'accepted'), sent = TM.inbox.filter(i => i.frozen === (A.frozen || {}).file);
      q('#t7Side').innerHTML = '<table class="q"><tr class="gh"><th colspan="3">Send to Design</th></tr></table><div class="hint" style="padding:6px 0">' + (acc.length ? acc.length + ' accepted item' + (acc.length > 1 ? 's' : '') + ' ready. They go to the Calibration inbox in Design mode, where each is accepted or rejected again. Nothing in Design changes until then.' : 'Accept an item to send it.') + '</div><div class="act" style="padding:0 0 6px"><button class="bt sm def" id="t7Send"' + (acc.length ? '' : ' disabled') + '>Send to Design</button><span class="hint" id="t7Msg"></span></div>'
        + (sent.length ? TM.ro('Already sent from this copy', sent.map(i => [H(i.label), i.status, '', 'calibration', 'solve'])) : '') + '<div class="hint">An accepted item overrides the input in this frozen copy, labelled, and T1 uses it at once. The pre-calibration predictions stay on record for the blind validation set.</div>';
    }
  };
  TM.t7click = async e => {
    if (e.target.closest('#t7ToT6')) { TM.select('T6'); return; }
    const b = e.target.closest('[data-calt]'); if (b) { const it = TM.cal[b.closest('tr').dataset.k]; if (!it) return; const was = it.status; it.status = b.dataset.calt === 'accept' ? (it.status === 'accepted' ? 'pending' : 'accepted') : (it.status === 'rejected' ? 'pending' : 'rejected');
      C.log('Calibration: ' + it.labelPlain + ' ' + it.status + (it.status === 'accepted' ? '. The next prediction in T1 uses ' + fmt(it.value, 4) + ' (inferred from ' + String(it.file).split('/').pop() + ')' : '') + '.', 'k'); TM.nodes.T7.update(); C.renderTree(); return; }
    if (e.target.closest('#t7Send')) {
      const acc = Object.values(TM.cal).filter(i => i.status === 'accepted'), m = q('#t7Msg'); if (!acc.length) return;
      try { const r = await api('POST', '/api/cae/calibration', { items: acc.map(i => ({ kind: i.kind, value: i.value, before: isNum(i.before) ? i.before : null, label: i.labelPlain, unit: i.unit || '', source_file: i.file, source: i.source, uncertainty: i.uncertainty, residual: i.residual, frozen: (A.frozen || {}).file })) }); await TM.refreshInbox(true); m.textContent = r.items.length + ' sent.'; C.log(r.items.length + ' calibration item(s) sent to the Calibration inbox in Design.', 'k'); TM.nodes.T7.update(); }
      catch (er) { m.textContent = ''; C.log('Send to Design: ' + er.message, 'e'); }
    }
  };
  TM.nodes.T7.after = () => { TM.refreshInbox(true).then(() => TM.nodes.T7.update()); };
})(CAE);
