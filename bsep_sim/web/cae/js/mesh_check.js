// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: "Check the mesh" beside the results that depend on one: the cooling run (station count), the FE wall cell and the 3-D sector. The server task
   'mesh_check' solves each on three meshes and judges it with a grid convergence index. A host is <div class="meshchk" data-mesh="march|wall|sector">. */
(function (C) {
  const { H, GL, A } = C;
  const KINDS = { march: ['Cooling run on three station counts', 'a few seconds', 'cooling'], wall: ['Wall cell on three meshes', 'about 10 s', 'structure'], sector: ['3-D sector on three meshes', 'about 1 min', 'structure'] };
  const WORD = { settled: ['pass', 'ok', 'Settles'], not_yet: ['warn', 'stl', 'Converging, not close enough yet'], unclear: ['warn', 'stl', 'Unclear: not shown to settle'], not_settling: ['fail', 'bad', 'Does not settle'] };
  const id = w => 'mesh-' + w;
  const params = w => { const x = w === 'wall' ? C.stx && C.stx.feX : w === 'sector' ? parseFloat((document.getElementById('s3x') || {}).value) : null; return isNum(x) ? { what: w, x_mm: w === 'sector' && U.l === 'in' ? x * 25.4 : x } : { what: w }; };
  /* a value and a difference of a quantity, in the units on the screen */
  const val = (r, v) => r.unit === 'K' ? fmt(KIND.T.to(v), 2) + ' ' + ku('T') : r.unit === 'Pa' ? fmt(KIND.P.to(v), 3) + ' ' + ku('P') : fmt(v, 1) + ' ' + r.unit;
  const diff = (r, v) => r.unit === 'K' ? fmt(KIND.dT.to(v), 2) + ' ' + ku('dT') : r.unit === 'Pa' ? fmt(KIND.P.to(v), 4) + ' ' + ku('P') : fmt(v, 2) + ' ' + r.unit;
  const result = d => '<div class="banner ' + WORD[d.verdict][1] + '">' + GL[WORD[d.verdict][0]] + '<span><b>' + WORD[d.verdict][2] + '.</b> ' + (d.what === 'march' ? '' : 'Station at x ' + C.mmT(d.x_mm, 1) + '. ') + 'This judges the mesh only. It says nothing about whether the model is right.</span></div>'
    + d.quantities.map((r, i) => '<div class="sub2">' + GL[WORD[r.verdict][0]] + ' ' + H(r.name) + '</div><div class="tm-scroll"><table class="dt"><thead><tr>' + d.levels.map(l => '<th class="n">' + H(l.label) + (l.shown ? ', as shown' : '') + '</th>').join('') + '</tr></thead><tbody><tr>' + r.values.map(v => '<td class="n">' + val(r, v) + '</td>').join('') + '</tr></tbody></table></div><div id="ch-mesh-' + d.what + i + '"></div><div class="hint">' + H(r.message[0].toUpperCase() + r.message.slice(1)) + '. Last change ' + diff(r, r.values[2] - r.values[1]) + (r.band == null ? '' : ', error band of the finest mesh ' + diff(r, r.band) + ' (settled under ' + diff(r, r.tolerance) + '), observed order ' + (r.order == null ? 'none' : fmt(r.order, 2)) + ', zero mesh size ' + val(r, r.extrapolated)) + '.</div>').join('')
    + (d.note ? '<div class="hint">Stress NOT CHECKED: ' + H(d.note) + '</div>' : '') + '<div class="hint">Grid convergence index of Celik and others, J. Fluids Eng. 130 (2008) 078001, safety factor 1.25.</div>';
  const chart = (d) => d.quantities.forEach((r, i) => {
    const host = document.getElementById('ch-mesh-' + d.what + i); if (!host) return;
    const k = r.unit === 'Pa' ? 1e-5 : 1, x = d.levels.map(l => l.h), y = r.values.map(v => v * k), ser = [{ n: 'Value', c: '--s1', x, y, w: 2, label: false }];
    if (r.extrapolated != null) ser.push({ n: 'Zero mesh size', label: false, c: '--ink2', x: [0, x[0]], y: [r.extrapolated * k, r.extrapolated * k], dash: '5 4', w: 1.2 });
    C.chart(host, { h: 130, ml: 66, series: ser, marks: x.map((v, j) => ({ x: v, y: y[j], label: '' })), xlo: 0, xhi: x[0] * 1.05, unit: r.unit === 'K' ? C.uT() : r.unit === 'Pa' ? 'bar' : r.unit, dec: r.unit === 'Pa' ? 3 : 2, right: 12, xlab: 'mesh size, 1 is the finest' + (r.extrapolated == null ? '' : '. Dashed: zero mesh size'), tipTitle: v => 'mesh size ' + fmt(v, 2) });
  });
  const draw = () => document.querySelectorAll('.meshchk').forEach(h => {
    const w = h.dataset.mesh, t = C.fresh(id(w), params(w)), old = A.tk[id(w)], busy = !!(t && t.busy);
    let body = '';
    if (busy) body = C.progBox('mesh_check', KINDS[w][0]);
    else if (t && t.d) body = result(t.d);
    else if (t && t.err) body = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>';
    else if (t && t.superseded) body = '<div class="hint">Cancelled. NOT CHECKED.</div>';
    else if (old) body = '<div class="hint">The last mesh check was for other inputs. Run it again.</div>';
    const key = engine.key() + body + h.clientWidth + U.l + C.uT() + ku('P');
    if (h._key === key) return; h._key = key;
    h.innerHTML = '<div class="act"><button class="bt sm" data-meshrun="' + w + '"' + (busy ? ' disabled' : '') + '>Check the mesh</button><span class="hint">' + KINDS[w][0] + ', ' + KINDS[w][1] + '</span></div>' + body;
    if (t && t.d && !busy) chart(t.d);
  });
  C.meshDraw = draw;
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-meshrun]'); if (!b) return; const w = b.dataset.meshrun;
    delete A.tk[id(w)]; C.task(id(w), 'mesh_check', params(w), { run: true, label: KINDS[w][0], stage: KINDS[w][2], done: () => draw() }); draw();
  });
})(CAE);
