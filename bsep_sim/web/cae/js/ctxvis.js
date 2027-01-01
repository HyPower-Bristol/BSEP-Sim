// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: context visualisers. Focusing or editing an input in the stage table opens the visual that belongs to it beside the inputs (under the
   viewport) and keeps it until an input of another group is touched. The registry below maps an input key (stage:path, stage:core.name or stage:limit.name)
   to a visualiser; add one with C.cvisis.register({ id, title, keys: /regex/, station, draw(host, cv) }).  A.cv = { id, stage, row }. */
(function (C) {
  const { q, qa, H, A, cv, SY, el } = C, V = C.cvisis = { defs: [] };
  const T1 = () => engine.s.t1, T2 = () => engine.s.t2;
  V.register = d => { V.defs.push(d); return d; };
  const keyOf = (stage, r) => stage + ':' + (r.vkey || r.path || (r.multi && r.multi[0]) || (r.core ? 'core.' + r.core : r.limit ? 'limit.' + r.limit : r.k));
  V.find = (stage, r) => V.defs.find(d => d.keys.test(keyOf(stage, r)));
  const def = () => (A.cv ? V.defs.find(d => d.id === A.cv.id) : null);
  const xNow = () => (A.cursor != null ? A.cursor : 0);

  V.touch = (stage, k) => {
    if (C.views && C.views.holds(k)) return;
    const r = (C.ROWS[stage] || []).find(x => x.k === k); if (!r) return; const d = V.find(stage, r); if (!d) return;
    const same = A.cv && A.cv.id === d.id && A.cv.stage === stage; A.cv = { id: d.id, stage, row: k }; if (same) V.draw(); else V.refresh(true);
  };
  V.close = () => { A.cv = null; V.refresh(true); };

  V.refresh = rebuild => {
    const host = q('#cvis'); if (!host) return; const ic = q('#inpcol'), d = def();
    const on = d && A.cv.stage === A.stage && A.mode === 'design' && !A.emb && ic && !ic.hidden;
    if (!on) { host.hidden = true; host.dataset.id = ''; return; }
    host.hidden = false;
    if (rebuild || host.dataset.id !== d.id) {
      host.dataset.id = d.id;
      host.innerHTML = '<div class="cvh"><span>' + H(d.title) + '</span><span class="sp"></span><button class="bt sm" id="cvx-close" title="Hide">Hide</button></div><div class="cvb" id="cvb"></div>'
        + (d.station ? '<div class="cvs"><span>Station</span><input type="range" id="cvx" step="0.5"><b id="cvxl" style="min-width:74px;text-align:right"></b></div>' : '');
    }
    V.draw();
  };
  V.draw = () => {
    const d = def(), b = q('#cvb'); if (!d || !b) return; const m = C.model;
    if (d.station) { const s = q('#cvx'); if (s && m) { s.min = Math.ceil(m.xmin); s.max = Math.floor(m.xmax); s.value = xNow(); const l = q('#cvxl'); if (l) l.textContent = C.mmT(+s.value, 1); } }
    try { d.draw(b, A.cv); } catch (e) { console.error(e); b.innerHTML = '<div class="hint">Not available for this design.</div>'; }
  };
  V.bind = () => { C.onCursor(() => { const d = def(); if (d && d.station && A.cv && A.cv.stage === A.stage && !q('#cvis').hidden) V.draw(); }); };

  document.addEventListener('focusin', e => { const tr = e.target.closest && e.target.closest('#inpcol table.q[data-inp] tr[data-r]'); if (tr) V.touch(tr.closest('table').dataset.inp, tr.dataset.r); });
  document.addEventListener('click', e => {
    if (e.target.closest('#cvx-close')) { V.close(); return; }
    const tr = e.target.closest('#inpcol table.q[data-inp] tr[data-r]'); if (tr) V.touch(tr.closest('table').dataset.inp, tr.dataset.r);
  });
  document.addEventListener('input', e => { if (e.target.id === 'cvx') { C.setCursor(+e.target.value, 'cvx'); } });

  /* ------------------------------------------------ helpers ------------------------------------------------ */
  const svgW = host => Math.max(240, Math.floor((host.clientWidth || 360)));
  const wrap = (W, Hh, g) => '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '">' + g + '</svg>';
  const tx = (x, y, s, a, cls) => '<text x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" text-anchor="' + (a || 'middle') + '" class="' + (cls || 'tick') + '" fill="' + cv(cls === 'lab strong' ? '--ink' : '--ink2') + '">' + s + '</text>';
  const wait = host => { host.innerHTML = C.waitBox('Waiting for the calculation.', 'lines'); };

  /* ---- channel cross-section at the station: true shape, split, roof facets ---- */
  V.register({
    id: 'channels', title: 'Channel section', station: true, keys: /^(cooling|make):cooling\.0\.(n_channels|helix_deg|build|roof_overhang_deg|roof_gable_deg|corner_fillet|split|width|height)/,
    draw(host) {
      const mk = C.mkViz, c = mk && mk.sec(); if (!c) return wait(host);
      const s = mk.sortSec(c.sections), i = mk.idxNear(s.x_mm, xNow()), ci = (engine.cfg.cooling || [])[0] || {}, co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3;
      if (!isNum(s.width_mm[i])) { host.innerHTML = '<div class="hint">The channels do not fit with these sizes.</div>'; return; }
      host.innerHTML = mk.sectionSVG(s, i, 'Channel section', svgW(host), 200, co, ci.roof_gable_deg || 0, (ci.corner_fillet || 0) * 1e3);
      const sp = ci.split_outside; if (sp) host.insertAdjacentHTML('beforeend', '<div class="hint" style="padding:2px 0 0">Split upstream of x ' + C.mmT(sp[0] * C.model.rt, 1) + ' and downstream of ' + C.mmT(sp[1] * C.model.rt, 1) + '.</div>');
    }
  });

  /* ---- wall layers at the station: silica, liner, channel, closeout ---- */
  V.register({
    id: 'wall', title: 'Wall layers', station: true, keys: /^(cooling:(cooling\.0\.(wall|ra)|deposit\.|coating\.)|structure:structures\.closeout)/,
    draw(host) {
      const m = C.model; if (!m) return wait(host); const x = xNow(), tw = m.wallAt(x), h = m.hAt(x), co = m.shellT, sil = ((engine.cfg.deposit || {}).thickness || 0) * 1e3;
      const cg = engine.cfg.coating, ctm = cg ? cg.thickness * 1e3 : 0, btm = cg ? (cg.bond_thickness || 0) * 1e3 : 0;
      const L = [['Silica', sil, '--s5', C.umT(sil * 1e3, 0)]].concat(cg ? [['Coating', ctm, '--s4', C.umT(ctm * 1e3, 0)]].concat(btm > 0 ? [['Bond', btm, '--s2', C.umT(btm * 1e3, 0)]] : []) : []).concat([['Liner', tw, '--axis', C.mmT(tw, 2)], ['Channel', h, '--fluid', C.mmT(h, 2)], ['Closeout', co, '--metal', C.mmT(co, 2)]]);
      const W = svgW(host), Hh = 120, tot = L.reduce((a, l) => a + l[1], 0) || 1, sc = (W - 24) / tot; let xp = 12, g = '';
      const pos = []; L.forEach((l, i) => { const w = Math.max(4, l[1] * sc); g += '<rect x="' + xp.toFixed(1) + '" y="34" width="' + w.toFixed(1) + '" height="42" fill="' + (l[2].startsWith('--') ? cv(l[2]) : l[2]) + '" stroke="' + cv('--ink') + '" stroke-width=".8"/>'; pos.push({ c: xp + w / 2, t: l[0] + ' ' + l[3], up: i % 2 === 0 }); xp += w; });
      /* labels in two rows, pushed apart so thin layers keep a readable text, each joined to its layer by a leader line */
      [true, false].forEach(up => { const row = pos.filter(p => p.up === up), wd = r => r.t.length * 6.1 + 8; let edge = 4; row.forEach(r => { r.lx = Math.max(edge + wd(r) / 2, r.c); edge = r.lx + wd(r) / 2; }); let over = edge - (W - 4); for (let k = row.length - 1; k >= 0 && over > 0; k--) { const room = row[k].lx - wd(row[k]) / 2 - (k ? row[k - 1].lx + wd(row[k - 1]) / 2 : 4); const d = Math.min(over, Math.max(0, room)); row[k].lx -= d; over -= d; }
        row.forEach(r => { g += tx(r.lx, up ? 20 : 100, r.t, 'middle', 'lab') + '<path d="M' + r.c.toFixed(1) + ',' + (up ? 34 : 76) + 'L' + r.lx.toFixed(1) + ',' + (up ? 26 : 88) + '" stroke="' + cv('--axis') + '" fill="none"/>'; }); });
      host.innerHTML = wrap(W, Hh, g) + '<div class="hint" style="padding:0">Gas side on the left. Station x ' + C.mmT(x, 1) + '. Widths over the 4 px minimum are to scale.</div>';
    }
  });

  /* ---- chamber outline and nozzle contour with dimensions ---- */
  const contour = part => host => {
    const m = C.model; if (!m) return wait(host); const W = svgW(host), Hh = 170, pad = { l: 60, r: 60, t: 24, b: 30 }, cfg = engine.cfg.chamber || {};
    const sx = (W - pad.l - pad.r) / (m.xmax - m.xmin), sy = (Hh - pad.t - pad.b) / (2 * Math.max(...m.cr)), sc = Math.min(sx, sy * 1.0), cy = Hh / 2, X = x => pad.l + (x - m.xmin) * sc, Y = r => cy - r * sc;
    const seg = (a, b) => m.cx.map((x, i) => [x, m.cr[i]]).filter(p => p[0] >= a && p[0] <= b);
    const path = pts => pts.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('');
    const acc = cv('--mod'), ink = cv('--ink'), ink2 = cv('--ink2'), ch = part === 'chamber', hi = ch ? seg(m.xmin, m.xt) : seg(m.xt, m.xmax);
    let g = '<path d="' + path(seg(m.xmin, m.xmax)) + '" fill="none" stroke="' + ink + '" stroke-width="1.3"/><path d="' + path(seg(m.xmin, m.xmax).map(p => [p[0], -p[1]])) + '" fill="none" stroke="' + ink + '" stroke-width="1.3"/>';
    g += '<path d="' + path(hi) + '" fill="none" stroke="' + acc + '" stroke-width="3"/><path d="' + path(hi.map(p => [p[0], -p[1]])) + '" fill="none" stroke="' + acc + '" stroke-width="3"/>';
    g += '<path d="M' + X(m.xmin) + ' ' + cy + 'H' + X(m.xmax) + '" stroke="' + cv('--axis') + '" stroke-dasharray="10 3 2 3"/><path d="M' + X(m.xt) + ' ' + Y(m.rmax || Math.max(...m.cr)) + 'V' + Y(-(m.rmax || Math.max(...m.cr))) + '" stroke="' + cv('--axis') + '" stroke-dasharray="3 3"/>';
    const rc = m.rAt(m.xmin), re = m.rAt(m.xmax), dim = (x, r, t, a) => '<path d="M' + x + ' ' + Y(r) + 'V' + Y(-r) + '" stroke="' + ink2 + '"/>' + tx(x + (a === 'end' ? -4 : 4), cy + 4, t, a, 'tick');
    g += dim(X(m.xmin) - 6, rc, 'Ø' + fmt(2 * rc, 1), 'end') + dim(X(m.xmax) + 6, re, 'Ø' + fmt(2 * re, 1), 'start') + '<g style="paint-order:stroke;stroke:#fff;stroke-width:5px">' + tx(X(m.xt), Y(-m.rt) + 20, 'Ø' + fmt(2 * m.rt, 2) + ' throat', 'middle', 'lab') + '</g>';
    g += '<path d="M' + X(m.xmin) + ' ' + (Hh - 14) + 'H' + X(m.xmax) + '" stroke="' + ink2 + '"/>' + tx((X(m.xmin) + X(m.xmax)) / 2, Hh - 3, 'L ' + C.mmT(m.xmax - m.xmin, 0), 'middle', 'tick');
    const t1 = T1(), perf = t1 && t1.perf, a = [];
    if (ch) { if (cfg.l_star != null) a.push('L* ' + fmt(cfg.l_star, 2) + ' m'); if (cfg.contraction != null) a.push('contraction ' + fmt(cfg.contraction, 2)); if (cfg.theta_conv_deg != null) a.push('convergent ' + fmt(cfg.theta_conv_deg, 0) + '°'); }
    else { a.push('ε ' + fmt(t1 && t1.geometry && t1.geometry.eps != null ? t1.geometry.eps : (perf && perf.eps), 2)); if (cfg.theta_n_deg != null) a.push('start ' + fmt(cfg.theta_n_deg, 1) + '°'); if (cfg.theta_e_deg != null) a.push('exit ' + fmt(cfg.theta_e_deg, 1) + '°'); if (cfg.l_frac != null) a.push('length ' + fmt(cfg.l_frac, 2)); }
    g += tx(W / 2, 14, a.join(', '), 'middle', 'lab');
    host.innerHTML = wrap(W, Hh, g);
  };
  V.register({ id: 'chamber', title: 'Chamber outline', keys: /^nozzle:chamber\.(l_star|contraction|theta_conv_deg|r_cu_over_rt)/, draw: contour('chamber') });
  V.register({ id: 'nozzle', title: 'Nozzle contour', keys: /^nozzle:/, draw: contour('nozzle') });

  /* ---- liner properties against temperature (GET /api/materials/{liner}/curves): each curve inside its own held span, the liner's limit, caution and melting marked, the hot-wall peak as a line ---- */
  A.mcurves = A.mcurves || {};
  const curvesOf = name => {
    if (!name) return null; const c = A.mcurves[name]; if (c !== undefined) return c;
    A.mcurves[name] = null; fetch('/api/materials/' + encodeURIComponent(name) + '/curves?n=60').then(r => (r.ok ? r.json() : Promise.reject(new Error('no curves')))).then(d => { A.mcurves[name] = d; V.draw(); }, () => { A.mcurves[name] = false; V.draw(); });
    return null;
  };
  V.matPanels = [['k', ['k'], ['--s1']], ['strength', ['yield', 'uts'], ['--s2', '--s5']], ['E', ['E'], ['--s3']], ['thermal_strain', ['thermal_strain'], ['--s7']]];
  V.matName = { k: 'Conductivity k', yield: 'Yield', uts: 'UTS', E: 'Modulus E', thermal_strain: 'Thermal strain' };
  V.register({
    id: 'material', title: 'Liner properties against temperature', keys: /^material:/,
    draw(host) {
      const name = engine.cfg.liner, d = curvesOf(name), t2 = T2();
      if (d === false) { host.innerHTML = '<div class="hint" style="padding:10px 0">No property curves are held for this liner.</div>'; return; }
      if (!d) return wait(host);
      const L = d.limits || {}, peak = t2 && t2.summary ? (t2.summary.wall_judged_T_max != null ? t2.summary.wall_judged_T_max : t2.summary.T_wg_max) : null, cs = d.curves, all = Object.keys(cs).filter(k => ['k', 'yield', 'uts', 'E', 'thermal_strain'].includes(k) && cs[k].span[1] - cs[k].span[0] > 1e-6);
      const hi = Math.max(...[L.melt && L.melt.value, peak, ...all.map(k => cs[k].span[1])].filter(v => isFinite(v))) * 1.03, lo = Math.min(...all.map(k => cs[k].span[0]), 300);
      const kT = v => kd('T', v, 0) + ' ' + ku('T'), TX = v => KIND.T.to(v), marks = [['Peak ' + (peak != null ? kT(peak) : ''), peak, '--ink', null, 1.5], ['Limit ' + (L.T_wg_limit && L.T_wg_limit.value ? kT(L.T_wg_limit.value) : ''), L.T_wg_limit && L.T_wg_limit.value, '--crit', '5 4', 1.4], ['Caution ' + (L.T_wg_caution && L.T_wg_caution.value ? kT(L.T_wg_caution.value) : ''), L.T_wg_caution && L.T_wg_caution.value, '--s4', '5 4', 1.4], ['Melting ' + (L.melt && L.melt.value ? kT(L.melt.value) : ''), L.melt && L.melt.value, '--s5', null, 1.4]].filter(m => m[1] != null && isFinite(m[1]));
      host.innerHTML = '<div class="legend">' + marks.map(m => '<span><i style="background:' + cv(m[2]) + '"></i>' + H(m[0]) + '</span>').join('') + '</div>' + V.matPanels.map((p, i) => '<div class="sub2">' + H(p[1].map(k => V.matName[k]).join(' and ')) + '</div><div id="mc' + i + '"></div>').join('')
        + '<div class="hint" style="padding:0">' + H(C.matName(engine.cfg.liner || '')) + '. Each curve covers the span its data cover.' + (L.T_wg_limit && L.T_wg_limit.value ? '' : ' No hot-wall limit held.') + (d.missing && d.missing.length ? ' Not held: ' + H(d.missing.join(', ')) + '.' : '') + '</div>';
      V.matPanels.forEach((p, i) => {
        const hostc = q('#mc' + i, host), ks = p[1].filter(k => cs[k] && cs[k].span[1] - cs[k].span[0] > 1e-6); if (!ks.length) { hostc.innerHTML = '<div class="hint" style="padding:2px 0">Not held for this liner.</div>'; return; }
        const ys = ks.flatMap(k => cs[k].v), y0 = p[0] === 'strength' || p[0] === 'k' || p[0] === 'E' ? 0 : Math.min(...ys), y1 = Math.max(...ys) * 1.06;
        const ser = ks.map(k => ({ n: V.matName[k], c: p[2][p[1].indexOf(k)], x: cs[k].T.map(TX), y: cs[k].v, w: 2, label: false }));
        marks.forEach(m => ser.push({ n: m[0], c: m[2], x: [TX(m[1]), TX(m[1])], y: [y0, y1], dash: m[3], w: m[4], label: false }));
        C.chart(hostc, { h: 104, series: ser, xlo: TX(lo), xhi: TX(hi), ylo: y0, yhi: y1, unit: cs[ks[0]].unit, dec: p[0] === 'thermal_strain' ? 4 : 0, right: 8, xlab: i === V.matPanels.length - 1 ? ku('T') : null, sync: false, tipTitle: x => fmt(x, 0) + ' ' + ku('T') });
      });
    }
  });

  /* ---- feed pressures: waterfall, fuel and oxidiser side ---- */
  V.register({
    id: 'feed', title: 'Pressure budget', keys: /^(feed:|injector:feed\.)/,
    draw(host) {
      const t = T1(), f = t && t.feed, fv = C.feedViz; if (!f || !f.fuel || !fv) return wait(host); const t2 = T2(), cl = ((engine.cfg.cooling || [])[0] || {}).coolant, oxS = cl === (engine.cfg.operating.oxidizer || 'LOX'), jdp = t2 && t2.summary && engine.ready2() && cl !== 'WATER' ? t2.summary.jacket_dp : null, pc = t.perf.pc;
      host.innerHTML = '<div class="sub2">Fuel side</div><div id="cvwf1"></div><div class="sub2">Oxidiser side</div><div id="cvwf2"></div>';
      fv.waterfall(q('#cvwf1', host), fv.budgetItems(f.fuel, oxS ? null : jdp, pc, C.supplyBudget('fuel')).items, { unit: ku('P') + ' abs', h: 150 }); fv.waterfall(q('#cvwf2', host), fv.budgetItems(f.ox, oxS ? jdp : null, pc, C.supplyBudget('ox')).items, { unit: ku('P') + ' abs', h: 150 });
    }
  });

  /* ---- injector elements ---- */
  V.register({
    id: 'injector', title: 'Injector element', keys: /^injector:(?!structures\.)/,
    draw(host) {
      const iv = C.injViz, d = iv && iv.data(); if (!d) return wait(host); const svg = iv.elementSVG(d, svgW(host));
      host.innerHTML = svg || '<div class="hint" style="padding:8px 0">Orifice injector: ' + (d.elements || []).map(e => H(e.circuit) + ' ' + e.n_holes + ' holes, ' + C.mmT(e.d_hole_mm, 2)).join('; ') + '.</div>';
    }
  });

  /* ---- p_c, O/F: Isp against O/F at the current p_c with the design point ---- */
  V.register({
    id: 'perf', title: 'Isp against O/F', keys: /^combustion:(core\.(pc|of|thrust|d_t|mdot)|operating\.)/,
    draw(host) {
      const t = C.swOf(); if (!t || !t.d || !t.d.optimum) return wait(host);      /* the one O/F sweep of the app: a second one with a span of its own would push it out, and each would start the other again */
      const ps = engine.cfg.operating.pc / 1e5, ser = C.sweepSeries(t.d, 'of', 'isp_amb_eff', C.SCOL).find(s => Math.abs(s.k - ps) < 0.5) || C.sweepSeries(t.d, 'of', 'isp_amb_eff', C.SCOL)[0]; if (!ser || !T1()) return wait(host);      // no result yet: a design has just been opened
      const p = T1().perf; host.innerHTML = '<div id="cvch"></div>';
      C.chart(q('#cvch', host), { h: 160, series: [{ n: C.barT(ser.k, 0, '(abs)'), c: '--s1', x: ser.x, y: ser.y, w: 2 }], unit: 's', dec: 0, xlab: 'O/F', right: 60, mark: { x: p.of, y: p.isp_sl, label: fmt(p.isp_sl, 1) + ' s' }, tipTitle: x => 'O/F ' + fmt(x, 2) });
    }
  });
})(CAE);
