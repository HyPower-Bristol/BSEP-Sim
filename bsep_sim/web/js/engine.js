// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* ============ the one data layer: engine ============
   Holds the design under edit (config in SI units + quantity states), talks to the live server over one WebSocket, and keeps
   every result tagged with the input version it was computed for. Nothing here is saved demo data. */
const CORE = {
  thrust: { label: 'Sea-level thrust (ideal, what the throat is sized for)', kind: 'F', path: 'chamber.thrust' }, d_t: { label: 'Throat diameter', kind: 'Lmm', path: 'chamber.r_t' },
  pc: { label: 'Chamber pressure', kind: 'P', path: 'operating.pc' }, of: { label: 'Mixture ratio (O/F)', kind: '', path: 'operating.of' },
  mdot: { label: 'Total propellant flow', kind: 'M', path: null }, eps: { label: 'Nozzle area ratio', kind: '', path: 'chamber.eps' },
  pe: { label: 'Nozzle exit pressure', kind: 'P', path: null }
};
const SIZE_FAM = ['thrust', 'd_t', 'mdot'], EPS_FAM = ['eps', 'pe'];       // which chips share a degree of freedom
const engine = (() => {
  const L = { page: () => undefined, setPage() { } }, E = {
    cfg: null, states: {}, src: null, saved: null, v: 0, conn: 'connecting', t1: null, t2: null, hand: null, losses: null, v1: -1, v2: -1, vh: -1, vl: -1, t2stage: '',
    valid: { ok: true, errors: [], v: -1 }, serverError: null, stage: '', frac: 0, undo: [], redo: [], tasks: {}, tprog: {}, lastEdit: { path: null, at: 0 }, sentAt: {}, lat: {}
  };
  let ws = null, retry = 0;
  const emit = (e, d) => (L[e] || []).forEach(f => { try { f(d) } catch (x) { console.error(e, x) } });
  const key = () => JSON.stringify([E.cfg && Object.assign({}, E.cfg, { look: undefined }), E.states]);      // the look changes no result
  const whole = () => JSON.stringify([E.cfg, E.states, L.modes ? Object.entries(L.modes()).filter(([, v]) => !v.auto) : 0]);
  /* the Range, Limit, Target and Solve of the inputs travel in the design file as `modes`. They are taken out when it is opened, so no calculation is asked again for them.
     at: the core values they belong to. A file whose values were changed by hand keeps those, and not the solved set of before */
  const coreAt = c => { const o = c.operating || {}, h = c.chamber || {}, at = {}; for (const [k, v] of Object.entries({ pc: o.pc, of: o.of, eps: h.eps, thrust: h.thrust, r_t: h.r_t })) if (isNum(v)) at[k] = v; return at };
  const withModes = cfg => { const inputs = L.modes ? L.modes() : {}, c = clone(cfg); delete c.modes; if (Object.keys(inputs).length || Object.keys(E.states).length) c.modes = { inputs: clone(inputs), core: clone(E.states), at: coreAt(c) }; return c };
  const takeModes = c => { const m = c.modes || {}; delete c.modes; const now = coreAt(c), at = m.at || {}, same = Object.keys(at).every(k => now[k] == null || Math.abs(now[k] - at[k]) <= 1e-6 * Math.abs(at[k])); const tidy = d => Object.fromEntries(Object.entries(d || {}).map(([k, v]) => [k, Object.fromEntries(Object.entries(v).filter(([, x]) => x != null))])); return { inputs: tidy(m.inputs), core: same ? tidy(m.core) : {} } };
  /* a design with a channel_fault block would run the multi-minute what-if inside every tier-2 march; live recalculations and tasks go without it (only the cae_fault task runs it, from its own parameters) */
  const noFault = c => { c = JSON.parse(JSON.stringify(c)); delete c.channel_fault; return c };
  const normalise = c => { c = clone(c); if (c.cooling && !Array.isArray(c.cooling)) c.cooling = [c.cooling]; return c };
  function connect() {
    ws = new WebSocket('ws://' + location.host + '/ws');
    ws.onopen = () => { E.conn = 'open'; retry = 0; emit('conn'); if (E.cfg) send({ config: clone(E.cfg), states: clone(E.states) }) };
    ws.onclose = () => { E.conn = 'offline'; emit('conn'); for (const n in E.tasks) { E.tasks[n].reject(new Error('The server connection closed.')); delete E.tasks[n] } setTimeout(connect, Math.min(5000, 600 * ++retry)) };
    ws.onerror = () => { };
    ws.onmessage = ev => handle(JSON.parse(ev.data));
  }
  function send(msg) {
    E.v++; E.sentAt[E.v] = performance.now(); E.serverError = null;
    const m = Object.assign({ type: 'patch', v: E.v, options: { preview: true, hand_checks: true } }, msg);
    if (m.config && m.config.channel_fault) m.config = noFault(m.config);
    if (ws && ws.readyState === 1) ws.send(JSON.stringify(m));
    emit('change');
  }
  /* with quantity states the server works some core values out; the design held here takes them, so tables, sweeps and saves agree */
  function takeSolved(t1) {
    const v = t1.quantities && t1.quantities.values; if (!v || !Object.keys(E.states).length) return;
    const set = (p, x) => { const was = getPath(E.cfg, p); if (isNum(x) && !(isNum(was) && Math.abs(x - was) <= 1e-9 * Math.abs(x))) setPath(E.cfg, p, x) };      // a last digit is no edit
    set('operating.pc', v.pc); set('operating.of', v.of); set('chamber.eps', v.eps);
    if (E.cfg.chamber.r_t != null) set('chamber.r_t', v.d_t / 2); else set('chamber.thrust', v.thrust)
  }
  function handle(m) {
    if (m.type === 'hello') { E.hello = m; return emit('hello') }
    if (m.type === 'pong') return;
    if (m.type === 'job') return emit('job', m.job);
    if (m.type === 'task') { const p = E.tasks[m.task]; if (p) { delete E.tasks[m.task]; delete E.tprog[m.task]; p.resolve(m.data) } return }
    if (m.type === 'progress' && m.tier === 3) { E.tprog[m.task] = { frac: m.frac, msg: m.msg }; return emit('taskprog', m.task) }
    if (m.type === 'error' && /^task:/.test(m.where || '')) { const n = m.where.slice(5), p = E.tasks[n]; if (p) { delete E.tasks[n]; delete E.tprog[n]; const er = new Error(m.error.message); er.body = m.error; p.reject(er) } return }
    if (m.type === 'cancelled') return;
    if (m.v !== E.v) return;                                  // answers to older inputs are never shown
    const dt = performance.now() - (E.sentAt[m.v] || performance.now());
    if (m.type === 'validation') { E.valid = { ok: false, errors: m.errors || [], code: m.code, fields: m.fields, v: m.v }; emit('validation') }
    else if (m.type === 'tier1') { takeSolved(m.data); E.t1 = m.data; E.v1 = m.v; E.valid = { ok: true, errors: [], v: m.v }; E.lat.t1 = dt; if (!E.t1.circuits.length) { E.t2 = null; E.v2 = m.v; E.hand = null } emit('validation'); emit('tier1') }
    else if (m.type === 'progress') { E.stage = m.stage; E.frac = m.frac; emit('progress') }
    else if (m.type === 'tier2') { E.t2 = m.data; E.v2 = m.stage === 'full' ? m.v : -2; E.t2stage = m.stage; E.lat.t2 = dt; if (m.stage === 'full') E.frac = 1; emit('tier2') }
    else if (m.type === 'hand') { E.hand = m.data; E.vh = m.v; emit('hand') }
    else if (m.type === 'losses') { E.losses = m.data; E.vl = m.v; emit('losses') }
    else if (m.type === 'error') { E.serverError = m.error; E.errWhere = m.where; if (m.where === 'tier2') { E.t2 = E.hand = E.losses = null; E.v2 = -1 } emit('servererror') }      // the cooling result of the design before belongs to nothing on the screen
    else if (m.type === 'stale') return;
  }
  const pushUndo = (path, chips) => { const now = Date.now(); if (E.lastEdit.path !== path || now - E.lastEdit.at > 1500) { E.undo.push(JSON.stringify({ cfg: E.cfg, states: E.states, chips, page: L.page() })); if (E.undo.length > 100) E.undo.shift(); E.redo = [] } E.lastEdit = { path, at: now } };
  const cur = k => { const p = E.t1 && E.t1.perf, g = E.t1 && E.t1.geometry; if (!p) return null; return { thrust: p.thrust, d_t: g.d_t, mdot: p.mdot, pc: p.pc, of: p.of, eps: p.eps, pe: p.pe }[k] };
  const pageBack = s => { if (s.page !== undefined) L.setPage(s.page) };
  const swapModes = v => { const now = clone(L.modes()); L.setModes(v); return now };
  const api_ = {
    on(e, f) { (L[e] = L[e] || []).push(f) }, get s() { return E }, key, connect, cur, emit,
    get cfg() { return E.cfg }, get states() { return E.states }, get base() { return E.base },
    noFault, holdModes(get, set) { L.modes = get; L.setModes = set }, holdPage(get, set) { L.page = get; L.setPage = set },      // holdPage: an input that the page keeps beside the design, undone with it
    file() { return { config: withModes(E.cfg), states: clone(E.states) } }, body() { return { config: clone(E.cfg), states: clone(E.states) } },
    dirty() { return E.saved !== null && whole() !== E.saved },
    stale1() { return E.v1 !== E.v }, stale2() { return E.v2 !== E.v }, blocked() { return !E.valid.ok && E.valid.v === E.v },
    ready2() { return E.v2 === E.v && !!E.t2 },
    get(path) { return getPath(E.cfg, path) },
    load(cfg, src, states) { E.cfg = normalise(cfg); const m = takeModes(E.cfg); if (L.setModes) L.setModes(m.inputs); if ((E.cfg.cooling || []).length && !E.cfg.liner) { E.cfg.liner = 'IN718'; log('info', 'The design names no liner. It is worked with IN718, and its limit is the one shown.') } E.states = clone(states || m.core); E.src = src || { kind: 'new' }; E.undo = []; E.redo = []; E.t1 = E.t2 = E.hand = E.losses = null; E.v1 = E.v2 = E.vh = E.vl = -1; E.saved = whole(); E.base = clone(E.cfg); send({ config: clone(E.cfg), states: clone(E.states) }); emit('load') },
    edit(changes, val, noUndo) {                                    // edit('a.b', 1) or edit({'a.b': 1, ...})
      const ch = typeof changes === 'string' ? { [changes]: val } : Object.assign({}, changes);
      if (isNum(getPath(E.cfg, 'chamber.lambda_div')) && !('chamber.lambda_div' in ch) && !('chamber' in ch) && Object.keys(ch).some(p => /^chamber\.(eps|l_frac|theta_[ne]_deg|r2_over_rt|divergent|alpha_deg)$/.test(p) && ch[p] !== getPath(E.cfg, p))) { ch['chamber.lambda_div'] = null; log('info', 'The stored nozzle shape loss was for the earlier bell, so it was dropped. The chart value is used where the chart reaches this bell. Otherwise Isp has no shape loss and says so.') }
      /* a change of propellant takes its temperature and the circuit it cools with it. The design file may leave the propellants out: LOx and IPA */
      { const o = E.cfg.operating || {}, f0 = o.fuel || 'IPA', x0 = o.oxidizer || 'LOX', f1 = ch['operating.fuel'] || f0, x1 = ch['operating.oxidizer'] || x0, cold = f => (f === 'METHANE' ? 111 : 293.15), say = [];
        if (f1 !== f0 && !('operating.fuel_T' in ch)) ch['operating.fuel_T'] = cold(f1);
        if (x1 !== x0 && !('operating.ox_T' in ch)) { ch['operating.ox_T'] = x1 === 'N2O' ? 288.15 : null; if (x1 === 'N2O') say.push('N2O is taken at 288 K') }
        if (f1 !== f0 || x1 !== x0) (E.cfg.cooling || []).forEach((k, i) => { const p = 'cooling.' + i + '.'; if (k.coolant && k.coolant !== 'WATER' && k.coolant !== f1 && k.coolant !== x1 && !(p + 'coolant' in ch)) { ch[p + 'coolant'] = f1; ch[p + 'T_in'] = cold(f1); say.push('the circuit is cooled by the new fuel') } });
        if ((f1 !== f0 || x1 !== x0) && E.cfg.injector && !('injector' in ch) && !('orifice_injector' in ch) && (x1 !== 'LOX' || !['IPA', 'ETHANOL'].includes(f1))) { const n = 4 * (E.cfg.injector.n_elements || 6); ch.injector = null; ch.orifice_injector = { n_holes_ox: n, n_holes_fuel: n, cd_ox: 0.66, cd_fuel: 0.66, cd_source: 'Dyer 2007, sharp-edged holes' }; say.push(n + ' plain holes a side take the place of the swirl elements, which the model holds for LOx with IPA or ethanol') }
        /* a coolant brings its own inlet temperature, supply and heat transfer formula: water has its own supply, Dittus-Boelter reads oxygen far too cold, and Spencer-Rousar is for oxygen only */
        (E.cfg.cooling || []).forEach((k, i) => { const p = 'cooling.' + i + '.', c = ch[p + 'coolant']; if (!c || c === k.coolant) return; const set = (f, v) => { if (!(p + f in ch) && (k[f] == null ? null : k[f]) !== v) ch[p + f] = v; }, t2 = E.t2 && E.t2.circuits && E.t2.circuits[i] || {};
          if (c === 'LOX') { set('T_in', ch['operating.ox_T'] || o.ox_T || 90.17); set('correlation', 'spencer_rousar'); say.push('oxygen enters the channels at ' + Math.round(ch[p + 'T_in'] || k.T_in) + ' K and uses the Spencer-Rousar formula'); }
          else { if (k.coolant === 'LOX') set('T_in', c === f1 ? ch['operating.fuel_T'] || o.fuel_T || cold(c) : 293.15); if (k.correlation === 'spencer_rousar' || k.correlation === 'liu_winterton' && ['METHANE', 'RP1'].includes(c)) set('correlation', 'dittus_boelter'); }
          if (c === 'WATER') { if (k.mdot == null && t2.mdot) set('mdot', t2.mdot); if (k.p_in == null && t2.p_in) set('p_in', t2.p_in); say.push('water has its own supply: its flow and inlet pressure start from those of the last coolant'); } else if (k.coolant === 'WATER') { set('mdot', null); set('p_in', null); } });
        if (say.length) log('info', say.join(', ').replace(/^./, c => c.toUpperCase()) + '.') }
      if ('deposit.thickness' in ch && !ch['deposit.thickness']) { delete ch['deposit.thickness']; ch.deposit = null }      // 0 or blank: no silica layer
      const ks = Object.keys(ch); if (!ks.length) return;
      if (!noUndo) pushUndo(ks.join('|'));
      for (const p of ks) setPath(E.cfg, p, clone(ch[p]));
      send({ patch: clone(ch), states: clone(E.states) }); emit('edit', ks)
    },
    display(path, val) { pushUndo(path); setPath(E.cfg, path, val); emit('look') },      // a setting of the picture only: undone and saved like any other, nothing is worked out again
    setCore(k, si) {                                                // a core quantity typed by the user
      if (!isNum(si) || si <= 0) return;
      const explicit = Object.keys(E.states).length > 0 || !CORE[k].path;
      if (explicit) return api_.setQ(k, { state: E.states[k] && E.states[k].state === 'target' ? 'target' : 'fixed', value: si });
      if (k === 'd_t') return api_.edit({ 'chamber.r_t': si / 2, 'chamber.thrust': null });
      if (k === 'thrust') return api_.edit({ 'chamber.thrust': si, 'chamber.r_t': null });
      api_.edit(CORE[k].path, si)
    },
    setQ(k, spec) {                                                 // a new state for one core quantity; states.js keeps the set square
      pushUndo('q:' + k); const o = E.cfg.operating, c = E.cfg.chamber;
      const r = BSEP_STATES.repair({ pc: o.pc, of: o.of, eps: c.eps, thrust: c.thrust, r_t: c.r_t }, E.states, cur, k, spec);
      E.states = r.states;
      for (const p in r.patch) setPath(E.cfg, p, r.patch[p]);
      send({ states: clone(E.states), patch: r.patch }); emit('edit', ['q:' + k])
    },
    clearStates() { if (!Object.keys(E.states).length) return; pushUndo('qclear'); E.states = {}; send({ states: {} }); emit('edit', ['states']) },
    /* chips: the Range, Limit and Target of the inputs, held by the page. An entry has them only where they were changed, so the undo of a value leaves them as they are */
    mark(path, chips) { pushUndo(path, chips) },
    undo() { if (!E.undo.length) return; const s = JSON.parse(E.undo.pop()); E.redo.push(JSON.stringify({ cfg: E.cfg, states: E.states, chips: s.chips && swapModes(s.chips), page: L.page() })); pageBack(s); E.cfg = s.cfg; E.states = s.states; E.lastEdit = { path: null, at: 0 }; send({ config: clone(E.cfg), states: clone(E.states) }); emit('edit', ['undo']) },
    redo() { if (!E.redo.length) return; const s = JSON.parse(E.redo.pop()); E.undo.push(JSON.stringify({ cfg: E.cfg, states: E.states, chips: s.chips && swapModes(s.chips), page: L.page() })); pageBack(s); E.cfg = s.cfg; E.states = s.states; send({ config: clone(E.cfg), states: clone(E.states) }); emit('edit', ['redo']) },
    recalc() { E.v1 = E.v2 = -1; send({ config: clone(E.cfg), states: clone(E.states) }) },
    run(name, params) {                                             // tier-3 task on the current inputs; the same task asked again cancels the older one
      if (E.tasks[name]) { E.tasks[name].reject(Object.assign(new Error('superseded'), { superseded: true })); delete E.tasks[name] }
      return new Promise((resolve, reject) => {
        if (!ws || ws.readyState !== 1) return reject(new Error('The calculation server is not connected.'));
        E.tasks[name] = { resolve, reject }; E.tprog[name] = { frac: 0, msg: 'queued' };
        ws.send(JSON.stringify({ type: 'run', v: E.v, task: name, params: params || {}, config: noFault(E.cfg), states: clone(E.states) })); emit('taskprog', name)
      })
    },
    cancel(name) { const p = E.tasks[name]; if (p) { delete E.tasks[name]; p.reject(Object.assign(new Error('cancelled'), { superseded: true })) } if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: 'cancel', task: name })); delete E.tprog[name] },
    async resolved() { const r = await api('POST', '/api/validate', api_.body()); if (!r.ok) throw new ApiError(r.errors.map(e => e.message).join('; ')); return r.config },
    async save(name, over) {                                        // over: on top of a version that this page has not seen (the server refuses it otherwise, status 409)
      const cfg = await api_.resolved(); cfg.name = name; delete cfg.modes; const s = E.src || {}, r = await api('PUT', '/api/designs/' + encodeURIComponent(name), { config: withModes(cfg), base: over ? null : s.kind === 'design' && s.name === name ? s.version : 0 }); E.cfg = normalise(cfg); E.src = { kind: 'design', name, version: r.version }; E.saved = whole(); E.base = clone(E.cfg); emit('load', { saved: true }); emit('saved'); send({ config: clone(E.cfg), states: clone(E.states) }) },
    markSaved(src) { E.src = src; E.saved = whole(); emit('saved') }
  };
  return api_;
})();
const ENG = () => engine.s;
const T1 = () => engine.s.t1, T2 = () => engine.s.t2;
/* why the server cannot run a task (its code is not in this copy), or '' */
const noTask = name => ((engine.s.hello || {}).unavailable || {})[name] || '';
const hasCooling = () => !!(engine.cfg && engine.cfg.cooling && engine.cfg.cooling.length);
const coolIdx = () => 0;
const designName = () => (engine.cfg && engine.cfg.name) || 'engine';
