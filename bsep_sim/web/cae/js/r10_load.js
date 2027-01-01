// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: start-up splash, progress boxes for tasks (bar from the server fraction, elapsed time, estimate, Cancel), a thin top bar that follows every running task,
   skeleton placeholders, and light motion: stage fade-in, contour cross-fade after a run, a flash on numbers that changed. Motion is skipped under prefers-reduced-motion. */
(function (C) {
  const { A, H, q, qa } = C;
  const RM = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fmtT = s => s < 60 ? Math.round(s) + ' s' : Math.floor(s / 60) + ' min ' + String(Math.round(s % 60)).padStart(2, '0') + ' s';
  const isN = v => typeof v === 'number' && Number.isFinite(v);

  /* ---------------- start-up splash ---------------- */
  const SP = { steps: ['Page loaded', 'Server connected', 'Calculation workers ready', 'Model opened', 'First result'], done: 0, t0: Date.now(), gone: false };
  const sp = () => document.getElementById('splash');
  const spDraw = () => {
    const el = sp(); if (!el || SP.gone) return;
    const n = SP.steps.length, cur = Math.min(SP.done, n), creep = cur < n ? (1 - Math.exp(-(Date.now() - SP.stepT) / 6000)) * 0.85 : 0;
    el.querySelector('.sp-bar i').style.width = Math.min(100, (cur + creep) / n * 100) + '%';
    el.querySelectorAll('.sp-steps li').forEach((li, i) => { li.className = i < cur ? 'done' : i === cur ? 'on' : ''; });
  };
  const spStep = k => { if (SP.gone || k < SP.done) return; SP.done = k + 1; SP.stepT = Date.now(); spDraw(); };
  C.splashDone = () => { if (SP.gone) return; SP.done = SP.steps.length; spDraw(); SP.gone = true; const el = sp(); if (!el) return; if (RM()) { el.remove(); return; } setTimeout(() => el.classList.add('out'), 120); setTimeout(() => el.remove(), 420); };
  C.splashFail = msg => { const el = sp(); if (!el || SP.gone) return; let e = el.querySelector('.sp-err'); if (!e) { e = document.createElement('div'); e.className = 'sp-err'; el.querySelector('.sp-box').appendChild(e); } e.textContent = msg; };
  (() => {
    const el = sp(); if (!el) return;
    el.querySelector('.sp-steps').innerHTML = SP.steps.map(s => '<li>' + s + '</li>').join(''); SP.stepT = Date.now(); spStep(0);
    const tick = setInterval(() => { if (SP.gone) { clearInterval(tick); return; } spDraw(); }, 150);
    const poll = async () => {
      let bad = 0;
      for (let i = 0; i < 400 && !SP.gone; i++) {
        try { const h = await (await fetch('/api/health', { cache: 'no-store' })).json(); SP.reach = true; bad = 0; spStep(1); if (h.workers > 0 && h.ready >= h.workers) { spStep(2); return; } } catch (e) { SP.reach = false; if (++bad === 4) C.splashFail('The calculation server is not reachable. Check that it is running.'); }
        await new Promise(r => setTimeout(r, 400));
      }
    };
    poll();
    const on = (ev, fn) => { try { engine.on(ev, fn); } catch (e) { setTimeout(() => on(ev, fn), 50); } };
    on('load', () => spStep(3)); on('tier1', () => { spStep(3); C.splashDone(); });
    on('validation', () => { if (SP.done >= 4 || (engine.s.valid && engine.s.valid.ok === false)) C.splashDone(); });
    if (engine.s.t1) C.splashDone(); else if (engine.cfg) spStep(3);
    on('servererror', () => C.splashFail('The calculation server reported an error. See the log at the bottom of the window.'));
    setTimeout(() => { if (!SP.gone && SP.reach !== false) C.splashFail('Still starting. The first run builds the coolant property table, which can take a minute.'); }, 25000);
    setTimeout(() => C.splashDone(), 180000);
  })();

  /* ---------------- task progress box ---------------- */
  const T0 = {};
  C.extProg = {};
  const prog = n => engine.s.tprog[n] || C.extProg[n];
  const allProg = () => Object.assign({}, C.extProg, engine.s.tprog);
  C.progBox = (name, label, o) => {
    o = o || {}; const p = prog(name) || {}, f = isN(p.frac) && p.frac > 0 ? Math.min(1, p.frac) : null; if (!T0[name]) T0[name] = (p && p.t0) || Date.now();
    return '<div class="pbx" data-ptask="' + name + '" role="progressbar" aria-label="' + H(label || 'Calculating') + '" aria-valuemin="0" aria-valuemax="100"' + (f != null ? ' aria-valuenow="' + Math.round(f * 100) + '"' : '') + '>'
      + '<span class="pl">' + H(label || 'Calculating') + '</span><span class="pb' + (f == null ? ' ind' : '') + '"><i style="width:' + (f == null ? '' : (f * 100).toFixed(1) + '%') + '"></i></span><span class="pc">' + (f == null ? '' : Math.round(f * 100) + ' %') + '</span><span class="el"></span><span class="eta"></span>'
      + (o.cancel === false ? '' : '<button class="bt sm" data-pcancel="' + name + '">Cancel</button>') + '<span class="pm">' + H(p.msg && p.msg !== 'queued' ? C.unitText(p.msg) : '') + '</span></div>';
  };
  const upd = () => {
    qa('.pbx[data-ptask]').forEach(b => {
      const n = b.dataset.ptask, p = prog(n); if (!p) return; if (!T0[n]) T0[n] = p.t0 || Date.now();
      const f = isN(p.frac) && p.frac > 0 ? Math.min(1, p.frac) : null, el = (Date.now() - T0[n]) / 1000, bar = b.querySelector('.pb');
      bar.classList.toggle('ind', f == null); b.querySelector('.pb i').style.width = f == null ? '' : (f * 100).toFixed(1) + '%';
      b.querySelector('.pc').textContent = f == null ? '' : Math.round(f * 100) + ' %'; b.querySelector('.el').textContent = fmtT(el);
      b.querySelector('.eta').textContent = f != null && f > 0.05 && f < 0.995 && el > 3 ? 'about ' + fmtT(el * (1 - f) / f) + ' left' : '';
      const pm = b.querySelector('.pm'); const m = p.msg && p.msg !== 'queued' ? C.unitText(p.msg) : (p.msg === 'queued' ? 'Queued' : ''); if (pm.textContent !== m) pm.textContent = m;
      if (f != null) b.setAttribute('aria-valuenow', Math.round(f * 100));
    });
  };
  document.addEventListener('click', e => { const b = e.target.closest('[data-pcancel]'); if (!b) return; const n = b.dataset.pcancel; try { if (C.extProg[n] && C.extProg[n].cancel) C.extProg[n].cancel(); else engine.cancel(n); } catch (x) { } b.disabled = true; b.textContent = 'Cancelling'; C.log('Cancel requested.'); });

  /* ---------------- top bar and loading flag ---------------- */
  const gb = document.createElement('div'); gb.id = 'gbar'; document.body.appendChild(gb);
  let lastOn = false, hideT = 0;
  const loop = () => {
    const AP = allProg(), names = Object.keys(AP), busy = names.length > 0 || (engine.stale1 && engine.stale1()) || (engine.stale2 && engine.stale2() && engine.s.t1);
    names.forEach(n => { if (!T0[n]) T0[n] = AP[n].t0 || Date.now(); }); Object.keys(T0).forEach(n => { if (!AP[n]) delete T0[n]; });
    document.body.classList.toggle('ld', !!busy || !engine.s.t1);
    if (busy) {
      clearTimeout(hideT); lastOn = true; gb.classList.add('on');
      const fr = names.map(n => AP[n].frac).filter(f => isN(f) && f > 0);
      if (fr.length && fr.length === names.length) { gb.classList.remove('ind'); gb.style.width = Math.max(4, fr.reduce((a, b) => a + b, 0) / fr.length * 100) + '%'; } else { gb.classList.add('ind'); gb.style.width = ''; }
    } else if (lastOn) { lastOn = false; gb.classList.remove('ind'); gb.style.width = '100%'; hideT = setTimeout(() => { gb.classList.remove('on'); gb.style.width = '0'; }, 260); }
    upd();
  };
  setInterval(loop, 400); try { engine.on('taskprog', () => { loop(); }); } catch (e) { }

  /* ---------------- stage status without opening the pages ---------------- */
  /* The structure screen, the injector sizing and the chug screen feed the status of Structure and Injector, so they run once after each full cooling result, or after the first results of an engine without a jacket. */
  const injectorTasks = () => {
    const s = engine.cfg.structures || {};
    if (engine.cfg.injector || engine.cfg.orifice_injector) { C.task('stab', 'stability', {}, { run: true, label: 'Chug screen', stage: 'injector' }); C.task('injector', 'injector', {}, { run: true, label: 'Injector sizing', stage: 'injector' }); }
    if (s.injector_plate || s.injector_dome) C.task('injplate', 'injector_plate', {}, { run: true, label: 'Face plate and dome', stage: 'injector' });
  };
  try {
    let wait = 0;
    engine.on('tier1', () => {      /* an engine without a jacket has no cooling result to wait for */
      clearTimeout(wait); wait = setTimeout(() => { if (A.mode === 'design' && engine.s.t1 && engine.s.valid && engine.s.valid.ok && C.coolNone()) injectorTasks(); }, 600);
    });
    engine.on('tier2', () => {
      if (A.mode !== 'design' || !engine.s.t2 || engine.s.t2stage !== 'full' || engine.stale2()) return;
      setTimeout(() => {
        try {
          if (!(engine.cfg.cooling || []).length) return;
          C.task('stress', 'stress', {}, { run: true, label: 'Structural wall screen', stage: 'structure', done: () => { A.ran.structure = { sig: C.sigs() }; } });
          if (engine.cfg.structures && !C.STR.stopped('st-surv')) C.task('st-surv', 'survival', {}, { run: true, label: 'Pressure checks', stage: 'structure', done: () => { if (A.stage === 'structure' && C.stx && C.stx.survDone) C.stx.survDone(); C.pageRefresh(); } });
          injectorTasks();
        } catch (e) { /* the pages start the same tasks when opened */ }
      }, 400);
    });
  } catch (e) { /* engine not ready */ }

  /* ---------------- skeletons ---------------- */
  C.skel = kind => kind === 'lines' ? '<div>' + '<div class="skel line"></div>'.repeat(5) + '</div>' : '<div class="skel chart"></div>';
  C.waitBox = (what, kind) => '<div class="skelw"><div class="skl">' + what + '</div>' + C.skel(kind || 'chart') + '</div>';

  /* ---------------- cards that wait for a result ---------------- */
  /* A card with only its title says what it waits for: the cooling march, a job in the queue, or a run. The note goes when the content comes. */
  const has = e => e.offsetParent && (e.innerText.trim() || e.querySelector('svg,canvas,input,select,button'));
  C.waitNotes = () => qa(':is(#body,.topl>.lcol,#inpcol>.side) [id^="sec-"]').forEach(c => {
    if (!c.offsetParent || !c.querySelector(':scope > .cap')) return; const parts = [...c.children].filter(e => !e.classList.contains('cap')), note = parts.find(e => e.classList.contains('cardwait')), full = parts.some(e => e !== note && has(e));
    if (full) { if (note) note.remove(); return; }
    const bad = C.coolFail() && !engine.s.t2, busy = !engine.s.t2 && !C.coolNone() || Object.values(A.tk).some(t => t.busy), text = bad ? C.coolWait('') : busy ? 'Calculating' : 'No result yet'; if (note) { if (note.dataset.t !== text) { note.dataset.t = text; note.innerHTML = bad || !busy ? '<div class="empty">' + text + '</div>' : C.waitBox(text); } return; }
    const d = document.createElement('div'); d.className = 'cardwait'; d.dataset.t = text; d.innerHTML = bad || !busy ? '<div class="empty">' + text + '</div>' : C.waitBox(text); c.appendChild(d);
  });
  /* a field without a label of its own takes the name of its row, or of the text beside it, for screen readers */
  C.nameControls = () => qa('input,select,textarea').forEach(e => {
    if (e.type === 'hidden' || e.getAttribute('aria-label') || e.title || (e.labels && [...e.labels].some(l => l.textContent.trim()))) return;
    const row = e.closest('tr'), cell = row && [...row.cells].find(c => !c.contains(e) && c.textContent.trim()), by = cell || (e.closest('.f') || {}).firstElementChild || e.previousElementSibling, t = by && by !== e ? by.textContent.trim().replace(/\s+/g, ' ').slice(0, 80) : e.placeholder; if (t) e.setAttribute('aria-label', t);
  });
  document.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('[data-wkgo][tabindex],[role=link][tabindex]') && !/^(A|BUTTON)$/.test(e.target.tagName)) { e.preventDefault(); e.target.click(); } });
  { let t = 0, fr = 0; const later = () => { if (!fr) fr = requestAnimationFrame(() => { fr = 0; C.nameControls(); }); clearTimeout(t); t = setTimeout(() => { try { C.waitNotes(); } catch (e) { /* the page is being replaced */ } }, 120); }, on = () => { const b = q('#content'); if (b) new MutationObserver(later).observe(b, { childList: true, subtree: true }); later(); }; document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', on) : on(); }

  /* ---------------- motion ---------------- */
  const anim = (el, cls) => { if (!el || RM()) return; el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls); setTimeout(() => el.classList.remove(cls), 1000); };
  const wrap = (name, fn) => { const o = C[name]; if (!o || o._r10) return; C[name] = function () { const r = o.apply(this, arguments); try { fn.apply(this, arguments); } catch (e) { } return r; }; C[name]._r10 = 1; };
  const pgFade = () => anim(q('#page'), 'pgin');
  wrap('gotoStage', pgFade); wrap('selectNode', pgFade); wrap('setTab', pgFade);
  let fadeNext = false; wrap('afterTask', () => { fadeNext = true; setTimeout(() => { try { C.waitNotes(); } catch (e) { /* the page is being replaced */ } }, 150); });      /* the last run can end without a change on the page */ wrap('drawView', () => { if (fadeNext) { fadeNext = false; anim(q('#vp'), 'vfade'); } });

  /* numbers that changed after a run flash once. The snapshot is keyed by the page and the row text, so a new page never flashes. */
  let snap = {}, snapKey = '', obsT = 0; const FK = {};
  const NUM = /^[−+-]?\d[\d,.]*(\s*[a-zA-Zµ°%/²³.()*-]*)?$/;
  const scan = () => {
    const root = q('#page'); if (!root) return; const key = A.mode + '|' + A.tab + '|' + A.stage + '|' + A.node + '|' + (A.emb ? A.emb.page : ''), next = {}, seen = {}, flash = key === snapKey;
    root.querySelectorAll('table td b, table td.v, .rt td:nth-child(2)').forEach((el, i) => {
      const tr = el.closest('tr'), lab = tr ? (tr.cells[0] ? tr.cells[0].textContent.trim().slice(0, 40) : '') : '', k0 = lab + '#' + (tr ? tr.rowIndex : i) + '#' + el.tagName, k = k0 + '#' + (seen[k0] = (seen[k0] || 0) + 1), t = el.textContent.trim(); if (!NUM.test(t)) return; next[k] = t;
      if (flash && snap[k] != null && snap[k] !== t) FK[k] = Date.now() + 900;
      if (FK[k] && Date.now() < FK[k] && !RM()) { const c = el.closest('td') || el; if (!c.classList.contains('chg')) { c.style.animationDelay = -(900 - (FK[k] - Date.now())) + 'ms'; c.classList.add('chg'); } }
    });
    snap = next; snapKey = key; if (!flash) Object.keys(FK).forEach(k => delete FK[k]);
  };
  const watch = () => { const root = q('#page'); if (!root) return setTimeout(watch, 300); new MutationObserver(() => { clearTimeout(obsT); obsT = setTimeout(scan, 160); }).observe(root, { childList: true, subtree: true }); };
  watch();
  /* toggle buttons (Colour, Bands, Spectrum, Design/Test, view): expose the selected one to assistive tech */
  let pressT = 0;
  const press = () => document.querySelectorAll('.seg button, #modeseg button').forEach(b => b.setAttribute('aria-pressed', b.classList.contains('on') ? 'true' : 'false'));
  new MutationObserver(() => { clearTimeout(pressT); pressT = setTimeout(press, 150); }).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['class'] });
  press();
})(window.CAE);
