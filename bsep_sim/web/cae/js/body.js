// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Make > Body features: outside ribs and a scalloped flange (config `body`), drawn by view3d.js from /api/body. */
(function (C) {
  const { q, H, A } = C, got = {};
  const spec = () => engine.cfg.body || null;
  C.checkTable = rows => (rows && rows.length ? '<table class="dt"><thead><tr><th>Check (UNVALIDATED)</th><th>Result</th><th></th></tr></thead><tbody>' + rows.map(r => '<tr><td>' + H(r[0]) + '</td><td class="n">' + H(r[1]) + '</td><td>' + H(r[2]) + '</td></tr>').join('') + '</tbody></table>' : '');
  const floats = s => new Float32Array(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer);
  let now = '';
  const drawn = () => spec() || engine.cfg.mount || engine.cfg.isogrid || (engine.cfg.cooling || []).length;      // a jacket has the bosses of its ports to draw
  /* the meshes of the design as it stands, or null while they load (then `done` runs) and when they cannot be made */
  const meshes = done => {
    if (!drawn()) return null;
    now = JSON.stringify(engine.cfg);
    const e = got[now]; if (e) { if (!e.d && !e.err && done) e.wait.add(done); return e.d; }      // every picture that asked is drawn again
    const keys = Object.keys(got); if (keys.length > 5) keys.forEach(k => delete got[k]);
    const n = got[now] = { d: null, err: null, wait: new Set(done ? [done] : []) };
    fetch('/api/body', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"config":' + now + '}' }).then(r => r.json()).then(d => {
      if (d.error) n.err = d.error; else n.d = Object.assign(d, { meshes: d.meshes.map(m => ({ name: m.name, positions: floats(m.positions), normals: floats(m.normals) })) });
    }, err => { n.err = String(err); }).then(() => { render(); if (C.MOUNT) C.MOUNT.render(); if (C.ISO) C.ISO.render(); n.wait.forEach(f => f()); });
    render();
    return null;
  };
  const render = () => {
    const box = q('#bodyBox'); if (!box) return;
    const e = spec() ? got[now] : null;
    box.innerHTML = C.body.bodyHtml(spec(), KIND.Lmm, KIND.T, KIND.F)
      + (e && !e.d && !e.err ? '<div class="note">Drawing. The first time takes a few seconds.</div>' : '')
      + (e && e.err ? '<div class="note">Not shown: ' + H(e.err) + '</div>' : '')
      + (e && e.d ? e.d.notes.map(t => '<div class="note">' + H(t) + '</div>').join('') : '')
      + (e && e.d ? C.checkTable(e.d.body_checks) : '')
      + '<div class="note">Preview in the Plain 3-D view. Build the Engine assembly, Flange or a jacket under CAD parts to get them as printable parts. No result changes. Mounting lugs are under Mounting. Where a rib meets a manifold ring, the joint is not blended.</div>';
  };
  const show = () => { if (A.view !== '3d') C.setView('3d'); else C.drawView(); const v = C.view3d && C.view3d.stageView(); if (v && v.st.axial) v.setCheck('axial', false); };
  document.addEventListener('change', e => {
    const k = e.target.dataset && e.target.dataset.body; if (!k) return;
    let v = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    if (/^(ribs\.(height|width)|scallop\.depth|fillet)$/.test(k) && v !== '') v = KIND.Lmm.from(Number(v)) * 1000;      // shown in the unit in use, edited in mm
    if (k === 'temperature' && v !== '') v = KIND.T.from(Number(v));
    if (k === 'rib_load' && v !== '') v = KIND.F.from(Number(v));
    const next = C.body.bodyEdit(spec(), k, v);
    if (JSON.stringify(next) !== JSON.stringify(spec())) { engine.edit('body', next); C.afterEdit(); if (next) show(); else C.drawView(); }
    render();
  });
  const chosen = () => ['ribs', 'scallop'].filter(k => spec() && spec()[k]).length;
  C.branch('9.11', { act: { label: 'Show in 3-D', run: () => { show(); const v = C.view3d.stageView(); if (v) v.fit(); }, off: () => (chosen() ? '' : 'Switch a feature on first') }, key: () => chosen() + ' of 2 on', st: () => ['idle', ''] });
  C.BODY = { meshes, show, state: () => got[now], render: () => { if (spec() || engine.cfg.mount || engine.cfg.isogrid) meshes(() => C.view3d && C.view3d.stageView() && C.view3d.stageView().invalidate()); render(); }, html: () => C.card('sec-body', 'make-body', 'Body features', 'throat supports and a scalloped flange', '<div id="bodyBox"></div>') };
})(CAE);
