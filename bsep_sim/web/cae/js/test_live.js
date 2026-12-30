// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode: T10 Live. The file that a logger is writing beside the prediction of the planned fire, looked at once a second. Tasks: live_expect (once),
   live_read (each look), bsep_sim/data/live.py, docs/models/live-test.md. An answer that fails or comes late reads "No data". Looking stops when the page is left. */
(function (C) {
  const { q, H, GL, A } = C, TM = C.TM, init0 = TM.fireInit, LATE = 4000;
  TM.fireInit = () => { init0(); if (TM.lv) TM.lv.on = false; TM.lv = { path: '', map: '', files: null, maps: null, pc: null, of: null, burn: 5, eta: null, amb: null, band: 10, exp: null, key: '', on: false, d: null, at: 0, err: '', msg: '', play: null }; };
  /* times come from performance.now(), which goes on evenly when the clock of the computer is set */
  const S = () => TM.lv, op = () => (engine.cfg || {}).operating || {};
  const KD = { Pa: 'P', N: 'F', 'kg/s': 'M', K: 'T' }, val = (v, u) => (v == null ? '-' : kd(KD[u], v, { Pa: 1, N: 0, 'kg/s': 3, K: 0 }[u])), un = u => (u === 'Pa' ? ku('P') + '(abs)' : ku(KD[u]));
  const MARK = { inside: ['pass', 'Inside'], outside: ['fail', 'Outside'], 'no data': ['need', 'No data'], waiting: ['idle', 'Not compared yet'], 'was inside': ['pass', 'Was inside'], 'was outside': ['warn', 'Was outside'], 'not checked': ['need', 'Not checked'], 'not in the map': ['idle', 'Not in the map'] };
  const TOP = { outside: 'fail', 'past the planned burn': 'fail', 'no data': 'need', steady: 'pass', 'ended with deviations': 'warn', 'not checked': 'need', ended: 'pass' };
  const setting = () => { const s = S(); return Object.assign({ pc: s.pc == null ? op().pc : s.pc, of: s.of == null ? op().of : s.of, burn: s.burn, p_amb: s.amb }, s.eta == null ? {} : { eta_cstar: s.eta }); };
  const maps = () => { const s = S(), o = []; if (s.play) o.push(['play', 'of the made-up fire', s.play.map]); if (TM.td && TM.td.map) o.push(['td', 'from the Test data page', TM.td.map]); (s.maps || []).forEach((m, i) => o.push(['m' + i, m.name, m.map])); return o; };
  const theMap = () => (maps().find(m => m[0] === S().map) || [])[2];
  const want = () => { const s = S(), o = []; if (!s.path) o.push('the file'); if (!theMap()) o.push('the channel map'); else if (!(theMap().channels || {}).pc) o.push('a channel map with the chamber pressure'); if (s.amb == null) o.push('the ambient pressure'); if (!(s.band > 0)) o.push('the band'); return o; };
  /* an own timer: when no answer comes, nothing else would redraw the page */
  let watch = null;
  const guard = () => { clearInterval(watch); watch = setInterval(() => { const s = S(); if (!s.on) { clearInterval(watch); return; } if (s.d && A.mode === 'test' && A.node === 'T10' && performance.now() - s.at > LATE) N.update(); }, 500); };
  const stop = why => { const s = S(); s.on = false; clearInterval(watch); if (why) s.msg = why; };
  const N = TM.nodes.T10 = {
    html: () => TM.page(TM.card('sec-lvfile', 'live-test', 'File to follow', 'the text file that the logger is writing', '<div id="lvFile"></div>') + TM.card('sec-lvnow', 'live-test', 'Now', 'moving mean over 0.1 s, against the prediction', '<div id="lvNow"></div>') + TM.card('sec-lvtr', 'live-test', 'Last 15 s', 'measured, and the predicted steady value dashed', '<div id="lvTr"></div>') + TM.card('sec-lvev', 'live-test', 'Deviations', 'every stretch outside a band', '<div id="lvEv"></div>'),
      '<div class="panelbox"><div id="lvIn"></div><div class="act" style="padding:6px 0"><button class="bt sm def" id="lvGo">Start</button><span class="hint" id="lvMsg"></span></div><div class="hint">For watching only. It is late by the delay of the logger and up to a second, and it is no part of the safety of a test.</div></div>'),
    async after() { this.fillIn(); await this.lists(); },
    async lists() { const s = S(); try { s.files = (await engine.run('datafiles', { q: 'uploads/' })).files.filter(f => /\.(csv|txt|tsv|dat)$/i.test(f)); s.maps = (await engine.run('testdata_maps', {})).maps; } catch (e) { if (!e.superseded) C.log('Live: ' + e.message, 'w'); } if (A.mode === 'test' && A.node === 'T10') { this.fillIn(); this.update(); } },
    run() { this.go(); },
    fillIn() {
      const s = S(), b = q('#lvFile'); if (!b) return; const o = (v, t, c) => '<option value="' + H(v) + '"' + (v === c ? ' selected' : '') + '>' + H(t) + '</option>', dis = s.on ? ' disabled' : '';
      b.innerHTML = '<div class="act"><label>File <select id="lvPath"' + dis + '>' + o('', (s.files || []).length ? 'Choose' : 'none', s.path) + (s.files || []).map(f => o(f, f.split('/').pop(), s.path)).join('') + '</select></label><button class="bt sm" id="lvLook"' + dis + '>Look again</button><label>Channel map <select id="lvMap"' + dis + '>' + o('', 'Choose', s.map) + maps().map(m => o(m[0], m[1], s.map)).join('') + '</select></label><button class="bt sm" id="lvPlay"' + dis + '>Rehearse with a made-up fire</button></div><div class="hint">Let the logger write into data/uploads. Make and save the channel map on the Test data page beforehand.</div>';
      TM.specs = {};
      const f = (id, lab, get, set, x) => Object.assign({ id, lab, opt: true, get, set: v => { set(v); s.exp = null; N.update(); }, wk: 'live-test' }, x);
      q('#lvIn').innerHTML = TM.tbl('The planned fire', [f('lv.pc', 'Chamber pressure', () => s.pc, v => { s.pc = v; }, { kind: 'P', basis: 'abs', ph: kd('P', op().pc, 1) }), f('lv.of', 'O/F', () => s.of, v => { s.of = v; }, { ph: fmt(op().of, 2) }), f('lv.burn', 'Burn', () => s.burn, v => { s.burn = v || 5; }, { unit: 's' }), f('lv.eta', 'c* efficiency', () => s.eta, v => { s.eta = v; }, { ph: 'design' }), f('lv.amb', 'Ambient pressure', () => s.amb, v => { s.amb = v; }, { kind: 'P', basis: 'abs', ph: 'needed', dp: 6 })])
        + TM.tbl('Alarm level', [Object.assign(f('lv.band', 'Band around the prediction ±', () => s.band, () => {}, { unit: '%' }), { set: v => { s.band = v; } })]) + '<div class="hint">Per cent of the predicted value. For a temperature, of its predicted rise. You set it: it is no error of the prediction.</div>';
    },
    async go() {
      const s = S(), w = want(); if (s.on) { stop('Stopped.'); this.fillIn(); this.update(); return; } if (w.length) { s.msg = 'Enter ' + w.join(', ') + '.'; this.update(); return; }
      s.err = ''; s.d = null; s.key = engine.key(); s.on = true; s.msg = 'Working out what to expect, about 20 s.'; this.fillIn(); this.update();
      try { if (!s.exp || s.expKey !== s.key) { s.exp = (await engine.run('live_expect', Object.assign({ setting: setting() }, TM.hw()))).expected; s.expKey = s.key; } } catch (e) { stop(e.superseded ? '' : e.message); this.fillIn(); this.update(); return; }
      if (!s.on) return; s.msg = ''; if (s.play && s.map === 'play') s.t0 = performance.now(); s.at = performance.now(); guard(); this.look();
    },
    async look() {
      const s = S(); if (!s.on) return; if (A.mode !== 'test' || A.node !== 'T10') { stop('Stopped when the page was left.'); return; }
      const e = Object.assign({}, s.exp, { trace: {} }), p = { path: s.path, map: theMap(), p_amb: s.amb, expected: e, band: s.band }, play = s.play && s.map === 'play'; if (play) p.until = (performance.now() - s.t0) / 1000;
      try { s.d = await engine.run('live_read', p); s.at = performance.now(); s.err = ''; } catch (er) { if (er.superseded) { setTimeout(() => this.look(), 1000); return; } s.err = er.message; }
      if (s.on && s.d && !s.err) { const over = s.d.phase === 'ended' && s.d.time > s.d.shutdown + 2; if (over && play) stop('The fire is over.'); else s.msg = over ? 'The fire is over. Still watching the file for another.' : ''; } if (!s.on) this.fillIn(); this.update(); if (s.on) setTimeout(() => this.look(), 1000);
    },
    update() {
      const s = S(), d = s.d, now = q('#lvNow'); if (!now) return; q('#lvGo').textContent = s.on ? 'Stop' : 'Start'; q('#lvMsg').textContent = s.msg;
      const dead = s.on && d && (s.err || performance.now() - s.at > LATE);
      if (!d) { now.innerHTML = s.err ? TM.err(s.err) : '<div class="empty">' + (s.on ? 'Working' : 'Not started.') + '</div>'; q('#lvTr').innerHTML = q('#lvEv').innerHTML = ''; if (s.exp) this.flags(); return; }
      const st = dead ? 'no data' : d.state, g = TOP[st] || 'idle';
      now.innerHTML = '<div class="banner' + (g === 'fail' ? ' bad' : g === 'pass' ? ' tm-frame' : '') + '">' + GL[g] + '<span><b>' + H(st.charAt(0).toUpperCase() + st.slice(1)) + '</b> at ' + fmt(d.time, 1) + ' s of the file' + (d.ignition == null ? '' : ', ' + fmt(Math.max(0, d.time - d.ignition), 1) + ' s after ignition' + (d.fires > 1 ? ' of fire ' + d.fires : '')) + '. ' + (dead ? H(s.err || 'No answer for ' + fmt((performance.now() - s.at) / 1000, 0) + ' s.') : d.silent > 2 && s.on ? 'No row that can be used for ' + fmt(d.silent, 0) + ' s.' : '') + '</span></div>'
        + '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Quantity</th><th style="text-align:right">Now</th><th style="text-align:right">Expected</th><th style="text-align:right">Band</th><th>State</th></tr>' + d.rows.filter(r => r.state !== 'not in the map').map(r => { const m = MARK[dead ? 'no data' : r.state]; return '<tr><td class="sy">' + H(r.label) + '</td><td class="v"><b>' + (dead ? '-' : val(r.now, r.unit)) + '</b><u>' + H(un(r.unit)) + '</u></td><td class="v">' + val(r.expected, r.unit) + '</td><td class="v">' + val(r.low, r.unit) + ' to ' + val(r.high, r.unit) + '</td><td class="tm-st">' + GL[m[0]] + '<span>' + m[1] + '</span></td></tr>'; }).join('') + '</table></div>' + (d.left_out ? '<div class="hint">' + d.left_out + ' rows without a time in order are left out.</div>' : '') + (d.replaced ? '<div class="hint">Another file came under this name. It was read from its start.</div>' : '');
      const by = { Pa1: ['pc'], N: ['thrust'], 'kg/s': ['mdot_ox', 'mdot_fuel'], Pa: ['p_fuel_delivery', 'p_ox_delivery', 'p_jacket_in', 'p_jacket_out'], K: ['T_jacket_out'] }, R = Object.fromEntries(d.rows.map(r => [r.key, r])), ks = Object.keys(by).filter(k => by[k].some(x => d.series[x])), CO = ['--s1', '--s2', '--s4', '--s5'];
      q('#lvTr').innerHTML = ks.map((k, i) => '<div id="lvc-' + i + '"></div>').join('');
      if (d.t.length > 1) ks.forEach((k, i) => { const l = by[k].filter(x => d.series[x]), u = R[l[0]].unit, cv = v => (v == null ? null : KIND[KD[u]].to(v)), a = d.t[0], b = d.t[d.t.length - 1];
        C.chart(q('#lvc-' + i), { h: i ? 105 : 140, series: l.flatMap((x, j) => [{ n: R[x].label.replace(/ (pressure|temperature)$/, ''), c: CO[j], x: d.t, y: d.series[x].map(cv), w: 1.4 }, { n: '', c: CO[j], x: [a, b], y: [cv(R[x].expected), cv(R[x].expected)], dash: '5 4', w: 1.2 }]), xlo: a, xhi: b, unit: un(u), dec: u === 'kg/s' ? 2 : u === 'Pa' ? 1 : 0, ml: 60, right: 124, xlab: i === ks.length - 1 ? 'Time in the file, s' : null, vlines: d.ignition != null && d.ignition >= a ? [{ x: d.ignition, label: i ? '' : 'Ignition' }] : [], tipTitle: t => 't ' + fmt(t, 2) + ' s' }); });
      q('#lvEv').innerHTML = (d.events.length ? '<table class="q tm-chk"><tr class="gh"><th>What</th><th style="text-align:right">From, s</th><th style="text-align:right">To, s</th><th style="text-align:right">Farthest</th></tr>' + d.events.map(x => '<tr><td class="sy">' + H(x.text.charAt(0).toUpperCase() + x.text.slice(1)) + '</td><td class="v">' + fmt(x.start, 2) + '</td><td class="v">' + (x.end == null ? 'still' : x.end === x.start ? '' : fmt(x.end, 2)) + '</td><td class="v">' + (x.worst == null ? '-' : (x.worst > 0 ? '+' : '−') + (R[x.key].unit === 'K' ? fmt(KIND.dT.to(Math.abs(x.worst)), 0) + ' ' + ku('dT') : fmt(100 * Math.abs(x.worst) / R[x.key].expected, 0) + ' %')) + '</td></tr>').join('') + '</table>' : '<div class="empty">None so far.</div>');
      this.flags();
    },
    flags() { const f = (S().exp || {}).flags || [], e = q('#lvEv'); if (e && f.length) e.insertAdjacentHTML('beforeend', '<ul class="flagl">' + f.map(x => '<li>' + H(C.unitText(x)) + '</li>').join('') + '</ul>'); }
  };
  document.addEventListener('change', e => { if (A.mode !== 'test' || A.node !== 'T10') return; const s = S(); if (e.target.id === 'lvPath') { s.path = e.target.value; s.d = null; if (s.map === 'play') { s.map = ''; N.fillIn(); } N.update(); } if (e.target.id === 'lvMap') { s.map = e.target.value; N.update(); } });
  document.addEventListener('click', async e => {
    if (A.mode !== 'test' || A.node !== 'T10') return; const b = e.target.closest('button'), s = S(); if (!b) return;
    if (b.id === 'lvGo') N.go(); if (b.id === 'lvLook') N.lists();
    if (b.id === 'lvPlay') { try { const d = await engine.run('testdata_example', {}); s.play = { map: d.map }; s.path = d.path; s.map = 'play'; s.amb = d.p_amb; s.pc = 39e5; s.of = 1.2; s.burn = 5; s.exp = null; s.d = null; s.msg = 'The made-up fire is played at its own pace. Ignition comes after 3 s.'; if (!(s.files || []).includes(d.path)) s.files = (s.files || []).concat(d.path); N.fillIn(); N.update(); } catch (er) { s.msg = er.message; N.update(); } }
  });
})(CAE);
