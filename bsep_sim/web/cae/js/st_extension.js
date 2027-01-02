// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 11 Nozzle extension, optional and off by default. A bolt-on extension of the frozen nozzle with its own wall material, cooling, exit ring and
   bolted flange. Runs the 'nozzle' task in extend mode. The inputs are kept per design in localStorage. The state function reads C.extState. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, cv, rTable, card, skeleton, emptyMsg } = C, ST = C.STAGE, SS = C.STATE, mx = C.mx;
  const START = {
    on: false, pc: null, of: null, target: 'eps', val: 15, shape: 'conical', alpha: '', thetaE: 10, material: 'IN718', thick: 1.5, cooling: 'radiation', emis: '', burn: 5, ring: 'no',
    fsStrength: 1, fsBuckling: 1, fsJoint: 1, flange: 'no', nBolts: 12, boltAngles: '', boltOffsetX: '', boltOffsetY: '', boltArea: 14.2, boltProof: 580, boltUts: 800, preload: 150, sealLoad: 2, sealD: '', boltD: '', outerD: '', flangeT: 6, TFlange: '', TBolt: '', TSeal: ''
  };
  const X = A.ext = { name: null, v: Object.assign({}, START), ran: null };
  const name = () => (engine.cfg && engine.cfg.name) || '';
  const load = () => {
    if (X.name === name()) return X.v;
    X.name = name(); X.v = Object.assign({}, START);
    try { Object.assign(X.v, JSON.parse(ls.get('CaeExt:' + X.name, '{}'))); } catch (e) { }
    const o = engine.cfg.operating || {}; if (X.v.pc == null) { X.v.pc = o.pc; X.v.of = o.of; }
    return X.v;
  };
  const save = () => ls.set('CaeExt:' + X.name, JSON.stringify(X.v));

  /* ---- inputs: [key, label, unit, test for showing it, options or flags] ---- */
  const isBolted = v => v.flange === 'yes';
  const ROWS = [
    ['Fire'],
    ['pc', SY.pc, 'P'], ['of', SY.of, ''],
    ['Shape'],
    ['target', 'Extend to', '', null, [['eps', 'an area ratio'], ['pe', 'an exit pressure'], ['length', 'a length']]],
    ['val', v => ({ eps: SY.eps, pe: C.sub('p', 'e'), length: 'Added length' }[v.target]), v => ({ eps: '', pe: 'bar(abs)', length: 'mm' }[v.target])],
    ['shape', 'Contour', '', null, [['conical', 'Cone'], ['parabola', 'Continue the bell'], ['bell', 'New bell']]],
    ['alpha', 'Cone half-angle', '°', v => v.shape === 'conical', { ph: 'tangent' }], ['thetaE', 'Exit angle', '°', v => v.shape === 'bell'],
    ['Wall'],
    ['material', 'Material', '', null, () => (X.mats || []).map(m => [m.name, m.name])], ['thick', 'Thickness', 'mm'],
    ['cooling', 'Cooling', '', null, [['radiation', 'Radiation'], ['heat_sink', 'Heat sink'], ['regen', 'Jacket continued']]],
    ['emis', 'Emissivity', '', v => v.cooling === 'radiation', { need: v => !heldEmis(v), ph: v => (heldEmis(v) ? 'held data' : 'required') }], ['burn', 'Burn time', 's', v => v.cooling === 'heat_sink'],
    ['ring', 'Exit held round by a ring', '', null, [['no', 'No'], ['yes', 'Yes']]],
    ['Required factors'],
    ['fsStrength', 'Strength', ''], ['fsBuckling', 'Buckling', ''], ['fsJoint', 'Joint separation', '', isBolted],
    ['Flange'],
    ['flange', 'Bolted flange', '', null, [['no', 'Not checked'], ['yes', 'Check it']]],
    ['nBolts', 'Bolts', '', v => isBolted(v) && !String(v.boltAngles || '').trim()], ['boltAngles', 'Bolt angles, degrees', '', isBolted, { ph: 'evenly spaced', need: v => { const a = angles(v); return !!a && !anglesOk(a); } }], ['boltArea', 'Bolt stress area', 'mm²', isBolted], ['boltProof', 'Bolt proof strength', 'MPa', isBolted], ['boltUts', 'Bolt tensile strength', 'MPa', isBolted],
    ['preload', 'Bolt preload', 'MPa', isBolted, { ph: 'not given' }], ['sealD', 'Seal diameter', 'mm', isBolted, { need: () => true }], ['boltD', 'Bolt circle', 'mm', isBolted, { need: () => true }], ['outerD', 'Outer diameter', 'mm', isBolted, { need: () => true }], ['boltOffsetX', 'Bolt circle offset x', 'mm', isBolted, { ph: '0' }], ['boltOffsetY', 'Bolt circle offset y', 'mm', isBolted, { ph: '0' }],
    ['flangeT', 'Ring thickness', 'mm', isBolted], ['sealLoad', 'Seal seating force', 'kN', isBolted, { ph: 'not given' }], ['TSeal', 'Seal limit', 'T', isBolted, { ph: 'not given' }],
    ['TFlange', 'Flange temperature', 'T', isBolted, { ph: 'as the wall' }], ['TBolt', 'Bolt temperature', 'T', isBolted, { ph: 'as the flange' }]
  ];
  const TEXT = new Set(['preload', 'sealLoad', 'alpha', 'emis', 'sealD', 'boltD', 'outerD', 'boltAngles', 'boltOffsetX', 'boltOffsetY', 'TSeal', 'TFlange', 'TBolt']);       // may be blank
  /* typed bolt angles: null = blank, NaN inside or under 3 = not usable */
  const angles = v => { const t = String(v.boltAngles || '').trim(); return t ? t.split(',').map(x => (x.trim() === '' ? NaN : Number(x))) : null; }, anglesOk = a => a.length >= 3 && a.every(Number.isFinite);
  const boltSVG = (v, pb) => {
    const R = +v.boltD / 2, ox = +v.boltOffsetX || 0, oy = +v.boltOffsetY || 0, typed = angles(v), n = Math.floor(+v.nBolts);
    if (!(R > 0) || (typed ? !anglesOk(typed) : !(n >= 2))) return '';
    const a = typed || Array.from({ length: n }, (_, i) => 360 * i / n), W = 260, sc = 100 / (R + Math.max(Math.abs(ox), Math.abs(oy))), cx = W / 2 + ox * sc, cy = W / 2 - oy * sc, top = pb ? Math.max(...pb.load) : 0;
    const line = (x1, y1, x2, y2) => '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="' + cv('--axis') + '"/>';
    return mx.svg(W, W, '<circle cx="' + cx + '" cy="' + cy + '" r="' + R * sc + '" fill="none" stroke="' + cv('--axis') + '" stroke-dasharray="3 3"/>' + line(W / 2 - 6, W / 2, W / 2 + 6, W / 2) + line(W / 2, W / 2 - 6, W / 2, W / 2 + 6)
      + a.map((d, i) => { const x = cx + R * sc * Math.cos(d * Math.PI / 180), y = cy - R * sc * Math.sin(d * Math.PI / 180), hot = top > 0 && pb.load[i] === top; return '<circle cx="' + x + '" cy="' + y + '" r="' + (hot ? 5 : 3.5) + '" fill="' + cv(hot ? '--crit' : '--s1') + '"/>' + (pb ? '<text x="' + x + '" y="' + (y - 8) + '" text-anchor="middle" class="tick">' + kd('F', pb.load[i], 0) + '</text>' : ''); }).join('')
      + '<text x="4" y="14" class="tick">' + (pb ? 'Last run, load in ' + ku('F') : 'Preview') + '</text>');
  };
  const mat = v => (X.mats || []).find(m => m.name === v.material) || {};
  const heldEmis = v => !!mat(v).emissivity;
  /* the held emissivity of a material in words, with its source */
  const emisText = m => { const e = m.emissivity, at = i => fmt(e.v[i], 2) + ' at ' + kd('T', e.T[i], 0) + ' ' + ku('T'), n = e.T.length - 1; return at(0) + (n ? ' to ' + at(n) : '') + ', ' + e.source.replace(/; /g, ', '); };
  const call = (f, v) => (typeof f === 'function' ? f(v) : f);
  const KU = { P: () => ku('P') + '(abs)', T: () => ku('T') };
  const shown = v => ROWS.filter(r => r.length > 1 && (!r[3] || r[3](v)));
  /* the task works on frozen hardware with a cooling jacket: an engine without one has the reason here in place of a result */
  const dry = () => (engine.cfg && !(engine.cfg.cooling || []).length ? 'NOT CHECKED: an extension is worked out on a chamber with a cooling jacket, and this engine has none' : '');
  const missing = v => shown(v).filter(r => r[4] && r[4].need && r[4].need(v) && String(v[r[0]]).trim() === '').map(r => call(r[1], v));

  /* lengths are kept in mm and an exit pressure in bar. The form shows the units on the screen. */
  C.extLens = k => { const r = ROWS.find(x => x[0] === k), u = r && call(r[2], X.v); return /^(mm|bar\(abs\)|mm²|MPa)$/.test(u || '') ? u : ''; };
  const formHTML = v => '<table class="q">' + ROWS.map(r => {
    if (r.length === 1) return '<tr class="gh"><th colspan="3">' + r[0] + '</th></tr>';
    const [k, lab, unit, when, o] = r; if (when && !when(v)) return '';
    const opts = Array.isArray(o) ? o : typeof o === 'function' ? o() : null, u = call(unit, v), kind = KU[u] ? u : null, blank = String(v[k]).trim() === '', bad = o && o.need && o.need(v) && blank;
    const cell = opts ? '<select data-ex="' + k + '">' + opts.map(p => '<option value="' + H(p[0]) + '"' + (p[0] === v[k] ? ' selected' : '') + '>' + H(p[1]) + '</option>').join('') + '</select>'
      : k === 'boltAngles' ? '<input data-ex="' + k + '" value="' + H(v[k] != null ? v[k] : '') + '" placeholder="' + (o && o.ph ? call(o.ph, v) : '') + '"><u>°</u>'
      : '<input data-ex="' + k + '"' + (kind ? ' data-exk="' + kind + '"' : '') + ' value="' + (blank ? '' : H(kind ? sig(KIND[kind].to(v[k]), 5) : C.conv(u) && isNum(+v[k]) ? sig(C.conv(u).f(+v[k]), 5) : v[k])) + '" inputmode="decimal"' + (o && o.ph ? ' placeholder="' + call(o.ph, v) + '"' : '') + '><u>' + (kind ? KU[kind]() : C.conv(u) ? C.conv(u).u : u) + '</u>';
    const st = bad ? 'need' : 'fixed';
    return '<tr' + (bad ? ' class="rowbad"' : '') + '><td class="sy">' + wk('nozzle-ext-structure', call(lab, v)) + '</td><td class="v">' + cell + '</td><td class="s s-' + st + '">' + CHIPG[st] + '<span>' + C.CHIPW[st] + '</span></td></tr>' + (k === 'emis' && bad ? '<tr><td colspan="3" class="hint">No emissivity is held for ' + H(C.matName(v.material)) + '. <button class="bt sm" data-exem="0.85" title="Gross, NASA CR-160874 p15 and Hart, NASA CR-167714 p108: typical 0.85 for the coated nozzle extension">Use 0.85</button> typical of a coated wall, NASA CR-160874 p15. Held with a source: ' + (X.mats || []).filter(m => m.emissivity).map(m => H(C.matName(m.name))).join(', ') + '.</td></tr>' : k === 'emis' && blank && heldEmis(v) ? '<tr id="exEmis"><td colspan="3" class="hint">Held for ' + H(C.matName(v.material)) + ': ' + H(emisText(mat(v))) + '</td></tr>' : '');
  }).join('') + '</table>' + (isBolted(v) ? '<div id="exBoltPrev" style="margin-top:8px"></div>' : '');

  /* ---- the task ---- */
  const change = v => {
    const c = { [v.target]: v.target === 'pe' ? v.val * 1e5 : v.target === 'length' ? v.val * 1e-3 : +v.val, shape: v.shape, material: v.material, thickness: v.thick * 1e-3, cooling: v.cooling };
    if (v.shape === 'conical' && v.alpha !== '') c.alpha_deg = +v.alpha;
    if (v.shape === 'bell') c.theta_e_deg = +v.thetaE;
    if (v.cooling === 'radiation' && v.emis !== '') c.emissivity = +v.emis;
    if (v.cooling === 'heat_sink') c.burn = +v.burn;
    const s = c.structure = { fs_strength: +v.fsStrength, fs_buckling: +v.fsBuckling, fs_joint: +v.fsJoint, exit_ring: v.ring === 'yes' };
    if (isBolted(v)) {
      const typed = angles(v), nB = typed && anglesOk(typed) ? typed.length : +v.nBolts;
      s.joint = { n_bolts: nB, bolt_stress_area: v.boltArea * 1e-6, bolt_proof_strength: v.boltProof * 1e6, bolt_uts: v.boltUts * 1e6, preload_stress: v.preload === '' ? null : v.preload * 1e6, gasket_load: v.sealLoad === '' ? null : v.sealLoad * 1e3,
        seal_diameter: v.sealD * 1e-3, bolt_circle: v.boltD * 1e-3, outer_diameter: v.outerD * 1e-3, thickness: v.flangeT * 1e-3 };
      if (typed) s.joint.bolt_angles = typed;
      const offset = x => (x == null || String(x).trim() === '' ? 0 : +x), oxVal = offset(v.boltOffsetX), oyVal = offset(v.boltOffsetY);
      if (oxVal !== 0 || oyVal !== 0) s.joint.bolt_offset = [oxVal * 1e-3, oyVal * 1e-3];
      [['TSeal', 'T_seal_max'], ['TFlange', 'T_flange'], ['TBolt', 'T_bolt']].forEach(([a, b]) => { if (v[a] !== '') s.joint[b] = +v[a]; });
    }
    return c;
  };
  const sigOf = v => JSON.stringify([v.pc, v.of, change(v)]);
  const run = () => {
    const v = load(), m = q('#exMsg'); if (!v.on) return;
    const need = missing(v); if (dry()) { if (m) m.textContent = dry() + '.'; return; } if (need.length) { if (m) m.innerHTML = 'Needs ' + need.join(', ') + '.'; return; }
    if (m) m.textContent = ''; const sg = C.sigs(), s = sigOf(v); delete A.tk.ext;
    C.task('ext', 'nozzle', { mode: 'extend', change: change(v), setting: mx.setting(v.pc, v.of) }, { run: true, label: 'Nozzle extension', stage: 'extension', done: () => { X.ran = s; A.ran.extension = { sig: sg }; } });
    C.pageRefresh(true);
  };

  /* ---- state for the tree ---- */
  C.extState = () => {
    if (!engine.cfg) return null; const v = load(); if (!v.on) return null;
    const need = missing(v), t = A.tk.ext; if (dry()) return { status: 'warn', why: dry() }; if (need.length) return { status: 'need', why: 'Needs ' + need.join(', ').replace(/<[^>]+>/g, '') };
    if (!t) return { status: 'idle', why: 'Not run' }; if (t.busy) return { status: 'running', why: 'Running' }; if (t.err) return { status: 'fail', why: String(t.err).replace(/\.$/, '') };
    if (X.ran !== sigOf(v)) return { status: 'stale', why: 'Extension input changed' };
    const c = (t.d.structure || {}).checks || [], f = c.filter(x => x.status === 'fail'), u = c.filter(x => x.status === 'unknown'), un = a => [...new Set(a.map(x => x.label))].join(', ');
    if (f.length) return { status: 'fail', why: 'Over the limit: ' + un(f) }; if (u.length || !c.length) return { status: 'warn', why: u.length ? 'Not checked: ' + un(u) : 'Structure not checked' };
    return { status: 'pass', why: 'Run' };
  };
  { const o = SS.computeState; SS.computeState = m => o(Object.assign({ extension: C.extState() }, m)); }

  /* the shape for the main view while this stage is open: the wall of the chamber and of the extension as last worked out, null before a run, and once an input has changed.
     jk is the 3-D geometry of the jacket (task geom3d): with it the chamber keeps its channels, and the extension has none */
  C.extGeom = (m, jk) => {
    const t = A.tk.ext, v = load(); if (!v.on || !t || !t.d || t.busy || X.ran !== sigOf(v) || !t.d.geometry) return null;
    const g = t.d.geometry, k = Math.max(1, Math.floor(g.contour_xr.length / 300)), p = g.contour_xr.filter((a, i, l) => i % k === 0 || i === l.length - 1), x = p.map(a => a[0] * 1e3), xj = g.joint_x * 1e3, on = s => x.map(a => (a <= xj ? s(a) : Math.max(.3, v.thick - m.shellT))), none = x.map(() => 0);
    const G = { bare: true, n_stations: x.length, n_channels: 0,      /* bare: the finished parts of the engine are not put on this shape */
       flow_dir: -1, x_mm: x, r_mm: p.map(a => a[1] * 1e3), t_mm: on(a => m.wallAt(a) + m.hAt(a)), h_mm: none, w_circ_mm: none, floor_normal_mm: none, apex_mm: none, branches: x.map(() => 1), helix_deg: none, phase_rad: none, roof_apex_frac: x.map(() => .5), roof_angle_deg: x.map(() => 90), closeout_mm: m.shellT, manifold: null };
    if (!jk) return G;
    const inside = a => a >= jk.x_mm[0] && a <= jk.x_mm[jk.x_mm.length - 1], keys = ['t_mm', 'h_mm', 'w_circ_mm', 'floor_normal_mm', 'apex_mm', 'helix_deg', 'phase_rad', 'roof_apex_frac', 'roof_angle_deg'];
    keys.forEach(k => { G[k] = x.map((a, i) => (inside(a) ? C.interp(jk.x_mm, jk[k], a) : (G[k] || [])[i] || 0)); }); G.branches = x.map(a => (inside(a) ? Math.round(C.interp(jk.x_mm, jk.branches, a)) : 1));
    return Object.assign(G, { n_channels: jk.n_channels, flow_dir: jk.flow_dir });
  };

  /* the same for the section drawing: the model of the engine, carried on to the end of the extension */
  C.extModel = m => {
    const g = C.extGeom(m); if (!g) return null; const at = k => x => C.interp(g.x_mm, g[k], x), x = g.x_mm, xj = m.xmax;
    return Object.assign({}, m, { cx: x, cr: g.r_mm, xmax: x[x.length - 1], rAt: at('r_mm'), wallAt: v => (v <= xj ? m.wallAt(v) : at('t_mm')(v)), hAt: v => (v <= xj ? m.hAt(v) : 0), gxs: m.gxs.concat(x.filter(v => v > xj + 1e-3)) });
  };
  /* the flange and bolts of a run, for drawing only, in the units of the task (m). The joint as entered, or where none is entered a sketch: its sizes are
     proportions of the exit, marked `sketch`, and never printed as values */
  C.extFlange = d => {
    const j = ((d.change || {}).structure || {}).joint; if (j) return j;
    const ro = d.geometry.r_exit_old, th = d.change.thickness, w = Math.max(0.006, 0.15 * ro);
    return { sketch: true, outer_diameter: 2 * (ro + th + w), thickness: Math.max(0.002, 2 * th), bolt_circle: 2 * (ro + th + 0.55 * w), bolt_stress_area: Math.PI * (0.18 * w) ** 2, n_bolts: 12 };
  };
  /* the same in mm, as the drawings use it: x of the joint, ri the bore of the ring on the nozzle (outside its jacket), re that of the ring on the extension */
  const flangeMM = (d, outer) => {
    const j = C.extFlange(d), g = d.geometry, ro = g.r_exit_old * 1e3, rb = Math.sqrt(j.bolt_stress_area / Math.PI) * 1e3, Rb = j.bolt_circle * 500, off = j.bolt_offset || [0, 0];
    return { j, x: g.joint_x * 1e3, t: j.thickness * 1e3, R: j.outer_diameter * 500, Rb, rb, ri: Math.max(ro, Math.min(outer || ro, Rb - rb)), re: ro + d.change.thickness * 1e3, off: [(off[0] || 0) * 1e3, (off[1] || 0) * 1e3],
      angles: j.bolt_angles || Array.from({ length: j.n_bolts }, (_, i) => 360 * i / j.n_bolts) };
  };
  /* both rings cut along the axis, and a bolt at the top and at the bottom of the drawing: X and Y give pixels from mm */
  const flangeSVG = (F, X_, Y, ink) => {
    const box = (x0, x1, r0, r1, fill) => '<rect x="' + X_(x0).toFixed(1) + '" y="' + Math.min(Y(r0), Y(r1)).toFixed(1) + '" width="' + Math.max(1, X_(x1) - X_(x0)).toFixed(1) + '" height="' + Math.max(1, Math.abs(Y(r1) - Y(r0))).toFixed(1) + '" fill="' + fill + '" stroke="' + ink + '" stroke-width=".8"' + (F.j.sketch ? ' stroke-dasharray="3 2"' : '') + '/>';
    const h = 1.6 * F.rb, e = F.t + F.rb;
    return '<g class="extflange">' + [1, -1].map(s => box(F.x - F.t, F.x, s * F.ri, s * F.R, '#cfd4dc') + box(F.x, F.x + F.t, s * F.re, s * F.R, '#c4b5fd')
      + box(F.x - e, F.x + e, s * (F.Rb - F.rb), s * (F.Rb + F.rb), '#5b6270') + box(F.x - e, F.x - F.t, s * (F.Rb - h), s * (F.Rb + h), '#5b6270') + box(F.x + F.t, F.x + e, s * (F.Rb - h), s * (F.Rb + h), '#5b6270')).join('') + '</g>';
  };
  const ran = () => { const t = A.tk.ext; return t && t.d && t.d.geometry && !t.busy && X.ran === sigOf(load()) ? t.d : null; };
  const outerAt = (m, x) => m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT;
  /* over the section of the main view (view.js): e is the drawing it was made with */
  C.extSection = (e, m) => { const d = ran(); if (!d) return ''; const F = flangeMM(d, outerAt(m, d.geometry.joint_x * 1e3)); return flangeSVG(F, e.X, r => e.cy - r * e.s * e.vs, '#0e1117'); };
  /* the same as solids of the 3-D view (view3d.js, meshes as views3.js makes them) */
  C.extSolids = m => {
    const d = ran(), S = C.views && C.views.solid; if (!d || !S) return null;
    const F = flangeMM(d, outerAt(m, d.geometry.joint_x * 1e3)), key = ['extflange', F.x, F.ri, F.re, F.R, F.t, F.Rb, F.rb, F.angles, F.off, F.j.sketch].join('|');
    const ring = (ri, x0, x1) => S.turn([[x0, ri], [x1, ri], [x1, F.R], [x0, F.R]], { n: 96 });
    const bolt = a => { const y = F.off[1] + F.Rb * Math.sin(a * Math.PI / 180), z = F.off[0] + F.Rb * Math.cos(a * Math.PI / 180), bar = (x0, x1, r) => S.bar([x0, y, z], [x1, y, z], r, 0, { n: 24 });
      return S.join(bar(F.x - F.t - 2, F.x + F.t + 2, F.rb), bar(F.x - F.t - 3, F.x - F.t, 1.6 * F.rb), bar(F.x + F.t, F.x + F.t + 3, 1.6 * F.rb)); };
    const part = (s, o) => Object.assign({ key, P: s.P, N: s.N, turn: v => v, shift: [0, 0, 0] }, o);
    return { 'extj-nozzle': part(ring(F.ri, F.x - F.t, F.x), { group: 'mach' }), 'extj-ext': part(ring(F.re, F.x, F.x + F.t), { group: 'fit', fin: ['#8b7bd8', 0.45, 0.2, 0, 0] }), 'extj-bolts': part(S.join(...F.angles.map(bolt)), { group: 'fit', paint: [0.3, 0.32, 0.36] }) };
  };
  C.extNote = on => { if (!on) return 'The engine without the extension: it is drawn once Evaluate has worked it out'; const d = ran(); return 'With the extension as last worked out. ' + (d && C.extFlange(d).sketch ? 'Flange and bolts: sketch, no sizes are entered' : 'Flange and bolts as entered, bolt heads and nuts are a sketch'); };

  /* ---- drawing: section of the chamber and the extension ---- */
  const sectionSVG = (d, W) => {
    const g = d.geometry, p = g.contour_xr, x0 = p[0][0], x1 = p[p.length - 1][0], F = flangeMM(d), rm = Math.max(...p.map(a => a[1]), (F.R + Math.abs(F.off[1])) / 1e3), m = 14, sc = Math.min((W - 2 * m) / (x1 - x0), 95 / rm), Hh = 2 * rm * sc + 2 * m + 16, ox = (W - (x1 - x0) * sc) / 2, cy = m + rm * sc;
    const P = (a, s) => (ox + (a[0] - x0) * sc).toFixed(1) + ' ' + (cy - s * a[1] * sc).toFixed(1), line = (a, s) => a.map((b, i) => (i ? 'L' : 'M') + P(b, s)).join(''), xj = g.joint_x, old = p.filter(a => a[0] <= xj + 1e-9), add = p.filter(a => a[0] >= xj - 1e-9);
    let h = ''; [1, -1].forEach(s => { h += '<path d="' + line(old, s) + '" fill="none" stroke="' + cv('--ink') + '" stroke-width="1.6"/><path d="' + line(add, s) + '" fill="none" stroke="' + cv('--a-extension') + '" stroke-width="2.6"/>'; });
    const X_ = v => (ox + (v - x0) * sc).toFixed(1), rj = g.r_exit_old;
    h += '<line x1="' + ox.toFixed(1) + '" x2="' + X_(x1) + '" y1="' + cy + '" y2="' + cy + '" stroke="' + cv('--axis') + '" stroke-dasharray="8 3 2 3"/><line x1="' + X_(xj) + '" x2="' + X_(xj) + '" y1="' + (cy - rj * sc - 5).toFixed(1) + '" y2="' + (cy + rj * sc + 5).toFixed(1) + '" stroke="' + cv('--ink2') + '" stroke-dasharray="3 3"/>'
      + '<text x="' + X_(xj) + '" y="' + (Hh - 4).toFixed(1) + '" text-anchor="middle" class="tick" fill="' + cv('--ink2') + '">joint</text>';
    h += flangeSVG(F, v => ox + (v / 1e3 - x0) * sc, r => cy - r / 1e3 * sc, cv('--ink')) + '<text x="' + X_(xj) + '" y="11" text-anchor="middle" class="tick" fill="' + cv('--ink2') + '">' + (F.j.sketch ? 'flange and bolts: sketch' : 'flange and bolts') + '</text>';
    return mx.svg(W, Hh, h);
  };

  /* ---- page ---- */
  const val = (v, u) => (v == null ? '-' : u === 'Pa' ? fmt(v / 1e6, Math.abs(v) < 1e8 ? 1 : 0) : u === 'K' ? kd('T', v, 0) : sig(v, 3)), unit = u => (u === 'Pa' ? 'MPa' : u === 'K' ? ku('T') : ''), W_ = { pass: 'Pass', fail: 'Fail', unknown: 'NOT CHECKED' }, G_ = { pass: 'pass', fail: 'fail', unknown: 'idle' };
  const checkTable = c => mx.table(['Check', 'Result', 'Case', 'Value', 'Limit', 'Margin'], c.map(r => [wk('nozzle-ext-structure', H(r.label)) + (r.note && r.status !== 'pass' ? '<div class="hint" style="padding:0">' + H(C.unitText(r.note)) + '</div>' : ''), '<span class="st-pill">' + GL[G_[r.status]] + W_[r.status] + '</span>', H(r.case), val(r.value, r.unit) + (r.value == null ? '' : ' ' + unit(r.unit)), val(r.limit, r.unit) + (r.limit == null ? '' : ' ' + unit(r.unit)), r.margin == null ? '-' : fmt(r.margin, Math.abs(r.margin) < 10 ? 2 : 0)]));

  const HOLDS = { 'sec-extperf': ['Thrust and I<sub>sp</sub> against altitude, with and without the extension', 'Altitude above which it is the better nozzle', 'Whether the flow separates at ambient pressure'], 'sec-exttemp': ['Wall temperature along the extension', 'Hottest place against the limit of the material'],
    'sec-extchecks': ['Strength and buckling of the shell at its temperature', 'Loads at the joint', 'Bolts, flange and seal, when a flange is entered'], 'sec-extnotes': ['What the numbers assume', 'What was not checked'] };
  ST.extension = {
    run,
    html() {
      if (!load().on) {
        const s = (id, w, t, l, f) => mx.startCard(id, w, t, 'optional, off', 'With a bolt-on extension this page holds', l, '<button class="bt sm def mainact"' + (f ? ' id="exOn"' : ' data-exon="1"') + '>Add an extension</button>', f);
        return skeleton(s('sec-extdef', 'nozzle-ext', 'Nozzle extension', ['Area ratio, exit pressure or length of the longer nozzle, and its contour', 'Wall material, thickness and cooling', 'A drawing of the chamber with the extension, and its mass'], 1)
          + s('sec-extperf', 'nozzle-ext', 'Thrust and separation', HOLDS['sec-extperf'])
          + s('sec-exttemp', 'nozzle-ext-structure', 'Wall temperature', HOLDS['sec-exttemp'])
          + s('sec-extchecks', 'nozzle-ext-structure', 'Strength, buckling and joint', HOLDS['sec-extchecks']), '');
      }
      return skeleton(
        card('sec-extdef', 'nozzle-ext', 'Extension', 'on the frozen chamber and throat', '<div class="act"><button class="bt sm def mainact" id="exRun">Evaluate</button><button class="bt sm" id="exOff">Remove the extension</button><span class="hint" id="exMsg">About 15 s</span></div><div id="exOut"></div><div id="exSec"></div>')
        + card('sec-extchecks', 'nozzle-ext-structure', 'Strength, buckling and joint', 'margin 0 is the limit, unvalidated', '<div id="exChk" style="overflow-x:auto"></div><div id="exJoint" style="overflow-x:auto"></div>')
        + card('sec-exttemp', 'nozzle-ext', 'Wall temperature', 'along the extension', '<div id="exTw"></div><div id="exTt"></div>')
        + card('sec-extperf', 'nozzle-ext', 'Thrust and separation', 'against altitude', '<div id="exPlots"><div class="sub2">Thrust</div><div id="exF"></div><div class="sub2">' + SY.isp + '</div><div id="exI"></div></div><div id="exSep"></div>')
        + card('sec-extnotes', 'nozzle-ext', 'Assumptions', '', '<div id="exFlags"></div>'),
        '<div class="panelbox" id="sec-inputs"><div id="exForm"></div></div>');
    },
    async update() {
      if (!load().on) return; q('#banner').innerHTML = C.banner();
      if (!X.mats && !X.busy) { X.busy = true; try { X.mats = (await api('GET', '/api/extension/materials')).materials; } catch (e) { C.log('Extension materials: ' + e.message, 'e'); } X.busy = false; C.pageRefresh(true); return; }
      this.form(); this.out(); this.bolts();
    },
    form() { const f = q('#exForm'); if (f && X.mats && !f.contains(document.activeElement)) { f.innerHTML = formHTML(X.v); this.bolts(); } },
    bolts() { const e = q('#exBoltPrev'); if (!e) return; const d = D(), j = d && d.structure && d.structure.joint; e.innerHTML = boltSVG(X.v, (j && j.per_bolt) || null); },
    out() {
      const o = q('#exOut'), t = A.tk.ext, ids = ['#exSec', '#exChk', '#exJoint', '#exTw', '#exTt', '#exF', '#exI', '#exSep', '#exFlags']; if (!o) return;
      const d = t && t.d; if (!d) { const no = dry() && '<div class="empty">' + H(dry()) + '.</div>'; o.innerHTML = no || !t ? no || mx.startBox('Not run. Enter the table on the right and evaluate it for', ['Area ratio, added length and mass', 'Change of thrust at ambient pressure and in vacuum', 'A drawing of the chamber with the extension']) : t.busy ? emptyMsg('Solving the engine and the extension') : '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; ids.forEach(i => { q(i).innerHTML = ''; }); [['#exChk', 'sec-extchecks'], ['#exTw', 'sec-exttemp'], ['#exSep', 'sec-extperf'], ['#exFlags', 'sec-extnotes']].forEach(([i, k]) => { q(i).innerHTML = no || (t && t.busy) ? no || emptyMsg('Solving the engine and the extension') : mx.startBox('Evaluate the extension and this page shows', HOLDS[k]); }); q('#exPlots').hidden = true; return; } q('#exPlots').hidden = false;
      const s = d.sea_level, g = d.geometry, cl = d.cooling || {}, sr = d.structure || {}, sp = d.separation || {}, a = sp.existing || {}, b = sp.extended || {}, pm = v => (v >= 0 ? '+' : '') + fmt(v, 1);
      o.innerHTML = (X.ran !== sigOf(X.v) ? '<div class="banner stl">' + GL.stale + '<span>The extension inputs changed. Press Evaluate.</span></div>' : '')
        + rTable('Result', [['Area ratio, old and new', fmt(g.eps_old, 2) + ', ' + fmt(g.eps_new, 2), '', 'nozzle-ext'], ['Added length', kd('Lmm', g.added_length, 0), ku('Lmm'), 'nozzle-ext'], ['Shell mass', d.mass && isNum(d.mass.mass_kg) ? fmt(d.mass.mass_kg * 1e3, 0) : '-', 'g', 'nozzle-ext'],
          ['Thrust at ambient', kd('F', s.thrust_new, 0), ku('F'), 'delivered'], ['Change in thrust at ambient', pm(s.penalty_pct), '%', 'delivered'], ['Vacuum thrust gain', pm(s.vacuum_gain_pct), '%', 'delivered'], ['Hottest wall', isNum(cl.T_w_max) ? kd('T', cl.T_w_max, 0) : '-', ku('T'), 'nozzle-ext']]);
      q('#exSec').innerHTML = sectionSVG(d, Math.max(q('#exSec').clientWidth, 260));
      q('#exChk').innerHTML = sr.checks && sr.checks.length ? checkTable(sr.checks) : '<div class="hint">' + H(sr.note || 'Not checked') + '</div>';
      const ld = sr.loads || {}, L = Object.keys(ld), j = sr.joint, cr = sr.critical;
      q('#exJoint').innerHTML = (L.length ? '<div class="sub2">Loads at the joint</div><div class="hint" style="padding:0">The side moment uses the published side-load screen, which failed its comparison: up to 20 times below the loads measured on three small nozzles.</div>' + mx.table(['Case', 'Axial, ' + ku('F') + ', + joint pressed closed', 'Side moment, N m', 'Outside over inside pressure, kPa'].concat(j ? ['Bolt load, ' + ku('F')] : []), L.map(k => [H(k), kd('F', ld[k].axial_forward, 0), fmt(ld[k].moment, 2), fmt(ld[k].external_pressure / 1e3, 1)].concat(j ? [fmt(j.bolt_load[k], 0)] : []))) : '')
        + (j && j.per_bolt ? '<div class="sub2">Load on each bolt</div>' + mx.table(['Bolt', 'Angle, °', 'Load, ' + ku('F')], j.per_bolt.angle_deg.map((a, i) => [i + 1, fmt(a, 1), kd('F', j.per_bolt.load[i], 0)])) : '')
        + (cr ? rTable('Critical loads at the hottest wall', [['External pressure', kd('P', cr.p, 1), ku('P'), 'nozzle-ext-structure'], ['Axial compression', kd('F', cr.P, 0), ku('F'), 'nozzle-ext-structure'], ['Bending', fmt(cr.M, 0), 'N m', 'nozzle-ext-structure']]) : '');
      if (isNum(cl.T_w_max)) { const Ti = ((mat(d.change) || {}).T_limit); C.chart(q('#exTw'), { h: 150, series: [{ n: 'Wall', c: '--s2', x: cl.x.map(v => v * 1e3), y: cl.T_w }], unit: KIND.T.u(), dec: 0, xlab: 'x, mm from throat', limit: isNum(Ti) ? { y: Ti, label: 'Limit' } : null, right: 60, tipTitle: x => 'x ' + C.mmT(x, 1) }); q('#exTt').innerHTML = rTable('', [['Hottest wall', kd('T', cl.T_w_max, 0), ku('T'), 'nozzle-ext-structure', isNum(Ti) && cl.T_w_max > Ti ? 'fail' : 'solve'], ['At the joint', kd('T', cl.T_w[0], 0), ku('T'), 'nozzle-ext-structure'], ['At the exit', kd('T', cl.T_w[cl.T_w.length - 1], 0), ku('T'), 'nozzle-ext-structure'], ['Limit of the material', isNum(Ti) ? kd('T', Ti, 0) : 'no data', ku('T'), 'nozzle-ext-structure', 'limit'], ['Spare to the limit', isNum(Ti) ? kd('dT', Ti - cl.T_w_max, 0) : 'NOT CHECKED', isNum(Ti) ? ku('dT') : '', 'nozzle-ext-structure']]); } else q('#exTw').innerHTML = '<div class="hint">' + H(cl.reason || 'Not solved') + '</div>';
      const al = d.altitude, mk = (id, key, f, u) => { const ser = [['Existing', al.existing, '--s2'], ['Extended', al.extended, '--s1'], ['New nozzle', al['new nozzle (same area ratio)'], '--s3', '5 4']].filter(z => z[1]).map(([n, r, c, dash]) => { const w = r.filter(z => z.z != null); return { n, c, dash, x: w.map(z => z.z / 1e3), y: w.map(z => f(z[key])) }; }); C.chart(q(id), { h: 150, series: ser, unit: u, xlab: 'altitude, km', dec: 0, tipTitle: x => fmt(x, 1) + ' km', right: 90, xlo: 0 }); };
      mk('#exF', 'thrust', v => KIND.F.to(v), ku('F')); mk('#exI', 'isp', v => v, 's');
      q('#exSep').innerHTML = rTable('At ambient', [['Exit p / separation p, old and new', fmt(a.pe_over_psep, 2) + ', ' + fmt(b.pe_over_psep, 2), '', 'separation'], ['Flow separates', b.separated ? 'yes' : 'no', '', 'separation'], ['Better than the old nozzle above', s.crossover && isNum(s.crossover.z) ? fmt(s.crossover.z / 1e3, 1) : '-', 'km', 'nozzle-ext']]);
      q('#exFlags').innerHTML = mx.flags(d.flags);
    }
  };

  /* ---- events ---- */
  const setOn = on => { const v = load(); v.on = on; save(); delete A.tk.ext; delete A.ran.extension; X.ran = null; C.log(on ? 'Nozzle extension added.' : 'Nozzle extension removed.'); C.computeState(); C.renderContent(); C.pageRefresh(true); };
  document.addEventListener('click', e => { if (e.target.closest('#exOn,[data-exon]')) setOn(true); else if (e.target.closest('#exOff')) setOn(false); else if (e.target.closest('#exRun')) run(); else if (e.target.closest('#exGo')) C.gotoStage('extension'); });
  document.addEventListener('click', e => { const b = e.target.closest('[data-exem]'); if (!b) return; load().emis = +b.dataset.exem; save(); ST.extension.form(); C.log('Emissivity ' + b.dataset.exem + ', typical of a coated wall, NASA CR-160874 p15.', 'k'); C.noteChange(); });
  /* the bolt drawing follows the keys, before the value is taken */
  document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.ex, p = q('#exBoltPrev'); if (p && ['boltAngles', 'boltOffsetX', 'boltOffsetY', 'boltD', 'nBolts'].includes(k)) p.innerHTML = boltSVG(Object.assign({}, load(), { [k]: e.target.value }), null); });
  C.unitForms.push(() => { if (ST.extension && ST.extension.form) ST.extension.form(); });
  document.addEventListener('change', e => {
    const el = e.target, k = el.dataset && el.dataset.ex; if (!k) return; const v = load(), s = el.value.trim();
    if (el.tagName === 'SELECT') {
      v[k] = el.value;
      if (k === 'flange' && v.flange === 'yes' && v.sealD === '' && T1()) { const D = 1e3 * T1().geometry.d_e; v.sealD = fmt(D + 12, 0); v.boltD = fmt(D + 24, 0); v.outerD = fmt(D + 36, 0); }      // start sizes, clear of the bore
    } else if (k === 'boltAngles') { v[k] = s; el.classList.toggle('bad', !!s && !anglesOk(angles(v))); }
    else {
      const n = num(s); if (s === '' ? !TEXT.has(k) : !isNum(n)) { el.classList.add('bad'); return; }
      el.classList.remove('bad'); v[k] = s === '' ? '' : el.dataset.exk ? KIND[el.dataset.exk].from(n) : C.conv(C.extLens(k)) ? n / C.conv(C.extLens(k)).f(1) : n;
    }
    save(); el.blur(); ST.extension.form(); C.noteChange();
    ST.extension.bolts();
  });

  /* ---------- the branches ---------- */
  const on = () => !!(engine.cfg && load().on), first = { label: 'Add an extension', run: () => setOn(true) }, D = () => { const t = on() && A.tk.ext; return t && t.d && X.ran === sigOf(X.v) ? t.d : null; }, busy = () => !!(A.tk.ext && A.tk.ext.busy), need = () => { if (dry()) return dry(); const l = missing(load()); return l.length ? 'Needs ' + l.join(', ').replace(/<[^>]+>/g, '') : ''; };
  /* evaluate first, then save what the page shows */
  const page = (head, rows) => C.actOr(on, first, { get label() { return D() ? 'Save as CSV' : need() ? 'Enter the extension' : 'Evaluate'; }, doing: 'Running', off: () => (D() ? '' : dry()), run: () => { const d = D(); if (!d) { if (need()) C.selectNode('11.1'); else run(); return; } saveText(csvOf(head, rows(d)), name() + '_extension.csv'); }, busy });
  const alt = d => { const k = Object.keys(d.altitude); return k.flatMap(n => d.altitude[n].filter(z => z.z != null).map(z => [n, z.z, z.thrust, z.isp])); };
  C.branch('11.1', { act: C.actOr(on, first, { label: 'Evaluate', doing: 'Running', run, busy, off: need }), key: () => { const d = D(); return d ? 'ε ' + fmt(d.geometry.eps_new, 1) : ''; }, st: () => { const s = on() && C.extState(); return !s || s.status === 'idle' ? null : ['need', 'stale', 'running'].includes(s.status) || !D() ? [s.status, s.why] : null; } });
  C.branch('11.2', { act: page(['nozzle', 'altitude_m', 'thrust_N', 'isp_s'], alt), key: () => { const d = D(), v = d && d.sea_level.vacuum_gain_pct; return isNum(v) ? (v >= 0 ? '+' : '') + fmt(v, 1) + ' % in vacuum' : ''; }, st: () => { const d = D(), b = d && d.separation && d.separation.extended; return !b ? null : b.separated ? ['warn', 'The flow separates at ambient pressure'] : null; } });
  C.branch('11.3', { act: page(['x_m', 'T_wall_K'], d => (d.cooling && d.cooling.x || []).map((x, i) => [x, d.cooling.T_w[i]])), key: () => { const c = (D() || {}).cooling; return c && isNum(c.T_w_max) ? kd('T', c.T_w_max, 0) + ' ' + ku('T') : ''; }, st: () => { const d = D(), c = d && d.cooling, T = c && (mat(d.change) || {}).T_limit; return !c ? null : !isNum(c.T_w_max) ? ['warn', c.reason || 'Not solved'] : !isNum(T) ? ['warn', 'Not checked: no temperature limit for this material'] : c.T_w_max > T ? ['fail', 'Hotter than the limit of the material'] : ['pass', 'Below the limit of the material']; } });
  C.branch('11.4', { act: page(['check', 'case', 'status', 'value', 'limit', 'margin'], d => ((d.structure || {}).checks || []).map(c => [c.label, c.case, c.status, c.value, c.limit, c.margin])), key: () => { const c = D() && (D().structure || {}).checks; return c && c.length ? c.filter(x => x.status === 'pass').length + ' of ' + c.length + ' pass' : ''; }, st: () => { const s = D() && C.extState(); return s ? [s.status, s.why] : null; } });
})(CAE);
