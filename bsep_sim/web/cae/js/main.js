// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: start-up, the refresh pipeline (live results to state to tree, context bar and page), navigation, Run, Test mode, Freeze. */
(function (C) {
  const { q, qa, H, GL, A } = C, ST = C.STATE;
  const ST_ = C.STAGE;

  /* ---- input signatures per stage: a stage is stale when the inputs of it or of anything upstream differ from the ones its results were computed for ---- */
  const flat = (o, p, out) => { if (o !== null && typeof o === 'object') { if (Array.isArray(o) && o.every(x => x === null || typeof x !== 'object')) out[p] = JSON.stringify(o); else for (const k in o) flat(o[k], p ? p + '.' + k : k, out); } else out[p] = JSON.stringify(o); return out; };
  C.sigs = () => {
    const f = flat(engine.cfg || {}, '', {}), by = {}; ST.STAGES.forEach(s => { by[s.id] = []; });
    for (const p in f) { const s = ST.stageOfPath(p); if (s) by[s].push(p + '=' + f[p]); }
    for (const k in engine.states) { const s = ST.stageOfPath('q:' + k); by[s].push('q:' + k + '=' + JSON.stringify(engine.states[k])); }
    const out = {}; for (const s in by) out[s] = by[s].sort().join('|'); return out;
  };
  const record = ids => { const sg = C.sigs(); ids.forEach(id => { A.ran[id] = { sig: Object.assign({}, sg) }; }); };

  /* ---- state ---- */
  C.computeState = () => {
    const e = engine.s, p1 = engine.stale1(), p2 = engine.stale2();
    const pending = { combustion: p1, nozzle: p1, injector: p1, make: p1, cooling: p2 && e.t2 !== null && !!(engine.cfg.cooling || []).length, feed: p2 && e.t2 !== null };
    const running = { cooling: !!(A.tk.fe && A.tk.fe.busy && false), structure: !!(A.tk.stress && A.tk.stress.busy) };
    C.state = ST.computeState({ cfg: engine.cfg || {}, valid: e.valid, states: engine.states, t1: e.t1, t2: e.t2, stress: C.stress_(), pending, running, ran: A.ran, sig: C.sigs(), edits: A.edits, frozen: A.frozen, materials: A.materials, needs: C.needs(), own: C.ownRuns() });
    return C.state;
  };

  /* ---- page ---- */
  C.buildPage = () => {
    const pg = q('#page'); pg.innerHTML = '<div class="chead" id="chead"></div><div class="content" id="content"><div class="top one" id="top"><div class="topl"><div class="vp" id="vp"></div><div class="cvis" id="cvis" hidden></div></div><div class="inpcol" id="inpcol" hidden></div></div><div id="body"></div></div>';
    q('#vp').style.height = A.vpH + 'px';
  };
  /* the stage's input table sits beside the viewport; the page scrolls as one */
  C.mountTop = () => {
    const ic = q('#inpcol'), tp = q('#top'); if (!ic || !tp) return; const si = A.mode === 'design' && !A.emb ? q('#body #sec-inputs') : null; let ts = A.mode === 'test' ? q('#body #tmSide') : null; if (ts && !ts.children.length) { ts.remove(); ts = null; const xy0 = q('#tmXY'); if (xy0) xy0.classList.add('solo'); }
    if (si) { ic.innerHTML = ''; ic.appendChild(si); } else if (ts) { ic.innerHTML = ''; ic.appendChild(ts); const xy = q('#tmXY'); if (xy) xy.classList.add('solo'); } else if (!ic.contains(q('#sec-inputs')) || A.mode !== 'design' || A.emb) ic.innerHTML = '';
    ic.hidden = !ic.firstChild; tp.classList.toggle('one', ic.hidden); if (C.cvisis) { C.cvisis.bind(); C.cvisis.refresh(true); }
  };
  const cursorGlobal = (x, src) => {
    C.updateViewCursor(); const s = ST_[A.stage]; if (s && s.cursor && !A.emb) s.cursor();
    const r = q('#cursorRd'); if (r) r.textContent = x == null ? '' : 'x ' + C.mmT(x, 1);
  };
  C.renderContent = () => {
    const c = q('#content'), bd = q('#body'); if (!c || !bd) return; C.clearCharts(); C.onCursor(cursorGlobal); C.renderHead(); window.scrollTo(0, 0);
    { const ic = q('#inpcol'); if (ic) ic.innerHTML = ''; }      // the table of the stage before, which a stage without inputs left standing
    if (A.emb) { bd.innerHTML = C.natFull(); C.mountTop(); C.natMount(); C.natNote(); return; }
    bd.innerHTML = ST_[A.stage].html(); C.place(); ST_[A.stage].update(); C.mountTop();
  };
  /* forms with typed values are drawn once. When the unit switch has moved, each is drawn again with its values in the new units. */
  let units = JSON.stringify(U);
  C.pageRefresh = force => {
    if (units !== JSON.stringify(U)) { units = JSON.stringify(U); C.unitForms.forEach(f => { try { f(); } catch (e) { console.error(e); } }); if (A.emb && C.natMount) C.natMount(); }
    if (C._rq && !force) return; C._rq = 1; requestAnimationFrame(() => { C._rq = 0; refresh(force); });
  };
  const refresh = force => {
    if (!engine.cfg) return; if (force) C.place(); C.buildModel(); C.computeState(); { const pg = q('#page'), late = ['cooling', 'structure', 'feed'].includes(A.stage) ? engine.stale2() : engine.stale1(); if (pg) pg.classList.toggle('stalep', !!(late && engine.s.t1 && !A.emb && A.mode === 'design')); } C.renderTitle(); C.renderCtx(); C.renderTree();
    if (!A.emb && A.mode === 'design' && q('#body') && q('#body').firstChild) { try { ST_[A.stage].update(); } catch (e) { console.error(e); } }
    if (A.emb) C.natNote();
    if (A.mode === 'test' && C.TM) C.TM.update();
    clearTimeout(C._dv); C._dv = setTimeout(() => C.drawView(), force ? 0 : 90);
    if (A.cursor == null && engine.s.t2 && engine.s.t2.summary) C.setCursor(engine.s.t2.summary.T_wg_max_x_mm, 'init');
    if (A.jm) C.drawJobs();
    if (C.cvisis && A.cv) C.cvisis.refresh();
  };
  C.noteChange = () => { C.pageRefresh(true); };
  C.afterTask = id => { C.pageRefresh(); const n = A.emb && C.natPages && C.natPages[A.emb.page]; if (n && n.after) n.after(id); };      // this file loads after studies.js and results.js

  C.gotoStage = (id, sec, emb, node, tab) => {
    if (A.mode === 'test') { A.mode = 'design'; }
    A.stage = id; A.emb = emb ? { page: emb } : null; A.node = node || id; A.tab = tab || 'model'; A.collapsed = false; A.tool = null;
    C.renderMenus(); C.renderToolbar(); C.renderToolbox(); C.pageRefresh(true); C.renderContent(); C.computeState(); C.renderCtx(); C.renderTree(); C.drawView(); C.setPrompt('');
    if (sec && !(C.branchShown && C.branchShown())) setTimeout(() => { const el = q('#' + sec); if (el) C.scrollToEl(el); }, 60);
    if (id === 'structure' && !A.emb) setTimeout(() => ST_.structure.update(), 30);
  };

  /* ---- Run ---- */
  C.runStage = id => {
    const live = ['combustion', 'nozzle', 'material', 'cooling', 'injector', 'feed', 'make'];
    if (live.includes(id)) { engine.recalc(); C.log('The job "' + ST.SID[id].name + '" has been submitted for analysis.'); }
    if (id === 'structure') { delete A.tk.stress; delete A.tk['fig-stress']; delete A.tk.fe; C.log('The job "Structural wall screen" has been submitted for analysis.'); }
    if (id === 'combustion') { delete A.tk['sw-of']; C.runWindow(); }
    if (ST_[id].run) ST_[id].run();
    C.pageRefresh(true);
  };
  C.runStale = all => {
    const s = (all ? ST.STAGES.map(x => x.id) : C.state.stale).filter(id => !ST.SID[id].coming); if (!s.length) { C.log('No stale stages.'); return; }
    if (s.some(id => id !== 'structure')) { engine.recalc(); C.log('Recalculating the live stages.'); }
    if (s.includes('structure') || all) { delete A.tk.stress; delete A.tk['fig-stress']; delete A.tk.fe; C.log('The job "Structural wall screen" has been submitted for analysis.'); }
    s.forEach(id => { if (ST_[id].run) ST_[id].run(); });
    C.pageRefresh(true);
  };

  /* ---- engine events ---- */
  engine.on('tier1', () => { record(['combustion', 'nozzle', 'material', 'injector', 'make'].concat(C.coolNone && C.coolNone() ? ['feed'] : [])); C.pageRefresh(); });      /* without a jacket no cooling run follows that would record Feed */
  engine.on('tier2', () => { if (engine.s.t2stage === 'full' || engine.ready2()) { record(['cooling', 'feed']); } C.pageRefresh(); });
  engine.on('validation', () => C.pageRefresh());
  C.serverMessage = () => { const e = engine.s.serverError; return e && e.message ? String(e.message).replace(/^[A-Za-z]*(Error|Unavailable): /, '') : ''; };
  engine.on('servererror', () => { C.log('ERROR: ' + C.serverMessage() + '.', 'e'); C.pageRefresh(true); });
  engine.on('conn', () => { const c = q('#conn'); if (c) c.textContent = engine.s.conn === 'open' ? 'Connected' : 'Offline, reconnecting'; });
  engine.on('taskprog', () => { if (A.jm) C.drawJobs(); const s = engine.s.tprog; });
  engine.on('load', () => { A.edits = {}; A.cursor = null; C.pageRefresh(true); });
  engine.on('saved', () => C.pageRefresh());
  engine.on('edit', ks => {
    const humanPath = k => { const row = Object.values(C.ROWS || {}).flat().find(r => r.multi && r.multi.length > 1 && r.multi.includes(k) && r.multi.every(p => (ks || []).includes(p))); if (row) return row.lab.replace(/<[^>]+>/g, ''); const l = labelOf(k); if (l && l !== k) return l; const t = k.replace(/^(cooling|structures|injector|feed|chamber|operating)\.(\d+\.)?/, '').replace(/[._]+/g, ' ').trim(); return t ? t[0].toUpperCase() + t.slice(1) : k; };
    ks = ks || []; const touched = new Set(), labels = {};
    ks.forEach(k => { const st = ST.stageOfPath(k); if (st) { touched.add(st); labels[st] = k.startsWith('q:') ? (CORE[k.slice(2)] || {}).label || k : humanPath(k); } });
    touched.forEach(st => { A.edits[st] = { label: labels[st] }; });
    const down = new Set(); touched.forEach(st => ST.downstream(st).forEach(d => { if (A.ran[d]) down.add(d); }));
    if (touched.size) { const names = [...down].map(d => ST.SID[d].name); C.log('WARNING: ' + [...touched].map(t => ST.SID[t].name).join(', ') + ' input changed (' + [...touched].map(t => labels[t]).join(', ') + ').' + (names.length ? ' Stale: ' + names.join(', ') + '.' : ''), 'w'); }
    A.winStale = true; C.pageRefresh(true);
  });
  window.addEventListener('resize', () => { C.pageRefresh(true); });
  window.addEventListener('beforeunload', e => { if (engine.dirty && engine.dirty()) { e.preventDefault(); e.returnValue = ''; } });

  /* ---- boot ---- */
  (async () => {
    if (document.readyState === 'loading') await new Promise(r => document.addEventListener('DOMContentLoaded', r, { once: true }));      /* the scripts after this one take part in the first result */
    A.vpH = Math.max(300, +ls.get('VpH', 300) || 300); C.initLog(); C.buildPage(); C.setPrompt('');
    try { await loadSchema(); } catch (e) { q('#body').innerHTML = '<div class="banner bad">The calculation server is not reachable: ' + H(e.message) + '</div>'; return; }
    try { A.materials = (await api('GET', '/api/materials')).materials; for (const m of A.materials) CHOICE_WORDS[m.name] = m.description; } catch (e) { C.log('Materials list: ' + e.message, 'w'); }
    engine.connect();
    const h = location.hash, g = k => { const m = new RegExp('[#&]' + k + '=([^&]+)').exec(h); try { return m ? decodeURIComponent(m[1]) : undefined; } catch (e) { return undefined; } }, last = (ls.get('Last', '') || '').split(':');
    const want = g('preset') ? ['preset', g('preset')] : g('design') ? ['design', g('design')] : last.length === 2 ? last : ['preset', 'demo_3kN_40bar'];
    let known = null; try { known = { preset: (await api('GET', '/api/presets')).presets.map(x => x.name), design: (await api('GET', '/api/designs')).designs.map(x => x.name) }; } catch (e) { }
    const listed = ([k, n]) => !known || (known[k] || []).includes(n);
    if (!listed(want)) { C.log('Last model "' + want[1] + '" was not found. Opened demo_3kN_40bar.', 'w'); ls.set('Last', 'preset:demo_3kN_40bar'); }
    let ok = false, lost = ''; for (const [k, n] of [listed(want) ? want : ['preset', 'demo_3kN_40bar'], ['preset', 'demo_3kN_40bar']]) { try { await C.openDesign(k, n); ok = true; break; } catch (e) { lost = lost || 'Could not open "' + n + '". ' + e.message; } }
    if (lost) C.log(lost, 'e');
    if (!ok) { const why = known && !known.preset.length ? 'No engine files were found. The example engines are missing from this copy of BSEP-Sim: install it again, or clone the repository.' : 'No design could be opened. The message area gives the reason.'; C.log(why, 'e'); q('#body').innerHTML = '<div class="banner bad">' + H(why) + '</div>'; if (C.splashDone) C.splashDone(); return; }
    const sv = g('stage'); const sid = sv && ST.SID[sv] ? sv : 'combustion';
    if (g('mode') === 'test') { await C.freeze(); }
    C.renderMenus(); C.renderToolbar(); C.renderToolbox(); C.gotoStage(sid, null, g('emb') || null);
    if (g('view')) C.setView(g('view')); if (g('cmap')) C.setCmap(g('cmap')); if (g('nb') && [12, 24, 48, 96, 256].includes(+g('nb'))) C.setNB(+g('nb')); if (g('field')) { A.field[A.stage] = g('field'); C.renderHead(); }
    if (g('mode') === 'test') await C.setMode('test');
    window.__caeBooted = true; if (g('node')) await C.openNode(g('node')); C.pageRefresh(true);
  })();
})(CAE);
