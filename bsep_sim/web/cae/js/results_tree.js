/* Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
   SPDX-License-Identifier: GPL-3.0-or-later */
/* Results tab: the stages and branches of the model tree, then the pages for the whole engine. A stage opens its results without the inputs, each
   branch and part opens a page with its results. The address is #...&node=r:4.5. */
(function (root) {
  'use strict';
  const C = root.CAE; if (!C || typeof document === 'undefined') return;
  const { q, A } = C, ST = C.STATE;
  const on = () => A.mode === 'design' && A.tab === 'results' && !A.emb && /^r:/.test(A.node || '');

  C.resultRows = (row, S) => ST.TREE.map(g => {
    const s = ST.SID[g.stage], cur = g.stage === A.stage && /^r:/.test(A.node || ''), open = A.open.has(g.stage) || (cur && !A.collapsed), sg = S.stages[g.stage];
    return row({ id: 'r:' + g.stage, t: s.n + '  ' + s.name, ico: 'chart', d: 1, has: 1, open, sel: A.node === 'r:' + g.stage, here: cur, acc: cur ? s.accent : '', st: (C.stageShown ? C.stageShown(g, sg) : [sg.status])[0], why: (C.stageShown ? C.stageShown(g, sg) : [0, sg.why || ''])[1], dim: s.optional })
      + (open ? g.kids.map(k => C.branchRows(k, s, 'r:', () => 'xy')).join('') : '');
  }).join('') + row({ id: 'rroot', t: 'Whole engine', ico: 'chart', d: 0, has: 1, open: 1 });

  const mark = () => { document.body.classList.toggle('resview', on()); };      /* the inputs are left out */
  C.openResult = id => {
    const st = ST.SID[id] ? id : (ST.find(id) || {}).stage; if (!st) return false;
    const at_ = ST.find(id), k = at_ && (at_.p || at_.k); if (at_ && ST.partsOf(at_.k).length) A.open.add('r:' + at_.k.id);
    if (k && k.emb && C.natPages && C.natPages[k.emb]) { C.gotoStage(st, null, k.emb, 'r:' + id, 'results'); return true; }
    C.gotoStage(st, null, null, 'r:' + id, 'results'); mark();
    if (k && k.coming) { C.log(k.label + ': model not built (Coming).', 'w'); return true; }
    window.scrollTo(0, 0);
    return true;
  };
  let due = 0; const later = () => { if (due) return; due = requestAnimationFrame(() => { due = 0; mark(); }); };
  const page = q('#page'); if (page) new MutationObserver(later).observe(page, { childList: true, subtree: true });
})(typeof window !== 'undefined' ? window : globalThis);
