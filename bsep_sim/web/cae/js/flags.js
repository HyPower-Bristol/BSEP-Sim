/* Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
   SPDX-License-Identifier: GPL-3.0-or-later */
/* Flags beside the rows they are about: every Fail and Check of C.reasons marks its input and its result on the page, with the value against
   its limit and a link to the explanation. FLAG.place(text) says where a reason belongs. */
(function (root) {
  'use strict';
  /* reason -> input rows (keys of C.ROWS), result rows (their label), wiki page, the stage of the input rows where another stage has a row of the same key (pf: proof factor, fuel delivery) */
  const PLACES = [
    [/^Hot wall .* melting/, [], /^Hot wall, peak/, 'wall-limit'],
    [/^Coolant side not checked/, [], /^Coolant Reynolds number/, 'coolant-range'],
    [/^Hot wall/, ['lim'], /^Hot wall, (peak|2-D)|^Hot wall (under|over) its limit/, 'wall-limit'],
    [/^Burnout margin/, ['cool'], /^Burnout margin/, 'fig-coolant-margin'],
    [/^Spare fuel pressure/, ['sp', 'dpj'], /^Spare fuel pressure/, 'feed'],
    [/^(Start-up|Shutdown)\b.*hot wall/, ['lim'], null, 'wall-limit'],
    [/^(Start-up|Shutdown)\b/, ['cool'], null, 'transient'],
    [/^Fuel flow /, ['mf'], null, 'feed'],
    [/^Oxidiser flow /, ['mo'], null, 'feed'],
    [/^Spare oxidiser pressure/, ['po', 'dpj', 'cool'], null, 'feed'],
    [/^Print NOT CHECKED/, ['lrib', 'lroof', 'lch', 'lli'], null, 'channels'],
    [/^Pressure parts NOT CHECKED/, ['pf', 'bf'], /^Recommended proof pressure|^Design burst/, 'st-proof-burst', 'structure'],
    [/^L\* /, ['ls'], /^L\*$/, 'contour'],
    [/^Flow separates/, ['pe', 'pam'], /^Exit p \/ separation p$/, 'separation'],
    [/^(Rib|Rib at the roof tip) /, ['rib', 'lrib'], /^Rib(?!s)/, 'channels'],
    [/^Liner /, ['wl', 'lli'], /^Liner(?! between| ring| alone|, rib)/,      /* the liner as a pressure part has checks of its own */ 'channels'],
    [/^Overhang /, ['roof', 'ov', 'lroof'], /^(Largest overhang|Overhang)/, 'fig-printability'],
    [/^Channel width .*upstream of the throat/, ['wch', 'lch', 'wth'], /^Channel/, 'channels'],
    [/^Channel width .*downstream of the throat/, ['wex', 'lch', 'wth'], /^Channel/, 'channels'],
    [/^Channel (width )?[\d.]/, ['wth', 'wch', 'wex', 'lch'], /^Channel/, 'channels'],
    [/^Yield factor/, ['sf'], /^Yield factor, hot face$/, 'stress'],
    [/^Melan ratio/, [], /^Melan ratio/, 'stress'],
    [/^Shakedown ratio/, [], /^Shakedown ratio/, 'stress'],
    [/^Life /, ['fires'], /^Life used|^Fires/, 'life'],
    [/^Proof margin/, ['pf'], /^Proof margin|^Recommended proof pressure/, 'st-proof-burst', 'structure'],
    [/^Burst margin/, ['bf'], /^Burst margin|^Design burst/, 'st-proof-burst'],
    [/^Buckling margin/, ['co'], /^Buckling/, 'st-buckling'],
    [/^Creep life/, ['bt'], /^Life used, hot face$/, 'st-creep'],
    [/^Three fires/, ['fires'], /^Three fires/, 'three-fires'],
    [/^The wall screen|^Wall screen NOT CHECKED/, [], /^Yield factor/, 'stress'],
    [/^Chug gain sum/, ['dpf', 'dpo'], /^Gain sum$|^Unconditionally stable$/, 'stability'],
    [/^Injector cannot be built: [^.]*inlets/, ['rbo', 'rbf'], /^Can be built$/, 'injector-layout'],
    [/^Injector (cannot be built|NOT CHECKED)/, ['n'], /^Can be built$/, 'injector-layout'],
    [/^Injector plate at/, ['ip_t'], null, 'injector-plate'],
    [/^Propellant dome at/, ['id_t'], null, 'injector-plate'],
    [/^Throat Cd/, ['dt'], /^Throat Ø/, 'discharge']
  ];
  const FLAG = { place: text => { const p = PLACES.find(x => x[0].test(text)); return p ? { rows: p[1], label: p[2], wk: p[3], stage: p[4] } : null; } };
  if (typeof module !== 'undefined' && module.exports) module.exports = FLAG;
  root.CAE_FLAG = FLAG;
  const C = root.CAE; if (!C || typeof document === 'undefined') return;
  const { q, qa, H, A, GL } = C, ST = C.STATE;

  const reasons = () => {
    const out = [], seen = {}; if (!C.state) return out;
    ST.STAGES.forEach(s => ((C.state.stages[s.id] || {}).reasons || []).forEach(r => { if (!seen[r.text]) { seen[r.text] = 1; out.push(r); } })); return out;
  };
  const labelOf = tr => { const c = tr.cells[0]; if (!c) return ''; const k = c.cloneNode(true); qa('.rfi', k).forEach(x => x.remove()); return k.textContent.trim(); };
  const mark = () => {
    const page = q('#page'); if (!page) return; const on = A.mode === 'design' && !A.emb, want = new Map();
    const trs = on ? qa('table.q tr', page).filter(tr => !tr.classList.contains('rfl') && tr.cells.length > 2) : [];
    if (trs.length) for (const r of reasons()) {
      const p = FLAG.place(r.text) || { rows: [], label: null, wk: 'perf' }, res = [], inp = [];
      trs.forEach(tr => {
        if (tr.dataset.r) { const row = (C.ROWS[tr.closest('table').dataset.inp] || []).find(x => x.k === tr.dataset.r); if (r.key ? row && C.rowKeyOf(row) === r.key : p.rows.includes(tr.dataset.r) && (!p.stage || tr.closest('table').dataset.inp === p.stage)) inp.push(tr); }
        else if (!r.key && p.label && p.label.test(labelOf(tr))) res.push(tr);
      });
      const said = res[0] || inp.sort((a, b) => p.rows.indexOf(a.dataset.r) - p.rows.indexOf(b.dataset.r))[0];      // the text stands once, under the result when the page has one
      res.concat(inp).forEach(tr => { const w = want.get(tr) || { st: 'warn', all: [], say: [] }; if (r.st === 'fail') w.st = 'fail'; w.all.push(r.text); if (tr === said) w.say.push([r.text, p.wk, r.st]); want.set(tr, w); });
    }
    qa('table.q tr[data-flag]', page).forEach(tr => { if (!want.has(tr)) clear(tr); });
    want.forEach((w, tr) => {
      const sig = JSON.stringify(w); if (tr.dataset.flag === sig) return; clear(tr); tr.dataset.flag = sig; tr.classList.add('rf-' + w.st);
      const i = document.createElement('span'); i.className = 'rfi'; i.title = w.all.join('\n'); i.setAttribute('role', 'img'); i.setAttribute('aria-label', (w.st === 'fail' ? 'Fail: ' : 'Check: ') + w.all.join('. ')); i.innerHTML = w.st === 'fail' ? GL.fail : GL.warn; tr.cells[0].prepend(i);
      if (w.say.length) { const n = document.createElement('tr'); n.className = 'rfl rf-' + w.st; n.innerHTML = '<td colspan="' + tr.cells.length + '">' + w.say.map(([t, wk, st]) => '<div>' + (st === 'fail' ? 'Fail' : 'Check') + ': ' + C.wk(wk, H(t)) + '</div>').join('') + '</td>'; tr.after(n); }
    });
  };
  const clear = tr => { delete tr.dataset.flag; tr.classList.remove('rf-fail', 'rf-warn'); qa('.rfi', tr).forEach(x => x.remove()); const n = tr.nextElementSibling; if (n && n.classList.contains('rfl')) n.remove(); };
  C.markFlags = mark;
  let due = 0; const later = () => { if (due) return; due = requestAnimationFrame(() => { due = 0; mark(); }); };
  const cs = C.computeState; C.computeState = () => { const r = cs(); later(); return r; };
  const page = q('#page'); if (page) new MutationObserver(later).observe(page, { childList: true, subtree: true });
})(typeof window !== 'undefined' ? window : globalThis);
