// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 6 Injector, native. Swirl elements (LOx/IPA and LOx/ethanol) and the orifice injector (N2O, methane, RP-1) from the
   'injector' task; chug screen and acoustics from 'stability'; cold-flow prediction from 'cold_flow'. The inspector rows are chosen from the propellants
   (C.ROWS.injector is rewritten whenever the design changes). Also loads first among the round-2 files, so it holds the small helpers the others use (C.mx). */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, wki, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, busyNote, T1_, T2_, el, cv } = C, ST = C.STAGE, SS = C.STATE;

  /* ---------- helpers shared by st_feed, st_make, st_vehicle, st_nozzle_ext ---------- */
  const mx = C.mx = {};
  mx.mm = (v, dp) => kd('Lmm', v * 1e-3, dp == null ? 2 : dp);
  mx.umm = () => ku('Lmm');
  mx.table = (cols, rows, o) => '<table class="q mt' + (o && o.cls ? ' ' + o.cls : '') + '"><tr class="gh">' + cols.map((c, i) => '<th' + (i ? ' class="n"' : '') + '>' + c + '</th>').join('') + '</tr>' + rows.map(r => '<tr' + (r.cls ? ' class="' + r.cls + '"' : '') + '>' + (r.cells || r).map((c, i) => '<td' + (i ? ' class="n"' : ' class="sy"') + '>' + c + '</td>').join('') + '</tr>').join('') + '</table>';
  mx.flags = list => (list && list.length ? '<ul class="flagl">' + list.map(f => '<li>' + H(C.unitText(f)) + '</li>').join('') + '</ul>' : '');
  /* a task that runs when the page is shown; returns { t, d } where d is the last result (the previous one stays visible while a new one runs) */
  mx.auto = (id, name, params, label, stage, o) => { const t = C.task(id, name, params || {}, Object.assign({ run: true, label, stage }, o || {})); return { t, d: t ? (t.d || t.prev || null) : null, busy: !!(t && t.busy) }; };
  mx.note = (r, what) => (r.d ? '' : emptyMsg(r.t && r.t.err ? H(r.t.err) : 'Calculating' + (what ? ', ' + what : '')) + (r.t ? busyNote(r.t) : ''));
  mx.prop = () => { const o = engine.cfg.operating || {}, ox = o.oxidizer || 'LOX', fu = o.fuel || 'IPA'; return { ox, fuel: fu, water: o.fuel_water || 0, oxName: ox === 'LOX' ? 'LOx' : ox, fuelName: { IPA: 'IPA', ETHANOL: 'Ethanol', METHANE: 'Methane', RP1: 'RP-1' }[fu] || fu }; };
  mx.stand = () => !!(engine.cfg.feed);
  mx.setting = (pc, of) => { const o = engine.cfg.operating || {}, r = { pc, of }; if (mx.prop().ox === 'N2O' && isNum(o.ox_T)) r.ox_T = o.ox_T; return r; };
  /* a drawn dimension line on a small SVG; xs in chart pixels */
  mx.svg = (w, h, inner) => '<svg width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '" style="display:block">' + inner + '</svg>';

  /* ---------- the tree: the Injector, Feed and Vehicle nodes scroll to native sections now ---------- */
  const kid = (stage, id, patch) => { const g = SS.TREE.find(x => x.stage === stage), k = g && g.kids.find(x => x.id === id); if (k) { delete k.emb; Object.assign(k, patch); } };
  kid('injector', '6.1', { sec: 'sec-els' });
  { const g = SS.TREE.find(x => x.stage === 'injector'), k = g && g.kids.find(x => x.id === '6.1'); if (k) Object.defineProperty(k, 'input', { enumerable: true, configurable: true, get: () => (engine.cfg && engine.cfg.orifice_injector && !engine.cfg.injector ? ['orifice_injector.n_holes_ox'] : ['injector.n_elements']) }); } kid('injector', '6.2', { sec: 'sec-spray' }); kid('injector', '6.3', { sec: 'sec-stab' }); kid('injector', '6.4', { sec: 'sec-sweeps' });
  { const g = SS.TREE.find(x => x.stage === 'injector'); if (g && !g.kids.some(k => k.id === '6.5')) g.kids.push({ id: '6.5', label: 'Orifice calculator', sec: 'sec-orifice' }, { id: '6.6', label: 'Sheets and recess', sec: 'sec-sheets' }, { id: '6.7', label: 'Face layout', sec: 'sec-face' }); }
  kid('feed', '7.1', { sec: 'sec-budget' }); kid('feed', '7.2', { sec: 'sec-tanks' });
  kid('vehicle', '10.1', { sec: 'sec-veh' }); kid('vehicle', '10.2', { sec: 'sec-flight' });
  { const g = SS.TREE.find(x => x.stage === 'nozzle'); if (g && !g.kids.some(k => k.id === '2.7')) g.kids.push({ id: '2.7', label: 'Extension and swap', sec: 'sec-ext' }); }

  /* ---------- inspector rows by propellant ---------- */
  const R = (k, lab, path, o) => Object.assign({ k, lab, path, kind: '', wk: 'injector' }, o);
  const kindOfInj = () => { const c = engine.cfg || {}; if ((c.operating || {}).fuel_water) return 'blend'; if (c.orifice_injector) return 'orifice'; if (c.injector) return 'swirl'; return 'none'; };
  const syncRows = () => {
    if (!engine.cfg || !C.ROWS) return; const p = mx.prop(), kd_ = kindOfInj(), rows = C.ROWS.injector;
    const dp = [R('dpf', 'Fuel injector ' + SY.dp + ' / ' + SY.pc, 'feed.dp_inj_over_pc_fuel', { dp: 3 }), R('dpo', p.oxName + ' injector ' + SY.dp + ' / ' + SY.pc, 'feed.dp_inj_over_pc_ox', { dp: 3 })];
    let want;
    if (kd_ === 'orifice') want = [R('nho', 'Holes, ' + p.oxName, 'orifice_injector.n_holes_ox', { int: 1, req: 1, wk: 'orifice' }), R('nhf', 'Holes, ' + p.fuelName.toLowerCase(), 'orifice_injector.n_holes_fuel', { int: 1, req: 1, wk: 'orifice' }),
      R('cdo', 'C<sub>d</sub> ' + p.oxName, 'orifice_injector.cd_ox', { dp: 3, wk: 'orifice' }), R('cdf', 'C<sub>d</sub> ' + p.fuelName.toLowerCase(), 'orifice_injector.cd_fuel', { dp: 3, wk: 'orifice' })]
      .concat(p.ox === 'N2O' ? [R('n2m', 'N2O flow model', 'orifice_injector.n2o_model', { type: 'choice', wk: 'n2o-eq' })] : []).concat(dp);
    else if (kd_ === 'swirl') want = [R('n', 'Elements', 'injector.n_elements', { int: 1, req: 1 })].concat(dp, [R('tp', p.oxName + ' post wall', 'injector.t_post', { kind: 'Lmm', dp: 3 }), R('cone', p.oxName + ' cone angle', 'injector.cone_ox_deg', { unit: '°', dp: 4, wk: 'injector-friction' }),
      R('nio', p.oxName + ' inlets', 'injector.n_inlets_ox', { int: 1 }), R('nif', 'Fuel inlets', 'injector.n_inlets_fuel', { int: 1 }), R('rbo', p.oxName + ' inlet radius ratio', 'injector.rbar_in_ox', { dp: 3 }), R('rbf', 'Fuel inlet radius ratio', 'injector.rbar_in_fuel', { dp: 3 }),
      R('rec', 'Post recess', 'injector.layout.recess', { kind: 'Lmm', dp: 3, opt: 1, wk: 'injector-coax' }), R('pw', p.oxName + ' post tip wall', 'injector.layout.post_wall', { kind: 'Lmm', dp: 3, opt: 1, wk: 'injector-layout' }), R('tol', 'Machining tolerance ±', 'injector.layout.tolerance', { kind: 'Lmm', dp: 3, opt: 1, wk: 'injector-coax' }),
      R('plt', 'Plate thickness', 'injector.layout.plate_thickness', { kind: 'Lmm', dp: 2, opt: 1, noVar: 1, wk: 'injector-layout' }), R('pld', 'Plate outer diameter', 'injector.layout.plate_outer_diameter', { kind: 'Lmm', dp: 2, opt: 1, wk: 'injector-layout' })]);
    else want = dp;
    const sig_ = a => a.map(r => r.k + r.path + r.lab).join('|');
    if (sig_(want) !== sig_(rows)) { rows.length = 0; want.forEach(r => rows.push(r)); }
  };
  C.syncInjRows = syncRows;
  syncRows();
  ['load', 'edit', 'tier1'].forEach(ev => { try { engine.on(ev, syncRows); } catch (e) { } });
  /* the 'an injector block' need is true for the swirl block only; an orifice block counts too (read by C.needs) */

  /* ---------- the drawing: swirl element at the exit plane, sheets at their cone angles ---------- */
  function elementSVG(d, W) {
    if (!d || d.kind === 'orifice' || !d.elements || d.elements.length < 2) return '';
    const rows = d.resized && d.resized.length ? d.resized : d.elements, o = rows[0], f = rows[1], H_ = 200, pad = 14, L = 10, ext = 6, rad = e => (e.full_cone_deg / 2) * Math.PI / 180;
    const rv = Math.max(o.R_n_mm + ext * Math.sin(rad(o)), f.R_n_mm + 1.6, f.R_n_mm + ext * Math.sin(rad(f))), sc = Math.min((H_ / 2 - 26) / rv, (W - 2 * pad - 150) / (L + ext + 2)), cy = H_ / 2, x0 = pad + L * sc + 6;
    const X = x => x0 + x * sc, Y = r => cy - r * sc, ink = cv('--ink'), ink2 = cv('--ink2'), s1 = cv('--s1'), s5 = cv('--s5'), metal = cv('--metal'), axis = cv('--axis');
    let g = '<line x1="' + pad + '" x2="' + (W - pad) + '" y1="' + cy + '" y2="' + cy + '" stroke="' + axis + '" stroke-dasharray="6 4"/>';
    [1, -1].forEach(s => {
      g += '<path d="M' + X(-L) + ' ' + Y(s * (f.R_n_mm + 1.6)) + 'H' + X(0) + 'V' + Y(s * f.R_n_mm) + 'H' + X(-L) + 'Z" fill="' + metal + '" stroke="' + ink + '" stroke-width="1"/>';
      g += '<path d="M' + X(-L) + ' ' + Y(s * o.R_n_mm) + 'H' + X(0) + 'V' + Y(s * (o.R_n_mm + 0.5)) + 'H' + X(-L) + 'Z" fill="' + metal + '" stroke="' + ink + '" stroke-width="1"/>';
      [[o, s1], [f, s5]].forEach(([e, col]) => {
        const a = rad(e), r0 = e.air_core_r_mm, r1 = e.R_n_mm, dxo = ext * Math.cos(a), dyo = ext * Math.sin(a);
        g += '<path d="M' + X(-L) + ' ' + Y(s * r0) + 'H' + X(0) + 'L' + X(dxo) + ' ' + Y(s * (r0 + dyo)) + 'L' + X(dxo) + ' ' + Y(s * (r1 + dyo)) + 'L' + X(0) + ' ' + Y(s * r1) + 'H' + X(-L) + 'Z" fill="' + col + '" fill-opacity=".42" stroke="' + col + '" stroke-width="1"/>';
      });
    });
    g += '<text x="' + pad + '" y="14" font-size="11.5" fill="' + ink2 + '">Exit plane at the nozzle ends; dimensions in ' + mx.umm() + '</text>';
    const lx = X(ext + 1.2);
    g += '<text x="' + lx + '" y="' + (Y(o.R_n_mm + ext * Math.sin(rad(o)) * 0.6) - 6) + '" font-size="11.5" fill="' + ink + '" class="lab">' + H(mx.prop().oxName) + ' sheet, cone ' + fmt(o.full_cone_deg, 1) + '°</text>';
    g += '<text x="' + lx + '" y="' + (Y(-(f.R_n_mm + ext * Math.sin(rad(f)) * 0.6)) + 14) + '" font-size="11.5" fill="' + ink + '" class="lab">Fuel sheet, cone ' + fmt(f.full_cone_deg, 1) + '°</text>';
    return mx.svg(W, H_, g);
  }

  /* ---------- plain orifice calculator (task 'orifice'): any fluid, needs no injector block ---------- */
  const OF = [['mdot', 'Total flow', 'M', '0.5'], ['d', 'Hole diameter', 'Lmm', '1'], ['n', 'Holes', '', '24'], ['p_up', 'Inlet pressure, abs', 'P', '40e5'], ['p_down', 'Outlet pressure, abs', 'P', '30e5'], ['T', 'Inlet temperature', 'T', '293.15'], ['cd', '<span>C<sub>d</sub></span>', '', '0.7'], ['l_over_d', 'Length / diameter', '', '5']];
  const oriVal = () => A.ori || (A.ori = { fluid: 'water', solve: 'd', cdm: 'l_over_d', v: Object.fromEntries(OF.map(f => [f[0], +f[3]])) });
  const oriShow = f => { const v = oriVal().v[f[0]]; return !isNum(v) ? '' : String(+(f[2] ? KIND[f[2]].to(v) : v).toPrecision(6)); };
  function oriForm() {
    const s = oriVal(), sel = (id, opts, cur) => '<select class="txt" id="' + id + '">' + opts.map(o => '<option value="' + o[0] + '"' + (o[0] === cur ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select>';
    const skip = [s.solve === 'd' ? 'd' : 'mdot', s.cdm === 'cd' ? 'l_over_d' : 'cd'];
    return '<div class="act"><label>Fluid ' + sel('oriFluid', ['water', 'IPA', 'ethanol', 'LOX', 'N2O', 'methane', 'RP1', 'Nitrogen', 'Helium'].map(x => [x, x]), s.fluid) + '</label><label>Find ' + sel('oriSolve', [['d', 'hole diameter'], ['mdot', 'mass flow']], s.solve) + '</label><label><span>C<sub>d</sub></span> ' + sel('oriCdm', [['l_over_d', 'from length / diameter'], ['cd', 'given']], s.cdm) + '</label></div>'
      + '<div class="act">' + OF.filter(f => !skip.includes(f[0])).map(f => '<label>' + f[1] + (f[2] ? ' ' + ku(f[2]) : '') + ' <input class="txt" data-ori="' + f[0] + '" value="' + oriShow(f) + '" style="width:80px"></label>').join('') + '<button class="bt sm def" id="oriRun">Size</button><span class="hint" id="oriMsg"></span></div>';
  }
  function oriOut() {
    const host = q('#oriOut'); if (!host) return; const t = A.tk.orifice; if (!t) { host.innerHTML = '<div class="hint">Not run.</div>'; return; }
    if (t.busy) { host.innerHTML = emptyMsg('Sizing the orifice'); return; } if (t.err) { host.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
    const d = t.d; if (!d) return; const n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-');
    host.innerHTML = rTable(d.fluid + ', ' + d.regime, [['Hole diameter', mx.mm(d.d_hole * 1e3, 3), mx.umm(), 'orifice-tool'], ['Total flow area', fmt(d.area_total * 1e6, 3), 'mm²', 'orifice-tool'], ['C<sub>d</sub>', fmt(d.Cd, 3), '', 'orifice-tool'], ['C<sub>d</sub> from', H(d.Cd_source), '', 'orifice-tool'], [SY.md, kd('M', d.mdot, 4), ku('M'), 'orifice-tool'], ['Mass flux', fmt(d.G, 0), 'kg/(m² s)', 'orifice-tool'], ['Mean velocity', n(d.velocity, 1), 'm/s', 'orifice-tool'], ['Density', fmt(d.rho, 1), 'kg/m³', 'orifice-tool'], ['Reynolds number', n(d.Re, 0), '', 'orifice-tool'], ['Cavitation number K', n(d.K, 2), '', 'orifice-tool']]) + mx.flags(d.flags);
  }
  function oriRun() {
    const s = oriVal(), m = q('#oriMsg'), p = { fluid: s.fluid }, skip = [s.solve === 'd' ? 'd' : 'mdot', s.cdm === 'cd' ? 'l_over_d' : 'cd'];
    for (const i of qa('[data-ori]')) {
      const f = OF.find(x => x[0] === i.dataset.ori), v = Number(i.value);
      if (i.value.trim() === '' || !Number.isFinite(v)) { m.textContent = 'Every field needs a number.'; return; }
      s.v[f[0]] = f[2] ? KIND[f[2]].from(v) : v;
    }
    OF.forEach(f => { if (!skip.includes(f[0])) p[f[0]] = s.v[f[0]]; });
    m.textContent = ''; delete A.tk.orifice; C.task('orifice', 'orifice', p, { run: true, label: 'Orifice sizing', stage: 'injector' }); oriOut();
  }

  /* ---------- coaxial sheets, tolerance and face layout (injector result 'coax' and 'face') ---------- */
  function sheetTables(d) {
    const c = d.coax; if (!c) return ''; const s = c.sheets, a = s.angles_full_deg, n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-'), t = c.tolerance, w = 'injector-coax';
    const sheets = rTable('Where the sheets meet', [['Recess', isNum(s.recess_mm) ? mx.mm(s.recess_mm, 2) : 'not given', isNum(s.recess_mm) ? mx.umm() : '', w], ['Recess to reach the outer wall', mx.mm(s.collision_length_mm, 2), mx.umm(), w], ['Recess number', n(s.recess_number, 2), '', w], ['Sheets meet', s.mixing || '-', '', w], ['Inner film', mx.mm(s.inner_film_mm, 3), mx.umm(), w], ['Outer film', mx.mm(s.outer_film_mm, 3), mx.umm(), w]]);
    const angles = mx.table(['Full cone angle', '°'], [['Inner sheet at exit', a.inner_exit], ['Outer sheet at exit', a.outer_exit], ['Inner sheet after the outer nozzle', a.inner_through_outer_nozzle], ['Merged outside the injector, unvalidated', a.combined_outside], ['Mixed inside the outer nozzle, unvalidated', a.mixed_inside]].map(r => [r[0], n(r[1], 1)]));
    const worst = t.worst_case ? rTable('With ' + mx.mm(t.tolerance_mm, 3) + ' ' + mx.umm() + ' on every dimension', [[oxN() + ' flow, worst case', '±' + fmt(t.worst_case.ox.flow_pct, 1), '%', w], ['Fuel flow, worst case', '±' + fmt(t.worst_case.fuel.flow_pct, 1), '%', w], ['Mixture ratio', fmt(t.of_low, 3) + ' to ' + fmt(t.of_high, 3), '', w]]) : '';
    const sens = mx.table(['Flow change per +0.01 mm', '%'], t.sensitivity.map(r => [H(r.circuit + ', ' + r.dimension), fmt(r.flow_pct_per_0p01mm, 2)]));
    const dp = mx.table(['Circuit', SY.dp + ' as designed ' + ku('P'), 'with the held C<sub>d</sub> error ' + ku('P')], c.dp.map(r => [H(r.circuit), kd('P', r.design_bar * 1e5, 2), isNum(r.with_error_low_bar) ? kd('P', r.with_error_low_bar * 1e5, 2) + ' to ' + kd('P', r.with_error_high_bar * 1e5, 2) : 'measured']));
    return sheets + angles + dp + worst + sens + mx.flags(c.flags);
  }
  function faceSVG(f, rows, W) {
    const H_ = 280, rb = f.chamber_bore_d_mm / 2, outer = Math.max(rb, (f.plate_outer_d_mm || 0) / 2, ...f.seals.map(s => (s.mean_d_mm + s.width_mm) / 2)), sc = (H_ / 2 - 12) / outer, cx = Math.min(W / 2, H_), cy = H_ / 2;
    const ink = cv('--ink'), ink2 = cv('--ink2'), s1 = cv('--s1'), s5 = cv('--s5'), axis = cv('--axis'), bad = !f.buildable;
    const circ = (x, y, r, a) => '<circle cx="' + (cx + x * sc) + '" cy="' + (cy - y * sc) + '" r="' + r * sc + '" ' + a + '/>';
    let g = circ(0, 0, rb, 'fill="none" stroke="' + ink + '" stroke-width="1.5"');
    if (f.plate_outer_d_mm) g += circ(0, 0, f.plate_outer_d_mm / 2, 'fill="none" stroke="' + ink2 + '"');
    f.seals.forEach(s => { g += circ(0, 0, s.mean_d_mm / 2, 'fill="none" stroke="' + metalOr(axis) + '" stroke-opacity=".6" stroke-width="' + s.width_mm * sc + '"'); });
    f.elements.forEach(e => { g += circ(e.x_mm, e.y_mm, f.body_radius_mm, 'fill="none" stroke="' + axis + '" stroke-dasharray="4 3"') + circ(e.x_mm, e.y_mm, rows[1].R_n_mm, 'fill="' + s5 + '" fill-opacity=".3" stroke="' + s5 + '"') + circ(e.x_mm, e.y_mm, rows[0].R_n_mm, 'fill="' + s1 + '" fill-opacity=".45" stroke="' + s1 + '"'); });
    f.ports.forEach(p => { g += circ(p.x_mm, p.y_mm, p.d_mm / 2, 'fill="none" stroke="' + ink + '"') + '<text x="' + (cx + p.x_mm * sc) + '" y="' + (cy - (p.y_mm + p.d_mm / 2) * sc - 3) + '" font-size="11" text-anchor="middle" fill="' + ink + '">' + H(p.name) + '</text>'; });
    g += '<text x="' + (W - 8) + '" y="16" text-anchor="end" font-size="11.5" fill="' + (bad ? cv('--s5') : ink2) + '">' + (bad ? 'A check fails' : 'Checks held pass') + '</text>';
    return mx.svg(W, H_, g);
  }
  function metalOr(c) { return cv('--metal') || c; }
  function faceTables(f) {
    const w = 'injector-layout';
    return mx.table(['Check', 'Value ' + mx.umm(), 'Needed ' + mx.umm(), 'Result'], f.checks.map(c => ({ cls: c.ok ? '' : 'sel', cells: [H(c.name) + (c.fix ? '<div class="hint">' + H(c.fix) + '</div>' : ''), c.unit ? mx.mm(c.value, 2) : String(c.value), c.unit ? mx.mm(c.limit, 2) : String(c.limit), c.ok ? 'pass' : 'fail'] })))
      + rTable('Layout', [['Can be built', f.buildable ? (f.incomplete.length ? 'checks held pass' : 'yes') : 'no', '', w, f.buildable ? 'solve' : 'warn'], ['Elements', f.elements.length + ' on ' + f.rings.length + (f.rings.length === 1 ? ' ring' : ' rings'), '', w], ['Element body diameter', mx.mm(2 * f.body_radius_mm, 2), mx.umm(), w], ['Chamber bore', mx.mm(f.chamber_bore_d_mm, 2), mx.umm(), w]])
      + (f.incomplete.length ? '<div class="hint">Not given, so not checked: ' + H(f.incomplete.join(', ')) + '. Igniter, pressure port and seal grooves go under injector.layout in the design file.</div>' : '') + mx.flags(f.notes);
  }

  /* ---------- jet table: velocity, momentum ratio and cone angle of each circuit ---------- */
  function jetTables(j) {
    if (!j) return ''; const sw = j.kind === 'swirl', n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-');
    const head = sw ? ['Circuit', 'Velocity m/s', 'Axial m/s', 'Tangential m/s', 'Cone at exit °', 'Momentum N'] : ['Circuit', 'Velocity m/s', 'Ideal velocity m/s', 'Momentum N'];
    const rows = j.circuits.map(e => [H(e.circuit), n(e.velocity, 1)].concat(sw ? [n(e.velocity_axial, 1), n(e.velocity_tangential, 1), n(e.full_cone_deg, 1)] : [fmt(e.velocity_ideal, 1)], [n(e.momentum_rate_N, 3)]));
    return mx.table(head, rows) + rTable('Between the circuits', [['Momentum ratio, ox over fuel', n(j.momentum_ratio_ox_fuel, 3), '', 'injector-jets']].concat(sw ? [['Axial momentum ratio, ox over fuel', n(j.momentum_ratio_axial_ox_fuel, 3), '', 'injector-jets']] : [], [['Momentum flux ratio, fuel over ox', n(j.momentum_flux_ratio_fuel_ox, 3), '', 'injector-jets'], ['Velocity ratio, fuel over ox', n(j.velocity_ratio_fuel_ox, 3), '', 'injector-jets']])
      .concat(isNum(j.combined_half_angle_deg) ? [['Combined sheet half-angle, unvalidated', fmt(j.combined_half_angle_deg, 1), '°', 'injector-jets']] : [])) + mx.flags(j.flags);
  }

  /* ---------- page ---------- */
  const oxN = () => mx.prop().oxName;
  ST.injector = {
    html() {
      syncRows(); const k = kindOfInj(), p = mx.prop();
      const els = card('sec-els', 'injector', k === 'orifice' ? 'Orifice injector' : 'Injector elements', k === 'orifice' ? 'holes per side, sized at the design point' : 'swirl elements, sized at the design point', '<div id="injTbl"></div>');
      const spray = k === 'orifice' ? (p.ox === 'N2O' ? card('sec-spray', 'n2o-eq', 'N2O flow models', 'SPI, HEM and NHNE for the chosen holes', '<div id="n2oMod"></div><div id="orJets"></div>') : card('sec-spray', 'orifice', 'Jets', 'velocity and momentum at the design point', '<div id="orJets"></div>'))
        : card('sec-spray', 'injector-friction', 'Spray cone and film', 'inner sheet and outer sheet at the exit plane', '<div id="injDraw"></div><div id="injSpray"></div><div id="injJets"></div>');
      const coax = k === 'orifice' ? '' : card('sec-sheets', 'injector-coax', 'Sheets and recess', 'where the two sheets meet, cone angles, tolerance and pressure drop', '<div id="injSheets"></div>')
        + card('sec-face', 'injector-layout', 'Face layout', 'element positions, clearances and what cannot be built', '<div id="injFaceDraw"></div><div id="injFace"></div>');
      return skeleton(els + spray + coax
        + card('sec-stab', 'stability', 'Chug screen', 'gain sum against Δp/p<sub>c</sub>; below 1 is unconditionally stable', '<div id="ch-chug"></div><div id="chugTbl"></div><div id="coaxChug"></div>')
        + chartCard('sec-trade', 'feed', 'Δp/p<sub>c</sub> trade', 'fuel pressure the stand must give, with the highest Δp/p<sub>c</sub> it can', 'ch-trade')
        + card('sec-sweeps', 'injector', 'Element count', 'sizes the injector again for each count', '<div class="act"><label>Counts <input class="txt" id="injCounts" value="' + H((A.injCounts || [2, 3, 4, 6, 8]).join(', ')) + '" style="width:130px"></label><button class="bt sm def" id="injScan">Compare counts</button><span class="hint" id="injScanMsg"></span></div><div id="injScanOut"></div>')
        + card('sec-orifice', 'orifice-tool', 'Orifice calculator', 'any fluid, any pressure drop; independent of the design', '<div id="oriIn"></div><div id="oriOut"></div>')
        + card('sec-cold', 'cold-flow', 'Cold flow', 'water through each circuit, predicted for the stand test', '<div id="ch-cold"></div><div class="act"><button class="bt sm" id="injToCold">Open Cold flow in Test mode</button><span class="hint" id="coldNote"></span></div>'),
        '<div id="injBanner"></div>' + inspector() + '<div class="panelbox"><div id="results"></div></div><div class="panelbox"><div id="flags" style="padding:4px 0"></div></div>');
    },
    update() {
      syncRows(); q('#banner').innerHTML = C.banner(); C.fillInspector('injector'); const oi = q('#oriIn'); if (oi && !oi.firstChild) oi.innerHTML = oriForm(); oriOut(); const t1 = T1_(); if (!t1) return; const k = kindOfInj(), p = mx.prop();
      if (k === 'blend') { q('#injTbl').innerHTML = '<div class="hint">No injector sizing with water in the fuel. Remove the water on the Combustion page to size an injector.</div>'; return; }
      if (k === 'none') { q('#injTbl').innerHTML = '<div class="empty">This design has no injector block.</div><div class="act"><button class="bt sm def" id="addSwirl">Add a swirl injector</button><button class="bt sm" id="addOri">Add an orifice injector</button></div>'; return; }
      const r = mx.auto('injector', 'injector', {}, 'Injector sizing', 'injector'), d = r.d;
      if (!d) { q('#injTbl').innerHTML = mx.note(r); } else if ((d.kind === 'orifice') !== (k === 'orifice')) { q('#injTbl').innerHTML = '<div class="empty">Calculating the injector</div>'; } else this.fill(d, k, p, r.busy);
      this.chug(t1, k); this.trade(t1); this.cold(); this.scan();
    },
    fill(d, k, p, busy) {
      const fl = d.fluids, f1 = T1_().feed;
      if (k === 'orifice') {
        q('#injTbl').innerHTML = mx.table(['Circuit', 'Holes', 'Hole ' + mx.umm(), 'Area mm²', 'C<sub>d</sub>', 'G kg/(m² s)', SY.dp + ' ' + ku('P'), SY.md + ' g/s'], d.elements.map(e => [H(e.circuit), e.n_holes, mx.mm(e.d_hole_mm, 3), fmt(e.A_total_mm2, 2), fmt(e.Cd, 2), fmt(e.G_kg_m2s, 0), kd('P', e.dp_design_bar * 1e5, 2), fmt(e.mdot * 1e3, 1)]));
        if (d.n2o_models && q('#n2oMod')) { const o = d.n2o_models, st = d.n2o_state || {}, mmax = Math.max(...['spi', 'hem', 'nhne'].map(m => o[m].G));
          q('#n2oMod').innerHTML = '<div id="n2oBars" style="padding:4px 6px"></div>' + mx.table(['Model', 'G kg/(m² s)', SY.md + ' g/s', 'against chosen'], ['spi', 'hem', 'nhne'].map(m => ({ cls: (engine.cfg.orifice_injector.n2o_model || 'nhne') === m ? 'sel' : '', cells: [m.toUpperCase() + ((engine.cfg.orifice_injector.n2o_model || 'nhne') === m ? ' (chosen)' : ''), fmt(o[m].G, 0), fmt(o[m].mdot_at_chosen_area * 1e3, 1), (o[m].mdot_ratio_to_chosen >= 1 ? '+' : '-') + fmt(Math.abs(o[m].mdot_ratio_to_chosen - 1) * 100, 1) + ' %'] })))
            + rTable('Inlet state', [[sub_('p', 'sat'), kd('P', st.p_sat, 1), ku('P'), 'n2o-feed'], [sub_('p', '2') + ' / ' + sub_('p', 'sat'), fmt(st.p2_over_psat, 2), '', 'n2o-eq'], [sub_('ρ', '1'), fmt(st.rho1, 0), 'kg/m³', 'n2o-eq'], ['Saturated inlet', st.inlet_saturated ? 'yes' : 'no', '', 'n2o-hazard']]);
          C.bars(q('#n2oBars'), ['spi', 'hem', 'nhne'].map((m, i) => ({ n: m.toUpperCase(), v: o[m].G, max: mmax * 1.05, c: ['--s1', '--s2', '--s3'][i], text: fmt(o[m].G / 1e3, 1) + ' t/(m² s)' })));
        }
        if (q('#orJets')) q('#orJets').innerHTML = jetTables(d.jets);
      } else {
        const rows = d.resized && d.resized.length ? d.resized : d.elements;
        q('#injTbl').innerHTML = mx.table(['Circuit', 'Nozzle R ' + mx.umm(), 'Inlets', 'Inlet r ' + mx.umm(), 'C<sub>d</sub>', SY.dp + ' ' + ku('P'), 'Cone °', SY.md + ' g/s'], rows.map(e => [H(e.circuit), mx.mm(e.R_n_mm, 3), e.n_inlets, mx.mm(e.r_in_mm, 3), fmt(e.Cd_friction, 3), kd('P', (e.dp_friction_bar || e.dp_design_bar) * 1e5, 2), fmt(e.full_cone_deg, 1), fmt(e.mdot_element * 1e3, 1)]))
          + '<div class="hint">' + d.n_elements + ' elements. ' + (d.source ? 'A finished injector, source: ' + H(d.source) + '. Measured values are used where they are given.' : d.resized && d.resized.length ? 'Sized with the friction model, so the delivered Δp equals the design Δp.' : 'Design Δp, no friction re-size.') + '</div>';
        const w = q('#injDraw'); if (w) { w.innerHTML = elementSVG(d, Math.max(300, w.clientWidth || 600)); }
        if (q('#injJets')) q('#injJets').innerHTML = jetTables(d.jets);
        if (q('#injSheets')) q('#injSheets').innerHTML = sheetTables(d);
        if (d.face && q('#injFace')) { const fd = q('#injFaceDraw'); fd.innerHTML = faceSVG(d.face, rows, Math.max(300, fd.clientWidth || 600)); q('#injFace').innerHTML = faceTables(d.face); }
        this.margin(d);
        if (q('#injSpray')) q('#injSpray').innerHTML = mx.table(['Circuit', 'Film ' + mx.umm(), 'Air core r ' + mx.umm(), 'C<sub>d</sub> inviscid', 'Δp with friction ' + ku('P')], rows.map(e => [H(e.circuit), mx.mm(e.film_mm, 3), mx.mm(e.air_core_r_mm, 3), fmt(e.Cd_inviscid, 3), kd('P', e.dp_friction_bar * 1e5, 2)]))
          + (!(d.resized && d.resized.length) && d.elements.some(e => isNum(e.dp_friction_bar) && isNum(e.dp_design_bar) && e.dp_friction_bar > e.dp_design_bar * 1.02) ? '<div class="hint">Wall friction raises the pressure drop these elements need at the design flow to ' + d.elements.map(e => kd('P', e.dp_friction_bar * 1e5, 1) + ' ' + ku('P')).join(' and ') + '. The sizing table above uses the design value ' + d.elements.map(e => kd('P', e.dp_design_bar * 1e5, 1)).join(' and ') + ' and has no friction re-size.</div>' : '')
          + (d.resized && d.resized.length && isNum(d.resized[0].outer_air_core_minus_post_mm) ? '<div class="hint">Outer air core minus the ' + p.oxName + ' post: ' + mx.mm(d.resized[0].outer_air_core_minus_post_mm, 2) + ' ' + mx.umm() + (d.resized[0].outer_air_core_minus_post_mm < 0 ? ' (negative: the fuel air core would touch the post)' : '') + '</div>' : '')
          + (d.residuals && d.residuals.length ? mx.table(['Held cold-flow residual', 'C<sub>d</sub> above the model %', p.oxName + ' ' + SY.dp + ' ' + ku('P'), 'Fuel ' + SY.dp + ' ' + ku('P'), 'Spare fuel ' + ku('P')], d.residuals.map(x => [H(x.residual), fmt(x.cd_over_pct, 1), kd('P', x.dp_ox_bar * 1e5, 2), kd('P', x.dp_fuel_bar * 1e5, 2), x.fuel_margin_bar != null ? kd('P', x.fuel_margin_bar * 1e5, 2) : '-'])) : '');
      }
      q('#results').innerHTML = rTable('Fluids at the injector', [[SY.pc, kd('P', fl.pc, 1), ku('P') + '(abs)', 'perf'], [SY.dp + ' ' + p.oxName, kd('P', fl.dp_ox, 2), ku('P'), 'injector'], [SY.dp + ' fuel', kd('P', fl.dp_fuel, 2), ku('P'), 'injector'], [p.oxName + ' T', kd('T', fl.T_ox, 0), ku('T'), 'injector'], ['Fuel T', kd('T', fl.T_fuel, 0), ku('T'), 'injector'], [p.oxName + ' density', fmt(fl.rho_ox, 0), 'kg/m³', 'injector'], ['Fuel density', fmt(fl.rho_fuel, 0), 'kg/m³', 'injector']])
        + rTable('Feed the injector needs', [['Fuel pressure' + (d.source ? ', from the feed block' : ''), kd('P', f1.fuel.injector_requirement, 1), ku('P') + '(abs)', 'feed'], [p.oxName + ' pressure' + (d.source ? ', from the feed block' : ''), kd('P', f1.ox.injector_requirement, 1), ku('P') + '(abs)', 'feed']].concat(d.source && d.geometry ? [['Fuel manifold with this injector', kd('P', d.geometry.circuits.fuel.manifold_pressure_bar * 1e5, 1), ku('P') + '(abs)', 'feed'], [p.oxName + ' manifold with this injector', kd('P', d.geometry.circuits.ox.manifold_pressure_bar * 1e5, 1), ku('P') + '(abs)', 'feed']] : []));
      q('#flags').innerHTML = mx.flags(d.flags);
      q('#injBanner').innerHTML = busy ? '<div class="hint">Sizing again</div>' : '';
    },
    chug(t1, k) {
      const r = mx.auto('stab', 'stability', {}, 'Chug screen', 'injector'), d = r.d, host = q('#ch-chug'); if (!host) return;
      if (!d) { host.innerHTML = mx.note(r); return; }
      const it = A.tk.injector, ic = it && it.d && it.d.chug, s = ic && isNum(ic.dp_fuel_over_pc) ? ic : d;           /* the injector's own pressure drops */
      const gm = d.gain_map || [], cur = s.dp_fuel_over_pc, xs = gm.map(g => g.dp_over_pc), ys = gm.map(g => Math.min(g.gain_sum, 12));
      C.chart(host, { h: 150, series: [{ n: 'Gain sum', c: '--s5', x: xs, y: ys }], xlo: xs[0], xhi: xs[xs.length - 1], ylo: 0, yhi: 12, limit: { y: 1, label: 'Gain sum 1' }, mark: { x: cur, y: Math.min(s.gain_sum, 12), label: fmt(s.gain_sum, 2) + ' now' }, dec: 1, xlab: 'Δp / pc', tipTitle: x => 'Δp/pc ' + fmt(x, 2), right: 24 });
      const a = d.acoustics || {};
      q('#chugTbl').innerHTML = rTable('Screen', [['Gain sum', fmt(s.gain_sum, 2), '', 'stability', s.unconditionally_stable ? 'solve' : 'warn'], [sub_('A', 'o') + ' (oxidiser)', fmt(s.A_o, 2), '', 'stability'], [sub_('B', 'f') + ' (fuel)', fmt(s.B_f, 2), '', 'stability'], ['Unconditionally stable', s.unconditionally_stable ? 'yes' : 'no', '', 'stability', s.unconditionally_stable ? 'solve' : 'warn']])
        + (a.modes ? mx.table(['Chamber mode', 'Hz'], Object.keys(a.modes).map(m => [m, fmt(a.modes[m], 0)])) + '<div class="hint">' + H(a.note || '') + '</div>' : '') + mx.flags(d.flags);
      const t = A.tk.injector; if (t && t.d) this.margin(t.d);
    },
    margin(d) {
      const host = q('#coaxChug'); if (!host || !d || !d.coax) return; const c = d.coax.chug;
      host.innerHTML = mx.table(['Sized element', oxN() + ' ' + SY.dp + ' ' + ku('P'), 'Fuel ' + SY.dp + ' ' + ku('P'), 'Gain sum', 'Margin', 'Largest lag ms'], c.cases.map(x => [H(x.case), kd('P', x.dp_ox_bar * 1e5, 2), kd('P', x.dp_fuel_bar * 1e5, 2), fmt(x.gain_sum, 2), fmt(x.margin, 2), isNum(x.max_total_lag_ms) ? fmt(x.max_total_lag_ms, 2) : 'any']));
    },
    trade(t1) {
      const f = t1.feed.fuel, pc = t1.perf.pc, jdp = T2_() && T2_().summary ? T2_().summary.jacket_dp : 0, host = q('#ch-trade'); if (!host) return;
      const base = f.injector_requirement - f.injector_dp + (jdp || 0), xs = [], ys = []; for (let x = 0.05; x <= 0.5001; x += 0.01) { xs.push(+x.toFixed(2)); ys.push(KIND.P.to(base + x * pc)); }
      const xmax = (f.delivery - base) / pc, cur = f.injector_dp / pc;
      C.chart(host, { h: 150, series: [{ n: 'Needed', c: '--s1', x: xs, y: ys }], xlo: 0.05, xhi: 0.5, unit: ku('P') + '(abs)', limit: { y: KIND.P.to(f.delivery), label: 'Delivery ' + kd('P', f.delivery, 1) + ' ' + ku('P') + '(abs)' }, vline: xmax > 0.05 && xmax < 0.5 ? { x: xmax, label: 'Highest ' + fmt(xmax, 2) } : null, mark: { x: cur, y: KIND.P.to(base + cur * pc), label: 'Now' }, xlab: 'Δp / pc', xfmt: t => fmt(t, 2), dec: 0, tipTitle: x => 'Δp/pc ' + fmt(x, 2), right: 24 });
    },
    cold() {
      const host = q('#ch-cold'); if (!host) return; const r = mx.auto('cold', 'cold_flow', { fuel_fluid: 'WATER', ox_fluid: 'WATER', dp_bar: [2, 4, 6, 8, 10, 12, 16, 20] }, 'Cold-flow prediction', 'injector');
      if (!r.d) { host.innerHTML = mx.note(r, 'about 10 s'); return; }
      const rows = r.d.rows, xs = rows.map(x => KIND.P.to(x.dp_bar * 1e5)), s = [];
      if (rows.some(x => isNum(x.fuel_injector_kg_s))) s.push({ n: 'Fuel circuit', c: '--s5', x: xs, y: rows.map(x => x.fuel_injector_kg_s) });
      if (rows.some(x => isNum(x.ox_injector_kg_s))) s.push({ n: oxN() + ' circuit', c: '--s1', x: xs, y: rows.map(x => x.ox_injector_kg_s) });
      if (rows.some(x => isNum(x.fuel_jacket_plus_injector_kg_s))) s.push({ n: 'Jacket + fuel', c: '--s2', x: xs, y: rows.map(x => x.fuel_jacket_plus_injector_kg_s), dash: '5 4' });
      C.chart(host, { h: 160, series: s, unit: 'kg/s', xlab: 'water, Δp ' + ku('P'), dec: 2, tipTitle: x => 'Δp ' + fmt(x, 1) + ' ' + ku('P'), right: 96 });
      q('#coldNote').textContent = 'Water, ' + kd('T', r.d.T, 0) + ' ' + ku('T') + '. ' + (A.frozen ? 'The Test mode Cold flow node compares it with the stand.' : 'Freeze as built (Make) to compare it with the stand in Test mode.') + rows.filter(x => x.jacket_ok === false).map(x => ' At ' + fmt(KIND.P.to(x.dp_bar * 1e5), 1) + ' ' + ku('P') + ': ' + x.reason + '.').join('');
    },
    scan() {
      const host = q('#injScanOut'); if (!host) return; const t = A.tk.injscan; if (!t) { host.innerHTML = '<div class="hint">Not run.</div>'; return; }
      if (t.busy) { host.innerHTML = emptyMsg('Sizing each count'); return; } if (t.err) { host.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      const d = t.d; if (!d) return;
      host.innerHTML = mx.table(['Elements', 'Nozzle R inner ' + mx.umm(), 'Nozzle R outer ' + mx.umm(), 'C<sub>d</sub> inner', 'C<sub>d</sub> outer', 'Air core clearance ' + mx.umm(), 'Gain sum'], Object.entries(d.scan).map(([n, x]) => { const a = x.resized[0] || x.elements[0], b = x.resized[1] || x.elements[1]; return [n, mx.mm(a.R_n_mm, 3), mx.mm(b.R_n_mm, 3), fmt(a.Cd_friction, 3), fmt(b.Cd_friction, 3), isNum(a.outer_air_core_minus_post_mm) ? mx.mm(a.outer_air_core_minus_post_mm, 2) : '-', x.chug ? fmt(x.chug.gain_sum, 2) : '-']; }));
    }
  };
  function sub_(a, b) { return a + '<sub>' + b + '</sub>'; }

  document.addEventListener('change', e => {
    const id = e.target.id; if (id !== 'oriFluid' && id !== 'oriSolve' && id !== 'oriCdm') return;
    const s = oriVal(); for (const i of qa('[data-ori]')) { const f = OF.find(x => x[0] === i.dataset.ori), v = Number(i.value); if (Number.isFinite(v)) s.v[f[0]] = f[2] ? KIND[f[2]].from(v) : v; }
    s[{ oriFluid: 'fluid', oriSolve: 'solve', oriCdm: 'cdm' }[id]] = e.target.value; delete A.tk.orifice; q('#oriIn').innerHTML = oriForm(); oriOut();
  });
  document.addEventListener('click', e => {
    if (e.target.closest('#oriRun')) oriRun();
    if (e.target.closest('#injScan')) {
      const counts = q('#injCounts').value.split(/[,\s]+/).filter(Boolean).map(Number), m = q('#injScanMsg');
      if (!counts.length || counts.length > 8 || counts.some(n => !Number.isInteger(n) || n < 1 || n > 200)) { m.textContent = 'Give up to 8 whole numbers, for example 2, 3, 4, 6.'; return; }
      if (kindOfInj() !== 'swirl') { m.textContent = 'The count scan is for swirl elements.'; return; } m.textContent = ''; A.injCounts = counts;
      delete A.tk.injscan; C.task('injscan', 'injector', { elements: counts }, { run: true, label: 'Element count scan', stage: 'injector' }); ST.injector.scan();
    }
    if (e.target.closest('#addSwirl')) { engine.edit('injector', { n_elements: 4, t_post: 0.0005 }); C.noteChange(); }
    if (e.target.closest('#addOri')) { const n2o = mx.prop().ox === 'N2O'; engine.edit('orifice_injector', { n_holes_ox: 24, n_holes_fuel: 24, cd_ox: n2o ? 0.66 : 0.7, cd_fuel: 0.7, n2o_model: 'nhne' }); C.noteChange(); }
    if (e.target.closest('#injToCold')) { if (!A.frozen) { C.log('Cold flow in Test mode needs a frozen copy. Use Freeze as built on the Make page.', 'w'); return; } C.setMode('test'); C.selectNode('T5'); }
  });
  C.injViz = { elementSVG, data: () => mx.auto('injector', 'injector', {}, 'Injector sizing', 'injector').d };
})(CAE);
