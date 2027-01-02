// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode, core. The Design / Test switch, frozen copies (saved server side with a SHA-256 hash), the Test tree, input tables with the
   locked / fixed chips, the node pages T0 to T7 (registered by test_mode.js, test_fire.js, test_plan.js, test_after.js) and the Calibration inbox in Design.
   While Test mode is open the engine holds the frozen copy (so the viewport, the tasks and the cache all work on it); the Design model is stashed and put
   back unchanged when the switch goes back to Design. Test edits are fire settings, never changes to the copy. FINAL.md section 5. */
(function (C) {
  const { q, qa, H, GL, A, ico, wk, wki, cap, SY, CHIPG } = C, ST = C.STATE;
  const TM = C.TM = { list: [], nodes: {}, specs: {}, sub: null, cal: {}, inbox: [], mods: [] };
  const clone = o => JSON.parse(JSON.stringify(o));
  const dg = (v, n) => (isNum(v) ? fmt(v, n === undefined ? dig(v) : n) : '-');
  TM.clone = clone; TM.dg = dg;

  /* ---------------- tree (a tree, no map) ---------------- */
  TM.TREE = [
    { id: 'T0', label: 'As-built', kids: [['T0.1', 'Frozen copies', 'sec-frozen'], ['T0.2', 'Measurements', 'sec-asb'], ['T0.4', 'Measurements from a file', 'sec-abfile'], ['T0.3', 'Contour import', 'sec-contour']] },
    { id: 'T1', label: 'Predict fire', kids: [['T1.1', 'Settings', 'sec-set'], ['T1.2', 'The fire', 'sec-fire'], ['T1.3', 'Limit checks', 'sec-checks'], ['T1.4', 'Hand check', 'sec-hand'], ['T1.5', 'Nozzle swap', 'sec-swap'], ['T1.6', 'Profile', 'sec-prof']] },
    { id: 'T2', label: 'Envelope', kids: [['T2.1', 'Allowed map', 'sec-map'], ['T2.2', 'Throttle', 'sec-thr']] },
    { id: 'T3', label: 'Test plan and red lines', kids: [['T3.1', 'Sequence', 'sec-seq'], ['T3.2', 'Red lines', 'sec-red'], ['T3.3', 'Sensors', 'sec-sens'], ['T3.4', 'Stand and safety', 'sec-stand']] },
    { id: 'T4', label: 'Pre-fire sheet', kids: [] },
    { id: 'T5', label: 'Cold flow', kids: [['T5.1', 'Predicted flow', 'sec-cfp'], ['T5.2', 'Measured', 'sec-cfm']] },
    { id: 'T6', label: 'After the fire', kids: [['T6.1', 'File', 'sec-file'], ['T6.2', 'Verdict', 'sec-verdict'], ['T6.3', 'Traces', 'sec-traces']] },
    { id: 'T7', label: 'Calibration', kids: [['T7.1', 'Inferred items', 'sec-items'], ['T7.2', 'Before and after', 'sec-ba']] },
    { id: 'T8', label: 'Stand', kids: [['T8.1', 'Limits', 'sec-stlim'], ['T8.2', 'Expected readings', 'sec-stread'], ['T8.3', 'Water in the jacket', 'sec-stwater'], ['T8.4', 'Safe distances', 'sec-sthaz']] },
    { id: 'T9', label: 'Test data', kids: [['T9.1', 'File and channel map', 'sec-tdfile'], ['T9.2', 'Traces', 'sec-tdtrace'], ['T9.4', 'Prediction over the record', 'sec-tdover'], ['T9.3', 'Results', 'sec-tdres']] },
    { id: 'T10', label: 'Live', kids: [['T10.1', 'File to follow', 'sec-lvfile'], ['T10.2', 'Now', 'sec-lvnow'], ['T10.3', 'Last 15 s', 'sec-lvtr'], ['T10.4', 'Deviations', 'sec-lvev']] }
  ];
  const ICON = { T0: 'part', T1: 'flame', T2: 'xy', T3: 'list', T4: 'print', T5: 'drop', T6: 'chart', T7: 'check', T8: 'load', T9: 'chart', T10: 'chart' };
  const taskOf = id => { const t = A.tk[id]; return t && t.d ? t.d : null; };
  TM.taskOf = taskOf;
  const nodeStatus = id => {
    if (!A.frozen) return id === 'T0' ? 'idle' : null;
    const hasAb = A.frozen.as_built && Object.keys(A.frozen.as_built).length;
    switch (id) {
      case 'T0': return hasAb ? 'pass' : 'idle';
      case 'T1': { const d = taskOf('t1fire'); return !d ? 'idle' : d.status === 'ok' ? 'pass' : d.status === 'caution' || d.status === 'unvalidated' || d.status === 'not checked' ? 'warn' : 'fail'; }
      case 'T2': { const d = taskOf('t2env'); return d ? 'pass' : 'idle'; }
      case 'T3': return taskOf('t3plan') ? 'pass' : 'idle';
      case 'T4': return TM.sheetStale && TM.sheetStale() ? 'stale' : 'idle';
      case 'T5': return taskOf('t5cold') ? 'pass' : 'idle';
      case 'T6': { const d = taskOf('t6after'); if (!d) return 'idle'; return TM.verdict(d).ok ? 'pass' : 'warn'; }
      case 'T9': { const d = taskOf('t9read'); return !d ? 'idle' : !d.window ? 'need' : d.flags.some(f => /^not checked/i.test(f)) ? 'warn' : 'pass'; }
      case 'T7': return taskOf('t6after') ? (Object.values(TM.cal).some(c => c.status === 'accepted') ? 'pass' : 'idle') : 'idle';
    }
    return null;
  };
  const ROW = (id, label, ico_, d, sel, st, extra) => '<div class="n' + (sel ? ' sel' : '') + '" data-id="' + id + '" style="padding-left:' + (4 + d * 14) + 'px"><span class="ex ' + (extra === 'open' ? '' : extra === 'closed' ? 'p' : 'no') + '"></span><span class="ni">' + ico(ico_) + '</span><span class="nt" title="' + H(String(label).replace(/<[^>]*>/g, '')) + '">' + label + '</span>' + (st ? '<span class="ns" title="' + ST.WORD[st] + '">' + GL[st] + '</span>' : '') + '</div>';
  const renderTree0 = C.renderTree;
  C.renderTree = () => {
    if (A.mode !== 'test' || A.tab !== 'model') { renderTree0(); return; }
    qa('.tabs button').forEach(b => b.classList.toggle('on', b.id === 'tabModel'));
    qa('.tabs button').forEach(b => { const off = b.id !== 'tabModel'; b.disabled = off; b.title = off ? 'Studies and Results are in Design mode' : ''; });
    q('#ltb').innerHTML = '<button class="ib" title="Collapse all" id="collapseAll">' + ico('fit') + '</button><span class="md">' + H((A.frozen && A.frozen.name) || 'no frozen copy') + (A.frozen ? '  (frozen copy)' : '') + '</span>';
    let h = ROW('troot', (A.frozen ? H(A.frozen.name) + ' (frozen)' : 'no frozen copy yet'), 'bc', 0, false, null, 'open');
    TM.TREE.forEach(n => { const cur = A.node === n.id; h += ROW(n.id, n.id + '  ' + n.label, ICON[n.id], 1, cur && (!TM.sub || TM.sub === n.id), nodeStatus(n.id), n.kids.length ? (cur ? 'open' : 'closed') : ''); if (cur) n.kids.forEach(k => { h += ROW(k[0], k[0] + '  ' + k[1], 'xy', 2, TM.sub === k[0], null, ''); }); });
    q('#tree').innerHTML = h;
    q('#collapseAll').onclick = () => { };
  };
  const sel0 = C.selectNode;
  C.selectNode = id => { if (A.mode === 'test' && A.tab === 'model') TM.select(id); else sel0(id); };
  TM.select = id => {
    id = String(id); const top = id.split('.')[0], n = TM.TREE.find(x => x.id === top); if (!n) return;
    const same = A.node === top; A.node = top; TM.sub = id === top ? null : id;
    if (!same) { window.scrollTo(0, 0); C.renderContent(); C.pageRefresh(true); } else C.drawView();
    C.renderCtx(); C.renderTree();
    const k = n.kids.find(x => x[0] === id); if (k) setTimeout(() => { const el = q('#' + k[2]); if (el) C.scrollToEl(el); }, 40);
  };

  /* ---------------- input tables: row specs ---------------- */
  /* row: id, lab (html), wk, kind (unit kind), scale + unit (own unit), get(), set(si|null), opt (blank allowed), ph, dp, sel [[value,label]], text (read-only value html),
     chip ('fixed' default, 'locked', 'solve', 'limit', 'need'), after() */
  const CHIPS = { locked: [CHIPG.locked, 'Locked'], fixed: [CHIPG.fixed, 'Fixed'], solve: [CHIPG.solve, 'Solve'], limit: [CHIPG.limit, 'Limit'], need: [CHIPG.need, 'Needs input'], range: [CHIPG.range, 'Range'] };
  const shownV = r => { const v = r.get ? r.get() : null; if (v == null || (typeof v === 'number' && !isFinite(v))) return ''; if (typeof v !== 'number') return String(v); const k = r.kind; return sig(k && !r.scale ? KIND[k].to(v) : C.uv(r.scale ? v * r.scale : v, r.unit), r.dp || 5); };
  const unitOf = r => (r.kind ? ku(r.kind) + (r.basis ? '(' + r.basis + ')' : '') : (r.text != null ? r.unit || '' : C.uu(r.unit || '')));      /* a read-only value is converted with its unit by js/imperial.js */
  TM.row = r => {
    TM.specs[r.id] = r; const chip = CHIPS[r.chip || 'fixed'], st = r.chip || 'fixed', lab = r.wk ? wk(r.wk, r.lab) : r.lab; let cell;
    if (r.text != null) cell = '<b>' + r.text + '</b><u>' + H(unitOf(r)) + '</u>';
    else if (r.sel) { const cur = r.get(); cell = '<select data-tm="' + r.id + '">' + r.sel.map(c => '<option value="' + H(c[0]) + '"' + (String(c[0]) === String(cur) ? ' selected' : '') + '>' + H(c[1]) + '</option>').join('') + '</select><u>' + H(unitOf(r)) + '</u>'; }
    else cell = '<input data-tm="' + r.id + '" inputmode="decimal" autocomplete="off" aria-label="' + H(String(r.lab).replace(/<[^>]+>/g, '')) + '" ' + (r.ph ? 'placeholder="' + H(r.ph) + '" ' : '') + 'value="' + H(shownV(r)) + '"><u>' + H(unitOf(r)) + '</u>';
    return '<tr' + (r.rowcls ? ' class="' + r.rowcls + '"' : '') + '><td class="sy">' + lab + (r.tag ? '<span class="tm-tag">' + H(r.tag) + '</span>' : '') + '</td><td class="v">' + cell + '</td><td class="s s-' + st + (st === 'locked' ? ' tm-lk' : '') + '">' + chip[0] + '<span>' + chip[1] + '</span></td></tr>';
  };
  TM.tbl = (title, rows, wkid) => '<table class="q">' + (title ? '<tr class="gh"><th colspan="3">' + title + '</th></tr>' : '') + rows.filter(Boolean).map(TM.row).join('') + '</table>';
  const commit = el => {
    const r = TM.specs[el.dataset.tm]; if (!r) return; let v;
    if (r.sel) v = el.value; else if (r.text_in) v = el.value;
    else { const s = el.value.trim(); if (s === '') { if (r.opt) { r.set(null); el.classList.remove('bad'); r.after && r.after(); return; } el.classList.add('bad'); return; } const x = num(s); if (!isNum(x) || (r.pos !== false && x <= 0 && !r.zero)) { el.classList.add('bad'); return; } el.classList.remove('bad'); v = r.scale ? C.si(x, r.unit) / r.scale : (r.kind ? KIND[r.kind].from(x) : C.si(x, r.unit)); }
    r.set(v); r.after && r.after();
  };
  document.addEventListener('input', e => { const el = e.target; if (el.dataset && el.dataset.tm && el.tagName === 'INPUT') commit(el); });
  document.addEventListener('change', e => { const el = e.target; if (el.dataset && el.dataset.tm && el.tagName === 'SELECT') commit(el); });
  document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset && e.target.dataset.tm) e.target.blur(); });
  /* read-only table; chip is Locked unless given */
  TM.ro = (title, rows) => '<table class="q">' + (title ? '<tr class="gh"><th colspan="3">' + title + '</th></tr>' : '') + rows.filter(Boolean).map(r => [r[0], ...C.unitPair(r[1], r[2]), r[3], r[4]]).map(r => { const st = r[4] || 'locked', ch = CHIPS[st] || CHIPS.solve; return '<tr><td class="sy">' + (r[3] ? wk(r[3], r[0]) : r[0]) + '</td><td class="v"><b>' + r[1] + '</b><u>' + (r[2] || '') + '</u></td><td class="s s-' + st + (st === 'locked' ? ' tm-lk' : '') + '">' + ch[0] + '<span>' + ch[1] + '</span></td></tr>'; }).join('') + '</table>';

  /* ---------------- page pieces ---------------- */
  TM.card = (id, wkid, title, subt, body, right) => '<div class="xyt" id="' + id + '">' + cap(wkid, title, subt, right) + '<div class="cbd">' + body + '</div></div>';
  TM.page = (lcol, side) => '<div id="tmBanner">' + TM.frameHTML() + '</div><div class="xy" id="tmXY"><div class="lcol">' + lcol + '</div><div class="side" id="tmSide">' + side + '</div></div>';
  TM.frameHTML = () => {
    const f = A.frozen; if (!f) return '';
    return '<div class="banner tm-frame">' + GL.pass + '<span>Frozen copy <b>' + H(f.name) + '</b>, SHA-256 <code>' + H(String(f.hash).slice(0, 16)) + '</code>, geometry locked. Only operating conditions, fluid temperatures, delivery pressures, ambient, nozzle swap and as-built measurements change here.</span><button class="bt sm" id="tmFork" title="Make this copy a new Design version">Fork design</button></div>';
  };
  TM.err = m => '<div class="banner bad">' + GL.fail + '<span>' + H(m) + '</span></div>';
  TM.busy = t => (t && t.busy ? C.progBox(t.name, 'Calculating') : '');
  TM.taskBanner = (t, idle) => !t ? (idle ? '<div class="hint">' + idle + '</div>' : '') : t.busy ? TM.busy(t) : t.err ? TM.err(t.err) : (t.old ? '<div class="banner stl">' + GL.stale + '<span>This result is for earlier inputs.</span></div>' : '');
  TM.hw = () => (A.frozen && A.frozen.hw ? { hardware: A.frozen.hw } : {});
  TM.run = (id, name, params, label) => C.task(id, name, Object.assign({}, TM.hw(), params), { run: true, label: label || name, stage: A.stage });
  TM.get = (id, params) => { const t = A.tk[id]; if (!t) return null; const k = engine.key() + JSON.stringify(Object.assign({}, TM.hw(), params || {})); return t.key === k ? t : Object.assign({}, t, { old: true }); };
  TM.status = s => { const m = { ok: ['pass', 'Within every limit'], caution: ['warn', 'Close to a limit'], 'not checked': ['need', 'Not fully checked, see the checks'], unvalidated: ['warn', 'No limit exceeded, but a check is open'], fail: ['fail', 'Over a limit'], infeasible: ['fail', 'Cannot be solved'] }[s] || ['idle', s || '']; return m; };
  TM.dl = (name, text) => saveText(text, name);

  /* ---------------- frozen copies ---------------- */
  TM.refreshList = async () => { try { TM.list = (await api('GET', '/api/cae/frozen')).frozen; } catch (e) { TM.list = []; C.log('Frozen copies: ' + e.message, 'w'); } };
  const fmtWhen = s => (s ? String(s).slice(0, 16).replace('T', ' ') : '');
  const toFrozen = (s, cfg, states) => ({ file: s.file, name: s.name, hash: s.sha256, when: fmtWhen(s.created), cfg, states: states || {}, as_built: s.as_built || {}, hw: s.hardware || null, as_built_updated: s.as_built_updated });
  C.freeze = () => { if (TM.freezing) return TM.freezing; TM.freezing = freeze0().finally(() => { TM.freezing = null; }); return TM.freezing; };
  /* a design without a result is not one to build */
  C.freezeOff = () => { if (!engine.s.t1) return 'Calculating'; const m = C.coolFail(); if (m) return 'No cooling result: ' + m; return !C.coolNone() && !engine.ready2() ? 'Waiting for the cooling run' : ''; };
  const freeze0 = async () => {
    if (A.mode === 'test' && A.frozen) { C.log('Test mode already works on a frozen copy.', 'w'); return null; }
    if (C.freezeOff()) { C.log('Not frozen: ' + C.freezeOff() + '.', 'e'); return null; }
    let cfg; try { cfg = await engine.resolved(); } catch (e) { cfg = clone(engine.cfg); C.log('The design did not validate. The unresolved copy was frozen (' + e.message + ').', 'w'); }
    try {
      const r = await api('POST', '/api/cae/frozen', { config: cfg, states: {}, name: cfg.name || 'engine', source: (engine.s.src && engine.s.src.name) || '', as_built: {} });
      A.frozen = toFrozen(r, cfg, {}); await TM.refreshList();
      C.log((r.existing ? 'This design is already frozen: ' : 'Hardware record written for ' + cfg.name + ', ') + 'hash ' + String(r.sha256).slice(0, 12) + ', file ' + r.file + '. Test mode has a frozen copy.', 'k');
      C.pageRefresh(true); return r;
    } catch (e) { C.log('Freeze failed: ' + e.message, 'e'); return null; }
  };
  const stash = () => { A.design = { cfg: clone(engine.cfg), states: clone(engine.states), src: engine.s.src, saved: engine.s.saved, dirty: !!(engine.dirty && engine.dirty()), base: engine.base ? clone(engine.base) : null, vars: A.vars }; };
  const unstash = () => {
    const d = A.design; if (!d) return; A.design = null; A.ran = {};
    engine.load(d.cfg, d.src, d.states); A.vars = d.vars || {}; engine.s.saved = d.saved;
  };
  const loadFrozen = () => { engine.load(clone(A.frozen.cfg), { kind: 'frozen', name: A.frozen.name }); if (Object.keys(A.frozen.states || {}).length) { Object.assign(engine.states, clone(A.frozen.states)); engine.recalc(); } TM.initFire(); };
  TM.open = async file => {
    const d = await api('GET', '/api/cae/frozen/' + encodeURIComponent(file));
    if (!A.design) stash();
    A.frozen = toFrozen(d, d.config, d.states); try { localStorage.setItem('bsepCaeFrozenFile', file); } catch (e) { }
    A.tk = Object.assign({}, A.tk); Object.keys(A.tk).forEach(k => { if (/^t\d/.test(k)) delete A.tk[k]; });
    loadFrozen(); C.log('Test mode: frozen copy ' + A.frozen.name + ', hash ' + A.frozen.hash.slice(0, 12) + '.', 'k');
  };
  const redrawAll = () => { C.renderMenus(); C.renderToolbox(); C.renderHead(); C.renderContent(); C.computeState(); C.renderCtx(); C.renderTree(); C.drawView(); C.pageRefresh(true); };
  C.setMode = async m => {
    if (m === 'test') {
      if (A.mode === 'test') return;
      await TM.refreshList();
      let file = A.frozen && TM.list.some(x => x.file === A.frozen.file) ? A.frozen.file : null;
      if (!file) { let last = null; try { last = localStorage.getItem('bsepCaeFrozenFile'); } catch (e) { } file = TM.list.find(x => x.file === last) ? last : (TM.list[0] || {}).file; }
      A.mode = 'test'; A.tab = 'model'; A.emb = null; TM.sub = null;
      if (file) { try { await TM.open(file); } catch (e) { C.log('Could not open the frozen copy: ' + e.message, 'e'); A.frozen = null; } }
      else { A.frozen = null; C.log('Test mode needs a frozen copy. Use Freeze as built in 9 Make.', 'w'); }
      A.node = !A.frozen || !(A.frozen.as_built && Object.keys(A.frozen.as_built).length) ? 'T0' : 'T1';
      redrawAll(); return;
    }
    if (A.mode === 'design') return;
    if (A.frozen && A.design) { const keep = A.frozen; keep.cfg = clone(engine.cfg); }
    unstash(); A.mode = 'design'; A.tab = 'model'; A.node = A.stage; A.emb = null; TM.sub = null; C.log('Design mode.');
    redrawAll();
  };
  /* Fork design: the frozen copy becomes a new Design version */
  TM.fork = () => {
    if (!A.frozen) return; const nm = A.frozen.name.replace(/[^A-Za-z0-9._-]/g, '_') + '_fork';
    const warn = A.design && A.design.dirty ? '<div class="note" style="margin:6px 14px">The Design model has unsaved edits. Opening the fork replaces it.</div>' : '';
    C.dialog('Fork design', '<div class="name" style="padding-top:14px"><label>Name:</label><input id="fkn" value="' + H(nm) + '"></div><div class="note" style="margin:6px 14px 4px">Saves the frozen copy as a design under this name and opens it in Design mode. The frozen copy stays as it is.</div>' + warn, [['OK', 'ok', 1], ['Cancel', 'cancel']], {
      on: (k, m) => {
        if (k !== 'ok') return; const n = q('#fkn', m).value.trim(); if (!/^[A-Za-z0-9._-]{1,60}$/.test(n)) { q('#fkn', m).style.borderColor = 'var(--crit)'; return false; }
        const cfg = clone(A.frozen.cfg); cfg.name = n;
        api('PUT', '/api/designs/' + encodeURIComponent(n), { config: cfg }).then(async () => { A.design = null; A.mode = 'design'; A.tab = 'model'; A.node = A.stage; TM.sub = null; await C.openDesign('design', n); C.log('Frozen copy forked as the design ' + n + '.', 'k'); redrawAll(); }).catch(e => C.log('Fork failed: ' + e.message, 'e'));
      }
    });
  };

  /* ---------------- render ---------------- */
  const cursorFn = x => { C.updateViewCursor(); const r = q('#cursorRd'); if (r) r.textContent = x == null ? '' : 'x ' + C.mmT(x, 1); };
  const rc0 = C.renderContent;
  C.renderContent = () => {
    if (A.mode !== 'test') { rc0(); TM.afterDesign(); return; }
    C.clearCharts(); C.onCursor(cursorFn); C.renderHead(); const c = q('#content'); if (!c) return; c.scrollTop = 0; TM.specs = {};
    const n = TM.nodes[A.node] || TM.nodes.T0;
    if (!A.frozen && A.node !== 'T0') { q('#body').innerHTML = TM.blocked(); C.mountTop(); return; }
    q('#body').innerHTML = (TM.nodes[A.node] || n).html(); C.mountTop();
    if (n.after) n.after(); TM.update();
  };
  /* a page without a frozen copy: why it waits, what it will show, and the way on */
  const SHOWS = { T1: 'the flows, thrust, pressures and hot wall of one fire on the hardware as built, each against its limit', T2: 'where chamber pressure and O/F may be set, and the limit that is met first', T3: 'the planned fires, the red lines with their sources, the sensors and the limits of the stand', T4: 'one page to print for the test day', T5: 'the water flow of each circuit against its pressure drop, and the CdA from a measurement', T6: 'a measured fire against its prediction', T7: 'the values inferred from a measured fire, to accept or reject', T8: 'this fire against the limits of a stand, and the readings to expect', T9: 'the traces of a test file and the steady window', T10: 'the readings of a running test against the prediction' };
  TM.blocked = () => { const off = C.freezeOff(), n = TM.TREE.find(x => x.id === A.node); return '<div class="xy solo"><div class="lcol">' + TM.card('sec-frozen', 'frozen-copy', H(n.label) + ' waits for a frozen copy', '', '<div>Test mode works on a design that no longer changes, so that the numbers of the test day belong to the hardware that was built. This page then shows ' + SHOWS[A.node] + '.</div><div class="act"><button class="bt sm def" id="tmFreeze"' + (off ? ' disabled' : '') + '>Freeze now</button><span class="hint">' + (off ? H(off) : 'Keeps a copy of ' + H(engine.cfg.name || 'the open design') + '. The design itself stays open to changes.') + '</span></div>') + '</div></div>'; };
  TM.update = () => { if (A.mode !== 'test' || !A.frozen && A.node !== 'T0') return; const n = TM.nodes[A.node]; const bn = q('#tmBanner'); if (bn) bn.innerHTML = TM.frameHTML(); if (n && n.update) { try { n.update(); } catch (e) { console.error(e); } } };
  const rh0 = C.renderHead;
  C.renderHead = () => {
    rh0(); const pg = q('#page'); if (pg) pg.classList.toggle('tm', A.mode === 'test');
    if (A.mode === 'test') { const n = TM.TREE.find(x => x.id === A.node), t = q('#chead .ttl'); if (t && n) t.textContent = n.id + '  ' + n.label; const lg = q('#chead .cs'); if (A.frozen) q('#chead .sp').insertAdjacentHTML('beforebegin', '<span class="cs tm-lockc">' + ico('lock') + 'Geometry locked</span>'); }
  };
  const tool0 = C.tool; C.tool = a => { if (A.mode === 'test' && a === 'none') { const n = TM.nodes[A.node]; if (n && n.run) n.run(); A.tool = null; return; } tool0(a); };
  document.addEventListener('click', e => {
    if (e.target.closest('#tmFork')) TM.fork();
    const o = e.target.closest('[data-tmopen]'); if (o) TM.open(o.dataset.tmopen).then(() => { A.node = 'T0'; redrawAll(); }).catch(x => C.log(x.message, 'e'));
    if (e.target.closest('#tmFreeze')) C.freeze().then(r => { if (r && A.mode === 'test') { const id = A.node; A.mode = 'opening'; C.setMode('test').then(() => { if (id !== 'T0') TM.select(id); }); } });      /* the copy just made is opened */
  });
  /* refresh hook: main.js calls TM.update() after each result */

  /* ---------------- T0 As-built ---------------- */
  const AB = TM.ab = () => (A.frozen ? (A.frozen.as_built = A.frozen.as_built || {}) : {});
  const designVals = () => {
    const t1 = engine.s.t1, m = C.model, f = taskOf('t1fire'); if (!t1) return {};
    const xt = m ? m.xt : 0, S = m && m.S;
    return { throat_diameter: t1.geometry.d_t, wall_thickness: S ? C.interp(S.x, S.w, xt) / 1e3 : null, channel_width: (((engine.cfg.cooling || [])[0] || {}).width || {}).throat || null, channel_height: S ? C.interp(S.x, S.h, xt) / 1e3 : null,
      roughness_ra: ((engine.cfg.cooling || [])[0] || {}).ra, cda_fuel: f && f.injector ? f.injector.cda_fuel : null, cda_ox: f && f.injector ? f.injector.cda_ox : null, tank_fuel_L: 11.5, tank_ox_L: 157 };
  };
  const abRow = (k, lab, wkid, o) => Object.assign({ id: 'ab.' + k, lab, wk: wkid, get: () => (Array.isArray(AB()[k]) ? null : AB()[k]), set: v => { if (v == null) delete AB()[k]; else AB()[k] = v; delete AB()[/^cda_/.test(k) ? k + '_source' : k === 'throat_diameter' ? 'throat_source' : 'channel_source']; TM.abDirty = true; TM.abMark(); }, opt: true, ph: Array.isArray(AB()[k]) ? AB()[k].length + ' places' : 'design', dp: 5 }, o || {});
  TM.abRows = () => [
    abRow('throat_diameter', 'Throat diameter', 'discharge', { kind: 'Lmm', dp: 5 }), abRow('wall_thickness', 'Liner wall at the throat', 'liner', { kind: 'Lmm', dp: 4 }),
    abRow('channel_width', 'Channel width round the engine, throat', 'channels', { kind: 'Lmm', dp: 4 }), abRow('channel_height', 'Channel height at the throat', 'channels', { kind: 'Lmm', dp: 4 }),
    abRow('roughness_ra', 'Roughness Ra', 'liner', { kind: 'Lum', dp: 3 }),
    abRow('cda_fuel', 'Fuel injector CdA', 'injector', { scale: 1e6, unit: 'mm²', dp: 4 }), abRow('cda_ox', C.oxName() + ' injector CdA', 'injector', { scale: 1e6, unit: 'mm²', dp: 4 }),
    abRow('cda_fluid', 'CdA measured with', 'cold-flow', { sel: [['WATER', 'Water'], ['IPA', 'IPA'], ['LOX', 'LOx']], get: () => AB().cda_fluid || 'WATER', set: v => { AB().cda_fluid = v; TM.abDirty = true; TM.abMark(); }, opt: false }),
    abRow('tank_fuel_L', 'Fuel tank volume', 'stand-limits', { unit: 'L', dp: 4 }), abRow('tank_ox_L', C.oxName() + ' tank volume', 'stand-limits', { unit: 'L', dp: 4 })
  ];
  TM.abMark = () => { const b = q('#abSave'); if (b) { b.classList.add('def'); } const m = q('#abMsg'); if (m) m.textContent = 'Not recorded yet.'; };
  const devCell = (d, a, sc) => (isNum(a) && isNum(d) && d !== 0 ? (a / d - 1 >= 0 ? '+' : '') + fmt((a / d - 1) * 100, 1) + ' %' : '');
  TM.nodes.T0 = {
    html: () => {
      const side = '<div class="panelbox" id="abIn"></div>';
      if (!A.frozen) return '<div id="tmBanner"></div><div class="xy"><div class="lcol">' + TM.card('sec-frozen', 'frozen-copy', 'Frozen copies', 'none opened', '<div id="frzList"></div><div class="hint">Test mode works on a frozen copy of the design. Freeze one in 9 Make, As-built and Freeze, or here.</div><div class="act"><button class="bt sm def" id="tmFreeze">Freeze now</button></div>') + '</div><div class="side"></div></div>';
      return TM.page(TM.card('sec-frozen', 'frozen-copy', 'Frozen copies', 'saved on the server, geometry locked', '<div id="frzList"></div>') + TM.card('sec-rec', 'as-built-file', 'Hardware record', 'design against as-built', '<div id="abTbl"></div><div class="act"><button class="bt sm" id="abSave" title="Writes the record and the hardware file the predictions use">Record as built</button><span class="hint" id="abMsg"></span></div>') + TM.card('sec-abfile', 'as-built-import', 'Measurements from a file', 'an inspection table, CSV or workbook', '<div class="act"><button class="bt sm" id="abfUp">Choose an inspection table</button><input type="file" id="abfIn" accept=".csv,.txt,.tsv,.xlsx" hidden><button class="bt sm" id="abfT">Get a table to fill in</button><span class="hint" id="abfMsg"></span></div><div id="abfOut"></div>') + TM.card('sec-contour', 'contour-import', 'Contour import', 'CSV or DXF of the as-built nozzle', '<div class="act"><button class="bt sm" id="abUp">Choose a contour file</button><input type="file" id="abUpIn" accept=".csv,.dxf" hidden><span class="hint" id="abCMsg"></span></div><div id="abCh"></div><div id="abCT"></div>'), side);
    },
    /* an inspection table against the design, before it is put into the record */
    fromFile() {
      const o = q('#abfOut'), d = TM.abf; if (!o) return; if (!d) { o.innerHTML = ''; return; } const cda = k => /^cda_/.test(k), f = (k, v) => (v == null ? '-' : cda(k) ? fmt(C.uv(v * 1e6, 'mm²'), C.conv('mm²') ? 5 : 3) : kd(k === 'roughness_ra' ? 'Lum' : 'Lmm', v, k === 'roughness_ra' ? 2 : 3)), u = k => (cda(k) ? C.uu('mm²') : ku(k === 'roughness_ra' ? 'Lum' : 'Lmm'));
      o.innerHTML = '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>' + H(d.file) + '</th><th style="text-align:right">x, ' + ku('Lmm') + '</th><th style="text-align:right">Readings</th><th style="text-align:right">Mean</th><th style="text-align:right">Range</th><th style="text-align:right">Design</th><th style="text-align:right">Deviation</th></tr>' + d.rows.map(r => '<tr><td class="sy">' + H(r.label) + '</td><td class="v">' + (r.x == null ? '' : kd('Lmm', r.x, 1)) + '</td><td class="v">' + r.n + '</td><td class="v"><b>' + f(r.key, r.mean) + '</b><u>' + u(r.key) + '</u></td><td class="v">' + (r.n > 1 ? f(r.key, r.most - r.least) : '-') + '</td><td class="v">' + f(r.key, r.design) + '</td><td class="v">' + (r.deviation == null ? '-' : (r.deviation >= 0 ? '+' : '') + fmt(100 * r.deviation, 1) + ' %') + '</td></tr>').join('') + '</table></div>'
        + (d.flags.length ? '<ul class="flagl">' + d.flags.map(x => '<li>' + H(C.unitText(x)) + '</li>').join('') + '</ul>' : '') + '<div class="act"><button class="bt sm def" id="abfUse">Put these into the record</button></div>';
    },
    after() { this.fillIn(); },
    fillIn() { const b = q('#abIn'); if (!b) return; b.innerHTML = TM.tbl('As-built measurements', TM.abRows()) + '<div class="hint">Blank keeps the design value. These feed the saved hardware file the predictions use.</div>'; },
    update() {
      const L = q('#frzList'); if (L) L.innerHTML = '<div class="tm-scroll"><table class="q tm-list"><tr class="gh"><th>Design</th><th>Frozen</th><th>SHA-256</th><th></th></tr>' + (TM.list.length ? TM.list.map(s => '<tr' + (A.frozen && A.frozen.file === s.file ? ' class="tm-cur"' : '') + '><td class="sy">' + H(s.name || s.file) + (s.damaged ? ' (damaged file)' : '') + '</td><td>' + H(fmtWhen(s.created)) + '</td><td class="tm-mono">' + H(String(s.sha256 || '').slice(0, 16)) + '</td><td class="v">' + (A.frozen && A.frozen.file === s.file ? '<b>Open</b>' : s.damaged ? '' : '<button class="bt sm" data-tmopen="' + H(s.file) + '">Open</button>') + '</td></tr>').join('') : '<tr><td colspan="4" class="hint">No frozen copy yet.</td></tr>') + '</table></div>';
      if (!A.frozen) return;
      const dv = designVals(), ab = AB(), g = (k, f) => (isNum(dv[k]) ? f(dv[k]) : '-'), gv = (k, d) => (Array.isArray(ab[k]) ? d(Math.min(...ab[k].map(p => p[1]))) + ' to ' + d(Math.max(...ab[k].map(p => p[1]))) : isNum(ab[k]) ? d(ab[k]) : '');
      const mm = v => kd('Lmm', v, 3), um = v => kd('Lum', v, 2), row = (lab, k, des, asb) => '<tr><td class="sy">' + wk('after-fire', lab) + '</td><td class="v"><b>' + des + '</b></td><td class="v"><b>' + asb + '</b></td><td class="v tm-dev">' + devCell(dv[k], ab[k]) + '</td></tr>';
      const T = q('#abTbl'); if (T) T.innerHTML = '<table class="q"><tr class="gh"><th>Quantity</th><th style="text-align:right">Design</th><th style="text-align:right">As built</th><th style="text-align:right">Deviation</th></tr>'
        + row('Throat diameter, ' + ku('Lmm'), 'throat_diameter', g('throat_diameter', mm), gv('throat_diameter', mm)) + row('Liner wall, ' + ku('Lmm'), 'wall_thickness', g('wall_thickness', mm), gv('wall_thickness', mm)) + row('Channel width round the engine, ' + ku('Lmm'), 'channel_width', g('channel_width', mm), gv('channel_width', mm))
        + row('Channel height, ' + ku('Lmm'), 'channel_height', g('channel_height', mm), gv('channel_height', mm)) + row('Roughness Ra, ' + ku('Lum'), 'roughness_ra', g('roughness_ra', um), gv('roughness_ra', um))
        + row('Fuel CdA, ' + C.uu('mm²'), 'cda_fuel', g('cda_fuel', v => fmt(C.uv(v * 1e6, 'mm²'), C.conv('mm²') ? 5 : 3)), gv('cda_fuel', v => fmt(C.uv(v * 1e6, 'mm²'), C.conv('mm²') ? 5 : 3))) + row(C.oxName() + ' CdA, ' + C.uu('mm²'), 'cda_ox', g('cda_ox', v => fmt(C.uv(v * 1e6, 'mm²'), C.conv('mm²') ? 5 : 3)), gv('cda_ox', v => fmt(C.uv(v * 1e6, 'mm²'), C.conv('mm²') ? 5 : 3)))
        + row('Fuel tank, L', 'tank_fuel_L', fmt(dv.tank_fuel_L, 1), gv('tank_fuel_L', v => fmt(v, 1))) + row(C.oxName() + ' tank, L', 'tank_ox_L', fmt(dv.tank_ox_L, 0), gv('tank_ox_L', v => fmt(v, 0))) + '</table>'
        + '<div class="hint">Design CdA appears after Predict fire has run. ' + (A.frozen.hw ? 'Predictions use the saved hardware file ' + H(A.frozen.hw) + '.' : 'No hardware file saved yet: predictions use the frozen design values.') + (A.frozen.as_built_updated ? ' Recorded ' + H(fmtWhen(A.frozen.as_built_updated)) + '.' : '') + '</div>';
      this.fromFile();
      const cm = TM.ct; const ch = q('#abCh'), ct = q('#abCT');
      if (cm && ch) { ch.innerHTML = '<div id="abCchart"></div>'; ct.innerHTML = TM.ro('Read from the file', [['Throat radius', fmt(cm.r_t * 1e3, 3), 'mm', 'contour-import', 'solve'], ['Area ratio', fmt(cm.eps, 3), '', 'contour-import', 'solve'], ['Contraction', fmt(cm.contraction, 3), '', 'contour-import', 'solve'], ['L*', fmt(cm.l_star, 3), 'm', 'contour-import', 'solve']]) + '<div class="hint">' + H(cm.note || '') + '</div><div class="act"><button class="bt sm" id="abUseC">' + (TM.useContour ? 'Using this contour in the record' : 'Use this contour in the record') + '</button></div>'; C.chart(q('#abCchart'), { h: 130, series: [{ n: 'Contour', c: '--s1', x: cm.x_mm, y: cm.r_mm }], unit: 'mm', xlab: 'x, mm', dec: 1, right: 20, tipTitle: x => 'x ' + C.mmT(x, 1) }); }
    }
  };
  document.addEventListener('click', async e => {
    if (A.mode !== 'test') return;
    if (e.target.closest('#abUp')) { q('#abUpIn').click(); return; }
    if (e.target.closest('#abUseC')) { TM.useContour = !TM.useContour; TM.abDirty = true; TM.nodes.T0.update(); return; }
    if (e.target.closest('#abfUp')) { q('#abfIn').click(); return; }
    if (e.target.closest('#abfT')) { try { const r = await engine.run('asbuilt_template', {}); saveText(r.text, r.name); q('#abfMsg').textContent = r.name + ' written.'; } catch (er) { q('#abfMsg').textContent = er.message; } return; }
    if (e.target.closest('#abfUse')) { const d = TM.abf, ab = AB(); Object.entries(d.as_built).forEach(([k, v]) => { if (/_source$/.test(k)) ab[k] = v; else if (/^cda_/.test(k)) { ab[k] = v.value; ab.cda_fluid = v.fluid; ab[k + '_source'] = d.file + ', SHA-256 ' + d.sha256.slice(0, 12); } else ab[k] = v; }); TM.abDirty = true; TM.abf = null; TM.nodes.T0.fillIn(); TM.nodes.T0.update(); TM.abMark(); q('#abfMsg').textContent = 'In the record. Press Record as built to use it.'; return; }
    if (e.target.closest('#abSave')) { TM.saveAsBuilt(); return; }
  });
  document.addEventListener('change', async e => {
    if (e.target.id !== 'abUpIn' || A.mode !== 'test') return; const f = e.target.files[0], m = q('#abCMsg'); if (!f) return; e.target.value = '';
    m.textContent = 'Uploading ' + f.name + '.';
    try { const r = await fetch('/api/upload/contour?name=' + encodeURIComponent(f.name), { method: 'POST', body: f }); const j = await r.json(); if (!r.ok) throw new Error((j.error || {}).message || 'upload failed');
      m.textContent = 'Reading ' + j.name + '.'; const d = await engine.run('contour_import', { file: j.name, unit: /\.dxf$/i.test(j.name) ? 'auto' : 'mm' }); TM.ct = d; TM.ctFile = { file: j.name, unit: d.unit }; m.textContent = d.n + ' points read from ' + d.file + '.'; TM.nodes.T0.update();
    } catch (er) { m.textContent = ''; C.log('Contour: ' + er.message, 'e'); TM.ct = null; }
  });
  document.addEventListener('change', async e => {
    if (e.target.id !== 'abfIn' || A.mode !== 'test') return; const f = e.target.files[0], m = q('#abfMsg'); if (!f) return; e.target.value = ''; TM.abf = null; m.textContent = 'Reading ' + f.name + '.';
    try { const r = await fetch('/api/upload?name=' + encodeURIComponent(f.name), { method: 'POST', body: f }), j = await r.json(); if (!r.ok) throw new Error((j.error || {}).message || 'the file could not be stored'); TM.abf = await engine.run('asbuilt_import', { path: j.path }); m.textContent = TM.abf.readings + ' readings.'; } catch (er) { m.textContent = er.message; }
    TM.nodes.T0.fromFile();
  });
  TM.saveAsBuilt = async () => {
    const f = A.frozen; if (!f) return; const ab = clone(AB()), m = q('#abMsg'); if (m) m.textContent = 'Recording.';
    const hwName = (f.name + '-' + String(f.hash).slice(0, 8)).replace(/[^A-Za-z0-9._-]/g, '_').slice(0, 70);
    const sub = {}; ['throat_diameter', 'wall_thickness', 'channel_width', 'channel_height', 'roughness_ra'].forEach(k => { if (isNum(ab[k]) || Array.isArray(ab[k])) sub[k] = ab[k]; }); ['throat_source', 'channel_source'].forEach(k => { if (ab[k]) sub[k] = ab[k]; });
    ['fuel', 'ox'].forEach(s => { if (isNum(ab['cda_' + s])) { sub['cda_' + s] = ab['cda_' + s]; sub['cda_' + s + '_fluid'] = ab.cda_fluid || 'WATER'; sub['cda_' + s + '_source'] = ab['cda_' + s + '_source'] || 'entered in Test mode, T0'; } });
    sub.notes = 'Frozen copy ' + f.name + ' ' + String(f.hash).slice(0, 12);
    const p = { name: hwName, as_built: sub, overwrite: true, notes: sub.notes }; if (TM.useContour && TM.ctFile) p.contour = TM.ctFile;
    const job = C.jobStart('Record as built', A.stage, () => engine.cancel('hardware_save'), 'hardware_save');
    try {
      const d = await engine.run('hardware_save', p); C.jobEnd(job, 'Completed');
      const r = await api('PUT', '/api/cae/frozen/' + encodeURIComponent(f.file) + '/as_built', { as_built: ab, hardware: d.name });
      f.hw = d.name; f.as_built_updated = r.as_built_updated; TM.abDirty = false; Object.keys(A.tk).forEach(k => { if (/^t\d/.test(k)) delete A.tk[k]; });
      await TM.refreshList(); if (m) m.textContent = 'Recorded. ' + (d.notes || []).filter(Boolean).join(' '); const b = q('#abSave'); if (b) b.classList.remove('def');
      C.log('As-built record written. Predictions now use the hardware file ' + d.name + '.', 'k'); C.pageRefresh(true);
    } catch (er) { C.jobEnd(job, 'Aborted', er.message); if (m) m.textContent = ''; C.log('Record as built: ' + er.message, 'e'); }
  };

  /* ---------------- Design mode: Calibration inbox ---------------- */
  const CALSTAGE = { eta_cstar: 'combustion', heat_factor: 'cooling', cda_fuel: 'injector', cda_ox: 'injector' };
  const CALROW = { eta_cstar: ['combustion', 'eta'], heat_factor: ['cooling', 'sc'] };
  C.unitForms.push(() => { const n = A.mode === 'test' && TM.nodes[A.node]; if (n && n.fillIn) n.fillIn(); });
  let read = false;      /* once, and again after a change */
  TM.refreshInbox = async force => { if (read && !force) return; read = true; try { TM.inbox = (await api('GET', '/api/cae/calibration')).items; } catch (e) { TM.inbox = []; read = false; } };
  TM.afterDesign = () => {
    const c = q('#content'); if (!c || A.mode !== 'design') return;
    TM.refreshInbox().then(() => { TM.drawInbox(); TM.tagInferred(); C.renderTree(); });
  };
  const decideTxt = it => (it.status === 'accepted' ? 'Accepted' : it.status === 'rejected' ? 'Rejected' : 'Pending');
  TM.drawInbox = () => {
    const c = q('#content'); if (!c || A.mode !== 'design') return; const old = q('#calInbox'); if (old) old.remove();
    const mine = TM.inbox.filter(i => i.status === 'pending' && CALSTAGE[i.kind] === A.stage); if (!mine.length) return;
    const cur = it => (it.kind === 'eta_cstar' ? (engine.cfg.operating || {}).eta_cstar : it.kind === 'heat_factor' ? ((engine.cfg.gas_side || {}).scale == null ? 1 : engine.cfg.gas_side.scale) : null);
    const rows = mine.map(it => { const b = cur(it), after = it.kind === 'heat_factor' && isNum(b) ? b * it.value : it.value, disp = it.kind.startsWith('cda') ? fmt(it.value * 1e6, 3) + ' mm²' : fmt(after, 4);
      return '<tr data-cal="' + it.id + '"><td class="sy">' + H(it.label) + '</td><td class="v"><b>' + (isNum(b) ? fmt(b, 4) + ' to ' : '') + disp + '</b></td><td class="tm-src">' + H(it.source) + '<br><span>' + H(it.uncertainty) + (it.residual ? '; ' + H(it.residual) : '') + '</span></td><td class="v"><button class="bt sm def" data-calb="accept">Accept</button> <button class="bt sm" data-calb="reject">Reject</button></td></tr>'; }).join('');
    const d = document.createElement('div'); d.id = 'calInbox'; d.className = 'xyt tm-inbox'; d.innerHTML = cap('calibration-inbox', 'Calibration inbox', 'from Test mode. Nothing changes here until Accept') + '<div class="cbd"><table class="q"><tr class="gh"><th>Item</th><th style="text-align:right">Value</th><th>Source file, uncertainty, held-out residual</th><th></th></tr>' + rows + '</table></div>';
    q('#body').insertBefore(d, q('#body').firstChild);
  };
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-calb]'); if (!b) return; const id = +b.closest('[data-cal]').dataset.cal, it = TM.inbox.find(x => x.id === id); if (!it) return;
    try {
      if (b.dataset.calb === 'accept') {
        if (it.kind === 'eta_cstar') { engine.edit('operating.eta_cstar', +it.value.toFixed(4)); TM.infTag('operating.eta_cstar', it); }
        else if (it.kind === 'heat_factor') { const s0 = (engine.cfg.gas_side || {}).scale; engine.edit('gas_side.scale', +((s0 == null ? 1 : s0) * it.value).toFixed(4)); TM.infTag('gas_side.scale', it); }
        else C.log('CdA ' + it.label + ' recorded as a reference. The Injector stage sizes CdA from the elements, so no input changes.', 'w');
      }
      await api('POST', '/api/cae/calibration/' + it.id + '/' + b.dataset.calb); C.log('Calibration item ' + it.label + ': ' + b.dataset.calb + 'ed from ' + it.source_file + '.', 'k'); await TM.refreshInbox(true); TM.drawInbox(); C.renderTree(); TM.tagInferred();
    } catch (er) { C.log('Calibration: ' + er.message, 'e'); }
  });
  A.inferred = A.inferred || {};
  TM.infTag = (path, it) => { A.inferred[path] = { source: it.source, file: it.source_file }; };
  TM.tagInferred = () => { qa('#content table.q[data-inp] tr[data-r]').forEach(tr => { const st = A.stage, rows = C.ROWS[st] || [], r = rows.find(x => x.k === tr.dataset.r); if (!r || !r.path) return; const t = A.inferred[r.path]; const cell = tr.querySelector('td.s'); if (t && cell && !cell.querySelector('.tm-inf')) { cell.insertAdjacentHTML('beforeend', '<span class="tm-inf" title="' + H('Inferred ' + t.source + ' (' + t.file + ')') + '">inferred</span>'); } }); };
  const fi0 = C.fillInspector; C.fillInspector = s => { fi0(s); TM.tagInferred(); };
  const rt0 = C.renderTree;   // badge on the stages that hold pending inbox items (neutral)
  const rt1 = C.renderTree; C.renderTree = () => { rt1(); if (A.mode !== 'design') return; Object.keys(CALSTAGE).forEach(k => { const st = CALSTAGE[k], n = TM.inbox.filter(i => i.status === 'pending' && CALSTAGE[i.kind] === st).length, row = q('#tree .n[data-id="' + st + '"] .nt'); if (row && n && !row.querySelector('.tm-badge')) row.insertAdjacentHTML('beforeend', '<span class="tm-badge" title="Calibration inbox: ' + n + ' pending">' + n + '</span>'); }); };

  TM.initFire = () => { if (TM.fireInit) TM.fireInit(); };
})(CAE);
