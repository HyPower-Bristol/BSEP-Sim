// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: a page for each branch of the model tree. A click on 4.3 Channels leaves the inputs, results and wiki links of the channels on the page,
   and a click on 4 Cooling shows the whole stage again. The address holds the branch: #preset=NAME&stage=cooling&node=4.3 opens it, and Back returns to the one before.
   The page itself is not rebuilt: a style sheet hides what is not part of the branch, so a refresh of the results cannot bring it back.
   VIEW: branch -> rows (inputs, keys of C.ROWS), secs (cards of the left column), side (true, or selectors in the right column), wiki ([WIKIMAP id, label]). */
(function (C) {
  const { q, H, A } = C, ST = C.STATE;
  const V = (rows, secs, side, wiki) => ({ rows: rows ? rows.split(' ') : [], secs: secs ? secs.split(' ') : [], side, wiki });
  const VIEW = C.BRANCH_VIEW = {
    '1.1': V('fuel ox fT fp fpv', 'sec-gas', true, [['perf', 'Performance'], ['coolant-props', 'Fluid properties']]),
    '1.2': V('thrust pc of eta dt md', '', true, [['perf', 'Performance'], ['delivered', 'Delivered values']]),
    '1.3': V('fuel ox pc of', 'sec-gas', true, [['perf', 'Gas properties']]),
    '1.4': V('pc of eta', 'sec-sweeps', false, [['sweep', 'Sweeps']]),
    '1.5': V('pc of', 'sec-window', false, [['wall-temp', 'Wall temperature'], ['wall-limit', 'Hot-wall limit']]),
    '1.6': V('fuel ox pc of', 'sec-products', false, [['gas-products', 'Combustion products']]),
    '2.1': V('eps pe pam', 'sec-mach sec-wallp sec-side', true, [['perf', 'Expansion'], ['separation', 'Separation'], ['side-load', 'Side load']]),
    '2.2': V('eps ls contr div alp tn te tnc tec mta mld mmd mte lf tc', 'sec-contour sec-size sec-bell', true, [['contour', 'Contour'], ['contour-file', 'Contour from a file'], ['size-limits', 'Size limits'], ['bell-length', 'Bell inside a length']]),
    '2.3': V('eps div', 'sec-losses', true, [['delivered', 'Delivered values'], ['bl-loss', 'Boundary-layer loss']]),
    '2.4': V('eps pam', 'sec-alt', false, [['perf', 'Performance'], ['separation', 'Separation']]),
    '2.5': V('eps div', 'sec-flow sec-exhaust', false, [['cfd-gas', 'Flow field'], ['exhaust-loads', 'Exhaust on the stand']]),
    '2.6': V('eps', 'sec-sweeps', false, [['sweep', 'Sweeps']]),
    '2.7': V('eps', 'sec-ext', false, [['nozzle-ext', 'Extension and swap']]),
    '2.8': V('eps contr fa fze', 'sec-expand', false, [['finite-area', 'Finite-area chamber'], ['freeze-point', 'Freeze point']]),
    '2.9': V('eps ls contr', 'sec-rules', false, [['sizing-rules', 'Sizing checks']]),
    '3.1': V('liner shell', 'sec-library sec-preview sec-assign', true, [['liner-registry', 'Liner library']]),
    '3.2': V('liner tc mc ec ra lim shell', 'sec-assign', true, [['liner', 'Liner'], ['allowables', 'Strength data']]),
    '3.3': V('', 'sec-compare', false, [['material-compare', 'Comparing materials']]),
    '3.4': V('liner shell', 'sec-whatif', false, [['material-whatif', 'Other liners']]),
    '4.1': V('cool tin', 'sec-press sec-margin', ['#sec-jacket'], [['coolant-props', 'Coolant']]),
    '4.2': V('ra sil sc hl lim', 'sec-flux sec-gas', ['#sec-jacket + *'], [['heat-load', 'Heat load'], ['gas-integral', 'Gas side']]),
    '4.3': V('n hx wth wch wex hth hch hex hprof wprof rib roof roofps wl', 'sec-fe', ['#sec-channels', '#sec-channels + *'], [['channels', 'Channels']]),
    '4.4': V('n hx dpj', 'sec-press', ['#sec-jacket'], [['cooling-layout', 'Jacket layout'], ['channels', 'Channels']]),
    '4.5': V('cool tin n wl sc hl lim', 'sec-wall sec-flux sec-press sec-margin sec-fe', true, [['wall-temp', 'Wall temperature'], ['wall-limit', 'Hot-wall limit']]),
    '4.6': V('', 'sec-trans', false, [['transient', 'Transient']]),
    '4.7': V('', 'sec-trans', false, [['sens', 'Sensitivity']]),
    '4.8': V('o_rough o_rbasis o_rval o_rsk o_rfrom o_rto o_rsm', 'sec-rough', false, [['rough', 'Roughness']]),
    '4.9': V('o_coat o_ct o_ck o_cbt o_cbk o_cbl o_csl', 'sec-coat', false, [['tbc', 'Coating']]),
    '4.10': V('o_sax o_sip o_sw2 o_boil', 'sec-screens', ['#results'], [['axial', 'Axial conduction'], ['ipa-decomp', 'IPA decomposition'], ['wall-section', '2-D wall section'], ['flow-boiling', 'Boiling coolant']]),
    '4.11': V('n', 'sec-fault', false, [['fault', 'Channel fault']]),
    '4.12': V('', 'sec-tc', false, [['tc-placement', 'Thermocouples']]),
    '4.13': V('', 'sec-soak', false, [['soak-back', 'Soak-back']]),
    '4.14': V('', 'sec-uncooled', false, [['uncooled', 'Chamber without a jacket']]),
    '4.15': V('o_she', 'sec-headend', false, [['head-end', 'Wall near the injector']]),
    '4.16': V('', 'sec-layer', false, [['gas-layer', 'Boundary layer']]),
    '5.1': V('fires sf meop rv pf bf pr nf bt co ts cond', 'sec-glance', true, [['limit-defs', 'Limits']]),
    '5.2': V('sf co ts pr cond', 'sec-stress sec-util sec-bree sec-printed', true, [['stress', 'Wall stress']]),
    '5.3': V('co ts cond', 'sec-fe sec-window', false, [['stress', 'Wall stress']]),
    '5.4': V('fires nf bt pr cond', 'sec-fires sec-life', true, [['three-fires', 'Three fires'], ['life', 'Life']]),
    '5.5': V('meop rv pf bf co', 'sec-checks', true, [['allowables', 'Strength data']]),
    '5.6': V('', 'sec-3d', false, [['sector-3d', '3-D sector']]),
    '5.9': V('meop pf bf', 'sec-joints', false, [['st-joints', 'Bolted joints']]),
    '5.10': V('fires ts', 'sec-flaw', false, [['st-flaw', 'Flaw in the wall']]),
    '5.11': V('', 'sec-pstrain', false, [['st-pstrain', 'Print distortion']]),
    '6.1': V('n dpf dpo tp cone nio nif rbo rbf', 'sec-els sec-cold sec-coldred', true, [['injector', 'Injector']]),
    '6.2': V('n tp cone', 'sec-spray', true, [['injector', 'Injector']]),
    '6.3': V('dpf dpo', 'sec-stab sec-hf sec-trade', true, [['stability', 'Stability']]),
    '6.4': V('n', 'sec-sweeps', false, [['injector', 'Injector']]),
    '6.5': V('', 'sec-orifice', false, [['orifice-tool', 'Plain orifice']]),
    '6.6': V('tp cone rec tol', 'sec-sheets', false, [['injector-coax', 'Coaxial sheets']]),
    '6.7': V('n rec pw plt pld', 'sec-face', false, [['injector-layout', 'Face layout']]),
    '6.8': V('n dpf dpo', 'sec-cstar', false, [['injector-cstar', 'c* efficiency']]),
    '6.9': V('n', 'sec-wallgas', false, [['injector-wall', 'Gas at the wall']]),
    '6.10': V('f_on f_t f_g f_l', 'sec-fplate', false, [['injector-face', 'Face plate']]),
    '7.1': V('pf po lf lo of oo mf mo sp', 'sec-budget sec-supply sec-stand', true, [['feed', 'Pressure budget'], ['supply-losses', 'Fittings and manifolds'], ['stand-limits', 'Stand limits']]),
    '7.2': V('pf po mf mo', 'sec-tanks', true, [['feed', 'Tanks']]),
    '7.3': V('lf lo of oo', 'sec-lines', true, [['feed', 'Feed']]),
    '7.4': V('', 'sec-gas', false, [['feed-gas', 'Tanks and gas']]),
    '7.5': V('', 'sec-burn', false, [['feed-burn', 'Burn']]),
    '7.6': V('', 'sec-start', false, [['feed-start', 'Start and stop'], ['feed-hardstart', 'Hard start']]),
    '7.7': V('', 'sec-trap', false, [['feed-trapped', 'Shut-in liquid']]),
    '7.8': V('', 'sec-manifold sec-ring', false, [['manifold-shape', 'Manifold shape'], ['manifold-spread', 'Flow spread'], ['ring-optimise', 'Ports and header size']]),
    '7.9': V('', 'sec-sequence', false, [['sequence', 'Test sequence'], ['sequence-chill', 'Chill-down'], ['sequence-purge', 'Purge']]),
    '7.10': V('', 'sec-feedcal', false, [['feed-calibration', 'Calibration from a fire']]),
    '8.1': V('', 'sec-ign', false, [['igniter', 'Torch'], ['igniter-spark', 'Spark']]),
    '8.2': V('', 'sec-igeng', false, [['igniter-engine', 'Against the engine'], ['igniter-delay', 'Late ignition']]),
    '8.3': V('', 'sec-igstart', false, [['igniter-start', 'Start sequence']]),
    '9.1': V('dir ov roofps fil gab lrib lroof lch lli', 'sec-print sec-hist sec-sections', true, [['fig-printability', 'Printability']]),
    '9.2': V('', 'sec-geo', false, [['contour', 'Contour'], ['channels', 'Channels']]),
    '9.3': V('', 'sec-export', false, [['geo-export', 'CAD export']]),
    '9.4': V('', 'sec-mass', false, [['mass-volumes', 'Mass and volume']]),
    '9.5': V('', 'sec-freeze', false, [['frozen-copy', 'Frozen copy']]),
    '9.7': V('', 'sec-stl', false, [['stl-check', 'Print check of a file']]),
    '9.8': V('', 'sec-stlgeo', false, [['stl-geometry', 'Geometry from a file']]),
    '10.1': V('', 'sec-veh', true, [['flight', 'Vehicle']]),
    '10.2': V('', 'sec-veh sec-flight', true, [['flight', 'Flight']]),
    '10.3': V('', 'sec-vehengine', true, [['flight-history', 'Engine history'], ['flight-tanks', 'Tank sizing']]),
    '10.4': V('', 'sec-vehlimits', true, [['flight-stages', 'Recovery and limits']]),
    '10.5': V('', 'sec-apogee', false, [['flight-apogee', 'Highest apogee']]),
    '11.1': V('', 'sec-extdef sec-extnotes', true, [['nozzle-ext', 'Extension and swap']]),
    '11.2': V('', 'sec-extperf', false, [['nozzle-ext', 'Extension and swap']]),
    '11.3': V('', 'sec-exttemp', false, [['nozzle-ext-structure', 'Wall and joint']]),
    '11.4': V('', 'sec-extchecks', false, [['nozzle-ext-structure', 'Wall and joint']])
  };
  const css = document.createElement('style'); css.id = 'branchcss'; document.head.appendChild(css);
  const kid = () => { if (A.mode !== 'design' || A.emb || A.node === A.stage) return null; const g = ST.TREE.find(x => x.stage === A.stage), k = g && g.kids.find(x => x.id === A.node); return k && VIEW[k.id] ? k : null; };

  const rules = (stage, v) => {
    const not = (list, f) => list.map(x => ':not(' + f(x) + ')').join(''), t = '#content table.q[data-inp="' + stage + '"] ', out = [];
    if (v.rows.length) out.push(t + 'tr[data-r]' + not(v.rows, k => '[data-r="' + k + '"]') + '{display:none}', t + 'tr.gh.sub{display:none}'); else out.push('#inpcol{display:none}#top{grid-template-columns:minmax(0,1fr)}');
    const L = '#body>.xy>.lcol', R = '#body>.xy>.side';
    if (v.secs.length) out.push(L + '>*' + not(v.secs.concat('sec-range'), k => '#' + k) + '{display:none}'); else out.push(L + '{display:none}');
    if (v.side === false) out.push(R + '{display:none}'); else if (Array.isArray(v.side)) out.push(R + '>*' + not(v.side, x => x) + '{display:none}');
    if (v.side === false || !v.secs.length) out.push('#body>.xy{grid-template-columns:minmax(0,1fr)}');
    out.push('#content:has(#fsAdd) .act.needfeed{display:flex}');
    return out.join('\n');
  };
  /* the line over the page: where this is, the way back, the wiki pages of the topic */
  const bar = k => {
    const s = ST.SID[A.stage], old = q('#brbar'); if (old) old.remove(); if (!k) return;
    const el = document.createElement('div'); el.id = 'brbar'; el.className = 'brbar';
    el.innerHTML = '<button class="bt sm" id="brall">All of ' + s.n + ' ' + H(s.name) + '</button><b>' + k.id + ' ' + H(k.label) + '</b><span class="sp"></span><span>Wiki:</span>' + VIEW[k.id].wiki.map(w => C.wk(w[0], H(w[1]))).join('');
    q('#content').insertBefore(el, q('#content').firstChild); q('#brall').onclick = () => C.gotoStage(A.stage);
  };
  /* a stage that is off, or without its block, shows one card with the way in: the branch then shows the whole stage */
  const there = v => !v.secs.length || v.secs.some(x => { const e = q('#' + x); return e && !e.hidden; });
  /* a branch page holds only its own cards, so it opens at the top, with the menus in view */
  C.branchShown = () => !!css.textContent;
  C.applyBranch = () => { const k = kid(), t = k && there(VIEW[k.id]) ? rules(A.stage, VIEW[k.id]) : ''; if (css.textContent !== t) css.textContent = t; bar(k); };

  /* ---- the address ---- */
  let from = false;      // a change that came from the address does not write it
  const params = () => new Map(location.hash.replace(/^#/, '').split('&').filter(Boolean).map(p => { const i = p.indexOf('='); return i < 0 ? [p, ''] : [p.slice(0, i), decodeURIComponent(p.slice(i + 1))]; }));
  const address = () => {
    const p = params(), src = engine.s.src || {}; ['preset', 'design', 'stage', 'node', 'mode', 'emb'].forEach(k => p.delete(k));
    const out = []; if (src.kind && src.name) out.push([src.kind, src.name]);
    if (A.mode === 'test') out.push(['mode', 'test'], ['node', A.node]); else { out.push(['stage', A.stage]); if (A.node && A.node !== A.stage) out.push(['node', A.node]); }
    return '#' + out.concat([...p]).map(([k, v]) => k + (v === '' ? '' : '=' + encodeURIComponent(v))).join('&');
  };
  const sync = () => { if (from || !window.__caeBooted) return; const a = address(); if (a === location.hash) return; history[location.hash ? 'pushState' : 'replaceState'](null, '', a); };
  C.openNode = async id => {
    if (/^r:/.test(id)) { if (A.mode === 'test') await C.setMode('design'); return C.openResult(id.slice(2)); }
    const test = /^T\d/.test(id), n = test || C.nodeOf(id); if (!n) return false;
    if (test) { if (A.mode !== 'test') await C.setMode('test'); if (A.frozen) C.selectNode(id); return true; }
    if (A.mode === 'test') await C.setMode('design');
    A.tab = /^ST\./.test(id) ? 'studies' : /^R\./.test(id) ? 'results' : 'model';
    if (ST.SID[id]) C.gotoStage(id); else C.selectNode(id);
    return true;
  };
  window.addEventListener('popstate', async () => {
    if (!window.__caeBooted) return; const p = params(), id = p.get('node') || p.get('stage'); if (!id) return;
    from = true; try { await C.openNode(id); } finally { from = false; }
  });

  const rc = C.renderContent; C.renderContent = () => { C.applyBranch(); rc(); C.applyBranch(); sync(); };
})(CAE);
