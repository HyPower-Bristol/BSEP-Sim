// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Read a chamber from an STL card of the Make page: hot wall and cooling channels from the 'stl_geometry' task, beside the open design
   (bsep_sim/cad/stl_geometry.py, docs/models/stl-geometry.md). The files are those of the Check an STL card. */
(function (C) {
  const { q, H, GL, A, card } = C, mx = C.mx, mm = v => (v == null ? '-' : kd('Lmm', v / 1e3, 3));
  const S = () => (A.stlg = A.stlg || { name: '', axis: 'auto', injector: 'auto', unit: 'mm', msg: '' });
  const params = () => { const s = S(); return { name: s.name, axis: s.axis, injector: s.injector, unit: s.unit }; };
  const opt = (l, c) => l.map(v => { const [k, t] = Array.isArray(v) ? v : [v, v]; return '<option value="' + H(k) + '"' + (k === c ? ' selected' : '') + '>' + H(t) + '</option>'; }).join('');
  const off = r => { const v = r.worst, a = Math.abs(v), t = (v < 0 ? '−' : '+'); return r.key === 'helix_deg' ? t + fmt(a, 1) + ' °' : r.key === 'n_channels' ? (a ? t + fmt(a, 0) : '0') : t + mm(a) + ' ' + ku('Lmm'); };
  const save = (name, text) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' })); a.download = name; a.click(); URL.revokeObjectURL(a.href); };
  const M = C.stlGeoCard = {
    html: () => card('sec-stlgeo', 'stl-geometry', 'Read a chamber from an STL', 'hot wall and cooling channels of a finished shape', '<div id="sgIn"></div><div id="sgCh" hidden><div id="ch-sgr"></div><div id="ch-sgs"></div></div><div id="sgOut"></div>'),
    draw() {
      const i = q('#sgIn'), o = q('#sgOut'), ch = q('#sgCh'), s = S(); if (!i) return; const L = (A.stl || {}).files || [];
      i.innerHTML = '<div class="act"><button class="bt sm" id="sgUp">Choose a file from this computer</button><input type="file" id="sgFile" accept=".stl" hidden><label>Stored <select data-sg="name">' + opt([['', L.length ? 'Choose' : 'none']].concat(L), s.name) + '</select></label></div><div class="act"><label>Unit of the file <select data-sg="unit">' + opt(['mm', 'cm', 'm', 'inch'], s.unit) + '</select></label><label>Engine axis <select data-sg="axis">'
        + opt([['auto', 'longest side'], 'x', 'y', 'z'], s.axis) + '</select></label><label>Injector at <select data-sg="injector">' + opt([['auto', 'the straighter end'], ['low', 'the low end'], ['high', 'the high end']], s.injector) + '</select></label><button class="bt sm def mainact" id="sgRun"' + (s.name && !s.busy ? '' : ' disabled') + '>Read</button></div>';
      const d = s.d; ch.hidden = !d || !!s.busy; if (s.busy) { o.innerHTML = C.progBox('stl_geometry', 'Reading the mesh'); return; } if (s.msg) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(s.msg) + '</span></div>'; return; } if (!d) { o.innerHTML = ''; return; }
      const R = d.rows, x = R.map(r => r.x_mm), y = k => R.map(r => (r[k] == null ? null : KIND.Lmm.to(r[k] / 1e3))), some = d.counts.length > 0, base = { xlo: x[0], xhi: x[x.length - 1], unit: ku('Lmm'), dec: 1, right: 84, xlab: 'x, mm from throat', tipTitle: v => 'x ' + fmt(v, 1) + ' mm' };
      C.chart(q('#ch-sgr'), Object.assign({ h: 170, zero: true, series: [{ n: 'Hot wall', c: '--s1', x, y: y('r_hot_wall_mm') }].concat(some ? [{ n: 'Channel floor', c: '--s2', x, y: y('r_channel_floor_mm') }, { n: 'Channel roof', c: '--s3', x, y: y('r_channel_roof_mm') }] : []) }, base));
      q('#ch-sgs').hidden = !some; if (some) C.chart(q('#ch-sgs'), Object.assign({ h: 130, zero: true, series: [{ n: 'Width', c: '--s2', x, y: y('width_circ_mm') }, { n: 'Height', c: '--s7', x, y: y('height_mm'), dash: '5 4' }, { n: 'Liner', c: '--s4', x, y: y('liner_t_mm') }] }, base));
      const c = d.cooling, k = (engine.cfg.cooling || [])[0], now = JSON.stringify(params()) === s.key && s.v === engine.key();
      o.innerHTML = (now ? '' : '<div class="hint">The file, its settings or the design have changed since this reading</div>') + mx.table(['Read from ' + H(d.file), ''], [['Throat radius, ' + ku('Lmm'), mm(d.throat.r_mm)], ['Length, ' + ku('Lmm'), mm(d.length)], ['Channels', some ? d.counts.join(' and ') : 'none found']].concat(c ? [['Helix', fmt(c.helix_deg, 1) + ' °']].concat([['width', 'Width round the engine'], ['height', 'Height'], ['wall', 'Liner']].map(z => [z[1] + ' at the injector, throat and exit, ' + ku('Lmm'), ['chamber', 'throat', 'exit'].map(e => kd('Lmm', c[z[0]][e], 2)).join(', ')])) : []))
        + (d.against.length ? mx.table(['File less the open design', 'Largest difference', 'at x, ' + ku('Lmm'), 'Stations'], d.against.map(r => [H(r.label), off(r), kd('Lmm', r.at_x / 1e3, 1), r.stations])) : '') + mx.flags(d.flags)
        + '<div class="act"><button class="bt sm" id="sgCsv">Contour CSV</button>' + (some ? '<button class="bt sm" id="sgCsvC">Channels CSV</button>' : '') + '<button class="bt sm def" id="sgUse"' + (now ? '' : ' disabled') + '>Use the contour in the design</button>' + (c && k ? '<button class="bt sm def" id="sgUseC"' + (now ? '' : ' disabled') + '>Use the channel sizes</button>' : '') + '<span class="hint" id="sgMsg"></span></div>';
    },
    async run() {
      const s = S(); if (!s.name || s.busy) return; const p = params(), v = engine.key(); s.busy = true; s.msg = ''; this.draw(); const job = C.jobStart('Read ' + s.name, 'make', () => engine.cancel('stl_geometry'), 'stl_geometry');
      try { s.d = await engine.run('stl_geometry', p); s.key = JSON.stringify(p); s.v = v; C.jobEnd(job, 'Completed'); } catch (e) { s.d = null; s.msg = e.superseded ? '' : e.message; C.jobEnd(job, 'Aborted', s.msg); } s.busy = false; this.draw();
    }
  };
  C.branch('9.8', { act: { label: 'Read the file', doing: 'Reading', run: () => M.run(), cancel: () => engine.cancel('stl_geometry'), busy: () => !!S().busy, off: () => (S().name ? '' : 'Choose an STL file below') }, key: () => (S().d ? S().d.file : ''),
    st: () => { const s = S(); if (s.busy || !s.d) return s.msg ? ['fail', s.msg] : ['idle', '']; return JSON.stringify(params()) === s.key && s.v === engine.key() ? ['idle', 'Read, compare it below'] : ['stale', 'The file or the design changed since this reading']; } });
  document.addEventListener('change', async e => {
    const s = S(); if (e.target.id === 'sgFile' && e.target.files[0]) { const f = e.target.files[0]; s.d = null; s.msg = ''; q('#sgOut').innerHTML = '<div class="hint">Reading ' + H(f.name) + '</div>'; q('#sgCh').hidden = true; try { s.name = await C.stlUpload(f); A.stl.files = null; await C.stlCard.files(); M.run(); } catch (er) { s.msg = er.message; M.draw(); } return; }
    const k = e.target.dataset && e.target.dataset.sg; if (!k) return; s[k] = e.target.value; if (k === 'name') { s.d = null; s.msg = ''; } M.draw();
  });
  document.addEventListener('click', async e => {
    const s = S(), d = s.d; if (e.target.closest('#sgUp')) q('#sgFile').click(); if (e.target.closest('#sgRun')) M.run(); if (!d) return; const stem = d.file.replace(/\.stl$/i, '');
    if (e.target.closest('#sgCsv')) save(stem + '_contour.csv', d.contour_csv); if (e.target.closest('#sgCsvC')) save(stem + '_channels.csv', d.channels_csv);
    if (e.target.closest('#sgUse')) {
      try { const r = await engine.run('stl_contour', params()); if (!engine.cfg.chamber.contour_xr) A.drawn = JSON.parse(JSON.stringify(engine.cfg.chamber)); if (Object.keys(engine.states).length) engine.clearStates(); engine.edit('chamber', r.chamber); C.noteChange(); C.log('The design now has the hot wall read from ' + d.file + '. Nozzle, Contour takes it back.', 'k'); C.pageRefresh(); } catch (er) { q('#sgMsg').textContent = er.message; }
    }
    if (e.target.closest('#sgUseC') && d.cooling) { const c = d.cooling, P = 'cooling.0.', ed = {}; ['n_channels', 'helix_deg', 'width', 'height', 'wall'].forEach(z => { ed[P + z] = c[z]; }); engine.edit(ed); C.noteChange(); C.log('The design now has the channel sizes read from ' + d.file + '. Read the file again to see how well they fit between the three places.', 'k'); C.pageRefresh(); }
  });
})(CAE);
