// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Case selector (Design point, Start-up, Shutdown, Three fires). Start-up and Shutdown run the transient task (frames of wall and coolant
   temperature along x against time) and switch the viewport to those frames: the wall-temperature field follows a time bar with play, step and speed. The stage
   pages read C.cases (data, window, current frame) to switch their charts. Three fires selects the cycle results on the stages that have them (Structure).
   Hooks into shared code without editing it: C.buildModel (frames replace the steady wall temperatures), C.drawView (time label), C.renderCtx (selector). */
(function (root) {
  /* what a Start-up or Shutdown case says about the Cooling stage. c: its window from the server (tier3 transient, cases), null while it is worked out.
     check: the boiling check of the server (boiling_check: status for the whole run, before_cutoff for the start and the fire, text). Its verdict and its words are used as
     they are. A server without it gives the first instant and place of boiling in the window. f: { T, x } print a temperature and a place. */
  const P = { reasons: (name, c, limit, err, f, check) => {
    if (err) return [{ st: 'fail', text: name + ' has no result: ' + err }];
    if (!c) return [{ st: 'warn', text: name + ' NOT CHECKED: the calculation has not finished' }];
    const out = [], n = v => v.toFixed(2);
    const v = check && (name === 'Shutdown' ? check.status : check.before_cutoff);
    if (check) { if (v !== 'PASS') out.push({ st: v === 'FAIL' ? 'fail' : 'warn', text: name + (v === 'FAIL' ? ': ' : ' NOT CHECKED: ') + (check.text || 'no result of the boiling check') }); } else if (typeof c.boil_t === 'number') out.push({ st: 'fail', text: name + ': the coolant boils from ' + n(c.boil_t) + ' s at x = ' + f.x(c.boil_x_mm) });
    if (typeof limit === 'number' && c.T_wg_max > limit) out.push({ st: 'fail', text: name + ': hot wall ' + f.T(c.T_wg_max) + ' > ' + f.T(limit) + ' limit' });
    return out;
  } };
  if (typeof module !== 'undefined' && module.exports) { module.exports = P; return; }
  const C = root.CAE;
  const { q, qa, H, A, GL } = C, ST = C.STAGE;
  const KINDS = { 'Design point': 'design', 'Start-up': 'startup', Shutdown: 'shutdown', 'Three fires': 'fires' };
  const cf = A.cf = { pos: null, playing: false, speed: 1, prev: {}, raf: 0 };
  const kind = () => KINDS[A.cs] || 'design', transient = () => kind() === 'startup' || kind() === 'shutdown';
  const tkey = () => engine.key();
  const TID = 'cs-tr';

  const cs = C.cases = {
    kind, transient,
    task: () => A.tk[TID] || null,
    /* the profile option (r8_profile.js): the design's own transient settings run as the transient task, any other profile as the transient_profile task */
    tname: () => (C.pf && C.pf.custom(C.pf.s) ? 'transient_profile' : 'transient'),
    params: () => (C.pf && C.pf.custom(C.pf.s) ? C.pf.params(C.pf.s) : { stress: true }),
    prog: () => engine.s.tprog[cs.tname()],
    data() { const t = A.tk[TID]; return t && t.d && t.key === tkey() + JSON.stringify(cs.params()) ? (t.d.run || t.d) : null; },
    ensure() { if (!transient() || !engine.cfg || !engine.cfg.cooling || (C.pf && C.pf.hold(C.pf.s))) return; C.task(TID, cs.tname(), cs.params(), { run: true, label: 'Start-up and shutdown', stage: A.stage, done: () => { cf.pos = null; C.buildModel(); C.drawView(); cs.bar(); } }); },
    /* frame window: start-up from the first frame to one second after Pc reaches 95 %, shutdown from just before cut-off to the end */
    win() {
      const d = cs.data(); if (!d) return [0, 0]; const fr = d.frames, n = fr.t.length, pc = fr.pc_n; let i95 = pc.findIndex(v => v >= 0.95); if (i95 < 0) i95 = n - 1;
      let last = n - 1; while (last > 0 && !(pc[last] >= 0.95)) last--;
      if (kind() === 'startup') { let e = i95; while (e < n - 1 && fr.t[e] < fr.t[i95] + 1.0) e++; return [0, e]; }
      return [Math.max(0, last - 2), n - 1];
    },
    idx() { const w = cs.win(); if (cf.pos == null) cf.pos = w[0]; return Math.max(w[0], Math.min(w[1], Math.round(cf.pos))); },
    time() { const d = cs.data(); return d ? d.frames.t[cs.idx()] : null; },
    setTime(t) { const d = cs.data(); if (!d) return; const w = cs.win(), fr = d.frames.t; let b = w[0]; for (let i = w[0]; i <= w[1]; i++) if (Math.abs(fr[i] - t) < Math.abs(fr[b] - t)) b = i; cf.pos = b; cs.tick(); },
    set(i) { cf.pos = i; cs.tick(); },
    tick() { C.buildModel(); C.drawView(); const s = ST[A.stage]; if (s && s.caseTick && transient()) s.caseTick(); if (s && s.caseTimes && transient()) s.caseTimes(); cs.bar(true); if (transient() && A.stage === 'structure') ST.structure.caseCharts(); },
    pick(name) {
      if (name === A.cs) return; const was = kind(); A.cs = name; C.log('Case: ' + name); cf.playing = false; cf.pos = null;
      for (const st in C.FIELDS) if (C.FIELDS[st].some(a => a[0] === 'wall_t')) { if (transient() && !(st in cf.prev)) { cf.prev[st] = A.field[st]; A.field[st] = 'wall_t'; } else if (!transient() && st in cf.prev) { A.field[st] = cf.prev[st]; delete cf.prev[st]; } }
      if (transient()) { cs.ensure(); const t = cs.task(); if (t && t.busy) C.log('The job "Start-up and shutdown" is running, about 1 minute.'); }
      C.computeState(); C.renderTree(); C.renderCtx(); C.renderHead(); if (!A.emb && A.mode === 'design') C.renderContent(); C.buildModel(); C.drawView(); cs.bar();
    },
    /* the case shown: its window, its peak hot wall (null until it is worked out) and what it says about Cooling */
    window: () => { const d = cs.data(); return (d && d.cases && d.cases[kind()]) || null; },
    peak: () => { const w = cs.window(); return w ? w.T_wg_max : null; },
    reasons: () => { const t = cs.task(), w = cs.window(); return transient() ? P.reasons(A.cs, w, C.limitK(), !w && t && t.err && !t.busy ? t.err : '', { T: v => kd('T', v, 0) + ' ' + ku('T'), x: v => fmt(v, 1) + ' mm' }, (cs.data() || {}).boiling_check) : []; },
    onFrame: null
  };
  C.FIELDS.structure = [['mises', 'von Mises', 'MPa'], ['util', 'Utilisation', ''], ['life', 'Life used', ''], ['wall_t', 'Wall T', 'K'], ['plain', 'Plain', '']];

  /* ---- viewport: the frame replaces the steady wall temperatures ---- */
  const bm = C.buildModel;
  C.buildModel = () => {
    const m = bm(); if (!m || !transient()) return m; const d = cs.data(); if (!d) return m;
    const fr = d.frames, i = cs.idx(), X = fr.x_mm, o = X.map((x, j) => j).sort((a, b) => X[a] - X[b]), x = o.map(j => X[j]), L = m.L, w = cs.win();
    const g = a => o.map(j => a[j]), nl = { x, T_wg: g(fr.T_wg[i]), T_wc: g(fr.T_wc[i]), T_b: g(fr.T_b[i]), p_bar: g(fr.p_bar[i]) };
    for (const k of ['q_MW_m2', 'velocity', 'h_c']) nl[k] = L ? x.map(v => C.interp(L.x, L[k], v)) : x.map(() => 0);
    m.L = nl;
    const all = [].concat(...fr.T_wg.slice(w[0], w[1] + 1), ...fr.T_b.slice(w[0], w[1] + 1)).filter(isNum), lo = Math.floor(Math.min(...all) / 10) * 10, hi = Math.ceil(Math.max(...all) / 10) * 10, t = niceTicks(lo, hi, 6);
    m.ranges.wall_t = [Math.min(lo, t[0]), Math.max(hi, t[t.length - 1])]; m.frameT = fr.t[i];
    return m;
  };
  const dv = C.drawView;
  C.drawView = () => {
    dv(); const vp = q('#vp'); if (!vp || !transient()) return; const d = cs.data(), f = A.field[A.stage];
    const txt = !d ? A.cs + ': running the transient solver' : A.cs + ', t = ' + fmt(cs.time(), 2) + ' s, Pc ' + fmt(d.frames.pc_n[cs.idx()] * 100, 0) + ' % of design' + (f === 'wall_t' ? '' : '. Pick Wall T for the temperature field');
    vp.insertAdjacentHTML('beforeend', '<div class="note">' + H(txt) + '</div>');
  };

  /* ---- time bar between the viewport and the content ---- */
  const ensureBar = () => {
    let b = q('#casebar'); if (b) return b; const pg = q('#page'), sp = q('#split'); if (!pg || !sp) return null;
    b = document.createElement('div'); b.id = 'casebar'; b.className = 'casebar'; b.hidden = true; pg.insertBefore(b, sp); return b;
  };
  const PLAY = '<svg viewBox="0 0 16 16" width="14" height="14"><path d="M5 3.5l7 4.5-7 4.5Z" fill="currentColor"/></svg>', PAUSE = '<svg viewBox="0 0 16 16" width="14" height="14"><path d="M5 3.5v9M11 3.5v9" stroke="currentColor" stroke-width="2.2" fill="none"/></svg>', STEP = (l) => '<svg viewBox="0 0 16 16" width="14" height="14"><path d="' + (l ? 'M11 3.5v9M5 8l5-4v8Z' : 'M5 3.5v9M11 8l-5-4v8Z') + '" fill="currentColor" stroke="currentColor" stroke-width="1"/></svg>';
  cs.bar = keep => {
    const b = ensureBar(); if (!b) return; const on = transient() && A.mode === 'design' && !A.emb; b.hidden = !on; if (!on) return;
    const d = cs.data(), w = cs.win();
    if (!d) { const t = cs.task(), p = cs.prog(); b.innerHTML = '<span class="cbl">' + H(A.cs) + '</span><span class="cbm">' + (t && t.err ? H(t.err) : 'The transient solver is running' + (p ? ', ' + Math.round((p.frac || 0) * 100) + '%' : ', about 1 minute')) + '</span>'; return; }
    const i = cs.idx(), t = d.frames.t[i];
    if (keep && q('#cbRange', b)) { q('#cbRange', b).value = i; q('#cbT', b).textContent = 't = ' + fmt(t, 2) + ' s'; q('#cbP', b).textContent = 'Pc ' + fmt(d.frames.pc_n[i] * 100, 0) + ' % of design'; q('#cbPlay', b).innerHTML = cf.playing ? PAUSE : PLAY; return; }
    b.innerHTML = '<span class="cbl">' + H(A.cs) + '</span><button class="ib" id="cbPrev" title="Previous frame">' + STEP(1) + '</button><button class="ib" id="cbPlay" title="Play or pause">' + (cf.playing ? PAUSE : PLAY) + '</button><button class="ib" id="cbNext" title="Next frame">' + STEP(0) + '</button>'
      + '<input type="range" id="cbRange" min="' + w[0] + '" max="' + w[1] + '" step="1" value="' + i + '" aria-label="Time"><span class="cbm" id="cbT">t = ' + fmt(t, 2) + ' s</span><span class="cbm" id="cbP">Pc ' + fmt(d.frames.pc_n[i] * 100, 0) + ' % of design</span>'
      + '<select id="cbSpeed" aria-label="Speed">' + [0.25, 0.5, 1, 2].map(v => '<option value="' + v + '"' + (v === cf.speed ? ' selected' : '') + '>' + v + 'x</option>').join('') + '</select>';
  };
  const step = dt => {
    const w = cs.win(); if (cf.pos == null) cf.pos = w[0]; if (cf.pos >= w[1] - 1e-6) cf.pos = w[0]; cf.pos = Math.min(w[1], cf.pos + dt); cs.tick();
  };
  const loop = ts => {
    if (!cf.playing) { cf.raf = 0; return; } const w = cs.win(), dur = 7000 / cf.speed, dt = cf.last ? ts - cf.last : 16; cf.last = ts;
    cf.pos = (cf.pos == null ? w[0] : cf.pos) + (w[1] - w[0]) * dt / dur; if (cf.pos >= w[1]) { cf.pos = w[1]; cf.playing = false; } cs.tick(); if (cf.playing) cf.raf = requestAnimationFrame(loop); else cf.raf = 0;
  };
  document.addEventListener('click', e => {
    if (e.target.closest('#cbPlay')) { if (cf.playing) cf.playing = false; else { if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) { step(1); return; } const w = cs.win(); if (cf.pos == null || cf.pos >= w[1] - 1e-6) cf.pos = w[0]; cf.playing = true; cf.last = 0; cf.raf = requestAnimationFrame(loop); } cs.bar(true); }
    if (e.target.closest('#cbPrev')) { cf.playing = false; step(-1); } if (e.target.closest('#cbNext')) { cf.playing = false; step(1); }
  });
  document.addEventListener('input', e => { if (e.target.id === 'cbRange') { cf.playing = false; cs.set(+e.target.value); } });
  document.addEventListener('change', e => { if (e.target.id === 'cbSpeed') cf.speed = +e.target.value; });

  /* ---- the selector in the context bar ---- */
  const rc = C.renderCtx;
  C.renderCtx = () => {
    rc(); const el = q('#casesel'); if (!el) return; el.onclick = e => {
      const r = e.currentTarget.getBoundingClientRect(), t = cs.task(), state = c => (c === 'Design point' ? '' : c === 'Three fires' ? (noTask('three_fires') ? '  (not available)' : '  (about 2 min when run)') : t && t.busy ? '  (calculating)' : cs.data() ? '  (ready)' : '  (about 1 min)');
      C.menuAt(r.left, r.bottom, C.CASES.map(c => ({ t: c + state(c), f: () => cs.pick(c), cur: c === A.cs })));
    };
    cs.bar();
  };
  /* a finished transient job redraws the viewport and the bar through the normal refresh */
  const pr = C.pageRefresh; C.pageRefresh = f => { pr(f); if (transient()) setTimeout(() => { if (cs.data() && !cf.playing) cs.bar(true); }, 120); };
  engine.on('load', () => { if (A.cs !== 'Design point') cs.pick('Design point'); });
})(typeof window !== 'undefined' ? window : globalThis);
