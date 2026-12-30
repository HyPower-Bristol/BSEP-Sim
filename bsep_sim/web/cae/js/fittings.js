// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Make > Fittings: type and size of the coolant inlet and outlet fittings, saved in the config (`fittings`) and drawn by view3d.js. */
(function (C) {
  const { q, H, A } = C, got = {}, folder = { path: '', files: [] };
  const key = s => [s.size, s.thread, s.file || '', !!s.flip].join('|');
  const url = s => '/api/fitting?' + new URLSearchParams(Object.assign({ size: s.size, thread: s.thread, flip: !!s.flip }, s.file ? { file: s.file } : {}));
  /* the mesh of one fitting, or null while it loads (then `done` runs) and when it cannot be made */
  const mesh = (s, done) => {
    const k = key(s), e = got[k]; if (e) return e.d;
    const n = got[k] = { d: null, err: null };
    fetch(url(s)).then(r => r.json()).then(d => { if (d.error) n.err = d.error; else n.d = d; }, err => { n.err = String(err); }).then(() => { render(); done && done(); });
    return null;
  };
  const spec = port => ((engine.cfg.fittings || {})[port]) || null;
  const set = (port, s) => {
    const F = Object.assign({}, engine.cfg.fittings || {}); if (s) F[port] = s; else delete F[port];
    engine.edit('fittings', Object.keys(F).length ? F : null); C.afterEdit(); render();
    if (s && A.view !== '3d') C.setView('3d'); else C.drawView();
    const v = s && C.view3d && C.view3d.stageView(); if (v && v.st.axial) v.setCheck('axial', false);      // a cut would take away the wall a fitting stands on
  };
  const sel = (port, k, label, list, v) => '<label class="v3r"><span>' + label + '</span><select class="v3sel" data-fit="' + port + '" data-k="' + k + '">' + list.map(o => '<option value="' + H(o[0]) + '"' + (o[0] === v ? ' selected' : '') + '>' + H(o[1]) + '</option>').join('') + '</select></label>';
  const row = (port, title) => {
    const s = spec(port), m = s && got[key(s)];
    let t = '<div class="v3h">' + title + '</div>' + sel(port, 'size', 'Size', [['', 'Off']].concat(['1/4', '3/8', '1/2', '3/4'].map(v => [v, v + ' in'])), s ? s.size : '');
    if (!s) return t;
    t += sel(port, 'thread', 'Thread', [['NPT', 'Male NPT'], ['BSPP', 'Male BSPP (parallel)']], s.thread)
      + sel(port, 'file', 'Shape', [['', 'Plain']].concat((s.file && !folder.files.includes(s.file) ? [s.file] : []).concat(folder.files).map(f => [f, f])), s.file || '')
      + (s.file ? '<label class="v3l"><input type="checkbox" data-fit="' + port + '" data-k="flip"' + (s.flip ? ' checked' : '') + '> Turn end for end</label>' : '');
    return t + (m && m.err ? '<div class="note">Not shown: ' + H(m.err) + '</div>' : m && !m.d ? '<div class="note">Loading</div>' : '');
  };
  const render = () => {
    const box = q('#fitBox'); if (!box) return;
    box.innerHTML = row('inlet', 'Coolant inlet') + row('outlet', 'Coolant outlet')
      + '<div class="note">Preview only, in the Plain 3-D view. Each fitting stands on a boss at its manifold end. The CAD parts, mass and checks do not include them.</div>'
      + '<div class="note">Maker models: put STL or STEP files in ' + H(folder.path) + '</div>';
  };
  document.addEventListener('change', e => {
    const d = e.target.dataset; if (!d || !d.fit) return;
    const v = d.k === 'flip' ? e.target.checked : e.target.value, s = Object.assign({ size: '1/4', thread: 'NPT' }, spec(d.fit), { [d.k]: v });
    if (d.k === 'file' && !v) { delete s.file; delete s.flip; }
    set(d.fit, d.k === 'size' && !v ? null : s);
  });
  const load = () => fetch('/api/fitting-files').then(r => r.json()).then(d => { folder.path = d.folder; folder.files = d.files; render(); });
  const chosen = () => ['inlet', 'outlet'].filter(spec).length;
  C.branch('9.7', { act: { label: 'Show in 3-D', run: () => { C.setView('3d'); const v = C.view3d.stageView(); if (v) { v.setCheck('axial', false); v.fit(); } }, off: () => (chosen() ? '' : 'Choose a size first') }, key: () => chosen() + ' of 2 chosen', st: () => ['idle', ''] });
  C.FIT = { mesh, key, render: () => { render(); load(); }, html: () => C.card('sec-fittings', '', 'Fittings', 'coolant inlet and outlet', '<div id="fitBox"></div>') };
})(CAE);
