// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: thermocouple planning (server task `tc`, docs/models/thermocouple.md). One component, mounted in Cooling (card "Thermocouple planning") and in
   Test T3 Sensors: station, depth list, angle, model; predicted readings and the through-wall profile with the TC marks; inversion from one reading or a pair;
   junction lag with the response time tau (no default). Planned TC positions are drawn on the 2-D section viewport, in the channel visualiser (and its section
   strip) and on the annular channel section of the Cooling page. State A.tc; tasks r8-tc (readings), r8-tci (inversion), r8-tcl (lag). */
(function (C) {
  const { q, qa, H, A, GL, CHIPG, wk, cap } = C;
  const S = A.tc = { on: true, xMode: 'list', xs: 'throat, hottest', bands: true, tol: '', dtol: '', x: null, depths: '0.2, 0.5, 0.8', angleMode: 'rib', angle: 0, model: 'auto', reading: '', d1: '0.16', T1: '', d2: '0.64', T2: '', tau: '', applied: null, appliedI: null, appliedL: null };
  const HOSTS = { cool: '#tcCool', t3: '#tcT3' };

  /* ---- parameters from the inputs ---- */
  /* typed temperatures and lengths are kept in the unit they were typed in and converted when the unit setting changes. mm() turns a typed length into mm. */
  const tcSync = () => {
    if (S.tU && S.tU !== U.t) { const toK = v => (S.tU === 'C' ? v + 273.15 : v), fromK = v => (U.t === 'C' ? v - 273.15 : v); ['reading', 'T1', 'T2'].forEach(k => { const v = num(S[k]); if (isNum(v)) S[k] = sig(fromK(toK(v)), 5); }); } S.tU = U.t;
    const was = S.lU || 'mm'; if (was !== U.l) { const k = was === 'in' ? 25.4 : 1 / 25.4; ['xs', 'depths', 'd1', 'd2', 'dtol'].forEach(n => { S[n] = String(S[n]).replace(/[-\u2212]?\d+(?:\.\d+)?/g, v => String(sig(num(v) * k, 5)).replace(/,/g, '')); }); } S.lU = U.l;
  };
  const mm = v => KIND.Lmm.from(v) * 1e3;
  /* stations: a list of words (throat, hottest, cursor) and positions in mm from the throat; up to 6 */
  const listMode = () => S.xMode === 'list';
  const tokens = () => (tcSync(), String(S.xs)).split(/[,;]+/).map(v => v.trim()).filter(Boolean);
  const stationOf = tok => { const k = tok.toLowerCase(), t2 = engine.s.t2; return k === 'throat' ? 0 : k === 'hottest' ? (t2 && t2.summary ? t2.summary.T_wg_max_x_mm : NaN) : k === 'cursor' ? (A.cursor != null ? A.cursor : NaN) : mm(num(tok)); };
  const stationList = () => { const out = []; tokens().forEach(tok => { const x = stationOf(tok); if (isFinite(x) && !out.some(o => Math.abs(o.x - x) < 1e-6)) out.push({ tok, x }); }); return out.slice(0, 6); };
  const badTokens = () => tokens().filter(tok => !isFinite(stationOf(tok)));
  const xNow = () => (listMode() ? (stationList()[0] || { x: 0 }).x : S.xMode === 'field' && isNum(S.x) ? S.x : (A.cursor != null ? A.cursor : 0));
  const stX = () => (listMode() ? stationList().map(o => o.x) : [xNow()]);
  const near = x => stX().some(v => Math.abs(v - x) <= 1.2);
  const depthList = () => (tcSync(), String(S.depths)).split(/[,;\s]+/).filter(Boolean).map(v => mm(Number(v)));
  const depthsOk = () => { const d = depthList(); return d.length >= 1 && d.length <= 12 && d.every(v => isFinite(v) && v >= 0); };
  const base = () => { const o = { x_mm: xNow(), model: S.model }; if (S.angleMode === 'chan') o.angle_deg = 0; else if (S.angleMode === 'custom' && isFinite(+S.angle)) o.angle_deg = +S.angle; return o; };
  const basesOut = () => { if (!S.bands || !C.heat) return null; const cur = C.heat.current(), bs = C.heat.patches().filter(b => b.id !== cur).map(b => ({ id: b.id, label: b.lab, gas_side: { scale: b.patch.scale, ratio_table: b.patch.table, model: b.patch.model }, deposit: b.patch.deposit })); return bs.length ? bs : null; };
  const pRead = () => { const o = Object.assign(base(), { depth_mm: depthList() }); if (listMode()) o.x_mm = stX(); const bs = basesOut(); if (bs) o.bases = bs; return o; };
  const readingK = () => { tcSync(); const v = num(S.reading); return isNum(v) ? KIND.T.from(v) : NaN; };
  const task = (id, p, label) => C.task(id, 'tc', p, { run: true, label, stage: A.stage });
  const get = id => { const t = A.tk[id]; return t || null; };
  const pInv = () => { const o = Object.assign(base(), { depth_mm: depthList().slice(0, 1) }); if (isNum(readingK())) o.reading_K = readingK(); else if (isNum(num(S.T1)) && isNum(num(S.T2))) { o.depth_mm = []; o.pair = { d1_mm: mm(+S.d1), T1_K: KIND.T.from(num(S.T1)), d2_mm: mm(+S.d2), T2_K: KIND.T.from(num(S.T2)) }; } return o; };
  const pLag = () => { const o = Object.assign(base(), { depth_mm: depthList().slice(0, 1), tau_s: num(S.tau) }); const pf = C.pf && C.pf.s; if (pf && C.pf.custom(pf)) { if (C.pf.kind(pf) === 'table') o.columns = pf.applied; else o.profile = C.pf.kind(pf); } const r = get('r8-tc'), c = r && r.d && r.d.readings && r.d.readings[0] && r.d.readings[0].component; if (c === 'closeout') o.component = 'closeout'; return o; };

  /* ---- geometry of a planned TC: circumferential offset s from the channel centreline (mm), as the server does it ---- */
  const offsetS = (x, section) => {
    const m = C.model, sec = section || null; if (!m) return null;
    const r = m.rAt(x) + m.wallAt(x), n = Math.max(1, Math.round(sec ? sec.n_channels : C.interp(m.S.x, m.S.n, x))), half = sec ? 0.5 * sec.pitch_mm : null;
    if (S.angleMode === 'chan') return 0;
    let s = S.angleMode === 'rib' ? Infinity : Math.abs(((+S.angle + 180 / n) % (360 / n) + 360 / n) % (360 / n) - 180 / n) * Math.PI / 180 * r;
    return half != null ? Math.min(s, half) : s;
  };

  /* ---- viewport marks (2-D half section, top half) ---- */
  const where = () => (engine.cfg.cooling || []).length > 0 && (A.stage === 'cooling' && C.here && C.here() === '4.12' || (A.mode === 'test' && A.node === 'T3'));
  const marks = () => {
    const g = q('#vpg'), old = q('#tcMarks'); if (old) old.remove(); const e = C.vpE, m = C.model;
    if (!g || !e || !m || !S.on || !where() || !depthsOk() || A.view === '3d') return;
    let h = '<g id="tcMarks"><title>Planned thermocouples</title>';
    stX().forEach((x, si) => { const r0 = m.rAt(x), lab = !stX().slice(0, si).some(v => Math.abs(v - x) < 12); depthList().forEach((d, i) => { const px = e.X(x), y0 = e.Y(r0), y1 = e.Y(r0 + d * (e.wk || 1)); h += '<path d="M' + px.toFixed(1) + ',' + y0.toFixed(1) + 'V' + y1.toFixed(1) + '" stroke="#ffd23f" stroke-width="1" stroke-dasharray="2 2"/><circle cx="' + px.toFixed(1) + '" cy="' + y1.toFixed(1) + '" r="3.6" fill="#ffd23f" stroke="#0e1117" stroke-width="1.2"/>' + (lab ? '<text x="' + (px + 7).toFixed(1) + '" y="' + (y1 - 4 - i * 11).toFixed(1) + '" fill="#ffd23f" font-size="10" font-family="Verdana,sans-serif">TC' + (i + 1) + ' ' + C.mmT(d, 2) + '</text>' : ''); }); });
    g.insertAdjacentHTML('beforeend', h + '</g>');
  };
  C.tcMarks3 = () => (A.mode !== 'test' && S.on && where() && depthsOk() && C.model) ? { x: xNow(), depths: depthList().slice(0, 12), angleMode: S.angleMode, angle: +S.angle || 0 } : null;
  C.tcMarksAll = () => (A.mode !== 'test' && S.on && where() && depthsOk() && C.model) ? stX().map(x => ({ x, depths: depthList().slice(0, 12), angleMode: S.angleMode, angle: +S.angle || 0 })) : [];
  const redraw3 = () => { const V = C.view3d; if (V && V.stageView) { const v = V.stageView(); if (v && v.alive) v.invalidate(); } };
  const dv = C.drawView; C.drawView = () => { dv(); marks(); redraw3(); };
  const sc0 = C.setCursor; C.setCursor = (x, src) => { sc0(x, src); if (S.xMode === 'cursor' || (listMode() && /cursor/i.test(S.xs))) { cur(); marks(); redraw3(); } };
  const cur = () => { qa('.tcp [data-tcx]').forEach(el => { el.value = fmt(xNow(), 2); }); };

  /* ---- cross-section marks: the channel visualiser (C.mkViz.sectionSVG) ---- */
  const mk = C.mkViz; if (mk && mk.sectionSVG) {
    const s0 = mk.sectionSVG;
    mk.sectionSVG = (s, i, title, W, Hh, closeout, gable, fillet) => {
      const svg = s0(s, i, title, W, Hh, closeout, gable, fillet);
      if (!S.on || !where() || !depthsOk() || !near(s.x_mm[i])) return svg;
      const w = s.width_mm[i], h = s.height_mm[i], tw = s.wall_mm[i], pitch = s.pitch_mm[i], H0 = tw + h + closeout, sc = Math.min((W - 24) / (2 * pitch), (Hh - 78) / H0), ox = (W - 2 * pitch * sc) / 2, oy = 40;
      const off = offsetS(s.x_mm[i], { n_channels: s.n_channels[i], pitch_mm: pitch }); if (off == null) return svg;
      let g = ''; depthList().forEach((d, k) => { if (d > H0) return; const px = ox + (w / 2 + off) * sc, py = oy + (H0 - d) * sc; g += '<circle cx="' + px.toFixed(1) + '" cy="' + py.toFixed(1) + '" r="3.4" fill="#ffd23f" stroke="#0e1117" stroke-width="1.2"><title>TC' + (k + 1) + ', ' + C.mmT(d, 2) + ' from the hot wall</title></circle>'; });
      return svg.replace(/<\/svg>$/, g + '</svg>');
    };
  }
  /* the annular channel section on the Cooling page */
  const ST = C.STAGE;
  if (ST.cooling) { const c0 = ST.cooling.cursor; ST.cooling.cursor = function () { c0.apply(this, arguments); annulus(); }; }
  const annulus = () => {
    const sv = q('#secSvg svg'), m = C.model, x = A.cursor; if (!sv || !m || !m.S || x == null || !S.on || !depthsOk() || !near(x)) return;
    const r = m.rAt(x), w = m.wallAt(x), h = m.hAt(x), R = r + w + h + m.shellT, sc = 92 / R, cx = 108, cy = 104, n = Math.max(1, Math.round(C.interp(m.S.x, m.S.n, x)));
    const off = S.angleMode === 'rib' ? 180 / n : S.angleMode === 'chan' ? 0 : Math.abs(((+S.angle + 180 / n) % (360 / n) + 360 / n) % (360 / n) - 180 / n), th = (180 / n + off) * Math.PI / 180;
    let g = ''; depthList().forEach((d, k) => { const rr = (r + d) * sc; g += '<circle cx="' + (cx + rr * Math.cos(th)).toFixed(1) + '" cy="' + (cy - rr * Math.sin(th)).toFixed(1) + '" r="3.2" fill="#ffd23f" stroke="#0e1117" stroke-width="1.1"><title>TC' + (k + 1) + ', ' + C.mmT(d, 2) + ' from the hot wall</title></circle>'; });
    sv.insertAdjacentHTML('beforeend', g);
  };

  /* ---- the component ---- */
  const inputs = h => {
    const cursorM = S.xMode === 'cursor', sel = (f, opts, cur) => '<select data-tcf="' + f + '">' + opts.map(o => '<option value="' + o[0] + '"' + (o[0] === cur ? ' selected' : '') + '>' + H(o[1]) + '</option>').join('') + '</select>';
    const R = (lab, cell, wkid) => '<tr><td class="sy">' + (wkid ? wk(wkid, lab) : lab) + '</td><td class="v">' + cell + '</td><td></td></tr>';
    const f = (k, ph, u, w) => '<input data-tcf="' + k + '" inputmode="decimal" autocomplete="off" aria-label="' + H(k) + '" placeholder="' + H(ph || '') + '" value="' + H(String(S[k] == null ? '' : S[k])) + '"' + (w ? ' style="width:' + w + 'px"' : '') + '><u>' + (u || '') + '</u>';
    return '<table class="q"><tr class="gh"><th colspan="3">Where the thermocouple sits</th></tr>'
      + R('Station', sel('xMode', [['list', 'List of stations'], ['cursor', 'Station cursor'], ['field', 'Field']], S.xMode) + (listMode() ? '<input data-tcf="xs" aria-label="Stations" value="' + H(S.xs) + '" placeholder="throat, hottest, ' + sig(KIND.Lmm.to(-0.12), 3) + '" style="width:150px"><u>' + ku('Lmm') + '</u>' : '<input data-tcx ' + (cursorM ? 'disabled ' : 'data-tcf="x" ') + 'inputmode="decimal" aria-label="x" value="' + H(cursorM ? kd('Lmm', xNow() * 1e-3, 2) : (S.x == null ? '' : sig(KIND.Lmm.to(S.x * 1e-3), 5))) + '" placeholder="' + ku('Lmm') + ' from the throat"><u>' + ku('Lmm') + '</u>'), 'tc-placement')
      + R('Depth from the hot wall', '<input data-tcf="depths" aria-label="Depths" value="' + H(S.depths) + '" placeholder="' + [2e-4, 5e-4, 8e-4].map(v => sig(KIND.Lmm.to(v), 2)).join(', ') + '"><u>' + ku('Lmm') + '</u>', 'tc-placement')
      + R('Angle', sel('angleMode', [['rib', 'Rib centre'], ['chan', 'Under a channel'], ['custom', 'Custom']], S.angleMode) + (S.angleMode === 'custom' ? '<input data-tcf="angle" inputmode="decimal" aria-label="Angle" value="' + H(String(S.angle)) + '" style="width:60px"><u>deg from a channel centre</u>' : ''), 'tc-placement')
      + R('Model', sel('model', [['auto', 'Auto, 2-D cell where available'], ['2d', '2-D cell'], ['1d', '1-D radial']], S.model), 'tc-model')
      + R('Heat-load bands', '<input type="checkbox" data-tcf="bands"' + (S.bands ? ' checked' : '') + '> other heat-load bases', 'heat-load')
      + (S.bands ? R('Depth tolerance', '<input data-tcf="dtol" inputmode="decimal" aria-label="Depth tolerance" placeholder="none entered" value="' + H(S.dtol) + '" style="width:100px"><u>' + ku('Lmm') + '</u>', 'tc-placement') + R('Thermocouple tolerance', '<input data-tcf="tol" inputmode="decimal" aria-label="Tolerance" placeholder="type K, class 2" value="' + H(S.tol) + '" style="width:100px"><u>' + ku('dT') + '</u>', 'thermocouple') : '') + '</table>'
      + '<div class="act"><button class="bt sm def" data-tcgo="read">Predict readings</button><label class="tc-on"><input type="checkbox" data-tcf="on"' + (S.on ? ' checked' : '') + '> Draw on the section views</label><span class="hint" data-tcmsg="read"></span></div>';
  };
  const invInputs = () => '<table class="q"><tr class="gh"><th colspan="3">Infer the hot wall from a reading</th></tr>'
    + '<tr><td class="sy">' + wk('tc-inverse', 'One reading, at the first depth') + '</td><td class="v"><input data-tcf="reading" inputmode="decimal" aria-label="Reading" placeholder="" value="' + (tcSync(), H(S.reading)) + '"><u>' + ku('T') + '</u></td><td></td></tr>'
    + '<tr><td class="sy">' + wk('tc-inverse', 'Or a pair in the liner: depth, reading') + '</td><td class="v"><input data-tcf="d1" inputmode="decimal" style="width:52px" value="' + H(S.d1) + '" aria-label="Depth a"><u>' + ku('Lmm') + '</u> <input data-tcf="T1" inputmode="decimal" style="width:62px" placeholder="" value="' + H(S.T1) + '" aria-label="Reading a"><u>' + ku('T') + '</u></td><td></td></tr>'
    + '<tr><td class="sy"></td><td class="v"><input data-tcf="d2" inputmode="decimal" style="width:52px" value="' + H(S.d2) + '" aria-label="Depth b"><u>' + ku('Lmm') + '</u> <input data-tcf="T2" inputmode="decimal" style="width:62px" placeholder="" value="' + H(S.T2) + '" aria-label="Reading b"><u>' + ku('T') + '</u></td><td></td></tr></table>'
    + '<div class="act"><button class="bt sm" data-tcgo="inv">Infer</button><span class="hint" data-tcmsg="inv"></span></div>';
  const lagInputs = () => '<table class="q"><tr class="gh"><th colspan="3">Response lag</th></tr>'
    + '<tr><td class="sy">' + wk('tc-lag', 'Response time tau') + '</td><td class="v"><input data-tcf="tau" inputmode="decimal" aria-label="tau" placeholder="required" value="' + H(S.tau) + '"><u>s</u></td><td></td></tr></table>'
    + '<div class="hint">Tau has no default. Enter the response time of the thermocouple you plan to use. The lag runs the transient of the profile chosen in the Case bar (the design\'s own unless a table is applied) at the first depth, about 1 minute.</div>'
    + '<div class="act"><button class="bt sm" data-tcgo="lag">Run the lag</button><span class="hint" data-tcmsg="lag"></span></div>';

  const busy = t => C.progBox((t && t.name) || 'tc', 'Calculating');
  const err = t => '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>';
  const row = (a, b, u, wkid, st) => '<tr><td class="sy">' + (wkid ? wk(wkid, a) : a) + '</td><td class="v"><b>' + b + '</b><u>' + (u || '') + '</u></td><td class="s s-' + (st === 'idle' ? 'idle' : 'solve') + '">' + (st === 'idle' ? '' : CHIPG.solve + '<span>Solve</span>') + '</td></tr>';
  const tab = (title, rows) => '<table class="q"><tr class="gh"><th colspan="3">' + title + '</th></tr>' + rows.join('') + '</table>';
  const flags = d => ((d && d.flags) || []).map(f => '<div class="hint">' + H(C.unitText(f)) + '</div>').join('');
  const stl = (t, p) => (t && t.d && t.key !== engine.key() + JSON.stringify(p) ? '<div class="banner stl">' + GL.stale + '<span>These results are for earlier inputs. Press the button again.</span></div>' : '');

  /* tolerance of one reading: the user's value, else IEC 60584-1 class 2 for type K (the larger of 2.5 K and 0.75 % of the reading in degC) */
  const tolK = T => { const u = num(S.tol); return isNum(u) && u > 0 ? u : Math.max(2.5, 0.0075 * (T - 273.15)); };
  /* depth tolerance (mm, the user's number, no default) times the model's local gradient (K/mm, difference of two depths) widens each reading */
  const dtolMm = () => { tcSync(); const v = num(S.dtol); return isNum(v) && v > 0 ? mm(v) : 0; };
  const gradAt = (rd, j) => { const idx = rd.map((_, i) => i).sort((a, b) => rd[a].depth_mm - rd[b].depth_mm), k = idx.indexOf(j), m = k + 1 < idx.length ? idx[k + 1] : k > 0 ? idx[k - 1] : -1; return m < 0 ? NaN : Math.abs(rd[j].reading_K - rd[m].reading_K) / Math.abs(rd[j].depth_mm - rd[m].depth_mm); };
  const sepOf = vals => {
    const hw = v => tolK(v.T) + (isFinite(v.g) ? v.g * dtolMm() : 0), srt = vals.slice().sort((a, b) => a.T - b.T); let all = true, margin = Infinity;
    for (let k = 0; k + 1 < srt.length; k++) { const need = hw(srt[k]) + hw(srt[k + 1]), gap = srt[k + 1].T - srt[k].T; if (gap <= need) all = false; margin = Math.min(margin, gap - need); }
    const over = vals.slice(1).filter(v => Math.abs(v.T - vals[0].T) <= hw(vals[0]) + hw(v)).map(v => v.n);
    return { all, over, margin, lo: srt[0].T, hi: srt[srt.length - 1].T, gap: srt.length > 1 ? Math.min(...srt.slice(1).map((v, k) => v.T - srt[k].T)) : 0, tol: Math.max(...vals.map(hw)) };
  };
  const step01 = () => (U.l === 'in' ? '0.01 in' : '0.1 mm');
  const multiHTML = t => {
    const d = t.d, sts = d.stations || [{ x_mm: d.readings[0].x_mm, readings: d.readings }], bands = d.bands || [], comp = { liner: 'Liner', rib: 'Rib', closeout: 'Closeout' };
    const cur = C.heat ? C.heat.patches().find(o => o.id === C.heat.current()) : null, names = [cur ? cur.lab : 'This design'].concat(bands.map(b => b.label || b.id)), sl = stationList();
    const stName = x => { const m = sl.find(o => Math.abs(o.x - x) < 1e-6), w = m && /^[a-z]+$/i.test(m.tok) ? m.tok[0].toUpperCase() + m.tok.slice(1).toLowerCase() + ', ' : ''; return w + 'x ' + C.mmT(x, 1); };
    let body = '', nAll = 0, n = 0, best = null;
    sts.forEach((st, i) => st.readings.map((r, j) => j).sort((a, b) => st.readings[a].depth_mm - st.readings[b].depth_mm).forEach(j => {
      const r = st.readings[j], g0 = gradAt(st.readings, j), vals = [{ n: names[0], T: r.reading_K, g: g0 }].concat(bands.map(b => ({ n: b.label || b.id, T: b.stations[i].readings[j].reading_K, g: gradAt(b.stations[i].readings, j) }))), sp = sepOf(vals); n++;
      if (bands.length) { if (sp.all) { nAll++; if (!best || sp.margin > best.sp.margin) best = { st, r, sp }; } }
      body += '<tr><td class="sy">' + H(stName(st.x_mm)) + '</td><td class="v" style="text-align:left;white-space:nowrap"><i class="tc-k">TC</i>' + C.mmT(r.depth_mm, 2) + ', ' + (comp[r.component] || r.component) + '</td><td class="v"><b>' + kd('T', r.reading_K, 0) + '</b><u>' + ku('T') + '</u></td><td class="v"><b>' + (isFinite(g0) ? fmt(g0 * (U.l === 'in' ? 0.254 : 0.1), 0) : '-') + '</b><u>' + ku('dT') + '</u></td>'
        + (bands.length ? '<td class="v"><b>' + kd('T', sp.lo, 0) + ' to ' + kd('T', sp.hi, 0) + '</b><u>' + ku('T') + '</u></td><td class="v" style="text-align:left;white-space:normal;padding-left:14px">' + (sp.all ? 'Separates all' : sp.over.length ? 'Overlaps ' + H(sp.over.join(', ')) : 'Design apart from the rest') + '</td>' : '') + '</tr>';
    }));
    const tbl = '<table class="q"><tr class="gh"><th>Station</th><th>Depth</th><th style="text-align:right">Reading</th><th style="text-align:right;white-space:nowrap">' + ku('dT') + ' per ' + step01() + '</th>' + (bands.length ? '<th style="text-align:right;white-space:nowrap">Range over heat loads</th><th style="padding-left:14px">Tells them apart</th>' : '') + '</tr>' + body + '</table>';
    let line = '';
    if (bands.length) line = '<div class="hint">' + (nAll ? nAll + ' of ' + n + ' reading points separate all ' + names.length + ' heat loads (' + H(names.join('; ')) + '). Best: ' + H(stName(best.st.x_mm)) + ', ' + C.mmT(best.r.depth_mm, 2) + ', smallest gap ' + fmt(best.sp.gap, 0) + ' ' + ku('dT') + ' against a tolerance of up to ' + fmt(best.sp.tol, 1) + ' ' + ku('dT') + ' each.'
      : 'No reading point separates all ' + names.length + ' heat loads at this tolerance: the bands overlap. A reading there cannot tell which heat load the engine has.') + ' Two readings are apart when their gap exceeds the sum of their tolerances. ' + (dtolMm() ? 'Each reading is widened by the depth tolerance, ' + C.mmT(dtolMm(), 3) + ', times the local gradient in the model (difference of two depths).' : 'The verdict excludes depth error: no depth tolerance is entered. The gradient column shows what ' + step01() + ' of bead depth is worth.') + ' Sensor tolerance: ' + (isNum(num(S.tol)) && num(S.tol) > 0 ? 'the value entered.' : 'IEC 60584-1 class 2, type K (larger of 2.5 ' + ku('dT') + ' and 0.75 % of the reading in °C); it is the stated sensor class, not this sensor\'s calibration, and leaves out installation error.') + '</div>';
    const info = tab('Under the thermocouple, this design', sts.map(st => row(H(stName(st.x_mm)) + ': hot wall, heat flux', fmt(KIND.T.to(st.readings[0].T_wg_K), 0) + ' ' + ku('T') + ', ' + fmt(st.readings[0].q_W_m2 / 1e6, 2) + ' MW/m²', '', 'tc-placement')));
    return stl(t, pRead()) + tbl + line + info + flags(d);
  };
  const readHTML = (t, host) => {
    if (!t) return '<div class="hint">Press Predict readings. Each depth takes about 1 s. The heat-load bands re-run the cooling march once per basis.</div>';
    if (t.busy && !t.d) return busy(t); if (t.err) return err(t); const d = t.d; if (!d) return '';
    if (d.stations || d.bands) return multiHTML(t);
    const rd = d.readings.slice().sort((a, b) => a.depth_mm - b.depth_mm), r0 = rd[0], comp = { liner: 'Liner', rib: 'Rib', closeout: 'Closeout' };
    const ref = rd.some(r => r.reading_1d_K != null);
    const tbl = '<table class="q"><tr class="gh"><th>Depth</th><th>Where</th><th style="text-align:right">Reading</th>' + (ref ? '<th style="text-align:right">1-D march</th>' : '') + '</tr>' + rd.map((r, i) => '<tr><td class="sy"><i class="tc-k">TC</i>' + C.mmT(r.depth_mm, 2) + '</td><td class="v" style="text-align:left">' + (comp[r.component] || r.component) + '</td><td class="v"><b>' + kd('T', r.reading_K, 0) + '</b><u>' + ku('T') + '</u></td>' + (ref ? '<td class="v"><b>' + (r.reading_1d_K != null ? kd('T', r.reading_1d_K, 0) : '-') + '</b><u>' + ku('T') + '</u></td>' : '') + '</tr>').join('') + '</table>';
    const info = tab('At x ' + C.mmT(r0.x_mm, 2) + ', ' + (r0.model === '2d' ? '2-D cell' : '1-D radial'), [row('Hot wall under the thermocouple', kd('T', r0.T_wg_K, 0), ku('T'), 'tc-placement'), row('Heat flux under the thermocouple', fmt(r0.q_W_m2 / 1e6, 2), 'MW/m²', 'tc-placement'), row('Hot wall in the march', kd('T', r0.march_T_wg_K, 0), ku('T'), 'wall-temp'), row('Position across the half cell', C.mmT(r0.s_mm, 2) + ' of ' + C.mmT(r0.half_pitch_mm, 2), '', 'tc-placement'), row('Liner, channel layer, closeout', [r0.liner_mm, r0.channel_height_mm, r0.closeout_mm].map(v => C.mmT(v, 2)).join(', '), '', 'tc-placement')]);
    return stl(t, pRead()) + '<div class="tc-grid"><div>' + tbl + info + '</div><div><div class="sub2">Through the wall, ' + (r0.model === '2d' ? '2-D cell' : '1-D radial') + '</div><div id="tcCh-' + host + '"></div><div class="sub2">Section at this station</div><div id="tcSec-' + host + '" class="tc-sec"></div></div></div>' + flags(d);
  };
  const drawRead = (t, host) => {
    const d = t && t.d; if (!d) return; const rd = d.readings.slice().sort((a, b) => a.depth_mm - b.depth_mm), r0 = rd[0], el = q('#tcCh-' + host); if (!el) return;
    const xs = [0].concat(rd.map(r => r.depth_mm)), y2 = [r0.T_wg_K].concat(rd.map(r => r.reading_K)), ser = [{ n: r0.model === '2d' ? '2-D cell' : '1-D', c: '--s2', x: xs, y: y2, w: 2.2 }];
    if (rd.some(r => r.reading_1d_K != null)) ser.push({ n: '1-D march', c: '--s3', x: xs, y: [r0.march_T_wg_K].concat(rd.map(r => (r.reading_1d_K != null ? r.reading_1d_K : r.reading_K))), dash: '5 4' });
    const xmax = Math.max(r0.liner_mm * 1.25, xs[xs.length - 1] * 1.12);
    C.chart(el, { h: 170, series: ser, xlo: 0, xhi: xmax, unit: ku('T'), dec: 0, xlab: 'Depth from the hot wall, mm', right: 74, vline: { x: r0.liner_mm, label: 'Liner back' }, marks: rd.map((r, i) => ({ x: r.depth_mm, y: r.reading_K, label: 'TC' + (rd.indexOf(r) + 1) + ' ' + kd('T', r.reading_K, 0) + ' ' + ku('T'), dy: i % 2 ? 16 : -9, fill: '--s5' })), tipTitle: x => C.mmT(x, 2) + ' from the hot wall' });
    const sec = q('#tcSec-' + host), mkz = C.mkViz, c0 = mkz && mkz.sec(); if (sec && c0) { const s = mkz.sortSec(c0.sections), i = mkz.idxNear(s.x_mm, r0.x_mm), ci = (engine.cfg.cooling || [])[0] || {}, co = ((engine.cfg.structures || {}).closeout_thickness || 0.001) * 1e3, W = Math.max(220, sec.clientWidth || 300);
      const svg = mkz.sectionSVG(s, i, 'Section at the thermocouple', W, 200, co, ci.roof_gable_deg || 0, (ci.corner_fillet || 0) * 1e3); sec.innerHTML = svg; }
  };
  const invHTML = t => {
    if (!t) return ''; if (t.busy && !t.d) return busy(t); if (t.err) return err(t); const d = t.d; if (!d) return '';
    const r = d.inverse_single, p = d.inverse_pair, ref = d.readings && d.readings[0], rows = [];
    if (r) { rows.push(row('Hot wall inferred from the reading', kd('T', r.T_wg_K, 0), ku('T'), 'tc-inverse'), row('Heat flux inferred', fmt(r.q_W_m2 / 1e6, 2), 'MW/m²', 'tc-inverse'), row('Gas-side scale implied', fmt(r.gas_scale, 2), '', 'tc-inverse')); if (ref) rows.push(row('Design march, hot wall', kd('T', ref.march_T_wg_K, 0), ku('T'), 'wall-temp', 'idle'), row('Design march, heat flux', fmt(ref.march_q_W_m2 / 1e6, 2), 'MW/m²', 'heat-load', 'idle')); }
    if (p) rows.push(row('Hot wall inferred from the pair', kd('T', p.T_wg_K, 0), ku('T'), 'tc-inverse'), row('Heat flux inferred', fmt(p.q_W_m2 / 1e6, 2), 'MW/m²', 'tc-inverse'));
    return stl(t, pInv()) + tab('Inferred at x ' + C.mmT((r || p || {}).x_mm != null ? (r || p).x_mm : xNow(), 2), rows) + (r ? '<div class="hint">The implied gas-side scale depends on the model. It does not measure the gas side.</div>' : '') + flags(r || p);
  };
  const lagHTML = (t, host) => {
    if (!t) return ''; if (t.busy && !t.d) return busy(t); if (t.err) return err(t); const d = t.d && t.d.response; if (!d) return '';
    return stl(t, pLag()) + '<div class="sub2">Local wall and junction, ' + H(d.where) + ', tau ' + fmt(d.tau, 3) + ' s</div><div id="tcLag-' + host + '"></div>' + tab('Lag at x ' + C.mmT(d.x_mm, 2), [row('Local peak', kd('T', d.T_local_peak_K, 0), ku('T'), 'tc-lag'), row('Junction peak', kd('T', d.T_junction_peak_K, 0), ku('T'), 'tc-lag'), row('Largest difference', fmt(d.max_lag_error_K, 1), ku('dT'), 'tc-lag'), row('90 % rise, local', fmt(d.t90_local_s, 2), 's', 'tc-lag'), row('90 % rise, junction', fmt(d.t90_junction_s, 2), 's', 'tc-lag'), row('Profile', { ramp: 'Ramp', ael: 'AEL measured', table: 'Table (drawn)' }[d.profile] || H(d.profile || 'Design transient'), '', 'tc-lag', 'idle')]) + flags(t.d.response ? { flags: d.transient_flags || [] } : null);
  };
  const drawLag = (t, host) => {
    const d = t && t.d && t.d.response, el = q('#tcLag-' + host); if (!d || !el) return;
    C.chart(el, { h: 160, series: [{ n: 'Local wall', c: '--s2', x: d.t, y: d.T_local, w: 2 }, { n: 'Junction', c: '--s1', x: d.t, y: d.T_junction, dash: '5 4', w: 2 }], unit: ku('T'), dec: 0, xlab: 'Time, s', right: 90, tipTitle: x => 't = ' + fmt(x, 2) + ' s' });
  };

  C.tc = {
    params: pRead,
    render(host) {
      const box = q(HOSTS[host]); if (!box) return;
      if (!box.dataset.built) { box.dataset.built = '1'; box.innerHTML = '<div class="tcp" data-h="' + host + '"><div id="tcIn-' + host + '"></div><div id="tcRd-' + host + '"></div><div id="tcInvIn-' + host + '">' + invInputs() + '</div><div id="tcInv-' + host + '"></div><div id="tcLagIn-' + host + '">' + lagInputs() + '</div><div id="tcLag-w-' + host + '"></div></div>'; q('#tcIn-' + host).innerHTML = inputs(); }
      const set = (id, h) => { const e = q(id); if (e) e.innerHTML = h; };
      const tr = get('r8-tc'), ti = get('r8-tci'), tl = get('r8-tcl');
      set('#tcRd-' + host, readHTML(tr, host)); drawRead(tr, host);
      set('#tcInv-' + host, invHTML(ti)); set('#tcLag-w-' + host, lagHTML(tl, host)); drawLag(tl, host);
      marks();
    },
    marks
  };
  const rerender = () => Object.keys(HOSTS).forEach(h => { const b = q(HOSTS[h]); if (b && b.dataset.built) C.tc.render(h); });
  const reinputs = () => Object.keys(HOSTS).forEach(h => { const e = q('#tcIn-' + h); if (e) e.innerHTML = inputs(); });
  C.unitForms.push(() => { tcSync(); reinputs(); });
  const msg = (k, m) => qa('[data-tcmsg="' + k + '"]').forEach(e => { e.textContent = m; });

  document.addEventListener('change', e => {
    const el = e.target; if (!el.dataset || !el.dataset.tcf) return; const k = el.dataset.tcf;
    if (el.type === 'checkbox') S[k] = el.checked; else if (el.tagName === 'SELECT') S[k] = el.value; else S[k] = el.value.trim();
    if (k === 'x') { S.x = mm(num(el.value)); }
    if (k === 'xMode' || k === 'angleMode' || k === 'bands') reinputs(); if (k === 'tol' || k === 'dtol') rerender(); else if (k === 'on') { qa('.tc-on input').forEach(c => { c.checked = S.on; }); }
    C.drawView(); const sv = q('#secSvg'); if (sv && A.stage === 'cooling') ST.cooling.cursor(); if (C.cvisis && C.cvisis.refresh) C.cvisis.refresh(false);
  });
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-tcgo]'); if (!b) return; const k = b.dataset.tcgo;
    if (k === 'read') {
      if (!depthsOk()) { msg('read', 'Give 1 to 12 depths, each 0 or more, separated by commas.'); return; } if (S.xMode === 'field' && !isNum(S.x)) { msg('read', 'Give the station in ' + ku('Lmm') + ' from the throat.'); return; } if (listMode() && (!stationList().length || badTokens().length)) { msg('read', badTokens().length ? 'Unknown station: ' + badTokens().join(', ') + '. Use throat, hottest, cursor or a number in ' + ku('Lmm') + '.' : 'Give at least one station: throat, hottest, cursor or a number in ' + ku('Lmm') + '.'); return; } if (listMode() && tokens().length > 6) { msg('read', 'At most 6 stations.'); return; } msg('read', '');
      S.applied = pRead(); task('r8-tc', S.applied, 'Thermocouple readings'); C.tc.render(host(b)); return;
    }
    if (k === 'inv') {
      const p = pInv(); if (!depthsOk()) { msg('inv', 'Give the depth list above first.'); return; }
      if (!p.reading_K && !p.pair) { msg('inv', 'Give one reading, or both readings of the pair.'); return; } msg('inv', '');
      task('r8-tci', p, 'Thermocouple inversion'); C.tc.render(host(b)); return;
    }
    if (k === 'lag') {
      if (!depthsOk()) { msg('lag', 'Give the depth list above first.'); return; } if (!(num(S.tau) > 0)) { msg('lag', 'Tau has no default: enter the thermocouple response time in seconds.'); return; } msg('lag', '');
      task('r8-tcl', pLag(), 'Thermocouple lag'); C.tc.render(host(b));
    }
  });
  const host = el => { const p = el.closest('.tcp'); return p ? p.dataset.h : 'cool'; };
  /* a finished task redraws through pageRefresh; the Test node refresh covers T3 */
  const pr = C.pageRefresh; C.pageRefresh = f => { pr(f); setTimeout(() => { if (A.stage === 'cooling' || A.mode === 'test') rerender(); }, 60); };
})(CAE);
