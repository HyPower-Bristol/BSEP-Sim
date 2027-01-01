// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Studies tab and the Range / Target / Limit chips.
   One Study object (A.study): a Hold / Vary / Compare board across the stages, variables from the inputs whose chip is Range, goals and limits, a method
   (sweep, optimise, Pareto, what-if, material compare, best per material, O/F and p_c map, solve to a target), runs listed in the Job manager, results
   as charts, and "Use this design" as one undoable edit. Every run is an existing server task (sweep, optimise, sensitivity, problem) or one of the two
   additive tasks in server/cae_studies.py (st_materials, st_opmap). Nothing here invents a number. */
(function (C) {
  const { q, qa, H, GL, A, wk, cap, el, cv, SY } = C, ST = C.STATE;
  const STG = ['combustion', 'nozzle', 'material', 'cooling', 'structure', 'injector', 'feed'];
  const strip = s => String(s == null ? '' : s).replace(/<[^>]+>/g, '');
  const sname = id => ST.SID[id].name;
  const kvals = (k, v) => (k ? KIND[k].to(v) : v);
  A.vars = A.vars || {}; A.versions = A.versions || []; A.ghost = null;

  /* ---- native pages in the dock tabs: a page id registered in C.natPages is opened into the content area through A.emb ---- */
  C.natPages = C.natPages || {};
  const rh0 = C.renderHead, at0 = C.afterTask;
  const isNat = () => A.emb && C.natPages[A.emb.page];
  C.openEmbed = (page, node) => { const n = C.natPages[page]; if (!n) { C.log('No page named ' + page + '.', 'w'); return; } A.emb = { page, node: node || null }; if (n.stage && (n.stage !== 'cooling' || ((engine.cfg || {}).cooling || []).length)) A.stage = n.stage;      /* the viewport shows the field of this stage */ A.tab = /^r:/.test(page) ? 'results' : 'studies'; const nd = node || (A.tab === 'results' ? ST.RESULTS : ST.STUDIES).find(x => x.emb === page); A.node = nd && nd.id || node || null; if (n.enter) n.enter(A.node); C.renderTree(); C.renderContent(); C.drawView(); };
  C.natFull = () => '<div id="natnote"></div><div class="nat" id="nat"></div>';
  /* the note over an open result page when the design was refused. It stands beside the page, so that a refusal needs no redraw and typed values stay. */
  C.natNote = () => {
    const el = q('#natnote'); if (!el) return; const e = engine.s.serverError, t = /^r:/.test((A.emb || {}).page || '') ? CAE_FIX.refusal({ blocked: engine.blocked(), invalid: C.validWhy(), error: e && (e.message || 'see its inputs'), t1: !engine.stale1(), t2: !engine.stale2() }) : '';
    if (el.dataset.t === t) return; el.dataset.t = t; el.innerHTML = t ? '<div class="banner bad">' + GL.fail + '<span>' + H(t) + '</span></div>' : '';
  };
  C.natMount = () => { if (isNat()) { const n = C.natPages[A.emb.page]; n.mount && n.mount(A.emb.page); } };
  C.renderHead = () => { rh0(); if (isNat() && A.mode !== 'test') { const t = q('#chead .ttl'); if (t) t.textContent = C.natPages[A.emb.page].title || ''; const pg = q('#page'); if (pg) pg.style.setProperty('--mod', 'var(--a-neutral)'); } };
  C.afterTask = id => { at0(id); if (isNat()) { const n = C.natPages[A.emb.page]; n.after && n.after(id); } };

  /* ================================================================== chips: Range / Target / Limit on every numeric input ================================================================== */
  const rowKey = r => (r.core ? 'q:' + r.core : r.path || (r.multi && r.multi[1]) || (r.limit && 'limit:' + r.limit) || (r.perf && 'perf:' + r.perf) || (r.solved && 'solved:' + r.solved) || r.k);
  const stageOfRow = r => Object.keys(C.ROWS).find(s => C.ROWS[s].includes(r));
  const rowByKey = key => { for (const s in C.ROWS) { const r = C.ROWS[s].find(x => rowKey(x) === key); if (r) return r; } return null; };
  const METRIC_OF = { 'limit:T_wg_max': 'T_wg_max_K', 'solved:fuel_p_margin': 'pressure_margin_bar', 'solved:jacket_dp': 'jacket_dp_bar' };
  /* a change of the chips is one step of undo, like an edit of a value */
  const chipStep = f => { const was = JSON.stringify(A.vars), r = f(); if (JSON.stringify(A.vars) !== was) { engine.mark('chips' + performance.now(), JSON.parse(was)); } return r; };
  engine.holdModes(() => A.vars, v => { A.vars = v; });      /* they go into the design file when it is saved */
  C.solvable = key => !!METRIC_OF[key];      /* the targets that Solve to a target takes */
  C.varOf = r => { const v = A.vars[rowKey(r)] || null; return v && v.state === 'range' && !C.canRange(r) ? null : v; };      /* a Range set before a profile of points came has nothing to move */
  C.chipEff = (r, e0) => { const v = C.varOf(r); return v ? { state: v.state, spec: v } : e0; };
  C.hasPoints = r => { const f = ((engine.cfg.cooling || [])[0] || {})[r.vkey.split('.').pop()]; return !!(f && f.points && f.points.length); };
  C.canRange = r => !!r.core || C.rowAllowed(r).includes('range');
  C.rowAllowed = r => {
    if (r.core) return null;
    if (r.stRow) return C.hasPoints(r) ? ['fixed', 'limit'] : ['fixed', 'range', 'limit'];      /* a size at the chamber, throat or exit. A profile of points has no such size to move */
    if (r.get || r.text || r.prof || r.html || r.head || r.pick || r.plain) return ['fixed'];          /* plain: two rows share one path */
    if (r.asLimit) return ['limit'];                                        /* a requirement sets a pass line, no result follows it */
    if (r.acts && !r.acts()) return ['fixed'];      /* no result follows it in this design */
    if (r.type === 'choice') return C.choicesFor(r).length > 1 && !r.noVar ? ['fixed', 'range'] : ['fixed'];
    if (r.limit) return ['limit', 'target'];
    if (r.solved) return r.perf ? ['solve', 'limit'] : ['solve', 'limit', 'target'];      /* perf: no study solves for it, so no Target */
    return r.noVar ? ['fixed', 'limit'] : ['fixed', 'range', 'limit'];      /* noVar: no result follows it */
  };
  /* project print limits held as floors on a Range: the liner and the roof angle are variables, so their limits bound the span */
  const FLOOR = { 'cooling.0.wall.throat': 'liner_min', 'cooling.0.roof_overhang_deg': 'roof_min' };
  const floorOf = path => { const k = FLOOR[path], l = k && engine.s.t1 && engine.s.t1.limit_defs && engine.s.t1.limit_defs[k]; return l && l.min != null ? l.min : null; };
  const withFloor = (r, d) => { const fl = floorOf(r.path || (r.multi && r.multi[1])); return d && fl != null ? [Math.max(d[0], fl), Math.max(d[1], fl * 1.05)] : d; };
  /* where a Range starts on an input that is not set or is zero */
  const SPAN = { 'cooling.0.p_in': () => { const pc = (engine.cfg.operating || {}).pc; return pc ? [1.4 * pc, 2 * pc] : null; }, 'cooling.0.roof_gable_deg': () => [20, 45], 'cooling.0.corner_fillet': () => [1e-4, 3e-4] };
  const defRange = r => {
    if (SPAN[r.path] && !C.rowVal(r)) return SPAN[r.path]();
    const held = C.rowVal(r), cur = +(held == null ? (r.def != null ? r.def : r.seed) : held); if (!isFinite(cur) || cur === 0) return null;      /* def: the value that is used while nothing is typed. seed: where a Range starts when there is none */
    if (r.core === 'of') return [cur * 0.85, cur * 1.15];
    if (kindFor(r) === 'T') return [cur - 15, cur + 15];                      /* kelvin: a share of an absolute temperature leaves the property tables */
    if (r.int) { const lo = Math.max(1, Math.round(cur * 0.6)); return [lo, Math.max(lo + 1, Math.round(cur * 1.4))]; }      /* one element ranges to two */
    return withFloor(r, [cur * 0.8, cur * 1.2]);
  };
  const kindFor = r => (r.core ? ({ thrust: 'F', d_t: 'Lmm', pc: 'P', mdot: 'M', pe: 'P' }[r.core] || '') : C.rowKind(r));
  const unitOf = r => (r.core ? (kindFor(r) ? ku(kindFor(r)) : '') : C.rowUnit(r));
  const fmtv = (r, x) => { const k = kindFor(r); return sig(k ? KIND[k].to(x) : x, 4); };
  /* shown under the value: the input stays editable, the chip's span or aim is added */
  C.varCell = r => {
    const v = C.varOf(r); if (!v) return ''; const u = H(unitOf(r)), f = x => fmtv(r, x), note = t => '<i class="now">' + t + '</i>';
    if (v.state === 'range') return note(r.type === 'choice' ? 'range: ' + (v.choices ? v.choices.length + ' choices' : 'all choices') : 'range ' + C.chipSpan(r, v) + ' ' + u);
    if (v.state === 'target') return note('aim ' + f(v.value) + ' ' + u);
    if (v.state === 'limit') return note('limit ' + C.chipSpan(r, v) + ' ' + u);
    return '';
  };
  /* the ends of a Range or a Limit as they are read on the screen: a kind that flips (overhang) shows its highest held value first */
  const flips = r => !!(KIND[kindFor(r)] || {}).flip, ends = (r, v) => (flips(r) ? [v.max, v.min] : [v.min, v.max]);
  C.chipSpan = (r, v) => { const [a, b] = ends(r, v), f = x => fmtv(r, x); return a != null ? (b != null ? f(a) + ' to ' + f(b) : 'at least ' + f(a)) : 'up to ' + f(b); };
  C.rowKeyOf = rowKey; C.rowKindOf = kindFor; C.rowUnitOf = unitOf; C.chipText = fmtv;
  C.chipExtra = (r, s, sp, kk, u) => {
    if (r.core && s === 'target') { const v = sp.value != null ? sp.value : +C.rowVal(r); return '<span style="margin-left:auto"><input type="text" data-mm="value" style="width:70px" value="' + (isFinite(v) ? sig(kk ? KIND[kk].to(v) : v, 5) : '') + '"> ' + H(u) + '</span>'; }
    if (r.core && s !== 'range') return null;      /* a core quantity offers its Range span here, like every other input */
    if (r.asLimit) return '<span></span>';
    const inp = (nm, val) => '<input type="text" data-mm="' + nm + '" style="width:70px" value="' + H(val == null ? '' : sig(kk ? KIND[kk].to(val) : val, 4)) + '">';
    if (s === 'range') { if (r.type === 'choice') return '<span style="margin-left:auto;color:#666">all choices</span>'; const R = C.rowRange && C.rowRange(r), d = (defRange(r) || []).map(v => (R ? Math.min(R[1], Math.max(R[0], v)) : v)); return '<span style="margin-left:auto">' + ((e) => inp('min', e[0]) + ' to ' + inp('max', e[1]))(ends(r, { min: sp.min != null ? sp.min : d[0], max: sp.max != null ? sp.max : d[1] })) + ' ' + H(u) + '</span>'; }
    if (s === 'limit') return '<span style="margin-left:auto">' + inp('min', ends(r, sp)[0]) + ' to ' + inp('max', ends(r, sp)[1]) + ' ' + H(u) + '</span>';
    if (s === 'target') return '<span style="margin-left:auto">' + inp('value', sp.value) + ' ' + H(u) + '</span>';
    return '';
  };
  C.chipNote = r => (r.limit || r.solved ? 'Limit: checked against the value now and in studies.' + (r.limit ? ' Both boxes blank gives the limit of the material back.' : '') + ' Target: the value a study aims at.' : r.type === 'choice' ? 'Range works the design with every option and lists the results on this page.' : 'Range works the design over the span and lists the results on this page. Studies vary it over the same span. Limit checks the value against the span.');
  /* returns true when the chip dialog's OK was handled here (the caller then does nothing else) */
  C.commitVar = (r, st, root, kk) => chipStep(() => commit(r, st, root, kk));
  const commit = (r, st, root, kk) => {
    const key = rowKey(r); if (r.asLimit) return false; if (!st) return !!(r.limit || r.solved);
    if (r.core && st !== 'range') { delete A.vars[key]; return false; }
    if (r.core && engine.states[r.core] && engine.states[r.core].state !== 'fixed') engine.setQ(r.core, null);      /* a Range starts from the value held now */
    const on = q('input[name=st]:checked', root), rad = (on && on.closest('.rad')) || root;      /* the boxes beside the state picked: Range and Limit each have their own pair */
    const mn = q(flips(r) ? '[data-mm=max]' : '[data-mm=min]', rad), mx = q(flips(r) ? '[data-mm=min]' : '[data-mm=max]', rad), vl = q('[data-mm=value]', rad), cvt = x => { const n = num(x); return isNum(n) ? (kk ? KIND[kk].from(n) : n) : null; };
    if (st === 'fixed' || (r.solved && st === 'solve')) { delete A.vars[key]; C.log(strip(r.lab) + ': ' + CHIPW_(st)); return !!(r.limit || r.solved); }
    if (st === 'solve') { delete A.vars[key]; return false; }
    const spec = { state: st, stage: stageOfRow(r), k: r.k, core: r.core || null };
    if (st === 'range') {
      if (r.type !== 'choice') { let lo = mn ? cvt(mn.value) : null, hi = mx ? cvt(mx.value) : null; const d = defRange(r); if (lo == null && d) lo = d[0]; if (hi == null && d) hi = d[1]; if (lo == null || hi == null || !(hi > lo)) { C.log('Range needs a lowest value below its highest.', 'w'); return true; } spec.min = lo; spec.max = hi; spec.n = (A.vars[key] || {}).n || 5; }
    } else if (st === 'limit') { spec.min = mn ? cvt(mn.value) : null; spec.max = mx ? cvt(mx.value) : null; if (spec.min == null && spec.max == null) { delete A.vars[key]; return true; } }
    else if (st === 'target') { spec.value = vl ? cvt(vl.value) : null; if (spec.value == null) { C.log('Target needs a value.', 'w'); return true; } }
    else return false;
    A.vars[key] = spec; C.log(strip(r.lab) + ': ' + CHIPW_(st) + (st === 'range' && r.type !== 'choice' ? ' ' + C.chipSpan(r, spec) : st === 'target' ? ' ' + fmtv(r, spec.value) : '')); return true;
  };
  const CHIPW_ = s => C.CHIPW[s] || s;

  /* the variables a study may use: every Range chip (a core quantity or an input row) */
  C.studyVars = () => {
    const out = [];
    for (const key in A.vars) {
      const v = A.vars[key]; if (v.state !== 'range') continue; const r = rowByKey(key); if (!r || !C.canRange(r)) continue;
      const path = r.core ? CORE[r.core].path : r.path || (r.multi && r.multi[1]) || r.rp;
      out.push({ key, stage: v.stage || stageOfRow(r), path, label: strip(r.lab), kind: kindFor(r), unit: unitOf(r), lo: v.min, hi: v.max, n: v.n || 5, int: !!r.int, pts: v.pts, choice: r.type === 'choice' ? (v.choices || C.rangeChoices(r).map(c => c[0])) : null, row: r, core: r.core || null });
    }
    return out.sort((a, b) => STG.indexOf(a.stage) - STG.indexOf(b.stage));
  };
  const setRange = (stage, k, lo, hi) => { const r = (C.ROWS[stage] || []).find(x => x.k === k || x.core === k); if (!r) return; const key = rowKey(r); if (A.vars[key]) return; const d = lo == null ? defRange(r) : [lo, hi]; if (r.type === 'choice') { A.vars[key] = { state: 'range', stage, k: r.k, core: null }; return; } if (!d) return; A.vars[key] = { state: 'range', stage, k: r.k, core: r.core || null, min: d[0], max: d[1], n: 5 }; };
  const SUGGEST = { combustion: [['combustion', 'pc'], ['combustion', 'of']], nozzle: [['nozzle', 'eps'], ['nozzle', 'ls']], material: [['material', 'liner']], cooling: [['cooling', 'hx'], ['cooling', 'wl'], ['cooling', 'n']], injector: [['injector', 'dpf']], feed: [['feed', 'pf']], structure: [] };
  const suggest = stage => (SUGGEST[stage] || []).forEach(([s, k]) => setRange(s, k));

  /* ================================================================== the Study object ================================================================== */
  const S = C.study = { tpl: null, board: {}, goals: [{ metric: 'T_wg_max_K', sense: 'min' }], method: 'optimise', size: 'quick', step: 0.05, wi: null, runs: [], seq: 0, sel: null, col: null, used: null };
  STG.forEach(id => { S.board[id] = 'hold'; });
  const TPL = [
    { id: 'mat-hold', t: 'Material held, optimise cooling', vary: 'Cooling', aim: 'Hot wall down', on: 'Optimiser, minutes', board: { cooling: 'vary' }, method: 'optimise', goals: [{ metric: 'T_wg_max_K', sense: 'min' }] },
    { id: 'cool-hold', t: 'Cooling held, compare all materials', vary: 'Material', aim: 'Hot wall against each limit', on: 'Cooling march per liner, seconds', board: { material: 'compare' }, method: 'materials' },
    { id: 'best-mat', t: 'Best cooling per material', vary: 'Material, Cooling', aim: 'Hot wall down', on: 'Job, minutes per material', board: { material: 'compare', cooling: 'vary' }, method: 'best', goals: [{ metric: 'T_wg_max_K', sense: 'min' }] },
    { id: 'of-pc', t: 'O/F and p_c with this jacket', vary: 'Combustion', aim: 'Highest ' + strip(SY.isp) + ' under the wall limit', on: 'Cooling march per point, fast', board: { combustion: 'vary' }, method: 'opmap' },
    { id: 'whole', t: 'Whole engine', vary: 'Combustion, Nozzle, Cooling, Injector', aim: 'Hot wall and ' + strip(SY.isp), on: 'Optimiser, trade-off, minutes', board: { combustion: 'vary', nozzle: 'vary', cooling: 'vary', injector: 'vary' }, method: 'pareto', goals: [{ metric: 'T_wg_max_K', sense: 'min' }, { metric: 'isp_ideal_s', sense: 'max' }] },
    { id: 'pareto', t: 'Trade-off (Pareto)', vary: 'Any Range chips', aim: 'Two goals', on: 'Optimiser, minutes', board: {}, method: 'pareto', goals: [{ metric: 'T_wg_max_K', sense: 'min' }, { metric: 'isp_ideal_s', sense: 'max' }] },
    { id: 'whatif', t: 'What-if sensitivity', vary: 'One input at a time', aim: 'Tornado of the results', on: 'Cooling march per step, minutes', board: {}, method: 'whatif' },
    { id: 'solve', t: 'Solve to a target', vary: 'One Range chip', aim: 'Hot wall = Target', on: 'Solver, about a minute', board: {}, method: 'solve' }
  ];
  const METHODS = [['sweep', 'Sweep', 'Grid of up to four Range chips'], ['optimise', 'Optimise', 'One best design'], ['pareto', 'Pareto', 'Trade-off between two goals'], ['whatif', 'What-if', 'Tornado, one input at a time'],
    ['materials', 'Compare materials', 'Same design, each liner'], ['best', 'Best per material', 'Optimise each liner'], ['opmap', 'O/F and p_c map', 'Fixed hardware'], ['solve', 'Solve to a target', 'One unknown, one Target']];
  const applyTpl = t => chipStep(() => {
    S.tpl = t.id; STG.forEach(id => { S.board[id] = 'hold'; }); Object.assign(S.board, t.board); S.method = t.method; if (t.goals) S.goals = t.goals.map(g => Object.assign({}, g));
    STG.forEach(id => { if (S.board[id] === 'vary') suggest(id); if (S.board[id] === 'compare') suggest(id); });
    if (t.id === 'pareto') { ['combustion', 'cooling'].forEach(id => suggest(id)); }
    if (t.id === 'solve') { suggest('combustion'); const k = A.vars['q:of'] ? 'q:of' : null; if (k) A.vars['q:pc'] && delete A.vars['q:pc']; if (!A.vars['limit:T_wg_max'] || A.vars['limit:T_wg_max'].state !== 'target') { const ld = (engine.s.t1 && engine.s.t1.limit_defs) || {}, l = ld.T_wg_max && ld.T_wg_max.max || ld.T_wg_melt && ld.T_wg_melt.max; if (l) A.vars['limit:T_wg_max'] = { state: 'target', stage: 'cooling', k: 'lim', value: Math.round(l - 55) }; else C.log('No hot-wall limit is held for ' + engine.cfg.liner + ', so no wall target is set.', 'w'); } }
    C.log('Study template "' + t.t + '": board set, ' + C.studyVars().length + ' Range chip(s) in use.'); render();
  });
  const activeVars = () => { const any = STG.some(s => S.board[s] !== 'hold'); return C.studyVars().filter(v => !any || S.board[v.stage] === 'vary' || (S.board[v.stage] === 'compare' && v.choice) || (v.stage === 'combustion' && S.method === 'opmap')); };
  const metricsList = () => (A.metrics || []);
  const loadMetrics = async () => { const key = engine.key(); if (A.metrics && A.metricsKey === key) return; A.metricsKey = key; try { A.metrics = (await api('POST', '/api/metrics', { config: engine.cfg })).optimiser.filter(m => !m.name.includes('<')); } catch (e) { A.metrics = []; } render(); };
  const UDISP = { K: () => ku('T'), bar: () => ku('P'), Pa: () => ku('P') };
  /* the roof metric is held from horizontal, where more is better, and read as overhang from vertical, where less is: its value, words and ends turn over */
  const turned = n => n === 'roof_min_deg', opOf = o => (turned(o.metric) ? (o.op === '>=' ? '<=' : '>=') : o.op), atWord = o => (opOf(o) === '>=' ? 'at least ' : 'at most ');
  const mlabel = n => { const m = turned(n) ? { label: 'Largest overhang from vertical, as printed', unit: 'deg' } : metricsList().find(x => x.name === n); return m ? m.label + (m.unit && m.unit !== '-' ? ' (' + (UDISP[m.unit] ? UDISP[m.unit]() : (C.conv(m.unit) || { u: m.unit }).u) + ')' : '') : String(n).replace(/_K$/, '').replace(/_bar$/, '').replace(/_/g, ' '); };
  /* a metric value in the display unit (K and bar and Pa metrics follow the unit settings) */
  const mval = (n, v) => { if (v == null || !isFinite(v)) return v; if (turned(n)) return C.overhang(v); const u = munit(n); return u === 'K' ? KIND.T.to(v) : u === 'bar' ? KIND.P.to(v * 1e5) : u === 'Pa' ? KIND.P.to(v) : C.conv(u) ? C.conv(u).f(v) : v; };
  const munit = n => { const m = metricsList().find(x => x.name === n); return m && m.unit !== '-' ? m.unit : ''; };

  /* ================================================================== runs ================================================================== */
  const CLOSEST = 40;      /* designs spent on a feasible one near the starting design */
  const SIZE = { quick: { de: [4, 3], nsga2: [6, 3], grid: 3, lhs: 12 }, standard: { de: [5, 6], nsga2: [8, 6], grid: 4, lhs: 30 }, thorough: { de: [8, 10], nsga2: [12, 10], grid: 5, lhs: 60 } };
  /* Solve for a Target chip, from the card on a stage page */
  C.solveFor = () => { S.method = 'solve'; S.tpl = 'solve'; STG.forEach(id => { S.board[id] = 'hold'; }); C.openEmbed('st:board', 'ST.solve'); };
  const limitsNow = () => { const sl = engine.s.t1 && engine.s.t1.study_limits; const L = sl ? sl.limits.map(l => ({ metric: l.metric, op: l.op, limit: l.metric === 'T_wg_max_K' ? Math.round(l.limit) : l.limit, source: l.source })) : []; const v = A.vars['limit:T_wg_max']; if (v && v.state === 'limit' && v.max != null) { const i = L.findIndex(x => x.metric === 'T_wg_max_K'); const e = { metric: 'T_wg_max_K', op: '<=', limit: v.max, source: 'Limit chip on the hot wall' }; if (i >= 0) L[i] = e; else L.push(e); }
    const ld = (engine.s.t1 && engine.s.t1.limit_defs) || {};
    [['rib_min', 'rib_min_mm', 1e3], ['channel_min', 'channel_min_mm', 1e3], ['liner_min', 'liner_min_mm', 1e3], ['roof_min', 'roof_min_deg', 1]].forEach(([k, metric, f]) => { const l = ld[k]; if (l && l.min != null && !L.some(x => x.metric === metric)) L.push({ metric, op: '>=', limit: +(l.min * f).toFixed(3), source: l.source }); });
    if (engine.cfg.feed && engine.cfg.feed.mdot_fuel_max != null && !L.some(x => x.metric === 'mdot_fuel_margin_kg_s')) L.push({ metric: 'mdot_fuel_margin_kg_s', op: '>=', limit: 0, source: 'Feed block: the stand fuel flow limit' });
    return L; };
  /* limits held for the design that are not solver constraints: floors on a Range, and the Structure checks on the chosen design */
  const heldNotes = () => { const ld = (engine.s.t1 && engine.s.t1.limit_defs) || {}, out = []; const no = engine.cfg.cooling ? [['rib_min', 'rib'], ['liner_min', 'liner'], ['channel_min', 'channel size'], ['roof_min', 'overhang']].filter(x => (ld[x[0]] || {}).min == null).map(x => x[1]) : []; if (no.length) out.push(['Print limits: ' + no.join(', '), 'not checked', 'the design holds none, set them on the Channels page of Cooling']); if (engine.cfg.structures) out.push(['Structure: yield factor, proof, burst and buckling margins', 'checked on the chosen design after the search', 'Structure page, same hardware']); return out; };
  const specFor = (vars, method, goals, base) => {
    const sz = SIZE[S.size], m = method === 'grid' ? { name: 'grid', levels: sz.grid } : method === 'nsga2' ? { name: 'nsga2', popsize: sz.nsga2[0], generations: sz.nsga2[1] } : { name: 'de', popsize: sz.de[0], maxiter: sz.de[1] };
    const spec = { name: 'cae_study', description: 'Study started from BSEP-Sim/CAE on ' + (engine.cfg.name || 'the design'), variables: vars.map(v => v.choice ? { path: v.path, kind: 'choice', choices: v.choice, label: v.label } : { path: v.path, low: Math.max(v.lo, floorOf(v.path) == null ? -Infinity : floorOf(v.path)), high: Math.max(v.hi, floorOf(v.path) == null ? -Infinity : floorOf(v.path) * 1.05), kind: v.int ? 'int' : 'float', label: v.label, unit: v.unit, scale: 1, levels: method === 'grid' && v.pts ? v.n : null }),
      objectives: goals.map(g => ({ metric: g.metric, sense: g.sense })), constraints: limitsNow().map(o => ({ metric: o.metric, op: o.op, limit: o.limit })), method: Object.assign({ seed: 1, closest_evals: method === 'grid' ? 0 : CLOSEST }, m), ipa_table: true, set: { 'cooling.0.n_stations': 40, structures: null, transient: null, injector: null } };
    if (S.robust && method !== 'grid') spec.stated_ranges = true;
    if (base) spec.base = base; return spec;
  };
  const designsEstimate = () => { const sz = SIZE[S.size]; return S.method === 'pareto' ? sz.nsga2[0] * sz.nsga2[1] : S.method === 'optimise' && activeVars().length ? C.studySize(activeVars().length).designs[S.size] : S.method === 'sweep' && activeVars().length ? activeVars().slice(0, 4).reduce((n, v) => n * (v.choice ? v.choice.length : fastSweep() || v.pts ? v.n : sz.grid), 1) : null; };
  const fastSweep = (vs = activeVars().slice(0, 4)) => vs.every(v => FASTAX[v.path] && !v.choice);
  const newRun = (label, task, stage) => { const r = { id: ++S.seq, label, task, stage, status: 'Running', t0: Date.now(), frac: null, msg: '', result: null, err: null, ac: null, from: S.from || null }; S.runs.unshift(r); if (S.runs.length > 12) S.runs.pop(); return r; };
  const finish = (run, status, msg) => { run.status = status; run.t1 = Date.now(); if (msg) run.err = msg; if (run.job) C.jobEnd(run.job, status === 'Completed' ? 'Completed' : 'Aborted', msg || ''); S.sel = status === 'Completed' ? run.id : S.sel; C.log(status === 'Completed' ? 'The job "' + run.label + '" has completed successfully.' : 'The job "' + run.label + '" ' + (status === 'Cancelled' ? 'was cancelled.' : 'failed: ' + (msg || '')), status === 'Completed' ? 'k' : 'w'); render(); };
  const startJob = run => { run.job = C.jobStart(run.label, run.stage, () => cancelRun(run), run.task, () => (run.frac != null ? run.frac : (engine.s.tprog[run.task] || {}).frac)); C.log('The job "' + run.label + '" has been submitted for analysis.'); render(); };
  /* one optimiser run. After a stop the server gives the designs done so far, and Resume sends the same study again, which goes on from them */
  const baseNow = async () => { const c = engine.noFault(await engine.resolved()); if (c.cooling && !Array.isArray(c.cooling)) c.cooling = [c.cooling]; return c; };      // kept with the run, so a later edit does not change what Resume does
  const keepRate = n_ => { if (n_.n_designs > 5 && n_.elapsed_s > 0) try { const was = +localStorage.getItem('bsepCaeDesignS'), one = n_.elapsed_s / n_.n_designs; localStorage.setItem('bsepCaeDesignS', (was ? (was + one) / 2 : one).toFixed(3)); } catch (e) { /* private window */ } };
  const runSpec = async (run, spec, vars) => {
    run.task = 'optimise'; run.spec = spec;
    const show = r => { run.result = { kind: 'opt', r, vars }; S.dsel = r.best_id != null ? r.best_id : r.pareto_ids[0] != null ? r.pareto_ids[0] : null; };
    let by = '';
    try { const r = await engine.run('optimise', { spec }); show(r); by = r.info.status === 'cancelled' ? r.info.stopped_by || 'the server' : ''; } catch (e) {
      if (!run.cancelled) throw e;
      try { show(await engine.run('optimise', { spec, saved_only: true })); S.sel = run.id; } catch (_) { /* stopped before the first design */ }
      throw e;
    }
    if (by) { S.sel = run.id; return finish(run, 'Cancelled', 'stopped by ' + by); }
    keepRate(run.result.r.info);
    finish(run, 'Completed'); const b = run.result.r, c = b.best_id != null && b.configs[String(b.best_id)]; if (!run.from && c && !c.error && pid()) ghost(c, 'best design');      /* beside the open one, on the picture of the engine */
  };
  const resumeRun = async run => {
    if (S.runs.some(r => r.status === 'Running')) return C.log('Another study is running.', 'w');
    run.cancelled = false; run.status = 'Running'; run.t0 = Date.now(); run.t1 = null; startJob(run);
    try { await runSpec(run, run.spec, run.vars); } catch (e) { failRun(run, e); }
  };
  const failRun = (run, e) => { if (run.cancelled || (e && (e.superseded || e.name === 'AbortError'))) finish(run, 'Cancelled'); else { run.err = CAE_FIX.plain(e.message); finish(run, 'Failed', run.err); } };
  const cancelRun = run => { run.cancelled = true; try { engine.cancel(run.task); } catch (e) { } if (run.ac) run.ac.abort(); };
  const rest = async (name, params, run) => { run.ac = new AbortController(); const r = await fetch('/api/task/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ config: engine.noFault((run && run.cfg0) || engine.cfg), states: clone(engine.states), params }), signal: run.ac.signal }); const d = await r.json(); if (!r.ok) throw new Error((d.error && d.error.message) || 'The task failed'); return d; };
  const stageOfRun = () => (STG.find(s => S.board[s] !== 'hold') || 'cooling');
  const go = async () => {
    const method = S.method, vars = activeVars().filter(v => ['materials', 'best'].includes(method) || v.path !== 'liner'), label = (METHODS.find(m => m[0] === method) || [0, method])[1];
    const bad = (m) => { C.log(m, 'w'); S.msg = m; render(); };
    if (!engine.s.t1) return bad('Wait for the first calculation of this design.');
    if (['sweep', 'optimise', 'pareto', 'best'].includes(method) && !vars.length) return bad('No Range chip is in use. Set a stage to Vary, or set Range chips in the input tables.');
    for (const v of vars) if (!v.choice) {
      const least = v.path === 'chamber.eps' ? 1 : 0, open = FASTAX[v.path];      /* pressures, ratios and lengths. An angle may start at 0 */
      if (!(v.hi > v.lo)) return bad('Range of ' + v.label + ': the lowest value must be below the highest.');
      if (open ? !(v.lo > least) : v.lo < 0 && v.hi > 0 && cfgVal(v.path) >= 0) return bad('Range of ' + v.label + ': the lowest value must be ' + (open ? 'above ' : 'at least ') + least + '.');
    }
    if (['optimise', 'pareto', 'best'].includes(method) || method === 'sweep' && !fastSweep()) {      /* spec.py BLOCKED: limits of the stand, assumptions and model constants are no design choices */
      const held = vars.find(v => /^feed\.(p_(fuel|ox)_delivery|mdot_(fuel|ox)_max)$/.test(v.path)), assumed = vars.filter(v => /^(operating\.eta_cstar$|gas_side\.|deposit\.|losses\.|structures\.)/.test(v.path));
      if (held) return bad(held.label + ' is what the stand supplies, so an optimiser may not choose it. Set Feed to Hold (or its chip to Fixed), and give the study a limit on it instead.');
      if (assumed.length) return bad(assumed.map(v => v.label).join(', ') + ': an optimiser or a sweep of whole designs may not choose this. Assumptions, loads and the Structure inputs are given, not searched. Set the chip to Fixed for this study.');
    }
    if (['optimise', 'pareto', 'best'].includes(method) && A.stLimits && vars.length > A.stLimits.variables) return bad(vars.length + ' inputs are on Range and a study on this page takes ' + A.stLimits.variables + ' at most. Set some to Fixed, or a stage to Hold.');
    if (['optimise', 'best'].includes(method) && S.goals.length < 1) return bad('Choose a goal.');
    if (method === 'pareto' && S.goals.length < 2) return bad('A trade-off needs two goals.');
    if (['optimise', 'pareto', 'best', 'whatif', 'materials', 'opmap', 'solve'].includes(method) && !(engine.cfg.cooling || []).length) return bad('This study needs a cooling circuit.');
    S.msg = ''; const run = newRun(label, 'optimise', stageOfRun()); run.method = method; run.vars = vars; run.goals = S.goals.map(g => Object.assign({}, g)); run.cfg0 = clone(engine.cfg);
    try {
      if (method === 'sweep') await runSweep(run, vars);
      else if (method === 'optimise' || method === 'pareto') await runOpt(run, vars, method);
      else if (method === 'best') await runBest(run, vars);
      else if (method === 'whatif') await runWhatIf(run);
      else if (method === 'materials') await runMaterials(run, vars);
      else if (method === 'opmap') await runMap(run, vars);
      else if (method === 'solve') await runSolve(run, vars);
    } catch (e) { failRun(run, e); }
  };
  /* a study started from a branch page: the board, the goals and the method are set as on the Studies tab, so the same run is listed there. Its result is drawn on the page */
  C.studyRun = (node, method, o) => {
    S.method = method; S.tpl = null; STG.forEach(id => { S.board[id] = 'hold'; }); Object.assign(S.board, o.board || {}); if (o.goals) S.goals = o.goals.map(g => Object.assign({}, g)); if (o.size) S.size = o.size; S.from = node; S.msg = '';
    const p = go(); S.from = null; if (S.msg) S.pageMsg = { node, t: S.msg }; else S.pageMsg = null; return p;
  };
  C.studyOf = node => S.runs.find(r => r.from === node) || null;
  C.studyMsg = node => (S.pageMsg && S.pageMsg.node === node ? S.pageMsg.t : '');
  C.studyCancel = node => { const r = C.studyOf(node); if (r) cancelRun(r); };
  C.studyLimits = () => limitsNow(); C.studyLabel = n => mlabel(n); C.studyValue = (n, v) => mval(n, v); C.studyMetrics = () => { if (!A.metrics) loadMetrics(); return metricsList(); };
  /* the designs a search works out: population x inputs for the start and each round, and the check of each round. The time is that of the last runs here */
  C.studySize = n => { const r = +(localStorage.getItem('bsepCaeDesignS') || 1.5), of = f => Object.fromEntries(Object.entries(SIZE).map(([k, z]) => [k, f(z) + 1 + 2 * n])); return { now: S.size, rate: r, designs: of(z => Math.max(5, z.de[0] * n) * (z.de[1] + 1)), pareto: of(z => 2 * Math.floor(Math.max(8, z.nsga2[0] * n) / 2) * (z.nsga2[1] + 1)) };      /* the designs of the search, the one it starts from and a look on both sides of the best */ }; C.studySetSize = v => { S.size = v; };
  /* every material: the search, up to CLOSEST designs near the starting one. While it runs, the pace of the materials done */
  C.bestTime = (n, run) => { const z = C.studySize(n), m = matChoices([]).length, guess = localStorage.getItem('bsepCaeDesignS') == null, done = run && run.result && run.result.items ? run.result.items.length : 0, each = done ? (run.tItem - run.t0) / 1000 / done : (z.designs[z.now] + CLOSEST) * z.rate, s = Math.max(0, m * each - (run ? (Date.now() - run.t0) / 1000 : 0)); return { m, from: guess ? 'a first guess, no search has run on this computer yet' : 'going by the last search on this computer', text: s < 90 ? 'about ' + Math.max(10, Math.round(s / 10) * 10) + ' s' : s < 5400 ? 'about ' + Math.round(s / 60) + ' min' : 'about ' + fmt(s / 3600, 1) + ' h' }; };
  C.studyView = (host, run, head) => { const v = resultView(run); host.innerHTML = (head || '') + v.html; wireRes(host, run); if (v.after) setTimeout(v.after, 0); };
  C.setChip = (stage, k, state, o) => chipStep(() => {      /* one click from a page: 'fixed', 'range' or 'limit' for one input, with the span given or the usual one */
    const r = (C.ROWS[stage] || []).find(x => x.k === k || x.core === k); if (!r) return false; const key = rowKey(r), old = A.vars[key]; if (state === 'fixed') { delete A.vars[key]; return true; } if (state === 'range' && !C.canRange(r)) return false;
    const d = defRange(r) || [], sp = Object.assign({ min: state === 'range' ? d[0] : null, max: state === 'range' ? d[1] : null }, old && old.state === state ? { min: old.min, max: old.max } : {}, o || {}); if (state === 'range' && !(sp.max > sp.min)) return false; A.vars[key] = { state, stage, k: r.k, core: r.core || null, min: sp.min, max: sp.max, n: 5 }; if (isNum(sp.value)) A.vars[key].value = sp.value; return true;
  });
  const FASTAX = { 'operating.of': 'of', 'operating.pc': 'pc', 'chamber.eps': 'eps', 'chamber.l_star': 'l_star' };
  const SWPATH = Object.fromEntries(Object.entries(FASTAX).map(([p, k]) => [k, p]));
  const lin = (lo, hi, n) => Array.from({ length: n }, (_, i) => lo + (hi - lo) * i / Math.max(1, n - 1));
  const runSweep = async (run, vars) => {
    const vs = vars.slice(0, 4); run.task = 'sweep'; startJob(run);
    if (fastSweep(vs)) {
      const axes = {}; vs.forEach(v => { const k = FASTAX[v.path], pts = lin(v.lo, v.hi, v.n); axes[k] = k === 'pc' ? pts.map(x => +(x / 1e5).toFixed(4)) : pts.map(x => +x.toPrecision(6)); });
      const d = await rest('sweep', { axes, optimum: [['isp_amb_eff', 'max']], columns: ['isp_amb_eff', 'isp_vac_eff', 'isp_amb_ideal', 'thrust_N', 'mdot', 'tc_K', 'cstar_eff', 'pe_bar'] }, run);
      run.result = { kind: 'sweep', d, vars: vs }; return finish(run, 'Completed');
    }
    run.vars = vs; await runSpec(run, specFor(vs, 'grid', S.goals.length ? S.goals : [{ metric: 'T_wg_max_K', sense: 'min' }], await baseNow()), vs);
  };
  const runOpt = async (run, vars, method) => {
    run.task = 'optimise'; startJob(run);
    await runSpec(run, specFor(vars, method === 'pareto' ? 'nsga2' : 'de', method === 'pareto' ? S.goals : S.goals.slice(0, 1), await baseNow()), vars);
  };
  const matChoices = vars => { const v = vars.find(x => x.path === 'liner' && x.choice); const all = (A.materials || []).filter(m => m.thermal_complete).map(m => m.name); return v && v.choice.length ? v.choice.filter(n => all.includes(n)) : all; };
  const runBest = async (run, vars) => {
    run.task = 'optimise'; startJob(run); const names = matChoices([]), vs = vars.filter(v => v.path !== 'liner'); if (!vs.length) throw new Error('Set a Range chip other than the liner (for example on Cooling).');
    const items = []; run.result = { kind: 'best', items, vars: vs };
    for (let i = 0; i < names.length; i++) {
      if (run.cancelled) throw new Error('cancelled'); run.frac = i / names.length; run.msg = names[i];
      const base = clone(run.cfg0); base.liner = names[i]; if (base.cooling && !Array.isArray(base.cooling)) base.cooling = [base.cooling];
      try { const r = await engine.run('optimise', { spec: specFor(vs, 'de', S.goals.slice(0, 1), base) }); if (r.info.stopped_by) C.log(C.matName(names[i]) + ' was stopped by ' + r.info.stopped_by + '.', 'w'); items.push({ liner: names[i], r }); keepRate(r.info); } catch (e) { if (e && e.superseded) throw e; items.push({ liner: names[i], err: e.message }); }
      run.tItem = Date.now(); render();
    }
    finish(run, 'Completed');
  };
  const runMaterials = async (run, vars) => {
    run.task = 'st_materials'; startJob(run); const liners = matChoices(vars);
    const d = await engine.run('st_materials', { liners }); run.result = { kind: 'materials', d }; finish(run, 'Completed');
  };
  const runMap = async (run, vars) => {
    run.task = 'st_opmap'; startJob(run); const o = engine.cfg.operating, vp = vars.find(v => v.core === 'pc'), vo = vars.find(v => v.core === 'of');
    const pcs = vp ? lin(vp.lo, vp.hi, Math.min(vp.n, 8)).map(x => +(x / 1e5).toFixed(3)) : [0.8, 0.9, 1, 1.1].map(f => +(o.pc * f / 1e5).toFixed(3)), ofs = vo ? lin(vo.lo, vo.hi, Math.min(vo.n, 8)).map(x => +x.toFixed(4)) : [0.85, 0.95, 1, 1.05, 1.15].map(f => +(o.of * f).toFixed(4));
    const d = await engine.run('st_opmap', { pc_bar: pcs, of: ofs }); run.result = { kind: 'opmap', d, pcs, ofs }; finish(run, 'Completed');
  };
  const runWhatIf = async run => {
    run.task = 'sensitivity'; startJob(run); const meta = A.senMeta || (A.senMeta = await api('GET', '/api/sensitivity/meta')); const ins = (S.wi && S.wi.size ? [...S.wi] : meta.default_inputs), outs = meta.default_outputs.slice(0, 5);
    const d = await engine.run('sensitivity', { inputs: ins, step: S.step, outputs: outs, ipa_table: true }); run.result = { kind: 'whatif', d }; finish(run, 'Completed');
  };
  /* of several chips the solver takes one of each: those picked on the page, else the first */
  const targetNow = () => { const l = Object.keys(A.vars).map(k => [k, A.vars[k]]).filter(([k, v]) => v.state === 'target' && METRIC_OF[k]); return l.find(x => x[0] === S.aim) || l[0]; };
  const unknownNow = (vars = activeVars().filter(v => v.path !== 'liner')) => vars.find(v => v.key === S.unk) || vars[0];
  const runSolve = async (run, vars) => {
    run.task = 'problem'; startJob(run); const tg = targetNow();
    if (!tg) throw new Error('Set a Target chip on the hot wall (Cooling table) or on the spare fuel pressure.'); const v = unknownNow(vars); if (!v) throw new Error('Set one Range chip: its span bounds the unknown.');
    const nm = v.core ? v.core : v.path, quantities = {}; quantities[nm] = { state: 'solve', min: v.lo, max: v.hi }; quantities[METRIC_OF[tg[0]]] = { state: 'target', value: /_bar$/.test(METRIC_OF[tg[0]]) ? tg[1].value / 1e5 : tg[1].value };
    const path = { of: 'operating.of', pc: 'operating.pc', eps: 'chamber.eps' }[nm] || nm;
    const d = await engine.run('problem', { quantities }).catch(e => { e.message = nm === 'd_t' && /d_t as a variable/.test(e.message) ? 'Solve cannot vary the throat diameter for this target. Fix the thrust, or solve for another input.' : CAE_FIX.solveWhy(e.message, path, v.label, nm === 'pc' && (x => kd('P', x, 1) + ' ' + ku('P'))); throw e; }); run.result = { kind: 'solve', d, v, target: tg }; finish(run, 'Completed');
  };

  /* ================================================================== use a design: one undoable edit, one new version ================================================================== */
  const snap = () => clone(engine.cfg);
  const diffEdit = cfg => { const ch = {}; for (const k of Object.keys(cfg)) if (JSON.stringify(cfg[k]) !== JSON.stringify(engine.cfg[k])) ch[k] = cfg[k]; if (cfg.cooling && !Array.isArray(cfg.cooling)) ch.cooling = [cfg.cooling]; ch.name = engine.cfg.name; return ch; };
  const addVersion = (label, source) => { const n = A.versions.length; A.versions.push({ n, label, source, when: C.localStamp(), cfg: snap() }); };
  const use = (cfg, label, source) => { const ch = diffEdit(cfg); if (Object.keys(ch).length <= 1) { C.log('This design is the one already open.', 'w'); return; } engine.edit(ch); addVersion(label, source); C.log('Version V' + (A.versions.length - 1) + ': ' + label + ' (one edit, Undo restores the previous design).', 'k'); render(); };
  const usePatch = (patch, label, source) => { engine.edit(patch); addVersion(label, source); C.log('Version V' + (A.versions.length - 1) + ': ' + label + ' (one edit, Undo restores the previous design).', 'k'); render(); };
  /* a study result writes only the keys it varied, and the patch is checked against the schema first; on failure nothing changes and the field is named */
  const usePatchChecked = async (patch, label, source) => {
    S.useErr = null; const ch = CAE_FIX.changed(engine.cfg, patch);
    if (!Object.keys(ch).length) { C.log('This design is the one already open.', 'w'); return false; }
    let r; try { r = await api('POST', '/api/validate', { config: clone(engine.cfg), states: clone(engine.states), patch: ch }); } catch (e) { r = { ok: false, errors: [{ path: '', message: e.message }] }; }
    if (!r.ok) { const e = (r.errors || [])[0] || {}, nm = e.path ? ((typeof labelOf === 'function' && labelOf(e.path)) || e.path) : ''; S.useErr = (e.path ? e.path + ': ' : '') + CAE_FIX.plain(e.message).replace(/\.$/, '') + '. The open design is unchanged.'; C.log('Design not applied. ' + S.useErr, 'e'); render(); return false; }
    usePatch(ch, label, source); return true;
  };
  C.studyUsed = () => activeVars(); C.studyAim = () => targetNow(); C.studyUnknown = () => unknownNow(); C.studyPts = v => (v.choice ? v.choice : lin(v.lo, v.hi, fastSweep() || v.pts ? v.n : SIZE[S.size].grid));      /* for the pictures of js/focus_pages.js */
  C.useStudyDesign = use; C.keepVersion = addVersion;
  /* the best design of every finished optimiser run that belongs to the open engine, on top of the open design: for js/compare.js */
  C.studyBests = () => S.runs.filter(r => r.status === 'Completed' && r.result && r.result.r && r.result.r.configs && r.result.r.best_id != null && (!r.result.r.engine || r.result.r.engine === engine.cfg.name)).map(r => { const d = r.result.r, c = d.configs[String(d.best_id)]; if (!c || c.error) return null; const cfg = snap(); Object.entries(CAE_FIX.studyPatch(c, (d.variables || []).map(v => v.path))).forEach(([p, v]) => setPath(cfg, p, v)); return { name: 'Optimised' + (r.label === 'Optimise' ? '' : ', ' + r.label), cfg }; }).filter(Boolean); C.usePatchChecked = usePatchChecked;
  engine.on('load', d => { if (d && d.saved) return;      /* the same design under its saved name: its versions and studies stay */
    A.versions = []; A.ghost = null; S.runs = []; S.sel = null; S.tpl = null; STG.forEach(id => { S.board[id] = 'hold'; }); setTimeout(() => { addVersion('Opened', 'design'); }, 0); });

  /* ================================================================== ghost on the engine body ================================================================== */
  const ghost = (cfg, label) => C.compare.set({ name: label[0].toUpperCase() + label.slice(1), cfg });
  const drawGhost = () => {
    const e = C.vpE, g = A.ghost, grp = q('#vpg'); if (!e || !g || !grp || A.view === '3d') return;
    const pts = sgn => g.x.map((x, i) => (i ? 'L' : 'M') + e.X(x).toFixed(1) + ',' + e.Y(sgn * g.r[i]).toFixed(1)).join('');
    grp.insertAdjacentHTML('beforeend', '<path d="' + pts(1) + '" fill="none" stroke="#ffd34d" stroke-width="1.6" stroke-dasharray="6 3"/><path d="' + pts(-1) + '" fill="none" stroke="#ffd34d" stroke-width="1.6" stroke-dasharray="6 3"/>' + (((C.focus && C.model && C.focus.now(C.model)) || { tags: [] }).tags.length ? '' : '<text x="' + (e.X(g.x[0]) + 4) + '" y="16" fill="#ffd34d" font-size="11" font-family="Verdana,sans-serif">Dashed: ' + H(g.label) + '</text>'));      /* the labels of the page stand there and name it themselves (focus_pages.js) */
  };
  const dv0 = C.drawView; C.drawView = () => { dv0(); try { drawGhost(); } catch (e) { } };

  /* ================================================================== drawing helpers ================================================================== */
  const ramp = (i, n) => { const t = n <= 1 ? 0.5 : i / (n - 1), l = 78 - t * 42, c = 'hsl(212,' + (62 + t * 12).toFixed(0) + '%,' + l.toFixed(0) + '%)'; const nm = '--rmp' + i; document.documentElement.style.setProperty(nm, c); return nm; };
  const KC = ['--k1', '--k2', '--k3', '--k4', '--k5', '--k6'];
  const SVG = (w, h, inner) => '<svg width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '">' + inner + '</svg>';
  const fnum = (v, d) => (v == null || !isFinite(v) ? '-' : fmt(v, d == null ? dig(v) : d));
  const tf = ts => { const st = ts.length > 1 ? Math.abs(ts[1] - ts[0]) : 1, d = st >= 1 ? 0 : Math.min(4, Math.ceil(-Math.log10(st))); return v => fmt(v, d); };
  const scatter = (host, o) => {
    const W = host.clientWidth; if (W < 120) return; const Hh = o.h || 250, m = { l: 62, r: 14, t: 26, b: 38 }, pts = o.pts.filter(p => isFinite(p.x) && isFinite(p.y));
    if (!pts.length) { host.innerHTML = '<div class="empty">No design has a value for these goals.</div>'; return; }
    let x0 = Math.min(...pts.map(p => p.x)), x1 = Math.max(...pts.map(p => p.x)), y0 = Math.min(...pts.map(p => p.y)), y1 = Math.max(...pts.map(p => p.y)); const px = (x1 - x0) * 0.06 || 1, py = (y1 - y0) * 0.08 || 1; x0 -= px; x1 += px; y0 -= py; y1 += py;
    const sx = x => m.l + (x - x0) / (x1 - x0) * (W - m.l - m.r), sy = y => m.t + (1 - (y - y0) / (y1 - y0)) * (Hh - m.t - m.b), ink = cv('--ink2'), grid = cv('--grid'), ax = cv('--axis'); let g = '';
    const ty = niceTicks(y0, y1, 4), fy = tf(ty); ty.forEach(t => { if (t < y0 || t > y1) return; g += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + sy(t) + '" y2="' + sy(t) + '" stroke="' + grid + '"/><text x="' + (m.l - 7) + '" y="' + (sy(t) + 4) + '" text-anchor="end" class="tick" fill="' + ink + '">' + fy(t) + '</text>'; });
    const tx = niceTicks(x0, x1, 5), fx = tf(tx); tx.forEach(t => { if (t < x0 || t > x1) return; g += '<line x1="' + sx(t) + '" x2="' + sx(t) + '" y1="' + (Hh - m.b) + '" y2="' + (Hh - m.b + 4) + '" stroke="' + ax + '"/><text x="' + sx(t) + '" y="' + (Hh - m.b + 16) + '" text-anchor="middle" class="tick" fill="' + ink + '">' + fx(t) + '</text>'; });
    g += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + (Hh - m.b) + '" y2="' + (Hh - m.b) + '" stroke="' + ax + '"/><text x="' + (m.l + (W - m.l - m.r) / 2) + '" y="' + (Hh - 4) + '" text-anchor="middle" class="unit" fill="' + ink + '">' + H(o.xlab) + '</text><text x="12" y="12" class="unit" fill="' + ink + '">' + H(o.ylab) + '</text>';
    const front = pts.filter(p => p.front).sort((a, b) => a.x - b.x); if (front.length > 1) g += '<path d="' + front.map((p, i) => (i ? 'L' : 'M') + sx(p.x).toFixed(1) + ',' + sy(p.y).toFixed(1)).join('') + '" fill="none" stroke="' + cv('--k1') + '" stroke-width="1.5"/>';
    pts.forEach(p => { const c = p.feasible ? cv('--k1') : cv('--crit'), r = p.front || p.best ? 5.5 : 3.4; g += '<circle data-pt="' + p.id + '" cx="' + sx(p.x).toFixed(1) + '" cy="' + sy(p.y).toFixed(1) + '" r="' + r + '" fill="' + (p.feasible ? (p.front ? c : cv('--surf')) : 'none') + '" stroke="' + c + '" stroke-width="' + (p.sel ? 3 : 1.4) + '"' + (p.open ? ' stroke-dasharray="2 1.6"' : '') + ' style="cursor:pointer"><title>Design ' + p.id + (p.open ? ', limits met, not checked' : '') + '</title></circle>'; if (p.sel) g += '<circle cx="' + sx(p.x).toFixed(1) + '" cy="' + sy(p.y).toFixed(1) + '" r="9" fill="none" stroke="' + cv('--ink') + '" stroke-width="1.4"/>'; });
    host.innerHTML = SVG(W, Hh, g); qa('[data-pt]', host).forEach(c => { c.onclick = () => o.onpick(+c.dataset.pt); });
  };
  const dtable = (head, rows, cls) => '<table class="dt ' + (cls || '') + '"><thead><tr>' + head.map(h_ => '<th' + (h_[1] ? ' class="n"' : '') + '>' + h_[0] + '</th>').join('') + '</tr></thead><tbody>' + rows.map(r => '<tr' + (r.cls ? ' class="' + r.cls + '"' : '') + '>' + r.cells.map((c, i) => '<td' + (head[i] && head[i][1] ? ' class="n"' : '') + '>' + c + '</td>').join('') + '</tr>').join('') + '</tbody></table>';
  const dispV = (v, x) => (x == null || !isFinite(x) ? '-' : fmt(kvals(v.kind, x), v.int ? 0 : dig(kvals(v.kind, x)) + 0));

  /* ================================================================== result views ================================================================== */
  const useBtn = (id, txt, dis) => '<button class="bt def" data-use="' + id + '"' + (dis ? ' disabled' : '') + '>' + txt + '</button>';
  /* 'T_wg_max_K 1692.7 <= 1255 violated' in words */
  const why_ = t => CAE_FIX.plain(String(t).replace(/([A-Za-z]\w+) (-?[\d.]+(?:e[-+]?\d+)?) (<=|>=) (-?[\d.]+(?:e[-+]?\d+)?)( violated)?/g, (z, m, v, op, l) => mlabel(m) + ' ' + fnum(mval(m, +v), 2) + (opOf({ metric: m, op }) === '<=' ? ' over the ' : ' under the ') + fnum(mval(m, +l), 2) + ' limit'));
  /* the nearest design that meets every limit, and the limits that stop the others */
  const closestHTML = (c, vars, r) => {
    const un = c && (c.unchecked || []).length ? '<div class="banner bad">' + GL.warn + '<span>Not checked: ' + H(c.unchecked.join(', ')) + '. ' + H(c.open) + '</span></div>' : '';
    if (!c || (c.state === 'feasible' && !un)) return ''; if (c.state === 'feasible') return '<div class="xyt">' + cap('study-closest', 'The open design', 'inside every limit, with an open check') + '<div class="cbd">' + un + '</div></div>';
    const val = (p, v) => { const fv = vars.find(x => x.path === p); return fv ? dispV(fv, v) + ' ' + H(fv.unit || '') : typeof v === 'number' ? fnum(v) : H(v); }, lim = x => atWord(x) + fnum(mval(x.metric, x.limit), 2);
    const top = c.state === 'found' ? '<div class="hint">The open design does not meet every limit. Design ' + c.id + ' ' + (un ? 'is the closest one inside them.' : 'is the closest one that does.') + '</div>' + un + dtable([['Variable'], ['Now', 1], ['Closest', 1]], c.changes.map(x => ({ cells: [H(x.label), val(x.path, x.start), val(x.path, x.value)] }))) + '<div class="act"><button class="bt" data-pick="' + c.id + '">Show this design</button></div>'
      : '<div class="banner bad">' + GL.fail + '<span>No design tried meets every limit.' + (c.id != null ? ' Design ' + c.id + ' comes closest.' : '') + '</span></div>';
    return '<div class="xyt">' + cap('study-closest', 'Closest feasible design', 'least change of the variables, each as a share of its range') + '<div class="cbd">' + top + dtable([['Limit'], ['Required', 1], ['Best found', 1], ['Outside', 1]], c.limits.map(x => ({ cells: [H(mlabel(x.metric)), lim(x), x.best == null ? '' : fnum(mval(x.metric, x.best), 2), x.n_violated + ' of ' + x.n], cls: x.n && x.n_violated === x.n ? 'bad' : '' }))) + (c.burnout ? '<div class="hint">The coolant reaches its critical heat flux in ' + c.burnout + ' of ' + c.limits[0].n + ' designs, which rules them out.</div>' : '') + '</div></div>';
  };
  const resOpt = (run, r, vars) => {
    const foreign = !!(r.engine && r.engine !== engine.cfg.name), o = r.objectives, info = r.info, dsg = r.designs, sel = dsg.find(d => d.id === S.dsel) || null, front = new Set(r.pareto_ids), two = o.length > 1;
    const kpi = [['Designs tried', fmt(info.n_designs)], ['Feasible', fmt(info.n_ok)]].concat(info.n_not_checked ? [['Limits met, not checked', fmt(info.n_not_checked)]] : [], [['Infeasible', fmt(info.n_infeasible)], ['Failed', fmt(info.n_failed)], ['Time', fmt(info.eval_seconds || info.elapsed_s || 0, 0) + ' s']]).map(c => '<div class="kc"><span>' + c[0] + '</span><b>' + c[1] + '</b></div>').join('');
    let h = '<div class="kstrip">' + kpi + '</div>' + (info.status === 'cancelled' ? '<div class="banner warn">' + GL.warn + '<span>Stopped before the end' + (info.stopped_by ? ' by ' + H(info.stopped_by) : '') + '. These are the designs done so far.</span></div>' : '') + (info.note ? '<div class="banner warn">' + GL.warn + '<span>' + H(info.note) + '</span></div>' : '') + (r.stopped_early ? '<div class="banner warn">' + GL.warn + '<span>This study began without a feasible design and ran with an earlier version, which could stop too early in that case. Run it again.</span></div>' : '') + ((r.not_checked || []).length ? '<div class="banner">' + GL.need + '<span>' + r.not_checked.map(x => H(CAE_FIX.plain(x))).join('. ') + '</span></div>' : '') + (info.jacket_dp_note ? '<div class="banner stl">' + GL.warn + '<span>' + H(info.jacket_dp_note) + '</span></div>' : '') + closestHTML(info.closest, vars, r);
    h += '<div class="xyt">' + cap('study-pareto', two ? 'Trade-off: ' + H(mlabel(o[0].metric)) + ' against ' + H(mlabel(o[1].metric)) : 'Goal against design number', two ? (r.n_pareto + ' on the front. Click a point to put it on the engine.') : 'Click a point to put it on the engine.') + '<div class="cbd"><div id="st-scat"></div><div class="key2"><span><i class="kf"></i>Front</span><span><i class="kh"></i>Feasible</span>' + (dsg.some(d => d.status === 'not checked') ?  '<span><i class="kh" style="border-style:dashed"></i>Limits met, not checked</span>' : '') + '<span><i class="kx"></i>Infeasible</span></div></div></div>';
    if (sel) {
      const cfgd = r.configs[String(sel.id)], vrows = r.variables.map(v => { const fv = vars.find(x => x.path === v.path); return [H(v.label), fv ? dispV(fv, sel[v.path]) : fnum(sel[v.path]), H(fv ? fv.unit : v.unit || '')]; }),
        orow = o.map(g => [H(mlabel(g.metric)), fnum(mval(g.metric, sel[g.col])), (g.sense === 'min') !== turned(g.metric) ? 'lowest' : 'highest']), crow = r.constraints.map(c => { const val = sel[c.col], ok = c.op === '>=' ? val >= c.limit : val <= c.limit; return [H(mlabel(c.metric)), atWord(c) + fnum(mval(c.metric, c.limit), 2), fnum(mval(c.metric, val), 2), ok ? 'Within' : 'Violated']; });
      h += '<div class="xyt">' + cap('study-pareto', 'Design ' + sel.id + (sel.id === r.best_id ? ', best' : '') + (sel.feasible ? (sel.status === 'not checked' ? ', limits met but not a clear pass' : '') : ', infeasible')) + '<div class="cbd">' + (sel.feasible ? (sel.status === 'not checked' ? '<div class="banner stl">' + GL.warn + '<span>' + H(sel.reason) + '</span></div>' : '') : '<div class="banner bad">' + GL.fail + '<span>' + H(why_(sel.reason || 'A limit is violated')) + '</span></div>') + '<div class="two">' + dtable([['Variable'], ['Value', 1], ['']], vrows.map(c => ({ cells: c }))) + dtable([['Goal'], ['Value', 1], ['Wanted']], orow.map(c => ({ cells: c }))) + '</div>' + (crow.length ? dtable([['Limit'], ['Required', 1], ['Value', 1], ['State']], crow.map(c => ({ cells: c, cls: c[3] === 'Violated' ? 'bad' : '' }))) : '') + '<div class="act">' + useBtn(sel.id, 'Use this design', !cfgd || cfgd.error || foreign) + '<button class="bt sm" data-ghost="' + sel.id + '">Compare with this design</button><button class="bt sm" data-ghostx="1">Stop comparing</button>' + (S.useErr ? '<div class="banner bad" style="flex:1 0 100%">' + GL.fail + '<span>' + H(S.useErr) + '</span></div>' : '') + (foreign ? '<span class="hint">This study ran on engine ' + H(r.engine) + '. Its designs are not offered for the open engine.</span>' : '') + (!cfgd ? '<span class="hint">Only the best design and the front points carry a full design.</span>' : '') + '</div></div></div>';
    } else h += '<div class="xyt"><div class="cbd"><div class="empty">' + (info.n_ok || info.n_not_checked ? 'Click a design in the chart.' : 'No design met every limit.') + '</div></div></div>';
    const bad = dsg.filter(d => !d.feasible).slice(0, 40); if (bad.length) h += '<div class="xyt">' + cap('study-pareto', 'Infeasible designs', 'kept with the reason') + '<div class="cbd">' + dtable([['Design', 1], ['Reason']], bad.map(d => ({ cells: [d.id, H(why_(d.reason || d.status || ''))] }))) + '</div></div>';
    if ((r.sensitivity || []).length) h += '<div class="xyt">' + cap('sens-table', 'Sensitivity', 'one step of each variable') + '<div class="cbd">' + dtable([['Variable'], ['Goal'], ['Swing', 1]], r.sensitivity.map(s => { const g = String(s.objective).split('@')[0]; return { cells: [H(s.label || s.variable), H(mlabel(g)), fnum(mval(g, s.swing) - mval(g, 0), 2)] }; })) + '</div></div>';
    return { html: h, after: () => {
      const host = q('#st-scat'); if (!host) return; const x0 = o[0].col, y0 = two ? o[1].col : null;
      const pos = v => isFinite(v) && v > 0, pts = dsg.filter(d => pos(d[x0]) && (!y0 || pos(d[y0]))).map(d => ({ id: d.id, x: y0 ? mval(o[0].metric, d[x0]) : d.id, y: y0 ? mval(o[1].metric, d[y0]) : mval(o[0].metric, d[x0]), feasible: d.feasible, open: d.status === 'not checked', front: front.has(d.id), best: d.id === r.best_id, sel: d.id === S.dsel }));
      scatter(host, { pts, xlab: y0 ? mlabel(o[0].metric) : 'Design number', ylab: y0 ? mlabel(o[1].metric) : mlabel(o[0].metric), onpick: id => { S.dsel = id; const d = r.configs[String(id)]; if (d && !d.error) ghost(d, 'design ' + id); render(); } });
    } };
  };
  const resSweep = (run, d, vars) => {
    const ax = d.axes, x = ax[0], xk = x.key === 'pc' ? 'pc_bar' : x.key, cols = d.columns, ck = S.col && cols.some(c => c.key === S.col) ? S.col : (cols.find(c => c.key === 'isp_amb_eff') || cols[0]).key, col = cols.find(c => c.key === ck);
    const rest_ = ax.slice(1), combos = (() => { let cs = [{}]; for (const a of rest_) { const nx = []; for (const c of cs) for (const v of a.values) nx.push(Object.assign({}, c, { [a.key === 'pc' ? 'pc_bar' : a.key]: v })); cs = nx; } return cs; })();
    const lab = c => rest_.map(a => a.key === 'pc' ? fmt(KIND.P.to(c.pc_bar * 1e5), 0) + ' ' + ku('P') + '(abs)' : (a.label.split(' ')[0] + ' ' + fnum(c[a.key], 2))).join(', ') || col.label;
    const ser = combos.map((c, i) => { const rows = d.rows.filter(r => Object.keys(c).every(k => Math.abs(r[k] - c[k]) < 1e-9)).sort((a, b) => a[xk] - b[xk]); return { n: lab(c), c: combos.length <= 6 ? KC[i] : ramp(i, combos.length), x: rows.map(r => r[xk]), y: rows.map(r => r[ck]) }; });
    const xs = d.rows.map(r => r[xk]), can = ax.every(a => SWPATH[a.key]), c1 = run.cfg0 || engine.cfg, nowX = { of: c1.operating.of, pc_bar: c1.operating.pc / 1e5, eps: c1.chamber.eps, l_star: c1.chamber.l_star }[xk];
    /* the design the sweep was started from, where it is on the one curve */
    const one = ser.length === 1 && ser[0], here = one && nowX >= Math.min(...one.x) && nowX <= Math.max(...one.x) ? { x: nowX, y: C.interp(one.x, one.y, nowX), label: 'This design', dy: 18 } : null;
    const h = '<div class="xyt">' + cap('sweep', 'Sweep: ' + H(col.label), (combos.length > 6 ? 'one hue, light to dark with the second variable' : 'one hue per curve'), '<select id="st-col">' + cols.map(c => '<option value="' + c.key + '"' + (c.key === ck ? ' selected' : '') + '>' + H(c.label) + '</option>').join('') + '</select>') + '<div class="cbd"><div id="st-sw"></div></div></div>'
      + '<div class="xyt">' + cap('sweep', 'Points', d.rows.length + ' rows') + '<div class="cbd scrolly">' + dtable(ax.map(a => [H(a.label) + (a.unit && a.unit !== '-' ? ', ' + H(a.unit) : ''), 1]).concat([[H(col.label) + (col.unit && col.unit !== '-' ? ', ' + H(col.unit) : ''), 1]]).concat(can ? [['']] : []), d.rows.slice(0, 200).map((r, i) => ({ cells: ax.map(a => fnum(r[a.key === 'pc' ? 'pc_bar' : a.key], 3)).concat([fnum(r[ck], dig(r[ck]) + 1)]).concat(can ? ['<button class="bt sm" data-swuse="' + i + '">Use</button>'] : []), cls: (r.optimum || []).includes(ck) ? 'sel' : '' }))) + '</div></div>';
    return { html: h, after: () => { const host = q('#st-sw'); C.chart(host, { h: 230, series: ser, xlo: Math.min(...xs), xhi: Math.max(...xs), unit: col.unit, xlab: x.label + (x.unit && x.unit !== '-' ? ', ' + x.unit : ''), dec: dig(Math.max(...ser.flatMap(s => s.y.filter(isFinite)))) > 1 ? 1 : 2, marks: (here ? [here] : []).concat(combos.length > 2 ? [] : (d.optimum || []).filter(o => o.column === ck).map(o => ({ x: o.x, y: o.value, label: fnum(o.x, 2), dy: -9 }))), tipTitle: v => fmt(v, 2) }); qa('[data-swuse]', C.q('#st-res') || document).forEach(b => b.onclick = () => { const r = d.rows[+b.dataset.swuse], ch = {}; ax.forEach(a => { ch[SWPATH[a.key]] = a.key === 'pc' ? r.pc_bar * 1e5 : r[a.key]; }); usePatchChecked(ch, ax.map(a => a.label.split(' ')[0] + ' ' + fnum(r[a.key === 'pc' ? 'pc_bar' : a.key], 3)).join(', '), 'Sweep'); }); const sel = q('#st-col'); if (sel) sel.onchange = () => { S.col = sel.value; render(); }; } };
  };
  /* tornado bars about the base value. one: a single bar from the low to the high end (a range need not hold the base value) */
  C.tornado = (rows, one, unit) => {      /* unit: the one of the result as the server gives it */
    const Y = C.qty(unit); rows = rows.map(r => { const X = C.qty(r.unit); return { label: r.label, unit: X.u, x_lo: X.to(r.x_lo), x_hi: X.to(r.x_hi), y_lo: Y.to(r.y_lo), y_hi: Y.to(r.y_hi), y0: Y.to(r.y0) }; });
    const lo = Math.min(...rows.map(r => Math.min(r.y_lo, r.y_hi, r.y0))), hi = Math.max(...rows.map(r => Math.max(r.y_lo, r.y_hi, r.y0))), span = hi - lo || 1, W = 560, rowH = 26, L = 240, P = 58, sxv = y => L + P + (y - lo) / span * (W - L - 2 * P);
    let g = '<line x1="' + sxv(rows[0] ? rows[0].y0 : lo) + '" x2="' + sxv(rows[0] ? rows[0].y0 : lo) + '" y1="0" y2="' + (rows.length * rowH + 8) + '" stroke="' + cv('--ink2') + '" stroke-dasharray="3 3"/>';
    rows.forEach((r, i) => { const y = 6 + i * rowH, a = Math.min(r.y_lo, r.y_hi), b = Math.max(r.y_lo, r.y_hi); g += '<text x="' + (L - 8) + '" y="' + (y + 14) + '" text-anchor="end" class="lab" fill="' + cv('--ink') + '">' + H(r.label.replace(/ \(.*/, '')) + '</text>'
      + (one ? '<rect x="' + sxv(a) + '" y="' + y + '" width="' + Math.max(1, sxv(b) - sxv(a)) + '" height="18" fill="' + cv('--k1') + '"><title>' + fnum(r.x_lo, 3) + ' to ' + fnum(r.x_hi, 3) + ' ' + H(r.unit) + ': ' + fnum(r.y_lo, 2) + ' to ' + fnum(r.y_hi, 2) + '</title></rect>' : '<rect x="' + sxv(Math.min(r.y0, r.y_lo)) + '" y="' + y + '" width="' + Math.max(1, Math.abs(sxv(r.y_lo) - sxv(r.y0))) + '" height="18" fill="' + cv('--k1') + '"><title>input at ' + fnum(r.x_lo, 3) + ' ' + H(r.unit) + ': ' + fnum(r.y_lo, 2) + '</title></rect><rect x="' + sxv(Math.min(r.y0, r.y_hi)) + '" y="' + y + '" width="' + Math.max(1, Math.abs(sxv(r.y_hi) - sxv(r.y0))) + '" height="18" fill="' + cv('--k2') + '"><title>input at ' + fnum(r.x_hi, 3) + ' ' + H(r.unit) + ': ' + fnum(r.y_hi, 2) + '</title></rect>') + '<text x="' + (sxv(b) + 5) + '" y="' + (y + 13) + '" class="lab" style="paint-order:stroke;stroke:#fff;stroke-width:3px" fill="' + cv('--ink2') + '">' + fnum(b) + '</text><text x="' + (sxv(a) - 5) + '" y="' + (y + 13) + '" text-anchor="end" class="lab" style="paint-order:stroke;stroke:#fff;stroke-width:3px" fill="' + cv('--ink2') + '">' + fnum(a) + '</text>'; });
    return SVG(W, rows.length * rowH + 12, g);
  };
  const resWhat = (run, d) => {
    const outs = Object.keys(d.outputs); S.wo = S.wo && outs.includes(S.wo) ? S.wo : outs[0]; const rows = d.rows.filter(r => r.output === S.wo).sort((a, b) => Math.abs(b.swing) - Math.abs(a.swing)), o = d.outputs[S.wo];
    const whole = rows.filter(r => [r.y_lo, r.y_hi, r.y0].every(Number.isFinite)), bars = !whole.length ? '<div class="empty">No input could be moved both ways.</div>' : C.tornado(whole.map(r => ({ label: r.input_label, unit: r.input_unit, x_lo: r.x_lo, x_hi: r.x_hi, y_lo: r.y_lo, y_hi: r.y_hi, y0: r.y0 })), false, o.unit), Y = C.qty(o.unit);
    const h = '<div class="xyt">' + cap('sens-tornado', 'Tornado: ' + H(o.label), 'each input moved by ' + (d.rows[0] ? H(d.rows[0].step) : '') + ', the others held', '<select id="st-wo">' + outs.map(k => '<option value="' + k + '"' + (k === S.wo ? ' selected' : '') + '>' + H(d.outputs[k].label) + '</option>').join('') + '</select>') + '<div class="cbd"><div class="key2"><span><i class="kf"></i>input lower</span><span><i class="kg"></i>input higher</span><span>centre ' + fnum(Y.to(d.base[S.wo]), 2) + ' ' + H(Y.u) + '</span></div>' + bars + '</div></div>'
      + '<div class="xyt">' + cap('sens-table', 'Derivatives', 'what-if steps') + '<div class="cbd scrolly">' + dtable([['Input'], ['Low', 1], ['y low', 1], ['y centre', 1], ['y high', 1], ['dy/dx', 1]], rows.map(r => { const X = C.qty(r.input_unit); return { cells: [H(r.input_label.replace(/ \(.*/, '')) + (X.u ? ', ' + H(X.u) : ''), fnum(X.to(r.x_lo), 3), fnum(Y.to(r.y_lo), 2), fnum(Y.to(r.y0), 2), fnum(Y.to(r.y_hi), 2), r.dydx == null ? 'not solved' : fnum(Y.d(r.dydx) / X.d(1), 3)] }; })) + (d.notes || []).map(n => '<div class="hint">' + H(C.unitText(n)) + '</div>').join('') + '</div></div>';
    return { html: h, after: () => { const s = q('#st-wo'); if (s) s.onchange = () => { S.wo = s.value; render(); }; } };
  };
  const resMat = (run, d) => {
    const rows = d.rows.slice().sort((a, b) => (a.T_wg_max_K == null ? 1e9 : a.T_wg_max_K) - (b.T_wg_max_K == null ? 1e9 : b.T_wg_max_K)), ok = rows.filter(r => !r.error), hi = Math.max(...ok.map(r => Math.max(r.T_wg_max_K || 0, r.limit_K || 0))) * 1.05, W = 560, L = 225, Rr = 12, sxv = v => L + v / hi * (W - L - Rr);
    let g = ''; ok.forEach((r, i) => { const y = 4 + i * 28, c = r.feasible === false ? cv('--crit') : r.feasible ? cv('--k3') : cv('--axis'); g += '<text x="' + (L - 8) + '" y="' + (y + 15) + '" text-anchor="end" class="lab" fill="' + cv('--ink') + '">' + H(C.matName(r.liner)) + '</text><rect x="' + L + '" y="' + y + '" width="' + Math.max(1, sxv(r.T_wg_max_K) - L) + '" height="20" fill="' + c + '" opacity=".85"/><text x="' + (sxv(r.T_wg_max_K) + 5) + '" y="' + (y + 15) + '" class="lab" fill="' + cv('--ink2') + '">' + fmt(KIND.T.to(r.T_wg_max_K), 0) + ' ' + ku('T') + '</text>' + (r.limit_K ? '<line x1="' + sxv(r.limit_K) + '" x2="' + sxv(r.limit_K) + '" y1="' + (y - 2) + '" y2="' + (y + 22) + '" stroke="' + cv('--ink') + '" stroke-width="2"/>' : ''); });
    const word = r => r.error ? 'Not solved' : r.feasible === true ? (r.wall_close ? 'Within, but no clear pass' : 'Within the limit') : r.feasible === false ? (r.wall_ok === false ? (r.T_wg_max_K <= r.limit_K ? 'Above the limit in the 2-D section' : 'Above the limit') : r.burnout === 'FAIL' ? 'Coolant dries out at the wall' : 'Fuel pressure too low') : r.limit_K == null ? 'NOT CHECKED: no limit held' : 'NOT CHECKED: no fuel pressure';
    const h = '<div class="xyt">' + cap('study-materials', 'Hot wall by liner material', 'same design, one cooling march each. Tick is the limit') + '<div class="cbd">' + SVG(W, ok.length * 28 + 8, g) + '<div class="key2"><span><i class="kg3"></i>within limit</span><span><i class="kx"></i>above limit</span><span><i class="kn"></i>no limit held</span></div></div></div>'
      + '<div class="xyt">' + cap('liner-registry', 'Liners', d.basis ? '' : '') + '<div class="cbd scrolly">' + dtable([['Material'], ['Hot wall', 1], ['Limit', 1], ['Margin', 1], ['To melting', 1], ['Spare fuel p', 1], ['Jacket Δp', 1], ['State'], ['']], rows.map(r => ({ cls: r.liner === d.current ? 'sel' : '', cells: r.error ? [H(r.liner), '', '', '', '', '', '', H(CAE_FIX.plain(r.error)), ''] : [H(C.matName(r.liner)) + (r.liner === d.current ? ' <em>(current)</em>' : ''), fmt(KIND.T.to(r.T_wg_max_K), 0) + ' ' + ku('T'), r.limit_K ? fmt(KIND.T.to(r.limit_K), 0) : '<span title="' + H(r.strength_basis || 'no source held') + '">none held</span>', r.wall_margin_K == null ? '-' : C.dT(r.wall_margin_K, 0), C.dT(r.melt_margin_K, 0), C.barT(r.pressure_margin_bar, 1) + (r.pressure_margin_bar >= 0 && (r.fuel_not_included || []).length ? '<div class="hint" title="' + H(C.supplyLeft({ missing: r.fuel_not_included })) + '">not checked</div>' : ''), C.barT(r.jacket_dp_bar, 1), word(r), r.liner === d.current ? '' : '<button class="bt sm" data-liner="' + H(r.liner) + '">Use</button>'] }))) + '<div class="hint">' + H(d.basis || '') + ' No held strength limit: not feasible.' + (d.coolant_note ? ' ' + H(d.coolant_note) : '') + (d.jacket_dp_note ? ' ' + H(d.jacket_dp_note) : '') + (d.wall_1d_note ? ' ' + H(d.wall_1d_note) : '') + '</div></div></div>';
    return { html: h };
  };
  const resBest = (run, items, vars) => {
    const cells = items.map((it, i) => { if (it.err) return { cells: [H(C.matName(it.liner)), '', '', '', H(it.err.slice(0, 80)), ''] }; const r = it.r, b = r.designs.find(d => d.id === r.best_id), o = r.objectives[0]; return { cells: [H(C.matName(it.liner)), b ? fnum(b[o.col], 1) : '-', b ? (b.status === 'not checked' || b.feasible && (r.not_checked || []).length ? 'Limits met, not checked' : b.feasible ? 'Feasible' : 'Infeasible') : 'None', r.info.n_designs, b ? r.variables.map(v => { const fv = vars.find(x => x.path === v.path); return H(v.label.split(' ')[0]) + ' ' + (fv ? dispV(fv, b[v.path]) : fnum(b[v.path])); }).join(', ') : '', r.best_id != null && r.configs[String(r.best_id)] ? '<button class="bt sm" data-usebest="' + i + '">Use</button>' : ''] }; });
    return { html: '<div class="xyt">' + cap('study-materials', 'Best cooling per material', 'goal: ' + H(run.goals[0] ? mlabel(run.goals[0].metric) : '')) + '<div class="cbd">' + dtable([['Material'], ['Goal', 1], ['Best design'], ['Designs', 1], ['Variables'], ['']], cells) + '<div class="hint">One optimiser run per liner, each against its own limit.</div></div></div>' };
  };
  const resMap = (run, d, pcs, ofs) => {
    const P = d.points, lim = d.limit_K, pts = P.filter(p => p.T_wg_max_K != null), tmin = Math.min(...pts.map(p => p.T_wg_max_K)), tmax = Math.max(...pts.map(p => p.T_wg_max_K));
    const Tw = p => (p.wall_T_K == null ? p.T_wg_max_K : p.wall_T_K), feas = p => p.T_wg_max_K != null && (lim == null || (p.wall_ok == null ? p.T_wg_max_K <= lim : p.wall_ok)) && p.burnout !== 'FAIL' && (p.pressure_margin_bar == null || p.pressure_margin_bar >= 0), best = P.filter(feas).sort((a, b) => b.isp_ideal_s - a.isp_ideal_s)[0];
    const colr = t => { const f = (t - tmin) / ((tmax - tmin) || 1); return 'hsl(212,' + (30 + f * 40).toFixed(0) + '%,' + (92 - f * 52).toFixed(0) + '%)'; };
    const grid = pcs.map(pc => '<tr><th>' + fmt(KIND.P.to(pc * 1e5), 0) + ' ' + ku('P') + '(abs)</th>' + ofs.map(of => { const p = P.find(x => x.pc_bar === pc && x.of === of); if (!p || p.T_wg_max_K == null) return '<td class="mc na" title="' + H(p ? p.error : '') + '">-</td>'; const f = feas(p); return '<td class="mc' + (f ? '' : ' over') + (p === best ? ' best' : '') + '" style="background:' + colr(p.T_wg_max_K) + '" title="Hot wall ' + C.T(Tw(p), 0) + (Tw(p) > p.T_wg_max_K ? ' in the 2-D section, ' + C.T(p.T_wg_max_K, 0) + ' in the run' : '') + ', ' + 'Isp ' + fnum(p.isp_ideal_s, 1) + ' s, spare fuel pressure ' + C.barT(p.pressure_margin_bar, 1) + '"><b>' + fmt(KIND.T.to(Tw(p)), 0) + '</b><span>' + fnum(p.isp_ideal_s, 1) + ' s</span></td>'; }).join('') + '</tr>').join('');
    const h = '<div class="xyt">' + cap('study-couple', 'Cooling limits O/F and p_c', 'fixed hardware, hot wall ' + ku('T') + ' with ' + strip(SY.isp) + ' under it') + '<div class="cbd"><table class="mapt"><thead><tr><th>' + 'p_c' + ' \\ O/F</th>' + ofs.map(o => '<th>' + fmt(o, 2) + '</th>').join('') + '</tr></thead><tbody>' + grid + '</tbody></table><div class="key2"><span><i class="kover"></i>above the wall limit' + (lim ? ' (' + fmt(KIND.T.to(lim), 0) + ' ' + ku('T') + ')' : '') + ' or short of fuel pressure</span><span><i class="kbest"></i>best point</span></div>'
      + (best ? '<div class="act"><span><b>Best point' + (best.coolant_not_checked ? ', coolant side not checked' : '') + (best.wall_close ? ', hot wall close to its limit' : '') + (best.margin_close ? ', spare fuel pressure not a clear pass' : '') + '</b> ' + 'p_c' + ' ' + fmt(KIND.P.to(best.pc_bar * 1e5), 1) + ' ' + ku('P') + '(abs), O/F ' + fmt(best.of, 2) + ', ' + strip(SY.isp) + ' ' + fnum(best.isp_ideal_s, 1) + ' s, hot wall ' + fmt(KIND.T.to(Tw(best)), 0) + ' ' + ku('T') + ', thrust ' + C.forceT(best.thrust_N, 0) + '</span>' + '<button class="bt def" data-applymap="1">Apply best point</button></div>' : '<div class="banner bad">' + GL.fail + '<span>No point in this map meets the wall limit and the fuel pressure. Best case: the coolest point.</span></div>')
      + (d.wall_1d_note ? '<div class="hint">' + H(d.wall_1d_note) + '</div>' : '') + (d.coolant_note ? '<div class="banner stl">' + GL.warn + '<span>' + H(d.coolant_note) + '</span></div>' : '') + (d.jacket_dp_note ? '<div class="banner stl">' + GL.warn + '<span>' + H(d.jacket_dp_note) + '</span></div>' : '') + '<div class="hint">' + H(d.basis) + ' Thrust is held by re-sizing the throat, so other pressures are not the built engine. Throttle covers the built engine.</div></div></div>';
    run.best = best; return { html: h };
  };
  const resSolve = (run, d, v, tg) => {
    const val = d.solved && d.solved[v.core || v.path], ok = val != null; const r = v.row; const disp = ok ? (v.kind ? fmt(KIND[v.kind].to(val), 3) : fnum(val, 4)) : '-';
    const eq = d.values ? Object.keys(d.values).map(k => '<div class="ro"><span>' + H(mlabel(k)) + '</span><b>' + fnum(mval(k, d.values[k]), 2) + '</b></div>').join('') : '';
    return { html: '<div class="xyt">' + cap('study-solve', 'Solved: ' + H(v.label)) + '<div class="cbd">' + (ok ? '<div class="bigv"><b>' + disp + '</b><u>' + H(v.unit || '') + '</u></div>' + eq + '<div class="hint">' + H(d.dof && d.dof.message || '') + 'The solver varied ' + H(v.label) + ' between its Range limits until the Target was met.</div><div class="act"><button class="bt def" data-usesolve="1">Use this value</button></div>' : '<div class="banner bad">' + GL.fail + '<span>The Target is not reachable inside the Range of ' + H(v.label) + '.</span></div>') + '</div></div>' };
  };
  /* the design a run started from against the open one. What the run itself moved does not count, so its result stays usable after Use */
  const bare_ = (cfg, drop) => {
    const c = clone(cfg || {}); if (c.cooling && !Array.isArray(c.cooling)) c.cooling = [c.cooling]; drop.forEach(p => { const k = p.split('.'), last = k.pop(), o = k.reduce((a, x) => (a == null ? a : a[x]), c); if (o && typeof o === 'object') delete o[last]; });
    const tidy = v => (Array.isArray(v) ? v.map(tidy) : v && typeof v === 'object' ? Object.keys(v).sort().reduce((a, k) => { const x = tidy(v[k]); if (x != null && !(typeof x === 'object' && !Array.isArray(x) && !Object.keys(x).length)) a[k] = x; return a; }, {}) : v); return JSON.stringify(tidy(c));
  };
  C.runOld = run => { if (!run || !run.cfg0) return false; const drop = (run.vars || []).map(v => v.path).concat(['name', 'notes'], run.method === 'optimise' || run.method === 'pareto' ? ['structures', 'transient', 'injector'] : [], ['best', 'materials'].includes(run.method) ? ['liner'] : [], run.method === 'solve' && run.result && run.result.v ? [run.result.v.path] : []); return bare_(run.cfg0, drop) !== bare_(engine.cfg, drop); };
  const OLDRUN = '<div class="banner stl oldrun">' + GL.warn + '<span>Old: the design has changed since this run, so its results cannot be used. Run it again.</span></div>';
  const resultView = run => { const v = resultOf(run); if (v.html && C.runOld(run)) v.html = OLDRUN + v.html; return v; };
  const resultOf = run => {
    if (!run.result) return { html: '' }; const x = run.result;
    if (x.kind === 'opt') return resOpt(run, x.r, x.vars);
    if (x.kind === 'sweep') return resSweep(run, x.d, x.vars);
    if (x.kind === 'whatif') return resWhat(run, x.d);
    if (x.kind === 'materials') return resMat(run, x.d);
    if (x.kind === 'best') return resBest(run, x.items, x.vars);
    if (x.kind === 'opmap') return resMap(run, x.d, x.pcs, x.ofs);
    if (x.kind === 'solve') return resSolve(run, x.d, x.v, x.tg);
    return { html: '' };
  };

  /* ================================================================== pages ================================================================== */
  const segB = (id, items, cur) => '<div class="seg" data-seg="' + id + '">' + items.map(i => '<button data-v="' + i[0] + '" class="' + (cur === i[0] ? 'on' : '') + '">' + i[1] + '</button>').join('') + '</div>';
  const runsHTML = () => S.runs.length ? '<table class="dt runs"><thead><tr><th>Name</th><th>Status</th><th class="n">Time</th><th></th></tr></thead><tbody>' + S.runs.map(r => { const p = r.status === 'Completed' ? 1 : r.frac != null ? r.frac : (engine.s.tprog[r.task] || {}).frac; const g = { Completed: GL.pass, Running: GL.running, Failed: GL.fail, Cancelled: GL.warn }[r.status], live = engine.s.tprog[r.task] || {}; return '<tr data-run="' + r.id + '" class="' + (S.sel === r.id ? 'sel' : '') + '"><td>' + H(r.label) + (r.status === 'Running' ? '<em> ' + H((r.msg || live.msg || '').replace(/_/g, ' ')) + '</em>' : '') + '</td><td><span class="st-pill">' + g + r.status + '</span><div class="pbar"><i data-prog="' + r.id + '" style="width:' + Math.round((p == null ? (r.status === 'Running' ? 0.1 : 1) : p) * 100) + '%"></i></div></td><td class="n">' + (((r.t1 || Date.now()) - r.t0) / 1000).toFixed(0) + ' s</td><td>' + (r.status === 'Running' ? '<button class="bt sm" data-cancel="' + r.id + '">Stop</button>' : r.status === 'Cancelled' && r.spec ? '<button class="bt sm" data-resume="' + r.id + '">Resume</button>' : '') + '</td></tr>'; }).join('') + '</tbody></table>' : '<div class="hint">No runs yet.</div>';
  const board = () => {
    const vs = C.studyVars(), cnt = id => vs.filter(v => v.stage === id).length;
    return '<table class="board"><thead><tr><th></th>' + STG.map(id => '<th>' + H(sname(id).replace(' and chamber', '')) + '</th>').join('') + '</tr></thead><tbody><tr><th>Role</th>' + STG.map(id => '<td>' + segB('b-' + id, [['hold', 'Hold'], ['vary', 'Vary'], ['compare', 'Compare']], S.board[id]) + '</td>').join('') + '</tr><tr><th>Range chips</th>' + STG.map(id => '<td class="cn">' + (cnt(id) ? '<a data-goto="' + id + '">' + cnt(id) + '</a>' : '<span class="dim">0</span>') + '</td>').join('') + '</tr></tbody></table>';
  };
  const varsTable = () => {
    const vs = C.studyVars(); if (!vs.length) return '<div class="hint">No Range chips. Set a stage to Vary (it sets suggested ranges), or click a chip in any input table and choose Range.</div>'; const used = activeVars().map(v => v.key);
    return '<table class="dt"><thead><tr><th>Stage</th><th>Input</th><th class="n">From</th><th class="n">To</th><th class="n">Points</th><th>Use</th><th></th></tr></thead><tbody>' + vs.map(v => { const on = used.includes(v.key); return '<tr class="' + (on ? '' : 'dim') + '"><td>' + H(sname(v.stage).replace(' and chamber', '')) + '</td><td>' + H(v.label) + '</td>' + (v.choice ? '<td class="n" colspan="3">' + v.choice.length + ' options</td>' : ['lo', 'hi'].map(k => '<td class="n"><input class="vin" data-vk="' + v.key + '" data-f="' + k + '" value="' + sig(kvals(v.kind, v[k]), 4) + '"> <u>' + H(v.unit) + '</u></td>').join('') + '<td class="n"><input class="vin sm" data-vk="' + v.key + '" data-f="n" value="' + v.n + '"></td>') + '<td>' + (on ? 'In use' : 'Held') + '</td><td><button class="bt sm" data-vclear="' + v.key + '">Clear</button></td></tr>'; }).join('') + '</tbody></table>';
  };
  const goalsHTML = () => {
    if (A.metricsKey !== engine.key()) setTimeout(loadMetrics, 0); const ms = metricsList(), opt = sel => ms.map(m => '<option value="' + m.name + '"' + (m.name === sel ? ' selected' : '') + (m.available === false ? ' disabled' : '') + '>' + H(mlabel(m.name) + (m.available === false ? ', needs ' + CAE_FIX.goalNeeds(m.why) : '')) + '</option>').join('');
    const two = S.method === 'pareto', goals = S.goals;
    return '<div class="gl-list">' + goals.map((g, i) => '<div class="grow"><select data-gm="' + i + '" aria-label="Goal ' + (i + 1) + '">' + opt(g.metric) + '</select>' + segB('gs-' + i, [['min', turned(g.metric) ? 'Highest' : 'Lowest'], ['max', turned(g.metric) ? 'Lowest' : 'Highest']], g.sense) + (goals.length > 1 ? '<button class="ib" data-gdel="' + i + '" title="Remove">' + ico_('cut') + '</button>' : '') + '</div>').join('') + (goals.length < 3 ? '<button class="bt sm" data-gadd="1">Add a goal</button>' : '') + '</div>';
  };
  const ico_ = n => (C.ico ? C.ico(n) : '');
  /* the open design against a limit, where the last calculation holds the value */
  const nowOf = n => { const u = (engine.s.t2 || {}).summary || {}, w = C.wallMargin && C.wallMargin(), pr = (((engine.s.t1 || {}).circuits || [])[0] || {}).printability, k = pr && (pr.checks || []).find(c => c.name === n.replace(/_(mm|deg)$/, '')); return n === 'T_wg_max_K' ? (w ? w.T : u.T_wg_max) : n === 'pressure_margin_bar' ? (isNum(u.fuel_p_margin) ? u.fuel_p_margin / 1e5 : null) : k && isNum(k.value) ? (k.unit === 'm' ? k.value * 1e3 : k.value) : null; };
  const limitsHTML = () => { const L = limitsNow(); return L.length ? '<table class="dt tight"><tbody>' + L.map(l => '<tr><td>' + wk('limit-defs', H(mlabel(l.metric))) + '<div class="hint" style="padding:0">' + H(l.source || '') + '</div></td><td class="n">' + atWord(l) + fnum(mval(l.metric, l.limit), 2) + (isNum(nowOf(l.metric)) ? '<div class="hint" style="padding:0">now ' + fnum(mval(l.metric, nowOf(l.metric)), 2) + '</div>' : '') + '</td></tr>').join('') + heldNotes().map(n => '<tr><td>' + wk('limit-defs', H(n[0])) + '<div class="hint" style="padding:0">' + H(n[2]) + '</div></td><td class="n">' + H(n[1]) + '</td></tr>').join('') + '</tbody></table><div class="hint">Change them with Limit chips.</div>' : '<div class="hint">No limits yet. The first calculation sets them.</div>'; };
  const wiList = () => { const m = A.senMeta; if (!m) return C.waitBox('Loading the list of inputs', 'lines'); if (!S.wi) S.wi = new Set(m.default_inputs); return '<div class="wil">' + m.inputs.map(i => '<label><input type="checkbox" data-wi="' + i.name + '"' + (S.wi.has(i.name) ? ' checked' : '') + '>' + H(i.label.replace(/ \(.*/, '')) + '</label>').join('') + '</div><div class="rowf"><label>Step</label><select id="st-step">' + [[0.02, '2 %'], [0.05, '5 %'], [0.1, '10 %']].map(s => '<option value="' + s[0] + '"' + (S.step === s[0] ? ' selected' : '') + '>' + s[1] + '</option>').join('') + '</select></div>'; };
  /* the methods and templates of each page of the tree. The study board has them all */
  const KIN = { 'ST.opt': ['optimise', 'pareto', 'best', 'materials'], 'ST.sweep': ['sweep', 'opmap'], 'ST.sens': [], 'ST.solve': [] }, kin = l => { const k = A.emb && KIN[A.emb.node]; return k ? l.filter(k.includes.bind(k)) : l; };
  const AIMS = [['limit:T_wg_max', 'Hot wall, 1-D', 'T', () => engine.s.t2 && engine.s.t2.summary.T_wg_max, () => { const w = C.wallMargin && C.wallMargin(); return w ? w.limit - 55 : null; }], ['solved:fuel_p_margin', 'Spare fuel pressure', 'P', () => engine.s.t2 && engine.s.t2.summary.fuel_p_margin], ['solved:jacket_dp', 'Jacket pressure drop', 'P', () => engine.s.t2 && engine.s.t2.summary.jacket_dp]];
  const UNK = [['combustion', 'of'], ['combustion', 'pc'], ['nozzle', 'eps'], ['cooling', 'hx'], ['cooling', 'wl']];
  const solveHTML = () => {
    const tg = targetNow(), un = unknownNow(), aim = tg && AIMS.find(a => a[0] === tg[0]), rows = C.studyVars().filter(v => !v.choice), more = UNK.map(([s, k]) => (C.ROWS[s] || []).find(r => r.k === k || r.core === k)).filter(r => r && C.canRange(r) && !rows.some(v => v.key === rowKey(r))), opt = (v, t, on) => '<option value="' + H(v) + '"' + (on ? ' selected' : '') + '>' + H(t) + '</option>';
    return '<table class="dt solve"><tbody><tr><td>Solve for</td><td colspan="2"><select id="sv-unk" aria-label="Solve for"><option value="">Choose</option>' + rows.map(v => opt(v.key, v.label, un && un.key === v.key)).join('') + more.map(r => opt(rowKey(r), strip(r.lab), 0)).join('') + '</select></td></tr>'
      + (un ? '<tr><td>Between</td><td colspan="2">' + ['lo', 'hi'].map(k => '<input class="vin" aria-label="' + (k === 'lo' ? 'Lowest' : 'Highest') + '" data-vk="' + un.key + '" data-f="' + k + '" value="' + sig(kvals(un.kind, un[k]), 4) + '">').join(' and ') + ' <u>' + H(un.unit) + '</u></td></tr>' : '')
      + '<tr><td>So that</td><td colspan="2"><select id="sv-aim" aria-label="Target quantity"><option value="">Choose</option>' + AIMS.map(a => opt(a[0], a[1], aim === a)).join('') + '</select></td></tr>'
      + (aim ? '<tr><td>Is</td><td><input id="sv-val" aria-label="Target value" value="' + sig(KIND[aim[2]].to(tg[1].value), 5) + '"> <u>' + ku(aim[2]) + '</u></td><td class="hint">' + (isNum(aim[3]()) ? 'now ' + kd(aim[2], aim[3](), aim[2] === 'T' ? 0 : 1) : '') + '</td></tr>' : '') + '</tbody></table>';
  };
  /* what is still missing for a run, in words beside Run */
  const lacking = () => {
    const m = S.method, n = activeVars().filter(v => ['materials', 'best'].includes(m) || v.path !== 'liner').length; if (!engine.s.t1) return 'The first calculation is still running.';
    if (m === 'solve') return !unknownNow() ? 'Choose what to solve for.' : !targetNow() ? 'Choose the target.' : ''; if (m === 'whatif') return S.wi && !S.wi.size ? 'Tick at least one input.' : '';
    return ['sweep', 'optimise', 'pareto', 'best'].includes(m) && !n ? 'Nothing varies yet. Set a stage to Vary.' : '';
  };
  const GIVES = { sweep: () => (fastSweep() ? 'Gives ' + strip(SY.isp) + ', thrust, flow, chamber temperature, c* and exit pressure at every point. The hot wall is not part of this sweep, O/F and p_c map has it.' : 'Gives the goals and the limits at every point, with a cooling run each.'), whatif: () => 'Moves one input at a time by the step and gives ' + ((A.senMeta || {}).outputs || []).slice(0, 5).map(o => { const t = o.label.replace(/ \(.*|, ideal.*/g, ''); return /^[A-Z][a-z]/.test(t) && !/^CEA|^Isp/.test(t) ? t[0].toLowerCase() + t.slice(1) : t; }).join(', ') + '.',
    optimise: () => 'Searches the ranges for the best goal inside the limits. The best design then stands dashed on the engine.', pareto: () => 'Searches the trade-off between two goals inside the limits.', best: () => 'Runs the search again for each liner.', materials: () => 'Runs the same design with each liner: hot wall against its own limit, spare fuel pressure and jacket pressure drop.', opmap: () => 'Gives the hot wall and ' + strip(SY.isp) + ' at each point. The span comes from the ranges of p_c and O/F.', solve: () => 'Finds the value between the two ends that meets the target.' };
  const limited = () => ['optimise', 'pareto', 'sweep', 'best'].includes(S.method), fold = (id, t, h, open) => '<details class="panelbox stp" data-fold="' + id + '"' + ((S.fold || {})[id] != null ? (S.fold[id] ? ' open' : '') : open ? ' open' : '') + '><summary>' + t + '</summary>' + h + '</details>';
  const pageBoard = () => {
    const est = designsEstimate(), m = S.method, own = ['whatif', 'solve'].includes(m), miss = lacking(), ms = METHODS.filter(x => kin([x[0]]).length), ts = TPL.filter(t => kin([t.method]).length), whole = A.emb && !KIN[A.emb.node];
    const tpls = ts.length ? '<div class="tpls">' + ts.map(t => '<button class="bt sm' + (S.tpl === t.id ? ' on' : '') + '" data-tpl="' + t.id + '" title="Vary: ' + H(t.vary) + '. Aim: ' + H(t.aim) + '. Run on: ' + H(t.on) + '">' + H(t.t) + '</button>').join('') + '</div>' : '';
    const plan = C.plan ? C.plan.study() : '', pic = plan ? '<div class="xyt">' + cap('study-board', plan[0], plan[1]) + '<div class="cbd vx plan">' + plan[2] + '</div></div>' : '';
    const left = (own ? pic : '<div class="xyt">' + cap('study-board', 'Board', 'Hold keeps a stage. Vary moves its ranges. Compare tries each option') + '<div class="cbd">' + board() + tpls + '</div></div><div class="xyt">' + cap('chip-states', 'Variables', 'from the inputs whose chip is Range') + '<div class="cbd" id="st-vars">' + varsTable() + '</div></div>' + pic) + '<div id="st-res"></div>';
    const inputs = m === 'whatif' ? wiList() : m === 'solve' ? solveHTML() : ['opmap', 'materials'].includes(m) ? '' : goalsHTML();
    const side = '<div class="panelbox stp"><table class="q"><tr class="gh"><th>' + (own ? (m === 'whatif' ? 'Inputs to move' : 'The problem') : (METHODS.find(x => x[0] === m) || [0, ''])[1]) + '</th></tr></table>' + inputs + (['optimise', 'pareto', 'best'].includes(m) || m === 'sweep' && !fastSweep() ? '<div class="rowf"><label>Size</label>' + segB('size', [['quick', 'Quick'], ['standard', 'Standard'], ['thorough', 'Thorough']], S.size) + '</div>' : '')
      + '<div class="act"><button class="bt def" id="st-run">Run</button><span class="hint">' + (miss ? '<b>' + H(miss) + '</b>' : est ? (m === 'optimise' ? 'up to ' : 'about ') + fmt(est) + ' designs' + (m === 'sweep' && !fastSweep() ? ', a cooling run each' : '') : m === 'best' && activeVars().length ? (t => t.m + ' materials, ' + t.text)(C.bestTime(activeVars().filter(v => v.path !== 'liner').length)) : '') + '</span></div><div class="hint">' + H(GIVES[m]()) + '</div>' + (S.msg ? '<div class="banner bad">' + GL.warn + '<span>' + H(S.msg) + '</span></div>' : '') + '</div>'
      + (S.runs.length ? '<div class="panelbox stp"><table class="q"><tr class="gh"><th>Runs</th></tr></table><div id="st-runs">' + runsHTML() + '</div></div>' : '')
      + (ms.length ? fold('meth', 'Method', '<div class="meths">' + ms.map(x => '<label class="mr' + (m === x[0] ? ' on' : '') + '"><input type="radio" name="meth" value="' + x[0] + '"' + (m === x[0] ? ' checked' : '') + '><span><b>' + x[1] + '</b><em>' + x[2] + '</em></span></label>').join('') + '</div>', whole) : '')
      + (limited() ? fold('lim', 'Limits', limitsHTML() + (engine.cfg.cooling && ['optimise', 'pareto'].includes(m) ? '<div class="rowf"><label><input type="checkbox" id="st-rob"' + (S.robust ? ' checked' : '') + '> ' + wk('robust-ranges', 'Meet them over the stated ranges') + '</label></div><div class="hint">Each design is run at every corner of the ranges, five times as many runs for two of them.</div>' : '') + (A.stLimits ? '<div class="hint">Limits of a run: ' + fmt(A.stLimits.designs) + ' designs, ' + A.stLimits.minutes + ' minutes, ' + fmt(A.stLimits.memory_mb / 1000, 1) + ' GB of added memory, ' + fmt(A.stLimits.sweep_points) + ' points in a fast sweep. ' + wk('study-limits', 'All limits') + '</div>' : ''), !whole) : '');
    return '<div class="xy"><div class="lcol">' + left + '</div><div class="side">' + side + '</div></div>' + versionsCard();
  };
  const versionsCard = () => '<div class="xyt vers">' + cap('study-versions', 'Design versions', 'one entry per use of a study result. Each is one undoable edit') + '<div class="cbd">' + (A.versions.length ? dtable([['Version'], ['Label'], ['From'], ['Time'], ['']], A.versions.slice().reverse().map(v => ({ cells: [wk('study-versions', 'V' + v.n), H(v.label), H(v.source || ''), v.when, '<button class="bt sm" data-vrestore="' + v.n + '">Restore</button>'] }))) : '<div class="hint">No versions yet.</div>') + '<div class="act"><button class="bt sm" id="st-saveas">Save as a new design...</button></div></div></div>';

  /* ---- variables and aims: every chip that is not Fixed ---- */
  /* every input that can take a chip, by stage. Its page opens from here too */
  const adder = () => { const none = !(engine.cfg.cooling || []).length, f = S.addS || (none ? 'combustion' : 'cooling'), l = (none && f === 'cooling' ? [] : C.ROWS[f] || []).filter(r => !r.head && !r.html && !(r.hide && r.hide()) && (C.canRange(r) || C.solvable(rowKey(r))) && r.lab); return '<div class="act" id="chipadd"><b>Add a chip</b><select data-cas aria-label="Stage">' + STG.map(s => '<option value="' + s + '"' + (s === f ? ' selected' : '') + '>' + H(sname(s)) + '</option>').join('') + '</select><select data-cak aria-label="Input">' + l.map(r => '<option value="' + H(r.k || r.core) + '">' + H(strip(r.lab)) + '</option>').join('') + '</select><button class="bt sm def" data-caadd="1">Range</button><button class="bt sm" data-goto="' + f + '">Open its page</button></div>'; };
  const pageVars = () => {
    const rows = []; for (const key in A.vars) { const v = A.vars[key], r = rowByKey(key); if (!r) continue; rows.push({ key, v, r }); }
    const t = rows.length ? '<table class="dt"><thead><tr><th>Stage</th><th>Quantity</th><th>Chip</th><th>Value</th><th>Feeds</th><th></th></tr></thead><tbody>' + rows.map(({ key, v, r }) => '<tr><td>' + H(sname(v.stage || stageOfRow(r))) + '</td><td>' + H(strip(r.lab)) + '</td><td>' + H(C.CHIPW[v.state]) + '</td><td>' + (C.varCell(r) || '').replace(/<b>|<\/b>|<u>/g, '').replace(/<\/u>/g, '') + '</td><td>' + (v.state === 'range' ? 'Sweep, optimiser and map variables' : v.state === 'target' ? 'Solve to a target, ranked goal' : 'Limit of every study') + '</td><td><button class="bt sm" data-vclear="' + key + '">Clear</button> <button class="bt sm" data-goto="' + (v.stage || stageOfRow(r)) + '">Open stage</button></td></tr>').join('') + '</tbody></table>' : '<div class="empty">No chip is set yet. Pick an input below and choose Range, or click the chip beside any input on its own page.</div>';
    const clr = rows.length ? '<div class="act"><button class="bt sm" id="vclearall">Clear all chips</button><span class="hint" style="padding:0">Range chips from a study stay on the input tables until cleared.</span></div>' : '';
    return '<div class="xyt">' + cap('chip-states', 'Range, Target and Limit chips', 'what each chip feeds') + '<div class="cbd">' + (rows.length ? C.chipCount() : '') + (C.plan && rows.length ? '<div class="vx plan">' + C.plan.chips() + '</div>' : '') + t + adder() + '<div class="hint">Range: Study board variables. Limit: study limit. Target: aim of Solve to a target.</div>' + clr + '</div></div>' + versionsCard();
  };

  /* ---- the coupling object ---- */
  const C_ = { pcs: null, ofs: null, run: null };
  const pageCoupling = () => {
    const o = engine.cfg.operating, vp = A.vars['q:pc'], vo = A.vars['q:of'], pcs = vp ? [vp.min, vp.max] : [o.pc * 0.8, o.pc * 1.2], ofs = vo ? [vo.min, vo.max] : [o.of * 0.85, o.of * 1.15];
    const w = C.wallMargin && C.wallMargin(), sp = ((engine.s.t2 || {}).summary || {}).fuel_p_margin, plan = C.plan ? C.plan.coupling(pcs, ofs) : '';
    const head = '<div class="xy"><div class="lcol">' + (plan ? '<div class="xyt">' + cap('study-couple', plan[0], plan[1]) + '<div class="cbd vx plan">' + plan[2] + '</div></div>' : '') + '<div id="co-res"></div></div><div class="side"><div class="panelbox stp">' + C.rTable('Span of the map', [['p_c', fmt(KIND.P.to(pcs[0]), 1) + ' to ' + fmt(KIND.P.to(pcs[1]), 1), ku('P') + '(abs)', 'sym-pc'], ['O/F', fmt(ofs[0], 2) + ' to ' + fmt(ofs[1], 2), '', 'sym-of']])
      + C.rTable('This design', (w ? [['Hot wall', kd('T', w.T, 0), ku('T'), 'wall-temp'], ['Its limit', kd('T', w.limit, 0), ku('T'), 'wall-limit']] : [['Hot wall', engine.stale2() ? 'calculating' : 'no limit held', '', 'wall-temp']]).concat(isNum(sp) ? [[sp < 0 ? 'Fuel pressure short by' : 'Spare fuel pressure', kd('P', Math.abs(sp), 1), ku('P'), 'feed']] : []))
      + '<div class="act"><button class="bt def" id="co-run">Run the map</button><button class="bt sm" data-goto="combustion">Open Combustion</button></div><div class="hint">Gives the hot wall, the spare pressure and ' + strip(SY.isp) + ' at each point, with the jacket as it is. The span comes from the Range chips of p_c and O/F, else 80 to 120 % and 85 to 115 %. The map changes nothing. Apply best point is one edit that Undo takes back.</div></div><div class="panelbox stp"><table class="q"><tr class="gh"><th>Runs</th></tr></table><div id="st-runs">' + runsHTML() + '</div></div></div></div>';
    return head + versionsCard();
  };
  const coRun = async () => {
    const o = engine.cfg.operating; if (!A.vars['q:pc']) A.vars['q:pc'] = { state: 'range', stage: 'combustion', k: 'pc', core: 'pc', min: o.pc * 0.8, max: o.pc * 1.2, n: 5, auto: true }; if (!A.vars['q:of']) A.vars['q:of'] = { state: 'range', stage: 'combustion', k: 'of', core: 'of', min: o.of * 0.85, max: o.of * 1.15, n: 5, auto: true };
    S.method = 'opmap'; S.board.combustion = 'vary'; await go();
  };

  /* ---- saved studies ---- */
  const SV = { list: null, err: null, busy: false };
  const pageSaved = () => '<div class="xyt">' + cap('optimise', 'Saved studies', 'runs/studies, run from the command line or earlier') + '<div class="cbd" id="sv-list">' + (SV.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(SV.err) + '</span></div>' : SV.list ? (SV.list.length ? dtable([['Study'], ['Engine'], ['Run'], ['']], SV.list.map(s => ({ cells: [H(s.name), H(s.engine || 'not recorded'), s.date, '<button class="bt sm" data-svopen="' + H(s.name) + '">Open</button>'] }))) : '<div class="empty">No saved studies yet. A study that is run from the command line is kept in runs/studies and listed here. Runs of this window are on the pages above, and their designs under Design versions.</div>') : '<div class="empty">Loading</div>') + '</div></div><div id="st-res"></div>';
  const svLoad = async () => { if (SV.list || SV.busy) return; SV.busy = true; try { SV.list = (await engine.run('studies', {})).studies; } catch (e) { SV.err = e.message; } SV.busy = false; render(); };

  /* ---- Resize: new thrust and p_c with every shape ratio kept (server task resize) ---- */
  const RZ = { F: '', pc: '', rule: 'geometric', busy: false, res: null, err: '' };
  /* typed F and p_c are kept with the unit they were typed in and converted when the unit setting changes */
  const rzSync = () => {
    if (RZ.pU && RZ.pU !== U.p && RZ.pc !== '') { const v = num(RZ.pc); if (isNum(v)) RZ.pc = sig(v * UNITS.p[U.p][0] / UNITS.p[RZ.pU][0], 5); }
    if (RZ.fU && RZ.fU !== U.f && RZ.F !== '') { const v = num(RZ.F); if (isNum(v)) RZ.F = sig(v * UNITS.f[U.f][0] / UNITS.f[RZ.fU][0], 5); }
    RZ.pU = U.p; RZ.fU = U.f;
  };
  const pageResize = () => {
    rzSync();
    const d = RZ.res, cfg = engine.cfg || {}, op = cfg.operating || {}, F0 = (cfg.chamber || {}).thrust;
    const inp = (id, lab, ph, u) => '<tr><td class="l">' + lab + '</td><td class="v"><input class="vin" id="rz-' + id + '" value="' + H(RZ[id]) + '" placeholder="' + ph + '" inputmode="decimal"> <span class="u">' + u + '</span></td></tr>';
    return '<div class="xy"><div class="lcol" id="rz-out">' + rzOut() + '</div><div class="side"><div class="panelbox stp"><table class="q"><tr class="gh"><th>New size</th></tr></table><table class="dt"><tbody>' + inp('F', 'F', isNum(F0) ? kd('F', F0, 0) : '', ku('F')) + inp('pc', 'p_c', isNum(op.pc) ? kd('P', op.pc, 1) : '', ku('P') + '(abs)')
      + '<tr><td class="l">Channel rule</td><td class="v">' + segB('rzrule', [['geometric', 'Geometric'], ['velocity', 'Velocity']], RZ.rule) + '</td></tr></tbody></table>'
      + '<div class="act"><button class="bt sm def" id="rz-run"' + (RZ.busy ? ' disabled' : '') + '>' + (RZ.busy ? 'Running' : 'Resize') + '</button><button class="bt sm" id="rz-use"' + (d ? '' : ' disabled') + '>Use as design</button></div>'
      + (RZ.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(RZ.err) + '</span></div>' : '')
      + '<div class="hint">' + (RZ.rule === 'velocity' ? 'Velocity: width and height of the channels grow with the square root of the flow, which keeps the coolant speed.' : 'Geometric: width and height of the channels grow with the throat.') + ' The shape ratios, the channel count and the liner thickness stay.</div><div class="hint">The picture follows what you type. The design changes only with Use as design, one edit that Undo takes back.</div></div></div></div>';
  };
  const rzShow = C.resizeShow = () => { const o = q('#rz-out'), u = q('#rz-use'); if (o) o.innerHTML = rzOut(); if (u) u.disabled = !RZ.res; };
  const rzOut = () => {
    const d = RZ.res, pic = C.plan ? C.plan.resize(d) : '', pct = (o, n) => (o && n ? sgn(100 * (n / o - 1), 1) + ' %' : ''), row = (a, o, n, r, c) => '<tr><td class="l">' + a + '</td><td class="n">' + o + '</td><td class="n">' + n + '</td>' + (c == null ? '' : '<td class="n">' + c + '</td>') + '<td>' + (r || '') + '</td></tr>';
    return (pic ? '<div class="xyt">' + cap('preset-resize', pic[0], pic[1]) + '<div class="cbd vx plan">' + pic[2] + '</div></div>' : '')
      + (d ? '<div class="xyt">' + cap('preset-resize', 'Result', '') + '<div class="cbd"><table class="dt"><thead><tr><th>Quantity</th><th class="n">Old</th><th class="n">New</th><th class="n">Change</th><th>Note</th></tr></thead><tbody>'
        + row('F, ' + ku('F'), kd('F', d.thrust_old, 0), kd('F', d.thrust_new, 0), '', pct(d.thrust_old, d.thrust_new)) + row('p_c, ' + ku('P') + '(abs)', kd('P', d.pc_old, 1), kd('P', d.pc_new, 1), '', pct(d.pc_old, d.pc_new)) + row('D_t, ' + ku('Lmm'), fmt(KIND.Lmm.to(d.d_t_old), 2), fmt(KIND.Lmm.to(d.d_t_new), 2), '', pct(d.d_t_old, d.d_t_new))
        + row('ṁ, ' + ku('M'), fmt(KIND.M.to(d.mdot_old), 3), fmt(KIND.M.to(d.mdot_new), 3), '', pct(d.mdot_old, d.mdot_new)) + row('Channel width and height', '', '', RZ.rule, pct(1, d.factor)) + '</tbody></table></div></div>'
        + '<div class="xyt">' + cap('preset-resize', 'Fields changed', '') + '<div class="cbd"><table class="dt"><thead><tr><th>Field</th><th class="n">Old</th><th class="n">New</th><th>Rule</th></tr></thead><tbody>'
        + d.rows.map(r => { const f = /operating\.pc$/.test(r.field) ? [KIND.P.to(1), 'p_c, ' + ku('P') + '(abs)', 1] : /thrust$/.test(r.field) ? [KIND.F.to(1), 'F, ' + ku('F'), 0] : /(r_t|width|height)/.test(r.field) ? [KIND.Lmm.to(1), /r_t/.test(r.field) ? 'Throat radius, ' + ku('Lmm') : 'Channel ' + (/width/.test(r.field) ? 'width' : 'height') + ' at the throat, ' + ku('Lmm'), 3] : [1, r.field, 4], g = v => v == null ? '' : fmt(v * f[0], f[2]); return row(H(f[1]), g(r.old), g(r.new), H(r.rule)); }).join('') + '</tbody></table></div></div>' : '');
  };
  /* soft: while typing. The boxes keep the focus and a value that is not complete yet says nothing */
  const rzRun = async soft => {
    rzSync(); const F = num(RZ.F), pc = num(RZ.pc), p = { channel_rule: RZ.rule }; RZ.err = ''; const n = RZ.n = (RZ.n || 0) + 1, say = t => { if (soft) return; RZ.err = t; render(); };
    if (RZ.F !== '') { if (!(isNum(F) && F > 0)) return say('F needs a number above zero.'); p.thrust = KIND.F.from(F); }
    if (RZ.pc !== '') { if (!(isNum(pc) && pc > 0)) return say('p_c needs a number above zero.'); p.pc = KIND.P.from(pc); }
    if (p.thrust == null && p.pc == null) return say('Enter a new F or p_c.');
    RZ.busy = !soft; if (!soft) { if (document.activeElement) document.activeElement.blur(); render(); }
    try { const d = await engine.run('resize', p); if (n !== RZ.n) return; RZ.res = d; if (pid() === 'st:resize') ghost(d.config, 'resized'); if (!soft) C.log('Resize: F ' + kd('F', RZ.res.thrust_new, 0) + ' ' + ku('F') + ', p_c ' + kd('P', RZ.res.pc_new, 1) + ' ' + ku('P') + '.', 'k'); } catch (e) { if (n !== RZ.n || e && e.superseded) return; RZ.res = null; RZ.err = e.message || 'The resize failed.'; C.log('Resize failed: ' + RZ.err, 'w'); }
    RZ.busy = false; render(); if (soft) rzShow();
  };
  document.addEventListener('input', e => { const m = /^rz-(F|pc)$/.exec(e.target.id || ''); if (m) { RZ[m[1]] = e.target.value; clearTimeout(RZ.t); RZ.t = setTimeout(() => rzRun(true), 500); } });
  document.addEventListener('click', e => {
    if (!pid() || pid() !== 'st:resize') return;
    if (e.target.closest('#rz-run')) rzRun();
    if (e.target.closest('#rz-use') && RZ.res) use(RZ.res.config, 'Resized to F ' + kd('F', RZ.res.thrust_new, 0) + ' ' + ku('F') + ', p_c ' + kd('P', RZ.res.pc_new, 1) + ' ' + ku('P') + '(abs)', 'resize');
    const sb = e.target.closest('[data-seg="rzrule"] button'); if (sb) { RZ.rule = sb.dataset.v; render(); if (RZ.res) rzRun(true); }
  });

  const PAGES_ = { 'st:board': pageBoard, 'st:vars': pageVars, 'st:coup': pageCoupling, 'st:saved': pageSaved, 'st:resize': pageResize };
  const pid = () => (A.emb && PAGES_[A.emb.page] ? A.emb.page : null);

  /* render the open Studies page into #nat, keeping the scroll */
  let busyRender = false;
  const render = () => {
    if (C.branchStudy) C.branchStudy(); const id = pid(); if (!id) return; const c = q('#content'), nat = q('#nat'); if (!c || !nat) return; if (A.tab !== 'studies') return;
    const ae = document.activeElement; if (ae && nat.contains(ae) && ae.tagName === 'INPUT' && ae.type !== 'radio' && ae.type !== 'checkbox') return;
    const st = c.scrollTop; C.clearCharts(); C.onCursor(cursorGlobal_); nat.innerHTML = '<div class="natpage" style="--mod:var(--a-neutral)">' + PAGES_[id]() + '</div>'; wire(nat);
    const run = S.runs.find(r => r.id === S.sel), host = q('#st-res');
    if (host && run && run.result && ['Completed', 'Cancelled'].includes(run.status) && (id === 'st:board' || id === 'st:saved' || (id === 'st:coup' && run.method === 'opmap'))) { const v = resultView(run); const t = '<div class="runhd">Result of "' + H(run.label) + '"</div>'; host.innerHTML = t + v.html; wireRes(host, run); if (v.after) setTimeout(v.after, 0); }
    if (id === 'st:coup') { const co = q('#co-res'); const last = S.runs.find(r => r.method === 'opmap' && r.status === 'Completed'); if (co && last) { const v = resultView(last); co.innerHTML = v.html; wireRes(co, last); } }
    c.scrollTop = st;
  };
  const cursorGlobal_ = C.natCursor = x => { C.updateViewCursor(); const r = q('#cursorRd'); if (r) r.textContent = x == null ? '' : 'x ' + C.mmT(x, 1); };
  C.renderStudies = render;

  const wire = root => {
    qa('[data-tpl]', root).forEach(b => b.onclick = () => applyTpl(TPL.find(t => t.id === b.dataset.tpl)));
    qa('[data-seg]', root).forEach(sg => qa('button', sg).forEach(b => b.onclick = () => {
      const id = sg.dataset.seg, v = b.dataset.v;
      if (id.startsWith('b-')) { const st = id.slice(2); S.board[st] = v; S.tpl = null; if (v !== 'hold') chipStep(() => suggest(st)); C.log('Study board: ' + sname(st) + ' ' + v.toUpperCase() + '.'); }
      else if (id.startsWith('gs-')) S.goals[+id.slice(3)].sense = v; else if (id === 'size') S.size = v;
      render();
    }));
    qa('input[name=meth]', root).forEach(i => i.onchange = () => { S.method = i.value; S.tpl = null; if (['pareto'].includes(i.value) && S.goals.length < 2) S.goals = [{ metric: 'T_wg_max_K', sense: 'min' }, { metric: 'isp_ideal_s', sense: 'max' }]; if (i.value === 'whatif' && !A.senMeta) api('GET', '/api/sensitivity/meta').then(m => { A.senMeta = m; render(); }); render(); });
    qa('[data-gm]', root).forEach(s => s.onchange = () => { S.goals[+s.dataset.gm].metric = s.value; render(); });
    qa('[data-gadd]', root).forEach(b => b.onclick = () => { const m = metricsList().find(x => x.available !== false && !S.goals.some(g => g.metric === x.name)); S.goals.push({ metric: m ? m.name : 'isp_ideal_s', sense: 'max' }); render(); });
    qa('[data-gdel]', root).forEach(b => b.onclick = () => { S.goals.splice(+b.dataset.gdel, 1); render(); });
    qa('[data-goto]', root).forEach(b => b.onclick = () => { A.tab = 'model'; C.gotoStage(b.dataset.goto); });
    qa('[data-vclear]', root).forEach(b => b.onclick = () => { chipStep(() => delete A.vars[b.dataset.vclear]); render(); });
    qa('input.vin', root).forEach(i => i.onchange = () => { const v = A.vars[i.dataset.vk]; if (!v) return; const x = num(i.value), f = i.dataset.f, bad = f === 'n' ? (isNum(x) && x >= 2 && x <= 12 ? '' : '2 to 12 points.') : C.chipError(rowByKey(i.dataset.vk), i.value); if (bad) { C.log('Range of ' + strip(rowByKey(i.dataset.vk).lab) + ': ' + bad, 'w'); i.classList.add('bad'); i.title = bad; return; } chipStep(() => { if (f === 'n') { v.n = Math.max(2, Math.min(12, Math.round(x))); v.pts = true; } else { const r = rowByKey(i.dataset.vk), k = kindFor(r); v[f === 'lo' ? 'min' : 'max'] = k ? KIND[k].from(x) : x; } }); if (!(v.max > v.min)) C.log('Range needs a lowest value below its highest.', 'w'); render(); });
    qa('[data-wi]', root).forEach(i => i.onchange = () => { i.checked ? S.wi.add(i.dataset.wi) : S.wi.delete(i.dataset.wi); render(); });
    qa('[data-fold]', root).forEach(d => d.ontoggle = () => { (S.fold = S.fold || {})[d.dataset.fold] = d.open; });
    const su = q('#sv-unk', root), sa_ = q('#sv-aim', root), sv_ = q('#sv-val', root);
    if (su) su.onchange = () => { S.unk = su.value || null; const r = su.value && rowByKey(su.value); if (r && !A.vars[su.value]) C.setChip(stageOfRow(r), r.k || r.core, 'range'); render(); };
    if (sa_) sa_.onchange = () => { const a = AIMS.find(x => x[0] === sa_.value), r = a && rowByKey(a[0]); S.aim = sa_.value || null; if (r && (A.vars[a[0]] || {}).state !== 'target') { const v = (a[4] && a[4]()) || a[3](); if (isNum(v)) C.setChip(stageOfRow(r), r.k || r.core, 'target', { value: a[2] === 'T' ? Math.round(v) : v }); else C.log('No value of ' + a[1] + ' to start from yet.', 'w'); } render(); };
    if (sv_) sv_.onchange = () => { const t = targetNow(), a = AIMS.find(x => x[0] === t[0]), x = num(sv_.value); if (!isNum(x)) { sv_.classList.add('bad'); return; } chipStep(() => { A.vars[t[0]].value = KIND[a[2]].from(x); }); render(); };
    const rb = q('#st-rob', root); if (rb) rb.onchange = () => { S.robust = rb.checked; };
    const st = q('#st-step', root); if (st) st.onchange = () => { S.step = +st.value; render(); };
    const cs_ = q('[data-cas]', root); if (cs_) { cs_.onchange = () => { S.addS = cs_.value; render(); }; q('[data-caadd]', root).onclick = () => { const k = q('[data-cak]', root).value; if (!C.setChip(S.addS || 'cooling', k, 'range')) C.log('This input has no value to start a Range from. Set its chip on its own page.', 'w'); render(); }; }
    const ca = q('#vclearall', root); if (ca) ca.onclick = () => { chipStep(() => { A.vars = {}; }); C.log('All Range, Limit and Target chips cleared.'); C.pageRefresh(true); render(); };
    const rn = q('#st-run', root); if (rn) rn.onclick = () => go(); const cr = q('#co-run', root); if (cr) cr.onclick = coRun;
    qa('[data-cancel]', root).forEach(b => b.onclick = () => { const r = S.runs.find(x => x.id === +b.dataset.cancel); if (r) cancelRun(r); });
    qa('[data-resume]', root).forEach(b => b.onclick = () => { const r = S.runs.find(x => x.id === +b.dataset.resume); if (r) resumeRun(r); });
    qa('tr[data-run]', root).forEach(t => t.onclick = e => { if (e.target.closest('button')) return; S.sel = +t.dataset.run; render(); });
    qa('[data-vrestore]', root).forEach(b => b.onclick = () => { const v = A.versions[+b.dataset.vrestore]; if (v) { const ch = diffEdit(v.cfg); if (Object.keys(ch).length > 1) { engine.edit(ch); addVersion('Restored V' + v.n, 'version'); C.log('Restored V' + v.n + ' (one edit).', 'k'); } else C.log('V' + v.n + ' is the design already open.', 'w'); render(); } });
    const sa = q('#st-saveas', root); if (sa) sa.onclick = () => C.saveDialog && C.saveDialog();
    qa('[data-svopen]', root).forEach(b => b.onclick = async () => { b.disabled = true; try { const r = await engine.run('studies', { name: b.dataset.svopen }); const run = newRun('Saved study ' + b.dataset.svopen, 'studies', 'cooling'); run.method = 'saved'; run.status = 'Completed'; run.t1 = Date.now(); run.result = { kind: 'opt', r, vars: (r.variables || []).map(v => ({ path: v.path, label: v.label, unit: v.unit, kind: '', int: v.kind === 'int' })) }; S.sel = run.id; S.dsel = r.best_id; } catch (e) { C.log(e.message, 'e'); } render(); });
  };
  const wireRes = (root, run) => {
    if (C.runOld(run)) qa('[data-use],[data-usebest],[data-usesolve],[data-applymap],[data-liner],[data-ghost]', root).forEach(b => { b.disabled = true; b.title = 'The design has changed since this run'; });
    qa('[data-pick]', root).forEach(b => b.onclick = () => { S.dsel = +b.dataset.pick; render(); });
    qa('[data-use]', root).forEach(b => b.onclick = async () => { const r = run.result.r, cfg = r.configs[b.dataset.use]; if (cfg && !cfg.error) { if (await usePatchChecked(CAE_FIX.studyPatch(cfg, (r.variables || []).map(v => v.path)), 'Design ' + b.dataset.use + ' of "' + run.label + '"', 'study')) S.used = run.id; } });
    qa('[data-ghost]', root).forEach(b => b.onclick = () => { const cfg = run.result.r.configs[b.dataset.ghost]; if (cfg && !cfg.error) ghost(cfg, 'design ' + b.dataset.ghost); });
    qa('[data-ghostx]', root).forEach(b => b.onclick = () => C.compare.off());
    qa('[data-liner]', root).forEach(b => b.onclick = () => usePatch({ liner: b.dataset.liner }, 'Liner ' + C.matName(b.dataset.liner), 'material compare'));
    qa('[data-usebest]', root).forEach(b => b.onclick = () => { const it = run.result.items[+b.dataset.usebest], cfg = it.r.configs[String(it.r.best_id)]; if (cfg && !cfg.error) usePatchChecked(CAE_FIX.studyPatch(cfg, (it.r.variables || []).map(v => v.path), { liner: it.liner }), 'Best cooling for ' + C.matName(it.liner), 'best per material'); });
    qa('[data-applymap]', root).forEach(b => b.onclick = () => { const p = run.best; if (p) usePatch({ 'operating.pc': Math.round(p.pc_bar * 1e5), 'operating.of': +p.of.toFixed(4) }, 'Cooling limits O/F and p_c: ' + C.barT(p.pc_bar, 1) + ', O/F ' + fmt(p.of, 2), 'coupling'); });
    qa('[data-usesolve]', root).forEach(b => b.onclick = () => { const x = run.result, patch = Object.assign({}, x.d.config_patch || {}); const d = x.d.design || {}; for (const k in d) patch[k] = d[k]; if (Object.keys(patch).length) usePatchChecked(patch, 'Solved ' + x.v.label, 'solve'); });
  };

  /* progress bars and clocks without a re-render */
  setInterval(() => { if (C.branchStudy && S.runs.some(r => r.from && r.status === 'Running')) C.branchStudy(); if (!pid() || A.tab !== 'studies') return; S.runs.forEach(r => { const i = q('[data-prog="' + r.id + '"]'); if (!i) return; const p = r.status === 'Completed' ? 1 : r.frac != null ? r.frac : (engine.s.tprog[r.task] || {}).frac; i.style.width = Math.round((p == null ? 0.1 : p) * 100) + '%'; const tr = i.closest('tr'); if (tr) { const em = tr.querySelector('em'); const m = (engine.s.tprog[r.task] || {}).msg; if (r.status === 'Running' && m && em) em.textContent = ' ' + m; const tt = tr.querySelector('td.n'); if (tt) tt.textContent = (((r.t1 || Date.now()) - r.t0) / 1000).toFixed(0) + ' s'; } }); }, 700);

  /* ================================================================== registration ================================================================== */
  const NATIVE_ST = new Set(Object.keys(PAGES_));
  ST.STUDIES.length = 0;
  [{ id: 'ST.board', label: 'Study board', emb: 'st:board' }, { id: 'ST.opt', label: 'Optimise', emb: 'st:board', method: 'optimise' }, { id: 'ST.sweep', label: 'Sweeps', emb: 'st:board', method: 'sweep' }, { id: 'ST.sens', label: 'What-if sensitivity', emb: 'st:board', method: 'whatif' }, { id: 'ST.solve', label: 'Solve to a target', emb: 'st:board', method: 'solve' }, { id: 'ST.vars', label: 'Range, Target and Limit chips', emb: 'st:vars' }, { id: 'ST.coup', label: 'Couplings: Cooling limits O/F and p_c', emb: 'st:coup' }, { id: 'ST.saved', label: 'Saved studies', emb: 'st:saved' }, { id: 'ST.pre', label: 'Resize', emb: 'st:resize' }].forEach(n => ST.STUDIES.push(n));
  Object.keys(PAGES_).forEach(p => { C.natPages[p] = { title: 'Studies', enter: node => C.studyEnter(node), mount: pg => C.studyMount(pg), after: () => render() }; });
  C.studyEnter = node => { const n = ST.STUDIES.find(x => x.id === node); if (n && n.method) { S.method = n.method; S.tpl = null; if (n.method === 'pareto' && S.goals.length < 2) S.goals = [{ metric: 'T_wg_max_K', sense: 'min' }, { metric: 'isp_ideal_s', sense: 'max' }]; if (n.method === 'whatif' && !A.senMeta) api('GET', '/api/sensitivity/meta').then(m => { A.senMeta = m; render(); }).catch(() => { }); } };
  C.studyMount = page => { if (!A.stLimits) api('GET', '/api/studies/limits').then(d => { A.stLimits = d; render(); }).catch(() => { }); if (page === 'st:saved') svLoad(); if (!A.metrics) loadMetrics(); else if (page === 'st:board') { /* metrics are cached */ } if (page === 'st:board' && S.method === 'whatif' && !A.senMeta) api('GET', '/api/sensitivity/meta').then(m => { A.senMeta = m; render(); }).catch(() => { }); render(); };
  engine.on('tier1', () => { if (pid()) setTimeout(render, 50); });
  engine.on('edit', () => { if (pid()) setTimeout(render, 50); });

  /* the loop back is also reached from stage 1: Apply best point records a version and points here */
  const ab0 = C.applyBest; if (ab0) C.applyBest = () => { const before = engine.cfg.operating.of; ab0(); if (engine.cfg.operating.of !== before) { addVersion('Cooling limits O/F and p_c: O/F ' + fmt(engine.cfg.operating.of, 2), 'Apply best point (Combustion)'); C.log('Loop back "Cooling limits O/F and p_c": see Studies, Couplings, for the map over p_c and O/F.'); } };
})(CAE);
