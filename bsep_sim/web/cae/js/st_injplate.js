// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: face plate and propellant dome of the Injector page (injector/plate.py, task injector_plate). The fields are a draft until
   "Use" writes structures.injector_plate or structures.injector_dome. The verdicts are the rows of the check list on the Structure page. */
(function (C) {
  const { q, H, A } = C, mx = C.mx, L = 'Lmm', T = 'T';
  const PARTS = {
    injector_plate: { name: 'Face plate', fields: [['radius', 'Radius to its edge', L, 1], ['thickness', 'Thickness', L, 1], ['T', 'Temperature', T], ['material', 'Material', 'choice'], ['edge', 'Edge', 'choice', 0, 'the worse one'],
      ['behind', 'Propellant behind', 'choice', 0, 'higher pressure'], ['ligament_efficiency', 'Metal share between holes', '', 0, 'from the layout']] },
    injector_dome: { name: 'Propellant dome', fields: [['radius', 'Inner radius', L, 1], ['thickness', 'Thickness', L, 1], ['height', 'Inner height', L, 0, 'flat'], ['T', 'Temperature', T], ['material', 'Material', 'choice'],
      ['behind', 'Propellant inside', 'choice', 0, 'higher pressure']] } };
  const block = k => (engine.cfg.structures || {})[k] || null;
  const shown = (f, v) => (v == null ? '' : f[2] === L || f[2] === T ? String(+KIND[f[2]].to(v).toPrecision(6)) : String(v));
  const form = k => { const b = block(k) || {}, p = PARTS[k]; return '<table class="q" style="width:auto"><tr class="gh"><th>' + p.name + '</th><th class="n">' + (block(k) ? '' : 'not in the design') + '</th></tr>' + p.fields.map(f => {
    const id = 'data-ipl="' + k + '.' + f[0] + '"', blank = f[4] || (f[3] ? 'needed' : 'not given');
    const inp = f[2] === 'choice' ? '<select class="txt" style="max-width:190px" ' + id + '><option value="">' + H(blank) + '</option>' + C.choicesFor({ path: 'structures.' + k + '.' + f[0] }).map(([v, t]) => '<option value="' + H(v) + '"' + (b[f[0]] === v ? ' selected' : '') + '>' + H(f[0] === 'material' ? v.replace(/_/g, ' ') : t) + '</option>').join('') + '</select>'
      : '<input class="txt" inputmode="decimal" ' + id + ' placeholder="' + H(blank) + '" value="' + H(shown(f, b[f[0]])) + '">';
    return '<tr><td class="sy">' + f[1] + (f[2] === L ? ', ' + mx.umm() : f[2] === T ? ', ' + ku('T') : '') + '</td><td class="n">' + inp + '</td></tr>'; }).join('') + '</table>'
    + '<div class="act"><button class="bt sm def" data-iplset="' + k + '">Use</button>' + (block(k) ? '<button class="bt sm" data-ipldel="' + k + '">Remove</button>' : '') + '<span class="hint" id="iplMsg-' + k + '"></span></div>'; };
  const MP = v => fmt(v / 1e6, 0);
  const part = (k, r) => (r.MS == null ? '' : mx.table([PARTS[k].name + ', ' + H(String(r.material).replace(/_/g, ' ')), 'Stress MPa', 'Strength MPa', 'Margin', 'Place'],
    [['Proof', r.proof.stress, r.Sy, r.MS, r.proof.where], ['Burst', r.burst.stress, r.Su, r.MS_burst, r.burst.where]].map(x => [x[0], MP(x[1]), MP(x[2]), fmt(x[3], 2), H(x[4])]).concat(r.running ? [['Firing', MP(r.running.stress), MP(r.Sy), '', '']] : []))
    + '<div class="hint">' + kd('P', r.pressure, 1) + ' ' + ku('P') + ' gauge, ' + (/meop_g/.test(r.basis) ? 'the expected pressure given in the design' : /_ox_/.test(r.basis) ? 'oxidiser delivery' : 'fuel delivery') + '. Thickness needed ' + mx.mm(r.needed * 1e3, 2) + ' ' + mx.umm() + ', given ' + mx.mm(r.thickness * 1e3, 2) + '.' + (r.ligament != null ? ' Metal between the holes ' + fmt(100 * r.ligament, 0) + ' %.' : '') + '</div>');
  C.injPlateCard = () => '<div id="iplForms" style="display:flex;flex-wrap:wrap;gap:8px"></div><div id="iplOut"></div>';
  C.injPlateFill = () => {
    const f = q('#iplForms'), o = q('#iplOut'); if (!f) return; const key = JSON.stringify([block('injector_plate'), block('injector_dome'), ku(L), ku('T')]);
    if (f.dataset.key !== key) { f.dataset.key = key; f.innerHTML = Object.keys(PARTS).map(k => '<div style="flex:1 1 260px">' + form(k) + '</div>').join(''); }
    if (!block('injector_plate') && !block('injector_dome')) { o.innerHTML = '<div class="hint">NOT CHECKED: give the radius and the thickness of a part.</div>'; return; }
    const r = mx.auto('injplate', 'injector_plate', {}, 'Face plate and dome', 'injector'); if (!r.d) { o.innerHTML = mx.note(r); return; }
    o.innerHTML = (r.t && r.t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(r.t.err) + '</span></div>' : '') + mx.table(['Check', 'Margin', 'Result'], r.d.rows.map(x => [H(x.name) + (x.why ? '<div class="hint">' + H(CAE_FIX.plain(x.why)) + '</div>' : ''), x.value == null ? '' : fmt(x.value, 2), x.status]))
      + Object.entries(r.d.parts).map(([k, p]) => part(k, p)).join('') + '<div class="hint">Proof at ' + fmt(r.d.proof_factor, 2) + ' and burst at ' + fmt(r.d.burst_factor, 2) + ' times the pressure, with nothing on the other side. Unvalidated.</div>';
  };
  const read = k => { const out = {}, bad = [];
    for (const f of PARTS[k].fields) { const e = q('[data-ipl="' + k + '.' + f[0] + '"]'), t = e.value.trim(); if (!t) { if (f[3]) bad.push(f[1].toLowerCase()); continue; }
      const v = f[2] === 'choice' ? t : Number(t); if (f[2] !== 'choice' && !(Number.isFinite(v) && (f[2] === T || v > 0))) { bad.push(f[1].toLowerCase()); continue; } out[f[0]] = f[2] === L || f[2] === T ? KIND[f[2]].from(v) : v; }
    return { out, bad }; };
  document.addEventListener('click', e => {
    const s = e.target.closest('[data-iplset]'), d = e.target.closest('[data-ipldel]'); if (!s && !d) return; const k = s ? s.dataset.iplset : d.dataset.ipldel;
    if (d) { engine.edit('structures.' + k, null); C.noteChange(); return; }
    const r = read(k); if (r.bad.length) { q('#iplMsg-' + k).textContent = 'Give a number above zero for: ' + r.bad.join(', '); return; }
    engine.edit(engine.cfg.structures ? { ['structures.' + k]: r.out } : { structures: { [k]: r.out } }); C.noteChange(); });
})(window.CAE = window.CAE || {});
