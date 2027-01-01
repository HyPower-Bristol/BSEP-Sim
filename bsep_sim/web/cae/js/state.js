// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the one state function.
   Tree, context bar, stale counter, Next button and stage pages all read computeState(). Nothing here touches the DOM, so tests/test_cae.py runs it in node.
   Stages: 1 Combustion, 2 Nozzle and chamber, 3 Material, 4 Cooling, 5 Structure, 6 Injector, 7 Feed, 8 Igniter, 9 Make, 10 Vehicle (optional, off),
   11 Nozzle extension (optional, off). */
(function (root) {
  const STAGES = [
    { id: 'combustion', n: 1, name: 'Combustion', accent: '--a-combustion', menus: ['Propellants', 'Operating point', 'Study'] },
    { id: 'nozzle', n: 2, name: 'Nozzle and chamber', accent: '--a-nozzle', menus: ['Expansion', 'Contour', 'Study'] },
    { id: 'material', n: 3, name: 'Material', accent: '--a-material', menus: ['Library', 'Assign', 'Study'] },
    { id: 'cooling', n: 4, name: 'Cooling', accent: '--a-cooling', menus: ['Coolant', 'Channels', 'Study'] },
    { id: 'structure', n: 5, name: 'Structure', accent: '--a-structure', menus: ['Loads', 'Checks', 'Study'] },
    { id: 'injector', n: 6, name: 'Injector', accent: '--a-injector', menus: ['Elements', 'Study'] },
    { id: 'feed', n: 7, name: 'Feed', accent: '--a-feed', menus: ['Pressures', 'Study'], wip: true },
    { id: 'igniter', n: 8, name: 'Igniter', accent: '--a-igniter', menus: ['Igniter'] },
    { id: 'make', n: 9, name: 'Make', accent: '--a-make', menus: ['Print', 'Export'] },
    { id: 'vehicle', n: 10, name: 'Vehicle', accent: '--a-vehicle', menus: ['Vehicle'], optional: true },
    { id: 'extension', n: 11, name: 'Nozzle extension', accent: '--a-extension', menus: ['Extension'], optional: true, wip: true }
  ];
  const SID = {}; STAGES.forEach(s => { SID[s.id] = s; });

  /* forward links along live data (FINAL.md section 6, "Stale map"); the loop back, Test mode and calibration never mark stale */
  const DEPS = {
    combustion: ['nozzle', 'cooling', 'injector'],
    nozzle: ['cooling', 'structure', 'injector', 'make', 'vehicle', 'extension'],
    material: ['cooling', 'structure'],
    cooling: ['structure', 'injector', 'feed', 'make', 'extension'],
    structure: [],
    injector: ['feed'],
    feed: ['igniter'],
    igniter: [],
    make: [],
    vehicle: [],
    extension: []
  };
  const closure = (id, edges, seen) => { seen = seen || new Set(); for (const d of edges[id] || []) if (!seen.has(d)) { seen.add(d); closure(d, edges, seen); } return seen; };
  const downstream = id => [...closure(id, DEPS)];
  const REV = {}; for (const a in DEPS) for (const b of DEPS[a]) (REV[b] = REV[b] || []).push(a);
  const upstream = id => [...closure(id, REV)];

  /* which stage owns a config path or a core quantity */
  function stageOfPath(p) {
    p = String(p || '');
    if (p.startsWith('q:')) { const k = p.slice(2); return ['eps', 'pe'].includes(k) ? 'nozzle' : 'combustion'; }
    if (p === 'liner' || /^structures\.(tensile|modulus|expansion)_condition$/.test(p)) return 'material';
    if (p === 'operating.p_amb' || /^operating\.(frozen|finite_area|freeze_eps)$/.test(p)) return 'nozzle';
    if (/^operating\./.test(p)) return 'combustion';
    if (/^(chamber|losses)\./.test(p) || p === 'chamber') return 'nozzle';
    if (/^(cooling|gas_side|deposit|transient|uncooled)(\.|$)/.test(p)) return 'cooling';
    if (p === 'injector_face') return 'injector';
    if (/^structures\./.test(p)) return 'structure';
    if (/^(injector|orifice_injector)\./.test(p)) return 'injector';
    if (/^feed\./.test(p)) return 'feed';
    if (/^flight/.test(p)) return 'vehicle';
    return null;
  }

  /* status words; the order is the "worst wins" order of the tree */
  const RANK = { need: 8, running: 7, fail: 6, stale: 5, warn: 4, pass: 3, idle: 2, coming: 1, off: 0 };
  const WORD = { need: 'Needs input', running: 'Running', fail: 'Fail', stale: 'Stale', warn: 'Check', pass: 'Pass', idle: 'Not run', coming: 'Coming', off: 'Off' };
  const worst = list => list.reduce((a, b) => (RANK[b] > RANK[a] ? b : a), 'off');

  /* m: { cfg, valid:{ok,code,fields}, t1, t2, stress, pending:{stage:true}, running:{stage:true}, ran:{stage:{sig}}, sig:{stage:str}, edits:{stage:{label}}, frozen, vehicleOn, materials }
     result: { stages:{id:{status,cause,word,reasons[]}}, stale:[ids], count } */
  function staleCause(id, m) {
    const ran = (m.ran || {})[id]; if (!ran) return null;
    for (const u of [...upstream(id).sort((a, b) => SID[a].n - SID[b].n), id]) {
      if ((m.sig || {})[u] !== undefined && ran.sig[u] !== m.sig[u]) { const e = (m.edits || {})[u]; return { from: u, label: e && e.label ? e.label : SID[u].name + ' input changed' }; }
    }
    return null;
  }
  const num = v => typeof v === 'number' && isFinite(v);
  const lim = (t, name) => { const l = (t && t.limit_defs) || {}; return l[name]; };

  /* status from a block's own checks. x: [{ name, must, run: null | { busy, err, verdict, why } }], one for each task that checks the block. A task that must run and has
     not leaves the block Not run. Nothing here passes on the block being present */
  /* which tasks check a block, with the verdict kept for the inputs as they are now. kept: { task id: { base, burn, err, verdict, why } }. A run at another fire time is another run */
  function ownRuns(c, kept, base, burn) {
    const now = (id, name, must) => { const k = kept[id]; return { name, must: !!must, run: k && k.base === base && (k.burn == null || k.burn === burn) ? k : null }; }, fs = c.feed_system, st = fs && fs.start;
    return { injector: c.injector || c.orifice_injector ? [now('injector', 'injector')] : [], igniter: [now('igniter', 'igniter', true)].concat(st ? [now('igniter-start', 'start with this igniter')] : []),
      feed: (fs ? [now('feed-sys', 'line budget', true), now('feed-burn', 'burn')] : []).concat(fs && (fs.trapped || []).length ? [now('feed-trap', 'shut-in liquid', true)] : [], st ? [now('feed-start', 'start'), now('feed-stop', 'stop')] : [],
        fs && fs.sequence ? [now('feed-sequence', 'test sequence')] : [], fs && (fs.fires || []).length ? [now('feed-cal', 'calibration')] : [], c.manifold_shape && (c.cooling || []).length ? [now('manifold-shape', 'jacket manifold', true)] : []) };
  }
  function ownChecks(x) {
    const st = (status, why, word) => ({ status, why, word }), done = (x || []).filter(k => k.run && !k.run.busy), bad = done.find(k => k.run.err || k.run.verdict === 'fail');
    if (bad) return st('fail', bad.run.err || bad.run.why);
    const gap = (x || []).filter(k => k.must && !done.includes(k));
    if (!x || !x.length || gap.length) return st('idle', 'Not run' + (gap.length ? ': ' + gap.map(k => k.name).join(', ') : ''), 'Not run');
    const nc = done.find(k => k.run.verdict !== 'ok'); if (nc) return st('warn', nc.run.why || 'Not checked', 'Part checked');
    const rest = x.filter(k => !done.includes(k)); if (rest.length) return st('warn', 'Not run: ' + rest.map(k => k.name).join(', '), 'Part checked');
    return st('pass', 'Checked');
  }
  function stageStatus(id, m) {
    const c = Object.assign({ liner: 'IN718' }, m.cfg),          /* a design that names no liner is computed with the default of the engine file */
      t1 = m.t1, t2 = m.t2, reasons = [];
    const cool = Array.isArray(c.cooling) && c.cooling.length ? c.cooling[0] : null;
    const st = (status, why, word) => ({ status, why, word });
    let r;
    switch (id) {
      case 'combustion': {
        const o = c.operating || {};
        if (!o.fuel && o.fuel !== undefined && !o.fuel) r = st('need', 'No fuel');
        else if (m.valid && !m.valid.ok && m.valid.code === 'states') r = st('need', 'Quantity set does not close');
        else if (m.valid && !m.valid.ok) r = st('need', m.validWhy || 'An input is not valid');
        else if (!t1) r = st('idle', 'Not run');
        else if (t1.within_limits === false && (!m.reasons || (m.reasons.combustion || []).some(x => x.st === 'fail'))) r = st('fail', 'A limit is exceeded');      /* a limit of another stage, such as a channel width, is said on that stage */
        else if ((t1.flags || []).length && /not validated|unvalidated|unknown/i.test(t1.flags.join(' '))) r = st('warn', 'Flag');
        else r = st('pass', 'Run');
        break;
      }
      case 'nozzle': {
        const ch = c.chamber || {};
        if (!ch.eps && !(m.states && (m.states.eps || m.states.pe))) r = st('need', 'No area ratio');
        else if (m.valid && !m.valid.ok) r = st('need', m.validWhy || 'An input is not valid');
        else if (!t1) r = st('idle', 'Not run');
        else if (t1.perf && t1.perf.separated) r = st('fail', 'Flow separates');
        else if ((t1.limits || []).some(l => l.ok === false)) r = st('fail', 'A geometry limit is exceeded');
        else r = st('pass', 'Run');
        break;
      }
      case 'material': {
        const L = c.liner, mats = (m.materials || []).find(x => x.name === L);
        if (!L) r = cool ? st('need', 'No liner material') : st('off', 'Not cooled', 'Not cooled');
        else if (mats && (!mats.thermal_complete)) r = st('fail', 'Thermal data missing');
        else if (mats && (mats.T_wg_limit == null || !mats.structural_complete)) r = st('warn', mats.T_wg_limit == null ? 'No source for a hot-wall limit' : 'Structural data incomplete');
        else r = st(mats || !(m.materials && m.materials.length) ? 'pass' : 'warn', 'Assigned');
        break;
      }
      case 'cooling': {
        if (!cool) r = st('off', 'Not cooled', 'Not cooled');
        else if (!cool.coolant) r = st('need', 'No coolant');
        else if (!cool.n_channels) r = st('need', 'No channels');
        else if (!c.liner) r = st('need', 'No liner material');
        else if (m.valid && !m.valid.ok) r = st('need', m.validWhy || 'An input is not valid');
        else if (!t2) r = st('idle', 'Not run');
        else {
          const s = t2.summary || {}, lw = lim(t1, 'T_wg_max'), tmax = lw && lw.max;
          const bad = [];
          const wl = (t2.limits || []).find(l => l.name === 'T_wg_max') || (t2.limits || []).find(l => l.name === 'T_wg_melt'), side = wl && wl.judged && wl.judged.state === 'above in the section' ? wl.judged : null;
          if (num(tmax) && num(s.T_wg_max) && s.T_wg_max > tmax) bad.push('Hot wall above ' + (typeof kd === 'function' ? kd('T', tmax, 0) + ' ' + ku('T') : Math.round(tmax) + ' K'));
          else if (side) bad.push('Hot wall ' + (typeof kd === 'function' ? kd('T', side.T_section, 0) + ' ' + ku('T') : Math.round(side.T_section) + ' K') + ' in the 2-D section, above ' + (wl.name === 'T_wg_melt' ? 'melting' : 'the limit'));
          else if (num(tmax) && num(s.wall2d_T_wg_max) && s.wall2d_T_wg_max > tmax) bad.push('Hot wall above the limit in the 2-D section');
          if (num(s.fuel_p_margin) && s.fuel_p_margin < 0) bad.push('No spare fuel pressure');
          if (num(s.ox_p_margin) && s.ox_p_margin < 0 && (t2.circuits || []).some(k => k.coolant === 'LOX')) bad.push('No spare oxidiser pressure');
          const chf = Math.min(...[s.chf_margin_min, s.boil_chf_margin_min].filter(num));          // as bsep_sim.heat.boiling.burnout: critical over actual heat flux, limit 1, caution 1.2
          if (chf <= 1.000001) bad.push('Coolant dries out at the wall: critical over actual heat flux ' + chf.toFixed(2));
          const pr = t1 && t1.circuits && t1.circuits[0] && t1.circuits[0].printability;
          if ((pr && pr.within_limits === false) || (t2.print_3d || []).some(x => x.ok === false)) bad.push('Print limit');
          r = bad.length ? st('fail', bad.join('; ')) : null;
          if (!r) {
            const open = [];
            if (s.soot_note) open.push('Soot layer on LOX/RP-1: the wall temperature and the heat flux can be on the unsafe side');
            if (wl && wl.close) open.push('Hot wall only ' + Math.round(wl.max - wl.value) + ' K under its limit, and the 1-D value can read low. It could not be solved in 2-D');
            if (s.coolant_not_checked_stations > 0) open.push('Coolant side not checked at ' + s.coolant_not_checked_stations + ' of ' + s.coolant_stations + ' stations: Reynolds number down to ' + Math.round(s.coolant_Re_min));
            if (s.boil_not_checked_stations > 0) open.push('Boiling not checked at ' + s.boil_not_checked_stations + ' stations');
            if (chf < 1.2) open.push('Critical over actual heat flux only ' + chf.toFixed(2) + ': its formula scatters by 20 %');
            { const fm = (t2.limits || []).find(l => l.name === 'fuel_p_margin'); if (fm && fm.close) open.push('Spare fuel pressure not a clear pass: the jacket pressure drop can read low by more than it'); }
            if (!num(tmax) && t1) open.push('Hot wall not checked: no strength limit for this material');
            r = open.length ? Object.assign(st('warn', open.join('; ')), { open }) : st('pass', 'Run');
          }
        }
        break;
      }
      case 'structure': {
        const s = m.stress && m.stress.summary;
        if (!cool) r = st('off', 'Not cooled', 'Not cooled');
        else if (!t2) r = st('idle', 'Waiting for Cooling');
        else if (!s) r = st('idle', 'Not run');
        else if (s.structures_ok === 0 || s.structures_ok === false) r = (m.stress.flags || []).some(f => /^structures: no data for/i.test(f)) ? st('warn', 'No strength data for this metal', 'Not checked') : st('fail', 'Structure check failed');
        else if (num(s.max_melan_hot) && s.max_melan_hot > 1) r = st('warn', 'Melan ratio above 1 at the hot face');
        else r = st('pass', 'Run');
        break;
      }
      case 'injector': {
        if (!c.injector && !c.orifice_injector) r = st('need', 'No injector block');
        else if (!t1) r = st('idle', 'Not run');
        else { const k = (((m.own || {}).injector || [])[0] || {}).run; r = k && k.verdict === 'not checked' ? st('warn', k.why, 'Not checked') : st('pass', 'Sized'); }
        break;
      }
      case 'feed': {
        if (!c.feed) r = st('need', 'No feed pressures');
        else if (!t1) r = st('idle', 'Not run');
        else {
          const f = t1.feed || {}, s = (t2 && t2.summary) || {}, over = k => f[k] && f[k].mdot_ok === false;
          if (over('fuel') || over('ox')) r = st('fail', 'Flow above the stand limit');
          else if (num(s.fuel_p_margin) && s.fuel_p_margin < 0) r = st('fail', 'No spare fuel pressure');
          else if ((num(s.ox_p_margin) && s.ox_p_margin < 0) || (f.ox && num(f.ox.available_for_jacket) && f.ox.available_for_jacket < 0)) r = st('fail', 'No spare oxidiser pressure');
          else if (!t2) r = st('idle', 'Waiting for Cooling');
          else {
            const fb = t2 && t2.feed_budget || t1.feed && t1.feed.budget, left = fb && ['fuel', 'ox'].some(s => ((fb[s] || {}).missing || []).length);
            r = c.feed_system || c.manifold_shape && cool ? ownChecks((m.own || {}).feed) : st('pass', 'Run');
            if (r.status === 'pass' && left) r = st('warn', 'Supply pressure not checked: losses are missing', 'Not checked');
          }
        }
        break;
      }
      case 'igniter': r = !c.igniter ? st('off', 'No igniter', 'Not set') : !t1 ? st('idle', 'Not run', 'Not run') : ownChecks((m.own || {}).igniter); break;
      case 'make': {
        const pr = t1 && t1.circuits && t1.circuits[0] && t1.circuits[0].printability;
        if (!cool) r = st('off', 'Not cooled', 'Not cooled');
        else if (!cool.n_channels) r = st('need', 'No channels');
        else if (!t1) r = st('idle', 'Not run');
        else if ((pr && pr.within_limits === false) || ((t2 && t2.print_3d) || []).some(x => x.ok === false)) r = st('fail', 'Print limit');
        else if (pr && !(pr.checks || []).length) r = st('warn', 'No print limits, so nothing was checked');
        else if (pr && (!(t2 && t2.print_3d) || t2.print_3d.some(x => x.ok == null)) && (pr.checks || []).some(x => ['rib_min', 'channel_min', 'roof_min', 'closeout_min'].includes(x.name))) r = st('warn', 'The printed channel is not checked yet');
        else r = st('pass', 'Printable');
        break;
      }
      case 'vehicle': r = m.vehicleOn && m.vehicle ? st(m.vehicle.status, m.vehicle.why) : st(m.vehicleOn ? 'idle' : 'off', m.vehicleOn ? 'Not run' : 'Optional, off'); break;
      case 'extension': r = m.extension ? st(m.extension.status, m.extension.why) : st('off', 'Optional, off'); break;
      default: r = st('idle', '');
    }
    return r;
  }

  function computeState(m) {
    const out = { stages: {}, stale: [], count: 0 };
    for (const s of STAGES) {
      const base = stageStatus(s.id, m), nd = (m.needs || {})[s.id], rs = ((m.reasons || {})[s.id] || []).concat((base.open || []).map(text => ({ st: 'warn', text })));      // open checks stand beside their rows too
      if (nd && nd.length && !['coming', 'off'].includes(base.status)) { base.status = 'need'; base.why = 'Needs ' + nd.join(', '); }
      /* a stage is as bad as its worst row: every Fail or Check row names its limit, value against limit */
      if (['pass', 'warn', 'fail'].includes(base.status) && rs.length) {
        const f = rs.filter(x => x.st === 'fail'), w = rs.filter(x => x.st === 'warn'), pick = f.length ? f : w;
        if (pick.length) { base.status = f.length ? 'fail' : (base.status === 'fail' ? 'fail' : 'warn'); base.why = pick.slice(0, 2).map(x => x.text).join('; ') + (pick.length > 2 ? ' (+' + (pick.length - 2) + ' more)' : ''); }
      } else if (base.status === 'fail' && rs.length) base.why = rs.filter(x => x.st === 'fail').map(x => x.text).slice(0, 2).join('; ') || base.why;
      let status = base.status, cause = null;
      const live = (m.running || {})[s.id], pend = (m.pending || {})[s.id];
      if (!['need', 'coming', 'off'].includes(status)) {
        cause = staleCause(s.id, m);
        if (live) status = 'running';
        else if (cause || pend) { status = 'stale'; if (!cause) cause = { from: s.id, label: 'Recalculating' }; }
      }
      out.stages[s.id] = { status, word: base.word && status === base.status ? base.word : WORD[status], why: base.why, cause, base: base.status, reasons: rs };
      if (status === 'stale') out.stale.push(s.id);
    }
    out.count = out.stale.length;
    return out;
  }

  /* A stage that failed stays failed until the checks that it had then have run again: out of date is no better than failed.
     mem: { stage: { why, had } }, kept by the caller for one design. has: { stage: [names of the checks with a result for the inputs as they are now] }.
     Make gives no pass for an engine that fails in Cooling or Structure */
  const OLD = ', before the last change. Not checked since';
  function holdFails(S, mem, has) {
    for (const s of STAGES) {
      const x = S.stages[s.id], now = has[s.id] || [], m = mem[s.id];
      if (x.status === 'fail') { mem[s.id] = { why: x.why, had: now }; continue; }
      if (!m) continue;
      if (['off', 'coming'].includes(x.status) || ['pass', 'warn'].includes(x.status) && m.had.every(k => now.includes(k))) { delete mem[s.id]; continue; }
      if (x.status === 'need' || x.status === 'running') continue;
      const why = m.why + OLD; if (!S.stale.includes(s.id)) S.stale.push(s.id);
      Object.assign(x, { status: 'fail', base: 'fail', word: WORD.fail, why, old: true, reasons: [{ st: 'fail', text: why }].concat(x.reasons) });
    }
    S.count = S.stale.length;
    const mk = S.stages.make, bad = ['cooling', 'structure'].filter(id => S.stages[id].base === 'fail' || mem[id] && S.stages[id].status === 'running').map(id => SID[id].name);
    if (bad.length && ['pass', 'warn'].includes(mk.status)) { const t = bad.join(' and ') + (bad.length > 1 ? ' fail' : ' fails') + ', so this engine is not ready to make'; Object.assign(mk, { status: 'warn', base: 'warn', word: WORD.warn, why: mk.status === 'warn' && mk.why ? t + '; ' + mk.why : t, reasons: [{ st: 'warn', text: t }].concat(mk.reasons) }); }
    return S;
  }

  /* the Next button: first stage after the current one that is on and not Coming */
  function nextStage(id) {
    const i = STAGES.findIndex(s => s.id === id);
    for (let k = i + 1; k < STAGES.length; k++) if (!STAGES[k].coming && !STAGES[k].optional) return STAGES[k].id;
    return null;
  }

  /* the first stage that needs input (Do next) */
  function doNext(state) { for (const s of STAGES) if (state.stages[s.id].status === 'need') return s.id; return null; }

  /* Model tree: FINAL.md section 3. kind: in (an input), out (a result section), st (study), emb (page opened in the content area); a node with no sec scrolls to the stage top.
     sub-item status: an input node is 'need' when its value is missing; others inherit the stage. */
  const T = (id, label, o) => Object.assign({ id, label }, o || {});
  /* The id of a branch never changes, so that links and saved addresses stay right. The number shown is its place in the list (num), and the address
     holds its name (slug), such as cooling-channels. An address with an id, #...&node=4.3, still opens the branch it was made for. */
  const DYN = {};      /* branch id -> () => [{ id, label }], for lines that come and go: a material, an element type, a part */
  const partsOf = k => (k.kids || []).concat(DYN[k.id] ? DYN[k.id]() : []);
  /* where an id is: { stage, g, k (the branch), p (its part, or null), i, j }. The id of a part is that of its branch, a slash and a name: 1.1/fuel */
  const find = id => { const top = String(id).split('/')[0]; for (const g of TREE) { const i = g.kids.findIndex(k => k.id === top); if (i < 0) continue; const k = g.kids[i]; if (top === id) return { stage: g.stage, g, k, p: null, i, j: -1 }; const l = partsOf(k), j = l.findIndex(x => x.id === id); return j < 0 ? null : { stage: g.stage, g, k, p: l[j], i, j }; } return null; };
  const numOf = id => { const f = find(id); return f ? SID[f.stage].n + '.' + (f.i + 1) + (f.p ? '.' + (f.j + 1) : '') : id; };
  const flat = t => String(t).toLowerCase().replace(/<[^>]*>/g, '').replace(/\*/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const slug = id => { const f = find(id); return f ? f.stage + '-' + flat(f.k.label) + (f.p ? '/' + flat(f.p.label) : '') : id; };
  const bySlug = t => { if (find(t)) return t; for (const g of TREE) for (const k of g.kids) { if (slug(k.id) === t) return k.id; if (t.startsWith(slug(k.id) + '/')) { const x = partsOf(k).find(y => slug(y.id) === t); return x ? x.id : k.id; } } return SID[t] || !/\//.test(t) ? t : bySlug(t.split('/')[0]); };
  const TREE = [
    { stage: 'combustion', kids: [T('1.1', 'Propellants', { kids: [T('1.1/fuel', 'Fuel'), T('1.1/ox', 'Oxidiser'), T('1.1/pairs', 'Compare pairs')], sec: 'sec-prop', input: ['operating.fuel', 'operating.oxidizer'] }), T('1.2', 'Operating point', { sec: 'sec-inputs', input: ['operating.pc', 'operating.of'] }), T('1.3', 'Gas properties', { kids: [T('1.3/x', 'Along the engine'), T('1.3/of', 'Over O/F'), T('1.3/mix', 'Composition')], sec: 'sec-gas' }), T('1.4', 'Sweeps', { sec: 'sec-sweeps' }), T('1.5', 'Operating window', { sec: 'sec-window' })] },
    { stage: 'nozzle', kids: [T('2.1', 'Expansion', { sec: 'sec-inputs', input: ['chamber.eps'] }), T('2.2', 'Chamber and contour', { kids: [T('2.2/chamber', 'Chamber'), T('2.2/throat', 'Throat'), T('2.2/bell', 'Bell'), T('2.2/fit', 'Bell inside a length'), T('2.2/size', 'Size limits')], sec: 'sec-contour' }), T('2.3', 'Performance and losses', { sec: 'sec-losses' }), T('2.4', 'Altitude and throttle design', { sec: 'sec-alt' }), T('2.5', 'Flow field', { kids: [T('2.5/in', 'Inside the nozzle'), T('2.5/out', 'Exhaust'), T('2.5/plume', 'Plume')], sec: 'sec-flow' }), T('2.6', 'Sweeps', { sec: 'sec-sweeps' }), T('2.8', 'Chamber Mach and freeze point', { sec: 'sec-expand' }), T('2.9', 'Sizing checks', { sec: 'sec-rules' })] },
    { stage: 'material', kids: [T('3.1', 'Library', { sec: 'sec-library' }), T('3.2', 'Selection and condition', { sec: 'sec-inputs', input: ['liner'] }), T('3.3', 'Compare materials', { kids: [T('3.3/props', 'Property curves'), T('3.3/tables', 'Source tables'), T('3.3/design', 'This design in each'), T('3.3/best', 'Best channels for each')], sec: 'sec-matcmp' })] },
    { stage: 'cooling', kids: [T('4.1', 'Coolant', { grp: 'Inputs', sec: 'sec-inputs', input: ['cooling.0.coolant'] }), T('4.3', 'Channels', { kids: [T('4.3/w', 'Widths'), T('4.3/h', 'Depths'), T('4.3/hx', 'Spiral'), T('4.3/split', 'Split'), T('4.3/roof', 'Roof and corners'), T('4.3/limits', 'Print limits')], sec: 'sec-channels', input: ['cooling.0.n_channels'] }), T('4.13', 'Optimise the channels', { sec: 'sec-chopt' }), T('4.4', 'Manifolds and jacket', { sec: 'sec-jacket' }), T('4.9', 'Coating', { sec: 'sec-coat' }),
      T('4.2', 'Gas side', { grp: 'Results', sec: 'sec-gas' }), T('4.5', 'Steady result', { kids: [T('4.5/tw', 'Wall temperature'), T('4.5/cool', 'Coolant'), T('4.5/q', 'Heat flux'), T('4.5/p', 'Pressure')], sec: 'sec-wall' }), T('4.6', 'Start-up and shutdown', { kids: [T('4.6/up', 'Start-up'), T('4.6/down', 'Shutdown'), T('4.6/soak', 'Soak-back')], sec: 'sec-trans' }), T('4.7', 'Sweeps and sensitivity', { kids: [T('4.7/sweep', 'One input over a range'), T('4.7/sens', 'What moves the result')], sec: 'sec-sens' }), T('4.16', 'Boundary layer', { sec: 'sec-layer' }), T('4.14', 'Chamber without a jacket', { sec: 'sec-uncooled' }), T('4.8', 'Hot-wall roughness', { grp: 'Checks', sec: 'sec-rough' }), T('4.15', 'Wall near the injector', { sec: 'sec-headend' }), T('4.10', 'Screens', { sec: 'sec-screens' }), T('4.11', 'Channel fault', { sec: 'sec-fault' }), T('4.12', 'Thermocouples', { sec: 'sec-tc' })] },
    { stage: 'structure', kids: [T('5.1', 'Loads', { sec: 'sec-loads' }), T('5.2', 'Wall stress', { kids: [T('5.2/hot', 'Hot-face stress'), T('5.2/util', 'Utilisation'), T('5.2/bree', 'Bree diagram'), T('5.2/printed', 'Printed condition')], sec: 'sec-worst' }), T('5.3', 'Wall FE', { kids: [T('5.3/cell', 'Wall cell'), T('5.3/sector', '3-D sector'), T('5.3/window', 'Liner thickness window')], sec: 'sec-fe4' }),
      T('5.4', 'Fires and life', { kids: [T('5.4/fires', 'Three fires'), T('5.4/life', 'Life')], sec: 'sec-lifesum' }), T('5.5', 'Pressure parts and joints', { kids: [T('5.5/list', 'All checks'), T('5.5/proof', 'Proof and burst'), T('5.5/split', 'Load split'), T('5.5/buckling', 'Buckling'), T('5.5/creep', 'Creep'), T('5.5/throat', 'Throat growth'), T('5.5/trapped', 'Trapped liquid'), T('5.5/joints', 'Joint and face plate')], sec: 'sec-margins' }), T('5.6', '3-D model', { sec: 'sec-3d' }), T('5.9', 'Bolted joints', { sec: 'sec-bolted' }), T('5.10', 'Flaw in the wall', { sec: 'sec-flaw' }), T('5.11', 'Print distortion', { sec: 'sec-pstrain' })] },
    { stage: 'injector', kids: [T('6.1', 'Elements', { grp: 'Size', sec: 'sec-els', input: c => (c.orifice_injector && !c.injector ? ['orifice_injector.n_holes_ox'] : ['injector.n_elements']) }), T('6.4', 'Element count', { sec: 'sec-sweeps' }),
      T('6.2', 'Spray and jets', { grp: 'Results', sec: 'sec-spray' }), T('6.6', 'Sheets and recess', { sec: 'sec-sheets' }), T('6.7', 'Face layout', { sec: 'sec-face' }), T('6.9', 'Gas at the wall', { sec: 'sec-wallgas' }), T('6.8', 'c* efficiency', { sec: 'sec-cstar' }),
      T('6.3', 'Stability', { grp: 'Checks', kids: [T('6.3/chug', 'Chug'), T('6.3/hf', 'High frequency')], sec: 'sec-modes' }), T('6.12', 'Boiling at the injector', { sec: 'sec-boil' }), T('6.11', 'Face plate', { sec: 'sec-fplate' }), T('6.13', 'Plate and dome stress', { sec: 'sec-plate' }), T('6.10', 'Cold flow', { kids: [T('6.10/water', 'Prediction'), T('6.10/test', 'From a test')], sec: 'sec-cda' }),
      T('6.5', 'Orifice calculator', { grp: 'Tools', sec: 'sec-orifice' })] },
    { stage: 'feed', kids: [T('7.1', 'Pressure budget', { grp: 'Fuel and oxidiser side', kids: [T('7.1/fuel', 'Fuel side', { input: ['feed.p_fuel_delivery'] }), T('7.1/ox', 'Oxidiser side', { input: ['feed.p_ox_delivery'] }), T('7.1/loss', 'Fittings and manifolds')], sec: 'sec-budget', input: ['feed.p_fuel_delivery'] }),
      T('7.2', 'Stand tanks', { kids: [T('7.2/fuel', 'Fuel tank'), T('7.2/ox', 'Oxidiser tank')], sec: 'sec-tanks' }), T('7.3', 'Lines and valves', { kids: [T('7.3/fuel', 'Fuel line'), T('7.3/ox', 'Oxidiser line')], sec: 'sec-lines' }),
      T('7.4', 'Tanks and pressurant gas', { grp: 'Sizes', sec: 'sec-gas' }), T('7.8', 'Jacket ring manifold', { kids: [T('7.8/ring', 'Ports and header size')], sec: 'sec-manifold' }),
      T('7.5', 'Burn', { grp: 'Runs', sec: 'sec-burn' }), T('7.6', 'Start and stop', { kids: [T('7.6/start', 'Start'), T('7.6/stop', 'Stop')], sec: 'sec-start' }), T('7.9', 'Test sequence', { sec: 'sec-sequence' }),
      T('7.7', 'Shut-in liquid', { grp: 'Checks', sec: 'sec-trap' }), T('7.10', 'Calibrate from a fire', { sec: 'sec-feedcal' })] },
    { stage: 'igniter', kids: [T('8.1', 'Igniter', { kids: [T('8.1/size', 'Throat and orifices'), T('8.1/spark', 'Spark'), T('8.1/time', 'Time to ready')], sec: 'sec-ign' }), T('8.2', 'Against the engine', { kids: [T('8.2/heat', 'Heat and flow'), T('8.2/late', 'Late ignition')], sec: 'sec-igeng' }), T('8.3', 'Start sequence', { sec: 'sec-igstart' })] },
    { stage: 'make', kids: [T('9.1', 'Printability', { grp: 'Channels and wall', kids: [T('9.1/over', 'Overhang'), T('9.1/walls', 'Ribs, channels and liner')], sec: 'sec-print' }), T('9.2', 'Geometry', { kids: [T('9.2/draw', 'Drawing'), T('9.2/section', 'Section at a station'), T('9.2/vol', 'Areas and volumes')], sec: 'sec-geo' }),
      T('9.4', 'Mass and volume', { kids: [T('9.4/parts', 'Mass by part'), T('9.4/jacket', 'Jacket volume'), T('9.4/purge', 'Purge and fill')], sec: 'sec-mass' }),
      T('9.13', 'Mounting', { grp: 'On the outside', sec: 'sec-mount' }), T('9.9', 'Fittings', { sec: 'sec-fittings' }), T('9.10', 'Fuel outlet', { sec: 'sec-collector' }), T('9.11', 'Body features', { sec: 'sec-body' }), T('9.14', 'Isogrid', { sec: 'sec-iso' }), T('9.15', 'Engraving', { sec: 'sec-engrave' }),
      T('9.6', 'CAD parts', { grp: 'Build and files', sec: 'sec-cad-list' }), T('9.3', 'CAD export', { sec: 'sec-export' }), T('9.12', 'Pictures and video', { sec: 'sec-media' }), T('9.7', 'Check an STL', { sec: 'sec-stl' }), T('9.8', 'Read a chamber from an STL', { sec: 'sec-stlgeo' }), T('9.5', 'As-built and Freeze', { sec: 'sec-freeze' }),
      T('9.16', 'Print check', { grp: 'Before the printer', sec: 'sec-plate' })] },
    { stage: 'vehicle', kids: [T('10.1', 'Vehicle', { sec: 'sec-veh' }), T('10.2', 'Flight', { sec: 'sec-flight' }), T('10.3', 'Engine and tanks', { sec: 'sec-vehengine' }), T('10.4', 'Limits', { sec: 'sec-vehlimits' }), T('10.5', 'Highest apogee', { sec: 'sec-apogee' }), T('10.6', 'Spread', { sec: 'sec-spread' })] },
    { stage: 'extension', kids: [T('11.1', 'Extension', { sec: 'sec-extdef' }), T('11.2', 'Thrust and separation', { sec: 'sec-extperf' }), T('11.3', 'Wall temperature', { sec: 'sec-exttemp' }), T('11.4', 'Structure and joint', { sec: 'sec-extchecks' })] }
  ];

  /* Test mode (FINAL.md section 5): native pages in js/test_*.js */
  const TEST = [
    T('T0', 'As-built'), T('T1', 'Predict fire'), T('T2', 'Envelope'), T('T3', 'Test plan and red lines'),
    T('T4', 'Pre-fire sheet'), T('T5', 'Cold flow'), T('T6', 'After the fire'), T('T7', 'Calibration'), T('T8', 'Stand'), T('T9', 'Test data'), T('T10', 'Live')
  ];
  const STUDIES = [
    T('ST.opt', 'Optimise', { emb: 'optimise' }), T('ST.sweep', 'Sweeps', { emb: 'sweep' }), T('ST.sens', 'What-if sensitivity', { emb: 'sens' }), T('ST.pre', 'Resize', { emb: 'st:resize' }),
    T('ST.coup', 'Couplings: Cooling limits O/F and p_c', { stage: 'combustion', sec: 'sec-window' })
  ];
  const RESULTS = [
    T('R.1', 'Charts', { emb: 'charts' }), T('R.2', 'Heatmaps and 3-D wall', { emb: 'heat' }), T('R.2b', '3-D wall', { emb: 'wall3d' }), T('R.2c', 'CFD cross-checks', { emb: 'cfd' }), T('R.4', 'Compare designs', { emb: 'compare' }),
    T('R.5', 'Report', { emb: 'report' }), T('R.5b', 'Datasheet', { emb: 'datasheet' }), T('R.6', 'Hand checks', { emb: 'hand' }), T('R.6b', 'Warnings', { emb: 'warnings' }), T('R.6c', 'Station data', { emb: 'stationdata' }), T('R.6d', 'Verification', { emb: 'verify' }), T('R.6e', 'Worked examples', { emb: 'examples' })
  ];

  const API = { holdFails, OLD, ownChecks, ownRuns, STAGES, SID, DEPS, downstream, upstream, stageOfPath, computeState, staleCause, nextStage, doNext, num: numOf, slug, bySlug, find, partsOf, DYN, TREE, TEST, STUDIES, RESULTS, RANK, WORD, worst };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.CAE_STATE = API;
})(typeof window !== 'undefined' ? window : globalThis);
