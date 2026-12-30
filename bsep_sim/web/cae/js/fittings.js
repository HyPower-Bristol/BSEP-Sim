// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Make > Fittings: type and size of the coolant inlet and outlet fittings, saved in the config (`fittings`) and drawn by view3d.js. */
(function (C) {
  const { q, H, A } = C, got = {}, folder = { path: '', files: [] };
  const key = s => [s.size, s.thread, s.file || '', !!s.flip].join('|');
  const url = s => '/api/fitting?' + new URLSearchParams(Object.assign({ size: s.size, thread: s.thread, flip: !!s.flip }, s.file ? { file: s.file } : {}));
  /* the mesh of one fitting, or null while it loads (then `done` runs) and when it cannot be made */
  const get = (k, u, done) => {
    const e = got[k]; if (e) return e.d;
    const n = got[k] = { d: null, err: null };
    fetch(u).then(r => r.json()).then(d => { if (d.error) n.err = d.error; else n.d = d; }, err => { n.err = String(err); }).then(() => { render(); colRender(); done && done(); });
    return null;
  };
  const mesh = (s, done) => get(key(s), url(s), done);
  /* how the fuel leaves the jacket (config `collector`): the built-in manifold's mesh, or the line from the outlet fitting */
  const col = () => engine.cfg.collector || null, route = () => (col() || {}).route || 'port';
  let colUrl = '', colWhy = '';
  const manifold = (g, done) => {
    const why = g.flow < 0 ? '' : 'The coolant of this design leaves the jacket at the nozzle end, so there is no manifold at the injector';      // runs every frame: the card is redrawn on a change only
    if (why !== colWhy) { colWhy = why; colRender(); } if (why) return null;
    const p = { r_in: g.rout[0].toFixed(3), x_head: g.x0.toFixed(3), area: (g.nb * g.br[0] * g.wc[0] * (g.cps[0] || 1) * g.h[0]).toFixed(2), n_channels: g.nb * g.br[0] }, c = col() || {};
    const m = engine.cfg.manifold_shape, ring = m && m.ring === 'outlet' && m.side_port ? { side: m.side_port, side_end: m.side_end || m.side_port, passages: m.ports } : {};      // the outlet ring of Feed > Jacket ring manifold
    const use = Object.assign({}, ring, c);
    for (const k of ['side', 'side_end', 'blend']) if (use[k] != null) p[k] = +(use[k] * 1e3).toFixed(4);
    if (p.side_end > p.side) p.side_end = p.side;
    if (use.passages) p.passages = use.passages;
    colUrl = '/api/collector?' + new URLSearchParams(p);
    return get(colUrl, colUrl, done);
  };
  const line = (x0, r0, x1, radius, done) => { const u = '/api/outlet-line?' + new URLSearchParams({ x0: x0.toFixed(2), r0: r0.toFixed(2), x1: x1.toFixed(2), r1: 0, radius: radius.toFixed(2) }); return get(u, u, done); };
  const colRender = () => {
    const box = q('#colBox'); if (!box) return;
    const e = route() === 'manifold' ? got[colUrl] : null, d = e && e.d, s = d && d.sizes, why = route() === 'manifold' ? colWhy || (e && e.err) : '';
    const html = C.collector.collectorHtml(col(), s ? { side: s.side / 1e3, side_end: s.side_end / 1e3, blend: s.blend / 1e3, passages: s.passages } : null);
    box.innerHTML = html + (why ? '<div class="note">Not shown: ' + H(why) + '</div>' : '')
      + (d && !why ? '<div class="v3l">Fluid volume ' + fmt(d.volume_mm3 / 1e3, 2) + ' mL</div><div class="act"><a class="bt sm" href="' + colUrl + '&stl=true" download>Save the fluid volume, STL</a></div>' : '')
      + '<div class="note">' + (route() === 'manifold' ? 'Preview in the Plain 3-D view. Automatic sizes come from the channel flow area. A ring kept under Feed, Jacket ring manifold, with Ring set to Outlet, is used here.'
        : 'Preview in the Plain 3-D view. Choose the outlet fitting under Fittings and a line takes the fuel from it to the injector. NOT CHECKED: the pressure drop of the line.') + '</div>';
  };
  const show = () => { if (A.view !== '3d') C.setView('3d'); else C.drawView(); const v = C.view3d && C.view3d.stageView(); if (v && v.st.axial) v.setCheck('axial', false); };
  document.addEventListener('change', e => {
    const k = e.target.dataset && e.target.dataset.col; if (!k) return;
    const next = C.collector.collectorEdit(col(), k, e.target.value);
    if (JSON.stringify(next) !== JSON.stringify(col())) { engine.edit('collector', next); C.afterEdit(); show(); }
    colRender();
  });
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
    if (port === 'outlet' && route() === 'manifold') t += '<div class="note">Not drawn: the fuel leaves by the built-in manifold.</div>';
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
  C.branch('9.8', { act: { label: 'Show in 3-D', run: () => { show(); const v = C.view3d.stageView(); if (v) v.fit(); } }, key: () => (route() === 'manifold' ? 'built-in manifold' : 'outside port'), st: () => ['idle', ''] });
  C.FIT = { mesh, key, manifold, line, render: () => { render(); colRender(); load(); }, html: () => C.card('sec-fittings', '', 'Fittings', 'coolant inlet and outlet', '<div id="fitBox"></div>') + C.card('sec-collector', '', 'Fuel outlet', 'from the cooling jacket to the injector', '<div id="colBox"></div>') };
})(CAE);
