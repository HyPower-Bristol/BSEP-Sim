// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: heat-load basis selector on Cooling (beside Gas-side scale). Each option is a config patch applied with engine.edit, so the page reruns
   and Undo works. The roughness block is never touched. A basis other than the design is marked as a what-if until "Make this the design" is pressed. The same
   patches are used by the thermocouple bands (r8_tc.js) through C.heat.patches(). Names follow the Three fires menu (st_structure.js). */
(function (root) {
  const C = root.CAE || {};
  const JPL = 'data/gas_side/jpl_throat_sa_barrel_2026-12-17.csv', SCALE_23 = 0.247;
  /* heat tables carried to another chamber: shown beside the basis while the table is in use */
  const TABLE_NOTES = [['tca_cfd_B', 'UNVALIDATED for combustion gas. SA CFD on the contraction 7 chamber, injector face to cylinder end, then the carried JPL measured throat rows. First 4 mm mesh-dependent.'], ['tca/', 'UNVALIDATED off the contraction 5 chamber (carried by position).']];
  const grab = cfg => { const g = cfg.gas_side || {}; return { scale: g.scale == null ? 1 : g.scale, table: g.ratio_table || null, model: g.model || 'bartz', deposit: cfg.deposit && cfg.deposit.thickness ? JSON.parse(JSON.stringify(cfg.deposit)) : null }; };
  /* id, menu label, headline name, hover text, patch builder. "No silica layer" takes the layer away and changes nothing else: it asks whether the wall
     holds when the layer does not form. The measured-nozzle table is another gas side and says so. */
  const OPTS = [
    { id: 'design', lab: 'As in this design', name: 'design heat load', tip: 'The heat load and the silica layer of this design.', p: d => d },
    { id: 'nosilica', lab: 'No silica layer', name: 'no silica layer', tip: 'The heat load of this design without the silica layer: the wall if the layer does not form.', when: d => !!d.deposit, p: d => ({ scale: d.scale, table: d.table, model: d.model, deposit: null }) },
    { id: 'jpl', lab: 'Measured nozzle, no silica layer', name: 'measured nozzle table', tip: 'Heat flux over Bartz measured on a heated-air nozzle (JPL TR 32-415), scale 1, no silica layer. It lowers the heat at the throat, so it is not a test of the missing layer. Unvalidated for combustion gas.', p: d => ({ scale: 1, table: JPL, model: 'bartz', deposit: null }) },
    { id: 'less', lab: '2.3x less heat', name: '2.3x less heat', tip: 'Bartz scaled by 0.247, no table, no silica layer: the heat load the held R2S regen fires implied.', p: d => ({ scale: SCALE_23, table: null, model: 'bartz', deposit: null }) },
    { id: 'integral', lab: 'Integral boundary layer', name: 'integral boundary layer', tip: 'Integral boundary-layer march from the injector face (A1), no table. Unvalidated at the injector end.', p: d => ({ scale: d.scale, table: null, model: 'integral', deposit: d.deposit }) }];
  /* the choices of a design (grab(cfg)); a design without a layer has no choice that takes it away */
  const patchesOf = d => OPTS.filter(o => !o.when || o.when(d)).map(o => ({ id: o.id, lab: o.lab, name: o.name, patch: o.p(d) }));
  if (typeof module !== 'undefined' && module.exports) { module.exports = { grab, patchesOf }; return; }
  const { q, H, A, GL, wk, wki } = C, H_ = A.hl = { base: null, patch: null, name: null };
  const design = () => { if (H_.base !== engine.base) { H_.base = engine.base; H_.patch = grab(engine.base || {}); H_.name = null; } return H_.patch; };
  const patches = () => patchesOf(design());
  const same = (a, b) => Math.abs(a.scale - b.scale) < 1e-6 && a.table === b.table && a.model === b.model && !!a.deposit === !!b.deposit && (!a.deposit || a.deposit.thickness === b.deposit.thickness);
  const current = () => { const c = grab(engine.cfg || {}), p = patches().find(o => same(c, o.patch)); return p ? p.id : 'custom'; };
  const nameNow = () => { const id = current(); if (id === 'custom') return 'edited heat load'; if (id === 'design') return 'design heat load' + (H_.name ? ' (' + H_.name + ')' : ''); return OPTS.find(o => o.id === id).name + ', what-if'; };
  const apply = id => {
    const o = patches().find(x => x.id === id); if (!o) return; const p = o.patch;
    engine.s.lastEdit.path = null;      /* each choice is its own step of Undo, also when two come within a second */
    engine.edit({ 'gas_side.scale': p.scale, 'gas_side.ratio_table': p.table, 'gas_side.model': p.model, 'gas_side.ratio_smooth': id === 'design' && !!((engine.base || {}).gas_side || {}).ratio_smooth, deposit: p.deposit ? JSON.parse(JSON.stringify(p.deposit)) : null });
    C.log('Heat-load basis: ' + o.lab + (id === 'design' ? '' : ' (what-if)') + '.', 'k');
  };
  const makeDesign = () => { const id = current(); if (id === 'custom' || id === 'design') return; const c = patches().find(o => o.id === id); H_.patch = JSON.parse(JSON.stringify(c.patch)); H_.name = c.name; C.log('Heat-load basis ' + c.lab + ' is now the design.', 'k'); C.pageRefresh(); };

  let heatLoadCache = null;
  const fetchHeatLoads = () => {
    if (heatLoadCache) return;
    api('GET', '/api/heatloads').then(res => {
      if (res && res.heat_loads) { heatLoadCache = res.heat_loads; C.pageRefresh(); }
    }).catch(() => {});
  };

  /* ---- the row ---- */
  const cell = () => {
    const cur = current();
    const radios = patches().map(o => '<div class="hlr"><label class="hlo" title="' + H(OPTS.find(x => x.id === o.id).tip) + '"><input type="radio" name="hl" data-hl="' + o.id + '"' + (o.id === cur ? ' checked' : '') + '> ' + H(o.lab) + '</label>' + wki('heat-load') + '</div>').join('');
    const tag = cur === 'design' ? '' : cur === 'custom' ? '<div class="hint hlt">Edited by hand: scale, table, model or silica layer differ from every option.</div>'
      : '<div class="hint hlt">What-if. <button class="bt sm" data-hlapply>Make this the design</button> <button class="bt sm" data-hlback>Back to design</button></div>';
    const tb = grab(engine.cfg || {}).table, un = tb && TABLE_NOTES.find(n => tb.includes(n[0])), note = un ? '<div class="hint hlt" title="' + H(tb) + '">Heat table ' + H(tb.split('/').pop()) + ': ' + H(un[1]) + '</div>' : '';
    let plotHtml = '';
    if (tb) {
      if (!heatLoadCache) {
        fetchHeatLoads();
        plotHtml = '<div class="hint hlt">Loading heat table data...</div>';
      } else {
        const hlData = heatLoadCache.find(h => h.ratio_table === tb);
        if (hlData && hlData.x_over_rt && hlData.h_ratio) {
          const xs = hlData.x_over_rt, ys = hlData.h_ratio, offs = hlData.off || [], sm = offs.length ? hlData.h_smooth : null;
          const nOff = offs.length;
          const minX = Math.min(...xs), maxX = Math.max(...xs);
          const minY = Math.min(...ys, ...(sm || [])), maxY = Math.max(...ys, ...(sm || []));
          const dx = maxX - minX || 1, dy = maxY - minY || 1;
          const W = 300, H_svg = 130, pad = 15;
          const tx = x => pad + (x - minX) / dx * (W - 2 * pad);
          const ty = y => H_svg - pad - (y - minY) / dy * (H_svg - 2 * pad);
          const rawPts = xs.map((x, i) => `${tx(x).toFixed(1)},${ty(ys[i]).toFixed(1)}`).join(' ');
          const rawLine = `<polyline fill="none" stroke="currentColor" stroke-width="1" opacity="0.5" points="${rawPts}" />`;
          const smLine = sm && sm.length === xs.length ? `<polyline fill="none" stroke="var(--s2)" stroke-width="1.5" stroke-dasharray="3,3" points="${xs.map((x, i) => `${tx(x).toFixed(1)},${ty(sm[i]).toFixed(1)}`).join(' ')}" />` : '';
          const dots = xs.map((x, i) => {
            const isOff = offs.includes(i);
            return `<circle cx="${tx(x).toFixed(1)}" cy="${ty(ys[i]).toFixed(1)}" r="${isOff ? '3' : '1'}" fill="${isOff ? 'var(--crit)' : 'currentColor'}" />`;
          }).join('');
          const cap = nOff === 1 ? '1 point sits off its neighbours' : nOff > 1 ? nOff + ' points sit off their neighbours' : 'No point sits off its neighbours';
          const chk = nOff > 0 ? `<label style="display:inline-flex;align-items:center;gap:4px;margin-top:4px;"><input type="checkbox" style="width:auto;margin:0" data-hl-smooth ${((engine.cfg || {}).gas_side || {}).ratio_smooth ? 'checked' : ''}> Use the smoothed line</label>` : '';
          plotHtml = `<div style="margin-top:6px;max-width:200px;white-space:normal;text-align:left;"><div style="font-size:11px">Table over Bartz, ${minY.toFixed(2)} to ${maxY.toFixed(2)}, along x / r<sub>t</sub> ${minX.toFixed(1)} to ${maxX.toFixed(1)}</div><svg viewBox="0 0 ${W} ${H_svg}" style="width:100%;height:auto;">${rawLine}${dots}${smLine}</svg><div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-top:2px;font-size:11px;"><span>${cap}</span>${chk}</div></div>`;
        }
      }
    }
    return '<div class="hlset">' + radios + '</div>' + note + plotHtml + tag;
  };
  const row = { k: 'hl', lab: 'Heat-load basis', wk: 'heat-load', html: cell };
  const rows = C.ROWS.cooling, i = rows.findIndex(r => r.k === 'sc'); if (i >= 0) rows.splice(i + 1, 0, row);

  document.addEventListener('change', e => { const t = e.target.closest && e.target.closest('input[data-hl]'); if (t && t.checked) { t.blur(); apply(t.dataset.hl); return; }
    const sm = e.target.closest && e.target.closest('input[data-hl-smooth]');
    if (sm) { sm.blur(); engine.edit({ 'gas_side.ratio_smooth': sm.checked }); C.log(sm.checked ? 'The smoothed heat table is used.' : 'The heat table is used as given.', 'k'); }
  });
  document.addEventListener('click', e => {
    if (e.target.closest('[data-hlapply]')) makeDesign();
    else if (e.target.closest('[data-hlback]')) apply('design');
  });

  /* ---- headline in the stage pill: Pass, 12 K under 1,255 K (design heat load) ---- */
  C.heatHead = sg => {
    if (C.cases && C.cases.transient()) return null;      // the pill then says what the case says, not the steady margin
    if (A.stage !== 'cooling' || !sg || !['pass', 'fail'].includes(sg.status)) return null;
    const t2 = engine.s.t2, L = C.limitK(); if (!t2 || !t2.summary) return null;
    const T = C.wallT(t2), nm = nameNow(); let txt;
    if (isFinite(T) && isFinite(L) && L) { const over = T > L; txt = sg.status === 'fail' && !over && sg.why ? 'Fail: ' + sg.why : (over || sg.status === 'fail' ? 'Fail' : 'Pass') + ', ' + kd('dT', Math.abs(T - L), 0) + ' ' + ku('dT') + (over ? ' over ' : ' under ') + kd('T', L, 0) + ' ' + ku('T'); }
    else txt = sg.status === 'pass' ? 'Pass' : 'Fail: ' + String(sg.why).replace(/^FAIL: /, '');
    return txt + ' (' + nm + ')';
  };
  /* per-station roof table: the single roof angle rows would show a value the printed channels do not use */
  const roofTable = () => { const p = ((engine.cfg && engine.cfg.cooling) || [])[0]; const t = p && p.roof_overhang_points; return Array.isArray(t) && t.length ? t.map(v => v[1]).filter(Number.isFinite) : null; };
  /* Make shows overhang from vertical (view.js, the unit kind Ov) */
  const overRow = { k: 'roofps', lab: 'Overhang, as printed', wk: 'fig-printability', html: () => { const a = roofTable(); return a ? 'per station, ' + (90 - Math.max(...a)).toFixed(1) + '-' + (90 - Math.min(...a)).toFixed(1) + '° from vertical' : ''; }, hide: () => !roofTable() };
  [['cooling', 'roof'], ['make', 'ov'], ['make', 'gab']].forEach(([st, k]) => {
    const rows = C.ROWS[st]; if (!rows) return; const r = rows.find(x => x.k === k); if (!r) return;
    const h0 = r.hide; r.hide = () => !!roofTable() || (h0 ? h0() : false);
    if (k !== 'gab') rows.splice(rows.indexOf(r) + 1, 0, Object.assign({}, overRow));
  });
  C.heat = { patches, current, apply, nameNow };
})(typeof window !== 'undefined' ? window : globalThis);
