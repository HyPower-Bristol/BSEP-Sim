// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: chrome. Title bar, menu bar (per-stage menus), toolbar, context bar (Module, Model, Case, Design / Test, stale counter, Next), the Model / Studies /
   Results dock, the toolbox, the content header, prompt and message area with the >>> line, Job manager, help panel (wiki). All neutral: the stage accent is set on #page only. */
(function (C) {
  const { q, qa, H, ico, GL, A, SY } = C, ST = C.STATE = window.CAE_STATE;
  const stageName = id => ST.SID[id].name;
  const ids = () => (A.mode === 'test' ? ST.TEST.map(t => t.id) : ST.STAGES.map(s => s.id));

  /* ---------------- title, menus ---------------- */
  C.renderTitle = () => {
    const d = engine.dirty && engine.dirty(), nm = (engine.cfg && engine.cfg.name) || 'engine';
    q('#title').innerHTML = '<img class="lg" src="/cae/img/bsep-mark.svg" alt=""><span>BSEP-Sim/CAE 2026 [' + H(nm) + (d ? ' *' : '') + '] [Viewport: 1]</span><span class="sp"></span><span class="tm" id="conn">' + (engine.s.conn === 'open' ? 'Connected' : 'Connecting') + '</span>';
  };
  const listDesigns = async () => { const p = await api('GET', '/api/presets'), d = await api('GET', '/api/designs'); return { presets: p.presets, designs: d.designs }; };
  C.openDesign = async (kind, name) => { const d = await api('GET', '/api/' + (kind === 'preset' ? 'presets' : 'designs') + '/' + encodeURIComponent(name)); A.ran = {}; A.stress = null; A.tk = {}; A.win = null; A.figStress = null; engine.load(d.config, { kind, name, version: d.version }); ls.set('Last', kind + ':' + name); C.log('The project "' + name + '" has been opened.'); if ((d.changes || []).length) C.log('It is a file of an older version. Changed while opening it: ' + d.changes.join('; ') + '. The file itself is unchanged until you save.', 'k'); C.pageRefresh(true); };
  /* asks before unsaved edits are dropped: opening another design empties the undo list too */
  C.keepEdits = go => {
    if (!(engine.dirty && engine.dirty())) { go(); return; }
    C.dialog('Unsaved edits', '<div class="dbody" style="padding:12px 14px">' + H((engine.cfg && engine.cfg.name) || 'The open model') + ' has edits that are not saved. Opening another model drops them, and Undo cannot bring them back.</div>',
      [['Save first', 'save', 1], ['Open without saving', 'go'], ['Cancel', 'cancel']], { w: 480, on: k => { if (k === 'go') { C.closeDialog(); go(); return false; } if (k === 'save') { C.closeDialog(); C.save(); return false; } } });
  };
  C.openDialog = async () => {
    let L; try { L = await listDesigns(); } catch (e) { C.log(e.message, 'e'); return; }
    const rows = [['preset', L.presets], ['design', L.designs]].map(([k, arr]) => arr.map(x => '<tr class="pick" data-k="' + k + '" data-n="' + H(x.name) + '"><td>' + H(C.presetLabel(x.name, k)) + '</td><td style="color:#666">' + (k === 'preset' ? 'example (read only)' : 'saved design') + '</td><td style="color:' + (x.fails ? 'var(--crit)' : '#666') + '">' + (k !== 'preset' ? '' : x.fails ? 'Fails ' + H(x.fails) : 'No check fails') + '</td></tr>').join('')).join('');
    C.dialog('Open model', '<div class="dbody" style="margin-top:10px"><table><tr><th>Name</th><th>Kind</th><th>Its own checks</th></tr>' + rows + '</table></div>', [['Cancel', 'cancel']]).addEventListener('click', e => { const r = e.target.closest('tr.pick'); if (r) { C.closeDialog(); C.keepEdits(() => C.openDesign(r.dataset.k, r.dataset.n).catch(x => C.log(x.message, 'e'))); } });
  };
  C.saveDialog = mine => {
    const src = engine.s.src || {}, nm = typeof mine === 'string' ? mine : src.kind === 'design' ? src.name : src.kind === 'new' && engine.cfg.name ? engine.cfg.name : (engine.cfg.name || 'design') + '_copy';      /* an engine made here keeps its name. An example is saved as a copy */
    let taken = [], asked = ''; api('GET', '/api/designs').then(d => { taken = (d.designs || d || []).map(x => x.name || x); }, () => { });
    C.dialog('Save model as', '<div class="name" style="padding-top:14px"><label>Name:</label><input id="svn" value="' + H(nm) + '"></div><div class="note" style="margin:6px 14px 4px">Saved under designs/. Examples are read only.</div><div class="em" id="svErr" role="alert" style="margin:0 14px 6px"></div>', [['OK', 'ok', 1], ['Cancel', 'cancel']], { on: (k, m) => { if (k !== 'ok') return; const n = q('#svn', m).value.trim(); if (!/^[A-Za-z0-9][A-Za-z0-9._ -]{0,59}$/.test(n)) { q('#svn', m).style.borderColor = 'var(--crit)'; return false; } if (taken.includes(n) && asked !== n && !(src.kind === 'design' && src.name === n)) { asked = n; q('#svErr', m).textContent = 'A saved design has this name. Press OK again to replace it, or give another name.'; return false; } saveAt(n); } });
  };
  /* saved in another tab or by hand since it was opened here: the server wrote nothing, and both designs can be kept */
  const outdated = (n, e) => C.dialog('This design was saved somewhere else', '<div class="dbody" style="padding:12px 14px">' + H(e.message) + '. Version ' + H(e.body.version) + ' of ' + H(n) + ' is not the one that you changed here.<br><br>With <b>Save mine on top</b> yours becomes the newest version. The other one stays, and <b>File</b>, <b>Versions</b> shows what differs.</div>',
    [['Save mine under another name', 'as', 1], ['Save mine on top', 'over'], ['Open the other one', 'open'], ['Cancel', 'cancel']], { w: 620, on: k => {
      if (k === 'over') saveAt(n, true); if (k === 'open') C.openDesign('design', n).catch(x => C.log(x.message, 'e')); if (k === 'as') { C.saveDialog(n + '_mine'); return false; }
    } });
  const saveAt = (n, over) => engine.save(n, over).then(() => { C.log('Model saved as ' + n, 'k'); C.syncAddress(); C.pageRefresh(); }, e => { if (e.status === 409 && e.body) outdated(n, e); else C.log(e.message, 'e'); });
  C.save = () => { const s = engine.s.src || {}; if (s.kind === 'design') return saveAt(s.name); C.saveDialog(); };
  C.undo = () => { engine.undo(); C.log('Undo'); C.noteChange(); }; C.redo = () => { engine.redo(); C.log('Redo'); C.noteChange(); };

  const sa = (t, f, k) => ({ t, f, k });
  const PROP = r => ['fuel', 'ox', 'fT', 'fp', 'fpv'].includes(r.k);
  const editItems = (stage, only) => (C.ROWS[stage] || []).map((r, i) => [r, i]).filter(([r]) => !r.head && !r.html && (!only || only(r))).map(([r, i]) => sa('Edit ' + String(r.lab).replace(/<[^>]+>/g, '') + '...', () => C.editRow(stage, i, 0)));
  const exp = (f, w, lab) => sa(lab, async () => { try { await download('/api/export/' + f, Object.assign(engine.file(), w ? { what: w } : {}), designName() + (w ? '_' + w : '') + '.' + f); C.log('Exported ' + lab, 'k'); } catch (e) { C.log(e.message, 'e'); } });
  const goSec = (id, sec) => sa(sec.label, () => C.gotoStage(id, sec.id));
  const STUDY = {
    combustion: [sa('O/F sweep', () => C.gotoStage('combustion', 'sec-sweeps')), sa('Jacket curves...', () => { C.gotoStage('combustion', 'sec-window'); C.runWindow(); }), sa('Apply best point', C.applyBest)],
    nozzle: [sa('Area-ratio sweep', () => C.gotoStage('nozzle', 'sec-sweeps')), sa('Altitude sweep', () => C.gotoStage('nozzle', 'sec-alt'))],
    cooling: [sa('What-if sensitivity', () => C.openEmbed('st:board', 'ST.sens')), sa('Cooling optimiser', () => C.openEmbed('st:board', 'ST.opt'))],
    structure: [sa('Run three-fire check', () => { C.gotoStage('structure', 'sec-fires'); }), sa('Run wall screen', () => C.runStage('structure'))],
    injector: [sa('Element count scan', () => C.gotoStage('injector', 'sec-sweeps'))], feed: [sa('Pressure budget', () => C.gotoStage('feed', 'sec-budget'))]
  };
  const MENU = (name, stage) => {
    const S = stage;
    if (['Propellants', 'Operating point', 'Expansion', 'Contour', 'Library', 'Assign', 'Coolant', 'Channels', 'Loads', 'Checks', 'Elements', 'Pressures', 'Igniter', 'Vehicle', 'Print'].includes(name)) {
      if (name === 'Checks') return [sa('Survival checks', () => C.gotoStage('structure', 'sec-checks')), sa('Three fires', () => C.gotoStage('structure', 'sec-fires'))];
      if (name === 'Library') return [sa('Liner library', () => C.gotoStage('material', 'sec-library')), sa('Assigned materials', () => C.gotoStage('material', 'sec-assign'))];
      if (name === 'Export') return [];
      const EXP = r => ['eps', 'pe', 'pam'].includes(r.k), COOLANT = r => ['cool', 'tin', 'dpj', 'lim', 'sc'].includes(r.k) || /^o_/.test(r.k);
      const only = S === 'combustion' && name === 'Propellants' ? PROP : S === 'combustion' && name === 'Operating point' ? (r => !PROP(r))
        : S === 'nozzle' && name === 'Expansion' ? EXP : S === 'nozzle' && name === 'Contour' ? (r => !EXP(r))
        : S === 'cooling' && name === 'Coolant' ? COOLANT : S === 'cooling' && name === 'Channels' ? (r => !COOLANT(r)) : null, its = editItems(S, only);
      if (S === 'cooling' && name === 'Coolant' && C.heat) C.heat.patches().forEach(o => its.push(sa('Heat-load basis: ' + o.lab, () => C.heat.apply(o.id))));
      return its.length ? its : [sa('Coming', null)];
    }
    if (name === 'Export') return [exp('csv', 'contour', 'Contour CSV'), exp('csv', 'channels', 'Channels CSV'), exp('csv', 'stations', 'Stations CSV'), exp('dxf', 'contour', 'Contour DXF'), exp('zip', '', 'Data zip'), exp('yaml', '', 'Design YAML')];
    if (name === 'Study') return STUDY[S] || [sa('Studies tab', () => C.setTab('studies'))];
    if (name === 'Fires') return [sa('Three-fire check', () => C.gotoStage('structure', 'sec-fires'))];
    return [sa('Edit...', () => C.gotoStage(S, 'sec-inputs'))];
  };
  C.renderMenus = () => {
    const st = A.mode === 'test' ? null : ST.SID[A.stage], items = ['File', 'Model', 'Viewport', 'View'].concat(st ? st.menus : ['Hardware', 'Fluids', 'Plan']).concat(['Tools', 'Plug-ins', 'Help']);
    q('#menubar').innerHTML = items.map(t => '<div class="mi' + (st && st.menus.includes(t) ? ' modm' : '') + '">' + t + '</div>').join('') + '<div style="flex:1"></div><div class="hq" id="helpq" title="Wiki">?</div>';
    q('#helpq').onclick = () => C.helpOpen('perf');
    const DEF = {
      File: () => [sa('New engine...', () => C.newEngineDialog()), sa('New from example...', C.openDialog), sa('Open...', C.openDialog, 'Ctrl+O'), sa('Save', C.save, 'Ctrl+S'), sa('Save As...', C.saveDialog), sa('Versions...', () => C.versionsDialog()), 0, sa('Save as project file...', () => C.packDialog()), sa('Open project file...', () => C.keepEdits(() => C.openProject())), 0, exp('yaml', '', 'Export design YAML'), exp('zip', '', 'Export data zip'), 0, sa('Open the earlier app', () => window.open('/old', '_blank'))],
      Model: () => [sa('Undo', C.undo, 'Ctrl+Z'), sa('Redo', C.redo, 'Ctrl+Shift+Z'), 0, sa('Recalculate all', () => { engine.recalc(); C.log('Recalculating all stages.'); }), sa('Clear quantity states', () => { engine.clearStates(); C.noteChange(); }), 0, sa('Model list...', C.openDialog)],
      Viewport: () => [sa('Section', () => C.setView('2d'), ''), sa('3-D', () => C.setView('3d')), 0, sa(A.wire ? 'Shaded' : 'Wireframe', () => { A.wire = !A.wire; C.renderToolbar(); C.drawView(); }), ...(engine.s.t1 && engine.s.t1.moc_net ? [sa(A.net === false ? 'Show characteristic net' : 'Hide characteristic net', () => { A.net = A.net === false; C.drawView(); })] : []), sa('Fit', C.fitView), 0, sa('Smaller viewport', () => C.setVpH(A.vpH - 60)), sa('Larger viewport', () => C.setVpH(A.vpH + 60))],
      View: () => [sa('Colour code: Abaqus rainbow', () => C.setCmap('rainbow')), sa('Colour code: Perceptual', () => C.setCmap('perceptual')), 0, ...[12, 24, 48, 96, 256].map(n => sa('Contour intervals: ' + (n === 256 ? 'smooth' : n), () => C.setNB(n))), 0, sa('Toggle probe cursor', () => { C.setCursor(null); })],
      Tools: () => [sa('Units: pressure bar', () => { setUnit('p', 'bar'); C.renderToolbar(); C.pageRefresh(true); }), sa('Units: pressure psi', () => { setUnit('p', 'psi'); C.renderToolbar(); C.pageRefresh(true); }), sa('Units: pressure atm', () => { setUnit('p', 'atm'); C.renderToolbar(); C.pageRefresh(true); }), sa('Units: temperature K', () => { setUnit('t', 'K'); C.renderToolbar(); C.pageRefresh(true); }), sa('Units: temperature C', () => { setUnit('t', 'C'); C.renderToolbar(); C.pageRefresh(true); }), sa('Units: length mm', () => { setUnit('l', 'mm'); C.renderToolbar(); C.pageRefresh(true); }), sa('Units: length in', () => { setUnit('l', 'in'); C.renderToolbar(); C.pageRefresh(true); }), ...[['f', 'force', 'N'], ['f', 'force', 'lbf'], ['m', 'mass flow', 'kg/s'], ['m', 'mass flow', 'lb/s']].map(([k, what, u]) => sa('Units: ' + what + ' ' + u, () => { setUnit(k, u); C.renderToolbar(); C.pageRefresh(true); })), 0, sa('Solve to a target', () => C.openEmbed('st:board', 'ST.solve')), sa('Resize', () => C.openEmbed('st:resize', 'ST.pre')), 0, sa('Jobs...', () => { if (!A.jm) C.toggleJobs(); })],
      'Plug-ins': () => [sa('Report', () => C.openEmbed('r:report', 'R.5')), sa('Datasheet', () => C.openEmbed('r:datasheet', 'R.5b'))],
      Help: () => [sa('Wiki contents', () => C.helpOpen(null)), sa('Wiki: this stage', () => C.helpOpen({ combustion: 'perf', nozzle: 'contour', material: 'liner', cooling: 'wall-temp', structure: 'stress', injector: 'injector', feed: 'feed', make: 'channels', igniter: 'igniter', vehicle: 'flight', extension: 'nozzle-ext' }[A.stage] || 'perf')), 0, sa('About BSEP-Sim/CAE', () => api('GET', '/api/health').then(d => C.log('BSEP-Sim/CAE, version ' + (d.version || 'unknown') + '. Model, Studies, Results and Test mode on one design.'), e => C.log(e.message, 'e')))]
    };
    qa('#menubar .mi').forEach(m => m.addEventListener('mousedown', () => {
      if (m.classList.contains('open')) { C.closeMenus(); return; } C.closeMenus(); m.classList.add('open'); const r = m.getBoundingClientRect(), t = m.textContent;
      const list = (DEF[t] ? DEF[t]() : MENU(t, A.stage)).map(x => x || 0); C.menuAt(r.left, r.bottom, list);
    }));
  };

  /* ---------------- toolbar ---------------- */
  C.setView = v => { A.view = v; C.renderToolbar(); C.drawView(); };
  C.setCmap = c => { A.cmap = c; C.renderHead(); C.drawView(); C.pageRefresh(); };
  C.setNB = n => { A.nb = n; C.renderHead(); C.drawView(); C.pageRefresh(); };
  C.fitView = () => { if (A.view === '3d' && C.view3d) { C.view3d.fit(); return; } A.vz = { k: 1, x: 0, y: 0 }; C.drawView(); };
  C.setVpH = h => { A.vpH = Math.max(160, Math.min(560, h)); const v = q('#vp'); if (v) v.style.height = A.vpH + 'px'; C.drawView(); ls.set('VpH', A.vpH); };
  C.renderToolbar = () => {
    const b = (n, c, t, on, dis) => '<button class="ib ' + (c || '') + (on ? ' on' : '') + '" title="' + t + '" data-act="' + t + '"' + (dis ? ' disabled' : '') + '>' + ico(n) + '</button>';
    const nj = A.jobs.filter(j => j.status === 'Running').length + (C.serverJobs ? C.serverJobs().filter(j => j.state === 'queued' || j.state === 'running').length : 0);
    q('#tb1').innerHTML = b('fnew', '', 'New') + b('fopen', '', 'Open') + b('fsave', '', 'Save') + b('print', '', 'Print') + '<span class="sep"></span>' + b('shade', '', 'Shaded', !A.wire) + b('wire', '', 'Wireframe', A.wire) + '<span class="sep"></span>' + b('pan', '', 'Pan', A.tool === 'pan') + b('rot', '', 'Rotate', A.tool === 'rot') + b('zoom', '', 'Zoom') + b('fit', '', 'Fit') + '<span class="sep"></span>' + b('cursor', '', 'Select', !A.tool || A.tool === 'sel')
      + '<label class="tl">View</label><div class="seg"><button data-view="2d" class="' + (A.view === '2d' ? 'on' : '') + '">Section</button><button data-view="3d" class="' + (A.view === '3d' ? 'on' : '') + '">3-D</button></div><span class="sep"></span>'
      + b('list', '', 'Job manager') .replace('</button>', (nj ? '<span class="bdg">' + nj + '</span>' : '') + '</button>') + b('undo', '', 'Undo') + b('redo', '', 'Redo') + '<span class="sep"></span>' + b('pal', '', 'Colour code') + '<div class="cb" id="cmapsel" style="min-width:132px">' + (A.cmap === 'rainbow' ? 'Abaqus rainbow' : 'Perceptual') + '</div><span class="sep"></span><div class="cb" id="unitsel" style="min-width:88px">Units: ' + ku('P') + ', ' + ku('T') + '</div>';
    qa('#tb1 [data-view]').forEach(x => x.onclick = () => C.setView(x.dataset.view));
    qa('#tb1 [data-act]').forEach(x => x.onclick = () => {
      const a = x.dataset.act;
      ({ New: () => C.newEngineDialog(), Open: C.openDialog, Save: C.save, Print: () => window.print(), Shaded: () => { A.wire = false; C.renderToolbar(); C.drawView(); }, Wireframe: () => { A.wire = true; C.renderToolbar(); C.drawView(); }, Pan: () => { A.tool = A.tool === 'pan' ? null : 'pan'; C.renderToolbar(); }, Rotate: () => { A.tool = A.tool === 'rot' ? null : 'rot'; C.renderToolbar(); }, Zoom: () => { if (A.view === '3d' && C.view3d) { C.view3d.zoom(1 / 1.3); return; } A.vz.k = Math.min(8, A.vz.k * 1.3); C.drawView(); }, Fit: C.fitView, Select: () => { A.tool = null; C.renderToolbar(); }, 'Job manager': C.toggleJobs, Undo: C.undo, Redo: C.redo, 'Colour code': () => C.setCmap(A.cmap === 'rainbow' ? 'perceptual' : 'rainbow') }[a] || (() => { }))();
    });
    const cs = q('#cmapsel'); cs.onclick = e => { const r = cs.getBoundingClientRect(); C.menuAt(r.left, r.bottom, [sa('Abaqus rainbow', () => C.setCmap('rainbow')), sa('Perceptual', () => C.setCmap('perceptual'))]); };
    const us = q('#unitsel'), set = (...x) => () => { ['p', 't', 'l', 'f', 'm'].forEach((k, i) => setUnit(k, x[i])); C.renderToolbar(); C.pageRefresh(true); };
    us.onclick = () => { const r = us.getBoundingClientRect(); C.menuAt(r.left, r.bottom, [sa('bar, K, mm, N, kg/s', set('bar', 'K', 'mm', 'N', 'kg/s')), sa('atm, K, mm, N, kg/s', set('atm', 'K', 'mm', 'N', 'kg/s')), sa('psi, °C, in, lbf, lb/s', set('psi', 'C', 'in', 'lbf', 'lb/s'))]); };
  };
  window.redrawAll = () => { try { C.pageRefresh(true); } catch (e) { } };     // core.js calls this after a unit change

  /* ---------------- context bar ---------------- */
  C.renderCtx = () => {
    const S = C.state, sid = A.stage, test = A.mode === 'test';
    const cur = test ? (ST.TEST.find(t => t.id === A.node) || ST.TEST[0]) : ST.SID[sid], sg = test ? { status: A.frozen ? 'pass' : 'idle', word: A.frozen ? 'Frozen' : 'Not frozen' } : S.stages[sid];
    const src = engine.s.src || {}, nm = (engine.cfg && engine.cfg.name) || '';
    const nx = test ? null : ST.nextStage(sid), n = S.count;
    /* a stage names the others that fail, so no page reads as a pass for the whole engine */
    const fails = !test && ['pass', 'warn'].includes(sg.status) ? ST.STAGES.filter(x => x.id !== sid && S.stages[x.id].base === 'fail') : [];
    const bad = test ? [] : ST.STAGES.filter(x => S.stages[x.id].base === 'fail'), toCheck = !test && (fails.length || ['fail', 'warn'].includes(sg.status));
    q('#ctx').innerHTML = '<label>Module:<span class="sel mod" id="modsel">' + H(test ? cur.id + '  ' + cur.label : cur.n + '  ' + cur.name) + '</span></label><label>Model:<span class="sel" id="modelsel" style="min-width:150px">' + H(nm) + '</span></label><label>Case:<span class="sel" id="casesel">' + H(A.cs) + '</span></label>'
      + '<div class="seg" id="modeseg"><button data-m="design" class="' + (!test ? 'on' : '') + '">Design</button><button data-m="test" class="' + (test ? 'on' : '') + '">Test</button></div>'
      + '<span class="pill" id="verdict"' + (toCheck ? ' role="button" tabindex="0" style="cursor:pointer"' : '') + ' title="' + H(((sg.reasons || []).filter(x => x.st === sg.status).map(x => x.text).join('; ')) || sg.why || '') + '">' + GL[fails.length ? 'warn' : sg.status] + '<span>' + (C.heatHead && C.heatHead(sg) ? H(C.heatHead(sg)) : sg.word + (sg.status === 'stale' && sg.cause ? ': ' + H(sg.cause.label) : sg.status === 'need' ? ': ' + H((sg.why || '').replace(/^Needs /, '')) : (sg.status === 'fail' || sg.status === 'warn') && sg.why ? ': ' + H(sg.why) : '')) + (fails.length ? '. ' + H(fails.map(x => x.name).join(', ')) + (fails.length > 1 ? ' fail' : ' fails') : '') + '</span></span><span class="sp"></span>'
      + (test ? '' : (C.coolFail() ? '<span id="nocool" style="color:var(--crit)">' + (engine.s.errWhere === 'tier2' ? 'No cooling result' : 'Not calculated') + '</span>' : n ? '<button class="bt sm" id="rerun" title="Run the stale stages" style="display:flex;align-items:center;gap:6px"><span style="width:13px;height:13px;display:flex">' + GL.stale + '</span>' + n + ' stale, run</button>' : bad.length ? '<button class="bt sm" id="gofail" title="' + H(bad.map(x => x.name + ': ' + S.stages[x.id].why).join('\n')) + '" style="color:var(--crit)">' + bad.length + (bad.length > 1 ? ' stages fail' : ' stage fails') + '</button>' : '<span style="color:#1d7a2e">All stages current</span>'))
      + (nx ? '<button class="bt sm def" id="nextbtn" style="min-width:150px">Next: ' + H(stageName(nx)) + '</button>' : '');
    /* on a narrow window the other boxes go into the » menu (responsive.js) before the verdict is cut to a few letters */
    const words = q('#verdict').lastElementChild; q('#verdict').style.minWidth = innerWidth < 1100 ? '' : Math.min(words.scrollWidth + 40, 360) + 'px';
    /* the verdict and the count of failing stages lead to the row that fails */
    const toRow = id => { if (id !== A.stage || A.emb) C.gotoStage(id); setTimeout(() => { const g = qa('#page .rfi, #page .gx').filter(e => e.offsetParent), el = g.find(e => /^Fail/.test(e.getAttribute('aria-label') || '')) || g[0]; if (el) C.scrollToEl(el.closest('tr') || el); else C.log(ST.SID[id].name + ': ' + (C.state.stages[id].why || C.state.stages[id].word), 'w'); }, 150); };
    const vd = q('#verdict'), gf = q('#gofail'); if (toCheck) { vd.onclick = () => toRow(fails.length ? fails[0].id : sid); vd.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); vd.click(); } }; } if (gf) gf.onclick = () => toRow(bad[0].id);
    q('#modsel').onclick = e => { const r = e.currentTarget.getBoundingClientRect(); C.menuAt(r.left, r.bottom, test ? ST.TEST.map(t => ({ t: t.id + '  ' + t.label, f: () => C.selectNode(t.id), cur: t.id === A.node })) : ST.STAGES.map(s => ({ t: s.n + '  ' + s.name + (s.coming ? '  (Coming)' : '') + '  [' + S.stages[s.id].word + ']', f: () => C.gotoStage(s.id), cur: s.id === sid }))); };
    q('#modelsel').onclick = () => C.openDialog();
    q('#casesel').onclick = e => { const r = e.currentTarget.getBoundingClientRect(); C.menuAt(r.left, r.bottom, C.CASES.map(c => ({ t: c + (c === 'Design point' ? '' : '  (transient pages)'), f: () => { A.cs = c; C.log('Case: ' + c); C.renderCtx(); if (c !== 'Design point') C.log('Case "' + c + '" applies to the transient pages. Other pages show Design point.', 'w'); }, cur: c === A.cs }))); };
    qa('#modeseg [data-m]').forEach(b => b.onclick = () => C.setMode(b.dataset.m));
    const rr = q('#rerun'); if (rr) rr.onclick = () => C.runStale(); const nb = q('#nextbtn'); if (nb) nb.onclick = () => C.gotoStage(nx);
  };

  /* ---------------- dock ---------------- */
  const META = {
    '1.1': () => ((engine.cfg.operating || {}).oxidizer || 'LOx') + ' / ' + ((engine.cfg.operating || {}).fuel || 'IPA'), '1.2': () => T1() ? kd('P', T1().perf.pc, 0) + ' ' + ku('P') : '', '1.3': () => T1() ? kd('T', T1().perf.tc, 0) + ' ' + ku('T') : '', '2.1': () => T1() ? 'ε ' + fmt(T1().perf.eps, 1) : '', '2.2': () => T1() ? fmt(T1().geometry.length * 1e3, 0) + ' mm' : '', '3.2': () => (engine.cfg.liner || '').replace(/_.*/, ''),
    '4.1': () => ((engine.cfg.cooling || [])[0] || {}).coolant || '', '4.3': () => { const s = T1() && T1().circuits[0] && T1().circuits[0].sections; if (!s) return ''; const lo = Math.min(...s.n_channels), hi = Math.max(...s.n_channels); return lo === hi ? String(lo) : lo + ' to ' + hi; }, '4.5': () => T2() ? kd('T', C.wallT(T2()), 0) + ' ' + ku('T') : '', '5.2': () => C.stress_() ? 'SF ' + fmt(C.stress_().summary.min_sf_yield, 2) : '', '6.1': () => String((engine.cfg.injector || {}).n_elements || ''), '7.1': () => T1() && T1().feed ? kd('P', T1().feed.fuel.delivery, 0) + ' ' + ku('P') : '', '9.1': () => T1() && T1().circuits[0] ? fmt(T1().circuits[0].printability.min_roof_deg, 0) + '°' : ''
  };
  C.stress_ = () => { const t = A.tk.stress; return t && t.d ? t.d : null; };
  const row = (o) => '<div class="n' + (o.sel ? ' sel' : '') + (o.here ? ' here' : '') + (o.dim ? ' dimm' : '') + (o.u ? ' u' : '') + (o.acc ? ' acc' : '') + '" data-id="' + o.id + '" tabindex="' + (o.sel ? 0 : -1) + '" title="' + H(String(o.t).replace(/<[^>]*>/g, '') + (o.why ? '\n' + o.why : '')) + '" style="padding-left:' + (4 + o.d * 14) + 'px' + (o.acc ? ';--rc:var(' + o.acc + ')' : '') + '"><span class="ex ' + (o.has ? (o.open ? '' : 'p') : 'no') + '" data-ex></span><span class="ni">' + ico(o.ico) + '</span><span class="nw"><span class="nt">' + o.t + '</span>' + (o.meta ? '<span class="nm">' + H(o.meta) + '</span>' : '') + '</span>' + (o.st ? '<span class="ns" title="' + H(C.STATE.WORD[o.st] + (o.why ? ': ' + o.why : '')) + '">' + GL[o.st] + '</span>' : '') + '</div>';
  /* a branch and, when it is open, its parts. pre is 'r:' under Results */
  C.branchRows = (k, s, pre, icon) => {
    const parts = ST.partsOf(k), has = parts.length > 0, inside = String(A.node || '').startsWith(pre + k.id + '/'), open = has && (A.open.has(pre + k.id) || (inside && !A.shut)), line = (x, d) => {
      const [st, why] = x.coming ? ['coming', ''] : C.branchState ? C.branchState(x.id) : [null, ''], o = C.brOf(x.id), meta = pre || st === 'idle' || (C.noResult && (C.noResult(x.id) || C.gated(x.id))) ? '' : o.key ? o.key() : META[x.id] ? META[x.id]() : '';
      return row({ id: pre + x.id, t: ST.num(x.id) + '  ' + x.label, ico: icon(x), d, has: d === 2 && has, open, sel: A.node === pre + x.id, acc: A.node === pre + x.id ? s.accent : '', dim: x.coming || st === 'idle', meta, st: st === 'idle' ? null : st, u: st === 'stale', why });
    };
    return line(k, 2) + (open ? parts.map(x => line(x, 3)).join('') : '');
  };
  C.renderTree = () => {
    const S = C.state, tree = q('#tree'); let h = '';
    qa('.tabs button').forEach(b => b.classList.toggle('on', b.id === 'tab' + A.tab[0].toUpperCase() + A.tab.slice(1)));
    qa('.tabs button').forEach(b => { const off = A.mode === 'test' && b.id !== 'tabModel'; b.disabled = off; b.title = off ? 'Studies and Results are in Design mode' : ''; });
    q('#ltb').innerHTML = '<button class="ib" title="Collapse all" id="collapseAll">' + ico('fit') + '</button><span class="md">' + H((engine.cfg || {}).name || '') + (A.mode === 'test' ? '  (frozen copy)' : '') + '</span>';
    q('#collapseAll').onclick = () => { A.open = new Set(); A.collapsed = true; C.renderTree(); };
    if (A.tab === 'model' && A.mode === 'design') {
      h += row({ id: 'root', t: H(((engine.cfg || {}).name || 'model')), ico: 'box', d: 0, has: 1, open: 1 });
      ST.TREE.forEach(g => {
        const s = ST.SID[g.stage], sg = S.stages[g.stage], open = A.open.has(g.stage) || (g.stage === A.stage && !A.collapsed), cur = g.stage === A.stage;
        const shown_ = C.stageShown ? C.stageShown(g, sg) : [sg.status, sg.why || '']; h += row({ id: g.stage, t: s.n + '  ' + s.name, ico: { combustion: 'flame', nozzle: 'sketch', material: 'mat', cooling: 'drop', structure: 'sec', injector: 'elem', feed: 'load', igniter: 'bc', make: 'part', vehicle: 'rot', extension: 'cont' }[g.stage], d: 1, has: 1, open, sel: cur && A.node === g.stage, here: cur, dim: s.optional, acc: cur && A.node === g.stage ? s.accent : '', u: sg.status === 'stale', st: shown_[0], why: shown_[0] !== sg.status ? shown_[1] : sg.status === 'stale' ? (sg.cause ? 'edit: ' + sg.cause.label : '') : (sg.status === 'fail' || sg.status === 'warn' || sg.status === 'need') ? (sg.why || '') : '' });
        if (open) g.kids.forEach(k => { if (k.grp) h += '<div class="ngrp" role="presentation">' + H(k.grp) + '</div>'; h += C.branchRows(k, s, '', x => (k.input ? 'edit' : k.emb ? 'out' : 'xy')); });
      });
    } else if (A.tab === 'model') {
      h += row({ id: 'troot', t: H(((engine.cfg || {}).name || 'model') + ' (frozen)'), ico: 'bc', d: 0, has: 1, open: 1 });
      ST.TEST.forEach(k => { h += row({ id: k.id, t: k.id + '  ' + k.label, ico: 'out', d: 1, sel: A.node === k.id, st: null }); });
    } else {
      const list = A.tab === 'studies' ? ST.STUDIES : ST.RESULTS;
      h += row({ id: 'sroot', t: A.tab === 'studies' ? 'Studies' : 'Results', ico: A.tab === 'studies' ? 'resp' : 'chart', d: 0, has: 1, open: 1 });
      if (A.tab === 'results') h += C.resultRows(row, S);
      list.forEach(k => { h += row({ id: k.id, t: k.label, ico: A.tab === 'studies' ? 'resp' : 'xy', d: 1, sel: A.node === k.id }); });
    }
    if (tree._h === h) return; tree._h = h; C.keepFocus(tree, () => { tree.innerHTML = h; }); const on = q('.n.sel', tree); if (on && A._seen !== A.node) { A._seen = A.node; const r = on.getBoundingClientRect(), t = tree.getBoundingClientRect(); if (r.top < t.top) tree.scrollTop -= t.top - r.top; else if (r.bottom > t.bottom) tree.scrollTop += r.bottom - t.bottom; }      /* the tree alone: scrollIntoView moves the page as well */
    try { localStorage.setItem('bsepCaeOpen', JSON.stringify([...A.open])); } catch (e) { /* private window */ }
  };
  try { JSON.parse(localStorage.getItem('bsepCaeOpen') || '[]').forEach(x => A.open.add(x)); } catch (e) { /* nothing stored */ }
  const nodeOf = id => { for (const g of ST.TREE) { if (g.stage === id) return { stage: g.stage }; const k = g.kids.find(x => x.id === id); if (k) return Object.assign({ stage: g.stage }, k); } { const f = ST.find(id); if (f) return Object.assign({ stage: f.stage }, f.p); } return ST.TEST.concat(ST.STUDIES, ST.RESULTS).find(x => x.id === id) || null; };
  C.nodeOf = nodeOf; const inputs_ = nd => (typeof nd.input === 'function' ? nd.input(engine.cfg) : nd.input);      /* the input can depend on the design: elements or plain holes */
  C.selectNode = id => {
    if (/^r:/.test(id)) { C.openResult(id.slice(2)); return; }
    const n = nodeOf(id); if (!n) return; A.node = id; A.collapsed = false; A.shut = false; { const r = /^r:/.test(id) ? 'r:' : '', f = ST.find(id.replace(/^r:/, '')); if (f && ST.partsOf(f.k).length) A.open.add(r + f.k.id); }
    if (A.mode === 'test' || n.stage && !ST.TREE.some(g => g.stage === id) && A.tab !== 'model' && !n.sec && n.emb) { C.openEmbed(n.emb, id); return; }
    if (n.coming) { C.gotoStage(n.stage || A.stage, null, null, id); C.log(n.label + ': model not built (Coming).', 'w'); return; }
    if (A.tab !== 'model') { if (n.emb) C.openEmbed(n.emb, id); else if (n.stage) { A.tab = 'model'; C.gotoStage(n.stage, n.sec); } return; }
    if (n.emb) { C.gotoStage(n.stage, null, n.emb, id); return; }
    C.gotoStage(n.stage, n.sec, null, id);
  };
  q('#tree').addEventListener('click', e => {
    const n = e.target.closest('.n'); if (!n) return; const id = n.dataset.id;
    if (e.target.closest('[data-ex]')) { const id = n.dataset.id.replace(/^r:/, ''); if (ST.SID[id]) { const op = A.open.has(id) || (id === A.stage && !A.collapsed); if (op) { A.open.delete(id); if (id === A.stage) A.collapsed = true; } else { A.open.add(id); A.collapsed = false; } C.renderTree(); } else { const k = n.dataset.id; if (n.querySelector('.ex.p')) { A.open.add(k); A.shut = false; } else { A.open.delete(k); A.shut = true; } C.renderTree(); } return; }
    A.shut = false; if (id === 'root' || id === 'troot' || id === 'sroot' || id === 'rroot') return;
    if (ST.SID[id] && A.mode === 'design') { C.gotoStage(id); return; } C.selectNode(id);
  });
  q('#tree').addEventListener('dblclick', e => { const n = e.target.closest('.n'); if (!n) return; const nd = nodeOf(n.dataset.id); if (nd && nd.input && A.mode === 'design') { const rows = C.ROWS[nd.stage] || [], i = rows.findIndex(r => r.path === inputs_(nd)[0] || (r.core && false)); if (i >= 0) C.editRow(nd.stage, i, 0); } });
  q('#tree').addEventListener('contextmenu', e => {
    const n = e.target.closest('.n'); if (!n) return; e.preventDefault(); const id = n.dataset.id, nd = nodeOf(id.replace(/^r:/, '')), isSt = !!ST.SID[id];
    const items = isSt ? [{ hd: stageName(id) }, { t: 'Open', f: () => C.gotoStage(id) }, { t: 'Run stage', f: () => C.runStage(id) }, 0, { t: 'Wiki', f: () => C.helpOpen({ combustion: 'perf', nozzle: 'contour', material: 'liner', cooling: 'wall-temp', structure: 'stress', injector: 'injector', feed: 'feed', make: 'channels', igniter: 'igniter', vehicle: 'flight', extension: 'nozzle-ext' }[id] || 'perf') }]
      : [{ hd: nd ? nd.label || id : id }, { t: 'Open', f: () => C.selectNode(id) }].concat(C.nodeMenu ? C.nodeMenu(id.replace(/^r:/, '')) : [], nd && nd.input ? [{ t: 'Edit...', f: () => { const rows = C.ROWS[nd.stage] || [], i = rows.findIndex(r => r.path === inputs_(nd)[0]); if (i >= 0) C.editRow(nd.stage, i, 0); } }] : []);
    C.menuAt(e.clientX, e.clientY, items, 'ctxm');
  });
  C.setTab = t => { if (A.mode === 'test' && t !== 'model') return; A.tab = t; A.node = null; C.renderTree(); if (t === 'studies') C.selectNode(ST.STUDIES[0].id); else if (t === 'results') C.openResult(A.stage); };
  q('#tabModel').onclick = () => { A.tab = 'model'; C.renderTree(); }; q('#tabStudies').onclick = () => C.setTab('studies'); q('#tabResults').onclick = () => C.setTab('results');

  /* ---------------- toolbox ---------------- */
  const TOOLS = {
    combustion: [['Thrust', 'load', 'edit:thrust'], ['Operating pressure', 'prop', 'edit:pc'], ['O/F', 'resp', 'edit:of'], 0, ['O/F sweep', 'resp', 'goto:sec-sweeps'], ['Jacket curves', 'chart', 'run:window'], ['Apply best point', 'check', 'apply'], 0, ['Run stage', 'play', 'run'], ['Query', 'info', 'query']],
    nozzle: [['Area ratio', 'sketch', 'edit:eps'], ['L*', 'dim', 'edit:ls'], ['Contour', 'cont', 'goto:sec-contour'], 0, ['Altitude sweep', 'resp', 'goto:sec-alt'], 0, ['Run stage', 'play', 'run'], ['Query', 'info', 'query']],
    material: [['Liner', 'mat', 'edit:liner'], ['Library', 'list', 'goto:sec-library'], 0, ['Run stage', 'play', 'run']],
    cooling: [['Coolant', 'drop', 'edit:cool'], ['Channels', 'sec', 'edit:n'], ['Silica layer', 'layer', 'edit:sil'], 0, ['Wall cell', 'mesh', 'goto:sec-fe'], 0, ['Run stage', 'play', 'run'], ['Query', 'info', 'query']],
    structure: [['Fires required', 'step', 'edit:fires'], ['Checks', 'check', 'goto:sec-checks'], 0, ['Three fires', 'step', 'goto:sec-fires'], ['Run stage', 'play', 'run']],
    injector: [['Elements', 'elem', 'edit:n'], ['Spray', 'out', 'goto:sec-spray']], feed: [['Delivery', 'load', 'edit:pf'], ['Budget', 'chart', 'goto:sec-budget']], igniter: [], make: [['Print direction', 'rot', 'edit:dir'], ['Printability', 'check', 'goto:sec-print'], ['Export', 'fsave', 'goto:sec-export'], ['Freeze as built', 'bc', 'freeze']], vehicle: []
  };
  C.renderToolbox = () => {
    const tl = A.mode === 'test' ? [['Run on this page', 'play', 'none']] : TOOLS[A.stage] || []; let h = '<div class="row">';
    tl.forEach(t => { if (!t) { h += '</div><div class="row">'; return; } h += '<button class="ib' + (A.tool === t[0] ? ' on' : '') + '" data-tool="' + t[2] + '" data-tip="' + t[0] + '">' + ico(t[1]) + '</button>'; }); q('#toolbox').innerHTML = h + '</div>';
    qa('#toolbox [data-tool]').forEach(b => b.onclick = () => C.tool(b.dataset.tool));
  };
  C.tool = a => {
    const [k, v] = a.split(':'); A.tool = null;
    if (k === 'edit') { const rows = C.ROWS[A.stage] || [], i = rows.findIndex(r => r.k === v || r.core === v); if (i >= 0) C.editRow(A.stage, i, 0); }
    else if (k === 'goto') { if (v.startsWith('sec-')) C.gotoStage(A.stage, v); else C.openEmbed(v); }
    else if (k === 'run') { if (v === 'window') { C.gotoStage('combustion', 'sec-window'); C.runWindow(); } else C.runStage(A.stage); }
    else if (k === 'apply') C.applyBest(); else if (k === 'freeze') C.freeze();
    else if (k === 'query') { A.tool = 'query'; C.setPrompt('Hover the viewport to query a point', true); }
    C.renderToolbox();
  };

  /* ---------------- content head ---------------- */
  C.renderHead = () => {
    const st = A.mode === 'test' ? { id: 'test', name: 'Test day, hardware frozen' } : ST.SID[A.stage], f = C.FIELDS[A.stage] || [];
    q('#page').style.setProperty('--mod', A.mode === 'test' ? 'var(--a-test)' : 'var(' + (st.accent || '--a-neutral') + ')');
    const cur = A.field[A.stage];
    q('#chead').innerHTML = '<span class="ttl">' + H(A.mode === 'test' ? st.name : st.n + '  ' + st.name) + '</span>' + (A.mode === 'test' || f.length < 2 ? '' : '<span class="cs"><span class="tag">Colour</span><div class="seg" id="fseg">' + f.map(a => '<button data-f="' + a[0] + '" class="' + (cur === a[0] ? 'on' : '') + '">' + a[1] + '</button>').join('') + '</div>' + C.wki(({ mach: 'perf', gas_t: 'perf', wall_p: 'perf', wall_t: 'wall-temp', mises: 'stress', util: 'stress', life: 'life', press: 'feed', roof: 'channels', assign: 'liner-registry', elements: 'injector' })[cur] || '') + '</span>')
      + '<span class="cs"><span class="tag">Spectrum</span><div class="seg" id="cseg"><button data-c="rainbow" class="' + (A.cmap === 'rainbow' ? 'on' : '') + '">Abaqus rainbow</button><button data-c="perceptual" class="' + (A.cmap === 'perceptual' ? 'on' : '') + '">Perceptual</button></div></span><span class="cs"><span class="tag">Bands</span><div class="seg" id="nbseg">' + [12, 24, 48, 96, 256].map(n => '<button data-n="' + n + '" class="' + (C.NB() === n ? 'on' : '') + '">' + (n === 256 ? 'Smooth' : n) + '</button>').join('') + '</div></span><span class="sp"></span><span class="cs" id="cursorRd" style="color:var(--ink3)"></span>';
    qa('#fseg [data-f]').forEach(b => b.onclick = () => C.setField(b.dataset.f)); qa('#cseg [data-c]').forEach(b => b.onclick = () => C.setCmap(b.dataset.c)); qa('#nbseg [data-n]').forEach(b => b.onclick = () => C.setNB(+b.dataset.n));
  };

  /* ---------------- prompt, messages, command line ---------------- */
  C.setPrompt = (txt, done) => {
    q('#prompt').innerHTML = '<div class="pt">' + (txt ? '<em>' + H(A.mode === 'test' ? 'Test' : stageName(A.stage)) + '</em>' + H(txt) : '') + '</div>' + (done ? '<button class="bt sm" id="pdone">Done</button><button class="bt sm" id="pcancel">Cancel</button>' : '') + '<div class="wm"><img class="lg" src="/cae/img/bsep-mark.svg" alt="">BSEP-Sim/CAE</div>';
    const d = q('#pdone'); if (d) d.onclick = q('#pcancel').onclick = () => { A.tool = null; C.setPrompt(''); C.renderToolbox(); };
  };
  C.initLog = () => {
    q('#mt').innerHTML = '<button class="ib" title="Message area">' + ico('msg') + '</button><button class="ib on" title="Command line">' + ico('term') + '</button>';
    q('#log').innerHTML = '<div class="cmd" id="cmdrow"><span>&gt;&gt;&gt;</span><input id="cmdline" spellcheck="false" autocomplete="off"></div>';
    const inp = q('#cmdline'); inp.addEventListener('keydown', e => { if (e.key === 'Enter') { const v = inp.value; inp.value = ''; if (v.trim()) { A.hist.push(v); A.hi = A.hist.length; } C.cmd(v); } else if (e.key === 'ArrowUp') { if (A.hi > 0) inp.value = A.hist[--A.hi]; e.preventDefault(); } else if (e.key === 'ArrowDown') { inp.value = A.hist[++A.hi] || ''; } });
    q('#log').addEventListener('click', () => { if (!window.getSelection().toString()) inp.focus(); });
  };
  const FIELDKEY = { mach: ['combustion', 'mach'], gas: ['combustion', 'gas_t'], wallp: ['nozzle', 'wall_p'], material: ['material', 'assign'], wall: ['cooling', 'wall_t'], mises: ['structure', 'mises'], utilisation: ['structure', 'util'], elements: ['injector', 'elements'], pressure: ['feed', 'press'], roof: ['make', 'roof'] };
  C.cmd = line => {
    C.log('>>> ' + line); const a = line.trim().split(/\s+/), c = (a[0] || '').toLowerCase(), r = a.slice(1).join(' ').toLowerCase(); if (!c) return;
    const find = k => ST.STAGES.find(s => s.id === k || String(s.n) === k || s.name.toLowerCase().startsWith(k)), noStage = r => C.log((r ? 'No stage is called ' + r + '. ' : '') + 'Stages: ' + ST.STAGES.map(s => s.n + ' ' + s.id).join(', '), 'w');
    if (c === 'run') { if (r === 'all') C.runStale(true); else if (r && find(r)) C.runStage(find(r).id); else if (r) noStage(r); else C.runStale(); }
    else if (c === 'show') { const m = FIELDKEY[r]; if (m) { A.field[m[0]] = m[1]; C.gotoStage(m[0]); C.setField(m[1]); } else C.log('Usage: show ' + Object.keys(FIELDKEY).join(' | '), 'w'); }
    else if (c === 'stage' || c === 'module') { const s = find(r); s && r ? C.gotoStage(s.id) : noStage(r); }
    else if (c === 'save') C.save(); else if (c === 'undo') C.undo(); else if (c === 'redo') C.redo();
    else if (c === 'stale') { const s = C.state.stale; C.log(s.length ? 'Stale: ' + s.map(stageName).join(', ') : 'No stale stages.'); }
    else if (c === 'clear') qa('#log > div:not(.cmd)').forEach(d => d.remove());
    else if (c === 'help') C.log('run [stage|all]   show ' + Object.keys(FIELDKEY).join('|') + '   stage <name|number>   save   undo   redo   stale   clear   help');
    else C.log('NameError: name \'' + a[0] + '\' is not defined. Type help.', 'e');
  };

  /* ---------------- jobs ---------------- */
  C.jobStart = (label, stage, cancel, tname, prog) => { const j = { id: ++A.jobSeq, label, stage, status: 'Running', cancel, tname, prog, t0: Date.now(), msg: '' }; A.jobs.push(j); if (A.jobs.length > 40) A.jobs.shift(); C.renderToolbar(); if (A.jm) C.drawJobs(); return j; };
  C.jobEnd = (j, status, msg) => { j.status = status; j.msg = msg || ''; j.t1 = Date.now(); C.renderToolbar(); if (A.jm) C.drawJobs(); };
  C.toggleJobs = () => { A.jm = !A.jm; q('#jm') && q('#jm').remove(); if (A.jm) { const f = document.createElement('div'); f.className = 'float jm'; f.id = 'jm'; f.style.cssText = 'left:320px;top:130px;width:700px'; document.body.appendChild(f); C.makeDraggable(f); C.drawJobs(); } };
  C.drawJobs = () => {
    const f = q('#jm'); if (!f) return; const live = engine.s;
    const pr = j => { let p = j.status === 'Completed' ? 1 : j.prog ? j.prog() : (live.tprog[j.tname] ? live.tprog[j.tname].frac : null); return p; };
    const rows = A.jobs.slice().reverse().map(j => { const p = pr(j), g = { Completed: GL.pass, Running: GL.running, Aborted: GL.warn }[j.status]; return '<tr data-j="' + j.id + '" class="' + (A.jsel === j.id ? 'sel' : '') + '"><td>' + H(j.label) + '</td><td>' + H(stageName(j.stage)) + '</td><td>' + (j.tname === 'window' ? 'Client' : 'Task') + '</td><td><span class="st-pill">' + g + j.status + '</span></td><td><div class="bar"><i style="width:' + Math.round((p == null ? (j.status === 'Running' ? 0.1 : 1) : p) * 100) + '%"></i></div></td><td>' + (j.t1 ? ((j.t1 - j.t0) / 1000).toFixed(1) + ' s' : ((Date.now() - j.t0) / 1000).toFixed(0) + ' s') + '</td></tr>'; }).join('');
    const l = live, tier = '<tr><td>Live recalculation</td><td>All</td><td>Tier 1 / 2</td><td><span class="st-pill">' + (engine.stale1() || engine.stale2() ? GL.running + 'Running' : GL.pass + 'Current') + '</span></td><td><div class="bar"><i style="width:' + Math.round((engine.stale2() ? l.frac || 0.1 : 1) * 100) + '%"></i></div></td><td>' + (l.lat.t2 ? (l.lat.t2 / 1000).toFixed(1) + ' s' : '') + '</td></tr>';
    f.innerHTML = '<header>Job Manager<b data-close>&#10005;</b></header><div style="padding:8px"><table><thead><tr><th>Name</th><th>Stage</th><th>Type</th><th>Status</th><th>Progress</th><th>Time</th></tr></thead><tbody>' + tier + rows + '</tbody></table></div><div class="btns"><button class="bt" data-b="cancel">Cancel</button><button class="bt" data-b="clear">Dismiss finished</button><span style="flex:1"></span><button class="bt def" data-b="close">Close</button></div>';
    q('[data-close]', f).onclick = () => C.toggleJobs(); C.makeDraggable(f);
    qa('tr[data-j]', f).forEach(tr => tr.onclick = () => { A.jsel = +tr.dataset.j; C.drawJobs(); });
    qa('[data-b]', f).forEach(b => b.onclick = () => { const k = b.dataset.b; if (k === 'close') C.toggleJobs(); else if (k === 'clear') { A.jobs = A.jobs.filter(j => j.status === 'Running'); C.drawJobs(); C.renderToolbar(); } else if (k === 'cancel') { const j = A.jobs.find(x => x.id === A.jsel); if (j && j.status === 'Running') { try { j.cancel && j.cancel(); } catch (e) { } C.jobEnd(j, 'Aborted'); C.log('The job "' + j.label + '" was cancelled.', 'w'); } else C.log('Select a running job to cancel.', 'w'); } });
  };
  setInterval(() => { if (A.jm && q('#jm') && (A.jobs.some(j => j.status === 'Running') || engine.stale2())) C.drawJobs(); }, 700);

  /* ---------------- help panel (wiki) ---------------- */
  C.helpOpen = id => {
    const path = id && WIKIMAP[id] ? WIKIMAP[id][0] : ''; let p = q('#helpp');
    if (!p) { p = document.createElement('div'); p.className = 'help'; p.id = 'helpp'; document.body.appendChild(p); }
    A.helpFrom = { stage: A.stage, node: A.node, scroll: window.scrollY, mode: A.mode, emb: A.emb };
    p.innerHTML = '<header><span>Help: wiki</span><b id="hx" title="Back to the page">&#10005;</b></header><div class="hb"><button class="bt sm" id="hback">&#8249; Back to ' + H(A.mode === 'test' ? 'the page' : stageName(A.stage)) + '</button><button class="bt sm" id="hhome">Wiki home</button><span class="t">' + H(id && WIKIMAP[id] ? WIKIMAP[id][1] : 'BSEP-Sim wiki') + '</span></div><iframe id="hfr" title="Wiki"></iframe>';
    const fr = q('#hfr', p); fr.src = '/wiki/' + path;
    const close = () => { p.remove(); const f = A.helpFrom; if (f) window.scrollTo(0, f.scroll); };
    q('#hx', p).onclick = q('#hback', p).onclick = close; q('#hhome', p).onclick = () => { fr.src = '/wiki/'; };
  };
  window.wikiOpen = id => C.helpOpen(id);
  window.wikiBack = () => { const p = q('#helpp'); if (p) p.remove(); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { const p = q('#helpp'); if (p) p.remove(); C.closeMenus(); } const mod = e.ctrlKey || e.metaKey; if (mod && e.key === 's') { e.preventDefault(); C.save(); } if (mod && !e.shiftKey && !e.altKey && e.key.toLowerCase() === 'o') { e.preventDefault(); if (!q('#modal .dlg')) C.openDialog(); } if (mod && e.key.toLowerCase() === 'z' && !(e.target.tagName === 'INPUT')) { e.preventDefault(); e.shiftKey ? C.redo() : C.undo(); } });
})(CAE);
