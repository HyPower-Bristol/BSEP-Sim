// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stages 3 Material and 4 Cooling (new style). */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, CHIPW, A, wk, cap, rTable, card, chartCard, skeleton, inspector, emptyMsg, busyNote, SCOL, T1_, T2_ } = C, ST = C.STAGE;

  /* ===================================================== 3 Material ===================================================== */
  ST.material = {
    html: () => skeleton(
      card('sec-assign', 'liner', 'Assigned materials', 'what each part is made of', '<div id="assignTbl"></div>')
      + card('sec-library', 'liner-registry', 'Library', 'held property sets', '<div id="libTbl" style="max-height:330px;overflow:auto"></div>') + C.BM.html(),
      inspector() + '<div class="panelbox"><div id="results"></div></div>'),
    update() {
      q('#banner').innerHTML = C.banner(); C.fillInspector('material');
      C.BM.draw(); const mats = A.materials || [], cur = engine.cfg.liner || 'IN718', mm = mats.find(m => m.name === cur), t = T1_(), lim = t && t.limit_defs && t.limit_defs.T_wg_max;
      const cool = (engine.cfg.cooling || [])[0] || {};
      const row = (reg, mat, st) => '<tr><td class="sy">' + wk('liner', reg) + '</td><td class="v" style="text-align:left"><b>' + H(mat) + '</b></td><td class="s s-' + st + '">' + (st === 'need' ? GL.warn + '<span>Not assigned</span>' : '<span>Assigned</span>') + '</td></tr>';
      q('#assignTbl').innerHTML = '<table class="q">' + row('Liner', cur ? C.matName(cur) : 'none', cur ? 'solve' : 'need') + row('Closeout and shell', cur ? C.matName(cur) + ' (same as the liner)' : 'none', cur ? 'solve' : 'need') + row('Coolant', cool.coolant || 'none', cool.coolant ? 'solve' : 'need') + '<tr><td class="sy">' + wk('liner', 'Injector plate') + '</td><td class="v" style="text-align:left"><b>not modelled</b></td><td class="s s-need">' + GL.warn + '<span>Not assigned</span></td></tr></table><div class="hint">The injector plate has no material in the model. It is drawn in the warning colour.</div>';
      q('#libTbl').innerHTML = '<table class="q"><tr class="gh"><th>Material</th><th style="text-align:right">Thermal</th><th style="text-align:right">Structural</th><th style="text-align:right">T<sub>wg</sub> limit, ' + ku('T') + '</th><th style="text-align:right">Melts, ' + ku('T') + '</th><th></th></tr>' + mats.map(m => '<tr class="pickrow" data-brgo="3.1/' + H(m.name) + '" tabindex="0" style="cursor:pointer;' + (m.name === cur ? 'background:var(--band)' : '') + '"><td class="sy" style="width:auto">' + H(C.matName(m.name)) + '</td><td class="v">' + (m.thermal_complete ? 'held' : '<span style="color:var(--st-need)" title="The steady march needs only conductivity; the transient also needs density and specific heat.">no ' + H((m.thermal_missing || []).join(', ')) + '</span>') + '</td><td class="v">' + (m.structural_complete ? 'held' : 'no data') + '</td><td class="v">' + (m.T_wg_limit != null ? kd('T', m.T_wg_limit, 0) : 'no source') + '</td><td class="v">' + (m.T_melt ? kd('T', m.T_melt, 0) : '-') + '</td><td>' + (m.name === cur ? 'in use' : '<button class="bt sm" data-matuse="' + H(m.name) + '">Use</button>') + '</td></tr>').join('') + '</table>';
      q('#results').innerHTML = rTable('Selected liner', [['Hot-wall limit', mm && mm.T_wg_limit != null ? kd('T', mm.T_wg_limit, 0) : (lim && isNum(lim.max) ? kd('T', lim.max, 0) : 'none'), ku('T'), 'wall-limit'], ['Caution', mm && mm.T_wg_caution ? kd('T', mm.T_wg_caution, 0) : '-', ku('T'), 'liner-limit'], ['Melting', mm && mm.T_melt ? kd('T', mm.T_melt, 0) : '-', ku('T'), 'liner-limit'], ['Thermal data', mm ? (mm.thermal_complete ? 'held' : 'no ' + (mm.thermal_missing || []).join(', ')) : '-', '', 'liner-registry'], ['Structural data', mm ? (mm.structural_complete ? 'held' : 'no data for ' + (mm.structural_missing || []).join(', ')) : '-', '', 'liner-registry'], ['Oxygen', mm && mm.aluminium ? 'ignition hazard' : 'rated', '', 'liner-oxygen']]);
    }
  };

  /* ===================================================== 4 Cooling ===================================================== */
  function sectionSVG(x) {
    const m = C.model, S = m && m.S; if (!S) return '<div class="empty">No channels</div>';
    const g = k => C.interp(S.x, S[k], x), r = m.rAt(x), w = m.wallAt(x), h = m.hAt(x), n = Math.round(g('n')), wid = g('wid'), shell = m.shellT;
    const R = r + w + h + shell, sc = 92 / R, cx = 108, cy = 104, P = (rr, a) => [cx + rr * sc * Math.cos(a), cy - rr * sc * Math.sin(a)];
    const ring = (r0, r1, f) => '<path fill-rule="evenodd" d="M' + (cx + r1 * sc) + ',' + cy + 'A' + r1 * sc + ',' + r1 * sc + ' 0 1 0 ' + (cx - r1 * sc) + ',' + cy + 'A' + r1 * sc + ',' + r1 * sc + ' 0 1 0 ' + (cx + r1 * sc) + ',' + cy + 'ZM' + (cx + r0 * sc) + ',' + cy + 'A' + r0 * sc + ',' + r0 * sc + ' 0 1 1 ' + (cx - r0 * sc) + ',' + cy + 'A' + r0 * sc + ',' + r0 * sc + ' 0 1 1 ' + (cx + r0 * sc) + ',' + cy + 'Z" fill="' + f + '" stroke="#333" stroke-width=".6"/>';
    let s = ring(r, r + w + h + shell, C.cv('--mat'));
    const rm = r + w + h / 2, half = Math.min(Math.PI / n * 0.9, wid / 2 / (r + w) );
    for (let i = 0; i < n; i++) { const a = 2 * Math.PI * i / n + Math.PI / n, a0 = a - half, a1 = a + half, ri = r + w, ro = r + w + h, p1 = P(ri, a0), p2 = P(ro, a0), p3 = P(ro, a1), p4 = P(ri, a1); s += '<path d="M' + p1 + 'L' + p2 + 'A' + ro * sc + ',' + ro * sc + ' 0 0 0 ' + p3 + 'L' + p4 + 'A' + ri * sc + ',' + ri * sc + ' 0 0 1 ' + p1 + 'Z" fill="' + C.cv('--fluid') + '" stroke="#333" stroke-width=".6"/>'; }
    return '<svg width="216" height="208" viewBox="0 0 216 208">' + s + '<circle cx="' + cx + '" cy="' + cy + '" r="' + r * sc + '" fill="#f5f6f8" stroke="#333" stroke-width=".8"/></svg>';
  }
  /* on the pages that size the channels: one whole channel with a rib on each side, to scale, with the sizes marked on it */
  function nearSection(x, W) {
    const mk = C.mkViz, c = mk && mk.sec(); if (!c) return ''; const s = mk.sortSec(c.sections), i = mk.idxNear(s.x_mm, x), ci = (engine.cfg.cooling || [])[0] || {}, w = s.width_mm[i]; if (!isNum(w)) return '<div class="hint">The channels do not fit with these sizes.</div>';
    const h = s.height_mm[i], tw = s.wall_mm[i], rib = s.rib_mm[i], co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3, H0 = tw + h + co, cv = C.cv, ink = cv('--ink'), hot = cv('--crit');
    const x0 = -rib - 0.3 * w, x1 = w + rib + 0.3 * w, ML = 114, MR = 106, top = 46, sc = Math.min((W - ML - MR) / (x1 - x0), 185 / H0), ox = ML + (W - ML - MR - (x1 - x0) * sc) / 2, X = v => +(ox + (v - x0) * sc).toFixed(1), Y = v => +(top + (H0 - v) * sc).toFixed(1), L = X(x0), R = X(x1), Hh = Y(0) + 24;
    const out = mk.chanOutline(w, h, ci.roof_gable_deg || 0, (ci.corner_fillet || 0) * 1e3, s.apex_mm && isNum(s.apex_mm[i]) ? [s.apex_mm[i], s.apex_y_mm[i]] : null) || [[0, 0], [w, 0], [w, h], [0, h]];
    const t = (a, b, v, an, col) => '<text x="' + a + '" y="' + b + '" text-anchor="' + an + '" class="lab" fill="' + (col || ink) + '">' + v + '</text>', ln = (d, o) => '<path d="' + d + '" fill="none" stroke="' + ink + '"' + (o || '') + '/>', thin = ' stroke-dasharray="2 2" opacity=".55"';
    const across = (a, b, y, name, v, end) => ln('M' + a + ',' + y + 'H' + b + 'M' + a + ',' + (y - 4) + 'v8M' + b + ',' + (y - 4) + 'v8') + ln('M' + a + ',' + (y + 4) + 'V' + Y(tw + h) + 'M' + b + ',' + (y + 4) + 'V' + Y(tw + h), thin) + t(end ? b - 5 : (a + b) / 2, y - 6, name + ' ' + C.mmT(v, 2), end ? 'end' : 'middle');
    const up = (a, b, left, name, v) => { const xx = left ? L - 9 : R + 9, m = (Y(a) + Y(b)) / 2 + 4; return ln('M' + xx + ',' + Y(a) + 'V' + Y(b) + 'M' + (xx - 4) + ',' + Y(a) + 'h8M' + (xx - 4) + ',' + Y(b) + 'h8') + t(left ? xx - 7 : xx + 7, m, name + ' ' + C.mmT(v, 2), left ? 'end' : 'start'); };
    const id = 'nearclip', chan = k => '<path d="' + out.map((p, n) => (n ? 'L' : 'M') + X(p[0] + k * (w + rib)) + ' ' + Y(tw + p[1])).join('') + 'Z" fill="' + cv('--fluid') + '" stroke="' + ink + '"/>';
    return '<div class="chnear"><svg width="' + W + '" height="' + Hh + '" viewBox="0 0 ' + W + ' ' + Hh + '" role="img" aria-label="Section of one channel at x ' + C.mmT(s.x_mm[i], 1) + '"><clipPath id="' + id + '"><rect x="' + L + '" y="' + Y(H0) + '" width="' + (R - L) + '" height="' + (Y(0) - Y(H0)) + '"/></clipPath>'
      + '<g clip-path="url(#' + id + ')"><rect x="' + L + '" y="' + Y(H0) + '" width="' + (R - L) + '" height="' + (Y(0) - Y(H0)) + '" fill="' + cv('--metal') + '"/>' + [-1, 0, 1].map(chan).join('') + '</g>' + ln('M' + L + ',' + Y(H0) + 'H' + R)
      + '<path d="M' + L + ',' + Y(0) + 'H' + R + '" stroke="' + hot + '" stroke-width="3"/>' + t((L + R) / 2, Y(0) + 17, 'Hot gas side', 'middle', hot) + (w * sc > 54 && h * sc > 18 ? t(X(w / 2), (Y(tw) + Y(tw + h)) / 2 + 4, 'Coolant', 'middle') : '')
      + across(X(0), X(w), top - 8, 'Width', w, true) + across(X(w), X(w + rib), top - 26, 'Rib', rib) + up(tw, tw + h, true, 'Depth', h) + up(0, tw, true, 'Liner', tw) + up(tw + h, H0, false, 'Wall', co) + '</svg></div>';
  }
  function drawMesh(cvs, mesh, field, lo, hi) {
    const x = mesh.x_mm, y = mesh.depth_mm, tri = mesh.triangles, vals = mesh[field], W = cvs.width, Hh = cvs.height, g = cvs.getContext('2d'); g.clearRect(0, 0, W, Hh);
    const xm = Math.max(...x), ym = Math.max(...y), sc = Math.min((W - 10) / (2 * xm), (Hh - 10) / ym), ox = W / 2, oy = 5, nb = C.NB(), cm = C.palN(nb);
    const col = v => (v == null ? C.cv('--ink3') : cm[Math.max(0, Math.min(nb - 1, Math.floor((v - lo) / (hi - lo || 1) * nb)))]);
    for (const sgn of [1, -1]) for (let i = 0; i < tri.length; i++) {
      const t = tri[i], v = t.some(k => vals[k] == null) ? null : (vals[t[0]] + vals[t[1]] + vals[t[2]]) / 3; g.fillStyle = col(v); g.strokeStyle = g.fillStyle; g.lineWidth = 0.4; g.beginPath();
      g.moveTo(ox + sgn * x[t[0]] * sc, oy + y[t[0]] * sc); g.lineTo(ox + sgn * x[t[1]] * sc, oy + y[t[1]] * sc); g.lineTo(ox + sgn * x[t[2]] * sc, oy + y[t[2]] * sc); g.closePath(); g.fill(); g.stroke();
    }
  }
  C.drawMesh = drawMesh;
  const legBar = (lo, hi, unit, dec) => { if (unit === 'K') { lo = KIND.T.to(lo); hi = KIND.T.to(hi); unit = ku('T'); } const c = C.palN(C.NB()); return '<span class="lgb"><b>' + fmt(lo, dec || 0) + '</b><span class="sw">' + c.map(k => '<i style="background:' + k + '"></i>').join('') + '</span><b>' + fmt(hi, dec || 0) + '</b><em>' + unit + '</em></span>'; };
  C.legBar = legBar;
  const leg0 = () => { const t2 = T2_(); return t2 && t2.circuits && t2.circuits[0] && t2.circuits[0].legs && t2.circuits[0].legs[0]; };

  /* the hot wall against its limit: which stations the 2-D wall section judged, and the hottest point known */
  const judged = t2 => { const l = (t2.limits || []).find(v => v.name === 'T_wg_max') || (t2.limits || []).find(v => v.name === 'T_wg_melt'); return l && l.judged; };
  const wallSec = t2 => { const j = judged(t2); return j && j.solved ? [{ n: '2-D section', c: '--s4', x: j.x_solved_mm, y: j.T_solved, dash: '4 3' }] : []; };
  const wallMark = t2 => { const s = t2.summary, on = s.wall_judged_T_max > s.T_wg_max, T = on ? s.wall_judged_T_max : s.T_wg_max; return { x: on ? s.wall_judged_x_mm : s.T_wg_max_x_mm, y: T, label: kd('T', T, 0) + ' ' + ku('T') }; };
  const judgedRows = t2 => {
    const j = judged(t2); if (!j || j.state === 'above') return [];
    if (!j.due) return [['Hot wall with sideways heat, at most', kd('T', j.reach, 0), ku('T'), 'wall-section']];
    return (j.solved ? [['Hottest in the 2-D section', kd('T', j.T_section, 0), ku('T') + ' at x ' + C.mmT(j.x_section_mm, 0), 'wall-section']] : []).concat([['Stations judged in 2-D', j.solved + ' of ' + j.due, 'x ' + C.mmT(j.x_from_mm, 0) + ' to ' + C.mmT(j.x_to_mm, 0), 'wall-section']]);
  };
  ST.cooling = {
    html: () => skeleton(
      card('sec-wall', 'wall-temp', 'Wall temperature', 'hot wall, coolant wall and coolant along the engine' + ((engine.cfg.gas_side || {}).roughness ? '' : '. Smooth wall, roughness off'), '<div id="ch-twall"></div><div class="meshchk" data-mesh="march"></div>')
      + chartCard('sec-flux', 'heat-load', 'Heat flux', '', 'ch-flux') + chartCard('sec-press', 'cooling-layout', 'Coolant pressure', 'outlet at the injector end', 'ch-press')
      + card('sec-fe', 'fig-xs-strip', 'Wall cell at the hottest station', 'Finite-element section, updated after each cooling run', '<div id="feBody"></div>', '<span id="feLeg"></span>')
      + chartCard('sec-gas', 'fig-heat-split', 'Heat flux split', 'convective and radiative', 'ch-split')
      + chartCard('sec-margin', 'fig-coolant-margin', 'Coolant margin', 'coolant against the pseudo-critical temperature', 'ch-margin')
      + C.BC.html()
      + card('sec-tc', 'thermocouple', 'Thermocouple planning', 'where a thermocouple reads, and what a reading means', '<div id="tcCool"></div>')
      + (C.optsCards ? C.optsCards() : ''),
      '<div class="xyt" id="sec-channels">' + cap('channels', 'Channel section', '') + '<div id="secSvg" style="display:flex;justify-content:center"></div></div><div class="panelbox"><div id="rdo" style="padding:4px 0"></div></div>' + inspector() + '<div class="panelbox" id="sec-jacket"><div id="results"></div></div><div class="panelbox"><div id="linerCard"></div></div>'),
    update() {
      C.coolRows(); q('#banner').innerHTML = C.banner(); C.fillInspector('cooling'); C.BC.draw(); if (C.meshDraw) C.meshDraw(); try { C.OPTS.update(); } catch (e) { console.error(e); } const t1 = T1_(), t2 = T2_(); if (C.tc) C.tc.render('cool'); if (!t1) return;
      const c0 = t2 && t2.circuits && t2.circuits[0], L = C.limitK(), m = C.model;
      const dim = engine.stale2() ? ' style="opacity:.5"' : '';
      if (!t2 || !m || !m.L) { ['#ch-twall', '#ch-flux', '#ch-press', '#ch-split', '#ch-margin'].forEach(s => { q(s).innerHTML = emptyMsg(C.coolFail() || C.coolNone() ? C.coolWait('') : engine.s.t2stage === 'preview' ? 'Preview running' : 'The cooling march is running, about 2 s'); }); q('#results').innerHTML = ''; } else {
        const Lg = m.L, X = Lg.x, xr = [m.xmin, m.xmax];
        C.chart(q('#ch-twall'), { h: 190, series: [{ n: 'Hot wall', c: '--s2', x: X, y: Lg.T_wg, dy: -9 }, { n: 'Coolant wall', c: '--s3', x: X, y: Lg.T_wc }, { n: 'Coolant', c: '--s1', x: X, y: Lg.T_b }].concat(wallSec(t2)), xlo: xr[0], xhi: xr[1], unit: C.uT(), limit: L ? { y: L, label: 'Limit ' + fmt(KIND.T.to(L), 0) + ' ' + C.uT() } : null, sync: true, dec: 0, tipTitle: x => 'x ' + C.mmT(x, 1), mark: wallMark(t2) });
        C.chart(q('#ch-flux'), { h: 110, series: [{ n: 'Heat flux', c: '--s5', x: X, y: Lg.q_MW_m2 }], xlo: xr[0], xhi: xr[1], unit: 'MW/m²', sync: true, dec: 1, ylo: 0, tipTitle: x => 'x ' + C.mmT(x, 1) });
        C.chart(q('#ch-press'), { h: 120, series: [{ n: 'Coolant', c: '--s7', x: X, y: Lg.p_bar }], xlo: xr[0], xhi: xr[1], unit: 'bar(abs)', sync: true, dec: 1, xlab: 'x, mm from throat', tipTitle: x => 'x ' + C.mmT(x, 1) });
        const s = t2.summary;
        q('#results').innerHTML = rTable('Jacket', [['Hot wall, peak' + (s.wall2d_T_wg_max == null ? ', 1-D' : ''), kd('T', s.T_wg_max, 0), ku('T'), 'wall-temp'], ].concat(s.wall2d_T_wg_max == null ? [] : [['Hot wall, 2-D section', kd('T', s.wall2d_T_wg_max, 0), ku('T') + ', ' + (s.wall2d_over_march_at_hottest >= 0 ? '+' : '\u2212') + fmt(Math.abs(s.wall2d_over_march_at_hottest), 0) + ' ' + ku('dT'), 'wall-section']], judgedRows(t2), [['Coolant wall, peak', kd('T', s.T_wc_max, 0), ku('T'), 'wall-temp'], ['Coolant out', kd('T', s.coolant_T_out, 0), ku('T'), 'cooling-layout'], ['Coolant Reynolds number, lowest', s.coolant_Re_min == null ? '-' : fmt(s.coolant_Re_min, 0), s.coolant_not_checked_stations > 0 ? 'not checked at ' + s.coolant_not_checked_stations + ' stations, below the correlation' : '', 'coolant-range'], ['Heat flux, peak', fmt(s.q_max / 1e6, 2), 'MW/m²', 'heat-load'], [SY.dp + ' jacket', kd('P', s.jacket_dp, 2), C.uP(), 'cooling-layout'], ['Heat to coolant', fmt(s.Q_jacket / 1e3, 0), 'kW', 'heat-load'], ['Spare fuel pressure', kd('P', s.fuel_p_margin, 2), C.uP() + (s.fuel_p_not_included && s.fuel_p_margin >= 0 ? ' not checked' : ''), 'feed', s.fuel_p_not_included || s.fuel_p_margin < 0 ? 'need' : 'solve']]).concat((() => { const wm = C.wallMargin && C.wallMargin(); return wm ? [C.wallMarginRow(wm)] : []; })()));
        { const wl = (t2.limits || []).find(l => l.name === 'T_wg_max'); if (wl && wl.note) q('#results').insertAdjacentHTML('beforeend', wl.close || !wl.ok ? '<div class="banner ' + (wl.ok ? 'stl">' + GL.warn : 'bad">' + GL.fail) + '<span>Hot wall: ' + H(C.unitText(wl.note)) + '.</span></div>' : '<div class="hint">Hot wall: ' + H(C.unitText(wl.note)) + '.</div>'); }
        { const jl = (t2.flags || []).filter(f => /^(jacket pressure drop|soot layer)/i.test(f)); if (jl.length) q('#results').insertAdjacentHTML('beforeend', jl.map(f => '<div class="banner stl">' + GL.warn + '<span>' + H(C.unitText(f)) + '</span></div>').join('')); }
        this.figs(); this.fe(); this.cursor();
      }
      const mm = (A.materials || []).find(x => x.name === (engine.cfg.liner || 'IN718')), lm = t1.limit_defs && t1.limit_defs.T_wg_max;
      q('#linerCard').innerHTML = rTable('Liner', [['Material', H(C.matName(engine.cfg.liner || 'IN718')), '', 'liner', 'fixed'], ['Hot-wall limit', lm && isNum(lm.max) ? kd('T', lm.max, 0) : 'none', ku('T'), 'wall-limit', 'fixed'], ['Melting', mm && mm.T_melt ? kd('T', mm.T_melt, 0) : '-', ku('T'), 'liner-limit', 'fixed'], ['Silica layer', fmt((engine.cfg.deposit || {}).thickness * 1e6, 0), 'µm', 'silica', 'fixed'], ['Gas side basis', H((t2 && t2.summary && t2.summary.gas_side) || '-'), '', 'heat-load', 'fixed']]);
    },
    figs() {
      if (C.coolNone() || C.coolFail()) return;
      const f = C.task('fig-cool', 'fig_cooling', {}, { run: true, label: 'Cooling figures', stage: 'cooling' }), t2 = T2_(), m = C.model; if (!f || !f.d || !m) { q('#ch-split').innerHTML = emptyMsg('Calculating'); q('#ch-margin').innerHTML = emptyMsg('Calculating'); return; }
      const lg = f.d.legs[0], [X, qc] = C.sorted(lg.x_mm, lg.q_conv), qr = C.sorted(lg.x_mm, lg.q_rad)[1], tb = C.sorted(lg.x_mm, lg.T_b)[1], twc = C.sorted(lg.x_mm, lg.T_wc)[1], tpc = C.sorted(lg.x_mm, lg.T_pc)[1], xr = [m.xmin, m.xmax];
      C.chart(q('#ch-split'), { h: 120, series: [{ n: 'Convective', c: '--s2', x: X, y: qc }, { n: 'Radiative', c: '--s4', x: X, y: qr }], xlo: xr[0], xhi: xr[1], unit: 'MW/m²', sync: true, dec: 1, ylo: 0, tipTitle: x => 'x ' + C.mmT(x, 1) });
      C.chart(q('#ch-margin'), { h: 130, series: [{ n: 'Coolant bulk', c: '--s1', x: X, y: tb }, { n: 'Coolant wall', c: '--s3', x: X, y: twc }, { n: 'Pseudo-critical', c: '--ink2', x: X, y: tpc, dash: '5 4', w: 1.2 }], xlo: xr[0], xhi: xr[1], unit: C.uT(), sync: true, dec: 0, tipTitle: x => 'x ' + C.mmT(x, 1), xlab: 'x, mm from throat' });
    },
    fe() {
      const t2 = T2_(), host = q('#feBody'); if (!host) return; if (!engine.ready2()) { host.innerHTML = emptyMsg('Waiting for the full march'); return; }
      const xh = t2.summary.T_wg_max_x_mm, t = C.task('fe', 'wall2d', { x_mm: [xh] }, { run: true, label: 'Wall cell FE', stage: 'cooling' });
      if (!t || !t.d) { host.innerHTML = emptyMsg(t && t.err ? H(t.err) : 'Running, about 3 s') + C.busyNote(t); return; }
      const s = t.d.stations[0], me = s.mesh; host.innerHTML = '<div style="display:flex;gap:10px;padding:4px;flex-wrap:wrap"><div><div class="hint" style="padding:0">Temperature, ' + ku('T') + '</div><canvas id="feT" width="320" height="170"></canvas></div><div><div class="hint" style="padding:0">von Mises, MPa (elastic)</div><canvas id="feV" width="320" height="170"></canvas></div></div><div class="act"><span class="hint">x ' + C.mmT(s.x_mm, 1) + '. FE peak ' + kd('T', s.fe.T_wg_max, 0) + ' ' + ku('T') + ' against ' + kd('T', s.march.T_wg, 0) + ' ' + ku('T') + ' from the march. Ring section, drawn unrolled. Channel ' + fmt(s.width_mm, 2) + ' x ' + C.mmT(s.height_mm, 2) + ', liner ' + C.mmT(s.liner_mm, 2) + '.</span><button class="bt sm" id="feOpen">Open in Structure</button></div>';
      const tl = Math.min(...me.T), th = Math.max(...me.T); drawMesh(q('#feT'), me, 'T', tl, th);
      if (me.vm_MPa) { const vl = Math.min(...me.vm_MPa), vh = Math.max(...me.vm_MPa); drawMesh(q('#feV'), { x_mm: me.x_mm, depth_mm: me.depth_mm, triangles: me.triangles, V: me.vm_MPa }, 'V', vl, vh); }
      q('#feLeg').innerHTML = legBar(tl, th, 'K');
    },
    cursor() {
      const m = C.model, x = A.cursor; if (!m || !m.L || x == null) return; const L = m.L, g = k => C.interp(L.x, L[k], x), ro = (a, v, u) => '<div class="ro"><span>' + a + '</span><b>' + v + '</b><u>' + u + '</u></div>';
      const rd = q('#rdo'); if (rd) rd.innerHTML = ro('x', kd('Lmm', x * 1e-3, U.l === 'in' ? 2 : 1), ku('Lmm')) + ro('Hot wall', kd('T', g('T_wg'), 0), ku('T')) + ro('Coolant', kd('T', g('T_b'), 0), ku('T')) + ro('Heat flux', fmt(g('q_MW_m2'), 2), 'MW/m²') + ro('Pressure', kd('P', g('p_bar') * 1e5, 1), ku('P') + '(abs)');
      const sv = q('#secSvg'); if (sv) sv.innerHTML = (/^4\.3\//.test(C.here()) && nearSection(x, Math.max(340, sv.clientWidth || 480))) || sectionSVG(x);
    }
  };
  document.addEventListener('click', e => { if (e.target.closest('#feOpen')) C.gotoStage('structure', 'sec-fe'); });
})(CAE);
