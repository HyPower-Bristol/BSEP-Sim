// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: buttons shared by the stage pages: the three-fire run, a structures block for a design without one, the exports, Freeze and Test mode.
   The pages themselves are in st_structure.js, st_inj.js, st_feed.js, st_igniter.js, st_make.js and st_vehicle.js. */
(function (C) {
  const { q, A } = C, ST = C.STAGE;

  C.runFires = () => { const e = q('#tfCase'), cs = e ? e.value : (C.stx && C.stx.tfCase) || 'asis', t = A.tk.tf; if (t && !t.busy) delete A.tk.tf; C.task('tf', 'three_fires', { case: cs }, { run: true, label: 'Three fires (' + cs + ')', stage: 'structure' }); ST.structure.tf(); };
  document.addEventListener('click', e => {
    if (e.target.closest('#tfRun')) { C.runFires(); }
    if (e.target.closest('#addSt')) { engine.edit('structures', { closeout_thickness: 0.001, tensile_condition: 'wrought_Haynes_plate', modulus_condition: 'wrought_SM_T4', expansion_condition: 'wrought_Haynes' }); C.noteChange(); }
  });

  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-exp]'); if (b) { const [f, w] = b.dataset.exp.split(':'); try { await download('/api/export/' + f, Object.assign(engine.body(), w ? { what: w } : {}), designName() + (w ? '_' + w : '') + '.' + (f === 'zip' ? 'zip' : f)); C.log('Exported ' + f + (w ? ' ' + w : ''), 'k'); } catch (er) { C.log(er.message, 'e'); } }
    if (e.target.closest('#freezeBtn')) C.freeze(); if (e.target.closest('#toTest')) C.setMode('test');
  });
})(CAE);
