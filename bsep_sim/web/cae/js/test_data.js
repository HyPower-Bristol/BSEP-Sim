// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode: T9 Test data. A file of any logger and its channel map, the traces with events, zoom and the steady window, and the reduced results with their
   source. Tasks: testdata_example, testdata_peek, testdata_read, testdata_export, testdata_maps (bsep_sim/data/daq.py, docs/models/test-data.md). */
(function (C) {
  const { q, H, GL, A } = C, TM = C.TM, init0 = TM.fireInit, flags = l => (l && l.length ? '<ul class="flagl">' + l.map(f => '<li>' + H(C.unitText(f)) + '</li>').join('') + '</ul>' : '');
  TM.fireInit = () => { init0(); TM.td = { path: '', files: null, maps: null, look: null, map: null, pamb: null, throat: null, win: null, lo: null, hi: null, mode: 'zoom', last: null }; };
  const S = () => TM.td, NOT = [['', 'Leave out'], ['time', 'Time']], KU = { pressure: ['bar(g)', 'bar(a)', 'psi(g)', 'psi(a)', 'kPa(g)', 'kPa(a)', 'MPa(g)', 'MPa(a)', 'mbar(g)', 'mbar(a)', 'Pa(g)', 'Pa(a)'], force: ['N', 'kN', 'lbf', 'kgf'], flow: ['kg/s', 'g/s', 'kg/min', 'kg/h', 'lb/s', 'L/s', 'L/min', 'm3/h', 'gal/min'], temperature: ['degC', 'K', 'degF'] }, TIMES = ['s', 'ms', 'us', 'min', 'clock'], VOL = ['L/s', 'L/min', 'm3/h', 'gal/min'];
  const kindOf = k => ((S().look || {}).quantities || {})[k];
  /* the map as the server wants it, from what is chosen for each column */
  const useOf = col => { const m = S().map; if (m.time === col) return 'time'; const k = Object.keys(m.channels).find(x => m.channels[x].column === col); if (k) return k; if (Object.values(m.thermocouples).some(c => c.column === col)) return 'tc'; return Object.values(m.other).some(c => c.column === col) ? 'other' : ''; };
  const colOf = col => { const m = S().map; for (const g of ['channels', 'thermocouples', 'other']) for (const k in m[g]) if (m[g][k].column === col) return m[g][k]; return null; };
  const drop = col => { const m = S().map; ['channels', 'thermocouples', 'other'].forEach(g => Object.keys(m[g]).forEach(k => { if (m[g][k].column === col) delete m[g][k]; })); if (m.time === col) m.time = null; };
  const full = m => Object.assign({ name: '', time: null, time_unit: 's', rate: null, channels: {}, thermocouples: {}, other: {}, tare_window: null, markers: [] }, JSON.parse(JSON.stringify(m)));
  const params = () => { const s = S(), p = { path: s.path, map: s.map }; if (s.pamb != null) p.p_amb = s.pamb; if (s.win) p.window = s.win; if (s.throat != null) p.throat_d = s.throat; return p; };
  const view = p => Object.assign({}, p, S().lo != null ? { lo: S().lo, hi: S().hi } : {});
  const gap = () => { const s = S(), m = s.map, o = []; if (!m) return ['a file']; if (!m.time && !m.rate) o.push('the time column'); Object.entries(m.channels).forEach(([k, c]) => { if (!c.unit) o.push('the unit of ' + c.column); else if (VOL.includes(c.unit) && c.density == null) o.push('the density for ' + c.column); }); if (!Object.keys(m.channels).length && !Object.keys(m.other).length && !Object.keys(m.thermocouples).length) o.push('at least one channel');
    if (s.pamb == null && Object.values(m.channels).some(c => /\(g\)$/.test(c.unit))) o.push('the ambient pressure'); if (Object.values(m.channels).some(c => c.tare) && !m.tare_window) o.push('the time for the tare'); return o; };
  const get = () => (S().last ? TM.get('t9read', S().last) : null);
  const read = () => { const s = S(), g = gap(), m = q('#t9Msg'); if (g.length) { if (m) m.textContent = 'Enter ' + g.join(', ') + '.'; return; } if (m) m.textContent = ''; s.last = view(params()); TM.run('t9read', 'testdata_read', s.last, 'Test data'); N.update(); };
  const open_ = async (path, map, sheet) => { const s = S(); s.path = path; s.look = await engine.run('testdata_peek', Object.assign({ path }, sheet || (map && map.sheet) ? { sheet: sheet || map.sheet } : {})); s.map = full(map || s.look.map); s.win = s.lo = s.hi = null; s.last = null; };
  const sel = (id, list, cur) => '<select data-td="' + id + '">' + list.map(x => { const [v, t] = Array.isArray(x) ? x : [x, x]; return '<option value="' + H(v) + '"' + (v === (cur == null ? '' : cur) ? ' selected' : '') + '>' + H(t) + '</option>'; }).join('') + '</select>';
  const box = (id, v, w, ph) => '<input class="txt" style="width:' + (w || 60) + 'px;text-align:right" data-td="' + id + '" value="' + (v == null ? '' : H(v)) + '" placeholder="' + (ph || '') + '" aria-label="' + H(id) + '">';
  const COLS = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s7'], KIND_OF = { Pa: ['P', 'Pressures, absolute'], N: ['F', 'Thrust'], 'kg/s': ['M', 'Flows'], K: ['T', 'Temperatures'] };
  const val = (v, u, n) => (v == null ? '-' : KIND_OF[u] ? kd(KIND_OF[u][0], v, n == null ? { Pa: 2, N: 0, 'kg/s': 4, K: 1 }[u] : n) : sig(v, 5)), un = u => (u === 'Pa' ? ku('P') + '(abs)' : KIND_OF[u] ? ku(KIND_OF[u][0]) : u);
  const err_ = (v, u) => (v == null ? '-' : '±' + (u === 'K' ? sig(KIND.dT.to(v), 2) : u === 'Pa' ? sig(v / 1e5 * (KIND.P.to(1e5) - KIND.P.to(0)), 2) : KIND_OF[u] ? sig(KIND[KIND_OF[u][0]].to(v), 2) : sig(v, 2)));
  const N = TM.nodes.T9 = {
    html: () => TM.page('<div id="t9Banner"></div>' + TM.card('sec-tdfile', 'test-data', 'File and channel map', 'which column is which, and in what unit', '<div class="act"><button class="bt sm" id="t9Up">Choose a file from this computer</button><input type="file" id="t9UpIn" accept=".csv,.txt,.tsv,.dat,.xlsx" hidden><label>Stored <select id="t9Pick"></select></label><button class="bt sm" id="t9Ex">Open a made-up file</button></div><div id="t9Map"></div>')
      + TM.card('sec-tdtrace', 'test-data-window', 'Traces', 'drag across a trace to zoom or to set the steady window', '<div id="t9Tools"></div><div id="t9Tr"></div>') + TM.card('sec-tdres', 'test-data-results', 'Results over the steady window', 'means, with the scatter of the record', '<div id="t9Res"></div>'),
      '<div class="panelbox"><div id="t9In"></div><div class="act" style="padding:6px 0"><button class="bt sm def" id="t9Run">Read the file</button></div><div class="hint" id="t9Msg"></div></div>'),
    async after() { this.fillIn(); const s = S(); try { if (!s.files) s.files = (await engine.run('datafiles', { q: 'uploads/' })).files.filter(f => !/\.(h5|hdf5)$/i.test(f)); if (!s.maps) s.maps = (await engine.run('testdata_maps', {})).maps; } catch (e) { if (!e.superseded) C.log('Test data: ' + e.message, 'w'); } if (A.mode === 'test' && A.node === 'T9') { this.fillIn(); this.update(); } },
    run() { read(); },
    fillIn() {
      const s = S(), pick = q('#t9Pick'), b = q('#t9Map'); if (!b) return; pick.innerHTML = '<option value="">' + ((s.files || []).length ? 'Choose' : 'none') + '</option>' + (s.files || []).map(f => '<option value="' + H(f) + '"' + (f === s.path ? ' selected' : '') + '>' + H(f.split('/').pop()) + '</option>').join('');
      const m = s.map;
      if (!m) { b.innerHTML = '<div class="empty">No file is open.</div>'; q('#t9In').innerHTML = ''; return; }
      const opts = NOT.concat(Object.entries(s.look.quantities).map(([k, v]) => [k, v.label]), [['tc', 'Wall thermocouple'], ['other', 'Show only']]);
      b.innerHTML = (s.look.sheets.length > 1 ? '<div class="act"><label>Sheet ' + sel('sheet', s.look.sheets, s.look.sheet) + '</label></div>' : '') + '<div class="hint">' + H(s.path.split('/').pop()) + ': data from line ' + s.look.first + '. Check each column, the proposal goes by its header only.</div><div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Column</th><th style="text-align:right">First values</th><th>Is</th><th>Unit</th><th>More</th></tr>' + s.look.columns.map((c, i) => {
        const u = useOf(c.column), d = colOf(c.column), kind = kindOf(u) ? kindOf(u).kind : u === 'tc' ? 'temperature' : null;
        const unit = u === 'time' ? sel('tu.' + i, TIMES, m.time_unit) : kind ? sel('u.' + i, [['', 'choose']].concat(KU[kind]), d.unit) : u === 'other' ? '<input class="txt" style="width:52px" data-td="u.' + i + '" value="' + H(d.unit) + '" aria-label="unit">' : '';
        const more = d ? (VOL.includes(d.unit) && kind === 'flow' ? box('rho.' + i, d.density, 50, 'needed') + ' kg/m³ ' : '') + (kind === 'force' || kind === 'pressure' ? '<label><input type="checkbox" data-td="tare.' + i + '"' + (d.tare ? ' checked' : '') + '> tare</label> ' : '') + '× ' + box('sc.' + i, d.scale === 1 ? null : d.scale, 46, '1') + ' + ' + box('of.' + i, d.offset || null, 46, '0') + (u === 'tc' ? ' at ' + box('x.' + i, d.x == null ? null : +(d.x * 1e3).toPrecision(5), 46, 'mm') : '') : '';
        return '<tr><td class="sy">' + H(c.column) + '</td><td class="v">' + H(c.sample.slice(0, 2).join(', ')) + '</td><td>' + sel('is.' + i, opts, u) + '</td><td>' + unit + '</td><td class="fsin">' + more + '</td></tr>'; }).join('') + '</table></div>';
      TM.specs = {};
      const f = (id, lab, get_, set, o) => Object.assign({ id, lab, opt: true, get: get_, set: v => { set(v); }, wk: 'test-data' }, o);
      q('#t9In').innerHTML = TM.tbl('The day', [f('td.amb', 'Ambient pressure', () => s.pamb, v => { s.pamb = v; }, { kind: 'P', basis: 'abs', ph: 'needed with gauge', dp: 6 }), f('td.thr', 'Throat, measured', () => s.throat, v => { s.throat = v; }, { kind: 'Lmm', ph: 'not known', dp: 5 }),
        f('td.t0', 'Tare from', () => (m.tare_window || s.tw || [])[0], v => { s.tw = [v, (m.tare_window || s.tw || [])[1]]; m.tare_window = s.tw[0] != null && s.tw[1] != null ? s.tw : null; }, { unit: 's', zero: true, pos: false, ph: 'before the fire' }), f('td.t1', 'to', () => (m.tare_window || s.tw || [])[1], v => { s.tw = [(m.tare_window || s.tw || [])[0], v]; m.tare_window = s.tw[0] != null && s.tw[1] != null ? s.tw : null; }, { unit: 's', zero: true, pos: false })])
        + (m.time ? '' : TM.tbl('', [f('td.rate', 'Samples per second', () => m.rate, v => { m.rate = v; }, { unit: '1/s', opt: false, ph: 'needed' })]))
        + TM.tbl('Channel map', [f('td.name', 'Name', () => m.name, v => { m.name = v; }, { text_in: true }), (s.maps || []).length ? { id: 'td.maps', lab: 'Saved maps', wk: 'test-data', sel: [['', 'Choose']].concat(s.maps.map((x, i) => [i, x.name])), get: () => '', set: v => { if (v === '') return; const k = s.maps[+v].map; s.map = full(k); }, after: () => { N.fillIn(); N.update(); } } : null]) + '<div class="act" style="padding:4px 0"><button class="bt sm" id="t9Save">Save this map</button></div>';
    },
    update() {
      const s = S(), t = get(), d = t && t.d; if (!q('#t9Tr')) return; let old = false; if (d) old = JSON.stringify(view(params())) !== JSON.stringify(s.last);
      q('#t9Banner').innerHTML = TM.taskBanner(old && !t.busy ? Object.assign({}, t, { old: true }) : t, s.map ? 'Check the channel map, then Read the file.' : 'Choose a file.');
      if (!d) { ['#t9Tools', '#t9Tr', '#t9Res'].forEach(i => { q(i).innerHTML = i === '#t9Tr' && !(t && t.busy) ? '<div class="empty">Not read yet.</div>' : ''; }); return; }
      if (!(document.activeElement && document.activeElement.closest && document.activeElement.closest('#t9Tools'))) q('#t9Tools').innerHTML = '<div class="act"><span class="seg"><button class="bt sm' + (s.mode === 'zoom' ? ' def' : '') + '" data-tdmode="zoom">Drag to zoom</button><button class="bt sm' + (s.mode === 'window' ? ' def' : '') + '" data-tdmode="window">Drag to set the window</button></span><button class="bt sm" id="t9All"' + (s.lo == null ? ' disabled' : '') + '>Show all</button><button class="bt sm" id="t9Find"' + (s.win ? '' : ' disabled') + '>Find the window</button></div>'
        + '<div class="act">Window ' + box('w0', d.window ? +d.window[0].toFixed(3) : null, 60) + ' to ' + box('w1', d.window ? +d.window[1].toFixed(3) : null, 60) + ' s <span class="hint">' + H(d.how || 'none') + '</span></div><div class="act">Marker at ' + box('mt', s.mt, 60) + ' s <input class="txt" style="width:140px" data-td="mn" placeholder="name" value="' + H(s.mn || '') + '" aria-label="marker name"><button class="bt sm" id="t9Mark">Add</button></div>'
        + '<table class="q tm-chk"><tr class="gh"><th>Event</th><th style="text-align:right">Time, s</th><th>From</th><th></th></tr>' + d.events.map(e => '<tr><td class="sy">' + H(e.name) + '</td><td class="v">' + fmt(e.t, 3) + '</td><td>' + (e.found ? 'the record' : 'you') + '</td><td>' + (e.found || /^Steady window/.test(e.name) ? '' : '<button class="bt sm" data-tdrm="' + H(JSON.stringify([e.t, e.name])) + '" aria-label="Remove">✕</button>') + '</td></tr>').join('') + '</table>';
      this.traces(d); this.res(d);
    },
    traces(d) {
      const s = S(), by = {}; Object.entries(d.series).forEach(([k, x]) => { const g = KIND_OF[x.unit] ? (x.unit === 'Pa' ? (k === 'pc' ? 'Pa1' : 'Pa') : x.unit) : k; (by[g] = by[g] || []).push(x); });
      const order = ['Pa1', 'N', 'kg/s', 'Pa', 'K'], ks = order.filter(k => by[k]).concat(Object.keys(by).filter(k => !order.includes(k))), lo = s.lo == null ? d.span[0] : s.lo, hi = s.lo == null ? d.span[1] : s.hi;
      q('#t9Tr').innerHTML = ks.map((k, i) => '<div class="tm-trc"><div class="tm-trl">' + H(k === 'Pa1' ? 'Chamber pressure, absolute' : KIND_OF[k] ? KIND_OF[k][1] : by[k][0].label) + '</div><div id="t9c-' + i + '"></div></div>').join('');
      ks.forEach((k, i) => {
        const l = by[k], u = l[0].unit, kd_ = KIND_OF[u] ? KIND_OF[u][0] : null, cv = v => (v == null ? null : kd_ ? KIND[kd_].to(v) : v);
        C.chart(q('#t9c-' + i), { h: i ? 130 : 170, series: l.map((x, j) => ({ n: x.label.replace(/ (pressure|temperature)$/, ''), c: COLS[j % COLS.length], x: x.t, y: x.v.map(cv), w: 1.2 })), unit: un(u), xlo: lo, xhi: hi, xlab: i === ks.length - 1 ? 'Time in the file, s' : 'Time, s', dec: u === 'kg/s' ? 3 : u === 'Pa' ? 1 : u === 'K' || u === 'N' ? 0 : 2, ml: 60, right: 124,
          shade: d.window ? { x0: d.window[0], x1: d.window[1], c: '--s3', op: 0.1 } : null, vlines: d.events.filter(e => e.t >= lo && e.t <= hi && !/^Steady window/.test(e.name)).map(e => ({ x: e.t, label: i || /^90 %/.test(e.name) ? '' : e.name.split(',')[0], c: e.found ? '--ink2' : '--s5' })), tipTitle: t => 't ' + fmt(t, 3) + ' s',
          onspan: (a, b) => { if (s.mode === 'zoom') { s.lo = a; s.hi = b; } else { s.win = [+a.toFixed(4), +b.toFixed(4)]; s.mode = 'zoom'; } read(); } });
      });
    },
    res(d) {
      q('#t9Res').innerHTML = (d.window ? '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Quantity</th><th style="text-align:right">Mean</th><th style="text-align:right">Scatter, 95 %</th><th style="text-align:right">Drift</th><th style="text-align:right">Samples</th><th>Column</th></tr>' + d.rows.map(r => '<tr><td class="sy">' + H(r.label) + '</td><td class="v"><b>' + (r.unit ? val(r.mean, r.unit) : fmt(r.mean, 4)) + '</b><u>' + H(un(r.unit)) + '</u></td><td class="v">' + err_(r.scatter, r.unit) + '</td><td class="v">' + (r.mean ? fmt(100 * r.drift / Math.abs(r.mean), 2) + ' %' : '-') + '</td><td class="v" title="' + fmt(r.n_eff, 0) + ' independent">' + r.n + '</td><td class="tm-src">' + H(r.source) + '</td></tr>').join('') + '</table></div>'
        + (d.checks.length ? TM.standTable(['Check', 'Result', 'From the means', 'Ratio'], d.checks.map(k => ['<span title="' + H(k.method) + '">' + H(k.quantity) + '</span>', sig(k.sim, 5) + ' ' + k.unit, sig(k.hand, 5) + ' ' + k.unit, fmt(k.ratio, 4)])) : '')
        + '<div class="act"><button class="bt sm def" data-tdx="xlsx">Export a workbook</button><button class="bt sm" data-tdx="csv">Export CSV</button><button class="bt sm" data-tdx="series">Export every sample</button><button class="bt sm" id="t9Cmp">Compare with the prediction</button><button class="bt sm" id="t9Prof">Use as the start-up profile</button><span class="hint" id="t9XMsg"></span></div><div class="hint">Each export names the file (SHA-256 ' + H(d.sha256.slice(0, 12)) + '…), the channel map, the ambient pressure and the window.</div>' : '<div class="banner">' + GL.need + '<span>No steady window. Choose one on the traces</span></div>') + flags(d.flags);
    }
  };
  const setCol = (i, f) => { const c = S().look.columns[i]; f(c, colOf(c.column)); };
  document.addEventListener('change', async e => {
    if (A.mode !== 'test' || A.node !== 'T9') return; const s = S(), el = e.target, id = el.dataset && el.dataset.td;
    if (el.id === 't9Pick') { if (el.value) { try { await open_(el.value); } catch (er) { C.log('Test data: ' + er.message, 'e'); q('#t9Msg').textContent = er.message; } N.fillIn(); N.update(); } return; }
    if (el.id === 't9UpIn') {
      const f = el.files[0], m = q('#t9Msg'); if (!f) return; el.value = ''; m.textContent = 'Storing ' + f.name + '.';
      try { const r = await fetch('/api/upload?name=' + encodeURIComponent(f.name), { method: 'POST', body: f }), j = await r.json(); if (!r.ok) throw new Error((j.error || {}).message || 'the file could not be stored'); s.files = null; await open_(j.path); await N.after(); m.textContent = ''; } catch (er) { m.textContent = er.message; } return;
    }
    if (id === 'sheet') { try { await open_(s.path, null, el.value); } catch (er) { q('#t9Msg').textContent = er.message; el.value = s.look.sheet; return; } N.fillIn(); N.update(); return; }
    if (!id) return; const [k, n] = id.split('.'), v = el.value.trim(), x = v === '' ? null : num(v), i = +n;
    if (k === 'is') setCol(i, (c, d) => {
      drop(c.column); const m = s.map; if (v === 'time') { m.time = c.column; m.time_unit = TIMES.includes(c.unit) ? c.unit : 's'; m.rate = null; } else if (v === 'tc') m.thermocouples[c.column] = { column: c.column, unit: 'degC' }; else if (v === 'other') m.other[c.column] = { column: c.column, unit: c.unit || '-' };
      else if (v) { const kind = kindOf(v).kind; delete m.channels[v]; m.channels[v] = { column: c.column, unit: KU[kind].includes(c.unit) ? c.unit : '' }; } });
    if (k === 'tu') s.map.time_unit = v; if (k === 'u') setCol(i, (c, d) => { d.unit = v; if (!VOL.includes(v)) delete d.density; }); if (k === 'tare') setCol(i, (c, d) => { d.tare = el.checked; });
    if (['rho', 'sc', 'of', 'x'].includes(k)) { const bad = x !== null && (!isNum(x) || (k === 'rho' && x <= 0) || (k === 'sc' && x === 0)); el.classList.toggle('bad', bad); if (bad) return; setCol(i, (c, d) => { if (k === 'rho') d.density = x; if (k === 'sc') d.scale = x == null ? 1 : x; if (k === 'of') d.offset = x || 0; if (k === 'x') d.x = x == null ? null : x / 1e3; }); }
    if (k === 'mt') { s.mt = isNum(x) ? x : null; return; } if (k === 'mn') { s.mn = v; return; }
    if (k === 'w0' || k === 'w1') { const d = (get() || {}).d, w = (s.win || (d && d.window) || [null, null]).slice(); w[k === 'w0' ? 0 : 1] = isNum(x) ? x : null; if (isNum(w[0]) && isNum(w[1])) { if (w[0] < w[1]) { s.win = w; el.blur(); read(); } else el.classList.add('bad'); } return; }
    if (['is', 'u', 'tu', 'tare', 'rho'].includes(k)) N.fillIn(); N.update();
  });
  document.addEventListener('click', async e => {
    if (A.mode !== 'test' || A.node !== 'T9') return; const b = e.target.closest('button'), s = S(); if (!b) return; const id = b.id;
    if (id === 't9Run') read(); if (id === 't9Up') q('#t9UpIn').click();
    if (id === 't9Ex') { try { const d = await engine.run('testdata_example', {}); await open_(d.path, d.map); s.pamb = d.p_amb; s.throat = d.throat_d; s.files = null; N.after(); read(); } catch (er) { q('#t9Msg').textContent = er.message; } }
    if (b.dataset.tdmode) { s.mode = b.dataset.tdmode; N.update(); } if (id === 't9All') { s.lo = s.hi = null; read(); } if (id === 't9Find') { s.win = null; read(); }
    if (id === 't9Mark') { if (!isNum(s.mt) || !(s.mn || '').trim()) { q('#t9Msg').textContent = 'Enter the time and a name for the marker.'; return; } s.map.markers.push({ t: s.mt, name: s.mn.trim() }); s.mt = null; s.mn = ''; b.blur(); read(); }
    if (b.dataset.tdrm) { const [t, n] = JSON.parse(b.dataset.tdrm); s.map.markers = s.map.markers.filter(x => !(x.t === t && x.name === n)); b.blur(); read(); }
    if (id === 't9Save') { try { const r = await engine.run('testdata_maps', { save: s.map }); s.maps = r.maps; q('#t9Msg').textContent = 'Saved as ' + s.map.name + '.'; N.fillIn(); } catch (er) { q('#t9Msg').textContent = er.message; } }
    if (b.dataset.tdx) { const m = q('#t9XMsg'); m.textContent = 'Writing.'; try { const r = await engine.run('testdata_export', Object.assign({ format: b.dataset.tdx }, params())); if (r.base64) saveBlob(new Blob([Uint8Array.from(atob(r.base64), c => c.charCodeAt(0))], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), r.name); else saveText(r.text, r.name); m.textContent = r.name + ' written.'; } catch (er) { m.textContent = er.message; } }
    if (id === 't9Prof') { const d = (get() || {}).d; TM.select('T1'); C.pf.fromTestData(s.path, JSON.parse(JSON.stringify(s.map)), s.pamb, d.window).then(() => { const el = q('#sec-prof'); if (el) C.scrollToEl(el); }); }
    if (id === 't9Cmp' && s.pamb == null) q('#t9XMsg').textContent = 'Enter the ambient pressure first: the predicted thrust depends on it.'; else if (id === 't9Cmp') { const a = TM.af, d = (get() || {}).d; a.path = s.path; a.map = JSON.parse(JSON.stringify(s.map)); a.win = d.window; a.pamb = s.pamb; a.throat = s.throat; a.t = null; TM.select('T6'); setTimeout(() => TM.nodes.T6.go(), 60); }
  });
})(CAE);
