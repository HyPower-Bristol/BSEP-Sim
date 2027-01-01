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
  /* how the fuel leaves the jacket (config `collector`): the built-in manifold's mesh, or the outside port */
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
    for (const k of ['bore']) if (use[k] != null) p[k] = +(use[k] * 1e3).toFixed(4);
    if (use.angle) p.angle = use.angle;
    if (use.passages) p.passages = use.passages;
    if (use.version) p.version = use.version;
    colUrl = '/api/collector?' + new URLSearchParams(p);
    return get(colUrl, colUrl, done);
  };
  /* 3-D CFD of the manifold (server/cfd_jobs.py): the result for this design, and what colours the preview */
  const cfd = { key: '', d: null, err: '', busy: '', paint: '' };
  const cfdNow = () => (cfd.key === engine.key() ? cfd : null);
  const paint = () => { const c = cfdNow(), v = c && c.paint && c.d && c.d.result && c.d.result.view; return v ? Object.assign({ name: c.paint }, v[c.paint]) : null; };
  const cfdPost = (u, b) => api('POST', '/api/cfd' + u, b);
  const cfdRun = async (what) => {
    Object.assign(cfd, { key: engine.key(), d: what === 'load' ? null : cfd.d, err: '', busy: what === 'load' ? 'Looking for a result for this design' : 'Writing the case', paint: '' }); colRender(); C.drawView();
    const config = engine.noFault(engine.cfg);
    try {
      if (what === 'run') { const j = await cfdPost('/jobs', { config, kind: 'collector' }); cfd.err = j.not_started || ''; }
      cfd.d = await cfdPost('/collector', { config });
      if (cfd.d.result && cfd.d.result.view) cfd.paint = 'skin';
    } catch (e) { cfd.err = e.message; }
    cfd.busy = ''; colRender(); show();
  };
  const cfdHtml = () => {
    const c = cfdNow(), d = c && c.d, r = d && d.result;
    let t = '<div class="v3h">Flow check, 3-D CFD</div><div class="act"><button class="bt sm" data-colcfd="load"' + (c && c.busy ? ' disabled' : '') + '>Check the flow</button>';
    if (d && !r && !d.running) t += '<button class="bt sm def" data-colcfd="run">Run on this computer</button>';
    t += '</div>';
    if (c && c.busy) return t + '<div class="note">' + H(c.busy) + '</div>';
    if (c && c.err) t += '<div class="note">Not run: ' + H(c.err) + '</div>';
    if (!d) return t + (cfd.d && !c ? '<div class="note">The design has changed since the last check.</div>' : '');
    if (d.running) t += '<div class="note">A run is going on. Follow it under Results, Solver runs, then check again.</div>';
    if (!r) return t + (d.running ? '' : '<div class="note">No 3-D result for this shape yet. A run needs OpenFOAM and takes about ten minutes or more.</div>');
    t += d.verdict.map(x => '<div class="note">' + H(x) + '</div>').join('') + '<div class="v3l">Source: ' + H(d.source) + '</div>';
    if (!r.view) return t;
    const v = r.view[c.paint];
    t += '<label class="v3r"><span>Colour in 3-D</span><select class="v3sel" data-colpaint>' + [['', 'Off'], ['skin', 'Wall pressure'], ['cut', 'Speed, middle cut']].map(o => '<option value="' + o[0] + '"' + (o[0] === c.paint ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select></label>';
    if (v) t += '<div class="v3l">' + C.legBar(Math.min(...v.values), Math.max(...v.values), c.paint === 'skin' ? 'bar above the passage ends' : 'm/s') + ' Time average.</div><div class="act"><button class="bt sm" data-colzoom>Look at the ring</button></div>';
    return t;
  };
  let comparing = false, compared = null;
  const versions = async () => (compared = await cfdPost('/collector/versions', { config: engine.noFault(engine.cfg) }));
  const use = spec => { engine.edit('collector', spec); C.afterEdit(); show(); colRender(); };
  const compare = async () => {
    if (comparing) return;
    comparing = true;
    try { C.collectorCompare.open(await versions()); } catch (e) { cfd.key = engine.key(); cfd.err = e.message; colRender(); }
    comparing = false;
  };
  document.addEventListener('click', e => {
    const t = e.target.closest && e.target.closest('[data-colcompare], [data-colclose], [data-coluse]'); if (!t) return;
    if (t.dataset.colcompare !== undefined) return void compare();
    const v = t.dataset.coluse && compared.versions.find(x => x.key === t.dataset.coluse);
    if (v) use(v.settings);
    C.collectorCompare.close();
  });
  /* from behind the injector, close enough that the ring fills the view */
  const zoom = () => { const v = C.view3d && C.view3d.stageView(); if (!v || !v.g) return; const g = v.g, R = g.rout[0] * 1.3; v.cam.yaw = -1.2; v.cam.pitch = 0.3; v.fit(); v.cam.target = [g.x0, 0, 0]; v.cam.dist = R / Math.tan(v.cam.fov / 2) / 0.93; v.invalidate(); };
  document.addEventListener('click', e => { const t = e.target.closest && e.target.closest('[data-colcfd], [data-colzoom]'); if (t) { if (t.dataset.colcfd) cfdRun(t.dataset.colcfd); else zoom(); } });
  document.addEventListener('change', e => { if (e.target.dataset && e.target.dataset.colpaint !== undefined) { cfd.paint = e.target.value; colRender(); show(); } });
  const strength = {};
  /* strength rows of the manifold shell, asked once per design */
  const checks = () => {
    const k = engine.key(); if (k in strength) return strength[k];
    strength[k] = [];
    api('POST', '/api/collector/check', { config: engine.noFault(engine.cfg) }).then(d => { strength[k] = d.rows; colRender(); }, e => { strength[k] = [['Manifold shell, coolant pressure', 'NOT CHECKED', e.message]]; colRender(); });
    return strength[k];
  };
  const colRender = () => { const b = q('#colBox'); if (b) C.keepFocus(b, colFill); }, colFill = () => {
    const box = q('#colBox'); if (!box) return; C.clips.ring(q('#colClip'), route() === 'manifold');
    const e = route() === 'manifold' ? got[colUrl] : null, d = e && e.d, s = d && d.sizes, why = route() === 'manifold' ? colWhy || (e && e.err) : '';
    const html = C.collector.collectorHtml(col(), s ? { side: s.side / 1e3, side_end: s.side_end / 1e3, blend: s.blend / 1e3, passages: s.passages, d: s.d / 1e3 } : null, d && d.tuned);
    box.innerHTML = html + (why ? '<div class="note">Not shown: ' + H(why) + '</div>' : '')
      + (d && !why ? '<div class="v3l">Fluid volume ' + fmt(d.volume_mm3 / 1e3, 2) + ' mL</div><div class="act"><a class="bt sm" href="' + colUrl + '&stl=true&name=' + encodeURIComponent(engine.cfg.name || '') + '" download>Save the fluid volume, STL</a></div>' : '')
      + '<div class="note">' + (route() === 'manifold' ? 'Preview in the Plain 3-D view. Automatic sizes come from the channel flow area. A ring kept under Feed, Jacket ring manifold, with Ring set to Outlet, is used here.'
        : 'Choose the outlet fitting under Fittings: its size sets the thread and the boss of this port. The line from it to the injector is not drawn or checked.') + '</div>'
      + (route() === 'manifold' && !why ? C.checkTable(checks()) + cfdHtml() : '');
    C.checkInputs(box);
  };
  const show = () => { if (A.view !== '3d') C.setView('3d'); else C.drawView(); const v = C.view3d && C.view3d.stageView(); if (v && v.st.axial) v.setCheck('axial', false); };
  document.addEventListener('change', async e => {
    const k = e.target.dataset && e.target.dataset.col; if (!k) return;
    let value = e.target.value;
    if (['side', 'side_end', 'blend', 'bore'].includes(k) && value !== '') value = KIND.Lmm.from(+value) * 1000;      // typed in the unit on screen
    if (k === 'version' && value === 'tuned') value = (got[colUrl] && got[colUrl].d && got[colUrl].d.tuned) || (await versions()).versions[1].settings;
    if (k === 'temperature' && value !== '') value = KIND.T.from(+value);
    if (value == null || value === 'own') return colRender();
    const next = C.collector.collectorEdit(col(), k, value);
    if (JSON.stringify(next) !== JSON.stringify(col())) { engine.edit('collector', next); C.afterEdit(); show(); }
    colRender();
  });
  /* check rows of the fittings on the CAD parts, asked once per design */
  const fitRows = {};
  const fitChecks = () => {
    const k = engine.key(); if (k in fitRows) return fitRows[k];
    fitRows[k] = null;
    api('POST', '/api/fittings', { config: engine.noFault(engine.cfg) }).then(d => { fitRows[k] = d.rows.map(r => [r.name[0].toUpperCase() + r.name.slice(1), r.value + (r.state === 'for information' ? '' : ', ' + (r.state === 'pass' ? 'pass' : r.state.toUpperCase())), r.note]); }, e => { fitRows[k] = [['Fittings on the CAD parts', 'NOT CHECKED', e.message]]; }).then(render);
    return null;
  };
  document.addEventListener('click', e => {
    if (!(e.target.closest && e.target.closest('[data-fit-stl]'))) return;
    fetch('/api/fittings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ config: engine.noFault(engine.cfg), stl: true }) })
      .then(async r => { if (!r.ok) throw new Error((await r.json()).error); return r.blob(); })
      .then(b => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = (engine.cfg.name || 'engine') + '_fittings.stl'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); })
      .catch(err => { const box = q('#fitBox'); if (box) box.insertAdjacentHTML('beforeend', '<div class="note">Not downloaded: ' + H(err.message) + '</div>'); });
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
    if (port === 'outlet' && route() === 'manifold') t += '<div class="note">Not used: the fuel leaves by the built-in manifold.</div>';
    return t + (m && m.err ? '<div class="note">Not shown: ' + H(m.err) + '</div>' : m && !m.d ? '<div class="note">Loading</div>' : '');
  };
  const render = () => { const b = q('#fitBox'); if (b) C.keepFocus(b, fill); }, fill = () => {
    const box = q('#fitBox'); if (!box) return;
    const on = (engine.cfg.cooling || []).length && (spec('inlet') || (spec('outlet') && route() !== 'manifold')), rows = on ? fitChecks() : null;
    box.innerHTML = row('inlet', 'Coolant inlet') + row('outlet', 'Coolant outlet')
      + (on ? (rows ? C.checkTable(rows) : '<div class="note">Checking the ports. The first time takes a few seconds.</div>') + '<div class="act"><button class="bt sm" data-fit-stl>Save the fittings, STL</button><a class="bt sm" tabindex="0" role="link" data-brgo="9.6/fittings">CAD part</a></div>' : '')
      + '<div class="note">Each size sets the tapped hole and the boss of its port in the CAD parts, and moves the boss out until a spanner fits. With no size chosen a port is tapped G 1/2, or smaller on a small engine. The fittings are bought parts: their STL is separate and sits in place on the Engine assembly. No result changes, and the mass leaves them out.</div>'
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
  C.branch('9.9', { act: { label: 'Show in 3-D', run: () => { C.setView('3d'); const v = C.view3d.stageView(); if (v) { v.setCheck('axial', false); v.fit(); } }, off: () => (chosen() ? '' : 'Choose a size first') }, key: () => chosen() + ' of 2 chosen', st: () => ['idle', ''] });
  C.branch('9.10', { act: { label: 'Show in 3-D', run: () => { show(); const v = C.view3d.stageView(); if (v) v.fit(); }, off: () => (engine.cfg.cooling ? '' : 'This engine has no cooling jacket to take fuel from') }, key: () => (route() === 'manifold' ? 'built-in manifold' : 'outside port'), st: () => ['idle', ''] });
  C.FIT = { mesh, key, manifold, paint, render: () => { render(); colRender(); load(); }, html: () => C.card('sec-fittings', 'make-fittings', 'Fittings', 'coolant inlet and outlet', '<div id="fitBox"></div>') + C.card('sec-collector', 'make-outlet', 'Fuel outlet', 'from the cooling jacket to the injector', '<div id="colBox"></div><div id="colClip"></div>') };
})(CAE);
