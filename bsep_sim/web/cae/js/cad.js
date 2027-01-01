// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Make > CAD parts. The printable parts built from the open design with PicoGK (server tasks cad_tree, cad_part and cad_surfaces, server/cad_tasks.py):
   the part list, build one or all with progress and cancel, the built mesh in 3-D with two cuts, its check rows, the STL, and the mesh folder. Each part is a line
   of the tree (CAE_STATE.DYN['9.6']). Its page says what the part is and where it sits, also when nothing can be built here.
   The WebGL helpers come from view3d.js (C.view3d.gl). */
(function (C) {
  const { q, qa, H, GL, A, cap, cv } = C;
  const S = C.cad = { voxel: '', sel: null, res: {}, key: null, queue: [], now: null, msg: '', view: null, cut: true, ang: 0, zc: 1, marks: true, over: false, fits: true };
  const TID = 'cad-tree', TASK = 'cad_part';
  const open = () => { const e = q('#sec-cad-list'), p = q('#sec-cad-part'); return !!((e && e.offsetParent) || (p && p.offsetParent)); };
  /* the parts of bsep_sim/cad/tree.py: name, group, label, default voxel in mm, how it is made, what it is, and what of the engine it covers */
  const PARTS = C.CAD_PARTS = [
    ['coupon_ring', 'simple', 'Channel coupon ring', 0.1, 'Printed', 'The channels at the injector end, 20 mm tall. A small test print of the chamber section, to try the printer before the engine.', 'coupon'],
    ['plate', 'simple', 'Flat plate', 0.1, 'Printed', 'A disc with a centre bore and a bolt circle, the blank of the flange.', 'flange'],
    ['chamber', 'engine', 'Chamber jacket', 0.2, 'Printed', 'Injector face to throat: liner, channels and outer wall, with the split of the channels where the design has one.', 'chamber'],
    ['nozzle', 'engine', 'Nozzle jacket', 0.2, 'Printed', 'Throat to exit plane: liner, channels and outer wall.', 'nozzle'],
    ['head_ring', 'engine', 'Head manifold', 0.2, 'Printed', 'The ring at the injector end that collects the coolant of every channel, with its bore through the flange.', 'head'],
    ['exit_ring', 'engine', 'Inlet manifold', 0.2, 'Printed', 'The ring at the nozzle end that feeds every channel, with the inclined threaded inlet.', 'exit'],
    ['flange', 'engine', 'Flange', 0.15, 'Printed', 'The chamber flange: disc, bore for the injector, bolt circle and the coolant outlet.', 'flange'],
    ['assembly', 'engine', 'Engine assembly', 0.25, 'Printed', 'Every printed body as one part, with the check of the build height and the fits.', 'all'],
    ['fittings', 'bought', 'Fittings', 0.1, 'Bought', 'The coolant fittings chosen under Fittings, screwed into their ports. A file of their own, placed as they sit on the engine assembly. Needs no CAD tool.', 'fit'],
    ['injector_face', 'injector', 'Injector face plate', 0.1, 'Machined', 'First design of the plate with the fuel swirl stages, fuel manifold, seal grooves and ports, drawn from the injector results.', 'inj'],
    ['injector_posts', 'injector', 'LOx post plate', 0.1, 'Machined', 'First design of the plate with the LOx posts, their swirl stages and the LOx manifold, drawn from the injector results.', 'inj']].map(p => ({ name: p[0], group: p[1], label: p[2], voxel_mm: p[3], how: p[4], what: p[5], at: p[6] }));
  const GROUPS = [['simple', 'Simple parts'], ['engine', 'Engine'], ['bought', 'Bought parts'], ['injector', 'Injector, first design']];
  const partNow = () => { const f = CAE_STATE.find(C.here()); return f && f.p && f.k.id === '9.6' ? f.p.id.slice(4) : null; };
  const prm = () => (S.voxel ? { voxel: +S.voxel } : {});
  const info = () => { const t = A.tk[TID]; return t && t.d && t.key === engine.key() + JSON.stringify(prm()) ? t.d : null; };
  const nodes = () => PARTS;
  const nodeOf = n => nodes().find(x => x.name === n) || null;
  const mb = b => (b >= 1e9 ? fmt(b / 1e9, 2) + ' GB' : b >= 1e5 ? fmt(b / 1e6, 1) + ' MB' : fmt(b / 1e3, 0) + ' kB');
  const stlSize = (r, k) => (r && r.bytes && r.bytes[k] != null ? mb(r.bytes[k]) : '');      // the size of a built file, shown before the download
  const big = n => { const f = cost(n); return f && !f.fits ? 'Needs about ' + fmt(f.memory_bytes / 1e9, 0) + ' GB of memory, and this machine has ' + fmt(f.machine_bytes / 1e9, 0) + ' GB. Choose a larger voxel, or build its parts one by one' : null; };
  const off = n => big(n) || (n.name === 'fittings' && !['inlet', 'outlet'].some(p => (engine.cfg.fittings || {})[p]) ? 'No fitting is chosen. Choose a size under Fittings first' : n.group === 'injector' && info() && info().injector_note ? info().injector_note : null);      // why this part cannot be built, or null

  /* results belong to one design and one resolution: anything else is dropped */
  const sync = () => {
    const k = engine.key() + JSON.stringify(prm()); if (S.key !== k) { S.key = k; S.res = {}; S.msg = S.now ? S.msg : ''; }
    const d = info(); if (d) { for (const n in d.held) if (!S.res[n]) S.res[n] = d.held[n]; if (!S.cache) S.cache = d.cache; } S.sel = partNow() || (nodeOf(S.sel) ? S.sel : 'chamber');
  };
  const ready = names => { const d = info(); return !!d && !d.problems.length && (d.toolchain.ok || names.every(n => n === 'fittings')); };
  /* why nothing can be built here, in one line, or '' */
  const why = n => { const t = A.tk[TID], d = info(); return !(engine.cfg.cooling || []).length ? 'The design has no cooling circuit' : t && t.err ? 'The CAD tool is not installed here' : !d ? 'Reading the CAD tool' : !d.toolchain.ok && !(n && n.name === 'fittings') ? 'The CAD tool is not installed here' : d.problems.length ? 'This design cannot be drawn' : ''; };

  /* ---------------- build queue: one part at a time, each result shown as it lands ---------------- */
  const run = async (names, again) => {
    if (S.now || !ready(names)) return; const key = engine.key(); S.queue = names.slice(); S.msg = '';
    while (S.queue.length) {
      const n = S.now = S.queue.shift(), lab = nodeOf(n) ? nodeOf(n).label : n; render(); C.renderTree();
      const job = C.jobStart('CAD: ' + lab, 'make', () => engine.cancel(TASK), TASK);
      try {
        const r = await engine.run(TASK, Object.assign({ part: n }, again ? { force: true } : {}, prm()));
        if (engine.key() === key) S.res[n] = r; S.cache = r.cache; C.jobEnd(job, 'Completed');
        C.log('CAD: ' + lab + (r.cached ? ' was already built' : ' built in ' + fmt(r.seconds, 0) + ' s') + (r.ok ? ', every check passes.' : r.checks.some(c => c.state === 'fail') ? ', a check fails.' : ', some checks could not be made.'), r.ok ? 'k' : 'w');
        if (engine.key() !== key && S.queue.length) { S.queue = []; S.msg = 'The design changed, so the remaining parts were not built.'; }
      } catch (e) {
        const stop = e && e.superseded; S.queue = []; S.msg = stop ? lab + ' was cancelled.' : lab + ' was not built. ' + e.message; S.bad = !stop; C.jobEnd(job, 'Aborted', stop ? '' : e.message); C.log('CAD: ' + S.msg, stop ? 'w' : 'e');
      }
      S.now = null;
    }
    render();
  };

  /* ---------------- page parts ---------------- */
  const top = () => {
    const t = A.tk[TID], d = info(); if (!(engine.cfg.cooling || []).length) return '<div class="banner">' + GL.need + '<span>The parts are cut around the cooling channels, and this design has no cooling circuit.</span></div>';
    if (t && t.err) return '<div class="banner bad">' + GL.need + '<span><b>The CAD tool is not installed here, so no part can be built.</b> ' + (/No module named '?([\w.]+)/.test(t.err) ? 'The Python package ' + H(/No module named '?([\w.]+)/.exec(t.err)[1]) + ' is missing. Install the CAD extra: pip install -e ".[cad]".' : H(t.err)) + ' The page of each part still shows what it is.</span></div>'; if (!d) return C.waitBox(GL.running + ' Reading the parts of this design', 'lines');
    const own = partNow() === 'fittings';      // drawn without the CAD tool
    let h = d.toolchain.ok || own ? '' : '<div class="banner bad">' + GL.need + '<span><b>The CAD tool is not installed here, so no part can be built.</b> The page of each part still shows what it is.</span></div>'; if (!own) h += d.toolchain.missing.map(m => '<div class="banner bad">' + GL.need + '<span><b>' + H(m.what) + ' is missing.</b> ' + H(m.fix) + '</span></div>').join('');
    if (d.problems.length) h += '<div class="banner bad">' + GL.need + '<span>The parts of this design cannot be drawn: ' + H(d.problems.join('; ')) + '.</span></div>';
    if (d.toolchain.note && d.toolchain.ok && !own) h += '<div class="banner">' + GL.need + '<span>' + H(d.toolchain.note) + '</span></div>';
    if (S.msg) h += '<div class="banner' + (S.bad ? ' bad' : '') + '">' + (S.bad ? GL.fail : GL.warn) + '<span>' + H(S.msg) + '</span></div>';
    return h;
  };
  const state = n => {
    const r = S.res[n.name], o = off(n); if (S.now === n.name) return GL.running + ' Building'; if (S.queue.includes(n.name)) return GL.idle + ' Waiting'; if (o) return '<span title="' + H(o) + '">' + GL.off + ' Not available</span>';
    if (!r) return GL.idle + (why(n) && info() ? ' Cannot be built here' : ' Not built'); const f = r.checks.filter(c => c.state === 'fail').length, u = r.checks.filter(c => c.state === 'not checked').length; return f ? GL.fail + ' ' + f + ' of ' + r.checks.length + ' fail' : u ? GL.warn + ' ' + u + ' of ' + r.checks.length + ' not checked' : GL.pass + ' Checks pass';
  };
  /* what a build at the chosen voxel size should cost, forecast in bsep_sim/cad/tree.py */
  const cost = n => ((info() || {}).forecast || {})[n.name];
  const expected = n => { const f = cost(n); return !f ? '' : !f.fits ? ' ' + big(n) + '.' : ' At ' + C.mmT(+S.voxel, 1) + ' voxels expect about ' + (f.seconds < 90 ? '1 min' : f.seconds < 5400 ? fmt(f.seconds / 60, 0) + ' min' : fmt(f.seconds / 3600, 1) + ' h') + ', a file of ' + (f.stl_bytes < 1e9 ? fmt(f.stl_bytes / 1e6, 0) + ' MB' : fmt(f.stl_bytes / 1e9, 1) + ' GB') + ' and ' + fmt(f.memory_bytes / 1e9, 1) + ' GB of memory.'; };
  const list = () => {
    const vx = [['', 'Default for each part'], ['0.1', C.mmT(0.1, 1) + ', final print'], ['0.3', C.mmT(0.3, 1)], ['0.4', C.mmT(0.4, 1) + ', quick look']];
    let h = '<div class="act"><label class="cad-vx">Voxel size <select id="cadVx"' + (S.now ? ' disabled' : '') + '>' + vx.map(v => '<option value="' + v[0] + '"' + (v[0] === S.voxel ? ' selected' : '') + '>' + v[1] + '</option>').join('') + '</select></label><span class="hint" style="padding:0">' + (S.voxel === '0.1' ? 'The finest surface, for the file you print. Each part below says how long it should take and how large its file gets' : 'A smaller voxel shows finer detail and takes longer') + '</span></div>';
    if (S.now) h += C.progBox(TASK, (nodeOf(S.now) || {}).label + (S.queue.length ? ', then ' + S.queue.length + ' more' : ''));
    h += '<div class="tm-scroll"><table class="dt cad-t"><thead><tr><th>Part</th><th>Made</th><th>What it is</th><th class="n">Voxel</th>' + '<th>State</th></tr></thead><tbody>';
    GROUPS.forEach(g => { h += '<tr class="grp"><td colspan="5">' + H(g[1]) + '</td></tr>'; PARTS.filter(n => n.group === g[0]).forEach(n => { h += '<tr class="pick" data-brgo="9.6/' + n.name + '" tabindex="0"><td><b>' + H(n.label) + '</b></td><td>' + n.how + '</td><td>' + H(n.what) + '</td><td class="n">' + C.mmT(S.voxel ? +S.voxel : n.voxel_mm, 2) + '</td><td class="cad-st">' + state(n) + (stlSize(S.res[n.name], 'stl') ? '<div class="hint" style="padding:0">STL ' + stlSize(S.res[n.name], 'stl') + '</div>' : '') + '</td></tr>'; }); });
    return C.branchShown && C.branchShown() ? h.replace(/<div class="tm-scroll">[^]*$/, '') : h + '</tbody></table></div>';      /* the branch page lists its parts itself */
  };
  /* where the part sits: the section of the engine with the part in colour. Rings, flange and injector are drawn as blocks, their true shape comes with the build */
  const place = (n, W) => {
    const m = C.model; if (!m || !m.S) return '<div class="empty">Calculating</div>'; const ink = cv('--ink'), ink2 = cv('--ink2'), hot = cv('--a-make') || '#b5651d', dim = '#d7dae0', out = m.cx.map((x, i) => m.cr[i] + m.wallAt(x) + m.hAt(x) + m.shellT), R0 = out[0], R1 = out[out.length - 1], ro = Math.max(...out) * 1.5, xa = m.xmin - 34, xb = m.xmax + 8, s = Math.min((W - 20) / (xb - xa), 190 / (2 * ro)), cy = ro * s + 6, X = x => (W - (xb - xa) * s) / 2 + (x - xa) * s, Y = r => cy - r * s;
    const at = n.at, on = k => (at === 'all' ? k !== 'inj' && k !== 'coupon' : at === k), box = (k, x0, x1, r0, r1, sq) => [1, -1].map(q_ => '<rect x="' + X(x0).toFixed(1) + '" y="' + Math.min(Y(q_ * r0), Y(q_ * r1)).toFixed(1) + '" width="' + ((x1 - x0) * s).toFixed(1) + '" height="' + (Math.abs(r1 - r0) * s).toFixed(1) + '" rx="' + (sq || 0) + '" fill="' + (on(k) ? hot : dim) + '" stroke="' + ink + '" stroke-width="' + (on(k) ? 1.1 : 0.6) + '"/>').join('');
    const jac = (k, a, b) => { const ix = m.cx.map((x, i) => i).filter(i => m.cx[i] >= a - 1e-6 && m.cx[i] <= b + 1e-6); return [1, -1].map(q_ => '<path d="M' + ix.map(i => X(m.cx[i]).toFixed(1) + ' ' + Y(q_ * m.cr[i]).toFixed(1)).concat(ix.slice().reverse().map(i => X(m.cx[i]).toFixed(1) + ' ' + Y(q_ * out[i]).toFixed(1))).join('L') + 'Z" fill="' + (on(k) ? hot : dim) + '" stroke="' + ink + '" stroke-width="' + (on(k) ? 1.1 : 0.6) + '"/>').join(''); };
    let g = box('inj', m.xmin - 30, m.xmin - 12, 0, R0 * 1.0) + jac('chamber', m.xmin, 0) + jac('nozzle', 0, m.xmax) + box('flange', m.xmin - 10, m.xmin, R0 * 0.88, R0 * 1.42) + box('head', m.xmin + 1, m.xmin + 13, R0, R0 * 1.22, 4) + box('exit', m.xmax - 13, m.xmax - 1, R1, R1 * 1.22, 4);
    if (at === 'fit') g += [['inlet', m.xmax - 32, R1 * 1.05], ['outlet', m.xmin + 14, R0 * 1.05]].filter(p => (engine.cfg.fittings || {})[p[0]]).map(p => '<rect x="' + X(p[1]).toFixed(1) + '" y="' + Y(p[2] + 12).toFixed(1) + '" width="' + (22 * s).toFixed(1) + '" height="' + (12 * s).toFixed(1) + '" fill="' + hot + '" stroke="' + ink + '" stroke-width="1.1"/>').join('');
    if (at === 'coupon') g += jac('coupon', m.xmin, m.xmin + 20);
    return '<svg width="' + W + '" height="' + Math.ceil(2 * cy) + '" viewBox="0 0 ' + W + ' ' + Math.ceil(2 * cy) + '" role="img" aria-label="' + H(n.label) + ' in the engine" style="display:block;max-width:100%">' + g + '<path d="M' + X(xa) + ' ' + cy + 'H' + X(xb) + '" stroke="' + ink2 + '" stroke-width=".7" stroke-dasharray="14 3 2 3"/></svg>';
  };
  const about = W => {
    const n = nodeOf(S.sel), m = C.model, t = engine.s.t1, c = (engine.cfg.cooling || [])[0]; if (!n) return ''; const L = v => kd('Lmm', v * 1e-3, U.l === 'in' ? 2 : 1), row = (a, b, u) => '<div class="ro"><span>' + a + '</span><b>' + b + '</b><u>' + (u || '') + '</u></div>', span = { chamber: [m && m.xmin, 0], nozzle: [0, m && m.xmax], coupon: [m && m.xmin, m && m.xmin + 20] }[n.at];
    let f = row('Made', n.how) + (n.how === 'Printed' ? row('Material', H(C.matName(engine.cfg.liner) || 'none')) : row('Material', 'not set in the design')); if (m && span) { const i = m.cx.map((x, j) => j).filter(j => m.cx[j] >= span[0] - 1e-6 && m.cx[j] <= span[1] + 1e-6), od = 2 * Math.max(...i.map(j => m.cr[j] + m.wallAt(m.cx[j]) + m.hAt(m.cx[j]) + m.shellT)), id = 2 * Math.min(...i.map(j => m.cr[j])); f += row('Length', L(span[1] - span[0]), ku('Lmm')) + row('Largest outside diameter', L(od), ku('Lmm')) + row('Smallest bore', L(id), ku('Lmm')); }
    if (c && ['chamber', 'nozzle', 'coupon', 'head', 'exit', 'all'].includes(n.at) && t && t.circuits && t.circuits[0]) { const p = t.circuits[0].printability; f += row('Channels', p.min_channels === p.max_channels ? p.max_channels : p.min_channels + ' to ' + p.max_channels) + row('Largest overhang', fmt(90 - p.min_roof_deg, 0), '° from vertical'); }
    if (n.at === 'inj') f += row('Elements', ((engine.cfg.injector || {}).n_elements) || 'none');
    return '<div class="hint" style="font-size:12.5px;color:var(--ink)">' + H(n.what) + '</div>' + place(n, W) + '<div class="hint">In colour: this part. ' + (['head', 'exit', 'flange', 'inj', 'all', 'fit'].includes(n.at) ? 'Rings, flange, injector and fittings are blocks here, their true shape comes with the build.' : '') + '</div>' + f + (off(n) ? '<div class="banner">' + GL.need + '<span>' + H(off(n)) + '</span></div>' : '');
  };
  const val = v => (v === true ? 'Yes' : v === false ? 'No' : v == null ? '' : typeof v === 'number' ? String(+v.toFixed(3)) : H(v));
  const checks = () => {
    const n = nodeOf(S.sel), r = S.res[S.sel]; if (!n) return ''; if (off(n)) return '<div class="empty">' + H(off(n)) + '</div>'; if (!r) return '<div class="empty">NOT CHECKED. ' + (why(n) ? H(why(n)) + ', so there is no mesh to measure.' : 'Build the part to check it.') + '</div>';
    return '<table class="q cad-c"><tr class="gh"><th>Check</th><th>Value</th><th>Limit</th><th></th></tr>' + r.checks.map(c => '<tr class="' + (c.ok ? '' : 'bad') + '"><td class="sy">' + C.wk('cad-parts', H(c.name[0].toUpperCase() + c.name.slice(1))) + '<div class="hint">' + H(c.note || '') + '</div></td><td class="v"><b>' + val(c.value) + '</b></td><td class="v">' + val(c.limit) + '</td><td class="cad-st">' + (c.state === 'not checked' ? GL.warn + ' Not checked' : !c.ok ? GL.fail + ' Fail' : c.limit == null ? GL.idle + ' For information' : GL.pass + ' Pass') + '</td></tr>').join('') + '</table>';
  };
  const facts = () => {
    const r = S.res[S.sel]; if (!r) return ''; const b = r.bbox, d = [0, 1, 2].map(i => kd('Lmm', (b[1][i] - b[0][i]) * 1e-3, U.l === 'in' ? 2 : 1));
    return '<div class="ro"><span>Size, x by y by z</span><b>' + d.join(' x ') + '</b><u>' + ku('Lmm') + '</u></div><div class="ro"><span>Metal volume</span><b>' + fmt(r.volume_mm3 / 1000, 2) + '</b><u>cm³</u></div><div class="ro"><span>Voxel size</span><b>' + kd('Lmm', r.voxel_mm * 1e-3, 3) + '</b><u>' + ku('Lmm') + '</u></div>'
      + '<div class="act"><a class="bt sm" href="' + H(r.urls.stl) + '" download>Download STL, ' + stlSize(r, 'stl') + '</a>' + (r.urls.fittings ? '<a class="bt sm" href="' + H(r.urls.fittings) + '" download>Fittings STL, same place, ' + stlSize(r, 'fittings') + '</a>' : '') + '<a class="bt sm" href="' + H(r.urls.result) + '" download>Checks JSON</a><a class="bt sm" href="' + H(r.urls.params) + '" download>Parameters JSON</a></div>';
  };
  const store = () => {
    const c = S.cache; if (!c) return ''; return '<div class="ro"><span>Folder</span><b class="cad-p">' + H(c.folder) + '</b></div><div class="ro"><span>Built meshes</span><b>' + c.builds + '</b><u>builds</u></div><div class="ro"><span>Size on disk</span><b>' + mb(c.bytes) + '</b></div><div class="ro"><span>Limit</span><b>' + mb(c.limit_bytes) + '</b></div>'
      + (c.other_bytes ? '<div class="ro"><span>Other files there, never removed</span><b>' + mb(c.other_bytes) + '</b></div>' : '') + '<div class="hint">Over the limit, the builds used longest ago are removed after each build. ' + H(c.setting) + ' sets the limit in GB and BSEP_CAD_OUT sets the folder. Both are read when the app starts.</div>';
  };
  const render = () => {
    sync(); if (C.PLATE) C.PLATE.render(); ['#sec-cad-part', '#sec-cad-view', '#sec-cad-checks'].forEach(x => { const e = q(x); if (e) e.hidden = !partNow(); }); if (!open()) return;      /* the cards of one part stay off the page of the whole stage */ if (!A.tk[TID] || A.tk[TID].key !== engine.key() + JSON.stringify(prm())) load(); const set = (id, h) => { const e = q(id); if (e && e._h !== h) { e._h = h; C.keepFocus(e, () => { e.innerHTML = h; }); } }, part = partNow(), h = q('#cadAbout');
    set(part ? '#cadTop2' : '#cadTop', part && why(nodeOf(S.sel)) && !S.msg ? '<div class="banner">' + GL.need + '<span>' + H(why(nodeOf(S.sel))) + ', so this part is not built. <a class="wk" tabindex="0" role="link" data-brgo="9.6">See what is missing</a></span></div>' : top()); if (!part) { set('#cadList', list()); set('#cadStore', store()); return; }
    set('#cadName', nodeOf(S.sel).label); set('#cadAbout', about(Math.max(280, Math.min(760, (h && h.clientWidth) || 600)))); set('#cadRun', S.now ? C.progBox(TASK, (nodeOf(S.now) || {}).label) : ''); set('#cadFacts', facts()); set('#cadChecks', checks()); { const r = S.res[S.sel]; q('#cadView').hidden = q('#cadTools').hidden = !r; set('#cadNone', r ? '' : '<div class="empty">No mesh. ' + (why(nodeOf(S.sel)) ? H(why(nodeOf(S.sel))) + '.' : 'Build the part to see it in 3-D.') + '</div>'); if (r) show(); } C.renderTree();
  };

  /* ---------------- mesh viewer ---------------- */
  const VS = 'attribute vec3 aP;attribute vec3 aN;uniform mat4 uMVP;varying vec3 vN;varying vec3 vP;void main(){vN=aN;vP=aP;gl_Position=uMVP*vec4(aP,1.0);}';
  /* the mesh is closed, so where a cut opens it the back faces are the inside of the metal: they are drawn in one flat colour and read as the cut face */
  const FS = 'precision highp float;varying vec3 vN;varying vec3 vP;uniform vec3 uCol;uniform vec3 uCut;uniform vec3 uEye;uniform vec3 uUp;uniform vec3 uRight;uniform vec2 uAx;uniform float uOn;uniform float uZ;uniform float uOv;uniform float uBed;uniform float uHot;'
    + 'void main(){if(uOn>0.5&&dot(vP.xy,uAx)>0.0)discard;if(vP.z>uZ)discard;if(!gl_FrontFacing){gl_FragColor=vec4(uCut,1.0);return;}'
    + 'vec3 n=normalize(vN),c=uCol;if(uOv>0.5&&n.z<-0.02&&vP.z>uBed){float t=clamp((90.0-degrees(acos(clamp(-n.z,-1.0,1.0))))/45.0,0.0,1.0);c=t<0.5?mix(vec3(0.20,0.42,0.78),vec3(0.95,0.80,0.25),t*2.0):mix(vec3(0.95,0.80,0.25),vec3(0.80,0.12,0.10),t*2.0-1.0);}if(dot(n,uEye)<0.0)n=-n;vec3 k=normalize(uEye+0.55*uUp-0.5*uRight);float d=max(dot(n,k),0.0),s=pow(max(dot(n,normalize(k+uEye)),0.0),40.0);gl_FragColor=vec4(c*(0.34+0.72*d)+0.14*s,1.0);if(uHot>0.0&&vP.z>uZ-uHot)gl_FragColor=vec4(mix(vec3(1.0,0.42,0.05),vec3(1.0,0.93,0.62),clamp((vP.z-uZ)/uHot+1.0,0.0,1.0)),1.0);}';
  const hexRGB = h => { const m = /^#([0-9a-f]{6})$/i.exec(h); return m ? [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16) / 255) : null; };
  class Mesh {
    constructor(host, name, prog) {
      const G = C.view3d.gl; this.G = G; this.host = host; this.cam = { yaw: -0.7, pitch: 0.32, z: 1, px: 0, py: 0 };
      host.innerHTML = '<canvas class="cad-cv" tabindex="0" aria-label="' + (name || 'Built part') + ' in 3-D. Drag to turn, shift and drag to move, click and scroll to zoom."></canvas><div class="cad-mk"></div><div class="cad-msg"></div>';
      this.cv = q('canvas', host); this.mk = q('.cad-mk', host); this.gl = G.makeGL(this.cv); if (!this.gl) { this.say('WebGL is not available in this browser, so the 3-D view cannot start.'); return; }
      this.P = G.program(this.gl, ...(prog || [VS, FS, ['aP', 'aN']])); let last = null; const c = this.cv, cm = this.cam;
      c.addEventListener('pointerdown', e => { last = [e.clientX, e.clientY, e.shiftKey || e.button === 1 || e.button === 2]; c.setPointerCapture(e.pointerId); });
      c.addEventListener('pointermove', e => { if (!last) return; const dx = e.clientX - last[0], dy = e.clientY - last[1]; last[0] = e.clientX; last[1] = e.clientY; if (last[2]) { const k = 2 * this.half() / c.clientHeight; cm.px -= dx * k; cm.py += dy * k; } else { cm.yaw -= dx * 0.008; cm.pitch = Math.max(-1.55, Math.min(1.55, cm.pitch + dy * 0.008)); } this.draw(); });
      ['pointerup', 'pointercancel'].forEach(n => c.addEventListener(n, () => { last = null; })); c.addEventListener('contextmenu', e => e.preventDefault());
      c.addEventListener('wheel', e => { if (!C.wheelZooms(c, e)) return; e.preventDefault(); cm.z = Math.max(0.3, Math.min(60, cm.z * Math.exp(-e.deltaY * 0.0015))); this.draw(); }, { passive: false }); c.addEventListener('dblclick', () => this.fit());
      c.addEventListener('keydown', e => { const k = { ArrowLeft: ['yaw', 0.1], ArrowRight: ['yaw', -0.1], ArrowUp: ['pitch', 0.1], ArrowDown: ['pitch', -0.1] }[e.key]; if (k) { e.preventDefault(); cm[k[0]] = k[0] === 'pitch' ? Math.max(-1.55, Math.min(1.55, cm.pitch + k[1])) : cm.yaw + k[1]; this.draw(); } else if (e.key === '+' || e.key === '-') { cm.z *= e.key === '+' ? 1.2 : 1 / 1.2; this.draw(); } });
      this.ro = new ResizeObserver(() => this.draw()); this.ro.observe(host);
    }
    say(t) { q('.cad-msg', this.host).textContent = t; }
    half() { return (this.R || 1) * 1.05 / this.cam.z; }
    fit() { Object.assign(this.cam, { z: 1, px: 0, py: 0 }); this.draw(); }
    look(n) { const v = { iso: [-0.7, 0.32], side: [-Math.PI / 2, 0], top: [-Math.PI / 2, 1.55], below: [-Math.PI / 2, -1.55] }[n]; [this.cam.yaw, this.cam.pitch] = v; this.fit(); }
    end() { this.free(); if (this.ro) this.ro.disconnect(); const x = this.gl && this.gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); }
    free() { const gl = this.gl; for (const k of ['b', 'x']) if (gl && this[k]) { Object.values(this[k]).filter(x => x instanceof WebGLBuffer).forEach(x => this.G.delBuf(gl, x)); this[k] = null; } this.url = null; }
    /* one viewport mesh file (cad/preview.py) from the server: its buffers, number of triangles and box */
    async read(url) {
      const r = await fetch(url); if (!r.ok) throw new Error((await r.json()).error.message); const a = await r.arrayBuffer(), [nv, nt] = new Uint32Array(a, 8, 2), gl = this.gl, B = (t, d) => this.G.buf(gl, t, d), P = new Float32Array(a, 16, nv * 3), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
      for (let i = 0; i < P.length; i++) { const k = i % 3; if (P[i] < lo[k]) lo[k] = P[i]; if (P[i] > hi[k]) hi[k] = P[i]; }
      const on = 16 + 12 * nv; return { p: B(gl.ARRAY_BUFFER, P), n: B(gl.ARRAY_BUFFER, new Int16Array(a, on, nv * 3)), i: B(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(a, on + 6 * nv + (nv % 2 ? 2 : 0), nt * 3)), nt, lo, hi };
    }
    async load(url, res) {
      if (!this.gl || this.url === url) { this.res = res; return this.draw(); } this.free(); this.url = url; this.res = res; this.draw(); if (!url) return this.say(res ? 'No viewport mesh was written for this build' : why() || 'Not built'); this.say('Loading the mesh');
      try {
        const more = res && res.urls && res.urls.fittings_preview, got = await Promise.all([url, more].filter(Boolean).map(u => this.read(u)));
        if (this.url !== url) { got.forEach(m => ['p', 'n', 'i'].forEach(j => this.G.delBuf(this.gl, m[j]))); return; }
        this.b = got[0]; this.x = got[1] || null; const lo = got.reduce((a, m) => a.map((v, i) => Math.min(v, m.lo[i])), [1e9, 1e9, 1e9]), hi = got.reduce((a, m) => a.map((v, i) => Math.max(v, m.hi[i])), [-1e9, -1e9, -1e9]);
        this.lo = lo; this.hi = hi; this.c = lo.map((v, i) => (v + hi[i]) / 2); this.R = Math.hypot(...lo.map((v, i) => hi[i] - v)) / 2; this.say(''); this.fit();
      } catch (e) { if (this.url === url) { this.url = null; this.say(e.message); } }
    }
    /* clears the canvas and gives the camera, or null with nothing to draw */
    begin() {
      const gl = this.gl; if (!gl || !this.cv.isConnected) return null; const W = this.host.clientWidth, Hh = this.host.clientHeight, dpr = Math.min(2, window.devicePixelRatio || 1); if (!W || !Hh) return null;
      if (this.cv.width !== Math.round(W * dpr) || this.cv.height !== Math.round(Hh * dpr)) { this.cv.width = Math.round(W * dpr); this.cv.height = Math.round(Hh * dpr); }
      gl.viewport(0, 0, this.cv.width, this.cv.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); this.mk.innerHTML = ''; if (!this.b) return null;
      const { yaw, pitch, px, py } = this.cam, cp = Math.cos(pitch), eye = [cp * Math.cos(yaw), cp * Math.sin(yaw), Math.sin(pitch)], right = [-Math.sin(yaw), Math.cos(yaw), 0], up = [eye[1] * right[2] - eye[2] * right[1], eye[2] * right[0] - eye[0] * right[2], eye[0] * right[1] - eye[1] * right[0]];
      const t = this.c.map((v, i) => v + right[i] * px + up[i] * py), D = 4 * this.R, h = this.half(), M = this.G.mul(this.G.ortho(h * W / Hh, h, 0.01 * this.R, 8 * this.R), this.G.lookAt(t.map((v, i) => v + eye[i] * D), t, up)), u = this.P.u;
      gl.useProgram(this.P.p); gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.uniformMatrix4fv(u.uMVP, false, M); gl.uniform3fv(u.uEye, eye); gl.uniform3fv(u.uUp, up); gl.uniform3fv(u.uRight, right);
      return { gl, M, u, W, Hh };
    }
    draw() {
      const v3 = this.begin(); if (!v3) return; const { gl, M, u, W, Hh } = v3; gl.uniform3fv(u.uCol, hexRGB(cv('--mat')) || [0.7, 0.73, 0.78]); gl.uniform3fv(u.uCut, hexRGB(cv('--a-make')) || [0.75, 0.42, 0.2]);
      const a = S.ang * Math.PI / 180, ax = [Math.cos(a), Math.sin(a)], z = S.zc >= 1 ? 1e9 : this.lo[2] + S.zc * (this.hi[2] - this.lo[2]); gl.uniform2fv(u.uAx, ax); gl.uniform1f(u.uOn, S.cut && !own() ? 1 : 0); gl.uniform1f(u.uZ, own() ? 1e9 : z); gl.uniform1f(u.uOv, S.over && !own() ? 1 : 0); gl.uniform1f(u.uBed, this.lo[2] + 0.3);
      for (const m of [this.b, S.fits && this.x]) {      /* the fittings on an assembly are drawn in steel and without overhang colours, as they are not printed */
        if (!m) continue; if (m === this.x) { gl.uniform3fv(u.uCol, [0.42, 0.47, 0.55]); gl.uniform1f(u.uOv, 0); }
        gl.bindBuffer(gl.ARRAY_BUFFER, m.p); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0); gl.bindBuffer(gl.ARRAY_BUFFER, m.n); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.SHORT, true, 0, 0);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, m.i); gl.drawElements(gl.TRIANGLES, m.nt * 3, gl.UNSIGNED_INT, 0);
      }
      if (S.marks) ((this.res && this.res.overhang && this.res.overhang.patches) || []).forEach(p => { const v = p.at_xyz; if ((S.cut && v[0] * ax[0] + v[1] * ax[1] > 0.5) || v[2] > z) return; const e = document.createElement('i'), X = M[0] * v[0] + M[4] * v[1] + M[8] * v[2] + M[12], Y = M[1] * v[0] + M[5] * v[1] + M[9] * v[2] + M[13]; e.style.left = (X + 1) * W / 2 + 'px'; e.style.top = (1 - Y) * Hh / 2 + 'px'; e.title = 'Overhang patch, ' + fmt(p.area_mm2, 1) + ' mm² at ' + fmt(90 - p.min_angle_deg, 0) + '° from vertical'; this.mk.appendChild(e); });
    }
  }
  const own = () => S.sel === 'fittings';                           // bought parts beside the axis: nothing to cut open and no overhang to show
  C.CadMesh = Mesh;                                                 // the 3-D sector (sector_view.js) builds on it
  const show = () => {
    const h = q('#cadView'); if (!h) return; if (!S.view || S.view.host !== h) { if (S.view) S.view.end(); S.view = new Mesh(h); }
    document.querySelectorAll('#cadTools > :not(button)').forEach(e => { e.hidden = own(); });
    const r = S.res[S.sel], fl = q('#cadFitL'); if (fl) fl.hidden = !(r && r.urls && r.urls.fittings_preview); S.view.load(r && r.urls ? r.urls.preview : null, r);
    const o = q('#cadZo'), v = S.view; if (o) o.textContent = S.zc >= 1 || !v.b ? 'Off' : C.mmT(v.lo[2] + S.zc * (v.hi[2] - v.lo[2]), 1); const ao = q('#cadAo'); if (ao) ao.textContent = S.ang + '°';
  };

  const load = () => { if ((engine.cfg.cooling || []).length) C.task(TID, 'cad_tree', prm(), { run: true, label: 'CAD parts list', stage: 'make', done: render }); };
  const b_ = (k, t) => '<button class="bt sm" data-cadv="' + k + '">' + t + '</button>';
  const ready1 = n => why(nodeOf(n)) || off(nodeOf(n)) || '';
  C.CADP = {
    render,
    /* one part for another page (st_plate.js): its result or null, whether it is being built, and why it cannot be */
    part: n => { sync(); return { res: S.res[n] || null, busy: S.now === n || S.queue.includes(n), why: ready1(n) || (S.now && S.now !== n ? 'Another part is being built' : '') }; },
    build: n => { S.bad = false; const again = !!S.res[n]; delete S.res[n]; run([n], again); },
    ask: () => { if (!A.tk[TID] || A.tk[TID].key !== engine.key() + JSON.stringify(prm())) load(); },
    html: () => C.card('sec-cad-list', 'cad-parts', 'CAD tool', 'solid parts of the open design, built with PicoGK', '<div id="cadTop"></div><div id="cadList"></div>') + C.card('sec-cad-store', 'cad-parts', 'Mesh folder', '', '<div id="cadStore"></div>')
      + C.card('sec-cad-part', 'cad-parts', '<span id="cadName"></span>', '', '<div id="cadTop2"></div><div id="cadRun"></div><div id="cadAbout"></div>')
      + C.card('sec-cad-view', 'cad-parts', 'Built part', 'print direction up', '<div id="cadNone"></div><div id="cadView" class="cad-v" hidden></div><div class="act" id="cadTools" hidden>' + b_('iso', 'Iso') + b_('side', 'Side') + b_('top', 'Top') + b_('below', 'Below') + '<label><input type="checkbox" id="cadCut"' + (S.cut ? ' checked' : '') + '> Cut through the axis</label><input type="range" id="cadAng" aria-label="Cut angle" min="0" max="355" step="5" value="' + S.ang + '"><b id="cadAo"></b><label>Cut at height <input type="range" id="cadZ" min="0.01" max="1" step="0.01" value="' + S.zc + '"></label><b id="cadZo"></b><label><input type="checkbox" id="cadMk"' + (S.marks ? ' checked' : '') + '> Overhang patches</label><label title="Down-facing surfaces by overhang from vertical: 0° is blue, 45° and more is red"><input type="checkbox" id="cadOv"' + (S.over ? ' checked' : '') + '> Overhang colours, 0° blue to 45° red, from vertical</label><label id="cadFitL" hidden><input type="checkbox" id="cadFit"' + (S.fits ? ' checked' : '') + '> Fittings in place</label></div><div id="cadFacts"></div>')
      + C.card('sec-cad-checks', 'cad-parts', 'Checks of the built part', 'measured on the full mesh unless the row says otherwise', '<div id="cadChecks"></div>')
  };
  /* ---- the branch and one line for each part ---- */
  CAE_STATE.DYN['9.6'] = () => PARTS.map(p => ({ id: '9.6/' + p.name, label: p.label }));
  const word = n => { sync(); const r = S.res[n.name]; if (S.now === n.name) return ['running', 'Building']; if (S.queue.includes(n.name)) return ['idle', 'Waiting']; if (!r) return null; const f = r.checks.filter(c => c.state === 'fail').length, u = r.checks.filter(c => c.state === 'not checked').length; return f ? ['fail', f + ' of ' + r.checks.length + ' checks fail'] : u ? ['warn', u + ' of ' + r.checks.length + ' NOT CHECKED'] : ['pass', 'Checks pass']; };
  const built = () => { sync(); return PARTS.filter(p => S.res[p.name]).length; }, canAll = () => PARTS.filter(n => !off(n)).map(n => n.name);
  C.branch('9.6', { act: { label: 'Build every part', doing: 'Building', run: () => { S.bad = false; run(canAll()); }, busy: () => !!S.now, off: () => why() }, key: () => built() + ' of ' + PARTS.length + ' built', st: () => { const l = PARTS.map(p => word(p)), n = built(); return l.some(x => x && ['fail', 'running'].includes(x[0])) ? null : !n ? ['idle', ''] : PARTS.some(p => !S.res[p.name] && !(p.name === 'fittings' && off(p))) ? ['warn', (PARTS.length - n) + ' of ' + PARTS.length + ' parts not built, so NOT CHECKED'] : null; } });
  C.branchLine['9.6'] = id => { const n = nodeOf(id.slice(4)); return n ? { about: () => n.how + '. ' + n.what + expected(n), key: () => (S.res[n.name] ? 'built' + (stlSize(S.res[n.name], 'stl') ? ', STL ' + stlSize(S.res[n.name], 'stl') : '') : why(n) && info() || why(n) === 'The CAD tool is not installed here' || big(n) ? 'cannot build' : 'not built'), st: () => word(n) || ['idle', ''], act: { label: S.res[n.name] ? 'Build it again' : 'Build this part', doing: 'Building', run: () => C.CADP.build(n.name), busy: () => S.now === n.name, off: () => why(n) || off(n) || (S.now ? 'Another part is being built' : '') } } : null; };
  engine.on('tier1', () => { if (open()) render(); });

  document.addEventListener('click', e => {
    const v = e.target.closest('[data-cadv]'); if (v && S.view) S.view.look(v.dataset.cadv);
  });
  document.addEventListener('change', e => { if (e.target.id === 'cadVx') { S.voxel = e.target.value; load(); render(); } });
  document.addEventListener('input', e => { const i = e.target.id; if (i === 'cadCut') S.cut = e.target.checked; else if (i === 'cadAng') S.ang = +e.target.value; else if (i === 'cadZ') S.zc = +e.target.value; else if (i === 'cadMk') S.marks = e.target.checked; else if (i === 'cadOv') S.over = e.target.checked; else if (i === 'cadFit') S.fits = e.target.checked; else return; show(); });
})(CAE);
