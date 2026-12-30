// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: versions of a saved design, project files, and the jobs that go on when the page closes (docs/models/project-files.md, docs/models/job-list.md). */
(function (C) {
  const { q, qa, H, A } = C;
  const err = e => C.log(e.message, 'e');
  const when = s => { const d = new Date(typeof s === 'number' ? s * 1000 : s); return isNaN(d) ? '' : d.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }); };
  const saved = () => { const s = engine.s.src || {}; return s.kind === 'design' ? s.name : null; };
  const des = n => '/api/designs/' + encodeURIComponent(n);

  /* ---------------- versions ---------------- */
  const diffTable = rows => rows.length ? '<table class="dt"><thead><tr><th>Entry</th><th>That version</th><th>Now</th></tr></thead><tbody>' + rows.map(r => '<tr><td>' + H(r.path) + '</td><td>' + H(r.old_text) + '</td><td>' + H(r.new_text) + '</td></tr>').join('') + '</tbody></table>' : '<div class="note">No difference from the design on the screen.</div>';
  C.versionsDialog = async () => {
    const n = saved(); if (!n) return C.log('Versions are kept for saved designs. Save this one first.', 'w');
    let V; try { V = (await api('GET', des(n) + '/versions')).versions; } catch (e) { return err(e); }
    let sel = V.length ? V[0].n : null;
    const m = C.dialog('Versions of ' + n, '<div class="dbody" style="margin-top:10px;max-height:34vh;overflow:auto"><table><thead><tr><th>Version</th><th>Saved</th><th>Remark</th></tr></thead><tbody id="vrows"></tbody></table></div><div class="dbody" id="vdiff" style="max-height:34vh;overflow:auto"></div>',
      [['Open this version', 'open', 1], ['Go back to it', 'back'], ['Close', 'cancel']], { w: 720, on: k => {
        if (k === 'open') { api('GET', des(n) + '/versions/' + sel).then(d => { engine.load(d.config, { kind: 'design', name: n, version: V[0].n }); C.log('Version ' + d.version + ' of ' + n + ' is on the screen. Save it to make it the newest one.', 'k'); if (d.changes.length) C.log('It is of an older version of the software. Changed while opening it: ' + d.changes.join('; '), 'k'); C.pageRefresh(true); }).catch(err); }
        if (k === 'back') api('POST', des(n) + '/versions/restore', { version: sel }).then(r => C.openDesign('design', n).then(() => C.log('Version ' + sel + ' is saved again as version ' + r.version + '.', 'k'))).catch(err);
      } });
    const draw = async () => {
      q('#vrows', m).innerHTML = V.map(v => '<tr class="pick" tabindex="0" data-v="' + v.n + '"' + (v.n === sel ? ' style="background:var(--sel,#dde6f5)" aria-selected="true"' : '') + '><td>' + v.n + '</td><td>' + H(when(v.saved)) + '</td><td>' + H(v.remark) + '</td></tr>').join('');
      const at = sel; try { const d = await api('POST', des(n) + '/versions/diff', { old: at, config: engine.body().config }); if (at === sel && q('#vdiff', m)) q('#vdiff', m).innerHTML = diffTable(d.rows); } catch (e) { q('#vdiff', m).innerHTML = '<div class="banner bad">' + H(e.message) + '</div>'; }
    };
    const pick = e => { const r = e.target.closest('tr[data-v]'); if (r) { sel = +r.dataset.v; draw(); } };
    m.addEventListener('click', pick); m.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') pick(e); });
    draw();
  };

  /* ---------------- project files ---------------- */
  const row = (id, text, on, dis, why) => '<label style="display:block;margin:4px 0"><input type="checkbox" id="' + id + '"' + (on ? ' checked' : '') + (dis ? ' disabled' : '') + '> ' + text + (dis ? ' <span style="color:var(--ink3,#667)">' + H(why) + '</span>' : '') + '</label>';
  C.packDialog = async () => {
    const n = saved(); let hw = [], files = [];
    try { hw = (await engine.run('hardware_files', {})).files || []; } catch (e) { }
    try { files = (await engine.run('datafiles', {})).files || []; } catch (e) { }
    const up = files.filter(f => /uploads/.test(f));
    C.dialog('Save as project file', '<div class="dbody" style="padding:12px 14px">One zip with the design and what belongs to it. You see every file and your notes before anything is saved.'
      + '<div style="margin:10px 0"><label for="pkHw">As-built engine </label><select id="pkHw"><option value="">none</option>' + hw.map(h => '<option>' + H(h) + '</option>').join('') + '</select></div>'
      + '<div style="margin:10px 0"><label for="pkM">Test data (hold Ctrl for several)</label><br><select id="pkM" multiple size="' + Math.min(5, Math.max(2, up.length)) + '" style="width:100%">' + up.map(f => '<option>' + H(f) + '</option>').join('') + '</select></div>'
      + row('pkR', 'The report built last for this design', false) + row('pkV', 'Earlier versions', false, !n, 'only for a saved design')
      + '<div style="margin-top:10px"><label for="pkN">Notes</label><br><textarea id="pkN" rows="5" style="width:100%"></textarea></div><div id="pkL" style="max-height:30vh;overflow:auto"></div></div>', [['Show what goes in', 'ok', 1], ['Cancel', 'cancel']], { w: 600, on: (k, m) => {
        if (k !== 'ok') return;
        const ok = q('[data-b="ok"]', m), box = q('#pkL', m);
        const b = Object.assign(engine.body(), { hardware: q('#pkHw', m).value || null, measured: [...q('#pkM', m).selectedOptions].map(o => o.value), report: q('#pkR', m).checked, versions: q('#pkV', m).checked ? n : null, notes: q('#pkN', m).value });
        const now = JSON.stringify(b);
        if (box.dataset.seen !== now) {                                   // the list first. A change after it asks for the list again
          api('POST', '/api/project/contents', b).then(d => {
            box.dataset.seen = now; ok.textContent = 'Save the file';
            box.innerHTML = '<div class="note" style="margin:6px 0">' + H(d.searched) + '</div><table><thead><tr><th>File</th><th>Kind</th></tr></thead><tbody>' + d.files.map(x => '<tr><td>' + H(x.file) + '</td><td>' + H(x.kind) + '</td></tr>').join('') + '</tbody></table>' + (d.remarks ? '<div style="margin-top:8px"><b>Notes</b><pre style="white-space:pre-wrap;font:inherit">' + H(d.remarks) + '</pre></div>' : '');
            box.scrollIntoView({ block: 'nearest' });
          }, e => { box.dataset.seen = ''; ok.textContent = 'Show what goes in'; box.innerHTML = '<div class="banner bad" style="white-space:pre-wrap">' + H(e.message) + '</div>'; });
          return false;
        }
        download('/api/project/pack', b, designName() + '.bsep.zip').then(() => C.log('Project file saved.', 'k'), err);
      } });
  };
  C.openProject = () => {
    const i = document.createElement('input'); i.type = 'file'; i.accept = '.zip';
    i.onchange = async () => {
      const f = i.files[0]; if (!f) return;
      try {
        const r = await fetch('/api/upload/project', { method: 'POST', headers: { 'content-type': 'application/zip' }, body: f }), d = await r.json(); if (!r.ok) throw new Error(d.error ? d.error.message : 'The file could not be opened.');
        await C.openDesign('design', d.design); C.log('Project ' + d.name + ' opened as the design ' + d.design + '. Its files are in ' + d.folder + (d.hardware ? ', the as-built engine is ' + d.hardware : '') + '.', 'k');
        if (d.changes.length) C.log('The design is of an older version. Changed while opening it: ' + d.changes.join('; '), 'k');
        C.dialog('Project ' + d.name, '<div class="dbody" style="margin-top:10px;max-height:60vh;overflow:auto">' + (d.remarks ? '<pre style="white-space:pre-wrap;font:inherit">' + H(d.remarks) + '</pre>' : '') + '<table><thead><tr><th>File</th><th>Kind</th></tr></thead><tbody>' + d.files.map(x => '<tr><td>' + H(x.file) + '</td><td>' + H(x.kind) + '</td></tr>').join('') + '</tbody></table></div>', [['Close', 'ok', 1]], { w: 640 });
      } catch (e) { err(e); }
    }; i.click();
  };

  /* ---------------- jobs on the server ---------------- */
  const KINDS = [['transient', 'Start-up, firing and shutdown', {}], ['transient', 'Start-up with stress', { stress: true }], ['report', 'Design report', { band: false, transient: true }], ['report', 'Design report with a PDF', { band: false, transient: true, pdf: true }],
    ['plan', 'Test plan at 60, 80 and 100 % pressure', null], ['sensitivity', 'What-if sensitivity', {}], ['convergence', 'Station count check', {}]];
  const S = { jobs: [], kind: 0 };
  const NAME = { queued: 'Waiting', running: 'Running', done: 'Done', failed: 'Failed', cancelled: 'Cancelled' };
  const planOf = () => { const o = engine.cfg.operating; return { fast: true, fires: [.6, .8, 1].map((f, i) => ({ label: 'fire ' + (i + 1), pc: o.pc * f, of: o.of, burn: 5 })) }; };
  const listed = () => S.jobs.map(j => '<tr data-sj="' + j.id + '"><td>' + j.id + '</td><td>' + H(j.title) + '</td><td>' + H(j.design) + '</td><td>' + NAME[j.state] + (j.cached ? ' (kept result)' : j.state === 'running' && j.frac != null ? ' ' + Math.round(100 * j.frac) + ' %' : '') + '</td><td>' + H(j.error || j.message || '') + '</td><td>'
    + (['queued', 'running'].includes(j.state) ? '<button class="bt sm" data-jc="' + j.id + '">Cancel</button>' : (j.state === 'done' ? '<button class="bt sm" data-jo="' + j.id + '">Open</button> ' : '') + '<button class="bt sm" data-jr="' + j.id + '" aria-label="Take job ' + j.id + ' off the list">Remove</button>') + '</td></tr>').join('');
  C.serverJobs = () => S.jobs;
  const base = C.drawJobs;
  C.drawJobs = () => {
    if (q('#jm') && (document.activeElement || {}).id === 'sjK') return;          // an open list of kinds stays open
    base(); const f = q('#jm'); if (!f) return; const d = document.createElement('div'); d.className = 'dbody'; d.id = 'sjobs'; d.style.cssText = 'margin:8px 12px 12px;max-height:32vh;overflow:auto';
    d.innerHTML = '<div style="margin-bottom:6px"><b>On the server</b> These go on when the page is closed, until the program is closed.</div><div class="act" style="display:flex;gap:8px;align-items:center;margin-bottom:8px"><select id="sjK" aria-label="Kind of job">' + KINDS.map((k, i) => '<option value="' + i + '"' + (i === S.kind ? ' selected' : '') + '>' + H(k[1]) + '</option>').join('') + '</select><button class="bt sm" id="sjA">Add for this design</button><label><input type="checkbox" id="sjN"' + (ls.get('JobNote') ? ' checked' : '') + '> Tell me when one ends</label></div>'
      + (S.jobs.length ? '<table><thead><tr><th>Id</th><th>Job</th><th>Design</th><th>State</th><th>Message</th><th></th></tr></thead><tbody>' + listed() + '</tbody></table>' : '<div class="note">No jobs.</div>');
    f.appendChild(d);
  };
  const load = async () => { try { S.jobs = (await api('GET', '/api/jobs')).jobs; if (A.jm) C.drawJobs(); C.renderToolbar(); } catch (e) { } };
  const show = async j => {
    if (j.task === 'report') { const r = await api('GET', '/api/jobs/' + j.id + '/result'); window.open('/files/runs/' + r.files.html, '_blank', 'noopener'); return; }
    const r = await api('GET', '/api/jobs/' + j.id + '/result'); saveText(JSON.stringify(r, null, 1), j.design + '_' + j.task + '_' + j.id + '.json', 'application/json');
    C.log('The result of "' + j.title + '" is saved as a file. The page of this calculation shows it at once when you run it with the same settings.', 'k');
  };
  document.addEventListener('change', e => {
    if (e.target.id === 'sjK') S.kind = +e.target.value;
    if (e.target.id === 'sjN') { const on = e.target.checked; ls.set('JobNote', on ? '1' : ''); if (on && 'Notification' in window && Notification.permission === 'default') Notification.requestPermission(); }
  });
  document.addEventListener('click', e => {
    const t = e.target, d = t.dataset || {}, j = n => S.jobs.find(x => x.id === +n);
    if (t.id === 'sjA') { const k = KINDS[S.kind]; api('POST', '/api/jobs', Object.assign(engine.body(), { task: k[0], params: k[2] || planOf(), title: k[1] })).then(x => { C.log(x.cached ? 'This was calculated before. The kept result is in the job list.' : 'Job ' + x.id + ' is in the list.', 'k'); return load(); }).catch(err); }
    else if (d.jc) api('POST', '/api/jobs/' + d.jc + '/cancel', {}).catch(err);
    else if (d.jr) api('DELETE', '/api/jobs/' + d.jr).then(load).catch(err);
    else if (d.jo && j(d.jo)) show(j(d.jo)).catch(err);
  });
  engine.on('job', j => {
    const i = S.jobs.findIndex(x => x.id === j.id), was = i >= 0 ? S.jobs[i].state : ''; if (i >= 0) S.jobs[i] = j; else S.jobs.unshift(j);
    if (['done', 'failed'].includes(j.state) && was !== j.state && !j.cached) {
      C.log('Job ' + j.id + ', ' + j.title + ' of ' + j.design + ': ' + (j.state === 'done' ? 'done.' : 'failed. ' + j.error), j.state === 'done' ? 'k' : 'e');
      if (ls.get('JobNote') && 'Notification' in window && Notification.permission === 'granted') new Notification('BSEP-Sim: ' + j.title, { body: j.design + ': ' + NAME[j.state].toLowerCase(), tag: 'bsep-job-' + j.id });
    }
    if (was !== j.state) C.renderToolbar();
    const b = q('#sjobs tbody'); if (b) b.innerHTML = listed(); else if (A.jm) C.drawJobs();
  });
  engine.on('hello', load); load();
})(window.CAE);
