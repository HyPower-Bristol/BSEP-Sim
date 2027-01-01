// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 6 Injector, native. Every element type of injector/types.py and the orifice injector from the
   'injector' task, drawings included; chug screen and acoustics from 'stability'; cold-flow prediction from 'cold_flow'. The inspector rows are chosen from the propellants
   (C.ROWS.injector is rewritten whenever the design changes). Also loads first among the round-2 files, so it holds the small helpers the others use (C.mx). */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, wki, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, busyNote, T1_, T2_, el, cv } = C, ST = C.STAGE, SS = C.STATE;

  /* ---------- helpers shared by st_feed, st_make, st_vehicle, st_nozzle_ext ---------- */
  const mx = C.mx = {};
  /* a value over its limit, or a pressure that is short, is a fail: 'Needs input' is for an input that is missing */
  CHIPG.fail = '<svg viewBox="0 0 12 12" class="sg"><circle cx="6" cy="6" r="4.8" fill="none" stroke="currentColor" stroke-width="1.1"/><path d="M4.2 4.2l3.6 3.6M7.8 4.2L4.2 7.8" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>'; C.CHIPW.fail = 'Fail';
  mx.mm = (v, dp) => kd('Lmm', v * 1e-3, dp == null ? 2 : dp);
  mx.umm = () => ku('Lmm');
  mx.table = (cols, rows, o) => '<table class="q mt' + (o && o.cls ? ' ' + o.cls : '') + '"><tr class="gh">' + cols.map((c, i) => '<th' + (i ? ' class="n"' : '') + '>' + c + '</th>').join('') + '</tr>' + rows.map(r => '<tr' + (r.cls ? ' class="' + r.cls + '"' : '') + '>' + (r.cells || r).map((c, i) => '<td' + (i ? ' class="n"' : ' class="sy"') + '>' + c + '</td>').join('') + '</tr>').join('') + '</table>';
  /* what limits a result stands open. The rest of a long list, on how the model works, opens on a click */
  const LOUD = /NOT CHECKED|HARD START|UNVALIDATED|two-phase|cannot|too (small|large|close|short|long|hot)|exceed|short by/i;
  mx.flags = list => {
    const ul = l => (l.length ? '<ul class="flagl">' + l.map(f => '<li>' + H(C.unitText(f)) + '</li>').join('') + '</ul>' : ''), all = list || [], loud = all.filter(f => LOUD.test(f)), rest = all.filter(f => !LOUD.test(f)); if (rest.length < 3) return ul(all);
    return ul(loud) + '<details class="notes"' + (A.notesOpen ? ' open' : '') + '><summary>' + rest.length + ' notes on the model</summary>' + ul(rest) + '</details>';
  };
  document.addEventListener('toggle', e => { if (e.target.matches && e.target.matches('details.notes')) A.notesOpen = e.target.open; }, true);
  /* is the card on the screen: a card of a branch that is not open does no work */
  C.cardShown = id => { const e = q('#' + id); return !!(e && e.offsetParent); };
  /* a page that waits for a block or a switch: what it holds after that, and the way in. The main action of the branch is the same button, so on a branch page the one
     in the card is hidden (.mainact, st_more.css). A card with needx shows on its own branch only, never on the page of the whole stage */
  mx.startBox = (lead, items, btn) => '<div class="startbox"><div class="hint">' + lead + ':</div><ul>' + (items || []).map(i => '<li>' + i + '</li>').join('') + '</ul>' + (btn ? '<div class="act">' + btn + '</div>' : '') + '</div>';
  mx.startCard = (id, wkid, title, subt, lead, items, btn, first) => { const h = card(id, wkid, title, subt, mx.startBox(lead, items, btn)); return first ? h : h.replace('class="xyt"', 'class="xyt needx"'); };
  /* a task that runs when the page is shown; returns { t, d } where d is the last result (the previous one stays visible while a new one runs) */
  mx.auto = (id, name, params, label, stage, o) => { const t = C.task(id, name, params || {}, Object.assign({ run: true, label, stage }, o || {})); return { t, d: t ? (t.d || t.prev || null) : null, busy: !!(t && t.busy) }; };
  mx.note = (r, what) => (r.d ? '' : emptyMsg(r.t && r.t.err ? H(r.t.err) : 'Calculating' + (what ? ', ' + what : '')) + (r.t ? busyNote(r.t) : ''));
  mx.prop = () => { const o = engine.cfg.operating || {}, ox = o.oxidizer || 'LOX', fu = o.fuel || 'IPA'; return { ox, fuel: fu, water: o.fuel_water || 0, oxName: ox === 'LOX' ? 'LOx' : ox, fuelName: { IPA: 'IPA', ETHANOL: 'Ethanol', METHANE: 'Methane', RP1: 'RP-1' }[fu] || fu }; };
  mx.stand = () => !!(engine.cfg.feed);
  mx.setting = (pc, of) => { const o = engine.cfg.operating || {}, r = { pc, of }; if (mx.prop().ox === 'N2O' && isNum(o.ox_T)) r.ox_T = o.ox_T; return r; };
  /* a drawn dimension line on a small SVG; xs in chart pixels */
  mx.svg = (w, h, inner) => '<svg width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '" style="display:block">' + inner + '</svg>';

  /* ---------- the tree: the cut-back and swap page of the Nozzle stage (st_nozzle_ext.js). The branches of this stage are in state.js ---------- */
  { const g = SS.TREE.find(x => x.stage === 'nozzle'); if (g && !g.kids.some(k => k.id === '2.7')) g.kids.push({ id: '2.7', label: 'Cut-back and swap', sec: 'sec-ext' }); }

  /* ---------- inspector rows by propellant ---------- */
  const R = (k, lab, path, o) => Object.assign({ k, lab, path, kind: '', wk: 'injector' }, o);
  const kindOfInj = () => { const c = engine.cfg || {}; if ((c.operating || {}).fuel_water) return 'blend'; if (c.orifice_injector) return 'orifice'; if (c.injector) return 'swirl'; return 'none'; };
  const typeRows = p => {
    const t = typeOf(), e = (engine.cfg.injector || {}).element || {}, w = 'injector-types', E = (k, lab, f, o) => R('e_' + k, lab, 'injector.element.' + f, Object.assign({ opt: 1, wk: w }, o)), L = (k, lab, f, o) => R('l_' + k, lab, 'injector.layout.' + f, Object.assign({ kind: 'Lmm', dp: 3, opt: 1, wk: 'injector-layout' }, o)), mm3 = { kind: 'Lmm', dp: 3 }, deg = { unit: '°', dp: 4 };
    const swirl = s => [R('ni' + s, (s === 'o' ? p.oxName : 'Fuel') + ' inlets', 'injector.n_inlets_' + (s === 'o' ? 'ox' : 'fuel'), { int: 1 }), R('rb' + s, (s === 'o' ? p.oxName : 'Fuel') + ' inlet radius ratio', 'injector.rbar_in_' + (s === 'o' ? 'ox' : 'fuel'), { dp: 3 })], cone = R('cone', p.oxName + ' cone angle', 'injector.cone_ox_deg', { unit: '°', dp: 4, wk: 'injector-friction' });
    const cdo = E('cdo', 'C<sub>d</sub> ' + p.oxName, 'cd_ox', { dp: 3 }), cdf = E('cdf', 'C<sub>d</sub> fuel', 'cd_fuel', { dp: 3 }), ldo = E('ldo', p.oxName + ' hole length / diameter', 'l_over_d_ox', { dp: 3 }), ldf = E('ldf', 'Fuel hole length / diameter', 'l_over_d_fuel', { dp: 3 }), n2 = p.ox === 'N2O' ? [E('n2m', 'N2O flow model', 'n2o_model', { type: 'choice', wk: 'n2o-eq' })] : [], mid = E('mid', 'Propellant in the middle', 'center', { type: 'choice' }), ann = E('ann', 'Annulus length', 'annulus_length', mm3);
    const imp = [E('inc', 'Included angle', 'included_angle_deg', deg), E('fl', 'Free length / diameter', 'free_length_over_d', { dp: 3 })], sp = lab => E('sp', lab, 'spacing', mm3);
    const own = { single_swirl: [cone].concat(swirl('o'), [cdf, ann]), simplex_swirl: [cone, E('cf', 'Fuel cone angle', 'cone_fuel_deg', deg)].concat(swirl('o'), swirl('f'), [sp('Nozzle spacing')]), shear_coax: [mid, cdo, cdf, e.center === 'fuel' ? ldf : ldo, ann], showerhead: [E('no', p.oxName + ' holes per element', 'n_holes_ox', { int: 1 }), E('nf', 'Fuel holes per element', 'n_holes_fuel', { int: 1 }), cdo, cdf, ldo, ldf, sp('Hole spacing')],
      pintle: [mid, cdo, cdf, E('pd', 'Pintle diameter', 'pintle_diameter', mm3), E('pw', 'Pintle wall', 'pintle_wall', mm3), E('np', 'Ports (blank: open gap)', 'n_ports', { int: 1 }), E('ps', 'Port shape', 'port', { type: 'choice', noVar: isNum(e.blockage) ? 1 : 0 }), E('bl', 'Slot blockage', 'blockage', { dp: 3 }), E('pa', 'Port angle', 'port_angle_deg', deg), E('sk', 'Skip distance', 'skip_distance', mm3), ann] }[t]
      || [cdo, cdf, ldo, ldf].concat(imp, /^like/.test(t) ? [E('cant', 'Cant between the fans', 'cant_deg', deg), sp('Fan spacing')] : t === 'unlike_doublet' ? [E('ao', p.oxName + ' jet angle', 'angle_ox_deg', deg)] : [E('out', 'Outer jets', 'outer', { type: 'choice' })]);
    return own.concat(n2, t === 'shear_coax' || t === 'single_swirl' ? [L('rec', 'Post recess', 'recess'), L('pw', 'Post wall', 'post_wall')] : [], [L('tol', 'Machining tolerance ±', 'tolerance'), L('mh', 'Smallest hole', 'min_hole', t === 'pintle' ? { noVar: 1 } : {}), L('plt', 'Plate thickness', 'plate_thickness', { noVar: 1 }), L('pld', 'Plate outer diameter', 'plate_outer_diameter')]);
  };
  const syncRows = () => {
    if (!engine.cfg || !C.ROWS) return; const p = mx.prop(), kd_ = kindOfInj(), rows = C.ROWS.injector;
    const dp = [R('dpf', 'Fuel injector ' + SY.dp + ' / ' + SY.pc, 'feed.dp_inj_over_pc_fuel', { dp: 3 }), R('dpo', p.oxName + ' injector ' + SY.dp + ' / ' + SY.pc, 'feed.dp_inj_over_pc_ox', { dp: 3 })];
    let want;
    if (kd_ === 'orifice') want = [R('nho', 'Holes, ' + p.oxName, 'orifice_injector.n_holes_ox', { int: 1, req: 1, wk: 'orifice' }), R('nhf', 'Holes, ' + p.fuelName.toLowerCase(), 'orifice_injector.n_holes_fuel', { int: 1, req: 1, wk: 'orifice' }),
      R('cdo', 'C<sub>d</sub> ' + p.oxName, 'orifice_injector.cd_ox', { dp: 3, wk: 'orifice' }), R('cdf', 'C<sub>d</sub> ' + p.fuelName.toLowerCase(), 'orifice_injector.cd_fuel', { dp: 3, wk: 'orifice' })]
      .concat(p.ox === 'N2O' ? [R('n2m', 'N2O flow model', 'orifice_injector.n2o_model', { type: 'choice', wk: 'n2o-eq' })] : []).concat(dp);
    else if (typed()) want = [R('n', 'Elements', 'injector.n_elements', { int: 1, req: 1 })].concat(dp, typeRows(p));
    else if (kd_ === 'swirl') want = [R('n', 'Elements', 'injector.n_elements', { int: 1, req: 1 })].concat(dp, [R('tp', p.oxName + ' post wall', 'injector.t_post', { kind: 'Lmm', dp: 3 }), R('cone', p.oxName + ' cone angle', 'injector.cone_ox_deg', { unit: '°', dp: 4, wk: 'injector-friction' }),
      R('nio', p.oxName + ' inlets', 'injector.n_inlets_ox', { int: 1 }), R('nif', 'Fuel inlets', 'injector.n_inlets_fuel', { int: 1 }), R('rbo', p.oxName + ' inlet radius ratio', 'injector.rbar_in_ox', { dp: 3 }), R('rbf', 'Fuel inlet radius ratio', 'injector.rbar_in_fuel', { dp: 3 }),
      R('rec', 'Post recess', 'injector.layout.recess', { kind: 'Lmm', dp: 3, opt: 1, wk: 'injector-coax' }), R('pw', p.oxName + ' post tip wall', 'injector.layout.post_wall', { kind: 'Lmm', dp: 3, opt: 1, wk: 'injector-layout' }), R('tol', 'Machining tolerance ±', 'injector.layout.tolerance', { kind: 'Lmm', dp: 3, opt: 1, wk: 'injector-coax' }),
      R('emx', 'Element mixing efficiency', 'injector.layout.mixing_efficiency', { dp: 3, opt: 1, wk: 'injector-wall' }), R('plt', 'Plate thickness', 'injector.layout.plate_thickness', { kind: 'Lmm', dp: 2, opt: 1, noVar: 1, wk: 'injector-layout' }), R('pld', 'Plate outer diameter', 'injector.layout.plate_outer_diameter', { kind: 'Lmm', dp: 2, opt: 1, wk: 'injector-layout' })]);
    else want = dp;
    want = want.concat(C.faceRows || [], C.plateRows || []);          // injector face rows (r13_models.js), plate and dome (st_injplate.js)
    const sig_ = a => a.map(r => r.k + r.path + r.lab + (r.noVar || '')).join('|');
    if (kd_ !== 'orifice' && kd_ !== 'none' && kd_ !== 'blend') { const hf = (engine.cfg.injector || {}).high_frequency || {}, F = (k, lab, path, o) => R('hf' + k, lab, 'injector.high_frequency.' + path, Object.assign({ wk: 'high-frequency' }, o));
      const alone = other => (typeOf() === 'pintle' && hf[other] == null ? { noVar: 1 } : {});      /* no response is held for a pintle: one of the two on its own moves nothing */
      want = want.concat([F('n', 'Interaction index n', 'n', Object.assign({ dp: 3, opt: 1 }, alone('tau'))), F('t', 'Sensitive time lag', 'tau', Object.assign({ dp: 6, opt: 1, unit: 's' }, alone('n')))], hf.cavity ? [F('ca', 'Cavity open area / face', 'cavity.area_fraction', { dp: 3 }), F('cd', 'Cavity depth', 'cavity.depth', { kind: 'Lmm', dp: 2 }), F('ch', 'Cavity sound speed', 'cavity.sound_speed', { dp: 0, opt: 1, unit: 'm/s' })] : [],
        hf.baffle ? [F('bn', 'Baffle blades', 'baffle.blades', { int: 1 }), F('bl', 'Baffle length', 'baffle.length', { kind: 'Lmm', dp: 2 })] : []); }
    if (sig_(want) !== sig_(rows)) { rows.length = 0; want.forEach(r => rows.push(r)); }
  };
  C.syncInjRows = syncRows;
  syncRows();
  ['load', 'edit', 'tier1'].forEach(ev => { try { engine.on(ev, syncRows); } catch (e) { } });
  /* the 'an injector block' need is true for the swirl block only; an orifice block counts too (read by C.needs) */

  /* ---------- the drawings: SVG made by the server from the geometry block alone (injector/drawing.py). Lengths are shown in the chosen unit ---------- */
  const drawn = svg => String(svg || '').replace(/<tspan data-mm="([-\d.e+]+)" data-dp="(\d)">[^<]*<\/tspan>/g, (m, v, dp) => '<tspan>' + mx.mm(+v, +dp) + ' ' + mx.umm() + '</tspan>').replace('<svg ', '<svg style="display:block;max-width:100%;height:auto" ');
  const elementSVG = d => (d && d.drawing ? d.drawing.section.map(drawn).join('') : '');
  const elementDrawing = d => (d && d.drawing ? '<div style="display:flex;flex-wrap:wrap;gap:8px">' + elementSVG(d) + drawn(d.drawing.element) + '</div>' + (d.drawing.notes.length ? '<div class="hint">' + H(d.drawing.notes.join('. ')) + '.</div>' : '') : '');

  /* ---------- element types ---------- */
  const TYPES = { coax_swirl: 'Bi-swirl coaxial', single_swirl: 'Single-swirl coaxial', simplex_swirl: 'Simplex swirl pair', shear_coax: 'Shear coaxial', like_doublet: 'Like doublet pair', like_triplet: 'Like triplet pair', unlike_doublet: 'Unlike doublet', unlike_triplet: 'Unlike triplet', unlike_pentad: 'Unlike pentad', showerhead: 'Showerhead', pintle: 'Pintle', orifice: 'Plain orifice, holes only' };
  const typeOf = () => { const c = engine.cfg || {}; return c.orifice_injector ? 'orifice' : c.injector ? c.injector.type || 'coax_swirl' : ''; };
  const typed = () => !!typeOf() && !['coax_swirl', 'orifice'].includes(typeOf());
  /* types this propellant pair can be sized with: the swirl model needs a liquid whose viscosity is held */
  const typesFor = p => Object.keys(TYPES).filter(t => (t === 'coax_swirl' ? p.ox === 'LOX' && ['IPA', 'ETHANOL'].includes(p.fuel) : t === 'simplex_swirl' ? p.ox === 'LOX' && p.fuel !== 'METHANE' : t === 'single_swirl' ? p.ox === 'LOX' : true));
  /* a whole valid block with start values for one type: the numbers are a place to start from and every one is an input on this page */
  function typeBlock(t) {
    const c = engine.cfg, old = c.injector || {}, t1 = T1_(), bore = t1 && t1.geometry && isNum(t1.geometry.r_c) ? 2 * t1.geometry.r_c : 0.06, lay = Object.assign({}, old.layout || {});
    if (t === 'orifice') { const n2o = mx.prop().ox === 'N2O'; return { orifice_injector: { n_holes_ox: 24, n_holes_fuel: 24, cd_ox: n2o ? 0.66 : 0.7, cd_fuel: 0.7, n2o_model: 'nhne' }, injector: null }; }
    const cd = { cd_ox: 0.7, cd_fuel: 0.7 }, imp = Object.assign({ included_angle_deg: 60, free_length_over_d: 6 }, cd), b = { type: t, n_elements: t === 'pintle' ? 1 : old.type === 'pintle' ? 4 : old.n_elements || 4 };
    if (t === 'coax_swirl') b.t_post = old.t_post || 0.0005;
    else if (t === 'single_swirl') b.element = { cd_fuel: 0.7 };
    else if (t === 'simplex_swirl') b.element = { cone_fuel_deg: 90 };
    else if (t === 'pintle') b.element = Object.assign({ center: 'ox', pintle_diameter: +(bore / 4).toPrecision(2), n_ports: 16, port: 'slot', blockage: 0.5, port_angle_deg: 90 }, cd);
    else if (t === 'showerhead') b.element = Object.assign({ n_holes_ox: 2, n_holes_fuel: 2 }, cd);
    else if (t === 'shear_coax') b.element = Object.assign({ center: 'ox' }, cd);
    else b.element = Object.assign(t === 'unlike_triplet' || t === 'unlike_pentad' ? { outer: 'ox' } : {}, imp);
    if ((t === 'shear_coax' || t === 'single_swirl') && !lay.post_wall) lay.post_wall = 0.0005;
    for (const k in lay) if (lay[k] == null) delete lay[k];
    if (Object.keys(lay).length) b.layout = lay;
    return { injector: b, orifice_injector: null };
  }
  C.injTypeBlock = typeBlock;
  /* the server moves the start values of a type until its layout checks pass (injector/start.py). The answer is dropped if the block was edited meanwhile */
  const blockNow = () => JSON.stringify(engine.cfg.injector);
  function fitStart() {
    const held = blockNow(), type = typeOf(); A.injFit = null; if (!type || type === 'orifice') return; delete A.tk.injstart;
    C.task('injstart', 'injector_start', {}, { run: true, label: 'Injector start values', done: d => {
      if (blockNow() !== held) return;
      if (d.changes.length) { const b = JSON.parse(held); d.changes.forEach(c => { (c.input === 'n_elements' || c.input === 'rbar_in_fuel' ? b : (b.element = b.element || {}))[c.input] = c.new; }); engine.edit({ injector: b }); C.noteChange(); }
      A.injFit = Object.assign({ held: blockNow() }, d); paintFit(); } });
  }
  const fitText = () => { const f = A.injFit; if (!f || !engine.cfg || f.held !== blockNow()) return '';
    const l = f.changes.map(c => c.name + ' ' + (c.old == null ? '' : 'from ' + c.old + ' ') + 'to ' + c.new).join(', ');
    return l ? '<div class="note">Start values changed so that the elements fit: ' + H(l) + '.</div>' : f.failed.length ? '<div class="note warn">No start values were found that fit. ' + f.failed.map(c => H(c.name[0].toUpperCase() + c.name.slice(1) + (c.fix ? ': ' + c.fix : ' fails'))).join('. ') + '.</div>' : ''; };
  const paintFit = () => qa('.injFit').forEach(e => { e.innerHTML = fitText(); });
  /* inputs of a type that still hold the start value the type list gave them, by comparison with a fresh start block */
  const START = { cd_ox: 'C<sub>d</sub> oxidiser', cd_fuel: 'C<sub>d</sub> fuel', pintle_diameter: 'pintle diameter', n_ports: 'ports', blockage: 'slot blockage', n_holes_ox: 'oxidiser holes', n_holes_fuel: 'fuel holes', cone_fuel_deg: 'fuel cone angle', post_wall: 'post wall' };
  const startsLeft = () => {
    if (!typed()) return []; const i = engine.cfg.injector, s = Object.assign({}, typeBlock(typeOf()).injector.element, /^(shear_coax|single_swirl)$/.test(typeOf()) ? { post_wall: 0.0005 } : {}), now = Object.assign({}, i.element || {}, { post_wall: (i.layout || {}).post_wall });
    return Object.keys(START).filter(k => isNum(s[k]) && isNum(now[k]) && Math.abs(s[k] - now[k]) < 1e-9);
  };
  C.injStartsLeft = startsLeft;
  const startNote = () => { const l = startsLeft(); return l.length ? '<div class="note warn" id="injStarts">Start values, not design values: ' + l.map(k => START[k]).join(', ') + '. Replace them with your own.</div>' : ''; };
  const typeSelect = () => { const p = mx.prop(), cur = typeOf(), l = typesFor(p); if (cur && !l.includes(cur)) l.unshift(cur); return '<div class="act"><label>Element type <select class="txt" id="injType">' + (cur ? '' : '<option value="" selected disabled>choose</option>') + l.map(t => '<option value="' + t + '"' + (t === cur ? ' selected' : '') + '>' + TYPES[t] + '</option>').join('') + '</select></label>' + (typed() ? wk('injector-types', 'relations and limits') : '') + '</div>' + '<div class="injFit">' + fitText() + '</div>' + startNote(); };

  /* ---------- plain orifice calculator (task 'orifice'): any fluid, needs no injector block ---------- */
  const OF = [['mdot', 'Total flow', 'M', '0.5'], ['d', 'Hole diameter', 'Lmm', '1'], ['n', 'Holes', '', '24'], ['p_up', 'Inlet pressure, abs', 'P', '40e5'], ['p_down', 'Outlet pressure, abs', 'P', '30e5'], ['T', 'Inlet temperature', 'T', '293.15'], ['cd', '<span>C<sub>d</sub></span>', '', '0.7'], ['l_over_d', 'Length / diameter', '', '5']];
  C.orificeKind = k => { const f = OF.find(x => x[0] === k); return f ? f[2] : null; };
  const oriVal = () => A.ori || (A.ori = { fluid: 'water', solve: 'd', cdm: 'l_over_d', v: Object.fromEntries(OF.map(f => [f[0], +f[3]])) });
  const oriShow = f => { const v = oriVal().v[f[0]]; return !isNum(v) ? '' : String(+(f[2] ? KIND[f[2]].to(v) : v).toPrecision(6)); };
  function oriForm() {
    const s = oriVal(), sel = (id, opts, cur) => '<select class="txt" id="' + id + '">' + opts.map(o => '<option value="' + o[0] + '"' + (o[0] === cur ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select>';
    const skip = [s.solve === 'd' ? 'd' : 'mdot', s.cdm === 'cd' ? 'l_over_d' : 'cd'];
    return '<div class="act"><label>Fluid ' + sel('oriFluid', ['water', 'IPA', 'ethanol', 'LOX', 'N2O', 'methane', 'RP1', 'Nitrogen', 'Helium'].map(x => [x, x]), s.fluid) + '</label><label>Find ' + sel('oriSolve', [['d', 'hole diameter'], ['mdot', 'mass flow']], s.solve) + '</label><label><span>C<sub>d</sub></span> ' + sel('oriCdm', [['l_over_d', 'from length / diameter'], ['cd', 'given']], s.cdm) + '</label></div>'
      + '<div class="act">' + OF.filter(f => !skip.includes(f[0])).map(f => '<label>' + f[1] + (f[2] ? ' ' + ku(f[2]) : '') + ' <input class="txt" data-ori="' + f[0] + '" value="' + oriShow(f) + '" style="width:80px"></label>').join('') + '<button class="bt sm def mainact" id="oriRun">Size</button><span class="hint" id="oriMsg"></span></div>';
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
    const c = d.coax; if (!c) return ''; const s = c.sheets, n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-'), t = c.tolerance, w = 'injector-coax';
    const sheets = rTable('Where the sheets meet', [['Recess', isNum(s.recess_mm) ? mx.mm(s.recess_mm, 2) : 'not given', isNum(s.recess_mm) ? mx.umm() : '', w], ['Recess to reach the outer wall', mx.mm(s.collision_length_mm, 2), mx.umm(), w]]
      .concat(isNum(s.recess_mm) ? [['Recess number', n(s.recess_number, 2), '', w], ['Sheets meet', s.mixing || '-', '', w]] : [], [['Inner film', mx.mm(s.inner_film_mm, 3), mx.umm(), w], ['Outer film', mx.mm(s.outer_film_mm, 3), mx.umm(), w]]));
    const worst = t.worst_case ? rTable('With ' + mx.mm(t.tolerance_mm, 3) + ' ' + mx.umm() + ' on every dimension', [[oxN() + ' flow, worst case', '±' + fmt(t.worst_case.ox.flow_pct, 1), '%', w], ['Fuel flow, worst case', '±' + fmt(t.worst_case.fuel.flow_pct, 1), '%', w], ['Mixture ratio', fmt(t.of_low, 3) + ' to ' + fmt(t.of_high, 3), '', w]]) : '';
    const dp = mx.table(['Circuit', SY.dp + ' as designed, ' + ku('P'), 'with the held C<sub>d</sub> error, ' + ku('P')], c.dp.map(r => [H(r.circuit), kd('P', r.design_bar * 1e5, 2), isNum(r.with_error_low_bar) ? kd('P', r.with_error_low_bar * 1e5, 2) + ' to ' + kd('P', r.with_error_high_bar * 1e5, 2) : 'measured']));
    return sheets + dp + worst + mx.flags(c.flags);
  }
  /* the cone angle of each sheet, and the flow a machining error moves, as bars */
  function sheetBars(d) {
    const h = q('#shBars'); if (!h) return; const c = d.coax; if (!c) { h.innerHTML = ''; return; } const a = c.sheets.angles_full_deg, t = c.tolerance.sensitivity, top = Math.max(...t.map(r => Math.abs(r.flow_pct_per_0p01mm)));
    h.innerHTML = '<div class="sub2">Full cone angle</div><div id="shAng"></div><div class="sub2">Flow change per +' + C.mmT(0.01, 2) + '</div><div id="shTol"></div>';
    C.bars(q('#shAng'), [['Inner sheet', a.inner_exit, '--s1'], ['Outer sheet', a.outer_exit, '--s5'], ['Inner, past the fuel nozzle', a.inner_through_outer_nozzle, '--s1'], ['Merged outside, unvalidated', a.combined_outside, '--axis'], ['Mixed inside, unvalidated', a.mixed_inside, '--axis']].filter(r => isNum(r[1])).map(r => ({ n: r[0], v: r[1], max: 180, c: r[2], text: fmt(r[1], 0) + '°' })));
    C.bars(q('#shTol'), t.map(r => ({ n: r.circuit.replace(/ \(.*/, '').replace(/^f/, 'F') + ', ' + r.dimension, v: Math.abs(r.flow_pct_per_0p01mm), max: top || 1, c: /fuel/i.test(r.circuit) ? '--s5' : '--s1', text: (r.flow_pct_per_0p01mm < 0 ? '−' : '+') + fmt(Math.abs(r.flow_pct_per_0p01mm), 2) + ' %' })));
  }
  /* the advice of a layout check with the name of the input in place of its key in the design file */
  const BOXES = ['injDraw', 'n2oMod', 'orJets', 'injJets', 'injSpray', 'shBars', 'injSheets', 'injFaceDraw', 'injFace', 'wgBars', 'injWallGas', 'boilBars', 'injBoil', 'injHf', 'ch-hf', 'cdaTbl', 'results'];
  const named = t => t.replace(/\b(?:injector|layout)\.[\w.]*\w/g, k => { const p = k.replace(/^layout/, 'injector.layout'), r = C.ROWS.injector.find(x => x.path === p); return r ? r.lab.replace(/<[^>]*>/g, '').toLowerCase().replace(/^lox/, 'LOx') : k; });
  function faceTables(f) {
    const w = 'injector-layout';
    return mx.table(['Check', 'Value, ' + mx.umm(), 'Needed, ' + mx.umm(), 'Result'], f.checks.map(c => ({ cls: c.ok ? '' : 'sel', cells: [H(c.name) + (c.fix ? '<div class="hint">' + H(named(c.fix)) + '</div>' : ''), c.unit ? mx.mm(c.value, 2) : String(+(+c.value).toFixed(2)), c.unit ? mx.mm(c.limit, 2) : String(c.limit), c.ok ? 'pass' : 'fail'] })))
      + rTable('Layout', [['Can be built', f.buildable ? (f.incomplete.length ? 'checks held pass' : 'yes') : 'no', '', w, f.buildable ? 'solve' : 'warn'], ['Elements', f.elements.length + ' on ' + f.rings.length + (f.rings.length === 1 ? ' ring' : ' rings'), '', w], ['Element body diameter', mx.mm(2 * f.body_radius_mm, 2), mx.umm(), w], ['Chamber bore', mx.mm(f.chamber_bore_d_mm, 2), mx.umm(), w]])
      + (f.incomplete.length ? '<div class="hint">Not given, so not checked: ' + H(f.incomplete.join(', ')) + '. Igniter, pressure port and seal grooves go under injector.layout in the design file.</div>' : '') + mx.flags(f.notes);
  }

  /* ---------- mixing figures of the other element types ---------- */
  const MIX = { elverum_morey: ['Mixing criterion, Elverum and Morey', { value: ['Criterion value', 3], target: ['Best value', 3], ratio: ['Value over best', 3], best_of: ['O/F these holes mix best at', 3], best_dp_fuel_over_pc: ['Fuel ' + SY.dp + '/' + SY.pc + ' that meets it', 3], diameter_ratio_center_outer: ['Hole diameter ratio, as sized', 3], diameter_ratio_best: ['Hole diameter ratio, best', 3], diameter_ratio_best_sp8089: ['Hole diameter ratio, SP-8089', 3] }],
    coaxial: ['Between the coaxial streams', { velocity_ratio: ['Velocity ratio, annulus over middle', 3], momentum_flux_ratio: ['Momentum flux ratio, annulus over middle', 3], weber: ['Weber number', 0], gap_over_bore: ['Annulus gap over post bore', 3], recess_over_bore: ['Recess over post bore', 3], burick: ['Burick mixing group, lbm²/(ft⁵ s)', 0] }],
    pintle: ['Pintle', { total_momentum_ratio: ['Total momentum ratio, ports over annulus', 3], blockage: ['Blockage', 3], spray_half_angle_deg: ['Spray half-angle, unvalidated, °', 1], skip_over_diameter: ['Skip distance over diameter', 3], slot_balance: ['Slot momentum balance', 3], cross_influence_mm: ['Cross-influence length that balances it, mm', 3] }] };
  const mixTables = m => Object.keys(m || {}).filter(k => m[k] && MIX[k]).map(k => rTable(MIX[k][0], Object.keys(MIX[k][1]).filter(f => isNum(m[k][f])).map(f => [MIX[k][1][f][0], fmt(m[k][f], MIX[k][1][f][1]), '', 'injector-types']))).join('');

  /* ---------- jet table: velocity, momentum ratio and cone angle of each circuit ---------- */
  /* stream-tube gas at the chamber wall (injector/wall_mixture.py) */
  const wallGas = g => {
    if (!g) return ''; if (!g.wall) return mx.flags(g.flags);
    const T = v => kd('T', v, 0), walls = [].concat(...g.wall.map(w => (w.walls || []).map(s => [H(w.name), H(s.place), fmt(s.q_over_mixed, 2), T(s.T_wall_mixed_K), T(s.T_wall_K)])));
    return mx.table(['Ring', 'Radius, ' + mx.umm(), 'Oxidiser share, %', 'Fuel share, %', 'O/F'], g.rings.map(r => [r.n + (r.n === 1 ? ' element' : ' elements'), mx.mm(r.radius_mm, 2), fmt(r.ox_share * 100, 1), fmt(r.fuel_share * 100, 1), fmt(r.of, 3)]))
      + mx.table(['Gas', 'O/F', 'Temperature, ' + ku('T')], [['Fully mixed', fmt(g.of, 3), T(g.T_gas_mixed_K)]].concat(g.wall.map(w => ({ cls: w.at_wall ? 'sel' : '', cells: [H(w.name) + (w.at_wall ? ', at the wall' : ''), fmt(w.of, 3), w.error ? 'not computed' : T(w.T_gas_K)] }))))
      + (walls.length ? mx.table(['Wall beside', 'Place', 'Heat flux over mixed gas', 'Wall now, ' + ku('T'), 'Wall with this gas, ' + ku('T')], walls) : '') + mx.flags(g.flags);
  };
  /* sensitive time lag against the chamber's acoustic modes, cavities and baffles (stability/high_frequency.py) */
  const HFW = { grows: 'grows', 'may grow': 'may grow', decays: 'decays' };
  const highFreq = h => {
    if (!h) return ''; if (!h.modes.length) return mx.flags(h.flags);
    const c = h.combustion, known = isNum(c.n) && isNum(c.tau_ms), cav = h.modes.some(m => m.cavity), n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-');
    return (known ? rTable('Combustion response', [['Interaction index <span class="i">n</span>', fmt(c.n, 2), '', 'high-frequency'], ['Sensitive time lag', fmt(c.tau_ms, 3), 'ms', 'high-frequency'], ['Most sensitive frequency', fmt(c.sensitive_hz, 0), 'Hz', 'high-frequency'], ['Source', H(c.source), '', 'high-frequency']]) : '')
      + mx.table(['Mode', 'Hz', 'Least <span class="i">n</span> that grows', 'at lag, ms'].concat(known ? ['Limit <span class="i">n</span> at this lag', 'Result, unvalidated'] : []),
        h.modes.map(m => { return { cls: m.result === 'grows' ? 'sel' : '', cells: [m.mode, fmt(m.f_hz, 0), fmt(m.n_min, 2), fmt(m.tau_min_ms, 3)].concat(known ? [n(m.n_limit, 2), HFW[m.result]] : []) }; }))
      + (known ? '<div class="hint">May grow: within the ±' + fmt(c.spread * 100, 0) + ' % range of <span class="i">n</span> and lag, or in a later zone of the lag that the chart does not draw.</div>' : '')
      + (cav ? mx.table(['With the acoustic cavities, unvalidated', 'Damping, 1/s', 'Tuned depth, ' + mx.umm(), 'Least <span class="i">n</span> that grows'].concat(known ? ['Result'] : []), h.modes.map(m => { const v = m.cavity || {}; return [m.mode, n(v.damping_per_s, 0), mx.mm(v.tuned_depth_mm, 1), n(v.n_min, 2)].concat(known ? [HFW[v.result] || '-'] : []); })) : '')
      + mx.table(['Injector flow oscillation over pressure oscillation', oxN(), 'Fuel', 'Sum'].concat(known ? ['Part of the sum that would make it grow'] : []), h.modes.map(m => { const r = m.injector_response; return [m.mode, fmt(r.ox, 2), fmt(r.fuel, 2), fmt(r.total, 2)].concat(known ? [r.share_to_grow > 1 ? 'more than all' : fmt(r.share_to_grow, 2)] : []); }))
      + (h.baffle ? mx.table(['Baffle rule, ' + h.baffle.blades + (h.baffle.blades === 1 ? ' blade' : ' blades'), 'Value', 'Wanted', 'Met', 'Source'], h.baffle.checks.map(x => [H(x.check), fmt(x.value, 2), H(x.limit), x.ok ? 'yes' : 'no', H(x.source)])) : '') + mx.flags(h.flags);
  };
  const highFreqChart = h => {
    const host = q('#ch-hf'); if (!host || !h || !h.modes.length) return; const c = h.combustion, top = 4, cols = ['--s1', '--s2', '--s3', '--s4', '--s5', '--ink2'];
    const hi = Math.max(...h.modes.map(m => Math.max(...m.curve.tau_ms.filter((t, i) => m.curve.n[i] <= top))), isNum(c.tau_ms) ? c.tau_ms * 1.1 : 0);
    C.chart(host, { h: 190, series: h.modes.map((m, i) => ({ n: m.mode, c: cols[i % 6], x: m.curve.tau_ms, y: m.curve.n.map(v => (v <= top ? v : null)) })), xlo: 0, xhi: hi, ylo: 0, yhi: top, mark: isNum(c.n) && isNum(c.tau_ms) ? { x: c.tau_ms, y: Math.min(c.n, top), label: 'This injector' } : null, xlab: 'sensitive time lag ms', unit: 'n', dec: 1, xfmt: t => fmt(t, 2), tipTitle: x => fmt(x, 3) + ' ms', right: 40, sync: false });
  };
  /* every pressure drop of the element, each with the discharge coefficient behind it (injector/drops.py) */
  const dropTable = d => { const r = d.pressure_drops || [], c = v => (isNum(v) ? fmt(v, 3) : '-'); return r.length ? mx.table(['Pressure drop at the design flow', oxN() + ' C<sub>d</sub>', oxN() + ', ' + ku('P'), 'Fuel C<sub>d</sub>', 'Fuel, ' + ku('P')], r.map(x => ({ cls: x.key === 'friction' ? 'sel' : '', cells: [H(x.name), c(x.cd_ox), kd('P', x.dp_ox_bar * 1e5, 2), c(x.cd_fuel), kd('P', x.dp_fuel_bar * 1e5, 2)] }))) + '<ul class="flagl">' + r.map(x => '<li>' + H(x.name + ': ' + x.note) + '</li>').join('') + '</ul>' : ''; };
  const exitCone = (d, i) => { const e = ((d.jets || {}).circuits || [])[i]; return e && isNum(e.full_cone_deg) ? fmt(e.full_cone_deg, 1) : '-'; };
  function jetTables(j) {
    if (!j) return ''; const sw = j.kind === 'swirl', cones = !sw && j.circuits.some(e => isNum(e.full_cone_deg)), drops = j.circuits.some(e => isNum(e.drop_mass_median_um)), n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-');
    const head = sw ? ['Circuit', 'Velocity, m/s', 'Axial, m/s', 'Tangential, m/s', 'Cone at exit, °', 'Momentum, ' + ku('F')] : ['Circuit', 'Velocity, m/s', 'Ideal velocity, m/s', 'Momentum, ' + ku('F')].concat(cones ? ['Cone at exit, °'] : [], drops ? ['Mass median drop, µm, unvalidated'] : []);
    const rows = j.circuits.map(e => [H(e.circuit), n(e.velocity, 1)].concat(sw ? [n(e.velocity_axial, 1), n(e.velocity_tangential, 1), n(e.full_cone_deg, 1)] : [fmt(e.velocity_ideal, 1)], [isNum(e.momentum_rate_N) ? kd('F', e.momentum_rate_N, 3) : '-'], cones ? [n(e.full_cone_deg, 1)] : [], drops ? [n(e.drop_mass_median_um, 0)] : []));
    return mx.table(head, rows) + rTable('Between the circuits', [['Momentum ratio, ox over fuel', n(j.momentum_ratio_ox_fuel, 3), '', 'injector-jets']].concat(sw ? [['Axial momentum ratio, ox over fuel', n(j.momentum_ratio_axial_ox_fuel, 3), '', 'injector-jets']] : [], [['Momentum flux ratio, fuel over ox', n(j.momentum_flux_ratio_fuel_ox, 3), '', 'injector-jets'], ['Velocity ratio, fuel over ox', n(j.velocity_ratio_fuel_ox, 3), '', 'injector-jets']])
      .concat(isNum(j.combined_half_angle_deg) ? [['Combined sheet half-angle, unvalidated', fmt(j.combined_half_angle_deg, 1), '°', 'injector-jets']] : [], isNum(j.resultant_angle_deg) ? [['Resultant of the jets from the axis', fmt(j.resultant_angle_deg, 1), '°', 'injector-types']] : [])) + mixTables(j.mixing) + mx.flags(j.flags);
  }

  /* ranges on one scale with a line at the value of the design: [name, low, high, colour] */
  const spans = (host, rows, o) => {
    if (!host) return; if (!rows.length) { host.innerHTML = ''; return; } const W = Math.max(250, host.clientWidth || 300), rh = 22, L = W < 420 ? 110 : Math.max(230, Math.min(W * 0.4, Math.max(...rows.map(r => r[0].length)) * 6 + 14)), Hh = rows.length * rh + 40, X = v => L + (v - o.lo) / (o.hi - o.lo) * (W - L - 14), ink = cv('--ink'), ink2 = cv('--ink2'); let s = '';
    niceTicks(o.lo, o.hi, W < 420 ? 2 : 5).filter(t => t >= o.lo && t <= o.hi).forEach(t => { s += '<line x1="' + X(t) + '" x2="' + X(t) + '" y1="18" y2="' + (Hh - 20) + '" stroke="' + cv('--grid') + '"/><text x="' + X(t) + '" y="' + (Hh - 6) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + fmt(t, o.dec == null ? 2 : o.dec) + '</text>'; });
    rows.forEach((r, i) => { const y = 20 + i * rh, m = Math.floor((L - 8) / 6); s += '<text x="0" y="' + (y + 13) + '" class="tick" fill="' + ink + '"><title>' + H(r[0]) + '</title>' + H(r[0].length > m ? r[0].slice(0, m - 1) + '…' : r[0]) + '</text><rect x="' + X(r[1]).toFixed(1) + '" y="' + (y + 4) + '" width="' + Math.max(4, X(r[2]) - X(r[1])).toFixed(1) + '" height="10" fill="' + cv(r[3]) + '"/>'; });
    host.innerHTML = mx.svg(W, Hh, s + '<line x1="' + X(o.at) + '" x2="' + X(o.at) + '" y1="16" y2="' + (Hh - 20) + '" stroke="' + cv('--a-injector') + '" stroke-width="2"/><text x="' + X(o.at) + '" y="11" text-anchor="' + (X(o.at) > W - 50 ? 'end' : 'middle') + '" class="lab strong" fill="' + ink + '">' + o.label + '</text>');
  };
  C.spans = spans;

  /* ---------- cold-flow test points to measured CdA (injector/cold_flow.py) ---------- */
  const CF_EXAMPLE = '# made-up example: 0.12 bar zero offset, line loss measured without the injector\ncircuit,kind,p_up_bar,mdot_kg_s,T_C\nfuel,zero,0.12,,20\nfuel,line,0.37,0.50,20\nfuel,test,4.23,0.50,20\nfuel,test,8.20,0.70,20\nfuel,test,12.55,0.87,20\n';
  const coldForm = () => '<div class="hint">One row for each point. <b>zero</b> is the reading without flow, <b>line</b> the flow without the injector, <b>test</b> the flow through it. Columns: circuit, kind, p_up_bar, p_down_bar, mdot_kg_s or mass_kg with tare_kg and time_s, T_C, thrust_N, and instrument uncertainties u_mdot_kg_s, u_mass_kg, u_time_s, u_p_bar.</div>'
    + '<textarea class="txt" id="cfText" rows="8" style="width:100%;font-family:var(--mono);box-sizing:border-box" aria-label="Cold-flow test points, CSV" placeholder="circuit,kind,p_up_bar,mdot_kg_s,T_C">' + H(A.cfText || '') + '</textarea>'
    + '<div class="act"><label>Fluid <select id="cfFluid">' + [['WATER', 'Water'], ['IPA', 'IPA'], ['ETHANOL', 'Ethanol'], ['LOX', 'LOx'], ['RP1', 'RP-1']].map(o => '<option value="' + o[0] + '"' + (o[0] === (A.cfFluid || 'WATER') ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select></label><label>Test <input class="txt" id="cfSource" value="' + H(A.cfSource || '') + '" placeholder="name of the test" style="width:150px"></label><label class="bt sm">Load a CSV file<input type="file" id="cfFile" accept=".csv,.txt" style="position:absolute;opacity:0;width:1px;height:1px"></label><button class="bt sm" id="cfExample">Made-up example</button><button class="bt sm def mainact" id="cfRun">Reduce the test</button><span class="hint" id="cfMsg"></span></div><div id="cfOut"></div>';
  const coldResult = d => { const n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-'), name = k => (k === 'ox' ? oxN() : 'Fuel'), ks = Object.keys(d.circuits);
    return mx.table(['Circuit', 'Points', 'Measured CdA, mm²', 'Design CdA, mm²', 'Measured over design', 'C<sub>d</sub> measured', 'Scatter, %'], ks.map(k => { const r = d.circuits[k]; return [name(k), r.n, fmt(r.cda_mm2, 2), fmt(r.design_cda_mm2, 2), fmt(r.ratio, 3), fmt(r.cd, 4), n(r.scatter_pct, 2)]; }))
      + mx.table(['At the design flow', SY.dp + ' with this CdA, ' + ku('P'), 'Design ' + SY.dp + ', ' + ku('P')], ks.filter(k => isNum(d.circuits[k].dp_at_design_flow_bar)).map(k => [name(k), kd('P', d.circuits[k].dp_at_design_flow_bar * 1e5, 2), kd('P', d.circuits[k].dp_design_bar * 1e5, 2)]))
      + ks.map(k => { const th = d.circuits[k].points.some(p => isNum(p.thrust_change_N)); return mx.table([name(k) + ' points, flow kg/s', 'Sensor ' + SY.dp + ', ' + ku('P'), 'Line loss, ' + ku('P'), 'Injector ' + SY.dp + ', ' + ku('P'), 'CdA, mm²', 'From the fit, %', 'Instrument, %'].concat(th ? ['Thrust reading change N'] : []), d.circuits[k].points.map(p => [fmt(p.mdot, 4), kd('P', p.dp_raw_bar * 1e5, 3), kd('P', p.dp_line_bar * 1e5, 3), kd('P', p.dp_bar * 1e5, 3), fmt(p.cda_mm2, 2), fmt(p.residual_pct, 2), n(p.instrument_pct, 2)].concat(th ? [n(p.thrust_change_N, 1)] : []))); }).join('')
      + (isNum(d.of_shift) ? '<div class="hint">O/F at the design pressure drops: ×' + fmt(d.of_shift, 3) + '.</div>' : '') + mx.flags(d.flags)
      + (d.refused && d.refused.length ? '<div class="banner bad">' + GL.fail + '<span>Not put into the design: ' + H(d.refused.join('. ')) + '.</span></div>' : '')
      + (d.injector ? '<div class="act"><button class="bt sm" id="cfUse">Use the measured C<sub>d</sub> in the design</button></div>'
        : d.external ? '<div class="act"><label>Reason to use it all the same <input class="txt" id="cfWhy" style="width:240px"></label><button class="bt sm" id="cfAccept">Accept and record the reason</button></div>' : ''); };

  const COLDP = { fuel_fluid: 'WATER', ox_fluid: 'WATER', dp_bar: [2, 4, 6, 8, 10, 12, 16, 20] }, coldPredict = () => { C.task('cold', 'cold_flow', COLDP, { run: true, label: 'Cold-flow prediction', stage: 'injector' }); C.pageRefresh(true); };
  const coldRun = (text, accept) => { delete A.tk.cfred; C.task('cfred', 'cold_flow_reduction', { points: text, fluid: q('#cfFluid').value, source: q('#cfSource').value.trim() || 'cold-flow test', accept }, { run: true, label: 'Cold-flow test', stage: 'injector' }); ST.injector.coldTest(); };

  /* ---------- page ---------- */
  const oxN = () => mx.prop().oxName;
  const FEEDB = '<button class="bt sm def mainact" data-feedb="1">Add the feed pressures</button>';
  const passage = (p, d, i) => { if (!p) { const e = (d.elements || [])[i]; return e && isNum(e.d_hole_mm) ? mx.mm(e.d_hole_mm, 3) + ' hole' : '-'; } const S = { round: () => mx.mm(p.hole_d_mm, 3) + ' hole', swirl: () => mx.mm(p.nozzle_bore_d_mm, 3) + ' bore', annulus: () => mx.mm(p.gap_mm, 3) + ' gap', port: () => mx.mm(p.port_d_mm || p.port_height_mm, 3) + ' port' }; return (S[p.shape] || S.swirl)(); };
  /* the smallest hole, inlet, gap or port of the element: what the machining is measured by */
  const leastPassage = d => { const g = d.geometry.element || {}, v = ['ox', 'fuel'].flatMap(s => ['hole_d_mm', 'inlet_hole_d_mm', 'gap_mm', 'port_d_mm', 'port_height_mm'].map(k => (g[s] || {})[k])).concat((d.elements || []).map(e => e.d_hole_mm)).filter(x => isNum(x) && x > 0); return v.length ? Math.min(...v) : null; };
  const cdaOf = d => { const c = d.geometry.circuits, f = k => c[k].mdot_kg_s / Math.sqrt(2 * c[k].rho_kg_m3 * c[k].dp_bar * 1e5) * 1e6; return { ox: f('ox'), fuel: f('fuel') }; };
  const injData = () => { const t = A.tk.injector, d = t && t.d; return d && (d.kind || 'coax_swirl') === (typeOf() || 'coax_swirl') && C.taskData('injector') ? d : null; };
  const ringsNow = () => { const d = injData(); return d && d.face && d.face.rings.length > 1 ? d.face.rings : []; }, ringAt = id => { const m = /^6\.1\/ring(\d+)$/.exec(id || ''); return m ? +m[1] - 1 : -1; };
  ST.injector = {
    html() {
      syncRows(); const k = kindOfInj(), p = mx.prop(); this.shown = typeOf() + k + !!engine.cfg.feed; const has = k === 'swirl' || k === 'orifice', el_ = k === 'swirl', bi = el_ && !typed();
      /* a card this injector has nothing for says on its own branch what it would hold, and where to choose the element */
      const c = (on, id, wkid, title, subt, body, lead, items) => (on ? card(id, wkid, title, subt, body) : mx.startCard(id, wkid, title, subt, lead, items, '<button class="bt sm def" data-brgo="6.1">Choose the element type</button>'));
      const EL = 'With elements in place of plain holes this page shows', BI = 'With bi-swirl coaxial elements this page shows', ANY = 'With an injector in the design this page shows';
      const els = card('sec-els', k === 'orifice' ? 'orifice' : typed() ? 'injector-types' : 'injector', k === 'orifice' ? 'Orifice injector' : 'Injector elements', k === 'orifice' ? 'holes per side, sized at the design point' : typed() ? TYPES[typeOf()].toLowerCase() + ', sized at the design point' : 'swirl elements, sized at the design point', '<div id="injTypeBox"></div><div id="elsDraw"></div><div id="injTbl"></div>');
      const spray = k === 'orifice' ? (p.ox === 'N2O' ? card('sec-spray', 'n2o-eq', 'N2O flow models and jets', 'SPI, HEM and NHNE for the chosen holes', '<div id="injDraw"></div><div id="n2oMod"></div><div id="orJets"></div>') : card('sec-spray', 'orifice', 'Jets', 'velocity and momentum at the design point', '<div id="injDraw"></div><div id="orJets"></div>'))
        : typed() ? card('sec-spray', 'injector-types', 'Element, jets and mixing', 'section, velocity, momentum and mixing at the design point', '<div id="injDraw"></div><div id="injJets"></div>')
        : c(has, 'sec-spray', 'injector-friction', 'Spray cone and film', 'inner sheet and outer sheet at the exit plane', '<div id="injDraw"></div><div id="injSpray"></div><div id="injJets"></div>', ANY, ['Drawing of the element', 'Velocity and momentum of each jet', 'Cone angle and film']);
      return skeleton(els
        + c(has, 'sec-types', 'injector-types', 'Element types', 'each type sized for this engine from start values', '<div class="act"><button class="bt sm def mainact" id="injCmp">Compare element types</button></div><div id="cmpBars"></div><div id="cmpTbl"></div>', ANY, ['Passage sizes of each element type for this engine', 'Which types can be built'])
        + '<div class="xyt needx" id="sec-ring">' + cap('injector-layout', 'Ring', 'elements of this ring on the face') + '<div class="cbd"><div id="ringDraw"></div><div id="ringTbl"></div></div></div>'
        + c(el_, 'sec-sweeps', 'injector-count', 'Element count', 'sizes the injector again for each count', '<div class="act"><label>Counts <input class="txt" id="injCounts" value="' + H((A.injCounts || [2, 3, 4, 6, 8]).join(', ')) + '" style="width:130px"></label><button class="bt sm def mainact" id="injScan">Compare counts</button><span class="hint" id="injScanMsg"></span></div><div id="ch-scan"></div><div id="injScanOut"></div>', EL, ['Passage size against the number of elements', 'Clearances and gain sum of each count'])
        + spray
        + c(bi, 'sec-sheets', 'injector-coax', 'Sheets and recess', 'where the two sheets meet, cone angles, tolerance and pressure drop', '<div id="shBars"></div><div id="injSheets"></div>', BI, ['Where the inner and the outer sheet meet, and the recess that moves it', 'Cone angle of each sheet and of both together', 'Flow change with the machining tolerance'])
        + c(el_, 'sec-face', 'injector-layout', 'Face layout', 'element positions, clearances and what cannot be built', '<div id="injFaceDraw"></div><div id="injFace"></div>', EL, ['Position of each element on the face', 'Clearances between elements, bore, seals and ports', 'What cannot be built, and why'])
        + c(el_, 'sec-wallgas', 'injector-wall', 'Gas at the wall', 'mixture ratio of the outer ring and what it does to the wall', '<div id="wgBars"></div><div id="injWallGas"></div>', EL, ['O/F of each ring', 'Gas temperature beside the wall', 'Hot-wall temperature with that gas'])
        + c(has, 'sec-cstar', 'injector-cstar', '<span class="i">c</span>* efficiency', 'the input against reported values and the prediction', '<div id="csBars"></div><div id="injCstar"></div>', ANY, ['c* efficiency reported for injectors of this kind', 'Prediction against the input'])
        + c(has, 'sec-boil', 'injector-boiling', 'Boiling at the injector', 'vapour pressure against the pressures ahead of the holes and in the chamber, absolute', '<div id="boilBars"></div><div id="injBoil"></div>', ANY, ['Vapour pressure of each propellant at its temperature', 'Whether it is liquid, boils in the holes or enters as a gas'])
        + (engine.cfg.feed ? card('sec-modes', 'acoustics', 'Chamber modes', 'acoustic frequencies of the hot chamber', '<div id="mdBars"></div><div id="mdTbl"></div>') : mx.startCard('sec-modes', 'acoustics', 'Chamber modes', '', 'With the injector pressure drops in the design this page shows', ['Acoustic modes of the chamber', 'Chug screen', 'High-frequency screen'], FEEDB))
        + card('sec-stab', 'stability', 'Chug screen', 'gain sum against Δp/p<sub>c</sub>. Below 1 is unconditionally stable', '<div id="ch-chug"></div><div id="chugTbl"></div><div id="coaxChug"></div>')
        + chartCard('sec-trade', 'feed', 'Δp/p<sub>c</sub> trade', 'fuel pressure the stand must give, with the highest Δp/p<sub>c</sub> it can', 'ch-trade')
        + c(el_, 'sec-hf', 'high-frequency', 'High-frequency screen, unvalidated', 'a mode grows when this injector lies above its curve', '<div id="ch-hf"></div><div class="act"><button class="bt sm mainact" id="hfCav">Acoustic cavities</button><button class="bt sm" id="hfBaf">Baffle</button></div><div id="injHf"></div>', EL, ['Combustion response against the curve of each chamber mode', 'Damping of acoustic cavities', 'Rules for a baffle'])
        + c(has, 'sec-cda', 'cold-flow', 'Flow area of each circuit', 'C<sub>d</sub>A of the design, and what a cold flow measured', '<div id="cdaTbl"></div>', ANY, ['Flow area of each circuit', 'Measured against design area'])
        + c(has, 'sec-cold', 'cold-flow', 'Cold flow', 'water through each circuit, predicted for the stand test', '<div class="act"><button class="bt sm def mainact" id="coldRun">Run the cold flow</button><button class="bt sm" id="injToCold">Open Cold flow in Test mode</button></div><div id="ch-cold"></div><div class="hint" id="coldNote"></div>', ANY, ['Water flow of each circuit against pressure drop', 'Flow through jacket and injector together'])
        + c(has, 'sec-coldred', 'cold-flow-reduction', 'Cold-flow test', 'measured against design CdA, with the zero reading and the line loss taken off', coldForm(), ANY, ['Measured C<sub>d</sub>A from the test points', 'Scatter and zero offset'])
        + card('sec-orifice', 'orifice-tool', 'Orifice calculator', 'any fluid, any pressure drop. Independent of the design', '<div id="oriIn"></div><div id="oriOut"></div>'),
        '<div id="injBanner"></div>' + inspector() + '<div class="panelbox"><div id="results"></div></div><div class="panelbox"><div id="flags" style="padding:4px 0"></div></div>');
    },
    update() {
      if (this.shown !== typeOf() + kindOfInj() + !!engine.cfg.feed && q('#injTbl')) { C.renderContent(); return; }                 // the cards depend on the element type
      syncRows(); q('#banner').innerHTML = C.banner(); C.fillInspector('injector'); const oi = q('#oriIn'); if (oi && !oi.firstChild) oi.innerHTML = oriForm(); oriOut(); const t1 = T1_(); if (!t1) return; const k = kindOfInj(), p = mx.prop(), tb = q('#injTypeBox'); if (tb && k !== 'blend') { const h = typeSelect(); if (tb.dataset.h !== h) { tb.innerHTML = h; tb.dataset.h = h; } }
      if (t1.feed && t1.feed.fuel) { this.chug(t1, k); if (C.cardShown('sec-trade')) this.trade(t1); } else { const box = l => mx.startBox('With the injector pressure drops in the design this page shows', l, FEEDB); q('#ch-chug').innerHTML = box(['Gain sum of the feed-coupled oscillation', 'Least pressure drop that is stable whatever the delays']); q('#ch-trade').innerHTML = box(['Fuel pressure the stand must give for each injector pressure drop', 'Highest pressure drop the delivery allows']); }
      if (k === 'blend') { q('#injTbl').innerHTML = '<div class="empty">No injector sizing with water in the fuel. Remove the water on the Combustion page to size an injector.</div>'; return; }
      if (k === 'none') { q('#injTbl').innerHTML = mx.startBox('Without an injector block nothing is sized. With one this stage shows', ['Size of each passage at the design point', 'Spray, face layout and stability', 'Cold-flow prediction and test'], '<button class="bt sm def mainact" id="addSwirl">Add a swirl injector</button><button class="bt sm" id="addOri">Add an orifice injector</button>'); return; }
      const r = mx.auto('injector', 'injector', {}, 'Injector sizing', 'injector'); if (r.t && r.t.err) { r.d = null; BOXES.forEach(id => { const e = q('#' + id); if (e) e.innerHTML = ''; }); if (q('#injFace')) q('#injFace').innerHTML = mx.note(r); } const d = r.d;      /* no result: the one of the design before must not stay */
      if (!d) { q('#injTbl').innerHTML = mx.note(r); } else if ((d.kind === 'orifice') !== (k === 'orifice') || (d.kind || 'coax_swirl') !== (typeOf() || 'coax_swirl')) { q('#injTbl').innerHTML = '<div class="empty">Calculating the injector</div>'; } else { this.fill(d, k, p, r.busy); this.ring(d); this.areas(d); }
      if (C.cardShown('sec-cstar')) this.cstar(); if (C.cardShown('sec-cold')) this.cold(); this.coldTest(); this.scan(); this.compare();
    },
    /* one ring of the face: its elements, their distance and their share of the flow */
    ring(d) {
      const host = q('#ringTbl'), i = ringAt(C.here()), f = d.face; if (!host || i < 0 || !f || !f.rings[i]) return; const r = f.rings[i], g = d.wall_gas && d.wall_gas.rings && d.wall_gas.rings[i], fl = d.geometry.operating, n0 = f.rings.slice(0, i).reduce((a, x) => a + x.n, 0), mine_ = f.elements.slice(n0, n0 + r.n), chord = r.n > 1 ? 2 * r.radius_mm * Math.sin(Math.PI / r.n) : null, w = 'injector-layout';
      const R = f.chamber_bore_d_mm / 2, S = Math.min(300, q('#ringDraw').clientWidth || 300), s = (S / 2 - 8) / R, at = v => (S / 2 + v * s).toFixed(1);
      q('#ringDraw').innerHTML = mx.svg(S, S, '<circle cx="' + S / 2 + '" cy="' + S / 2 + '" r="' + (R * s).toFixed(1) + '" fill="none" stroke="' + cv('--ink') + '" stroke-width="1.4"/><circle cx="' + S / 2 + '" cy="' + S / 2 + '" r="' + (r.radius_mm * s).toFixed(1) + '" fill="none" stroke="' + cv('--axis') + '" stroke-dasharray="6 4"/>' + f.elements.map((e, j) => { const on = j >= n0 && j < n0 + r.n; return '<circle cx="' + at(e.x_mm) + '" cy="' + at(-e.y_mm) + '" r="' + (f.body_radius_mm * s).toFixed(1) + '" fill="' + (on ? cv('--a-injector') : 'none') + '" fill-opacity=".25" stroke="' + cv(on ? '--a-injector' : '--axis') + '" stroke-width="1.3"/>'; }).join(''));
      host.innerHTML = rTable('', [['Elements', r.n, '', w], ['Radius of the ring', mx.mm(r.radius_mm, 2), mx.umm(), w], ['Between neighbours, centre to centre', chord == null ? '-' : mx.mm(chord, 2), mx.umm(), w], ['Between element bodies', chord == null ? '-' : mx.mm(chord - 2 * f.body_radius_mm, 2), mx.umm(), w, chord != null && chord < 2 * f.body_radius_mm ? 'fail' : 'solve'], ['Body to the chamber wall', mx.mm(R - r.radius_mm - f.body_radius_mm, 2), mx.umm(), w]]
        .concat(g ? [[oxN() + ' flow of the ring', fmt(g.ox_share * fl.mdot_ox_kg_s, 4), 'kg/s', 'injector-wall'], ['Fuel flow of the ring', fmt(g.fuel_share * fl.mdot_fuel_kg_s, 4), 'kg/s', 'injector-wall'], ['Share of the total flow', fmt(100 * (g.ox_share * fl.mdot_ox_kg_s + g.fuel_share * fl.mdot_fuel_kg_s) / (fl.mdot_ox_kg_s + fl.mdot_fuel_kg_s), 1), '%', 'injector-wall'], ['O/F of the ring', fmt(g.of, 3), '', 'injector-wall']] : []))
        + mx.table(['Element', 'x, ' + mx.umm(), 'y, ' + mx.umm()], mine_.map(e => [e.id, mx.mm(e.x_mm, 3), mx.mm(e.y_mm, 3)]));
    },
    /* design CdA of each circuit, with the measured one when a test has been reduced */
    areas(d) {
      const h = q('#cdaTbl'); if (!h) return; const a = cdaOf(d), t = A.tk.cfred && A.tk.cfred.d && A.tk.cfred.d.circuits || {}, one = (k, n) => [n, fmt(a[k], 2), t[k] ? fmt(t[k].cda_mm2, 2) : 'not tested', t[k] ? fmt(t[k].ratio, 3) : '-', kd('P', d.geometry.circuits[k].dp_bar * 1e5, 2), t[k] && isNum(t[k].dp_at_design_flow_bar) ? kd('P', t[k].dp_at_design_flow_bar * 1e5, 2) : '-'];
      h.innerHTML = '<div style="overflow-x:auto">' + mx.table(['Circuit', 'Design, mm²', 'Measured, mm²', 'Measured over design', 'Design ' + SY.dp + ', ' + ku('P'), 'With the measured area, ' + ku('P')], [one('ox', oxN()), one('fuel', 'Fuel')]) + '</div>';
    },
    /* every element type this propellant pair can have, each sized by the same task from its start block. The type in the design keeps its own values */
    async runCompare() {
      if (A.injCmp && A.injCmp.busy) return; const L = typesFor(mx.prop()), w = A.injCmp = { key: engine.key(), busy: true, done: 0, n: L.length, rows: [] }, job = C.jobStart('Element types', 'injector', () => { w.stop = true; }, 'injtypes', () => w.done / w.n), body = clone(engine.cfg); C.pageRefresh(true);
      for (const t of L) { if (w.stop) break; try { const own = t === typeOf(), r = await api('POST', '/api/task/injector', { config: own ? body : Object.assign({}, body, typeBlock(t)), params: {} }); w.rows.push({ t, d: r.result || r }); } catch (e) { w.rows.push({ t, err: CAE_FIX.plain(e.message) }); } w.done++; this.compare(); }
      w.busy = false; C.jobEnd(job, w.stop ? 'Aborted' : 'Completed'); C.pageRefresh(true);
    },
    compare() {
      const h = q('#cmpTbl'), w = A.injCmp, b = q('#cmpBars'); if (!h) return; if (!w) { h.innerHTML = '<div class="hint">Not run. Each type takes about 1 s.</div>'; b.innerHTML = ''; return; }
      const ok = w.rows.filter(r => r.d), least = r => leastPassage(r.d), top = Math.max(...ok.map(least).filter(isNum), 0);
      b.innerHTML = ok.length ? '<div class="sub2">Smallest passage, ' + mx.umm() + '</div><div id="cmpB2"></div>' : ''; if (ok.length) C.bars(q('#cmpB2'), ok.map(r => ({ n: TYPES[r.t] + (r.t === typeOf() ? ', this design' : ''), v: least(r) || 0, max: top || 1, c: r.t === typeOf() ? '--a-injector' : '--s1', text: isNum(least(r)) ? mx.mm(least(r), 2) : '-' })));
      h.innerHTML = (w.key !== engine.key() ? '<div class="hint">Inputs changed since this comparison</div>' : '') + (w.busy ? '<div class="hint">' + w.done + ' of ' + w.n + '</div>' : '')
        + '<div class="tm-scroll"><table class="dt"><thead><tr><th>Element type</th><th class="n">Elements</th><th class="n">' + oxN() + '</th><th class="n">Fuel</th><th class="n">Body, ' + mx.umm() + '</th><th class="n">Momentum, ox over fuel</th><th>Can be built</th><th></th></tr></thead><tbody>' + w.rows.map(r => { const own = r.t === typeOf(); if (!r.d) return '<tr><td>' + TYPES[r.t] + '</td><td colspan="7">' + H(r.err) + '</td></tr>'; const d = r.d, g = d.geometry.element || {}, f = d.face;
          return '<tr class="' + (own ? 'sel' : '') + '"><td>' + TYPES[r.t] + '</td><td class="n">' + (d.kind === 'orifice' ? '-' : d.n_elements) + '</td><td class="n">' + passage(g.ox, d, 0) + '</td><td class="n">' + passage(g.fuel, d, 1) + '</td><td class="n">' + (f ? mx.mm(2 * f.body_radius_mm, 1) : '-') + '</td><td class="n">' + (d.jets && isNum(d.jets.momentum_ratio_ox_fuel) ? fmt(d.jets.momentum_ratio_ox_fuel, 2) : '-') + '</td><td>' + (!f ? 'not checked' : f.buildable ? 'checks held pass' : 'no') + '</td><td>' + (own ? '' : '<button class="bt sm" data-injtype="' + r.t + '">Use</button>') + '</td></tr>'; }).join('') + '</tbody></table></div>'
        + '<div class="hint">The other types start from held values such as a C<sub>d</sub> of 0.7. Use puts the type into the design (one undoable edit).</div>';
    },
    fill(d, k, p, busy) {
      const fl = d.fluids, f1 = T1_().feed;
      q('#elsDraw').innerHTML = C.here() === '6.1' ? elementSVG(d) : '';
      if (d.boiling && q('#injBoil')) {
        const W = { liquid: ['pass', 'Liquid all the way'], 'boils in the holes': [null, 'Boils in the holes'], 'boils before the holes': [null, 'Has boiled before the holes'], gas: [null, 'Enters as a gas'], 'not known': [null, 'No vapour pressure held'] };
        const PB = [['ox', p.oxName, '--s1'], ['fuel', p.fuelName, '--s5']].flatMap(([k_, n, c]) => { const b = d.boiling[k_]; return [['vapour pressure', b.p_vap, c], ['chamber', b.pc, '--axis'], ['ahead of the holes', b.p_in, '--axis']].filter(r => isNum(r[1])).map(r => ({ n: n + ', ' + r[0], v: r[1], c: r[2], text: kd('P', r[1], 1) + ' ' + ku('P') })); }), pm = Math.max(...PB.map(r => r.v));
        C.bars(q('#boilBars'), PB.map(r => Object.assign(r, { max: pm })));
        q('#injBoil').innerHTML = '<div style="overflow-x:auto">' + mx.table(['', C.sub('p', 'sat') + ', ' + ku('P'), 'Ahead of the holes', 'Chamber', 'State'], [['ox', p.oxName], ['fuel', p.fuelName]].map(([s, n]) => { const b = d.boiling[s], w = W[b.state]; return [n + ', ' + kd('T', b.T, 0) + ' ' + ku('T'), b.p_vap == null ? '-' : kd('P', b.p_vap, 1), kd('P', b.p_in, 1), kd('P', b.pc, 1), '<span class="st-pill">' + GL[b.ok ? 'pass' : 'need'] + w[1] + (b.ok ? '' : ', not checked') + '</span>']; })) + '</div>'
          + (d.verdict === 'not checked' ? '<div class="hint">' + H(C.unitText(CAE_FIX.plain(d.why))) + '</div>' : '');
      }
      if (k === 'orifice') {
        q('#injTbl').innerHTML = mx.table(['Circuit', 'Holes', 'Hole, ' + mx.umm(), 'Area, mm²', 'C<sub>d</sub>', 'G, kg/(m² s)', SY.dp + ', ' + ku('P'), SY.md + ', g/s'], d.elements.map(e => [H(e.circuit), e.n_holes, mx.mm(e.d_hole_mm, 3), fmt(e.A_total_mm2, 2), fmt(e.Cd, 2), fmt(e.G_kg_m2s, 0), kd('P', e.dp_design_bar * 1e5, 2), fmt(e.mdot * 1e3, 1)]));
        if (d.n2o_models && q('#n2oMod')) { const o = d.n2o_models, st = d.n2o_state || {}, mmax = Math.max(...['spi', 'hem', 'nhne'].map(m => o[m].G));
          q('#n2oMod').innerHTML = '<div id="n2oBars" style="padding:4px 6px"></div>' + mx.table(['Model', 'G, kg/(m² s)', SY.md + ', g/s', 'against chosen'], ['spi', 'hem', 'nhne'].map(m => ({ cls: (engine.cfg.orifice_injector.n2o_model || 'nhne') === m ? 'sel' : '', cells: [m.toUpperCase() + ((engine.cfg.orifice_injector.n2o_model || 'nhne') === m ? ' (chosen)' : ''), fmt(o[m].G, 0), fmt(o[m].mdot_at_chosen_area * 1e3, 1), (o[m].mdot_ratio_to_chosen >= 1 ? '+' : '-') + fmt(Math.abs(o[m].mdot_ratio_to_chosen - 1) * 100, 1) + ' %'] })))
            + rTable('Inlet state', [[sub_('p', 'sat'), kd('P', st.p_sat, 1), ku('P'), 'n2o-feed'], [sub_('p', '2') + ' / ' + sub_('p', 'sat'), fmt(st.p2_over_psat, 2), '', 'n2o-eq'], [sub_('ρ', '1'), fmt(st.rho1, 0), 'kg/m³', 'n2o-eq'], ['Saturated inlet', st.inlet_saturated ? 'yes' : 'no', '', 'n2o-hazard']]);
          C.bars(q('#n2oBars'), ['spi', 'hem', 'nhne'].map((m, i) => ({ n: m.toUpperCase(), v: o[m].G, max: mmax * 1.05, c: ['--s1', '--s2', '--s3'][i], text: fmt(o[m].G / 1e3, 1) + ' t/(m² s)' })));
        }
        if (q('#orJets')) q('#orJets').innerHTML = jetTables(d.jets); if (q('#injDraw')) q('#injDraw').innerHTML = elementDrawing(d);
      } else if (typed()) {
        this.fillTyped(d);
      } else {
        const rows = d.resized && d.resized.length ? d.resized : d.elements;
        q('#injTbl').innerHTML = mx.table(['Circuit', 'Nozzle R, ' + mx.umm(), 'Inlets', 'Inlet r, ' + mx.umm(), 'C<sub>d</sub>', SY.dp + ', ' + ku('P'), 'Cone at exit, °', 'Free surface, °', SY.md + ', g/s'], rows.map((e, i) => [H(e.circuit), mx.mm(e.R_n_mm, 3), e.n_inlets, mx.mm(e.r_in_mm, 3), fmt(e.Cd_friction, 3), kd('P', (e.dp_friction_bar || e.dp_design_bar) * 1e5, 2), exitCone(d, i), fmt(e.full_cone_deg, 1), fmt(e.mdot_element * 1e3, 1)]))
          + '<div class="hint">The cone at exit is the full angle at which the sheet leaves the nozzle, as drawn. The free surface inside the sheet opens wider, and the element is sized from that angle.</div><div class="hint">' + d.n_elements + ' elements. ' + (d.source ? 'A finished injector, source: ' + H(d.source) + '. Measured values are used where they are given. ' + SY.dp + ' is what it needs at the design flow. The table under the drawing lists the design value beside it.' : d.resized && d.resized.length ? 'Sized with friction.' : 'Not re-sized for friction: ' + SY.dp + ' is what this size needs, and is above the design value. The table under the drawing lists both.') + '</div>';
        const w = q('#injDraw'); if (w) { w.innerHTML = elementDrawing(d); }
        if (q('#injJets')) q('#injJets').innerHTML = jetTables(d.jets);
        if (q('#injSheets')) { q('#injSheets').innerHTML = sheetTables(d); sheetBars(d); }
        if (d.face && q('#injFace')) { q('#injFaceDraw').innerHTML = drawn(d.drawing && d.drawing.face); q('#injFace').innerHTML = faceTables(d.face); }
        this.margin(d);
        if (q('#injSpray')) q('#injSpray').innerHTML = mx.table(['Circuit', 'Film, ' + mx.umm(), 'Air core r, ' + mx.umm(), 'Δp with friction, ' + ku('P')], rows.map(e => [H(e.circuit), mx.mm(e.film_mm, 3), mx.mm(e.air_core_r_mm, 3), kd('P', e.dp_friction_bar * 1e5, 2)]))
          + dropTable(d)
          + (d.resized && d.resized.length && isNum(d.resized[0].outer_air_core_minus_post_mm) ? '<div class="hint">Outer air core minus the ' + p.oxName + ' post: ' + mx.mm(d.resized[0].outer_air_core_minus_post_mm, 2) + ' ' + mx.umm() + (d.resized[0].outer_air_core_minus_post_mm < 0 ? ' (negative: the fuel air core would touch the post)' : '') + '</div>' : '')
          + (d.residuals && d.residuals.length ? mx.table(['Held cold-flow residual', 'C<sub>d</sub> above the model, %', p.oxName + ' ' + SY.dp + ', ' + ku('P'), 'Fuel ' + SY.dp + ', ' + ku('P'), 'Spare fuel, ' + ku('P')], d.residuals.map(x => [H(x.residual), fmt(x.cd_over_pct, 1), kd('P', x.dp_ox_bar * 1e5, 2), kd('P', x.dp_fuel_bar * 1e5, 2), x.fuel_margin_bar != null ? kd('P', x.fuel_margin_bar * 1e5, 2) : '-'])) : '');
      }
      q('#results').innerHTML = rTable('Fluids at the injector', [[SY.pc, kd('P', fl.pc, 1), ku('P') + '(abs)', 'perf'], [SY.dp + ' ' + p.oxName, kd('P', fl.dp_ox, 2), ku('P'), 'sym-dp'], [SY.dp + ' fuel', kd('P', fl.dp_fuel, 2), ku('P'), 'sym-dp'], [p.oxName + ' T', kd('T', fl.T_ox, 0), ku('T'), 'prop-cards'], ['Fuel T', kd('T', fl.T_fuel, 0), ku('T'), (engine.cfg.cooling || []).some(c => c.coolant === engine.cfg.operating.fuel) ? 'cooling-layout' : 'prop-cards'], [p.oxName + ' density', fmt(fl.rho_ox, 0), 'kg/m³', 'coolant-props'], ['Fuel density', fmt(fl.rho_fuel, 0), 'kg/m³', 'coolant-props']])
        + (!f1 || !f1.fuel ? '' : rTable('Feed the injector needs', [['Fuel pressure' + (d.source ? ', from the feed block' : ''), kd('P', f1.fuel.injector_requirement, 1), ku('P') + '(abs)', 'feed'], [p.oxName + ' pressure' + (d.source ? ', from the feed block' : ''), kd('P', f1.ox.injector_requirement, 1), ku('P') + '(abs)', 'feed']].concat(d.source && d.geometry ? [['Fuel manifold with this injector', kd('P', d.geometry.circuits.fuel.manifold_pressure_bar * 1e5, 1), ku('P') + '(abs)', 'feed'], [p.oxName + ' manifold with this injector', kd('P', d.geometry.circuits.ox.manifold_pressure_bar * 1e5, 1), ku('P') + '(abs)', 'feed']] : [])));
      if (q('#injWallGas')) { const g = d.wall_gas, T = g && g.wall || []; q('#injWallGas').innerHTML = wallGas(g); q('#wgBars').innerHTML = '';
        if (g && g.rings && C.cardShown('sec-wallgas')) { const R_ = g.rings.map((x, i) => ({ n: 'Ring ' + (i + 1) + ', ' + x.n + ' elements', v: x.of, max: Math.max(g.of, ...g.rings.map(y => y.of)) * 1.1, c: '--s1', text: 'O/F ' + fmt(x.of, 2) })), all = [['Fully mixed gas', g.T_gas_mixed_K]].concat(T.filter(x => isNum(x.T_gas_K)).map(x => [x.name[0].toUpperCase() + x.name.slice(1), x.T_gas_K])), top = Math.max(...all.map(x => x[1]));
          C.bars(q('#wgBars'), R_.concat(all.map(([n, v]) => ({ n, v, max: top * 1.1, c: '--s2', text: kd('T', v, 0) + ' ' + ku('T') })))); } }
      if (q('#injHf')) { const hf = (engine.cfg.injector || {}).high_frequency || {}; q('#injHf').innerHTML = highFreq(d.high_frequency); highFreqChart(d.high_frequency);
        q('#hfCav').textContent = hf.cavity ? 'Remove acoustic cavities' : 'Add acoustic cavities, start values'; q('#hfBaf').textContent = hf.baffle ? 'Remove baffle' : 'Add a baffle, start values'; }
      q('#flags').innerHTML = mx.flags(d.flags);
      q('#injBanner').innerHTML = busy ? '<div class="hint">Sizing again</div>' : '';
    },
    fillTyped(d) {
      const n = (v, dp) => (isNum(v) ? fmt(v, dp) : '-'), t = d.tolerance, SHAPE = { round: 'round holes', swirl: 'swirl nozzle', annulus: 'annulus', port: 'radial ports' };
      q('#injTbl').innerHTML = mx.table(['Circuit', 'Passage', 'Holes', 'Hole, ' + mx.umm(), 'Area, mm²', 'C<sub>d</sub>', SY.dp + ', ' + ku('P'), SY.md + ', g/s'], d.elements.map(e => [H(e.circuit), SHAPE[e.passage] || e.passage, e.passage === 'round' ? e.n_holes : '-', isNum(e.d_hole_mm) ? mx.mm(e.d_hole_mm, 3) : '-', fmt(e.A_total_mm2, 2), fmt(e.Cd, 3) + (e.cd_measured ? ' measured' : ''), kd('P', e.dp_bar * 1e5, 2), fmt(e.mdot * 1e3, 1)]))
        + '<div class="hint">' + d.n_elements + (d.n_elements === 1 ? ' element, ' : ' elements, ') + H(d.name) + '.' + (d.source ? ' A finished injector, source: ' + H(d.source) + '. Measured values are used where they are given.' : '') + '</div>'
        + (t ? mx.table(['With ' + mx.mm(t.tolerance_mm, 3) + ' ' + mx.umm() + ' on every dimension', 'Flow, %', SY.dp + ', ' + ku('P')], t.circuits.map(c => [c.circuit === 'ox' ? oxN() : 'Fuel', '±' + fmt(c.flow_pct, 1), kd('P', c.dp_low_bar * 1e5, 2) + ' to ' + kd('P', c.dp_high_bar * 1e5, 2)])) : '')
        + (d.residuals && d.residuals.length ? mx.table(['Held cold-flow residual of the swirl model', oxN() + ' ' + SY.dp + ', ' + ku('P'), 'Fuel ' + SY.dp + ', ' + ku('P')], d.residuals.map(x => [H(x.residual), kd('P', x.dp_ox_bar * 1e5, 2), kd('P', x.dp_fuel_bar * 1e5, 2)])) : '');
      if (q('#injDraw')) q('#injDraw').innerHTML = elementDrawing(d); if (q('#injJets')) q('#injJets').innerHTML = jetTables(d.jets);
      if (d.face && q('#injFace')) { q('#injFaceDraw').innerHTML = drawn(d.drawing && d.drawing.face); q('#injFace').innerHTML = faceTables(d.face); }
      if (q('#coaxChug')) q('#coaxChug').innerHTML = '';
    },
    cstar() {
      const host = q('#injCstar'); if (!host) return; const r = mx.auto('injcstar', 'injector_cstar', {}, 'Efficiency comparison', 'injector'), d = r.d; if (!d) { host.innerHTML = mx.note(r); return; }
      const e = v => (isNum(v) ? fmt(v, 3) : '-'), m = d.model, l = d.literature, rows = [['Input', e(d.eta_input), '', 'injector-cstar']];
      if (isNum(d.mixing_efficiency_for_input)) rows.push(['Mixing efficiency that alone gives the input', fmt(d.mixing_efficiency_for_input, 2), '', 'injector-cstar']);
      if (m) rows.push(['Predicted, fails its engine tests', e(m.eta_cstar), '', 'cstar-model-valid', 'warn'], ['Vaporisation part', e(m.eta_vap), '', 'cstar-model'], ['Mixing part, at an assumed mixing efficiency of ' + fmt(m.Em, 3), e(m.eta_mix), '', 'cstar-model']);
      const RB = (l ? l.records.map(x => [x.element, x.low, Math.max(x.high, x.low), '--axis']) : []).concat(m ? [['Predicted, fails its engine tests', m.eta_cstar, m.eta_cstar, '--s4']] : []), lo = Math.min(d.eta_input, ...RB.map(x => x[1])) - 0.03;
      spans(q('#csBars'), RB, { lo, hi: 1, at: d.eta_input, label: 'input ' + fmt(d.eta_input, 2) });
      host.innerHTML = rTable('Efficiency', rows) + (l ? mx.table(['Reported for this element type', 'Propellants', 'Efficiency', SY.pc + ', ' + ku('P'), 'Source'], l.records.map(x => [H(x.element), H(x.propellants), e(x.low) + (x.high > x.low ? ' to ' + e(x.high) : ''), isNum(x.pc_low_bar) ? kd('P', x.pc_low_bar * 1e5, 0) + (x.pc_high_bar > x.pc_low_bar ? ' to ' + kd('P', x.pc_high_bar * 1e5, 0) : '') : '-', H(x.source)])) : '')
        + (m ? '' : '<div class="hint">No prediction: ' + H(d.model_missing) + '.</div>') + mx.flags(d.flags);
    },
    chug(t1, k) {
      const r = mx.auto('stab', 'stability', {}, 'Chug screen', 'injector'), d = r.d, host = q('#ch-chug'); if (!host) return; if (d) this.modes(d.acoustics || {});
      if (!d) { host.innerHTML = r.t && r.t.err ? mx.note(r) : C.waitBox('Calculating', 'chart'); return; }
      const it = A.tk.injector, ic = it && it.d && it.d.chug, s = ic && isNum(ic.dp_fuel_over_pc) ? ic : d;           /* the injector's own pressure drops */
      const gm = d.gain_map || [], cur = s.dp_fuel_over_pc, xs = gm.map(g => g.dp_over_pc), ys = gm.map(g => Math.min(g.gain_sum, 12));
      C.chart(host, { h: 150, series: [{ n: 'Gain sum', c: '--s5', x: xs, y: ys }], xlo: xs[0], xhi: xs[xs.length - 1], ylo: 0, yhi: 12, limit: { y: 1, label: 'Gain sum 1' }, mark: { x: cur, y: Math.min(s.gain_sum, 12), label: fmt(s.gain_sum, 2) + ' now' }, dec: 1, xlab: 'Δp / pc', tipTitle: x => 'Δp/pc ' + fmt(x, 2), right: 24 });
      q('#chugTbl').innerHTML = rTable('Screen', [['Gain sum', fmt(s.gain_sum, 2), '', 'stability', s.unconditionally_stable ? 'solve' : 'warn'], [sub_('A', 'o') + ' (oxidiser)', fmt(s.A_o, 2), '', 'stability'], [sub_('B', 'f') + ' (fuel)', fmt(s.B_f, 2), '', 'stability'], ['Unconditionally stable', s.unconditionally_stable ? 'yes' : 'no', '', 'stability', s.unconditionally_stable ? 'solve' : 'warn']])
        + mx.flags(d.flags);
      const t = A.tk.injector; if (t && t.d) this.margin(t.d);
    },
    modes(a) {
      const h = q('#mdTbl'), n = Object.keys(a.modes || {}), W = { L: 'along the chamber', T: 'round the chamber', R: 'across the chamber' }; if (!h || !n.length) return; const top = Math.max(...n.map(m => a.modes[m]));
      C.bars(q('#mdBars'), n.map(m => ({ n: m + ', ' + (W[m.slice(-1)] || ''), v: a.modes[m], max: top, c: { L: '--s1', T: '--s2', R: '--s3' }[m.slice(-1)], text: fmt(a.modes[m], 0) + ' Hz' })));
      h.innerHTML = rTable('', [['Sound speed', fmt(a.c, 0), 'm/s', 'acoustics'], ['Chamber length', mx.mm(a.L_mm, 1), mx.umm(), 'acoustics'], ['Chamber bore', mx.mm(a.D_mm, 2), mx.umm(), 'acoustics']]) + '<div class="hint">' + H(C.unitText(a.note || '')) + '</div>';
    },
    margin(d) {
      const host = q('#coaxChug'); if (!host || !d || !d.coax) return; const c = d.coax.chug;
      host.innerHTML = mx.table(['Sized element', oxN() + ' ' + SY.dp + ', ' + ku('P'), 'Fuel ' + SY.dp + ', ' + ku('P'), 'Gain sum', 'Margin', 'Largest lag, ms'], c.cases.map(x => [H(x.case), kd('P', x.dp_ox_bar * 1e5, 2), kd('P', x.dp_fuel_bar * 1e5, 2), fmt(x.gain_sum, 2), fmt(x.margin, 2), isNum(x.max_total_lag_ms) ? fmt(x.max_total_lag_ms, 2) : 'any']));
    },
    trade(t1) {
      const f = t1.feed.fuel, pc = t1.perf.pc, jdp = T2_() && T2_().summary ? T2_().summary.jacket_dp : 0, host = q('#ch-trade'); if (!host) return;
      const base = f.injector_requirement - f.injector_dp + (jdp || 0), xs = [], ys = []; for (let x = 0.05; x <= 0.5001; x += 0.01) { xs.push(+x.toFixed(2)); ys.push(KIND.P.to(base + x * pc)); }
      const xmax = (f.delivery - base) / pc, cur = f.injector_dp / pc;
      C.chart(host, { h: 150, series: [{ n: 'Needed', c: '--s1', x: xs, y: ys }], xlo: 0.05, xhi: 0.5, unit: ku('P') + '(abs)', limit: { y: KIND.P.to(f.delivery), label: 'Delivery ' + kd('P', f.delivery, 1) + ' ' + ku('P') + '(abs)' }, vline: xmax > 0.05 && xmax < 0.5 ? { x: xmax, label: 'Highest ' + fmt(xmax, 2) } : null, mark: { x: cur, y: KIND.P.to(base + cur * pc), label: 'Now' }, xlab: 'Δp / pc', xfmt: t => fmt(t, 2), dec: 0, tipTitle: x => 'Δp/pc ' + fmt(x, 2), right: 24 });
    },
    cold() {
      const host = q('#ch-cold'); if (!host) return; const t = A.tk.cold, r = { t, d: t ? t.d || t.prev : null };
      if (!t || !r.d) { host.innerHTML = t && t.busy ? C.progBox('cold_flow', 'Cold flow') : t && t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : '<div class="hint">Not run. About 10 s.</div>'; q('#coldNote').textContent = ''; return; }
      const rows = r.d.rows, xs = rows.map(x => KIND.P.to(x.dp_bar * 1e5)), s = [];
      if (rows.some(x => isNum(x.fuel_injector_kg_s))) s.push({ n: 'Fuel circuit', c: '--s5', x: xs, y: rows.map(x => x.fuel_injector_kg_s) });
      if (rows.some(x => isNum(x.ox_injector_kg_s))) s.push({ n: oxN() + ' circuit', c: '--s1', x: xs, y: rows.map(x => x.ox_injector_kg_s) });
      if (rows.some(x => isNum(x.fuel_jacket_plus_injector_kg_s))) s.push({ n: 'Jacket + fuel', c: '--s2', x: xs, y: rows.map(x => x.fuel_jacket_plus_injector_kg_s), dash: '5 4' });
      C.chart(host, { h: 160, series: s, unit: 'kg/s', xlab: 'water, Δp ' + ku('P'), dec: 2, tipTitle: x => 'Δp ' + fmt(x, 1) + ' ' + ku('P'), right: 96 });
      q('#coldNote').textContent = (C.fresh('cold', COLDP) ? '' : 'Inputs changed since this run. ') + 'Water, ' + kd('T', r.d.T, 0) + ' ' + ku('T') + '. ' + (A.frozen ? 'The Test mode Cold flow node compares it with the stand.' : 'Freeze as built (Make) to compare it with the stand in Test mode.') + rows.filter(x => x.jacket_ok === false).map(x => ' At ' + fmt(KIND.P.to(x.dp_bar * 1e5), 1) + ' ' + ku('P') + ': ' + x.reason + '.').join('');
    },
    coldTest() {
      const host = q('#cfOut'), t = A.tk.cfred; if (!host) return; if (!t) { host.innerHTML = ''; return; }
      host.innerHTML = t.busy ? emptyMsg('Reducing the test') : t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>' : t.d ? coldResult(t.d) : '';
    },
    scan() {
      const host = q('#injScanOut'); if (!host) return; const t = A.tk.injscan; q('#ch-scan').innerHTML = ''; if (!t) { host.innerHTML = '<div class="hint">Not run.</div>'; return; }
      if (t.busy) { host.innerHTML = emptyMsg('Sizing each count'); return; } if (t.err) { host.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      const d = t.d; if (!d) return; if (!t.key.startsWith(engine.key())) { host.innerHTML = '<div class="hint">The design has changed since this comparison. Compare the counts again.</div>'; return; }
      const first = Object.values(d.scan)[0], ns = Object.keys(d.scan).map(Number).sort((a, b) => a - b), num_ = (x, k) => { const g = (x.geometry.element || {})[k] || {}; return g.nozzle_bore_d_mm || g.hole_d_mm || g.gap_mm || g.port_d_mm || g.port_height_mm; };
      if (ns.length > 1 && C.cardShown('sec-sweeps')) C.chart(q('#ch-scan'), { h: 180, series: [['ox', oxN(), '--s3'], ['fuel', 'Fuel', '--s1']].map(([k, n, c]) => ({ n, c, x: ns, y: ns.map(v => KIND.Lmm.to(num_(d.scan[v], k) / 1e3)), w: 2 })), xlo: ns[0], xhi: ns[ns.length - 1], xticks: ns, xfmt: v => String(v), unit: ku('Lmm'), dec: 2, zero: true, xlab: 'elements. Size of the passage at the face', right: 48, marks: ns.includes(engine.cfg.injector.n_elements) ? [{ x: engine.cfg.injector.n_elements, y: KIND.Lmm.to(num_(d.scan[engine.cfg.injector.n_elements], 'ox') / 1e3), label: 'This design' }] : [], tipTitle: v => Math.round(v) + ' elements' });
      if (first && first.kind) { host.innerHTML = mx.table(['Elements', oxN() + ' passage, ' + mx.umm(), 'Fuel passage, ' + mx.umm(), 'Body diameter, ' + mx.umm(), 'Can be built', 'Gain sum'], Object.entries(d.scan).map(([n, x]) => { const size = p => passage(p); return [n, size(x.geometry.element.ox), size(x.geometry.element.fuel), mx.mm(2 * x.face.body_radius_mm, 2), x.face.buildable ? 'checks held pass' : 'no', x.chug ? fmt(x.chug.gain_sum, 2) : '-']; })); return; }
      host.innerHTML = mx.table(['Elements', 'Nozzle R inner, ' + mx.umm(), 'Nozzle R outer, ' + mx.umm(), 'C<sub>d</sub> inner', 'C<sub>d</sub> outer', 'Air core clearance, ' + mx.umm(), 'Gain sum'], Object.entries(d.scan).map(([n, x]) => { const a = x.resized[0] || x.elements[0], b = x.resized[1] || x.elements[1]; return [n, mx.mm(a.R_n_mm, 3), mx.mm(b.R_n_mm, 3), fmt(a.Cd_friction, 3), fmt(b.Cd_friction, 3), isNum(a.outer_air_core_minus_post_mm) ? mx.mm(a.outer_air_core_minus_post_mm, 2) : '-', x.chug ? fmt(x.chug.gain_sum, 2) : '-']; }));
    }
  };
  function sub_(a, b) { return a + '<sub>' + b + '</sub>'; }

  const useType = t => { delete A.tk.injscan; engine.edit(typeBlock(t)); C.noteChange(); C.log('Injector type set to ' + TYPES[t] + ' with start values'); };
  const addSwirl = () => { engine.edit('injector', { n_elements: 4, t_post: 0.0005 }); C.noteChange(); };
  const runScan = () => {
    const counts = q('#injCounts').value.split(/[,\s]+/).filter(Boolean).map(Number), m = q('#injScanMsg');
    if (!counts.length || counts.length > 8 || counts.some(n => !Number.isInteger(n) || n < 1 || n > 200)) { m.textContent = 'Give up to 8 whole numbers, for example 2, 3, 4, 6.'; return; } m.textContent = ''; A.injCounts = counts;
    delete A.tk.injscan; C.task('injscan', 'injector', { elements: counts }, { run: true, label: 'Element count scan', stage: 'injector' }); ST.injector.scan();
  };
  const hfToggle = key => {
    const hf = engine.cfg.injector.high_frequency || {}, d = (injData() || {}).high_frequency, t1 = d && d.modes.find(m => m.mode === '1T'), D = d && d.chamber ? d.chamber.diameter_mm * 1e-3 : 0.1;
    const start = key === 'cavity' ? { area_fraction: 0.15, depth: +((t1 ? d.chamber.sound_speed * 0.5 / (4 * t1.f_hz) : 0.02)).toFixed(4) } : { blades: 3, length: +(0.25 * D).toFixed(4) };
    engine.edit('injector.high_frequency', Object.assign({}, hf, { [key]: hf[key] ? null : start })); C.noteChange();
  };
  const reduce = () => { const text = q('#cfText').value, m = q('#cfMsg'); if (!text.trim()) { m.textContent = 'Paste or load the test points first.'; return; } m.textContent = ''; coldRun(text, ''); };

  document.addEventListener('input', e => { if (e.target.id === 'cfText') { A.cfText = e.target.value; C.branchBar(); } if (e.target.id === 'cfSource') A.cfSource = e.target.value; });
  /* a blockage is the share of the ring that slots take. Round ports have none, so it goes and comes back with the shape */
  document.addEventListener('change', e => { const el = e.target; if (!el.dataset || el.dataset.p !== 'injector.element.port') return; e.stopImmediatePropagation(); engine.edit({ 'injector.element.port': el.value || null, 'injector.element.blockage': el.value === 'slot' && isNum(((engine.cfg.injector || {}).element || {}).n_ports) ? 0.5 : null }); C.afterEdit(); }, true);
  document.addEventListener('change', e => {
    if (e.target.id === 'cfFluid') { A.cfFluid = e.target.value; return; }
    if (e.target.id === 'cfFile') { const f = e.target.files[0]; e.target.value = ''; if (!f) return; if (f.size > 200000) { q('#cfMsg').textContent = 'The file is over 200 kB.'; return; } f.text().then(t => { q('#cfText').value = A.cfText = t; q('#cfSource').value = A.cfSource = f.name; }); return; }
    if (e.target.id === 'injType') { useType(e.target.value); fitStart(); return; }
    const id = e.target.id; if (id !== 'oriFluid' && id !== 'oriSolve' && id !== 'oriCdm') return;
    const s = oriVal(); for (const i of qa('[data-ori]')) { const f = OF.find(x => x[0] === i.dataset.ori), v = Number(i.value); if (Number.isFinite(v)) s.v[f[0]] = f[2] ? KIND[f[2]].from(v) : v; }
    s[{ oriFluid: 'fluid', oriSolve: 'solve', oriCdm: 'cdm' }[id]] = e.target.value; delete A.tk.orifice; q('#oriIn').innerHTML = oriForm(); oriOut();
  });
  document.addEventListener('click', e => {
    if (e.target.closest('#oriRun')) oriRun();
    if (e.target.closest('#injScan')) runScan(); if (e.target.closest('#injCmp')) ST.injector.runCompare(); if (e.target.closest('#coldRun')) coldPredict();
    const ut = e.target.closest('[data-injtype]'); if (ut) useType(ut.dataset.injtype);
    if (e.target.closest('#hfCav')) hfToggle('cavity'); if (e.target.closest('#hfBaf')) hfToggle('baffle');
    if (e.target.closest('#addSwirl')) addSwirl();
    if (e.target.closest('#addOri')) { const n2o = mx.prop().ox === 'N2O'; engine.edit('orifice_injector', { n_holes_ox: 24, n_holes_fuel: 24, cd_ox: n2o ? 0.66 : 0.7, cd_fuel: 0.7, n2o_model: 'nhne' }); C.noteChange(); }
    if (e.target.closest('#cfExample')) { q('#cfText').value = A.cfText = CF_EXAMPLE; q('#cfSource').value = A.cfSource = 'Made-up example'; delete A.tk.cfred; ST.injector.coldTest(); C.branchBar(); }
    if (e.target.closest('#cfRun')) reduce();
    if (e.target.closest('#cfAccept')) { const why = q('#cfWhy').value.trim(); if (!why) { q('#cfMsg').textContent = 'Give the reason first. It is kept with the design.'; return; } q('#cfMsg').textContent = ''; coldRun(q('#cfText').value, why); }
    if (e.target.closest('#cfUse')) { const x = (A.tk.cfred && A.tk.cfred.d || {}).injector; if (!x) return;
      engine.edit(x.path, x.value); C.noteChange(); C.log('Measured discharge coefficients are in the design, source: ' + (x.value.source || x.value.cd_source)); }
    if (e.target.closest('#injToCold')) { if (!A.frozen) { C.log('Cold flow in Test mode needs a frozen copy. Use Freeze as built on the Make page.', 'w'); return; } C.setMode('test'); C.selectNode('T5'); }
  });
  /* ---------- the branches ---------- */
  const K = kindOfInj, busy = id => () => !!(A.tk[id] && A.tk[id].busy), nm = x => (engine.cfg.name || 'design') + '_' + x + '.csv', elOnly = () => (K() === 'swirl' ? '' : K() === 'orifice' ? 'Plain holes have no elements' : 'No injector with elements in the design'), any_ = () => (K() === 'swirl' || K() === 'orifice' ? '' : 'No injector in the design'), wait_ = () => (injData() ? '' : 'Calculating');
  CAE_STATE.DYN['6.1'] = () => ringsNow().map((r, i) => ({ id: '6.1/ring' + (i + 1), label: 'Ring ' + (i + 1) + ', ' + r.n + (r.n === 1 ? ' element' : ' elements') }));
  const positions = i => { const f = injData().face, from = i < 0 ? 0 : f.rings.slice(0, i).reduce((a, x) => a + x.n, 0), L = i < 0 ? f.elements : f.elements.slice(from, from + f.rings[i].n); saveText(csvOf(['element', 'x_mm', 'y_mm'], L.map(e => [e.id, +e.x_mm.toFixed(4), +e.y_mm.toFixed(4)])), nm(i < 0 ? 'face' : 'ring' + (i + 1))); };
  C.branch('6.1', { act: { get label() { return K() === 'none' ? 'Add a swirl injector' : 'Compare element types'; }, doing: 'Comparing', run: () => (K() === 'none' ? addSwirl() : ST.injector.runCompare()), busy: () => !!(A.injCmp && A.injCmp.busy), off: () => (K() === 'blend' ? 'No sizing with water in the fuel' : '') }, key: () => (K() === 'orifice' ? engine.cfg.orifice_injector.n_holes_ox + ' + ' + engine.cfg.orifice_injector.n_holes_fuel + ' holes' : String((engine.cfg.injector || {}).n_elements || '')) });
  C.branchLine['6.1'] = id => { const i = ringAt(id), r = ringsNow()[i]; return !r ? {} : { act: { label: 'Save the positions, CSV', run: () => positions(i), off: wait_ }, about: () => 'Distances, flow and O/F of this ring', key: () => 'R ' + mx.mm(r.radius_mm, 1) + ' ' + mx.umm() }; };
  C.branch('6.4', { act: { label: 'Compare counts', doing: 'Sizing', run: runScan, busy: busy('injscan'), off: elOnly }, key: () => { const n = (engine.cfg.injector || {}).n_elements; return n ? String(n) : ''; } });
  C.branch('6.2', { act: { label: 'Save as CSV', run: () => { const j = injData().jets, ks = ['mdot', 'velocity', 'velocity_ideal', 'momentum_rate_N', 'full_cone_deg', 'film_mm']; saveText(csvOf(['circuit'].concat(ks), j.circuits.map(c => [c.circuit].concat(ks.map(k => c[k])))), nm('jets')); }, off: () => any_() || wait_() || (injData().jets ? '' : 'No jets for this injector') }, key: () => { const d = injData(), c = d && d.jets && d.jets.circuits[0]; return c ? fmt(c.velocity, 0) + ' m/s' : ''; } });
  const coax = () => { const d = injData(); return d && d.coax; };
  C.branch('6.6', { act: { label: 'Set the recess to the outer wall', run: () => { const v = +(coax().sheets.collision_length_mm * 1e-3).toPrecision(3); engine.edit('injector.layout', Object.assign({}, engine.cfg.injector.layout || {}, { recess: v })); C.noteChange(); C.log('Recess ' + C.mmT(v * 1e3, 2) + ': the inner sheet meets the outer wall at the end of the post (one undoable edit).', 'k'); }, off: () => (K() !== 'swirl' || typed() ? 'Bi-swirl coaxial elements only' : !coax() ? 'Calculating' : isNum(coax().sheets.recess_mm) && Math.abs(coax().sheets.recess_mm - coax().sheets.collision_length_mm) < 0.02 * coax().sheets.collision_length_mm ? 'The recess is at the outer wall' : '') }, key: () => { const s = coax() && coax().sheets; return s ? (isNum(s.recess_mm) ? mx.mm(s.recess_mm, 2) + ' ' + mx.umm() : 'none') : ''; } });
  C.branch('6.7', { act: { label: 'Save the positions, CSV', run: () => positions(-1), off: () => elOnly() || wait_() }, key: () => { const f = (injData() || {}).face; return f ? f.elements.length + ' placed' : ''; }, st: () => { const f = (injData() || {}).face; if (!f) return null; const bad = f.checks.filter(c => !c.ok); return bad.length ? ['fail', 'Cannot be built: ' + bad.map(c => c.name).join(', ')] : f.incomplete.length ? ['warn', 'Not checked, not given: ' + f.incomplete.join(', ')] : ['pass', 'Checks pass']; } });
  C.branch('6.9', { act: { label: 'Save as CSV', run: () => { const g = injData().wall_gas; saveText(csvOf(['ring', 'elements', 'radius_mm', 'ox_share', 'fuel_share', 'of'], g.rings.map((r, i) => [i + 1, r.n, r.radius_mm, r.ox_share, r.fuel_share, r.of])), nm('rings')); }, off: () => elOnly() || wait_() || ((injData().wall_gas || {}).rings ? '' : 'No ring mixture for this injector') }, key: () => { const g = (injData() || {}).wall_gas, r = g && g.rings && g.rings[g.rings.length - 1]; return r ? 'O/F ' + fmt(r.of, 2) : ''; } });
  const eff = () => { const t = C.fresh('injcstar', {}); return t && t.d; };
  C.branch('6.8', { act: { label: 'Save as CSV', run: () => { const d = eff(); saveText(csvOf(['element', 'propellants', 'low', 'high', 'pc_low_bar', 'pc_high_bar', 'source'], [['input', '', d.eta_input, d.eta_input, '', '', '']].concat(d.model ? [['predicted, fails its engine tests', '', d.model.eta_cstar, d.model.eta_cstar, '', '', '']] : [], ((d.literature || {}).records || []).map(x => [x.element, x.propellants, x.low, x.high, x.pc_low_bar, x.pc_high_bar, x.source]))), nm('cstar_efficiency')); }, off: () => any_() || (eff() ? '' : 'Calculating') }, key: () => fmt(engine.cfg.operating.eta_cstar || 1, 2) });
  /* the least dp/pc of both sides with a gain sum of 1, from the map of the chug screen, up to the next 0.005 */
  const stab = () => C.taskData('stab'), stableDp = () => { const g = (stab() || {}).gain_map || []; for (let i = 1; i < g.length; i++) if (g[i - 1].gain_sum > 1 && g[i].gain_sum <= 1) { const a = g[i - 1], b = g[i]; return Math.ceil((a.dp_over_pc + (a.gain_sum - 1) / (a.gain_sum - b.gain_sum) * (b.dp_over_pc - a.dp_over_pc)) * 200 + 1e-6) / 200; } return null; };
  const setStable = { get label() { return engine.cfg.feed ? 'Set the least stable Δp' : 'Add the feed pressures'; }, run: () => { if (!engine.cfg.feed) { C.addFeedPressures(); return; } const v = stableDp(); engine.edit({ 'feed.dp_inj_over_pc_fuel': v, 'feed.dp_inj_over_pc_ox': v }); C.noteChange(); C.log('Injector pressure drop ' + fmt(v, 3) + ' of the chamber pressure on both sides, the least with a gain sum below 1 (one undoable edit). The feed must give the pressure.', 'k'); }, off: () => (!engine.cfg.feed ? '' : !stab() ? 'Calculating' : stab().unconditionally_stable ? 'The gain sum is below 1' : stableDp() == null ? 'No pressure drop in the map is enough' : '') };
  const hfd = () => (injData() || {}).high_frequency, W_ = { grows: 'fail', 'may grow': 'warn' };
  const boil = () => { const d = injData(); return d && d.boiling; }, boilBad = b => ['fuel', 'ox'].filter(s => !b[s].ok);
  C.branch('6.12', { act: { label: 'Save as CSV', run: () => { const b = boil(); saveText(csvOf(['circuit', 'T_K', 'p_vapour_Pa', 'p_ahead_Pa', 'pc_Pa', 'state'], ['fuel', 'ox'].map(s => [s, b[s].T, b[s].p_vap, b[s].p_in, b[s].pc, b[s].state])), nm('boiling')); }, off: () => any_() || wait_() || (boil() ? '' : 'No result for this injector') },
    key: () => { const b = boil(); return !b ? '' : boilBad(b).length ? 'not checked' : ['fuel', 'ox'].every(s => b[s].state === 'liquid') ? 'liquid' : 'covered'; }, st: () => { const b = boil(); if (!b) return null; const n = boilBad(b); return n.length ? ['warn', C.unitText(String(b[n[0]].text || 'Not checked').replace(/^NOT CHECKED: /, ''))] : ['pass', 'The flow model covers both propellants as they arrive']; } });
  C.branch('6.3', { act: setStable, key: () => { const s = stab(); return s ? 'gain ' + fmt(s.gain_sum, 2) : ''; } });
  C.branch('6.3/chug', { act: setStable, about: () => 'Feed-coupled oscillation: gain sum against the injector pressure drop', key: () => { const s = stab(); return s ? 'gain ' + fmt(s.gain_sum, 2) : ''; }, st: () => { const s = stab(); return s ? (s.unconditionally_stable ? ['pass', 'Unconditionally stable'] : ['warn', 'Gain sum above 1']) : null; } });
  C.branch('6.3/hf', { act: { get label() { return ((engine.cfg.injector || {}).high_frequency || {}).cavity ? 'Remove acoustic cavities' : 'Add acoustic cavities'; }, run: () => hfToggle('cavity'), off: () => elOnly() || wait_() }, about: () => 'Combustion response against the acoustic modes', key: () => { const h = hfd(); return h && h.modes.length ? h.modes.length + ' modes' : ''; },
    st: () => { const h = hfd(), b = h && h.modes.filter(m => W_[m.result]); return !h || !h.modes.length ? null : b.length ? [b.some(m => m.result === 'grows') ? 'fail' : 'warn', b.length + ' of ' + h.modes.length + ' modes ' + (b.some(m => m.result === 'grows') ? 'grow or may grow' : 'may grow')] : h.modes.every(m => m.result) ? ['warn', 'Every mode decays, unvalidated'] : ['warn', 'Not checked: no combustion response']; } });
  const coldOff = () => { const t = C.fresh('cold', COLDP), j = [].concat(engine.cfg.cooling || [])[0]; return any_() || (!j ? 'Needs a cooling jacket in the design' : j.coolant === 'LOX' ? 'Not available for a jacket cooled by LOX' : '') || (t && t.d ? 'Up to date' : ''); };
  C.branch('6.10', { act: { label: 'Run the cold flow', doing: 'Running', run: coldPredict, busy: busy('cold'), off: coldOff }, key: () => { const d = injData(); return d ? fmt(cdaOf(d).fuel, 1) + ' mm²' : ''; } });
  C.branch('6.10/water', { act: { label: 'Run the cold flow', doing: 'Running', run: coldPredict, busy: busy('cold'), off: coldOff }, about: () => 'Water flow of each circuit against pressure drop', key: () => (C.fresh('cold', COLDP) && A.tk.cold.d ? 'run' : '') });
  C.branch('6.10/test', { act: { label: 'Reduce the test', doing: 'Reducing', run: reduce, busy: busy('cfred'), off: () => any_() || ((A.cfText || '').trim() ? '' : 'No test points yet') }, about: () => 'Measured flow area from the test points', key: () => { const t = A.tk.cfred && A.tk.cfred.d, c = t && t.circuits; return c ? Object.keys(c).map(k => (k === 'ox' ? oxN() : 'fuel') + ' ×' + fmt(c[k].ratio, 2)).join(', ') : ''; } });
  C.branch('6.5', { act: { label: 'Size the orifice', doing: 'Sizing', run: oriRun, busy: busy('orifice') }, key: () => { const d = A.tk.orifice && A.tk.orifice.d; return d ? mx.mm(d.d_hole * 1e3, 2) + ' ' + mx.umm() : ''; } });
  C.injViz = { elementSVG, data: () => mx.auto('injector', 'injector', {}, 'Injector sizing', 'injector').d };
  C.ROWS.injector.push({ k: 'etai', lab: 'c* efficiency', path: 'operating.eta_cstar', kind: '', dp: 3, wk: 'injector-cstar', hide: () => C.here() !== '6.8' });      /* the input of Combustion, on the page that compares it */
})(CAE);
