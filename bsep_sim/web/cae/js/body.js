// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Make > Body features: outside ribs and a scalloped flange (config `body`), drawn by view3d.js from /api/body. */
(function (C) {
  const { q, H, A } = C, got = {};
  const spec = () => engine.cfg.body || null;
  /* A check that could not run says which inputs it needs by their key, such as mount.part_yield. The same few are missing over and over, so the list opens with
     them: what to fill in, and how many checks that runs. The rows stay in the list under it, still NOT CHECKED. C.checkInputs names and marks the boxes */
  const BOX = { mount: 'data-mount', body: 'data-body', engraving: 'data-eng', collector: 'data-col' }, KEY = /\b(mount|body|engraving|collector)\.(\w+)/g, openLists = {};
  const ELSEWHERE = [[/the flange sizes \(Structure, Joint and face plate\)/, '5.5/joints', 'Flange sizes, under Structure'], [/structures\.meop_g or a feed block/, '5.5', 'Highest working pressure, under Structure']];
  C.checkTable = rows => {
    if (!rows || !rows.length) return '';
    const body = l => '<tbody>' + l.map(r => '<tr><td>' + H(r[0]) + '</td><td class="n">' + H(r[1]) + '</td><td>' + H(r[2]) + '</td></tr>').join('') + '</tbody>', head = '<thead><tr><th>Check (UNVALIDATED)</th><th>Result</th><th></th></tr></thead>', not = rows.filter(r => r[1] === 'NOT CHECKED'), done = rows.filter(r => r[1] !== 'NOT CHECKED');
    if (not.length < 3) return '<table class="dt">' + head + body(rows) + '</table>';
    const n = {}; let can = 0; not.forEach(r => { const k = [...new Set(r[2].match(KEY) || [])].concat(ELSEWHERE.filter(e => e[0].test(r[2])).map(e => e[1])); k.forEach(x => { n[x] = (n[x] || 0) + 1; }); if (k.length) can++; });
    const keys = Object.keys(n).sort((a, b) => n[b] - n[a]), id = H(rows[0][0]), rest = not.length - can, far = k => ELSEWHERE.find(e => e[1] === k), chip = k => (far(k) ? '<button class="bt sm" data-brgo="' + k + '">' + far(k)[2] : '<button class="bt sm" data-ckgo="' + k + '">' + k) + '</button>';
    return (done.length ? '<table class="dt">' + head + body(done) + '</table>' : '') + '<div class="cknot">' + C.GL.warn + '<div><b>' + not.length + ' of ' + rows.length + ' checks NOT CHECKED</b>'
      + (keys.length ? '<div>' + (keys.length === 1 ? 'Fill in this value' : 'Fill in these ' + keys.length + ' values') + ' to run ' + (can === 1 ? 'one of them' : can + ' of them') + ':</div><div class="act">' + keys.map(chip).join('') + '</div>' : '') + (rest ? '<div>' + (rest === 1 ? 'One cannot be run here: there is no method or data for it.' : rest + ' cannot be run here: there is no method or data for them.') + '</div>' : '')
      + '<details data-cklist="' + id + '"' + (openLists[id] ? ' open' : '') + '><summary>Every check that is NOT CHECKED, and why</summary><table class="dt">' + head + body(not) + '</table></details></div></div>';
  };
  /* after the table is on the page: the keys by the names of their boxes, and the boxes that are empty in yellow */
  C.checkInputs = box => {
    if (!box) return; const find = k => { const [a, b] = k.split('.'); return box.querySelector('[' + BOX[a] + '="' + b + '"]'); }, name = k => { const e = find(k), l = e && e.closest('label'), s = l && q('span', l); return s ? (s.firstChild.textContent || '').replace(/,? \(blank.*|, \S+$/, '') : k.split('.')[1].replace(/_/g, ' ').replace(/^./, c => c.toUpperCase()); };
    box.querySelectorAll('[data-ckgo]').forEach(b => { const e = find(b.dataset.ckgo); b.textContent = name(b.dataset.ckgo); if (e) e.classList.add('miss'); else b.disabled = true; });
    box.querySelectorAll('table.dt td:last-child').forEach(t => { if (t.textContent.match(KEY)) t.textContent = t.textContent.replace(KEY, k => '\u201c' + name(k) + '\u201d'); });
  };
  document.addEventListener('toggle', e => { const k = e.target.dataset && e.target.dataset.cklist; if (k) openLists[k] = e.target.open; }, true);
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-ckgo]'), c = b && b.closest('.card'); if (!b) return; const [k, f] = b.dataset.ckgo.split('.'), i = c && c.querySelector('[' + BOX[k] + '="' + f + '"]'); if (i) { i.scrollIntoView({ block: 'center' }); i.focus(); } });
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
  const render = () => { const b = q('#bodyBox'); if (b) C.keepFocus(b, fill); }, fill = () => {
    const box = q('#bodyBox'); if (!box) return;
    const e = spec() ? got[now] : null;
    box.innerHTML = C.body.bodyHtml(spec(), KIND.Lmm, KIND.T, KIND.F)
      + (e && !e.d && !e.err ? '<div class="note">Drawing. The first time takes a few seconds.</div>' : '')
      + (e && e.err ? '<div class="note">Not shown: ' + H(e.err) + '</div>' : '')
      + (e && e.d ? e.d.notes.map(t => '<div class="note">' + H(t) + '</div>').join('') : '')
      + (e && e.d ? C.checkTable(e.d.body_checks) : '')
      + '<div class="note">Preview in the Plain 3-D view. Build the Engine assembly, Flange or a jacket under CAD parts to get them as printable parts. No result changes. Mounting lugs are under Mounting. Where a rib meets a manifold ring, the joint is not blended.</div>';
    C.checkInputs(box);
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
