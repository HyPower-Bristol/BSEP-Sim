// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: mass and volume (server task `mass`, docs/models/mass-volumes.md). Stage 9 Make card "Mass and volume": per-part mass table with a stacked bar,
   metal and jacket volume per circuit, trapped IPA, N2 purge and fill. The same task feeds the trapped-IPA line in Test T3 Safety (C.massR8.trapped).
   State A.ms8: purge inputs (blank until given: no stand value is assumed), the stand fill flow, and the extra parts. */
(function (C) {
  const { q, qa, H, A, GL, CHIPG, wk, cap } = C;
  const S = A.ms8 = { mdot: null, p: null, T: null, nv: null, fillQ: null, extras: [] };
  const COL = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6', '--s7'];
  const TID = 'r8-mass', PN = p => (p === 'closeout' ? 'outer wall' : p);

  const params = () => {
    const o = {}, ex = S.extras.filter(e => e.name.trim() && e.val > 0).map(e => (e.basis === 'cm3' ? { name: e.name.trim(), volume_cm3: e.val } : { name: e.name.trim(), mass_kg: e.val }));
    if (ex.length) o.extras = ex;
    if (S.mdot > 0 && S.p > 0) { o.purge = { mdot_kg_s: S.mdot, p_bar: S.p }; if (S.T > 0) o.purge.T_K = S.T; if (S.nv > 0) o.purge.n_volumes = S.nv; }
    return o;
  };
  const go = () => (engine.cfg && engine.cfg.cooling ? C.task(TID, 'mass', params(), { run: true, label: 'Mass and volume', stage: A.stage }) : null);
  const deb = (() => { let h = 0; return () => { clearTimeout(h); h = setTimeout(() => { go(); C.massR8.render(); if (A.mode === 'test' && C.TM) C.TM.update(); }, 500); }; })();

  /* stacked bar: one segment per part, width by mass */
  const bar = (parts, tot, W) => {
    const ink = C.cv('--ink'), surf = C.cv('--surf'), Hh = 34; let x = 0, g = '';
    parts.forEach((p, i) => {
      const w = Math.max(1, p.mass_kg / tot * (W - 2)), lab = w > 70 ? PN(p.part) + ' ' + fmt(p.mass_kg, 3) + ' kg' : '';
      g += '<rect x="' + (1 + x).toFixed(1) + '" y="4" width="' + w.toFixed(1) + '" height="' + Hh + '" fill="' + C.cv(COL[i % COL.length]) + '" stroke="' + surf + '" stroke-width="1.5"><title>' + H(PN(p.part)) + ': ' + fmt(p.mass_kg, 3) + ' kg, ' + fmt(p.mass_kg / tot * 100, 1) + ' %</title></rect>';
      if (lab) g += '<text x="' + (1 + x + 6).toFixed(1) + '" y="25" class="lab strong" fill="#fff">' + H(lab) + '</text>';
      x += w;
    });
    return '<svg width="' + W + '" height="' + (Hh + 8) + '" viewBox="0 0 ' + W + ' ' + (Hh + 8) + '" style="display:block;max-width:100%">' + g + '</svg>';
  };

  const row = (a, b, u, wkid, st) => '<tr><td class="sy">' + (wkid ? wk(wkid, a) : a) + '</td><td class="v"><b>' + b + '</b><u>' + (u || '') + '</u></td><td class="s s-' + (st || 'solve') + '">' + CHIPG[st || 'solve'] + '<span>' + (st === 'locked' ? 'Held' : 'Solve') + '</span></td></tr>';
  const tbl = (title, rows) => '<table class="q"><tr class="gh"><th colspan="3">' + title + '</th></tr>' + rows.join('') + '</table>';

  const inputsHTML = () => {
    const TM = C.TM, R = (id, lab, unit, k, o) => Object.assign({ id: 'ms.' + id, lab, unit, get: () => S[k], set: v => { S[k] = v; }, opt: true, dp: 5, after: deb, wk: 'mass-purge' }, o || {});
    const rows = [R('md', 'N2 purge flow', '', 'mdot', { ph: 'required', chip: 'need', kind: 'M' }), R('p', 'Jacket pressure during the purge', '', 'p', { ph: 'required', chip: 'need', kind: 'P', basis: 'abs', get: () => (S.p == null || S.p === '' ? S.p : S.p * 1e5), set: v => { S.p = v == null ? v : v / 1e5; } }), R('T', 'N2 temperature', '', 'T', { ph: kd('T', 293.15, 2), kind: 'T' }), R('nv', 'Jacket volumes purged', '', 'nv', { ph: '1' }),
      R('fq', 'IPA fill flow at the stand', '', 'fillQ', { ph: 'design flow', kind: 'M', wk: 'mass-fill' })];
    return TM.tbl('Purge and fill', rows) + '<div class="hint">No stand value is assumed for the N2 flow or the jacket pressure: give both to get a purge time. The IPA fill flow is optional.</div>';
  };
  C.unitForms.push(() => { const e = q('#msIn'); if (e) e.innerHTML = inputsHTML(); const x = q('#msX'); if (x) x.innerHTML = extrasHTML(); });
  const extrasHTML = () => '<table class="q ms-x"><tr class="gh"><th colspan="3">Extra parts outside the geometry</th></tr>' + S.extras.map((e, i) => '<tr data-xi="' + i + '"><td class="sy"><input data-xf="name" value="' + H(e.name) + '" placeholder="name, e.g. inlet ring" aria-label="Part name"></td><td class="v"><input data-xf="val" inputmode="decimal" value="' + (e.val > 0 ? H(e.basis === 'kg' && C.conv('kg') ? sig(C.uv(e.val, 'kg'), 6) : String(e.val)) : '') + '" aria-label="Value"><select data-xf="basis" aria-label="Basis"><option value="kg"' + (e.basis === 'kg' ? ' selected' : '') + '>' + C.uu('kg') + '</option><option value="cm3"' + (e.basis === 'cm3' ? ' selected' : '') + '>cm³</option></select></td><td class="s"><button class="bt sm" data-xdel="' + i + '">Remove</button></td></tr>').join('')
    + '</table><div class="act"><button class="bt sm" id="msAdd">Add a part</button><span class="hint">A part given by volume takes the liner density. Give its mass to use another material.</span></div>';

  C.massR8 = {
    params, go, again() { delete A.tk[TID]; go(); C.massR8.render(); }, data() { const t = A.tk[TID]; return t && t.d && t.key.startsWith(engine.key()) ? t.d : null; }, busy: () => !!(A.tk[TID] && A.tk[TID].busy),
    addPart() { S.extras.push({ name: '', val: 0, basis: 'kg' }); const b = q('#msX'); if (b) b.innerHTML = extrasHTML(); const n = q('#msX tr:last-child input'); if (n) n.focus(); }, trapped() { const t = go(), d = t && t.d; if (!d) return { busy: !!(t && t.busy), err: t && t.err }; const c = d.circuits[0]; return { g: d.summary.trapped_coolant_cold_g, mL: d.summary.jacket_volume_mL, coolant: c.coolant, T: c.T_in, p_bar: c.p_in / 1e5, rho: c.density_inlet, design_g: d.summary.trapped_coolant_design_g }; },
    render() {
      const box = q('#massBox'); if (!box) return;
      if (!box.dataset.built) { box.dataset.built = '1'; box.innerHTML = '<div id="msBar"></div><div id="msSum"></div>'; q('#msIn').innerHTML = inputsHTML(); q('#msX').innerHTML = extrasHTML(); }
      if (!['#massBox', '#msParts', '#msVol', '#msRes'].some(x => (q(x) || {}).parentElement && q(x).parentElement.offsetParent)) return;      /* only while one of its cards is on the screen */
      const t = go(), say = h => ['#msBar', '#msParts', '#msVol', '#msRes'].forEach(x => { q(x).innerHTML = h; }); if (!t) { say('<div class="empty">The design needs a cooling circuit.</div>'); return; }
      if (!t.d) { say(t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : C.waitBox('Calculating', 'lines')); return; }
      const d = t.d, s = d.summary, parts = d.parts, tot = s.mass_dry_kg, W = Math.max(280, (q('#msBar').clientWidth || 560) - 8);
      q('#msSum').innerHTML = tbl('In one look', [row('Metal volume', fmt(s.metal_volume_cm3, 1), 'cm³', 'mass-volumes'), row('Jacket volume', fmt(s.jacket_volume_mL, 1), 'mL', 'mass-volumes'), row('Coolant held in the jacket, cold', fmt(s.trapped_coolant_cold_g, 1), 'g', 'mass-trapped'), row('Time to fill the jacket at the design flow', fmt(s.jacket_fill_time_s, 3), 's', 'mass-fill')]) + '<div class="hint">A lower bound: rings, ports, fittings, bolts, seals and the injector body are not in the geometry. Add them under Mass by part.</div>';
      q('#msBar').innerHTML = '<div class="ms-tot"><span>' + wk('mass-volumes', 'Dry mass, cooled shell, lower bound') + '</span><b>' + fmt(tot, 3) + '</b><u>kg</u></div>' + bar(parts, tot, W);
      const has = n => parts.some(p => p.part === n), shell = ['liner', 'ribs', 'closeout'];
      const pr = parts.map((p, i) => '<tr><td class="sy"><i class="ms-sw" style="background:' + C.cv(COL[i % COL.length]) + '"></i>' + H(PN(p.part)) + '</td><td class="v">' + H(C.matName(String(p.material))) + '</td><td class="v"><b>' + (isNum(p.volume_cm3) ? fmt(p.volume_cm3, 1) : '-') + '</b><u>cm³</u></td><td class="v"><b>' + fmt(p.mass_kg, 3) + '</b><u>kg</u></td><td class="v"><b>' + fmt(p.mass_kg / tot * 100, 1) + '</b><u>%</u></td></tr>').join('');
      const miss = [['closeout', 'no outer wall thickness in the design'], ['injector plate', 'no injector plate in the design']].filter(m => !has(m[0])).map(m => '<tr class="ms-miss"><td class="sy">' + H(PN(m[0])) + '</td><td class="v" colspan="4">not counted: ' + H(m[1]) + '</td></tr>').join('');
      q('#msParts').innerHTML = '<table class="q"><tr class="gh"><th>Part</th><th style="text-align:right">Material</th><th style="text-align:right">Metal volume</th><th style="text-align:right">Mass</th><th style="text-align:right">Share</th></tr>' + pr + miss + '<tr class="ms-sum"><td class="sy">' + wk('mass-volumes', 'Total') + '</td><td></td><td class="v"><b>' + fmt(s.metal_volume_cm3, 1) + '</b><u>cm³</u></td><td class="v"><b>' + fmt(tot, 3) + '</b><u>kg</u></td><td class="v"><b>100</b><u>%</u></td></tr></table>'
        + '<div class="hint">Liner, ribs and outer wall ' + fmt(s.mass_shell_kg, 3) + ' kg. Rings, ports, fittings, bolts, seals and the injector body are not in the geometry. Add them below.</div>';
      const circ = d.circuits;
      q('#msVol').innerHTML = tbl('Jacket volume and trapped coolant', [row('Metal volume, all parts', fmt(s.metal_volume_cm3, 1), 'cm³', 'mass-volumes')].concat(circ.map(c => row('Jacket volume, circuit ' + (c.circuit + 1) + ' (' + H(c.coolant) + ', ' + c.n_channels + ' channels, x ' + fmt(c.x_from_mm, 0) + ' to ' + C.mmT(c.x_to_mm, 0) + ')', fmt(c.jacket_volume_mL, 1), 'mL', 'mass-volumes')),
        circ.map(c => row('Trapped ' + H(c.coolant) + ', jacket full at ' + kd('T', c.T_in, 0) + ' ' + ku('T') + ', ' + kd('P', c.p_in, 1) + ' ' + ku('P') + '(abs)', fmt(c.trapped_cold_g, 1), 'g', 'mass-trapped')),
        circ.map(c => row('Hold-up while flowing at the design point', fmt(c.trapped_design_g, 1), 'g', 'mass-trapped')),
        circ.map(c => row('Transit time at the design flow', fmt(c.transit_time_s, 3), 's', 'mass-trapped'))));
      const pu = d.purge, fq = S.fillQ > 0 ? S.fillQ : null, c0 = circ[0];
      const rr = [row('Jacket fill time at the design flow, one volume', fmt(s.jacket_fill_time_s, 3), 's', 'mass-fill')];
      if (fq) rr.push(row('Jacket fill time at ' + C.flowT(fq, 3) + ' of ' + H(c0.coolant), fmt(s.trapped_coolant_cold_g * 1e-3 / fq, 2), 's', 'mass-fill'));
      if (pu) rr.push(row('Purge time, ' + fmt(pu.n_volumes, 2) + ' jacket volume' + (pu.n_volumes === 1 ? '' : 's') + ', N2 at ' + fmt(pu.rho_n2, 2) + ' kg/m³', fmt(pu.t_sweep_s, 3), 's', 'mass-purge'), row('N2 to fill the jacket with gas', fmt(pu.n2_fill_g, 2), 'g', 'mass-purge'));
      else rr.push('<tr><td class="sy">' + wk('mass-purge', 'Purge time') + '</td><td class="v" colspan="2">Give the N2 flow and the jacket pressure above.</td></tr>');
      q('#msRes').innerHTML = tbl('Purge and fill results', rr) + '<div class="hint">' + (pu ? 'The purge time is a lower bound: film, dead volume and bypass through the first channels to clear are not modelled. ' : '') + 'Stand supply flow and line losses are not modelled.</div>';
      const hc = d.handcalc || [];
      q('#msHand').innerHTML = hc.length ? '<table class="q"><tr class="gh"><th>Hand check</th><th style="text-align:right">Hand</th><th style="text-align:right">Model</th><th style="text-align:right">Ratio</th><th style="padding-left:14px">Result</th></tr>' + hc.map(h => '<tr><td class="sy">' + wk('handcalc', H(h.quantity)) + '</td><td class="v"><b>' + fmt(h.hand, 4) + '</b><u>' + H(h.unit || '') + '</u></td><td class="v"><b>' + fmt(h.sim_value, 4) + '</b></td><td class="v"><b>' + fmt(h.ratio, 4) + '</b></td><td class="tm-st">' + GL[h.status === 'lines up' ? 'pass' : 'warn'] + '<span>' + H(h.status) + '</span></td></tr>').join('') + '</table>' : '';
      q('#msFlags').innerHTML = (d.flags || []).filter(f => !/^mass: geometry of the cooled shell|^purge: ideal-piston/.test(f)).map(H).join('<br>');
    }
  };

  /* inputs: extras table events (the Purge and fill rows go through the Test-mode row handlers in test_mode.js) */
  document.addEventListener('change', e => {
    const el = e.target, tr = el.closest && el.closest('#msX tr[data-xi]'); if (!tr || !el.dataset.xf) return;
    const x = S.extras[+tr.dataset.xi]; if (!x) return;
    if (el.dataset.xf === 'name') x.name = el.value; else if (el.dataset.xf === 'basis') { const shown = x.basis === 'kg' ? C.uv(x.val, 'kg') : x.val; x.basis = el.value; x.val = x.basis === 'kg' ? C.si(shown, 'kg') : shown; }      /* the typed number stays */
    else { const v = num(el.value); if (el.value.trim() !== '' && !(isNum(v) && v > 0)) { el.classList.add('bad'); return; } el.classList.remove('bad'); x.val = el.value.trim() === '' ? 0 : x.basis === 'kg' ? C.si(v, 'kg') : v; }
    deb();
  });
  document.addEventListener('click', e => {
    if (e.target.closest('#msAdd')) C.massR8.addPart();
    const d = e.target.closest('[data-xdel]'); if (d) { S.extras.splice(+d.dataset.xdel, 1); const b = q('#msX'); if (b) b.innerHTML = extrasHTML(); deb(); }
  });
})(CAE);
