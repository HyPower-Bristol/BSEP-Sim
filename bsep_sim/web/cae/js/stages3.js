// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 5 Structure (new style), 9 Make (new style), 7 Feed (new-style budget plus the existing page), 6 Injector, 8 Igniter, 10 Vehicle. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, CHIPW, A, wk, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, busyNote, T1_, T2_ } = C, ST = C.STAGE;

  /* ===================================================== 5 Structure ===================================================== */
  const chk = (st, label, wkid, v, u, note) => '<tr><td style="width:20px"><span style="display:block;width:14px;height:14px">' + GL[st] + '</span></td><td class="sy">' + wk(wkid, label) + (note ? '<div class="hint" style="padding:0">' + H(note) + '</div>' : '') + '</td><td class="v"><b>' + v + '</b><u>' + (u || '') + '</u></td><td class="s" style="width:76px">' + C.STATE.WORD[st] + '</td></tr>';
  ST.structure = {
    html: () => skeleton(
      card('sec-checks', 'stress', 'Survival checks', 'hot-face wall screen, elastic', '<div id="chkTbl"></div>')
      + chartCard('sec-stress', 'fig-stress-allow', 'Hot-face stress against yield', 'components along the engine', 'ch-sig')
      + chartCard('sec-sf', 'stress', 'Thermal-stress yield factor', 'below 1 the hot face yields each fire', 'ch-sf')
      + chartCard('sec-ratio', 'fig-bree', 'Cyclic ratios', 'Melan and shakedown, above 1 the wall cycles plastically', 'ch-mel')
      + card('sec-fe', 'fig-xs-strip', 'Wall FE at the hottest station', '2-D cell, temperature and von Mises', '<div id="feBody"></div>', '<span id="feLeg"></span>')
      + card('sec-fires', 'three-fires', 'Three fires', 'cyclic elastic-plastic slice, three fires of 5 s, about 2 min', '<div class="act"><label>Heat-load case <select id="tfCase">' + [['asis', 'As in this design'], ['gas2.3x', '2.3x less heat'], ['JPLmed', 'JPL measured, median'], ['JPLhigh', 'JPL measured, highest'], ['JPLmed+PDMS', 'JPL median with silica layer'], ['JPLhigh+PDMS', 'JPL highest with silica layer']].map(c => '<option value="' + c[0] + '">' + c[1] + '</option>').join('') + '</select></label><button class="bt sm def" id="tfRun">Run the three-fire check</button></div><div id="tfOut"></div>')
      + card('sec-3d', 'stress', '3-D and Abaqus', '', '<div class="act"><button class="bt sm" data-open-emb="r:wall3d">3-D wall</button><button class="bt sm" data-open-emb="r:cfd">Abaqus and CFD cross-checks</button></div>'),
      inspector() + '<div class="panelbox"><div id="flags" style="padding:6px 0"></div></div>'),
    update() {
      q('#banner').innerHTML = C.banner(); C.fillInspector('structure'); const t1 = T1_(); if (!t1) return;
      if (!engine.cfg.structures) { q('#chkTbl').innerHTML = '<div class="empty">No structures block. <button class="bt sm" id="addSt">Add a structures check</button></div>'; return; }
      if (!engine.ready2()) { q('#chkTbl').innerHTML = emptyMsg(C.coolWait('Waiting for the cooling march')); return; }
      const t = C.task('stress', 'stress', {}, { run: true, label: 'Structural wall screen', stage: 'structure', done: () => { A.ran.structure = { sig: C.sigs() }; } }), f = C.task('fig-stress', 'fig_stress', {}, { run: true, label: 'Stress figures', stage: 'structure' });
      if (f && f.d) { A.figStress = { key: tkey(), d: f.d }; }
      if (!t || !t.d) { q('#chkTbl').innerHTML = emptyMsg(t && t.err ? H(t.err) : 'Running the wall screen, about 6 s') + C.busyNote(t); return; }
      const d = t.d, s = d.summary, c = d.conditions, stn = d.stations, m = C.model;
      const sf = s.min_sf_yield, hot = s.max_melan_hot, shk = s.max_shakedown_ratio, req = c.required_sf_yield;
      q('#chkTbl').innerHTML = '<table class="q">' + [
        chk(sf >= (req || 1) ? 'pass' : (req ? 'fail' : 'warn'), 'Yield factor, hot face', 'stress', fmt(sf, 2), '', sf < 1 ? 'Below 1: yields each fire (elastic screen)' : ''), chk('pass', 'Ribs under pressure', 'stress', fmt(s.min_sf_rib, 1), ''), chk(hot <= 1 ? 'pass' : 'warn', 'Melan ratio, hot face', 'stress', fmt(hot, 2), '', hot > 1 ? 'Cyclic plasticity at the hot face' : ''),
        chk(shk <= 1 ? 'pass' : 'warn', 'Shakedown ratio', 'stress', fmt(shk, 2), ''), chk(isNum(s.min_life) ? (!c.required_cycles || s.min_life >= c.required_cycles ? 'pass' : 'fail') : 'idle', 'Life, fires', 'life', isNum(s.min_life) ? fmt(s.min_life, 0) : 'n/a', '', isNum(s.min_life) ? '' : 'No reduction-of-area data'),
        chk('idle', 'Proof and burst', 'stress', 'n/a', '', 'Not built'), chk('idle', 'Liner buckling, creep', 'life', 'n/a', '', 'Not built')].join('') + '</table>';
      q('#flags').innerHTML = rTable('Data', [['Tensile', H(c.tensile), '', 'allowables'], ['Modulus', H(c.modulus), '', 'allowables'], ['Expansion', H(c.expansion), '', 'allowables']]).replace(/<td class="s s-solve">.*?<\/td>/g, '<td></td>') + '<ul style="padding:4px 0 6px 14px;list-style:disc;color:#444;font-size:11px">' + d.flags.slice(0, 4).map(x => '<li>' + H(x) + '</li>').join('') + '</ul>';
      const X = stn.x_mm, xr = [m.xmin, m.xmax], lines = C.sorted;
      C.chart(q('#ch-sf'), { h: 130, series: [{ n: 'Yield factor', c: '--s1', x: X, y: stn.sf_yield }, { n: 'Tube model', c: '--s3', x: X, y: stn.sf_yield_tube, dash: '5 4' }], xlo: xr[0], xhi: xr[1], ylo: 0, yhi: Math.max(1.5, Math.min(Math.max(...stn.sf_yield) * 1.1, 6)), limit: { y: 1, label: 'Factor 1' }, shade: { y0: 0, y1: 1, c: '--crit' }, sync: true, dec: 2, tipTitle: x => 'x ' + fmt(x, 1) + ' mm' });
      C.chart(q('#ch-mel'), { h: 130, series: [{ n: 'Melan', c: '--s1', x: X, y: stn.melan_hot }, { n: 'Shakedown', c: '--s3', x: X, y: stn.shakedown_ratio, dash: '5 4' }], xlo: xr[0], xhi: xr[1], ylo: 0, limit: { y: 1, label: 'Ratio 1' }, sync: true, dec: 2, tipTitle: x => 'x ' + fmt(x, 1) + ' mm', xlab: 'x, mm from throat' });
      if (f && f.d) { const g = f.d.stations; C.chart(q('#ch-sig'), { h: 170, series: [{ n: 'von Mises, hot face', c: '--s2', x: g.x_mm, y: g.vm_hot }, { n: 'Thermal', c: '--s4', x: g.x_mm, y: g.sigma_th }, { n: 'Pressure', c: '--s1', x: g.x_mm, y: g.sigma_p }, { n: 'Yield', c: '--ink', x: g.x_mm, y: g.sy_hot, dash: '5 4', w: 1.4 }], xlo: xr[0], xhi: xr[1], unit: 'MPa', sync: true, dec: 0, tipTitle: x => 'x ' + fmt(x, 1) + ' mm' }); }
      else q('#ch-sig').innerHTML = emptyMsg('Calculating');
      this.fe(); this.tf();
    },
    fe() {
      const t2 = T2_(), host = q('#feBody'); if (!host) return; const t = A.tk.fe && A.tk.fe.d ? A.tk.fe : null;
      if (!t) { const xh = t2 && t2.summary.T_wg_max_x_mm; if (xh == null) { host.innerHTML = emptyMsg(C.coolWait('Waiting for the cooling march')); return; } const r = C.task('fe', 'wall2d', { x_mm: [xh] }, { run: true, label: 'Wall cell FE', stage: 'structure' }); host.innerHTML = emptyMsg('Running, about 3 s') + C.busyNote(r); return; }
      ST.cooling.fe.call(ST.cooling);
    },
    tf() {
      const o = q('#tfOut'); if (!o) return; const t = A.tk['tf']; if (!t) { o.innerHTML = '<div class="hint">Not run. It takes about 2 minutes and runs as a job.</div>'; return; }
      if (t.busy) { o.innerHTML = C.progBox('three_fires', 'Three fires'); return; } if (t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      const d = t.d, V = { yes: 'pass', no: 'fail', 'cannot say': 'warn' }, vd = v => '<span class="st-pill">' + GL[V[v] || 'idle'] + H(v == null ? '-' : v) + '</span>';
      o.innerHTML = '<table class="q"><tr class="gh"><th>Station</th><th>Limit load</th><th>Creep</th><th>Fatigue</th><th>Ratchet</th><th>Overall</th></tr>' + d.rows.map(r => '<tr><td class="sy">' + H(r.station) + ' <span class="hint" style="padding:0">x ' + fmt(r.x_mm, 1) + ' mm, ' + fmt(r.T_peak_K, 0) + ' K</span></td><td>' + vd(r.a_verdict) + '</td><td>' + vd(r.b_verdict) + '</td><td>' + vd(r.c_verdict) + '</td><td>' + vd(r.d_verdict) + '</td><td>' + vd(r.overall_asbuilt) + '</td></tr>').join('') + '</table><div class="hint">' + H((d.limits || []).join('. ')) + '</div>';
    }
  };
  document.addEventListener('click', e => {
    if (e.target.closest('#tfRun')) { const cs = q('#tfCase').value; C.task('tf', 'three_fires', { case: cs }, { run: true, label: 'Three fires (' + cs + ')', stage: 'structure' }); ST.structure.tf(); }
    if (e.target.closest('#addSt')) { engine.edit('structures', { closeout_thickness: 0.001, tensile_condition: 'wrought_Haynes_plate', modulus_condition: 'wrought_SM_T4', expansion_condition: 'wrought_Haynes' }); C.noteChange(); }
  });
  const tkey = () => engine.key();

  /* 6 Injector, 7 Feed, 9 Make and 10 Vehicle are native in st_inj.js, st_feed.js, st_make.js and st_vehicle.js. */

  ST.igniter = { html: () => '<div class="coming">Coming. Igniter model: start sequence, ignition margin, chill-down time.</div>', update() { } };
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-exp]'); if (b) { const [f, w] = b.dataset.exp.split(':'); try { await download('/api/export/' + f, Object.assign(engine.body(), w ? { what: w } : {}), designName() + (w ? '_' + w : '') + '.' + (f === 'zip' ? 'zip' : f)); C.log('Exported ' + f + (w ? ' ' + w : ''), 'k'); } catch (er) { C.log(er.message, 'e'); } }
    if (e.target.closest('#freezeBtn')) C.freeze(); if (e.target.closest('#toTest')) C.setMode('test');
  });
})(CAE);
