// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 9 Make. Print checks (overhang, rib, channel, liner) along x against the limits, the overhang by area, what the helix angle and the channel
   count do to them, true channel sections and the main dimensions. The drawing, volumes, files, mass and freeze cards are in br_make.js, the CAD parts in cad.js.
   Overhang is shown from vertical (view.js, the unit kind Ov). The results hold the roof angle from horizontal. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, T1_, T2_, cv } = C, ST = C.STAGE, mx = C.mx;
  const rowsMake = () => { const r = C.ROWS && C.ROWS.make; if (r && !r.some(x => x.k === 'gab')) r.push({ k: 'gab', lab: 'Roof gable angle', path: 'cooling.0.roof_gable_deg', kind: '', unit: '°', wk: 'channels' }); };
  rowsMake();

  /* port of server prep.channel_outline (same as the old Cooling page): floor at y = 0, roof at y = h, gable apex at the right */
  function chanOutline(w, h, gableDeg, fillet, roof) {
    const d = roof ? roof[0] : 0.5 * h * Math.tan(gableDeg * Math.PI / 180), ya = roof ? roof[1] : 0.5 * h, floor = w - 0.5 * d; if (floor - 2 * fillet <= 0) return null;
    const c = [[0, 0], [floor, 0], [floor + d, ya], [floor, h], [0, h]], rnd = new Set([0, 1, 3, 4]), pts = [];
    c.forEach((v, i) => {
      if (!rnd.has(i) || fillet <= 0) { pts.push(v); return; }
      const a = c[(i + c.length - 1) % c.length], b = c[(i + 1) % c.length], n1 = Math.hypot(a[0] - v[0], a[1] - v[1]), n2 = Math.hypot(b[0] - v[0], b[1] - v[1]), d1 = [(a[0] - v[0]) / n1, (a[1] - v[1]) / n1], d2 = [(b[0] - v[0]) / n2, (b[1] - v[1]) / n2];
      const th = Math.acos(clamp(d1[0] * d2[0] + d1[1] * d2[1], -1, 1)), L = fillet / Math.tan(th / 2), bis = [d1[0] + d2[0], d1[1] + d2[1]], bn = Math.hypot(bis[0], bis[1]), bu = [bis[0] / bn, bis[1] / bn], k = fillet / Math.sin(th / 2), cc = [v[0] + bu[0] * k, v[1] + bu[1] * k];
      const a0 = Math.atan2(v[1] + d1[1] * L - cc[1], v[0] + d1[0] * L - cc[0]), a1 = Math.atan2(v[1] + d2[1] * L - cc[1], v[0] + d2[0] * L - cc[0]); const da = ((a1 - a0 + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
      for (let j = 0; j < 8; j++) { const a_ = a0 + da * j / 7; pts.push([cc[0] + fillet * Math.cos(a_), cc[1] + fillet * Math.sin(a_)]); }
    });
    return pts;
  }

  const sec = () => { const t = T1_(), c = t && t.circuits && t.circuits[0]; return c && c.sections && !c.sections.width_mm.includes(null) ? c : null; };
  const sortSec = s0 => { const o = [...s0.x_mm.keys()].sort((a, b) => s0.x_mm[a] - s0.x_mm[b]), s = {}; for (const k in s0) s[k] = Array.isArray(s0[k]) ? o.map(i => s0[k][i]) : s0[k]; return s; };
  const chk = (pr, n) => ((pr && pr.checks) || []).find(k => k.name === n) || null;
  const idxNear = (xs, x) => { let b = 0, d = 1e18; xs.forEach((v, i) => { const e = Math.abs(v - x); if (e < d) { d = e; b = i; } }); return b; };

  /* one cross-section: two channels and the rib between, to scale, with the label lines under it */
  function sectionSVG(s, i, title, W, Hh, closeout, gable, fillet) {
    const w = s.width_mm[i], h = s.height_mm[i], tw = s.wall_mm[i], pitch = s.pitch_mm[i], H0 = tw + h + closeout, sc = Math.min((W - 24) / (2 * pitch), (Hh - 92) / H0);
    const ox = (W - 2 * pitch * sc) / 2, oy = 40, X = v => ox + v * sc, Y = v => oy + (H0 - v) * sc, metal = cv('--metal'), fluid = cv('--fluid'), ink = cv('--ink'), ink2 = cv('--ink2'), axis = cv('--axis');
    const out = chanOutline(w, h, gable, fillet, s.apex_mm && isNum(s.apex_mm[i]) ? [s.apex_mm[i], s.apex_y_mm[i]] : null);
    let g = '<rect x="' + X(0).toFixed(1) + '" y="' + Y(H0).toFixed(1) + '" width="' + (2 * pitch * sc).toFixed(1) + '" height="' + (H0 * sc).toFixed(1) + '" fill="' + metal + '" stroke="' + axis + '"/>';
    if (out) for (let r = 0; r < 2; r++) g += '<path d="' + out.map((p, j) => (j ? 'L' : 'M') + X(p[0] + r * pitch).toFixed(1) + ' ' + Y(tw + p[1]).toFixed(1)).join('') + 'Z" fill="' + fluid + '" stroke="' + ink + '" stroke-width="1"/>';
    g += '<text x="' + (W / 2) + '" y="14" text-anchor="middle" class="lab strong" fill="' + ink + '">' + title + '</text><text x="' + (W / 2) + '" y="30" text-anchor="middle" class="tick" fill="' + ink2 + '">x ' + C.mmT(s.x_mm[i], 0) + ', ' + fmt(s.n_channels[i], 0) + ' channels</text>';
    const yy = oy + H0 * sc + 14;
    g += '<text x="' + (W / 2) + '" y="' + yy + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + fmt(w, 2) + ' x ' + C.mmT(h, 2) + '</text><text x="' + (W / 2) + '" y="' + (yy + 28) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">overhang ' + fmt(90 - s.roof_deg[i], 0) + '° from vertical</text><text x="' + (W / 2) + '" y="' + (yy + 14) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">liner ' + fmt(tw, 2) + ', rib ' + C.mmT(s.rib_mm[i], 2) + '</text>';
    return '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" style="display:block">' + g + '</svg>';
  }

  /* share of the roof area at each overhang from vertical, in steps of 5 degrees */
  function histSVG(s, pr, W) {
    const L = C.overhangLimit(pr), lim = L.v, n = s.x_mm.length, nb = 18, w0 = 5, bins = Array(nb).fill(0); let over = 0, sum = 0;
    for (let i = 0; i < n; i++) { const dx = i === 0 ? s.x_mm[1] - s.x_mm[0] : i === n - 1 ? s.x_mm[n - 1] - s.x_mm[n - 2] : (s.x_mm[i + 1] - s.x_mm[i - 1]) / 2, a = 90 - s.roof_deg[i]; if (!isNum(a)) continue; const ar = Math.abs(dx) * s.width_mm[i] * s.n_channels[i]; sum += ar; if (a > lim + 1e-6) over += ar; bins[clamp(Math.floor(a / w0 + 1e-9), 0, nb - 1)] += ar; }
    const pc = bins.map(v => v / (sum || 1) * 100), mxv = Math.max(...pc) * 1.15 || 1, Hh = 180, m = { l: 44, r: 10, t: 22, b: 40 }, bw = (W - m.l - m.r) / nb, Y = v => m.t + (1 - v / mxv) * (Hh - m.t - m.b), X = v => m.l + v / 90 * (W - m.l - m.r);
    const ink = cv('--ink'), ink2 = cv('--ink2'), grid = cv('--grid'), good = cv('--s1'), bad = cv('--crit');
    let g = niceTicks(0, mxv, 3).map(t => '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="' + grid + '"/><text x="' + (m.l - 6) + '" y="' + (Y(t) + 4) + '" text-anchor="end" class="tick" fill="' + ink2 + '">' + fmt(t, 0) + '</text>').join('') + '<text x="4" y="11" class="unit" fill="' + ink2 + '">Share of the roof area, %</text>';
    pc.forEach((v, i) => { const a0 = i * w0; if (v > 0) g += '<rect x="' + (m.l + i * bw + 1).toFixed(1) + '" y="' + Y(v).toFixed(1) + '" width="' + (bw - 2).toFixed(1) + '" height="' + Math.max(1, Hh - m.b - Y(v)).toFixed(1) + '" fill="' + (a0 >= lim ? bad : good) + '"><title>' + a0 + '° to ' + (a0 + w0) + '° from vertical: ' + fmt(v, 1) + ' %</title></rect>'; });
    for (let t = 0; t <= 90; t += 15) g += '<text x="' + X(t).toFixed(1) + '" y="' + (Hh - m.b + 14) + '" text-anchor="' + (t === 90 ? 'end' : 'middle') + '" class="tick" fill="' + ink2 + '">' + t + '</text>';
    const xl = X(lim), left = lim > 60; g += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + (Hh - m.b) + '" y2="' + (Hh - m.b) + '" stroke="' + cv('--axis') + '"/><line x1="' + xl + '" x2="' + xl + '" y1="' + m.t + '" y2="' + (Hh - m.b) + '" stroke="' + bad + '" stroke-width="1.25" stroke-dasharray="5 4"/><text x="' + (xl + (left ? -6 : 6)) + '" y="' + (m.t + 10) + '"' + (left ? ' text-anchor="end"' : '') + ' class="lab" fill="' + ink + '">' + (L.set ? 'Print limit ' : 'Usual limit ') + fmt(lim, 0) + '°</text><text x="' + (m.l + (W - m.l - m.r) / 2) + '" y="' + (Hh - 3) + '" text-anchor="middle" class="unit" fill="' + ink2 + '">Overhang from vertical, degrees</text>';
    return { svg: '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" style="display:block;max-width:100%">' + g + '</svg>', over: over / (sum || 1) * 100, lim, set: L.set };
  }

  /* every size a printer has to make, with the limit of the design and the usual one of a laser powder bed (server/compute.py). SI, the roof from horizontal */
  const USUAL = { roof_min: { min: 35, unit: 'deg', label: 'Channel roof angle from horizontal, as printed', source: 'typical LPBF limit: an overhang past 55 deg from vertical needs support' }, rib_min: { min: 0.8e-3, unit: 'm', label: 'Rib between channels (normal)', source: 'typical LPBF printable floor' },
    channel_min: { min: 1.0e-3, unit: 'm', label: 'Smallest channel dimension', source: 'typical LPBF powder-removal limit' }, liner_min: { min: 0.8e-3, unit: 'm', label: 'Liner thickness', source: 'typical LPBF minimum wall' } };
  const SIZES = [['roof_min', 'Overhang', 'min_roof_deg', 'min_roof_x_mm', 'roof_min'], ['rib_min', 'Rib between channels', 'min_rib', 'min_rib_x_mm', 'rib_min'], ['rib_tip_min', 'Rib at the roof tip', 'min_rib_tip', 'min_rib_tip_x_mm', 'rib_min'], ['channel_min', 'Channel, smallest side', 'min_channel', null, 'channel_min'], ['liner_min', 'Liner thickness', 'min_liner', null, 'liner_min']];
  /* rows of the print check: { id, name, over (an angle), v, lim (as shown), used (1 = at the limit), ok: true, false or null = NOT CHECKED, x } */
  C.printRows = pr => (!pr || !pr.valid_stations ? [] : SIZES.filter(s => isNum(pr[s[2]])).map(([id, name, key, xk, lk]) => {
    const ch = (A.vars || {})['limit:' + lk], mine = ch && ch.state === 'limit' && ch.min != null, k = mine ? { min: ch.min, ok: pr[key] >= ch.min * (1 - 1e-9) } : chk(pr, id), over = id === 'roof_min', v = over ? 90 - pr[key] : pr[key], min = k && k.min != null ? k.min : null, lim = min == null ? null : over ? 90 - min : min, us = USUAL[lk].min;
    return { id, name, over, v, lim, usual: over ? 90 - us : us, used: lim == null ? null : over ? v / lim : lim / v, ok: k ? k.ok !== false : null, x: xk && isNum(pr[xk]) ? pr[xk] : null };
  }));
  const showV = (r, v) => (v == null ? '-' : r.over ? fmt(v, 0) + '°' : kd('Lmm', v, U.l === 'in' ? 3 : 2) + ' ' + ku('Lmm'));
  C.printLimitsMissing = () => { const c = sec(), pr = c && c.printability; return [...new Set(C.printRows(pr).filter(r => r.ok === null).map(r => (r.id === 'rib_tip_min' ? 'rib_min' : r.id)))]; };
  C.setPrintLimits = () => { const miss = C.printLimitsMissing(); if (!miss.length) return; const lim = Object.assign({}, engine.cfg.limits || {}); miss.forEach(k => { lim[k] = Object.assign({}, USUAL[k]); }); engine.edit({ limits: lim }); C.log('Print limits set to the usual ones of a laser powder bed: ' + miss.map(k => ({ roof_min: 'overhang', rib_min: 'rib', channel_min: 'channel', liner_min: 'liner' }[k])).join(', ') + ' (one undoable edit). Ask your printer for theirs.', 'k'); C.noteChange(); };

  /* one input of the channels over a few values: the design is worked at each. id: the task and the prefix of the hosts */
  const STUDY = C.mkStudy = {
    helix: { task: 'mk-helix', path: 'cooling.0.helix_deg', label: 'Helix angle', unit: '°', dec: 0, y: 'roof', vals: () => { const h = (engine.cfg.cooling || [{}])[0].helix_deg || 0; return [...new Set([0, 15, 30, 45, 60, +(+h).toFixed(2)])].sort((a, b) => a - b); }, now: () => (engine.cfg.cooling || [{}])[0].helix_deg || 0, off: () => ((engine.cfg.cooling || [{}])[0].helix_points ? 'The helix is given point by point' : '') },
    count: { task: 'mk-count', path: 'cooling.0.n_channels', label: 'Channels', unit: '', dec: 0, y: 'rib_tip', vals: () => { const n = (engine.cfg.cooling || [{}])[0].n_channels; return [...new Set([0.7, 0.85, 1, 1.15, 1.3].map(k => Math.max(2, Math.round(n * k))))]; }, now: () => (engine.cfg.cooling || [{}])[0].n_channels, off: () => '' }
  };
  const stTask = (k, run) => { const S = STUDY[k]; return (engine.cfg.cooling || []).length ? C.task(S.task, 'st_range', { paths: [S.path], values: S.vals(), stage: 'make' }, { run, label: S.label + ', print and cooling', stage: 'make' }) : null; };
  C.mkStudyRun = k => { const t = A.tk[STUDY[k].task]; if (t && !t.busy) delete A.tk[STUDY[k].task]; stTask(k, true); ST.make.study(k); };
  const colV = (k, v) => (v == null ? '-' : k.dp == null ? kd(k.kind, v) : fmt(KIND[k.kind] ? KIND[k.kind].to(v) : v, k.dp)), colU = k => (KIND[k.kind] ? ku(k.kind) : k.kind === 'deg' ? '°' : k.kind);

  ST.make = {
    html() {
      rowsMake(); const B = C.MK;
      return skeleton(C.coolStart.html() +
        card('sec-print', 'fig-printability', 'How much of each print limit is used', '100 % is at the limit', '<div id="prnBars"></div>', '<span id="prnWord"></span>')
        + card('sec-over', 'fig-printability', 'Overhang along the engine', 'steepest face of the channel roof, from vertical', '<div id="ch-roof"></div><div class="hint">' + C.OVER_LINE + '<span id="dirNote"></span></div>')
        + card('sec-hist', 'fig-printability', 'Overhang by area', '', '<div id="roofHist"></div><div class="hint" id="roofHistH"></div>')
        + card('sec-helix', 'channels', 'Overhang against the helix angle', 'the design worked at each angle', '<div id="st-helix"></div>')
        + card('sec-walls', 'fig-printability', 'Ribs, channels and liner along the engine', '', '<div class="sub2">Rib between channels, ' + ku('Lmm') + '</div><div id="ch-rib"></div><div class="sub2">Channel width and height, ' + ku('Lmm') + '</div><div id="ch-chw"></div><div class="sub2">Liner thickness, ' + ku('Lmm') + '</div><div id="ch-lin"></div>')
        + card('sec-count', 'channels', 'Rib against the number of channels', 'the design worked at each count', '<div id="st-count"></div>')
        + card('sec-geo', 'hand-geometry', 'Main dimensions', '', '<div id="geoTbl"></div>') + B.draw()
        + card('sec-sections', 'channels', 'Channel sections', 'true shape, square to the flow', '<div class="secs" id="secStrip"></div><div class="act"><label>Station x, ' + ku('Lmm') + ' <input type="range" id="secX" aria-label="Station along the engine" style="width:240px"></label><b id="secXv"></b></div><div id="secTbl"></div><div class="hint" id="secNote"></div>') + B.vols()
        + card('sec-mass', 'mass-volumes', 'Mass of the cooled shell', 'liner, ribs and outer wall', '<div id="massBox"></div>') + B.mass() + B.files() + B.frozen() + (C.CADP ? C.CADP.html() : '') + (C.stlCard ? C.stlCard.html() : '') + (C.stlGeoCard ? C.stlGeoCard.html() : '') + (C.FIT ? C.FIT.html() : '') + (C.BODY ? C.BODY.html() : '') + (C.MOUNT ? C.MOUNT.html() : '') + (C.ISO ? C.ISO.html() : '') + (C.ENGRAVE ? C.ENGRAVE.html() : '') + (C.MEDIA ? C.MEDIA.html() : '') + (C.PLATE ? C.PLATE.html() : ''),
        inspector() + '<div class="panelbox"><div id="results"></div></div>');
    },
    update() {
      rowsMake(); q('#banner').innerHTML = C.banner(); C.fillInspector('make'); const t = T1_(), m = C.model, c0 = sec();
      C.MK.update(); if (C.CADP) C.CADP.render(); if (C.stlCard) C.stlCard.draw(); if (C.stlGeoCard) C.stlGeoCard.draw(); if (C.FIT) C.FIT.render(); if (C.BODY) C.BODY.render(); if (C.MOUNT) C.MOUNT.render(); if (C.ISO) C.ISO.render(); if (C.HERO) C.HERO.render(); if (C.ENGRAVE) C.ENGRAVE.render(); if (C.PLATE) C.PLATE.render();
      if (!t || !m || !m.S || !c0) { const w = emptyMsg(t ? 'No channels' : 'Calculating'); ['#prnBars', '#ch-roof', '#ch-rib', '#roofHist', '#st-helix', '#st-count', '#geoTbl', '#secStrip'].forEach(x => { const e = q(x); if (e) e.innerHTML = w; }); if (t && m) this.geo(t, null); if (C.massR8) C.massR8.render(); return; }      /* no jacket: the gas side still has its dimensions */
      const pr = c0.printability, S = m.S, xr = [m.xmin, m.xmax];
      const lim = (n, k) => { const v = (A.vars || {})['limit:' + n], l = v && v.state === 'limit' && v.min != null ? v : chk(pr, n); return l && l.min != null ? l.min * (k || 1) : null; }, L = KIND.Lmm.to, rb = lim('rib_min', L(1)), rc = lim('channel_min', L(1)), rn = lim('liner_min', L(1)), O = C.overhangLimit(pr), rt = c0.sections.rib_tip_mm ? sortSec(c0.sections) : null;
      const len = a => a.map(v => L(v * 1e-3)), dl = U.l === 'in' ? 2 : 0;      /* lengths in the unit of the headings. dl: extra decimals in inches */
      const rw = pr && pr.rib_warning, rb_max = rw && rw.limit != null ? L(rw.limit) : null;
      const base = { xlo: xr[0], xhi: xr[1], sync: true, tipTitle: x => 'x ' + C.mmT(x, 1), right: 24 };
      C.chart(q('#ch-roof'), Object.assign({}, base, { h: 190, series: [{ n: 'Overhang', c: '--s1', x: S.x, y: S.roof.map(v => 90 - v), w: 2.2 }], ylo: 0, yhi: 90, yticks: [0, 15, 30, 45, 60, 75, 90], limit: { y: O.v, label: O.set ? 'Print limit ' + fmt(O.v, 0) + '°' : 'Usual limit ' + fmt(O.v, 0) + '°, not set in this design' }, shade: { y0: O.v, y1: 90, c: '--crit', op: O.set ? 0.1 : 0.05 }, unit: '° from vertical', dec: 0, xlab: 'x, mm from throat' }));
      C.chart(q('#ch-rib'), Object.assign({ h: 120, series: [{ n: 'Mid height', c: '--s3', x: S.x, y: len(S.rib) }].concat(rt ? [{ n: 'Roof tip', c: '--s7', x: rt.x_mm, y: len(rt.rib_tip_mm), dash: '5 4' }] : [], rb_max != null ? [{ n: 'Upper limit', c: '--crit', x: [m.xmin, m.xmax], y: [rb_max, rb_max], dash: '5 4' }] : []), ylo: 0, limit: rb != null ? { y: rb, label: 'Limit ' + fmt(rb, dl || 2) } : null, shade: rb != null ? { y0: 0, y1: rb, c: '--crit' } : null, dec: 1 + dl }, base, { right: 80 }));
      C.chart(q('#ch-chw'), Object.assign({ h: 130, series: [{ n: 'Width', c: '--s2', x: S.x, y: len(S.wid) }, { n: 'Height', c: '--s7', x: S.x, y: len(S.h), dash: '5 4' }], ylo: 0, limit: rc != null ? { y: rc, label: 'Limit ' + fmt(rc, 1 + dl) } : null, shade: rc != null ? { y0: 0, y1: rc, c: '--crit' } : null, dec: 1 + dl }, base, { right: 80 }));
      C.chart(q('#ch-lin'), Object.assign({ h: 130, series: [{ n: 'Liner', c: '--s4', x: S.x, y: len(S.w) }], ylo: 0, yhi: 1.6 * Math.max(rn || 0, ...len(S.w)), limit: rn != null ? { y: rn, label: 'Limit ' + fmt(rn, 1 + dl) } : null, shade: rn != null ? { y0: 0, y1: rn, c: '--crit' } : null, dec: 1 + dl, xlab: 'x, mm from throat' }, base, { right: 80 }));
      const rows = C.printRows(pr), bad = rows.filter(r => r.ok === false), open = rows.filter(r => r.ok === null);
      const solid = (engine.s.t2 && !engine.stale2() && engine.s.t2.print_3d) || null, badS = (solid || []).some(r => r.ok === false);      /* the same limits on the 3-D channel, which the cooling run checks */
      q('#prnWord').innerHTML = '<span class="st-pill">' + (bad.length || badS || pr.within_limits === false ? GL.fail + 'A limit is not met' : open.length === rows.length ? GL.idle + 'No print limits held' : open.length ? GL.warn + open.length + ' of ' + rows.length + ' NOT CHECKED' : !solid || solid.some(r => r.ok == null) ? GL.warn + 'The printed channel is not checked yet' : GL.pass + 'Every limit is met') + '</span>';
      q('#prnBars').innerHTML = rows.map(r => '<div class="mkb"><span class="mkn">' + H(r.name) + '</span><span class="mkt">' + (r.used == null ? '' : '<i style="width:' + Math.min(100, r.used / 1.25 * 100).toFixed(1) + '%;background:' + cv(r.ok === false ? '--crit' : r.used > 0.9 ? '--s4' : '--s1') + '"></i>') + '<em></em></span><b>' + (r.used == null ? GL.warn + 'NOT CHECKED' : fmt(r.used * 100, 0) + ' %') + '</b></div>').join('') + (open.length ? '<div class="hint">NOT CHECKED: the design has no limit for it. <button class="bt sm" data-plusual>Set the usual ones</button> of a laser powder bed.</div>' : '') + (rw ? '<div class="hint" style="margin-top:8px">' + (!rw.ok ? GL.warn + ' ' : '') + 'Widest rib ' + kd('Lmm', rw.max_rib) + ' ' + ku('Lmm') + ' at x ' + C.mmT(rw.x_mm, 1) + (rw.limit != null ? ' (' + (rw.set ? 'limit ' : 'usual limit ') + kd('Lmm', rw.limit) + ' ' + ku('Lmm') + (rw.set ? '' : ', UNVALIDATED') + ')' : ' (warning off)') + '. <label style="margin-left:12px"><input type="checkbox" id="ribMaxEn" ' + (rw.limit != null ? 'checked' : '') + '> Warn above</label> <input type="number" id="ribMaxVal" value="' + (rw.limit != null ? fmt(KIND.Lmm.to(rw.limit), dl || 2) : fmt(KIND.Lmm.to(rw.max_rib), dl || 2)) + '" step="any" style="width:65px" ' + (rw.limit != null ? '' : 'disabled') + '> ' + ku('Lmm') + '</div>' : '');
      const h = q('#roofHist'); if (h) { const r = histSVG(sortSec(c0.sections), pr, Math.max(280, h.clientWidth || 600)); h.innerHTML = r.svg; q('#roofHistH').textContent = fmt(r.over, 1) + ' % of the roof area is over the ' + (r.set ? 'print' : 'usual') + ' limit of ' + fmt(r.lim, 0) + '° from vertical. Area is channel width x length x number of channels.'; }
      { const e = q('#dirNote'); if (e) e.textContent = C.roofShaped() ? '' : ' The channel roof is flat in its section, so nozzle up and nozzle down give the same overhang.'; }
      this.sections(); this.geo(t, c0, pr, S); this.study('helix'); this.study('count'); if (C.massR8) C.massR8.render();
      q('#results').innerHTML = '<table class="q"><tr class="gh"><th colspan="3">Print checks</th></tr>' + rows.map(r => '<tr data-res><td class="sy">' + wk('fig-printability', H(r.name)) + (r.x != null ? '<div class="hint" style="padding:0">x ' + C.mmT(r.x, 0) + '</div>' : '') + '</td><td class="v"><b>' + showV(r, r.v) + '</b></td><td class="s s-' + (r.ok === false ? 'need' : r.ok === null ? 'idle' : 'limit') + '">' + (r.ok === false ? CHIPG.need : r.ok === null ? '' : CHIPG.limit) + '<span>' + (r.ok === null ? 'NOT CHECKED' : (r.over ? '&le; ' : '&ge; ') + showV(r, r.lim)) + '</span></td></tr>').join('')
        + (solid || []).map(r => { const s = { over: r.unit !== 'mm' }, v = x => (x == null ? null : s.over ? 90 - x : x * 1e-3); return '<tr data-res><td class="sy">' + wk('print-limits', H(s.over ? 'Overhang' : r.label)) + '<div class="hint" style="padding:0">on the 3-D channel</div></td><td class="v"><b>' + showV(s, v(r.value)) + '</b></td><td class="s s-' + (r.ok === false ? 'need' : r.ok == null ? 'idle' : 'limit') + '">' + (r.ok === false ? CHIPG.need : r.ok == null ? '' : CHIPG.limit) + '<span>' + (r.ok == null ? 'NOT CHECKED' : (s.over ? '&le; ' : '&ge; ') + showV(s, v(r.limit))) + '</span></td></tr>'; }).join('') + '</table><div class="hint">' + C.OVER_LINE + '</div>';
    },
    /* a study of one channel input: chart, table, and the values to take */
    study(k) {
      const S = STUDY[k], h = q('#st-' + k); if (!h || !h.offsetParent) return; const t = stTask(k, false), off = S.off(), put = x => { if (h._h !== x) { h._h = x; h.innerHTML = x; return true; } return false; };
      if (off) { put(emptyMsg(H(off))); return; } if (t && t.busy && !t.old) { put(C.progBox('st_range', S.label)); return; } if (t && t.err && !t.old) { put(emptyMsg(H(t.err))); return; }
      if (!t || !t.d || t.old) { put('<div class="empty">' + (t && t.superseded ? 'Cancelled. ' : t && t.old && t.d ? 'The design has changed. ' : '') + 'Not run. ' + S.vals().length + ' cooling runs, about 10 s.</div>'); return; }
      const d = t.d, cols = C.rangeColumns(d), ok = d.rows.filter(r => !r.error), now = S.now(), y = cols.find(c => c.key === S.y) || cols[0], O = C.overhangLimit(sec() && sec().printability), rl = chk(sec() && sec().printability, 'rib_min'), Y = v => (v == null ? null : KIND[y.kind] ? KIND[y.kind].to(v) : v);
      const fresh = put('<div id="st-' + k + '-c"></div><div class="tm-scroll"><table class="dt"><thead><tr><th class="n">' + S.label + (S.unit ? ', ' + S.unit : '') + '</th>' + cols.map(c => '<th class="n">' + H(c.label) + (colU(c) ? ', ' + H(colU(c)) : '') + '</th>').join('') + '<th></th></tr></thead><tbody>' + d.rows.map(r => { const me = Math.abs(r.x - now) < 1e-6; return '<tr class="' + (me ? 'sel' : '') + '"><td class="n">' + fmt(r.x, r.x % 1 ? 1 : 0) + '</td>' + (r.error ? '<td colspan="' + cols.length + '">' + H(CAE_FIX.plain(r.error)) + '</td>' : cols.map(c => '<td class="n">' + colV(c, r[c.key]) + (c.key === 'T_wg' && r.wall ? ' <span class="rg fail">over the limit</span>' : '') + '</td>').join('')) + '<td>' + (me ? 'this design' : '<button class="bt sm" data-mkuse="' + k + ':' + r.x + '">Use</button>') + '</td></tr>'; }).join('') + '</tbody></table></div>');
      if ((fresh || !q('#st-' + k + '-c svg')) && ok.length > 1) C.chart(q('#st-' + k + '-c'), { h: 170, series: [{ n: y.label, c: '--s1', x: ok.map(r => r.x), y: ok.map(r => Y(r[y.key])), w: 2 }], xlo: ok[0].x, xhi: ok[ok.length - 1].x, ylo: 0, yhi: S.y === 'roof' ? 90 : null, unit: colU(y) + (S.y === 'roof' ? ' from vertical' : ''), dec: S.y === 'roof' ? 0 : 2, right: 24, xlab: S.label + (S.unit ? ', ' + S.unit : ''), vline: { x: now, label: 'This design' }, limit: S.y === 'roof' ? { y: O.v, label: (O.set ? 'Print limit ' : 'Usual limit ') + fmt(O.v, 0) + '°' } : rl && rl.min != null ? { y: Y(rl.min), label: 'Limit' } : null, tipTitle: v => S.label + ' ' + fmt(v, 0) + S.unit });
    },
    sections() {
      const host = q('#secStrip'), c0 = sec(); if (!host || !c0) return; const s = sortSec(c0.sections); this._s = s; if (!host.offsetParent) return;
      const n = s.x_mm.length, ci = (engine.cfg.cooling || [{}])[0], co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3, fil = (ci.corner_fillet || 0) * 1e3, gab = ci.roof_gable_deg || 0;
      const nc = getComputedStyle(host).gridTemplateColumns.split(' ').length || 4, W = Math.max(150, Math.floor((host.clientWidth || 640) / nc) - 8), Hh = 170, cur = A.cursor != null ? idxNear(s.x_mm, A.cursor) : idxNear(s.x_mm, 0);
      const ix = [0, idxNear(s.x_mm, 0), n - 1], names = ['Injector end', 'Throat', 'Exit end'];
      host.innerHTML = ix.map((i, k) => '<div class="secp" data-six="' + i + '">' + sectionSVG(s, i, names[k], W, Hh, co, gab, fil) + '</div>').join('') + '<div class="secp cur" id="secCur">' + sectionSVG(s, cur, 'Station', W, Hh, co, gab, fil) + '</div>';
      const sp = ci.split_outside, nmin = Math.min(...s.n_channels), nmax = Math.max(...s.n_channels), r = q('#secX');
      if (r) { r.min = s.x_mm[0]; r.max = s.x_mm[n - 1]; r.step = 'any'; }
      q('#secNote').textContent = (sp ? 'Channels split in two between x ' + fmt(sp[0], 1) + ' and ' + C.mmT(sp[1], 1) + ': ' + fmt(nmin, 0) + ' channels become ' + fmt(nmax, 0) + '. ' : '') + 'The station follows the cursor on the picture and the charts.'; this.station(cur);
    },
    station(i) {
      const s = this._s, b = q('#secTbl'); if (!b || !s) return; const r = q('#secX'), v = q('#secXv'); if (r && document.activeElement !== r) r.value = s.x_mm[i]; if (v) v.textContent = C.mmT(s.x_mm[i], 1);
      const c = [0, idxNear(s.x_mm, 0), s.x_mm.length - 1, i], L = (k, d) => c.map(j => '<td class="n">' + kd('Lmm', s[k][j] * 1e-3, U.l === 'in' ? 3 : d) + '</td>').join(''), row = (t, x) => '<tr><td>' + t + '</td>' + x + '</tr>', N = f => c.map(j => '<td class="n">' + f(j) + '</td>').join('');
      b.innerHTML = '<div class="tm-scroll"><table class="dt"><thead><tr><th>Lengths in ' + ku('Lmm') + '</th><th class="n">Injector end</th><th class="n">Throat</th><th class="n">Exit end</th><th class="n">Station</th></tr></thead><tbody>' + row('x', N(j => kd('Lmm', s.x_mm[j] * 1e-3, 1))) + row('Radius of the hot wall', L('r_mm', 2)) + row('Channel width', L('width_mm', 2)) + row('Channel height', L('height_mm', 2)) + row('Rib', L('rib_mm', 2)) + row('Liner', L('wall_mm', 2)) + row('Channels', N(j => fmt(s.n_channels[j], 0))) + row('Flow area, all channels, mm²', N(j => fmt(s.n_channels[j] * s.area_mm2[j], 1))) + row('Overhang from vertical', N(j => fmt(90 - s.roof_deg[j], 0) + '°')) + '</tbody></table></div>';
    },
    cursor() {
      const c = q('#secCur'), s = this._s; if (!c || !s || A.stage !== 'make' || !c.offsetParent) return; const ci = (engine.cfg.cooling || [{}])[0], co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3;
      const W = c.clientWidth || 160, i = idxNear(s.x_mm, A.cursor == null ? 0 : A.cursor); c.innerHTML = sectionSVG(s, i, 'Station', W, 170, co, ci.roof_gable_deg || 0, (ci.corner_fillet || 0) * 1e3); this.station(i);
    },
    geo(t, c0, pr, S) {
      const g = t.geometry, eng = od => rTable('Engine', [['Length, injector face to exit', mx.mm(g.length * 1e3, 1), mx.umm(), 'hand-geometry'], ['Chamber, inside diameter', mx.mm(g.d_c * 1e3, 2), mx.umm(), 'contour'], ['Throat diameter', mx.mm(g.d_t * 1e3, 2), mx.umm(), 'contour'], ['Exit diameter', mx.mm(g.d_e * 1e3, 2), mx.umm(), 'contour']].concat(od ? [['Largest outside diameter, jacket', mx.mm(od, 1), mx.umm(), 'contour']] : [], [['Chamber volume to the throat', fmt(g.v_chamber * 1e6, 1), 'cm³', 'hand-geometry']]).map(r => r.concat(['idle'])));
      if (!c0) { q('#geoTbl').innerHTML = eng() + '<div class="hint">No cooling channels in this design.</div>'; return; }
      const s = sortSec(c0.sections), it = idxNear(s.x_mm, 0), ntot = s.n_channels[it] * s.area_mm2[it], co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3, od = 2 * Math.max(...s.x_mm.map((x, i) => s.r_mm[i] + s.wall_mm[i] + s.height_mm[i] + co));
      q('#geoTbl').innerHTML = eng(od)
        + rTable('Channels', [['Number', fmt(Math.min(...S.n), 0) + (Math.max(...S.n) > Math.min(...S.n) ? ' to ' + fmt(Math.max(...S.n), 0) : ''), '', 'channels'], ['Width across the channel x height at the throat', mx.mm(s.width_mm[it], 2) + ' x ' + mx.mm(s.height_mm[it], 2), mx.umm(), 'channels'], ['Liner at the throat', mx.mm(s.wall_mm[it], 2), mx.umm(), 'channels'], ['Rib at the throat', mx.mm(s.rib_mm[it], 2), mx.umm(), 'channels'],
          ['Flow area at the throat, all channels', fmt(ntot, 1), 'mm²', 'hand-geometry'], ['Largest height over width', fmt(pr.max_aspect, 2), '', 'channels'], ['Helix angle', fmt(pr.max_helix_deg, 0), '°', 'channels'], ['Largest overhang from vertical', fmt(90 - pr.min_roof_deg, 0), '°', 'fig-printability'], ['Print direction', H(String((engine.cfg.cooling || [{}])[0].build || 'nozzle_up').replace(/_/g, ' ')), '', 'channels']].map(r => r.concat(['idle'])));
    }
  };

  document.addEventListener('input', e => { if (e.target.id === 'secX') C.setCursor(+e.target.value, 'secX'); });
  document.addEventListener('click', e => { const b = e.target.closest('[data-mkuse]'); if (!b) return; const [k, v] = b.dataset.mkuse.split(':'), S = STUDY[k]; engine.edit(S.path, +v); C.log(S.label + ' ' + v + S.unit + ' was put into the design (one undoable edit).', 'k'); C.noteChange(); });
  document.addEventListener('change', e => {
    if (e.target.id !== 'ribMaxEn' && e.target.id !== 'ribMaxVal') return;
    const v = parseFloat(q('#ribMaxVal').value), lim = Object.assign({}, engine.cfg.limits || {});
    if (!q('#ribMaxEn').checked) lim.rib_max = null;
    else if (v > 0) lim.rib_max = { max: KIND.Lmm.from(v), unit: 'm', label: 'Widest rib', source: 'set on the Make page' };
    else delete lim.rib_max;
    engine.edit({ limits: lim }); C.noteChange();
  });
  C.mkViz = { sectionSVG, chanOutline, sec, sortSec, idxNear };
})(CAE);
