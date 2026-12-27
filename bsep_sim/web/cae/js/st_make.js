// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 9 Make, native. Printability along x against the limits (roof angle, rib, channel, liner), the overhang histogram, true channel
   sections (gable roof, fillet, the split span) at the ends, the throat and the cursor, geometry, exports (contour, channels, stations, DXF, zip, YAML, PicoGK
   parameters, datasheet) and the As-built / Freeze box (the Freeze button and its handler are the Test-mode code in main.js; markup unchanged). */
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

  const sec = () => { const t = T1_(), c = t && t.circuits && t.circuits[0]; return c && c.sections ? c : null; };
  const sortSec = s0 => { const o = [...s0.x_mm.keys()].sort((a, b) => s0.x_mm[a] - s0.x_mm[b]), s = {}; for (const k in s0) s[k] = Array.isArray(s0[k]) ? o.map(i => s0[k][i]) : s0[k]; return s; };
  const chk = (pr, n) => ((pr && pr.checks) || []).find(k => k.name === n) || null;
  const idxNear = (xs, x) => { let b = 0, d = 1e18; xs.forEach((v, i) => { const e = Math.abs(v - x); if (e < d) { d = e; b = i; } }); return b; };

  /* one cross-section: two channels and the rib between, to scale, with the label lines under it */
  function sectionSVG(s, i, title, W, Hh, closeout, gable, fillet) {
    const w = s.width_mm[i], h = s.height_mm[i], tw = s.wall_mm[i], pitch = s.pitch_mm[i], H0 = tw + h + closeout, sc = Math.min((W - 24) / (2 * pitch), (Hh - 78) / H0);
    const ox = (W - 2 * pitch * sc) / 2, oy = 40, X = v => ox + v * sc, Y = v => oy + (H0 - v) * sc, metal = cv('--metal'), fluid = cv('--fluid'), ink = cv('--ink'), ink2 = cv('--ink2'), axis = cv('--axis');
    const out = chanOutline(w, h, gable, fillet, s.apex_mm && isNum(s.apex_mm[i]) ? [s.apex_mm[i], s.apex_y_mm[i]] : null);
    let g = '<rect x="' + X(0).toFixed(1) + '" y="' + Y(H0).toFixed(1) + '" width="' + (2 * pitch * sc).toFixed(1) + '" height="' + (H0 * sc).toFixed(1) + '" fill="' + metal + '" stroke="' + axis + '"/>';
    if (out) for (let r = 0; r < 2; r++) g += '<path d="' + out.map((p, j) => (j ? 'L' : 'M') + X(p[0] + r * pitch).toFixed(1) + ' ' + Y(tw + p[1]).toFixed(1)).join('') + 'Z" fill="' + fluid + '" stroke="' + ink + '" stroke-width="1"/>';
    g += '<text x="' + (W / 2) + '" y="14" text-anchor="middle" class="lab strong" fill="' + ink + '">' + title + '</text><text x="' + (W / 2) + '" y="30" text-anchor="middle" class="tick" fill="' + ink2 + '">x ' + C.mmT(s.x_mm[i], 0) + ', ' + fmt(s.n_channels[i], 0) + ' channels</text>';
    const yy = oy + H0 * sc + 14;
    g += '<text x="' + (W / 2) + '" y="' + yy + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + fmt(w, 2) + ' x ' + C.mmT(h, 2) + ', roof ' + fmt(s.roof_deg[i], 0) + '°</text><text x="' + (W / 2) + '" y="' + (yy + 14) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">liner ' + fmt(tw, 2) + ', rib ' + C.mmT(s.rib_mm[i], 2) + '</text>';
    return '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" style="display:block">' + g + '</svg>';
  }

  function histSVG(s, pr, W) {
    const chkR = chk(pr, 'roof_min'), lim = chkR && chkR.min != null ? chkR.min : 35, n = s.x_mm.length, nb = 12, w0 = 5, lo0 = 30, bins = Array(nb).fill(0);
    for (let i = 0; i < n; i++) { const dx = i === 0 ? s.x_mm[1] - s.x_mm[0] : i === n - 1 ? s.x_mm[n - 1] - s.x_mm[n - 2] : (s.x_mm[i + 1] - s.x_mm[i - 1]) / 2, a = s.roof_deg[i]; if (!isNum(a)) continue; bins[clamp(Math.floor((a - lo0) / w0), 0, nb - 1)] += Math.abs(dx) * s.width_mm[i] * s.n_channels[i]; }
    const tot = bins.reduce((a, b) => a + b, 0) || 1, pc = bins.map(v => v / tot * 100), mxv = Math.max(...pc) * 1.15 || 1, Hh = 170, m = { l: 44, r: 10, t: 22, b: 40 }, bw = (W - m.l - m.r) / nb, Y = v => m.t + (1 - v / mxv) * (Hh - m.t - m.b);
    const ink = cv('--ink'), ink2 = cv('--ink2'), grid = cv('--grid'), good = cv('--s1'), bad = cv('--crit');
    let g = niceTicks(0, mxv, 3).map(t => '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="' + grid + '"/><text x="' + (m.l - 6) + '" y="' + (Y(t) + 4) + '" text-anchor="end" class="tick" fill="' + ink2 + '">' + fmt(t, 0) + '</text>').join('') + '<text x="4" y="11" class="unit" fill="' + ink2 + '">share of roof area, %</text>';
    pc.forEach((v, i) => { const a0 = lo0 + i * w0; g += '<rect x="' + (m.l + i * bw + 2).toFixed(1) + '" y="' + Y(v).toFixed(1) + '" width="' + (bw - 4).toFixed(1) + '" height="' + Math.max(0, Hh - m.b - Y(v)).toFixed(1) + '" fill="' + (a0 + w0 <= lim ? bad : good) + '"><title>' + a0 + ' to ' + (a0 + w0) + ' deg: ' + fmt(v, 1) + ' %</title></rect><text x="' + (m.l + i * bw + bw / 2).toFixed(1) + '" y="' + (Hh - m.b + 14) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + a0 + '</text>'; });
    const xl = m.l + (lim - lo0) / w0 * bw; g += '<line x1="' + xl + '" x2="' + xl + '" y1="' + m.t + '" y2="' + (Hh - m.b) + '" stroke="' + bad + '" stroke-width="1.25" stroke-dasharray="5 4"/><text x="' + (xl + 6) + '" y="' + (m.t + 10) + '" class="lab" fill="' + ink + '">Limit ' + fmt(lim, 0) + '°</text><text x="' + (m.l + (W - m.l - m.r) / 2) + '" y="' + (Hh - 3) + '" text-anchor="middle" class="unit" fill="' + ink2 + '">roof angle from horizontal, degrees</text>';
    return { svg: '<svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" style="display:block">' + g + '</svg>', under: pc.filter((_, i) => lo0 + (i + 1) * w0 <= lim).reduce((a, b) => a + b, 0), lim };
  }

  ST.make = {
    html() {
      rowsMake();
      return skeleton(
        card('sec-print', 'fig-printability', 'Printability', 'along the engine, against each print limit', '<div class="sub2">Roof angle, degrees</div><div id="ch-roof"></div><div class="sub2">Rib between channels, ' + ku('Lmm') + '</div><div id="ch-rib"></div><div class="sub2">Channel width and height, ' + ku('Lmm') + '</div><div id="ch-chw"></div><div class="sub2">Liner thickness, ' + ku('Lmm') + '</div><div id="ch-lin"></div>', '<span id="prnWord"></span>')
        + card('sec-hist', 'fig-printability', 'Overhang by area', 'share of the roof area at each angle', '<div id="roofHist"></div><div class="hint" id="roofHistH"></div>')
        + card('sec-sections', 'channels', 'Channel sections', 'true shape: gable roof, corner fillet, the split span', '<div class="secs" id="secStrip"></div><div class="hint" id="secNote"></div>')
        + card('sec-geo', 'hand-geometry', 'Geometry', 'sections, volumes', '<div id="geoTbl"></div>')
        + card('sec-mass', 'mass-volumes', 'Mass and volume', 'cooled shell, jacket, trapped IPA, purge and fill', '<div id="massBox"></div>')
        + card('sec-export', 'geo-export', 'CAD export', 'contour, channels, stations, full data', '<div class="act"><button class="bt sm" data-exp="csv:contour">Contour CSV</button><button class="bt sm" data-exp="csv:channels">Channels CSV</button><button class="bt sm" data-exp="csv:stations">Stations CSV</button><button class="bt sm" data-exp="dxf:contour">Contour DXF</button><button class="bt sm" data-exp="dxf:contour_displaced">Contour DXF, boundary-layer allowance</button><button class="bt sm" data-exp="zip:">Data zip</button><button class="bt sm" data-exp="yaml:">Design YAML</button></div><div class="act"><button class="bt sm" id="mkDs">Build the datasheet</button><span id="mkDsL" class="hint"></span><button class="bt sm" id="mkDsGo">Open Datasheet in Results</button></div><div class="hint">STL files come from CAD parts, card Design surfaces. There is no STEP export.</div>')
        + card('sec-freeze', 'as-built-file', 'As-built and Freeze', 'copies the design into Test mode', '<div id="frzBox"></div>'),
        inspector() + '<div class="panelbox"><div id="results"></div></div>');
    },
    update() {
      rowsMake(); q('#banner').innerHTML = C.banner(); C.fillInspector('make'); const t = T1_(), m = C.model, c0 = sec();
      this.freeze();
      if (!t || !m || !m.S || !c0) { q('#ch-roof').innerHTML = emptyMsg(t ? 'No channels' : 'Calculating'); return; }
      const pr = c0.printability, S = m.S, xr = [m.xmin, m.xmax];
      const lim = (n, k) => { const l = chk(pr, n); return l && l.min != null ? l.min * (k || 1) : null; }, rl = lim('roof_min'), L = KIND.Lmm.to, rb = lim('rib_min', L(1)), rc = lim('channel_min', L(1)), rn = lim('liner_min', L(1));
      const len = a => a.map(v => L(v * 1e-3)), dl = U.l === 'in' ? 2 : 0;      /* lengths in the unit of the headings. dl: extra decimals in inches */
      const base = { xlo: xr[0], xhi: xr[1], sync: true, tipTitle: x => 'x ' + C.mmT(x, 1), right: 24 };
      C.chart(q('#ch-roof'), Object.assign({ h: 104, series: [{ n: 'Roof', c: '--s1', x: S.x, y: S.roof }], ylo: 0, yhi: 90, limit: rl != null ? { y: rl, label: 'Limit ' + fmt(rl, 0) + '°' } : null, shade: rl != null ? { y0: 0, y1: rl, c: '--crit' } : null, dec: 0 }, base));
      C.chart(q('#ch-rib'), Object.assign({ h: 104, series: [{ n: 'Rib', c: '--s3', x: S.x, y: len(S.rib) }], ylo: 0, limit: rb != null ? { y: rb, label: 'Limit ' + fmt(rb, dl || 2) } : null, shade: rb != null ? { y0: 0, y1: rb, c: '--crit' } : null, dec: 1 + dl }, base));
      C.chart(q('#ch-chw'), Object.assign({ h: 112, series: [{ n: 'Width', c: '--s2', x: S.x, y: len(S.wid) }, { n: 'Height', c: '--s7', x: S.x, y: len(S.h), dash: '5 4' }], ylo: 0, limit: rc != null ? { y: rc, label: 'Limit ' + fmt(rc, 1 + dl) } : null, shade: rc != null ? { y0: 0, y1: rc, c: '--crit' } : null, dec: 1 + dl }, base, { right: 64 }));
      C.chart(q('#ch-lin'), Object.assign({ h: 112, series: [{ n: 'Liner', c: '--s4', x: S.x, y: len(S.w) }], ylo: 0, yhi: 1.6 * Math.max(rn || 0, ...len(S.w)), limit: rn != null ? { y: rn, label: 'Limit ' + fmt(rn, 1 + dl) } : null, shade: rn != null ? { y0: 0, y1: rn, c: '--crit' } : null, dec: 1 + dl, xlab: 'x, mm from throat' }, base));
      const solid = engine.s.t2 && !engine.stale2() ? engine.s.t2.print_3d : null, ok = pr.within_limits !== false && !(solid || []).some(r => r.ok === false), open = !solid || solid.some(r => r.ok == null); q('#prnWord').innerHTML = '<span class="st-pill">' + (!(pr.checks || []).length ? GL.idle + 'No print limits held' : ok && open ? GL.idle + 'The printed channel is not checked yet' : ok ? GL.pass + 'Every limit that is set is met' : GL.fail + 'A limit is not met') + '</span>';
      const h = q('#roofHist'); if (h) { const r = histSVG(sortSec(c0.sections), pr, Math.max(300, h.clientWidth || 600)); h.innerHTML = r.svg; q('#roofHistH').textContent = fmt(r.under, 1) + ' % of the roof area lies under the ' + fmt(r.lim, 0) + '° limit. Area is channel width x length x number of channels.'; }
      this.sections(); this.geo(t, c0, pr, S); if (C.massR8) C.massR8.render();
      q('#results').innerHTML = '<table class="q"><tr class="gh"><th colspan="3">Print checks</th></tr>' + (pr.checks || []).map(k => { const u = k.unit === 'm' ? 'mm' : k.unit, f = v => (v == null ? '-' : k.unit === 'm' ? kd('Lmm', v, U.l === 'in' ? 3 : 2) : fmt(v, 1)); return '<tr data-res><td class="sy">' + wk('fig-printability', H(k.label)) + (k.x_mm != null ? ' <span class="hint">x ' + C.mmT(k.x_mm, 1) + '</span>' : '') + '</td><td class="v"><b>' + f(k.value) + '</b><u>' + (k.unit === 'm' ? mx.umm() : u) + '</u></td><td class="s s-' + (k.ok === false ? 'need' : 'limit') + '">' + (k.ok === false ? CHIPG.need + '<span>Not met</span>' : CHIPG.limit + '<span>' + (k.min == null && k.max != null ? '&le; ' + f(k.max) : '&ge; ' + f(k.min)) + '</span>') + '</td></tr>'; }).join('') + ((engine.s.t2 && !engine.stale2() && engine.s.t2.print_3d) || []).map(r => '<tr data-res><td class="sy">' + wk('print-limits', H(r.label)) + ' <span class="hint">3-D channel</span></td><td class="v"><b>' + (r.value == null ? '-' : r.unit === 'mm' ? mx.mm(r.value, 2) : fmt(r.value, 1)) + '</b><u>' + (r.unit === 'mm' ? mx.umm() : r.unit) + '</u></td><td class="s s-' + (r.ok === false ? 'need' : 'limit') + '">' + (r.ok === false ? CHIPG.need + '<span>Not met</span>' : r.ok == null ? '<span>Not checked</span>' : CHIPG.limit + '<span>&ge; ' + (r.unit === 'mm' ? mx.mm(r.limit, 2) : fmt(r.limit, 1)) + '</span>') + '</td></tr>').join('') + '</table>';
    },
    sections() {
      const host = q('#secStrip'), c0 = sec(); if (!host || !c0) return; const s = sortSec(c0.sections);
      const n = s.x_mm.length, ci = engine.cfg.cooling[0], co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3, fil = (ci.corner_fillet || 0) * 1e3, gab = ci.roof_gable_deg || 0;
      const W = Math.max(150, Math.floor(((host.clientWidth || 640) - 8) / 4)), Hh = 170, cur = A.cursor != null ? idxNear(s.x_mm, A.cursor) : idxNear(s.x_mm, 0);
      const ix = [0, idxNear(s.x_mm, 0), n - 1], names = ['Injector end', 'Throat', 'Exit end'];
      host.innerHTML = ix.map((i, k) => '<div class="secp" data-six="' + i + '">' + sectionSVG(s, i, names[k], W, Hh, co, gab, fil) + '</div>').join('') + '<div class="secp cur" id="secCur">' + sectionSVG(s, cur, 'Cursor', W, Hh, co, gab, fil) + '</div>';
      const sp = ci.split_outside, nmin = Math.min(...s.n_channels), nmax = Math.max(...s.n_channels);
      q('#secNote').textContent = (sp ? 'Channels split in two between x ' + fmt(sp[0], 1) + ' and ' + C.mmT(sp[1], 1) + ': ' + fmt(nmin, 0) + ' channels become ' + fmt(nmax, 0) + '. ' : 'No split. ') + 'The cursor panel follows the station cursor. Hover a chart or the viewport.';
      this._s = s;
    },
    cursor() {
      const c = q('#secCur'), s = this._s; if (!c || !s || A.stage !== 'make') return; const ci = engine.cfg.cooling[0], co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3;
      const W = c.clientWidth || 160; c.innerHTML = sectionSVG(s, idxNear(s.x_mm, A.cursor == null ? 0 : A.cursor), 'Cursor', W, 170, co, ci.roof_gable_deg || 0, (ci.corner_fillet || 0) * 1e3);
    },
    geo(t, c0, pr, S) {
      const s = sortSec(c0.sections), it = idxNear(s.x_mm, 0), ntot = s.n_channels[it] * s.area_mm2[it];
      q('#geoTbl').innerHTML = rTable('', [['Channels, chamber to throat', fmt(Math.min(...S.n), 0) + ' to ' + fmt(Math.max(...S.n), 0), '', 'channels'], ['Channel at the throat', mx.mm(s.width_mm[it], 2) + ' x ' + mx.mm(s.height_mm[it], 2), mx.umm(), 'channels'], ['Liner at the throat', mx.mm(s.wall_mm[it], 2), mx.umm(), 'channels'], ['Rib at the throat', mx.mm(s.rib_mm[it], 2), mx.umm(), 'channels'],
        ['Flow area at the throat, all channels', fmt(ntot, 1), 'mm²', 'hand-geometry'], ['Smallest rib tip', mx.mm(pr.min_rib_tip * 1e3, 2), mx.umm(), 'channels'], ['Lowest roof angle', fmt(pr.min_roof_deg, 1), '°', 'fig-printability'], ['Largest channel aspect', fmt(pr.max_aspect, 2), '', 'channels'], ['Helix angle', fmt(pr.max_helix_deg, 0), '°', 'channels'], ['Print direction', H(String(engine.cfg.cooling[0].build || 'nozzle_up').replace(/_/g, ' ')), '', 'channels'],
        ['Engine length', mx.mm(t.geometry.length * 1e3, 1), mx.umm(), 'hand-geometry'], ['Chamber volume', fmt(t.geometry.v_chamber * 1e6, 1), 'cm³', 'hand-geometry']].map(r => r.concat(['idle']))) + '<div class="hint">Metal mass, jacket volume and trapped IPA are in Mass and volume below.</div>';
    },
    freeze() {
      const fz = A.frozen, b = q('#frzBox'); if (!b) return;
      b.innerHTML = fz ? '<div class="ro"><span>Frozen</span><b>' + H(fz.when) + '</b></div><div class="ro"><span>Hash</span><b style="font-family:var(--mono)">' + H(fz.hash.slice(0, 16)) + '</b></div><div class="act"><button class="bt sm" id="toTest">Open Test mode</button></div>' : '<div class="hint">Records the as-built design (throat, channels, liner) and copies it into Test mode. The design stays editable.</div><div class="act"><button class="bt sm def" id="freezeBtn">Freeze as built</button></div>';
    }
  };

  document.addEventListener('click', async e => {
    if (e.target.closest('#mkDsGo')) { C.setTab('results'); C.selectNode('R.5b'); }
    if (e.target.closest('#mkDs')) {
      const m = q('#mkDsL'); m.textContent = 'Building the datasheet, about 30 s'; q('#mkDs').disabled = true;
      try { const d = await engine.run('datasheet', {}); m.innerHTML = d.files && d.files.pdf ? '<a href="/files/runs/' + H(d.files.pdf) + '" download>Datasheet PDF</a>, <a href="/files/runs/' + H(d.files.html) + '" download>HTML</a>' : 'No files written'; }
      catch (er) { m.textContent = er.message; } q('#mkDs').disabled = false;
    }
  });
  C.mkViz = { sectionSVG, sec, sortSec, idxNear };
})(CAE);
